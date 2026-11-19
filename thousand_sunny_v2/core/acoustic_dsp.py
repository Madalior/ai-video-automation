"""
acoustic_dsp.py - Thousand Sunny Dual-Band Acoustic DSP Engine (V2 Bible)
Module 1.2: Dual-Band Acoustic Isolation (NumPy + SciPy Butterworth SOS)
Zero RAM bloat, pure NumPy + SciPy + FFmpeg math.

Splits 16kHz mono float32 PCM into:
  1. Sub-Bass Envelope (20-120Hz) -> Detects Drums of Liberation / Impact Hits
  2. Vocal Screams/Presence (300-3500Hz) -> Detects Crying / Laughter / Shouting
  3. Sub-Bass Beat Onset Timestamps via positive energy flux
  4. Sacred Silence Vacuums (< -45 dB) for pre-drop tension
"""

import sys
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
from scipy.signal import butter, sosfilt, find_peaks

sys.stdout.reconfigure(encoding='utf-8')


def analyze_dual_band_audio(pcm_f32_array: np.ndarray, sr: int = 16000, hop_sec: float = 0.05) -> Dict[str, Any]:
    """
    Direct implementation of Module 1.2.
    Splits 16kHz mono float32 PCM into:
      1. Sub-Bass Envelope (20-120Hz) -> Detects Drums of Liberation / Impact Hits
      2. Vocal Screams/Presence (300-3500Hz) -> Detects Crying / Laughter / Shouting
      3. Sub-Bass Beat Onset Timestamps
    """
    if len(pcm_f32_array) == 0:
        return {
            "hop_sec": hop_sec,
            "bass_db": np.array([]),
            "vocal_db": np.array([]),
            "full_db": np.array([]),
            "bass_onset_secs": []
        }

    # 1. Design Butterworth SOS filters
    sos_bass = butter(4, [20, 120], btype='bandpass', fs=sr, output='sos')
    sos_vocal = butter(4, [300, 3500], btype='bandpass', fs=sr, output='sos')

    bass_wave = sosfilt(sos_bass, pcm_f32_array)
    vocal_wave = sosfilt(sos_vocal, pcm_f32_array)

    hop = int(sr * hop_sec)
    n_frames = len(pcm_f32_array) // hop

    if n_frames == 0:
        return {
            "hop_sec": hop_sec,
            "bass_db": np.array([]),
            "vocal_db": np.array([]),
            "full_db": np.array([]),
            "bass_onset_secs": []
        }

    def get_db_envelope(wave):
        frames = wave[:n_frames * hop].reshape(n_frames, hop)
        rms = np.sqrt(np.mean(frames**2, axis=1) + 1e-12)
        return 20.0 * np.log10(rms)

    bass_db = get_db_envelope(bass_wave)
    vocal_db = get_db_envelope(vocal_wave)
    full_db = get_db_envelope(pcm_f32_array)

    # 2. Detect Sub-Bass Onsets (Positive Energy Flux)
    bass_flux = np.maximum(0, np.diff(bass_db, prepend=bass_db[0]))
    peaks, _ = find_peaks(bass_flux, height=4.5, distance=max(1, int(0.25 / hop_sec)))
    bass_onset_secs = np.round(peaks * hop_sec, 3).tolist()

    return {
        "hop_sec": hop_sec,
        "bass_db": bass_db,
        "vocal_db": vocal_db,
        "full_db": full_db,
        "bass_onset_secs": bass_onset_secs,
        "_bass_wave": bass_wave,
        "_vocal_wave": vocal_wave
    }


