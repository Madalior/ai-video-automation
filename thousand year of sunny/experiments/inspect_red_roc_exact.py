import json
import subprocess
from pathlib import Path

# Check scenes and dialogue between 1335 and 1365
dialogues = json.load(open('thousand_sunny/cache/onepiece_1015_dialogues.json', encoding='utf-8'))

for d in dialogues:
    if 1335 <= d["start_sec"] <= 1365:
        print(f"Dialogue: [{d['start_sec']:.2f}s - {d['end_sec']:.2f}s] {d['text']}")

# Get scene cuts between 1338 and 1365
cmd = [
    "ffprobe", "-show_frames",
    "-select_streams", "v",
    "-read_intervals", "1338%1365",
    "-show_entries", "frame=pts_time,pict_type",
    "-f", "lavfi",
    "-i", "movie=input/onepiece_1015.mp4,select=gt(scene\\,0.3)",
    "-of", "json"
]
res = subprocess.run(cmd, capture_output=True, text=True)
data = json.loads(res.stdout)
cuts = [float(f["pts_time"]) for f in data.get("frames", [])]
print(f"\nScene cuts between 1338s and 1365s: {cuts}")

