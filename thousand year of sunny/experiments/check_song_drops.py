import numpy as np
import subprocess
from pathlib import Path

# Extract raw audio using ffmpeg to numpy
cmd = [
    "ffmpeg", "-i", "music_library/trending/exciting/metamorphosis_full.mp3",
    "-f", "s16le", "-ac", "1", "-ar", "22050", "-"
]
proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
raw = proc.stdout.read()
audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

sr = 22050
hop = 512
frame_len = 1024

# Compute energy (RMS) per 0.1s
chunk_size = int(sr * 0.1)
energy = [np.sqrt(np.mean(audio[i:i+chunk_size]**2)) for i in range(0, len(audio) - chunk_size, chunk_size)]
t_axis = [i * 0.1 for i in range(len(energy))]

print("Highest energy peaks in Metamorphosis Full:")
peaks = sorted(zip(t_axis, energy), key=lambda x: x[1], reverse=True)[:10]
for t, e in peaks:
    print(f"  Time: {t:.1f}s | Energy: {e:.3f}")

# Look around 10s to 30s
sub_10_30 = [(t, e) for t, e in zip(t_axis, energy) if 10 <= t <= 40]
sub_peak = max(sub_10_30, key=lambda x: x[1])
print(f"\nPrimary first drop in 10-40s range: {sub_peak[0]:.1f}s (Energy: {sub_peak[1]:.3f})")

