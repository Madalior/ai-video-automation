"""
hype_orchestrator.py - Autonomous Hype Edit Orchestrator
Executes the Argon / Sonnet / Grok 3-Act Narrative Multi-Scene Video Editing Pipeline:
1. Multimodal indexing (Whisper word timestamps + audio energy curves)
2. 3-Act Story Mining (Hook -> Conflict -> Climax)
3. Piecewise Linear Time-Warping Matrix for drift-free karaoke captions
4. Frame-accurate CFR short-GOP FFmpeg slicing (no green frames)
5. Headless Remotion rendering (HypeMontage composition)
"""

import os
import sys
import json
import math
import subprocess
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
REMOTION_DIR = PROJECT_ROOT / "clipper" / "remotion"
PUBLIC_DIR = REMOTION_DIR / "public"
GENERATED_DIR = PUBLIC_DIR / "generated"
PROPS_DIR = PUBLIC_DIR / "props"
BGM_DIR = PUBLIC_DIR / "bgm"

GENERATED_DIR.mkdir(parents=True, exist_ok=True)
PROPS_DIR.mkdir(parents=True, exist_ok=True)
BGM_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class WordToken:
    word: str
    compStartMs: float
    compEndMs: float
    isKeyword: bool = False


@dataclass
class CropKeyframe:
    clipOffsetMs: float
    centerX: float
    zoom: float = 1.0


@dataclass
class StoryboardScene:
    id: str
    act: str  # "HOOK" | "CONFLICT" | "CLIMAX"
    videoSrc: str
    vocalStemSrc: str
    sourceStartMs: float
    sourceEndMs: float
    startFrame: int
    durationInFrames: int
    playbackRate: float = 1.0
    vocalGainDb: float = 0.0
    impactEffect: str = "none"  # "none" | "subtle_zoom" | "flash_shake" | "inverted_impact"
    cropKeyframes: List[Dict[str, Any]] = None
    words: List[Dict[str, Any]] = None


