import json

dialogues = json.load(open('thousand_sunny/cache/onepiece_1015_dialogues.json', encoding='utf-8'))
for d in dialogues:
    if 1130 <= d['start_sec'] <= 1385:
        print(f"[{d['start_sec']:.1f}s - {d['end_sec']:.1f}s] ({d['duration_sec']:.1f}s) {d['text']}")

