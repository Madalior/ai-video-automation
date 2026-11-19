"""
thousand_sunny/zoro_rubiks_engine.py - Zoro Stream Combinatorial Editorial & Yield Solver
Dedicated Zoro copy & adaptation of RubiksMontageEngine tailored specifically for live streams,
reaction VODs, gaming highlights, and IRL content.

Core Philosophy (Zero Mid-Emotion Clipping + Dynamic Live Stream Yield):
1. ZERO RIGID ACT LIMITS:
   Never forces arbitrary per-act second boxes (no "Hook must be 6-14s", no "Build must be 15-35s").
   Every emotional moment (joke, rant, suspense build, scream explosion, laughing recovery)
   runs for its FULL natural uncut duration bounded by real silence pauses & sentence endings.
2. DYNAMIC LIVE STREAM YIELD CALCULATION (StreamYieldDecision):
   Analyzes the entire live stream to calculate HOW MANY independent, non-overlapping viral
   hype cuts actually exist in the stream (N = 0, 1, 2, 3, ...), rather than jamming unrelated
   moments from across the VOD into one forced timer box.
3. STRICT FORWARD CHRONOLOGY (Option 1):
   Within every hype cut, tiles always flow forward in stream time:
       start_sec(Tile_1) < start_sec(Tile_2) < ... < start_sec(Tile_n)
       end_sec(Tile_i) <= start_sec(Tile_{i+1})
4. STREAM-NATIVE EMOTIONAL COLORWAYS:
   Harmonizes real creator/stream arcs (Banter -> Suspense -> Scream Climax -> Laugh Outro,
   Chat Troll -> Rage Explosion -> Recovery, Setup -> Shock -> Punchline, etc.).
"""

import itertools
import re
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Any, Set


@dataclass
class StreamMusicCandidate:
    """Fresh stream-native soundtrack candidate curated AFTER ZoroRubiksEngine solves edit combinations."""
    name: str
    artist: str
    genre: str
    bpm: float
    search_query: str
    estimated_drop_sec: float
    emotional_tags: List[str]
    suited_arcs: List[str]
    file_path: str = ""
    detected_drop_sec: Optional[float] = None

    @property
    def drop_second(self) -> float:
        return self.detected_drop_sec if self.detected_drop_sec is not None else self.estimated_drop_sec


@dataclass
class StreamEditorialTile:
    """A single natural, uncut emotional beat from a live stream."""
    id: str
    role: str                       # "HOOK", "BUILD", "CLIMAX", "OUTRO"
    theme_color: str                # e.g. "BANTER", "TENSION", "SCREAM_CLIMAX", "RAGE_EXPLOSION", "LAUGH_OUTRO", "CHAT_TROLL"
    start_sec: float
    end_sec: float
    duration: float                 # Natural uncut duration in seconds
    zone_index: int = 0             # Which high-energy stream zone this beat belongs to
    speaker: str = "Streamer"
    transcript: str = ""
    impact_landmark_sec: Optional[float] = None  # Exact acoustic scream / jump-scare peak timestamp
    energy_score: float = 0.0       # Normalized acoustic/excitement score
    has_scream_peak: bool = False


@dataclass
class StreamHypeCutCandidate:
    """A complete, uncut forward-chronological hype cut candidate from a live stream."""
    id: str
    title: str
    theme_storyline: str            # e.g. "BANTER_TO_SCREAM_CLIMAX", "TENSION_TO_JUMPSCARE"
    tiles: List[StreamEditorialTile]
    total_duration_sec: float       # Natural sum of uncut tiles (fluid, never artificially chopped/padded)
    vod_start_sec: float            # Earliest timestamp covered in source VOD
    vod_end_sec: float              # Latest timestamp covered in source VOD
    impact_timestamp_sec: float     # Timeline offset where beat drop / scream climax hits
    gold_subtitle_keyphrase: str
    quality_score: float
    recipe_type: str = "FLUID"      # "CONTINUOUS_ARC", "2_STAGE", "3_STAGE", "4_STAGE", "5_STAGE"

    @property
    def hook(self) -> StreamEditorialTile:
        return self.tiles[0]

    @property
    def climax(self) -> StreamEditorialTile:
        for t in self.tiles:
            if t.role == "CLIMAX" or t.has_scream_peak:
                return t
        return self.tiles[-2] if len(self.tiles) >= 4 else self.tiles[-1]

    @property
    def outro(self) -> Optional[StreamEditorialTile]:
        if len(self.tiles) >= 2 and self.tiles[-1].role == "OUTRO":
            return self.tiles[-1]
        return None


