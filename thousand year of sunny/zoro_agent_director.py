"""
thousand_sunny/zoro_agent_director.py - Dedicated Zoro Multimodal & Hybrid Signal Agents
==========================================================================================
Self-contained intelligence modules tailored strictly for Zoro (Live Streams, React VODs, IRL):
1. ZoroChatVelocityScout    - Parses live chat logs (Twitch/YouTube JSON) or derives stream banter proxy spikes.
2. ZoroVisualMotionAnalyzer - Single-pass FFmpeg + OpenCV stream optical flow (facecam reactions + gameplay chaos + cuts).
3. ZoroHybridSignalFusion   - Fuses Audio RMS + Visual Motion + Chat Velocity into hybrid hype zones & telemetry.
4. ZoroMultimodalCritiqueDirector - Persistent Gemini chat/video reviewer that watches & listens to Zoro's uncaptioned
                                    draft (master_no_subs.mp4) to audit 0-4s hooks, split-screen facecam framing,
                                    SFX timing / BGM drop sync, and speech clarity before final caption burn.
==========================================================================================
"""

from __future__ import annotations

import os
import re
import json
import time
import bisect
import base64
import subprocess
import urllib.request
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Tuple


# ─────────────────────────────────────────────────────────────────────────────
# DATA MODELS
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class ChatVelocitySpike:
    start_sec: float
    end_sec: float
    peak_sec: float
    msgs_per_sec: float
    hype_score: float
    z_score: float
    top_tokens: List[str]
    sample_messages: List[str]
    source: str  # "youtube_live_chat" | "twitch_chat_json" | "generic_chat_json" | "stream_proxy"


@dataclass
class ZoroVisualCue:
    start_sec: float
    end_sec: float
    peak_sec: float
    duration_sec: float
    kinetic_score: float
    facecam_motion: float
    gameplay_motion: float
    flash_spike: float
    motion_chaos: float
    visual_category: str  # JUMPSCARE_CHAOS | FACECAM_MELTDOWN | HIGH_MOTION_REACTION | ACTIVE_STREAM | IDLE_FILLER
    is_climax_eligible: bool


# ─────────────────────────────────────────────────────────────────────────────
# 1. STREAM CHAT VELOCITY SCOUT
# ─────────────────────────────────────────────────────────────────────────────


