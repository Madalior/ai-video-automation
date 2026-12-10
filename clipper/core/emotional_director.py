"""
emotional_director.py - Open-Source AI Cinematic Emotional Director
Powered by Groq Open-Source Inference (Qwen 2.5 / GPT-OSS 120B) + Local Acoustic Signal DSP.

Evaluates:
1. Narrative dramatic stakes (Hook -> Tension -> Micro-Silence -> Climax Release)
2. Subtitle dialogue emotion & tone
3. Acoustic energy curves & tension-release peaks
Outputs optimal cut points that preserve emotional momentum.
"""

import os
import sys
import json
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = "qwen/qwen3.8-27b" # Or "openai/gpt-oss-120b"


def query_groq_director(prompt: str, model: str = GROQ_MODEL) -> str:
    """Calls Groq OpenAI-compatible API for open-source LLM inference."""
    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an elite cinematic anime director and viral AMV editor. "
                    "Your mission is to craft video edits that give viewers chills and goosebumps. "
                    "You follow the psychological formula: Hook (mythic stakes) -> Tension Build (tightening monologue) -> "
                    "Micro-Pause (breath/silence) -> Explosive Payoff (liberation/climax). "
                    "You NEVER cut a scene in the middle of an emotional sentence or right before the climax payoff."
                )
            },
            {"role": "user", "content": prompt}
        ],
        "response_format": {"type": "json_object"}
    }
    
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0"
        }
    )
    
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]


def direct_gear5_scene():
    print(f"[*] Consulting Open-Source Director ({GROQ_MODEL}) on Groq...")
    
    prompt = """
Analyze the dramatic structure for One Piece Episode 1071 (Luffy's Gear 5 Awakening).
Here are the candidate moments and acoustic data:
1. Zunesha Prophecy (136.0s - 143.0s):
   Dialogue: "Zunesha: Joyboy... has returned!"
   Mood: Legendary, mythic goosebumps, 800-year mystery revealed.
   
2. Awakening Monologue (785.0s - 816.0s):
   Dialogue:
   785.0s: "I can do everything I wanted to do!"
   790.7s: "I think I can fight a little bit more!"
   795.0s: "My heartbeat sounds funny!"
   804.1s: "This is my peak!"
   810.7s: "This is it!"
   813.4s: "Gear Five!"
   Acoustic: Escalating energy from -28 dB to -24 dB with rhythmic drum thuds.

3. The Micro-Pause (823.5s - 825.0s):
   Acoustic: Sudden silence drop to -54.3 dB. Luffy inhales, white smoke wraps his hair.

4. The Climax Payoff & Liberation Laughter (825.5s - 845.0s):
   Acoustic: Massive bass drop (-23.6 dB), Joyboy Drums of Liberation, hysterical godly laughter, jumping in front of the full moon.

Your task:
Construct the ultimate emotional short storyboard that does NOT cut off the moment.
Ensure the tension flows naturally into the release.
Return a valid JSON object with:
{
  "title": string,
  "emotional_analysis": string,
  "acts": [
    {
      "name": "ACT 1: THE PROPHECY",
      "start_sec": float,
      "end_sec": float,
      "duration_sec": float,
      "focus": string,
      "audio_mood": string
    },
    {
      "name": "ACT 2: THE AWAKENING & PINNACLE",
      "start_sec": float,
      "end_sec": float,
      "duration_sec": float,
      "focus": string,
      "audio_mood": string
    },
    {
      "name": "ACT 3: THE LIBERATION DROP",
      "start_sec": float,
      "end_sec": float,
      "duration_sec": float,
      "focus": string,
      "audio_mood": string
    }
  ],
  "beat_drop_sec": float,
  "director_notes": string
}
"""
    result_json = query_groq_director(prompt)
    plan = json.loads(result_json)
    print("\n=== OPEN-SOURCE DIRECTOR STORYBOARD PLAN ===")
    print(json.dumps(plan, indent=2))
    
    with open("cache/emotional_director_plan.json", "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)
        
    return plan


if __name__ == "__main__":
    direct_gear5_scene()

