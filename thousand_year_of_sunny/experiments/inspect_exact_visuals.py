import subprocess
from pathlib import Path

out_dir = Path("thousand_sunny/cache/walk_inspection")
out_dir.mkdir(parents=True, exist_ok=True)

# Inspect 1140 to 1190 in steps of 2s
for t in range(1140, 1195, 2):
    out = out_dir / f"frame_{t}.jpg"
    if not out.exists():
        cmd = ["ffmpeg", "-y", "-ss", str(t), "-i", "input/onepiece_1015.mp4", "-vframes", "1", "-q:v", "2", str(out)]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

# Inspect Red Roc 1335 to 1365 in steps of 2s
out_roc = Path("thousand_sunny/cache/roc_inspection")
out_roc.mkdir(parents=True, exist_ok=True)
for t in range(1335, 1365, 2):
    out = out_roc / f"frame_{t}.jpg"
    if not out.exists():
        cmd = ["ffmpeg", "-y", "-ss", str(t), "-i", "input/onepiece_1015.mp4", "-vframes", "1", "-q:v", "2", str(out)]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

print("Frames extracted.")

