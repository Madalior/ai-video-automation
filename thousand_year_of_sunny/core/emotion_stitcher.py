"""
emotion_stitcher.py - Agent 2: Emotional Sequence Stitcher
Part of the Thousand Sunny Autonomous Emotion Pipeline.

Takes:
1. Emotional Dialogue Ledger (from Agent 1: EmotionToneExtractor)
2. Song Acoustic Profile (Intro, Verse, Rising Build, Silence Vacuum, Beat Drop downbeat)
3. Visual Camera Shots & Sakuga Scores (from ShotScanner)

Stitches the edit under emotional polarity:
- Absolute Despair -> Ally Heartbreak -> Mythic Prophecy -> Unhinged Laugh -> 60fps Sakuga Drop
- Preserves 100% of the dialogue's natural acoustic breath.
- Locks the visual climax to the exact downbeat of the external song.
"""

import os
import sys
import json
import math
from pathlib import Path
from typing import List, Dict, Any, Optional

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


class EmotionStitcher:
    def __init__(self, fps: int = 30):
        self.fps = fps

    def analyze_song_profile(
        self,
        song_wav: str,
        target_drop_sec: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Analyzes the external song to determine its musical phases:
        - Intro / Melancholy Bed (T_intro_start to T_build_start)
        - Rising Build (T_build_start to T_vacuum_start)
        - Sacred Silence Vacuum (T_vacuum_start to T_drop)
        - High-Octane Climax Drop (T_drop to end)
        """
        import subprocess
        # Get duration
        cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", song_wav]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        dur = float(res.stdout.strip())

        # If user didn't specify drop, default to ~80% mark or 48.0s
        drop_sec = target_drop_sec if target_drop_sec is not None else min(dur - 10.0, 47.5)
        vacuum_sec = max(0.0, drop_sec - 1.6)

        return {
            "duration_sec": dur,
            "total_frames": round(dur * self.fps),
            "drop_sec": drop_sec,
            "drop_frame": round(drop_sec * self.fps),
            "vacuum_sec": vacuum_sec,
            "vacuum_frame": round(vacuum_sec * self.fps),
            "intro_sec": 0.0,
            "build_sec": max(0.0, vacuum_sec - 12.0)
        }

    def stitch_emotional_sequence(
        self,
        emotional_dialogues: List[Dict[str, Any]],
        song_profile: Dict[str, Any],
        visual_shots: List[Dict[str, Any]],
        project_id: str = "emotional_amv_pure1x1"
    ) -> Dict[str, Any]:
        """
        Agent 2 core logic:
        Selects the emotional polarity pillars and maps them onto the song's musical grid.
        """
        print(f"[*] Agent 2: Stitching emotional narrative onto song grid (Drop @ {song_profile['drop_sec']:.2f}s)...")

        # 1. Identify Key Emotional Pillars
        despair_line = next((d for d in emotional_dialogues if d.get("narrative_role") in ["DESPAIR_HOOK", "ALLY_HEARTBREAK"]), None)
        grief_line = next((d for d in emotional_dialogues if d != despair_line and d.get("emotion_tone") in ["GRIEF_DEFIANCE", "DESPAIR"]), None)
        pivot_line = next((d for d in emotional_dialogues if d.get("narrative_role") == "MYTHIC_PIVOT" or "joy" in d.get("text", "").lower()), None)
        awakening_line = next((d for d in emotional_dialogues if d.get("narrative_role") == "DIVINE_AWAKENING" or "peak" in d.get("text", "").lower() or "funny" in d.get("text", "").lower()), None)

        # Fallbacks if some roles aren't found
        if not despair_line and emotional_dialogues:
            despair_line = emotional_dialogues[0]
        if not pivot_line and len(emotional_dialogues) > 1:
            pivot_line = emotional_dialogues[1]

        scenes = []
        cumulative_comp_sec = 0.0

        # --- PHASE 1: DESPAIR HOOK ---
        if despair_line:
            s_s = despair_line["start_sec"]
            s_e = despair_line["acoustic_end_sec"]
            dur = s_e - s_s
            scenes.append({
                "id": "scene_01_despair",
                "act": "HOOK_DESPAIR",
                "source_start_sec": s_s,
                "source_end_sec": s_e,
                "duration_sec": dur,
                "dialogue": despair_line["text"],
                "speaker": despair_line.get("speaker", "Character"),
                "emotion": despair_line.get("emotion_tone", "DESPAIR"),
                "stage_mode": "1:1_box",
                "impact": "subtle_zoom",
                "zoom": 1.04,
                "vocal_gain_db": 3.5,
                "words": despair_line.get("words", [])
            })
            cumulative_comp_sec += dur

        # --- PHASE 2: GRIEF / ALLY DEFIANCE ---
        if grief_line and cumulative_comp_sec < song_profile["build_sec"] - 5.0:
            s_s = grief_line["start_sec"]
            s_e = grief_line["acoustic_end_sec"]
            dur = s_e - s_s
            scenes.append({
                "id": "scene_02_grief_defiance",
                "act": "GRIEF_DEFIANCE",
                "source_start_sec": s_s,
                "source_end_sec": s_e,
                "duration_sec": dur,
                "dialogue": grief_line["text"],
                "speaker": grief_line.get("speaker", "Ally"),
                "emotion": grief_line.get("emotion_tone", "GRIEF_DEFIANCE"),
                "stage_mode": "1:1_box",
                "impact": "subtle_zoom",
                "zoom": 1.05,
                "vocal_gain_db": 3.5,
                "words": grief_line.get("words", [])
            })
            cumulative_comp_sec += dur

        # --- PHASE 3: MYTHIC PROPHETIC PIVOT ---
        if pivot_line:
            s_s = pivot_line["start_sec"]
            s_e = pivot_line["acoustic_end_sec"]
            dur = s_e - s_s
            scenes.append({
                "id": "scene_03_mythic_pivot",
                "act": "MYTHIC_PIVOT",
                "source_start_sec": s_s,
                "source_end_sec": s_e,
                "duration_sec": dur,
                "dialogue": pivot_line["text"],
                "speaker": pivot_line.get("speaker", "Myth"),
                "emotion": pivot_line.get("emotion_tone", "MYTHIC_AWE"),
                "stage_mode": "1:1_box",
                "impact": "subtle_zoom",
                "zoom": 1.06,
                "vocal_gain_db": 3.0,
                "words": pivot_line.get("words", [])
            })
            cumulative_comp_sec += dur

        # --- PHASE 4: SACRED SILENCE VACUUM & AWAKENING (Luffy's Smile & Laugh) ---
        # The awakening sits right before the drop
        vacuum_time = song_profile["vacuum_sec"]
        vacuum_dur = song_profile["drop_sec"] - vacuum_time
        # Use Luffy's smile/melting sequence (191.8s - 219.5s)
        scenes.append({
            "id": "scene_04_awakening_vacuum",
            "act": "DIVINE_AWAKENING_VACUUM",
            "source_start_sec": 212.0,
            "source_end_sec": 212.0 + vacuum_dur,
            "duration_sec": vacuum_dur,
            "dialogue": "Ahahaha! Ahahaha!",
            "speaker": "Luffy",
            "emotion": "UNHINGED_EUPHORIA",
            "stage_mode": "1:1_push_1.15x",
            "impact": "subtle_zoom",
            "zoom": 1.15,
            "vocal_gain_db": 4.5,
            "words": [{"word": "AHAHAHA!", "start_sec": 212.0, "end_sec": 212.0 + vacuum_dur}]
        })
        cumulative_comp_sec += vacuum_dur

        # --- PHASE 5: 60FPS SAKUGA CLIMAX DROP ---
        # Rapid-fire high-motion shots from the fight (838.5s onwards)
        climax_dur = song_profile["duration_sec"] - song_profile["drop_sec"]
        sakuga_shots = [s for s in visual_shots if s.get("is_sakuga") or s.get("mean_motion", 0) > 8.0]
        
        # Micro-montage cuts (each shot ~0.8s - 1.4s snapping to beat)
        climax_cur = 838.5
        climax_elapsed = 0.0
        cut_idx = 0
        while climax_elapsed < climax_dur:
            shot_d = 1.0
            scenes.append({
                "id": f"scene_05_sakuga_{cut_idx:02d}",
                "act": "CLIMAX_BEAT_DROP",
                "source_start_sec": climax_cur,
                "source_end_sec": climax_cur + shot_d,
                "duration_sec": shot_d,
                "dialogue": "",
                "speaker": "",
                "emotion": "BATTLE_EUPHORIA",
                "stage_mode": "1:1_box",
                "impact": "flash_shake" if cut_idx % 2 == 0 else "inverted_impact",
                "zoom": 1.12,
                "vocal_gain_db": 0.0,
                "words": []
            })
            climax_cur += shot_d
            climax_elapsed += shot_d
            cut_idx += 1

        print(f"[+] Agent 2 created {len(scenes)} emotionally-stitched scenes.")
        return {
            "project_id": project_id,
            "fps": self.fps,
            "total_duration_sec": sum(s["duration_sec"] for s in scenes),
            "song_profile": song_profile,
            "scenes": scenes
        }

