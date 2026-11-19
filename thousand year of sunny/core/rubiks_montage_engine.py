"""
rubiks_montage_engine.py - Thousand Sunny V2 Combinatorial Editorial Solver
Implements the 3-Stage Ingestion Funnel & the "Option 1" Strict Forward-Chronological Rubik's Cube Engine.

Architectural Guarantees:
1. Strict Forward Chronological Flow (Option 1):
   Guarantees zero timeline collapse, causal consistency, and eliminates backwards jumps:
       start_sec(Tile_1) < start_sec(Tile_2) < ... < start_sec(Tile_n)
       end_sec(Tile_i) <= start_sec(Tile_{i+1})
2. Multi-Tier Duration Windows:
   Supports both micro viral shorts (15s - 30s) and full cinematic edits (60s - 90s).
3. Flexible N-Stage Recipes:
   - 3-Stage: Hook -> Build -> Climax / Payoff
   - 4-Stage: Hook -> Build -> Climax -> Outro
   - 5-Stage: Hook -> Build_1 -> Build_2 -> Climax -> Outro
4. Color Harmony Checking:
   Ensures emotional frequencies harmonize (e.g. Despair -> Oath -> Sakuga, Tension -> Silent Aura -> Catharsis).
"""

import os
import sys
import json
import itertools
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Any

@dataclass
class EditorialTile:
    id: str
    role: str                       # "HOOK", "BUILD", "CLIMAX", "PAYOFF", "OUTRO"
    theme_color: str                # e.g. "DESPAIR", "MYTHIC_LORE", "SILENT_AURA", "SACRED_OATH", "ROARING_SAKUGA", "COMBAT", "PROPHECY", "AURA", "TRAGEDY"
    start_sec: float
    end_sec: float
    duration: float                 # Natural duration in seconds
    speaker: str = ""
    transcript: str = ""
    impact_landmark_sec: Optional[float] = None  # Exact timestamp of punch / beat drop inside tile
    vocal_db: float = -20.0
    has_subbass: bool = False
    vision_description: str = ""

@dataclass
class HypeCutCandidate:
    id: str
    title: str
    theme_storyline: str            # e.g. "GRIEF_TO_AWAKENING", "SACRED_OATH_AND_RED_ROC", "COLD_WALK_DISRESPECT"
    tiles: List[EditorialTile]      # Complete forward-chronological tile sequence
    total_duration_sec: float
    beat_sync_offset_sec: float     # Offset inside climax tile to align impact on music drop
    gold_subtitle_keyphrase: str
    quality_score: float
    recipe_type: str = "3_STAGE"    # "3_STAGE", "4_STAGE", "5_STAGE"

    @property
    def hook(self) -> EditorialTile:
        return self.tiles[0]

    @property
    def build(self) -> EditorialTile:
        return self.tiles[1] if len(self.tiles) > 2 else self.tiles[0]

    @property
    def payoff(self) -> EditorialTile:
        # Payoff / Climax tile (typically second to last or last depending on outro)
        if len(self.tiles) >= 4:
            return self.tiles[-2]  # Climax right before Outro
        return self.tiles[-1]

    @property
    def outro(self) -> Optional[EditorialTile]:
        return self.tiles[-1] if len(self.tiles) >= 4 else None

@dataclass
class EpisodeYieldDecision:
    episode_num: int
    yield_count: int                # N in {0, 1, 2, 3, 4}
    selected_edits: List[HypeCutCandidate]
    rejected_reasons: List[str]

