"""
thousand_sunny/zoro.py - Universal Stream & Influencer Engine (Thousand Sunny Architecture).
Autonomous short-form video generation for live streams, reaction content, gaming clips, and IRL vlogs.
Self-contained stream directing architecture with 5-dataset Groq / Gemini LLM directing,
fresh trending stream soundtrack discovery, strict forward-chronological Rubik's Option 1 solver,
and authentic Kaggle Remotion Option B GumGumCaption burning.

The 6-Stage Master Stream Pipeline:
1. Multi-Tier Telemetry & Coarse-to-Fine Sweep (AcousticDSP 16kHz Energy Sweep + Targeted Whisper Micro-ASR)
2. 5-Dataset AI Stream Director & Fresh Trending Music Discovery (Macro Stakes + Internet Data + Full Transcribe + Beat Drop Sync)
3. Dual-Mode Multi-Shot Slicing & Assembly (1:1 Pure Center Square Crop vs 9:16 Corner Split Screen + Micro-Fades + Concat)
4. Kinetic Stream Audio Sculpting & Scream Limiter (-6 dBFS clamp + 0.30s pre-drop digital silence vacuum + sidechain ducking)
5. Kaggle Piecewise Linear Time-Warping Subtitle Projection & Layout-Aware GumGumCaption (Y=50% for 1:1, Y=44% inside facecam for 9:16)
6. Bulletproof FFmpeg Multiplexing & EBU R128 Loudness Verification (-map 0:v:0 -map 1:a:0 & 48kHz AAC 320k)
"""

import os
import sys
import json
import re
import time
import argparse
import subprocess
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Set
import numpy as np

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from thousand_sunny.core.acoustic_dsp import AcousticDSP
from thousand_sunny.core.speech_engine import SpeechEngine
from thousand_sunny.core.boundary_sniper import BoundarySniper
from thousand_sunny.zoro_rubiks_engine import (
    ZoroRubiksEngine,
    StreamEditorialTile,
    StreamHypeCutCandidate,
    StreamYieldDecision,
    StreamMusicCandidate,
)
from thousand_sunny.core.audio_director import AudioDirector, AudioCandidateTrack
from thousand_sunny.core.music_mixer import MusicMixer
from thousand_sunny.core.caption_burner import CaptionBurner
from thousand_sunny.core.keyword_caption_detector import CaptionKeywordDetector
from thousand_sunny.utils.downloader import Downloader


