import json
from pathlib import Path

dialogues_path = Path("thousand_sunny/cache/onepiece_1015_dialogues.json")
with open(dialogues_path, "r", encoding="utf-8") as f:
    dialogues = json.load(f)

print(f"Total dialogue segments: {len(dialogues)}")
print("First segment:", dialogues[0])
print("Last segment:", dialogues[-1])

# Filter out OP (0 - 130s) and list key dialogue clusters
clusters = []
current_cluster = []
for d in dialogues:
    if d["start_sec"] < 130.0:
        continue
    if not current_cluster:
        current_cluster.append(d)
    else:
        # If gap between dialogues < 15 seconds, group into cluster
        if d["start_sec"] - current_cluster[-1]["end_sec"] < 15.0:
            current_cluster.append(d)
        else:
            clusters.append(current_cluster)
            current_cluster = [d]
if current_cluster:
    clusters.append(current_cluster)

print(f"\nDiscovered {len(clusters)} narrative clusters in the episode:")
for i, c in enumerate(clusters):
    start = c[0]["start_sec"]
    end = c[-1]["end_sec"]
    duration = end - start
    sample_text = " ".join([x["text"] for x in c])[:90]
    print(f"Cluster {i+1}: [{start/60:.2f}m - {end/60:.2f}m] ({start:.1f}s - {end:.1f}s, dur: {duration:.1f}s)")
    print(f"   Sample: {sample_text}...")