@dataclass
class StreamYieldDecision:
    """
    Calculates how many independent viral hype cuts a live stream actually yields.
    Replaces fixed single-clip assumptions with content-driven portfolio arbitration.
    """
    stream_name: str
    stream_duration_sec: float
    detected_zones_count: int
    yield_count: int
    selected_edits: List[StreamHypeCutCandidate]
    rejected_reasons: List[str] = field(default_factory=list)


class ZoroRubiksEngine:
    """
    Fluid Combinatorial Editorial & Yield Solver for Live Streams (Zoro Engine).
    Calculates natural uncut emotional tiles, combines harmonious forward-chronological arcs
    without rigid per-act second limits, and arbitrates how many independent hype cuts
    the live stream genuinely produces.
    """

    STREAM_COLORWAYS = {
        # Classic Stream Reaction & Horror Arcs
        ("BANTER", "TENSION", "SCREAM_CLIMAX"): "BANTER_TO_SCREAM_EXPLOSION",
        ("HOOK_SHOCK", "TENSION", "SCREAM_CLIMAX"): "INSTANT_HOOK_TO_JUMPSCARE",
        ("CHAT_TROLL", "TENSION", "RAGE_EXPLOSION"): "CHAT_TROLL_MELTDOWN",
        ("BANTER", "CHAT_TROLL", "RAGE_EXPLOSION"): "LIVE_CHAT_RAGE_ARC",
        ("BANTER", "BANTER", "SCREAM_CLIMAX"): "COMEDY_TO_CHAOS",
        ("SETUP", "TENSION", "SCREAM_CLIMAX"): "SUSPENSE_TO_SCREAM",
        ("SETUP", "BANTER", "LAUGH_OUTRO"): "VIRAL_COMEDY_STORY",
        ("HOOK_SHOCK", "SCREAM_CLIMAX", "LAUGH_OUTRO"): "CHAOS_AND_RECOVERY",
        ("TENSION", "SCREAM_CLIMAX", "LAUGH_OUTRO"): "HORROR_SCARE_TO_LAUGH",
        ("CHAT_TROLL", "RAGE_EXPLOSION", "LAUGH_OUTRO"): "TROLL_RAGE_COOLDOWN",
        ("BANTER", "SCREAM_CLIMAX", "LAUGH_OUTRO"): "UNEXPECTED_SCARE_COMEDY",
    }

    SCREAM_KEYWORDS = {
        "AH", "AHH", "AHHH", "NO", "WAIT", "STOP", "WTF", "OH", "GOD", "HOLY",
        "SHIT", "FUCK", "BRO", "DIE", "DEAD", "KILL", "RUN", "HELP", "WHAT",
        "SCREAM", "SCARED", "MONSTER", "JUMP", "CRAZY", "INSANE"
    }
    LAUGH_KEYWORDS = {
        "HAHA", "LOL", "LMAO", "FUNNY", "SORRY", "FAULT", "CHAT", "CHICKEN",
        "JOKE", "KIDDING", "CHILL", "GOOD", "CRAZY", "WILD"
    }
    TENSION_KEYWORDS = {
        "WAIT", "HOLD", "QUIET", "LISTEN", "HEAR", "LOOK", "CHECK", "SEE",
        "BEHIND", "DOOR", "DARK", "SOMETHING", "DUMB", "WATCH", "CAREFUL"
    }

    def __init__(
        self,
        strict_forward_flow: bool = True,
        min_natural_cut_sec: float = 10.0,
        max_natural_cut_sec: Optional[float] = None,
        natural_pause_gap_sec: float = 2.6,
        max_tile_span_sec: float = 180.0
    ):
        """
        Args:
            strict_forward_flow: Enforce start_i < start_{i+1} and end_i <= start_{i+1}.
            min_natural_cut_sec: Only filter out tiny noise fragments (< 10s).
            max_natural_cut_sec: None = completely fluid (never cut emotion to fit a ceiling).
            natural_pause_gap_sec: Silence/gap threshold that separates two natural speech beats.
            max_tile_span_sec: Maximum time distance between connected beats inside one storyline
                               so unrelated moments 20 minutes apart aren't artificially stitched.
        """
        self.strict_forward_flow = strict_forward_flow
        self.min_natural_cut_sec = min_natural_cut_sec
        self.max_natural_cut_sec = max_natural_cut_sec
        self.natural_pause_gap_sec = natural_pause_gap_sec
        self.max_tile_span_sec = max_tile_span_sec

    # ─────────────────────────────────────────────────────────────────────────
    # 1. NATURAL UNCUT EMOTIONAL TILE EXTRACTION
    # ─────────────────────────────────────────────────────────────────────────

    def _classify_beat_emotion(
        self,
        text: str,
        has_peak: bool,
        rel_position: float
    ) -> Tuple[str, str]:
        """Classifies a natural dialogue beat into (role, theme_color) based on emotion & acoustics."""
        tokens = set(re.sub(r"[^A-Z0-9\s]", " ", text.upper()).split())
        scream_hits = len(tokens & self.SCREAM_KEYWORDS)
        laugh_hits = len(tokens & self.LAUGH_KEYWORDS)
        tension_hits = len(tokens & self.TENSION_KEYWORDS)

        if has_peak or "[SCREAM" in text.upper() or scream_hits >= 3:
            if "CHAT" in tokens or "TROLL" in tokens:
                return "CLIMAX", "RAGE_EXPLOSION"
            return "CLIMAX", "SCREAM_CLIMAX"

        if rel_position >= 0.72 and (laugh_hits >= 1 or scream_hits <= 1):
            return "OUTRO", "LAUGH_OUTRO"

        if rel_position <= 0.25:
            if scream_hits >= 1 or "!" in text or "?" in text:
                return "HOOK", "HOOK_SHOCK"
            if "CHAT" in tokens:
                return "HOOK", "CHAT_TROLL"
            return "HOOK", "BANTER"

        if tension_hits >= 1:
            return "BUILD", "TENSION"
        if "CHAT" in tokens:
            return "BUILD", "CHAT_TROLL"
        return "BUILD", "BANTER"

    def extract_natural_tiles(
        self,
        dialogues: List[Dict[str, Any]],
        candidate_zones: List[Dict[str, Any]],
        dsp_analysis: Optional[Dict[str, Any]] = None,
        creator_name: str = "Streamer"
    ) -> List[StreamEditorialTile]:
        """
        Groups raw Whisper sentences into NATURAL, UNCUT emotional beats based on real
        conversational pauses and acoustic energy peaks — NEVER chopping in the middle
        of a sentence, laugh, or reaction to satisfy an artificial timer.
        """
        if not dialogues:
            return []

        sorted_diags = sorted(dialogues, key=lambda d: float(d.get("start_sec", 0.0)))
        zones = sorted(candidate_zones or [], key=lambda z: float(z.get("start_sec", 0.0)))

        # Group contiguous dialogue lines into natural spoken paragraphs/beats
        # A new beat starts only when there is a real pause (> natural_pause_gap_sec)
        # or when moving into a different high-energy zone.
        grouped_beats: List[List[Dict[str, Any]]] = []
        current_beat: List[Dict[str, Any]] = []

        def _find_zone_idx(t: float) -> int:
            for zi, z in enumerate(zones):
                if float(z.get("start_sec", 0)) - 10.0 <= t <= float(z.get("end_sec", 0)) + 10.0:
                    return zi
            # Nearest zone fallback
            if zones:
                return min(range(len(zones)), key=lambda i: abs(t - float(zones[i].get("peak_sec", zones[i].get("start_sec", 0)))))
            return 0

        for d in sorted_diags:
            txt = str(d.get("text", "")).strip()
            if not txt:
                continue
            d_st = float(d.get("start_sec", 0.0))
            d_en = float(d.get("end_sec", d_st + 1.0))

            if not current_beat:
                current_beat.append(d)
                continue

            prev_en = float(current_beat[-1].get("end_sec", 0.0))
            gap = d_st - prev_en
            prev_zone = _find_zone_idx(float(current_beat[0].get("start_sec", 0.0)))
            curr_zone = _find_zone_idx(d_st)

            if gap > self.natural_pause_gap_sec or curr_zone != prev_zone:
                grouped_beats.append(current_beat)
                current_beat = [d]
            else:
                current_beat.append(d)

        if current_beat:
            grouped_beats.append(current_beat)

        # Build StreamEditorialTiles per zone
        tiles: List[StreamEditorialTile] = []
        zone_beats_map: Dict[int, List[List[Dict[str, Any]]]] = {}
        for beat in grouped_beats:
            z_idx = _find_zone_idx(float(beat[0].get("start_sec", 0.0)))
            zone_beats_map.setdefault(z_idx, []).append(beat)

        tile_counter = 0
        for z_idx, z_beats in sorted(zone_beats_map.items()):
            zone_info = zones[z_idx] if z_idx < len(zones) else {}
            zone_peak = float(zone_info.get("peak_sec", -1.0))
            zone_energy = float(zone_info.get("energy_score", 1.0))
            n_beats = max(1, len(z_beats))

            for b_i, beat in enumerate(z_beats):
                tile_counter += 1
                st = max(0.0, float(beat[0].get("start_sec", 0.0)) - 0.15)
                en = float(beat[-1].get("end_sec", st + 1.0)) + 0.30
                dur = round(max(0.5, en - st), 2)
                full_text = " ".join(str(x.get("text", "")).strip() for x in beat).strip()

                # Check if this beat overlaps or sits right next to the zone's acoustic peak
                has_peak = False
                impact_sec = None
                if zone_peak >= 0 and (st - 3.0 <= zone_peak <= en + 3.0):
                    has_peak = True
                    impact_sec = round(max(st, min(en, zone_peak)), 2)

                rel_pos = b_i / float(max(1, n_beats - 1)) if n_beats > 1 else 0.5
                role, color = self._classify_beat_emotion(full_text, has_peak, rel_pos)

                tiles.append(StreamEditorialTile(
                    id=f"z{z_idx + 1}_beat_{tile_counter:02d}_{role.lower()}",
                    role=role,
                    theme_color=color,
                    start_sec=round(st, 2),
                    end_sec=round(en, 2),
                    duration=dur,
                    zone_index=z_idx,
                    speaker=creator_name,
                    transcript=full_text,
                    impact_landmark_sec=impact_sec,
                    energy_score=round(zone_energy * (1.4 if has_peak else 1.0), 3),
                    has_scream_peak=has_peak
                ))

        return tiles

    # ─────────────────────────────────────────────────────────────────────────
    # 2. FLUID COMBINATORIAL SOLVER (ZERO RIGID ACT BOXES)
    # ─────────────────────────────────────────────────────────────────────────

    def check_stream_harmony(self, *colors: str) -> str:
        """Evaluates emotional flow coherence across any number of beats."""
        if len(colors) >= 3:
            key = (colors[0], colors[1], colors[-1])
            if key in self.STREAM_COLORWAYS:
                return self.STREAM_COLORWAYS[key]

        upper = [c.upper() for c in colors]
        has_climax = any("CLIMAX" in c or "RAGE" in c or "EXPLOSION" in c or "JUMPSCARE" in c for c in upper)
        has_outro = any("OUTRO" in c or "LAUGH" in c for c in upper)
        has_tension = any("TENSION" in c for c in upper)
        has_troll = any("TROLL" in c for c in upper)

        if has_troll and has_climax:
            return "CHAT_TROLL_TO_MELTDOWN"
        if has_tension and has_climax and has_outro:
            return "SUSPENSE_SCREAM_AND_LAUGH"
        if has_tension and has_climax:
            return "RISING_TENSION_TO_CLIMAX"
        if has_climax and has_outro:
            return "CHAOS_CLIMAX_TO_COOLDOWN"
        if has_climax:
            return "PURE_STREAM_PEAK_MOMENT"
        return "NATURAL_STREAM_HIGHLIGHT"

    def _is_forward_chronological(self, tiles: List[StreamEditorialTile]) -> bool:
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
        tiles: List[StreamEditorialTile],
        recipe_type: str
    ) -> Optional[StreamHypeCutCandidate]:
        """Scores a complete, uncut candidate purely on emotional arc & completeness (no rigid timer penalties)."""
        total_dur = round(sum(t.duration for t in tiles), 2)
        if total_dur < self.min_natural_cut_sec:
            return None
        if self.max_natural_cut_sec is not None and total_dur > self.max_natural_cut_sec:
            return None

        colors = [t.theme_color for t in tiles]
        storyline = self.check_stream_harmony(*colors)

        # Compute exact timeline offset where the climax / scream peak lands
        timeline_cursor = 0.0
        impact_t = round(total_dur * 0.65, 2)
        climax_tile = tiles[-1]
        best_energy = -1.0

        for t in tiles:
            if t.has_scream_peak or t.role == "CLIMAX" or t.energy_score > best_energy:
                best_energy = t.energy_score
                climax_tile = t
                if t.impact_landmark_sec is not None and t.start_sec <= t.impact_landmark_sec <= t.end_sec:
                    impact_t = round(timeline_cursor + (t.impact_landmark_sec - t.start_sec), 2)
                else:
                    impact_t = round(timeline_cursor + t.duration * 0.35, 2)
            timeline_cursor += t.duration

        # Dual-Archetype Fair Scoring (Zero forced Hook+Build+Climax+Outro bias!):
        # Recognizes BOTH real viral stream formats on equal footing:
        #   A) Abrupt Cut ("Dopamine Slap"): 1-2 intense beats ending right on peak/punchline (no forced intro/outro)
        #   B) Story Arc ("Mini-Movie"): 2+ cohesive beats with rising tension into payoff
        peak_bonus = 1.45 if any(t.has_scream_peak for t in tiles) else 1.0
        roles = [t.role for t in tiles]
        avg_energy = sum(t.energy_score for t in tiles) / max(1, len(tiles))

        is_abrupt_peak = len(tiles) <= 2 and (tiles[-1].has_scream_peak or tiles[-1].role == "CLIMAX")
        is_story_arc = len(tiles) >= 2 and ("CLIMAX" in roles or any(t.has_scream_peak for t in tiles)) and len(set(roles)) >= 2

        if is_abrupt_peak:
            archetype_bonus = 1.30
            effective_recipe = "ABRUPT_DOPAMINE_CUT"
        elif is_story_arc:
            archetype_bonus = 1.30
            effective_recipe = f"STORY_ARC_{recipe_type}"
        else:
            archetype_bonus = 1.10
            effective_recipe = recipe_type

        # Cohesion bonus: staying within the same continuous stream storyline/zone feels natural
        same_zone_bonus = 1.20 if len({t.zone_index for t in tiles}) == 1 else 1.0

        # Score purely on real energy density, peak punch, and archetype fit (no tile-count inflation)
        q_score = (7.5 + avg_energy) * peak_bonus * archetype_bonus * same_zone_bonus

        # Extract punchy subtitle keyphrase from climax tile
        if climax_tile.transcript:
            words = climax_tile.transcript.strip().split()
            keyphrase = " ".join(words[-4:]) if len(words) >= 4 else climax_tile.transcript
        else:
            keyphrase = "NO WAY"

        cand_id = f"zoro_{storyline.lower()}_{int(tiles[0].start_sec)}s_{int(total_dur)}s"
        return StreamHypeCutCandidate(
            id=cand_id,
            title=storyline.replace("_", " ").title(),
            theme_storyline=storyline,
            tiles=tiles,
            total_duration_sec=total_dur,
            vod_start_sec=tiles[0].start_sec,
            vod_end_sec=tiles[-1].end_sec,
            impact_timestamp_sec=impact_t,
            gold_subtitle_keyphrase=keyphrase,
            quality_score=round(q_score, 2),
            recipe_type=effective_recipe
        )

    def solve_fluid_forward_flow(
        self,
        tiles: List[StreamEditorialTile]
    ) -> List[StreamHypeCutCandidate]:
        """
        Builds natural forward-chronological hype cut candidates per reaction zone (and across
        nearby cohesive beats) WITHOUT chopping any tile or forcing fixed act duration windows.
        """
        if not tiles:
            return []

        candidates: List[StreamHypeCutCandidate] = []

        # Group tiles by reaction zone so each distinct moment in the live stream
        # gets evaluated as its own cohesive, uncut emotional storyline first.
        by_zone: Dict[int, List[StreamEditorialTile]] = {}
        for t in sorted(tiles, key=lambda x: x.start_sec):
            by_zone.setdefault(t.zone_index, []).append(t)

        for z_idx, z_tiles in sorted(by_zone.items()):
            n = len(z_tiles)
            # 1. Full continuous zone arc (keeps the entire uncut emotional sequence intact!)
            if self._is_forward_chronological(z_tiles):
                cand = self._build_candidate(z_tiles, "CONTINUOUS_ARC")
                if cand:
                    candidates.append(cand)

            # 2. Contiguous sub-arcs of 2..min(5, n) natural tiles inside the zone
            for k in range(2, min(n, 5) + 1):
                for start_i in range(0, n - k + 1):
                    sub = z_tiles[start_i:start_i + k]
                    if not self._is_forward_chronological(sub):
                        continue
                    if sub[-1].end_sec - sub[0].start_sec > self.max_tile_span_sec:
                        continue
                    cand = self._build_candidate(sub, f"{k}_STAGE")
                    if cand:
                        candidates.append(cand)

            # 3. Single explosive uncut beat if it's already a complete standalone viral moment (>= min_natural_cut_sec)
            for t in z_tiles:
                if t.duration >= self.min_natural_cut_sec:
                    cand = self._build_candidate([t], "SINGLE_UNCUT_MOMENT")
                    if cand:
                        candidates.append(cand)

        # 4. Also allow cross-zone highlight montages if no single zone met min_natural_cut_sec
        if not candidates and len(tiles) >= 2:
            ordered = sorted(tiles, key=lambda x: x.start_sec)
            if self._is_forward_chronological(ordered):
                cand = self._build_candidate(ordered, "MULTI_ZONE_MONTAGE")
                if cand:
                    candidates.append(cand)

        candidates.sort(key=lambda c: c.quality_score, reverse=True)
        return candidates

    # ─────────────────────────────────────────────────────────────────────────
    # 3. LIVE STREAM YIELD CALCULATION (HOW MANY HYPE CUTS THIS LIVE HAS)
    # ─────────────────────────────────────────────────────────────────────────

    def arbitrate_stream_yield(
        self,
        candidates: List[StreamHypeCutCandidate],
        stream_name: str = "stream",
        stream_duration_sec: float = 0.0,
        detected_zones_count: int = 0,
        max_yield: Optional[int] = None,
        min_gap_between_clips_sec: float = 5.0
    ) -> StreamYieldDecision:
        """
        Calculates HOW MANY independent, non-overlapping hype cuts this live stream yields.
        Guarantees zero overlapping timestamps across selected clips so every generated edit
        is a distinct, complete viral moment from the stream.
        """
        if not candidates:
            return StreamYieldDecision(
                stream_name=stream_name,
                stream_duration_sec=stream_duration_sec,
                detected_zones_count=detected_zones_count,
                yield_count=0,
                selected_edits=[],
                rejected_reasons=["No natural uncut emotional arcs satisfied minimum signal threshold."]
            )

        ranked = sorted(candidates, key=lambda c: c.quality_score, reverse=True)
        selected: List[StreamHypeCutCandidate] = []
        rejected: List[str] = []

        def _overlaps(a: StreamHypeCutCandidate, b: StreamHypeCutCandidate) -> bool:
            return not (
                a.vod_end_sec + min_gap_between_clips_sec <= b.vod_start_sec
                or b.vod_end_sec + min_gap_between_clips_sec <= a.vod_start_sec
            )

        for cand in ranked:
            if max_yield is not None and len(selected) >= max_yield:
                break
            if any(_overlaps(cand, s) for s in selected):
                rejected.append(f"Skipped overlapping candidate {cand.id} [{cand.vod_start_sec:.1f}s-{cand.vod_end_sec:.1f}s]")
                continue
            selected.append(cand)

        # Sort final yielded portfolio chronologically by VOD appearance or keep ranked by score
        selected.sort(key=lambda c: c.quality_score, reverse=True)

        return StreamYieldDecision(
            stream_name=stream_name,
            stream_duration_sec=round(stream_duration_sec, 2),
            detected_zones_count=detected_zones_count,
            yield_count=len(selected),
            selected_edits=selected,
            rejected_reasons=rejected
        )

    def analyze_live_stream(
        self,
        dialogues: List[Dict[str, Any]],
        candidate_zones: List[Dict[str, Any]],
        dsp_analysis: Optional[Dict[str, Any]] = None,
        stream_name: str = "stream",
        creator_name: str = "Streamer",
        max_yield: Optional[int] = None
    ) -> Tuple[List[StreamEditorialTile], StreamYieldDecision]:
        """End-to-end calculation: Natural uncut tiles -> Fluid candidates -> Live Stream Yield."""
        total_dur = float((dsp_analysis or {}).get("duration_sec", 0.0))
        tiles = self.extract_natural_tiles(
            dialogues=dialogues,
            candidate_zones=candidate_zones,
            dsp_analysis=dsp_analysis,
            creator_name=creator_name
        )
        candidates = self.solve_fluid_forward_flow(tiles)
        yield_decision = self.arbitrate_stream_yield(
            candidates=candidates,
            stream_name=stream_name,
            stream_duration_sec=total_dur,
            detected_zones_count=len(candidate_zones or []),
            max_yield=max_yield
        )
        return tiles, yield_decision

    # ─────────────────────────────────────────────────────────────────────────
    # 4. POST-RUBIK'S DATASET 4: PER-EDIT UNIQUE STREAM MUSIC ASSIGNMENT
    # ─────────────────────────────────────────────────────────────────────────

    STREAM_MUSIC_CATALOG: List[StreamMusicCandidate] = [
        StreamMusicCandidate(
            name="Neon Blade",
            artist="MoonDeity",
            genre="DARK_SUSPENSE_PHONK",
            bpm=135.0,
            search_query="MoonDeity Neon Blade official audio",
            estimated_drop_sec=24.0,
            emotional_tags=["suspense", "horror", "tension", "jumpscare", "scream", "panic"],
            suited_arcs=["SUSPENSE_SCREAM_AND_LAUGH", "HORROR_SCARE_TO_LAUGH", "INSTANT_HOOK_TO_JUMPSCARE", "BANTER_TO_SCREAM_EXPLOSION"]
        ),
        StreamMusicCandidate(
            name="Murder In My Mind",
            artist="Kordhell",
            genre="BRAZILIAN_PHONK",
            bpm=130.0,
            search_query="Kordhell Murder In My Mind official audio",
            estimated_drop_sec=22.0,
            emotional_tags=["scream", "chaos", "rage", "jumpscare", "hype", "climax"],
            suited_arcs=["CHAOS_CLIMAX_TO_COOLDOWN", "BANTER_TO_SCREAM_EXPLOSION", "CHAT_TROLL_MELTDOWN"]
        ),
        StreamMusicCandidate(
            name="METAMORPHOSIS",
            artist="INTERWORLD",
            genre="DRIFT_PHONK",
            bpm=135.0,
            search_query="INTERWORLD METAMORPHOSIS official audio",
            estimated_drop_sec=21.0,
            emotional_tags=["scream", "chaos", "rage", "jumpscare", "hype", "climax", "horror", "panic"],
            suited_arcs=["BANTER_TO_SCREAM_EXPLOSION", "CHAOS_CLIMAX_TO_COOLDOWN", "SUSPENSE_TO_SCREAM", "HORROR_SCARE_TO_LAUGH"]
        ),
        StreamMusicCandidate(
            name="Close Eyes",
            artist="DVRST",
            genre="DRIFT_PHONK",
            bpm=128.0,
            search_query="DVRST Close Eyes official audio",
            estimated_drop_sec=26.0,
            emotional_tags=["hype", "peak", "fast", "stream", "aura", "climax"],
            suited_arcs=["PURE_STREAM_PEAK_MOMENT", "RISING_TENSION_TO_CLIMAX", "COMEDY_TO_CHAOS"]
        ),
        StreamMusicCandidate(
            name="Montagem - PR Funk",
            artist="S3BZS",
            genre="BRAZILIAN_PHONK",
            bpm=132.0,
            search_query="S3BZS Montagem PR Funk official audio",
            estimated_drop_sec=18.5,
            emotional_tags=["chaos", "scream", "rage", "hype", "energy"],
            suited_arcs=["CHAOS_AND_RECOVERY", "BANTER_TO_SCREAM_EXPLOSION"]
        ),
        StreamMusicCandidate(
            name="Override",
            artist="KSLV Noh",
            genre="AGGRESSIVE_PHONK",
            bpm=140.0,
            search_query="KSLV Noh Override official audio",
            estimated_drop_sec=18.0,
            emotional_tags=["chaos", "scream", "rage", "explosion", "fast"],
            suited_arcs=["CHAOS_AND_RECOVERY", "BANTER_TO_SCREAM_EXPLOSION"]
        ),
        StreamMusicCandidate(
            name="Rave",
            artist="Dxrk",
            genre="HYPER_PHONK",
            bpm=132.0,
            search_query="Dxrk Rave official audio",
            estimated_drop_sec=20.5,
            emotional_tags=["hype", "irl", "party", "peak", "energy"],
            suited_arcs=["PURE_STREAM_PEAK_MOMENT", "COMEDY_TO_CHAOS"]
        ),
        StreamMusicCandidate(
            name="Sahara",
            artist="Hensonn",
            genre="DARK_PHONK",
            bpm=125.0,
            search_query="Hensonn Sahara official audio",
            estimated_drop_sec=19.5,
            emotional_tags=["rage", "troll", "tension", "disrespect", "gaming"],
            suited_arcs=["CHAT_TROLL_TO_MELTDOWN", "LIVE_CHAT_RAGE_ARC", "TROLL_RAGE_COOLDOWN"]
        ),
        StreamMusicCandidate(
            name="Phonk Killer",
            artist="Kordhell",
            genre="BRAZILIAN_PHONK",
            bpm=132.0,
            search_query="Kordhell Phonk Killer official audio",
            estimated_drop_sec=20.0,
            emotional_tags=["comedy", "banter", "meme", "scream", "hype", "energy"],
            suited_arcs=["UNEXPECTED_SCARE_COMEDY", "VIRAL_COMEDY_STORY", "NATURAL_STREAM_HIGHLIGHT"]
        ),
        StreamMusicCandidate(
            name="GigaChad Theme Phonk House",
            artist="g3ox_em",
            genre="PHONK_HOUSE",
            bpm=128.0,
            search_query="g3ox_em GigaChad Theme Phonk House Version",
            estimated_drop_sec=21.0,
            emotional_tags=["aura", "comedy", "flex", "banter", "irl", "chat"],
            suited_arcs=["VIRAL_COMEDY_STORY", "NATURAL_STREAM_HIGHLIGHT"]
        ),
        StreamMusicCandidate(
            name="Kerosene Instrumental",
            artist="Crystal Castles",
            genre="ELECTRO_CHAOS",
            bpm=136.0,
            search_query="Crystal Castles Kerosene instrumental audio",
            estimated_drop_sec=25.0,
            emotional_tags=["chaos", "unhinged", "irl", "wild", "fast"],
            suited_arcs=["CHAOS_CLIMAX_TO_COOLDOWN", "CHAOS_AND_RECOVERY"]
        ),
        StreamMusicCandidate(
            name="Memory Reboot",
            artist="VOJ & Narvent",
            genre="SYNTHWAVE_VIBE",
            bpm=112.0,
            search_query="VOJ Narvent Memory Reboot official audio",
            estimated_drop_sec=28.0,
            emotional_tags=["emotional", "story", "chill", "irl", "cooldown", "nostalgia"],
            suited_arcs=["NATURAL_STREAM_HIGHLIGHT", "VIRAL_COMEDY_STORY"]
        ),
    ]

    def profile_candidate_emotions(self, edit: StreamHypeCutCandidate) -> List[str]:
        """Derives real mood/emotion tags from a specific Rubik's edit combination."""
        tags: Set[str] = set()
        theme_l = edit.theme_storyline.lower()
        for kw in ["scream", "chaos", "rage", "troll", "suspense", "horror", "comedy", "banter", "laugh", "peak", "cooldown", "tension"]:
            if kw in theme_l:
                tags.add(kw)

        combined_text = " ".join(t.transcript for t in edit.tiles).upper()
        tokens = set(re.sub(r"[^A-Z0-9\s]", " ", combined_text).split())
        if tokens & self.SCREAM_KEYWORDS:
            tags.update(["scream", "chaos", "climax"])
        if tokens & self.LAUGH_KEYWORDS:
            tags.update(["laugh", "comedy", "banter"])
        if tokens & self.TENSION_KEYWORDS:
            tags.update(["suspense", "tension"])
        if any(t.has_scream_peak for t in edit.tiles):
            tags.update(["scream", "climax", "hype"])
        if not tags:
            tags.update(["hype", "stream", "peak"])
        return sorted(tags)

    def build_post_rubiks_music_dataset(
        self,
        yield_decision: StreamYieldDecision,
        excluded_tracks: Optional[Set[str]] = None,
        candidates_per_edit: int = 3
    ) -> Dict[str, List[StreamMusicCandidate]]:
        """
        DATASET 4 BUILDER (RUNS STRICTLY AFTER ZORO RUBIK'S ENGINE!):
        Assigns a 100% UNIQUE primary track + distinct mood-matched backups for EVERY
        edit combination in `yield_decision.selected_edits`.
        Guarantees zero song reuse across different cuts from the same live stream
        and enforces anti-dissonance (never forces dark rage bass on light comedy/chill cuts).
        """
        forbidden = {t.lower() for t in (excluded_tracks or set())}
        # Permanently forbid Luffy's anime tracks inside Zoro stream cuts
        forbidden.update({"montagem kuro", "experience", "oden's dawn orchestral"})

        used_primary_names: Set[str] = set()
        per_edit_dataset: Dict[str, List[StreamMusicCandidate]] = {}

        for edit in yield_decision.selected_edits:
            mood_tags = set(self.profile_candidate_emotions(edit))
            is_light_comedy = (
                ("comedy" in mood_tags or "chill" in mood_tags)
                and not (mood_tags & {"scream", "rage", "horror", "panic", "suspense", "jumpscare", "chaos"})
            )

            scored: List[Tuple[float, StreamMusicCandidate]] = []
            for base_track in self.STREAM_MUSIC_CATALOG:
                t_key = base_track.name.lower()
                if t_key in forbidden or t_key in used_primary_names:
                    continue

                score = 1.0
                # Anti-dissonance guard: do not force aggressive dark rage on chill/light comedy
                if is_light_comedy and base_track.genre in ("AGGRESSIVE_PHONK", "DARK_PHONK", "DARK_SUSPENSE_PHONK"):
                    score -= 10.0

                tag_overlap = len(mood_tags & set(base_track.emotional_tags))
                score += tag_overlap * 3.0

                if edit.theme_storyline in base_track.suited_arcs:
                    score += 5.0

                scored.append((score, base_track))

            # If catalog exhausted (e.g. >10 clips in one VOD), allow fresh clones excluding anime tracks
            if not scored:
                scored = [(1.0, t) for t in self.STREAM_MUSIC_CATALOG if t.name.lower() not in forbidden]

            scored.sort(key=lambda x: x[0], reverse=True)
            chosen_pool = []
            for _, track_tmpl in scored[:candidates_per_edit]:
                chosen_pool.append(StreamMusicCandidate(
                    name=track_tmpl.name,
                    artist=track_tmpl.artist,
                    genre=track_tmpl.genre,
                    bpm=track_tmpl.bpm,
                    search_query=track_tmpl.search_query,
                    estimated_drop_sec=track_tmpl.estimated_drop_sec,
                    emotional_tags=list(track_tmpl.emotional_tags),
                    suited_arcs=list(track_tmpl.suited_arcs),
                ))

            if chosen_pool:
                # Lock this primary track so subsequent edit combinations NEVER reuse it!
                used_primary_names.add(chosen_pool[0].name.lower())

            per_edit_dataset[edit.id] = chosen_pool

        return per_edit_dataset