class HypeOrchestrator:
    def __init__(self, episode_path: str, fps: int = 30, project_id: Optional[str] = None):
        self.episode_path = Path(episode_path)
        self.fps = fps
        self.project_id = project_id or f"hype_{self.episode_path.stem}"

    def extract_audio_track(self, out_wav: Path, audio_stream_idx: int = 1) -> Path:
        """Extracts specified audio stream (default 1 = English Dub) to PCM 16-bit 48kHz WAV."""
        if out_wav.exists() and out_wav.stat().st_size > 1000:
            return out_wav
        print(f"[*] Extracting audio stream {audio_stream_idx} to {out_wav.name}...")
        cmd = [
            "ffmpeg", "-y",
            "-i", str(self.episode_path),
            "-map", f"0:a:{audio_stream_idx}",
            "-c:a", "pcm_s16le",
            "-ar", "48000",
            "-ac", "2",
            str(out_wav)
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return out_wav

    def transcribe_with_cache(self, audio_wav: Path) -> List[Dict[str, Any]]:
        """Transcribes audio using faster-whisper with word-level timestamps."""
        cache_path = PROJECT_ROOT / "cache" / f"{audio_wav.stem}_words.json"
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        
        if cache_path.exists():
            print(f"[CACHE] Loaded cached word timestamps from {cache_path.name}")
            with open(cache_path, "r", encoding="utf-8") as f:
                return json.load(f)

        print("[*] Running faster-whisper word-level transcription...")
        try:
            from faster_whisper import WhisperModel
            model = WhisperModel("base", compute_type="int8")
            segments, _ = model.transcribe(str(audio_wav), word_timestamps=True, vad_filter=True)
            words = []
            for seg in segments:
                if seg.words:
                    for w in seg.words:
                        words.append({
                            "word": w.word.strip(),
                            "start": w.start,
                            "end": w.end
                        })
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(words, f, indent=2)
            return words
        except Exception as e:
            print(f"[!] Whisper transcription failed or not installed: {e}")
            return []

    def slice_cfr_video(self, start_sec: float, end_sec: float, out_filename: str) -> str:
        """Slices video with accurate seek, CFR, short GOP, no B-frames (no green artifacts)."""
        out_path = GENERATED_DIR / out_filename
        if out_path.exists() and out_path.stat().st_size > 1000:
            return f"generated/{out_filename}"

        dur = max(0.5, end_sec - start_sec)
        pre_seek = max(0.0, start_sec - 1.5)
        fine_seek = start_sec - pre_seek

        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{pre_seek:.3f}",
            "-i", str(self.episode_path),
            "-ss", f"{fine_seek:.3f}",
            "-t", f"{dur:.3f}",
            "-vf", f"fps={self.fps},scale=1920:1080:flags=lanczos,setpts=PTS-STARTPTS,format=yuv420p",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "16",
            "-g", "15",
            "-bf", "0",
            "-an",
            str(out_path)
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return f"generated/{out_filename}"

    def slice_audio_stem(
        self,
        audio_wav: Path,
        start_sec: float,
        end_sec: float,
        out_filename: str,
        audio_filter: Optional[str] = None
    ) -> str:
        """Slices audio with raised-cosine J/L micro-fades (eliminates clicks/pops) and psychoacoustic filters."""
        out_path = GENERATED_DIR / out_filename
        if out_path.exists() and out_path.stat().st_size > 1000:
            return f"generated/{out_filename}"

        dur = max(0.5, end_sec - start_sec)
        fade_out_st = max(0.0, dur - 0.06)

        af_chain = f"aresample=async=1,afade=t=in:d=0.06:curve=qsin,afade=t=out:st={fade_out_st:.3f}:d=0.06:curve=qsin"
        if audio_filter:
            af_chain = f"{af_chain},{audio_filter}"

        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{start_sec:.3f}",
            "-i", str(audio_wav),
            "-t", f"{dur:.3f}",
            "-af", af_chain,
            "-c:a", "pcm_s16le",
            "-ar", "48000",
            str(out_path)
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return f"generated/{out_filename}"

    def build_hype_manifest(
        self,
        acts_plan: List[Dict[str, Any]],
        words: List[Dict[str, Any]],
        bgm_filename: str = "phonk_hype.mp3",
        beat_drop_sec: float = 12.0
    ) -> Dict[str, Any]:
        """
        Executes the Piecewise Linear Time-Warping Matrix:
        Projects non-contiguous Whisper words onto continuous Remotion timeline.
        """
        audio_wav = PROJECT_ROOT / "cache" / f"{self.episode_path.stem}_audio.wav"
        self.extract_audio_track(audio_wav)

        scenes_payload = []
        cumulative_comp_ms = 0.0

        for idx, act in enumerate(acts_plan):
            start_sec = act["start"]
            end_sec = act["end"]
            act_type = act.get("act", "CLIMAX")
            impact = act.get("impact", "flash_shake" if "CLIMAX" in str(act_type) else "subtle_zoom")
            zoom = act.get("zoom", 1.08)
            stage_mode = act.get("stage_mode", "1:1_box")
            audio_filter = act.get("audio_filter")

            vid_file = f"{self.project_id}_s{idx:02d}.mp4"
            aud_file = f"{self.project_id}_s{idx:02d}.wav"

            rel_vid = self.slice_cfr_video(start_sec, end_sec, vid_file)
            rel_aud = self.slice_audio_stem(audio_wav, start_sec, end_sec, aud_file, audio_filter=audio_filter)

            dur_sec = end_sec - start_sec
            comp_dur_ms = dur_sec * 1000.0

            start_frame = round((cumulative_comp_ms / 1000.0) * self.fps)
            end_frame = round(((cumulative_comp_ms + comp_dur_ms) / 1000.0) * self.fps)
            dur_frames = max(1, end_frame - start_frame)

            # Piecewise Linear Time-Warping for words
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
                    is_kw = len(w["word"]) > 5 or any(k in w["word"].upper() for k in ["LUFFY", "GEAR", "JOYBOY", "DIE", "BEAT", "FREEDOM"])
                    projected_words.append({
                        "word": w["word"].upper(),
                        "compStartMs": round(comp_s, 1),
                        "compEndMs": round(comp_e, 1),
                        "isKeyword": is_kw
                    })

            crop_kfs = [
                {"clipOffsetMs": 0, "centerX": 960, "zoom": zoom},
                {"clipOffsetMs": round(comp_dur_ms, 1), "centerX": 960, "zoom": zoom + 0.05}
            ]

            scenes_payload.append({
                "id": f"scene_{idx:02d}",
                "act": act_type,
                "videoSrc": rel_vid,
                "vocalStemSrc": rel_aud,
                "sourceStartMs": start_sec * 1000.0,
                "sourceEndMs": end_sec * 1000.0,
                "startFrame": start_frame,
                "durationInFrames": dur_frames,
                "playbackRate": 1.0,
                "vocalGainDb": 2.0,
                "impactEffect": impact,
                "stageMode": stage_mode,
                "cropKeyframes": crop_kfs,
                "words": projected_words
            })

            cumulative_comp_ms += comp_dur_ms

        total_frames = sum(s["durationInFrames"] for s in scenes_payload)
        
        # Calculate procedural beat frames every 18 frames (~133 BPM at 30fps)
        beat_frames = list(range(18, total_frames, 18))

        manifest = {
            "projectId": self.project_id,
            "fps": self.fps,
            "width": 1080,
            "height": 1920,
            "totalDurationInFrames": total_frames,
            "bgmTrack": {
                "src": f"bgm/{bgm_filename}" if (PUBLIC_DIR / "bgm" / bgm_filename).exists() else "",
                "baseVolume": 0.85,
                "duckedVolume": 0.25,
                "beatFrames": beat_frames,
                "beatDropFrame": round(beat_drop_sec * self.fps)
            },
            "scenes": scenes_payload
        }

        manifest_file = PROPS_DIR / f"{self.project_id}_manifest.json"
        with open(manifest_file, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        print(f"[SUCCESS] Storyboard manifest written to {manifest_file}")
        return manifest

    def render_short(self, output_mp4: str = "output/hype_short.mp4") -> str:
        """Invokes Remotion headless CLI to render the HypeMontage."""
        out_path = Path(output_mp4).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_file = PROPS_DIR / f"{self.project_id}_manifest.json"

        npx_cmd = "npx.cmd" if sys.platform == "win32" else "npx"
        cmd = [
            npx_cmd, "remotion", "render",
            "src/index.ts",
            "HypeMontage",
            str(out_path),
            f"--props={str(manifest_file.resolve())}",
            "--codec=h264",
            "--crf=16",
            "--pixel-format=yuv420p",
            "--concurrency=50%"
        ]
        print(f"[*] Launching Remotion Render for {out_path.name}...")
        subprocess.run(cmd, cwd=str(REMOTION_DIR), check=True, shell=(sys.platform == "win32"))
        print(f"[SUCCESS] Render complete: {out_path}")
        return str(out_path)


if __name__ == "__main__":
    ep = "input/onepiece_1071.mkv"
    orchestrator = HypeOrchestrator(ep)
    
    # 3-Act Narrative Plan for Episode 1071 (Luffy Gear 5 Awakening)
    # Act 1 (Hook): Laugh & Cartoon bounce tease (0s - 4s)
    # Act 2 (Setup): Zunesha narration & Drums of Liberation buildup (4s - 16s)
    # Act 3 (Climax): Full Gear 5 Awakening & Lightning Punch (16s - 45s)
    acts = [
        {"act": "HOOK", "start": 845.0, "end": 849.0, "impact": "flash_shake", "zoom": 1.15},
        {"act": "CONFLICT", "start": 760.0, "end": 772.0, "impact": "subtle_zoom", "zoom": 1.05},
        {"act": "CLIMAX", "start": 980.0, "end": 1008.0, "impact": "flash_shake", "zoom": 1.12}
    ]
    
    manifest = orchestrator.build_hype_manifest(acts, [])
    print("Manifest created successfully!")
