"""
sanji_rubiks_engine.py - Dedicated Podcast & Whop Copy of the Combinatorial Editorial Solver.
Cloned from rubiks_montage_engine.py so Sanji's podcast multi-shot workflow can evolve
independently without touching the original rubiks_montage_engine.py used by luffy.py.

Architectural Guarantees:
1. Strict Forward Chronological Flow (Option 1):
   Guarantees zero timeline collapse, causal consistency, and eliminates backwards jumps:
       start_sec(Tile_1) < start_sec(Tile_2) < ... < start_sec(Tile_n)
       end_sec(Tile_i) <= start_sec(Tile_{i+1})
2. Multi-Tier Duration Windows:
   Supports both micro viral podcast shorts (15s - 30s) and full narrative edits (30s - 65s).
3. Flexible N-Stage Recipes:
   - 3-Stage: Hook -> Build -> Climax / Payoff
   - 4-Stage: Hook -> Build -> Climax -> Outro
   - 5-Stage: Hook -> Build_1 -> Build_2 -> Climax -> Outro
4. Assembled-Timeline Context Export (Pre-Dataset 4):
   Produces each combination's exact assembled timeline (0.0s -> total_duration) and
   per-shot vocal decibel telemetry BEFORE Dataset 4 (AI Music Curation & Placement) runs,
   so every Rubik's combination can receive its own mood-matched song and exact drop timing.
"""

import itertools
import re
from bisect import bisect_left
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Any


@dataclass
class SanjiEditorialTile:
    id: str
    role: str                       # "HOOK", "BUILD", "CLIMAX", "PAYOFF", "OUTRO"
    theme_color: str                # e.g. "QUESTION", "HOOK", "CONTEXT", "INSIGHT", "TAKEAWAY", "PUNCHLINE", "RESOLUTION"
    start_sec: float
    end_sec: float
    duration: float                 # Natural duration in seconds
    speaker: str = ""
    transcript: str = ""
    impact_landmark_sec: Optional[float] = None  # Exact timestamp of punchline / vocal peak inside tile
    vocal_db: float = -20.0
    has_subbass: bool = False
    vision_description: str = ""


@dataclass
class SanjiHypeCutCandidate:
    id: str
    title: str
    theme_storyline: str            # e.g. "INTERVIEW_REVELATION", "HIGH_RETENTION_HOOK", "PODCAST_HYPE_PAYOFF"
    tiles: List[SanjiEditorialTile] # Complete forward-chronological tile sequence
    total_duration_sec: float
    beat_sync_offset_sec: float     # Offset inside climax tile to align impact on music drop
    gold_subtitle_keyphrase: str
    quality_score: float
    recipe_type: str = "3_STAGE"    # "3_STAGE", "4_STAGE", "5_STAGE"
    curated_music: Optional[Dict[str, Any]] = field(default=None)

    @property
    def hook(self) -> SanjiEditorialTile:
        return self.tiles[0]

    @property
    def build(self) -> SanjiEditorialTile:
        return self.tiles[1] if len(self.tiles) > 2 else self.tiles[0]

    @property
    def payoff(self) -> SanjiEditorialTile:
        # Payoff / Climax tile (typically second to last or last depending on outro)
        if len(self.tiles) >= 4:
            return self.tiles[-2]  # Climax right before Outro
        return self.tiles[-1]

    @property
    def outro(self) -> Optional[SanjiEditorialTile]:
        return self.tiles[-1] if len(self.tiles) >= 4 else None


@dataclass
class SanjiYieldDecision:
    episode_num: int
    yield_count: int
    selected_edits: List[SanjiHypeCutCandidate]
    rejected_reasons: List[str]


# Backward-friendly aliases local to sanji_rubiks_engine
EditorialTile = SanjiEditorialTile
HypeCutCandidate = SanjiHypeCutCandidate
EpisodeYieldDecision = SanjiYieldDecision