class RubiksMontageEngine:
    """
    Combinatorial Editorial Solver that rotates tiles across emotional, narrative,
    and acoustic dimensions while enforcing strict chronological causality (Option 1).
    """

    HARMONIOUS_COLORWAYS = {
        # Despair & Loyalty -> Awakening / Triumph
        ("DESPAIR", "DESPAIR", "GEAR5_AWAKENING"): "GRIEF_TO_TRIUMPH",
        ("DESPAIR", "FAITH", "GEAR5_AWAKENING"): "FAITH_TO_TRIUMPH",
        ("DESPAIR", "SACRED_OATH", "ROARING_SAKUGA"): "OATH_TO_SAKUGA",
        ("TRAGEDY", "SACRED_OATH", "COMBAT"): "SACRED_OATH_TO_RED_ROC",
        
        # Mythic Lore & Prophecy -> Triumph
        ("MYTHIC_LORE", "MYTHIC_LORE", "GEAR5_AWAKENING"): "ANCIENT_PROPHECY_FULFILLED",
        ("MYTHIC_LORE", "MYTHIC_LORE", "ROARING_SAKUGA"): "ODEN_WILL_FULFILLED",
        ("PROPHECY", "PROPHECY", "COMBAT"): "DAWN_PROPHECY_FULFILLED",
        
        # Silent Aura & Disrespect
        ("TENSION_DARE", "SILENT_AURA", "SILENT_AURA"): "THE_COLD_WALK_DISRESPECT",
        ("TENSION_DARE", "SILENT_AURA", "ROARING_SAKUGA"): "COLD_WALK_TO_IMPACT",
        ("AURA", "SILENT_AURA", "COMBAT"): "AURA_TO_CLIMAX",
        ("AURA", "TRAGEDY", "COMBAT"): "DISRESPECT_TO_WRATH",
        
        # Comedy & Slapstick Meme
        ("COMEDY_CHALLENGE", "COMEDY_STUBBORN", "COMEDY_REACTION"): "FIREBALL_CHICKEN_MEME",
        ("COMEDY_BANTER", "COMEDY_BANTER", "COMEDY_REACTION"): "SLAPSTICK_PEAK",

        # Podcast, Interview & Educational Hype Cut Colorways
        ("QUESTION", "CONTEXT", "TAKEAWAY"): "INTERVIEW_REVELATION",
        ("HOOK", "INSIGHT", "PUNCHLINE"): "HIGH_RETENTION_HOOK",
        ("CHALLENGE", "DEBATE", "RESOLUTION"): "CONVERSATION_BREAKTHROUGH",
        ("STORY", "BUILD", "LESSON"): "EDUCATIONAL_MASTERY",
        ("HOOK", "BUILD", "CLIMAX"): "NARRATIVE_HYPE_CUT",
    }

    def __init__(
        self,
        target_duration_range: Tuple[float, float] = (60.0, 90.0),
        strict_forward_flow: bool = True
    ):
        self.min_dur, self.max_dur = target_duration_range
        self.strict_forward_flow = strict_forward_flow

    def check_color_harmony(self, *colors: str) -> Optional[str]:
        """Checks if the sequence of colors forms an emotionally coherent narrative arc."""
        if len(colors) == 3:
            key = (colors[0], colors[1], colors[2])
            if key in self.HARMONIOUS_COLORWAYS:
                return self.HARMONIOUS_COLORWAYS[key]

        # Semantic affinity checks
        primary = colors[0].upper()
        middle = [c.upper() for c in colors[1:-1]]
        climax = colors[-1].upper()

        if any("OATH" in m or "TRAGEDY" in m for m in middle) and ("SAKUGA" in climax or "COMBAT" in climax):
            return "SACRED_OATH_TO_RED_ROC"
        if any("AURA" in m for m in middle) and ("SAKUGA" in climax or "COMBAT" in climax):
            return "COLD_WALK_TO_IMPACT"
        if any("LORE" in m or "PROPHECY" in m for m in middle) and ("SAKUGA" in climax or "AWAKENING" in climax):
            return "PROPHECY_FULFILLED"
        if "COMEDY" in primary and "COMEDY" in climax:
            return "COMEDY_VIRAL"

        # Default narrative fallback if tension builds towards climax
        if ("SAKUGA" in climax or "COMBAT" in climax or "AWAKENING" in climax):
            return "EPIC_CLIMAX_BUILD"
        if ("TAKEAWAY" in climax or "PUNCHLINE" in climax or "CLIMAX" in climax or "RESOLUTION" in climax or "LESSON" in climax):
            return "PODCAST_HYPE_PAYOFF"

        return "NARRATIVE_SEQUENCE"

    def solve_option1_forward_flow(
        self,
        hooks: List[EditorialTile],
        buildups: List[EditorialTile],
        climaxes: List[EditorialTile],
        outros: Optional[List[EditorialTile]] = None,
        allow_double_build: bool = True
    ) -> List[HypeCutCandidate]:
        """
        Executes strict Option 1 Forward Chronological Combinatorial Solving.
        Enforces start_sec(t_i) < start_sec(t_{i+1}) and end_sec(t_i) <= start_sec(t_{i+1}).
        Eliminates timeline collapse, causal inversion, and character teleportation.
        """
        candidates: List[HypeCutCandidate] = []
        outros = outros or []

        # 1. Evaluate 3-Stage Recipes (Hook -> Build -> Climax)
        if not outros:
            for h in hooks:
                for b in buildups:
                    for p in climaxes:
                        tiles = [h, b, p]
                        if not self._is_forward_chronological(tiles):
                            continue
                        
                        total_dur = sum(t.duration for t in tiles)
                        if not (self.min_dur <= total_dur <= self.max_dur):
                            continue

                        cand = self._build_candidate(tiles, "3_STAGE", total_dur)
                        if cand:
                            candidates.append(cand)

        # 2. Evaluate 4-Stage Recipes (Hook -> Build -> Climax -> Outro)
        if outros:
            for h in hooks:
                for b in buildups:
                    for p in climaxes:
                        for o in outros:
                            tiles = [h, b, p, o]
                            if not self._is_forward_chronological(tiles):
                                continue

                            total_dur = sum(t.duration for t in tiles)
                            if not (self.min_dur <= total_dur <= self.max_dur):
                                continue

                            cand = self._build_candidate(tiles, "4_STAGE", total_dur)
                            if cand:
                                candidates.append(cand)

        # 3. Evaluate 5-Stage Recipes (Hook -> Build_1 -> Build_2 -> Climax -> Outro)
        if allow_double_build and outros and len(buildups) >= 2:
            for h in hooks:
                for b1, b2 in itertools.permutations(buildups, 2):
                    for p in climaxes:
                        for o in outros:
                            tiles = [h, b1, b2, p, o]
                            if not self._is_forward_chronological(tiles):
                                continue

                            total_dur = sum(t.duration for t in tiles)
                            if not (self.min_dur <= total_dur <= self.max_dur):
                                continue

                            cand = self._build_candidate(tiles, "5_STAGE", total_dur)
                            if cand:
                                candidates.append(cand)

        # Sort candidates descending by quality score
        candidates.sort(key=lambda x: x.quality_score, reverse=True)
        return candidates

    def _is_forward_chronological(self, tiles: List[EditorialTile]) -> bool:
        """Enforces strict chronological sequence with zero backward time jumps."""
        if not self.strict_forward_flow:
            return True

        for i in range(len(tiles) - 1):
            if tiles[i].end_sec > tiles[i + 1].start_sec:
                return False
            if tiles[i].start_sec >= tiles[i + 1].start_sec:
                return False
        return True

    def _build_candidate(
        self,
        tiles: List[EditorialTile],
        recipe_type: str,
        total_dur: float
    ) -> Optional[HypeCutCandidate]:
        """Constructs and scores a HypeCutCandidate from an aligned tile sequence."""
        colors = [t.theme_color for t in tiles]
        storyline_theme = self.check_color_harmony(*colors)
        if not storyline_theme:
            return None

        # Climax tile is second to last if outro exists, otherwise last tile
        climax_tile = tiles[-2] if len(tiles) >= 4 else tiles[-1]

        # Landmark offset inside climax
        if climax_tile.impact_landmark_sec and climax_tile.impact_landmark_sec >= climax_tile.start_sec:
            impact_offset = climax_tile.impact_landmark_sec - climax_tile.start_sec
        else:
            impact_offset = climax_tile.duration * 0.45

        # Quality scoring
        has_impact_multiplier = 1.35 if climax_tile.impact_landmark_sec else 1.0
        has_subbass_multiplier = 1.25 if climax_tile.has_subbass else 1.0
        
        # Synergy bonuses
        synergy = 1.0
        if any("OATH" in t.theme_color or "TRAGEDY" in t.theme_color for t in tiles):
            synergy *= 1.25
        if any("AURA" in t.theme_color for t in tiles):
            synergy *= 1.20
        if any("PROPHECY" in t.theme_color for t in tiles):
            synergy *= 1.15

        # Duration sweet-spot bonus (closer to midpoint of min_dur and max_dur)
        mid_dur = (self.min_dur + self.max_dur) / 2.0
        dur_penalty = 1.0 - (abs(total_dur - mid_dur) / (self.max_dur - self.min_dur + 1e-5)) * 0.2

        base_score = 7.0 + len(tiles) * 0.5
        q_score = base_score * has_impact_multiplier * has_subbass_multiplier * synergy * dur_penalty

        candidate_id = f"edit_{storyline_theme.lower()}_{int(tiles[0].start_sec)}_{int(total_dur)}s"
        
        # Subtitle keyphrase
        if climax_tile.transcript:
            words = climax_tile.transcript.strip().split()
            keyphrase = " ".join(words[-4:]) if len(words) >= 4 else climax_tile.transcript
        else:
            keyphrase = "CLIMAX"

        return HypeCutCandidate(
            id=candidate_id,
            title=storyline_theme.replace("_", " ").title(),
            theme_storyline=storyline_theme,
            tiles=tiles,
            total_duration_sec=round(total_dur, 2),
            beat_sync_offset_sec=round(impact_offset, 2),
            gold_subtitle_keyphrase=keyphrase,
            quality_score=round(q_score, 2),
            recipe_type=recipe_type
        )

    def arbitrate_final_yield(
        self,
        candidates: List[HypeCutCandidate],
        max_yield: int = 4
    ) -> EpisodeYieldDecision:
        """Arbitrates the final independent portfolio (N in {0, 1, 2, 3, 4}) eliminating duplication."""
        if not candidates:
            return EpisodeYieldDecision(
                episode_num=0,
                yield_count=0,
                selected_edits=[],
                rejected_reasons=["No candidates satisfied forward-chronological constraints and duration window."]
            )

        candidates.sort(key=lambda x: x.quality_score, reverse=True)
        selected: List[HypeCutCandidate] = []
        seen_hooks = set()
        seen_themes = set()

        for cand in candidates:
            if len(selected) >= max_yield:
                break
            
            # Avoid duplicate opening hooks
            if cand.hook.id in seen_hooks:
                continue
            # Avoid duplicate narrative themes
            if cand.theme_storyline in seen_themes:
                continue

            selected.append(cand)
            seen_hooks.add(cand.hook.id)
            seen_themes.add(cand.theme_storyline)

        return EpisodeYieldDecision(
            episode_num=1015,
            yield_count=len(selected),
            selected_edits=selected,
            rejected_reasons=[]
        )

    def generate_remotion_manifest(
        self,
        edit: HypeCutCandidate,
        music_track: str = "experience_track.mp3"
    ) -> Dict[str, Any]:
        """Translates the winning candidate into a full Remotion/HypeMontage manifest."""
        timeline_shots = []
        curr_t = 0.0

        for idx, t in enumerate(edit.tiles):
            timeline_shots.append({
                "index": idx,
                "role": t.role,
                "start_sec": t.start_sec,
                "end_sec": t.end_sec,
                "duration_sec": t.duration,
                "timeline_in": round(curr_t, 2),
                "timeline_out": round(curr_t + t.duration, 2),
                "speaker": t.speaker,
                "transcript": t.transcript,
                "theme_color": t.theme_color,
                "impact_offset": edit.beat_sync_offset_sec if t.role in ("CLIMAX", "PAYOFF") else None
            })
            curr_t += t.duration

        return {
            "edit_id": edit.id,
            "title": edit.title,
            "theme": edit.theme_storyline,
            "recipe_type": edit.recipe_type,
            "total_duration_sec": edit.total_duration_sec,
            "aspect_ratio": "1:1",
            "resolution": [1080, 1080],
            "fps": 24,
            "soundtrack": music_track,
            "timeline": timeline_shots,
            "subtitles": {
                "keyphrase_gold": edit.gold_subtitle_keyphrase,
                "font": "Trebuchet MS",
                "gold_color": "&H0032B2FA&"
            }
        }
