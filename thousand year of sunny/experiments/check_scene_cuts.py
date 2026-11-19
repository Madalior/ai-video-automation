import subprocess
from pathlib import Path

# Use ffprobe select scene change score to find exact visual scene cut timestamps
def get_scene_cuts(start_s, duration_s, threshold=0.25):
    cmd = [
        "ffmpeg", "-ss", str(start_s), "-t", str(duration_s),
        "-i", "input/onepiece_1015.mp4",
        "-filter_complex", f"select='gt(scene,{threshold})',metadata=print:file=thousand_sunny/cache/scenes.txt",
        "-f", "null", "-"
    ]
    subprocess.run(cmd, stderr=subprocess.DEVNULL)
    
    cuts = []
    if Path("thousand_sunny/cache/scenes.txt").exists():
        with open("thousand_sunny/cache/scenes.txt") as f:
            for line in f:
                if "pts_time:" in line:
                    t = float(line.split("pts_time:")[1].strip())
                    cuts.append(round(start_s + t, 3))
    return cuts

print("Scene cuts in Rooftop faceoff (1135 - 1165):")
print(get_scene_cuts(1135, 30, threshold=0.25))

print("Scene cuts in Kin'emon (1200 - 1235):")
print(get_scene_cuts(1200, 35, threshold=0.25))

print("Scene cuts in Red Roc (1335 - 1380):")
print(get_scene_cuts(1335, 45, threshold=0.25))

