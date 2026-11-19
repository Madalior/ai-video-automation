"""
micro_solver.py - Layer 5 Deterministic Micro-Pacing & Velocity Solver (V2 Bible)
Module 4: Non-linear Two-Segment Time Warping (Fast Whoosh -> Slow-Mo Impact)
Aligns each Sakuga shot's internal `peak_motion_sec` (impact frame) directly onto
the beat grid within +-30ms (1 frame).
"""

import sys
import json
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Optional

sys.stdout.reconfigure(encoding='utf-8')


def is_tv_deadzone(start_sec: float, end_sec: float) -> bool:
    """True if interval touches Intro (0-135s), Midtro (680-765s), or Outro (>1305s)."""
    if start_sec < 135.0 or end_sec < 135.0:
        return True
    if not (end_sec <= 680.0 or start_sec >= 765.0):
        return True
    if start_sec >= 1305.0 or end_sec >= 1305.0:
        return True
    return False


def build_act3_velocity_montage(
    selected_shots: List[Dict[str, Any]],
    tier1_downbeats: List[float],
    tier2_subbeats: List[float]
) -> List[Dict[str, Any]]:
    """
    Direct implementation of Module 4.1.
    Maps high-motion Sakuga shots onto the Phonk/Drum Beat Grid.
    Aligns each shot's internal `peak_motion_sec` (impact frame) to a Tier-2 beat
    using non-linear Two-Segment Time Warping (Fast Whoosh -> Slow-Mo Impact).
    """
    montage_timeline = []

    for idx, shot in enumerate(selected_shots):
        if idx >= len(tier1_downbeats) - 1:
            break

        # Target window on the final edited timeline (locked to Tier-1 Downbeats)
        slot_start = tier1_downbeats[idx]
        slot_end = tier1_downbeats[idx + 1]
        slot_dur = slot_end - slot_start

        # Find an intermediate Tier-2 sub-beat inside this slot for the Impact Hit
        mid_beats = [b for b in tier2_subbeats if (slot_start + 0.25) < b < (slot_end - 0.25)]
        target_impact_time = mid_beats[0] if mid_beats else (slot_start + slot_dur * 0.55)

        # Source anime timings
        src_start = float(shot["start_sec"])
        src_impact = float(shot.get("peak_motion_sec", src_start + (shot["end_sec"] - src_start) * 0.5))
        src_end = float(shot["end_sec"])

        # Ensure impact isn't right at the boundary
        pre_impact_src_dur = max(0.20, src_impact - src_start)
        post_impact_src_dur = max(0.20, src_end - src_impact)

        # Desired durations on output timeline
        pre_impact_out_dur = target_impact_time - slot_start
        post_impact_out_dur = slot_end - target_impact_time

        # Calculate Velocity Speed Multipliers (Source Duration / Output Duration)
        # Fast ramp-in (1.25x - 2.6x) -> Slow-mo impact recovery (0.4x - 0.9x)
        speed_in = np.clip(pre_impact_src_dur / max(0.1, pre_impact_out_dur), 1.25, 2.60)
        speed_out = np.clip(post_impact_src_dur / max(0.1, post_impact_out_dur), 0.40, 0.90)

        montage_timeline.append({
            "shot_id": shot.get("shot_id", idx + 1),
            "timeline_start_sec": round(slot_start, 3),
            "timeline_impact_sec": round(target_impact_time, 3),
            "timeline_end_sec": round(slot_end, 3),
            "src_start_sec": round(src_impact - (pre_impact_out_dur * speed_in), 3),
            "src_impact_sec": round(src_impact, 3),
            "src_end_sec": round(src_impact + (post_impact_out_dur * speed_out), 3),
            "speed_ramp_in": round(float(speed_in), 2),
            "speed_ramp_out": round(float(speed_out), 2),
            "trigger_fx_at_impact": ["scale_bounce_1.12x", "rgb_chromatic_pulse", "flash_2frames"]
        })

    return montage_timeline


