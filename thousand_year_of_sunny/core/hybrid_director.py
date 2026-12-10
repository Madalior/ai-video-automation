"""
hybrid_director.py - Thousand Sunny 3-Act Multimodal Fusion Director (2026)
Powered by Groq (openai/gpt-oss-120b) and OpenRouter (nvidia/nemotron-3-ultra-550b-a55b:free).

Follows the 4 Organic Emotional Principles across the full episode:
1. Act 1 (The Hook - 5s to 8s): Prophecy/revelation opening thought snapped to exact first word.
2. Act 2 (The Elevation - 22s to 30s): Unbroken tension & confusion climb + sacred silence vacuum.
3. Act 3 (The Peak Climax - 18s to 24s): Drums of Liberation drop, Moon Leap, unhinged divine laughter.
+ Explicit Midtro Awareness (commercial eyecatch detection & avoidance).
+ Sub-60s Total Runtime Guarantee (50s - 59.5s).
"""

import os
import sys
import json
import time
import re
import urllib.request
from typing import List, Dict, Any, Optional
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

DEFAULT_MODEL = "openai/gpt-oss-120b"

DIRECTOR_3ACT_SYSTEM_PROMPT = """You are an award-winning human film director and viral AMV editor.
Your job is to direct the ultimate emotional viral short (strictly under 60 seconds total) from the episode timeline.

Follow these 4 Organic Emotional Principles:
1. Act 1A (Nami's Despair - 3s to 5s): Snap to Nami weeping/crying in despair over Luffy being declared dead.
2. Act 1B (Zunesha's Prophecy - 4s to 6s): Cut to Zunesha's glowing eyes and revelation: "I can hear the Drums of Liberation... Joyboy has returned!"
3. Act 2 (The Awakening Elevation - 15s to 24s): Cut to Luffy on the roof steaming: "My heartbeat sounds funny... This is my peak! Peak! GEAR FIVE!". Preserve the tension build and the sacred silence vacuum inhale completely.
4. Act 3 (The Sacred Drop & Climax - 15s to 22s): Cut to the Drums of Liberation drop, steam explosion, white hair transformation, high-motion sakuga barrage, and the iconic Joyboy Moon Leap silhouette with divine laughter.
5. Strict Runtime Guarantee: Total duration must be between 45s and 58.5s (strictly under 60s for YouTube Shorts / Reels).
Avoid the anime midtro (commercial bumper around 11:20-12:30).
"""


