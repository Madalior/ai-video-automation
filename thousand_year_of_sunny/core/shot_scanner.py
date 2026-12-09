"""
shot_scanner.py - Zero-RAM Visual Shot & Sakuga Motion Engine
Runs lightweight FFmpeg pass on 320x180 resolution:
1. scdet=threshold=12: Detects exact camera shot boundaries.
2. signalstats YDIF: Measures inter-frame pixel differences (Sakuga action vs static filler).
Zero GPU tensors, runs on CPU at 30-50x realtime.
"""

import os
import sys
import json
import re
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


class ShotScanner:
    def __init__(self, cache_dir: Optional[str] = None):
        self.cache_dir = Path(cache_dir) if cache_dir else Path(__file__).resolve().parent.parent / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def scan_shots(
        self,
        video_path: str,
        start_sec: Optional[float] = None,
        duration_sec: Optional[float] = None,
        min_shot_dur: float = 0.32
    ) -> List[Dict[str, Any]]:
        """
        Scans video for exact camera cuts and motion dynamics (YDIF).
        Caches scan results to disk for instant subsequent retrieval.
        """
        v_stem = Path(video_path).stem
        range_tag = f"_{int(start_sec)}_{int(duration_sec)}" if start_sec is not None else "_full"
        cache_file = self.cache_dir / f"{v_stem}_shots{range_tag}.json"

        if cache_file.exists():
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass

        tmp_meta = self.cache_dir / f"meta_scan_{os.getpid()}_{int(start_sec or 0)}.txt"
        meta_file_str = str(tmp_meta.resolve()).replace("\\", "/").replace(":", "\\\\:")
        
        cmd = ["ffmpeg", "-y"]
        if start_sec is not None:
            cmd.extend(["-ss", f"{start_sec:.3f}"])
        if duration_sec is not None:
            cmd.extend(["-t", f"{duration_sec:.3f}"])
        
        cmd.extend([
            "-i", str(video_path),
            "-an",
            "-vf", f"scale=320:180,scdet=threshold=12,signalstats,metadata=print:key=lavfi.signalstats.YDIF:file={meta_file_str}",
            "-f", "null", "-"
        ])

        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
        _, stderr_text = proc.communicate()

        # Parse camera cuts from scdet output
        base_offset = float(start_sec or 0.0)
        cuts = [0.0]
        for line in stderr_text.splitlines():
            m = re.search(r"lavfi\.scd\.time:\s*([\d\.]+)", line)
            if m:
                t_rel = float(m.group(1))
                if t_rel > cuts[-1] + min_shot_dur:
                    cuts.append(t_rel)

        max_dur = float(duration_sec) if duration_sec is not None else (cuts[-1] + 1.0)
        if max_dur > cuts[-1]:
            cuts.append(max_dur)

        # Parse frame-level YDIF motion values
        frame_ydif = []
        if tmp_meta.exists():
            content = tmp_meta.read_text(encoding="utf-8", errors="ignore")
            for block in content.split("frame:"):
                if not block.strip():
                    continue
                m_t = re.search(r"pts_time:([\d\.]+)", block)
                m_y = re.search(r"lavfi\.signalstats\.YDIF=([\d\.]+)", block)
                if m_t and m_y:
                    frame_ydif.append((float(m_t.group(1)), float(m_y.group(1))))
            tmp_meta.unlink(missing_ok=True)

        shots = []
        for i in range(len(cuts) - 1):
            s_rel = cuts[i]
            e_rel = cuts[i + 1]
            if e_rel - s_rel < 0.15:
                continue

            sub_frames = [(t, y) for (t, y) in frame_ydif if s_rel <= t < e_rel]
            if sub_frames:
                ydifs = [y for (t, y) in sub_frames]
                avg_y = sum(ydifs) / len(ydifs)
                max_y = max(ydifs)
                peak_time = next(t for (t, y) in sub_frames if y == max_y)
            else:
                avg_y = 0.0
                max_y = 0.0
                peak_time = s_rel + (e_rel - s_rel) * 0.5

            if avg_y >= 7.0 or max_y >= 20.0:
                tier = "SAKUGA_HIGH_ACTION"
            elif avg_y >= 1.8:
                tier = "MODERATE_MOTION"
            else:
                tier = "STATIC_REACTION"

            shots.append({
                "shot_index": len(shots) + 1,
                "shot_id": len(shots) + 1,
                "start_sec": round(base_offset + s_rel, 3),
                "end_sec": round(base_offset + e_rel, 3),
                "duration_sec": round(e_rel - s_rel, 3),
                "avg_ydif": round(avg_y, 2),
                "mean_motion": round(avg_y, 2),
                "max_ydif": round(max_y, 2),
                "peak_motion_val": round(max_y, 2),
                "peak_motion_sec": round(base_offset + peak_time, 3),
                "is_sakuga": (avg_y >= 7.0 or max_y >= 18.0),
                "motion_tier": tier
            })

        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(shots, f, indent=2, ensure_ascii=False)

        return shots
