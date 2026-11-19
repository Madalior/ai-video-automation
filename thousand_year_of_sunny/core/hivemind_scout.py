"""
hivemind_scout.py - Layer 0: Collective Human Intelligence & Broadcast Sanitizer
Part of the Thousand Sunny V2 Autonomous Cinematic Video Engine.

1. Queries AniSkip API (api.aniskip.com) for OP/ED/Eyecatch dead zones (zero tokens).
2. Synthesizes community sentiment, Sakuga highlights, and silent aura moments.
3. Outputs structured Episode DNA with invariant Whisper anchor quotes and Dialogue Sandwiches.
"""

import os
import sys
import json
import urllib.request
from pathlib import Path
from typing import Dict, Any, Optional, List
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding='utf-8')
load_dotenv(override=True)

class HivemindScout:
    def __init__(self, api_key: Optional[str] = None, model_name: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model_name = model_name or os.getenv("GEMINI_MODEL_NAME", "gemini-3-flash-preview")

    @staticmethod
    def get_aniskip_times(anime_id: int, episode_num: int, episode_length: float = 1420.0) -> List[Dict[str, Any]]:
        """Queries AniSkip API for verified OP and ED skip timestamps."""
        url = f"https://api.aniskip.com/v2/skip-times/{anime_id}/{episode_num}?types=op&types=ed&types=mixed-op&types=mixed-ed&types=recap&episodeLength={int(episode_length)}"
        req = urllib.request.Request(url, headers={'User-Agent': 'ThousandSunny/2.0'})
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                if data.get("found"):
                    results = []
                    for r in data.get("results", []):
                        interval = r.get("interval", {})
                        results.append({
                            "type": r.get("skipType", "").upper(),
                            "start_sec": float(interval.get("startTime", 0.0)),
                            "end_sec": float(interval.get("endTime", 0.0))
                        })
                    print(f"[ANISKIP] Successfully loaded {len(results)} skip zones!")
                    return results
        except Exception as e:
            print(f"[WARN] AniSkip query failed or not found ({e}). Falling back to internal heuristics.")
        return []

    def scout_episode_dna(
        self,
        anime_title: str,
        episode_num: int,
        compact_transcript_sample: str = "",
        cache_path: Optional[Path] = None
    ) -> Dict[str, Any]:
        """
        Executes Layer 0 Scout analysis using Gemini 3.5 Flash.
        Outputs the definitive Episode DNA with Whisper Anchors & Dialogue Sandwiches.
        """
        if cache_path and cache_path.exists():
            print(f"[CACHE] Loading Episode DNA from {cache_path.name}...")
            with open(cache_path, "r", encoding="utf-8") as f:
                return json.load(f)

        import google.genai as genai
        client = genai.Client(api_key=self.api_key)

        system_instruction = """You are the Universal Internet Pulse Scout for an autonomous cinematic video engine.
Your task is to analyze the cultural consensus, viral highlights, and emotional peaks for an anime episode.

Extract the top 5 to 6 culturally iconic moments.
For DIALOGUE scenes, provide 'whisper_anchor_quotes' (exact spoken lines to match local transcripts).
For SILENT scenes (e.g. cold walks, stare-downs), provide 'sandwich_bookends' (the dialogue line spoken immediately before the silence, and the dialogue line spoken immediately after).

Respond STRICTLY with a valid JSON object matching the requested schema."""

        user_prompt = f"""Target Anime: {anime_title}
Episode: {episode_num}

Episode Transcript Context Sample:
{compact_transcript_sample[:4000]}

Analyze what the global fandom considers the absolute peak, chills-inducing moments of this episode.
Classify moments into:
- DESPAIR_GRIEF
- SACRED_OATH
- SILENT_AURA (e.g. cold walks, swagger past enemies, zero words)
- QUIET_FURY
- MYTHIC_REVELATION
- ROARING_SAKUGA
- TRIUMPH_DECLARATION

Output strictly this JSON structure:
{{
  "anime": "{anime_title}",
  "episode": {episode_num},
  "cultural_thesis": "...",
  "scenes": [
    {{
      "id": 1,
      "alias": "Scene name",
      "emotion_category": "...",
      "editorial_role": "INTRO_BUILD | MID_VERSE_TENSION | PRE_DROP_SILENCE | CLIMAX_DROP | OUTRO_FADE",
      "is_silent_aura": false,
      "whisper_anchor_quotes": ["quote 1", "quote 2"],
      "sandwich_bookends": {{
        "pre_line_quote": "line spoken before the silent scene",
        "post_line_quote": "line spoken after the silent scene"
      }},
      "visual_anchor_description": "...",
      "special_handling": "..."
    }}
  ],
  "traps_to_avoid": [
    {{
      "scene_name": "...",
      "reason": "..."
    }}
  ]
}}"""

        print(f"[*] Layer 0: Querying Gemini ({self.model_name}) for {anime_title} Ep {episode_num} Cultural DNA...")
        response = client.models.generate_content(
            model=self.model_name,
            contents=[user_prompt],
            config={"response_mime_type": "application/json"}
        )

        try:
            dna = json.loads(response.text.strip())
            if cache_path:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                with open(cache_path, "w", encoding="utf-8") as f:
                    json.dump(dna, f, indent=2)
            print(f"[SUCCESS] Layer 0 Scout complete! Generated {len(dna.get('scenes', []))} culturally verified scenes.")
            return dna
        except Exception as e:
            print(f"[ERROR] Failed to parse JSON from Scout response: {e}")
            raise e

if __name__ == "__main__":
    scout = HivemindScout()
    # Test AniSkip
    skip_zones = scout.get_aniskip_times(anime_id=21, episode_num=1015)
    print("Skip zones:", skip_zones)