class AcousticDSP:
    def __init__(self, sample_rate: int = 16000, hop_sec: float = 0.05):
        self.sr = sample_rate
        self.hop_sec = hop_sec

    def extract_pcm(self, audio_or_video_path: str, max_duration_sec: Optional[float] = None) -> np.ndarray:
        """Streams 16kHz mono 16-bit PCM directly from FFmpeg pipe as float32 in [-1.0, 1.0]."""
        cmd = ["ffmpeg", "-y", "-i", str(audio_or_video_path)]
        if max_duration_sec:
            cmd.extend(["-t", str(max_duration_sec)])
        cmd.extend(["-ac", "1", "-ar", str(self.sr), "-f", "s16le", "-"])

        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        raw_audio, _ = proc.communicate()
        if not raw_audio:
            return np.array([], dtype=np.float32)
        return np.frombuffer(raw_audio, dtype=np.int16).astype(np.float32) / 32768.0

    def analyze_audio(self, audio_or_video_path: str) -> Dict[str, Any]:
        """
        Scans entire audio with Dual-Band Butterworth SOS filtering.
        Detects decibel envelopes, silence vacuums, and sub-bass transients.
        """
        pcm = self.extract_pcm(audio_or_video_path)
        if len(pcm) == 0:
            return {
                "duration_sec": 0,
                "hop_sec": self.hop_sec,
                "frames": [],
                "silence_vacuums": [],
                "bass_onset_secs": [],
                "rms_db": np.array([]),
                "bass_db": np.array([]),
                "vocal_db": np.array([])
            }

        total_sec = len(pcm) / self.sr
        dual_band = analyze_dual_band_audio(pcm, sr=self.sr, hop_sec=self.hop_sec)

        bass_db = dual_band["bass_db"]
        vocal_db = dual_band["vocal_db"]
        full_db = dual_band["full_db"]
        n_frames = len(full_db)

        # Detect silence vacuums (e.g. dB < -42 for >= 0.7s)
        silence_vacuums = []
        silence_thresh_db = -42.0
        in_silence = False
        silence_start = 0.0

        for i in range(n_frames):
            t = i * self.hop_sec
            db = full_db[i]
            if db < silence_thresh_db:
                if not in_silence:
                    in_silence = True
                    silence_start = t
            else:
                if in_silence:
                    silence_dur = t - silence_start
                    if silence_dur >= 0.65:
                        min_v = float(np.min(full_db[int(silence_start / self.hop_sec):i]))
                        silence_vacuums.append({
                            "start_sec": round(silence_start, 2),
                            "end_sec": round(t, 2),
                            "duration_sec": round(silence_dur, 2),
                            "min_db": round(min_v, 1)
                        })
                    in_silence = False

        # Build frame array
        frames = []
        for i in range(n_frames):
            sec = round(i * self.hop_sec, 2)
            frames.append({
                "time_sec": sec,
                "db": round(float(full_db[i]), 1),
                "bass_db": round(float(bass_db[i]), 1),
                "vocal_db": round(float(vocal_db[i]), 1)
            })

        return {
            "duration_sec": round(total_sec, 2),
            "hop_sec": self.hop_sec,
            "frames": frames,
            "rms_db": full_db,
            "bass_db": bass_db,
            "vocal_db": vocal_db,
            "silence_vacuums": silence_vacuums,
            "bass_onset_secs": dual_band["bass_onset_secs"],
            "_raw_pcm": pcm,
            "_bass_wave": dual_band.get("_bass_wave")
        }

    def detect_sub_bass_beats(
        self,
        analysis: Dict[str, Any],
        start_sec: float,
        end_sec: float,
        min_distance_sec: float = 0.20
    ) -> List[float]:
        """Returns detected sub-bass drum onsets in a specified time window."""
        all_onsets = analysis.get("bass_onset_secs", [])
        window_onsets = [b for b in all_onsets if start_sec <= b <= end_sec]
        if window_onsets:
            return window_onsets

        # Fallback to local slice analysis
        pcm = analysis.get("_raw_pcm")
        if pcm is None:
            return []

        s_idx = max(0, int(start_sec * self.sr))
        e_idx = min(len(pcm), int(end_sec * self.sr))
        if e_idx <= s_idx:
            return []

        sub_slice = pcm[s_idx:e_idx]
        res = analyze_dual_band_audio(sub_slice, sr=self.sr, hop_sec=0.03)
        return [round(start_sec + b, 3) for b in res["bass_onset_secs"]]