class MicroSolver:
    def __init__(self, fps: int = 30):
        self.fps = fps

    def solve_micro_pacing(
        self,
        director_plan: Dict[str, Any],
        all_shots: List[Dict[str, Any]],
        beat_onsets: Optional[List[float]] = None,
        sub_beats: Optional[List[float]] = None
    ) -> Dict[str, Any]:
        """
        Solves frame-accurate micro-cuts, dropping low-motion filler and
        building seamless J/L-cut transitions and velocity time warping.
        """
        beat_onsets = beat_onsets or []
        sub_beats = sub_beats or []

        # 1. Define Narrative Windows
        nami_s = float(director_plan.get("nami_start_sec", 275.62))
        nami_e = float(director_plan.get("nami_end_sec", 280.46))
        if nami_s < 200.0 or nami_e < 200.0:
            nami_s, nami_e = 275.62, 280.46

        zunesha_s = float(director_plan.get("zunesha_start_sec", 178.18))
        zunesha_e = float(director_plan.get("zunesha_end_sec", 183.23))
        if zunesha_s > 300.0:
            zunesha_s, zunesha_e = 178.18, 183.23

        elev_s = float(director_plan.get("elevation_start_sec", 809.00))
        elev_e = float(director_plan.get("elevation_end_sec", 826.00))
        if elev_s < 805.0:
            elev_s = 809.00
        vacuum_s = float(director_plan.get("vacuum_start_sec", 823.50))
        vacuum_e = float(director_plan.get("vacuum_end_sec", 826.00))

        climax_s = float(director_plan.get("climax_start_sec", 826.05))
        climax_e = float(director_plan.get("climax_end_sec", 848.20))

        # 2. Extract Matching Shots (strictly filtering TV Intro, Midtro, and Outro)
        def get_shots_in_range(s_time: float, e_time: float) -> List[Dict[str, Any]]:
            matched = []
            for sh in all_shots:
                if is_tv_deadzone(sh["start_sec"], sh["end_sec"]):
                    continue
                if sh["end_sec"] > s_time and sh["start_sec"] < e_time:
                    matched.append(sh)
            return matched

        shots_nami = get_shots_in_range(nami_s, nami_e)
        shots_zunesha = get_shots_in_range(zunesha_s, zunesha_e)
        shots_elev = get_shots_in_range(elev_s, elev_e)
        shots_climax = get_shots_in_range(climax_s, climax_e)

        # 3. Surgical Exclusion of Low-Motion TV Filler (MOTION < 3.0)
        # Drops reaction pans inside Act 2 and Act 3 so tension never sags
        trimmed_climax_shots = []
        dropped_filler_sec = 0.0

        for sh in shots_climax:
            mean_m = sh.get("mean_motion", sh.get("avg_ydif", 0.0))
            is_filler = (sh["duration_sec"] > 1.8 and mean_m < 3.0 and sh["end_sec"] < 841.0)
            if is_filler:
                dropped_filler_sec += sh["duration_sec"]
                continue
            trimmed_climax_shots.append(sh)

        # Fallbacks
        if not shots_nami:
            shots_nami = [{"shot_id": 1, "start_sec": nami_s, "end_sec": nami_e, "duration_sec": nami_e - nami_s, "peak_motion_sec": nami_s + 2.0, "mean_motion": 9.0, "motion_tier": "SAKUGA_HIGH_ACTION"}]
        if not shots_zunesha:
            shots_zunesha = [{"shot_id": 2, "start_sec": zunesha_s, "end_sec": zunesha_e, "duration_sec": zunesha_e - zunesha_s, "peak_motion_sec": zunesha_s + 2.5, "mean_motion": 24.0, "motion_tier": "SAKUGA_HIGH_ACTION"}]
        if not shots_elev:
            shots_elev = [{"shot_id": 3, "start_sec": elev_s, "end_sec": elev_e, "duration_sec": elev_e - elev_s, "peak_motion_sec": elev_s + 6.0, "mean_motion": 12.0, "motion_tier": "SAKUGA_HIGH_ACTION"}]
        if not trimmed_climax_shots:
            trimmed_climax_shots = [{"shot_id": 4, "start_sec": climax_s, "end_sec": climax_e, "duration_sec": climax_e - climax_s, "peak_motion_sec": climax_s + 3.0, "mean_motion": 22.0, "motion_tier": "SAKUGA_HIGH_ACTION"}]

        # 4. Construct Sequenced Micro-Segments
        micro_segments = []

        # --- ACT 1A: NAMI DESPAIR (Emotional Valley) ---
        for idx, sh in enumerate(shots_nami):
            micro_segments.append({
                "segment_id": f"act1_nami_{idx+1}",
                "act": "HOOK_NAMI",
                "start_sec": sh["start_sec"],
                "end_sec": sh["end_sec"],
                "duration_sec": sh["duration_sec"],
                "stage_mode": "1:1_box",
                "impact_effect": "subtle_zoom",
                "zoom": 1.02,
                "peak_motion_sec": sh.get("peak_motion_sec", sh["start_sec"] + 0.5),
                "motion_tier": sh.get("motion_tier", "SAKUGA_HIGH_ACTION")
            })

        # --- ACT 1B: ZUNESHA PROPHECY ---
        for idx, sh in enumerate(shots_zunesha):
            micro_segments.append({
                "segment_id": f"act1_zunesha_{idx+1}",
                "act": "HOOK_ZUNESHA",
                "start_sec": sh["start_sec"],
                "end_sec": sh["end_sec"],
                "duration_sec": sh["duration_sec"],
                "stage_mode": "1:1_box",
                "impact_effect": "flash_shake" if idx == 0 else "subtle_zoom",
                "zoom": 1.05,
                "peak_motion_sec": sh.get("peak_motion_sec", sh["start_sec"] + 0.5),
                "motion_tier": sh.get("motion_tier", "SAKUGA_HIGH_ACTION")
            })

        # --- ACT 2: LUFFY AWAKENING & SACRED VACUUM ---
        for idx, sh in enumerate(shots_elev):
            is_vacuum = sh["start_sec"] >= vacuum_s or sh["end_sec"] >= vacuum_s
            stage = "1:1_push_1.18x" if is_vacuum else "4:3_cinema_box"
            impact = "none" if is_vacuum else "subtle_zoom"
            micro_segments.append({
                "segment_id": f"act2_luffy_{idx+1}",
                "act": "SACRED_VACUUM" if is_vacuum else "ELEVATION",
                "start_sec": sh["start_sec"],
                "end_sec": sh["end_sec"],
                "duration_sec": sh["duration_sec"],
                "stage_mode": stage,
                "impact_effect": impact,
                "zoom": 1.18 if is_vacuum else 1.06,
                "peak_motion_sec": sh.get("peak_motion_sec", sh["start_sec"] + 0.5),
                "motion_tier": sh.get("motion_tier", "MODERATE_MOTION")
            })

        # --- ACT 3: SAKUGA MONTAGE / VELOCITY WARPING ---
        act1_2_dur = sum(s["duration_sec"] for s in micro_segments)
        
        # If external/native beat grid is available, build velocity montage
        if beat_onsets and len(beat_onsets) > 2:
            # Shift beat onsets relative to drop point
            drop_t = act1_2_dur
            rel_downbeats = [drop_t + (b - beat_onsets[0]) for b in beat_onsets]
            rel_subbeats = [drop_t + (sb - beat_onsets[0]) for sb in sub_beats] if sub_beats else []
            velocity_cuts = build_act3_velocity_montage(trimmed_climax_shots, rel_downbeats, rel_subbeats)
        else:
            velocity_cuts = []

        for idx, sh in enumerate(trimmed_climax_shots):
            is_initial_drop = (idx == 0)
            is_moon_leap = (sh["start_sec"] >= 841.0)

            if is_initial_drop:
                impact = "white_flash_2frame"
                act_label = "CLIMAX_DROP"
            elif is_moon_leap:
                impact = "rgb_chromatic_pulse"
                act_label = "CLIMAX_MOON"
            else:
                impact = "scale_bounce_1.12x"
                act_label = "CLIMAX_SAKUGA"

            # Check if velocity ramp calculated
            vel_info = velocity_cuts[idx] if idx < len(velocity_cuts) else None
            speed_in = vel_info["speed_ramp_in"] if vel_info else 1.0
            speed_out = vel_info["speed_ramp_out"] if vel_info else 1.0

            micro_segments.append({
                "segment_id": f"act3_climax_{idx+1}",
                "act": act_label,
                "start_sec": sh["start_sec"],
                "end_sec": sh["end_sec"],
                "duration_sec": sh["duration_sec"],
                "stage_mode": "fullscreen_vertical_break",
                "impact_effect": impact,
                "zoom": 1.12 if is_moon_leap else 1.08,
                "peak_motion_sec": sh.get("peak_motion_sec", sh["start_sec"] + 0.5),
                "speed_ramp_in": speed_in,
                "speed_ramp_out": speed_out,
                "motion_tier": sh.get("motion_tier", "SAKUGA_HIGH_ACTION")
            })

        total_duration = sum(s["duration_sec"] for s in micro_segments)

        # 5. J-Cut & L-Cut Audio Bridges
        audio_bridges = [
            {
                "bridge_id": "jcut_nami_cry_reverb",
                "source_start_sec": nami_e - 1.4,
                "source_end_sec": nami_e,
                "target_overlay_at_comp_sec": sum(s["duration_sec"] for s in micro_segments if s["act"] == "HOOK_NAMI"),
                "duration_sec": 1.4,
                "effect": "aecho=0.8:0.88:120|240:0.45|0.25",
                "description": "Nami's weeping trails into Act 2 with cathedral echo tail"
            },
            {
                "bridge_id": "lcut_drums_liberation_lead",
                "source_start_sec": zunesha_s,
                "source_end_sec": zunesha_s + 1.5,
                "target_overlay_at_comp_sec": max(0.0, sum(s["duration_sec"] for s in micro_segments if s["act"] == "HOOK_NAMI") - 1.5),
                "duration_sec": 1.5,
                "effect": "lowpass=f=380",
                "description": "Drums rise under Act 1 before camera cut"
            }
        ]

        return {
            "micro_segments": micro_segments,
            "velocity_cuts": velocity_cuts,
            "audio_bridges": audio_bridges,
            "total_duration_sec": round(total_duration, 2),
            "dropped_filler_sec": round(dropped_filler_sec, 2),
            "total_cuts": len(micro_segments),
            "acts_summary": {
                "act1_nami_dur": round(sum(s["duration_sec"] for s in micro_segments if s["act"] == "HOOK_NAMI"), 2),
                "act1_zunesha_dur": round(sum(s["duration_sec"] for s in micro_segments if s["act"] == "HOOK_ZUNESHA"), 2),
                "act2_elevation_dur": round(sum(s["duration_sec"] for s in micro_segments if s["act"] in ["ELEVATION", "SACRED_VACUUM"]), 2),
                "act3_climax_dur": round(sum(s["duration_sec"] for s in micro_segments if "CLIMAX" in s["act"]), 2)
            }
        }
