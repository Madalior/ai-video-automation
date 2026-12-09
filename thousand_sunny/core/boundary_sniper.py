"""
boundary_sniper.py - Thousand Sunny V2 Boundary & Dialogue Sniping Engine
Eliminates artificial cuts and clipped syllables using word-level Whisper tokens
and FFmpeg visual scene change detection (scdet / select='gt(scene, threshold)').

Key Responsibilities:
1. Sentence & Word Boundary Snapping:
   Ensures cuts never amputate word endings (e.g. "faces", "pirates") by checking
   Whisper per-word start and end timestamps and applying natural acoustic breathing room.
2. Visual Scene Change Snapping:
   Snaps cut points to the nearest camera transition frame within a +/- 0.5s window,
   guaranteeing cuts look visually seamless rather than mid-shot stutters.
"""

import os
import sys
import json
import subprocess
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Any

class BoundarySniper:
    """
    Precision cutter that aligns editorial cuts to natural dialogue pauses
    and visual camera transitions.
    """

    def __init__(self, scene_threshold: float = 0.25):
        self.scene_threshold = scene_threshold

    def detect_scene_boundaries(
        self,
        video_path: str,
        start_sec: float,
        duration_sec: float,
        threshold: Optional[float] = None
    ) -> List[float]:
        """
        Uses FFmpeg's scene change detection filter to catalog camera cuts.
        """
        th = threshold if threshold is not None else self.scene_threshold
        cache_log = Path("thousand_sunny/cache/temp_scenes.txt")
        cache_log.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{start_sec:.3f}",
            "-t", f"{duration_sec:.3f}",
            "-i", str(video_path),
            "-filter_complex", f"scale=320:-1,select='gt(scene,{th})',metadata=print:file='{cache_log.as_posix()}'",
            "-f", "null", "-"
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        cuts = []
        if cache_log.exists():
            with open(cache_log, "r", encoding="utf-8") as f:
                for line in f:
                    if "pts_time:" in line:
                        try:
                            t = float(line.split("pts_time:")[1].strip())
                            cuts.append(round(start_sec + t, 3))
                        except Exception:
                            continue
            try:
                cache_log.unlink()
            except Exception:
                pass

        return cuts

    def snap_to_scene_cut(
        self,
        video_path: str,
        target_sec: float,
        search_window_sec: float = 0.60
    ) -> float:
        """
        Snaps target timestamp to the closest visual camera cut within search window.
        """
        start = max(0.0, target_sec - search_window_sec)
        dur = search_window_sec * 2.0
        cuts = self.detect_scene_boundaries(video_path, start, dur)
        if not cuts:
            return target_sec

        # Find closest cut to target_sec
        closest = min(cuts, key=lambda c: abs(c - target_sec))
        return closest

    def align_dialogue_window(
        self,
        words: List[Dict[str, Any]],
        start_sec: float,
        end_sec: float,
        pre_pad_sec: float = 0.15,
        post_pad_sec: float = 0.40
    ) -> Tuple[float, float, str]:
        """
        Universal Anti-Chopping Guard:
        Aligns a requested cut window with Whisper word tokens to prevent clipped syllables.
        Guarantees that complete spoken clauses are preserved and the last spoken word
        (e.g. '800 years', 'King of the Pirates') is never amputated mid-clause.
        Returns: (aligned_start, aligned_end, extracted_transcript)
        """
        if not words:
            return (start_sec, end_sec, "")

        # Find words genuinely belonging to this cut window (avoid pulling in next speaker after tail padding)
        matching_words: List[Dict[str, Any]] = []
        for i, w in enumerate(words):
            w_st = float(w.get("start_sec", w.get("start", 0)))
            w_en = float(w.get("end_sec", w.get("end", w_st)))
            if (start_sec - 0.08 <= w_st < end_sec) or (w_st < start_sec and w_en > start_sec + 0.05):
                matching_words.append(w)
                # Look-ahead: If the next word continues an unfinished clause (pause < 0.5s)
                # and end_sec cut just before it, pull it in so sentences like "800 years" are complete!
                curr_idx = i
                while curr_idx + 1 < len(words):
                    next_w = words[curr_idx + 1]
                    next_st = float(next_w.get("start_sec", next_w.get("start", 0)))
                    prev_en = float(words[curr_idx].get("end_sec", words[curr_idx].get("end", 0)))
                    prev_txt = str(words[curr_idx].get("word") or words[curr_idx].get("text") or "").strip()
                    # If pause is small (< 0.5s) and previous word didn't end with sentence terminator (. ! ?)
                    # and next_w is close to end_sec (within 1.2s), pull it in to complete the clause!
                    if (next_st - prev_en) < 0.5 and not prev_txt.endswith((".", "!", "?")) and next_st <= end_sec + 1.2:
                        matching_words.append(next_w)
                        curr_idx += 1
                    else:
                        break

        if not matching_words:
            return (start_sec, end_sec, "")

        # Deduplicate matching_words while preserving order
        seen_starts = set()
        unique_words = []
        for w in matching_words:
            k = (round(float(w.get("start_sec", w.get("start", 0))), 2), str(w.get("word") or ""))
            if k not in seen_starts:
                seen_starts.add(k)
                unique_words.append(w)

        first_w = unique_words[0]
        last_w = unique_words[-1]

        w_start = float(first_w.get("start_sec", first_w.get("start", start_sec)))
        w_end = float(last_w.get("end_sec", last_w.get("end", end_sec)))

        aligned_start = max(0.0, w_start - pre_pad_sec)
        aligned_end = max(end_sec, w_end + post_pad_sec)
        transcript = " ".join([str(w.get("word") or w.get("text") or "") for w in unique_words])

        return (round(aligned_start, 2), round(aligned_end, 2), transcript.strip())

    def snap_start(self, words: List[Dict[str, Any]], target_sec: float, padding: float = 0.15) -> float:
        """Snaps cut start to the nearest word start with safety padding."""
        if not words:
            return target_sec
        closest = min(words, key=lambda w: abs(float(w.get("start", w.get("start_sec", target_sec))) - target_sec))
        w_st = float(closest.get("start", closest.get("start_sec", target_sec)))
        return max(0.0, round(w_st - padding, 2))

    def snap_end(self, words: List[Dict[str, Any]], target_sec: float, padding: float = 0.25) -> float:
        """Snaps cut end to the nearest word end with natural decay padding."""
        if not words:
            return target_sec
        closest = min(words, key=lambda w: abs(float(w.get("end", w.get("end_sec", target_sec))) - target_sec))
        w_en = float(closest.get("end", closest.get("end_sec", target_sec)))
        return round(w_en + padding, 2)

