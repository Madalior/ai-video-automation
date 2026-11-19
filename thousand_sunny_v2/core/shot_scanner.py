"""
shot_scanner.py - Zero-RAM Visual Shot & Sakuga Motion Scanner (V2 Bible)
Module 1.1: Single pass over video scaled to 320x180 using FFmpeg scdet and signalstats.
Calculates exact camera shot boundaries and the internal impact frame (peak_motion_sec).
Zero GPU/RAM overhead.
"""

import os
import sys
import json
import re
import subprocess
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Optional

sys.stdout.reconfigure(encoding='utf-8')


class ShotScanner:
    def __init__(self, cache_dir: Optional[str] = None):
        self.cache_dir = Path(cache_dir) if cache_dir else Path(__file__).resolve().parent.parent / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def scan_shots(
        self,
        video_path: str,
        start_sec: Optional[float] = None,
        duration_sec: Optional[float] = None,
        min_shot_dur: float = 0.15,
        exclude_tv_deadzones: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Streams 320x180 video through FFmpeg scdet & signalstats in 0-RAM.
        Returns:
          - shots: list of dicts {shot_id, start_sec, end_sec, duration_sec, mean_motion, peak_motion_val, peak_motion_sec, is_sakuga, motion_tier}
        """
        v_stem = Path(video_path).stem
        range_tag = f"_{int(start_sec)}_{int(duration_sec)}" if start_sec is not None else "_full"
        cache_file = self.cache_dir / f"{v_stem}_shots_v2{range_tag}.json"

        if cache_file.exists():
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass

        cmd = ["ffmpeg", "-y"]
        if start_sec is not None:
            cmd.extend(["-ss", f"{start_sec:.3f}"])
        if duration_sec is not None:
            cmd.extend(["-t", f"{duration_sec:.3f}"])

        cmd.extend([
            "-i", str(video_path),
            "-vf", "scale=320:180,signalstats,scdet=threshold=12:sc_pass=1,metadata=mode=print",
            "-an", "-f", "null", "-"
        ])

        process = subprocess.Popen(
            cmd,
            stderr=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="ignore",
            bufsize=1
        )

        frame_times, frame_ydif, scene_cuts = [], [], [0.0]
        curr_pts = 0.0

        pts_re = re.compile(r"pts_time:([0-9.]+)")
        ydif_re = re.compile(r"lavfi\.signalstats\.YDIF=([0-9.]+)")
        scdet_re = re.compile(r"lavfi\.scd\.time=([0-9.]+)")

        for line in process.stderr:
            if "pts_time:" in line:
                m = pts_re.search(line)
                if m:
                    curr_pts = float(m.group(1))
            elif "lavfi.signalstats.YDIF=" in line:
                m = ydif_re.search(line)
                if m:
                    frame_times.append(curr_pts)
                    frame_ydif.append(float(m.group(1)))
            elif "lavfi.scd.time=" in line:
                m = scdet_re.search(line)
                if m:
                    sc_time = float(m.group(1))
                    if sc_time > scene_cuts[-1] + min_shot_dur:
                        scene_cuts.append(sc_time)

        process.wait()

        if frame_times and scene_cuts[-1] < frame_times[-1]:
            scene_cuts.append(frame_times[-1])
        elif duration_sec is not None and (scene_cuts[-1] < duration_sec):
            scene_cuts.append(float(duration_sec))

        base_offset = float(start_sec or 0.0)
        shots = []

        if not frame_times:
            # Fallback if no frames were parsed
            dur = float(duration_sec or 5.0)
            return [{
                "shot_id": 1,
                "start_sec": round(base_offset, 3),
                "end_sec": round(base_offset + dur, 3),
                "duration_sec": round(dur, 3),
                "mean_motion": 5.0,
                "peak_motion_val": 10.0,
                "peak_motion_sec": round(base_offset + dur * 0.5, 3),
                "is_sakuga": False,
                "motion_tier": "MODERATE_MOTION"
            }]

        ft = np.array(frame_times)
        fy = np.array(frame_ydif)

        for i in range(len(scene_cuts) - 1):
            s_start, s_end = scene_cuts[i], scene_cuts[i + 1]
            if s_end - s_start < min_shot_dur:
                continue  # Ignore sub-4-frame flash artifacts

            abs_start = round(base_offset + s_start, 3)
            abs_end = round(base_offset + s_end, 3)

            # Eliminate non-canon TV Intro (0-135s), Midtro Eyecatch (680-765s), and Outro (>1305s)
            if exclude_tv_deadzones:
                if abs_start < 135.0 or abs_end < 135.0:
                    continue
                if not (abs_end <= 680.0 or abs_start >= 765.0):
                    continue
                if abs_start >= 1305.0 or abs_end >= 1305.0:
                    continue

            mask = (ft >= s_start) & (ft < s_end)
            if not np.any(mask):
                continue

            sub_times = ft[mask]
            sub_ydif = fy[mask]
            peak_idx = int(np.argmax(sub_ydif))
            mean_mot = float(np.mean(sub_ydif))
            peak_val = float(sub_ydif[peak_idx])
            peak_sec = float(sub_times[peak_idx])

            is_sakuga = (mean_mot > 9.5 or peak_val > 18.0)

            if is_sakuga or mean_mot >= 7.0 or peak_val >= 25.0:
                tier = "SAKUGA_HIGH_ACTION"
            elif mean_mot >= 2.5:
                tier = "MODERATE_MOTION"
            else:
                tier = "STATIC_REACTION"

            shots.append({
                "shot_id": len(shots) + 1,
                "start_sec": round(base_offset + s_start, 3),
                "end_sec": round(base_offset + s_end, 3),
                "duration_sec": round(s_end - s_start, 3),
                "mean_motion": round(mean_mot, 2),
                "peak_motion_val": round(peak_val, 2),
                "peak_motion_sec": round(base_offset + peak_sec, 3),  # THE IMPACT FRAME!
                "is_sakuga": bool(is_sakuga),
                "motion_tier": tier,
                # Backwards compatibility fields
                "shot_index": len(shots) + 1,
                "avg_ydif": round(mean_mot, 2),
                "max_ydif": round(peak_val, 2)
            })

        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(shots, f, indent=2, ensure_ascii=False)

        return shots


def extract_visual_shots_and_motion(video_path: str, start_sec: Optional[float] = None, duration_sec: Optional[float] = None) -> List[Dict[str, Any]]:
    """Convenience helper directly implementing Module 1.1."""
    scanner = ShotScanner()
    return scanner.scan_shots(video_path, start_sec, duration_sec)
