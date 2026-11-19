import subprocess
from pathlib import Path

out_dir = Path("thousand_sunny/cache/roc_cuts_preview")
out_dir.mkdir(parents=True, exist_ok=True)

cuts = [1338.52, 1340.35, 1343.98, 1347.69, 1353.23, 1358.65, 1360.15, 1364.69, 1376.06, 1379.23]
for c in cuts:
    out = out_dir / f"cut_{c:.2f}.jpg"
    cmd = ["ffmpeg", "-y", "-ss", str(c), "-i", "input/onepiece_1015.mp4", "-vframes", "1", "-q:v", "2", str(out)]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print("Extracted cut frames:", [f.name for f in out_dir.glob("*.jpg")])

