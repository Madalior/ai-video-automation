"""
thousand_sunny/sanji.py - Podcast & Whop Content Engine (Thousand Sunny Architecture).
The single-file orchestrator for long-form podcasts, interviews, Whop educational lessons,
and dashboard/gaming reaction videos.

Straw Hat Pirate Architecture:
- Luffy (thousand_sunny/luffy.py) -> Type 1: Episodic Anime Hype & Forward Chronological Climax
- Zoro  (thousand_sunny/zoro.py)  -> Type 2: Streamer/Influencer High-Energy Kinetic Slicing
- Sanji (thousand_sunny/sanji.py) -> Type 3: Podcast / Whop Local Directing, Hybrid 1:1 & Split-Screen

The 6-Stage Sanji Pipeline:
1. Local Telemetry Extraction (AcousticDSP RMS/Decibel Curves + Whisper ASR + PyAnnote Diarization + YOLOv8 FaceTracker)
2. Local-Only AI Directing & Boundary Sniping (No HivemindScout web lookup; transcript + vocal decibels + BoundarySniper)
3. Hybrid Framing Router (1:1 speaker jump-cut tracking OR 4-corner static webcam split screen)
4. Dual-Mode Audio Sculpting (MusicMixer sidechain speech-ducked BGM vs pause-anchored AudioDirector drop alignment)
5. Kaggle/Remotion Animated Captions (CaptionBurner + CaptionKeywordDetector with layout-aware Y coordinate)
6. FFmpeg Multiplexing & Quality Verification (-map 0:v:0 -map 1:a:0, 48 kHz AAC 320 kbps, resolution & volumedetect)
"""

import os
import sys
import json
import re
import time
import shutil
import argparse
import subprocess
from bisect import bisect_left, bisect_right
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union
import numpy as np

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from thousand_sunny.core.acoustic_dsp import AcousticDSP
from thousand_sunny.core.speech_engine import SpeechEngine
from thousand_sunny.core.speaker_detector import SpeakerDetector
from thousand_sunny.core.boundary_sniper import BoundarySniper
from thousand_sunny.core.audio_director import (
    AudioDirector,
    AudioCandidateTrack,
    DropPlacementPlan,
    compute_vocal_makeup_gain,
    compute_bgm_gains,
)
from thousand_sunny.core.music_mixer import MusicMixer
from thousand_sunny.core.face_tracker import FaceTracker
from thousand_sunny.core.split_screen import (
    PodcastFramingRenderer,
    WebcamSplitRenderer,
    detect_webcam_corner,
)
from thousand_sunny.core.caption_burner import CaptionBurner
from thousand_sunny.core.keyword_caption_detector import CaptionKeywordDetector
from thousand_sunny.core.sanji_rubiks_engine import (
    SanjiRubiksMontageEngine,
    EditorialTile,
    HypeCutCandidate,
)
from thousand_sunny.utils.downloader import Downloader
from thousand_sunny.zoro_sfx_director import ZoroSFXDirector, SFXCue
from thousand_sunny.sanji_suki_captions import SanjiSukiCaptionEngine
from thousand_sunny.sanji_agent_director import (
    SanjiPodcastVisualAnalyzer,
    SanjiPodcastTranscriptCompressor,
    SanjiMultimodalCritiqueDirector,
)