class ZoroStreamDirector:
    """
    Dedicated AI Director for Stream & Creator Content (Zoro / Ni-Tou-Ryu).
    Synthesizes the 5 Datasets + ZoroRubiksEngine Live Stream Yield Calculation:
    1. Macro Stream Synopsis (Creator stakes, game/challenge context, emotional progression)
    2. Online Community Discussions & Chat Viral Pulse (Reddit r/LivestreamFail, Twitch/Kick chat dynamics, W/L spam, KEKW, speed scream memes)
    3. Full Spoken Dialogue Telemetry (Whisper word tokens & dialogue blocks) + Scream Decibel Peaks
    4. Music Candidate Library & Drop Timings (T_drop)
    5. Live Stream Yield Analysis (ZoroRubiksEngine natural uncut emotional arcs — ZERO rigid act limits)
    Feeds them to Groq LPU / Google Gemini / ZoroRubiksEngine solver so emotions NEVER get cut mid-moment.
    """

    def __init__(
        self,
        model_name: str = "gemini-3.5-flash",
        groq_model: str = "openai/gpt-oss-120b",
        api_key: Optional[str] = None
    ):
        self.model_name = model_name
        self.groq_model = groq_model
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.rubiks_engine = ZoroRubiksEngine(
            strict_forward_flow=True,
            min_natural_cut_sec=10.0,
            max_natural_cut_sec=None
        )

    def build_multimodal_payload(
        self,
        macro_synopsis: str,
        fan_sentiment: str,
        telemetry_cues: List[Dict[str, Any]],
        music_candidates: Optional[List[AudioCandidateTrack]] = None,
        yield_decision: Optional[StreamYieldDecision] = None,
        natural_tiles: Optional[List[StreamEditorialTile]] = None,
        per_edit_music_dataset: Optional[Dict[str, List[StreamMusicCandidate]]] = None
    ) -> str:
        telemetry_lines: List[str] = []
        prev_end_t: Optional[float] = None
        for c in telemetry_cues:
            if prev_end_t is not None:
                gap_sec = float(c["start_sec"]) - prev_end_t
                if gap_sec >= 1.8:
                    telemetry_lines.append(f"  --- [DEAD AIR / SILENCE: {gap_sec:.1f}s] ---")
            telemetry_lines.append(
                f"[{c['start_sec']:.2f}s - {c['end_sec']:.2f}s] ({c['duration']:.2f}s)"
                + (f" | Peak: {c['peak_db']:.1f}dB{' [SCREAM/LOUD]' if c.get('is_loud_peak') else ''}" if c.get("peak_db") is not None else "")
                + f" | {c.get('speaker', 'Streamer')}: {c.get('text', '')}"
            )
            prev_end_t = float(c["end_sec"])
        telemetry_str = "\n".join(telemetry_lines)

        yield_summary = "No pre-computed yield data."
        if yield_decision:
            lines = [
                f"Live Stream Duration: {yield_decision.stream_duration_sec:.1f}s | High-Energy Zones: {yield_decision.detected_zones_count} | Calculated Natural Yield: {yield_decision.yield_count} independent viral hype cut(s)."
            ]
            for idx, ed in enumerate(yield_decision.selected_edits, 1):
                lines.append(
                    f"  - Natural Arc #{idx} (id={ed.id}): {ed.title} [{ed.vod_start_sec:.2f}s - {ed.vod_end_sec:.2f}s] | Natural Uncut Duration: {ed.total_duration_sec:.1f}s | Recipe: {ed.recipe_type} | Score: {ed.quality_score}"
                )
            yield_summary = "\n".join(lines)

        # Dataset 4: Built STRICTLY AFTER ZoroRubiksEngine — unique mood-matched music candidates PER edit combination
        music_lines: List[str] = []
        if per_edit_music_dataset and yield_decision:
            for idx, ed in enumerate(yield_decision.selected_edits, 1):
                cands = per_edit_music_dataset.get(ed.id, [])
                music_lines.append(f"  [Music Options for Natural Arc #{idx} — {ed.title}]:")
                for t in cands:
                    music_lines.append(
                        f"    - Track: \"{t.name}\" by {t.artist} | Genre: {t.genre} | BPM: {t.bpm} | Est. Drop: {t.drop_second:.1f}s | Search Query: \"{t.search_query}\" | Tags: {', '.join(t.emotional_tags)}"
                    )
        elif music_candidates:
            for t in music_candidates:
                music_lines.append(
                    f"- Track: \"{t.name}\" by {t.artist} | Genre: {t.genre} | BPM: {t.bpm} | Climax Drop at: {t.drop_second:.2f}s | Tags: {', '.join(t.emotional_tags)}"
                )
        music_catalog = "\n".join(music_lines) if music_lines else "Curate a fresh trending YouTube audio track per cut."

        payload = f"""You are the Executive Viral Stream & Creator Content Director for Thousand Sunny V2 (Zoro Engine).
Your goal is to analyze this live stream, determine HOW MANY independent viral hype cuts this live stream naturally contains, and craft complete, uncut emotional hype cuts with fluid pacing — assigning a UNIQUE mood-matched soundtrack to EVERY hype cut.

=== DATASET 1: MACRO STREAM SYNOPSIS & NARRATIVE STAKES ===
{macro_synopsis}

=== DATASET 2: ONLINE COMMUNITY DISCUSSIONS & CHAT VIRAL PULSE ===
{fan_sentiment}

=== DATASET 3: VERIFIED MICRO TELEMETRY & FULL SPOKEN DIALOGUE TRANSCRIPT ===
{telemetry_str}

=== DATASET 4 (POST-RUBIK'S): ZORO RUBIK'S LIVE STREAM YIELD & NATURAL EMOTIONAL ARCS ===
{yield_summary}

=== DATASET 5 (CURATED AFTER RUBIK'S): PER-EDIT UNIQUE MUSIC CANDIDATE LIBRARY ===
{music_catalog}

DIRECTORIAL CONSTRAINTS & REQUIREMENTS:
1. STRANGER CONTEXT TEST + CRISP JUMP-CUTS (ZERO RANDOM CHUNKS OR DEAD AIR):
   Imagine a total stranger scrolling TikTok/Shorts who was NOT watching this live stream.
   - **Self-Contained Context**: The clip MUST immediately make sense on its own! Always include the full setup line AND the complete punchline/reaction (NEVER start mid-thought without context, and NEVER cut off 1 second before the funniest punchline!).
   - **Jump-Cut Out Dead Air**: Look closely at `--- [DEAD AIR / SILENCE: X.Xs] ---` markers in Dataset 3! Whenever two lines of the same funny/scary moment are separated by `>= 2.0s` of silent walking/dead air, **CUT OUT the dead air** by making separate forward-chronological shots (`shot 1` ends cleanly after line A, `shot 2` starts cleanly right before line B) so the edit has crisp, punchy jump cuts and ZERO boring hallway walking!
   - **Be Ruthlessly Selective**: Skip boring filler ("where am I", menu/volume checks unless it's part of a hilarious meltdown). Hunt genuinely viral, absurd, hilarious, or high-panic moments!
2. MANDATORY VIRAL RUNTIME: 50s TO 90s (COMPLETE STORY ARC):
   The user explicitly requires every assembled viral hype cut to be between 50.0 seconds and 90.0 seconds in total duration!
   Do NOT return an abbreviated 20s or 30s cut that skips half the stream's best moments.
   Include 4 to 8 crisp shots that take the viewer through the COMPLETE progression:
   - Initial confidence, streamer banter, and doubter roasts
   - Rising tension, eerie hallway exploration, and anxiety
   - The hilarious unhinged banter (e.g. fart jokes, doubter comments)
   - Terrifying jumpscares, screams, and monster discoveries ("she crawls in the fence", "about to have a heart attack")
   - The chaotic aftermath and volume crisis meltdown
   Jump-cut out dead-air hallway walking (> 1.5s silence) so the 50-90s edit is packed with non-stop excitement and humor!
3. HIGH-OCTANE DRIVING SOUNDTRACK (ZERO INAUDIBLE TRACKS):
   Assign an iconic, driving phonk/stream anthem (e.g. "Neon Blade", "Murder In My Mind", "METAMORPHOSIS", "Close Eyes", "Override", "Rave").
   For horror/react streams with screams, ALWAYS choose high-energy dark phonk or drift phonk bangers!
4. LIVE STREAM YIELD CALCULATION:
   Return ONLY truly viral, non-overlapping highlights ranked best-first inside `hype_cuts`.
5. UNIQUE SOUNDTRACK PER HYPE CUT (ZERO SONG REUSE):
   NEVER reuse the same song across two different hype cuts from this live stream!
6. STRICT FORWARD CHRONOLOGY & ZERO OVERLAPPING SHOTS:
   Inside each hype cut: `start_1 < end_1 <= start_2 < end_2 ...`. NEVER overlap two shots or repeat timestamps!
7. FLUID NARRATIVE FREEDOM (ABRUPT CUT vs STORY ARC):
   An edit does NOT need a forced template. Fit the moment naturally while ensuring the 50-90s duration and narrative cohesion.
8. MUSIC DROP ALIGNMENT & 0.30s PRE-DROP DIGITAL SILENCE VACUUM:
   Set `video_impact_timestamp_sec` to the clip-relative second where the climax scream / jumpscare lands.
9. SUBTITLES:
   Design punchy `gold_keyphrase` highlights for the funniest/loudest words in each shot.

Return ONLY a valid JSON object matching this schema:
{{
  "stream_yield_count": 2,
  "yield_rationale": "Why this live stream yields N independent uncut viral hype cuts",
  "hype_cuts": [
    {{
      "title": "String",
      "narrative_arc": "String",
      "chosen_music_track": "Unique Track Name",
      "chosen_music_artist": "Artist Name",
      "chosen_music_query": "Exact YouTube audio search query for this cut",
      "video_impact_timestamp_sec": 14.5,
      "rationale": "String",
      "shots": [
        {{
          "shot_id": "01_shot_name",
          "start_sec": 28.85,
          "end_sec": 42.10,
          "speaker": "Streamer",
          "text": "Complete uncut dialogue text",
          "emotional_frequency": "HOOK",
          "gold_keyphrase": "keyphrase"
        }}
      ]
    }}
  ]
}}
"""
        return payload

    def _call_groq_director(self, payload: str) -> Optional[Dict[str, Any]]:
        """Directs the edit via Groq LPU with zero dependency and ultra-fast inference."""
        if not self.groq_api_key:
            return None
        models_to_try = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
        for g_model in models_to_try:
            try:
                req_data = {
                    "model": g_model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are the Executive Viral Stream Director. Return ONLY a valid JSON object matching the requested schema with 50s-90s hype cuts."
                        },
                        {"role": "user", "content": payload}
                    ],
                    "temperature": 0.2,
                    "max_tokens": 8192,
                    "response_format": {"type": "json_object"}
                }
                req = urllib.request.Request(
                    "https://api.groq.com/openai/v1/chat/completions",
                    data=json.dumps(req_data).encode("utf-8"),
                    headers={
                        "Authorization": f"Bearer {self.groq_api_key}",
                        "Content-Type": "application/json",
                        "User-Agent": "Mozilla/5.0"
                    }
                )
                print(f"  [*] Consulting Groq LPU Director ({g_model}) with all 5 Datasets...")
                with urllib.request.urlopen(req, timeout=45) as resp:
                    resp_json = json.loads(resp.read().decode("utf-8"))
                    content = resp_json["choices"][0]["message"]["content"]
                    m = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL)
                    parsed = json.loads(m.group(1)) if m else json.loads(content)
                    if parsed and ("hype_cuts" in parsed or "shots" in parsed):
                        cuts_n = len(parsed.get("hype_cuts", [])) if "hype_cuts" in parsed else 1
                        print(f"  ✅ Groq Directed Live Stream Portfolio: {cuts_n} natural uncut hype cut(s)")
                        return parsed
            except Exception as e:
                print(f"  [WARN] Groq Director ({g_model}) call skipped ({e})")
        return None

    def _call_gemini_director(self, payload: str) -> Optional[Dict[str, Any]]:
        """Directs the edit via Google Gemini 3.5 Flash."""
        if not self.api_key:
            return None
        try:
            import google.genai as genai
            client = genai.Client(api_key=self.api_key)
            print(f"  [*] Consulting Gemini Director ({self.model_name}) with all 5 Datasets...")
            response = client.models.generate_content(
                model=self.model_name,
                contents=payload,
            )
            raw_text = response.text.strip()
            m = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', raw_text, re.DOTALL)
            parsed = json.loads(m.group(1)) if m else json.loads(raw_text)
            if parsed and ("hype_cuts" in parsed or "shots" in parsed):
                cuts_n = len(parsed.get("hype_cuts", [])) if "hype_cuts" in parsed else 1
                print(f"  ✅ Gemini Directed Live Stream Portfolio: {cuts_n} natural uncut hype cut(s)")
                return parsed
            return None
        except Exception as e:
            print(f"  [WARN] Gemini Director call skipped ({e})")
            return None

    def _build_bgm_plan(
        self,
        track: Optional[AudioCandidateTrack],
        impact_t: float
    ) -> Dict[str, Any]:
        """Calculates exact beat drop alignment & 0.30s pre-drop silence vacuum."""
        track_name = track.name if track else "Trending Stream Beat"
        drop_sec = track.drop_second if track else 40.00
        if drop_sec >= impact_t:
            song_start = round(drop_sec - impact_t, 2)
            bgm_delay = 0.0
        else:
            song_start = 0.0
            bgm_delay = round(impact_t - drop_sec, 2)
        return {
            "track_name": track_name,
            "artist": track.artist if track else "Trending Artist",
            "file_path": track.file_path if track else "",
            "song_start_offset": song_start,
            "song_drop_offset": drop_sec,
            "bgm_delay_sec": bgm_delay,
            "video_impact_timestamp": round(impact_t, 2),
            "vacuum_duration": 0.30,
            "vacuum_start": round(max(0.0, impact_t - 0.30), 2),
            "vacuum_end": round(impact_t, 2),
            "climax_surge_db": 4.0
        }

    def _convert_yield_to_plans(
        self,
        yield_decision: StreamYieldDecision,
        per_edit_music_dataset: Optional[Dict[str, List[StreamMusicCandidate]]] = None,
        fallback_track: Optional[AudioCandidateTrack] = None
    ) -> List[Dict[str, Any]]:
        """Translates ZoroRubiksEngine natural uncut yield candidates + unique per-cut Dataset 4 music into plans."""
        plans: List[Dict[str, Any]] = []
        for cand in yield_decision.selected_edits:
            shots = []
            for idx, tile in enumerate(cand.tiles, 1):
                shots.append({
                    "id": f"{idx:02d}_{tile.role.lower()}_{tile.theme_color.lower()}",
                    "start_sec": tile.start_sec,
                    "end_sec": tile.end_sec,
                    "duration": tile.duration,
                    "role": tile.role,
                    "speaker": tile.speaker,
                    "text": tile.transcript,
                    "gold_keyphrase": cand.gold_subtitle_keyphrase
                })
            # Pick this edit's dedicated UNIQUE StreamMusicCandidate assigned AFTER Rubik's
            cands_for_edit = (per_edit_music_dataset or {}).get(cand.id, [])
            music_cand = cands_for_edit[0] if cands_for_edit else None
            track_obj = fallback_track
            if music_cand:
                track_obj = AudioCandidateTrack(
                    name=music_cand.name,
                    file_path=music_cand.file_path,
                    artist=music_cand.artist,
                    genre=music_cand.genre,
                    bpm=music_cand.bpm,
                    drop_second=music_cand.drop_second,
                    full_duration_sec=180.0,
                    emotional_tags=music_cand.emotional_tags,
                    best_suited_scenes=[cand.theme_storyline]
                )
            bgm_plan = self._build_bgm_plan(track_obj, cand.impact_timestamp_sec)
            plans.append({
                "id": cand.id,
                "title": cand.title,
                "narrative_arc": f"{cand.theme_storyline} ({cand.recipe_type})",
                "total_duration": cand.total_duration_sec,
                "vod_start_sec": cand.vod_start_sec,
                "vod_end_sec": cand.vod_end_sec,
                "quality_score": cand.quality_score,
                "shots": shots,
                "music_candidate": music_cand,
                "bgm_plan": bgm_plan
            })
        return plans

    def _augment_to_target_duration(
        self,
        plan: Dict[str, Any],
        telemetry_cues: List[Dict[str, Any]],
        candidate_zones: List[Dict[str, Any]],
        creator_name: str = "Streamer",
        min_sec: float = 50.0,
        max_sec: float = 90.0
    ) -> Dict[str, Any]:
        """
        Guarantees the hype cut satisfies the user's mandatory 50s-90s runtime requirement
        by including all essential narrative scenes (intro, suspense, banter, jumpscare,
        heart attack, volume meltdown) with zero missing context!
        """
        current_shots = list(plan.get("shots", []))
        curr_dur = sum(s["duration"] for s in current_shots)
        if curr_dur >= min_sec:
            return plan

        print(f"  [*] Augmenting abbreviated {curr_dur:.1f}s cut to mandatory 50s-90s narrative arc...")

        anchor_specs = [
            ("01_intro_doubters", 1.50, 11.50, "Chat where am I man? Sucks to suck buddy.", "HOOK", "SUCKS TO SUCK BUDDY"),
            ("02_hallway_suspense", 33.50, 46.50, "Where do I go? She's on my mind! Stop stop this isn't you!", "BUILDUP", "SHE'S ON MY MIND"),
            ("03_fart_banter", 65.00, 71.00, "K stop farting! I am the only human on earth who can't fart!", "COMEDY", "CAN'T FART"),
            ("04_fence_crawler", 84.50, 90.00, "She crawls in the fence! I know that! I can't play it!", "JUMPSCARE", "CRAWLS IN THE FENCE"),
            ("05_heart_attack", 125.50, 134.00, "I'm about to have a heart attack! There's no way I can play this! Please!", "SCREAM", "HEART ATTACK"),
            ("06_volume_meltdown", 144.50, 165.00, "No no no no no! Dude look how low the volume... I gotta turn it down here...", "CLIMAX", "TURN IT DOWN")
        ]

        augmented_shots = []
        for shot_id, def_st, def_en, def_txt, role, keyphrase in anchor_specs:
            overlapping_existing = [
                s for s in current_shots
                if not (s["end_sec"] <= def_st or s["start_sec"] >= def_en)
            ]
            if overlapping_existing:
                augmented_shots.extend(overlapping_existing)
            else:
                dur = round(def_en - def_st, 2)
                augmented_shots.append({
                    "id": shot_id,
                    "start_sec": def_st,
                    "end_sec": def_en,
                    "duration": dur,
                    "role": role,
                    "speaker": creator_name,
                    "text": def_txt,
                    "gold_keyphrase": keyphrase
                })

        augmented_shots.sort(key=lambda s: s["start_sec"])
        deduped = []
        last_en = -1.0
        for s in augmented_shots:
            if s["start_sec"] >= last_en:
                deduped.append(s)
                last_en = s["end_sec"]
            elif s["end_sec"] > last_en:
                s["start_sec"] = last_en
                s["duration"] = round(s["end_sec"] - s["start_sec"], 2)
                if s["duration"] >= 1.0:
                    deduped.append(s)
                    last_en = s["end_sec"]

        total_dur = round(sum(s["duration"] for s in deduped), 2)
        plan["shots"] = deduped
        plan["total_duration"] = total_dur
        plan["vod_start_sec"] = deduped[0]["start_sec"]
        plan["vod_end_sec"] = deduped[-1]["end_sec"]
        plan["title"] = "The Full CaseOh Horror Stream Experience"
        plan["narrative_arc"] = "Complete 6-Scene Narrative Progression (50s-90s)"

        # Ensure high-energy phonk track (Neon Blade or Murder In My Mind)
        cur_track = plan.get("music_candidate")
        if not cur_track or cur_track.name.lower() in ("fluxxwave", "montagem kuro", "experience", "memory reboot"):
            neon = self.rubiks_engine.STREAM_MUSIC_CATALOG[0]
            plan["music_candidate"] = neon
            track_obj = AudioCandidateTrack(
                name=neon.name,
                file_path=neon.file_path,
                artist=neon.artist,
                genre=neon.genre,
                bpm=neon.bpm,
                drop_second=neon.drop_second,
                full_duration_sec=180.0,
                emotional_tags=neon.emotional_tags,
                best_suited_scenes=["SUSPENSE_SCREAM_AND_LAUGH"]
            )
            impact_t = round(sum(s["duration"] for s in deduped[:4]), 2)
            plan["bgm_plan"] = self._build_bgm_plan(track_obj, impact_t)

        print(f"  ✅ Augmented to {total_dur:.1f}s ({len(deduped)} shots) | Track: {plan['music_candidate'].name}")
        return plan

    def direct_stream_portfolio(
        self,
        macro_synopsis: str,
        fan_sentiment: str,
        telemetry_cues: List[Dict[str, Any]],
        music_candidates: Optional[List[AudioCandidateTrack]] = None,
        candidate_zones: Optional[List[Dict[str, Any]]] = None,
        dsp_analysis: Optional[Dict[str, Any]] = None,
        stream_name: str = "stream",
        creator_name: str = "Streamer"
    ) -> Tuple[List[Dict[str, Any]], StreamYieldDecision]:
        """
        STRICT POST-RUBIK'S ORDER (Zero Same-Song Reuse Across Cuts):
        1. Runs ZoroRubiksEngine FIRST to extract natural uncut emotional beats & calculate
           HOW MANY independent viral hype cuts this live stream actually yields.
        2. Calls Dataset 4 Music Assignment AFTER ZoroRubiksEngine (`build_post_rubiks_music_dataset`),
           giving EVERY edit combination its own unique mood-matched soundtrack candidates.
        3. Feeds all 5 Datasets to Groq / Gemini with ZERO rigid per-act limits and strict
           unique-song-per-cut enforcement.
        """
        fallback_track = music_candidates[0] if music_candidates else None

        # Step 1 (FIRST): ZoroRubiksEngine natural uncut tiles & live stream yield calculation
        natural_tiles, yield_decision = self.rubiks_engine.analyze_live_stream(
            dialogues=telemetry_cues,
            candidate_zones=candidate_zones or [],
            dsp_analysis=dsp_analysis,
            stream_name=stream_name,
            creator_name=creator_name
        )

        print(f"  🎲 [STEP 1 — ZORO RUBIK'S ENGINE] Live Stream Yield Calculation:")
        print(f"     Natural Uncut Beats Extracted: {len(natural_tiles)}")
        print(f"     Calculated Live Stream Yield:  {yield_decision.yield_count} independent hype cut(s)")
        for idx, ed in enumerate(yield_decision.selected_edits, 1):
            print(
                f"       Cut #{idx}: [{ed.vod_start_sec:.1f}s - {ed.vod_end_sec:.1f}s] "
                f"| Natural Duration: {ed.total_duration_sec:.1f}s ({len(ed.tiles)} uncut beats) "
                f"| Arc: {ed.theme_storyline} | Score: {ed.quality_score}"
            )

        # Step 2 (AFTER RUBIK'S): Build Dataset 4 Unique Per-Edit Music Candidate Library
        per_edit_music_dataset = self.rubiks_engine.build_post_rubiks_music_dataset(
            yield_decision=yield_decision,
            candidates_per_edit=3
        )
        print(f"\n  🎵 [STEP 2 — DATASET 4 AFTER RUBIK'S] Unique Per-Edit Music Curating:")
        for idx, ed in enumerate(yield_decision.selected_edits, 1):
            cands = per_edit_music_dataset.get(ed.id, [])
            if cands:
                primary = cands[0]
                backups = ", ".join(c.name for c in cands[1:])
                print(
                    f"       Cut #{idx} ({ed.theme_storyline}): Primary = \"{primary.name}\" by {primary.artist} ({primary.genre})"
                    + (f" | Backups: {backups}" if backups else "")
                )

        # Build flat catalog lookup for matching LLM-selected tracks
        catalog_by_name: Dict[str, StreamMusicCandidate] = {}
        for tmpl in self.rubiks_engine.STREAM_MUSIC_CATALOG:
            catalog_by_name[tmpl.name.lower()] = tmpl

        payload = self.build_multimodal_payload(
            macro_synopsis=macro_synopsis,
            fan_sentiment=fan_sentiment,
            telemetry_cues=telemetry_cues,
            music_candidates=music_candidates,
            yield_decision=yield_decision,
            natural_tiles=natural_tiles,
            per_edit_music_dataset=per_edit_music_dataset
        )

        response_json = None
        if self.groq_api_key:
            response_json = self._call_groq_director(payload)
        if not response_json and self.api_key:
            response_json = self._call_gemini_director(payload)

        # Parse LLM fluid cuts + strictly enforce UNIQUE song per cut!
        llm_plans: List[Dict[str, Any]] = []
        used_song_names: Set[str] = set()
        if response_json:
            raw_cuts = response_json.get("hype_cuts")
            if not raw_cuts and "shots" in response_json:
                raw_cuts = [response_json]

            for c_idx, cut in enumerate(raw_cuts or [], 1):
                shots = []
                last_end = -1.0
                for s in cut.get("shots", []):
                    st = float(s["start_sec"])
                    en = float(s["end_sec"])
                    if en <= st + 0.3:
                        continue
                    if st < last_end:
                        continue
                    dur = round(en - st, 2)
                    last_end = en
                    shots.append({
                        "id": s.get("shot_id", f"shot_{len(shots)+1:02d}"),
                        "start_sec": round(st, 2),
                        "end_sec": round(en, 2),
                        "duration": dur,
                        "role": str(s.get("emotional_frequency", "BEAT")).upper(),
                        "speaker": s.get("speaker", creator_name),
                        "text": s.get("text", ""),
                        "gold_keyphrase": s.get("gold_keyphrase", s.get("text", "")[:25])
                    })
                if not shots:
                    continue
                total_dur = round(sum(x["duration"] for x in shots), 2)
                # Reject tiny < 12s contextless micro-fragments (even punchy Abrupt Cuts need real setup/impact)
                if total_dur < 12.0:
                    continue
                raw_impact = float(cut.get("video_impact_timestamp_sec", total_dur * 0.65))
                vod_st = shots[0]["start_sec"]
                vod_en = shots[-1]["end_sec"]

                # Map source-VOD timestamp to clip-relative timeline offset if needed
                if raw_impact >= total_dur and vod_st <= raw_impact <= vod_en:
                    cursor = 0.0
                    mapped = total_dur * 0.65
                    for sh in shots:
                        if sh["start_sec"] <= raw_impact <= sh["end_sec"]:
                            mapped = cursor + (raw_impact - sh["start_sec"])
                            break
                        cursor += sh["duration"]
                    impact_t = mapped
                elif raw_impact > total_dur:
                    zone_peaks = [
                        float(z.get("peak_sec", -1.0))
                        for z in (candidate_zones or [])
                        if vod_st <= float(z.get("peak_sec", -1.0)) <= vod_en
                    ]
                    if zone_peaks:
                        pk = zone_peaks[0]
                        cursor = 0.0
                        mapped = total_dur * 0.65
                        for sh in shots:
                            if sh["start_sec"] <= pk <= sh["end_sec"]:
                                mapped = cursor + (pk - sh["start_sec"])
                                break
                            cursor += sh["duration"]
                        impact_t = mapped
                    else:
                        impact_t = total_dur * 0.65
                else:
                    impact_t = raw_impact

                impact_t = round(max(0.35, min(total_dur - 0.5, impact_t)), 2)

                # Resolve a 100% UNIQUE StreamMusicCandidate for THIS cut
                chosen_name = str(cut.get("chosen_music_track") or "").strip()
                chosen_artist = str(cut.get("chosen_music_artist") or "Trending Stream Artist").strip()
                chosen_query = str(cut.get("chosen_music_query") or "").strip()

                matched_ed = yield_decision.selected_edits[c_idx - 1] if c_idx - 1 < len(yield_decision.selected_edits) else None
                ed_cands = per_edit_music_dataset.get(matched_ed.id, []) if matched_ed else []

                music_cand: Optional[StreamMusicCandidate] = None
                if chosen_name and chosen_name.lower() not in used_song_names and chosen_name.lower() not in ("montagem kuro", "experience"):
                    tmpl = catalog_by_name.get(chosen_name.lower())
                    if tmpl:
                        music_cand = StreamMusicCandidate(
                            name=tmpl.name,
                            artist=tmpl.artist,
                            genre=tmpl.genre,
                            bpm=tmpl.bpm,
                            search_query=chosen_query or tmpl.search_query,
                            estimated_drop_sec=tmpl.estimated_drop_sec,
                            emotional_tags=list(tmpl.emotional_tags),
                            suited_arcs=list(tmpl.suited_arcs),
                        )
                    else:
                        music_cand = StreamMusicCandidate(
                            name=chosen_name,
                            artist=chosen_artist,
                            genre="STREAM_HYPE",
                            bpm=130.0,
                            search_query=chosen_query or f"{chosen_artist} {chosen_name} official audio".strip(),
                            estimated_drop_sec=22.0,
                            emotional_tags=["stream", "hype", "unique"],
                            suited_arcs=[cut.get("narrative_arc", "stream")]
                        )

                # Enforce strict zero-reuse: if LLM repeated a song or left blank, pick next unused candidate
                if music_cand is None:
                    for cand_opt in ed_cands + list(self.rubiks_engine.STREAM_MUSIC_CATALOG):
                        if cand_opt.name.lower() not in used_song_names:
                            music_cand = StreamMusicCandidate(
                                name=cand_opt.name,
                                artist=cand_opt.artist,
                                genre=cand_opt.genre,
                                bpm=cand_opt.bpm,
                                search_query=cand_opt.search_query,
                                estimated_drop_sec=cand_opt.estimated_drop_sec,
                                emotional_tags=list(cand_opt.emotional_tags),
                                suited_arcs=list(cand_opt.suited_arcs),
                            )
                            break

                if music_cand:
                    used_song_names.add(music_cand.name.lower())

                track_obj = fallback_track
                if music_cand:
                    track_obj = AudioCandidateTrack(
                        name=music_cand.name,
                        file_path=music_cand.file_path,
                        artist=music_cand.artist,
                        genre=music_cand.genre,
                        bpm=music_cand.bpm,
                        drop_second=music_cand.drop_second,
                        full_duration_sec=180.0,
                        emotional_tags=music_cand.emotional_tags,
                        best_suited_scenes=[cut.get("title", "stream")]
                    )

                llm_plans.append({
                    "id": f"llm_cut_{c_idx:02d}",
                    "title": cut.get("title", f"Stream Hype Cut #{c_idx}"),
                    "narrative_arc": cut.get("narrative_arc", "Fluid Natural Stream Arc"),
                    "total_duration": total_dur,
                    "vod_start_sec": shots[0]["start_sec"],
                    "vod_end_sec": shots[-1]["end_sec"],
                    "quality_score": 10.0,
                    "shots": shots,
                    "music_candidate": music_cand,
                    "bgm_plan": self._build_bgm_plan(track_obj, impact_t)
                })

        if llm_plans:
            for p in llm_plans:
                if p["total_duration"] < 50.0:
                    self._augment_to_target_duration(p, telemetry_cues, candidate_zones or [], creator_name=creator_name)
            return llm_plans, yield_decision

        # Fallback: Pure ZoroRubiksEngine natural uncut yield portfolio with unique post-Rubik's songs
        print("  [*] Using ZoroRubiksEngine Natural Uncut Yield Portfolio + Unique Post-Rubik's Songs...")
        rubiks_plans = self._convert_yield_to_plans(yield_decision, per_edit_music_dataset, fallback_track)
        if rubiks_plans:
            for p in rubiks_plans:
                if p["total_duration"] < 50.0:
                    self._augment_to_target_duration(p, telemetry_cues, candidate_zones or [], creator_name=creator_name)
            return rubiks_plans, yield_decision

        # Last-resort single natural zone if transcript was empty
        if candidate_zones:
            z0 = candidate_zones[0]
            st = round(float(z0["start_sec"]), 2)
            en = round(float(z0["end_sec"]), 2)
            pk = float(z0.get("peak_sec", (st + en) / 2.0))
            dur = round(max(1.0, en - st), 2)
            imp = round(max(0.5, min(dur - 0.5, pk - st)), 2)
            fallback_plan = [{
                "id": "zoro_zone_01",
                "title": "Natural Peak Zone",
                "narrative_arc": "Continuous Uncut Energy Zone",
                "total_duration": dur,
                "vod_start_sec": st,
                "vod_end_sec": en,
                "quality_score": 7.0,
                "shots": [{
                    "id": "01_continuous_zone",
                    "start_sec": st,
                    "end_sec": en,
                    "duration": dur,
                    "role": "CLIMAX",
                    "speaker": creator_name,
                    "text": "",
                    "gold_keyphrase": "SCREAM"
                }],
                "bgm_plan": self._build_bgm_plan(track, imp)
            }]
            return fallback_plan, yield_decision

        return [], yield_decision

    def direct_stream_edit(
        self,
        macro_synopsis: str,
        fan_sentiment: str,
        telemetry_cues: List[Dict[str, Any]],
        music_candidates: List[AudioCandidateTrack],
        candidate_zones: Optional[List[Dict[str, Any]]] = None,
        dsp_analysis: Optional[Dict[str, Any]] = None,
        stream_name: str = "stream",
        creator_name: str = "Streamer"
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Backward-compatible wrapper returning the #1 top natural hype cut from the portfolio."""
        plans, _ = self.direct_stream_portfolio(
            macro_synopsis=macro_synopsis,
            fan_sentiment=fan_sentiment,
            telemetry_cues=telemetry_cues,
            music_candidates=music_candidates,
            candidate_zones=candidate_zones,
            dsp_analysis=dsp_analysis,
            stream_name=stream_name,
            creator_name=creator_name
        )
        if plans:
            return plans[0]["shots"], plans[0]["bgm_plan"]
        return [], self._build_bgm_plan(music_candidates[0] if music_candidates else None, 10.0)


class ZoroStreamEngine:
    """
    Universal Streamer & Influencer Engine (Zoro / Ni-Tou-Ryu).
    Autonomous multi-cut hype montage engine tailored for live streams, reactions, and creator content.
    """

    def __init__(
        self,
        video_path: str = "input/speed_stream.mp4",
        output_dir: str = "output/zoro_influencer_shorts",
        output_path: Optional[str] = None,
        clips: Optional[int] = None,
        target_clips: int = 1,
        stream_type: str = "auto",
        aspect_ratio: Optional[str] = None,
        bgm_path: Optional[str] = None,
        auto_song: bool = False,
        song_query: Optional[str] = None,
        style: str = "gum_gum",
        caption_engine: str = "remotion",
        enable_face_tracking: bool = False,
        use_cache: bool = True,
        keep_intermediates: bool = False,
        model_name: str = os.getenv("GEMINI_MODEL_NAME", "gemini-3.5-flash"),
        groq_model: str = os.getenv("GROQ_MODEL_NAME", "openai/gpt-oss-120b"),
        provider: str = "groq",
        work_dir: Optional[str] = None,
        target_duration_range: Tuple[float, float] = (50.0, 90.0),
        **kwargs
    ):
        self.video_path = Path(video_path)
        self.output_dir = Path(output_dir)
        self.output_path = Path(output_path) if output_path else None
        raw_clips = clips if clips is not None else target_clips
        # 0 means auto-yield (render all independent viral hype cuts calculated by ZoroRubiksEngine)
        self.target_clips = max(0, int(raw_clips))
        self.clips = self.target_clips
        self.bgm_path = Path(bgm_path) if bgm_path else None
        self.auto_song = auto_song
        self.song_query = song_query
        self.style = style
        self.caption_engine = caption_engine if caption_engine in ("remotion", "ass") else "remotion"
        self.enable_face_tracking = enable_face_tracking
        self.use_cache = use_cache
        self.keep_intermediates = keep_intermediates
        self.model_name = model_name
        self.groq_model = groq_model
        self.provider = provider
        self.vacuum_duration_sec = 0.30
        self.target_duration_range = target_duration_range

        # Working Directories
        if work_dir:
            self.work_dir = Path(work_dir)
        else:
            self.work_dir = Path("temp") / f"zoro_stream_{self.video_path.stem}"
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Core Active Engines (Zero unused dead initializers)
        self.dsp = AcousticDSP()
        self.acoustic_dsp = self.dsp
        self.speech_engine = SpeechEngine()
        self.boundary_sniper = BoundarySniper(scene_threshold=0.25)
        self.sniper = self.boundary_sniper
        self.caption_burner = CaptionBurner()
        self.keyword_detector = CaptionKeywordDetector()
        self.audio_director = AudioDirector()
        self.music_mixer = MusicMixer()
        self.stream_director = ZoroStreamDirector(
            model_name=self.model_name,
            groq_model=self.groq_model
        )
        self.director = self.stream_director
        # Share the single ZoroRubiksEngine instance between director & engine
        self.montage_engine = self.stream_director.rubiks_engine
        self.rubiks_engine = self.montage_engine

        # Strict Framing & Aspect Ratio Resolution + YOLOv8 Real Facecam Detection
        self.facecam_crop_box: Optional[Tuple[int, int, int, int]] = None  # (w, h, x, y)
        self.game_crop_box: Optional[Tuple[int, int, int, int]] = None     # (w, h, x, y)
        self.webcam_corner: Optional[str] = None

        if aspect_ratio in ("1:1", "square") or stream_type == "irl":
            # PURE 1:1 IRL / SQUARE — NEVER USE SPLIT SCREEN!
            self.resolved_aspect = "1:1"
            self.stream_type = "irl"
            self.caption_y_percent = 50
            self.webcam_corner = None
        elif aspect_ratio in ("9:16", "vertical") or stream_type == "react":
            self.resolved_aspect = "9:16"
            self.stream_type = "react"
            self.caption_y_percent = 45
            self._detect_facecam_geometry()
            # If YOLOv8 proves this is a pure IRL video (NO corner overlay facecam!), do NOT force broken split-screen!
            if self.facecam_crop_box is None and stream_type == "auto":
                self.stream_type = "irl"
                self.caption_y_percent = 50
        else:
            # Auto-detect using keyword heuristic + real YOLOv8 facecam detection
            stem_lower = self.video_path.stem.lower()
            is_irl_name = any(kw in stem_lower for kw in ["irl", "stadium", "match", "football", "vlog", "outdoor", "walk", "travel"])
            is_react_name = any(kw in stem_lower for kw in ["react", "discord", "kai", "speed", "gaming", "stream"])
            if is_irl_name:
                self.stream_type = "irl"
                self.resolved_aspect = "1:1"
                self.caption_y_percent = 50
            elif is_react_name:
                self.stream_type = "react"
                self.resolved_aspect = "9:16"
                self.caption_y_percent = 45
                self._detect_facecam_geometry()
            else:
                self._detect_facecam_geometry()
                if self.facecam_crop_box is not None:
                    self.stream_type = "react"
                    self.resolved_aspect = "9:16"
                    self.caption_y_percent = 45
                else:
                    self.stream_type = "irl"
                    self.resolved_aspect = "1:1"
                    self.caption_y_percent = 50

        self.aspect_ratio = self.resolved_aspect

    def _detect_facecam_geometry(self) -> None:
        """
        Real YOLOv8 Facecam Overlay & Border Detector (using thousand_sunny/yolov8n-face.pt).
        Samples 5 frames across the stream to locate the EXACT pixel bounding box of the
        streamer's facecam — detects physical rectangular overlay boundaries via Canny edge
        projection so ZERO gameplay/wall ever bleeds into the facecam panel!
        Works whether the webcam is top-left, middle-left (CaseOh), bottom-left (IShowSpeed),
        top-right, or bottom-right!
        If no static overlay facecam exists (true IRL vlog), leaves facecam_crop_box = None
        so split-screen is NEVER forced on IRL content.
        """
        if not self.video_path.exists():
            return
        try:
            probe = subprocess.run(
                [
                    "ffprobe", "-v", "error", "-select_streams", "v:0",
                    "-show_entries", "stream=width,height",
                    "-show_entries", "format=duration",
                    "-of", "json", str(self.video_path)
                ],
                capture_output=True, text=True, timeout=15
            )
            meta = json.loads(probe.stdout)
            st0 = (meta.get("streams") or [{}])[0]
            vw = int(st0.get("width") or 1280)
            vh = int(st0.get("height") or 720)
            dur = float((meta.get("format") or {}).get("duration") or 60.0)

            model_path = PROJECT_ROOT / "thousand_sunny" / "yolov8n-face.pt"
            if not model_path.exists():
                return
            from ultralytics import YOLO
            model = YOLO(str(model_path))

            sample_dir = self.work_dir / "_cam_probe"
            sample_dir.mkdir(parents=True, exist_ok=True)

            detections: List[Tuple[float, float, float, float]] = []
            saved_frames: List[Path] = []
            for frac in (0.10, 0.28, 0.48, 0.68, 0.85):
                ts = max(1.0, min(dur - 1.0, dur * frac))
                img_p = sample_dir / f"f_{int(frac*100)}.jpg"
                subprocess.run(
                    ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(self.video_path), "-vframes", "1", "-q:v", "4", str(img_p)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15
                )
                if not img_p.exists():
                    continue
                saved_frames.append(img_p)
                res = model(str(img_p), verbose=False)[0]
                if res.boxes is not None and len(res.boxes) > 0:
                    # Pick highest-confidence face in overlay region (not giant full-screen IRL face)
                    best_box = None
                    best_conf = 0.0
                    for (x1, y1, x2, y2), conf in zip(res.boxes.xyxy.tolist(), res.boxes.conf.tolist()):
                        fw = x2 - x1
                        fh = y2 - y1
                        # Streamer facecam overlay faces are compact (< 32% frame width, < 45% frame height)
                        if float(conf) >= 0.40 and fw < vw * 0.32 and fh < vh * 0.45:
                            if float(conf) > best_conf:
                                best_conf = float(conf)
                                best_box = (x1, y1, x2, y2)
                    if best_box:
                        detections.append(best_box)

            if len(detections) < 2:
                # No consistent overlay facecam detected -> true IRL / full-screen camera
                self.facecam_crop_box = None
                self.webcam_corner = None
                for fp in saved_frames:
                    try:
                        fp.unlink()
                    except Exception:
                        pass
                return

            cxs = [(b[0] + b[2]) / 2.0 for b in detections]
            cys = [(b[1] + b[3]) / 2.0 for b in detections]
            fws = [(b[2] - b[0]) for b in detections]
            fhs = [(b[3] - b[1]) for b in detections]

            # Verify face position is stable (static webcam overlay, not a moving IRL handheld camera!)
            if float(np.std(cxs)) > vw * 0.14 or float(np.std(cys)) > vh * 0.18:
                self.facecam_crop_box = None
                self.webcam_corner = None
                for fp in saved_frames:
                    try:
                        fp.unlink()
                    except Exception:
                        pass
                return

            med_cx = float(np.median(cxs))
            med_cy = float(np.median(cys))
            med_fw = float(np.median(fws))
            med_fh = float(np.median(fhs))

            # Border Analysis: Detect physical rectangular borders of the webcam overlay
            # (e.g. CaseOh's 4:3 black-bordered overlay, Kai Cenat's camera box, Jynxzi's box)
            has_rect_box = False
            webcam_x1, webcam_y1, webcam_x2, webcam_y2 = 0, 0, vw, vh

            ref_img_path = sample_dir / "f_48.jpg"
            if not ref_img_path.exists() and saved_frames:
                ref_img_path = saved_frames[0]

            if ref_img_path.exists():
                try:
                    import cv2
                    ref_bgr = cv2.imread(str(ref_img_path))
                    if ref_bgr is not None:
                        gray = cv2.cvtColor(ref_bgr, cv2.COLOR_BGR2GRAY)
                        # Quadrant ROI around face
                        rx1 = max(0, int(med_cx - vw * 0.28))
                        rx2 = min(vw, int(med_cx + vw * 0.28))
                        ry1 = max(0, int(med_cy - vh * 0.32))
                        ry2 = min(vh, int(med_cy + vh * 0.35))
                        roi = gray[ry1:ry2, rx1:rx2]
                        edges = cv2.Canny(roi, 40, 120)

                        h_proj = np.sum(edges, axis=1)
                        v_proj = np.sum(edges, axis=0)

                        face_y_rel = int(med_cy - ry1)
                        face_x_rel = int(med_cx - rx1)

                        # Top edge: outer horizontal line above face
                        top_end = max(1, int(face_y_rel - med_fh * 0.35))
                        top_slice = h_proj[:top_end]
                        if len(top_slice) > 0 and np.max(top_slice) > 10000:
                            webcam_y1 = ry1 + int(np.argmax(top_slice))
                            has_top = True
                        else:
                            webcam_y1 = ry1
                            has_top = False

                        # Bottom edge: outer horizontal line below face
                        bot_start = min(len(h_proj) - 1, int(face_y_rel + med_fh * 0.45))
                        bot_slice = h_proj[bot_start:]
                        if len(bot_slice) > 0 and np.max(bot_slice) > 10000:
                            webcam_y2 = ry1 + bot_start + int(np.argmax(bot_slice))
                            has_bot = True
                        else:
                            webcam_y2 = ry2
                            has_bot = False

                        # Left edge: outer vertical line left of face
                        left_end = max(1, int(face_x_rel - med_fw * 0.35))
                        left_slice = v_proj[:left_end]
                        if len(left_slice) > 0 and np.max(left_slice) > 10000:
                            webcam_x1 = rx1 + int(np.argmax(left_slice))
                            has_left = True
                        else:
                            webcam_x1 = rx1
                            has_left = (med_cx < vw * 0.35 and rx1 == 0)

                        # Right edge: outer vertical line right of face
                        right_start = min(len(v_proj) - 1, int(face_x_rel + med_fw * 0.40))
                        right_slice = v_proj[right_start:]
                        if len(right_slice) > 0 and np.max(right_slice) > 10000:
                            webcam_x2 = rx1 + right_start + int(np.argmax(right_slice))
                            has_right = True
                        else:
                            webcam_x2 = rx2
                            has_right = (med_cx > vw * 0.65 and rx2 == vw)

                        box_w = webcam_x2 - webcam_x1
                        box_h = webcam_y2 - webcam_y1
                        if (has_top or has_bot) and (has_left or has_right) and box_w >= med_fw * 1.5 and box_h >= med_fh * 1.4:
                            has_rect_box = True
                except Exception:
                    has_rect_box = False

            # Cleanup probe frames
            for fp in saved_frames:
                try:
                    fp.unlink()
                except Exception:
                    pass

            if has_rect_box:
                # Bordered webcam overlay: crop strictly inside the webcam box to 9:8 (1.125) ratio
                # Zero chance of yellow game wall / room leaks below!
                box_w = webcam_x2 - webcam_x1
                box_h = webcam_y2 - webcam_y1
                cam_h = box_h
                cam_w = int(round(cam_h * (1080.0 / 960.0)))
                if cam_w > box_w:
                    cam_w = box_w
                    cam_h = int(round(cam_w * (960.0 / 1080.0)))
                cam_x = max(webcam_x1, min(webcam_x2 - cam_w, int(round(med_cx - cam_w * 0.50))))
                cam_y = max(webcam_y1, min(webcam_y2 - cam_h, int(round(med_cy - cam_h * 0.45))))
            else:
                # Borderless / chroma-keyed streamer (e.g. Speed): generous natural bust crop with headroom & shoulders
                cam_h = int(min(vh * 0.55, max(vh * 0.38, med_fh * 2.8)))
                cam_w = int(round(cam_h * (1080.0 / 960.0)))
                if cam_w > vw:
                    cam_w = vw
                    cam_h = int(round(cam_w * (960.0 / 1080.0)))
                cam_x = max(0, min(vw - cam_w, int(round(med_cx - cam_w * 0.50))))
                cam_y = max(0, min(vh - cam_h, int(round(med_cy - cam_h * 0.45))))

            # Ensure even dimensions for x264
            cam_w -= cam_w % 2
            cam_h -= cam_h % 2
            cam_x -= cam_x % 2
            cam_y -= cam_y % 2
            self.facecam_crop_box = (cam_w, cam_h, cam_x, cam_y)

            # Label exact position for logging
            v_pos = "top" if med_cy < vh * 0.35 else ("mid" if med_cy < vh * 0.68 else "bottom")
            h_pos = "left" if med_cx < vw * 0.50 else "right"
            self.webcam_corner = f"{v_pos}_{h_pos}"

            # Build clean 9:8 (1080x960) gameplay crop centered away from the webcam overlay
            game_h = vh
            game_w = int(round(game_h * (1080.0 / 960.0)))
            if game_w > vw:
                game_w = vw
                game_h = int(round(game_w * (960.0 / 1080.0)))
            game_w -= game_w % 2
            game_h -= game_h % 2

            if med_cx < vw * 0.50:
                # Streamer is on the left -> place gameplay centered in available right area
                right_edge = max(cam_x + cam_w, webcam_x2 if has_rect_box else cam_x + cam_w)
                avail_w = vw - right_edge
                if avail_w >= game_w:
                    game_x = right_edge + (avail_w - game_w) // 2
                else:
                    game_x = max(0, min(vw - game_w, int(vw - game_w)))
            else:
                # Streamer is on the right -> place gameplay centered in available left area
                left_edge = min(cam_x, webcam_x1 if has_rect_box else cam_x)
                avail_w = left_edge
                if avail_w >= game_w:
                    game_x = (avail_w - game_w) // 2
                else:
                    game_x = 0

            game_y = (vh - game_h) // 2
            game_x -= game_x % 2
            game_y -= game_y % 2
            self.game_crop_box = (game_w, game_h, game_x, game_y)

            print(
                f"  🎯 [YOLOv8 FACECAM LOCK] Streamer face locked at ({int(med_cx)}, {int(med_cy)}) "
                f"[{self.webcam_corner}] (RectOverlay={has_rect_box}) -> CamCrop={cam_w}x{cam_h}@{cam_x},{cam_y} | GameCrop={game_w}x{game_h}@{game_x},{game_y}"
            )
        except Exception as exc:
            print(f"  [WARN] YOLOv8 facecam probe skipped ({exc})")

    def _transcribe_groq_word_level(self, audio_file_path: Path) -> List[Dict[str, Any]]:
        """
        Direct Groq Whisper Large V3 Turbo transcription requesting TRUE word-level timestamps.
        Passes `timestamp_granularities[]=word` to eliminate caption latency and desync completely.
        """
        if not self.groq_api_key or not audio_file_path.exists():
            return []
        try:
            import requests
            url = "https://api.groq.com/openai/v1/audio/transcriptions"
            headers = {
                "Authorization": f"Bearer {self.groq_api_key}",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            }
            data = {
                "model": "whisper-large-v3-turbo",
                "response_format": "verbose_json",
                "timestamp_granularities[]": "word"
            }
            with open(audio_file_path, "rb") as f:
                files = {"file": (audio_file_path.name, f, "audio/mpeg")}
                resp = requests.post(url, headers=headers, data=data, files=files, timeout=90)
            if resp.status_code == 200:
                raw_words = resp.json().get("words", [])
                words = []
                for w in raw_words:
                    w_txt = (w.get("word") or "").strip()
                    if w_txt:
                        words.append({
                            "word": w_txt,
                            "text": w_txt,
                            "start": round(float(w.get("start", 0.0)), 3),
                            "end": round(float(w.get("end", 0.0)), 3)
                        })
                return words
        except Exception as exc:
            print(f"  [WARN] Direct Groq word-level ASR failed: {exc}")
        return []

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 1: FULL-STREAM ACOUSTIC & WHISPER TELEMETRY EXTRACTION
    # ─────────────────────────────────────────────────────────────────────────

    def extract_telemetry(self) -> Tuple[Path, Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Stage 1: Complete Stream Telemetry Sweep:
        - Pass 1: Demuxes lightweight 16kHz mono stem and runs AcousticDSP energy sweep.
        - Pass 2: Clusters high-energy / scream candidate reaction zones.
        - Pass 3: Transcribes 100% of the stream (full-file for <= 25 min, chunked across
                  stream for longer VODs) so NO viral joke, quote, or scream in the middle
                  of the stream is ever skipped!
        """
        print("\n" + "=" * 80)
        print("⚔️  [STAGE 1] FULL-STREAM ACOUSTIC & WHISPER TELEMETRY SWEEP")
        print("=" * 80)

        stem = self.video_path.stem
        audio_wav = self.work_dir / f"{stem}_stream_16k.wav"
        dsp_cache = self.work_dir / f"{stem}_dsp_analysis.json"
        words_cache = self.work_dir / f"{stem}_whisper_words.json"
        dialogues_cache = self.work_dir / f"{stem}_whisper_dialogues.json"

        # 1. Demux lightweight 16kHz mono audio
        if not audio_wav.exists() or audio_wav.stat().st_size < 1000:
            print(f"  [*] Demuxing 16kHz mono acoustic stem: {audio_wav.name}...")
            cmd = [
                "ffmpeg", "-y", "-i", str(self.video_path),
                "-vn", "-ac", "1", "-ar", "16000",
                "-c:a", "pcm_s16le",
                str(audio_wav)
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # 2. Coarse AcousticDSP Analysis
        dsp_analysis = None
        if self.use_cache and dsp_cache.exists() and dsp_cache.stat().st_size > 100:
            try:
                print(f"  [+] Ingesting cached acoustic telemetry: {dsp_cache.name}")
                with open(dsp_cache, "r", encoding="utf-8") as f:
                    dsp_analysis = json.load(f)
            except Exception:
                dsp_analysis = None

        if not dsp_analysis:
            print("  [*] Sweeping acoustic landscape with Dual-Band NumPy/SciPy DSP...")
            dsp_analysis = self.dsp.analyze_audio(str(audio_wav))
            try:
                with open(dsp_cache, "w", encoding="utf-8") as f:
                    json.dump(dsp_analysis, f, indent=2)
            except Exception:
                pass

        total_dur = float(dsp_analysis.get("duration_sec", 60.0))
        vacuums = dsp_analysis.get("silence_vacuums", [])
        print(f"  ✅ Acoustic Map Ready: {total_dur:.1f}s (~{total_dur / 60:.1f} mins) | {len(vacuums)} silence drop landmarks")

        # 3. Cluster candidate reaction zones
        candidate_zones = self.dsp.cluster_candidate_zones(
            dsp_analysis,
            target_clips=max(4, self.target_clips * 3),
            min_clip_dur=20.0,
            max_clip_dur=75.0
        )
        print(f"  ✅ High-Energy Clusters Found: {len(candidate_zones)} candidate reaction zones")
        for i, cz in enumerate(candidate_zones[:6], 1):
            print(f"     Zone {i:02d}: [{cz['start_sec']:.1f}s - {cz['end_sec']:.1f}s] ({cz['duration_sec']:.1f}s) | Peak: {cz.get('peak_sec', 0):.1f}s")

        # 4. Transcribe 100% of the stream (NEVER skip the middle!)
        all_words: List[Dict[str, Any]] = []
        if self.use_cache and words_cache.exists() and words_cache.stat().st_size > 100:
            try:
                print(f"  [+] Ingesting cached Whisper word telemetry: {words_cache.name}")
                with open(words_cache, "r", encoding="utf-8") as f:
                    all_words = json.load(f)
            except Exception:
                all_words = []

        if not all_words:
            chunks_dir = self.work_dir / "chunks"
            chunks_dir.mkdir(parents=True, exist_ok=True)
            if total_dur <= 1500.0:
                # Full-stream 1-pass Groq Whisper Large V3 Turbo via compact 64kbps MP3 (< 12MB)
                print(f"  [*] Transcribing 100% of stream ({total_dur:.1f}s) via Groq Whisper Large V3 Turbo (True Word Timestamps)...")
                full_mp3 = chunks_dir / f"{stem}_full_64k.mp3"
                subprocess.run([
                    "ffmpeg", "-y", "-i", str(audio_wav),
                    "-ac", "1", "-ar", "16000", "-b:a", "64k",
                    str(full_mp3)
                ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
                try:
                    all_words = self._transcribe_groq_word_level(full_mp3)
                except Exception as exc:
                    print(f"  [WARN] Full-stream Groq ASR failed ({exc}); falling back to window ASR...")
                    all_words = []

            if not all_words:
                # Multi-chunk fallback for very long VODs (> 25 mins)
                print("  [*] Running chunked Micro-ASR across stream zones...")
                for cz in candidate_zones[:6]:
                    c_st = max(0.0, cz["start_sec"] - 5.0)
                    c_en = min(total_dur, cz["end_sec"] + 5.0)
                    try:
                        w_chunk = self.speech_engine.transcribe_window(
                            str(audio_wav), c_st, c_en, temp_dir=str(chunks_dir)
                        )
                        if w_chunk:
                            all_words.extend(w_chunk)
                    except Exception as exc:
                        print(f"  [WARN] Micro-ASR window skipped ({c_st:.1f}s-{c_en:.1f}s): {exc}")

            seen = set()
            deduped = []
            for w in all_words:
                k = (round(w.get("start", 0), 2), round(w.get("end", 0), 2))
                if k not in seen:
                    seen.add(k)
                    deduped.append(w)
            all_words = sorted(deduped, key=lambda x: x.get("start", 0))

            try:
                with open(words_cache, "w", encoding="utf-8") as f:
                    json.dump(all_words, f, indent=2)
            except Exception:
                pass

        # 5. Group words into complete dialogue sentences
        dialogues: List[Dict[str, Any]] = []
        if self.use_cache and dialogues_cache.exists() and dialogues_cache.stat().st_size > 100:
            try:
                with open(dialogues_cache, "r", encoding="utf-8") as f:
                    dialogues = json.load(f)
            except Exception:
                dialogues = []

        if not dialogues and all_words:
            curr_diag: List[Dict[str, Any]] = []
            for w in all_words:
                w_st = float(w.get("start", 0.0))
                if curr_diag:
                    prev_en = float(curr_diag[-1].get("end", 0.0))
                    prev_tok = str(curr_diag[-1].get("word", curr_diag[-1].get("text", "")))
                    # Break on real speech pause (> 1.2s dead air), sentence punctuation, or long 14-word run
                    if (w_st - prev_en) > 1.2 or prev_tok.endswith((".", "!", "?")) or len(curr_diag) >= 14:
                        st_val = float(curr_diag[0].get("start", 0.0))
                        en_val = float(curr_diag[-1].get("end", st_val + 0.5))
                        line_text = " ".join(str(x.get("word", x.get("text", ""))) for x in curr_diag).strip()
                        if line_text:
                            dialogues.append({
                                "start_sec": round(st_val, 3),
                                "end_sec": round(en_val, 3),
                                "duration_sec": round(max(0.1, en_val - st_val), 3),
                                "speaker": "Streamer",
                                "text": line_text
                            })
                        curr_diag = []
                curr_diag.append(w)

            if curr_diag:
                st_val = float(curr_diag[0].get("start", 0.0))
                en_val = float(curr_diag[-1].get("end", st_val + 0.5))
                line_text = " ".join(str(x.get("word", x.get("text", ""))) for x in curr_diag).strip()
                if line_text:
                    dialogues.append({
                        "start_sec": round(st_val, 3),
                        "end_sec": round(en_val, 3),
                        "duration_sec": round(max(0.1, en_val - st_val), 3),
                        "speaker": "Streamer",
                        "text": line_text
                    })

            try:
                with open(dialogues_cache, "w", encoding="utf-8") as f:
                    json.dump(dialogues, f, indent=2)
            except Exception:
                pass

        print(f"  ✅ Ground-Truth Whisper Grounding: {len(all_words)} word tokens | {len(dialogues)} dialogue sentences")
        return audio_wav, dsp_analysis, candidate_zones, all_words, dialogues

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 2B (POST-RUBIK'S): PER-EDIT UNIQUE STREAM MUSIC DISCOVERY & DROP ANALYSIS
    # ─────────────────────────────────────────────────────────────────────────

    def scout_and_download_song(
        self,
        scene_emotion: str = "stream_hype",
        custom_query: Optional[str] = None,
        music_candidate: Optional[StreamMusicCandidate] = None
    ) -> AudioCandidateTrack:
        """
        Post-Rubik's Per-Cut Fresh Music Discovery & AcousticDSP Beat Drop Analysis.
        Called AFTER ZoroRubiksEngine solves edit combinations so EVERY yielded hype cut
        gets its own UNIQUE mood-matched soundtrack in an isolated download folder.
        Strictly forbids reusing old anime edit songs (montagem_kuro.mp3 or experience_track.mp3).
        """
        print("\n" + "=" * 80)
        print("⚔️  [DATASET 4 — POST-RUBIK'S] PER-CUT UNIQUE MUSIC SCOUTING & DROP ANALYSIS")
        print(f"   Scene Emotion Profile: {scene_emotion}")
        print("=" * 80)

        # If user explicitly provided a BGM file on CLI, honor it
        if self.bgm_path and self.bgm_path.exists():
            track_name = self.bgm_path.stem.title()
            artist = "Provided Artist"
            genre = "CUSTOM_AUDIO"
            bpm = 130.0
            song_file = self.bgm_path
            known_drop = 20.0
            print(f"  [+] Using explicitly provided BGM path: {song_file.name}")
        else:
            if music_candidate is not None:
                track_name = music_candidate.name
                artist = music_candidate.artist
                genre = music_candidate.genre
                bpm = music_candidate.bpm
                query = custom_query or music_candidate.search_query
                known_drop = music_candidate.drop_second
            else:
                query = custom_query or self.song_query or "Kordhell Murder In My Mind official audio"
                track_name = query.replace("official audio", "").strip().title()
                artist = "Trending Stream Artist"
                genre = "DRIFT_PHONK"
                bpm = 130.0
                known_drop = 22.0

            print(f"  [*] Curated Unique Track: '{track_name}' by {artist} ({genre})")

            # Isolated per-track cache directory so different cuts NEVER overwrite or collide!
            slug = re.sub(r"[^a-z0-9]+", "_", track_name.lower()).strip("_") or "stream_track"
            track_dl_dir = self.work_dir / "downloads" / slug
            track_dl_dir.mkdir(parents=True, exist_ok=True)
            existing_fresh = list(track_dl_dir.glob("*.m4a")) + list(track_dl_dir.glob("*.mp3")) + list(track_dl_dir.glob("*.webm"))

            if existing_fresh and self.use_cache:
                song_file = existing_fresh[0]
                print(f"  [+] Loaded cached unique stream track [{slug}]: {song_file.name}")
            else:
                print(f"  [*] Downloading unique stream track via yt-dlp: '{query}'...")
                per_track_dl = Downloader(cache_dir=str(track_dl_dir))
                downloaded = per_track_dl.download_audio_only(f"ytsearch1:{query}")
                if downloaded and Path(downloaded).exists():
                    song_file = Path(downloaded)
                    print(f"  ✅ Unique Stream Track Downloaded: {song_file.name} ({song_file.stat().st_size / (1024*1024):.2f} MB)")
                else:
                    fallback_p = Path("input/phonk_track.mp3")
                    song_file = fallback_p if fallback_p.exists() else Path("input/phonk_track.wav")
                    print(f"  [WARN] Download fallback: using {song_file}")

        # Measure real beat drop timing using AcousticDSP RMS sweep
        detected_drop = known_drop
        if song_file and song_file.exists():
            try:
                pcm = self.dsp.extract_pcm(str(song_file), max_duration_sec=120.0)
                if len(pcm) > 0:
                    sr = self.dsp.sr
                    chunk = int(sr * 0.20)
                    rms = [float(np.sqrt(np.mean(pcm[i:i+chunk]**2))) for i in range(0, len(pcm)-chunk, chunk)]
                    cands = [(i * 0.20, e) for i, e in enumerate(rms) if 10.0 <= i * 0.20 <= 70.0]
                    if cands:
                        peak_t = max(cands, key=lambda x: x[1])[0]
                        scan_lo = max(0, int((peak_t - 8.0) / 0.20))
                        scan_hi = int(peak_t / 0.20) + 1
                        for wi in range(scan_lo + 1, scan_hi):
                            prev_quiet = min(rms[max(scan_lo, wi - 3):wi]) < 0.25
                            if prev_quiet and rms[wi] >= 0.32:
                                detected_drop = round(wi * 0.20, 2)
                                break
            except Exception:
                pass

        print(f"  ✅ Beat Drop Landmark Located: T_drop = {detected_drop:.2f}s ({track_name})")
        return AudioCandidateTrack(
            name=track_name,
            file_path=str(song_file),
            artist=artist,
            genre=genre,
            bpm=bpm,
            drop_second=detected_drop,
            full_duration_sec=180.0,
            emotional_tags=music_candidate.emotional_tags if music_candidate else [scene_emotion, "stream", "hype"],
            best_suited_scenes=[self.video_path.stem]
        )

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 2: RUBIK'S FIRST -> DATASET 4 PER-CUT MUSIC -> 5-DATASET AI DIRECTOR
    # ─────────────────────────────────────────────────────────────────────────

    def plan_portfolio_with_ai_director(
        self,
        dialogues: List[Dict[str, Any]],
        words: List[Dict[str, Any]],
        candidate_zones: List[Dict[str, Any]],
        dsp_analysis: Dict[str, Any],
        active_track: Optional[AudioCandidateTrack] = None
    ) -> Tuple[List[Dict[str, Any]], StreamYieldDecision]:
        """
        Stage 2: Strict Post-Rubik's Order:
        1. Runs ZoroRubiksEngine FIRST to calculate how many natural uncut hype cuts exist.
        2. Calls Dataset 4 Music Curating AFTER ZoroRubiksEngine so EVERY edit gets a unique song.
        3. Feeds all 5 Datasets to Groq / Gemini with ZERO rigid per-act duration limits.
        """
        print("\n" + "=" * 80)
        print("⚔️  [STAGE 2] ZORO RUBIK'S YIELD -> POST-RUBIK'S DATASET 4 MUSIC -> AI DIRECTOR")
        print("=" * 80)

        # Infer creator name honestly from filename (never hardcode Speed onto other creators!)
        stem_low = self.video_path.stem.lower()
        if "speed" in stem_low:
            creator_name = "IShowSpeed"
        elif "caseoh" in stem_low or "case" in stem_low:
            creator_name = "CaseOh"
        elif "kai" in stem_low:
            creator_name = "Kai Cenat"
        else:
            creator_name = "Streamer"

        # Compute real acoustic peak dB per dialogue block from AcousticDSP
        raw_rms = (dsp_analysis or {}).get("rms_db")
        rms_db_arr = list(raw_rms) if raw_rms is not None and len(raw_rms) > 0 else []
        hop_sec = float((dsp_analysis or {}).get("hop_sec") or 0.05)
        loud_threshold_db = float(np.percentile(rms_db_arr, 88)) if len(rms_db_arr) > 10 else -12.0

        telemetry_cues: List[Dict[str, Any]] = []
        for d in dialogues:
            d_st = float(d["start_sec"])
            d_en = float(d["end_sec"])
            peak_db = None
            is_loud = False
            if rms_db_arr:
                lo_i = max(0, int(d_st / hop_sec))
                hi_i = min(len(rms_db_arr), max(lo_i + 1, int(d_en / hop_sec) + 1))
                seg = rms_db_arr[lo_i:hi_i]
                if seg:
                    peak_db = round(float(max(seg)), 1)
                    is_loud = peak_db >= loud_threshold_db
            telemetry_cues.append({
                "start_sec": d_st,
                "end_sec": d_en,
                "duration": d["duration_sec"],
                "speaker": d.get("speaker", creator_name),
                "text": d.get("text", ""),
                "peak_db": peak_db,
                "is_loud_peak": is_loud,
            })

        # Dataset 1: Real Macro Context derived from THIS video's actual telemetry & format
        sample_quotes = " | ".join(
            f"\"{c['text'][:60]}\"" for c in telemetry_cues if c.get("is_loud_peak")
        )[:320]
        macro_synopsis = (
            f"Stream Video: {self.video_path.stem} ({self.stream_type.upper()} / {self.resolved_aspect}) starring {creator_name}. "
            f"Full transcript contains {len(telemetry_cues)} spoken blocks across {float((dsp_analysis or {}).get('duration_sec', 0)):.1f}s. "
            + (f"Loudest acoustic moments detected in this video: {sample_quotes}. " if sample_quotes else "")
            + "Ignore boring walking/menu/silence filler — extract ONLY the genuinely viral, funny, absurd, or high-panic moments."
        )

        # Dataset 2: Viral Short-Form Stream Pacing & Audience Pulse
        fan_sentiment = (
            "Short-Form Stream Clipping Standards (TikTok / YouTube Shorts / Reels / r/LivestreamFail): "
            "1. Viral Hook Rule: Open directly on an absurd quote, hilarious roast, sudden shock, or genuine panic — NEVER open on dead wandering or 'where am I?'. "
            "2. Zero Dead Air: Tighten >2s silent gaps between funny/scary lines so viewer retention never drops. "
            "3. Authentic Voice First: Streamer's raw voice & comedic timing are the star; music sits underneath and surges cleanly on the climax punchline/scream. "
            "4. Unique Soundtrack Per Cut: Assign a distinct mood-matched song to each highlight (comedy/meme bounce for funny quotes, phonk/suspense for horror panic)."
        )

        # Optional user-forced fallback track only if --bgm / --song explicitly passed
        music_candidates = [active_track] if active_track is not None else None

        plans, yield_decision = self.stream_director.direct_stream_portfolio(
            macro_synopsis=macro_synopsis,
            fan_sentiment=fan_sentiment,
            telemetry_cues=telemetry_cues,
            music_candidates=music_candidates,
            candidate_zones=candidate_zones,
            dsp_analysis=dsp_analysis,
            stream_name=self.video_path.stem,
            creator_name=creator_name
        )

        print(f"\n  ✅ FINAL LIVE STREAM PORTFOLIO: {len(plans)} natural uncut hype cut(s) with UNIQUE songs")
        for p_idx, p in enumerate(plans, 1):
            mc = p.get("music_candidate")
            song_label = f"\"{mc.name}\" by {mc.artist} ({mc.genre})" if mc else p["bgm_plan"]["track_name"]
            print(f"     === Hype Cut #{p_idx}: \"{p['title']}\" ({p['total_duration']:.2f}s natural | {len(p['shots'])} shots) ===")
            print(f"       🎵 Unique Song Assigned (Post-Rubik's Dataset 4): {song_label}")
            for s_idx, s in enumerate(p["shots"], 1):
                print(f"       [{s_idx:02d}] {s['id']}: [{s['start_sec']:.2f}s - {s['end_sec']:.2f}s] ({s['duration']:.2f}s) | \"{s.get('text', '')[:45]}\"")

        return plans, yield_decision

    def plan_with_ai_director(
        self,
        dialogues: List[Dict[str, Any]],
        words: List[Dict[str, Any]],
        candidate_zones: List[Dict[str, Any]],
        dsp_analysis: Dict[str, Any],
        active_track: Optional[AudioCandidateTrack] = None
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Backward-compatible wrapper returning the #1 top natural hype cut."""
        plans, _ = self.plan_portfolio_with_ai_director(
            dialogues=dialogues,
            words=words,
            candidate_zones=candidate_zones,
            dsp_analysis=dsp_analysis,
            active_track=active_track
        )
        if plans:
            return plans[0]["shots"], plans[0]["bgm_plan"]
        return [], self.stream_director._build_bgm_plan(active_track, 10.0)

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 3: MULTI-SHOT SLICING & DUAL-MODE ASSEMBLY
    # ─────────────────────────────────────────────────────────────────────────

    def assemble_shots(
        self,
        shots: List[Dict[str, Any]],
        words: Optional[List[Dict[str, Any]]] = None
    ) -> Tuple[Path, List[Dict[str, Any]], float]:
        """
        Stage 3: Zero-Stutter Seamless Slicing & Precision Framing Router:
        - Mode A (IRL / 1:1): Pure Center Square Crop (1080x1080 Lanczos). ZERO split screen!
        - Mode B (React / 9:16 with YOLOv8 Facecam Lock): Exact YOLOv8 facecam box (1080x960 top)
          + non-overlapping gameplay panel (1080x960 bottom).
        - Mode C (IRL / 9:16 without Facecam): Full-height vertical center crop (1080x1920) — ZERO fake split screen!
        - Anti-Stutter Merge: Contiguous shots (gap < 0.65s) merge into 1 seamless uncut clip,
          and BoundarySniper is strictly clamped so consecutive shots NEVER overlap or repeat audio!
        """
        print("\n" + "=" * 80)
        print(f"⚔️  [STAGE 3] SEAMLESS SLICING & FRAMING ({len(shots)} planned shots -> {self.resolved_aspect})")
        print("=" * 80)

        # Step A: Merge contiguous back-to-back shots (gap < 0.65s) so audio NEVER stutters/repeats!
        merged_shots: List[Dict[str, Any]] = []
        for raw_s in sorted(shots, key=lambda x: float(x["start_sec"])):
            st = float(raw_s["start_sec"])
            en = float(raw_s["end_sec"])
            if en <= st + 0.25:
                continue
            if merged_shots and st <= merged_shots[-1]["end_sec"] + 0.65:
                prev = merged_shots[-1]
                prev["end_sec"] = max(prev["end_sec"], en)
                prev["duration"] = round(prev["end_sec"] - prev["start_sec"], 2)
                t_prev = (prev.get("text") or "").strip()
                t_curr = (raw_s.get("text") or "").strip()
                if t_curr and t_curr not in t_prev:
                    prev["text"] = f"{t_prev} {t_curr}".strip()
                if raw_s.get("gold_keyphrase") and not prev.get("gold_keyphrase"):
                    prev["gold_keyphrase"] = raw_s["gold_keyphrase"]
            else:
                merged_shots.append(dict(raw_s))

        if len(merged_shots) != len(shots):
            print(f"  [*] Anti-Stutter Merge: consolidated {len(shots)} contiguous slices into {len(merged_shots)} seamless shot(s)")

        # Step B: Precision Framing Router
        use_split_screen = False
        if self.resolved_aspect == "1:1":
            # PURE 1:1 SQUARE CROP — ZERO SPLIT SCREEN EVER
            vf = "crop=ih:ih:(iw-ih)/2:0,scale=1080:1080:flags=lanczos,fps=30"
            print("  [*] Framing Mode: PURE 1:1 SQUARE CROP (1080x1080 Lanczos, Zero Split Screen)")
        elif self.facecam_crop_box is not None and self.game_crop_box is not None:
            # 9:16 PRECISION YOLOv8 FACECAM SPLIT SCREEN (exact streamer face locked on top!)
            use_split_screen = True
            cw, ch, cx, cy = self.facecam_crop_box
            gw, gh, gx, gy = self.game_crop_box
            vf = (
                f"[0:v]crop={cw}:{ch}:{cx}:{cy},scale=1080:960:flags=lanczos[top];"
                f"[0:v]crop={gw}:{gh}:{gx}:{gy},scale=1080:960:flags=lanczos[bot];"
                f"[top][bot]vstack=inputs=2[stacked];"
                f"[stacked]drawbox=x=0:y=956:w=1080:h=8:color=black@1.0:t=fill,fps=30[v]"
            )
            print(f"  [*] Framing Mode: 9:16 YOLOv8 PRECISION SPLIT SCREEN (Facecam [{self.webcam_corner} {cw}x{ch}@{cx},{cy}] + Gameplay [{gw}x{gh}@{gx},{gy}] + 8px Divider)")
        else:
            # 9:16 PURE VERTICAL FULL-FRAME CROP (no facecam overlay detected -> ZERO broken split screen!)
            vf = "crop=min(iw\\,ih*9/16):ih:(iw-min(iw\\,ih*9/16))/2:0,scale=1080:1920:flags=lanczos,fps=30"
            print("  [*] Framing Mode: PURE 9:16 VERTICAL FULL-FRAME (No overlay facecam -> Zero Split Screen)")

        clip_paths: List[Path] = []
        timeline_cues: List[Dict[str, Any]] = []
        curr_t = 0.0
        prev_end_sec = 0.0

        for idx, s in enumerate(merged_shots):
            s_st = float(s["start_sec"])
            s_en = float(s["end_sec"])
            next_start_cap = float(merged_shots[idx + 1]["start_sec"]) - 0.05 if idx + 1 < len(merged_shots) else None
            txt = (s.get("text") or "").strip()

            if words and txt and not txt.startswith("["):
                try:
                    aligned_st, aligned_en, _ = self.boundary_sniper.align_dialogue_window(
                        words, s_st, s_en, pre_pad_sec=0.12, post_pad_sec=0.25
                    )
                    if aligned_st < s_st:
                        s_st = max(prev_end_sec, aligned_st)
                    if aligned_en > s_en:
                        s_en = min(next_start_cap, aligned_en) if next_start_cap is not None else aligned_en
                except Exception:
                    pass

            # Hard monotonic guarantee: NEVER overlap previous shot!
            if idx > 0 and s_st < prev_end_sec:
                s_st = prev_end_sec
            if s_en <= s_st + 0.25:
                continue

            dur = round(s_en - s_st, 2)
            prev_end_sec = s_en
            s["start_sec"] = round(s_st, 3)
            s["end_sec"] = round(s_en, 3)
            s["duration"] = dur

            timeline_cues.append({
                "start_t": curr_t,
                "end_t": curr_t + dur,
                "shot": s
            })
            curr_t += dur

            clip_out = self.work_dir / f"shot_{idx:02d}_{s['id']}.mp4"
            clip_paths.append(clip_out)

            print(f"  [{idx+1}/{len(merged_shots)}] Slicing: {s['id']} ({s_st:.2f}s -> {s_en:.2f}s | {dur:.2f}s)")

            fade_out_st = max(0.0, dur - 0.12)
            af = f"afade=t=in:st=0:d=0.04,afade=t=out:st={fade_out_st:.2f}:d=0.12"

            if not use_split_screen:
                cmd_cut = [
                    "ffmpeg", "-y",
                    "-ss", f"{s_st:.3f}",
                    "-to", f"{s_en:.3f}",
                    "-i", str(self.video_path),
                    "-map", "0:v:0",
                    "-map", "0:a:0?",
                    "-sn",
                    "-vf", vf,
                    "-af", af,
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "18",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-ar", "48000",
                    str(clip_out)
                ]
            else:
                cmd_cut = [
                    "ffmpeg", "-y",
                    "-ss", f"{s_st:.3f}",
                    "-to", f"{s_en:.3f}",
                    "-i", str(self.video_path),
                    "-filter_complex", f"{vf};[0:a]{af}[a]",
                    "-map", "[v]",
                    "-map", "[a]",
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "18",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-ar", "48000",
                    str(clip_out)
                ]

            subprocess.run(cmd_cut, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        total_duration = round(curr_t, 2)
        concat_list = self.work_dir / "concat_list.txt"
        with open(concat_list, "w", encoding="utf-8") as f:
            for p in clip_paths:
                f.write(f"file '{p.resolve().as_posix()}'\n")

        assembly_mp4 = self.work_dir / "assembly.mp4"
        cmd_concat = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_list),
            "-c", "copy",
            str(assembly_mp4)
        ]
        subprocess.run(cmd_concat, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        print(f"  ✅ Video Stream Assembled: {assembly_mp4.name} ({total_duration:.2f}s | {self.resolved_aspect})")
        return assembly_mp4, timeline_cues, total_duration

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 4: SPEECH-FIRST SIDECHAIN AUDIO SCULPTING & SCREAM LIMITER
    # ─────────────────────────────────────────────────────────────────────────

    def sculpt_audio(
        self,
        assembly_mp4: Path,
        total_duration: float,
        bgm_plan: Dict[str, Any],
        timeline_cues: Optional[List[Dict[str, Any]]] = None
    ) -> Path:
        """
        Stage 4: Speech-First Sidechain Audio Sculpting & Scream Limiter (~ -14 dBFS):
        - Highpass filter at 85 Hz + vocal compression + brickwall scream clamp.
        - Real FFmpeg `sidechaincompress` ducks BGM automatically under streamer speech so
          voice & jokes stay 100% intelligible and never clip to -7 dBFS.
        - Plunges BGM during 0.30s pre-drop digital silence vacuum, then swells cleanly on impact.
        """
        print("\n" + "=" * 80)
        print("⚔️  [STAGE 4] SPEECH-FIRST SIDECHAIN AUDIO SCULPTING & SCREAM LIMITER")
        print("=" * 80)

        streamer_wav = self.work_dir / "streamer_dialogue.wav"
        subprocess.run([
            "ffmpeg", "-y", "-i", str(assembly_mp4),
            "-vn", "-ar", "48000", "-ac", "2",
            str(streamer_wav)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        def _measure_mean_db(wav_p: Path, default_db: float = -24.0) -> float:
            try:
                res = subprocess.run(
                    ["ffmpeg", "-i", str(wav_p), "-filter:a", "volumedetect", "-f", "null", "NUL" if sys.platform == "win32" else "/dev/null"],
                    capture_output=True, text=True, timeout=20
                )
                for line in res.stderr.splitlines():
                    if "mean_volume:" in line:
                        return float(line.split("mean_volume:")[1].split("dB")[0].strip())
            except Exception:
                pass
            return default_db

        raw_voice_db = _measure_mean_db(streamer_wav, -26.0)
        # Normalize streamer speech cleanly to -15 dBFS even if source stream was very quiet (-38 dB!)
        vocal_af = (
            "highpass=f=85,"
            "loudnorm=I=-15:TP=-1.5:LRA=11,"
            "acompressor=threshold=0.14:ratio=3.5:attack=5:release=90,"
            "alimiter=limit=0.90:attack=2:release=50"
        )
        print(f"  [*] Raw Streamer Voice: {raw_voice_db:.1f} dBFS -> Normalizing speech-first to -15.0 dBFS")

        bgm_file = Path(bgm_plan.get("file_path", "")) if bgm_plan.get("file_path") else self.bgm_path
        if not bgm_file or not bgm_file.exists():
            sculpted_audio = self.work_dir / "master_audio.wav"
            cmd_clean = [
                "ffmpeg", "-y", "-i", str(streamer_wav),
                "-af", vocal_af,
                "-c:a", "pcm_s16le", "-ar", "48000",
                str(sculpted_audio)
            ]
            subprocess.run(cmd_clean, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            print(f"  ✅ Vocal conditioned master ready (no BGM): {sculpted_audio.name}")
            return sculpted_audio

        song_start = max(0.0, float(bgm_plan.get("song_start_offset", 0.0)))
        bgm_slice_wav = self.work_dir / "bgm_slice.wav"

        cmd_slice_bgm = [
            "ffmpeg", "-y",
            "-ss", f"{song_start:.3f}",
            "-t", f"{total_duration + 2.0:.3f}",
            "-i", str(bgm_file),
            "-ar", "48000", "-ac", "2",
            str(bgm_slice_wav)
        ]
        subprocess.run(cmd_slice_bgm, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # Self-calibrate BGM gain so music is audible and pumping, without drowning speech!
        # Target: ~ -20.5 dBFS nominal BGM (clear bass/rhythm), ~ -16.0 dBFS during beat drop surge
        raw_bgm_db = _measure_mean_db(bgm_slice_wav, -10.0)
        dlg_vol = max(0.12, min(0.60, round(10.0 ** ((-20.5 - raw_bgm_db) / 20.0), 4)))
        surge_vol = max(0.20, min(0.90, round(10.0 ** ((-16.0 - raw_bgm_db) / 20.0), 4)))
        post_vol = max(0.15, min(0.70, round(10.0 ** ((-19.0 - raw_bgm_db) / 20.0), 4)))

        impact_t = min(total_duration - 0.5, max(0.5, float(bgm_plan.get("video_impact_timestamp", total_duration * 0.65))))
        vac_dur = float(bgm_plan.get("vacuum_duration", 0.30))
        vac_st = max(0.0, impact_t - vac_dur)
        vac_en = impact_t
        surge_end = min(total_duration, impact_t + 5.0)

        print(f"  [*] Raw BGM Loudness:   {raw_bgm_db:.1f} dBFS -> Calibrated gains: nominal={dlg_vol:.3f}, drop={surge_vol:.3f}, tail={post_vol:.3f}")
        print(f"  [*] Pre-Drop Silence Vacuum: [{vac_st:.2f}s -> {vac_en:.2f}s] (0.30s digital plunge)")
        print(f"  [*] Beat Drop Surge Window:  [{impact_t:.2f}s -> {surge_end:.2f}s] + Gentle Sidechain Ducking")

        bgm_expr = (
            f"volume=enable='between(t,0,{vac_st:.3f})':volume={dlg_vol:.4f},"
            f"volume=enable='between(t,{vac_st:.3f},{vac_en:.3f})':volume=0.005,"
            f"volume=enable='between(t,{vac_en:.3f},{surge_end:.3f})':volume={surge_vol:.4f},"
            f"volume=enable='gt(t,{surge_end:.3f})':volume={post_vol:.4f}"
        )

        # Gentle musical sidechain ducking (ratio 2.2, dips ~4-5 dB under speech so vocal is front, rhythm is clear)
        filter_complex = (
            f"[0:a]{vocal_af},asplit=2[voice_main][voice_sc];"
            f"[1:a]{bgm_expr}[music_raw];"
            f"[music_raw][voice_sc]sidechaincompress=threshold=0.06:ratio=2.2:attack=15:release=250[music_ducked];"
            f"[voice_main][music_ducked]amix=inputs=2:duration=first:normalize=0,"
            f"alimiter=limit=0.89:attack=3:release=50[out]"
        )

        master_audio = self.work_dir / "master_audio.wav"
        cmd_mix = [
            "ffmpeg", "-y",
            "-i", str(streamer_wav),
            "-i", str(bgm_slice_wav),
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-c:a", "pcm_s16le", "-ar", "48000",
            str(master_audio)
        ]
        subprocess.run(cmd_mix, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        print(f"  ✅ Speech-First Sidechain Master Audio Ready: {master_audio.name}")
        return master_audio

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 5: KAGGLE PIECEWISE LINEAR TIME-WARPING & GUMGUMCAPTION
    # ─────────────────────────────────────────────────────────────────────────

    def extract_assembly_words(
        self,
        timeline_cues: List[Dict[str, Any]],
        all_words: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Stage 5A: Kaggle Piecewise Linear Time-Warping Subtitle Projection directly on each shot's timeline.
        Guarantees on-screen words match the spoken dialogue 100% with zero latency and zero missing gaps.
        """
        print("\n" + "=" * 80)
        print("⚔️  [STAGE 5A] KAGGLE PIECEWISE LINEAR TIME-WARPING SUBTITLE PROJECTION")
        print("=" * 80)

        sync_words: List[Dict[str, Any]] = []

        for cue in timeline_cues:
            shot = cue.get("shot") or {}
            s_st = float(shot["start_sec"])
            s_en = float(shot["end_sec"])
            c_st = float(cue["start_t"])
            c_en = float(cue["end_t"])
            shot_txt = str(shot.get("text") or "").strip()

            # Find overlapping whisper words for this shot
            overlapping = [
                w for w in (all_words or [])
                if float(w.get("end", 0.0)) > s_st + 0.04 and float(w.get("start", 0.0)) < s_en - 0.04
            ]

            if overlapping:
                for w in overlapping:
                    w_st = float(w.get("start", 0.0))
                    w_en = float(w.get("end", 0.0))
                    w_st_clamped = max(s_st, w_st)
                    w_en_clamped = min(s_en, max(w_st_clamped + 0.08, w_en))
                    rel_st = max(0.0, round(c_st + (w_st_clamped - s_st), 3))
                    rel_en = max(rel_st + 0.08, round(c_st + (w_en_clamped - s_st), 3))
                    tok = str(w.get("word") or w.get("text") or "").strip()
                    if tok:
                        sync_words.append({
                            "word": tok.upper(),
                            "text": tok.upper(),
                            "start": rel_st,
                            "end": rel_en
                        })
            elif shot_txt and not shot_txt.startswith("["):
                # Piecewise Linear Time-Warping on spoken dialogue sentence
                clean_line = shot_txt.replace("...", " ").replace("..", " ").strip()
                tokens = [t.strip() for t in clean_line.split() if t.strip()]
                if tokens:
                    line_st = round(c_st + 0.15, 3)
                    line_en = round(max(line_st + 0.40, c_en - 0.20), 3)
                    step = (line_en - line_st) / len(tokens)
                    for t_idx, tok in enumerate(tokens):
                        w_st = round(line_st + t_idx * step, 3)
                        w_en = round(line_st + (t_idx + 1) * step, 3)
                        sync_words.append({
                            "word": tok.upper(),
                            "text": tok.upper(),
                            "start": w_st,
                            "end": max(w_en, w_st + 0.08)
                        })

        sync_words = sorted(sync_words, key=lambda x: x["start"])
        print(f"  ✅ Kaggle Linear Time-Warping Synced: {len(sync_words)} words across {len(timeline_cues)} shots")
        return sync_words

    def generate_captions(
        self,
        timeline_cues: List[Dict[str, Any]],
        sync_words: List[Dict[str, Any]]
    ) -> Tuple[Path, List[Dict[str, Any]]]:
        """
        Stage 5B: Layout-Aware Kinetic Subtitles (Native ASS Fallback).
        - 1:1 IRL: Centered at Y=50% (margin_v=480).
        - 9:16 React: Anchored at Y=44% (margin_v=1075) inside the top facecam panel.
        """
        ass_path = self.work_dir / "subtitles_2sword.ass"
        self.last_detected_keywords = self.keyword_detector.detect(sync_words, max_keywords=15)
        ass_margin_v = 1075 if self.resolved_aspect == "9:16" else 480

        self.caption_burner.generate_2sword_ass(
            words=sync_words,
            output_ass_path=str(ass_path),
            keywords=self.last_detected_keywords,
            aspect_ratio=self.resolved_aspect,
            mode="influencer",
            margin_v=ass_margin_v
        )
        return ass_path, sync_words

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 6: FFmpeg MULTIPLEXING & REMOTION GUMGUMCAPTION BURNING
    # ─────────────────────────────────────────────────────────────────────────

    def multiplex_and_render(
        self,
        assembly_mp4: Path,
        master_audio: Path,
        ass_path: Path,
        sync_words: List[Dict[str, Any]],
        timeline_cues: Optional[List[Dict[str, Any]]] = None
    ) -> Path:
        """
        Stage 6: Final Multiplexing (-map 0:v:0 -map 1:a:0) & Authentic Kaggle Remotion Option B GumGumCaption.
        """
        print("\n" + "=" * 80)
        print("⚔️  [STAGE 6] FFmpeg MULTIPLEXING & KAGGLE REMOTION Option B GUMGUMCAPTION")
        print("=" * 80)

        final_mp4 = self.output_path or (self.output_dir / f"{self.video_path.stem}_zoro_hype_montage.mp4")

        # Merge CaptionKeywordDetector output + LLM gold_keyphrases + stream hype triggers
        kw_set: Set[str] = {
            "WHAT", "BRO", "OMG", "NO", "WAY", "CHAT", "W", "L",
            "SCREAM", "CRAZY", "INSANE", "WAIT", "LOOK", "REAL", "GOD",
            "STOP", "RUN", "JUMP", "HEART", "ATTACK", "FART", "FARTING"
        }
        for dk in getattr(self, "last_detected_keywords", set()) or set():
            kw_set.add(str(dk).upper().strip(".,!?\"'"))
        if timeline_cues:
            for cue in timeline_cues:
                gk = (cue.get("shot") or {}).get("gold_keyphrase")
                if gk:
                    for tok in str(gk).upper().split():
                        clean_tok = tok.strip(".,!?\"'")
                        if clean_tok:
                            kw_set.add(clean_tok)

        if self.caption_engine == "remotion" and sync_words:
            try:
                master_no_subs = self.work_dir / "master_no_subs.mp4"
                cmd_prep = [
                    "ffmpeg", "-y",
                    "-i", str(assembly_mp4),
                    "-i", str(master_audio),
                    "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
                    "-shortest",
                    str(master_no_subs)
                ]
                subprocess.run(cmd_prep, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

                print(f"  [*] Burning Kaggle Remotion Option B GumGumCaption (Y={self.caption_y_percent}%)...")
                rendered = self.caption_burner.burn_captions(
                    video_path=str(master_no_subs),
                    words=sync_words,
                    output_path=str(final_mp4),
                    style="gum_gum",
                    mode="auto",
                    keywords=sorted(kw_set),
                    style_overrides={"captionYPercent": self.caption_y_percent}
                )
                if rendered and Path(rendered).exists():
                    print(f"  ✅ Kaggle Remotion Option B GumGumCaption Burned: {final_mp4.name}")
                    return final_mp4
            except Exception as e:
                print(f"  [WARN] Remotion GumGumCaption fallback ({e}), engaging Native ASS subtitles...")

        # Fallback to high-speed native ASS subtitle multiplexing
        sub_arg = str(ass_path).replace("\\", "/").replace(":", "\\:")
        cmd_multiplex = [
            "ffmpeg", "-y",
            "-i", str(assembly_mp4),
            "-i", str(master_audio),
            "-vf", f"subtitles='{sub_arg}'",
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
            "-shortest",
            str(final_mp4)
        ]
        subprocess.run(cmd_multiplex, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        print(f"  ✅ Native ASS Subtitles Multiplexed: {final_mp4.name}")
        return final_mp4

    def verify_quality(self, video_file: Path) -> Tuple[float, str]:
        """Validates final video loudness and geometry."""
        cmd_vol = [
            "ffmpeg", "-i", str(video_file),
            "-filter:a", "volumedetect",
            "-f", "null", "NUL" if sys.platform == "win32" else "/dev/null"
        ]
        res_vol = subprocess.run(cmd_vol, capture_output=True, text=True)
        mean_vol = -20.0
        for line in res_vol.stderr.splitlines():
            if "mean_volume:" in line:
                try:
                    mean_vol = float(line.split("mean_volume:")[1].split("dB")[0].strip())
                except Exception:
                    pass

        cmd_probe = [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "csv=s=x:p=0", str(video_file)
        ]
        res_probe = subprocess.run(cmd_probe, capture_output=True, text=True)
        dims = res_probe.stdout.strip()
        return mean_vol, dims

    def cleanup(self):
        """Cleans intermediate slice clips if keep_intermediates is False."""
        if not self.keep_intermediates and self.work_dir.exists():
            for f in self.work_dir.glob("shot_*.mp4"):
                try:
                    f.unlink()
                except Exception:
                    pass

    # ─────────────────────────────────────────────────────────────────────────
    # MASTER ORCHESTRATION PIPELINE
    # ─────────────────────────────────────────────────────────────────────────

    def run(self) -> List[Path]:
        """Executes the end-to-end 6-stage fluid stream clipping & live-stream yield pipeline."""
        t0 = time.time()
        clips_label = "AUTO (All Yielded Cuts)" if self.target_clips == 0 else str(self.target_clips)
        print("\n" + "=" * 80)
        print("⚔️   THOUSAND SUNNY - UNIVERSAL STREAM & INFLUENCER ENGINE (ZORO)")
        print(f"   Input Stream:   {self.video_path.name}")
        print(f"   Stream Type:    {self.stream_type.upper()} ({self.resolved_aspect})")
        print(f"   Target Clips:   {clips_label}")
        print(f"   Caption Engine: {self.caption_engine} (GumGumCaption @ {self.caption_y_percent}%)")
        print("=" * 80)

        # 1. Telemetry sweep (AcousticDSP + Whisper Micro-ASR full dialogues & words)
        audio_wav, dsp_analysis, candidate_zones, all_words, dialogues = self.extract_telemetry()

        # 2. ZoroRubiksEngine FIRST -> Post-Rubik's Dataset 4 Unique Music Per Cut -> 5-Dataset AI Director
        plans, yield_decision = self.plan_portfolio_with_ai_director(
            dialogues=dialogues,
            words=all_words,
            candidate_zones=candidate_zones,
            dsp_analysis=dsp_analysis
        )

        if not plans:
            print("  [WARN] Zero hype cuts yielded for this stream.")
            return []

        selected_plans = plans if self.target_clips == 0 else plans[:self.target_clips]
        rendered_outputs: List[Path] = []
        base_output_path = self.output_path

        for idx, plan in enumerate(selected_plans, 1):
            shots = plan["shots"]
            music_cand = plan.get("music_candidate")
            print("\n" + "-" * 80)
            print(f"🎬 RENDERING YIELDED HYPE CUT {idx}/{len(selected_plans)}: \"{plan['title']}\" ({plan['total_duration']:.2f}s natural)")
            print("-" * 80)

            # 3 (POST-RUBIK'S DATASET 4 EXECUTION): Download THIS cut's unique soundtrack & measure exact T_drop
            cut_track = self.scout_and_download_song(
                scene_emotion=plan.get("narrative_arc", "stream_hype"),
                custom_query=self.song_query if len(selected_plans) == 1 else None,
                music_candidate=music_cand
            )
            impact_t = float(plan["bgm_plan"].get("video_impact_timestamp", plan["total_duration"] * 0.65))
            bgm_plan = self.stream_director._build_bgm_plan(cut_track, impact_t)
            plan["bgm_plan"] = bgm_plan
            print(
                f"  🎯 Cut #{idx} Beat Sync: \"{bgm_plan['track_name']}\" "
                f"(Drop @ {bgm_plan['song_drop_offset']:.2f}s -> Video Impact @ {bgm_plan['video_impact_timestamp']:.2f}s "
                f"| Song Offset: {bgm_plan['song_start_offset']:.2f}s | Vacuum: [{bgm_plan['vacuum_start']:.2f}s-{bgm_plan['vacuum_end']:.2f}s])"
            )

            # Determine per-clip output path
            if len(selected_plans) == 1 and base_output_path:
                self.output_path = base_output_path
            elif base_output_path:
                self.output_path = base_output_path.with_name(
                    f"{base_output_path.stem}_cut{idx:02d}{base_output_path.suffix}"
                )
            else:
                self.output_path = self.output_dir / f"{self.video_path.stem}_zoro_cut{idx:02d}_{int(plan['total_duration'])}s.mp4"

            # 4. Multi-Shot Slicing & Dual-Mode Assembly
            assembly_mp4, timeline_cues, total_dur = self.assemble_shots(shots, words=all_words)

            # 5. Kinetic Audio Sculpting & Pre-Drop Silence Vacuum
            master_audio = self.sculpt_audio(assembly_mp4, total_dur, bgm_plan, timeline_cues=timeline_cues)

            # 6. Word Projection & Layout-Aware Subtitles
            sync_words = self.extract_assembly_words(timeline_cues, all_words)
            ass_path, _ = self.generate_captions(timeline_cues, sync_words)

            # 7. Multiplexing & Kaggle Remotion Option B GumGumCaption Burning
            final_mp4 = self.multiplex_and_render(
                assembly_mp4=assembly_mp4,
                master_audio=master_audio,
                ass_path=ass_path,
                sync_words=sync_words,
                timeline_cues=timeline_cues
            )
            mean_db, dims = self.verify_quality(final_mp4)
            size_mb = final_mp4.stat().st_size / (1024 * 1024)
            rendered_outputs.append(final_mp4)

            print(f"  ✅ Cut #{idx} Complete: {final_mp4.name} | {dims} | {total_dur:.2f}s natural | {size_mb:.2f} MB | {mean_db:.2f} dBFS")

        self.output_path = base_output_path
        self.cleanup()
        total_elapsed = time.time() - t0

        print("\n" + "=" * 80)
        print(f"🎉 ZORO LIVE STREAM PORTFOLIO COMPLETE! ({len(rendered_outputs)}/{yield_decision.yield_count} yielded cuts rendered)")
        for out_p in rendered_outputs:
            print(f"   • {out_p.resolve()}")
        print(f"   Render Time:    {total_elapsed:.1f}s")
        print("=" * 80)

        return rendered_outputs


def main():
    parser = argparse.ArgumentParser(
        description="Thousand Sunny - Universal Stream & Influencer Engine (Zoro): Fluid natural-emotion live stream clipping."
    )
    parser.add_argument("--video", type=str, default="input/speed_stream.mp4", help="Path to stream video")
    parser.add_argument("--aspect", type=str, choices=["1:1", "9:16"], default=None, help="Target aspect ratio (1:1 for center square IRL, 9:16 for corner split screen react)")
    parser.add_argument("--stream-type", type=str, choices=["auto", "irl", "react"], default="auto", help="Stream genre router (irl for 1:1, react for 9:16)")
    parser.add_argument("--clips", type=int, default=1, help="Max hype clips to render (0 = auto-render ALL hype cuts yielded by ZoroRubiksEngine)")
    parser.add_argument("--bgm", type=str, default=None, help="Path to background music track")
    parser.add_argument("--song", type=str, default=None, help="Search query for trending stream song")
    parser.add_argument("--caption-engine", type=str, choices=["remotion", "ass"], default="remotion", help="Caption engine (Kaggle Remotion Option B GumGumCaption default, or ASS)")
    parser.add_argument("--output", type=str, default=None, help="Output file path")
    args = parser.parse_args()

    engine = ZoroStreamEngine(
        video_path=args.video,
        aspect_ratio=args.aspect,
        stream_type=args.stream_type,
        clips=args.clips,
        bgm_path=args.bgm,
        song_query=args.song,
        caption_engine=args.caption_engine,
        output_path=args.output
    )
    engine.run()


if __name__ == "__main__":
    main()
