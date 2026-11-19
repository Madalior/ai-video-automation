"""
thousand_sunny/core/speaker_detector.py - Native Thousand Sunny Speaker Diarization
Ported from clipper/core/speaker_detector.py with graceful offline / no-token fallback.

Uses pyannote/speaker-diarization-3.1 when HUGGINGFACE_TOKEN and pyannote.audio
are available to determine "Who spoke when?" for PodcastFramingRenderer.
When unavailable, degrades gracefully to [] so 1:1 tracking falls back to faces.
"""

import os
import json
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional

from dotenv import load_dotenv

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
for _candidate_env in (_PROJECT_ROOT / ".env", _PROJECT_ROOT / "clipper" / ".env"):
    if _candidate_env.exists():
        load_dotenv(_candidate_env)
        break


class SpeakerDetector:
    def __init__(self, hf_token: Optional[str] = None):
        self.hf_token = hf_token if hf_token is not None else os.getenv("HUGGINGFACE_TOKEN")
        self.pipeline = None

        if not self.hf_token:
            print("[SPEAKER] HUGGINGFACE_TOKEN not set; diarization will degrade to face-only framing.")

    def _load_model(self):
        if self.pipeline is not None:
            return

        if not self.hf_token:
            raise ValueError("HUGGINGFACE_TOKEN is required for PyAnnote speaker diarization.")

        import torch
        from pyannote.audio import Pipeline

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.pipeline = Pipeline.from_pretrained(
            "pyannote/speaker-diarization-3.1",
            token=self.hf_token,
        )
        self.pipeline.to(device)
        print(f"[SPEAKER] PyAnnote 3.1 loaded on {device}")

    def detect(self, audio_path: str, output_json: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Analyze audio and return speaker turn timeline:
            [{"start": 0.0, "end": 2.5, "speaker": "SPEAKER_00"}, ...]
        Degrades gracefully to [] when HUGGINGFACE_TOKEN or pyannote.audio is missing.
        """
        def _save_and_return(turns: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            if output_json:
                out_p = Path(output_json)
                out_p.parent.mkdir(parents=True, exist_ok=True)
                with open(out_p, "w", encoding="utf-8") as f:
                    json.dump({"speaker_turns": turns}, f, indent=2)
            return turns

        if not os.path.exists(audio_path):
            print(f"[SPEAKER] Audio file not found: {audio_path}; returning empty turns.")
            return _save_and_return([])

        if not self.hf_token:
            fallback = self._acoustic_diarize_fallback(audio_path)
            return _save_and_return(fallback)

        temp_wav = None
        try:
            self._load_model()
            import soundfile as sf
            import torch

            try:
                audio_data, sample_rate = sf.read(audio_path)
            except Exception:
                temp_wav = f"{audio_path}.diarize.wav"
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-i", audio_path,
                        "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
                        temp_wav,
                    ],
                    capture_output=True,
                )
                if not os.path.exists(temp_wav):
                    return _save_and_return([])
                audio_data, sample_rate = sf.read(temp_wav)

            if len(audio_data.shape) == 1:
                audio_data = audio_data.reshape(-1, 1)
            waveform = torch.from_numpy(audio_data).float().t()
            diarization = self.pipeline({"waveform": waveform, "sample_rate": sample_rate})

            if hasattr(diarization, "speaker_diarization"):
                diarization = diarization.speaker_diarization

            speaker_turns: List[Dict[str, Any]] = []
            for turn, _, speaker in diarization.itertracks(yield_label=True):
                speaker_turns.append({
                    "start": round(float(turn.start), 2),
                    "end": round(float(turn.end), 2),
                    "speaker": str(speaker),
                })

            merged_turns = self._merge_adjacent_turns(speaker_turns)
            print(f"[SPEAKER] Detected {len(merged_turns)} speaker turns via PyAnnote.")
            return _save_and_return(merged_turns)

        except Exception as exc:
            print(f"[SPEAKER] PyAnnote unavailable ({exc}); running acoustic spectral clustering fallback...")
            fallback = self._acoustic_diarize_fallback(audio_path)
            return _save_and_return(fallback)

        finally:
            if temp_wav and os.path.exists(temp_wav):
                try:
                    os.remove(temp_wav)
                except Exception:
                    pass

    @staticmethod
    def _acoustic_diarize_fallback(audio_path: str) -> List[Dict[str, Any]]:
        """
        Pure NumPy acoustic speaker segmentation fallback.
        Uses 16kHz PCM energy thresholding to find pauses >= 0.6s, then clusters
        segments into distinct speaker IDs using vocal spectral centroids.
        """
        try:
            import numpy as np
            cmd = ["ffmpeg", "-y", "-i", str(audio_path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            raw, _ = proc.communicate()
            if not raw:
                return []
            pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            sr = 16000
            total_dur = len(pcm) / sr
            if total_dur < 1.0:
                return []

            # 50ms hop energy envelope
            hop = int(0.05 * sr)
            n_hops = len(pcm) // hop
            if n_hops < 10:
                return [{"start": 0.0, "end": round(total_dur, 2), "speaker": "SPEAKER_00"}]

            rms = np.array([
                np.sqrt(np.mean(pcm[i * hop:(i + 1) * hop] ** 2) + 1e-12)
                for i in range(n_hops)
            ])
            db = 20.0 * np.log10(rms + 1e-6)
            is_voiced = db > -38.0

            # Find continuous speech intervals with pause > 0.6s
            segments: List[Tuple[float, float]] = []
            in_seg = False
            seg_start = 0.0
            silence_hops = 0
            max_silence_hops = int(0.6 / 0.05)  # 12 hops = 0.6s

            for i, voiced in enumerate(is_voiced):
                t = i * 0.05
                if voiced:
                    if not in_seg:
                        in_seg = True
                        seg_start = t
                    silence_hops = 0
                else:
                    if in_seg:
                        silence_hops += 1
                        if silence_hops >= max_silence_hops:
                            in_seg = False
                            seg_end = t - (silence_hops * 0.05)
                            if (seg_end - seg_start) >= 0.5:
                                segments.append((round(seg_start, 2), round(seg_end, 2)))

            if in_seg and (total_dur - seg_start) >= 0.5:
                segments.append((round(seg_start, 2), round(total_dur, 2)))

            if not segments:
                return [{"start": 0.0, "end": round(total_dur, 2), "speaker": "SPEAKER_00"}]

            # Calculate spectral centroid per segment
            centroids = []
            for st, et in segments:
                s_idx = int(st * sr)
                e_idx = int(et * sr)
                chunk = pcm[s_idx:e_idx]
                if len(chunk) < int(sr * 0.2):
                    centroids.append(1500.0)
                    continue
                fft_mag = np.abs(np.fft.rfft(chunk))
                freqs = np.fft.rfftfreq(len(chunk), 1.0 / sr)
                c = float(np.sum(freqs * fft_mag) / (np.sum(fft_mag) + 1e-12))
                centroids.append(c)

            arr = np.array(centroids)
            # If significant acoustic variance exists between turns, cluster into 2 speakers
            if len(arr) >= 2 and (np.max(arr) - np.min(arr)) > 150.0:
                thresh = float(np.median(arr))
                turns = [
                    {"start": st, "end": et, "speaker": "SPEAKER_01" if c < thresh else "SPEAKER_00"}
                    for (st, et), c in zip(segments, centroids)
                ]
            else:
                turns = [{"start": st, "end": et, "speaker": "SPEAKER_00"} for st, et in segments]

            print(f"[SPEAKER] Acoustic fallback detected {len(turns)} turns across {len(set(t['speaker'] for t in turns))} speaker(s).")
            return turns
        except Exception as err:
            print(f"[SPEAKER] Acoustic fallback failed ({err}); defaulting to single turn.")
            return []

    @staticmethod
    def _merge_adjacent_turns(
        turns: List[Dict[str, Any]],
        gap_threshold: float = 0.5,
    ) -> List[Dict[str, Any]]:
        """Merge adjacent turns from the same speaker separated by <= gap_threshold."""
        if not turns:
            return []

        merged = [dict(turns[0])]
        for turn in turns[1:]:
            last_turn = merged[-1]
            if (
                turn["speaker"] == last_turn["speaker"]
                and (turn["start"] - last_turn["end"]) <= gap_threshold
            ):
                last_turn["end"] = max(last_turn["end"], turn["end"])
            else:
                merged.append(dict(turn))
        return merged


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        detector = SpeakerDetector()
        detector.detect(sys.argv[1], "speakers.json")