class SanjiRubiksMontageEngine:
    """
    Sanji-dedicated Combinatorial Editorial Solver.
    Solves forward-chronological podcast combinations FIRST, then exports each
    combination's assembled timeline so Dataset 4 can curate a unique song and
    contextual drop placement per combination.
    """

    HARMONIOUS_COLORWAYS = {
        # 1-Stage Standalone High-Energy Podcast Takeaway
        ("PUNCHLINE",): "STANDALONE_MIC_DROP",
        ("TAKEAWAY",): "STANDALONE_INSIGHT_RANT",
        ("CLIMAX",): "STANDALONE_PAYOFF",

        # 2-Stage Fast Q&A / Direct Hook -> Payoff (ends right on climax, zero fluff)
        ("QUESTION", "PUNCHLINE"): "QA_MIC_DROP",
        ("QUESTION", "TAKEAWAY"): "QA_INSIGHT_DROP",
        ("HOOK", "PUNCHLINE"): "DIRECT_HOOK_PAYOFF",
        ("HOOK", "TAKEAWAY"): "BOLD_CLAIM_PAYOFF",
        ("HOOK", "CLIMAX"): "FAST_HOOK_CLIMAX",

        # 3-Stage+ Podcast, Interview & Educational Hype Cut Colorways
        ("QUESTION", "CONTEXT", "TAKEAWAY"): "INTERVIEW_REVELATION",
        ("HOOK", "INSIGHT", "PUNCHLINE"): "HIGH_RETENTION_HOOK",
        ("CHALLENGE", "DEBATE", "RESOLUTION"): "CONVERSATION_BREAKTHROUGH",
        ("STORY", "BUILD", "LESSON"): "EDUCATIONAL_MASTERY",
        ("HOOK", "BUILD", "CLIMAX"): "NARRATIVE_HYPE_CUT",
        ("QUESTION", "INSIGHT", "PUNCHLINE"): "DEEP_DIVE_PUNCHLINE",
        ("QUESTION", "CONTEXT", "PUNCHLINE"): "QUESTION_TO_REVEAL",
        ("HOOK", "CONTEXT", "TAKEAWAY"): "CORE_THESIS_BREAKDOWN",
        ("HOOK", "CONTEXT", "PUNCHLINE"): "VIRAL_CLIP_REVEAL",
        ("QUESTION", "INSIGHT", "TAKEAWAY"): "EXPERT_INSIGHT_DROP",
    }

    # Research-backed viral hook triggers (open loops & counter-intuitive claims) vs slow intros
    HOOK_OPEN_LOOP_PATTERNS = (
        "why ", "how ", "never ", "mistake", "wrong", "secret", "truth", "crazy",
        "actually", "most people", "nobody", "the reason", "exact moment", "stop ",
        "problem is", "don't ", "billion", "million", "future",
    )
    SLOW_INTRO_PATTERNS = (
        "welcome back", "hey guys", "thanks for having me", "thank you for having me",
        "good to be here", "nice to meet you", "subscribe to",
    )

    def __init__(
        self,
        target_duration_range: Tuple[float, float] = (15.0, 65.0),
        strict_forward_flow: bool = True,
        max_inter_tile_gap_sec: float = 18.0,
        max_arc_span_sec: float = 80.0,
    ):
        self._target_duration_range = target_duration_range
        self.min_dur, self.max_dur = target_duration_range
        self.strict_forward_flow = strict_forward_flow
        self.max_inter_tile_gap_sec = max_inter_tile_gap_sec
        self.max_arc_span_sec = max_arc_span_sec

    @property
    def target_duration_range(self) -> Tuple[float, float]:
        return (self.min_dur, self.max_dur)

    @target_duration_range.setter
    def target_duration_range(self, value: Tuple[float, float]) -> None:
        self._target_duration_range = value
        self.min_dur, self.max_dur = float(value[0]), float(value[1])

    def check_color_harmony(self, *colors: str) -> Optional[str]:
        """Checks if the sequence of colors forms a coherent podcast narrative arc (1-stage to 5-stage)."""
        if len(colors) == 1:
            key1 = (colors[0].upper(),)
            return self.HARMONIOUS_COLORWAYS.get(key1, "STANDALONE_MIC_DROP")

        if len(colors) == 2:
            key2 = (colors[0].upper(), colors[1].upper())
            if key2 in self.HARMONIOUS_COLORWAYS:
                return self.HARMONIOUS_COLORWAYS[key2]
            return "QA_MIC_DROP" if "QUESTION" in colors[0].upper() else "DIRECT_HOOK_PAYOFF"

        if len(colors) >= 3:
            # Check primary 3-arc signature (Hook, first Build, Climax/Payoff)
            climax_idx = -2 if len(colors) >= 4 else -1
            key3 = (colors[0].upper(), colors[1].upper(), colors[climax_idx].upper())
            if key3 in self.HARMONIOUS_COLORWAYS:
                return self.HARMONIOUS_COLORWAYS[key3]

        climax = colors[-2].upper() if len(colors) >= 4 else colors[-1].upper()
        if any(k in climax for k in ("TAKEAWAY", "PUNCHLINE", "CLIMAX", "RESOLUTION", "LESSON")):
            return "PODCAST_HYPE_PAYOFF"

        return "NARRATIVE_SEQUENCE"

    def _score_hook_power(self, hook_tile: SanjiEditorialTile) -> float:
        """
        Scores opening 1-3s retention power based on short-form podcast best practices:
        rewards clean complete sentence starts, questions, open loops, counter-intuitive claims, and numbers;
        penalizes slow greeting intros and mid-sentence continuation fragments.
        """
        raw_txt = (hook_tile.transcript or "").strip()
        txt = raw_txt.lower()
        if not txt:
            return 1.0

        mult = 1.0
        if any(p in txt for p in self.SLOW_INTRO_PATTERNS):
            return 0.65
        # Penalize mid-sentence lowercase fragments ("been that much...", "to be better...", "and then...")
        if raw_txt[0].islower():
            mult *= 0.68
        if "?" in txt:
            mult *= 1.12
        if re.search(r"\d+|%|\$", txt):
            mult *= 1.08
        if any(p in txt for p in self.HOOK_OPEN_LOOP_PATTERNS):
            mult *= 1.10
        # Crisp opening hooks (2.0s - 7.5s) grab attention faster than rambling 15s setups
        if 2.0 <= hook_tile.duration <= 7.5:
            mult *= 1.06
        return mult

    def solve_option1_forward_flow(
        self,
        hooks: List[SanjiEditorialTile],
        buildups: List[SanjiEditorialTile],
        climaxes: List[SanjiEditorialTile],
        outros: Optional[List[SanjiEditorialTile]] = None,
        allow_double_build: bool = True,
        allow_two_stage: bool = True,
        allow_single_stage: bool = True,
    ) -> List[SanjiHypeCutCandidate]:
        """
        Executes strict Option 1 Forward Chronological Combinatorial Solving across
        research-backed podcast recipes:
        - 1_STAGE: Standalone continuous high-energy rant/payoff (quality-gated)
        - 2_STAGE: Hook -> Climax (fast Host Question -> Guest Answer, ends right on payoff)
        - 3_STAGE: Hook -> Build -> Climax (classic 30-45s viral arc, no dragging outro)
        - 4_STAGE: Hook -> Build -> Climax -> Outro
        - 5_STAGE: Hook -> Build_1 -> Build_2 -> Climax -> Outro
        """
        candidates: List[SanjiHypeCutCandidate] = []
        outros = outros or []

        def _precheck_ok(t: SanjiEditorialTile, is_outro: bool = False) -> bool:
            if t.vocal_db < -45.0:
                return False
            if is_outro and t.duration > 12.0:
                return False
            return True

        hooks_valid = [t for t in hooks if _precheck_ok(t)]
        builds_valid = [t for t in buildups if _precheck_ok(t)]
        climaxes_valid = [t for t in climaxes if _precheck_ok(t)]
        outros_valid = [t for t in outros if _precheck_ok(t, is_outro=True)]

        # 0A. Evaluate 1-Stage Standalone Moments (quality-gated: must meet min_dur & strong vocal emphasis)
        if allow_single_stage:
            standalone_min = max(12.0, self.min_dur)
            for p in climaxes_valid:
                if standalone_min <= p.duration <= self.max_dur and p.vocal_db > -20.5:
                    cand = self._build_candidate([p], "1_STAGE", p.duration)
                    if cand:
                        candidates.append(cand)

        if self.strict_forward_flow:
            hooks_s = sorted(hooks_valid, key=lambda t: (t.start_sec, t.end_sec))
            builds_s = sorted(builds_valid, key=lambda t: (t.start_sec, t.end_sec))
            climaxes_s = sorted(climaxes_valid, key=lambda t: (t.start_sec, t.end_sec))
            outros_s = sorted(outros_valid, key=lambda t: (t.start_sec, t.end_sec))

            b_starts = [t.start_sec for t in builds_s]
            c_starts = [t.start_sec for t in climaxes_s]
            o_starts = [t.start_sec for t in outros_s]

            all_nonneg = all(
                t.duration >= 0.0
                for lst in (hooks_s, builds_s, climaxes_s, outros_s)
                for t in lst
            )
            max_gap = self.max_inter_tile_gap_sec if self.max_inter_tile_gap_sec > 0 else float("inf")
            max_span = self.max_arc_span_sec if self.max_arc_span_sec > 0 else float("inf")

            def _hi_start(prev_tile: SanjiEditorialTile, first_tile: SanjiEditorialTile) -> float:
                hi = prev_tile.end_sec + max_gap
                if max_span < float("inf") and all_nonneg:
                    hi = min(hi, first_tile.start_sec + max_span)
                return hi

            # 0B. Evaluate 2-Stage Recipes (Hook -> Climax: fast Q&A / Direct Payoff)
            if allow_two_stage:
                two_stage_min = max(8.0, self.min_dur * 0.75)
                n_c = len(climaxes_s)
                for h in hooks_s:
                    if all_nonneg and h.duration > self.max_dur:
                        continue
                    hi_p = _hi_start(h, h)
                    j = bisect_left(c_starts, h.end_sec)
                    while j < n_c and c_starts[j] <= hi_p:
                        p = climaxes_s[j]
                        j += 1
                        if p.start_sec <= h.start_sec or p.start_sec < h.end_sec:
                            continue
                        total_dur = h.duration + p.duration
                        if not (two_stage_min <= total_dur <= self.max_dur):
                            continue
                        tiles = [h, p]
                        if not self._is_forward_chronological(tiles):
                            continue
                        cand = self._build_candidate(tiles, "2_STAGE", total_dur)
                        if cand:
                            candidates.append(cand)

            # 1. Evaluate 3-Stage Recipes (Hook -> Build -> Climax)
            n_b = len(builds_s)
            n_c = len(climaxes_s)
            for h in hooks_s:
                if all_nonneg and h.duration > self.max_dur:
                    continue
                hi_b = _hi_start(h, h)
                ib = bisect_left(b_starts, h.end_sec)
                while ib < n_b and b_starts[ib] <= hi_b:
                    b = builds_s[ib]
                    ib += 1
                    if b.start_sec <= h.start_sec or b.start_sec < h.end_sec:
                        continue
                    dur_hb = h.duration + b.duration
                    if all_nonneg and dur_hb > self.max_dur:
                        continue
                    hi_p = _hi_start(b, h)
                    ic = bisect_left(c_starts, b.end_sec)
                    while ic < n_c and c_starts[ic] <= hi_p:
                        p = climaxes_s[ic]
                        ic += 1
                        if p.start_sec <= b.start_sec or p.start_sec < b.end_sec:
                            continue
                        total_dur = dur_hb + p.duration
                        if not (self.min_dur <= total_dur <= self.max_dur):
                            continue
                        tiles = [h, b, p]
                        if not self._is_forward_chronological(tiles):
                            continue
                        cand = self._build_candidate(tiles, "3_STAGE", total_dur)
                        if cand:
                            candidates.append(cand)

            # 2. Evaluate 4-Stage Recipes (Hook -> Build -> Climax -> Outro)
            if outros_s:
                n_o = len(outros_s)
                for h in hooks_s:
                    if all_nonneg and h.duration > self.max_dur:
                        continue
                    hi_b = _hi_start(h, h)
                    ib = bisect_left(b_starts, h.end_sec)
                    while ib < n_b and b_starts[ib] <= hi_b:
                        b = builds_s[ib]
                        ib += 1
                        if b.start_sec <= h.start_sec or b.start_sec < h.end_sec:
                            continue
                        dur_hb = h.duration + b.duration
                        if all_nonneg and dur_hb > self.max_dur:
                            continue
                        hi_p = _hi_start(b, h)
                        ic = bisect_left(c_starts, b.end_sec)
                        while ic < n_c and c_starts[ic] <= hi_p:
                            p = climaxes_s[ic]
                            ic += 1
                            if p.start_sec <= b.start_sec or p.start_sec < b.end_sec:
                                continue
                            dur_hbp = dur_hb + p.duration
                            if all_nonneg and dur_hbp > self.max_dur:
                                continue
                            hi_o = _hi_start(p, h)
                            io = bisect_left(o_starts, p.end_sec)
                            while io < n_o and o_starts[io] <= hi_o:
                                o = outros_s[io]
                                io += 1
                                if o.start_sec <= p.start_sec or o.start_sec < p.end_sec:
                                    continue
                                total_dur = dur_hbp + o.duration
                                if not (self.min_dur <= total_dur <= self.max_dur):
                                    continue
                                tiles = [h, b, p, o]
                                if not self._is_forward_chronological(tiles):
                                    continue
                                cand = self._build_candidate(tiles, "4_STAGE", total_dur)
                                if cand:
                                    candidates.append(cand)

            # 3. Evaluate 5-Stage Recipes (Hook -> Build_1 -> Build_2 -> Climax -> Outro)
            if allow_double_build and outros_s and len(builds_s) >= 2:
                n_o = len(outros_s)
                for h in hooks_s:
                    if all_nonneg and h.duration > self.max_dur:
                        continue
                    hi_b1 = _hi_start(h, h)
                    ib1 = bisect_left(b_starts, h.end_sec)
                    while ib1 < n_b and b_starts[ib1] <= hi_b1:
                        b1 = builds_s[ib1]
                        ib1 += 1
                        if b1.start_sec <= h.start_sec or b1.start_sec < h.end_sec:
                            continue
                        dur_hb1 = h.duration + b1.duration
                        if all_nonneg and dur_hb1 > self.max_dur:
                            continue
                        hi_b2 = _hi_start(b1, h)
                        ib2 = bisect_left(b_starts, b1.end_sec)
                        while ib2 < n_b and b_starts[ib2] <= hi_b2:
                            b2 = builds_s[ib2]
                            ib2 += 1
                            if b2 is b1 or b2.start_sec <= b1.start_sec or b2.start_sec < b1.end_sec:
                                continue
                            dur_hb12 = dur_hb1 + b2.duration
                            if all_nonneg and dur_hb12 > self.max_dur:
                                continue
                            hi_p = _hi_start(b2, h)
                            ic = bisect_left(c_starts, b2.end_sec)
                            while ic < n_c and c_starts[ic] <= hi_p:
                                p = climaxes_s[ic]
                                ic += 1
                                if p.start_sec <= b2.start_sec or p.start_sec < b2.end_sec:
                                    continue
                                dur_hbp = dur_hb12 + p.duration
                                if all_nonneg and dur_hbp > self.max_dur:
                                    continue
                                hi_o = _hi_start(p, h)
                                io = bisect_left(o_starts, p.end_sec)
                                while io < n_o and o_starts[io] <= hi_o:
                                    o = outros_s[io]
                                    io += 1
                                    if o.start_sec <= p.start_sec or o.start_sec < p.end_sec:
                                        continue
                                    total_dur = dur_hbp + o.duration
                                    if not (self.min_dur <= total_dur <= self.max_dur):
                                        continue
                                    tiles = [h, b1, b2, p, o]
                                    if not self._is_forward_chronological(tiles):
                                        continue
                                    cand = self._build_candidate(tiles, "5_STAGE", total_dur)
                                    if cand:
                                        candidates.append(cand)
        else:
            # 0B. Evaluate 2-Stage Recipes (Hook -> Climax: fast Q&A / Direct Payoff)
            if allow_two_stage:
                two_stage_min = max(8.0, self.min_dur * 0.75)
                for h in hooks_valid:
                    for p in climaxes_valid:
                        tiles = [h, p]
                        if not self._is_forward_chronological(tiles):
                            continue

                        total_dur = sum(t.duration for t in tiles)
                        if not (two_stage_min <= total_dur <= self.max_dur):
                            continue

                        cand = self._build_candidate(tiles, "2_STAGE", total_dur)
                        if cand:
                            candidates.append(cand)

            # 1. Evaluate 3-Stage Recipes (Hook -> Build -> Climax)
            for h in hooks_valid:
                for b in builds_valid:
                    for p in climaxes_valid:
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
            if outros_valid:
                for h in hooks_valid:
                    for b in builds_valid:
                        for p in climaxes_valid:
                            for o in outros_valid:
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
            if allow_double_build and outros_valid and len(builds_valid) >= 2:
                for h in hooks_valid:
                    for b1, b2 in itertools.permutations(builds_valid, 2):
                        for p in climaxes_valid:
                            for o in outros_valid:
                                tiles = [h, b1, b2, p, o]
                                if not self._is_forward_chronological(tiles):
                                    continue

                                total_dur = sum(t.duration for t in tiles)
                                if not (self.min_dur <= total_dur <= self.max_dur):
                                    continue

                                cand = self._build_candidate(tiles, "5_STAGE", total_dur)
                                if cand:
                                    candidates.append(cand)

        candidates.sort(key=lambda x: x.quality_score, reverse=True)
        return candidates

    def _is_forward_chronological(self, tiles: List[SanjiEditorialTile]) -> bool:
        """
        Enforces strict chronological sequence with zero backward jumps AND
        podcast narrative locality (prevents gluing unrelated topics minutes apart).
        """
        if not self.strict_forward_flow:
            return True

        for i in range(len(tiles) - 1):
            if tiles[i].end_sec > tiles[i + 1].start_sec:
                return False
            if tiles[i].start_sec >= tiles[i + 1].start_sec:
                return False
            gap = tiles[i + 1].start_sec - tiles[i].end_sec
            if self.max_inter_tile_gap_sec > 0 and gap > self.max_inter_tile_gap_sec:
                return False

        if len(tiles) >= 2 and self.max_arc_span_sec > 0:
            span = tiles[-1].end_sec - tiles[0].start_sec
            if span > self.max_arc_span_sec:
                return False
        return True

    def _build_candidate(
        self,
        tiles: List[SanjiEditorialTile],
        recipe_type: str,
        total_dur: float,
    ) -> Optional[SanjiHypeCutCandidate]:
        """Constructs and scores a SanjiHypeCutCandidate from an aligned tile sequence."""
        # Guardrail: reject dead-silence/hallucinated tiles or bloated outros
        for t in tiles:
            if t.vocal_db < -45.0:
                return None
            if t.role.upper() == "OUTRO" and t.duration > 12.0:
                return None

        colors = [t.theme_color for t in tiles]
        storyline_theme = self.check_color_harmony(*colors)
        if not storyline_theme:
            return None

        climax_tile = tiles[-2] if len(tiles) >= 4 else tiles[-1]

        if climax_tile.impact_landmark_sec and climax_tile.impact_landmark_sec >= climax_tile.start_sec:
            impact_offset = climax_tile.impact_landmark_sec - climax_tile.start_sec
        else:
            impact_offset = climax_tile.duration * 0.45

        has_impact_multiplier = 1.35 if climax_tile.impact_landmark_sec else 1.0
        # Podcast vocal intensity bonus for emphatic climaxes
        vocal_bonus = 1.15 if climax_tile.vocal_db > -19.0 else (1.05 if climax_tile.vocal_db > -22.0 else 1.0)
        # Hook retention power (questions, open loops, numbers; penalizes slow greetings)
        hook_power = self._score_hook_power(tiles[0])
        # Multi-speaker conversational dynamism (Host Question -> Guest Answer handoff)
        unique_speakers = {t.speaker for t in tiles if t.speaker}
        speaker_synergy = 1.16 if (len(unique_speakers) >= 2 and tiles[0].speaker != climax_tile.speaker) else (
            1.10 if len(unique_speakers) >= 2 else 1.0
        )

        # Balanced recipe base scores: reward crisp payoff endings (2_STAGE & 3_STAGE)
        # instead of letting 4_STAGE/5_STAGE win purely by having more tiles.
        recipe_base = {
            "1_STAGE": 7.4,   # Quality-gated standalone continuous rant/payoff
            "2_STAGE": 8.6,   # Fast Q&A / Hook -> Climax (ends right on payoff)
            "3_STAGE": 8.9,   # Classic Hook -> Setup -> Payoff (ends right on payoff)
            "4_STAGE": 8.7,   # Hook -> Build -> Climax -> Outro
            "5_STAGE": 8.4,   # Deep 5-shot story
        }.get(recipe_type, 8.0)

        mid_dur = (self.min_dur + self.max_dur) / 2.0
        dur_penalty = 1.0 - (abs(total_dur - mid_dur) / (self.max_dur - self.min_dur + 1e-5)) * 0.18

        q_score = recipe_base * has_impact_multiplier * vocal_bonus * hook_power * speaker_synergy * dur_penalty

        candidate_id = f"sanji_{recipe_type.lower()}_{storyline_theme.lower()}_{int(tiles[0].start_sec)}_{int(total_dur)}s"

        if climax_tile.transcript:
            words = climax_tile.transcript.strip().split()
            keyphrase = " ".join(words[-4:]) if len(words) >= 4 else climax_tile.transcript
        else:
            keyphrase = "CLIMAX"

        return SanjiHypeCutCandidate(
            id=candidate_id,
            title=storyline_theme.replace("_", " ").title(),
            theme_storyline=storyline_theme,
            tiles=tiles,
            total_duration_sec=round(total_dur, 2),
            beat_sync_offset_sec=round(impact_offset, 2),
            gold_subtitle_keyphrase=keyphrase,
            quality_score=round(q_score, 2),
            recipe_type=recipe_type,
        )

    def select_diverse_combinations(
        self,
        candidates: List[SanjiHypeCutCandidate],
        target_clips: int = 3,
    ) -> List[SanjiHypeCutCandidate]:
        """
        Selects up to target_clips diverse combinations so each output edit covers
        completely distinct moments (zero shared tiles / zero overlapping time windows
        in Pass 1), while gracefully filling remaining slots on short podcasts.
        """
        if not candidates or target_clips <= 0:
            return []

        ranked = sorted(candidates, key=lambda x: x.quality_score, reverse=True)
        selected: List[SanjiHypeCutCandidate] = []
        used_tile_ids = set()
        used_intervals: List[Tuple[float, float]] = []
        seen_hooks = set()
        seen_climaxes = set()
        seen_outros = set()
        seen_ids = set()

        def _overlaps_used(cand: SanjiHypeCutCandidate) -> bool:
            for t in cand.tiles:
                if t.id in used_tile_ids:
                    return True
                for u_st, u_en in used_intervals:
                    if min(t.end_sec, u_en) - max(t.start_sec, u_st) > 0.5:
                        return True
            return False

        def _register(cand: SanjiHypeCutCandidate) -> None:
            selected.append(cand)
            seen_ids.add(cand.id)
            seen_hooks.add(cand.hook.id)
            seen_climaxes.add(cand.payoff.id)
            if cand.outro is not None:
                seen_outros.add(cand.outro.id)
            for t in cand.tiles:
                used_tile_ids.add(t.id)
                used_intervals.append((t.start_sec, t.end_sec))

        # Pass 1: Zero shared tiles & zero overlapping source time windows
        for cand in ranked:
            if len(selected) >= target_clips:
                break
            if not _overlaps_used(cand):
                _register(cand)

        # Pass 2: Distinct Hook, Climax, AND Outro (if podcast is short)
        if len(selected) < target_clips:
            for cand in ranked:
                if len(selected) >= target_clips:
                    break
                if cand.id in seen_ids:
                    continue
                outro_ok = (cand.outro is None) or (cand.outro.id not in seen_outros)
                if cand.hook.id not in seen_hooks and cand.payoff.id not in seen_climaxes and outro_ok:
                    _register(cand)

        # Pass 3: Distinct Climax or Hook fallback for ultra-short source clips
        if len(selected) < target_clips:
            for cand in ranked:
                if len(selected) >= target_clips:
                    break
                if cand.id in seen_ids:
                    continue
                if cand.payoff.id not in seen_climaxes or cand.hook.id not in seen_hooks:
                    _register(cand)

        # Pass 4: Fill any remaining slots with highest-scoring unused combinations
        if len(selected) < target_clips:
            for cand in ranked:
                if len(selected) >= target_clips:
                    break
                if cand.id not in seen_ids:
                    _register(cand)

        return selected

    def arbitrate_final_yield(
        self,
        candidates: List[SanjiHypeCutCandidate],
        max_yield: int = 4,
    ) -> SanjiYieldDecision:
        """Arbitrates the final independent portfolio eliminating duplication."""
        if not candidates:
            return SanjiYieldDecision(
                episode_num=0,
                yield_count=0,
                selected_edits=[],
                rejected_reasons=["No candidates satisfied forward-chronological constraints and duration window."],
            )

        selected = self.select_diverse_combinations(candidates, target_clips=max_yield)
        return SanjiYieldDecision(
            episode_num=0,
            yield_count=len(selected),
            selected_edits=selected,
            rejected_reasons=[],
        )

    @staticmethod
    def build_assembled_combination_context(shots: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Builds the assembled-timeline telemetry package for a single Rubik's combination.
        Called AFTER Rubik's solves the cuts and BEFORE Dataset 4 music selection/placement,
        so the AI sees the exact assembled timestamps (0.0s -> total_duration) and vocal dB.
        """
        lines: List[str] = []
        transcript_parts: List[str] = []
        speaker_durations: Dict[str, float] = {}
        climax_window: Optional[Dict[str, Any]] = None
        total_dur = 0.0

        for s in shots:
            asm_st = float(s.get("asm_start", total_dur))
            asm_en = float(s.get("asm_end", asm_st + float(s.get("duration", 0.0))))
            dur = max(0.0, asm_en - asm_st)
            total_dur = max(total_dur, asm_en)

            role = str(s.get("role", "SHOT")).upper()
            spk = str(s.get("speaker", "SPEAKER_00"))
            vdb = float(s.get("vocal_db", -20.0))
            txt = str(s.get("text", "")).strip()
            tag = "PEAK_EMPHASIS" if vdb > -21.0 else ("WHISPER_CALM" if vdb < -26.0 else "TALK")

            speaker_durations[spk] = speaker_durations.get(spk, 0.0) + dur
            lines.append(
                f"[{asm_st:05.2f}s - {asm_en:05.2f}s | {role} | {spk} | vocal={vdb:.1f}dB | {tag}] {txt}"
            )
            if txt:
                transcript_parts.append(txt)

            if role in ("CLIMAX", "PAYOFF"):
                climax_window = {
                    "asm_start": round(asm_st, 2),
                    "asm_end": round(asm_en, 2),
                    "default_impact_sec": round(asm_st + min(dur * 0.8, max(0.5, dur * 0.45)), 2),
                    "text": txt,
                    "vocal_db": vdb,
                }

        return {
            "total_duration_sec": round(total_dur, 2),
            "assembled_transcript_lines": "\n".join(lines),
            "combined_text": " ".join(transcript_parts),
            "speaker_durations": speaker_durations,
            "climax_window": climax_window,
        }

    def generate_remotion_manifest(
        self,
        edit: SanjiHypeCutCandidate,
        music_track: str = "curated_track.mp3",
    ) -> Dict[str, Any]:
        """Translates a winning Rubik's combination into a Remotion/HypeMontage manifest."""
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
                "vocal_db": t.vocal_db,
                "impact_offset": edit.beat_sync_offset_sec if t.role in ("CLIMAX", "PAYOFF") else None,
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
            "curated_music": edit.curated_music,
            "timeline": timeline_shots,
            "subtitles": {
                "keyphrase_gold": edit.gold_subtitle_keyphrase,
                "font": "Trebuchet MS",
                "gold_color": "&H0032B2FA&",
            },
        }
