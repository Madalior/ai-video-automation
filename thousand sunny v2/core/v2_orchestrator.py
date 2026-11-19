"""
v2_orchestrator.py - Thousand Sunny V2 Master Hype & AMV Orchestrator
Module 5 & End-to-End Pipeline Glue:
1. Slices CFR keyframe-accurate video segments into thousand_sunny_v2/remotion/public/generated/
2. Two-Mode Audio Engine (Native OST vs External Phonk)
3. 5-Part Psychoacoustic Mastering (cathedral reverb, underwater muffler, sub-bass punch, sidechain ducking)
4. Remotion Dynamic Stage Rendering (EmotionalStageWrapper, 1:1 -> 3:4 aspect ratio shatter, beat-synced bounce)
"""

import os
import sys
import json
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional

from thousand_sunny_v2.core.audio_engine import AudioEngine
from thousand_sunny_v2.core.psychoacoustic_masterer import PsychoacousticMasterer

sys.stdout.reconfigure(encoding='utf-8')

SUNNY_V2_DIR = Path(__file__).resolve().parent.parent
REMOTION_DIR = SUNNY_V2_DIR / "remotion"
PUBLIC_DIR = REMOTION_DIR / "public"
GENERATED_DIR = PUBLIC_DIR / "generated"
PROPS_DIR = PUBLIC_DIR / "props"
BGM_DIR = PUBLIC_DIR / "bgm"

GENERATED_DIR.mkdir(parents=True, exist_ok=True)
PROPS_DIR.mkdir(parents=True, exist_ok=True)
BGM_DIR.mkdir(parents=True, exist_ok=True)


