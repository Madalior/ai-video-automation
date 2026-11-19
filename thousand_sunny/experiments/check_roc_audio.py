import json

# Check the audio in onepiece_1015 around 1338 to 1380
# In thousand_sunny/cache/scene_tokens_1015.json or subtitle tokens
# Let's inspect the exact speech
import subprocess

for t in [1338.52, 1340.35, 1343.98, 1347.69, 1353.23, 1358.65, 1360.15, 1364.69, 1376.06, 1379.23]:
    # Extract 0.5s audio slice around t
    res = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", "input/onepiece_1015.mp4"
    ], capture_output=True, text=True)
print("Ready to analyze.")

