"""
sanji_agent_director.py - Dedicated Sanji Podcast & Whop Director Modules
=======================================================================
Isolated autonomous intelligence modules engineered strictly for Sanji's workflow
(podcasts, interviews, debates, educational courses, and Whop clipping campaigns).
Zero coupling to Luffy (anime) or Zoro (streamer chaos) modules.

Includes:
1. `SanjiPodcastVisualAnalyzer`:
   - Fast single-pass 160x90 @ 2fps FFmpeg + OpenCV scanner detecting scene/camera cuts,
     presentation/slide switches, and speaker gesture emphasis beats.
2. `SanjiPodcastTranscriptCompressor`:
   - Preserves peak-energy revelations, Q&A turn transitions, visual cut markers, and dead-air
     cues across 1-6 hour podcasts without blindly truncating everything past minute 15.
3. `SanjiMultimodalCritiqueDirector`:
   - Persistent Gemini File API (+ OpenRouter Omni fallback) Watch-and-Critique loop
     tailored to Sanji's culinary standards: complete spoken context from 0:00s, speaker/slide
     framing & Whop overlay clearance, vocal clarity, BGM/SFX timing, and cohesive pacing.
"""

import base64
import json
import os
import re
import subprocess
import time
import urllib.request
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


@dataclass
class SanjiVisualCue:
    start_sec: float
    end_sec: float
    peak_sec: float
    duration_sec: float
    kinetic_score: float
    scene_cut_count: int
    visual_category: str   # "SLIDE_OR_CUT_TRANSITION", "GESTURE_EMPHASIS", "ACTIVE_DIALOGUE", "STATIC_HEAD"
    is_emphasis_beat: bool