class SanjiPodcastEngine:
    """
    Single-command orchestrator for Podcasts, Interviews, Whop Modules, and Reactions.
    Mirrors luffy.py's end-to-end architecture without external online lore scraping.
    """

    def __init__(
        self,
        video_path: str = "input/podcast_ep.mp4",
        output_dir: str = "output/sanji",
        clips: Optional[int] = None,
        num_clips: int = 3,
        aspect_ratio: str = "1:1",
        bgm_path: Optional[str] = None,
        auto_song: bool = True,
        song_query: Optional[str] = None,
        split_screen: str = "auto",        # "auto" | "force" | "off"
        split_layout: str = "9:16",        # "9:16" (vertical stack) | "1:1" (side-by-side)
        style: Optional[str] = None,
        caption_style: str = "gum_gum",    # "gum_gum" | "delhi" | "editor_masala"
        caption_engine: str = "remotion",  # "remotion" | "playwright" | "ass"
        use_cache: bool = True,
        keep_intermediates: bool = False,
        model_name: Optional[str] = None,
        llm_model: Optional[str] = None,
        work_dir: Optional[str] = None,
        edit_mode: str = "rubiks",         # "rubiks" (Hype Cut multi-shot montage) | "continuous" (single slice)
        campaign: Optional[Union[str, Path, dict]] = None,
        overlay: Optional[str] = None,
        whop: bool = False,
        sfx_mode: bool = False,
        max_iterations: int = 2,
        min_score: float = 8.5,
        self_review: bool = True,
        post_assembly_asr: bool = True,
        render_limit: int = 0,
        min_duration: float = 50.0,
        max_duration: float = 90.0,
        queued_clips_override: Optional[List[Dict[str, Any]]] = None,
    ):
        raw_video_str = str(video_path or "").strip()
        self._source_url: Optional[str] = raw_video_str if raw_video_str.startswith(("http://", "https://")) else None
        self.video_path = Path(raw_video_str)
        self.output_dir = Path(output_dir)
        raw_clips = clips if clips is not None else num_clips
        self.auto_yield_clips = (raw_clips == 0)
        self.num_clips = 0 if raw_clips == 0 else max(1, int(raw_clips))
        self.clips = self.num_clips
        self.aspect_ratio = aspect_ratio if aspect_ratio in ("1:1", "9:16") else "1:1"
        self.bgm_path = Path(bgm_path) if bgm_path else None
        self.auto_song = auto_song
        self.song_query = song_query
        self.split_screen = split_screen if split_screen in ("auto", "force", "off") else "auto"
        self.split_layout = split_layout if split_layout in ("9:16", "1:1") else "9:16"
        raw_style = (style or caption_style or "gum_gum").strip()
        self.style = "suki" if raw_style.lower() == "suki" else raw_style
        self.caption_style = self.style
        self.caption_engine = caption_engine if caption_engine in ("auto", "remotion", "playwright", "ass") else "remotion"
        self.use_cache = use_cache
        self.keep_intermediates = keep_intermediates
        self.model_name = model_name or llm_model
        self.llm_model = self.model_name
        self.edit_mode = "rubiks" if edit_mode in ("rubiks", "hype_cut") else edit_mode
        self.max_iterations = max(1, int(max_iterations))
        self.min_score = float(min_score)
        self.self_review = bool(self_review)
        self.post_assembly_asr = bool(post_assembly_asr)
        self.render_limit = max(0, int(render_limit))
        self.min_duration = max(5.0, float(min_duration))
        self.max_duration = max(self.min_duration + 5.0, float(max_duration))
        self.queued_clips_override = queued_clips_override

        # Whop / Dynamic Campaign Ingestion & Audio Enforcement
        self.campaign_adapter = None
        self.campaign_prompt = None
        self.overlay_badge = overlay
        self.whop_mode = whop or bool(campaign)
        if self.whop_mode:
            try:
                from clipper.core.campaign_adapter import CampaignAdapter
                brief_src = campaign if campaign else "active_campaign_brief"
                self.campaign_adapter = CampaignAdapter(brief_src)
                if not self.overlay_badge:
                    self.overlay_badge = self.campaign_adapter.get_overlay_badge()
                self.campaign_prompt = self.campaign_adapter.get_prompt_injection()
                print(f"\n[CAMPAIGN] 🏆 Loaded Campaign Adapter: '{self.campaign_adapter.campaign_name}'")
                if self.overlay_badge:
                    print(f"  🏷️ Visual Promo Badge: '{self.overlay_badge}'")

                # Strict Audio Policy Compliance for Creator Rewards
                audio_policy = self.campaign_adapter.get_audio_policy()
                print(f"  🎵 Audio Policy: {audio_policy.get('reason')}")
                if audio_policy.get("required_track"):
                    self.auto_song = True
                    self.song_query = audio_policy["required_track"]
                elif not audio_policy.get("allowed"):
                    self.auto_song = False
                    self.bgm_path = None
                    print("  🔇 Background Music: Disabled (Original dialogue protected for Whop payout compliance)")
            except Exception as e:
                print(f"  [CAMPAIGN WARN] Failed to load CampaignAdapter: {e}")

        if work_dir:
            self.work_dir = Path(work_dir)
        else:
            if self._source_url:
                m_vid = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{6,})", self._source_url)
                stem = m_vid.group(1) if m_vid else (Path(self._source_url).stem or "podcast")
            else:
                stem = self.video_path.stem or "podcast"
            self.work_dir = Path("thousand_sunny/cache/sanji_podcast_engine") / stem
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Core Engines
        self.dsp = AcousticDSP()
        self.speech_engine = SpeechEngine()
        self.speaker_detector = SpeakerDetector()
        self.boundary_sniper = BoundarySniper(scene_threshold=0.25)
        self.audio_director = AudioDirector()
        self.music_mixer = MusicMixer(video_vol=1.0, music_vol=0.28)
        self.montage_engine = SanjiRubiksMontageEngine(
            target_duration_range=(self.min_duration, self.max_duration),
            strict_forward_flow=True,
            max_arc_span_sec=max(80.0, self.max_duration + 30.0),
        )
        self.podcast_renderer = PodcastFramingRenderer(speaker_debounce=1.2)
        self.webcam_split_renderer = WebcamSplitRenderer()
        self.caption_burner = CaptionBurner()
        self.suki_caption_engine = SanjiSukiCaptionEngine()
        self.keyword_detector = CaptionKeywordDetector()
        self.downloader = Downloader(cache_dir=str(self.work_dir / "downloads"))
        self.visual_analyzer = SanjiPodcastVisualAnalyzer(cache_dir=self.work_dir)
        self.multimodal_director = SanjiMultimodalCritiqueDirector(model_name=self.model_name or "gemini-3-flash-preview")
        self._last_visual_cuts: List[float] = []
        self.active_track: Optional[AudioCandidateTrack] = None
        self._clip_tracks: Dict[int, AudioCandidateTrack] = {}
        self._preferred_gemini_model: Optional[str] = None
        self._failed_gemini_models: set = set()

        # Precision YOLOv8 Facecam Split-Screen & SFX Director (from Zoro)
        self.sfx_mode: bool = sfx_mode
        self.sfx_director = ZoroSFXDirector()
        self.facecam_crop_box: Optional[Tuple[int, int, int, int]] = None
        self.game_crop_box: Optional[Tuple[int, int, int, int]] = None
        self.webcam_corner: Optional[str] = None

        if self.video_path.exists() and self.split_screen != "off":
            self._detect_facecam_geometry()
            if self.facecam_crop_box is not None and self.split_screen in ("auto", "force"):
                self.aspect_ratio = "9:16"
                self.split_layout = "9:16"

        self._face_tracker: Optional[FaceTracker] = None

    def _detect_facecam_geometry(self) -> None:
        """
        Real YOLOv8 Facecam Overlay & Border Detector (using thousand_sunny/yolov8n-face.pt).
        Samples 5 frames across the stream to locate the EXACT pixel bounding box of the
        streamer's facecam — detects physical rectangular overlay boundaries via Canny edge
        projection so ZERO gameplay/wall ever bleeds into the facecam panel!
        Works whether the webcam is top-left, middle-left, bottom-left, top-right, or bottom-right!
        If no static overlay facecam exists (true IRL vlog / podcast), leaves facecam_crop_box = None.
        """
        if not self.video_path.exists():
            return
        try:
            probe = subprocess.run(
                [
                    "ffprobe", "-v", "error", "-select_streams", "v:0",
                    "-show_entries", "stream=width,height",
                    "-show_entries", "format=duration",
                    "-of", "json", str(self.video_path)
                ],
                capture_output=True, text=True, timeout=15
            )
            meta = json.loads(probe.stdout)
            st0 = (meta.get("streams") or [{}])[0]
            vw = int(st0.get("width") or 1280)
            vh = int(st0.get("height") or 720)
            dur = float((meta.get("format") or {}).get("duration") or 60.0)

            from thousand_sunny.utils.runtime_compat import get_cached_yolo_model
            model_path = PROJECT_ROOT / "thousand_sunny" / "yolov8n-face.pt"
            if not model_path.exists():
                return
            model = get_cached_yolo_model(model_path)

            sample_dir = self.work_dir / "_cam_probe"
            sample_dir.mkdir(parents=True, exist_ok=True)

            detections: List[Tuple[float, float, float, float]] = []
            saved_frames: List[Path] = []
            for frac in (0.10, 0.28, 0.48, 0.68, 0.85):
                ts = max(1.0, min(dur - 1.0, dur * frac))
                img_p = sample_dir / f"f_{int(frac*100)}.jpg"
                subprocess.run(
                    ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(self.video_path), "-vframes", "1", "-q:v", "4", str(img_p)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15
                )
                if not img_p.exists():
                    continue
                saved_frames.append(img_p)
                res = model(str(img_p), verbose=False)[0]
                if res.boxes is not None and len(res.boxes) > 0:
                    # Pick highest-confidence face in overlay region (not giant full-screen face)
                    best_box = None
                    best_conf = 0.0
                    for (x1, y1, x2, y2), conf in zip(res.boxes.xyxy.tolist(), res.boxes.conf.tolist()):
                        fw = x2 - x1
                        fh = y2 - y1
                        # Streamer facecam overlay faces are compact (< 32% frame width, < 45% frame height)
                        if float(conf) >= 0.40 and fw < vw * 0.32 and fh < vh * 0.45:
                            if float(conf) > best_conf:
                                best_conf = float(conf)
                                best_box = (x1, y1, x2, y2)
                    if best_box:
                        detections.append(best_box)

            if len(detections) < 2:
                # No consistent overlay facecam detected -> full-screen podcast or gameplay
                self.facecam_crop_box = None
                self.webcam_corner = None
                for fp in saved_frames:
                    try:
                        fp.unlink()
                    except Exception:
                        pass
                return

            cxs = [(b[0] + b[2]) / 2.0 for b in detections]
            cys = [(b[1] + b[3]) / 2.0 for b in detections]
            fws = [(b[2] - b[0]) for b in detections]
            fhs = [(b[3] - b[1]) for b in detections]

            # Verify face position is stable (static webcam overlay, not moving handheld camera)
            if float(np.std(cxs)) > vw * 0.14 or float(np.std(cys)) > vh * 0.18:
                self.facecam_crop_box = None
                self.webcam_corner = None
                for fp in saved_frames:
                    try:
                        fp.unlink()
                    except Exception:
                        pass
                return

            med_cx = float(np.median(cxs))
            med_cy = float(np.median(cys))
            med_fw = float(np.median(fws))
            med_fh = float(np.median(fhs))

            # Border Analysis: Detect physical rectangular borders of the webcam overlay
            has_rect_box = False
            webcam_x1, webcam_y1, webcam_x2, webcam_y2 = 0, 0, vw, vh

            ref_img_path = sample_dir / "f_48.jpg"
            if not ref_img_path.exists() and saved_frames:
                ref_img_path = saved_frames[0]

            if ref_img_path.exists():
                try:
                    import cv2
                    ref_bgr = cv2.imread(str(ref_img_path))
                    if ref_bgr is not None:
                        gray = cv2.cvtColor(ref_bgr, cv2.COLOR_BGR2GRAY)
                        rx1 = max(0, int(med_cx - vw * 0.28))
                        rx2 = min(vw, int(med_cx + vw * 0.28))
                        ry1 = max(0, int(med_cy - vh * 0.32))
                        ry2 = min(vh, int(med_cy + vh * 0.35))
                        roi = gray[ry1:ry2, rx1:rx2]
                        edges = cv2.Canny(roi, 40, 120)

                        h_proj = np.sum(edges, axis=1)
                        v_proj = np.sum(edges, axis=0)

                        face_y_rel = int(med_cy - ry1)
                        face_x_rel = int(med_cx - rx1)

                        top_end = max(1, int(face_y_rel - med_fh * 0.35))
                        top_slice = h_proj[:top_end]
                        if len(top_slice) > 0 and np.max(top_slice) > 10000:
                            webcam_y1 = ry1 + int(np.argmax(top_slice))
                            has_top = True
                        else:
                            webcam_y1 = ry1
                            has_top = False

                        bot_start = min(len(h_proj) - 1, int(face_y_rel + med_fh * 0.45))
                        bot_slice = h_proj[bot_start:]
                        if len(bot_slice) > 0 and np.max(bot_slice) > 10000:
                            webcam_y2 = ry1 + bot_start + int(np.argmax(bot_slice))
                            has_bot = True
                        else:
                            webcam_y2 = ry2
                            has_bot = False

                        left_end = max(1, int(face_x_rel - med_fw * 0.35))
                        left_slice = v_proj[:left_end]
                        if len(left_slice) > 0 and np.max(left_slice) > 10000:
                            webcam_x1 = rx1 + int(np.argmax(left_slice))
                            has_left = True
                        else:
                            webcam_x1 = rx1
                            has_left = (med_cx < vw * 0.35 and rx1 == 0)

                        right_start = min(len(v_proj) - 1, int(face_x_rel + med_fw * 0.40))
                        right_slice = v_proj[right_start:]
                        if len(right_slice) > 0 and np.max(right_slice) > 10000:
                            webcam_x2 = rx1 + right_start + int(np.argmax(right_slice))
                            has_right = True
                        else:
                            webcam_x2 = rx2
                            has_right = (med_cx > vw * 0.65 and rx2 == vw)

                        box_w = webcam_x2 - webcam_x1
                        box_h = webcam_y2 - webcam_y1
                        if (has_top or has_bot) and (has_left or has_right) and box_w >= med_fw * 1.5 and box_h >= med_fh * 1.4:
                            has_rect_box = True
                except Exception:
                    has_rect_box = False

            # Cleanup probe frames
            for fp in saved_frames:
                try:
                    fp.unlink()
                except Exception:
                    pass

            if has_rect_box:
                # Bordered webcam overlay: crop strictly inside the webcam box to 9:8 (1080x960) ratio
                box_w = webcam_x2 - webcam_x1
                box_h = webcam_y2 - webcam_y1
                cam_h = box_h
                cam_w = int(round(cam_h * (1080.0 / 960.0)))
                if cam_w > box_w:
                    cam_w = box_w
                    cam_h = int(round(cam_w * (960.0 / 1080.0)))
                cam_x = max(webcam_x1, min(webcam_x2 - cam_w, int(round(med_cx - cam_w * 0.50))))
                cam_y = max(webcam_y1, min(webcam_y2 - cam_h, int(round(med_cy - cam_h * 0.45))))
            else:
                # Borderless / chroma-keyed streamer: generous natural bust crop with headroom & shoulders
                cam_h = int(min(vh * 0.55, max(vh * 0.38, med_fh * 2.8)))
                cam_w = int(round(cam_h * (1080.0 / 960.0)))
                if cam_w > vw:
                    cam_w = vw
                    cam_h = int(round(cam_w * (960.0 / 1080.0)))
                cam_x = max(0, min(vw - cam_w, int(round(med_cx - cam_w * 0.50))))
                cam_y = max(0, min(vh - cam_h, int(round(med_cy - cam_h * 0.45))))

            cam_w -= cam_w % 2
            cam_h -= cam_h % 2
            cam_x -= cam_x % 2
            cam_y -= cam_y % 2
            self.facecam_crop_box = (cam_w, cam_h, cam_x, cam_y)

            v_pos = "top" if med_cy < vh * 0.35 else ("mid" if med_cy < vh * 0.68 else "bottom")
            h_pos = "left" if med_cx < vw * 0.50 else "right"
            self.webcam_corner = f"{v_pos}_{h_pos}"

            # Build clean 9:8 (1080x960) gameplay crop centered away from the webcam overlay
            game_h = vh
            game_w = int(round(game_h * (1080.0 / 960.0)))
            if game_w > vw:
                game_w = vw
                game_h = int(round(game_w * (960.0 / 1080.0)))

            game_w -= game_w % 2
            game_h -= game_h % 2

            if med_cx < vw * 0.50:
                right_edge = max(cam_x + cam_w, webcam_x2 if has_rect_box else cam_x + cam_w)
                avail_w = vw - right_edge
                if avail_w >= game_w:
                    game_x = right_edge + (avail_w - game_w) // 2
                else:
                    game_x = max(0, min(vw - game_w, int(vw - game_w)))
            else:
                left_edge = min(cam_x, webcam_x1 if has_rect_box else cam_x)
                avail_w = left_edge
                if avail_w >= game_w:
                    game_x = (avail_w - game_w) // 2
                else:
                    game_x = 0

            game_y = (vh - game_h) // 2
            game_x -= game_x % 2
            game_y -= game_y % 2
            self.game_crop_box = (game_w, game_h, game_x, game_y)
            print(f"  🎯 [YOLOv8 FACECAM LOCK] Streamer face locked at ({int(med_cx)}, {int(med_cy)}) [{self.webcam_corner}] (RectOverlay={has_rect_box}) -> CamCrop={cam_w}x{cam_h}@{cam_x},{cam_y} | GameCrop={game_w}x{game_h}@{game_x},{game_y}")
        except Exception as exc:
            print(f"  [WARN] Facecam overlay detection notice: {exc}")
            self.facecam_crop_box = None
            self.game_crop_box = None
            self.webcam_corner = None

    @property
    def face_tracker(self) -> Optional[FaceTracker]:
        """Lazy loader so YOLOv8 weights are only touched when visual tracking executes."""
        if self._face_tracker is None:
            try:
                self._face_tracker = FaceTracker(sample_rate=5)
            except Exception as exc:
                print(f"  [WARN] FaceTracker unavailable ({exc}); falling back to centered square/static crops.")
                self._face_tracker = None
        return self._face_tracker

    def verify_audio_rms(self, audio_or_video_path: Any) -> float:
        """Measures mean audio volume in dBFS via AcousticDSP / volumedetect."""
        return self.dsp.verify_audio_rms(audio_or_video_path)

    # ─────────────────────────────────────────────────────────────────────────
    # HELPERS: SILENCE PAUSES, LAYOUT DETECTION, AND VIDEO PROBING
    # ─────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _probe_video_info(video_path: Path) -> Dict[str, Any]:
        info = {"width": 1920, "height": 1080, "fps": 30.0, "duration": 60.0}
        try:
            res = subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-show_entries", "stream=width,height,r_frame_rate,codec_type:format=duration",
                    "-of", "json", str(video_path),
                ],
                capture_output=True, text=True, timeout=20,
            )
            data = json.loads(res.stdout or "{}")
            v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
            if v_stream:
                info["width"] = int(v_stream.get("width") or 1920)
                info["height"] = int(v_stream.get("height") or 1080)
                rate = str(v_stream.get("r_frame_rate") or "30/1")
                if "/" in rate:
                    num, den = rate.split("/", 1)
                    if float(den) > 0:
                        info["fps"] = round(float(num) / float(den), 2)
            dur = (data.get("format") or {}).get("duration")
            if dur:
                info["duration"] = float(dur)
        except Exception:
            pass
        return info

    @staticmethod
    def _probe_media_duration(media_path: Path, fallback: float = 0.0) -> float:
        """Measures exact encoded media duration via ffprobe (prevents VFR/AAC priming cumulative drift)."""
        try:
            res = subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1",
                    str(media_path),
                ],
                capture_output=True, text=True, timeout=15,
            )
            val = float((res.stdout or "").strip() or "0")
            return val if val > 0.05 else fallback
        except Exception:
            return fallback

    @staticmethod
    def extract_silence_gaps(
        dsp_analysis: Dict[str, Any],
        words: List[Dict[str, Any]],
        min_gap: float = 0.35,
    ) -> List[Dict[str, float]]:
        """
        Extracts natural speaker pauses >= min_gap seconds from both AcousticDSP
        silence vacuums and consecutive Whisper word gaps.
        """
        gaps: List[Dict[str, float]] = []
        for v in dsp_analysis.get("silence_vacuums", []):
            dur = float(v.get("duration_sec", 0.0))
            if dur >= min_gap:
                gaps.append({
                    "start_sec": round(float(v["start_sec"]), 3),
                    "end_sec": round(float(v["end_sec"]), 3),
                    "duration_sec": round(dur, 3),
                })

        for idx in range(len(words) - 1):
            w_end = float(words[idx].get("end", words[idx].get("end_sec", 0.0)))
            next_start = float(words[idx + 1].get("start", words[idx + 1].get("start_sec", w_end)))
            gap = next_start - w_end
            if gap >= min_gap:
                gaps.append({
                    "start_sec": round(w_end, 3),
                    "end_sec": round(next_start, 3),
                    "duration_sec": round(gap, 3),
                })

        gaps.sort(key=lambda g: g["start_sec"])
        return gaps

    @staticmethod
    def find_pause_before_impact(
        silence_gaps: List[Dict[str, float]],
        impact_time: Optional[float],
        min_duration: float = 0.35,
        lookback_sec: float = 1.5,
    ) -> Optional[Dict[str, float]]:
        """
        Returns a qualifying pause gap >= min_duration occurring shortly before
        impact_time, used by the Dual-Mode Music engine to gate drop alignment.
        """
        if impact_time is None:
            return None
        matches = [
            g for g in silence_gaps
            if float(g.get("duration_sec", 0.0)) >= min_duration
            and (impact_time - lookback_sec) <= float(g.get("end_sec", 0.0)) <= (impact_time + 0.15)
        ]
        if not matches:
            return None
        return max(matches, key=lambda g: float(g.get("duration_sec", 0.0)))

    def select_music_mode(
        self,
        clip_plan: Dict[str, Any],
        silence_gaps: List[Dict[str, float]],
    ) -> Tuple[str, Optional[Dict[str, float]]]:
        """
        Dual-Mode Music gate:
        - Returns ("drop_aligned", pause_gap) when a pause >= 0.35s directly precedes peak_impact_time
        - Returns ("ducked_continuous", None) otherwise for uninterrupted speech
        """
        impact = clip_plan.get("peak_impact_time")
        pause = self.find_pause_before_impact(silence_gaps, impact, min_duration=0.35, lookback_sec=1.5)
        if pause is not None:
            return ("drop_aligned", pause)
        return ("ducked_continuous", None)

    def resolve_layout_mode(
        self,
        tracking_frames: List[Dict[str, Any]],
        src_w: int = 1920,
        src_h: int = 1080,
    ) -> Tuple[str, Optional[Dict[str, Any]]]:
        """
        Resolves 'podcast_1x1' vs 'split_screen' based on self.split_screen ('auto'|'force'|'off')
        and all-corner webcam detection.
        """
        if self.split_screen == "force":
            corner = detect_webcam_corner(tracking_frames, src_w=src_w, src_h=src_h)
            return ("split_screen", corner or {"corner": self.webcam_corner or "bottom_left"})
        if self.split_screen == "off":
            return ("podcast_1x1", None)

        if self.facecam_crop_box is not None:
            return ("split_screen", {"corner": self.webcam_corner or "detected_facecam"})

        corner = detect_webcam_corner(tracking_frames, src_w=src_w, src_h=src_h)
        if corner is not None:
            return ("split_screen", corner)
        return ("podcast_1x1", None)

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 1: LOCAL TELEMETRY EXTRACTION (NO ONLINE DATA FETCH)
    # ─────────────────────────────────────────────────────────────────────────

    def extract_telemetry(self) -> Dict[str, Any]:
        """
        Stage 1: Extracts local 16kHz audio, AcousticDSP RMS curves & vocal peaks,
        Whisper word timestamps, PyAnnote speaker turns, and YOLOv8n face detections.
        """
        print("\n" + "=" * 80)
        print("[STAGE 1] LOCAL TELEMETRY EXTRACTION (SANJI)")
        print("=" * 80)

        stem = self.video_path.stem
        audio_wav = self.work_dir / f"{stem}_audio.wav"
        dsp_cache = self.work_dir / f"{stem}_dsp_analysis.json"
        words_cache = self.work_dir / f"{stem}_words.json"
        speakers_cache = self.work_dir / f"{stem}_speakers.json"
        tracking_cache = self.work_dir / f"{stem}_tracking.json"

        # 1. Extract 16 kHz mono WAV stem
        if not audio_wav.exists() or audio_wav.stat().st_size < 1000:
            print(f"  [*] Extracting 16 kHz mono audio stem -> {audio_wav.name}...")
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(self.video_path),
                    "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
                    str(audio_wav),
                ],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
            )

        # 2. AcousticDSP RMS / vocal decibels
        dsp_analysis: Optional[Dict[str, Any]] = None
        cand_dsp = [
            dsp_cache,
            Path("thousand_sunny/cache") / f"{stem}_dsp_analysis.json",
            Path("thousand_sunny/cache/v2_run") / f"{stem}_dsp_analysis.json",
        ]
        if self.use_cache:
            for cd in cand_dsp:
                if cd.exists():
                    try:
                        dsp_analysis = json.loads(cd.read_text(encoding="utf-8"))
                        print(f"  [+] Loaded cached AcousticDSP telemetry from {cd.name} ({len(dsp_analysis.get('frames', []))} frames)")
                        break
                    except Exception:
                        dsp_analysis = None

        if not dsp_analysis:
            print("  [*] Computing AcousticDSP vocal decibels & RMS curve...")
            raw_dsp = self.dsp.analyze_audio(str(audio_wav))
            dsp_analysis = {
                "duration_sec": raw_dsp.get("duration_sec", 0.0),
                "hop_sec": raw_dsp.get("hop_sec", 0.5),
                "frames": raw_dsp.get("frames", []),
                "silence_vacuums": raw_dsp.get("silence_vacuums", []),
            }
            try:
                dsp_cache.write_text(json.dumps(dsp_analysis, indent=2), encoding="utf-8")
            except Exception:
                pass

        # 3. Whisper word timestamps
        words: Optional[List[Dict[str, Any]]] = None
        cand_words = [
            words_cache,
            Path("thousand_sunny/cache") / f"{stem}_words.json",
            Path("thousand_sunny/cache/v2_run") / f"{stem}_words.json",
        ]
        if self.use_cache:
            for cw in cand_words:
                if cw.exists():
                    try:
                        words = json.loads(cw.read_text(encoding="utf-8"))
                        print(f"  [+] Loaded cached Whisper words from {cw.name} ({len(words)} tokens)")
                        break
                    except Exception:
                        words = None

        if words is None:
            print("  [*] Transcribing full local audio via SpeechEngine (64kbps MP3 / chunked Whisper)...")
            audio_dur = self._probe_media_duration(audio_wav, fallback=0.0)
            if audio_dur > 1500.0 or (audio_wav.stat().st_size / (1024 * 1024)) > 28.0:
                words = self.speech_engine.transcribe_full_stream(str(audio_wav), chunk_duration_min=15.0, temp_dir=str(self.work_dir / "asr_chunks"))
            else:
                compact_mp3 = self.work_dir / f"{stem}_asr_64k.mp3"
                try:
                    subprocess.run(
                        ["ffmpeg", "-y", "-i", str(audio_wav), "-vn", "-c:a", "libmp3lame", "-b:a", "64k", "-ac", "1", "-ar", "16000", str(compact_mp3)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=60,
                    )
                    src_asr = str(compact_mp3) if compact_mp3.exists() and compact_mp3.stat().st_size > 512 else str(audio_wav)
                except Exception:
                    src_asr = str(audio_wav)
                words = self.speech_engine.transcribe_chunk_groq(src_asr)
            try:
                words_cache.write_text(json.dumps(words, indent=2), encoding="utf-8")
            except Exception:
                pass

        # 4. Speaker Diarization (graceful fallback if token/pyannote absent)
        speaker_turns: List[Dict[str, Any]] = []
        if self.use_cache and speakers_cache.exists():
            try:
                speaker_turns = json.loads(speakers_cache.read_text(encoding="utf-8")).get("speaker_turns", [])
                if speaker_turns:
                    print(f"  [+] Loaded cached speaker turns ({len(speaker_turns)} turns)")
            except Exception:
                speaker_turns = []
        if not speaker_turns:
            speaker_turns = self.speaker_detector.detect(str(audio_wav), str(speakers_cache))

        # 5. Face Tracking (YOLOv8n-face + OneEuroFilter; deferred to JIT slice tracking on long podcasts >15m)
        tracking_data: Dict[str, Any] = {"fps": 30.0, "data": []}
        src_dur_est = float(dsp_analysis.get("duration_sec") or 0.0)
        if src_dur_est <= 0.0 and audio_wav.exists():
            src_dur_est = self._probe_media_duration(audio_wav, fallback=0.0)
        if self.use_cache and tracking_cache.exists():
            try:
                tracking_data = json.loads(tracking_cache.read_text(encoding="utf-8"))
                print(f"  [+] Loaded cached face tracking ({len(tracking_data.get('data', []))} samples)")
            except Exception:
                tracking_data = {"fps": 30.0, "data": []}
        elif src_dur_est > 900.0:
            print(f"  [+] Long source ({src_dur_est/60:.1f}m > 15m): deferring dense YOLOv8 face tracking to selected clip slices (JIT).")
        elif self.face_tracker is not None:
            try:
                smoothed = self.face_tracker.track(str(self.video_path), str(tracking_cache))
                if tracking_cache.exists():
                    tracking_data = json.loads(tracking_cache.read_text(encoding="utf-8"))
                else:
                    tracking_data = {"fps": 30.0, "data": smoothed}
            except Exception as exc:
                print(f"  [WARN] Face tracking skipped ({exc}); JIT slice predict fallback enabled.")

        # 6. Podcast Visual Dynamics (Camera/Slide Cuts + Speaker Gesture Emphasis)
        visual_payload: Dict[str, Any] = {"visual_cues": [], "scene_cuts": []}
        if self.video_path.exists():
            try:
                visual_payload = self.visual_analyzer.analyze_podcast_visuals(
                    str(self.video_path), use_cache=self.use_cache
                )
                self._last_visual_cuts = [float(c) for c in (visual_payload.get("scene_cuts") or [])]
            except Exception as exc:
                print(f"  [WARN] Sanji visual scan notice ({exc}); continuing audio-first.")

        silence_gaps = self.extract_silence_gaps(dsp_analysis, words, min_gap=0.35)
        video_info = self._probe_video_info(self.video_path)

        return {
            "audio_wav": audio_wav,
            "dsp_analysis": dsp_analysis,
            "words": words,
            "speaker_turns": speaker_turns,
            "tracking_data": tracking_data,
            "tracking_cache": tracking_cache,
            "speakers_cache": speakers_cache,
            "silence_gaps": silence_gaps,
            "video_info": video_info,
            "visual_cues": visual_payload.get("visual_cues") or [],
            "scene_cuts": self._last_visual_cuts,
        }

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 2: LOCAL-ONLY AI DIRECTING & BOUNDARY SNIPING
    # ─────────────────────────────────────────────────────────────────────────

    def _effective_duration_range(self, total_dur: float) -> Tuple[float, float]:
        """Returns configured (min_dur, max_dur), gracefully scaling down only if source video itself is shorter."""
        if total_dur > 0 and total_dur < self.min_duration * 1.15:
            eff_min = min(self.min_duration, max(10.0, total_dur * 0.35))
            eff_max = min(self.max_duration, max(25.0, total_dur * 0.95))
            if eff_max < eff_min + 3.0:
                eff_max = min(max(eff_min + 3.0, total_dur), self.max_duration)
            return (round(eff_min, 1), round(eff_max, 1))
        cap_max = min(self.max_duration, total_dur) if total_dur > 0 else self.max_duration
        eff_min = min(self.min_duration, max(10.0, cap_max - 5.0))
        return (round(eff_min, 1), round(max(eff_min + 5.0, cap_max), 1))

    @staticmethod
    def _group_words_into_sentences(words: List[Dict[str, Any]], max_words_per_sentence: int = 24) -> List[Dict[str, Any]]:
        sentences: List[Dict[str, Any]] = []
        buf: List[Dict[str, Any]] = []

        def _flush(items: List[Dict[str, Any]]) -> None:
            if not items:
                return
            st = float(items[0].get("start", items[0].get("start_sec", 0.0)))
            last_st = float(items[-1].get("start", items[-1].get("start_sec", st)))
            raw_et = float(items[-1].get("end", items[-1].get("end_sec", last_st + 0.5)))
            # Guard against Whisper stretching a final/hallucinated word across 10-30s of dead silence
            et = min(raw_et, last_st + 3.5) if (raw_et - last_st) > 3.5 else raw_et
            if et <= st:
                et = st + 0.4
            joined = " ".join(str(x.get("word", x.get("text", ""))).strip() for x in items).strip()
            if joined:
                sentences.append({"start": round(st, 3), "end": round(et, 3), "text": joined})

        for idx, w in enumerate(words):
            buf.append(w)
            txt = str(w.get("word", w.get("text", ""))).strip()
            cur_s = float(w.get("start", w.get("start_sec", 0.0)))
            raw_e = float(w.get("end", w.get("end_sec", cur_s + 0.25)))
            cur_e = min(raw_e, cur_s + 3.5) if (raw_e - cur_s) > 3.5 else raw_e

            gap_next = 0.0
            nxt_txt = ""
            if idx + 1 < len(words):
                nxt_s = float(words[idx + 1].get("start", words[idx + 1].get("start_sec", cur_e)))
                nxt_txt = str(words[idx + 1].get("word", words[idx + 1].get("text", ""))).strip()
                gap_next = nxt_s - cur_e

            # Prefer natural sentence/clause boundaries: terminal punctuation, speech pauses,
            # or capitalized new thoughts after a brief breath instead of chopping mid-clause.
            is_terminal = txt.endswith((".", "!", "?"))
            is_pause = gap_next >= 0.45
            is_cap_break = (
                len(buf) >= 5
                and gap_next >= 0.22
                and bool(nxt_txt)
                and nxt_txt[0].isupper()
                and nxt_txt not in ("I", "I'm", "I've", "I'll", "AI", "AGI", "GPT", "GPT-4", "Meta")
            )
            is_soft_cap = len(buf) >= 16 and (txt.endswith(",") or gap_next >= 0.18)

            if is_terminal or is_pause or is_cap_break or is_soft_cap or len(buf) >= max_words_per_sentence:
                _flush(buf)
                buf = []
        _flush(buf)
        return sentences

    @staticmethod
    def _build_speaker_lookup(speaker_turns: Any):
        if isinstance(speaker_turns, dict):
            speaker_turns = speaker_turns.get("speaker_turns", [])
        turns_sorted = sorted(
            (
                float(t.get("start", t.get("start_sec", 0.0))),
                float(t.get("end", t.get("end_sec", float(t.get("start", t.get("start_sec", 0.0))) + 1.0))),
                str(t.get("speaker", "SPEAKER_00")),
            )
            for t in (speaker_turns or [])
            if isinstance(t, dict)
        )
        if not turns_sorted:
            return lambda _frames, _st, _en: "SPEAKER_00"
        t_starts = [t[0] for t in turns_sorted]
        max_span = max(t[1] - t[0] for t in turns_sorted)

        def _lookup(_unused: Any, start: float, end: float) -> str:
            lo = bisect_left(t_starts, start - max_span)
            hi = bisect_right(t_starts, end)
            best_spk = "SPEAKER_00"
            best_overlap = 0.0
            for s_t, e_t, spk_name in turns_sorted[lo:hi]:
                ov = min(end, e_t) - max(start, s_t)
                if ov > best_overlap:
                    best_overlap = ov
                    best_spk = spk_name
            return best_spk

        return _lookup

    @staticmethod
    def _build_vdb_lookup(dsp_frames: List[Dict[str, Any]]):
        if not dsp_frames:
            return lambda _frames, _st, _en: -26.0
        paired = sorted(
            (float(f.get("time_sec", -1.0)), float(f.get("vocal_db", f.get("db", -30.0))))
            for f in dsp_frames
        )
        times = [p[0] for p in paired]
        vals = [p[1] for p in paired]

        def _lookup(_unused: Any, start: float, end: float) -> float:
            i0 = bisect_left(times, start)
            i1 = bisect_right(times, end)
            if i1 <= i0:
                return -26.0
            return round(sum(vals[i0:i1]) / (i1 - i0), 1)

        return _lookup

    @staticmethod
    def _speaker_for_window(speaker_turns: Any, start: float, end: float) -> str:
        best_spk = "SPEAKER_00"
        best_overlap = 0.0
        if isinstance(speaker_turns, dict):
            speaker_turns = speaker_turns.get("speaker_turns", [])
        for turn in (speaker_turns or []):
            if not isinstance(turn, dict):
                continue
            s_t = float(turn.get("start", turn.get("start_sec", 0.0)))
            e_t = float(turn.get("end", turn.get("end_sec", s_t + 1.0)))
            ov = min(end, e_t) - max(start, s_t)
            if ov > best_overlap:
                best_overlap = ov
                best_spk = str(turn.get("speaker", "SPEAKER_00"))
        return best_spk

    @staticmethod
    def _avg_vocal_db_for_window(dsp_frames: List[Dict[str, Any]], start: float, end: float) -> float:
        vals = [
            float(f.get("vocal_db", f.get("db", -30.0)))
            for f in dsp_frames
            if start <= float(f.get("time_sec", -1.0)) <= end
        ]
        return round(sum(vals) / len(vals), 1) if vals else -26.0

    def extract_editorial_tiles(
        self,
        words: List[Dict[str, Any]],
        dsp_analysis: Dict[str, Any],
        speaker_turns: List[Dict[str, Any]],
    ) -> Tuple[List[EditorialTile], List[EditorialTile], List[EditorialTile], List[EditorialTile]]:
        """
        Partitions the podcast transcript and vocal decibels into editorial tiles for RubiksMontageEngine:
        - HOOK: High-energy opening phrases, questions, or strong topic triggers.
        - BUILD: Context, problem setup, debate, or rising tension.
        - CLIMAX: Peak revelation, core takeaway, or key declaration (aligned with music drop).
        - OUTRO: Concluding thoughts, reactions, or summary remarks.
        """
        sentences = self._group_words_into_sentences(words)
        dsp_frames = dsp_analysis.get("frames", [])
        total_dur = float(dsp_analysis.get("duration_sec", 60.0))
        fast_vdb = self._build_vdb_lookup(dsp_frames)
        fast_spk = self._build_speaker_lookup(speaker_turns)

        # When targeting longer 45s-90s edits on real podcasts (>= 120s), merge adjacent
        # short sentences into cohesive 12s-22s story beats for HOOK/BUILD/CLIMAX tiles.
        tile_units = sentences
        if total_dur >= 120.0 and self.min_duration >= 35.0 and len(sentences) > 6:
            merged_units: List[Dict[str, Any]] = []
            cur_u: Optional[Dict[str, Any]] = None
            for s in sentences:
                s_st = float(s["start"])
                s_en = float(s["end"])
                s_txt = s["text"].strip()
                if cur_u is None:
                    cur_u = {"start": s_st, "end": s_en, "text": s_txt}
                    continue
                gap_u = s_st - float(cur_u["end"])
                comb_dur = s_en - float(cur_u["start"])
                if gap_u <= 1.2 and comb_dur <= 22.0 and (float(cur_u["end"]) - float(cur_u["start"])) < 14.0:
                    cur_u["end"] = s_en
                    cur_u["text"] = f"{cur_u['text']} {s_txt}".strip()
                else:
                    merged_units.append(cur_u)
                    cur_u = {"start": s_st, "end": s_en, "text": s_txt}
            if cur_u is not None:
                merged_units.append(cur_u)
            tile_units = merged_units

        hooks: List[EditorialTile] = []
        buildups: List[EditorialTile] = []
        climaxes: List[EditorialTile] = []
        outros: List[EditorialTile] = []

        signoff_fillers = ("thank you", "thanks for watching", "thanks for listening", "goodbye", "see you next time", "subscribe")
        outro_markers = ("the key", "that's why", "so ", "at the end of", "ultimately", "remember", "in short", "that means", "it works")

        for idx, s in enumerate(tile_units):
            st = max(0.0, float(s["start"]))
            et = min(total_dur, float(s["end"]))
            if st >= total_dur - 0.5:
                continue
            dur = et - st
            if dur < 1.8:
                continue

            txt = s["text"].strip()
            word_count = len(txt.split())
            vdb = fast_vdb(dsp_frames, st, et)

            # Reject dead-silence tiles (e.g. -114 dB end-screens) and sparse Whisper hallucinations
            if vdb < -45.0 or word_count < 3:
                continue
            if dur > 10.0 and (word_count / max(dur, 0.1)) < 0.7:
                continue

            spk = fast_spk(speaker_turns, st, et)

            txt_low = txt.lower()
            is_question = "?" in txt
            has_numbers = bool(re.search(r"\d+|%|\$", txt))
            is_open_loop = any(p in txt_low for p in SanjiRubiksMontageEngine.HOOK_OPEN_LOOP_PATTERNS)
            is_slow_intro = any(p in txt_low for p in SanjiRubiksMontageEngine.SLOW_INTRO_PATTERNS)
            is_signoff_filler = word_count <= 5 and any(p in txt_low for p in signoff_fillers)
            is_early = st <= min(30.0, total_dur * 0.40)
            is_late = et >= max(20.0, total_dur * 0.65)
            has_outro_phrase = total_dur >= 600.0 and any(m in txt_low for m in outro_markers)

            if not is_slow_intro and not is_signoff_filler and (is_early or is_question or is_open_loop or (has_numbers and vdb > -20.0)):
                hooks.append(EditorialTile(
                    id=f"hook_{idx:02d}",
                    role="HOOK",
                    theme_color="QUESTION" if is_question else "HOOK",
                    start_sec=st,
                    end_sec=et,
                    duration=round(dur, 2),
                    speaker=spk,
                    transcript=txt,
                    vocal_db=vdb,
                ))

            if not is_early and (total_dur >= 600.0 or not is_late) and not is_signoff_filler:
                buildups.append(EditorialTile(
                    id=f"build_{idx:02d}",
                    role="BUILD",
                    theme_color="CONTEXT" if not has_numbers else "INSIGHT",
                    start_sec=st,
                    end_sec=et,
                    duration=round(dur, 2),
                    speaker=spk,
                    transcript=txt,
                    vocal_db=vdb,
                ))

            if not is_signoff_filler and (vdb > -21.0 or has_numbers or dur >= 12.0 or any(k in txt_low for k in ("future", "power", "important", "people", "built", "llama", "agi", "gpt"))):
                landmark = round(st + dur * 0.45, 2)
                climaxes.append(EditorialTile(
                    id=f"climax_{idx:02d}",
                    role="CLIMAX",
                    theme_color="TAKEAWAY" if has_numbers else "PUNCHLINE",
                    start_sec=st,
                    end_sec=et,
                    duration=round(dur, 2),
                    speaker=spk,
                    transcript=txt,
                    impact_landmark_sec=landmark,
                    vocal_db=vdb,
                ))

            if (is_late or has_outro_phrase or idx >= len(tile_units) - 2) and dur <= 12.0 and not is_signoff_filler:
                outros.append(EditorialTile(
                    id=f"outro_{idx:02d}",
                    role="OUTRO",
                    theme_color="RESOLUTION",
                    start_sec=st,
                    end_sec=et,
                    duration=round(dur, 2),
                    speaker=spk,
                    transcript=txt,
                    vocal_db=vdb,
                ))

        # Fallback if empty
        if not hooks and sentences:
            s0 = sentences[0]
            hooks.append(EditorialTile(
                id="hook_00", role="HOOK", theme_color="HOOK",
                start_sec=s0["start"], end_sec=s0["end"], duration=s0["end"] - s0["start"],
                speaker="Speaker", transcript=s0["text"]
            ))
        if not buildups and len(sentences) > 1:
            s1 = sentences[1]
            buildups.append(EditorialTile(
                id="build_00", role="BUILD", theme_color="CONTEXT",
                start_sec=s1["start"], end_sec=s1["end"], duration=s1["end"] - s1["start"],
                speaker="Speaker", transcript=s1["text"]
            ))
        if not climaxes and sentences:
            s_last = sentences[-1]
            climaxes.append(EditorialTile(
                id="climax_00", role="CLIMAX", theme_color="TAKEAWAY",
                start_sec=s_last["start"], end_sec=s_last["end"], duration=s_last["end"] - s_last["start"],
                speaker="Speaker", transcript=s_last["text"], impact_landmark_sec=s_last["start"] + 1.0
            ))

        return hooks, buildups, climaxes, outros

    def _curate_coherent_story_arcs_with_ai(
        self,
        sentences: List[Dict[str, Any]],
        dsp_frames: List[Dict[str, Any]],
        speaker_turns: List[Dict[str, Any]],
        total_dur: float,
        target_clips: int,
        visual_cues: Optional[List[Dict[str, Any]]] = None,
        scene_cuts: Optional[List[float]] = None,
    ) -> List[HypeCutCandidate]:
        """
        AI Narrative Curator for Podcasts:
        Compresses 1-6 hour transcripts cleanly via SanjiPodcastTranscriptCompressor so peak insights,
        questions, speaker turn shifts, and visual cuts across the ENTIRE episode remain visible to
        select `target_clips` self-contained, context-complete viral stories (20s-75s).
        """
        if not sentences:
            return []

        eff_min, eff_max = self._effective_duration_range(total_dur)
        eff_target = max(1, (8 if total_dur > 1800.0 else 5) if target_clips <= 0 else int(target_clips))
        fast_vdb = self._build_vdb_lookup(dsp_frames)
        fast_spk = self._build_speaker_lookup(speaker_turns)
        transcript_lines = SanjiPodcastTranscriptCompressor.select_salient_lines(
            sentences=sentences,
            dsp_frames=dsp_frames,
            speaker_turns=speaker_turns,
            scene_cuts=scene_cuts,
            visual_cues=visual_cues,
            avg_vocal_fn=fast_vdb,
            speaker_fn=fast_spk,
            max_lines=300 if total_dur > 1800.0 else 240,
            total_dur=total_dur,
        )
        if not transcript_lines:
            return []

        camp_section = f"\n{self.campaign_prompt}\n" if self.campaign_prompt else ""
        trailer_guard = (
            "   - Avoid cold-open teaser/promo montage snippets in the opening 0s-120s when the podcast "
            "starts with rapid preview highlights; pick deep, self-contained discussions from the main conversation.\n"
            if total_dur >= 1800.0
            else ""
        )
        shot_span_hint = "3 to 5" if eff_max >= 70.0 else "2 to 4"
        if self.edit_mode == "rubiks":
            pacing_instruction = (
                "3. MANDATORY MULTI-SHOT HYPE CUT PACING (CRITICAL):\n"
                f"   - Every clip MUST contain {shot_span_hint} distinct chronological shots (e.g. HOOK -> BUILD -> CLIMAX -> TAKEAWAY).\n"
                "   - Jump forward between the key sentences (skipping 3s-15s of filler, breathing pauses, or tangents)\n"
                "     so the assembled video has real dynamic montage cuts!\n"
                "   - DO NOT return only 1 single continuous slice in Hype Cut mode.\n"
                f"{trailer_guard}"
            )
        else:
            pacing_instruction = (
                "3. CONTINUOUS PACING:\n"
                f"   - Deliver 1 continuous uninterrupted {eff_min:.0f}s-{eff_max:.0f}s story/Q&A ending right on the punchline/payoff.\n"
                f"{trailer_guard}"
            )

        prompt = (
            f"You are an elite viral short-form editor for podcasts and Whop clipping campaigns.\n"
            f"{camp_section}"
            f"Read this timestamped podcast transcript and design the top {eff_target} SELF-CONTAINED, "
            f"CONTEXT-COMPLETE viral short-form edits (each {eff_min:.0f}s to {eff_max:.0f}s total assembled duration).\n\n"
            f"STRICT EDITORIAL RULES (CRITICAL — ZERO RANDOM SPLICING):\n"
            f"1. FULL CONTEXT FROM SECOND 0: A total stranger watching from 0.00s MUST immediately understand "
            f"what the speakers are discussing. NEVER start mid-sentence (never start on 'been...', 'to...', 'and...').\n"
            f"2. ONE COHERENT STORY PER CLIP: All shots in a clip MUST belong to the EXACT SAME question/topic/story. "
            f"NEVER jump across [CHAPTER / TIME SKIP] boundaries or unrelated subjects just to force a cut.\n"
            f"{pacing_instruction}"
            f"4. ZERO OVERLAP ACROSS CLIPS: Clip 1 and Clip 2 must cover completely different parts of the podcast.\n"
            f"5. REAL SPECIFIC TITLES: Give each clip a punchy 3-6 word title about the actual topic (e.g. 'Is GPT-4 Already AGI?').\n\n"
            f"TRANSCRIPT:\n" + "\n".join(transcript_lines) + "\n\n"
            f"Respond ONLY with valid JSON matching:\n"
            '{\n'
            '  "arcs": [\n'
            '    {\n'
            '      "title": "Short Specific Topic Title",\n'
            '      "theme_storyline": "INTERVIEW_REVELATION",\n'
            '      "shots": [\n'
            '        {"role": "HOOK", "start_sec": 189.38, "end_sec": 192.16},\n'
            '        {"role": "BUILD", "start_sec": 194.92, "end_sec": 230.63},\n'
            '        {"role": "CLIMAX", "start_sec": 230.63, "end_sec": 256.42}\n'
            '      ]\n'
            '    }\n'
            '  ]\n'
            '}\n'
        )

        parsed = self._call_gemini_json(prompt, timeout_sec=22.0)
        if not isinstance(parsed, dict) or not isinstance(parsed.get("arcs"), list):
            try:
                from thousand_sunny.utils.llm_router import call_llm_with_fallback

                raw = call_llm_with_fallback(
                    [{"role": "user", "content": prompt}],
                    temperature=0.2,
                    max_tokens=1600,
                    timeout=20.0,
                )
                m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
                clean_json = m.group(1) if m else raw.strip()
                cand_parsed = json.loads(clean_json)
                if isinstance(cand_parsed, dict):
                    parsed = cand_parsed
            except Exception:
                parsed = None
        if not isinstance(parsed, dict) or not isinstance(parsed.get("arcs"), list):
            return []

        candidates: List[HypeCutCandidate] = []
        used_ranges: List[Tuple[float, float]] = []

        for arc_idx, arc in enumerate(parsed["arcs"], 1):
            if len(candidates) >= eff_target:
                break
            if not isinstance(arc, dict):
                continue
            raw_shots = arc.get("shots") or []
            if not isinstance(raw_shots, list) or not raw_shots:
                continue

            raw_shots = sorted(
                (rs for rs in raw_shots if isinstance(rs, dict) and "start_sec" in rs and "end_sec" in rs),
                key=lambda rs: float(rs.get("start_sec", 0.0)),
            )
            max_gap_ai = max(25.0, float(getattr(self.montage_engine, "max_inter_tile_gap_sec", 18.0)) + 7.0)
            max_span_ai = max(95.0, eff_max + 35.0)

            # Sort chronologically, reject cold-open trailers on long VODs & reject cross-chapter teleports
            cleaned_ranges: List[Dict[str, Any]] = []
            for rs in raw_shots:
                try:
                    st = max(0.0, float(rs["start_sec"]))
                    en = min(total_dur, float(rs["end_sec"]))
                except Exception:
                    continue
                if total_dur >= 1800.0 and st < 95.0:
                    continue
                if en - st < 1.5:
                    continue
                role = str(rs.get("role") or "BUILD").upper()
                if role not in ("HOOK", "BUILD", "CLIMAX", "OUTRO"):
                    role = "BUILD"
                if cleaned_ranges:
                    prev_end = cleaned_ranges[-1]["end_sec"]
                    if st - prev_end > max_gap_ai or (en - cleaned_ranges[0]["start_sec"]) > max_span_ai:
                        break
                    if st <= prev_end + 1.2:
                        # In rubiks mode, if the shots have distinct roles (e.g. HOOK vs BUILD), preserve separate shots
                        # so that dynamic camera punch-ins and fast-paced edits can trigger!
                        if self.edit_mode == "rubiks" and role != cleaned_ranges[-1]["role"]:
                            adj_st = max(st, prev_end + 0.02)
                            if en - adj_st >= 1.5:
                                cleaned_ranges.append({"role": role, "start_sec": adj_st, "end_sec": en})
                        else:
                            cleaned_ranges[-1]["end_sec"] = max(prev_end, en)
                            if role == "CLIMAX":
                                cleaned_ranges[-1]["role"] = "CLIMAX"
                    else:
                        cleaned_ranges.append({"role": role, "start_sec": st, "end_sec": en})
                else:
                    cleaned_ranges.append({"role": role, "start_sec": st, "end_sec": en})

            if not cleaned_ranges or (self.edit_mode == "rubiks" and len(cleaned_ranges) < 2):
                continue

            # Check total duration & non-overlap with previously accepted clips
            total_arc_dur = sum(r["end_sec"] - r["start_sec"] for r in cleaned_ranges)
            min_arc_dur = max(12.0, eff_min * 0.85) if total_dur >= 600.0 else max(10.0, eff_min * 0.55)
            max_arc_dur = eff_max + 8.0
            if total_arc_dur < min_arc_dur or total_arc_dur > max_arc_dur:
                continue

            arc_span_st = cleaned_ranges[0]["start_sec"]
            arc_span_en = cleaned_ranges[-1]["end_sec"]
            overlap_too_high = any(
                (min(arc_span_en, u_en) - max(arc_span_st, u_st)) > 5.0
                for u_st, u_en in used_ranges
            )
            if overlap_too_high:
                continue

            # Build EditorialTiles from transcript slices
            tiles: List[EditorialTile] = []
            for s_idx, r in enumerate(cleaned_ranges):
                st, en = r["start_sec"], r["end_sec"]
                dur = round(en - st, 2)
                vdb = fast_vdb(dsp_frames, st, en)
                if vdb < -45.0:
                    continue
                spk = fast_spk(speaker_turns, st, en)
                seg_text = " ".join(
                    s["text"] for s in sentences
                    if float(s["end"]) > st + 0.15 and float(s["start"]) < en - 0.15
                ).strip()
                role = r["role"]
                if len(cleaned_ranges) == 1:
                    role = "CLIMAX"
                elif s_idx == 0 and role != "HOOK":
                    role = "HOOK"
                elif s_idx == len(cleaned_ranges) - 1 and role not in ("CLIMAX", "OUTRO"):
                    role = "CLIMAX"

                theme_color = (
                    "QUESTION" if "?" in seg_text else
                    ("PUNCHLINE" if role == "CLIMAX" else ("RESOLUTION" if role == "OUTRO" else role))
                )
                tiles.append(EditorialTile(
                    id=f"ai_arc{arc_idx}_{s_idx:02d}_{role.lower()}",
                    role=role,
                    theme_color=theme_color,
                    start_sec=round(st, 2),
                    end_sec=round(en, 2),
                    duration=dur,
                    speaker=spk,
                    transcript=seg_text,
                    impact_landmark_sec=round(st + dur * 0.60, 2) if role == "CLIMAX" else None,
                    vocal_db=vdb,
                ))

            if not tiles:
                continue

            recipe_map = {1: "1_STAGE", 2: "2_STAGE", 3: "3_STAGE", 4: "4_STAGE"}
            recipe = recipe_map.get(len(tiles), "5_STAGE")
            climax_tile = next((t for t in reversed(tiles) if t.role == "CLIMAX"), tiles[-1])
            impact_off = (climax_tile.impact_landmark_sec - climax_tile.start_sec) if climax_tile.impact_landmark_sec else (climax_tile.duration * 0.55)
            title = str(arc.get("title") or "Podcast Insight").strip()[:48]
            storyline = re.sub(r"[^A-Z0-9_]", "_", str(arc.get("theme_storyline") or "COHERENT_STORY_ARC").upper())
            kw_words = climax_tile.transcript.split()
            keyphrase = " ".join(kw_words[-4:]) if len(kw_words) >= 4 else (climax_tile.transcript or title)

            in_target = (eff_min - 2.0) <= total_arc_dur <= (eff_max + 2.0)
            q_score = (28.0 if in_target else 23.0) - arc_idx * 0.1
            candidates.append(HypeCutCandidate(
                id=f"sanji_ai_{recipe.lower()}_{arc_idx}_{int(tiles[0].start_sec)}_{int(total_arc_dur)}s",
                title=title,
                theme_storyline=storyline,
                tiles=tiles,
                total_duration_sec=round(sum(t.duration for t in tiles), 2),
                beat_sync_offset_sec=round(impact_off, 2),
                gold_subtitle_keyphrase=keyphrase,
                quality_score=round(q_score, 2),
                recipe_type=recipe,
            ))
            used_ranges.append((arc_span_st, arc_span_en))

        if candidates:
            print(f"  [*] AI Semantic Story Curator designed {len(candidates)} context-complete story arc(s).")
        return candidates

    def _snap_boundary_fast(
        self,
        target_sec: float,
        search_window_sec: float,
        sorted_scene_cuts: Optional[List[float]],
        total_dur: float,
    ) -> float:
        """Uses cached scene_cuts in O(log C) for multi-hour VODs instead of spawning per-shot FFmpeg."""
        if sorted_scene_cuts:
            lo = bisect_left(sorted_scene_cuts, target_sec - search_window_sec)
            hi = bisect_right(sorted_scene_cuts, target_sec + search_window_sec)
            if hi > lo:
                return min(sorted_scene_cuts[lo:hi], key=lambda c: abs(c - target_sec))
            return target_sec
        if self.video_path.exists() and total_dur <= 900.0:
            try:
                return self.boundary_sniper.snap_to_scene_cut(
                    str(self.video_path), target_sec, search_window_sec=search_window_sec
                )
            except Exception:
                pass
        return target_sec

    @staticmethod
    def _align_sanji_shot_strict(
        words: List[Dict[str, Any]],
        start_sec: float,
        end_sec: float,
        min_allowed_st: float,
        total_dur: float,
        fallback_text: str = "",
    ) -> Tuple[float, float, str]:
        """
        Strict chronological word-boundary snapper for Sanji multi-shot assemblies.
        Uses bisect over Whisper word timestamps to:
        1) Prevent shot-to-shot backward overlap (>= min_allowed_st),
        2) Rewind or advance past partial word fragments across both punctuation (. ! ?)
           and Whisper pause+capitalized sentence boundaries,
        3) Complete ongoing clause tails up to a natural break (<= +1.30s) and trim
           orphan next-sentence stub words.
        """
        clamped_st = max(min_allowed_st, float(start_sec))
        clamped_en = min(total_dur, float(end_sec))
        if not words or clamped_en <= clamped_st:
            return (round(clamped_st, 3), round(max(clamped_st + 0.5, clamped_en), 3), fallback_text)

        non_sent_caps = {"I", "I'm", "I've", "I'll", "AI", "AGI", "GPT", "GPT-4", "Meta"}
        w_starts = [float(w.get("start", w.get("start_sec", 0.0))) for w in words]
        i0 = bisect_left(w_starts, max(0.0, clamped_st - 0.10))
        i1 = bisect_right(w_starts, clamped_en + 0.15)

        sel_idx: List[int] = []
        for idx in range(i0, min(i1, len(words))):
            w = words[idx]
            w_st = w_starts[idx]
            w_en = float(w.get("end", w.get("end_sec", w_st + 0.2)))
            if w_st < min_allowed_st:
                continue
            mid = 0.5 * (w_st + w_en)
            if (clamped_st - 0.06 <= mid <= clamped_en + 0.08) or (clamped_st <= w_st <= clamped_en):
                sel_idx.append(idx)

        if not sel_idx:
            return (round(clamped_st, 3), round(max(clamped_st + 0.5, clamped_en), 3), fallback_text)

        first_i = sel_idx[0]
        last_i = sel_idx[-1]

        def _wtxt(idx: int) -> str:
            return str(words[idx].get("word") or words[idx].get("text") or "").strip()

        def _wen(idx: int) -> float:
            ws = w_starts[idx]
            return float(words[idx].get("end", words[idx].get("end_sec", ws + 0.2)))

        # 1. Clean leading sentence start: skip tiny orphan fragment before terminator or pause+Cap;
        # otherwise rewind <= 4 words (<= 1.2s) if immediately inside an ongoing lowercase clause.
        trimmed_front = False
        for k in range(min(4, max(0, last_i - first_i - 3))):
            idx_k = first_i + k
            tk = _wtxt(idx_k)
            nxt_t = _wtxt(idx_k + 1)
            gap_k = w_starts[idx_k + 1] - _wen(idx_k)
            if tk.endswith((".", "!", "?")) or (gap_k >= 0.25 and nxt_t[:1].isupper()):
                first_i = idx_k + 1
                trimmed_front = True
                break

        if not trimmed_front:
            first_t = _wtxt(first_i)
            if first_t and first_t[:1].islower():
                probe = first_i
                steps = 0
                while probe > 0 and steps < 5:
                    prev_i = probe - 1
                    if w_starts[prev_i] < min_allowed_st or w_starts[prev_i] < clamped_st - 1.25:
                        break
                    prev_t = _wtxt(prev_i)
                    gap_p = w_starts[probe] - _wen(prev_i)
                    if prev_t.endswith((".", "!", "?")) or gap_p >= 0.28:
                        break
                    probe = prev_i
                    steps += 1
                    pt = _wtxt(probe)
                    if pt[:1].isupper() and pt not in non_sent_caps:
                        first_i = probe
                        break

        # 2. Complete ongoing clause tail up to terminator, pause >= 0.35s, or capitalized new sentence (<= +1.30s)
        while last_i + 1 < len(words):
            prev_t = _wtxt(last_i)
            if prev_t.endswith((".", "!", "?")):
                break
            nxt_i = last_i + 1
            nxt_st = w_starts[nxt_i]
            prev_en = _wen(last_i)
            if (nxt_st - prev_en) >= 0.35 or nxt_st > clamped_en + 1.30:
                break
            nxt_t = _wtxt(nxt_i)
            if nxt_t[:1].isupper() and nxt_t not in non_sent_caps:
                break
            last_i = nxt_i

        # 3. Trim short orphan next-sentence stub near tail (after terminator or pause+Cap)
        best_cut = -1
        for k in range(last_i - 1, max(first_i + 2, last_i - 7), -1):
            tk = _wtxt(k)
            nxt_t = _wtxt(k + 1)
            gap_k = w_starts[k + 1] - _wen(k)
            if tk.endswith((".", "!", "?")) or (gap_k >= 0.25 and nxt_t[:1].isupper() and nxt_t not in non_sent_caps):
                best_cut = k
                break
        if best_cut > first_i + 2 and (last_i - best_cut) <= 6:
            tail_last = _wtxt(last_i)
            if not tail_last.endswith((".", "!", "?")):
                last_i = best_cut

        # 3B. Avoid ending a shot on a dangling conjunction/preposition/article (e.g. "focus and" -> "focus")
        dangling_tails = {
            "and", "or", "but", "so", "the", "a", "an", "to", "of", "in", "on",
            "with", "for", "from", "at", "by", "as", "if", "when", "that", "that's", "is", "are",
        }
        popped = 0
        while last_i > first_i + 3 and popped < 2:
            lw = _wtxt(last_i)
            if lw.endswith((".", "!", "?")):
                break
            if lw.lower().rstrip(".,!?;:") in dangling_tails:
                last_i -= 1
                popped += 1
            else:
                break

        out_st = max(min_allowed_st, round(w_starts[first_i] - 0.06, 3))
        out_en = min(total_dur, max(out_st + 0.8, round(_wen(last_i) + 0.14, 3)))
        txt = " ".join(_wtxt(i) for i in range(first_i, last_i + 1) if _wtxt(i)).strip()
        return (out_st, out_en, txt or fallback_text)

    def plan_hype_cuts_with_rubiks(
        self,
        words: List[Dict[str, Any]],
        dsp_analysis: Dict[str, Any],
        speaker_turns: List[Dict[str, Any]],
        target_clips: int,
        layout_mode: str,
        visual_cues: Optional[List[Dict[str, Any]]] = None,
        scene_cuts: Optional[List[float]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Runs AI Semantic Story Curation + SanjiRubiksMontageEngine (Combinatorial Solver)
        to assemble context-complete, forward-chronological podcast edits.
        """
        total_dur = float(dsp_analysis.get("duration_sec") or (words[-1]["end"] if words else 60.0))
        target_min, target_max = self._effective_duration_range(total_dur)
        self.montage_engine.target_duration_range = (target_min, target_max)
        self.montage_engine.max_arc_span_sec = max(80.0, target_max + 30.0)
        eff_target = (min(12, max(6, int(total_dur // 900))) if total_dur > 1800.0 else 6) if target_clips <= 0 else target_clips
        sorted_cuts = sorted(float(c) for c in (scene_cuts or []))

        sentences = self._group_words_into_sentences(words)
        dsp_frames = dsp_analysis.get("frames", [])

        # 1. Try AI Semantic Story Curator first (guarantees 100% coherent context per clip + Groq failover)
        ai_candidates = self._curate_coherent_story_arcs_with_ai(
            sentences, dsp_frames, speaker_turns, total_dur, eff_target,
            visual_cues=visual_cues, scene_cuts=sorted_cuts,
        )

        # 2. Run locality-constrained SanjiRubiksMontageEngine as candidate pool / fallback
        hooks, buildups, climaxes, outros = self.extract_editorial_tiles(words, dsp_analysis, speaker_turns)
        rubiks_candidates = self.montage_engine.solve_option1_forward_flow(hooks, buildups, climaxes, outros)

        if rubiks_candidates:
            print(f"  [*] SanjiRubiksMontageEngine solved {len(rubiks_candidates)} coherent local Hype Cut candidates.")

        combined_pool = ai_candidates + rubiks_candidates
        if not combined_pool:
            print("  [i] Rubiks combinatorial solver found 0 coherent candidates; falling back to sentence selector.")
            return []

        selected_candidates = self.montage_engine.select_diverse_combinations(combined_pool, target_clips=eff_target)

        planned_clips: List[Dict[str, Any]] = []
        for idx, cand in enumerate(selected_candidates, 1):
            shots = []
            curr_asm_t = 0.0
            impact_asm_t = cand.beat_sync_offset_sec
            prev_shot_end = 0.0

            for t_idx, tile in enumerate(cand.tiles):
                s_st, s_en, aligned_txt = self._align_sanji_shot_strict(
                    words,
                    tile.start_sec,
                    tile.end_sec,
                    min_allowed_st=prev_shot_end,
                    total_dur=total_dur,
                    fallback_text=tile.transcript,
                )
                snapped_st = self._snap_boundary_fast(s_st, 0.30, sorted_cuts, total_dur)
                if snapped_st >= prev_shot_end and s_en - snapped_st >= 1.2:
                    s_st = snapped_st
                snapped_en = self._snap_boundary_fast(s_en, 0.30, sorted_cuts, total_dur)
                if snapped_en - s_st >= 1.2:
                    s_en = min(total_dur, snapped_en)
                dur = round(s_en - s_st, 3)
                if dur < 1.0:
                    s_st = max(prev_shot_end, tile.start_sec)
                    s_en = max(s_st + 1.0, tile.end_sec)
                    dur = round(s_en - s_st, 3)
                    aligned_txt = tile.transcript

                shot_entry = {
                    "shot_id": f"{t_idx+1:02d}_{tile.role.lower()}",
                    "role": tile.role,
                    "theme_color": tile.theme_color,
                    "start_sec": round(s_st, 3),
                    "end_sec": round(s_en, 3),
                    "duration": dur,
                    "speaker": tile.speaker,
                    "vocal_db": round(float(tile.vocal_db), 2),
                    "text": aligned_txt,
                    "asm_start": round(curr_asm_t, 3),
                    "asm_end": round(curr_asm_t + dur, 3),
                }
                if tile.role == "CLIMAX":
                    impact_asm_t = curr_asm_t + min(dur * 0.8, max(0.5, dur * 0.45))
                shots.append(shot_entry)
                curr_asm_t += dur
                prev_shot_end = s_en + 0.02

            total_asm_dur = round(curr_asm_t, 3)
            if total_asm_dur < 10.0:
                continue
            all_text_tokens = [{"text": w} for s in shots for w in s["text"].split()]
            kw = list(self.keyword_detector.detect(all_text_tokens, max_keywords=6))

            clip_entry = {
                "clip_id": len(planned_clips) + 1,
                "candidate_id": cand.id,
                "title": cand.title,
                "theme_storyline": cand.theme_storyline,
                "recipe_type": cand.recipe_type,
                "edit_type": "hype_cut",
                "shots": shots,
                "snapped_start": shots[0]["start_sec"],
                "snapped_end": shots[-1]["end_sec"],
                "duration_sec": total_asm_dur,
                "layout_mode": layout_mode,
                "split_layout": self.split_layout,
                "peak_impact_time": round(impact_asm_t, 2),
                "peak_pause_time": None,
                "music_mode": "drop_aligned",
                "song_mood_query": "",
                "pre_drop_vacuum_sec": 0.35,
                "curated_track_path": None,
                "curated_track_meta": None,
                "curated_music": None,
                "highlight_keywords": kw,
                "transcript_preview": shots[-1]["text"][-120:] if shots else cand.gold_subtitle_keyphrase,
            }
            planned_clips.append(clip_entry)

        return planned_clips

    def _call_gemini_json(self, prompt: str, timeout_sec: float = 20.0) -> Optional[Dict[str, Any]]:
        """
        Invokes Gemini with bounded HTTP timeout and instant model failover
        (e.g. configured model -> gemini-2.5-flash -> gemini-2.0-flash) so transient
        503 UNAVAILABLE spikes never stall the pipeline for minutes.
        """
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return None
        try:
            import google.genai as genai
            from google.genai import types as genai_types
        except Exception:
            return None

        primary = os.getenv("GEMINI_MODEL_NAME", "gemini-3.5-flash")
        model_chain: List[str] = []
        raw_order = (
            self._preferred_gemini_model,
            "gemini-flash-latest",
            "gemini-3.5-flash-lite",
            primary,
            "gemini-2.5-flash",
        )
        for m_name in raw_order:
            if m_name and m_name not in model_chain and m_name not in self._failed_gemini_models:
                model_chain.append(m_name)
        if not model_chain:
            model_chain = ["gemini-flash-latest", "gemini-3.5-flash-lite"]

        eff_timeout = min(float(timeout_sec), 14.0)
        try:
            client = genai.Client(
                api_key=api_key,
                http_options=genai_types.HttpOptions(timeout=int(eff_timeout * 1000)),
            )
        except Exception:
            client = genai.Client(api_key=api_key)

        for model_name in model_chain:
            try:
                res = client.models.generate_content(model=model_name, contents=prompt)
                raw_text = (res.text or "").strip()
                if not raw_text:
                    continue
                m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_text, re.DOTALL)
                clean_json = m.group(1) if m else raw_text
                parsed = json.loads(clean_json)
                if isinstance(parsed, dict):
                    self._preferred_gemini_model = model_name
                    return parsed
            except Exception as exc:
                err_str = str(exc)
                self._failed_gemini_models.add(model_name)
                print(f"  [WARN] Gemini ({model_name}) failed: {err_str[:160]} — trying next model...")
                continue
        return None

    def build_rubiks_combination_dataset4_prompt(
        self,
        clip_entry: Dict[str, Any],
        active_track: Optional[AudioCandidateTrack] = None,
        episode_macro_synopsis: str = "",
    ) -> str:
        """
        Builds the Post-Rubik's Per-Combination 4-Dataset Prompt.
        Called AFTER SanjiRubiksMontageEngine creates a specific multi-shot combination so the AI
        sees the combination's ALREADY-ASSEMBLED timeline (0.0s -> duration_sec) and curates
        Dataset 4 music placement specifically for THIS edit.
        """
        shots = clip_entry.get("shots", [])
        asm_ctx = SanjiRubiksMontageEngine.build_assembled_combination_context(shots)
        total_dur = float(clip_entry.get("duration_sec") or asm_ctx["total_duration_sec"] or 25.0)
        climax_win = asm_ctx.get("climax_window") or {}

        # Dataset 1: Episode Macro Thesis + Combination Storyline
        macro_block = f"Episode Macro Context:\n{episode_macro_synopsis[:600]}\n\n" if episode_macro_synopsis else ""
        d1_macro = (
            f"{macro_block}"
            f"Clip #{clip_entry.get('clip_id', 1)}: \"{clip_entry.get('title', 'Podcast Hype Cut')}\"\n"
            f"Storyline Arc: {clip_entry.get('theme_storyline', 'PODCAST_HYPE_PAYOFF')} ({clip_entry.get('recipe_type', '4_STAGE')})\n"
            f"Assembled Duration: {total_dur:.2f}s across {len(shots)} cuts\n"
            f"Combination Transcript Summary:\n{asm_ctx['combined_text'][:1200]}"
        )

        # Dataset 2: Combination Speaker Dynamics
        spk_durs = asm_ctx.get("speaker_durations") or {}
        spk_total = sum(spk_durs.values()) or 1.0
        spk_lines = [
            f"- {spk}: {dur:.1f}s ({(dur / spk_total) * 100.0:.0f}% of assembled clip)"
            for spk, dur in sorted(spk_durs.items(), key=lambda x: x[1], reverse=True)
        ]
        d2_dynamics = "\n".join(spk_lines) if spk_lines else "- Primary speaker voice"

        # Dataset 3: Assembled Micro Telemetry & Acoustic Emphasis
        d3_telemetry = asm_ctx["assembled_transcript_lines"] or "[00.00s - 10.00s | CLIMAX | TALK]"

        # Dataset 4: Curated Music Track Anatomy & Assembled Contextual Placement
        track_anatomy = ""
        if active_track is not None:
            track_anatomy = (
                f"- Selected Track: \"{active_track.name}\" ({active_track.genre})\n"
                f"- BPM: {active_track.bpm:.1f} | Measured Energy Climax Peak: {active_track.drop_second:.2f}s | Full Duration: {active_track.full_duration_sec:.1f}s\n"
            )
        climax_hint = ""
        if climax_win:
            climax_hint = (
                f"- Rubik's Climax Shot Window (Assembled Timeline): {climax_win['asm_start']:.2f}s -> {climax_win['asm_end']:.2f}s "
                f"(default anchor={climax_win['default_impact_sec']:.2f}s)\n"
            )

        d4_music = (
            f"{track_anatomy}"
            f"{climax_hint}"
            f"CONTEXTUAL MUSIC PLACEMENT DIRECTIVE (POST-RUBIK'S ASSEMBLED TIMELINE):\n"
            f"1. All timestamps above are ALREADY on the final assembled video timeline (0.00s to {total_dur:.2f}s).\n"
            f"2. Choose 'music_mode': 'drop_aligned' if the Climax shot delivers a sharp revelation/punchline, or 'ducked_continuous' for smooth reflective commentary.\n"
            f"3. Set 'music_climax_timestamp_sec' to the EXACT second inside 0.00s..{total_dur:.2f}s where the spoken punchline lands so the beat drops on that exact phrase (NOT blind math).\n"
            f"4. Set 'pre_drop_vacuum_sec' (0.20 to 0.40) for the dramatic silence breath right before the punchline.\n"
        )

        schema_hint = (
            '{\n'
            '  "music_mode": "drop_aligned",\n'
            '  "music_climax_timestamp_sec": 13.5,\n'
            '  "climax_dialogue_phrase": "Exact spoken punchline phrase",\n'
            '  "music_start_offset_sec": 0.0,\n'
            '  "pre_drop_vacuum_sec": 0.35,\n'
            '  "placement_rationale": "1-2 sentences explaining why this placement fits this specific combination."\n'
            '}'
        )

        return (
            f"You are the Executive Audio & Music Director for Thousand Sunny (Sanji Engine).\n"
            f"Rubik's Cube has ALREADY assembled this multi-shot combination. Your job is Dataset 4: finalize the exact contextual music placement on this assembled timeline.\n\n"
            f"=== DATASET 1: COMBINATION MACRO CONTEXT & STORYLINE ===\n{d1_macro}\n\n"
            f"=== DATASET 2: COMBINATION SPEAKER DYNAMICS ===\n{d2_dynamics}\n\n"
            f"=== DATASET 3: VERIFIED MICRO TELEMETRY & ACOUSTIC EMPHASIS (ASSEMBLED TIMELINE) ===\n{d3_telemetry}\n\n"
            f"=== DATASET 4: CURATED MUSIC TRACK ANATOMY ===\n{d4_music}\n"
            f"Respond ONLY with a valid JSON object matching:\n{schema_hint}\n"
        )

    def direct_music_for_rubiks_clip(
        self,
        clip_entry: Dict[str, Any],
        used_track_paths: Optional[set] = None,
        episode_macro_synopsis: str = "",
    ) -> Dict[str, Any]:
        """
        Stage 2B (POST-RUBIK'S DATASET 4):
        Runs AFTER SanjiRubiksMontageEngine produces a combination:
        1. Scouts/selects a unique mood-matched song tailored specifically to THIS combination's transcript & storyline.
        2. Feeds the downloaded track anatomy (Dataset 4) + this combination's ALREADY-ASSEMBLED timeline
           to the AI Director to choose exact contextual drop timing & pre-drop silence vacuum.
        3. Binds the curated track & placement directly onto clip_entry so every Rubik's edit gets its own soundtrack.
        """
        idx = int(clip_entry.get("clip_id", 1))
        shots = clip_entry.get("shots", [])
        asm_ctx = SanjiRubiksMontageEngine.build_assembled_combination_context(shots)
        clip_dur = max(2.0, float(clip_entry.get("duration_sec") or asm_ctx["total_duration_sec"] or 20.0))

        print(f"\n[STAGE 2B - DATASET 4 POST-RUBIK'S] PER-COMBINATION MUSIC CURATION - CLIP {idx} ({clip_entry.get('title')})")

        # 1. Scout a dedicated song specifically for THIS Rubik's combination
        clip_track: Optional[AudioCandidateTrack] = None
        if (self.auto_song or self.bgm_path or self.song_query) and not (self.sfx_mode and not self.bgm_path and not self.song_query):
            combo_topic = (
                f"Clip Storyline: {clip_entry.get('theme_storyline', 'PODCAST_HYPE_PAYOFF')}\n"
                f"Clip Shots Transcript:\n{asm_ctx['combined_text'][:1200]}"
            )
            clip_track = self.scout_song_with_ai(
                combo_topic,
                scene_emotion=str(clip_entry.get("theme_storyline") or "focused_podcast").lower(),
                custom_query=self.song_query,
                avoid_paths=used_track_paths,
            )

        if clip_track is not None:
            self._clip_tracks[idx] = clip_track
            if self.active_track is None:
                self.active_track = clip_track
            if used_track_paths is not None and not (self.bgm_path and self.bgm_path.exists()):
                try:
                    used_track_paths.add(str(Path(clip_track.file_path).resolve()))
                except Exception:
                    used_track_paths.add(str(clip_track.file_path))

            clip_entry["curated_track_path"] = str(clip_track.file_path)
            clip_entry["curated_track_meta"] = {
                "name": clip_track.name,
                "genre": clip_track.genre,
                "bpm": float(clip_track.bpm),
                "drop_second": float(clip_track.drop_second),
                "full_duration_sec": float(clip_track.full_duration_sec),
                "emotional_tags": list(clip_track.emotional_tags or []),
            }
            clip_entry["song_mood_query"] = str(clip_track.name)

        # 2. Dataset 4 Contextual Placement directly on this combination's assembled timeline
        placement_prompt = self.build_rubiks_combination_dataset4_prompt(
            clip_entry,
            active_track=clip_track,
            episode_macro_synopsis=episode_macro_synopsis,
        )
        placement_data: Optional[Dict[str, Any]] = None

        if shots:
            placement_data = self._call_gemini_json(placement_prompt, timeout_sec=20.0)

        if placement_data is None and shots:
            try:
                from thousand_sunny.utils.llm_router import call_llm_with_fallback

                raw = call_llm_with_fallback(
                    [{"role": "user", "content": placement_prompt}],
                    temperature=0.2,
                    max_tokens=500,
                    timeout=15.0,
                )
                m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
                clean_json = m.group(1) if m else raw.strip()
                parsed = json.loads(clean_json)
                if isinstance(parsed, dict):
                    placement_data = parsed
            except Exception:
                placement_data = None

        # 3. Apply validated contextual placement (or clean Rubik's climax fallback)
        default_impact = float(clip_entry.get("peak_impact_time") or (clip_dur * 0.55))
        if placement_data:
            raw_mode = str(placement_data.get("music_mode") or clip_entry.get("music_mode") or "drop_aligned")
            resolved_mode = raw_mode if raw_mode in ("drop_aligned", "ducked_continuous") else "drop_aligned"
            raw_impact = placement_data.get("music_climax_timestamp_sec")
            if raw_impact is not None:
                try:
                    clamped_impact = min(max(1.0, float(raw_impact)), max(1.5, clip_dur - 0.5))
                except Exception:
                    clamped_impact = default_impact
            else:
                clamped_impact = default_impact
            try:
                vac_sec = min(0.45, max(0.18, float(placement_data.get("pre_drop_vacuum_sec") or 0.35)))
            except Exception:
                vac_sec = 0.35

            clip_entry["music_mode"] = resolved_mode
            clip_entry["peak_impact_time"] = round(clamped_impact, 2)
            clip_entry["pre_drop_vacuum_sec"] = round(vac_sec, 2)
            clip_entry["music_placement_rationale"] = str(placement_data.get("placement_rationale") or "")
            clip_entry["curated_music"] = {
                "track_name": clip_track.name if clip_track else clip_entry.get("song_mood_query", ""),
                "track_path": str(clip_track.file_path) if clip_track else None,
                "genre": clip_track.genre if clip_track else "PODCAST_BED",
                "bpm": float(clip_track.bpm) if clip_track else 95.0,
                "track_drop_second": float(clip_track.drop_second) if clip_track else 16.0,
                "music_mode": resolved_mode,
                "music_climax_timestamp_sec": round(clamped_impact, 2),
                "climax_dialogue_phrase": str(placement_data.get("climax_dialogue_phrase") or ""),
                "pre_drop_vacuum_sec": round(vac_sec, 2),
                "placement_rationale": str(placement_data.get("placement_rationale") or ""),
                "placement_stage": "post_rubiks_assembled",
            }
        else:
            clip_entry["curated_music"] = {
                "track_name": clip_track.name if clip_track else clip_entry.get("song_mood_query", "cinematic ambient beat"),
                "track_path": str(clip_track.file_path) if clip_track else None,
                "genre": clip_track.genre if clip_track else "PODCAST_BED",
                "bpm": float(clip_track.bpm) if clip_track else 95.0,
                "track_drop_second": float(clip_track.drop_second) if clip_track else 16.0,
                "music_mode": str(clip_entry.get("music_mode") or "drop_aligned"),
                "music_climax_timestamp_sec": round(default_impact, 2),
                "pre_drop_vacuum_sec": float(clip_entry.get("pre_drop_vacuum_sec") or 0.35),
                "placement_rationale": "Rubik's assembled climax anchor fallback.",
                "placement_stage": "post_rubiks_assembled",
            }

        track_label = clip_track.name if clip_track else "No BGM"
        print(
            f"  ✅ Clip {idx} Dataset 4 Bound: track='{track_label}' | mode={clip_entry['music_mode']} "
            f"| assembled_drop={clip_entry['peak_impact_time']:.2f}s | vacuum={clip_entry['pre_drop_vacuum_sec']:.2f}s"
        )
        return clip_entry

    def _build_macro_topic_synopsis(self, sentences: List[Dict[str, Any]]) -> str:
        """
        Dataset 1: Builds the Macro Topic Context & Core Thesis from the complete conversation.
        """
        full_text = " ".join(s["text"] for s in sentences)
        preview = full_text[:1200].strip()
        lines = [
            f"Source Video: {self.video_path.name}",
            f"Local Transcript Topic Context:\n{preview}",
            "Narrative Scope: High-retention analysis of the central thesis, debated claims, and breakthrough takeaways.",
        ]
        return "\n".join(lines)

    def _analyze_speaker_dynamics(
        self,
        speaker_turns: Any,
        sentences: List[Dict[str, Any]],
    ) -> str:
        """
        Dataset 2: Analyzes Speaker Dynamics & Interaction Tension (Host vs Guest, Q&A flow, speaking share).
        """
        raw_turns = speaker_turns.get("speaker_turns", speaker_turns) if isinstance(speaker_turns, dict) else speaker_turns
        spk_times: Dict[str, float] = {}
        total_time = 0.0
        for t in (raw_turns or []):
            if not isinstance(t, dict):
                continue
            dur = max(0.0, float(t.get("end", 0.0)) - float(t.get("start", 0.0)))
            spk = str(t.get("speaker", "SPEAKER_00"))
            spk_times[spk] = spk_times.get(spk, 0.0) + dur
            total_time += dur

        stats_lines = []
        for spk, d in sorted(spk_times.items(), key=lambda x: x[1], reverse=True):
            pct = (d / total_time * 100.0) if total_time > 0 else 0.0
            stats_lines.append(f"- {spk}: {d:.1f}s ({pct:.0f}% speaking share)")

        q_spk: Dict[str, int] = {}
        fast_spk = self._build_speaker_lookup(speaker_turns)
        for s in sentences:
            if "?" in s.get("text", ""):
                spk = s.get("speaker") or fast_spk(speaker_turns, s["start"], s["end"])
                q_spk[spk] = q_spk.get(spk, 0) + 1

        interviewer_hint = ""
        if q_spk:
            top_q_spk = max(q_spk.items(), key=lambda x: x[1])[0]
            interviewer_hint = f"\n- Inferred Host / Interviewer: {top_q_spk} (posed {q_spk[top_q_spk]} questions)"

        dynamics = (
            "Speaker Share & Distribution:\n"
            + ("\n".join(stats_lines) if stats_lines else "- Single primary speaker detected.")
            + interviewer_hint
            + "\n- Interaction Tension: Question-to-answer escalation, conversational turns, and breakthrough revelation moments."
        )
        return dynamics

    def build_local_director_prompt(
        self,
        words: List[Dict[str, Any]],
        dsp_analysis: Dict[str, Any],
        speaker_turns: List[Dict[str, Any]],
        target_clips: Optional[int] = None,
        active_track: Optional[AudioCandidateTrack] = None,
        visual_cues: Optional[List[Dict[str, Any]]] = None,
        scene_cuts: Optional[List[float]] = None,
    ) -> str:
        """
        Builds the 4-Dataset Director Prompt (matching Luffy architecture for Podcasts):
        - Dataset 1: Macro Topic Context & Core Thesis
        - Dataset 2: Speaker Dynamics & Interaction Tension
        - Dataset 3: Verified Micro Telemetry & Acoustic/Visual Emphasis (compressed safely for 1-6h VODs)
        - Dataset 4: AI Music Curation & Contextual Placement Directive (Contextual Placement, NOT blind math)
        """
        raw_tc = self.num_clips if target_clips is None else target_clips
        n_clips = 5 if raw_tc <= 0 else raw_tc
        dsp_frames = dsp_analysis.get("frames", [])
        sentences = self._group_words_into_sentences(words)

        # Dataset 1: Macro Topic Context
        d1_macro = self._build_macro_topic_synopsis(sentences)

        # Dataset 2: Speaker Dynamics
        d2_dynamics = self._analyze_speaker_dynamics(speaker_turns, sentences)

        fast_vdb = self._build_vdb_lookup(dsp_frames)
        fast_spk = self._build_speaker_lookup(speaker_turns)
        # Dataset 3: Full Transcribe with Vocal Sound Decibels & Energy Tags (compressed above 220 lines)
        if len(sentences) > 220:
            d3_lines = SanjiPodcastTranscriptCompressor.select_salient_lines(
                sentences=sentences,
                dsp_frames=dsp_frames,
                speaker_turns=speaker_turns,
                scene_cuts=scene_cuts,
                visual_cues=visual_cues,
                avg_vocal_fn=fast_vdb,
                speaker_fn=fast_spk,
                max_lines=220,
                total_dur=float(dsp_analysis.get("duration_sec") or 0.0),
            )
        else:
            d3_lines = []
            for s in sentences:
                vdb = fast_vdb(dsp_frames, s["start"], s["end"])
                spk = fast_spk(speaker_turns, s["start"], s["end"])
                tag = "PEAK_EMPHASIS" if vdb > -21.0 else ("WHISPER_CALM" if vdb < -26.0 else "TALK")
                d3_lines.append(
                    f"[{s['start']:.2f}s - {s['end']:.2f}s | {spk} | vocal={vdb:.1f}dB | {tag}] {s['text']}"
                )
        d3_telemetry = "\n".join(d3_lines)

        # Dataset 4: Music Anatomy & Contextual Placement Directive
        current_music_note = ""
        if active_track:
            current_music_note = (
                f"- Pre-Loaded Track Reference: \"{active_track.name}\" ({active_track.genre})\n"
                f"- Measured Energy Climax Peak: {active_track.drop_second:.2f}s | BPM: {active_track.bpm:.1f}\n"
            )

        d4_music_directive = (
            f"{current_music_note}"
            f"AI MUSIC CURATION & CONTEXTUAL PLACEMENT INSTRUCTION:\n"
            f"1. CONTEXTUAL SONG SELECTION:\n"
            f"   Analyze the conversational tone, energy, and topic of each clip. Choose the single best instrumental "
            f"background soundtrack style (must end with 'instrumental no vocals', e.g. 'futuristic ambient synth tech pulse instrumental no vocals').\n"
            f"2. CONTEXT-DRIVEN PLACEMENT (NOT BLIND MATH):\n"
            f"   Use the exact dialogue context to place the music:\n"
            f"   - 'music_mode': Set 'drop_aligned' if the clip builds to a high-stakes punchline, surprising statistic, or philosophical revelation. "
            f"Set 'ducked_continuous' for steady explanatory dialogue.\n"
            f"   - 'music_climax_timestamp_sec': The exact contextual second in the dialogue where the punchline or revelation lands (where music hits maximum impact).\n"
            f"   - 'music_start_offset_sec': Where music enters in the clip (e.g. 0.0s for immediate subtle intro, or delayed until after question).\n"
            f"   - 'pre_drop_vacuum_sec': Digital silence vacuum (0.20s to 0.40s) immediately before the punchline word to build dramatic tension.\n"
            f"   - 'placement_rationale': Contextual justification explaining why this music style and placement elevates the spoken thought.\n"
        )

        schema_hint = (
            '{\n'
            '  "clips": [\n'
            '    {\n'
            '      "clip_id": 1,\n'
            '      "title": "Short Punchy Hook Title",\n'
            '      "raw_start": 10.0,\n'
            '      "raw_end": 55.0,\n'
            '      "curated_music": {\n'
            '        "song_mood_query": "futuristic ambient synth tech pulse instrumental no vocals",\n'
            '        "genre": "Ambient Tech Synth",\n'
            '        "target_bpm": 95.0,\n'
            '        "music_mode": "drop_aligned",\n'
            '        "music_climax_timestamp_sec": 42.5,\n'
            '        "climax_dialogue_phrase": "Exact spoken phrase where music drops",\n'
            '        "music_start_offset_sec": 0.0,\n'
            '        "pre_drop_vacuum_sec": 0.35,\n'
            '        "placement_rationale": "Music builds anticipation during setup, silences before reveal, and drops on punchline."\n'
            '      },\n'
            '      "highlight_keywords": ["90%", "PRICING", "REVENUE"]\n'
            '    }\n'
            '  ]\n'
            '}'
        )

        total_dur = float(dsp_analysis.get("duration_sec") or (words[-1]["end"] if words else self.max_duration))
        eff_min, eff_max = self._effective_duration_range(total_dur)
        prompt = f"""You are the Executive Podcast & Educational Content Director for Thousand Sunny (Sanji Engine).
Your goal is to extract the top {n_clips} high-retention, narrative-driven clips (each {eff_min:.0f}s to {eff_max:.0f}s) from this podcast and curate their musical scoring.

=== DATASET 1: MACRO TOPIC CONTEXT & CORE THESIS ===
{d1_macro}

=== DATASET 2: SPEAKER DYNAMICS & INTERACTION TENSION ===
{d2_dynamics}

=== DATASET 3: VERIFIED MICRO TELEMETRY & ACOUSTIC EMPHASIS ===
{d3_telemetry}

=== DATASET 4: CURATED MUSIC TRACK ANATOMY ===
{d4_music_directive}

DIRECTORIAL CONSTRAINTS & REQUIREMENTS:
1. COMPLETE SPOKEN CLAUSES: Never cut mid-sentence or mid-syllable. Capture the complete spoken thought.
2. STRICT ANTI-FODDER RULE: Eliminate conversational filler and mundane chitchat. Focus on concrete takeaways, surprising statistics, or strong emotional perspectives.
3. CONTEXTUAL MUSIC PLACEMENT: Do NOT place music by blind math. Place the music transition, silence vacuum, and climax drop directly on the spoken revelation phrase based on the conversational context.

Respond ONLY with a valid JSON object matching:
{schema_hint}
"""
        return prompt

    def _fallback_select_clips(
        self,
        words: List[Dict[str, Any]],
        dsp_analysis: Dict[str, Any],
        total_dur: float,
    ) -> List[Dict[str, Any]]:
        """Deterministic vocal-emphasis + sentence selector when LLM calls are offline."""
        sentences = self._group_words_into_sentences(words)
        dsp_frames = dsp_analysis.get("frames", [])
        dur = max(10.0, total_dur or dsp_analysis.get("duration_sec", 60.0))
        eff_min, eff_max = self._effective_duration_range(dur)

        target_n = 3 if self.num_clips <= 0 else self.num_clips
        if not sentences:
            clip_len = min(eff_max, max(10.0, min(eff_min, dur / max(1, target_n))))
            out = []
            for idx in range(target_n):
                st = round(min(max(0.0, dur - clip_len), idx * (dur / target_n)), 2)
                et = round(min(dur, st + clip_len), 2)
                out.append({
                    "clip_id": idx + 1,
                    "title": f"{self.video_path.stem} Takeaway #{idx + 1}",
                    "raw_start": st,
                    "raw_end": et,
                    "peak_impact_time": round((st + et) * 0.65, 2),
                    "song_mood_query": "chill lofi beats instrumental no vocals",
                    "highlight_keywords": [],
                })
            return out

        fast_vdb = self._build_vdb_lookup(dsp_frames)
        scored = []
        for i, s in enumerate(sentences):
            vdb = fast_vdb(dsp_frames, s["start"], s["end"])
            has_num = 1.0 if re.search(r"\d+|%|\$", s["text"]) else 0.0
            scored.append((vdb + has_num * 4.0, i, s))
        scored.sort(key=lambda item: item[0], reverse=True)

        chosen = []
        half_pad = max(15.0, eff_min * 0.45)
        for _, _, peak_s in scored:
            if len(chosen) >= target_n:
                break
            st = max(0.0, peak_s["start"] - half_pad)
            et = min(dur, max(st + eff_min, peak_s["end"] + half_pad))
            if et - st > eff_max:
                et = st + eff_max
            if any(not (et <= c["raw_start"] + 5.0 or st >= c["raw_end"] - 5.0) for c in chosen):
                continue
            kw = list(self.keyword_detector.detect([{"text": w} for w in peak_s["text"].split()], max_keywords=4))
            chosen.append({
                "clip_id": len(chosen) + 1,
                "title": " ".join(peak_s["text"].split()[:6]) or f"Takeaway #{len(chosen) + 1}",
                "raw_start": round(st, 2),
                "raw_end": round(et, 2),
                "peak_impact_time": round((peak_s["start"] + peak_s["end"]) / 2.0, 2),
                "song_mood_query": "minimalist dark ambient beat no vocals",
                "highlight_keywords": kw,
            })

        if not chosen:
            chosen.append({
                "clip_id": 1,
                "title": "Top Podcast Insight",
                "raw_start": 0.0,
                "raw_end": round(min(60.0, dur), 2),
                "peak_impact_time": round(min(35.0, dur * 0.6), 2),
                "song_mood_query": "minimalist dark ambient beat no vocals",
                "highlight_keywords": [],
            })
        return chosen

    def _write_queue_manifest(self, all_clips: List[Dict[str, Any]], render_count: int) -> None:
        if len(all_clips) <= render_count:
            return
        self.output_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = self.output_dir / "queued_clips_manifest.json"
        payload = {
            "source_video": str(self._source_url or self.video_path),
            "edit_mode": self.edit_mode,
            "aspect_ratio": self.aspect_ratio,
            "split_screen": self.split_screen,
            "split_layout": self.split_layout,
            "caption_style": self.caption_style,
            "caption_engine": self.caption_engine,
            "sfx_mode": self.sfx_mode,
            "whop_mode": self.whop_mode,
            "overlay_badge": self.overlay_badge,
            "max_iterations": self.max_iterations,
            "min_score": self.min_score,
            "self_review": self.self_review,
            "post_assembly_asr": self.post_assembly_asr,
            "total_discovered": len(all_clips),
            "render_now_count": render_count,
            "queued_count": len(all_clips) - render_count,
            "render_now": [
                {
                    "clip_id": c.get("clip_id"),
                    "title": c.get("title"),
                    "recipe_type": c.get("recipe_type"),
                    "duration_sec": c.get("duration_sec"),
                    "snapped_start": c.get("snapped_start"),
                    "snapped_end": c.get("snapped_end"),
                    "status": "RENDER_NOW",
                }
                for c in all_clips[:render_count]
            ],
            "queued_for_later": [
                {
                    "clip_id": c.get("clip_id"),
                    "title": c.get("title"),
                    "theme_storyline": c.get("theme_storyline"),
                    "recipe_type": c.get("recipe_type"),
                    "edit_type": c.get("edit_type"),
                    "layout_mode": c.get("layout_mode", "podcast_1x1"),
                    "split_layout": c.get("split_layout", self.split_layout),
                    "music_mode": c.get("music_mode", "ducked_continuous"),
                    "peak_impact_time": c.get("peak_impact_time"),
                    "peak_pause_time": c.get("peak_pause_time"),
                    "song_mood_query": c.get("song_mood_query"),
                    "pre_drop_vacuum_sec": c.get("pre_drop_vacuum_sec", 0.35),
                    "curated_music": c.get("curated_music"),
                    "duration_sec": c.get("duration_sec"),
                    "snapped_start": c.get("snapped_start"),
                    "snapped_end": c.get("snapped_end"),
                    "shots": c.get("shots", []),
                    "highlight_keywords": c.get("highlight_keywords", []),
                    "transcript_preview": c.get("transcript_preview", ""),
                    "status": "QUEUED_FOR_LATER",
                }
                for c in all_clips[render_count:]
            ],
        }
        try:
            manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            print(f"  [QUEUE] Queued {len(all_clips) - render_count} discovered clip(s) for later -> {manifest_path}")
        except Exception as exc:
            print(f"  [WARN] Failed writing queue manifest: {exc}")

    def plan_with_ai_director(self, telemetry: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Stage 2: Builds local-only AI director payload, snaps boundaries via BoundarySniper,
        and tags each clip with layout_mode, music_mode, and takeaway keywords.
        """
        print("\n" + "=" * 80)
        print("[STAGE 2] LOCAL-ONLY AI DIRECTING & BOUNDARY SNIPING (SANJI)")
        print("=" * 80)

        stem = self.video_path.stem
        camp_tag = "_campaign" if self.whop_mode else ""
        dur_tag = f"_{int(round(self.min_duration))}-{int(round(self.max_duration))}"
        plan_cache = self.work_dir / f"{stem}_{self.edit_mode}{camp_tag}{dur_tag}_clip_plan.json"
        if self.use_cache and plan_cache.exists():
            try:
                cached = json.loads(plan_cache.read_text(encoding="utf-8"))
                if isinstance(cached, list) and len(cached) >= 1:
                    is_rubiks_plan = any(c.get("edit_type") == "hype_cut" and c.get("shots") for c in cached)
                    if (self.edit_mode == "rubiks" and is_rubiks_plan) or (self.edit_mode == "continuous" and not is_rubiks_plan):
                        print(f"  [+] Loaded cached AI clip plan ({len(cached)} clips, mode={self.edit_mode})")
                        # Respect explicit CLI layout overrides
                        for c in cached:
                            if self.split_screen == "force":
                                c["layout_mode"] = "split_screen"
                                c["split_layout"] = self.split_layout
                            elif self.split_screen == "off":
                                c["layout_mode"] = "podcast_1x1"
                            elif "split_layout" in c:
                                c["split_layout"] = self.split_layout
                        active_pool = cached if self.num_clips == 0 else cached[: self.num_clips]
                        r_count = len(active_pool) if self.render_limit <= 0 else min(len(active_pool), self.render_limit)
                        target_slice = active_pool[:r_count]
                        if self.edit_mode == "rubiks":
                            missing_music = [c for c in target_slice if not c.get("curated_music")]
                            if missing_music:
                                sentences_macro = self._group_words_into_sentences(telemetry.get("words") or [])
                                episode_macro_synopsis = self._build_macro_topic_synopsis(sentences_macro)
                                used_paths = {str((c.get("curated_music") or {}).get("track_path")) for c in cached if (c.get("curated_music") or {}).get("track_path")}
                                for c in missing_music:
                                    self.direct_music_for_rubiks_clip(
                                        c, used_track_paths=used_paths, episode_macro_synopsis=episode_macro_synopsis
                                    )
                                try:
                                    plan_cache.write_text(json.dumps(cached, indent=2), encoding="utf-8")
                                except Exception:
                                    pass
                        self._write_queue_manifest(active_pool, r_count)
                        return target_slice
            except Exception:
                pass

        words = telemetry["words"]
        dsp_analysis = telemetry["dsp_analysis"]
        speaker_turns = telemetry["speaker_turns"]
        silence_gaps = telemetry["silence_gaps"]
        tracking_frames = telemetry["tracking_data"].get("data", [])
        visual_cues = telemetry.get("visual_cues") or []
        scene_cuts = telemetry.get("scene_cuts") or []
        sorted_cuts = sorted(float(c) for c in scene_cuts)
        vinfo = telemetry["video_info"]
        total_dur = float(vinfo.get("duration") or dsp_analysis.get("duration_sec") or 60.0)

        layout_mode, corner_info = self.resolve_layout_mode(
            tracking_frames, src_w=int(vinfo.get("width", 1920)), src_h=int(vinfo.get("height", 1080))
        )
        print(f"  [*] Hybrid Framing Decision: {layout_mode.upper()}" + (f" (corner={corner_info['corner']})" if corner_info else ""))

        # Stage 2A: SanjiRubiksMontageEngine Combinatorial Hype Cut Solver FIRST (Option 1)
        # Stage 2B: Dataset 4 Per-Combination Music Curation & Contextual Placement AFTER Rubik's
        if self.edit_mode == "rubiks":
            planned_clips = self.plan_hype_cuts_with_rubiks(
                words, dsp_analysis, speaker_turns, self.num_clips, layout_mode,
                visual_cues=visual_cues, scene_cuts=sorted_cuts,
            )
            if planned_clips:
                sentences_macro = self._group_words_into_sentences(words)
                episode_macro_synopsis = self._build_macro_topic_synopsis(sentences_macro)
                used_track_paths: set = set()
                r_count = len(planned_clips) if self.render_limit <= 0 else min(len(planned_clips), self.render_limit)
                for c in planned_clips[:r_count]:
                    self.direct_music_for_rubiks_clip(
                        c,
                        used_track_paths=used_track_paths,
                        episode_macro_synopsis=episode_macro_synopsis,
                    )
                try:
                    plan_cache.write_text(json.dumps(planned_clips, indent=2), encoding="utf-8")
                except Exception:
                    pass
                self._write_queue_manifest(planned_clips, r_count)
                for c in planned_clips[:r_count]:
                    track_name = (c.get("curated_music") or {}).get("track_name") or c.get("song_mood_query") or "none"
                    print(
                        f"  [{c['clip_id']}] \"{c['title']}\" [{c.get('recipe_type', 'HYPE')} | {len(c.get('shots', []))} shots | {c['duration_sec']:.2f}s] "
                        f"| layout={c['layout_mode']} | music={c['music_mode']} | track='{track_name}' | drop={c['peak_impact_time']:.2f}s"
                    )
                return planned_clips[:r_count]

        # Continuous Mode / Fallback: Context-Aware AI Music Curation + Local Director
        if (self.auto_song or self.bgm_path or self.song_query) and not (self.sfx_mode and not self.bgm_path and not self.song_query):
            sentences = self._group_words_into_sentences(words)
            full_text = " ".join(s["text"] for s in sentences)
            topic_preview = full_text[:1200].strip()
            self.active_track = self.scout_song_with_ai(topic_preview, custom_query=self.song_query)
        else:
            self.active_track = None

        raw_clips: List[Dict[str, Any]] = []
        prompt = self.build_local_director_prompt(
            words, dsp_analysis, speaker_turns, target_clips=self.num_clips, active_track=self.active_track,
            visual_cues=visual_cues, scene_cuts=scene_cuts,
        )
        if words:
            system_msg = (
                "You are an expert podcast & educational course video editor for Thousand Sunny. "
                "Use ONLY the transcript, speaker turns, vocal decibels, and curated music anatomy provided. "
                "Never invent external facts. Respond strictly with valid JSON."
            )
            parsed = self._call_gemini_json(f"{system_msg}\n\n{prompt}", timeout_sec=25.0)
            if isinstance(parsed, dict):
                raw_clips = parsed.get("clips", [])

        if not raw_clips and words:
            try:
                from thousand_sunny.utils.llm_router import call_llm_with_fallback

                system_msg = (
                    "You are an expert podcast & educational course video editor. "
                    "Use ONLY the local transcript and vocal decibel emphasis data provided. "
                    "Never invent external facts. Respond strictly with valid JSON."
                )
                raw_resp = call_llm_with_fallback(
                    [{"role": "system", "content": system_msg}, {"role": "user", "content": prompt}],
                    temperature=0.2,
                    max_tokens=1600,
                    timeout=20.0,
                )
                clean_json = raw_resp.strip()
                if "```json" in clean_json:
                    clean_json = clean_json.split("```json", 1)[1].split("```", 1)[0].strip()
                elif "```" in clean_json:
                    clean_json = clean_json.split("```", 1)[1].split("```", 1)[0].strip()
                parsed = json.loads(clean_json)
                raw_clips = parsed.get("clips", []) if isinstance(parsed, dict) else []
            except Exception as exc:
                print(f"  [WARN] LLM routing unavailable ({exc}); using deterministic local fallback.")

        if not raw_clips:
            raw_clips = self._fallback_select_clips(words, dsp_analysis, total_dur)

        planned_clips: List[Dict[str, Any]] = []
        target_slice = raw_clips if self.num_clips == 0 else raw_clips[: self.num_clips]
        for idx, c in enumerate(target_slice, 1):
            r_start = max(0.0, float(c.get("raw_start", 0.0)))
            r_end = min(total_dur, float(c.get("raw_end", min(total_dur, r_start + 45.0))))
            if r_end <= r_start + 3.0:
                r_end = min(total_dur, r_start + 30.0)

            s_start, s_end, snippet = self.boundary_sniper.align_dialogue_window(words, r_start, r_end)
            s_start = self._snap_boundary_fast(s_start, 0.45, sorted_cuts, total_dur)
            s_end = self._snap_boundary_fast(s_end, 0.45, sorted_cuts, total_dur)

            if s_end <= s_start + 2.0:
                s_start, s_end = r_start, r_end

            curated_music = c.get("curated_music", {}) if isinstance(c.get("curated_music"), dict) else {}
            song_query = str(
                curated_music.get("song_mood_query")
                or c.get("song_mood_query")
                or (self.active_track.name if self.active_track else "minimalist ambient beat no vocals")
            )
            m_mode = str(curated_music.get("music_mode") or c.get("music_mode") or "ducked_continuous")
            impact_t = curated_music.get("music_climax_timestamp_sec") or c.get("peak_impact_time")
            if impact_t is not None:
                impact_t = float(impact_t)
            vac_sec = float(curated_music.get("pre_drop_vacuum_sec") or 0.35)
            placement_rationale = str(curated_music.get("placement_rationale") or "")

            clip_entry = {
                "clip_id": idx,
                "title": str(c.get("title") or f"Podcast Clip #{idx}"),
                "raw_start": round(r_start, 3),
                "raw_end": round(r_end, 3),
                "snapped_start": round(s_start, 3),
                "snapped_end": round(s_end, 3),
                "duration_sec": round(s_end - s_start, 3),
                "layout_mode": layout_mode,
                "split_layout": self.split_layout,
                "peak_impact_time": impact_t,
                "peak_pause_time": None,
                "music_mode": m_mode,
                "song_mood_query": song_query,
                "pre_drop_vacuum_sec": vac_sec,
                "music_placement_rationale": placement_rationale,
                "highlight_keywords": [str(k).upper() for k in (c.get("highlight_keywords") or [])],
                "transcript_preview": snippet[:140],
            }
            m_mode, pause = self.select_music_mode(clip_entry, silence_gaps)
            clip_entry["music_mode"] = c.get("music_mode") or m_mode
            clip_entry["peak_pause_time"] = pause["start_sec"] if pause else None
            planned_clips.append(clip_entry)

        try:
            plan_cache.write_text(json.dumps(planned_clips, indent=2), encoding="utf-8")
        except Exception:
            pass

        r_count = len(planned_clips) if self.render_limit <= 0 else min(len(planned_clips), self.render_limit)
        self._write_queue_manifest(planned_clips, r_count)
        for c in planned_clips[:r_count]:
            print(
                f"  [{c['clip_id']}] \"{c['title']}\" [{c['snapped_start']:.2f}s -> {c['snapped_end']:.2f}s] "
                f"| layout={c['layout_mode']} | music={c['music_mode']}"
            )
        return planned_clips[:r_count]

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 3: HYBRID FRAMING ENGINE (1:1 PODCAST TRACKING + SPLIT SCREEN)
    # ─────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _track_clip_faces_yolo_predict(video_path: str, output_json: str, sample_rate: int = 5) -> List[Dict[str, Any]]:
        """
        Lightweight ByteTrack-free YOLOv8n-face prediction for short clip slices.
        Avoids `_lapjv` DLL dependencies blocked by Windows Application Control while
        providing real multi-speaker coordinates (`id=0` leftmost, `id=1` rightmost)
        for PodcastFramingRenderer.
        """
        try:
            import cv2
            from ultralytics import YOLO
        except Exception:
            return []

        from thousand_sunny.utils.runtime_compat import get_cached_yolo_model
        model_path = PROJECT_ROOT / "thousand_sunny" / "yolov8n-face.pt"
        if not model_path.exists():
            return []

        model = get_cached_yolo_model(model_path)
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return []

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
        vw = max(1, int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1280))
        out_data: List[Dict[str, Any]] = []
        f_idx = 0
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                if f_idx % sample_rate == 0:
                    res = model(frame, verbose=False)[0]
                    faces = []
                    if res.boxes is not None and len(res.boxes) > 0:
                        raw_boxes = []
                        for (x1, y1, x2, y2), conf in zip(res.boxes.xyxy.tolist(), res.boxes.conf.tolist()):
                            if float(conf) >= 0.40:
                                cx = ((x1 + x2) / 2.0) / vw
                                raw_boxes.append((cx, x1, y1, x2 - x1, y2 - y1))
                        raw_boxes.sort(key=lambda b: b[0])
                        for fid, (cx, x1, y1, bw, bh) in enumerate(raw_boxes):
                            faces.append({
                                "id": fid,
                                "x": round(cx, 4),
                                "box": [round(x1), round(y1), round(bw), round(bh)],
                            })
                    out_data.append({"f": f_idx, "faces": faces})
                f_idx += 1
        finally:
            cap.release()

        try:
            Path(output_json).write_text(json.dumps({"fps": fps, "data": out_data}), encoding="utf-8")
        except Exception:
            pass
        print(f"  🎯 [JIT YOLO PREDICT] Tracked {len(out_data)} sample frames for {Path(video_path).name}")
        return out_data

    def reframe_clip(self, clip_info: Dict[str, Any], telemetry: Dict[str, Any]) -> Path:
        """
        Stage 3: Slices raw window, then applies either:
        - podcast_1x1 -> PodcastFramingRenderer (1080x1080, 1.2s speaker-debounce jump cuts)
        - split_screen -> WebcamSplitRenderer (9:16 stack or 1:1 side-by-side)
        """
        idx = clip_info["clip_id"]
        idx_tag = f"{idx:02d}" if isinstance(idx, int) else str(idx)
        safe_title = re.sub(r"[^a-zA-Z0-9_\-]", "_", clip_info["title"])[:28]
        start_t = float(clip_info["snapped_start"])
        end_t = float(clip_info["snapped_end"])

        print(f"\n[STAGE 3] HYBRID FRAMING ({clip_info['layout_mode'].upper()}) - CLIP {idx}")
        raw_slice = self.work_dir / f"raw_slice_{idx_tag}_{safe_title}.mp4"
        reframed_out = self.work_dir / f"reframed_{idx_tag}_{safe_title}.mp4"

        from thousand_sunny.utils.runtime_compat import ffmpeg_video_encoder_args
        slice_dur = max(0.3, end_t - start_t)
        fade_out_st = max(0.0, slice_dur - 0.10)
        af_edge = f"afade=t=in:st=0:d=0.04,afade=t=out:st={fade_out_st:.2f}:d=0.10"
        subprocess.run(
            [
                "ffmpeg", "-y", "-ss", f"{start_t:.3f}", "-to", f"{end_t:.3f}",
                "-i", str(self.video_path),
                "-af", af_edge,
                *ffmpeg_video_encoder_args("ultrafast", "18"),
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                str(raw_slice),
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )

        # Slice-relative tracking and speaker turns for exact frame alignment
        fps = float(telemetry["tracking_data"].get("fps") or telemetry["video_info"].get("fps") or 30.0)
        start_frame = int(round(start_t * fps))
        end_frame = int(round(end_t * fps))
        rel_frames = [
            {"f": int(pt["f"]) - start_frame, "faces": pt.get("faces", [])}
            for pt in telemetry["tracking_data"].get("data", [])
            if start_frame <= int(pt.get("f", -1)) <= end_frame
        ]
        raw_spk_turns = telemetry.get("speaker_turns", [])
        if isinstance(raw_spk_turns, dict):
            raw_spk_turns = raw_spk_turns.get("speaker_turns", [])
        rel_turns = []
        for t in (raw_spk_turns or []):
            if not isinstance(t, dict):
                continue
            t_st = float(t.get("start", t.get("start_sec", 0.0)))
            t_en = float(t.get("end", t.get("end_sec", t_st + 1.0)))
            if t_en > start_t and t_st < end_t:
                rel_turns.append({
                    "start": round(max(0.0, t_st - start_t), 3),
                    "end": round(max(0.0, t_en - start_t), 3),
                    "speaker": str(t.get("speaker", "SPEAKER_00")),
                })

        # JIT dense face tracking if sparse or absent (predict-only YOLO fallback when ByteTrack `_lapjv` is unavailable)
        if len(rel_frames) < 5:
            jit_cache = self.work_dir / f"jit_track_{idx_tag}_{int(round(start_t * 10))}_{int(round(end_t * 10))}.json"
            if self.use_cache and jit_cache.exists():
                try:
                    jdata = json.loads(jit_cache.read_text(encoding="utf-8"))
                    rel_frames = jdata.get("data", [])
                    fps = float(jdata.get("fps") or fps)
                except Exception:
                    rel_frames = []
            if len(rel_frames) < 5 and self.face_tracker is not None:
                try:
                    dense_data = self.face_tracker.track(str(raw_slice), str(jit_cache))
                    rel_frames = dense_data
                except Exception as exc:
                    print(f"  [WARN] JIT ByteTrack failed ({exc}); switching to _lapjv-free YOLO predict...")
            if len(rel_frames) < 5:
                rel_frames = self._track_clip_faces_yolo_predict(str(raw_slice), str(jit_cache))

        # Stage tracking and speaker turns for the Protected Golden Tracking Engine
        track_slice_json = self.work_dir / f"track_slice_{idx_tag}.json"
        speakers_slice_json = self.work_dir / f"speakers_slice_{idx_tag}.json"
        track_slice_json.write_text(json.dumps({"fps": fps, "data": rel_frames}), encoding="utf-8")
        speakers_slice_json.write_text(json.dumps({"speaker_turns": rel_turns}), encoding="utf-8")

        pod_w, pod_h = (1080, 1920) if self.aspect_ratio == "9:16" else (1080, 1080)
        is_split = (clip_info.get("layout_mode") == "split_screen")

        # ── 1. SPLIT-SCREEN OR SMOOTH DYNAMIC FACE TRACKING ROUTER ───────────────────
        rendered_ok = False
        if is_split:
            # Layout: Gaming / Whop Dashboard Reaction -> Split Screen
            if self.facecam_crop_box is not None and self.game_crop_box is not None and clip_info.get("split_layout", self.split_layout) == "9:16":
                # 9:16 PRECISION YOLOv8 FACECAM SPLIT SCREEN (from Zoro)
                cw, ch, cx, cy = self.facecam_crop_box
                gw, gh, gx, gy = self.game_crop_box
                print(f"  [+] Layout is 9:16 SPLIT-SCREEN -> rendering with Zoro YOLOv8 Precision Split Screen (Facecam [{self.webcam_corner} {cw}x{ch}@{cx},{cy}] + Gameplay [{gw}x{gh}@{gx},{gy}] + 8px Divider)...")
                vf = (
                    f"[0:v]crop={cw}:{ch}:{cx}:{cy},scale=1080:960:flags=lanczos[top];"
                    f"[0:v]crop={gw}:{gh}:{gx}:{gy},scale=1080:960:flags=lanczos[bot];"
                    f"[top][bot]vstack=inputs=2[stacked];"
                    f"[stacked]drawbox=x=0:y=956:w=1080:h=8:color=black@1.0:t=fill,fps=30[v]"
                )
                try:
                    cmd = [
                        "ffmpeg", "-y", "-i", str(raw_slice),
                        "-filter_complex", vf,
                        "-map", "[v]", "-map", "0:a:0?",
                        *ffmpeg_video_encoder_args("fast", "18"), "-pix_fmt", "yuv420p",
                        "-c:a", "copy",
                        str(reframed_out)
                    ]
                    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    if res.returncode == 0 and reframed_out.exists() and reframed_out.stat().st_size > 1024:
                        rendered_ok = True
                except Exception as exc:
                    print(f"  [WARN] YOLOv8 precision split-screen filter failed ({exc}); trying fallback...")

            if not rendered_ok:
                print(f"  [+] Layout is SPLIT-SCREEN -> rendering with WebcamSplitRenderer...")
                try:
                    rendered = self.webcam_split_renderer.render(
                        str(raw_slice),
                        {"fps": fps, "data": rel_frames},
                        str(reframed_out),
                        split_layout=clip_info.get("split_layout", self.split_layout),
                    )
                    if rendered and Path(rendered).exists() and Path(rendered).stat().st_size > 1024:
                        rendered_ok = True
                except Exception as exc:
                    print(f"  [WARN] WebcamSplitRenderer failed ({exc}); trying fallback...")
        else:
            # Layout: Podcast / Interview -> Smooth Dynamic FaceTracker (NO instant cuts!)
            print(f"  [+] Layout is PODCAST ({pod_w}x{pod_h}) -> Smooth Dynamic FaceTracker (OneEuroFilter + Gaussian pan)...")
            try:
                rendered = self.podcast_renderer.render(
                    str(raw_slice),
                    {"fps": fps, "data": rel_frames},
                    {"speaker_turns": rel_turns},
                    str(reframed_out),
                    out_w=pod_w,
                    out_h=pod_h,
                )
                if rendered and Path(rendered).exists() and Path(rendered).stat().st_size > 1024:
                    rendered_ok = True
            except Exception as exc:
                print(f"  [WARN] Podcast Framing Renderer notice ({exc}); checking alternatives...")

        # ── 2. FALLBACK A: SmartReframer (thousand_sunny/core/split_screen) ────
        if not rendered_ok:
            try:
                from thousand_sunny.core.split_screen import SmartReframer
                reframer = SmartReframer()
                formatted = reframer.reframe(
                    source_path=str(raw_slice),
                    output_path=str(reframed_out),
                    tracking_json=str(track_slice_json),
                    speakers_json=str(speakers_slice_json),
                )
                if formatted and Path(formatted).exists() and Path(formatted).stat().st_size > 1024:
                    rendered_ok = True
            except Exception as exc:
                print(f"  [WARN] SmartReframer fallback failed ({exc}).")

        # ── 3. FALLBACK B: FFmpeg center crop ──────────────────────────────────
        if not rendered_ok or not reframed_out.exists():
            if clip_info["layout_mode"] == "split_screen":
                if clip_info.get("split_layout", self.split_layout) == "1:1":
                    vf = "crop=min(iw\\,ih):min(iw\\,ih):(iw-min(iw\\,ih))/2:(ih-min(iw\\,ih))/2,scale=1080:1080:flags=lanczos,fps=30"
                else:
                    vf = "crop=ih*(9/16):ih:(in_w-ih*(9/16))/2:0,scale=1080:1920:flags=lanczos,fps=30"
            else:
                if self.aspect_ratio == "9:16":
                    vf = "crop=ih*(9/16):ih:(in_w-ih*(9/16))/2:0,scale=1080:1920:flags=lanczos,fps=30"
                else:
                    vf = "crop=min(iw\\,ih):min(iw\\,ih):(iw-min(iw\\,ih))/2:(ih-min(iw\\,ih))/2,scale=1080:1080:flags=lanczos,fps=30"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(raw_slice),
                    "-vf", vf,
                    *ffmpeg_video_encoder_args("fast", "18"), "-pix_fmt", "yuv420p",
                    "-c:a", "copy", str(reframed_out),
                ],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
            )

        # ── 4. Optical punch-in zoom for multi-shot Hype Cuts (alternating scale) ──
        zoom = float(clip_info.get("zoom_factor", 1.0)) if not is_split else 1.0
        if zoom > 1.01 and reframed_out.exists():
            try:
                zoomed_temp = self.work_dir / f"zoom_{idx_tag}.mp4"
                z_w = round(pod_w / zoom)
                z_h = round(pod_h / zoom)
                vf_z = f"crop={z_w}:{z_h}:(in_w-{z_w})/2:(in_h-{z_h})/2,scale={pod_w}:{pod_h}:flags=lanczos"
                cmd_z = [
                    "ffmpeg", "-y", "-i", str(reframed_out),
                    "-vf", vf_z, *ffmpeg_video_encoder_args("ultrafast", "18"),
                    "-c:a", "copy", str(zoomed_temp)
                ]
                res_z = subprocess.run(cmd_z, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if res_z.returncode == 0 and zoomed_temp.exists() and zoomed_temp.stat().st_size > 1024:
                    zoomed_temp.replace(reframed_out)
            except Exception:
                pass

        return reframed_out

    def assemble_shots(
        self,
        clip_info: Dict[str, Any],
        telemetry: Dict[str, Any],
    ) -> Tuple[Path, List[Dict[str, Any]], float]:
        """
        Zero-Stutter Slice & Container-Accurate Assembly for Podcasts:
        1. Anti-Stutter Merge for contiguous same-role slices (<= 0.65s gap) or micro-gaps (<= 0.15s)
        2. BoundarySniper word-padding strictly clamped between prev_end_sec and next_start_cap (zero audio repeats)
        3. Optional +/-0.40s snapping to SanjiPodcastVisualAnalyzer camera/slide cuts
        4. Container ffprobe verification (`actual_duration`) per shot + concat manifest (`assembly.mp4`)
        """
        idx = clip_info["clip_id"]
        safe_title = re.sub(r"[^a-zA-Z0-9_\-]", "_", clip_info["title"])[:28]
        raw_shots = clip_info.get("shots", [])
        words = (telemetry or {}).get("words", [])
        scene_cuts = (telemetry or {}).get("scene_cuts") or self._last_visual_cuts or []

        # Step A: Anti-stutter consolidation + monotonic sort
        shots: List[Dict[str, Any]] = []
        for rs in sorted(raw_shots, key=lambda x: float(x["start_sec"])):
            st = float(rs["start_sec"])
            en = float(rs["end_sec"])
            if en <= st + 0.35:
                continue
            role_cur = str(rs.get("role") or "BUILD").upper()
            if shots and (
                (st <= shots[-1]["end_sec"] + 0.65 and role_cur == shots[-1].get("role"))
                or st <= shots[-1]["end_sec"] + 0.15
            ):
                prev = shots[-1]
                prev["end_sec"] = max(prev["end_sec"], en)
                prev["duration"] = round(prev["end_sec"] - prev["start_sec"], 3)
                t_prev = (prev.get("text") or "").strip()
                t_cur = (rs.get("text") or "").strip()
                if t_cur and t_cur not in t_prev:
                    prev["text"] = f"{t_prev} {t_cur}".strip()
            else:
                shots.append(dict(rs))

        print(f"\n[STAGE 3] SANJI MONTAGE ASSEMBLY ({len(shots)} SHOTS) - CLIP {idx}: \"{clip_info['title']}\"")

        shot_paths: List[Path] = []
        timeline_cues: List[Dict[str, Any]] = []
        curr_t = 0.0
        prev_end_sec = 0.0

        for s_idx, s in enumerate(shots):
            s_st = float(s["start_sec"])
            s_en = float(s["end_sec"])
            next_start_cap = float(shots[s_idx + 1]["start_sec"]) - 0.05 if s_idx + 1 < len(shots) else None
            txt = str(s.get("text") or "").strip()

            # Clamp acoustic padding strictly so Stage 2 sentence starts/ends never bleed back into prior clauses
            if words and txt:
                try:
                    al_st, al_en, _ = self.boundary_sniper.align_dialogue_window(
                        words, s_st, s_en, pre_pad_sec=0.06, post_pad_sec=0.14
                    )
                    min_st_bound = max(prev_end_sec, s_st - 0.08)
                    max_en_bound = min(next_start_cap, s_en + 0.14) if next_start_cap is not None else (s_en + 0.14)
                    if al_st < s_st:
                        s_st = max(min_st_bound, al_st)
                    if al_en > s_en:
                        s_en = min(max_en_bound, al_en)
                except Exception:
                    pass

            # Snap quiet boundaries (+/-0.40s) to clean visual camera/slide transitions when safe
            if scene_cuts and s_idx > 0:
                near_st = [c for c in scene_cuts if abs(c - s_st) <= 0.40 and prev_end_sec <= c < s_en - 0.8]
                if near_st:
                    s_st = min(near_st, key=lambda c: abs(c - s_st))
                near_en = [c for c in scene_cuts if abs(c - s_en) <= 0.40 and c > s_st + 0.8 and (next_start_cap is None or c <= next_start_cap)]
                if near_en:
                    s_en = min(near_en, key=lambda c: abs(c - s_en))

            if s_idx > 0 and s_st < prev_end_sec:
                s_st = prev_end_sec
            if s_en <= s_st + 0.35:
                continue

            dur = round(s_en - s_st, 3)
            prev_end_sec = s_en
            s["start_sec"] = round(s_st, 3)
            s["end_sec"] = round(s_en, 3)
            s["duration"] = dur

            # Alternating visual punch-in for multi-shot Hype Cuts
            zoom = 1.0
            if len(shots) > 1 and s_idx > 0:
                zoom = 1.14 if (s_idx % 2 == 1) else 1.06

            shot_clip_info = {
                "clip_id": f"{idx}_{s_idx+1:02d}",
                "title": f"shot_{s.get('shot_id', f'{s_idx+1:02d}')}",
                "snapped_start": s_st,
                "snapped_end": s_en,
                "duration_sec": dur,
                "layout_mode": clip_info.get("layout_mode", "podcast_1x1"),
                "split_layout": clip_info.get("split_layout", self.split_layout),
                "zoom_factor": zoom,
            }
            reframed_shot = self.reframe_clip(shot_clip_info, telemetry)
            shot_paths.append(reframed_shot)

            # True container ffprobe timing eliminates VFR/AAC cumulative priming drift
            actual_dur = self._probe_media_duration(reframed_shot, fallback=dur)
            timeline_cues.append({
                "start_t": round(curr_t, 4),
                "end_t": round(curr_t + actual_dur, 4),
                "planned_duration": dur,
                "actual_duration": round(actual_dur, 4),
                "shot": s,
            })
            curr_t += actual_dur
            print(
                f"  [{s_idx+1}/{len(shots)}] Sliced {s.get('role', 'BEAT')}: {s_st:.2f}s -> {s_en:.2f}s "
                f"(plan={dur:.2f}s, ffprobe={actual_dur:.2f}s | {txt[:38]}...)"
            )

        concat_list = self.work_dir / f"concat_list_{idx:02d}.txt"
        with open(concat_list, "w", encoding="utf-8") as f:
            for p in shot_paths:
                f.write(f"file '{p.resolve().as_posix()}'\n")

        assembly_mp4 = self.work_dir / f"assembly_{idx:02d}_{safe_title}.mp4"
        cmd_concat = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_list),
            "-c", "copy",
            str(assembly_mp4),
        ]
        subprocess.run(cmd_concat, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        total_duration = round(self._probe_media_duration(assembly_mp4, fallback=curr_t), 3)
        clip_info["duration_sec"] = total_duration
        print(f"  ✅ Container-Locked Rubiks Assembly Created: {assembly_mp4.name} ({total_duration:.2f}s across {len(shot_paths)} cuts)")
        return assembly_mp4, timeline_cues, total_duration

    def _transcribe_post_assembly_faster_whisper(
        self,
        assembly_mp4: Path,
        tag: str = "assembly",
    ) -> List[Dict[str, Any]]:
        """
        Stage 5A Acoustic Verification: Runs local faster-whisper word-level transcription
        directly on normalized audio of the rendered cut (`assembly.mp4` / `reframed.mp4`),
        locking timestamps to rendered frames with zero VFR/concat drift.
        """
        if not assembly_mp4 or not assembly_mp4.exists():
            return []
        try:
            from faster_whisper import WhisperModel
        except Exception as exc:
            print(f"  [WARN] faster-whisper unavailable ({exc}); using ffprobe-scaled Stage 1 projection.")
            return []

        asr_wav = self.work_dir / f"asr_{tag}_16k.wav"
        try:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(assembly_mp4),
                    "-vn", "-af", "highpass=f=85,dynaudnorm=f=120:g=15:p=0.92:m=25.0",
                    "-ar", "16000", "-ac", "1",
                    str(asr_wav),
                ],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=60,
            )
        except Exception:
            asr_wav = assembly_mp4

        try:
            from thousand_sunny.utils.runtime_compat import load_cached_whisper_model
            print(f"  [*] Stage 5A Post-Assembly Verification: faster-whisper scanning {asr_wav.name}...")
            fw_model = load_cached_whisper_model("base")
            segments, _ = fw_model.transcribe(
                str(asr_wav),
                task="transcribe",
                beam_size=5,
                word_timestamps=True,
                vad_filter=True,
                vad_parameters={"threshold": 0.25, "min_silence_duration_ms": 600},
            )
            fw_words: List[Dict[str, Any]] = []
            for seg in segments:
                for w in (getattr(seg, "words", None) or []):
                    tok = str(getattr(w, "word", "") or "").strip()
                    if not tok:
                        continue
                    w_st = round(max(0.0, float(w.start)), 3)
                    w_en = round(max(w_st + 0.08, float(w.end)), 3)
                    if w_en - w_st <= 4.0:
                        fw_words.append({"word": tok, "text": tok, "start": w_st, "end": w_en})
            print(f"  ✅ Post-Assembly faster-whisper locked {len(fw_words)} acoustic word timestamps.")
            return fw_words
        except Exception as exc:
            print(f"  [WARN] Post-Assembly faster-whisper failed ({exc}); using ffprobe-scaled projection.")
            return []

    def extract_assembly_words(
        self,
        telemetry_words: List[Dict[str, Any]],
        timeline_cues: List[Dict[str, Any]],
        assembly_mp4: Optional[Path] = None,
        clip_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Translates source Whisper words onto the rendered timeline with `ffprobe` slice scaling
        and optional Stage 5A `faster-whisper` verification directly on the rendered clip audio.
        Preserves exact 2-arg call compatibility (`extract_assembly_words(words, cues)`).
        """
        # 1. ffprobe-scaled Stage 1 projection (per-shot exact container ratio)
        projected_per_cue: List[List[Dict[str, Any]]] = []
        for cue in timeline_cues:
            shot = cue.get("shot") or {}
            shot_src_st = float(shot.get("start_sec", 0.0))
            shot_src_en = float(shot.get("end_sec", 0.0))
            src_span = max(0.05, shot_src_en - shot_src_st)
            asm_st = float(cue["start_t"])
            asm_en = float(cue.get("end_t", asm_st + src_span))
            actual_span = float(cue.get("actual_duration") or max(0.05, asm_en - asm_st))
            scale = actual_span / src_span

            cue_words: List[Dict[str, Any]] = []
            for w in telemetry_words:
                ws = float(w.get("start", w.get("start_sec", 0.0)))
                we = float(w.get("end", w.get("end_sec", ws + 0.25)))
                if we > shot_src_st and ws < shot_src_en:
                    rel_ws = max(0.0, ws - shot_src_st) * scale
                    rel_we = min(src_span, we - shot_src_st) * scale
                    if rel_we - rel_ws >= 0.05:
                        tok = str(w.get("word", w.get("text", ""))).strip()
                        if tok:
                            cue_words.append({
                                "word": tok,
                                "text": tok,
                                "start": round(asm_st + rel_ws, 3),
                                "end": round(asm_st + rel_we, 3),
                            })
            projected_per_cue.append(cue_words)

        # 2. If Stage 5A post-assembly acoustic verification is requested on rendered video
        if self.post_assembly_asr and assembly_mp4 and Path(assembly_mp4).exists() and len(timeline_cues) > 0:
            tag = f"cut_{int(clip_id):02d}" if clip_id is not None else "assembly"
            fw_words = self._transcribe_post_assembly_faster_whisper(Path(assembly_mp4), tag=tag)
            if fw_words:
                merged: List[Dict[str, Any]] = []
                for cue, proj_words in zip(timeline_cues, projected_per_cue):
                    c_st = float(cue["start_t"])
                    c_en = float(cue.get("end_t", c_st + 60.0))
                    cue_fw = [w for w in fw_words if (c_st - 0.12) <= w["start"] <= (c_en + 0.12)]
                    # Keep Groq Whisper proper-noun spelling if word counts align closely; always keep faster-whisper acoustic timestamps
                    if proj_words and cue_fw and len(proj_words) == len(cue_fw):
                        for pw, fw in zip(proj_words, cue_fw):
                            merged.append({
                                "word": pw["word"],
                                "text": pw["word"],
                                "start": fw["start"],
                                "end": fw["end"],
                            })
                    elif cue_fw:
                        merged.extend(cue_fw)
                    elif proj_words:
                        merged.extend(proj_words)

                merged.sort(key=lambda x: x["start"])
                if clip_id is not None:
                    try:
                        (self.work_dir / f"assembly_words_{int(clip_id):02d}.json").write_text(
                            json.dumps(merged, indent=2), encoding="utf-8"
                        )
                    except Exception:
                        pass
                return merged

        assembled_words = [w for grp in projected_per_cue for w in grp]
        assembled_words.sort(key=lambda x: x["start"])
        if clip_id is not None and assembled_words:
            try:
                (self.work_dir / f"assembly_words_{int(clip_id):02d}.json").write_text(
                    json.dumps(assembled_words, indent=2), encoding="utf-8"
                )
            except Exception:
                pass
        return assembled_words

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 4: DUAL-MODE AUDIO SCULPTING (MusicMixer + luffy.py Drop Scout)
    # ─────────────────────────────────────────────────────────────────────────

    def _consult_ai_music_director(self, topic_context: str) -> Optional[Dict[str, Any]]:
        """Invokes Gemini 3.5 Flash or LLM router to analyze podcast context and curate the ideal BGM."""
        prompt = (
            "You are the Executive Music Director for Thousand Sunny (Sanji Podcast & Whop Content Engine).\n"
            "Analyze this podcast discussion context and speaker dynamics:\n"
            f"{topic_context}\n\n"
            "Determine the single best instrumental background music style that elevates this specific conversation without masking dialogue.\n"
            "Never recommend tracks with vocals, lyrics, or distracting chatter.\n"
            "Respond ONLY with a valid JSON object matching:\n"
            "{\n"
            '  "recommended_track_title": "String (e.g. recognizable track name or aesthetic)",\n'
            '  "search_query": "String for yt-dlp search query, MUST end with \'instrumental no vocals\'",\n'
            '  "genre": "String (e.g. Cinematic Ambient Tech, Chill Lofi, Neoclassical Minimal)",\n'
            '  "rationale": "String (1-2 sentences explaining why this music fits the topic and tone)",\n'
            '  "target_music_mode": "ducked_continuous or drop_aligned",\n'
            '  "target_bpm": 95.0\n'
            "}\n"
        )
        ai_parsed = self._call_gemini_json(prompt, timeout_sec=20.0)
        if ai_parsed:
            return ai_parsed

        # Fallback to llm_router
        try:
            from thousand_sunny.utils.llm_router import call_llm_with_fallback

            raw = call_llm_with_fallback([{"role": "user", "content": prompt}], temperature=0.2, max_tokens=500, timeout=15.0)
            m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
            clean_json = m.group(1) if m else raw
            return json.loads(clean_json)
        except Exception:
            return None

    def _find_short_youtube_track_url(
        self,
        search_query: str,
        max_duration_sec: int = 480,
        min_duration_sec: int = 45,
        avoid_paths: Optional[set] = None,
    ) -> str:
        """
        Queries yt-dlp flat metadata for top 6 search hits and returns the first
        concise track URL (45s..480s) not already used by another clip, preventing
        accidental 5-hour / 277MB study-stream downloads.
        """
        avoid_stems = set()
        for p in (avoid_paths or set()):
            try:
                avoid_stems.add(Path(p).stem)
            except Exception:
                pass
        try:
            cmd = self.downloader.ytdlp_cmd + [
                f"ytsearch6:{search_query}",
                "--dump-single-json",
                "--flat-playlist",
                "--no-warnings",
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            if r.returncode == 0 and r.stdout.strip():
                data = json.loads(r.stdout)
                entries = data.get("entries") or []
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    vid_id = str(entry.get("id") or "").strip()
                    dur = entry.get("duration")
                    if not vid_id or vid_id in avoid_stems:
                        continue
                    if dur is not None:
                        try:
                            dur_f = float(dur)
                            if min_duration_sec <= dur_f <= max_duration_sec:
                                print(f"  [*] Short Track Filter Matched: {vid_id} ({dur_f:.0f}s <= {max_duration_sec}s)")
                                return f"https://www.youtube.com/watch?v={vid_id}"
                        except Exception:
                            pass
                # Second pass: pick shortest entry under 15 minutes if none in 45..480s
                valid = [
                    (float(e["duration"]), str(e["id"]))
                    for e in entries
                    if isinstance(e, dict) and e.get("id") and e.get("duration") and str(e["id"]) not in avoid_stems and float(e["duration"]) <= 900
                ]
                if valid:
                    valid.sort(key=lambda x: x[0])
                    return f"https://www.youtube.com/watch?v={valid[0][1]}"
        except Exception as exc:
            print(f"  [WARN] Short-track YouTube prefilter fallback: {exc}")
        return f"ytsearch1:{search_query}"

    def _build_candidate_from_path(
        self,
        song_file: Path,
        name: str,
        genre: str = "PODCAST_BED",
        bpm: float = 95.0,
        emotion: str = "focused_podcast",
        target_mode: str = "ducked_continuous",
    ) -> AudioCandidateTrack:
        total_dur = 120.0
        drop_sec = 16.0
        try:
            dur_res = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(song_file)],
                capture_output=True, text=True,
            )
            if dur_res.stdout.strip():
                total_dur = float(dur_res.stdout.strip())
            pcm = self.dsp.extract_pcm(str(song_file), max_duration_sec=min(total_dur, 180.0))
            if len(pcm) > 0:
                chunk = int(self.dsp.sr * 0.2)
                rms = [float(np.sqrt(np.mean(pcm[i : i + chunk] ** 2))) for i in range(0, len(pcm) - chunk, chunk)]
                peaks = [(i * 0.2, e) for i, e in enumerate(rms) if 5.0 <= i * 0.2 <= min(total_dur, 120.0)]
                if peaks:
                    drop_sec = round(max(peaks, key=lambda x: x[1])[0], 2)
        except Exception:
            pass

        return AudioCandidateTrack(
            name=name,
            file_path=str(song_file),
            artist="AI Music Scout",
            genre=genre,
            bpm=bpm,
            drop_second=drop_sec,
            full_duration_sec=total_dur,
            emotional_tags=[genre, emotion, target_mode],
            best_suited_scenes=[self.video_path.stem],
        )

    def scout_song_with_ai(
        self,
        topic_context: str,
        scene_emotion: str = "focused_podcast",
        custom_query: Optional[str] = None,
        avoid_paths: Optional[set] = None,
    ) -> Optional[AudioCandidateTrack]:
        """
        AI-driven trending/mood music discovery, auto-download, and vocal/drop analysis (matching luffy.py).
        1. AI discusses the clip/podcast topic & conversational dynamics to select the best background track/style.
        2. If not local, uses Downloader (yt-dlp) to download the audio track.
        3. Uses AcousticDSP to verify audio RMS and scan energy peaks to detect the exact drop/climax timestamp.
        4. Returns an AudioCandidateTrack ready for drop alignment or speech ducking.
        """
        print("\n" + "=" * 80)
        print("[STAGE 2B] AI PODCAST MUSIC SCOUT & AUTOMATED ACQUISITION")
        print(f"   Context: {topic_context[:80]}...")
        print("=" * 80)

        # 1. Explicit local path override
        if self.bgm_path and self.bgm_path.exists():
            print(f"  [+] Using explicit local BGM path: {self.bgm_path}")
            return self._build_candidate_from_path(
                self.bgm_path, name=self.bgm_path.stem, genre="CUSTOM_BGM", emotion=scene_emotion
            )

        # 2. AI Directorial Consultation
        track_title = "Minimalist Ambient Tech"
        search_query = custom_query or self.song_query or "futuristic ambient synth background music instrumental no vocals"
        genre = "Cinematic Ambient Tech"
        rationale = "Elevates high-stakes conversation while keeping mid-range frequencies clean for speech."
        target_mode = "ducked_continuous"
        bpm = 95.0

        if not (custom_query or self.song_query):
            ai_choice = self._consult_ai_music_director(topic_context)
            if ai_choice:
                track_title = ai_choice.get("recommended_track_title", track_title)
                search_query = ai_choice.get("search_query", search_query)
                genre = ai_choice.get("genre", genre)
                rationale = ai_choice.get("rationale", rationale)
                target_mode = ai_choice.get("target_music_mode", target_mode)
                bpm = float(ai_choice.get("target_bpm", bpm))

        if "instrumental" not in search_query.lower():
            search_query += " instrumental no vocals"

        print(f"  [*] AI Directorial Music Curation: Selected '{track_title}' ({genre})")
        print(f"      Rationale: {rationale}")
        print(f"      Search Query: '{search_query}' | Target Mode: {target_mode}")

        # 3. Check local download cache (respecting avoid_paths so distinct Rubik's combinations don't collide)
        search_dirs = [
            self.work_dir / "downloads",
            Path("thousand_sunny/cache/downloads"),
            self.work_dir,
        ]
        generic_words = {"instrumental", "no", "vocals", "music", "background", "beat", "beats", "track", "song", "type"}
        distinctive_kws = [
            k for k in re.findall(r"[a-z0-9]+", search_query.lower())
            if len(k) >= 3 and k not in generic_words
        ][:4]
        avoid_set = avoid_paths or set()

        song_file: Optional[Path] = None
        for sdir in search_dirs:
            if sdir.exists():
                for ext in (".m4a", ".mp3", ".opus", ".webm"):
                    for candidate in sdir.glob(f"*{ext}"):
                        if candidate.stat().st_size > 500000:
                            try:
                                resolved = str(candidate.resolve())
                            except Exception:
                                resolved = str(candidate)
                            if resolved in avoid_set:
                                continue
                            cname = candidate.name.lower()
                            hits = sum(1 for k in distinctive_kws if k in cname)
                            min_hits = 2 if len(distinctive_kws) >= 2 else 1
                            if distinctive_kws and hits >= min_hits:
                                song_file = candidate
                                break
                    if song_file:
                        break
            if song_file:
                break

        # 4. Download via Downloader if not cached (prefiltered to <= 8 min tracks to avoid 5-hour streams)
        if song_file is None and self.auto_song:
            print(f"  [*] Track not local. Downloading automatically via Downloader (yt-dlp): '{search_query}'...")
            try:
                target_url = self._find_short_youtube_track_url(
                    search_query, max_duration_sec=480, avoid_paths=avoid_set
                )
                downloaded = self.downloader.download_audio_only(target_url)
                if downloaded and Path(downloaded).exists():
                    song_file = Path(downloaded)
                    print(f"  ✅ Automated Download Succeeded: {song_file.name} ({song_file.stat().st_size / (1024*1024):.2f} MB)")
            except Exception as exc:
                print(f"  [WARN] Download fallback: {exc}")

        if song_file is None or not song_file.exists():
            candidates = [Path(p) for p in self.music_mixer.list_library()[:6]]
            song_file = next(
                (
                    c for c in candidates
                    if c.exists() and c.stat().st_size > 10000 and str(c.resolve()) not in avoid_set
                ),
                None,
            ) or next((c for c in candidates if c.exists() and c.stat().st_size > 10000), None)

        if song_file is None:
            return None

        return self._build_candidate_from_path(
            song_file,
            name=track_title,
            genre=genre,
            bpm=bpm,
            emotion=scene_emotion,
            target_mode=target_mode,
        )

    def _resolve_clip_track(self, clip_info: Dict[str, Any]) -> Optional[AudioCandidateTrack]:
        """Resolves the clip's own post-Rubik's curated track first before falling back to episode active_track."""
        idx = clip_info.get("clip_id")
        if idx in self._clip_tracks and Path(self._clip_tracks[idx].file_path).exists():
            return self._clip_tracks[idx]

        curated_path = clip_info.get("curated_track_path")
        if curated_path and Path(curated_path).exists():
            meta = clip_info.get("curated_track_meta") or {}
            return AudioCandidateTrack(
                name=str(meta.get("name") or Path(curated_path).stem),
                file_path=str(curated_path),
                artist="AI Music Scout",
                genre=str(meta.get("genre") or "PODCAST_BED"),
                bpm=float(meta.get("bpm") or 95.0),
                drop_second=float(meta.get("drop_second") or 16.0),
                full_duration_sec=float(meta.get("full_duration_sec") or 120.0),
                emotional_tags=list(meta.get("emotional_tags") or ["podcast"]),
                best_suited_scenes=[self.video_path.stem],
            )
        return self.active_track

    def scout_and_download_song(
        self,
        scene_emotion: str = "focused_podcast",
        custom_query: Optional[str] = None,
    ) -> Optional[AudioCandidateTrack]:
        """Backward-compatible wrapper for scout_song_with_ai."""
        topic_ctx = f"Podcast emotion: {scene_emotion}. Query: {custom_query or self.song_query or 'ambient tech'}"
        return self.scout_song_with_ai(topic_ctx, scene_emotion=scene_emotion, custom_query=custom_query)

    def sculpt_audio(
        self,
        reframed_mp4: Path,
        clip_info: Dict[str, Any],
        telemetry: Optional[Dict[str, Any]] = None,
    ) -> Path:
        """
        Stage 4: Dialogue-first audio chain (-14 LUFS) + Dual-Mode BGM placement:
        - Mode A (drop_aligned): Prosodic Whisper word anchoring, negative offset compensation (adelay),
          bounded silence vacuum, and post-drop decay.
        - Mode B (ducked_continuous): Dynamic speech-ducked BGM with calibrated dialogue volume (dlg_vol)
          and single-pass EBU R128 master normalization.
        """
        idx = clip_info["clip_id"]
        requested_mode = clip_info.get("music_mode", "ducked_continuous")
        print(f"\n[STAGE 4] DUAL-MODE AUDIO SCULPTING ({requested_mode.upper()}) - CLIP {idx}")

        mastered_wav = self.work_dir / f"mastered_audio_{idx:02d}.wav"
        if clip_info.get("edit_type") == "hype_cut":
            snapped_start = 0.0
            snapped_end = float(clip_info.get("duration_sec", 45.0))
            clip_dur = max(2.0, snapped_end)
            target_impact = float(clip_info.get("peak_impact_time", clip_dur * 0.5))
        else:
            snapped_start = float(clip_info.get("snapped_start", 0.0))
            snapped_end = float(clip_info.get("snapped_end", snapped_start + 45.0))
            clip_dur = max(2.0, float(clip_info.get("duration_sec", snapped_end - snapped_start)))
            target_impact = float(clip_info.get("peak_impact_time", snapped_start + clip_dur * 0.5)) - snapped_start

        # 1. Measure raw voice loudness before compression to calculate adaptive makeup gain
        raw_voice_db = self.dsp.verify_audio_rms(reframed_mp4)
        makeup = compute_vocal_makeup_gain(raw_voice_db)
        print(f"  [*] Vocal Raw Loudness: {raw_voice_db:.2f} dBFS (adaptive makeup={makeup:.2f}x)")

        # 1.5. Kinetic Streamer SFX Mode (Whoosh, Vine Boom, Bass Thud, no continuous song)
        if self.sfx_mode and not self.bgm_path and not self.song_query:
            print("  🎮 [SFX MODE ENGAGED] Punctuating audio with kinetic soundboard (Whoosh, Vine Boom, Bass Thud)...")
            raw_voice_wav = self.work_dir / f"raw_voice_{idx:02d}.wav"
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(reframed_mp4), "-vn", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(raw_voice_wav)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
            )
            scream_peak_sec = None
            try:
                pcm = self.dsp.extract_pcm(str(raw_voice_wav), max_duration_sec=clip_dur)
                if len(pcm) > 0:
                    sr = self.dsp.sr
                    chunk = int(sr * 0.10)
                    rms = [float(np.sqrt(np.mean(pcm[i:i+chunk] ** 2))) for i in range(0, max(0, len(pcm) - chunk), chunk)]
                    if rms:
                        peak_idx = int(np.argmax(rms))
                        scream_peak_sec = round(peak_idx * 0.10, 2)
                        print(f"  🔊 Loudest Vocal Peak Detected @ {scream_peak_sec:.2f}s")
            except Exception:
                pass

            if clip_info.get("assembled_words"):
                sfx_words = clip_info["assembled_words"]
            else:
                sfx_words = self._align_clip_words((telemetry or {}).get("words", []), snapped_start, snapped_end)

            # Map Sanji's podcast visual emphasis beats (slide/camera cuts & gesture peaks) into tasteful highlight chimes
            raw_vc = clip_info.get("visual_cues") or (telemetry or {}).get("visual_cues") or []
            adapted_vc = []
            if raw_vc:
                from types import SimpleNamespace
                for vc in raw_vc:
                    if isinstance(vc, dict) and vc.get("is_emphasis_beat"):
                        adapted_vc.append(
                            SimpleNamespace(
                                visual_category="FACECAM_MELTDOWN",
                                peak_sec=float(vc.get("peak_sec", -1.0)),
                            )
                        )

            sfx_cues = self.sfx_director.plan_streamer_sfx(
                timeline_cues=clip_info.get("timeline_cues") or [],
                sync_words=sfx_words,
                total_duration=clip_dur,
                scream_peak_sec=scream_peak_sec,
                visual_cues=adapted_vc or None,
                sfx_adjustments=clip_info.get("sfx_adjustments"),
            )
            clip_info["last_sfx_cues"] = sfx_cues
            return self.sfx_director.mix_sfx_tracks(
                streamer_wav=raw_voice_wav,
                sfx_cues=sfx_cues,
                total_duration=clip_dur,
                output_wav=mastered_wav,
            )

        # 2. Acquire per-clip curated BGM track (post-Rubik's Dataset 4) before falling back
        track: Optional[AudioCandidateTrack] = self._resolve_clip_track(clip_info)
        if track is None and (self.bgm_path or self.auto_song or self.song_query):
            track = self.scout_and_download_song(custom_query=clip_info.get("song_mood_query"))

        # Fallback if no BGM available: clean single-pass speech normalization + +3dB vocal clarity EQ
        if track is None or not Path(track.file_path).exists():
            print("  [*] No BGM track available; mastering voice stem directly to -14 LUFS.")
            af_voice_only = (
                f"highpass=f=85,equalizer=f=3200:width_type=h:width=1800:g=3.0,"
                f"acompressor=threshold=0.065:ratio=2.6:attack=15:release=180:makeup={makeup:.2f},"
                f"alimiter=limit=0.92,loudnorm=I=-14.0:TP=-1.5:LRA=11"
            )
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(reframed_mp4), "-vn", "-af", af_voice_only, "-ar", "48000", "-ac", "2", str(mastered_wav)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
            )
            return mastered_wav

        # 3. Pre-trim oversized multi-hour BGM downloads (> 8 MB) to a fast local slice around drop_second
        bgm_path_resolved = Path(track.file_path)
        try:
            if bgm_path_resolved.stat().st_size > 8_000_000:
                slice_dur = max(65.0, clip_dur + 30.0)
                drop_offset = max(0.0, float(getattr(track, "drop_second", 0.0)) - min(clip_dur * 0.6, 15.0))
                if drop_offset + slice_dur > float(getattr(track, "full_duration_sec", slice_dur + drop_offset) or (slice_dur + drop_offset)):
                    drop_offset = 0.0
                bgm_slice_wav = self.work_dir / f"bgm_trim_{idx:02d}.wav"
                trim_res = subprocess.run(
                    [
                        "ffmpeg", "-y", "-ss", f"{drop_offset:.2f}", "-t", f"{slice_dur:.2f}",
                        "-i", str(bgm_path_resolved), "-vn", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2",
                        str(bgm_slice_wav),
                    ],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30,
                )
                if trim_res.returncode == 0 and bgm_slice_wav.exists() and bgm_slice_wav.stat().st_size > 10000:
                    new_drop = max(2.0, float(getattr(track, "drop_second", 16.0)) - drop_offset)
                    track = AudioCandidateTrack(
                        name=track.name,
                        file_path=str(bgm_slice_wav),
                        artist=str(getattr(track, "artist", "AI Music Scout") or "AI Music Scout"),
                        genre=track.genre,
                        bpm=track.bpm,
                        drop_second=round(new_drop, 2),
                        full_duration_sec=round(slice_dur, 2),
                        emotional_tags=list(getattr(track, "emotional_tags", None) or ["podcast"]),
                        best_suited_scenes=list(getattr(track, "best_suited_scenes", None) or [self.video_path.stem]),
                    )
        except Exception as trim_exc:
            print(f"  [WARN] Oversized BGM trim notice ({trim_exc}); continuing with original track.")

        # Measure raw BGM loudness and calibrate dynamic dialogue & climax volumes
        raw_bgm_db = self.dsp.verify_audio_rms(track.file_path)
        dlg_vol, climax_vol = compute_bgm_gains(raw_bgm_db, profile="podcast")
        print(f"  [*] BGM Raw Loudness: {raw_bgm_db:.2f} dBFS -> speech bed={dlg_vol:.2f}, drop climax={climax_vol:.2f}")

        # 4. Mode Routing: Check for Drop Alignment with Prosodic Whisper Anchoring
        resolved_mode = requested_mode
        drop_plan: Optional[DropPlacementPlan] = None
        vac_st = 0.0
        vac_et = 0.0

        if requested_mode == "drop_aligned" and clip_info.get("peak_impact_time") is not None:
            # Extract words for prosodic alignment
            if clip_info.get("assembled_words"):
                clip_words = clip_info["assembled_words"]
            else:
                clip_words = []
                all_words = (telemetry or {}).get("words", [])
                for w in all_words:
                    ws = float(w.get("start", w.get("start_sec", 0.0)))
                    we = float(w.get("end", w.get("end_sec", ws + 0.25)))
                    if we > snapped_start and ws < snapped_end:
                        clip_words.append({
                            "word": str(w.get("word", w.get("text", ""))).strip(),
                            "start": round(max(0.0, ws - snapped_start), 3),
                            "end": round(max(0.05, we - snapped_start), 3),
                        })

            if clip_words and target_impact >= 1.0:
                # Snap impact strictly to nearest word start timestamp (avoid mid-syllable drop)
                best_idx = min(range(len(clip_words)), key=lambda i: abs(clip_words[i]["start"] - target_impact))
                rel_impact = clip_words[best_idx]["start"]
                prev_end = clip_words[best_idx - 1]["end"] if best_idx > 0 else 0.0

                # Inter-word silence vacuum (bounded by preceding word and LLM placement directive)
                vac_len = float(clip_info.get("pre_drop_vacuum_sec") or 0.35)
                vac_st = max(prev_end, rel_impact - vac_len)
                vac_et = rel_impact

                # If immediate word boundary has < 0.18s gap, nudge to the nearest natural pause within ±2.5s
                if (vac_et - vac_st) < 0.18:
                    nearby_pauses = []
                    for wi in range(1, len(clip_words)):
                        w_st = clip_words[wi]["start"]
                        w_prev_en = clip_words[wi - 1]["end"]
                        gap = w_st - w_prev_en
                        dist = abs(w_st - target_impact)
                        if dist <= 2.5 and w_st >= 1.0 and gap >= 0.12:
                            nearby_pauses.append((0 if gap >= 0.18 else 1, dist, wi, w_st, w_prev_en, gap))
                    if nearby_pauses:
                        nearby_pauses.sort(key=lambda x: (x[0], x[1]))
                        _, _, _, n_st, n_prev_en, n_gap = nearby_pauses[0]
                        rel_impact = n_st
                        vac_st = max(n_prev_en, rel_impact - vac_len)
                        vac_et = rel_impact
                        print(f"  [*] Nudged drop anchor to nearest prosodic pause: {rel_impact:.2f}s (gap={n_gap:.2f}s)")

                if (vac_et - vac_st) >= 0.12:
                    vac_dur = round(vac_et - vac_st, 3)
                else:
                    # Fast speaker with 0.00s Whisper gap: keep drop_aligned active by dipping ONLY the BGM
                    # track (never muting speech) for 0.25s right before the punchline word so the drop still hits!
                    vac_dur = min(0.28, max(0.18, vac_len))
                    vac_st = max(0.0, rel_impact - vac_dur)
                    vac_et = rel_impact
                    print(f"  [*] Fast-speaker BGM-only tension dip armed: {vac_st:.2f}s->{vac_et:.2f}s (climax drop @ {rel_impact:.2f}s)")

                drop_plan = self.audio_director.calculate_drop_alignment(
                    track=track,
                    video_impact_timestamp=rel_impact,
                    video_total_duration=clip_dur,
                    vacuum_duration_sec=vac_dur,
                    profile="podcast",
                    dlg_vol=dlg_vol,
                    climax_vol=climax_vol,
                )
            else:
                vac_len = float(clip_info.get("pre_drop_vacuum_sec") or 0.35)
                rel_impact = max(1.0, target_impact)
                vac_st = max(0.0, rel_impact - vac_len)
                vac_et = rel_impact
                drop_plan = self.audio_director.calculate_drop_alignment(
                    track=track,
                    video_impact_timestamp=rel_impact,
                    video_total_duration=clip_dur,
                    vacuum_duration_sec=vac_len,
                    profile="podcast",
                    dlg_vol=dlg_vol,
                    climax_vol=climax_vol,
                )

        # 5. Build Single-Pass FFmpeg Filtergraph (Audible, Normalized Podcast Music Mix)
        # Voice is normalized to -15 LUFS; sliced BGM is normalized to -16 LUFS before applying
        # exact podcast mix gains: bed_gain=0.28 (-27 LUFS, ~12 dB under voice — clearly audible!),
        # climax_gain=0.54 (-21 LUFS emotional swell on punchline), gentle sidechain (ratio=1.5).
        bed_gain = 0.28
        climax_gain = 0.54
        fade_out_st = max(0.0, clip_dur - 1.2)

        if resolved_mode == "drop_aligned" and drop_plan is not None:
            offset = drop_plan.song_start_offset
            bgm_delay_sec = round(max(0.0, -offset), 3) if offset < 0 else 0.0
            if bgm_delay_sec > 1.5:
                # Track's climax drops BEFORE video_impact_timestamp: build seamless 2200 Hz low-passed
                # atmospheric intro bed crossfading 0.40s into main track so exact drop lands on punchline!
                intro_src_len = min(5.0, max(1.6, float(track.full_duration_sec) * 0.25))
                main_rem_len = max(0.8, clip_dur - bgm_delay_sec + 0.6)
                bgm_source_chain = (
                    f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                    f"loudnorm=I=-16.0:TP=-1.5:LRA=11,asplit=2[bgm_i_src][bgm_m_src];"
                    f"[bgm_i_src]atrim=start=0:duration={intro_src_len:.2f},asetpts=PTS-STARTPTS,"
                    f"lowpass=f=2200,aloop=loop=-1:size=2e+09,atrim=duration={bgm_delay_sec + 0.40:.2f}[bgm_i_bed];"
                    f"[bgm_m_src]atrim=start=0,asetpts=PTS-STARTPTS,aloop=loop=-1:size=2e+09,"
                    f"atrim=duration={main_rem_len:.2f}[bgm_m_bed];"
                    f"[bgm_i_bed][bgm_m_bed]acrossfade=d=0.40:c1=tri:c2=tri,atrim=duration={clip_dur:.2f},"
                )
            elif bgm_delay_sec > 0.05:
                delay_ms = int(round(bgm_delay_sec * 1000))
                bgm_source_chain = (
                    f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                    f"atrim=start=0,asetpts=PTS-STARTPTS,aloop=loop=-1:size=2e+09,atrim=duration={clip_dur:.2f},"
                    f"loudnorm=I=-16.0:TP=-1.5:LRA=11,adelay={delay_ms}|{delay_ms},atrim=duration={clip_dur:.2f},"
                )
            else:
                bgm_source_chain = (
                    f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                    f"atrim=start={max(0.0, offset):.2f},asetpts=PTS-STARTPTS,"
                    f"aloop=loop=-1:size=2e+09,atrim=duration={clip_dur:.2f},"
                    f"loudnorm=I=-16.0:TP=-1.5:LRA=11,"
                )

            post_drop_decay = min(clip_dur, drop_plan.video_impact_timestamp + 5.0)
            vol_expr = (
                f"if(lt(t,{vac_st:.2f}), "
                f"if(lt(t,{drop_plan.video_impact_timestamp * 0.5:.2f}), {bed_gain * 0.92:.3f}, {bed_gain * 1.12:.3f}), "
                f"if(lt(t,{vac_et:.2f}), 0.060, "
                f"if(lt(t,{post_drop_decay:.2f}), {climax_gain:.3f}, {bed_gain * 1.08:.3f})))"
            )

            filter_complex = (
                f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,highpass=f=85,"
                f"equalizer=f=3200:width_type=h:width=1800:g=3.0,"
                f"acompressor=threshold=0.065:ratio=2.6:attack=15:release=180:makeup={makeup:.2f},"
                f"alimiter=limit=0.92,loudnorm=I=-15.0:TP=-1.5:LRA=11,asplit=2[voice_mix][voice_sc];"
                f"{bgm_source_chain}afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out_st:.2f}:d=1.2,"
                f"volume='{vol_expr}':eval=frame[bgm_sculpted];"
                f"[bgm_sculpted][voice_sc]sidechaincompress=threshold=0.14:ratio=1.5:attack=35:release=320[bgm_duck];"
                f"[voice_mix][bgm_duck]amix=inputs=2:duration=first:normalize=0,"
                f"loudnorm=I=-14.0:TP=-1.5:LRA=11[out]"
            )
        else:
            # Mode B: Groove-aligned continuous speech-ducked BGM (skips quiet ambient fade-in intros)
            groove_start = max(
                0.0,
                min(
                    max(0.0, track.full_duration_sec - clip_dur - 1.0),
                    track.drop_second - min(clip_dur * 0.35, 18.0),
                ),
            )
            filter_complex = (
                f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,highpass=f=85,"
                f"equalizer=f=3200:width_type=h:width=1800:g=3.0,"
                f"acompressor=threshold=0.065:ratio=2.6:attack=15:release=180:makeup={makeup:.2f},"
                f"alimiter=limit=0.92,loudnorm=I=-15.0:TP=-1.5:LRA=11,asplit=2[voice_mix][voice_sc];"
                f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"atrim=start={groove_start:.2f},asetpts=PTS-STARTPTS,"
                f"aloop=loop=-1:size=2e+09,atrim=duration={clip_dur:.2f},"
                f"loudnorm=I=-16.0:TP=-1.5:LRA=11,"
                f"afade=t=in:st=0:d=0.5,afade=t=out:st={fade_out_st:.2f}:d=1.2,"
                f"volume={bed_gain:.2f}[bgm_bed];"
                f"[bgm_bed][voice_sc]sidechaincompress=threshold=0.14:ratio=1.5:attack=35:release=320[bgm_duck];"
                f"[voice_mix][bgm_duck]amix=inputs=2:duration=first:normalize=0,"
                f"loudnorm=I=-14.0:TP=-1.5:LRA=11[out]"
            )

        cmd = [
            "ffmpeg", "-y",
            "-i", str(reframed_mp4),
            "-i", str(track.file_path),
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-ar", "48000",
            "-ac", "2",
            str(mastered_wav),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and mastered_wav.exists() and mastered_wav.stat().st_size > 1024:
            if resolved_mode == "drop_aligned" and drop_plan is not None:
                print(f"  ✅ Pause-anchored AudioDirector drop applied (offset={drop_plan.song_start_offset:.2f}s, vacuum={vac_st:.2f}s->{vac_et:.2f}s)")
            else:
                print(f"  ✅ Single-pass continuous speech-ducked BGM applied (bed={dlg_vol:.2f})")
            return mastered_wav

        print(f"  [WARN] Master audio filtergraph failed ({res.stderr[-300:] if res.stderr else 'unknown error'}); falling back to dialogue stem.")
        af_voice_only = (
            f"highpass=f=85,acompressor=threshold=0.055:ratio=2.8:attack=10:release=160:makeup={makeup:.2f},"
            f"alimiter=limit=0.92,loudnorm=I=-14.0:TP=-1.5:LRA=11"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(reframed_mp4), "-vn", "-af", af_voice_only, "-ar", "48000", "-ac", "2", str(mastered_wav)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
        return mastered_wav

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 5 & 6: KAGGLE/REMOTION CAPTIONS, MULTIPLEXING & VERIFICATION
    # ─────────────────────────────────────────────────────────────────────────

    def _align_clip_words(
        self,
        words: List[Dict[str, Any]],
        snapped_start: float,
        snapped_end: float,
    ) -> List[Dict[str, Any]]:
        aligned: List[Dict[str, Any]] = []
        for w in words:
            ws = float(w.get("start", w.get("start_sec", 0.0)))
            we = float(w.get("end", w.get("end_sec", ws + 0.25)))
            if we > snapped_start and ws < snapped_end:
                aligned.append({
                    "word": str(w.get("word", w.get("text", ""))).strip(),
                    "text": str(w.get("word", w.get("text", ""))).strip(),
                    "start": round(max(0.0, ws - snapped_start), 3),
                    "end": round(max(0.05, we - snapped_start), 3),
                })
        return [w for w in aligned if w["word"]]

    def _verify_quality(self, video_file: Path, expected_dims: Optional[str] = None) -> Dict[str, Any]:
        """
        Stage 6 Quality Gate: Validates integrated loudness (-14 LUFS ceiling, TP <= -1.5 dBTP)
        and dimensions (1080x1080 for 1:1 or 1080x1920 for 9:16).
        """
        mean_vol = -99.0
        int_lufs = -99.0
        true_peak = 0.0

        cmd_ebur = ["ffmpeg", "-i", str(video_file), "-af", "ebur128=framelog=verbose", "-f", "null", "-"]
        res_ebur = subprocess.run(cmd_ebur, capture_output=True, text=True)
        for line in (res_ebur.stderr or "").splitlines():
            if "I:" in line and "LUFS" in line:
                try:
                    int_lufs = float(line.split("I:")[1].split("LUFS")[0].strip())
                except Exception:
                    pass
            elif "Peak:" in line and "dBFS" in line:
                try:
                    true_peak = float(line.split("Peak:")[1].split("dBFS")[0].strip())
                except Exception:
                    pass

        if int_lufs == -99.0:
            cmd_vol = ["ffmpeg", "-i", str(video_file), "-af", "volumedetect", "-f", "null", "-"]
            res_vol = subprocess.run(cmd_vol, capture_output=True, text=True)
            for line in (res_vol.stderr or "").splitlines():
                if "mean_volume:" in line:
                    try:
                        mean_vol = float(line.split("mean_volume:")[1].split("dB")[0].strip())
                    except Exception:
                        pass

        res_probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", str(video_file)],
            capture_output=True, text=True,
        )
        dims = res_probe.stdout.strip() or "unknown"
        dim_ok = True
        if expected_dims and dims != "unknown":
            dim_ok = (dims == expected_dims)

        return {
            "mean_volume": mean_vol,
            "integrated_lufs": int_lufs,
            "true_peak": true_peak,
            "dimensions": dims,
            "expected_dimensions": expected_dims,
            "dim_ok": dim_ok,
        }

    def _build_draft_preview(
        self,
        reframed_mp4: Path,
        mastered_audio: Path,
        clip_info: Dict[str, Any],
    ) -> Path:
        """Muxes Stage 3 video + Stage 4 audio into uncaptioned draft MP4 for Multimodal Watch-and-Critique & Stage 5/6 reuse."""
        idx = clip_info["clip_id"]
        safe_title = re.sub(r"[^a-zA-Z0-9_\-]", "_", clip_info["title"])[:28]
        muxed_mp4 = self.work_dir / f"muxed_{idx:02d}_{safe_title}.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(reframed_mp4), "-i", str(mastered_audio),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-shortest",
                str(muxed_mp4),
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
        return muxed_mp4

    def _build_gemini_review_proxy(
        self,
        draft_mp4: Path,
        clip_info: Dict[str, Any],
    ) -> Path:
        """Creates a compact ~3-5MB 540p crf=28 proxy for watch-and-critique while preserving full 1080p draft_mp4."""
        from thousand_sunny.utils.runtime_compat import build_review_proxy_mp4
        idx = clip_info.get("clip_id", 1)
        idx_tag = f"{idx:02d}" if isinstance(idx, int) else str(idx)
        _, aspect_str, _, _ = self._resolve_caption_placement(clip_info)
        proxy_out = self.work_dir / f"review_proxy_cut{idx_tag}.mp4"
        return build_review_proxy_mp4(draft_mp4, proxy_out, aspect_ratio=aspect_str)

    def _resolve_caption_placement(self, clip_info: Dict[str, Any]) -> Tuple[int, str, str, Optional[float]]:
        """Computes unified (caption_y_percent, aspect_ratio_str, expected_dims, suki_font_cqh) for Critique & Renderer."""
        is_split = clip_info.get("layout_mode") == "split_screen"
        split_layout = clip_info.get("split_layout", self.split_layout)
        is_suki = str(self.caption_style).lower() == "suki"
        suki_font_cqh: Optional[float] = None

        if is_split:
            if split_layout == "1:1":
                caption_y, aspect_str, expected_dims = 74, "1:1", "1080x1080"
                if is_suki:
                    suki_font_cqh = 5.4
            else:
                caption_y, aspect_str, expected_dims = (43 if is_suki else 42), "9:16", "1080x1920"
                if is_suki:
                    suki_font_cqh = 3.2
        elif self.aspect_ratio == "9:16":
            caption_y, aspect_str, expected_dims = (72 if is_suki else 58), "9:16", "1080x1920"
            if is_suki:
                suki_font_cqh = 3.6
        else:
            caption_y, aspect_str, expected_dims = 74, "1:1", "1080x1080"
            if is_suki:
                suki_font_cqh = 5.4

        if clip_info.get("caption_y_percent_override") is not None:
            caption_y = int(clip_info["caption_y_percent_override"])
        return caption_y, aspect_str, expected_dims, suki_font_cqh

    def burn_captions_and_finalize(
        self,
        reframed_mp4: Path,
        mastered_audio: Path,
        clip_info: Dict[str, Any],
        telemetry: Dict[str, Any],
        prepared_muxed_mp4: Optional[Path] = None,
    ) -> Path:
        """
        Stage 5 & 6:
        - Muxes reframed video with mastered audio via -map 0:v:0 -map 1:a:0 (or reuses uncaptioned draft preview)
        - Aligns clip words & runs CaptionKeywordDetector
        - Renders captions via SanjiSukiCaptionEngine / CaptionBurner
        - Verifies loudness & ffprobe resolution
        """
        idx = clip_info["clip_id"]
        safe_title = re.sub(r"[^a-zA-Z0-9_\-]", "_", clip_info["title"])[:28]
        muxed_mp4 = self.work_dir / f"muxed_{idx:02d}_{safe_title}.mp4"
        final_mp4 = self.output_dir / f"{self.video_path.stem}_sanji_{idx:02d}_{safe_title}.mp4"

        print(f"\n[STAGE 5 & 6] CAPTIONS ({self.caption_style} / {self.caption_engine}) & FINAL MUX - CLIP {idx}")
        if prepared_muxed_mp4 and Path(prepared_muxed_mp4).exists():
            muxed_mp4 = Path(prepared_muxed_mp4)
        else:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(reframed_mp4), "-i", str(mastered_audio),
                    "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-shortest",
                    str(muxed_mp4),
                ],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
            )

        if clip_info.get("assembled_words"):
            clip_words = clip_info["assembled_words"]
        else:
            clip_words = self._align_clip_words(
                telemetry["words"], float(clip_info["snapped_start"]), float(clip_info["snapped_end"])
            )
        if not clip_words:
            # Transcribe exact window or fall back cleanly to title tokens
            tokens = clip_info["title"].split()
            step = max(0.3, float(clip_info["duration_sec"]) / max(1, len(tokens)))
            clip_words = [
                {"word": t, "text": t, "start": round(i * step, 2), "end": round((i + 1) * step, 2)}
                for i, t in enumerate(tokens)
            ]

        detected_kw = self.keyword_detector.detect(clip_words, max_keywords=8)
        all_keywords = sorted(set(detected_kw).union(clip_info.get("highlight_keywords") or []))

        caption_y, aspect_str, expected_dims, suki_font_cqh = self._resolve_caption_placement(clip_info)
        overrides: Dict[str, Any] = {"captionYPercent": caption_y}
        if suki_font_cqh is not None:
            overrides["fontSizeCqh"] = suki_font_cqh

        burned_ok: Optional[str] = None
        if str(self.caption_style).lower() == "suki" and self.caption_engine != "ass":
            try:
                burned_ok = self.suki_caption_engine.burn_suki_captions(
                    str(muxed_mp4),
                    clip_words,
                    str(final_mp4),
                    keywords=all_keywords,
                    style_overrides=overrides,
                )
            except Exception as exc:
                print(f"  [WARN] SanjiSukiCaptionEngine failed ({exc}); falling back to 2-Sword ASS...")
                burned_ok = self.caption_burner.burn_2sword_captions_fast(
                    str(muxed_mp4), clip_words, str(final_mp4), mode="podcast", aspect_ratio=aspect_str
                )
        elif self.caption_engine == "ass":
            burned_ok = self.caption_burner.burn_2sword_captions_fast(
                str(muxed_mp4), clip_words, str(final_mp4), mode="podcast", aspect_ratio=aspect_str
            )
        elif self.caption_engine == "playwright":
            try:
                burned_ok = self.caption_burner.burn_playwright_gum_gum(
                    str(muxed_mp4), clip_words, str(final_mp4), style=self.caption_style,
                    keywords=all_keywords, style_overrides=overrides,
                )
            except Exception:
                burned_ok = self.caption_burner.burn_2sword_captions_fast(
                    str(muxed_mp4), clip_words, str(final_mp4), mode="podcast", aspect_ratio=aspect_str
                )
        elif self.caption_engine == "remotion":
            try:
                burned_ok = self.caption_burner.burn_remotion_captions(
                    str(muxed_mp4), clip_words, str(final_mp4), title=clip_info["title"],
                    style=self.caption_style, mode="auto", keywords=all_keywords, style_overrides=overrides,
                )
            except Exception:
                burned_ok = self.caption_burner.burn_captions(
                    str(muxed_mp4), clip_words, str(final_mp4), title=clip_info["title"],
                    style=self.caption_style, mode="auto", keywords=all_keywords, style_overrides=overrides,
                )
        else:
            burned_ok = self.caption_burner.burn_captions(
                str(muxed_mp4), clip_words, str(final_mp4), title=clip_info["title"],
                style=self.caption_style, mode="auto", keywords=all_keywords, style_overrides=overrides,
            )

        if not burned_ok or not final_mp4.exists():
            shutil.copy2(muxed_mp4, final_mp4)

        # ── Burning Campaign Overlay Badge if Active ────────────────────────
        if self.overlay_badge and final_mp4.exists():
            final_mp4 = self._burn_campaign_overlay_badge(final_mp4, self.overlay_badge)

        # ── Generate Compliant Social Post Metadata JSON ────────────────────
        if self.campaign_adapter and final_mp4.exists():
            try:
                social_post = self.campaign_adapter.generate_social_post(
                    clip_title=clip_info.get("title", ""),
                    clip_hook=clip_info.get("transcript_preview", ""),
                    use_llm=False
                )
                meta_json_path = final_mp4.with_suffix(".json")
                meta_json_path.write_text(json.dumps(social_post, indent=2), encoding="utf-8")
                print(f"  📝 Saved Campaign Post Metadata: {meta_json_path.name}")
            except Exception as e:
                print(f"  [WARN] Could not generate campaign social post: {e}")

        q_info = self._verify_quality(final_mp4, expected_dims=expected_dims)
        lufs_str = f"{q_info['integrated_lufs']:.1f} LUFS" if q_info['integrated_lufs'] != -99.0 else f"{q_info['mean_volume']:.1f} dBFS"
        print(f"  ✅ Verified Clip {idx}: {final_mp4.name} | dims={q_info['dimensions']} (expected={expected_dims}) | loudness={lufs_str}")
        return final_mp4

    def _burn_campaign_overlay_badge(self, video_path: Path, overlay_text: str) -> Path:
        """
        Burns the top-center campaign compliance badge (e.g. 'WHOP: AF527550 (20% OFF)')
        onto the video using FFmpeg with safe-zone padding and rounded semi-transparent pill.
        """
        from thousand_sunny.utils.runtime_compat import ffmpeg_video_encoder_args
        escaped = overlay_text.replace(":", r"\:").replace("'", r"\'")
        out_badged = video_path.parent / f"badged_{video_path.name}"
        vf = f"drawtext=text='{escaped}':expansion=none:fontcolor=white:fontsize=32:box=1:boxcolor=black@0.85:boxborderw=14:x=(w-text_w)/2:y=120"
        cmd = [
            "ffmpeg", "-y", "-i", str(video_path),
            "-vf", vf, *ffmpeg_video_encoder_args("veryfast", "18"),
            "-c:a", "copy", str(out_badged)
        ]
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if res.returncode == 0 and out_badged.exists() and out_badged.stat().st_size > 1024:
            out_badged.replace(video_path)
            print(f"  🏷️ Burned Campaign Compliance Badge: '{overlay_text}'")
        return video_path

    def cleanup(self):
        if not self.keep_intermediates and self.work_dir.exists():
            for pattern in ("raw_slice_*.mp4", "reframed_*.mp4", "muxed_*.mp4", "review_proxy_*.mp4", "raw_voice_*.wav", "dialogue_*.wav", "mastered_audio_*.wav", "asr_*_16k.wav", "concat_list_*.txt", "assembly_*.mp4"):
                for f in self.work_dir.glob(pattern):
                    try:
                        f.unlink()
                    except Exception:
                        pass

    def _build_single_clip_revision_context(
        self,
        telemetry: Dict[str, Any],
    ) -> List[str]:
        """Provides compressed transcript reference anchors for SanjiMultimodalCritiqueDirector recuts."""
        sentences = self._group_words_into_sentences(telemetry.get("words") or [])
        dsp_frames = (telemetry.get("dsp_analysis") or {}).get("frames", [])
        fast_vdb = self._build_vdb_lookup(dsp_frames)
        fast_spk = self._build_speaker_lookup(telemetry.get("speaker_turns") or [])
        return SanjiPodcastTranscriptCompressor.select_salient_lines(
            sentences=sentences,
            dsp_frames=dsp_frames,
            speaker_turns=telemetry.get("speaker_turns") or [],
            scene_cuts=telemetry.get("scene_cuts"),
            visual_cues=telemetry.get("visual_cues"),
            avg_vocal_fn=fast_vdb,
            speaker_fn=fast_spk,
            max_lines=85,
            total_dur=float((telemetry.get("video_info") or {}).get("duration") or 0.0),
        )

    def run(self) -> List[str]:
        """Executes the autonomous 6-stage Sanji Podcast & Whop Content pipeline with optional Watch-and-Critique."""
        t0 = time.time()
        print("=" * 80)
        print("🍳 THOUSAND SUNNY - PODCAST & WHOP CONTENT ENGINE (SANJI)")
        print(f"   Input Video:   {self._source_url or self.video_path}")
        print(f"   Output Dir:    {self.output_dir.resolve()}")
        print(f"   Edit Mode:     {self.edit_mode.upper()}")
        print(f"   Split Screen:  {self.split_screen} (layout={self.split_layout})")
        print(f"   Audio Mode:    {'SFX Soundboard (Zoro)' if self.sfx_mode else 'Dual-Mode BGM'}")
        print(f"   Captions:      style={self.caption_style}, engine={self.caption_engine}")
        print(f"   Self-Review:   {'ON (max=' + str(self.max_iterations) + ', min_score=' + str(self.min_score) + ')' if self.self_review else 'OFF'} | Post-ASR: {'ON' if self.post_assembly_asr else 'OFF'}")
        print("=" * 80)

        # Automatic URL download if input is a web URL
        url_candidate = self._source_url or (str(self.video_path) if str(self.video_path).startswith(("http://", "https://")) else None)
        if url_candidate:
            print(f"\n[DOWNLOADER] 🌐 Detected URL input: {url_candidate}")
            print("  Downloading video automatically via Downloader (yt-dlp)...")
            downloaded = self.downloader.download(url_candidate)
            if downloaded and Path(downloaded).exists():
                self.video_path = Path(downloaded)
                self._source_url = None
                print(f"  ✅ Video Downloaded Successfully: {self.video_path.name}\n")
                if self.split_screen != "off":
                    self._detect_facecam_geometry()
                    if self.facecam_crop_box is not None and self.split_screen in ("auto", "force"):
                        self.aspect_ratio = "9:16"
                        self.split_layout = "9:16"
            else:
                raise FileNotFoundError(f"Failed to download video from {url_candidate}")

        telemetry = self.extract_telemetry()
        if self.queued_clips_override:
            planned_clips = [dict(c) for c in self.queued_clips_override]
            sentences_macro = self._group_words_into_sentences(telemetry.get("words") or [])
            episode_macro_synopsis = self._build_macro_topic_synopsis(sentences_macro)
            used_paths = set()
            for c in planned_clips:
                if c.get("edit_type") == "hype_cut" and not c.get("curated_music"):
                    self.direct_music_for_rubiks_clip(
                        c,
                        used_track_paths=used_paths,
                        episode_macro_synopsis=episode_macro_synopsis,
                    )
        else:
            planned_clips = self.plan_with_ai_director(telemetry)
        total_src_dur = float((telemetry.get("video_info") or {}).get("duration") or 600.0)
        transcript_ref = self._build_single_clip_revision_context(telemetry) if self.self_review else []

        outputs: List[str] = []
        try:
            for clip_info in planned_clips:
                idx = int(clip_info.get("clip_id", 1))
                self.multimodal_director.reset_session()
                total_passes = self.max_iterations if self.self_review else 1

                reframed: Optional[Path] = None
                mastered_audio: Optional[Path] = None
                draft_mp4: Optional[Path] = None
                needs_final_polish = False

                for iteration in range(1, total_passes + 1):
                    if clip_info.get("edit_type") == "hype_cut" and clip_info.get("shots"):
                        reframed, timeline_cues, dur = self.assemble_shots(clip_info, telemetry)
                        clip_info["timeline_cues"] = timeline_cues
                        clip_info["assembled_words"] = self.extract_assembly_words(
                            telemetry["words"], timeline_cues, assembly_mp4=reframed, clip_id=idx
                        )
                    else:
                        reframed = self.reframe_clip(clip_info, telemetry)
                        actual_dur = self._probe_media_duration(
                            reframed,
                            fallback=max(1.0, float(clip_info.get("snapped_end", 30.0)) - float(clip_info.get("snapped_start", 0.0))),
                        )
                        clip_info["duration_sec"] = round(actual_dur, 3)
                        timeline_cues = [{
                            "start_t": 0.0,
                            "end_t": round(actual_dur, 4),
                            "actual_duration": round(actual_dur, 4),
                            "shot": {
                                "shot_id": "01_continuous",
                                "role": "CONTINUOUS",
                                "start_sec": float(clip_info.get("snapped_start", 0.0)),
                                "end_sec": float(clip_info.get("snapped_end", actual_dur)),
                                "text": clip_info.get("transcript_preview", ""),
                            },
                        }]
                        clip_info["timeline_cues"] = timeline_cues
                        clip_info["assembled_words"] = self.extract_assembly_words(
                            telemetry["words"], timeline_cues, assembly_mp4=reframed, clip_id=idx
                        )

                    # Stage 4 audio executes AFTER Stage 5A post-assembly acoustic word lock
                    mastered_audio = self.sculpt_audio(reframed, clip_info, telemetry=telemetry)
                    draft_mp4 = self._build_draft_preview(reframed, mastered_audio, clip_info)

                    if not self.self_review or total_passes <= 1:
                        break

                    # Stage 4B Multimodal Taste-Test Watch-and-Critique
                    planned_cap_y, _, _, _ = self._resolve_caption_placement(clip_info)
                    critique_draft = self._build_gemini_review_proxy(draft_mp4, clip_info)
                    critique = self.multimodal_director.watch_and_critique_edit(
                        draft_video_path=critique_draft,
                        clip_info=clip_info,
                        timeline_cues=timeline_cues,
                        sfx_mode=self.sfx_mode,
                        sfx_cues=clip_info.get("last_sfx_cues"),
                        caption_y_percent=int(planned_cap_y),
                        overlay_badge=self.overlay_badge,
                        transcript_reference=transcript_ref,
                        iteration=iteration,
                        min_score=self.min_score,
                    )
                    crit_path = self.work_dir / f"{self.video_path.stem}_sanji_critique_cut{idx:02d}_iter{iteration}.json"
                    try:
                        crit_path.write_text(json.dumps(critique, indent=2), encoding="utf-8")
                    except Exception:
                        pass

                    if critique.get("skipped") or critique.get("approved"):
                        if not critique.get("skipped"):
                            print(f"  ✅ [SANJI TASTE-TEST APPROVED] Score={critique.get('overall_score', 8.5):.1f}/10 — {critique.get('critique_summary', '')[:120]}")
                        break

                    print(f"  🔄 [SANJI RECUT REQUESTED] Score={critique.get('overall_score', 7.0):.1f}/10 — {critique.get('critique_summary', '')[:140]}")
                    modified = False

                    if critique.get("caption_y_percent") and int(critique["caption_y_percent"]) != int(planned_cap_y):
                        clip_info["caption_y_percent_override"] = int(critique["caption_y_percent"])
                        modified = True

                    if critique.get("video_impact_timestamp_sec") is not None:
                        try:
                            new_imp = float(critique["video_impact_timestamp_sec"])
                            if 1.0 <= new_imp <= float(clip_info.get("duration_sec", 60.0)) - 0.5:
                                if clip_info.get("edit_type") == "hype_cut":
                                    clip_info["peak_impact_time"] = round(new_imp, 2)
                                else:
                                    clip_info["peak_impact_time"] = round(float(clip_info.get("snapped_start", 0.0)) + new_imp, 2)
                                modified = True
                        except Exception:
                            pass

                    if critique.get("sfx_adjustments"):
                        clip_info["sfx_adjustments"] = critique["sfx_adjustments"]
                        modified = True

                    if clip_info.get("edit_type") == "hype_cut" and critique.get("updated_shots"):
                        recut_shots = SanjiMultimodalCritiqueDirector.validate_revised_shots(
                            critique["updated_shots"], max_duration=total_src_dur
                        )
                        if recut_shots and sum(s["duration"] for s in recut_shots) >= 12.0:
                            clip_info["shots"] = recut_shots
                            clip_info["snapped_start"] = recut_shots[0]["start_sec"]
                            clip_info["snapped_end"] = recut_shots[-1]["end_sec"]
                            modified = True

                    rev_win = critique.get("revised_continuous_window")
                    if clip_info.get("edit_type") != "hype_cut" and isinstance(rev_win, dict):
                        try:
                            ns = max(0.0, float(rev_win.get("start_sec", clip_info["snapped_start"])))
                            ne = min(total_src_dur, float(rev_win.get("end_sec", clip_info["snapped_end"])))
                            if ne - ns >= 12.0:
                                clip_info["snapped_start"] = round(ns, 3)
                                clip_info["snapped_end"] = round(ne, 3)
                                clip_info["duration_sec"] = round(ne - ns, 3)
                                modified = True
                        except Exception:
                            pass

                    if not modified:
                        break
                    if iteration == total_passes:
                        needs_final_polish = True

                if needs_final_polish:
                    if clip_info.get("edit_type") == "hype_cut" and clip_info.get("shots"):
                        reframed, timeline_cues, _ = self.assemble_shots(clip_info, telemetry)
                        clip_info["timeline_cues"] = timeline_cues
                        clip_info["assembled_words"] = self.extract_assembly_words(
                            telemetry["words"], timeline_cues, assembly_mp4=reframed, clip_id=idx
                        )
                    else:
                        reframed = self.reframe_clip(clip_info, telemetry)
                        actual_dur = self._probe_media_duration(reframed, fallback=float(clip_info.get("duration_sec", 30.0)))
                        timeline_cues = [{
                            "start_t": 0.0,
                            "end_t": round(actual_dur, 4),
                            "actual_duration": round(actual_dur, 4),
                            "shot": {
                                "shot_id": "01_continuous",
                                "role": "CONTINUOUS",
                                "start_sec": float(clip_info.get("snapped_start", 0.0)),
                                "end_sec": float(clip_info.get("snapped_end", actual_dur)),
                                "text": clip_info.get("transcript_preview", ""),
                            },
                        }]
                        clip_info["timeline_cues"] = timeline_cues
                        clip_info["assembled_words"] = self.extract_assembly_words(
                            telemetry["words"], timeline_cues, assembly_mp4=reframed, clip_id=idx
                        )
                    mastered_audio = self.sculpt_audio(reframed, clip_info, telemetry=telemetry)
                    draft_mp4 = self._build_draft_preview(reframed, mastered_audio, clip_info)

                assert reframed is not None and mastered_audio is not None
                final_mp4 = self.burn_captions_and_finalize(
                    reframed, mastered_audio, clip_info, telemetry, prepared_muxed_mp4=draft_mp4
                )
                outputs.append(str(final_mp4))
        finally:
            self.cleanup()
            try:
                self.multimodal_director.cleanup_remote_files()
            except Exception:
                pass

        print(f"\n🍳 SANJI ENGINE COMPLETE: {len(outputs)} clip(s) generated in {time.time() - t0:.2f}s.")
        return outputs


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Thousand Sunny - Podcast & Whop Content Engine (Sanji)"
    )
    parser.add_argument("--video", "-i", type=str, default="input/podcast_ep.mp4", help="Input podcast/Whop/reaction video path")
    parser.add_argument("--output-dir", "-o", type=str, default="output/sanji", help="Output directory")
    parser.add_argument("--clips", "-c", type=int, default=3, help="Number of clips to extract (0 = auto-yield all coherent non-overlapping story arcs)")
    parser.add_argument("--edit-mode", type=str, choices=["rubiks", "continuous", "hype_cut"], default="rubiks", help="Editorial assembly mode: 'rubiks' (multi-shot Hype Cut montage) or 'continuous' (single uninterrupted slice)")
    parser.add_argument("--aspect-ratio", type=str, choices=["1:1", "9:16"], default="1:1", help="Target output aspect ratio for podcast framing")
    parser.add_argument("--bgm", type=str, default=None, help="Optional explicit background music file path")
    parser.add_argument("--auto-song", dest="auto_song", action="store_true", default=True, help="Enable automatic BGM scouting")
    parser.add_argument("--no-auto-song", dest="auto_song", action="store_false", help="Disable automatic YouTube song scouting")
    parser.add_argument("--song-query", type=str, default=None, help="Custom song search query for Dual-Mode BGM")
    parser.add_argument("--split-screen", type=str, choices=["auto", "force", "off"], default="auto", help="Split screen mode")
    parser.add_argument("--split-layout", type=str, choices=["9:16", "1:1"], default="9:16", help="Split screen container ratio")
    parser.add_argument("--caption-engine", type=str, choices=["auto", "remotion", "playwright", "ass"], default="remotion", help="Caption rendering tier")
    parser.add_argument("--style", type=str, choices=["gum_gum", "delhi", "editor_masala", "suki"], default="gum_gum", help="Caption style template (gum_gum, delhi, editor_masala, or tscaps suki)")
    parser.add_argument("--sfx-mode", dest="sfx_mode", action="store_true", default=False, help="Kinetic soundboard mode (Vine Boom, Whoosh, Bass Thud, no BGM)")
    parser.add_argument("--bgm-mode", dest="sfx_mode", action="store_false", help="Standard Dual-Mode background music scoring")
    parser.add_argument("--max-iterations", type=int, default=2, help="Max autonomous Watch-and-Critique recut cycles (default 2)")
    parser.add_argument("--min-score", type=float, default=8.5, help="Minimum Gemini multimodal review score (0-10) for approval")
    parser.add_argument("--no-self-review", dest="self_review", action="store_false", default=True, help="Disable Sanji multimodal Watch-and-Critique loop")
    parser.add_argument("--no-post-asr", dest="post_assembly_asr", action="store_false", default=True, help="Disable Stage 5A post-assembly faster-whisper acoustic sync")
    parser.add_argument("--render-limit", type=int, default=0, help="Maximum number of clips to render immediately (0 = render all; remaining clips are queued)")
    parser.add_argument("--min-duration", type=float, default=50.0, help="Target minimum assembled clip duration in seconds (default 50s)")
    parser.add_argument("--max-duration", type=float, default=90.0, help="Target maximum assembled clip duration in seconds (default 90s)")
    parser.add_argument("--use-cache", dest="use_cache", action="store_true", default=True, help="Use cached telemetry")
    parser.add_argument("--no-cache", dest="use_cache", action="store_false", help="Recompute telemetry without cache")
    parser.add_argument("--keep-intermediates", action="store_true", default=False, help="Keep temporary slices and stems")
    parser.add_argument("--model", type=str, default=None, help="Preferred LLM model ID")
    parser.add_argument("--whop", action="store_true", help="Enable Whop Campaign mode (auto-loads active brief & overlay)")
    parser.add_argument("--campaign", default=None, type=str, help="Campaign brief name or path (e.g. active_campaign_brief)")
    parser.add_argument("--overlay", default=None, type=str, help="Custom overlay text badge")
    parser.add_argument("--process-queue", action="store_true", help="Render queued clips listed in queued_clips_manifest.json")
    parser.add_argument("--queue-manifest", type=str, default=None, help="Explicit path to Sanji queued_clips_manifest.json")
    return parser


def process_queued_sanji_jobs(
    manifest_path: Optional[Union[str, Path]] = None,
    max_jobs: int = 0,
) -> List[Path]:
    """Drains pending `QUEUED_FOR_LATER` entries from Sanji `queued_clips_manifest.json` files cleanly."""
    candidates: List[Path] = []
    explicit = manifest_path or os.getenv("SANJI_QUEUE_MANIFEST", "").strip()
    if explicit:
        candidates.append(Path(explicit))
    else:
        for base in (PROJECT_ROOT / "output", Path("output")):
            if base.exists():
                candidates.extend(sorted(base.rglob("queued_clips_manifest.json")))

    deduped: List[Path] = []
    seen_resolved = set()
    for p in candidates:
        rp = str(p.resolve())
        if rp not in seen_resolved and p.exists():
            seen_resolved.add(rp)
            deduped.append(p)

    if not deduped:
        print("  [WARN] No queued_clips_manifest.json found for Sanji queue runner.")
        return []

    rendered: List[Path] = []
    remaining_budget = max(0, int(max_jobs or 0))
    for mf_path in deduped:
        try:
            doc = json.loads(mf_path.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"  [WARN] Failed reading {mf_path}: {exc}")
            continue

        pending = [c for c in (doc.get("queued_for_later") or []) if c.get("status", "QUEUED_FOR_LATER") == "QUEUED_FOR_LATER"]
        if not pending:
            continue

        batch = pending if remaining_budget <= 0 else pending[:remaining_budget]
        source_video = doc.get("source_video") or "input/podcast_ep.mp4"
        print(f"\n  🚀 [SANJI QUEUE RUNNER] Processing {len(batch)} queued Sanji clip(s) from {mf_path.name}...")

        for clip_entry in batch:
            clip_entry["status"] = "PROCESSING"
            mf_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
            try:
                eng = SanjiPodcastEngine(
                    video_path=str(source_video),
                    output_dir=str(mf_path.parent),
                    edit_mode=str(doc.get("edit_mode") or "rubiks"),
                    aspect_ratio=str(doc.get("aspect_ratio") or "1:1"),
                    split_screen=str(doc.get("split_screen") or "auto"),
                    split_layout=str(doc.get("split_layout") or "9:16"),
                    caption_style=str(doc.get("caption_style") or "gum_gum"),
                    caption_engine=str(doc.get("caption_engine") or "remotion"),
                    sfx_mode=bool(doc.get("sfx_mode", False)),
                    whop=bool(doc.get("whop_mode", False)),
                    overlay=doc.get("overlay_badge"),
                    max_iterations=int(doc.get("max_iterations", 2)),
                    min_score=float(doc.get("min_score", 8.5)),
                    self_review=bool(doc.get("self_review", True)),
                    post_assembly_asr=bool(doc.get("post_assembly_asr", True)),
                    queued_clips_override=[clip_entry],
                )
                outs = eng.run()
                if outs:
                    clip_entry["status"] = "COMPLETED"
                    clip_entry["output_path"] = str(outs[0])
                    rendered.extend(Path(o) for o in outs)
                else:
                    clip_entry["status"] = "FAILED"
                    clip_entry["error"] = "No output produced"
            except Exception as exc:
                clip_entry["status"] = "FAILED"
                clip_entry["error"] = str(exc)
            finally:
                doc["queued_count"] = sum(
                    1 for c in (doc.get("queued_for_later") or []) if c.get("status", "QUEUED_FOR_LATER") == "QUEUED_FOR_LATER"
                )
                mf_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")

            if remaining_budget > 0:
                remaining_budget -= 1
                if remaining_budget == 0:
                    return rendered

    if not rendered:
        print("  [*] No pending `QUEUED_FOR_LATER` jobs found in Sanji manifest(s).")
    return rendered


def main():
    args = build_arg_parser().parse_args()
    if args.process_queue:
        process_queued_sanji_jobs(
            manifest_path=args.queue_manifest,
            max_jobs=args.clips if args.clips > 0 else 0,
        )
        return
    engine = SanjiPodcastEngine(
        video_path=args.video,
        output_dir=args.output_dir,
        clips=args.clips,
        num_clips=args.clips,
        edit_mode=args.edit_mode,
        aspect_ratio=args.aspect_ratio,
        bgm_path=args.bgm,
        auto_song=args.auto_song,
        song_query=args.song_query,
        split_screen=args.split_screen,
        split_layout=args.split_layout,
        style=args.style,
        caption_style=args.style,
        caption_engine=args.caption_engine,
        use_cache=args.use_cache,
        keep_intermediates=args.keep_intermediates,
        model_name=args.model,
        llm_model=args.model,
        whop=args.whop,
        campaign=args.campaign,
        overlay=args.overlay,
        sfx_mode=args.sfx_mode,
        max_iterations=args.max_iterations,
        min_score=args.min_score,
        self_review=args.self_review,
        post_assembly_asr=args.post_assembly_asr,
        render_limit=args.render_limit,
        min_duration=args.min_duration,
        max_duration=args.max_duration,
    )
    engine.run()


if __name__ == "__main__":
    main()