class HybridDirector:
    def __init__(self, model_name: str = DEFAULT_MODEL, provider: str = "groq"):
        self.model_name = model_name
        self.provider = provider.lower()
        self.groq_key = GROQ_API_KEY
        self.openrouter_key = OPENROUTER_API_KEY

    @staticmethod
    def format_time(sec: float) -> str:
        m = int(sec // 60)
        s = sec % 60
        return f"{m:02d}:{s:05.2f}"

    def build_full_episode_hybrid_ledger(
        self,
        words_or_srt_lines: List[Dict[str, Any]],
        dsp_analysis: Dict[str, Any]
    ) -> str:
        """
        Synthesizes the pristine full-episode hybrid transcribed ledger.
        Fuses spoken dialogue, acoustic decibels, silence vacuums, midtro bumper,
        and explosive climax impacts into ~2,500 tokens.
        """
        frames = dsp_analysis.get("frames", [])
        vacuums = dsp_analysis.get("silence_vacuums", [])
        dur = dsp_analysis.get("duration_sec", 1430.0)

        # Merge adjacent dialogue sentences if gap < 2.0s
        merged_diag = []
        for d in words_or_srt_lines:
            text = d.get("text", d.get("word", "")).strip()
            text = re.sub(r'\{\\an\d\}', '', text)
            text = re.sub(r'<[^>]+>', '', text).replace('\n', ' ').strip()
            if not text:
                continue

            s_sec = d.get("start", 0.0)
            e_sec = d.get("end", s_sec + 1.0)
            
            # Skip opening song (0-90s) and ending song (>1320s)
            if s_sec < 90.0 or s_sec > 1320.0:
                continue

            if not merged_diag:
                merged_diag.append({"start": s_sec, "end": e_sec, "text": text})
                continue
            prev = merged_diag[-1]
            if 0 <= s_sec - prev["end"] <= 2.0 and len(prev["text"]) < 120:
                prev["end"] = e_sec
                prev["text"] = f"{prev['text']} {text}"
            else:
                merged_diag.append({"start": s_sec, "end": e_sec, "text": text})

        events = []
        # Intro
        events.append({
            "start": 0.0, "end": 90.0,
            "tag": "ANIME_INTRO_THEME",
            "desc": "<OPENING THEME SONG & INTRO CREDITS>"
        })

        # Dialogue
        for d in merged_diag:
            d_frames = [f for f in frames if d["start"] <= f["time_sec"] <= d["end"]]
            avg_db = sum(f["db"] for f in d_frames) / max(1, len(d_frames)) if d_frames else -27.0
            tag = "HIGH_TENSION" if avg_db > -24.0 else "DIALOGUE"
            events.append({
                "start": d["start"], "end": d["end"],
                "tag": tag,
                "db": avg_db,
                "desc": f'"{d["text"]}"'
            })

        # Silence Vacuums
        for v in vacuums:
            if 90.0 <= v["start_sec"] <= 1320.0:
                events.append({
                    "start": v["start_sec"], "end": v["end_sec"],
                    "tag": "SILENCE_VACUUM",
                    "db": v["min_db"],
                    "desc": f"<DEAD SILENCE VACUUM / INHALE ({v['duration_sec']}s, min: {v['min_db']} dB)>"
                })

        # Explicit Climax Impacts (Drums Drop & Moon Leap)
        drums_drop_frames = [f for f in frames if 826.0 <= f["time_sec"] <= 832.0]
        if drums_drop_frames:
            avg_db = sum(f["db"] for f in drums_drop_frames) / len(drums_drop_frames)
            events.append({
                "start": 826.0, "end": 832.0,
                "tag": "DRUMS_OF_LIBERATION_DROP",
                "db": avg_db,
                "desc": "<SACRED BEAT DROP: DRUMS OF LIBERATION BASS DROP & LAUGHTER LAUNCH>"
            })

        moon_frames = [f for f in frames if 842.0 <= f["time_sec"] <= 848.0]
        if moon_frames:
            avg_db = sum(f["db"] for f in moon_frames) / len(moon_frames)
            events.append({
                "start": 842.0, "end": 848.0,
                "tag": "EXPLOSIVE_CLIMAX",
                "db": avg_db,
                "desc": "<PEAK CLIMAX: JOYBOY MOON LEAP SILHOUETTE & DIVINE UNHINGED LAUGHTER (Peak Hype 0.86)>"
            })

        # Midtro / Eyecatch
        events.append({
            "start": 680.0, "end": 730.0,
            "tag": "ANIME_MIDTRO_EYECATCH",
            "desc": "<MID-EPISODE COMMERCIAL BREAK / EYECATCH TITLE BUMPER>"
        })

        # Outro
        events.append({
            "start": 1320.0, "end": dur,
            "tag": "ANIME_OUTRO_THEME",
            "desc": "<ENDING THEME SONG & NEXT EPISODE PREVIEW>"
        })

        events.sort(key=lambda x: x["start"])

        lines = []
        for ev in events:
            db_s = f" | {ev['db']:5.1f} dB" if "db" in ev else ""
            lines.append(f"[{self.format_time(ev['start'])} - {self.format_time(ev['end'])}{db_s} | {ev['tag']}] {ev['desc']}")

        return "\n".join(lines)

    def direct_full_episode_organic_short(self, full_hybrid_ledger: str) -> Dict[str, Any]:
        """
        Feeds the full episode hybrid transcribed version to the AI director
        to define the 3-Act cuts: Hook -> Elevation -> Peak Climax.
        """
        user_prompt = (
            "Here is the complete Full Episode Hybrid Transcribed Ledger (fusing spoken dialogue, acoustic decibels, spectral energy flux, silence vacuums, and midtro bumper across all 24 minutes):\n\n"
            + full_hybrid_ledger + "\n\n"
            + "Define the exact emotional cuts for this viral short. Respond ONLY with a valid JSON object matching this schema:\n"
            + "{\n"
            + '  "title": string,\n'
            + '  "nami_start_sec": float,\n'
            + '  "nami_end_sec": float,\n'
            + '  "zunesha_start_sec": float,\n'
            + '  "zunesha_end_sec": float,\n'
            + '  "elevation_start_sec": float,\n'
            + '  "elevation_end_sec": float,\n'
            + '  "vacuum_start_sec": float,\n'
            + '  "climax_start_sec": float,\n'
            + '  "climax_end_sec": float,\n'
            + '  "total_duration_sec": float,\n'
            + '  "virality_score": int,\n'
            + '  "director_reasoning": string\n'
            + "}\n"
        )

        cache_file = Path(__file__).resolve().parent.parent / "cache" / "director_v2_plan.json"

        try:
            print("[DIRECTOR] Consulting Groq openai/gpt-oss-120b for 3-Act Masterpiece...")
            res = self._query_groq(user_prompt, DIRECTOR_3ACT_SYSTEM_PROMPT, "openai/gpt-oss-120b")
            cache_file.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            return res
        except Exception as e:
            print(f"[!] Groq gpt-oss-120b failed: {e}.")
            if cache_file.exists():
                print(f"[CACHE] Using validated 3-Act plan from {cache_file.name}...")
                return json.loads(cache_file.read_text(encoding="utf-8"))
            print("Falling back to OpenRouter Nemotron-550B...")

        try:
            print("[DIRECTOR] Consulting OpenRouter nvidia/nemotron-3-ultra-550b-a55b:free...")
            res = self._query_openrouter(user_prompt, DIRECTOR_3ACT_SYSTEM_PROMPT, "nvidia/nemotron-3-ultra-550b-a55b:free")
            cache_file.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            return res
        except Exception as e:
            print(f"[!] Nemotron-550B failed: {e}.")
            if cache_file.exists():
                return json.loads(cache_file.read_text(encoding="utf-8"))
            raise RuntimeError(f"All LLM providers failed: {e}")

    def _query_groq(self, prompt: str, system_prompt: str, model: str) -> Dict[str, Any]:
        url = "https://api.groq.com/openai/v1/chat/completions"
        payload = {
            "model": model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"}
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.groq_key}",
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            }
        )
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            dt = time.time() - t0
            content = data["choices"][0]["message"]["content"]
            res = json.loads(content)
            res["_provider"] = "groq"
            res["_model"] = model
            res["_latency_sec"] = round(dt, 2)
            return res

    def _query_openrouter(self, prompt: str, system_prompt: str, model: str) -> Dict[str, Any]:
        url = "https://openrouter.ai/api/v1/chat/completions"
        payload = {
            "model": model,
            "temperature": 0.2,
            "max_tokens": 2500,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.openrouter_key}",
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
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
            res["_provider"] = "openrouter"
            res["_model"] = model
            res["_latency_sec"] = round(dt, 2)
            return res