class SanjiPodcastVisualAnalyzer:
    """
    Lightweight OpenCV + single-pass FFmpeg visual analyzer tailored for Podcasts & Educational videos.
    Detects:
      - Visual camera-angle / slide cuts (`sim < 0.35`) for clean silent endpoint snapping
      - Speaker hand-gesture & body-language emphasis windows (`GESTURE_EMPHASIS`)
      - Static vs dynamic visual segments for smarter multi-shot Hype Cuts and SFX timing
    """

    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = Path(cache_dir) if cache_dir else Path("thousand_sunny/cache/sanji_visual_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _probe_duration(video_path: Path) -> float:
        try:
            res = subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1",
                    str(video_path),
                ],
                capture_output=True, text=True, timeout=15,
            )
            val = float((res.stdout or "").strip() or "60.0")
            return max(1.0, val)
        except Exception:
            return 60.0

    def analyze_podcast_visuals(
        self,
        video_path: str,
        fps_sample: Optional[float] = None,
        use_cache: bool = True,
        max_windows: int = 900,
    ) -> Dict[str, Any]:
        """
        Streams a single downsampled 160x90 bgr24 pipe across the source video.
        Returns `{visual_cues: [...], scene_cuts: [...], summary: {...}}`.
        """
        v_path = Path(video_path)
        if not v_path.exists():
            return {"visual_cues": [], "scene_cuts": [], "summary": {"status": "missing_video"}}

        stem = v_path.stem
        cache_file = self.cache_dir / f"{stem}_sanji_visual_cues.json"
        if use_cache and cache_file.exists():
            try:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
                if isinstance(cached, dict) and "visual_cues" in cached and "scene_cuts" in cached:
                    print(
                        f"  [+] Loaded cached Sanji Visual Cues ({len(cached['visual_cues'])} windows, "
                        f"{len(cached['scene_cuts'])} camera/slide cuts)"
                    )
                    return cached
            except Exception:
                pass

        duration = self._probe_duration(v_path)
        if fps_sample is None:
            if duration > 3600.0:
                fps_sample = 1.0
            elif duration > 1800.0:
                fps_sample = 1.5
            else:
                fps_sample = 2.0

        w, h = 160, 90
        frame_bytes = w * h * 3

        try:
            import cv2
        except Exception as exc:
            print(f"  [WARN] OpenCV unavailable for Sanji visual analysis ({exc}); continuing audio-first.")
            return {"visual_cues": [], "scene_cuts": [], "summary": {"status": "opencv_missing"}}

        print(f"  [*] Scanning Podcast Visual Dynamics (160x90 @ {fps_sample:.1f}fps) -> {v_path.name}...")
        cmd = [
            "ffmpeg", "-v", "error", "-i", str(v_path),
            "-vf", f"fps={fps_sample},scale={w}:{h}",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1",
        ]

        frame_metrics: List[Dict[str, float]] = []
        scene_cuts: List[float] = []

        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        prev_gray = None
        prev_hist = None
        f_idx = 0
        try:
            assert proc.stdout is not None
            while True:
                raw = proc.stdout.read(frame_bytes)
                if not raw or len(raw) < frame_bytes:
                    break
                bgr = np.frombuffer(raw, dtype=np.uint8).reshape((h, w, 3))
                gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
                hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
                hist = cv2.calcHist([hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
                cv2.normalize(hist, hist, 0, 1, cv2.NORM_MINMAX)

                t_sec = f_idx / fps_sample
                kin = 0.0
                is_cut = False

                if prev_gray is not None and prev_hist is not None:
                    flow = cv2.calcOpticalFlowFarneback(prev_gray, gray, None, 0.5, 2, 9, 2, 5, 1.1, 0)
                    mag, _ = cv2.cartToPolar(flow[..., 0], flow[..., 1])
                    kin = float(min(1.0, np.mean(mag) / 4.5))
                    sim = float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL))
                    if sim < 0.35:
                        is_cut = True
                        scene_cuts.append(round(t_sec, 2))

                frame_metrics.append({"t": t_sec, "kin": kin, "cut": 1.0 if is_cut else 0.0})
                prev_gray = gray
                prev_hist = hist
                f_idx += 1
        finally:
            try:
                if proc.stdout:
                    proc.stdout.close()
                proc.wait(timeout=15)
            except Exception:
                proc.kill()

        # Aggregate into 4-second windows tailored for speaker gesture & slide switch pacing
        win_sec = 4.0
        visual_cues: List[Dict[str, Any]] = []
        if frame_metrics:
            cur_st = 0.0
            while cur_st < duration and len(visual_cues) < max_windows:
                cur_en = min(duration, cur_st + win_sec)
                win_pts = [m for m in frame_metrics if cur_st <= m["t"] < cur_en]
                if win_pts:
                    avg_kin = float(np.mean([p["kin"] for p in win_pts]))
                    peak_pt = max(win_pts, key=lambda p: p["kin"])
                    cut_cnt = int(sum(1 for p in win_pts if p["cut"] > 0.5))

                    if cut_cnt >= 1:
                        cat = "SLIDE_OR_CUT_TRANSITION"
                        emph = True
                    elif avg_kin >= 0.30:
                        cat = "GESTURE_EMPHASIS"
                        emph = True
                    elif avg_kin >= 0.14:
                        cat = "ACTIVE_DIALOGUE"
                        emph = False
                    else:
                        cat = "STATIC_HEAD"
                        emph = False

                    cue = SanjiVisualCue(
                        start_sec=round(cur_st, 2),
                        end_sec=round(cur_en, 2),
                        peak_sec=round(peak_pt["t"], 2),
                        duration_sec=round(max(0.2, cur_en - cur_st), 2),
                        kinetic_score=round(avg_kin, 3),
                        scene_cut_count=cut_cnt,
                        visual_category=cat,
                        is_emphasis_beat=emph,
                    )
                    visual_cues.append(asdict(cue))
                cur_st += win_sec

        payload = {
            "visual_cues": visual_cues,
            "scene_cuts": scene_cuts,
            "summary": {
                "duration_sec": round(duration, 2),
                "fps_sampled": fps_sample,
                "windows": len(visual_cues),
                "scene_cut_count": len(scene_cuts),
            },
        }
        try:
            cache_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            pass
        print(
            f"  ✅ Sanji Visual Dynamics Complete: {len(visual_cues)} windows, "
            f"{len(scene_cuts)} camera/slide switches."
        )
        return payload