class V2HypeOrchestrator:
    def __init__(self, video_path: str, fps: int = 30, project_id: Optional[str] = None):
        self.video_path = Path(video_path)
        self.fps = fps
        self.project_id = project_id or f"sunny_v2_{self.video_path.stem}"
        self.audio_engine = AudioEngine()
        self.masterer = PsychoacousticMasterer()

    def slice_cfr_video(
        self,
        start_sec: float,
        end_sec: float,
        out_filename: str,
        speed_rate: float = 1.0
    ) -> str:
        """
        Slices video with Constant Frame Rate (CFR) and keyframe accuracy.
        Applies optional velocity speed ramp via setpts.
        """
        out_path = GENERATED_DIR / out_filename
        if out_path.exists() and out_path.stat().st_size > 5000:
            return f"generated/{out_filename}"

        dur = max(0.2, end_sec - start_sec)
        vf_filter = "fps=30"
        if abs(speed_rate - 1.0) > 0.05:
            # Velocity time warp: setpts=(1/speed)*PTS
            inv_speed = 1.0 / max(0.2, speed_rate)
            vf_filter = f"setpts={inv_speed:.3f}*PTS,fps=30"

        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{start_sec:.3f}",
            "-i", str(self.video_path),
            "-t", f"{dur:.3f}",
            "-vf", vf_filter,
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "18",
            "-g", "15",
            "-an",
            str(out_path)
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
        return f"generated/{out_filename}"

    def slice_audio_stem(
        self,
        audio_src: str,
        start_sec: float,
        end_sec: float,
        out_filename: str,
        audio_filter: Optional[str] = None
    ) -> str:
        """Slices audio with raised-cosine anti-click micro-fades."""
        out_path = GENERATED_DIR / out_filename
        if out_path.exists() and out_path.stat().st_size > 1000:
            return f"generated/{out_filename}"

        dur = max(0.2, end_sec - start_sec)
        fade_out_st = max(0.0, dur - 0.04)
        af_chain = f"aresample=async=1,afade=t=in:d=0.04:curve=qsin,afade=t=out:st={fade_out_st:.3f}:d=0.04:curve=qsin"
        if audio_filter:
            af_chain = f"{af_chain},{audio_filter}"

        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{start_sec:.3f}",
            "-i", str(audio_src),
            "-t", f"{dur:.3f}",
            "-af", af_chain,
            "-c:a", "pcm_s16le",
            "-ar", "48000",
            str(out_path)
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
        return f"generated/{out_filename}"

    def build_v2_manifest(
        self,
        micro_segments: List[Dict[str, Any]],
        words: List[Dict[str, Any]],
        audio_wav: str,
        vacuum_start_sec: float = 18.0,
        drop_sec: float = 24.0,
        phonk_path: Optional[str] = None,
        beat_frames: Optional[List[int]] = None
    ) -> Dict[str, Any]:
        """
        Builds the complete V2 Storyboard manifest with dynamic stage props,
        reverse-anchor audio alignment, and vocal stem separation.
        """
        scenes_payload = []
        cumulative_comp_ms = 0.0

        for idx, seg in enumerate(micro_segments):
            start_sec = seg["start_sec"]
            end_sec = seg["end_sec"]
            act_label = seg.get("act", "CLIMAX")
            impact = seg.get("impact_effect", "subtle_zoom")
            zoom = seg.get("zoom", 1.05)
            stage_mode = seg.get("stage_mode", "1:1_box")
            speed_in = seg.get("speed_ramp_in", 1.0)

            vid_file = f"{self.project_id}_s{idx:02d}.mp4"
            aud_file = f"{self.project_id}_s{idx:02d}.wav"

            rel_vid = self.slice_cfr_video(start_sec, end_sec, vid_file, speed_rate=speed_in)
            rel_aud = self.slice_audio_stem(audio_wav, start_sec, end_sec, aud_file)

            dur_sec = end_sec - start_sec
            comp_dur_ms = dur_sec * 1000.0

            start_frame = round((cumulative_comp_ms / 1000.0) * self.fps)
            end_frame = round(((cumulative_comp_ms + comp_dur_ms) / 1000.0) * self.fps)
            dur_frames = max(1, end_frame - start_frame)

            # Map words in this window
            projected_words = []
            for w in words:
                w_start_ms = w["start"] * 1000.0
                w_end_ms = w["end"] * 1000.0
                s_ms = start_sec * 1000.0
                e_ms = end_sec * 1000.0

                if w_end_ms > s_ms and w_start_ms < e_ms:
                    clamped_s = max(w_start_ms, s_ms)
                    clamped_e = min(w_end_ms, e_ms)
                    comp_s = cumulative_comp_ms + (clamped_s - s_ms)
                    comp_e = cumulative_comp_ms + (clamped_e - s_ms)
                    is_kw = len(w["word"]) > 5 or any(k in w["word"].upper() for k in ["LUFFY", "GEAR", "JOYBOY", "DIE", "BEAT", "FREEDOM", "PEAK"])
                    projected_words.append({
                        "word": w["word"].upper(),
                        "compStartMs": round(comp_s, 1),
                        "compEndMs": round(comp_e, 1),
                        "isKeyword": is_kw
                    })

            scenes_payload.append({
                "id": f"scene_{idx:02d}",
                "act": act_label,
                "videoSrc": rel_vid,
                "vocalStemSrc": rel_aud,
                "sourceStartMs": start_sec * 1000.0,
                "sourceEndMs": end_sec * 1000.0,
                "startFrame": start_frame,
                "durationInFrames": dur_frames,
                "playbackRate": 1.0,
                "vocalGainDb": 2.5,
                "impactEffect": impact,
                "stageMode": stage_mode,
                "cropKeyframes": [
                    {"clipOffsetMs": 0, "centerX": 960, "zoom": zoom},
                    {"clipOffsetMs": round(comp_dur_ms, 1), "centerX": 960, "zoom": zoom + 0.04}
                ],
                "words": projected_words
            })

            cumulative_comp_ms += comp_dur_ms

        total_frames = sum(s["durationInFrames"] for s in scenes_payload)
        drop_frame = round(drop_sec * self.fps)

        if not beat_frames:
            # Procedural Tier-2 beats every 16 frames (~112 BPM at 30fps) post-drop
            beat_frames = [f for f in range(drop_frame, total_frames, 16)]

        bgm_rel = ""
        if phonk_path and Path(phonk_path).exists():
            dest_bgm = BGM_DIR / Path(phonk_path).name
            if not dest_bgm.exists():
                subprocess.run(["ffmpeg", "-y", "-i", str(phonk_path), "-c:a", "libmp3lame", "-b:a", "320k", str(dest_bgm)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            bgm_rel = f"bgm/{dest_bgm.name}"

        manifest = {
            "projectId": self.project_id,
            "fps": self.fps,
            "width": 1080,
            "height": 1920,
            "totalDurationInFrames": total_frames,
            "vacuumStartSec": round(vacuum_start_sec, 2),
            "dropSec": round(drop_sec, 2),
            "bgmTrack": {
                "src": bgm_rel,
                "baseVolume": 0.88,
                "duckedVolume": 0.22,
                "beatFrames": beat_frames,
                "beatDropFrame": drop_frame
            },
            "scenes": scenes_payload
        }

        manifest_file = PROPS_DIR / f"{self.project_id}_manifest.json"
        with open(manifest_file, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

        print(f"[+] V2 Storyboard manifest written to: {manifest_file.name}")
        return manifest

    def render_short(self, output_mp4: str) -> str:
        """Invokes Remotion headless CLI to render the HypeMontage."""
        out_path = Path(output_mp4).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_file = PROPS_DIR / f"{self.project_id}_manifest.json"

        npx_cmd = "npx.cmd" if sys.platform == "win32" else "npx"
        rel_props = f"public/props/{self.project_id}_manifest.json"
        cmd = [
            npx_cmd, "remotion", "render",
            "src/index.ts",
            "HypeMontage",
            str(out_path),
            f"--props={rel_props}",
            "--codec=h264",
            "--crf=16",
            "--pixel-format=yuv420p",
            "--concurrency=50%"
        ]
        print(f"[*] Launching Remotion Render for {out_path.name}...")
        subprocess.run(cmd, cwd=str(REMOTION_DIR), check=True, shell=(sys.platform == "win32"))
        print(f"[+] Render complete: {out_path}")
        return str(out_path)
