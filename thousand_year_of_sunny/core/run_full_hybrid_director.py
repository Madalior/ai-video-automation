"""
run_full_hybrid_director.py - Full Episode Hybrid Transcribed Director
Feeds the complete episode hybrid transcribed version (dialogue + acoustics + midtro) to top AI models.
Adheres strictly to the user's 4 Organic Emotional Principles and midtro awareness.
"""

import os
import sys
import json
import time
import re
import urllib.request
from pathlib import Path
from typing import List, Dict, Any, Tuple

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from thousand_sunny.core.acoustic_dsp import AcousticDSP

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

def format_time(sec: float) -> str:
    m = int(sec // 60)
    s = sec % 60
    return f"{m:02d}:{s:05.2f}"

def build_full_hybrid_ledger(
    audio_path: str,
    srt_path: str,
    step_sec: float = 2.5
) -> str:
    dsp = AcousticDSP()
    analysis = dsp.analyze_audio(audio_path)
    frames = analysis['frames']
    vacuums = analysis['silence_vacuums']
    dur = analysis['duration_sec']

    # Load SRT dialogue
    srt_text = Path(srt_path).read_text(encoding='utf-8', errors='ignore')
    dialogue_blocks = []
    for m in re.finditer(r'(\d\d:\d\d:\d\d,\d\d\d) --> (\d\d:\d\d:\d\d,\d\d\d)\n(.*?)(?=\n\n|\Z)', srt_text, re.DOTALL):
        def p_t(t_str):
            h, mi, s = t_str.split(':')
            s, ms = s.split(',')
            return int(h)*3600 + int(mi)*60 + int(s) + int(ms)/1000.0
        s_sec = p_t(m.group(1))
        e_sec = p_t(m.group(2))
        c_text = re.sub(r'<[^>]+>', '', m.group(3)).replace('\n', ' ').strip()
        if c_text:
            dialogue_blocks.append({'start': s_sec, 'end': e_sec, 'text': c_text})

    raw_events = []
    curr = 0.0

    while curr < dur:
        w_end = min(dur, curr + step_sec)
        w_frames = [f for f in frames if curr <= f['time_sec'] < w_end]
        avg_db = sum(f['db'] for f in w_frames) / max(1, len(w_frames)) if w_frames else -30.0
        max_flux = max((f.get('flux', 0.0) for f in w_frames), default=0.0)

        in_vac = [v for v in vacuums if (curr <= v['start_sec'] < w_end) or (curr < v['end_sec'] <= w_end)]
        in_diag = [d for d in dialogue_blocks if (curr <= d['start'] < w_end) or (curr < d['end'] <= w_end) or (d['start'] <= curr and d['end'] >= w_end)]

        if in_vac:
            v = in_vac[0]
            raw_events.append({
                'start': curr, 'end': w_end, 'avg_db': avg_db,
                'tag': 'SILENCE_VACUUM',
                'desc': f"<DEAD SILENCE VACUUM / INHALE ({v['duration_sec']}s, min_db: {v['min_db']} dB)>"
            })
        elif in_diag:
            diag_text = ' // '.join(dict.fromkeys(d['text'] for d in in_diag))
            tag = "HIGH_TENSION" if avg_db > -24.0 else "DIALOGUE"
            raw_events.append({
                'start': curr, 'end': w_end, 'avg_db': avg_db,
                'tag': tag,
                'desc': f'"{diag_text}"'
            })
        else:
            if curr < 90.0:
                raw_events.append({'start': curr, 'end': w_end, 'avg_db': avg_db, 'tag': 'INTRO_THEME', 'desc': '<OPENING THEME SONG & CREDITS>'})
            elif 660.0 <= curr <= 725.0 and max_flux > 2000.0:
                raw_events.append({'start': curr, 'end': w_end, 'avg_db': avg_db, 'tag': 'ANIME_MIDTRO_EYECATCH', 'desc': '<MID-EPISODE COMMERCIAL BUMPER / EYECATCH JINGLE>'})
            elif curr > 1380.0:
                raw_events.append({'start': curr, 'end': w_end, 'avg_db': avg_db, 'tag': 'OUTRO_THEME', 'desc': '<ENDING THEME & PREVIEW>'})
            elif max_flux > 3000.0 or avg_db > -21.0:
                raw_events.append({'start': curr, 'end': w_end, 'avg_db': avg_db, 'tag': 'EXPLOSIVE_CLIMAX', 'desc': '<MASSIVE IMPACT / HIGH SPECTRAL ENERGY SPIKE (DRUMS / BASS DROP)>'})
            elif max_flux > 1200.0 or avg_db > -25.0:
                raw_events.append({'start': curr, 'end': w_end, 'avg_db': avg_db, 'tag': 'RHYTHMIC_DRUMS', 'desc': '<HEAVY RHYTHMIC SOUNDTRACK / DRUMS OF LIBERATION>'})
            elif avg_db < -35.0:
                raw_events.append({'start': curr, 'end': w_end, 'avg_db': avg_db, 'tag': 'AMBIENT_BUILD', 'desc': '<LOW AMBIENCE / TENSION BREATHE>'})
            else:
                raw_events.append({'start': curr, 'end': w_end, 'avg_db': avg_db, 'tag': 'SUSTAINED_ENERGY', 'desc': '<CONTINUOUS SOUNDTRACK / ACTION SFX>'})

        curr += step_sec

    # Run-length compress identical consecutive non-dialogue events
    compressed_events = []
    for ev in raw_events:
        if not compressed_events:
            compressed_events.append(ev)
            continue
        prev = compressed_events[-1]
        if ev['tag'] == prev['tag'] and ev['desc'] == prev['desc'] and ev['tag'] in ['INTRO_THEME', 'OUTRO_THEME', 'SUSTAINED_ENERGY', 'AMBIENT_BUILD', 'ANIME_MIDTRO_EYECATCH']:
            prev['end'] = ev['end']
            prev['avg_db'] = (prev['avg_db'] + ev['avg_db']) / 2.0
        else:
            compressed_events.append(ev)

    lines = []
    for ev in compressed_events:
        t_str = f"[{format_time(ev['start'])} - {format_time(ev['end'])} | {ev['avg_db']:5.1f} dB]"
        lines.append(f"{t_str} [{ev['tag']}] {ev['desc']}")

    return "\n".join(lines)


def query_groq_director(ledger_text: str, model: str = "openai/gpt-oss-120b") -> dict:
    url = "https://api.groq.com/openai/v1/chat/completions"
    
    user_prompt = (
        "Here is the complete Full Episode Hybrid Transcribed Ledger (fusing spoken dialogue, acoustic decibels, spectral energy flux, and silence vacuums):\n\n"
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

    payload = {
        "model": model,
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
            "User-Agent": "Mozilla/5.0"
        }
    )

    t0 = time.time()
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        dt = time.time() - t0
        res = json.loads(data["choices"][0]["message"]["content"])
        res["_latency_sec"] = round(dt, 2)
        res["_provider"] = "groq"
        res["_model"] = model
        return res

def query_nemotron_director(ledger_text: str, model: str = "nvidia/nemotron-3-ultra-550b-a55b:free") -> dict:
    url = "https://openrouter.ai/api/v1/chat/completions"
    
    user_prompt = (
        "Here is the complete Full Episode Hybrid Transcribed Ledger (fusing spoken dialogue, acoustic decibels, spectral energy flux, and silence vacuums):\n\n"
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

    payload = {
        "model": model,
        "temperature": 0.2,
        "max_tokens": 2500,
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

    t0 = time.time()
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        dt = time.time() - t0
        content = data["choices"][0]["message"]["content"]
        
        raw = content.strip()
        if "```json" in raw:
            raw = raw.split("```json")[1].split("```")[0].strip()
        elif "```" in raw:
            raw = raw.split("```")[1].split("```")[0].strip()
            
        res = json.loads(raw)
        res["_latency_sec"] = round(dt, 2)
        res["_provider"] = "openrouter"
        res["_model"] = model
        return res

if __name__ == '__main__':
    audio_path = "thousand_sunny/cache/onepiece_1071_audio.wav"
    srt_path = "cache/onepiece_1071.srt"
    
    print("[*] Generating Full Episode Hybrid Transcribed Ledger (24 minutes)...")
    ledger = build_full_hybrid_ledger(audio_path, srt_path)
    print(f"[+] Full Episode Ledger built: {len(ledger.splitlines())} lines, {len(ledger)} chars (~{len(ledger)//4} tokens)")

    # Save to file
    out_path = Path("thousand_sunny/cache/onepiece_1071_full_hybrid_ledger.txt")
    out_path.write_text(ledger, encoding="utf-8")
    print(f"[+] Saved to {out_path}")

    # Try Groq with the clean compressed ledger
    print("\n--- 1. CONSULTING GROQ OPENAI/GPT-OSS-120B (120B PARAMS) ---")
    try:
        groq_res = query_groq_director(ledger, "openai/gpt-oss-120b")
        print(f"[+] Groq response in {groq_res['_latency_sec']}s:")
        print(json.dumps(groq_res, indent=2, ensure_ascii=False))
        with open("thousand_sunny/cache/director_full_groq_120b.json", "w", encoding="utf-8") as f:
            json.dump(groq_res, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[!] Groq query failed: {e}")

    # Try Nemotron
    print("\n--- 2. CONSULTING OPENROUTER NVIDIA/NEMOTRON-3-ULTRA-550B (550B PARAMS) ---")
    try:
        nemotron_res = query_nemotron_director(ledger, "nvidia/nemotron-3-ultra-550b-a55b:free")
        print(f"[+] Nemotron response in {nemotron_res['_latency_sec']}s:")
        print(json.dumps(nemotron_res, indent=2, ensure_ascii=False))
        with open("thousand_sunny/cache/director_full_nemotron_550b.json", "w", encoding="utf-8") as f:
            json.dump(nemotron_res, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[!] Nemotron query failed: {e}")
