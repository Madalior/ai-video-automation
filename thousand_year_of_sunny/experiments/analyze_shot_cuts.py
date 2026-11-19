import json
from pathlib import Path

dialogues = json.load(open('thousand_sunny/cache/onepiece_1015_dialogues.json', encoding='utf-8'))

shot_intervals = [
    ("Shot 1: Kaido Dare", 1132.7, 1143.4),
    ("Shot 2: Cold Walk", 1144.0, 1160.0),
    ("Shot 3: Kin'emon Promise", 1206.5, 1223.5),
    ("Shot 4: Kaido Roar", 1228.8, 1231.3),
    ("Shot 5: Red Roc", 1349.5, 1361.0),
    ("Shot 6: Pirate King", 1368.5, 1379.0),
]

print("=== CHECKING DIALOGUES OVERLAPPING / TRUNCATED BY OUR CUTS ===")
for name, s, e in shot_intervals:
    print(f"\n--- {name} [{s:.2f}s - {e:.2f}s] ---")
    overlapping = [d for d in dialogues if not (d["end_sec"] <= s or d["start_sec"] >= e)]
    for d in overlapping:
        status = "FULL"
        if d["start_sec"] < s:
            status = f"HEAD_TRUNCATED (started at {d['start_sec']:.2f}s)"
        elif d["end_sec"] > e:
            status = f"TAIL_TRUNCATED (ends at {d['end_sec']:.2f}s)"
        print(f"  [{status}] ({d['start_sec']:.2f}s - {d['end_sec']:.2f}s): {d['text']}")

