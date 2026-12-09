"""
unified_director.py - Thousand Sunny V2 Unified Multimodal Director
Combines ALL 4 DATASETS:
1. Macro Episode Synopsis (Directorial intent, narrative stakes, character arcs)
2. Online Community Pulse (Reddit r/OnePiece & r/anime top reactions, viral moments)
3. Local Whisper Telemetry (Verified dialogue boundaries and exact scene timestamps)
4. Music Candidate Library (Track options, peak drop markers, emotional profiles)

Integrates Google Gemini 3.5 Flash / Groq / OpenAI to design both the visual cuts
and the dynamic audio placement blueprint, backed by a deterministic fallback solver.
"""

import os
import sys
import json
import re
import time
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple
from dotenv import load_dotenv

from thousand_sunny.core.audio_director import AudioDirector, AudioCandidateTrack, DropPlacementPlan
from thousand_sunny.core.rubiks_montage_engine import RubiksMontageEngine, EditorialTile, HypeCutCandidate
from thousand_sunny.core.motion_analyzer import MotionAnalyzer, VisualSceneCue

load_dotenv(override=True)

class DirectorialIntelligenceError(RuntimeError):
    """Raised when the AI Directorial brain fails or returns invalid edit plans without fallbacks."""
    pass

@dataclass
class DirectorialShot:
    shot_id: str
    start_sec: float
    end_sec: float
    duration_sec: float
    speaker: str
    dialogue_or_visual: str
    emotional_frequency: str
    gold_subtitle_keyphrase: Optional[str] = None

@dataclass
class UnifiedDirectorialPlan:
    title: str
    narrative_arc: str
    target_duration_sec: float
    shots: List[DirectorialShot]
    audio_plan: DropPlacementPlan
    directorial_rationale: str
    gold_subtitles_config: Dict[str, Any]
    dominant_emotion: str = "hype"
    recommended_song_query: Optional[str] = None
    chosen_music_track: str = ""
    trending_song_candidates: List[Dict[str, Any]] = field(default_factory=list)

