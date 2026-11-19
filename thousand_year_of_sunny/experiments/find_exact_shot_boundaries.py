import json
import subprocess
from pathlib import Path

# Load whisper words with per-word start and end times
tokens_path = Path("thousand_sunny/cache/scene_tokens_1015.json")
with open(tokens_path, "r", encoding="utf-8") as f:
    tokens = json.load(f)

print("=== SCENE TOKENS KEYS ===")
print(tokens.keys())

for k in tokens.keys():
    words = tokens[k]
    full_sentence = " ".join([w["word"] for w in words])
    start = words[0]["start_sec"]
    end = words[-1]["end_sec"]
    print(f"\n[{k}] ({start:.2f}s -> {end:.2f}s): {full_sentence}")

# Now let's check onepiece_1015_dialogues for exact boundaries of:
# 1. Kaido Dare ("Where's that bravado... I dare you. Say it to our faces.")
# 2. The Cold Walk (Visual start and end)
# 3. Kin'emon tears and Luffy promise
# 4. Kaido's roar "You ignoring me?!"
# 5. Red Roc windup (from Gomu Gomu no... to impact)
# 6. "I am Monkey D. Luffy, the man who will surpass you... And I'm gonna be King of the Pirates!"
dialogues = json.load(open('thousand_sunny/cache/onepiece_1015_dialogues.json', encoding='utf-8'))

print("\n=== EXACT CANDIDATE WORDS IN 1015 ===")
for d in dialogues:
    txt = d["text"].lower()
    if any(kw in txt for kw in ["bravado", "faces", "dare", "ignoring", "stupid", "friend", "surpass", "pirates", "weight", "deliver"]):
        print(f"[{d['start_sec']:.2f}s - {d['end_sec']:.2f}s] {d['text']}")
        if "words" in d:
            for w in d["words"][:3]:
                print(f"    first word: {w['word']} ({w['start_sec']:.2f}s - {w['end_sec']:.2f}s)")
            for w in d["words"][-2:]:
                print(f"    last word: {w['word']} ({w['start_sec']:.2f}s - {w['end_sec']:.2f}s)")

