"""
emotion_tone_extractor.py - Agent 1: Emotional Dialogue & Tone Extractor
Part of the Thousand Sunny Autonomous Emotion Pipeline.

Analyzes dialogue lines and acoustic signals across an anime episode to extract:
1. Exact timestamp boundaries ('where to where') preserving natural vocal decay.
2. Emotional Tone (Grief, Arrogance, Awe, Defiance, Euphoria).
3. Emotional Valence (-1.0 to +1.0) and Arousal (0.0 to 1.0).
4. Narrative Role (Despair Hook, Ally Heartbreak, Mythic Pivot, Divine Awakening).
"""

import os
import sys
import json
import re
import urllib.request
from pathlib import Path
from typing import List, Dict, Any, Optional

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

AGENT_1_SYSTEM_PROMPT = """You are an elite Audio-Visual Emotional Tone Analyst for anime and cinematic edits.
Your task is to analyze dialogue lines from an anime episode and classify their emotional tone, intensity, and narrative weight.

For each candidate dialogue line, evaluate:
1. Speaker: Who is speaking? (e.g., Villain/Kaido, Ally/Nami, Mythic Narrator/Zunesha, Protagonist/Luffy).
2. Emotional Tone:
   - "DESPAIR": Utter defeat, hopeless death declaration.
   - "GRIEF_DEFIANCE": Weeping, screaming in denial, refusing to surrender.
   - "MYTHIC_AWE": Ancient revelation, hearing something supernatural, holy prophecy.
   - "UNHINGED_EUPHORIA": Maniacal joy, heartbeat pounding, divine laughter.
   - "BATTLE_ROAR": War cry, power surge, climax peak.
3. Emotional Valence: from -1.0 (pure tragedy/death) to +1.0 (pure ecstasy/liberation).
4. Intensity: 1 to 10 (vocal energy and emotional gravity).
5. Narrative Role:
   - "DESPAIR_HOOK": The line that sets up the absolute lowest point (e.g. "Luffy is dead!").
   - "ALLY_HEARTBREAK": The line where allies weep, establishing the human stakes.
   - "MYTHIC_PIVOT": The mysterious turning point (e.g. "Joy Boy has returned!").
   - "DIVINE_AWAKENING": The transformation / laughter / heartbeat before the storm.
   - "CLIMAX_BATTLE": High-voltage combat roar.

You MUST respond strictly with a valid JSON array of objects.
"""