class UnifiedMultimodalDirector:
    """
    Directorial Intelligence that synthesizes narrative context, cultural sentiment,
    acoustic telemetry, and music structure into a frame-accurate edit manifest.
    """

    def __init__(
        self,
        model_name: str = os.getenv("GEMINI_MODEL_NAME", "gemini-3-flash-preview"),
        api_key: Optional[str] = None
    ):
        self.model_name = model_name
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.audio_director = AudioDirector()
        self.rubiks_engine = RubiksMontageEngine(target_duration_range=(60.0, 90.0), strict_forward_flow=True)

    def build_multimodal_payload(
        self,
        macro_synopsis: str,
        fan_sentiment: str,
        telemetry_cues: List[Dict[str, Any]],
        music_candidates: List[AudioCandidateTrack]
    ) -> str:
        """Constructs the structured prompt payload combining all 4 datasets."""
        music_catalog = "\n".join([
            f"- Track: \"{t.name}\" by {t.artist} | Genre: {t.genre} | BPM: {t.bpm} | Climax Drop at: {t.drop_second:.2f}s | Tags: {', '.join(t.emotional_tags)}"
            for t in music_candidates
        ])

        telemetry_str = "\n".join([
            f"[{c['start_sec']:.2f}s - {c['end_sec']:.2f}s] ({c['duration']:.2f}s) | Speaker: {c.get('speaker', 'N/A')} | Action: {c.get('text', '')}"
            for c in telemetry_cues
        ])

        payload = f"""
You are the Executive Anime Film Director for Thousand Sunny V2.
Your goal is to construct a **50s - 90s Cinematic Anime Edit** (strictly >= 50.0s and <= 90.0s; ideal sweet spot 60s - 75s) that achieves peak emotional resonance and viral pacing.

=== DATASET 1: MACRO EPISODE SYNOPSIS & NARRATIVE STAKES ===
{macro_synopsis}

=== DATASET 2: ONLINE COMMUNITY DISCUSSIONS & FAN PULSE ===
{fan_sentiment}

=== DATASET 3: VERIFIED MICRO TELEMETRY & SCENE TIMESTAMPS ===
{telemetry_str}

=== DATASET 4: MUSIC CANDIDATE LIBRARY & DROP TIMINGS ===
{music_catalog}

DIRECTORIAL CONSTRAINTS & REQUIREMENTS:
1. STRICT FORWARD CHRONOLOGY:
   All cuts must move forward in episode time: start_1 < start_2 < ... < start_n.
   No backwards time leaps or timeline collapse.
2. STRICT DURATION WINDOW (50s - 90s):
   Total edit duration (sum of all shot durations) MUST be strictly between 50.0s and 90.0s (ideal 60s - 75s).
   Never return a short edit under 50.0s. Build a natural emotional escalation with 15s - 25s of climax shots after `video_impact_timestamp_sec`.
3. CONTEXT CLARITY & UNIVERSAL MINI-MOVIE STORYLINE (BY EPISODE ARCHETYPE):
   - Derive the real characters, conflict, and stakes directly from Dataset 3. A viewer who hasn't seen the episode MUST immediately understand the story!
   - Select 5 to 8 clean cuts (5s - 15s each) that flow seamlessly like a complete mini-movie.
   - Choose the narrative structure matching the episode's true archetype:
     * BATTLE / SAKUGA: Stakes & Oppression -> Counter Awakening -> Climax Special Move on Drop -> Decisive Victory.
     * EMOTIONAL / TRAGEDY: Cherished Memory -> Tragic Turning Point / Loss -> Peak Emotional Grief -> Sacred Oath to Carry On.
     * COMEDY / GAG / MEME: Deadpan Serious Setup -> Awkward Escalation -> Absurd Punchline Action -> Anime Jaw-Drop Reaction Face / Outro Freeze.
     * DARK PSYCHOLOGICAL / AURA: Target's False Confidence -> Cold Reality Check -> Chilling Philosophical Monologue -> Total Dominance.
     * MYSTERY / LORE REVEAL: Ancient Myth/Question -> Cryptic Clues Unfolding -> Mind-Blowing Historical Truth -> World-Altering Implications.
     * SAVAGE RAGE / REVENGE: The Line is Crossed -> Blackout / Sanity Loss -> Relentless Carnage Rampage -> Cold Breathing Over the Fallen.
     * WHOLESOME / NAKAMA NOSTALGIA: Hardships Surpassed -> Shared Feast & Laughter -> Horizon / Dream Declaration -> Setting Sail Together.
   - ZERO PREVIEWS / ZERO RECAPS: NEVER include Opening Recaps ("Previously on..."), End Credits, or Next-Episode Teasers ("Next time on...", "On the next episode").

4. COMPLETE SPOKEN CLAUSES (NEVER CUT OFF WORDS OR OVERLAP SHOTS):
   - Every dialogue cut MUST start at the beginning of a complete sentence and finish the full spoken thought cleanly (zero mid-sentence starts/ends).
   - Every shot's `start_sec` MUST be strictly >= the previous shot's `end_sec` (ZERO overlapping timestamps between consecutive shots!).

5. UNIQUE NARRATIVE BEATS (ZERO ECHO DUPLICATION):
   Every cut must be unique. Never select consecutive cuts repeating the same dialogue or footage.

6. STRICT ANTI-FODDER RULE:
   Focus exclusively on central characters, mythic lore, and iconic character moments. Never include random minor background grunts/fodder chatter or long looping laughter.

7. LLM VIRAL TRENDING SOUNDTRACK CURATION & AUDIO PLACEMENT (UNIVERSAL FOR ANY GENRE):
   You are an expert anime edit sound director plugged into global TikTok / Reels / YouTube anime edit trends across ALL genres!
   - Step A: Analyze this episode's true narrative tone (`dominant_emotion`):
     * "sakuga_awakening" | "grief_oath" | "comedy_gag_chaos" | "dark_aura_disrespect" | "mystery_lore_reveal" | "rage_climax" | "wholesome_nostalgia"
   - Step B: Curate a selection of 3 to 4 REAL VIRAL TRENDING EDIT TRACKS (`trending_song_candidates`) that top creators use for this exact genre:
     * Battle / Sakuga / God Mode: Kuro - Montagem Kuro (Brazilian Phonk), Jan J. Močnik - Svetovid, Apashe - Majesty (feat. Wasiu), Automotivo Bibi Fogosa.
     * Emotional / Grief / Sacred Oath: Ludovico Einaudi - Experience, VØJ & Narvent - Memory Reboot (Slowed), Tom Odell - Another Love (Slowed), JVKE - Golden Hour (Violin).
     * Comedy / Gag / Chaos / Meme: Jack Stauber - Buttercup, Kevin MacLeod - Sneaky Snitch, Curb Your Enthusiasm Theme (Frolic Outro), George Michael - Careless Whisper (for simping/romance gags), Kazoo/Recorder Anime OST Parodies.
     * Dark Aura / Disrespect / Cold Walk: INTERWORLD - Metamorphosis (Slowed), Hensonn - Sahara, DVRST - Close Eyes, Portwave - Shadow Lady (Slowed).
     * Mystery / Lore Drop: Sawano Hiroyuki - Vogel im Kafig (Cinematic Ambient), Hans Zimmer - Interstellar Synth Theme, Solitude Ambient.
     * Savage Rage / Carnage: Playboi Carti - FE!N (Guitar Remix), Ghostface Playa - Why Not, Kaito Shoma - Scary Garry, Aggressive Drift Phonk.
     * Wholesome / Friendship / Adventure: Binks' Sake (Lo-Fi Chill Beat), Joe Hisaishi - Merry Go Round of Life, We Are (Acoustic Nostalgia).
   - Step C: Select the single #1 winning trending song (`chosen_music_track`) and provide its YouTube download search query (`recommended_song_query`).
   - Step D: Design the audio placement:
     * `music_entry_video_sec`: When should the music enter the video? (e.g. 0.0s for immediate music, or 3.0s-5.0s to let an opening line land in pure cold silence before music creeps in).
     * `chosen_music_start_offset_sec`: Target phrase start (set null for automatic downbeat drop alignment based on acoustic waveform analysis).
     * `video_impact_timestamp_sec`: Exact video second where the climax hit/punchline/reveal occurs.
     * `bgm_volume_dialogue`: BGM gain during spoken dialogue (0.50 - 0.65 for punchy audible edit vibe without drowning speech).
     * `bgm_volume_climax`: BGM gain during climax/punchline (0.95 - 1.00, maximum impact).
     * `pre_drop_vacuum_sec`: Silence vacuum duration right before impact/punchline (0.30s - 0.40s, or hard record-scratch pause for comedy).
     * `audio_energy_arc`: Narrative description of how the audio builds from setup to payoff.
8. 0.3s PRE-DROP AUDIO VACUUM & BREATHING GAPS:
   - A silence vacuum plunges audio right before the climax impact to maximize perceived explosion power.
   - Leave 0.45s - 0.65s trailing breathing air at the end of spoken dialogue cuts across scene jumps so lines finish cleanly and never collide mid-word with the next speaker.
9. SUBTITLES:
   Design kinetic highlighted keywords for iconic dialogue phrases.

Return ONLY a valid JSON object matching this schema:
{{
  "title": "String",
  "narrative_arc": "String",
  "dominant_emotion": "sakuga_awakening | grief_oath | comedy_gag_chaos | dark_aura_disrespect | mystery_lore_reveal | rage_climax | wholesome_nostalgia",
  "trending_song_candidates": [
    {{
      "track_name": "String",
      "artist": "String",
      "query": "String for youtube search",
      "vibe": "String explaining why this is viral for this emotion"
    }}
  ],
  "chosen_music_track": "String",
  "recommended_song_query": "String for youtube search",
  "music_entry_video_sec": 0.0,
  "chosen_music_start_offset_sec": null,
  "video_impact_timestamp_sec": 42.50,
  "bgm_volume_dialogue": 0.58,
  "bgm_volume_climax": 0.98,
  "pre_drop_vacuum_sec": 0.30,
  "audio_energy_arc": "String",
  "rationale": "String",
  "shots": [
    {{
      "shot_id": "01_shot_name",
      "start_sec": 178.18,
      "end_sec": 182.48,
      "speaker": "Speaker",
      "text": "Dialogue text",
      "emotional_frequency": "AURA",
      "gold_keyphrase": "keyphrase"
    }}
  ]
}}
"""
        return payload

    def direct_cinematic_edit(
        self,
        macro_synopsis: str,
        fan_sentiment: str,
        telemetry_cues: List[Dict[str, Any]],
        music_candidates: Optional[List[AudioCandidateTrack]] = None,
        visual_cues: Optional[List[VisualSceneCue]] = None,
        preset: Optional[str] = None
    ) -> UnifiedDirectorialPlan:
        """
        Consults the AI Directorial Brain (Gemini) to generate the full edit blueprint.
        Enforces a strict Fail-Fast contract: if the LLM inference fails or returns invalid
        data, it raises DirectorialIntelligenceError immediately rather than masking the
        error behind hardcoded fallback templates.
        """
        music_candidates = music_candidates or self.audio_director.library

        # Explicit preset bypass (only used when explicitly requested by user or test)
        if preset == "1071":
            response_json = self._build_deterministic_1071_plan(music_candidates)
            return self._build_plan_from_json(response_json, music_candidates, visual_cues=visual_cues)
        elif preset == "1015":
            response_json = self._build_deterministic_masterpiece_plan()
            return self._build_plan_from_json(response_json, music_candidates, visual_cues=visual_cues)

        if not self.api_key:
            raise DirectorialIntelligenceError(
                "Missing GEMINI_API_KEY environment variable. "
                "The AI Directorial Brain requires an active Gemini API key to direct unseen anime episodes."
            )

        payload = self.build_multimodal_payload(macro_synopsis, fan_sentiment, telemetry_cues, music_candidates)

        models_to_try = []
        if self.model_name and self.model_name != "gemini-3.5-flash":
            models_to_try.append(self.model_name)
        for alt in ["gemini-3-flash-preview", "gemini-3.5-flash-lite"]:
            if alt not in models_to_try:
                models_to_try.append(alt)

        response_json = None
        last_error = None
        for m_name in models_to_try:
            for attempt in range(3):
                try:
                    import google.genai as genai
                    from google.genai import types as genai_types
                    client = genai.Client(
                        api_key=self.api_key,
                        http_options=genai_types.HttpOptions(timeout=60000)
                    )
                    response = client.models.generate_content(
                        model=m_name,
                        contents=payload,
                    )
                    raw_text = response.text.strip()
                    # Parse JSON block
                    m = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', raw_text, re.DOTALL)
                    if m:
                        response_json = json.loads(m.group(1))
                    else:
                        response_json = json.loads(raw_text)
                    if response_json and isinstance(response_json, dict) and "shots" in response_json:
                        break
                except Exception as e:
                    last_error = e
                    time.sleep(2)
                    continue
            if response_json and isinstance(response_json, dict) and "shots" in response_json:
                break

        if not response_json or not isinstance(response_json, dict) or "shots" not in response_json:
            raise DirectorialIntelligenceError(
                f"Gemini AI Director API call failed: {last_error}. "
                "The engine fails fast without running fallback storyboards because the LLM is the directorial brain."
            )

        return self._build_plan_from_json(response_json, music_candidates, visual_cues=visual_cues)

    def _build_deterministic_1071_plan(self, music_candidates: Optional[List[AudioCandidateTrack]] = None) -> Dict[str, Any]:
        """Validated deterministic 50s-90s multi-act blueprint for Episode 1071 (Gear 5 Awakening & Joyboy)."""
        track_name = music_candidates[0].name if music_candidates else "Montagem Kuro"
        drop_sec = music_candidates[0].drop_second if music_candidates else 46.65
        # Impact aligned precisely at 46.65s (sum of 10 build-up shots) right into Montagem Kuro Drop 2
        impact_t = 46.65
        music_offset = 0.0
        return {
            "_deterministic": True,
            "title": "Joyboy Returns: The Drums of Liberation",
            "narrative_arc": "Zunesha 800 Years -> Joyboy Return -> Allied Hope -> Nika Myth -> Rooftop Peak -> Sacred Vacuum (1.2s) -> Drums Drop 2 -> Moon Leap -> Outro",
            "chosen_music_track": track_name,
            "chosen_music_start_offset_sec": music_offset,
            "video_impact_timestamp_sec": impact_t,
            "rationale": "Proven 14-shot 67.77s Masterpiece Storyboard: Zunesha declares 800 years and Joyboy return, allies realize Luffy is alive, Five Elders unveil Sun God Nika with exact English Dub lines, 1.2s sacred silence vacuum slams into Drop 2 at 46.65s with Cartoon Eye Pop, Joyboy Moon Leap, and peak Gear 5 combat against Dragon Kaido.",
            "shots": [
                {
                    "shot_id": "01_zunesha_drums",
                    "start_sec": 145.23,
                    "end_sec": 149.36,
                    "speaker": "Zunesha",
                    "text": "For the first time in 800 years!",
                    "emotional_frequency": "PROPHECY",
                    "gold_keyphrase": "800 years"
                },
                {
                    "shot_id": "02_zunesha_joyboy_return",
                    "start_sec": 178.18,
                    "end_sec": 183.23,
                    "speaker": "Zunesha",
                    "text": "Joyboy... has returned!",
                    "emotional_frequency": "PROPHECY",
                    "gold_keyphrase": "Joyboy"
                },
                {
                    "shot_id": "03_marco_nami_reaction",
                    "start_sec": 276.45,
                    "end_sec": 280.37,
                    "speaker": "Marco & Nami",
                    "text": "He's still alive! So good, it was a lie after all!",
                    "emotional_frequency": "GRIEF_HOPE",
                    "gold_keyphrase": "alive"
                },
                {
                    "shot_id": "04_otama_joy",
                    "start_sec": 280.41,
                    "end_sec": 284.54,
                    "speaker": "Otama",
                    "text": "Big Bro's still alive?! That's great!",
                    "emotional_frequency": "GRIEF_HOPE",
                    "gold_keyphrase": "alive"
                },
                {
                    "shot_id": "05_five_elders_lore",
                    "start_sec": 364.45,
                    "end_sec": 372.92,
                    "speaker": "Five Elders",
                    "text": "If that's so, this fruit would be rather willful. After all, its true name bears the title of a God.",
                    "emotional_frequency": "MYTHOS",
                    "gold_keyphrase": "title of a God"
                },
                {
                    "shot_id": "06_five_elders_sun_god",
                    "start_sec": 405.49,
                    "end_sec": 411.08,
                    "speaker": "Five Elders",
                    "text": "Or as others call him... Nika, the Sun God!",
                    "emotional_frequency": "MYTHOS",
                    "gold_keyphrase": "Sun God"
                },
                {
                    "shot_id": "07_five_elders_ridiculous_power",
                    "start_sec": 425.35,
                    "end_sec": 430.14,
                    "speaker": "Five Elders",
                    "text": "With power as broad as the imagination, the most ridiculous power in the world.",
                    "emotional_frequency": "AURA",
                    "gold_keyphrase": "ridiculous power"
                },
                {
                    "shot_id": "08_luffy_heartbeat_peak",
                    "start_sec": 804.14,
                    "end_sec": 811.69,
                    "speaker": "Luffy",
                    "text": "You can still fight?! This is it! This is my peak!",
                    "emotional_frequency": "AWAKENING",
                    "gold_keyphrase": "peak"
                },
                {
                    "shot_id": "09_luffy_gear_five_announce",
                    "start_sec": 813.40,
                    "end_sec": 815.22,
                    "speaker": "Luffy",
                    "text": "Gear Five!",
                    "emotional_frequency": "AWAKENING",
                    "gold_keyphrase": "Gear Five"
                },
                {
                    "shot_id": "10_sacred_vacuum",
                    "start_sec": 837.16,
                    "end_sec": 838.36,
                    "speaker": "Luffy",
                    "text": "[SACRED SILENCE VACUUM - Heartbeat inhale & melting grin]",
                    "emotional_frequency": "SILENT_VACUUM",
                    "gold_keyphrase": None
                },
                {
                    "shot_id": "11_drop_eye_pop_steam",
                    "start_sec": 838.39,
                    "end_sec": 843.94,
                    "speaker": "Luffy",
                    "text": "[DRUMS OF LIBERATION DROP - Cartoon eye pop & white steam explosion]",
                    "emotional_frequency": "ROARING_SAKUGA",
                    "gold_keyphrase": "Liberation"
                },
                {
                    "shot_id": "12_joyboy_moon_leap",
                    "start_sec": 843.94,
                    "end_sec": 854.20,
                    "speaker": "Luffy",
                    "text": "[JOYBOY MOON LEAP - White lightning & Supreme King Haki]",
                    "emotional_frequency": "DIVINE_LAUGHTER",
                    "gold_keyphrase": "Joyboy"
                },
                {
                    "shot_id": "13_giant_arm_reach",
                    "start_sec": 986.50,
                    "end_sec": 989.50,
                    "speaker": "Luffy",
                    "text": "[GIANT CARTOON ARM REACH - Reaching through the roof into Onigashima castle]",
                    "emotional_frequency": "SAKUGA_CLIMAX",
                    "gold_keyphrase": None
                },
                {
                    "shot_id": "14_dragon_kaido_yank",
                    "start_sec": 989.50,
                    "end_sec": 991.81,
                    "speaker": "Luffy",
                    "text": "[DRAGON KAIDO YANK - Pulling giant Kaido in front of the full moon into the sky]",
                    "emotional_frequency": "SAKUGA_CLIMAX",
                    "gold_keyphrase": None
                }
            ]
        }

    def _build_deterministic_masterpiece_plan(self) -> Dict[str, Any]:
        """Validated deterministic blueprint for Episode 1015."""
        return {
            "_deterministic": True,
            "title": "The Sacred Oath & Red Roc",
            "narrative_arc": "Tension Dare -> Silent Cold Walk -> Broken Samurai Oath -> Red Roc Sakuga -> Pirate King Declaration",
            "chosen_music_track": "Experience",
            "chosen_music_start_offset_sec": 77.70,
            "video_impact_timestamp_sec": 43.10,
            "rationale": "Ludovico Einaudi's Experience matches the human grief of Kin'emon and swells into an orchestral explosion right as Red Roc hits.",
            "shots": [
                {
                    "shot_id": "01_kaido_dare",
                    "start_sec": 1135.00,
                    "end_sec": 1143.90,
                    "speaker": "Kaido",
                    "text": "Come on, kid! Where's that bravado? Say it to our faces!",
                    "emotional_frequency": "AURA",
                    "gold_keyphrase": "faces"
                },
                {
                    "shot_id": "02_cold_walk",
                    "start_sec": 1144.00,
                    "end_sec": 1152.50,
                    "speaker": "Luffy",
                    "text": "[SILENT AURA - The Cold Walk past Kaido and Big Mom]",
                    "emotional_frequency": "SILENT_AURA",
                    "gold_keyphrase": None
                },
                {
                    "shot_id": "03_kinemon_oath",
                    "start_sec": 1206.20,
                    "end_sec": 1223.80,
                    "speaker": "Kin'emon & Luffy",
                    "text": "Kin'emon: Will you deliver this country? / Luffy: Of course I will, because you are my friend!",
                    "emotional_frequency": "TRAGEDY_OATH",
                    "gold_keyphrase": "friend"
                },
                {
                    "shot_id": "04_kaido_roar",
                    "start_sec": 1228.80,
                    "end_sec": 1231.40,
                    "speaker": "Kaido",
                    "text": "You ignoring me?!",
                    "emotional_frequency": "TENSION",
                    "gold_keyphrase": "ignoring"
                },
                {
                    "shot_id": "05_red_roc_sakuga",
                    "start_sec": 1332.50,
                    "end_sec": 1345.00,
                    "speaker": "Luffy",
                    "text": "Gomu Gomu no... RED ROC!!",
                    "emotional_frequency": "ROARING_SAKUGA",
                    "gold_keyphrase": "RED ROC"
                },
                {
                    "shot_id": "06_crater_aftermath",
                    "start_sec": 1360.00,
                    "end_sec": 1364.00,
                    "speaker": "Kaido",
                    "text": "[Kaido buried in skull roof crater]",
                    "emotional_frequency": "CATHARSIS",
                    "gold_keyphrase": None
                },
                {
                    "shot_id": "07_declaration_pt1",
                    "start_sec": 1364.00,
                    "end_sec": 1373.00,
                    "speaker": "Luffy",
                    "text": "I am Monkey D. Luffy, the man who will surpass you...",
                    "emotional_frequency": "AURA_DECLARATION",
                    "gold_keyphrase": "Monkey D. Luffy"
                },
                {
                    "shot_id": "08_declaration_pt2",
                    "start_sec": 1375.50,
                    "end_sec": 1381.00,
                    "speaker": "Luffy",
                    "text": "And I'm gonna be KING OF THE PIRATES!",
                    "emotional_frequency": "AURA_DECLARATION",
                    "gold_keyphrase": "KING OF THE PIRATES"
                }
            ]
        }

    def _deduplicate_and_clean_shots(self, shots: List[DirectorialShot]) -> List[DirectorialShot]:
        """
        Universal Anti-Echo & Anti-Fodder Guard:
        1. Filters out low-value background fodder chatter and pure laugh loops.
        2. Prunes short entity fragments (e.g. isolated '...Nika.') when a full mythic reveal
           ('Warrior of Liberation. Also known as... Nika, the Sun God!') is also present.
        3. Collapses adjacent sub-clips (< 2.5s source gap) from the same continuous dialogue scene.
        """
        if not shots:
            return shots

        # Step 1: Filter low-value fodder chatter and laugh loops
        filtered: List[DirectorialShot] = []
        for s in shots:
            txt = (s.dialogue_or_visual or "").lower().strip()
            speaker = (s.speaker or "").lower().strip()

            # Fodder speaker filter
            is_fodder_speaker = any(fs in speaker for fs in ["fodder", "beast pirate", "kaido crew", "onlooker", "subordinate", "pirate a", "pirate b"])
            is_sacred_speaker = any(ss in speaker for ss in ["luffy", "zunesha", "elder", "nami", "kaido", "otama", "yamato", "kin'emon", "zoro", "sanji"])

            # Fodder text filter: check for irrelevant bystander fodder chatter
            is_fodder_txt = any(k in txt for k in ["are we getting in with", "tom kursake", "fodder", "what are you doing over there"])

            # Laugh loop filter: if text is purely laughter without substantive dialogue
            clean_txt = re.sub(r"[,\.!?\-]", " ", txt).strip()
            words_list = clean_txt.split()
            is_pure_laugh_loop = len(words_list) >= 3 and all(w in {"ha", "haha", "woo", "hoo", "hah", "he", "hehe"} for w in words_list)

            if is_fodder_txt or is_pure_laugh_loop:
                continue
            if is_fodder_speaker and not is_sacred_speaker and not any(kw in txt for kw in ["straw hat", "luffy", "kaido"]):
                continue

            filtered.append(s)

        if not filtered:
            filtered = shots

        # Step 2: Universal Global Entity Echo Pruning (works across ANY anime franchise)
        # Collect iconic keyphrases from the shots themselves plus known multi-anime terms so short
        # stuttering fragments (< 5 words) are pruned whenever a full dramatic reveal exists.
        key_entities = {
            "nika", "joyboy", "liberation", "sun god",
            "domain expansion", "hollow purple", "bankai", "hinokami kagura", "rumbling", "chainsaw"
        }
        for s in filtered:
            gk = (s.gold_subtitle_keyphrase or "").strip().lower()
            if len(gk) >= 4:
                key_entities.add(gk)
        entity_shots: Dict[str, List[DirectorialShot]] = {ent: [] for ent in key_entities}
        for s in filtered:
            s_txt = (s.dialogue_or_visual or "").lower()
            for ent in key_entities:
                if ent in s_txt:
                    entity_shots[ent].append(s)

        prune_ids = set()
        for ent, matched in entity_shots.items():
            if len(matched) > 1:
                best_shot = max(matched, key=lambda x: len(re.findall(r"\b[a-zA-Z]{3,}\b", (x.dialogue_or_visual or ""))))
                for s in matched:
                    if s is not best_shot:
                        s_word_count = len(re.findall(r"\b[a-zA-Z]{3,}\b", (s.dialogue_or_visual or "")))
                        if s_word_count <= 5:
                            prune_ids.add(id(s))

        surviving = [s for s in filtered if id(s) not in prune_ids]

        # Step 3: Adjacent Temporal Proximity Collapse & Echo Deduplication
        deduped: List[DirectorialShot] = []
        for s in surviving:
            if not deduped:
                deduped.append(s)
                continue

            prev = deduped[-1]
            source_gap = s.start_sec - prev.end_sec

            # Check for identical keyphrase or high entity overlap between adjacent shots
            s_words = set(re.findall(r"\b[a-zA-Z]{3,}\b", (s.dialogue_or_visual or "").lower()))
            prev_words = set(re.findall(r"\b[a-zA-Z]{3,}\b", (prev.dialogue_or_visual or "").lower()))
            overlap = s_words.intersection(prev_words)
            has_entity_echo = any(e in overlap for e in key_entities) and len(s_words) <= 6

            # If adjacent in source video (< 2.5s) from same speaker, or has an entity echo, merge or skip echo!
            if 0.0 <= source_gap <= 2.5 and (s.speaker == prev.speaker or has_entity_echo):
                # Merge into previous continuous shot
                prev.end_sec = max(prev.end_sec, s.end_sec)
                prev.duration_sec = round(prev.end_sec - prev.start_sec, 2)
                if s.dialogue_or_visual and s.dialogue_or_visual not in prev.dialogue_or_visual:
                    prev.dialogue_or_visual = f"{prev.dialogue_or_visual} {s.dialogue_or_visual}".strip()
            elif has_entity_echo and source_gap < 12.0:
                # Skip duplicate echo shot
                continue
            else:
                deduped.append(s)

        return deduped

    def _pad_dialogue_shots(self, shots: List[DirectorialShot]) -> List[DirectorialShot]:
        """Give cross-scene dialogue cuts clean lead-in and trailing breathing air so voices never collide."""
        for idx, s in enumerate(shots):
            txt = (s.dialogue_or_visual or "").strip()
            # Keep purely visual/SFX shots (e.g. "[DRUMS OF LIBERATION]") untouched
            if not txt or txt.startswith("["):
                continue

            prev_end = shots[idx - 1].end_sec if idx > 0 else 0.0
            next_start = shots[idx + 1].start_sec if idx + 1 < len(shots) else (s.end_sec + 5.0)

            # Lead-in air on cross-scene dialogue jumps
            if idx > 0 and (s.start_sec - prev_end) > 1.2:
                s.start_sec = round(max(prev_end + 0.05, s.start_sec - 0.20), 2)

            # Trailing breathing room so syllables decay before jumping speakers
            gap_after = next_start - s.end_sec
            if gap_after > 0.65:
                s.end_sec = round(min(next_start - 0.05, s.end_sec + min(0.55, gap_after - 0.10)), 2)

            s.duration_sec = round(s.end_sec - s.start_sec, 2)
        return shots

    def _enforce_duration_bounds(
        self,
        shots: List[DirectorialShot],
        impact_t: float,
        min_sec: float = 50.0,
        max_sec: float = 90.0,
    ) -> List[DirectorialShot]:
        """Clamp total edit duration into [min_sec, max_sec] by adjusting post-drop tail without breaking drop sync."""
        if not shots:
            return shots

        # Identify which shots fall at or after impact_t so extending/trimming post-drop preserves drop sync
        cum_t = 0.0
        post_drop_indices: List[int] = []
        for idx, s in enumerate(shots):
            if cum_t >= impact_t - 0.5:
                post_drop_indices.append(idx)
            cum_t += s.duration_sec
        if not post_drop_indices:
            post_drop_indices = [len(shots) - 1]

        total = sum(s.duration_sec for s in shots)
        if total < min_sec:
            deficit = min_sec + 4.0 - total  # aim safely ~54s+ when expanding an under-length AI plan
            # Extend post-drop shots backward-from-end into available forward gaps without colliding with next shot
            for idx in reversed(post_drop_indices):
                if deficit <= 0.0:
                    break
                s = shots[idx]
                max_next_start = shots[idx + 1].start_sec - 0.1 if idx + 1 < len(shots) else s.end_sec + deficit
                headroom = max(0.0, max_next_start - s.end_sec)
                add = min(deficit, headroom)
                if add > 0.05:
                    s.end_sec = round(s.end_sec + add, 2)
                    s.duration_sec = round(s.end_sec - s.start_sec, 2)
                    deficit -= add

        total = sum(s.duration_sec for s in shots)
        if total > max_sec:
            excess = total - (max_sec - 2.0)
            for idx in reversed(range(len(shots))):
                if excess <= 0.0:
                    break
                s = shots[idx]
                reducible = max(0.0, s.duration_sec - 2.0)
                cut = min(excess, reducible)
                if cut > 0.05:
                    s.end_sec = round(s.end_sec - cut, 2)
                    s.duration_sec = round(s.end_sec - s.start_sec, 2)
                    excess -= cut

        return shots

    def sanitize_climax_shots_with_visual_telemetry(
        self,
        shots: List[DirectorialShot],
        visual_cues: List[VisualSceneCue],
        impact_t: float
    ) -> List[DirectorialShot]:
        """
        Universal Climax Gate:
        Guarantees that for ANY anime edit, any shot scheduled AFTER the beat drop (t >= impact_t)
        must meet the kinetic energy floor. If a shot is static scenery or filler texture (like a
        cracked ceiling hole or wall pan), it is automatically replaced with the highest-energy
        sakuga shot available in the visual cues pool!
        """
        if not visual_cues:
            return shots

        # Find all climax-eligible sakuga shots in the visual cues
        climax_pool = [c for c in visual_cues if c.is_climax_eligible]
        if not climax_pool:
            return shots

        # Sort climax pool by kinetic energy descending
        climax_pool.sort(key=lambda x: x.kinetic_score, reverse=True)

        sanitized_shots = []
        cum_t = 0.0
        used_starts = {round(s.start_sec, 2) for s in shots}

        for s in shots:
            if cum_t >= impact_t - 0.2:
                # This shot is in the climax window!
                matched_cue = next((c for c in visual_cues if abs(c.start_sec - s.start_sec) < 0.5), None)
                if matched_cue and not matched_cue.is_climax_eligible:
                    # REJECT FILLER / STATIC SHOT!
                    # Find best replacement from climax pool that hasn't been used yet
                    replacement = next((c for c in climax_pool if round(c.start_sec, 2) not in used_starts), None)
                    if replacement:
                        print(f"  [!] Universal Climax Guard: Replaced filler shot '{s.shot_id}' ({s.start_sec:.2f}s, {matched_cue.visual_category}) with SAKUGA ({replacement.start_sec:.2f}s -> {replacement.end_sec:.2f}s, kinetic={replacement.kinetic_score})")
                        used_starts.add(round(replacement.start_sec, 2))
                        s = DirectorialShot(
                            shot_id=f"sakuga_{replacement.start_sec:.0f}",
                            start_sec=replacement.start_sec,
                            end_sec=replacement.end_sec,
                            duration_sec=replacement.duration_sec,
                            speaker="Protagonist",
                            dialogue_or_visual=f"[{replacement.visual_category} - Kinetic Combat]",
                            emotional_frequency="SAKUGA_CLIMAX",
                            gold_subtitle_keyphrase=None
                        )
            sanitized_shots.append(s)
            cum_t += s.duration_sec

        return sanitized_shots

    def _build_plan_from_json(
        self,
        data: Dict[str, Any],
        music_candidates: List[AudioCandidateTrack],
        visual_cues: Optional[List[VisualSceneCue]] = None
    ) -> UnifiedDirectorialPlan:
        """Parses JSON data into UnifiedDirectorialPlan with 50s-90s enforcement & calculated audio drop alignment."""
        shots = []
        for s in data.get("shots", []):
            st = float(s.get("start_sec") if s.get("start_sec") is not None else s.get("start", 0.0))
            if "end_sec" in s and s["end_sec"] is not None:
                en = float(s["end_sec"])
            elif "end" in s and s["end"] is not None:
                en = float(s["end"])
            elif "duration_sec" in s and s["duration_sec"] is not None:
                en = st + float(s["duration_sec"])
            elif "duration" in s and s["duration"] is not None:
                en = st + float(s["duration"])
            else:
                en = st + 5.0
            dur = round(en - st, 2)
            if dur <= 0.1:
                continue
            shots.append(DirectorialShot(
                shot_id=str(s.get("shot_id") or f"shot_{len(shots)+1}"),
                start_sec=st,
                end_sec=en,
                duration_sec=dur,
                speaker=str(s.get("speaker") or ""),
                dialogue_or_visual=str(s.get("text") or s.get("dialogue_or_visual") or ""),
                emotional_frequency=str(s.get("emotional_frequency") or "AURA"),
                gold_subtitle_keyphrase=s.get("gold_keyphrase") or s.get("gold_subtitle_keyphrase")
            ))

        # Preserve deterministic storyboard timings verbatim while giving live AI plans breathing gaps
        dominant_emotion = str(data.get("dominant_emotion") or "hype").strip().lower()
        recommended_song_query = data.get("recommended_song_query")
        if isinstance(recommended_song_query, str):
            recommended_song_query = recommended_song_query.strip() or None
        else:
            recommended_song_query = None

        chosen_track_name = str(data.get("chosen_music_track") or "").strip()
        track = next(
            (t for t in music_candidates if chosen_track_name and (chosen_track_name.lower() in t.name.lower() or t.name.lower() in chosen_track_name.lower())),
            None
        )
        if track is None:
            # Engage Anti-Dissonance Guard across candidate library using this edit's emotional tags
            emotion_tags = [tok for tok in re.split(r"[\s_\-/]+", dominant_emotion) if tok]
            for s in shots:
                emotion_tags.extend(tok.lower() for tok in re.split(r"[\s_\-/]+", s.emotional_frequency or "") if tok)
            local_selector = AudioDirector(library=music_candidates)
            track = local_selector.select_best_track(
                narrative_theme=str(data.get("narrative_arc") or ""),
                scene_emotion_tags=emotion_tags
            )
        skip_dialogue_padding = bool(data.get("_deterministic", False))

        if not skip_dialogue_padding:
            shots = self._deduplicate_and_clean_shots(shots)
            raw_durations = [s.duration_sec for s in shots]
            shots = self._pad_dialogue_shots(shots)
        else:
            raw_durations = [s.duration_sec for s in shots]

        if "video_impact_timestamp_sec" in data and data["video_impact_timestamp_sec"] is not None:
            raw_impact = float(data["video_impact_timestamp_sec"])
            if skip_dialogue_padding:
                impact_t = raw_impact
            else:
                # Shift explicit impact timestamp by exact breathing padding added to shots preceding the drop
                cum_raw = 0.0
                pad_delta = 0.0
                for idx, s in enumerate(shots):
                    if cum_raw >= raw_impact - 0.5:
                        break
                    pad_delta += (s.duration_sec - raw_durations[idx])
                    cum_raw += raw_durations[idx]
                impact_t = round(max(0.0, raw_impact + pad_delta), 2)
        else:
            computed_impact = 0.0
            found_climax = False
            for s in shots:
                hay = f"{s.shot_id} {s.dialogue_or_visual} {s.emotional_frequency}".lower()
                if any(k in hay for k in ["drop", "sakuga", "climax", "impact", "red_roc", "drums", "domain", "bankai", "hinokami"]):
                    found_climax = True
                    break
                computed_impact += s.duration_sec
            raw_total = sum(s.duration_sec for s in shots)
            impact_t = round(computed_impact, 2) if (found_climax and computed_impact > 0.0) else round(max(10.0, raw_total * 0.65), 2)

        shots = self._enforce_duration_bounds(shots, impact_t=impact_t, min_sec=50.0, max_sec=90.0)
        if visual_cues:
            shots = self.sanitize_climax_shots_with_visual_telemetry(shots, visual_cues, impact_t)
        total_video_dur = sum(s.duration_sec for s in shots)

        music_entry_video_sec = float(data.get("music_entry_video_sec") or 0.0)
        music_start_offset_sec = float(data["chosen_music_start_offset_sec"]) if data.get("chosen_music_start_offset_sec") is not None else None
        dlg_vol = float(data.get("bgm_volume_dialogue") or 0.55)
        climax_vol = float(data.get("bgm_volume_climax") or 0.98)
        vac_dur = float(data.get("pre_drop_vacuum_sec") or 0.30)
        audio_energy_arc = str(data.get("audio_energy_arc") or "")

        effective_track = track
        if effective_track.drop_second <= 0.0:
            if music_start_offset_sec is not None:
                try:
                    from dataclasses import replace as _dc_replace
                    off = max(0.0, float(music_start_offset_sec))
                    effective_track = _dc_replace(track, drop_second=round(impact_t + off, 2))
                except (TypeError, ValueError):
                    pass

        audio_plan = self.audio_director.calculate_drop_alignment(
            track=effective_track,
            video_impact_timestamp=impact_t,
            video_total_duration=total_video_dur,
            vacuum_duration_sec=vac_dur,
            dlg_vol=dlg_vol,
            climax_vol=climax_vol,
            music_entry_video_sec=music_entry_video_sec,
            music_start_offset_sec=music_start_offset_sec,
            audio_energy_arc=audio_energy_arc
        )

        trending_song_candidates = data.get("trending_song_candidates") or []
        if isinstance(trending_song_candidates, list):
            clean_cands = [c for c in trending_song_candidates if isinstance(c, dict)]
        else:
            clean_cands = []

        return UnifiedDirectorialPlan(
            title=data.get("title", "Cinematic Anime Masterpiece"),
            narrative_arc=data.get("narrative_arc", "Forward Narrative"),
            target_duration_sec=round(total_video_dur, 2),
            shots=shots,
            audio_plan=audio_plan,
            directorial_rationale=data.get("rationale", ""),
            gold_subtitles_config={
                "font": "Komika Axis",
                "template": "gum_gum",
                "gold_color": "&H0032B2FA&",
                "fontsize": 46
            },
            dominant_emotion=dominant_emotion,
            recommended_song_query=recommended_song_query,
            chosen_music_track=str(data.get("chosen_music_track") or effective_track.name),
            trending_song_candidates=clean_cands
        )

