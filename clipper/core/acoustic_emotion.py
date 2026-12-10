"""
acoustic_emotion.py - Local Open-Source Acoustic Emotion & Tension Detector
Uses signal processing (Librosa / SoundFile / NumPy) to detect:
1. RMS Energy (Sound loudness & volume pressure)
2. Spectral Flux (Explosive audio transients, screams, cymbals, bass drops)
3. Tension -> Release Curve (Low energy build -> sudden silence -> peak explosion)
4. Peak Emotional Moment Identification
"""

import sys
import json
import subprocess
from pathlib import Path
import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def analyze_audio_tension(wav_path: str, hop_sec: float = 0.5):
    """
    Analyzes an audio file and returns second-by-second emotional energy & tension scores.
    Uses ffmpeg to stream raw 16-bit PCM audio if librosa is heavy.
    """
    print(f"[*] Analyzing acoustic tension & emotional energy for {Path(wav_path).name}...")
    
    # Extract audio stats using ffprobe / ffmpeg astats filter
    # Or load raw 16kHz mono audio via ffmpeg pipe
    cmd = [
        "ffmpeg", "-i", str(wav_path),
        "-ac", "1", "-ar", "16000",
        "-f", "s16le", "-"
    ]
    
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    raw_audio = proc.stdout.read()
    proc.wait()
    
    audio_data = np.frombuffer(raw_audio, dtype=np.int16).astype(np.float32) / 32768.0
    sr = 16000
    total_sec = len(audio_data) / sr
    print(f"[+] Total audio duration: {total_sec:.1f}s (~{total_sec/60:.1f} minutes)")
    
    # Calculate RMS energy in chunks of hop_sec
    chunk_size = int(sr * hop_sec)
    num_chunks = len(audio_data) // chunk_size
    
    rms_scores = []
    flux_scores = []
    
    prev_spectrum = None
    
    for i in range(num_chunks):
        chunk = audio_data[i * chunk_size : (i + 1) * chunk_size]
        # RMS Energy
        rms = np.sqrt(np.mean(chunk**2) + 1e-12)
        rms_db = 20 * np.log10(rms + 1e-6)
        rms_scores.append(rms_db)
        
        # Fast FFT for spectral flux (sudden frequency bursts / screams / music hits)
        spectrum = np.abs(np.fft.rfft(chunk * np.hanning(len(chunk))))
        if prev_spectrum is not None:
            flux = np.sum(np.maximum(0, spectrum - prev_spectrum))
            flux_scores.append(flux)
        else:
            flux_scores.append(0.0)
        prev_spectrum = spectrum

    rms_scores = np.array(rms_scores)
    flux_scores = np.array(flux_scores)
    
    # Normalize 0.0 to 1.0
    norm_rms = (rms_scores - np.min(rms_scores)) / (np.max(rms_scores) - np.min(rms_scores) + 1e-6)
    norm_flux = (flux_scores - np.min(flux_scores)) / (np.max(flux_scores) - np.min(flux_scores) + 1e-6)
    
    # Combined Composite Tension & Hype Score: 60% loudness + 40% transient flux
    composite_energy = 0.6 * norm_rms + 0.4 * norm_flux
    
    # Find Tension -> Release peaks:
    # A peak is high composite energy (>= 0.75) preceded by a rising gradient
    peaks = []
    window = int(10 / hop_sec) # 10s smoothing
    
    for i in range(window, len(composite_energy) - window):
        sec = i * hop_sec
        score = composite_energy[i]
        
        # Check if local maximum
        if score > 0.70 and score == np.max(composite_energy[i - 4 : i + 5]):
            # Calculate tension buildup: change in energy over previous 6 seconds
            prev_energy = np.mean(composite_energy[max(0, i - int(6/hop_sec)) : i])
            tension_buildup = score - prev_energy
            
            peaks.append({
                "timestamp_sec": round(sec, 1),
                "timestamp_str": f"{int(sec//60):02d}:{int(sec%60):02d}",
                "energy_score": round(float(score), 3),
                "tension_buildup": round(float(tension_buildup), 3)
            })
            
    # Sort peaks by highest emotional hype score
    peaks.sort(key=lambda p: p["energy_score"] + p["tension_buildup"] * 0.5, reverse=True)
    
    print(f"[+] Found {len(peaks)} acoustic energy & tension peaks in the episode.")
    return peaks[:10]


if __name__ == "__main__":
    audio_path = "cache/onepiece_1071_audio.wav"
    if not Path(audio_path).exists():
        print(f"Extracting {audio_path}...")
        subprocess.run(["ffmpeg", "-y", "-i", "input/onepiece_1071.mkv", "-map", "0:a:1", "-c:a", "pcm_s16le", "-ar", "48000", audio_path], check=True)
        
    top_peaks = analyze_audio_tension(audio_path)
    print("\n=== TOP 10 EMOTIONAL ACOUSTIC PEAKS IN EPISODE 1071 ===")
    for p in top_peaks:
        print(f"Time: {p['timestamp_str']} ({p['timestamp_sec']}s) | Hype Score: {p['energy_score']} | Buildup: {p['tension_buildup']}")

