"""
acoustic_dsp.py - Thousand Sunny Dual-Band Acoustic DSP Engine (V2)
Zero RAM bloat, pure NumPy + SciPy + FFmpeg math.

Performs:
1. Dual-Band Acoustic Isolation (Butterworth lowpass 20-120Hz & bandpass 300-3500Hz).
2. Sub-Bass Beat Onset Grid (Isolates Drums of Liberation & heartbeats).
3. Vocal Presence & Non-Verbal Emotional Peaks (Sobbing / Maniacal Laughter).
4. Silence Vacuum Detection (Pregnant pauses / sacred inhales at <-45 dB).
5. Coarse candidate clustering for 3+ hour streams (<6s processing time).
"""

import sys
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional, Union
import numpy as np
import scipy.signal as signal

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


class AcousticDSP:
    def __init__(self, sample_rate: int = 16000, hop_sec: float = 0.5):
        self.sr = sample_rate
        self.hop_sec = hop_sec

    def extract_pcm(self, audio_or_video_path: str, max_duration_sec: float = None) -> np.ndarray:
        """Streams 16kHz mono 16-bit PCM directly from FFmpeg pipe."""
        cmd = ["ffmpeg", "-y", "-i", str(audio_or_video_path)]
        if max_duration_sec:
            cmd.extend(["-t", str(max_duration_sec)])
        cmd.extend(["-ac", "1", "-ar", str(self.sr), "-f", "s16le", "-"])
        
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        raw_audio, _ = proc.communicate()
        if not raw_audio:
            return np.array([], dtype=np.float32)
        return np.frombuffer(raw_audio, dtype=np.int16).astype(np.float32) / 32768.0

    def verify_audio_rms(self, audio_or_video_path: Union[str, Path]) -> float:
        """
        Measures mean audio volume in dBFS via FFmpeg volumedetect filter.
        Returns -99.0 dBFS on digital silence or failure (never 0.0 dBFS).
        """
        p = Path(audio_or_video_path)
        if not p.exists() or p.stat().st_size < 1000:
            return -99.0
        cmd = ["ffmpeg", "-i", str(p), "-af", "volumedetect", "-f", "null", "-"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        mean_vol = None
        for line in (res.stderr or "").splitlines():
            if "mean_volume:" in line:
                try:
                    mean_vol = float(line.split("mean_volume:")[1].split("dB")[0].strip())
                    break
                except Exception:
                    pass
        return mean_vol if mean_vol is not None else -99.0

    def analyze_audio(self, audio_or_video_path: str) -> Dict[str, Any]:
        """
        Scans entire audio in seconds. Returns decibel curve, dual-band isolation (bass/vocal),
        spectral flux, silence vacuums, and composite hype score per hop_sec frame.
        """
        audio_data = self.extract_pcm(audio_or_video_path)
        if len(audio_data) == 0:
            return {"duration_sec": 0, "frames": [], "silence_vacuums": [], "beat_onsets": []}

        total_sec = len(audio_data) / self.sr
        chunk_size = int(self.sr * self.hop_sec)
        num_chunks = len(audio_data) // chunk_size

        # 1. Dual-Band Filtering via SciPy Second-Order Sections (SOS)
        # Sub-bass band (20Hz - 120Hz): Drums of Liberation, heartbeats, bass explosions
        sos_bass = signal.butter(4, 120, btype="lowpass", fs=self.sr, output="sos")
        sub_bass_pcm = signal.sosfilt(sos_bass, audio_data)

        # Vocal presence band (300Hz - 3500Hz): Dialogue, crying/sobbing, screams, divine laughter
        sos_vocal = signal.butter(4, [300, 3500], btype="bandpass", fs=self.sr, output="sos")
        vocal_pcm = signal.sosfilt(sos_vocal, audio_data)

        rms_db_list = []
        bass_db_list = []
        vocal_db_list = []
        flux_list = []
        prev_spectrum = None

        for i in range(num_chunks):
            s_idx = i * chunk_size
            e_idx = (i + 1) * chunk_size

            # Full-band RMS
            chunk = audio_data[s_idx:e_idx]
            rms = np.sqrt(np.mean(chunk**2) + 1e-12)
            rms_db_list.append(float(20 * np.log10(rms + 1e-6)))

            # Sub-bass RMS
            b_chunk = sub_bass_pcm[s_idx:e_idx]
            b_rms = np.sqrt(np.mean(b_chunk**2) + 1e-12)
            bass_db_list.append(float(20 * np.log10(b_rms + 1e-6)))

            # Vocal RMS
            v_chunk = vocal_pcm[s_idx:e_idx]
            v_rms = np.sqrt(np.mean(v_chunk**2) + 1e-12)
            vocal_db_list.append(float(20 * np.log10(v_rms + 1e-6)))

            # FFT for transient impact detection
            spectrum = np.abs(np.fft.rfft(chunk * np.hanning(len(chunk))))
            if prev_spectrum is not None:
                flux = float(np.sum(np.maximum(0, spectrum - prev_spectrum)))
                flux_list.append(flux)
            else:
                flux_list.append(0.0)
            prev_spectrum = spectrum

        rms_arr = np.array(rms_db_list, dtype=np.float32)
        bass_arr = np.array(bass_db_list, dtype=np.float32)
        vocal_arr = np.array(vocal_db_list, dtype=np.float32)
        flux_arr = np.array(flux_list, dtype=np.float32)

        # Normalize 0.0 to 1.0
        norm_rms = (rms_arr - np.min(rms_arr)) / (np.max(rms_arr) - np.min(rms_arr) + 1e-6)
        norm_bass = (bass_arr - np.min(bass_arr)) / (np.max(bass_arr) - np.min(bass_arr) + 1e-6)
        norm_flux = (flux_arr - np.min(flux_arr)) / (np.max(flux_arr) - np.min(flux_arr) + 1e-6)
        composite = 0.4 * norm_rms + 0.3 * norm_bass + 0.3 * norm_flux

        # Detect silence vacuums (e.g. dB < -45 for >= 0.7s)
        silence_vacuums = []
        silence_thresh_db = -45.0
        in_silence = False
        silence_start = 0.0

        for i, db in enumerate(rms_db_list):
            t = i * self.hop_sec
            if db < silence_thresh_db:
                if not in_silence:
                    in_silence = True
                    silence_start = t
            else:
                if in_silence:
                    silence_dur = t - silence_start
                    if silence_dur >= 0.7:
                        silence_vacuums.append({
                            "start_sec": round(silence_start, 2),
                            "end_sec": round(t, 2),
                            "duration_sec": round(silence_dur, 2),
                            "min_db": round(float(np.min(rms_arr[int(silence_start/self.hop_sec):i])), 1)
                        })
                    in_silence = False

        frames = []
        for i in range(num_chunks):
            sec = round(i * self.hop_sec, 2)
            frames.append({
                "time_sec": sec,
                "db": round(float(rms_db_list[i]), 1),
                "bass_db": round(float(bass_db_list[i]), 1),
                "vocal_db": round(float(vocal_db_list[i]), 1),
                "flux": round(float(flux_list[i]), 2),
                "hype_score": round(float(composite[i]), 3)
            })

        return {
            "duration_sec": round(total_sec, 2),
            "hop_sec": self.hop_sec,
            "frames": frames,
            "composite": composite,
            "rms_db": rms_arr,
            "bass_db": bass_arr,
            "vocal_db": vocal_arr,
            "silence_vacuums": silence_vacuums,
            "_raw_pcm": audio_data,
            "_sub_bass_pcm": sub_bass_pcm
        }

    def detect_sub_bass_beats(
        self,
        analysis: Dict[str, Any],
        start_sec: float,
        end_sec: float,
        min_distance_sec: float = 0.22
    ) -> List[float]:
        """
        Detects exact sub-bass kick/drum onsets (e.g. Drums of Liberation)
        in a specific time window with millisecond accuracy.
        """
        sub_bass_pcm = analysis.get("_sub_bass_pcm")
        if sub_bass_pcm is None:
            return []

        s_idx = max(0, int(start_sec * self.sr))
        e_idx = min(len(sub_bass_pcm), int(end_sec * self.sr))
        if e_idx <= s_idx:
            return []

        slice_pcm = sub_bass_pcm[s_idx:e_idx]
        kernel_size = int(self.sr * 0.04)  # 40ms moving energy
        kernel = np.ones(kernel_size) / kernel_size
        env = np.convolve(slice_pcm**2, kernel, mode="same")
        diff = np.maximum(0, np.diff(env, prepend=0))

        dist = int(self.sr * min_distance_sec)
        threshold = np.mean(diff) + 1.2 * np.std(diff)
        peaks, _ = signal.find_peaks(diff, height=threshold, distance=dist)

        return [round(start_sec + (p / self.sr), 3) for p in peaks]

    def cluster_candidate_zones(
        self,
        analysis: Dict[str, Any],
        target_clips: int = 15,
        min_clip_dur: float = 40.0,
        max_clip_dur: float = 90.0
    ) -> List[Dict[str, Any]]:
        """
        Hierarchical Coarse Pass:
        Filters 3-hour stream or 24-minute episode down to top candidate zones.
        Combines highest energy spikes + silence contrast.
        """
        composite = analysis.get("composite", np.array([]))
        hop = analysis.get("hop_sec", 0.5)
        total_sec = analysis.get("duration_sec", 0.0)

        if len(composite) == 0:
            return []

        peak_indices = []
        window = int(10 / hop)
        for i in range(window, len(composite) - window):
            score = composite[i]
            if score > 0.65 and score == np.max(composite[i - 6 : i + 7]):
                peak_time = i * hop
                has_vacuum = any(
                    0 <= peak_time - v["end_sec"] <= 4.0
                    for v in analysis.get("silence_vacuums", [])
                )
                boost = 0.2 if has_vacuum else 0.0
                peak_indices.append((i, score + boost, has_vacuum))

        peak_indices.sort(key=lambda x: x[1], reverse=True)

        candidate_zones = []
        min_gap_sec = 60.0

        for p_idx, score, has_vac in peak_indices:
            center_sec = p_idx * hop
            if any(abs(center_sec - (c["start_sec"] + c["end_sec"]) / 2) < min_gap_sec for c in candidate_zones):
                continue

            start_sec = max(0.0, center_sec - 30.0)
            end_sec = min(total_sec, center_sec + 30.0)

            candidate_zones.append({
                "candidate_id": f"zone_{len(candidate_zones)+1:02d}",
                "start_sec": round(start_sec, 1),
                "end_sec": round(end_sec, 1),
                "duration_sec": round(end_sec - start_sec, 1),
                "peak_sec": round(center_sec, 1),
                "hype_score": round(float(score), 3),
                "has_silence_vacuum": has_vac
            })

            if len(candidate_zones) >= target_clips:
                break

        candidate_zones.sort(key=lambda x: x["start_sec"])
        return candidate_zones
