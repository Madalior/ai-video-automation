"""
audio_engine.py - Thousand Sunny V2 Two-Mode Audio Engine
Module 3: Native OST vs. External Phonk Modes
Implements:
1. Stem Separation (htdemucs) -> vocals.wav & accompaniment.wav
2. Mode A: Native Anime OST Mode (continuous uncut accompaniment bed under cuts)
3. Mode B: External Phonk Mode (anime accompaniment muted, dry vocals over Phonk, Reverse Anchor Alignment)
4. Tier-1 & Tier-2 Beat Grid Analysis (librosa)
"""

import os
import sys
import json
import shutil
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
import numpy as np

sys.stdout.reconfigure(encoding='utf-8')


class AudioEngine:
    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = cache_dir or Path(__file__).resolve().parent.parent / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def separate_stems(self, input_wav_or_mp4: str, out_stem_name: Optional[str] = None) -> Tuple[Path, Path]:
        """
        Splits audio into vocals.wav and no_vocals (accompaniment.wav) using Demucs htdemucs.
        Caches result to disk.
        """
        p = Path(input_wav_or_mp4)
        stem_name = out_stem_name or p.stem
        stem_dir = self.cache_dir / "stems" / stem_name
        stem_dir.mkdir(parents=True, exist_ok=True)

        vocals_path = stem_dir / "vocals.wav"
        acc_path = stem_dir / "accompaniment.wav"

        if vocals_path.exists() and acc_path.exists() and vocals_path.stat().st_size > 1000:
            print(f"[CACHE] Using existing stems from {stem_dir.name}")
            return vocals_path, acc_path

        # If input is a video or large file, extract clean 44.1kHz 16-bit WAV first
        temp_wav = self.cache_dir / f"tmp_for_demucs_{stem_name}.wav"
        if not temp_wav.exists():
            print(f"[*] Extracting audio slice for Demucs separation: {temp_wav.name}...")
            cmd_ext = [
                "ffmpeg", "-y", "-i", str(input_wav_or_mp4),
                "-vn", "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2",
                str(temp_wav)
            ]
            subprocess.run(cmd_ext, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        print(f"[*] Running Demucs (htdemucs) 2-stem separation on {temp_wav.name}...")
        demucs_out_dir = self.cache_dir / "demucs_out"
        demucs_out_dir.mkdir(parents=True, exist_ok=True)

        demucs_cmd = [
            sys.executable, "-m", "demucs.separate",
            "--two-stems=vocals",
            "-n", "htdemucs",
            "-o", str(demucs_out_dir),
            str(temp_wav)
        ]

        try:
            res = subprocess.run(demucs_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=180)
            # Demucs writes to <out_dir>/htdemucs/<track_name>/vocals.wav and no_vocals.wav
            track_folder = demucs_out_dir / "htdemucs" / temp_wav.stem
            if (track_folder / "vocals.wav").exists():
                shutil.copy(track_folder / "vocals.wav", vocals_path)
                shutil.copy(track_folder / "no_vocals.wav", acc_path)
                print(f"[+] Demucs separation complete: {vocals_path.name} & {acc_path.name}")
                return vocals_path, acc_path
        except Exception as e:
            print(f"[!] Demucs execution encountered error: {e}. Falling back to spectral DSP filter...")

        # Fallback DSP isolation if Demucs fails or times out
        self._fallback_spectral_dsp(str(temp_wav), vocals_path, acc_path)
        return vocals_path, acc_path

    def _fallback_spectral_dsp(self, in_wav: str, out_vocals: Path, out_acc: Path):
        """High-order DSP fallback for vocal vs accompaniment separation."""
        print("[*] Running DSP Butterworth Vocal/Accompaniment Separation Fallback...")
        cmd_voc = [
            "ffmpeg", "-y", "-i", in_wav,
            "-af", "highpass=f=280,lowpass=f=3600,equalizer=f=1000:width_type=o:width=1.5:g=3",
            "-c:a", "pcm_s16le", str(out_vocals)
        ]
        subprocess.run(cmd_voc, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        cmd_acc = [
            "ffmpeg", "-y", "-i", in_wav,
            "-af", "equalizer=f=1000:width_type=o:width=1.5:g=-8,equalizer=f=60:width_type=o:width=1.0:g=4",
            "-c:a", "pcm_s16le", str(out_acc)
        ]
        subprocess.run(cmd_acc, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    def analyze_phonk_track(self, phonk_path: str) -> Dict[str, Any]:
        """
        Pre-analyzes Phonk track using librosa:
          1. Detects primary drop timestamp (S_drop)
          2. Generates Tier-1 Beats (downbeats / bar start, hard camera cuts)
          3. Generates Tier-2 Beats (cowbell/kick hits, speed ramps & bounces)
        """
        import librosa

        cache_meta = self.cache_dir / f"{Path(phonk_path).stem}_phonk_meta.json"
        if cache_meta.exists():
            try:
                with open(cache_meta, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass

        print(f"[*] Analyzing Phonk track dynamics with librosa: {Path(phonk_path).name}...")
        y, sr = librosa.load(phonk_path, sr=22050)
        dur = float(librosa.get_duration(y=y, sr=sr))

        # 1. Beat tracking
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        beat_times = librosa.frames_to_time(beat_frames, sr=sr).tolist()
        bpm = float(tempo[0]) if isinstance(tempo, (list, np.ndarray)) else float(tempo)

        # 2. Tier-1 Beats (Every 4 beats / downbeats)
        downbeats = [round(b, 3) for idx, b in enumerate(beat_times) if idx % 4 == 0]

        # 3. Tier-2 Sub-Beats (Intermediate onsets)
        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        sub_beat_frames = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, backtrack=False)
        sub_beat_times = [round(float(t), 3) for t in librosa.frames_to_time(sub_beat_frames, sr=sr)]

        # 4. Primary Drop Detection: Find biggest onset spike after intro (>8s)
        sub_audio = y[int(sr * 8):] if dur > 16.0 else y
        offset_sec = 8.0 if dur > 16.0 else 0.0
        local_rms = librosa.feature.rms(y=sub_audio, frame_length=2048, hop_length=512)[0]
        drop_frame = int(np.argmax(local_rms))
        s_drop = round(offset_sec + float(librosa.frames_to_time([drop_frame], sr=sr, hop_length=512)[0]), 3)

        # Snap drop to nearest Tier-1 downbeat
        closest_downbeats = sorted(downbeats, key=lambda b: abs(b - s_drop))
        if closest_downbeats:
            s_drop = closest_downbeats[0]

        result = {
            "path": str(phonk_path),
            "duration_sec": round(dur, 2),
            "bpm": round(bpm, 1),
            "s_drop": s_drop,
            "downbeats_sec": downbeats,
            "sub_beats_sec": sub_beat_times
        }

        with open(cache_meta, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)

        print(f"[+] Phonk Analysis: BPM={bpm:.1f} | Drop at {s_drop:.2f}s | Downbeats={len(downbeats)} | Sub-beats={len(sub_beat_times)}")
        return result

    def compute_reverse_anchor(self, s_drop: float, t_vacuum_end: float) -> float:
        """
        Reverse Anchor Alignment Formula:
        Phonk Track Trim Start = S_drop - T_vacuum_end
        """
        trim_start = s_drop - t_vacuum_end
        return round(trim_start, 3)