class ZoroChatVelocityScout:
    """
    Detects audience chat eruptions across Twitch/YouTube live chat exports.
    Supports:
      - yt-dlp *.live_chat.json (newline-delimited replayChatItemAction JSON)
      - TwitchDownloaderCLI *.chat.json / *.json ("comments" array)
      - Generic JSON list of {timestamp / start_sec / time_sec, message / text / body}
    Falls back cleanly to stream dialogue/acoustic proxy analysis when no chat file exists.
    """

    HYPE_TERMS = {
        "KEKW", "LUL", "LULW", "OMEGALUL", "POG", "POGGERS", "POGU", "MONKAS",
        "MONKAW", "ICANT", "SKULL", "DEAD", "CRYING", "NOOOO", "W", "L", "WW", "WWW",
        "CLIP", "CLIPPED", "WHAT", "WTF", "OMG", "BRO", "CRAZY", "INSANE", "HUH",
        "AYO", "AINT", "RIGGED", "SCAM", "CLUTCH", "COOKED", "RIP", "NO WAY",
        "HEART", "SCREAM", "JUMPSCARE", "DOUBTERS", "FART", "LOST"
    }

    PROXY_PATTERNS = ("chat", "doubter", "clip", "lol", "lmao", "what", "no way", "stop", "oh", "heart attack")

    @staticmethod
    def discover_chat_file(video_path: Path, explicit_chat_path: Optional[Path] = None) -> Optional[Path]:
        if explicit_chat_path and Path(explicit_chat_path).exists():
            return Path(explicit_chat_path)

        parent = video_path.parent
        stem = video_path.stem
        candidates = [
            parent / f"{stem}.live_chat.json",
            parent / f"{stem}.chat.json",
            parent / f"{stem}_chat.json",
            parent / f"{stem}.rechat.json",
            parent / f"{stem}_comments.json",
            video_path.with_suffix(".live_chat.json"),
            video_path.with_suffix(".chat.json"),
        ]
        for cand in candidates:
            if cand.exists() and cand.is_file() and cand.stat().st_size > 20:
                return cand
        return None

    def _score_message_hype(self, text: str) -> Tuple[float, List[str]]:
        if not text:
            return 0.0, []
        upper = text.upper()
        tokens = re.findall(r"[A-Z0-9']+", upper)
        matched = [t for t in tokens if t in self.HYPE_TERMS]

        score = 1.0 + (len(matched) * 1.4)
        if "?" in text or "!" in text:
            score += 0.5
        if len(text) >= 4 and upper == text and any(c.isalpha() for c in text):
            score += 0.9  # All-caps excitement
        if re.search(r"(.)\1{3,}", upper):
            score += 0.8  # Stretched laugh / scream ("NOOOO", "HAHAHAHA")
        if any(e in text for e in ("💀", "😭", "😂", "🔥", "😱", "🗣️")):
            score += 1.0
        return score, matched

    def _parse_chat_messages(self, chat_file: Path) -> Tuple[List[Tuple[float, str]], str]:
        messages: List[Tuple[float, str]] = []
        raw_text = chat_file.read_text(encoding="utf-8", errors="ignore").strip()
        if not raw_text:
            return messages, "generic_chat_json"

        # Case 1: Full JSON document (TwitchDownloader or generic array/dict)
        if raw_text.startswith("{") or raw_text.startswith("["):
            try:
                data = json.loads(raw_text)
                if isinstance(data, dict) and isinstance(data.get("comments"), list):
                    for item in data["comments"]:
                        if not isinstance(item, dict):
                            continue
                        t = float(item.get("content_offset_seconds", item.get("offset", 0.0)))
                        msg_obj = item.get("message") or {}
                        txt = msg_obj.get("body", "") if isinstance(msg_obj, dict) else str(msg_obj)
                        if t >= 0.0 and txt:
                            messages.append((t, str(txt).strip()))
                    if messages:
                        return messages, "twitch_chat_json"

                records = data if isinstance(data, list) else data.get("messages", data.get("items", []))
                if isinstance(records, list):
                    for rec in records:
                        if not isinstance(rec, dict):
                            continue
                        t = float(
                            rec.get(
                                "timestamp",
                                rec.get("time_sec", rec.get("start_sec", rec.get("offset", -1.0)))
                            )
                        )
                        txt = str(rec.get("text") or rec.get("message") or rec.get("body") or "").strip()
                        if t >= 0.0 and txt:
                            messages.append((t, txt))
                    if messages:
                        return messages, "generic_chat_json"
            except Exception:
                pass

        # Case 2: YouTube yt-dlp JSONL (one replayChatItemAction per line)
        for line in raw_text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            action = obj.get("replayChatItemAction")
            if isinstance(action, dict):
                offset_ms = action.get("videoOffsetTimeMsec")
                if offset_ms is None:
                    continue
                t_sec = max(0.0, float(offset_ms) / 1000.0)
                for act in action.get("actions", []):
                    item = (act.get("addChatItemAction") or {}).get("item") or {}
                    renderer = item.get("liveChatTextMessageRenderer") or item.get("liveChatPaidMessageRenderer") or {}
                    runs = (renderer.get("message") or {}).get("runs") or []
                    parts = [r.get("text", "") or ((r.get("emoji") or {}).get("shortcuts") or [""])[0] for r in runs if isinstance(r, dict)]
                    txt = "".join(parts).strip()
                    if txt:
                        messages.append((t_sec, txt))
            elif isinstance(obj, dict) and ("text" in obj or "message" in obj or "body" in obj):
                t_sec = float(obj.get("timestamp", obj.get("time_sec", obj.get("content_offset_seconds", -1.0))))
                txt = str(obj.get("text") or obj.get("message") or obj.get("body") or "").strip()
                if t_sec >= 0.0 and txt:
                    messages.append((t_sec, txt))

        return messages, ("youtube_live_chat" if messages else "generic_chat_json")

    def analyze_chat_velocity(
        self,
        video_path: Path,
        duration_sec: float,
        dialogues: Optional[List[Dict[str, Any]]] = None,
        dsp_zones: Optional[List[Dict[str, Any]]] = None,
        explicit_chat_path: Optional[Path] = None,
        window_sec: float = 4.0,
        step_sec: float = 2.0,
    ) -> Tuple[List[ChatVelocitySpike], str]:
        """
        Extracts audience hype surges either from real sidecar VOD chat exports or, when unavailable,
        derives a transparent stream banter / chat-call acoustic proxy so hybrid scoring remains unified.
        """
        chat_file = self.discover_chat_file(video_path, explicit_chat_path)
        if chat_file is not None:
            parsed, source_label = self._parse_chat_messages(chat_file)
            if parsed:
                import numpy as np

                parsed.sort(key=lambda x: x[0])
                times = [p[0] for p in parsed]
                max_t = max(duration_sec, times[-1] + 1.0)

                win_scores: List[Tuple[float, float, float, float, List[str], List[str]]] = []
                t_cur = 0.0
                while t_cur < max_t:
                    w_end = min(max_t, t_cur + window_sec)
                    lo = bisect.bisect_left(times, t_cur)
                    hi = bisect.bisect_right(times, w_end)
                    bucket = parsed[lo:hi]
                    dur = max(1.0, w_end - t_cur)
                    mps = len(bucket) / dur

                    total_hype = 0.0
                    token_counts: Dict[str, int] = {}
                    samples: List[str] = []
                    for _, msg in bucket:
                        sc, matched = self._score_message_hype(msg)
                        total_hype += sc
                        for tok in matched:
                            token_counts[tok] = token_counts.get(tok, 0) + 1
                        if len(samples) < 3 and len(msg) <= 90:
                            samples.append(msg)

                    hype_rate = total_hype / dur
                    top_toks = [k for k, _ in sorted(token_counts.items(), key=lambda x: x[1], reverse=True)[:5]]
                    win_scores.append((t_cur, w_end, mps, hype_rate, top_toks, samples))
                    t_cur += step_sec

                rates = [w[3] for w in win_scores]
                mean_r = float(np.mean(rates)) if rates else 0.0
                std_r = max(0.25, float(np.std(rates))) if rates else 1.0

                raw_spikes: List[ChatVelocitySpike] = []
                for st, en, mps, rate, top_toks, samples in win_scores:
                    z = (rate - mean_r) / std_r
                    if z >= 1.35 and rate > 0.4:
                        raw_spikes.append(ChatVelocitySpike(
                            start_sec=round(st, 2),
                            end_sec=round(en, 2),
                            peak_sec=round((st + en) / 2.0, 2),
                            msgs_per_sec=round(mps, 2),
                            hype_score=round(rate, 2),
                            z_score=round(z, 2),
                            top_tokens=top_toks,
                            sample_messages=samples,
                            source=source_label
                        ))

                merged = self._merge_overlapping_spikes(raw_spikes)
                print(
                    f"  💬 [CHAT VELOCITY SCOUT] Parsed {len(parsed)} chat messages from {chat_file.name} "
                    f"-> {len(merged)} viral chat surge window(s)"
                )
                return merged, source_label

        # Proxy path when VOD lacks external chat export
        proxy_spikes: List[ChatVelocitySpike] = []
        for d in (dialogues or []):
            txt = str(d.get("text") or "").strip()
            if not txt:
                continue
            low = txt.lower()
            hits = [kw for kw in self.PROXY_PATTERNS if kw in low]
            is_loud = bool(d.get("is_loud_peak"))
            if hits or is_loud:
                st = float(d.get("start_sec", 0.0))
                en = float(d.get("end_sec", st + 1.5))
                sc = round(1.2 * len(hits) + (2.0 if is_loud else 0.0) + (0.6 if "!" in txt or "?" in txt else 0.0), 2)
                if sc >= 1.5:
                    proxy_spikes.append(ChatVelocitySpike(
                        start_sec=round(st, 2),
                        end_sec=round(en, 2),
                        peak_sec=round((st + en) / 2.0, 2),
                        msgs_per_sec=0.0,
                        hype_score=sc,
                        z_score=round(min(3.5, sc / 1.5), 2),
                        top_tokens=[h.upper() for h in hits[:4]] or (["SCREAM"] if is_loud else []),
                        sample_messages=[txt[:80]],
                        source="stream_proxy"
                    ))

        merged_proxy = self._merge_overlapping_spikes(proxy_spikes)
        return merged_proxy, "stream_proxy"

    @staticmethod
    def _merge_overlapping_spikes(spikes: List[ChatVelocitySpike], gap_sec: float = 3.0) -> List[ChatVelocitySpike]:
        if not spikes:
            return []
        ordered = sorted(spikes, key=lambda s: s.start_sec)
        merged: List[ChatVelocitySpike] = [ordered[0]]
        for cur in ordered[1:]:
            prev = merged[-1]
            if cur.start_sec <= prev.end_sec + gap_sec:
                prev.end_sec = max(prev.end_sec, cur.end_sec)
                if cur.hype_score > prev.hype_score:
                    prev.hype_score = cur.hype_score
                    prev.peak_sec = cur.peak_sec
                    prev.msgs_per_sec = max(prev.msgs_per_sec, cur.msgs_per_sec)
                    prev.z_score = max(prev.z_score, cur.z_score)
                for tok in cur.top_tokens:
                    if tok not in prev.top_tokens and len(prev.top_tokens) < 6:
                        prev.top_tokens.append(tok)
                for msg in cur.sample_messages:
                    if msg not in prev.sample_messages and len(prev.sample_messages) < 3:
                        prev.sample_messages.append(msg)
            else:
                merged.append(cur)
        return merged


