"""
consult_ai_directors.py - Queries Groq and OpenRouter with the Full Episode Event Hybrid Ledger.
Prompt strictly implements the user's 4 Organic Emotional Principles and Midtro Awareness.
"""

import os
import sys
import json
import time
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

SYSTEM_PROMPT = """You are an award-winning human film director and viral AMV editor.
Your job is to define the exact natural boundaries (start_sec to end_sec) for a viral short.

Follow these 4 Organic Emotional Principles:
1. Phase 1 (Hook): Snap start_sec to the exact first word of the opening thought. NEVER cut in the middle of a sentence.
2. Phase 2 (Elevation): Allow the tension, confusion, or mounting emotion to build naturally. DO NOT skip or cut anything inside the elevation.
3. Phase 3 (The Vacuum): If there is a silence drop or breath before the climax/punchline, PRESERVE IT completely.
4. Phase 4 (The Payoff): Let the climax, punchline, or laughter breathe until its natural emotional decay. Do not cut off mid-scream or mid-laugh.
5. Flexible Duration: Choose an organic duration between 25s and 59s. Do NOT force artificial round numbers. Let the scene breathe naturally.

Important Directorial Knowledge:
The middle part of the anime episode has a midtro (eyecatch / commercial break bumper). Be aware of this so you do NOT confuse commercial bumpers or mid-episode transitions with an organic emotional scene.
"""

def test_model(provider: str, model_name: str, ledger_text: str):
    print(f"\n=======================================================")
    print(f"[*] TESTING {provider.upper()}: {model_name}")
    print(f"=======================================================")
    
    user_prompt = (
        "Here is the complete Full Episode Hybrid Transcribed Ledger (fusing spoken dialogue, acoustic decibels, spectral energy flux, silence vacuums, and midtro bumper):\n\n"
        f"{ledger_text}\n\n"
        "Analyze the ENTIRE episode timeline above.\n"
        "Identify the single most viral, emotionally transcendent continuous sequence across the entire episode.\n"
        "Define its exact natural boundaries (start_sec to end_sec) following the 4 Organic Emotional Principles.\n"
        "Ensure the total duration is organic and between 25s and 59s.\n\n"
        "Respond ONLY with a valid JSON object matching this schema:\n"
        "{\n"
        '  "title": string,\n'
        '  "start_sec": float,\n'
        '  "end_sec": float,\n'
        '  "duration_sec": float,\n'
        '  "hook_first_word": string,\n'
        '  "vacuum_sec": float,\n'
        '  "payoff_start_sec": float,\n'
        '  "phase_breakdown": {\n'
        '    "phase1_hook": string,\n'
        '    "phase2_elevation": string,\n'
        '    "phase3_vacuum": string,\n'
        '    "phase4_payoff": string\n'
        '  },\n'
        '  "midtro_awareness": string,\n'
        '  "virality_score": int,\n'
        '  "director_reasoning": string\n'
        "}\n"
    )

    t0 = time.time()
    try:
        if provider == "groq":
            url = "https://api.groq.com/openai/v1/chat/completions"
            payload = {
                "model": model_name,
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                "response_format": {"type": "json_object"}
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
                }
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                dt = time.time() - t0
                content = data["choices"][0]["message"]["content"]
                result = json.loads(content)
                result["_provider"] = provider
                result["_model"] = model_name
                result["_latency_sec"] = round(dt, 2)
                return result

        elif provider == "openrouter":
            url = "https://openrouter.ai/api/v1/chat/completions"
            payload = {
                "model": model_name,
                "temperature": 0.2,
                "max_tokens": 2000,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ]
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://thousand-sunny.local",
                    "X-Title": "Thousand Sunny Director"
                }
            )
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                dt = time.time() - t0
                content = data["choices"][0]["message"]["content"]
                raw = content.strip()
                if "```json" in raw:
                    raw = raw.split("```json")[1].split("```")[0].strip()
                elif "```" in raw:
                    raw = raw.split("```")[1].split("```")[0].strip()
                result = json.loads(raw)
                result["_provider"] = provider
                result["_model"] = model_name
                result["_latency_sec"] = round(dt, 2)
                return result

    except Exception as e:
        dt = time.time() - t0
        print(f"[!] Error with {model_name} ({dt:.2f}s): {e}")
        return None

if __name__ == '__main__':
    ledger_path = Path("thousand_sunny/cache/onepiece_1071_event_hybrid_ledger.txt")
    if not ledger_path.exists():
        print("Ledger not found!")
        sys.exit(1)
        
    ledger_text = ledger_path.read_text(encoding="utf-8")
    print(f"Loaded ledger: {len(ledger_text)} chars (~{len(ledger_text)//4} tokens)")

    # 1. Groq models
    for model in ["openai/gpt-oss-120b", "llama-3.3-70b-versatile"]:
        res = test_model("groq", model, ledger_text)
        if res:
            print(f"[+] SUCCESS from Groq {model} in {res['_latency_sec']}s!")
            print(json.dumps(res, indent=2, ensure_ascii=False))
            out_file = Path(f"thousand_sunny/cache/director_{model.replace('/', '_')}.json")
            out_file.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            break

    # 2. OpenRouter models
    for model in ["nvidia/nemotron-3-ultra-550b-a55b:free", "google/gemma-4-31b-it:free", "openrouter/free"]:
        res = test_model("openrouter", model, ledger_text)
        if res:
            print(f"[+] SUCCESS from OpenRouter {model} in {res['_latency_sec']}s!")
            print(json.dumps(res, indent=2, ensure_ascii=False))
            out_file = Path(f"thousand_sunny/cache/director_{model.replace('/', '_').replace(':', '_')}.json")
            out_file.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            break