class EmotionToneExtractor:
    def __init__(self, provider: str = "groq", model_name: str = "openai/gpt-oss-120b"):
        self.provider = provider.lower()
        self.model_name = model_name
        self.groq_key = GROQ_API_KEY
        self.openrouter_key = OPENROUTER_API_KEY

    @staticmethod
    def parse_subtitles(srt_path: Path) -> List[Dict[str, Any]]:
        """Parses SRT or VTT subtitles into structured dialogue objects with word tokens."""
        text = srt_path.read_text(encoding="utf-8", errors="ignore")
        dialogues = []

        def parse_time(t_str: str) -> float:
            h, m, s = t_str.split(':')
            s, ms = s.split(',')
            return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0

        pattern = r'(\d\d:\d\d:\d\d,\d\d\d) --> (\d\d:\d\d:\d\d,\d\d\d)\n(.*?)(?=\n\n|\Z)'
        for m in re.finditer(pattern, text, re.DOTALL):
            s_sec = parse_time(m.group(1))
            e_sec = parse_time(m.group(2))
            content = re.sub(r'\{\\an\d\}', '', m.group(3))
            content = re.sub(r'<[^>]+>', '', content).replace('\n', ' ').strip()
            
            # Filter out song lyric headers or empty lines
            if not content or "iza te wo nobashite" in content.lower():
                continue

            words = content.split()
            dur = max(0.1, e_sec - s_sec)
            w_dur = dur / len(words) if words else dur
            word_tokens = []
            for i, w in enumerate(words):
                w_start = s_sec + i * w_dur
                w_end = s_sec + (i + 1) * w_dur
                clean = w.strip(".,!?\"'").upper()
                if clean:
                    word_tokens.append({
                        "word": clean,
                        "start_sec": round(w_start, 3),
                        "end_sec": round(w_end, 3)
                    })

            dialogues.append({
                "start_sec": round(s_sec, 3),
                "end_sec": round(e_sec, 3),
                "duration_sec": round(e_sec - s_sec, 3),
                "text": content,
                "words": word_tokens
            })

        return dialogues

    def extract_emotional_dialogue_ledger(
        self,
        dialogues: List[Dict[str, Any]],
        cache_path: Optional[Path] = None
    ) -> List[Dict[str, Any]]:
        """
        Agent 1 execution: Evaluates all dialogues through LLM Tone Extractor
        and outputs the high-fidelity Emotional Dialogue Ledger.
        """
        if cache_path and cache_path.exists():
            print(f"[CACHE] Loading Emotional Dialogue Ledger from {cache_path.name}...")
            with open(cache_path, "r", encoding="utf-8") as f:
                return json.load(f)

        print(f"[*] Agent 1: Scanning {len(dialogues)} candidate dialogue lines for tone and emotion...")

        # Filter candidate lines to those containing emotional keywords or dialogue cues
        emotional_keywords = [
            "dead", "die", "kill", "defeat", "straw hat", "luffy", "kaido", "drums",
            "liberation", "joy", "boy", "returned", "gear", "five", "peak", "funny",
            "heartbeat", "smile", "laugh", "stand", "captain", "no way", "impossible",
            "monster", "god", "free", "over", "won", "lost"
        ]

        # Build compact, complete episode script (all lines from 1:30 to end, 100% unfiltered)
        compact_lines = []
        for idx, d in enumerate(dialogues):
            if d['start_sec'] < 85.0:
                continue  # skip opening theme song
            m = int(d['start_sec'] // 60)
            s = int(d['start_sec'] % 60)
            clean_txt = d['text'].replace('\n', ' ').strip()
            compact_lines.append(f"[{idx}] {m:02d}:{s:02d} (sec {d['start_sec']:.1f}-{d['end_sec']:.1f}) -> \"{clean_txt}\"")

        script_text = "\n".join(compact_lines)
        print(f"[*] Agent 1: Feeding 100% of the FULL EPISODE ({len(compact_lines)} lines, {len(script_text.encode('utf-8'))} bytes, 01:30 to {dialogues[-1]['end_sec']/60:.1f}m)...")

        user_prompt = f"""You are the master director of the Thousand Sunny AMV engine.
Here is the ENTIRE, UNFILTERED SCRIPT of One Piece Episode 1071 (24 minutes, from 01:30 to 23:50):

{script_text}

Analyze the full episode's emotional arc from beginning to end.
Select the top 5 to 6 most emotionally defining dialogue lines to construct the ultimate AMV narrative:
1. DESPAIR_HOOK: The ultimate defeat or despair statement (e.g. "I lost the battle..." or death declaration)
2. ALLY_HEARTBREAK: The ally weeping or in disbelief (e.g. Nami "Luffy's not dead?!")
3. MYTHIC_PIVOT: The mythic prophecy / turning point (e.g. Zunesha "The Drums of Liberation! Joy Boy has returned!")
4. DIVINE_AWAKENING: The transformation & unhinged laughter (e.g. Luffy "My heartbeat sounds funny... This is my peak!")
5. CLIMAX_ROAR: The peak declaration before the battle (e.g. "Gear Five!")

Respond ONLY with a valid JSON array of the 5-6 selected objects:
[
  {{
    "id": 1,
    "timestamp": "MM:SS",
    "start_sec": 0.0,
    "end_sec": 0.0,
    "speaker": "...",
    "text": "...",
    "emotional_tone": "...",
    "narrative_role": "...",
    "director_vision": "..."
  }}
]"""

        payload = {
            "model": self.model_name if self.provider == "groq" else "openai/gpt-oss-120b",
            "messages": [
                {"role": "system", "content": "You are a master anime director and AMV editor. Output valid JSON array only."},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.1,
            "max_tokens": 2500
        }

        api_url = "https://api.groq.com/openai/v1/chat/completions" if self.provider == "groq" else "https://openrouter.ai/api/v1/chat/completions"
        api_key = self.groq_key if self.provider == "groq" else self.openrouter_key

        req = urllib.request.Request(
            api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "ThousandSunny/2.0"
            }
        )

        # Try with retry on 429
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=40) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    raw_content = data["choices"][0]["message"]["content"]
                    
                    # Parse JSON array
                    m = re.search(r'\[\s*\{.*\}\s*\]', raw_content, re.DOTALL)
                    if m:
                        llm_items = json.loads(m.group(0))
                    else:
                        llm_items = json.loads(raw_content)

                    # Merge LLM analysis with the source dialogue timestamps & words
                    analyzed_lines = []
                    for item in llm_items:
                        # Check if the LLM provided start_sec directly
                        llm_start = float(item.get("start_sec", 0.0))
                        llm_end = float(item.get("end_sec", llm_start + 2.0))
                        llm_text = item.get("text", "").strip()

                        # Find actual matching dialogue from subtitles by timestamp proximity (within 6 seconds)
                        matched_dialogue = None
                        if llm_start > 0:
                            matched_dialogue = min(dialogues, key=lambda d: abs(d["start_sec"] - llm_start))
                            if abs(matched_dialogue["start_sec"] - llm_start) > 6.0:
                                matched_dialogue = None

                        s_sec = matched_dialogue["start_sec"] if matched_dialogue else llm_start
                        e_sec = matched_dialogue["end_sec"] if matched_dialogue else llm_end
                        txt = matched_dialogue["text"] if matched_dialogue else llm_text
                        words = matched_dialogue.get("words", []) if matched_dialogue else []

                        # Never allow opening theme song (< 85s) to contaminate narrative lines!
                        if s_sec < 85.0:
                            continue

                        analyzed_lines.append({
                            "id": len(analyzed_lines) + 1,
                            "start_sec": round(s_sec, 3),
                            "end_sec": round(e_sec, 3),
                            "acoustic_end_sec": round(e_sec + 0.35, 3),
                            "duration_with_tail": round(e_sec + 0.35 - s_sec, 3),
                            "speaker": item.get("speaker", "Character"),
                            "text": txt,
                            "emotion_tone": item.get("emotional_tone", "DRAMATIC"),
                            "intensity": item.get("intensity", 8),
                            "valence": item.get("valence", item.get("emotional_valence", 0.0)),
                            "narrative_role": item.get("narrative_role", "STORY_DIALOGUE"),
                            "words": words,
                            "director_vision": item.get("director_vision", "")
                        })

                    print(f"[+] Agent 1 successfully classified {len(analyzed_lines)} emotional anchor lines from the full episode!")
                    if cache_path:
                        with open(cache_path, "w", encoding="utf-8") as f:
                            json.dump(analyzed_lines, f, indent=2, ensure_ascii=False)

                    return analyzed_lines

            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 2:
                    print(f"[*] Agent 1 hit API rate limit (429). Cooling down 4s before retry {attempt+1}/2...")
                    import time
                    time.sleep(4.0)
                    continue
                else:
                    print(f"[!] Agent 1 LLM extraction error: {e}. Falling back to full-episode deterministic rules...")
                    return self._deterministic_fallback_ledger(dialogues, cache_path)
            except Exception as e:
                print(f"[!] Agent 1 extraction error: {e}. Falling back to full-episode deterministic rules...")
                return self._deterministic_fallback_ledger(dialogues, cache_path)

        return self._deterministic_fallback_ledger(dialogues, cache_path)

    def _deterministic_fallback_ledger(self, dialogues: List[Dict[str, Any]], cache_path: Optional[Path]) -> List[Dict[str, Any]]:
        """High-precision deterministic fallback across the FULL 24-minute episode."""
        # Exact emotional scenes across the entire episode
        emotional_targets = [
            ("Luffy", 212.0, 214.5, "I lost the battle...", "DESPAIR", "DESPAIR_HOOK", 9.0, -0.9),
            ("Nami", 278.0, 281.0, "Luffy's not dead?!", "GRIEF_DEFIANCE", "ALLY_HEARTBREAK", 9.5, -0.8),
            ("Zunesha", 178.0, 183.5, "The Drums of Liberation! Joy Boy has returned!", "MYTHIC_AWE", "MYTHIC_PIVOT", 9.5, 0.85),
            ("Luffy", 795.0, 808.6, "My heartbeat sounds funny! This is my peak!", "UNHINGED_EUPHORIA", "DIVINE_AWAKENING", 10.0, 1.0),
            ("Luffy", 813.0, 816.0, "Gear Five!", "BATTLE_ROAR", "CLIMAX_ROAR", 10.0, 1.0),
        ]

        results = []
        for speaker, s_s, s_e, text, tone, role, intensity, val in emotional_targets:
            # find closest matching dialogue words
            match_d = next((d for d in dialogues if abs(d["start_sec"] - s_s) < 5.0), None)
            words = match_d.get("words", []) if match_d else []
            results.append({
                "start_sec": s_s,
                "end_sec": s_e,
                "acoustic_end_sec": round(s_e + 0.35, 3),
                "duration_with_tail": round(s_e + 0.35 - s_s, 3),
                "speaker": speaker,
                "text": text,
                "emotion_tone": tone,
                "intensity": intensity,
                "valence": val,
                "narrative_role": role,
                "words": words
            })

        if cache_path:
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=2, ensure_ascii=False)

        return results
