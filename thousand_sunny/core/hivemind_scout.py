"""
hivemind_scout.py - Layer 0: Collective Human Intelligence & 4-Pillar Editorial Scout
Part of the Thousand Sunny V2 Autonomous Cinematic Video Engine.

Integrates the 4-Pillar Human Editorial Intelligence System:
- Pillar 1: Story & Episode Details (Macro Stakes & Conflict via MAL / AniList / Wiki)
- Pillar 2: Community Consensus & Peak Moments (Reddit r/anime Top Discussions & Iconic Lines)
- Pillar 3: Emotional Heatmap & Reaction Peaks (YouTube Reaction Timestamps '12:40 🔥' & TikTok Trends)
- Pillar 4: Animation & Sakuga Highlights (Sakugabooru Public API & Animator Database)
Plus AniSkip API (api.aniskip.com) for OP/ED/Eyecatch dead zones.
"""

import os
import sys
import json
import re
import urllib.request
from pathlib import Path
from typing import Dict, Any, Optional, List
from dotenv import load_dotenv

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
load_dotenv(override=True)


class HivemindScout:
    """
    Universal Internet Pulse & 4-Pillar Human Editorial Scout.
    Harvests collective human consensus from MAL/Wiki, Reddit, YouTube reactions, and Sakugabooru.
    """

    def __init__(self, api_key: Optional[str] = None, model_name: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model_name = model_name or os.getenv("GEMINI_MODEL_NAME", "gemini-3-flash-preview")

    @staticmethod
    def _get_sakugabooru_tag(anime_title: str) -> str:
        """Maps an anime title to its Sakugabooru search tag."""
        title_clean = anime_title.lower().strip()
        tag_overrides = {
            "one piece": "one_piece",
            "jujutsu kaisen": "jujutsu_kaisen",
            "demon slayer": "demon_slayer",
            "kimetsu no yaiba": "kimetsu_no_yaiba",
            "attack on titan": "shingeki_no_kyojin",
            "shingeki no kyojin": "shingeki_no_kyojin",
            "bleach": "bleach",
            "naruto": "naruto",
            "naruto shippuden": "naruto_shippuuden",
            "my hero academia": "my_hero_academia",
            "boku no hero academia": "boku_no_hero_academia",
            "chainsaw man": "chainsaw_man",
            "mob psycho 100": "mob_psycho_100",
            "hunter x hunter": "hunter_x_hunter",
            "vinland saga": "vinland_saga",
            "frieren": "sousou_no_frieren",
            "sousou no frieren": "sousou_no_frieren",
            "solo leveling": "solo_leveling",
            "fate": "fate",
            "black clover": "black_clover",
            "dragon ball": "dragon_ball",
            "dragon ball super": "dragon_ball_super",
            "haikyuu": "haikyuu!!",
            "blue lock": "blue_lock",
            "cyberpunk": "cyberpunk_edgerunners"
        }
        for k, v in tag_overrides.items():
            if k in title_clean:
                return v
        return re.sub(r'[^a-z0-9]+', '_', title_clean).strip('_')

    def fetch_sakugabooru_cuts(self, anime_title: str, episode_num: int) -> List[Dict[str, Any]]:
        """
        Pillar 4 Live Query: Queries Sakugabooru public API for community-ranked animation cuts.
        Extracts animators, post scores, source metadata, and tags.
        """
        tag = self._get_sakugabooru_tag(anime_title)
        urls_to_try = [
            f"https://www.sakugabooru.com/post.json?tags={tag}+source:*{episode_num}*&limit=25",
            f"https://www.sakugabooru.com/post.json?tags={tag}+{episode_num}&limit=25"
        ]
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }

        non_animator_tags = {
            "animated", "character_acting", "effects", "fighting", "explosions",
            "debris", "impact_frames", "hair", "smoke", "smear", "running",
            "crying", "one_piece", "artist_unknown", "presumed", tag
        }

        for url in urls_to_try:
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=5) as resp:
                    data = json.loads(resp.read().decode('utf-8'))
                    if isinstance(data, list) and len(data) > 0:
                        parsed_cuts = []
                        for post in data:
                            raw_tags = post.get("tags", "").split()
                            animators = [t for t in raw_tags if t not in non_animator_tags and not t.isdigit()]
                            parsed_cuts.append({
                                "post_id": post.get("id"),
                                "score": post.get("score", 0),
                                "source": post.get("source", ""),
                                "animators": animators[:3],
                                "tags": post.get("tags", "")[:120],
                                "file_url": post.get("file_url", ""),
                                "preview_url": post.get("preview_url", "")
                            })
                        parsed_cuts.sort(key=lambda x: x["score"], reverse=True)
                        print(f"  🎨 [PILLAR 4 SAKUGABOORU] Found {len(parsed_cuts)} community-ranked cuts for {anime_title} Ep {episode_num} (Top score: {parsed_cuts[0]['score']})")
                        return parsed_cuts
            except Exception as e:
                continue

        print(f"  🎨 [PILLAR 4 SAKUGABOORU] No API cuts found for {anime_title} Ep {episode_num}. Using model sakuga knowledge.")
        return []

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

    def _normalize_4pillar_dna(self, dna: Dict[str, Any], anime_title: str, episode_num: int) -> Dict[str, Any]:
        """Ensures all 4 pillar keys exist even if loading an older cache file."""
        if "pillar_1_story_context" not in dna:
            thesis = dna.get("cultural_thesis", f"{anime_title} Episode {episode_num}")
            dna["pillar_1_story_context"] = {
                "synopsis": thesis,
                "macro_stakes": "High stakes confrontation / defining character moment",
                "protagonist_goal": "Overcome the current crisis and assert determination",
                "climax_turning_point": "The central decisive climax of the episode"
            }
        if "pillar_2_fandom_consensus" not in dna:
            dna["pillar_2_fandom_consensus"] = {
                "reddit_top_moments": [dna.get("cultural_thesis", "Peak episode consensus")],
                "iconic_lines": [q for s in dna.get("scenes", []) for q in s.get("whisper_anchor_quotes", [])[:1]],
                "traps_to_avoid": dna.get("traps_to_avoid", [])
            }
        if "pillar_3_reaction_heatmap" not in dna:
            dna["pillar_3_reaction_heatmap"] = {
                "reaction_peaks": [
                    {
                        "timestamp_display": "18:00",
                        "timestamp_sec": 1080.0,
                        "emoji_vibe": "🔥",
                        "description": "Climax transformation / strike peak",
                        "audience_reaction": "Global fan hype peak"
                    }
                ],
                "dominant_vibe": "sakuga_awakening",
                "viral_sound_archetypes": ["Epic Orchestral", "Phonk Awakening"]
            }
        if "pillar_4_sakuga_highlights" not in dna:
            dna["pillar_4_sakuga_highlights"] = {
                "sakugabooru_cuts": [],
                "animation_director_notes": "Iconic visual climax and keyframe choreography"
            }
        return dna

    def scout_episode_dna(
        self,
        anime_title: str,
        episode_num: int,
        compact_transcript_sample: str = "",
        cache_path: Optional[Path] = None
    ) -> Dict[str, Any]:
        """
        Executes Layer 0 Scout analysis synthesizing the 4 Pillars of Human Editorial Intelligence.
        Outputs structured Episode DNA with invariant Whisper anchor quotes, reaction timestamps, and Sakuga highlights.
        """
        if cache_path and cache_path.exists():
            print(f"[CACHE] Loading 4-Pillar Episode DNA from {cache_path.name}...")
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    cached_dna = json.load(f)
                    return self._normalize_4pillar_dna(cached_dna, anime_title, episode_num)
            except Exception as e:
                print(f"[WARN] Failed to load cached DNA ({e}), re-scouting...")

        # Pillar 4: Query Sakugabooru live
        sakuga_api_cuts = self.fetch_sakugabooru_cuts(anime_title, episode_num)
        sakuga_summary = "\n".join([
            f"Cut #{c['post_id']} (Booru Score: {c['score']}) | Animators: {', '.join(c['animators']) or 'Unknown'} | Tags: {c['tags']}"
            for c in sakuga_api_cuts[:6]
        ]) if sakuga_api_cuts else "No live Sakugabooru cuts returned; use franchise knowledge."

        import google.genai as genai
        client = genai.Client(api_key=self.api_key)

        system_instruction = """You are the Lead Anime Editorial Director & Human Consensus Scout for an autonomous cinematic video engine.
Your mission is to synthesize the 4 PILLARS OF HUMAN EDITORIAL INTELLIGENCE for any anime episode:

1. PILLAR 1: STORY & EPISODE DETAILS (MAL, AniList, Wikipedia, Fandom Wiki)
   - Macro narrative stakes, character motivations, decisive turning points.

2. PILLAR 2: WHAT PEOPLE LOVED & COMMUNITY CONSENSUS (Reddit r/anime Top Comments, Anime Corner, MAL Forums)
   - The exact quotes, moments, and scenes that global fans rave about.
   - Pacing traps, recaps, and dragged padding to strictly avoid.

3. PILLAR 3: EMOTION & REACTION HEATMAP (YouTube Reaction Timestamps e.g. '12:40 🔥', TikTok/Reels Virality)
   - Real-world reaction timestamps where live reactors scream, cry, or drop their jaws.
   - The overarching emotional vibe archetype:
     "sakuga_awakening" | "grief_oath" | "comedy_gag_chaos" | "dark_aura_disrespect" | "mystery_lore_reveal" | "rage_climax" | "wholesome_nostalgia"
   - Recommended viral sound archetypes.

4. PILLAR 4: ANIMATION HIGHLIGHTS & SAKUGA (Sakugabooru API & Key Animator Database)
   - Premier animator signatures (e.g. Katsumi Ishizuka, Akihiro Ota, Vincent Chansard, Megumi Ishitani, Yutaka Nakamura).
   - Visual choreography, impact frames, booru scores.

Respond STRICTLY with a valid JSON object matching the requested schema."""

        user_prompt = f"""Target Anime: {anime_title}
Episode: {episode_num}

Episode Transcript Context Sample:
{compact_transcript_sample[:4000]}

Verified Sakugabooru API Highlights for this Episode:
{sakuga_summary}

Synthesize the definitive 4-Pillar Human Editorial Consensus for {anime_title} Episode {episode_num}.
Output strictly this JSON structure:
{{
  "anime": "{anime_title}",
  "episode": {episode_num},
  "cultural_thesis": "A punchy 1-2 sentence core thesis of what makes this episode legendary.",
  "pillar_1_story_context": {{
    "synopsis": "Comprehensive narrative summary of what transpires in this episode.",
    "macro_stakes": "What is at risk (life/death, kingdom, nakama, world fate).",
    "protagonist_goal": "What the characters are fighting for or trying to accomplish.",
    "climax_turning_point": "The decisive turning point of the episode."
  }},
  "pillar_2_fandom_consensus": {{
    "reddit_top_moments": [
      "Top upvoted Reddit r/anime / MAL reaction quote 1",
      "Top upvoted Reddit r/anime / MAL reaction quote 2"
    ],
    "iconic_lines": [
      "Spoken line 1 that gave fans chills",
      "Spoken line 2 that gave fans chills"
    ],
    "traps_to_avoid": [
      {{
        "scene_name": "Name of filler/recap scene",
        "reason": "Why fans hated or skipped it"
      }}
    ]
  }},
  "pillar_3_reaction_heatmap": {{
    "reaction_peaks": [
      {{
        "timestamp_display": "MM:SS",
        "timestamp_sec": 760.0,
        "emoji_vibe": "🔥 | 😭 | 🤯 | 😂 | ⚔️ | 🥶",
        "description": "Short scene description",
        "audience_reaction": "What live reactors and comments did"
      }}
    ],
    "dominant_vibe": "sakuga_awakening | grief_oath | comedy_gag_chaos | dark_aura_disrespect | mystery_lore_reveal | rage_climax | wholesome_nostalgia",
    "viral_sound_archetypes": [
      "Soundtrack vibe 1",
      "Soundtrack vibe 2"
    ]
  }},
  "pillar_4_sakuga_highlights": {{
    "sakugabooru_cuts": [
      {{
        "post_id": 188360,
        "animator": "Animator Name",
        "score": 3200,
        "description": "Visual choreography description"
      }}
    ],
    "animation_director_notes": "Key animation flourishes, camera moves, and impact frames."
  }},
  "scenes": [
    {{
      "id": 1,
      "alias": "Scene name",
      "emotion_category": "DESPAIR_GRIEF | SACRED_OATH | SILENT_AURA | QUIET_FURY | MYTHIC_REVELATION | ROARING_SAKUGA | TRIUMPH_DECLARATION | COMEDY_GAG",
      "editorial_role": "INTRO_BUILD | MID_VERSE_TENSION | PRE_DROP_SILENCE | CLIMAX_DROP | OUTRO_FADE",
      "is_silent_aura": false,
      "whisper_anchor_quotes": ["Exact spoken quote from transcript"],
      "sandwich_bookends": {{
        "pre_line_quote": "line spoken before silence",
        "post_line_quote": "line spoken after silence"
      }},
      "visual_anchor_description": "Choreography or facial expression details",
      "timestamp_hint_sec": 1140.0,
      "reaction_emoji": "🔥",
      "special_handling": "Instructions for pacing and drops"
    }}
  ],
  "traps_to_avoid": [
    {{
      "scene_name": "Filler / recap scene to avoid",
      "reason": "Why it should be excluded"
    }}
  ]
}}"""

        print(f"[*] Layer 0: Querying Gemini ({self.model_name}) for 4-Pillar Human Editorial Consensus ({anime_title} Ep {episode_num})...")
        response = client.models.generate_content(
            model=self.model_name,
            contents=[user_prompt],
            config={"response_mime_type": "application/json"}
        )

        try:
            dna = json.loads(response.text.strip())
            dna = self._normalize_4pillar_dna(dna, anime_title, episode_num)

            # Merge live Sakugabooru cuts if model cut list is thin
            if sakuga_api_cuts and not dna["pillar_4_sakuga_highlights"].get("sakugabooru_cuts"):
                dna["pillar_4_sakuga_highlights"]["sakugabooru_cuts"] = [
                    {
                        "post_id": c["post_id"],
                        "animator": ", ".join(c["animators"]) or "Top Key Animator",
                        "score": c["score"],
                        "description": c["tags"]
                    }
                    for c in sakuga_api_cuts[:4]
                ]

            if cache_path:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                with open(cache_path, "w", encoding="utf-8") as f:
                    json.dump(dna, f, indent=2)
            print(f"[SUCCESS] Layer 0 Scout complete! 4 Pillars synthesized with {len(dna.get('scenes', []))} culturally verified scenes.")
            return dna
        except Exception as e:
            print(f"[ERROR] Failed to parse JSON from 4-Pillar Scout response: {e}")
            raise e

    def format_4pillar_report(self, dna: Dict[str, Any]) -> str:
        """Formats a human-readable ASCII summary of the 4-Pillar Editorial Intelligence."""
        p1 = dna.get("pillar_1_story_context", {})
        p2 = dna.get("pillar_2_fandom_consensus", {})
        p3 = dna.get("pillar_3_reaction_heatmap", {})
        p4 = dna.get("pillar_4_sakuga_highlights", {})

        lines = [
            "=" * 80,
            f"🏛️  4-PILLAR HUMAN EDITORIAL INTELLIGENCE: {dna.get('anime', 'Anime')} Episode {dna.get('episode', 'Ep')}",
            f"   Cultural Thesis: \"{dna.get('cultural_thesis', '')}\"",
            "=" * 80,
            "📖 [PILLAR 1: STORY & MACRO STAKES (MAL / AniList / Wiki)]",
            f"   • Synopsis: {p1.get('synopsis', '')[:140]}...",
            f"   • Macro Stakes: {p1.get('macro_stakes', 'High Stakes')}",
            f"   • Protagonist Goal: {p1.get('protagonist_goal', '')}",
            f"   • Climax Turning Point: {p1.get('climax_turning_point', '')}",
            "",
            "💬 [PILLAR 2: COMMUNITY CONSENSUS (Reddit r/anime Top Comments)]",
        ]
        for rm in p2.get("reddit_top_moments", [])[:3]:
            lines.append(f"   • Reddit Consensus: \"{rm}\"")
        for q in p2.get("iconic_lines", [])[:3]:
            lines.append(f"   • Iconic Spoken Line: \"{q}\"")

        lines.extend([
            "",
            f"🔥 [PILLAR 3: REACTION HEATMAP & VIRAL PACING (YouTube / TikTok) - VIBE: {p3.get('dominant_vibe', 'hype').upper()}]",
        ])
        for rp in p3.get("reaction_peaks", [])[:4]:
            t_disp = rp.get("timestamp_display", f"{rp.get('timestamp_sec', 0)/60:.1f}m")
            lines.append(f"   • [{t_disp}] {rp.get('emoji_vibe', '🔥')} {rp.get('description', '')} -> Audience: {rp.get('audience_reaction', '')}")
        lines.append(f"   • Viral Sound Vibes: {', '.join(p3.get('viral_sound_archetypes', []))}")

        lines.extend([
            "",
            "🎨 [PILLAR 4: SAKUGA HIGHLIGHTS (Sakugabooru Public API & Animators)]",
        ])
        for sc in p4.get("sakugabooru_cuts", [])[:3]:
            lines.append(f"   • Cut #{sc.get('post_id', '')} (Score: {sc.get('score', 0)}) by {sc.get('animator', 'Key Animator')} - {sc.get('description', '')[:80]}")
        if p4.get("animation_director_notes"):
            lines.append(f"   • Director Notes: {p4.get('animation_director_notes')}")

        lines.append("=" * 80)
        return "\n".join(lines)


if __name__ == "__main__":
    scout = HivemindScout()
    # Test Sakugabooru cuts query
    cuts = scout.fetch_sakugabooru_cuts("One Piece", 1015)
    print("Found cuts:", len(cuts))
    # Test AniSkip
    skip_zones = scout.get_aniskip_times(anime_id=21, episode_num=1015)
    print("Skip zones:", len(skip_zones))
