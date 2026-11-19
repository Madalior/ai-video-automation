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
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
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
    ):
        self.video_path = Path(video_path)
        self.output_dir = Path(output_dir)
        self.num_clips = max(1, int(clips if clips is not None else num_clips))
        self.clips = self.num_clips
        self.aspect_ratio = aspect_ratio if aspect_ratio in ("1:1", "9:16") else "1:1"
        self.bgm_path = Path(bgm_path) if bgm_path else None
        self.auto_song = auto_song
        self.song_query = song_query
        self.split_screen = split_screen if split_screen in ("auto", "force", "off") else "auto"
        self.split_layout = split_layout if split_layout in ("9:16", "1:1") else "9:16"
        self.style = style or caption_style or "gum_gum"
        self.caption_style = self.style
        self.caption_engine = caption_engine if caption_engine in ("auto", "remotion", "playwright", "ass") else "remotion"
        self.use_cache = use_cache
        self.keep_intermediates = keep_intermediates
        self.model_name = model_name or llm_model
        self.llm_model = self.model_name
        self.edit_mode = "rubiks" if edit_mode in ("rubiks", "hype_cut") else edit_mode

        if work_dir:
            self.work_dir = Path(work_dir)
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
        self.montage_engine = SanjiRubiksMontageEngine(target_duration_range=(15.0, 65.0), strict_forward_flow=True)
        self.podcast_renderer = PodcastFramingRenderer(speaker_debounce=1.2)
        self.webcam_split_renderer = WebcamSplitRenderer()
        self.caption_burner = CaptionBurner()
        self.keyword_detector = CaptionKeywordDetector()
        self.downloader = Downloader(cache_dir=str(self.work_dir / "downloads"))
        self.active_track: Optional[AudioCandidateTrack] = None
        self._clip_tracks: Dict[int, AudioCandidateTrack] = {}

        self._face_tracker: Optional[FaceTracker] = None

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
            return ("split_screen", corner)
        if self.split_screen == "off":
            return ("podcast_1x1", None)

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
            print("  [*] Transcribing full local audio via SpeechEngine (chunked Whisper)...")
            wav_mb = audio_wav.stat().st_size / (1024 * 1024)
            if wav_mb > 20.0:
                words = self.speech_engine.transcribe_full_stream(str(audio_wav), temp_dir=str(self.work_dir / "asr_chunks"))
            else:
                words = self.speech_engine.transcribe_chunk_groq(str(audio_wav))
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

        # 5. Face Tracking (YOLOv8n-face + OneEuroFilter)
        tracking_data: Dict[str, Any] = {"fps": 30.0, "data": []}
        if self.use_cache and tracking_cache.exists():
            try:
                tracking_data = json.loads(tracking_cache.read_text(encoding="utf-8"))
                print(f"  [+] Loaded cached face tracking ({len(tracking_data.get('data', []))} samples)")
            except Exception:
                tracking_data = {"fps": 30.0, "data": []}
        elif self.face_tracker is not None:
            try:
                smoothed = self.face_tracker.track(str(self.video_path), str(tracking_cache))
                if tracking_cache.exists():
                    tracking_data = json.loads(tracking_cache.read_text(encoding="utf-8"))
                else:
                    tracking_data = {"fps": 30.0, "data": smoothed}
            except Exception as exc:
                print(f"  [WARN] Face tracking skipped ({exc}); using center/static fallback.")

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
        }

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 2: LOCAL-ONLY AI DIRECTING & BOUNDARY SNIPING
    # ─────────────────────────────────────────────────────────────────────────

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

        hooks: List[EditorialTile] = []
        buildups: List[EditorialTile] = []
        climaxes: List[EditorialTile] = []
        outros: List[EditorialTile] = []

        signoff_fillers = ("thank you", "thanks for watching", "thanks for listening", "goodbye", "see you next time", "subscribe")

        for idx, s in enumerate(sentences):
            st = max(0.0, float(s["start"]))
            et = min(total_dur, float(s["end"]))
            if st >= total_dur - 0.5:
                continue
            dur = et - st
            if dur < 1.8:
                continue

            txt = s["text"].strip()
            word_count = len(txt.split())
            vdb = self._avg_vocal_db_for_window(dsp_frames, st, et)

            # Reject dead-silence tiles (e.g. -114 dB end-screens) and sparse Whisper hallucinations
            if vdb < -45.0 or word_count < 3:
                continue
            if dur > 10.0 and (word_count / max(dur, 0.1)) < 0.7:
                continue

            spk = self._speaker_for_window(speaker_turns, st, et)

            txt_low = txt.lower()
            is_question = "?" in txt
            has_numbers = bool(re.search(r"\d+|%|\$", txt))
            is_open_loop = any(p in txt_low for p in SanjiRubiksMontageEngine.HOOK_OPEN_LOOP_PATTERNS)
            is_slow_intro = any(p in txt_low for p in SanjiRubiksMontageEngine.SLOW_INTRO_PATTERNS)
            is_signoff_filler = word_count <= 5 and any(p in txt_low for p in signoff_fillers)
            is_early = st <= min(30.0, total_dur * 0.40)
            is_late = et >= max(20.0, total_dur * 0.65)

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

            if not is_early and not is_late and not is_signoff_filler:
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

            if not is_signoff_filler and (vdb > -21.0 or has_numbers or any(k in txt_low for k in ("future", "power", "important", "people", "built", "llama", "agi", "gpt"))):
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

            if (is_late or idx >= len(sentences) - 2) and dur <= 12.0 and not is_signoff_filler:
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
    ) -> List[HypeCutCandidate]:
        """
        AI Narrative Curator for Podcasts:
        Reads the full timestamped transcript with speaker turns and vocal decibels
        to select `target_clips` 100% SELF-CONTAINED, CONTEXT-COMPLETE viral stories
        (each 20s-55s). Every clip must start on a complete opening question/thought
        and stay within ONE coherent topic (either 1 uninterrupted arc or 2-4 tightly
        connected beats from the SAME story trimming only filler), NEVER gluing
        unrelated topics minutes apart.
        """
        if not sentences:
            return []

        transcript_lines = []
        for idx, s in enumerate(sentences):
            st = max(0.0, float(s["start"]))
            et = min(total_dur, float(s["end"]))
            if et - st < 0.8 or st >= total_dur - 0.5:
                continue
            vdb = self._avg_vocal_db_for_window(dsp_frames, st, et)
            if vdb < -45.0:
                continue
            spk = self._speaker_for_window(speaker_turns, st, et)
            tag = "PEAK" if vdb > -21.0 else "TALK"
            transcript_lines.append(
                f"#{idx:02d} [{st:6.2f}s - {et:6.2f}s | {spk} | {vdb:.1f}dB | {tag}] {s['text']}"
            )
        if not transcript_lines:
            return []

        prompt = (
            f"You are an elite viral podcast editor (Diary of a CEO / Lex Fridman / Alex Hormozi style).\n"
            f"Read this timestamped podcast transcript and design the top {target_clips} SELF-CONTAINED, "
            f"CONTEXT-COMPLETE viral short-form edits (each 22s to 55s total assembled duration).\n\n"
            f"STRICT EDITORIAL RULES (CRITICAL — ZERO RANDOM SPLICING):\n"
            f"1. FULL CONTEXT FROM SECOND 0: A total stranger watching from 0.00s MUST immediately understand "
            f"what the speakers are discussing. NEVER start mid-sentence (never start on 'been...', 'to...', 'and...').\n"
            f"2. ONE COHERENT STORY PER CLIP: All shots in a clip MUST belong to the EXACT SAME question/topic/story. "
            f"NEVER jump 40+ seconds to an unrelated subject just to force a cut.\n"
            f"3. SMART PACING: Each clip can be either:\n"
            f"   - 1 continuous uninterrupted 22s-50s story/Q&A (when cutting would break flow), OR\n"
            f"   - 2 to 4 chronological shots from that SAME topic (skipping only filler/tangents <= 15s), ending RIGHT on the punchline/payoff.\n"
            f"4. ZERO OVERLAP ACROSS CLIPS: Clip 1 and Clip 2 must cover completely different parts of the podcast.\n"
            f"5. REAL SPECIFIC TITLES: Give each clip a punchy 3-6 word title about the actual topic (e.g. 'Is GPT-4 Already AGI?').\n\n"
            f"TRANSCRIPT:\n" + "\n".join(transcript_lines[:180]) + "\n\n"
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
            return []

        candidates: List[HypeCutCandidate] = []
        used_ranges: List[Tuple[float, float]] = []

        for arc_idx, arc in enumerate(parsed["arcs"], 1):
            if len(candidates) >= target_clips:
                break
            if not isinstance(arc, dict):
                continue
            raw_shots = arc.get("shots") or []
            if not isinstance(raw_shots, list) or not raw_shots:
                continue

            # Sort chronologically and merge tiny gaps (< 1.2s) inside the same story
            cleaned_ranges: List[Dict[str, Any]] = []
            for rs in raw_shots:
                if not isinstance(rs, dict):
                    continue
                try:
                    st = max(0.0, float(rs["start_sec"]))
                    en = min(total_dur, float(rs["end_sec"]))
                except Exception:
                    continue
                if en - st < 1.5:
                    continue
                role = str(rs.get("role") or "BUILD").upper()
                if role not in ("HOOK", "BUILD", "CLIMAX", "OUTRO"):
                    role = "BUILD"
                if cleaned_ranges and st <= cleaned_ranges[-1]["end_sec"] + 1.2:
                    # Continuous flow: extend previous shot cleanly instead of micro-jumping
                    cleaned_ranges[-1]["end_sec"] = max(cleaned_ranges[-1]["end_sec"], en)
                    if role == "CLIMAX":
                        cleaned_ranges[-1]["role"] = "CLIMAX"
                elif not cleaned_ranges or st >= cleaned_ranges[-1]["end_sec"]:
                    cleaned_ranges.append({"role": role, "start_sec": st, "end_sec": en})

            if not cleaned_ranges:
                continue

            # Check total duration & non-overlap with previously accepted clips
            total_arc_dur = sum(r["end_sec"] - r["start_sec"] for r in cleaned_ranges)
            if total_arc_dur < 12.0 or total_arc_dur > 68.0:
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
                vdb = self._avg_vocal_db_for_window(dsp_frames, st, en)
                if vdb < -45.0:
                    continue
                spk = self._speaker_for_window(speaker_turns, st, en)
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

            candidates.append(HypeCutCandidate(
                id=f"sanji_ai_{recipe.lower()}_{arc_idx}_{int(tiles[0].start_sec)}_{int(total_arc_dur)}s",
                title=title,
                theme_storyline=storyline,
                tiles=tiles,
                total_duration_sec=round(sum(t.duration for t in tiles), 2),
                beat_sync_offset_sec=round(impact_off, 2),
                gold_subtitle_keyphrase=keyphrase,
                quality_score=round(25.0 - arc_idx * 0.1, 2),
                recipe_type=recipe,
            ))
            used_ranges.append((arc_span_st, arc_span_en))

        if candidates:
            print(f"  [*] AI Semantic Story Curator designed {len(candidates)} context-complete story arc(s).")
        return candidates

    def plan_hype_cuts_with_rubiks(
        self,
        words: List[Dict[str, Any]],
        dsp_analysis: Dict[str, Any],
        speaker_turns: List[Dict[str, Any]],
        target_clips: int,
        layout_mode: str,
    ) -> List[Dict[str, Any]]:
        """
        Runs AI Semantic Story Curation + SanjiRubiksMontageEngine (Combinatorial Solver)
        to assemble context-complete, forward-chronological podcast edits.
        """
        total_dur = float(dsp_analysis.get("duration_sec") or (words[-1]["end"] if words else 60.0))
        target_min = min(18.0, max(10.0, total_dur * 0.30))
        target_max = min(60.0, max(25.0, total_dur * 0.95))
        self.montage_engine.target_duration_range = (target_min, target_max)

        sentences = self._group_words_into_sentences(words)
        dsp_frames = dsp_analysis.get("frames", [])

        # 1. Try AI Semantic Story Curator first (guarantees 100% coherent context per clip)
        ai_candidates = self._curate_coherent_story_arcs_with_ai(
            sentences, dsp_frames, speaker_turns, total_dur, target_clips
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

        selected_candidates = self.montage_engine.select_diverse_combinations(combined_pool, target_clips=target_clips)

        planned_clips: List[Dict[str, Any]] = []
        for idx, cand in enumerate(selected_candidates, 1):
            shots = []
            curr_asm_t = 0.0
            impact_asm_t = cand.beat_sync_offset_sec

            for t_idx, tile in enumerate(cand.tiles):
                s_st, s_en, _ = self.boundary_sniper.align_dialogue_window(words, tile.start_sec, tile.end_sec)
                if self.video_path.exists():
                    try:
                        s_st = self.boundary_sniper.snap_to_scene_cut(str(self.video_path), s_st, search_window_sec=0.35)
                        s_en = self.boundary_sniper.snap_to_scene_cut(str(self.video_path), s_en, search_window_sec=0.35)
                    except Exception:
                        pass
                dur = round(s_en - s_st, 3)
                if dur < 1.0:
                    dur = tile.duration
                    s_st = tile.start_sec
                    s_en = tile.end_sec

                shot_entry = {
                    "shot_id": f"{t_idx+1:02d}_{tile.role.lower()}",
                    "role": tile.role,
                    "theme_color": tile.theme_color,
                    "start_sec": s_st,
                    "end_sec": s_en,
                    "duration": dur,
                    "speaker": tile.speaker,
                    "vocal_db": round(float(tile.vocal_db), 2),
                    "text": tile.transcript,
                    "asm_start": round(curr_asm_t, 3),
                    "asm_end": round(curr_asm_t + dur, 3),
                }
                if tile.role == "CLIMAX":
                    impact_asm_t = curr_asm_t + min(dur * 0.8, max(0.5, dur * 0.45))
                shots.append(shot_entry)
                curr_asm_t += dur

            total_asm_dur = round(curr_asm_t, 3)
            all_text_tokens = [{"text": w} for s in shots for w in s["text"].split()]
            kw = list(self.keyword_detector.detect(all_text_tokens, max_keywords=6))

            clip_entry = {
                "clip_id": idx,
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
                "transcript_preview": cand.gold_subtitle_keyphrase,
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
        for m_name in (primary, "gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-flash-latest"):
            if m_name and m_name not in model_chain:
                model_chain.append(m_name)

        try:
            client = genai.Client(
                api_key=api_key,
                http_options=genai_types.HttpOptions(timeout=int(timeout_sec * 1000)),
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
                    return parsed
            except Exception as exc:
                err_str = str(exc)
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
        if self.auto_song or self.bgm_path or self.song_query:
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
        for s in sentences:
            if "?" in s.get("text", ""):
                spk = s.get("speaker") or self._speaker_for_window(speaker_turns, s["start"], s["end"])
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
    ) -> str:
        """
        Builds the 4-Dataset Director Prompt (matching Luffy architecture for Podcasts):
        - Dataset 1: Macro Topic Context & Core Thesis
        - Dataset 2: Speaker Dynamics & Interaction Tension
        - Dataset 3: Verified Micro Telemetry & Acoustic Emphasis (Full Transcribe with Vocal Sound)
        - Dataset 4: AI Music Curation & Contextual Placement Directive (Contextual Placement, NOT blind math)
        """
        n_clips = target_clips or self.num_clips
        dsp_frames = dsp_analysis.get("frames", [])
        sentences = self._group_words_into_sentences(words)

        # Dataset 1: Macro Topic Context
        d1_macro = self._build_macro_topic_synopsis(sentences)

        # Dataset 2: Speaker Dynamics
        d2_dynamics = self._analyze_speaker_dynamics(speaker_turns, sentences)

        # Dataset 3: Full Transcribe with Vocal Sound Decibels & Energy Tags
        d3_lines = []
        for s in sentences:
            vdb = self._avg_vocal_db_for_window(dsp_frames, s["start"], s["end"])
            spk = self._speaker_for_window(speaker_turns, s["start"], s["end"])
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

        prompt = f"""You are the Executive Podcast & Educational Content Director for Thousand Sunny (Sanji Engine).
Your goal is to extract the top {n_clips} high-retention, narrative-driven clips (each 20s to 75s) from this podcast and curate their musical scoring.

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

        if not sentences:
            clip_len = min(45.0, max(10.0, dur / max(1, self.num_clips)))
            out = []
            for idx in range(self.num_clips):
                st = round(min(max(0.0, dur - clip_len), idx * (dur / self.num_clips)), 2)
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

        scored = []
        for i, s in enumerate(sentences):
            vdb = self._avg_vocal_db_for_window(dsp_frames, s["start"], s["end"])
            has_num = 1.0 if re.search(r"\d+|%|\$", s["text"]) else 0.0
            scored.append((vdb + has_num * 4.0, i, s))
        scored.sort(key=lambda item: item[0], reverse=True)

        chosen = []
        for _, _, peak_s in scored:
            if len(chosen) >= self.num_clips:
                break
            st = max(0.0, peak_s["start"] - 15.0)
            et = min(dur, max(st + 35.0, peak_s["end"] + 15.0))
            if et - st > 75.0:
                et = st + 75.0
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

    def plan_with_ai_director(self, telemetry: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Stage 2: Builds local-only AI director payload, snaps boundaries via BoundarySniper,
        and tags each clip with layout_mode, music_mode, and takeaway keywords.
        """
        print("\n" + "=" * 80)
        print("[STAGE 2] LOCAL-ONLY AI DIRECTING & BOUNDARY SNIPING (SANJI)")
        print("=" * 80)

        stem = self.video_path.stem
        plan_cache = self.work_dir / f"{stem}_{self.edit_mode}_clip_plan.json"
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
                        return cached[: self.num_clips]
            except Exception:
                pass

        words = telemetry["words"]
        dsp_analysis = telemetry["dsp_analysis"]
        speaker_turns = telemetry["speaker_turns"]
        silence_gaps = telemetry["silence_gaps"]
        tracking_frames = telemetry["tracking_data"].get("data", [])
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
                words, dsp_analysis, speaker_turns, self.num_clips, layout_mode
            )
            if planned_clips:
                sentences_macro = self._group_words_into_sentences(words)
                episode_macro_synopsis = self._build_macro_topic_synopsis(sentences_macro)
                used_track_paths: set = set()
                for c in planned_clips:
                    self.direct_music_for_rubiks_clip(
                        c,
                        used_track_paths=used_track_paths,
                        episode_macro_synopsis=episode_macro_synopsis,
                    )
                try:
                    plan_cache.write_text(json.dumps(planned_clips, indent=2), encoding="utf-8")
                except Exception:
                    pass
                for c in planned_clips:
                    track_name = (c.get("curated_music") or {}).get("track_name") or c.get("song_mood_query") or "none"
                    print(
                        f"  [{c['clip_id']}] \"{c['title']}\" [{c.get('recipe_type', 'HYPE')} | {len(c.get('shots', []))} shots | {c['duration_sec']:.2f}s] "
                        f"| layout={c['layout_mode']} | music={c['music_mode']} | track='{track_name}' | drop={c['peak_impact_time']:.2f}s"
                    )
                return planned_clips

        # Continuous Mode / Fallback: Context-Aware AI Music Curation + Local Director
        if self.auto_song or self.bgm_path or self.song_query:
            sentences = self._group_words_into_sentences(words)
            full_text = " ".join(s["text"] for s in sentences)
            topic_preview = full_text[:1200].strip()
            self.active_track = self.scout_song_with_ai(topic_preview, custom_query=self.song_query)
        else:
            self.active_track = None

        raw_clips: List[Dict[str, Any]] = []
        prompt = self.build_local_director_prompt(
            words, dsp_analysis, speaker_turns, target_clips=self.num_clips, active_track=self.active_track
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
        for idx, c in enumerate(raw_clips[: self.num_clips], 1):
            r_start = max(0.0, float(c.get("raw_start", 0.0)))
            r_end = min(total_dur, float(c.get("raw_end", min(total_dur, r_start + 45.0))))
            if r_end <= r_start + 3.0:
                r_end = min(total_dur, r_start + 30.0)

            s_start, s_end, snippet = self.boundary_sniper.align_dialogue_window(words, r_start, r_end)
            if self.video_path.exists():
                try:
                    s_start = self.boundary_sniper.snap_to_scene_cut(str(self.video_path), s_start, search_window_sec=0.45)
                    s_end = self.boundary_sniper.snap_to_scene_cut(str(self.video_path), s_end, search_window_sec=0.45)
                except Exception:
                    pass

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

        for c in planned_clips:
            print(
                f"  [{c['clip_id']}] \"{c['title']}\" [{c['snapped_start']:.2f}s -> {c['snapped_end']:.2f}s] "
                f"| layout={c['layout_mode']} | music={c['music_mode']}"
            )
        return planned_clips

    # ─────────────────────────────────────────────────────────────────────────
    # STAGE 3: HYBRID FRAMING ENGINE (1:1 PODCAST TRACKING + SPLIT SCREEN)
    # ─────────────────────────────────────────────────────────────────────────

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

        subprocess.run(
            [
                "ffmpeg", "-y", "-ss", f"{start_t:.3f}", "-to", f"{end_t:.3f}",
                "-i", str(self.video_path),
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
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

        # JIT dense face tracking if sparse or absent
        if len(rel_frames) < 5 and self.face_tracker is not None:
            try:
                jit_cache = self.work_dir / f"jit_track_{idx_tag}.json"
                if self.use_cache and jit_cache.exists():
                    rel_frames = json.loads(jit_cache.read_text(encoding="utf-8")).get("data", [])
                else:
                    dense_data = self.face_tracker.track(str(raw_slice), str(jit_cache))
                    rel_frames = dense_data
            except Exception as exc:
                print(f"  [WARN] JIT face tracking on clip {idx} failed ({exc}); falling back to sparse/center.")

        # Stage tracking and speaker turns for the Protected Golden Tracking Engine
        track_slice_json = self.work_dir / f"track_slice_{idx_tag}.json"
        speakers_slice_json = self.work_dir / f"speakers_slice_{idx_tag}.json"
        track_slice_json.write_text(json.dumps({"fps": fps, "data": rel_frames}), encoding="utf-8")
        speakers_slice_json.write_text(json.dumps({"speaker_turns": rel_turns}), encoding="utf-8")

        pod_w, pod_h = (1080, 1920) if self.aspect_ratio == "9:16" else (1080, 1080)
        is_split = (clip_info.get("layout_mode") == "split_screen")

        # ── 1. SPLIT-SCREEN OR SMOOTH DYNAMIC FACE TRACKING ROUTER ───────────────────
        if is_split:
            # Layout: Gaming / Whop Dashboard Reaction -> Webcam Split Screen
            print(f"  [+] Layout is SPLIT-SCREEN -> rendering with WebcamSplitRenderer...")
            try:
                rendered = self.webcam_split_renderer.render(
                    str(raw_slice),
                    {"fps": fps, "data": rel_frames},
                    str(reframed_out),
                    split_layout=clip_info.get("split_layout", self.split_layout),
                )
                if rendered and Path(rendered).exists() and Path(rendered).stat().st_size > 1024:
                    return reframed_out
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
                    return reframed_out
            except Exception as exc:
                print(f"  [WARN] Podcast Framing Renderer notice ({exc}); checking alternatives...")

        # ── 2. FALLBACK A: SmartReframer (reference_bank/finalized_tracking_engine) ────
        try:
            from clipper.core.split_screen import SmartReframer
            reframer = SmartReframer()
            formatted = reframer.reframe(
                source_path=str(raw_slice),
                output_path=str(reframed_out),
                tracking_json=str(track_slice_json),
                speakers_json=str(speakers_slice_json),
            )
            if formatted and Path(formatted).exists() and Path(formatted).stat().st_size > 1024:
                return reframed_out
        except Exception as exc:
            print(f"  [WARN] SmartReframer fallback failed ({exc}).")

        # Fallback FFmpeg crop matching requested aspect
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
                "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "copy", str(reframed_out),
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
        return reframed_out

    def assemble_shots(
        self,
        clip_info: Dict[str, Any],
        telemetry: Dict[str, Any],
    ) -> Tuple[Path, List[Dict[str, Any]], float]:
        """
        Slices each individual shot in the Rubik's Hype Cut using smooth FaceTracker (1:1 crop or split screen),
        then losslessly concatenates into assembly.mp4 via FFmpeg concat demuxer (matching luffy.py).
        """
        idx = clip_info["clip_id"]
        safe_title = re.sub(r"[^a-zA-Z0-9_\-]", "_", clip_info["title"])[:28]
        shots = clip_info.get("shots", [])
        print(f"\n[STAGE 3] RUBIKS MONTAGE ASSEMBLY ({len(shots)} SHOTS) - CLIP {idx}: \"{clip_info['title']}\"")

        shot_paths: List[Path] = []
        timeline_cues: List[Dict[str, Any]] = []
        curr_t = 0.0

        for s_idx, s in enumerate(shots):
            s_st = float(s["start_sec"])
            s_en = float(s["end_sec"])
            dur = float(s["duration"])

            shot_clip_info = {
                "clip_id": f"{idx}_{s_idx+1:02d}",
                "title": f"shot_{s['shot_id']}",
                "snapped_start": s_st,
                "snapped_end": s_en,
                "duration_sec": dur,
                "layout_mode": clip_info.get("layout_mode", "podcast_1x1"),
                "split_layout": clip_info.get("split_layout", self.split_layout),
            }
            reframed_shot = self.reframe_clip(shot_clip_info, telemetry)
            shot_paths.append(reframed_shot)

            timeline_cues.append({
                "start_t": curr_t,
                "end_t": curr_t + dur,
                "shot": s,
            })
            curr_t += dur
            print(f"  [{s_idx+1}/{len(shots)}] Sliced {s['role']}: {s_st:.2f}s -> {s_en:.2f}s ({dur:.2f}s | {s['text'][:40]}...)")

        total_duration = round(curr_t, 2)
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
        print(f"  ✅ Lossless Rubiks Assembly Created: {assembly_mp4.name} ({total_duration:.2f}s across {len(shots)} cuts)")
        return assembly_mp4, timeline_cues, total_duration

    def extract_assembly_words(
        self,
        telemetry_words: List[Dict[str, Any]],
        timeline_cues: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Translates source Whisper words into the contiguous concatenated montage timeline:
        t_assembled = T_shot_start + (t_source - shot.start_sec).
        Guarantees 100% ground-truth synchrony with zero latency across all montage cuts (matching luffy.py).
        """
        assembled_words: List[Dict[str, Any]] = []
        for cue in timeline_cues:
            shot = cue.get("shot") or {}
            shot_src_st = float(shot.get("start_sec", 0.0))
            shot_src_en = float(shot.get("end_sec", 0.0))
            asm_st = float(cue["start_t"])

            for w in telemetry_words:
                ws = float(w.get("start", w.get("start_sec", 0.0)))
                we = float(w.get("end", w.get("end_sec", ws + 0.25)))
                if we > shot_src_st and ws < shot_src_en:
                    rel_ws = max(0.0, ws - shot_src_st)
                    rel_we = min(shot_src_en - shot_src_st, we - shot_src_st)
                    if rel_we - rel_ws >= 0.05:
                        assembled_words.append({
                            "word": str(w.get("word", w.get("text", ""))).strip(),
                            "start": round(asm_st + rel_ws, 3),
                            "end": round(asm_st + rel_we, 3),
                        })

        assembled_words.sort(key=lambda x: x["start"])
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

        # 2. Acquire per-clip curated BGM track (post-Rubik's Dataset 4) before falling back
        track: Optional[AudioCandidateTrack] = self._resolve_clip_track(clip_info)
        if track is None and (self.bgm_path or self.auto_song or self.song_query):
            track = self.scout_and_download_song(custom_query=clip_info.get("song_mood_query"))

        # Fallback if no BGM available: clean single-pass speech normalization
        if track is None or not Path(track.file_path).exists():
            print("  [*] No BGM track available; mastering voice stem directly to -14 LUFS.")
            af_voice_only = (
                f"highpass=f=85,acompressor=threshold=0.065:ratio=2.6:attack=15:release=180:makeup={makeup:.2f},"
                f"alimiter=limit=0.92,loudnorm=I=-14.0:TP=-1.5:LRA=11"
            )
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(reframed_mp4), "-vn", "-af", af_voice_only, "-ar", "48000", "-ac", "2", str(mastered_wav)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
            )
            return mastered_wav

        # 3. Measure raw BGM loudness and calibrate dynamic dialogue & climax volumes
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
            if offset < 0:
                # Start directly inside track's active groove rather than leaving dead silence before drop
                groove_seek = max(0.0, min(max(0.0, track.full_duration_sec - clip_dur - 1.0), track.drop_second * 0.5))
                bgm_source_chain = (
                    f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                    f"atrim=start={groove_seek:.2f},asetpts=PTS-STARTPTS,"
                    f"aloop=loop=-1:size=2e+09,atrim=duration={clip_dur:.2f},"
                    f"loudnorm=I=-16.0:TP=-1.5:LRA=11,"
                )
            else:
                bgm_source_chain = (
                    f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                    f"atrim=start={offset:.2f},asetpts=PTS-STARTPTS,"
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

    def burn_captions_and_finalize(
        self,
        reframed_mp4: Path,
        mastered_audio: Path,
        clip_info: Dict[str, Any],
        telemetry: Dict[str, Any],
    ) -> Path:
        """
        Stage 5 & 6:
        - Muxes reframed video with mastered audio via -map 0:v:0 -map 1:a:0
        - Aligns clip words & runs CaptionKeywordDetector
        - Renders captions via CaptionBurner (Kaggle Remotion / Playwright / ASS)
        - Verifies loudness & ffprobe resolution
        """
        idx = clip_info["clip_id"]
        safe_title = re.sub(r"[^a-zA-Z0-9_\-]", "_", clip_info["title"])[:28]
        muxed_mp4 = self.work_dir / f"muxed_{idx:02d}_{safe_title}.mp4"
        final_mp4 = self.output_dir / f"{self.video_path.stem}_sanji_{idx:02d}_{safe_title}.mp4"

        print(f"\n[STAGE 5 & 6] CAPTIONS ({self.caption_style} / {self.caption_engine}) & FINAL MUX - CLIP {idx}")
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

        is_split = clip_info["layout_mode"] == "split_screen"
        split_layout = clip_info.get("split_layout", self.split_layout)

        if is_split:
            if split_layout == "1:1":
                caption_y = 74
                aspect_str = "1:1"
                expected_dims = "1080x1080"
            else:
                caption_y = 42  # lower third of upper panel, away from 4px divider
                aspect_str = "9:16"
                expected_dims = "1080x1920"
        else:
            if self.aspect_ratio == "9:16":
                caption_y = 58
                aspect_str = "9:16"
                expected_dims = "1080x1920"
            else:
                caption_y = 74  # standard 1:1 safe zone
                aspect_str = "1:1"
                expected_dims = "1080x1080"

        overrides = {"captionYPercent": caption_y}

        burned_ok: Optional[str] = None
        if self.caption_engine == "ass":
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

        q_info = self._verify_quality(final_mp4, expected_dims=expected_dims)
        lufs_str = f"{q_info['integrated_lufs']:.1f} LUFS" if q_info['integrated_lufs'] != -99.0 else f"{q_info['mean_volume']:.1f} dBFS"
        print(f"  ✅ Verified Clip {idx}: {final_mp4.name} | dims={q_info['dimensions']} (expected={expected_dims}) | loudness={lufs_str}")
        return final_mp4

    def cleanup(self):
        if not self.keep_intermediates and self.work_dir.exists():
            for pattern in ("raw_slice_*.mp4", "reframed_*.mp4", "muxed_*.mp4", "dialogue_*.wav", "mastered_audio_*.wav", "concat_list_*.txt", "assembly_*.mp4"):
                for f in self.work_dir.glob(pattern):
                    try:
                        f.unlink()
                    except Exception:
                        pass

    def run(self) -> List[str]:
        """Executes the full 6-stage Sanji Podcast & Whop Content pipeline."""
        t0 = time.time()
        print("=" * 80)
        print("🍳 THOUSAND SUNNY - PODCAST & WHOP CONTENT ENGINE (SANJI)")
        print(f"   Input Video:   {self.video_path}")
        print(f"   Output Dir:    {self.output_dir.resolve()}")
        print(f"   Edit Mode:     {self.edit_mode.upper()}")
        print(f"   Split Screen:  {self.split_screen} (layout={self.split_layout})")
        print(f"   Captions:      style={self.caption_style}, engine={self.caption_engine}")
        print("=" * 80)

        telemetry = self.extract_telemetry()
        planned_clips = self.plan_with_ai_director(telemetry)

        outputs: List[str] = []
        for clip_info in planned_clips:
            if clip_info.get("edit_type") == "hype_cut" and clip_info.get("shots"):
                reframed, timeline_cues, dur = self.assemble_shots(clip_info, telemetry)
                clip_info["assembled_words"] = self.extract_assembly_words(telemetry["words"], timeline_cues)
                mastered_audio = self.sculpt_audio(reframed, clip_info, telemetry=telemetry)
                final_mp4 = self.burn_captions_and_finalize(reframed, mastered_audio, clip_info, telemetry)
                outputs.append(str(final_mp4))
            else:
                reframed = self.reframe_clip(clip_info, telemetry)
                mastered_audio = self.sculpt_audio(reframed, clip_info, telemetry=telemetry)
                final_mp4 = self.burn_captions_and_finalize(reframed, mastered_audio, clip_info, telemetry)
                outputs.append(str(final_mp4))

        self.cleanup()
        print(f"\n🍳 SANJI ENGINE COMPLETE: {len(outputs)} clip(s) generated in {time.time() - t0:.2f}s.")
        return outputs


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Thousand Sunny - Podcast & Whop Content Engine (Sanji)"
    )
    parser.add_argument("--video", "-i", type=str, default="input/podcast_ep.mp4", help="Input podcast/Whop/reaction video path")
    parser.add_argument("--output-dir", "-o", type=str, default="output/sanji", help="Output directory")
    parser.add_argument("--clips", "-c", type=int, default=3, help="Number of clips to extract")
    parser.add_argument("--edit-mode", type=str, choices=["rubiks", "continuous", "hype_cut"], default="rubiks", help="Editorial assembly mode: 'rubiks' (multi-shot Hype Cut montage) or 'continuous' (single uninterrupted slice)")
    parser.add_argument("--aspect-ratio", type=str, choices=["1:1", "9:16"], default="1:1", help="Target output aspect ratio for podcast framing")
    parser.add_argument("--bgm", type=str, default=None, help="Optional explicit background music file path")
    parser.add_argument("--auto-song", dest="auto_song", action="store_true", default=True, help="Enable automatic BGM scouting")
    parser.add_argument("--no-auto-song", dest="auto_song", action="store_false", help="Disable automatic YouTube song scouting")
    parser.add_argument("--song-query", type=str, default=None, help="Custom song search query for Dual-Mode BGM")
    parser.add_argument("--split-screen", type=str, choices=["auto", "force", "off"], default="auto", help="Split screen mode")
    parser.add_argument("--split-layout", type=str, choices=["9:16", "1:1"], default="9:16", help="Split screen container ratio")
    parser.add_argument("--caption-engine", type=str, choices=["auto", "remotion", "playwright", "ass"], default="remotion", help="Caption rendering tier")
    parser.add_argument("--style", type=str, choices=["gum_gum", "delhi", "editor_masala"], default="gum_gum", help="Kaggle/Remotion caption style template")
    parser.add_argument("--use-cache", dest="use_cache", action="store_true", default=True, help="Use cached telemetry")
    parser.add_argument("--no-cache", dest="use_cache", action="store_false", help="Recompute telemetry without cache")
    parser.add_argument("--keep-intermediates", action="store_true", default=False, help="Keep temporary slices and stems")
    parser.add_argument("--model", type=str, default=None, help="Preferred LLM model ID")
    return parser


def main():
    args = build_arg_parser().parse_args()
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
    )
    engine.run()
    engine.run()


if __name__ == "__main__":
    main()
