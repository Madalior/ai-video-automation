"""
shot_ledger_builder.py - Layer 3 Shot-Indexed Multimodal Ledger Builder (V2 Bible)
Module 2: Fuses Whisper words, Dual-Band Acoustic DSP, and Zero-RAM Visual Shots into a Shot-Indexed Ledger.
Strictly eliminates TV Intro (Opening theme / title), Midtro (commercial break / eyecatch),
and Outro (ending song / preview) so the AI director and pipeline only ever see pure canon story content.
"""

import sys
import json
import re
from pathlib import Path
from typing import List, Dict, Any, Optional

sys.stdout.reconfigure(encoding='utf-8')


def format_t(sec: float) -> str:
    m = int(sec // 60)
    s = sec % 60
    return f"{m:02d}:{s:05.2f}"


def is_tv_deadzone(start_sec: float, end_sec: float, total_dur: float = 1430.0) -> bool:
    """
    Returns True if the interval falls into:
    1. TV Intro / OP / Recap / Title (0:00 - 2:15 / 0s - 135s)
    2. TV Midtro / Commercial Break / Eyecatch (11:20 - 12:45 / 680s - 765s)
    3. TV Outro / Ending Song / Next Episode Preview (> 21:45 / > 1305s)
    """
    # Overlaps Intro (0s - 135s)
    if start_sec < 135.0 or end_sec < 135.0:
        return True
    # Overlaps Midtro Eyecatch (680s - 765s)
    if not (end_sec <= 680.0 or start_sec >= 765.0):
        return True
    # Overlaps Outro (> 1305s)
    if start_sec >= 1305.0 or end_sec >= 1305.0:
        return True
    return False


class ShotLedgerBuilder:
    def __init__(self, filter_tv_deadzones: bool = True):
        self.filter_tv_deadzones = filter_tv_deadzones

    def build_shot_indexed_ledger(
        self,
        words_or_srt: List[Dict[str, Any]],
        dsp_analysis: Dict[str, Any],
        shots: List[Dict[str, Any]]
    ) -> str:
        """
        Fuses dialogue, audio acoustics, and camera shots into a Shot-Indexed Ledger.
        Completely eliminates non-canon TV intro, midtro, and outro zones.
        """
        dur = dsp_analysis.get("duration_sec", 1430.0)
        frames = dsp_analysis.get("frames", [])
        raw_vacuums = dsp_analysis.get("silence_vacuums", [])

        # Filter silence vacuums to eliminate intro/midtro commercial breath false-positives
        if self.filter_tv_deadzones:
            vacuums = [v for v in raw_vacuums if not is_tv_deadzone(v["start_sec"], v["end_sec"], dur)]
        else:
            vacuums = raw_vacuums

        # 1. Clean and normalize dialogue words (filtering intro/midtro/outro)
        words_clean = []
        for d in words_or_srt:
            w = d.get("text", d.get("word", "")).strip()
            w = re.sub(r'\{\\an\d\}', '', w)
            w = re.sub(r'<[^>]+>', '', w).replace('\n', ' ').strip()
            if not w:
                continue
            s = float(d.get("start", 0.0))
            e = float(d.get("end", s + 0.3))

            if self.filter_tv_deadzones and is_tv_deadzone(s, e, dur):
                continue

            words_clean.append({"word": w, "start": s, "end": e})

        # 2. Filter camera shots to strictly canon story shots
        if self.filter_tv_deadzones:
            canon_shots = [sh for sh in shots if not is_tv_deadzone(sh["start_sec"], sh["end_sec"], dur)]
        else:
            canon_shots = shots

        ledger_lines = [
            "# THOUSAND SUNNY V2 - SHOT-INDEXED MULTIMODAL LEDGER (PURE CANON STORY)",
            f"# Episode Duration: {dur:.2f}s ({format_t(dur)}) | Canon Story Shots: {len(canon_shots)}",
            "# Filter: TV Intro (0-135s), Midtro Eyecatch (680-765s), & Outro (>1305s) are 100% ELIMINATED.",
            "# Rules: Exclude STATIC_FILLER (MOTION < 3.0) in Acts 2 & 3. Lock impact frames on beat downbeats.",
            "================================================================================"
        ]

        # 3. Iterate through canon camera shots only
        for idx, sh in enumerate(canon_shots, 1):
            s_sec = sh["start_sec"]
            e_sec = sh["end_sec"]
            sh_dur = sh["duration_sec"]

            mean_mot = sh.get("mean_motion", sh.get("avg_ydif", 0.0))
            peak_mot = sh.get("peak_motion_val", sh.get("max_ydif", 0.0))
            impact_sec = sh.get("peak_motion_sec", round(s_sec + sh_dur * 0.5, 3))
            is_sakuga = sh.get("is_sakuga", mean_mot > 9.5 or peak_mot > 18.0)

            motion_tag = "SAKUGA_EXPLOSIVE" if is_sakuga else ("MODERATE_MOTION" if mean_mot >= 3.0 else "STATIC_FILLER")

            # Check dialogue during this shot
            shot_words = [w["word"] for w in words_clean if w["start"] < e_sec and w["end"] > s_sec]
            diag_str = f' "{ " ".join(shot_words) }"' if shot_words else ""

            # Check audio dB during this shot
            sh_frames = [f for f in frames if s_sec <= f["time_sec"] <= e_sec]
            if sh_frames:
                avg_bass = sum(f["bass_db"] for f in sh_frames) / len(sh_frames)
                avg_vocal = sum(f["vocal_db"] for f in sh_frames) / len(sh_frames)
                db_str = f"BASS:{avg_bass:4.1f}dB VOCAL:{avg_vocal:4.1f}dB"
            else:
                db_str = "BASS:-28.0dB VOCAL:-26.0dB"

            # Check if this shot overlaps a silence vacuum
            vacuum_note = ""
            for v in vacuums:
                if max(s_sec, v["start_sec"]) < min(e_sec, v["end_sec"]):
                    vacuum_note = f" [PRE-DROP SACRED VACUUM: {v['duration_sec']}s silence]"
                    break

            shot_line = (
                f"SHOT #{idx:03d} [{format_t(s_sec)} -> {format_t(e_sec)} | {sh_dur:4.2f}s] "
                f"[{motion_tag} MOTION:{mean_mot:4.1f} PEAK:{peak_mot:4.1f} @ {format_t(impact_sec)}] "
                f"[{db_str}]{vacuum_note}{diag_str}"
            )
            ledger_lines.append(shot_line)

        return "\n".join(ledger_lines)