# ─────────────────────────────────────────────────────────────────────────────
# 2. STANDALONE ZORO STREAM VISUAL MOTION ANALYZER
# ─────────────────────────────────────────────────────────────────────────────


class ZoroVisualMotionAnalyzer:
    """
    Standalone stream-native OpenCV + single-pass FFmpeg visual analyzer for Zoro.
    Extracts downsampled 160x90 @ 2fps frames in ONE pipe to measure:
      - Overall motion kinetic energy & directional flow entropy (Farneback optical flow)
      - Luminance / flash deltas (catches silent horror jumpscares & explosions)
      - Webcam reaction flux vs gameplay flux when facecam_crop_box is known
      - Histogram scene-cut landmarks
    Zero dependency on Luffy or core visual analyzers.
    """

    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = Path(cache_dir) if cache_dir else Path("temp/zoro_visual_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _probe_dimensions(video_path: Path) -> Tuple[int, int, float]:
        try:
            res = subprocess.run(
                [
                    "ffprobe", "-v", "error", "-select_streams", "v:0",
                    "-show_entries", "stream=width,height",
                    "-show_entries", "format=duration",
                    "-of", "json", str(video_path)
                ],
                capture_output=True, text=True, timeout=15
            )
            data = json.loads(res.stdout or "{}")
            st0 = (data.get("streams") or [{}])[0]
            vw = int(st0.get("width") or 1280)
            vh = int(st0.get("height") or 720)
            dur = float((data.get("format") or {}).get("duration") or 60.0)
            return max(1, vw), max(1, vh), max(1.0, dur)
        except Exception:
            return 1280, 720, 60.0

    @staticmethod
    def _scale_box(
        box: Optional[Tuple[int, int, int, int]],
        src_w: int,
        src_h: int,
        dst_w: int,
        dst_h: int
    ) -> Optional[Tuple[int, int, int, int]]:
        if not box:
            return None
        bw, bh, bx, by = box
        x1 = max(0, min(dst_w - 2, int(round(bx * dst_w / src_w))))
        y1 = max(0, min(dst_h - 2, int(round(by * dst_h / src_h))))
        x2 = max(x1 + 2, min(dst_w, int(round((bx + bw) * dst_w / src_w))))
        y2 = max(y1 + 2, min(dst_h, int(round((by + bh) * dst_h / src_h))))
        return (x1, y1, x2, y2)

    @staticmethod
    def _classify_stream_window(
        st: float,
        en: float,
        pk: float,
        kin: float,
        cam_m: float,
        game_m: float,
        flash: float,
        chaos: float
    ) -> ZoroVisualCue:
        if flash >= 0.38 or (kin >= 0.58 and chaos >= 0.40):
            category = "JUMPSCARE_CHAOS"
            eligible = True
        elif cam_m >= 0.36 and cam_m >= game_m * 1.15:
            category = "FACECAM_MELTDOWN"
            eligible = True
        elif kin >= 0.40:
            category = "HIGH_MOTION_REACTION"
            eligible = True
        elif kin >= 0.18 or cam_m >= 0.18:
            category = "ACTIVE_STREAM"
            eligible = False
        else:
            category = "IDLE_FILLER"
            eligible = False

        return ZoroVisualCue(
            start_sec=round(st, 2),
            end_sec=round(en, 2),
            peak_sec=round(pk, 2),
            duration_sec=round(max(0.1, en - st), 2),
            kinetic_score=round(min(1.0, kin), 3),
            facecam_motion=round(min(1.0, cam_m), 3),
            gameplay_motion=round(min(1.0, game_m), 3),
            flash_spike=round(min(1.0, flash), 3),
            motion_chaos=round(min(1.0, chaos), 3),
            visual_category=category,
            is_climax_eligible=eligible
        )

    def analyze_stream_motion(
        self,
        video_path: Path,
        segment_sec: float = 4.0,
        facecam_crop_box: Optional[Tuple[int, int, int, int]] = None,
        game_crop_box: Optional[Tuple[int, int, int, int]] = None,
        use_cache: bool = True,
        sample_fps: float = 2.0,
        width: int = 160,
        height: int = 90
    ) -> Tuple[List[ZoroVisualCue], List[float]]:
        """
        Runs ONE lightweight FFmpeg pipe over video_path and classifies fixed/sliding stream windows.
        Returns (visual_cues, visual_scene_cuts).
        """
        cache_path = self.cache_dir / f"{video_path.stem}_zoro_visual_cues.json"
        if use_cache and cache_path.exists() and cache_path.stat().st_size > 50:
            try:
                payload = json.loads(cache_path.read_text(encoding="utf-8"))
                cues = [ZoroVisualCue(**c) for c in payload.get("cues", [])]
                cuts = [float(x) for x in payload.get("scene_cuts", [])]
                if cues:
                    print(f"  [+] Ingesting cached Zoro Visual Motion telemetry: {cache_path.name} ({len(cues)} windows)")
                    return cues, cuts
            except Exception:
                pass

        if not video_path.exists():
            return [], []

        import cv2
        import numpy as np

        src_w, src_h, total_dur = self._probe_dimensions(video_path)
        cam_rect = self._scale_box(facecam_crop_box, src_w, src_h, width, height)
        game_rect = self._scale_box(game_crop_box, src_w, src_h, width, height)

        # For multi-hour VODs, reduce fps smoothly to stay fast while capturing every beat
        eff_fps = sample_fps
        if total_dur > 7200.0:
            eff_fps = 0.5
        elif total_dur > 3600.0:
            eff_fps = 1.0
        elif total_dur > 1800.0:
            eff_fps = 1.5

        print(f"  [*] Zoro Visual Motion Scan ({total_dur:.1f}s @ {eff_fps:.1f}fps, {width}x{height} single FFmpeg pipe)...")

        frame_bytes = width * height * 3
        cmd = ["ffmpeg", "-v", "error"]
        if total_dur > 3600.0:
            # Skip B/P frames on 1h+ VODs so 4h-6h scans finish in ~1 min instead of ~25 min
            cmd.extend(["-skip_frame", "nokey"])
        cmd.extend([
            "-i", str(video_path),
            "-vf", f"fps={eff_fps},scale={width}:{height}",
            "-f", "rawvideo",
            "-pix_fmt", "bgr24",
            "-"
        ])

        samples: List[Tuple[float, float, float, float, float, float]] = []
        scene_cuts: List[float] = []

        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        prev_frame = None
        prev_gray = None
        prev_hist = None
        frame_idx = 0

        try:
            while True:
                raw = proc.stdout.read(frame_bytes)
                if not raw or len(raw) < frame_bytes:
                    break
                frame = np.frombuffer(raw, dtype=np.uint8).reshape((height, width, 3))
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                hist = cv2.calcHist([gray], [0], None, [32], [0, 256])
                cv2.normalize(hist, hist)

                if prev_frame is not None and prev_gray is not None and prev_hist is not None:
                    t_sec = frame_idx / eff_fps
                    sim = float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL))
                    lum_delta = abs(float(np.mean(gray)) - float(np.mean(prev_gray))) / 65.0

                    if sim < 0.35:
                        scene_cuts.append(round(t_sec, 3))

                    diff_full = np.abs(prev_frame.astype(np.float32) - frame.astype(np.float32))
                    mean_diff = float(np.mean(diff_full))

                    cam_m = mean_diff / 48.0
                    if cam_rect is not None:
                        x1, y1, x2, y2 = cam_rect
                        cam_m = float(np.mean(diff_full[y1:y2, x1:x2])) / 42.0

                    game_m = mean_diff / 55.0
                    if game_rect is not None:
                        x1, y1, x2, y2 = game_rect
                        game_m = float(np.mean(diff_full[y1:y2, x1:x2])) / 52.0

                    if sim >= 0.20:
                        flow = cv2.calcOpticalFlowFarneback(
                            prev_gray, gray, None,
                            pyr_scale=0.5, levels=2, winsize=9,
                            iterations=2, poly_n=5, poly_sigma=1.1, flags=0
                        )
                        mag, ang = cv2.cartToPolar(flow[..., 0], flow[..., 1])
                        mean_flow = float(np.mean(mag))
                        kin = min(1.0, (min(1.0, mean_diff / 68.0) * 0.55) + (min(1.0, mean_flow / 3.0) * 0.45))

                        sig_ang = ang[mag > 0.5]
                        if len(sig_ang) > 15:
                            ahist, _ = np.histogram(sig_ang, bins=8, range=(0, 2 * np.pi))
                            probs = ahist / (np.sum(ahist) + 1e-6)
                            ent = -np.sum(probs * np.log(probs + 1e-6))
                            chaos = min(1.0, float(ent / np.log(8.0)))
                        else:
                            chaos = 0.0
                    else:
                        kin = min(1.0, max(mean_diff / 68.0, lum_delta * 0.9))
                        chaos = 0.65 if lum_delta >= 0.35 else 0.25

                    samples.append((
                        t_sec,
                        min(1.0, kin),
                        min(1.0, cam_m),
                        min(1.0, game_m),
                        min(1.0, lum_delta),
                        min(1.0, chaos),
                    ))

                prev_frame = frame
                prev_gray = gray
                prev_hist = hist
                frame_idx += 1
        finally:
            try:
                proc.stdout.close()
                proc.wait(timeout=5)
            except Exception:
                proc.kill()

        if not samples:
            return [], scene_cuts

        # Bucket samples into coherent stream segments
        cues: List[ZoroVisualCue] = []
        s_times = [x[0] for x in samples]
        t_cur = 0.0
        while t_cur < total_dur:
            t_end = min(total_dur, t_cur + segment_sec)
            lo = bisect.bisect_left(s_times, t_cur)
            hi = bisect.bisect_right(s_times, t_end)
            bucket = samples[lo:hi]
            if bucket:
                peak_item = max(bucket, key=lambda x: max(x[1], x[4], x[2]))
                cues.append(self._classify_stream_window(
                    st=t_cur,
                    en=t_end,
                    pk=peak_item[0],
                    kin=sum(x[1] for x in bucket) / len(bucket),
                    cam_m=max(x[2] for x in bucket),
                    game_m=sum(x[3] for x in bucket) / len(bucket),
                    flash=max(x[4] for x in bucket),
                    chaos=sum(x[5] for x in bucket) / len(bucket),
                ))
            t_cur += segment_sec

        try:
            cache_path.write_text(
                json.dumps({"cues": [asdict(c) for c in cues], "scene_cuts": scene_cuts}, indent=2),
                encoding="utf-8"
            )
        except Exception:
            pass

        jumpscares = sum(1 for c in cues if c.visual_category in ("JUMPSCARE_CHAOS", "FACECAM_MELTDOWN"))
        print(
            f"  ✅ Zoro Visual Motion Ready: {len(cues)} windows | {jumpscares} high-reaction/jumpscare peaks | "
            f"{len(scene_cuts)} visual cuts"
        )
        return cues, scene_cuts