class SanjiPodcastTranscriptCompressor:
    """
    Prevents context truncation on long 1-6 hour podcasts by selecting high-information dialogue
    anchors (vocal peaks, stats/numbers, questions, speaker turns, and visual transitions) along
    with ±2 neighboring setup/payoff sentences instead of chopping off everything after line 180.
    """

    @staticmethod
    def select_salient_lines(
        sentences: List[Dict[str, Any]],
        dsp_frames: List[Dict[str, Any]],
        speaker_turns: Any,
        scene_cuts: Optional[List[float]] = None,
        visual_cues: Optional[List[Dict[str, Any]]] = None,
        avg_vocal_fn: Optional[Any] = None,
        speaker_fn: Optional[Any] = None,
        max_lines: int = 240,
        total_dur: float = 0.0,
    ) -> List[str]:
        if not sentences:
            return []

        sorted_cuts = sorted(float(c) for c in (scene_cuts or []))
        vc_sorted = sorted(
            (
                float(vc.get("start_sec", 0.0)),
                float(vc.get("end_sec", 0.0)),
                str(vc.get("visual_category", "")),
            )
            for vc in (visual_cues or [])
            if isinstance(vc, dict)
            and vc.get("visual_category") in ("GESTURE_EMPHASIS", "SLIDE_OR_CUT_TRANSITION")
        )
        vc_starts = [v[0] for v in vc_sorted]

        # Fast O(log M) DSP and speaker turn fallback indexes when no custom lookup fn is provided
        dsp_times: List[float] = []
        dsp_vals: List[float] = []
        if avg_vocal_fn is None and dsp_frames:
            paired = sorted(
                (float(f.get("time_sec", -1.0)), float(f.get("vocal_db", f.get("db", -30.0))))
                for f in dsp_frames
            )
            dsp_times = [p[0] for p in paired]
            dsp_vals = [p[1] for p in paired]

        def _fast_vdb(st: float, et: float) -> float:
            if avg_vocal_fn is not None:
                return float(avg_vocal_fn(dsp_frames, st, et))
            if not dsp_times:
                return -24.0
            i0 = bisect_left(dsp_times, st)
            i1 = bisect_right(dsp_times, et)
            if i1 <= i0:
                return -26.0
            return round(sum(dsp_vals[i0:i1]) / (i1 - i0), 1)

        turns_raw = (
            speaker_turns.get("speaker_turns", [])
            if isinstance(speaker_turns, dict)
            else (speaker_turns or [])
        )
        turns_sorted = sorted(
            (
                float(t.get("start", t.get("start_sec", 0.0))),
                float(t.get("end", t.get("end_sec", float(t.get("start", t.get("start_sec", 0.0))) + 1.0))),
                str(t.get("speaker", "SPEAKER_00")),
            )
            for t in turns_raw
            if isinstance(t, dict)
        )
        turn_starts = [t[0] for t in turns_sorted]
        max_turn_dur = max((t[1] - t[0] for t in turns_sorted), default=0.0)

        def _fast_spk(st: float, et: float) -> str:
            if speaker_fn is not None:
                return str(speaker_fn(speaker_turns, st, et))
            if not turns_sorted:
                return "SPEAKER_00"
            lo = bisect_left(turn_starts, st - max_turn_dur)
            hi = bisect_right(turn_starts, et)
            best_spk = "SPEAKER_00"
            best_ov = 0.0
            for s_t, e_t, spk_name in turns_sorted[lo:hi]:
                ov = min(et, e_t) - max(st, s_t)
                if ov > best_ov:
                    best_ov = ov
                    best_spk = spk_name
            return best_spk

        valid_entries: List[Dict[str, Any]] = []
        last_spk = None
        for idx, s in enumerate(sentences):
            st = max(0.0, float(s.get("start", 0.0)))
            et = float(s.get("end", st + 1.0))
            if total_dur > 0:
                et = min(total_dur, et)
            if et - st < 0.7 or (total_dur > 0 and st >= total_dur - 0.5):
                continue

            vdb = _fast_vdb(st, et)
            if vdb < -45.0:
                continue
            spk = _fast_spk(st, et)
            txt = str(s.get("text") or "").strip()
            has_num = bool(re.search(r"\d+|%|\$", txt))
            has_q = "?" in txt
            turn_shift = (last_spk is not None and spk != last_spk)
            last_spk = spk

            vis_tag = ""
            if sorted_cuts:
                c_pos = bisect_left(sorted_cuts, st - 0.5)
                if c_pos < len(sorted_cuts) and sorted_cuts[c_pos] <= et + 0.5:
                    vis_tag = " | CAM_CUT"
            if not vis_tag and vc_sorted:
                v_pos = bisect_left(vc_starts, st - 6.0)
                v_end = bisect_right(vc_starts, et)
                for vs, ve, vcat in vc_sorted[v_pos:v_end]:
                    if ve >= st and vs <= et:
                        vis_tag = f" | {vcat}"
                        break

            score = float(vdb)
            if vdb > -21.0:
                score += 6.0
            if has_num:
                score += 4.5
            if has_q:
                score += 3.5
            if turn_shift:
                score += 2.0
            if vis_tag:
                score += 2.5

            valid_entries.append({
                "orig_idx": idx,
                "start": st,
                "end": et,
                "spk": spk,
                "vdb": vdb,
                "tag": "PEAK" if vdb > -21.0 else ("WHISPER_CALM" if vdb < -26.0 else "TALK"),
                "vis_tag": vis_tag,
                "score": score,
                "text": txt,
            })

        if not valid_entries:
            return []

        if len(valid_entries) <= max_lines:
            chosen = valid_entries
        else:
            # Always preserve opening context, time-stratified peaks for multi-hour podcasts, and ±2 neighbors
            span_sec = max(1.0, valid_entries[-1]["end"] - valid_entries[0]["start"])
            opening_keep = 4 if span_sec >= 1200.0 else 15
            keep_pos = set(range(min(opening_keep, len(valid_entries))))
            win_back, win_fwd = (3, 5) if span_sec >= 1200.0 else (2, 3)
            if span_sec >= 1200.0 and max_lines >= 60:
                n_buckets = min(10, max(2, int(span_sec // 600.0)))
                t0 = valid_entries[0]["start"]
                bucket_w = span_sec / n_buckets
                per_bucket_cap = max(len(keep_pos), max_lines) // n_buckets
                bucket_indices: List[List[int]] = [[] for _ in range(n_buckets)]
                for i, ent in enumerate(valid_entries):
                    b_i = min(n_buckets - 1, max(0, int((ent["start"] - t0) / bucket_w)))
                    bucket_indices[b_i].append(i)
                for b_list in bucket_indices:
                    b_ranked = sorted(b_list, key=lambda i: valid_entries[i]["score"], reverse=True)
                    b_added = 0
                    for pos in b_ranked:
                        if b_added >= per_bucket_cap or len(keep_pos) >= max_lines:
                            break
                        for nbr in range(max(0, pos - win_back), min(len(valid_entries), pos + win_fwd)):
                            if nbr not in keep_pos:
                                keep_pos.add(nbr)
                                b_added += 1
            ranked_pos = sorted(range(len(valid_entries)), key=lambda i: valid_entries[i]["score"], reverse=True)
            for pos in ranked_pos:
                if len(keep_pos) >= max_lines:
                    break
                for nbr in range(max(0, pos - win_back), min(len(valid_entries), pos + win_fwd)):
                    keep_pos.add(nbr)
            chosen = [valid_entries[i] for i in sorted(keep_pos)][:max_lines]

        out_lines: List[str] = []
        prev_end = None
        for entry in chosen:
            if prev_end is not None and entry["start"] - prev_end >= 2.2:
                gap = entry["start"] - prev_end
                if gap >= 20.0:
                    out_lines.append(f"--- [CHAPTER / TIME SKIP: +{gap:.1f}s] ---")
                else:
                    out_lines.append(f"--- [PAUSE / BREATH: {gap:.1f}s] ---")
            out_lines.append(
                f"#{entry['orig_idx']:02d} [{entry['start']:6.2f}s - {entry['end']:6.2f}s | "
                f"{entry['spk']} | {entry['vdb']:.1f}dB | {entry['tag']}{entry['vis_tag']}] {entry['text']}"
            )
            prev_end = entry["end"]
        return out_lines


class SanjiMultimodalCritiqueDirector:
    """
    Sanji's Culinary Watch-and-Critique Agent (Google Gemini File API + Chat + OpenRouter Omni fallback).
    Watches and listens to `master_no_subs_cutXX.mp4` before final captions/export, auditing:
      1. 0:00 - 0:04 Context & Hook Completeness (zero confusing mid-sentence starts)
      2. Speaker / Split-Screen Framing & Overlay Badge / Caption Safe Zone Clearance
      3. Culinary Audio Balance (speech intelligibility vs BGM ducking, vacuum/drop punch, or SFX timing)
      4. Narrative Cohesiveness & Zero Dead Air
    """

    def __init__(
        self,
        model_name: str = "gemini-3-flash-preview",
        api_key: Optional[str] = None,
        openrouter_api_key: Optional[str] = None,
    ):
        self.model_name = model_name or os.getenv("GEMINI_VISION_MODEL") or os.getenv("GEMINI_MODEL_NAME", "gemini-3-flash-preview")
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.openrouter_api_key = openrouter_api_key or os.getenv("OPENROUTER_API_KEY")
        self._genai_client: Any = None
        self._chat_session: Any = None
        self._active_model_name: Optional[str] = None
        self._uploaded_files: List[str] = []

    def reset_session(self) -> None:
        self._chat_session = None

    def _model_candidates(self) -> List[str]:
        raw = [
            self._active_model_name,
            self.model_name,
            os.getenv("GEMINI_VISION_MODEL"),
            "gemini-3-flash-preview",
            "gemini-3.5-flash-lite",
            "gemini-flash-latest",
        ]
        out: List[str] = []
        for m in raw:
            if m and m not in out:
                out.append(m)
        return out

    def _ensure_client(self) -> Any:
        import google.genai as genai
        from google.genai import types as genai_types

        if self._genai_client is None:
            self._genai_client = genai.Client(
                api_key=self.api_key,
                http_options=genai_types.HttpOptions(timeout=180000),
            )
        return self._genai_client

    @staticmethod
    def _extract_json_dict(raw_text: str) -> Optional[Dict[str, Any]]:
        if not raw_text:
            return None
        cleaned = raw_text.strip()
        fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
        if fenced:
            cleaned = fenced.group(1)
        try:
            obj = json.loads(cleaned)
            return obj if isinstance(obj, dict) else None
        except Exception:
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start >= 0 and end > start:
                try:
                    obj = json.loads(cleaned[start : end + 1])
                    return obj if isinstance(obj, dict) else None
                except Exception:
                    return None
        return None

    @staticmethod
    def validate_revised_shots(
        raw_shots: Any,
        max_duration: float,
        default_speaker: str = "SPEAKER_00",
    ) -> List[Dict[str, Any]]:
        """Enforces strict forward chronology, valid bounds, and >=0.8s durations on critiqued recuts."""
        if not isinstance(raw_shots, list):
            return []
        valid: List[Dict[str, Any]] = []
        last_end = 0.0
        for idx, s in enumerate(raw_shots, 1):
            if not isinstance(s, dict):
                continue
            try:
                st = max(last_end, float(s["start_sec"]))
                en = min(max_duration, float(s["end_sec"]))
            except (KeyError, TypeError, ValueError):
                continue
            if en <= st + 0.8:
                continue
            dur = round(en - st, 2)
            last_end = en
            valid.append({
                "shot_id": str(s.get("shot_id") or f"{idx:02d}_recut"),
                "role": str(s.get("role") or ("HOOK" if idx == 1 else "BUILD")).upper(),
                "theme_color": str(s.get("theme_color") or "INSIGHT").upper(),
                "start_sec": round(st, 3),
                "end_sec": round(en, 3),
                "duration": dur,
                "speaker": str(s.get("speaker") or default_speaker),
                "vocal_db": float(s.get("vocal_db") or -20.0),
                "text": str(s.get("text") or ""),
            })
        return valid

    def watch_and_critique_edit(
        self,
        draft_video_path: Path,
        clip_info: Dict[str, Any],
        timeline_cues: List[Dict[str, Any]],
        sfx_mode: bool = False,
        sfx_cues: Optional[List[Any]] = None,
        caption_y_percent: int = 72,
        overlay_badge: Optional[str] = None,
        transcript_reference: Optional[List[str]] = None,
        iteration: int = 1,
        min_score: float = 8.5,
    ) -> Dict[str, Any]:
        """
        Uploads `master_no_subs_cutXX.mp4` for multimodal Watch-and-Critique verification.
        Skips cleanly when no API key is configured.
        """
        if not draft_video_path or not Path(draft_video_path).exists():
            return {"approved": True, "skipped": True, "overall_score": 8.5, "critique_summary": "Draft missing."}

        if not self.api_key and not self.openrouter_api_key:
            return {
                "approved": True,
                "skipped": True,
                "overall_score": 8.5,
                "caption_y_percent": caption_y_percent,
                "critique_summary": "No Gemini/OpenRouter key configured; skipping multimodal video critique.",
            }

        shots_lines = []
        for cue in timeline_cues or []:
            sh = cue.get("shot") or {}
            shots_lines.append(
                f"  - {sh.get('shot_id', sh.get('id', 'shot'))} [{sh.get('role', 'BEAT')}]: "
                f"assembled [{float(cue['start_t']):.2f}s -> {float(cue['end_t']):.2f}s] "
                f"| source [{float(sh.get('start_sec', 0)):.2f}s -> {float(sh.get('end_sec', 0)):.2f}s] "
                f"| \"{str(sh.get('text', ''))[:95]}\""
            )
        if not shots_lines:
            shots_lines.append(
                f"  - continuous [{float(clip_info.get('snapped_start', 0.0)):.2f}s -> "
                f"{float(clip_info.get('snapped_end', clip_info.get('duration_sec', 30.0))):.2f}s] "
                f"| \"{str(clip_info.get('transcript_preview', ''))[:110]}\""
            )
        shots_summary = "\n".join(shots_lines)

        if sfx_mode:
            sfx_txt = "\n".join(
                f"  - T={c.timestamp_sec:.2f}s | {c.sfx_name} (vol={c.volume:.2f}) | {c.rationale}"
                for c in (sfx_cues or [])
            ) or "  - (Vocal master only)"
            audio_info = f"MODE: SANJI KINETIC SOUNDBOARD\n{sfx_txt}"
        else:
            audio_info = (
                f"MODE: {clip_info.get('music_mode', 'ducked_continuous').upper()} "
                f"(Track: {clip_info.get('song_mood_query', 'ambient')}, "
                f"Impact @ {float(clip_info.get('peak_impact_time') or 0.0):.2f}s)"
            )

        telem_block = ""
        if transcript_reference:
            telem_block = (
                "\n=== AVAILABLE PODCAST TIMESTAMPS (IF YOU REVISE SHOTS OR WINDOW) ===\n"
                + "\n".join(transcript_reference[:85])
                + "\n"
            )

        badge_note = f" | Whop Promo Badge Top-Center: '{overlay_badge}'" if overlay_badge else ""
        critique_prompt = f"""=== SANJI CULINARY PODCAST & WHOP SELF-REVIEW (PASS {iteration}) ===
You are watching & listening to your UNCAPTIONED rendered draft (`master_no_subs.mp4`):
- Clip Title: "{clip_info.get('title', 'Podcast Insight')}"
- Edit Mode: {clip_info.get('edit_type', 'continuous')} | Layout: {clip_info.get('layout_mode', 'podcast_1x1')} | Planned Caption Y={caption_y_percent}%{badge_note}
- Audio Master:
{audio_info}

Current Timeline:
{shots_summary}
{telem_block}
AUDIT EVERY SECOND WITH SOUND ON (SANJI STANDARDS — NEVER RUIN THE SPOKEN THOUGHT):
1. CONTEXT & HOOK (0:00 - 0:04): Can a total stranger immediately understand what question or thesis is being discussed from 0.00s? Reject truncated openings ("and so...", "because of that...").
2. SPEAKER FRAMING & OVERLAY CLEARANCE: Is the active speaker's face cleanly framed (eyes/mouth visible, smooth pan)? Will captions at `caption_y_percent={caption_y_percent}%` stay legible below eyes and well below any top promo badge?
3. VOCAL CLARITY, DROP / SFX TIMING: Is speech crystal clear over background music or SFX? Does any BGM vacuum/drop or SFX clash over syllables instead of punctuating punchlines cleanly?
4. COHESIVE STORY ARC: Are all cuts from the SAME story without jarring subject jumps, dead-air stalls, or chopped words?

DECISION RULE:
- Approve (`"approved": true`) if the edit genuinely scores >= {min_score:.1f}/10.
- Otherwise set `"approved": false` and provide concrete fixes (`caption_y_percent`, `video_impact_timestamp_sec`, `sfx_adjustments`, `revised_continuous_window`, or forward-chronological `updated_shots` using source timestamps above).

Return ONLY valid JSON:
{{
  "overall_score": 8.6,
  "approved": true,
  "critique_summary": "2-3 sentence honest audit of hook context, speaker framing, audio clarity, and narrative flow.",
  "hook_notes": "Review of 0:00-0:04 context clarity",
  "framing_notes": "Review of speaker centering & safe caption Y",
  "audio_notes": "Review of voice legibility, drop/vacuum or SFX punch timing",
  "caption_y_percent": {caption_y_percent},
  "video_impact_timestamp_sec": {float(clip_info.get('peak_impact_time') or 0.0):.2f},
  "sfx_adjustments": {{
    "scream_peak_sec": null,
    "time_shift_sec": 0.0,
    "suppress_timestamps": []
  }},
  "revised_continuous_window": null,
  "updated_shots": []
}}"""

        critique_json = None
        last_err = None

        if self.api_key:
            try:
                client = self._ensure_client()
                size_mb = Path(draft_video_path).stat().st_size / (1024 * 1024)
                print(f"  🍽️  [SANJI AGENT TASTE-TEST] Uploading draft MP4 ({size_mb:.1f} MB) to Gemini File API...")
                uploaded = client.files.upload(file=str(draft_video_path))
                deadline = time.time() + 150
                while getattr(getattr(uploaded, "state", None), "name", "ACTIVE") == "PROCESSING":
                    if time.time() > deadline:
                        raise TimeoutError("Timed out waiting for Gemini File API processing.")
                    time.sleep(2.5)
                    uploaded = client.files.get(name=uploaded.name)
                if getattr(getattr(uploaded, "state", None), "name", "") == "FAILED":
                    raise RuntimeError("Gemini File API video processing failed.")

                self._uploaded_files.append(uploaded.name)
                for m_name in self._model_candidates():
                    try:
                        if self._chat_session is not None and self._active_model_name == m_name:
                            chat = self._chat_session
                        else:
                            chat = client.chats.create(model=m_name)
                        print(f"  👨‍🍳 [SANJI AGENT TASTE-TEST] {m_name} auditing context, speaker framing & audio balance...")
                        resp = chat.send_message([uploaded, critique_prompt])
                        parsed = self._extract_json_dict(resp.text or "")
                        if parsed:
                            self._chat_session = chat
                            self._active_model_name = m_name
                            critique_json = parsed
                            break
                    except Exception as m_exc:
                        last_err = m_exc
                        print(f"  [WARN] Sanji critique model ({m_name}) failed: {str(m_exc)[:140]} — trying next...")
            except Exception as exc:
                last_err = exc
                print(f"  [WARN] Gemini Sanji watch_and_critique upload/init skipped ({exc})")

        if critique_json is None and self.openrouter_api_key:
            try:
                raw_bytes = Path(draft_video_path).read_bytes()
                if len(raw_bytes) <= 18 * 1024 * 1024:
                    b64 = base64.b64encode(raw_bytes).decode("ascii")
                    print("  🍽️  [SANJI BACKUP TASTE-TEST] Inspecting draft via OpenRouter Omni...")
                    req_body = json.dumps({
                        "model": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
                        "messages": [{
                            "role": "user",
                            "content": [
                                {"type": "text", "text": critique_prompt},
                                {"type": "video_url", "video_url": {"url": f"data:video/mp4;base64,{b64}"}},
                            ],
                        }],
                        "temperature": 0.3,
                    }).encode("utf-8")
                    req = urllib.request.Request(
                        "https://openrouter.ai/api/v1/chat/completions",
                        data=req_body,
                        headers={
                            "Authorization": f"Bearer {self.openrouter_api_key}",
                            "Content-Type": "application/json",
                        },
                    )
                    with urllib.request.urlopen(req, timeout=120) as resp:
                        or_data = json.loads(resp.read().decode("utf-8"))
                        critique_json = self._extract_json_dict(or_data["choices"][0]["message"]["content"])
            except Exception as or_exc:
                last_err = f"{last_err} | OpenRouter: {or_exc}"

        if not isinstance(critique_json, dict):
            return {
                "approved": True,
                "skipped": True,
                "overall_score": 8.5,
                "caption_y_percent": caption_y_percent,
                "critique_summary": f"Self-review skipped ({last_err}). Retaining current cut.",
                "updated_shots": [],
            }

        try:
            score = float(critique_json.get("overall_score") or 8.5)
        except (TypeError, ValueError):
            score = 8.5

        approved = bool(critique_json.get("approved", True)) and (score >= min_score)

        try:
            new_cap_y = max(35, min(80, int(critique_json.get("caption_y_percent") or caption_y_percent)))
        except (TypeError, ValueError):
            new_cap_y = caption_y_percent

        sfx_adj = critique_json.get("sfx_adjustments")
        if not isinstance(sfx_adj, dict):
            sfx_adj = {}

        return {
            "approved": approved,
            "skipped": False,
            "overall_score": score,
            "critique_summary": str(critique_json.get("critique_summary") or ""),
            "hook_notes": str(critique_json.get("hook_notes") or ""),
            "framing_notes": str(critique_json.get("framing_notes") or ""),
            "audio_notes": str(critique_json.get("audio_notes") or ""),
            "caption_y_percent": new_cap_y,
            "video_impact_timestamp_sec": critique_json.get("video_impact_timestamp_sec"),
            "sfx_adjustments": sfx_adj,
            "revised_continuous_window": critique_json.get("revised_continuous_window"),
            "updated_shots": critique_json.get("updated_shots") or [],
        }

    def cleanup_remote_files(self) -> None:
        if self._genai_client is None or not self._uploaded_files:
            return
        for fname in list(self._uploaded_files):
            try:
                self._genai_client.files.delete(name=fname)
            except Exception:
                pass
        self._uploaded_files.clear()