# ─────────────────────────────────────────────────────────────────────────────
# 3. HYBRID SIGNAL FUSION (AUDIO + CHAT VELOCITY + VISUAL MOTION)
# ─────────────────────────────────────────────────────────────────────────────


class ZoroHybridSignalFusion:
    """
    Combines AcousticDSP clusters, ZoroVisualMotionAnalyzer windows, and ZoroChatVelocityScout spikes.
    Discovers silent jumpscares / chat eruptions missed by loudness alone and enriches LLM telemetry.
    """

    @staticmethod
    def fuse_signals(
        candidate_zones: List[Dict[str, Any]],
        visual_cues: List[ZoroVisualCue],
        chat_spikes: List[ChatVelocitySpike],
        dialogues: List[Dict[str, Any]],
        duration_sec: float,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], str]:
        zones = [dict(z) for z in (candidate_zones or [])]

        # 1. Boost existing acoustic zones with corroborating chat + visual spikes
        for z in zones:
            z_st = float(z.get("start_sec", 0.0))
            z_en = float(z.get("end_sec", z_st + 10.0))
            vis_hits = [
                v for v in visual_cues
                if v.end_sec >= z_st and v.start_sec <= z_en and v.visual_category != "IDLE_FILLER"
            ]
            chat_hits = [
                c for c in chat_spikes
                if c.end_sec >= z_st and c.start_sec <= z_en
            ]
            vis_boost = max((v.kinetic_score + v.flash_spike for v in vis_hits), default=0.0)
            chat_boost = max((c.z_score * 0.25 for c in chat_hits), default=0.0)
            base_energy = float(z.get("energy_score", 1.0))
            z["hybrid_energy_score"] = round(base_energy + vis_boost + chat_boost, 3)
            z["energy_score"] = z["hybrid_energy_score"]
            z["visual_peaks"] = len([v for v in vis_hits if v.is_climax_eligible])
            z["chat_spikes"] = len(chat_hits)

        # 2. Inject silent visual jumpscares or real chat velocity surges not inside existing acoustic zones
        def _overlaps_existing(t_peak: float, margin: float = 8.0) -> bool:
            for z in zones:
                if float(z.get("start_sec", 0.0)) - margin <= t_peak <= float(z.get("end_sec", 0.0)) + margin:
                    return True
            return False

        added_hybrid = 0
        # Real chat spikes take high priority even without loud mic scream
        for cs in sorted(chat_spikes, key=lambda x: x.hype_score, reverse=True):
            if cs.source == "stream_proxy":
                continue
            if not _overlaps_existing(cs.peak_sec):
                z_st = max(0.0, round(cs.start_sec - 8.0, 2))
                z_en = min(duration_sec, round(cs.end_sec + 10.0, 2))
                if z_en - z_st >= 12.0:
                    zones.append({
                        "start_sec": z_st,
                        "end_sec": z_en,
                        "duration_sec": round(z_en - z_st, 2),
                        "peak_sec": cs.peak_sec,
                        "energy_score": round(1.5 + cs.z_score * 0.4, 3),
                        "hybrid_source": f"chat_{cs.source}",
                    })
                    added_hybrid += 1

        # Strong visual reactions / jumpscare flashes missed by audio
        for vc in sorted(visual_cues, key=lambda x: (x.flash_spike + x.facecam_motion + x.kinetic_score), reverse=True):
            if vc.visual_category in ("JUMPSCARE_CHAOS", "FACECAM_MELTDOWN") and not _overlaps_existing(vc.peak_sec):
                z_st = max(0.0, round(vc.start_sec - 6.0, 2))
                z_en = min(duration_sec, round(vc.end_sec + 8.0, 2))
                if z_en - z_st >= 10.0:
                    zones.append({
                        "start_sec": z_st,
                        "end_sec": z_en,
                        "duration_sec": round(z_en - z_st, 2),
                        "peak_sec": vc.peak_sec,
                        "energy_score": round(1.2 + vc.kinetic_score + vc.flash_spike, 3),
                        "hybrid_source": f"visual_{vc.visual_category.lower()}",
                    })
                    added_hybrid += 1

        zones.sort(key=lambda z: float(z.get("energy_score", 0.0)), reverse=True)
        if added_hybrid:
            print(f"  🔀 [HYBRID FUSION] Discovered {added_hybrid} additional zone(s) from Chat Velocity / Visual Motion!")

        # 3. Annotate dialogue blocks cleanly with visual & chat signals
        enriched_dialogues: List[Dict[str, Any]] = []
        for d in dialogues:
            dc = dict(d)
            d_st = float(dc.get("start_sec", 0.0))
            d_en = float(dc.get("end_sec", d_st + 0.5))

            vis_match = [v for v in visual_cues if v.end_sec >= d_st and v.start_sec <= d_en]
            if vis_match:
                top_v = max(vis_match, key=lambda v: v.kinetic_score + v.flash_spike + v.facecam_motion)
                dc["visual_category"] = top_v.visual_category
                dc["visual_kinetic"] = top_v.kinetic_score

            chat_match = [c for c in chat_spikes if c.end_sec >= d_st and c.start_sec <= d_en]
            if chat_match:
                top_c = max(chat_match, key=lambda c: c.hype_score)
                if top_c.source != "stream_proxy":
                    dc["chat_spike_label"] = f"{top_c.msgs_per_sec:.1f} msg/s [{','.join(top_c.top_tokens[:3])}]"
                elif top_c.top_tokens:
                    dc["chat_spike_label"] = f"Banter [{','.join(top_c.top_tokens[:2])}]"

            enriched_dialogues.append(dc)

        # 4. Build dynamic Dataset 2 summary
        real_chat_spikes = [c for c in chat_spikes if c.source != "stream_proxy"]
        vis_highlights = [
            f"{v.visual_category}@{v.peak_sec:.1f}s(kin={v.kinetic_score:.2f})"
            for v in sorted(visual_cues, key=lambda x: x.kinetic_score + x.flash_spike, reverse=True)[:5]
            if v.visual_category != "IDLE_FILLER"
        ]
        if real_chat_spikes:
            chat_summary = "; ".join(
                f"{c.peak_sec:.1f}s ({c.msgs_per_sec:.1f} msg/s: {'/'.join(c.top_tokens[:3])})"
                for c in sorted(real_chat_spikes, key=lambda x: x.hype_score, reverse=True)[:5]
            )
            chat_block = f"Real Live Chat Velocity Peaks: {chat_summary}. "
        else:
            proxy_summary = "; ".join(
                f"{c.peak_sec:.1f}s ({'/'.join(c.top_tokens[:2])})"
                for c in chat_spikes[:5]
                if c.top_tokens
            )
            chat_block = (f"Detected Stream Chat-Call/Hype Banter Peaks: {proxy_summary}. " if proxy_summary else "")

        vis_block = (f"Visual Motion / Reaction Peaks: {', '.join(vis_highlights)}. " if vis_highlights else "")

        hybrid_fan_sentiment = (
            "Live Stream Viral Pacing & Hybrid Telemetry Pulse: "
            + chat_block
            + vis_block
            + "1. Hook Rule (0-4s): Open on immediate absurdity, comedic banter, or chaos — zero dead wandering. "
            "2. Tight Jump Cuts: Cut out >1.8s dead air unless genuine silent jumpscare suspense (`JUMPSCARE_CHAOS`). "
            "3. Streamer Voice + Kinetic SFX/Sync: Keep speech crystal clear, hitting climaxes at peak motion/scream."
        )
        return zones, enriched_dialogues, hybrid_fan_sentiment


# ─────────────────────────────────────────────────────────────────────────────
# 4. ZORO MULTIMODAL SELF-CRITIQUE AGENT (WATCH & CRITIQUE DRAFT MP4)
# ─────────────────────────────────────────────────────────────────────────────


class ZoroMultimodalCritiqueDirector:
    """
    Zoro's Dedicated Multimodal Critique Session (Google Gemini File API + Chat + OpenRouter Omni fallback).
    Watches and listens to the uncaptioned draft (`master_no_subs.mp4`) and evaluates:
      - 0:00 - 0:04 Scroll-Stop Hook strength
      - Facecam Split-Screen / Full-Frame Subject Framing (no chopped forehead/eyes, clear gameplay)
      - SFX Timing (Whoosh, Vine Boom, Record Scratch, Bass Thud vs dialogue) OR BGM Beat Drop Sync
      - Vocal clarity & cut pacing inside 50s - 90s target range
    Completely standalone for Zoro (zero coupling to Luffy modules).
    """

    def __init__(
        self,
        model_name: str = "gemini-2.5-flash",
        api_key: Optional[str] = None,
        openrouter_api_key: Optional[str] = None
    ):
        self.model_name = model_name or os.getenv("GEMINI_MODEL_NAME", "gemini-2.5-flash")
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.openrouter_api_key = openrouter_api_key or os.getenv("OPENROUTER_API_KEY")
        self._genai_client: Any = None
        self._chat_session: Any = None
        self._active_model_name: Optional[str] = None
        self._uploaded_files: List[str] = []

    def reset_session(self) -> None:
        """Starts a fresh persistent critique session per rendered cut without dropping file cleanup list."""
        self._chat_session = None

    def _ensure_chat_session(self) -> Tuple[Any, Any, str]:
        import google.genai as genai
        from google.genai import types as genai_types

        if self._genai_client is not None and self._chat_session is not None:
            return self._genai_client, self._chat_session, (self._active_model_name or self.model_name)

        client = genai.Client(
            api_key=self.api_key,
            http_options=genai_types.HttpOptions(timeout=180000)
        )
        # Ensure we use a valid Gemini multimodal video model
        m_name = self._active_model_name or self.model_name or "gemini-2.5-flash"
        if "3.5" in m_name:
            # Map alias gracefully if configured env points to gemini-2.5-flash or gemini-2.5-pro
            m_name = os.getenv("GEMINI_VISION_MODEL", "gemini-2.5-flash")

        chat = client.chats.create(model=m_name)
        self._genai_client = client
        self._chat_session = chat
        self._active_model_name = m_name
        return client, chat, m_name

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
            # Brace-match fallback
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start >= 0 and end > start:
                try:
                    obj = json.loads(cleaned[start:end + 1])
                    return obj if isinstance(obj, dict) else None
                except Exception:
                    return None
        return None

    @staticmethod
    def validate_revised_shots(
        raw_shots: Any,
        max_vod_duration: float,
        default_speaker: str = "Streamer"
    ) -> List[Dict[str, Any]]:
        """Enforces strict forward chronology, valid bounds, and non-zero durations on critiqued recuts."""
        if not isinstance(raw_shots, list):
            return []
        valid: List[Dict[str, Any]] = []
        last_end = 0.0
        for idx, s in enumerate(raw_shots, 1):
            if not isinstance(s, dict):
                continue
            try:
                st = max(last_end, float(s["start_sec"]))
                en = min(max_vod_duration, float(s["end_sec"]))
            except (KeyError, TypeError, ValueError):
                continue
            if en <= st + 0.35:
                continue
            dur = round(en - st, 2)
            last_end = en
            valid.append({
                "id": str(s.get("shot_id") or s.get("id") or f"{idx:02d}_recut"),
                "start_sec": round(st, 3),
                "end_sec": round(en, 3),
                "duration": dur,
                "role": str(s.get("emotional_frequency") or s.get("role") or "BEAT").upper(),
                "speaker": str(s.get("speaker") or default_speaker),
                "text": str(s.get("text") or ""),
                "gold_keyphrase": str(s.get("gold_keyphrase") or s.get("text", "")[:24]),
            })
        return valid

    def watch_and_critique_edit(
        self,
        draft_video_path: Path,
        current_plan: Dict[str, Any],
        timeline_cues: List[Dict[str, Any]],
        sfx_mode: bool,
        sfx_cues: Optional[List[Any]] = None,
        resolved_aspect: str = "9:16",
        webcam_corner: Optional[str] = None,
        facecam_crop_box: Optional[Tuple[int, int, int, int]] = None,
        caption_y_percent: int = 45,
        telemetry_cues: Optional[List[Dict[str, Any]]] = None,
        iteration: int = 1,
        min_score: float = 8.5,
        game_crop_box: Optional[Tuple[int, int, int, int]] = None,
        source_frame_paths: Optional[List[Path]] = None,
    ) -> Dict[str, Any]:
        """
        Uploads rendered draft MP4 (`master_no_subs.mp4`) so Gemini watches pixels + listens to SFX/BGM mix,
        returning approval/score and concrete stream-native improvements if below min_score.
        """
        if not draft_video_path or not Path(draft_video_path).exists():
            return {"approved": True, "skipped": True, "overall_score": 8.0, "critique_summary": "Draft missing."}

        if not self.api_key and not self.openrouter_api_key:
            return {
                "approved": True,
                "skipped": True,
                "overall_score": 8.0,
                "caption_y_percent": caption_y_percent,
                "critique_summary": "No Gemini/OpenRouter key configured; skipping multimodal video critique."
            }

        shots_lines = []
        for cue in timeline_cues:
            sh = cue.get("shot") or {}
            shots_lines.append(
                f"  - {sh.get('id', 'shot')}: draft [{float(cue['start_t']):.2f}s -> {float(cue['end_t']):.2f}s] "
                f"| VOD [{float(sh.get('start_sec', 0)):.2f}s -> {float(sh.get('end_sec', 0)):.2f}s] | \"{sh.get('text', '')[:90]}\""
            )
        shots_summary = "\n".join(shots_lines)

        audio_mode_info = (
            "MODE: KINETIC STREAMER SFX SOUNDBOARD (no continuous music; raw voice + Whoosh/Vine Boom/Bass Thud/Record Scratch)\n"
            + (
                "Scheduled SFX Cues:\n" + "\n".join(
                    f"  - T={c.timestamp_sec:.2f}s | {c.sfx_name} (vol={c.volume:.2f}) | {c.rationale}"
                    for c in (sfx_cues or [])
                )
                if sfx_cues else "  - (Vocal master only)"
            )
            if sfx_mode
            else (
                f"MODE: BGM BEAT SYNC (Track: {current_plan.get('bgm_plan', {}).get('track_name', 'BGM')}, "
                f"Impact @ {current_plan.get('bgm_plan', {}).get('video_impact_timestamp', 0.0):.2f}s, "
                f"BGM Delay: {current_plan.get('bgm_plan', {}).get('bgm_delay_sec', 0.0):.2f}s)"
            )
        )

        telem_ref = ""
        if telemetry_cues:
            shot_starts = [float((cue.get("shot") or {}).get("start_sec", 0.0)) for cue in timeline_cues if cue.get("shot")]
            shot_ends = [float((cue.get("shot") or {}).get("end_sec", 0.0)) for cue in timeline_cues if cue.get("shot")]
            cut_lo = float(current_plan.get("vod_start_sec") or (min(shot_starts) if shot_starts else 0.0))
            cut_hi = float(current_plan.get("vod_end_sec") or (max(shot_ends) if shot_ends else 0.0))
            if cut_hi > cut_lo:
                windowed_telem = [
                    c for c in telemetry_cues
                    if float(c.get("end_sec", 0.0)) >= (cut_lo - 45.0)
                    and float(c.get("start_sec", 0.0)) <= (cut_hi + 45.0)
                ]
                top_telem = (windowed_telem or telemetry_cues)[:90]
            else:
                top_telem = telemetry_cues[:90]
            telem_lines = [
                f"[{c['start_sec']:.2f}s - {c['end_sec']:.2f}s]{' [LOUD]' if c.get('is_loud_peak') else ''}: {str(c.get('text', ''))[:95]}"
                for c in top_telem
            ]
            telem_ref = "\n=== AVAILABLE STREAM TRANSCRIPT TIMESTAMPS AROUND THIS CUT ===\n" + "\n".join(telem_lines) + "\n"

        critique_prompt = f"""=== ZORO STREAM DIRECTOR SELF-REVIEW (PASS {iteration}) ===
You are watching & listening to your rendered UNCAPTIONED draft MP4 (`master_no_subs.mp4`){' alongside uncropped 16:9 source keyframes' if source_frame_paths else ''}:
- Clip Title: "{current_plan.get('title', 'Stream Highlight')}"
- Aspect & Layout: {resolved_aspect} | Webcam Corner: {webcam_corner or 'None/Fullframe'} | Facecam Box: {facecam_crop_box} | Game/Bottom Box: {game_crop_box} | Planned Caption Y={caption_y_percent}%
- Audio Setup:
{audio_mode_info}

Current Timeline Shots:
{shots_summary}
{telem_ref}
AUDIT EVERY FRAME WITH SOUND ON:
1. HOOK (0:00 - 0:04): Does the opening shot immediately hook a TikTok/Reels viewer with funny banter, tension, or shock? Or is there dead air/confusing setup?
2. FACECAM & BOTTOM PANEL FRAMING ({resolved_aspect}):
   - Top Facecam Panel: Is the streamer's face centered/visible (forehead & mouth NOT cropped off)? If facecam needs nudging, suggest `facecam_y_shift_px` (-80 to +80 pixels).
   - Bottom Video/Gameplay Panel: Look at BOTH the draft MP4 and any attached full 16:9 source keyframes! Is the bottom panel centered on the ACTUAL moving game/Discord/TikTok video player (not blank white Discord UI, browser chrome, or static right-side chat/sub counters)? If misaligned, set `game_crop_box_norm` as normalized `[x1, y1, x2, y2]` on `0..1000` source frame scale!
   - Fullscreen Camera vs Split-Screen: If a specific shot is actually a fullscreen IRL/room shot without an overlay webcam, set `"shot_layout_overrides": {{"<shot_id>": "fullframe_9_16"}}`.
   - Caption Clearance: Will subtitles at `caption_y_percent={caption_y_percent}%` sit cleanly around chin/divider without blocking eyes?
3. SFX / AUDIO MIX CLARITY: Listen to speech intelligibility AND sound effects (`whoosh`, `vine_boom`, `bass_thud`, `record_scratch`). Do SFX hit cleanly on visual transitions, punchlines, and screams, or do any SFX clash over dialogue / feel mistimed? If an impact hits slightly off, suggest `scream_peak_sec` or timestamps in `suppress_timestamps`.
4. CUT FLOW & RUNTIME: Total duration should remain cleanly inside 50s - 90s with crisp jump-cuts (no boring dead-air hallway pauses) and zero mid-word clipping.

DECISION RULE:
- Be critical like an elite viral Twitch/TikTok editor!
- If the cut genuinely clears {min_score:.1f}/10 AND framing has no issues, set `"approved": true`.
- Otherwise (`overall_score < {min_score:.1f}` or layout fix needed), set `"approved": false` and provide actionable fixes (`facecam_y_shift_px`, `game_crop_box_norm`, `shot_layout_overrides`, `caption_y_percent`, `updated_shots`, `sfx_adjustments`). Keep `updated_shots` strictly forward-chronological (`start_1 < end_1 <= start_2`) using exact VOD timestamps above!

Return ONLY valid JSON:
{{
  "overall_score": 8.6,
  "approved": true,
  "critique_summary": "2-3 sentence honest audit of hook, split-screen framing, SFX/audio timing, and pacing.",
  "hook_notes": "Review of 0:00-0:04",
  "framing_notes": "Review of split-screen facecam/gameplay framing & caption clearance",
  "audio_sfx_notes": "Review of voice clarity, SFX punch timing, or BGM drop sync",
  "caption_y_percent": {caption_y_percent},
  "facecam_y_shift_px": 0,
  "game_crop_box_norm": null,
  "shot_layout_overrides": {{}},
  "video_impact_timestamp_sec": {float(current_plan.get('bgm_plan', {}).get('video_impact_timestamp', 30.0)):.2f},
  "sfx_adjustments": {{
    "scream_peak_sec": null,
    "time_shift_sec": 0.0,
    "suppress_timestamps": []
  }},
  "updated_shots": []
}}"""

        critique_json = None
        last_err = None

        if self.api_key:
            try:
                client, chat, m_name = self._ensure_chat_session()
                size_mb = Path(draft_video_path).stat().st_size / (1024 * 1024)
                print(f"  👁️  [ZORO AGENT WATCH] Uploading draft MP4 ({size_mb:.1f} MB) to {m_name}...")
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
                msg_parts: List[Any] = [uploaded]
                if source_frame_paths:
                    try:
                        from google.genai import types as genai_types
                        for sfp in source_frame_paths[:3]:
                            p_obj = Path(sfp)
                            if p_obj.exists() and p_obj.stat().st_size > 100:
                                msg_parts.append(
                                    genai_types.Part.from_bytes(
                                        data=p_obj.read_bytes(),
                                        mime_type="image/jpeg",
                                    )
                                )
                    except Exception:
                        pass
                msg_parts.append(critique_prompt)
                print(f"  🧠 [ZORO AGENT WATCH] {m_name} is inspecting split-screen framing, hook & SFX timing...")
                resp = chat.send_message(msg_parts)
                critique_json = self._extract_json_dict(resp.text or "")
            except Exception as exc:
                last_err = exc
                print(f"  [WARN] Gemini watch_and_critique skipped ({exc})")

        if critique_json is None and self.openrouter_api_key:
            try:
                raw_bytes = Path(draft_video_path).read_bytes()
                if len(raw_bytes) <= 18 * 1024 * 1024:
                    b64 = base64.b64encode(raw_bytes).decode("ascii")
                    print("  👁️  [ZORO BACKUP WATCH] Inspecting draft via OpenRouter Omni...")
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
                "overall_score": 8.0,
                "caption_y_percent": caption_y_percent,
                "facecam_y_shift_px": 0,
                "game_crop_box_norm": None,
                "shot_layout_overrides": {},
                "critique_summary": f"Self-review skipped ({last_err}). Retaining current cut.",
                "updated_shots": [],
            }

        try:
            score = float(critique_json.get("overall_score") or 8.0)
        except (TypeError, ValueError):
            score = 8.0

        approved = bool(critique_json.get("approved", score >= min_score))
        if score >= min_score:
            approved = True

        try:
            new_cap_y = max(25, min(78, int(critique_json.get("caption_y_percent") or caption_y_percent)))
        except (TypeError, ValueError):
            new_cap_y = caption_y_percent

        try:
            shift_px = max(-80, min(80, int(critique_json.get("facecam_y_shift_px") or 0)))
        except (TypeError, ValueError):
            shift_px = 0

        raw_game_box = critique_json.get("game_crop_box_norm")
        valid_game_box = None
        if isinstance(raw_game_box, (list, tuple)) and len(raw_game_box) == 4:
            try:
                gx1, gy1, gx2, gy2 = [max(0, min(1000, int(round(float(v))))) for v in raw_game_box]
                if gx2 >= gx1 + 120 and gy2 >= gy1 + 120:
                    valid_game_box = [gx1, gy1, gx2, gy2]
            except (TypeError, ValueError):
                valid_game_box = None

        raw_overrides = critique_json.get("shot_layout_overrides")
        valid_overrides: Dict[str, str] = {}
        if isinstance(raw_overrides, dict):
            for k, v in raw_overrides.items():
                mode_str = str(v or "").strip().lower()
                if k and mode_str in ("fullframe_9_16", "split_screen"):
                    valid_overrides[str(k)] = mode_str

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
            "audio_sfx_notes": str(critique_json.get("audio_sfx_notes") or ""),
            "caption_y_percent": new_cap_y,
            "facecam_y_shift_px": shift_px,
            "game_crop_box_norm": valid_game_box,
            "shot_layout_overrides": valid_overrides,
            "video_impact_timestamp_sec": critique_json.get("video_impact_timestamp_sec"),
            "sfx_adjustments": sfx_adj,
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
