"""
caption_burner.py - Thousand Sunny V2 Word-Level Animated Caption Engine
Implements the 2-Sword Style Caption Architecture (Gum-Gum / AE Kinetic Style)
for all 3 input formats: Anime, Followed Influencers, and Whop/Podcasts.

Key Capabilities:
1. 2-Sword Style Caption (`gum_gum`):
   - 2-line energetic kinetic text with rotating vibrant accent colors:
     (#FF2A4D, #00FF66, #2563EB, #FFD700, #00E5FF, #FF007F, #FF6B00, #8B5CF6)
   - Heavy black outline border & multi-directional drop shadow.
   - Word-level spring pop animation and deep neon glow on keywords.
2. Dual Rendering Engines:
   - Engine A (Remotion React Layer): High-end spring animations with transparent ProRes 4444 overlay.
   - Engine B (Pure Python / FFmpeg ASS Engine): Instant zero-dependency burning of 2-Sword ASS subtitles.
3. Multi-Input Presets:
   - "anime": Radiant Gold floating dialogue subtitles (non-intrusive to Sakuga action).
   - "influencer": High-energy 2-Sword captions with rotating neon colors & pop scale.
   - "podcast" / "whop": Clean, high-retention 2-Sword captions emphasizing stats, takeaways & proper nouns.
"""

import os
import sys
import json
import re
import subprocess
import time
from pathlib import Path
from typing import List, Dict, Optional, Set, Tuple, Any

from thousand_sunny.core.keyword_caption_detector import CaptionKeywordDetector

# 2-Sword Rotating Accent Colors
TWO_SWORD_ACCENT_COLORS = [
    "#FF2A4D",  # Punchy Red
    "#00FF66",  # Electric Neon Green
    "#2563EB",  # Vibrant Royal Blue
    "#FFD700",  # Bright Gold
    "#00E5FF",  # Neon Cyan
    "#FF007F",  # Neon Hot Pink
    "#FF6B00",  # Electric Orange
    "#8B5CF6",  # Deep Violet
]

def hex_to_ass_color(hex_str: str) -> str:
    """Converts #RRGGBB to ASS &H00BBGGRR& format."""
    hex_str = hex_str.lstrip("#")
    if len(hex_str) == 6:
        r, g, b = hex_str[0:2], hex_str[2:4], hex_str[4:6]
        return f"&H00{b}{g}{r}&"
    return "&H00FFFFFF&"

def to_ass_timestamp(seconds: float) -> str:
    """Formats seconds into ASS timestamp H:MM:SS.cs"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        s += 1
        cs = 0
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"

class CaptionBurner:
    """
    Autonomous Caption Burning Engine supporting both Remotion transparent overlays
    and high-speed native FFmpeg ASS subtitle burning.
    """

    def __init__(self, remotion_dir: Optional[str] = None):
        if remotion_dir:
            self.remotion_dir = Path(remotion_dir)
        else:
            self.remotion_dir = Path(__file__).resolve().parent.parent / "remotion"
        self.keyword_detector = CaptionKeywordDetector()

    # ─────────────────────────────────────────────────────────────────────────
    # PURE PYTHON / FFMPEG 2-SWORD ASS GENERATOR
    # ─────────────────────────────────────────────────────────────────────────

    def generate_2sword_ass(
        self,
        words: List[Dict[str, Any]],
        output_ass_path: str,
        keywords: Optional[Set[str]] = None,
        aspect_ratio: str = "9:16",
        mode: str = "influencer",
        margin_v: Optional[int] = None,
        play_res: Optional[Tuple[int, int]] = None,
    ) -> str:
        """
        Generates an Advanced SubStation Alpha (.ass) file faithfully reproducing
        the 2-Sword style caption architecture natively in Python.
        """
        keywords = keywords or set()
        if play_res and len(play_res) == 2:
            res_x, res_y = int(play_res[0]), int(play_res[1])
        elif aspect_ratio == "9:10":
            res_x, res_y = (1080, 1200)
        elif aspect_ratio in ("9:16", "9:16-crop"):
            res_x, res_y = (1080, 1920)
        else:
            res_x, res_y = (1080, 1080)
        if margin_v is None:
            if res_y >= 1800:
                margin_v = 615
            elif res_y >= 1150:
                margin_v = 540
            else:
                margin_v = 120

        # Group words into 2-sword phrases (1 to 4 words per burst, split across 2 lines)
        phrases = []
        current_group: List[Dict[str, Any]] = []

        for i, w in enumerate(words):
            raw_text = w.get("text", w.get("word", "")).strip()
            if not raw_text:
                continue

            prev = current_group[-1] if current_group else None
            pause = (w.get("start", 0) - prev.get("end", 0)) if prev else 0.0
            ends_punct = bool(re.search(r"[.!?]$", prev.get("text", prev.get("word", "")) if prev else ""))

            if current_group and (pause > 0.45 or ends_punct or len(current_group) >= 5):
                phrases.append(current_group)
                current_group = []

            current_group.append({
                "text": raw_text.upper().strip(".,!?'\""),
                "start": float(w.get("start", 0)),
                "end": float(w.get("end", 0)),
            })

        if current_group:
            phrases.append(current_group)

        # Write ASS file
        ass_path = Path(output_ass_path)
        ass_path.parent.mkdir(parents=True, exist_ok=True)

        with open(ass_path, "w", encoding="utf-8") as f:
            f.write("[Script Info]\n")
            f.write("Title: Thousand Sunny 2-Sword Kinetic Captions\n")
            f.write("ScriptType: v4.00+\n")
            f.write(f"PlayResX: {res_x}\n")
            f.write(f"PlayResY: {res_y}\n")
            f.write("ScaledBorderAndShadow: yes\n\n")

            f.write("[V4+ Styles]\n")
            f.write("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n")

            # Styles for 2-Sword
            font_name = "Trebuchet MS" if mode == "anime" else "Impact"
            f.write(f"Style: Line1White,{font_name},52,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,5.0,2.5,2,40,40,{margin_v},1\n")
            f.write(f"Style: Line2Accent,{font_name},64,&H004D2AFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,105,105,2,0,1,6.0,3.5,2,40,40,{margin_v - 75},1\n")
            f.write(f"Style: KeywordGold,{font_name},68,&H0000D7FF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,110,110,3,0,1,6.5,4.0,2,40,40,{margin_v - 75},1\n\n")

            f.write("[Events]\n")
            f.write("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")

            for p_idx, group in enumerate(phrases):
                if not group:
                    continue

                p_start = group[0]["start"]
                p_end = group[-1]["end"]
                accent_hex = TWO_SWORD_ACCENT_COLORS[p_idx % len(TWO_SWORD_ACCENT_COLORS)]
                ass_accent = hex_to_ass_color(accent_hex)

                # Split group into Line 1 and Line 2 (The 2-Sword Cut)
                if len(group) <= 2:
                    line1 = []
                    line2 = group
                else:
                    split_idx = len(group) // 2
                    line1 = group[:split_idx]
                    line2 = group[split_idx:]

                # Generate formatted text
                def format_words(word_list, is_line2=False):
                    parts = []
                    for w in word_list:
                        txt = w["text"]
                        is_kw = txt in keywords or any(kw in txt for kw in keywords)
                        color_tag = ass_accent if is_line2 else "&H00FFFFFF&"
                        if is_kw:
                            color_tag = "&H0066FF00&" if is_line2 else ass_accent
                        parts.append(f"{{\\c{color_tag}}}{txt}{{\\r}}")
                    return " ".join(parts)

                st_str = to_ass_timestamp(p_start)
                et_str = to_ass_timestamp(p_end + 0.15)

                if line1:
                    l1_text = format_words(line1, is_line2=False)
                    f.write(f"Dialogue: 0,{st_str},{et_str},Line1White,,0,0,0,,{l1_text}\n")
                if line2:
                    l2_text = format_words(line2, is_line2=True)
                    f.write(f"Dialogue: 1,{st_str},{et_str},Line2Accent,,0,0,0,,{l2_text}\n")

        return str(ass_path)

    def burn_2sword_captions_fast(
        self,
        video_path: str,
        words: List[Dict[str, Any]],
        output_path: str,
        mode: str = "influencer",
        aspect_ratio: str = "9:16",
        style_overrides: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        Fast native FFmpeg burn using generated 2-Sword ASS subtitles.
        Takes <2 seconds with 0 Node.js overhead.
        """
        if not os.path.exists(video_path):
            print(f"[CAPTIONS] Video not found: {video_path}")
            return None

        meta = self._probe_video_meta(video_path)
        play_res = (meta["width"], meta["height"])
        margin_v: Optional[int] = None
        if style_overrides and style_overrides.get("captionYPercent") is not None:
            y_pct = max(10.0, min(90.0, float(style_overrides["captionYPercent"])))
            margin_v = max(80, int(round(meta["height"] * (1.0 - y_pct / 100.0))))

        # 1. Detect keywords
        keywords = self.keyword_detector.detect(words, max_keywords=8)

        # 2. Generate ASS subtitle file
        ass_temp = Path(output_path).parent / f"temp_{Path(video_path).stem}_2sword.ass"
        self.generate_2sword_ass(
            words,
            str(ass_temp),
            keywords=keywords,
            aspect_ratio=aspect_ratio,
            mode=mode,
            margin_v=margin_v,
            play_res=play_res,
        )

        # 3. FFmpeg subtitle filter
        from thousand_sunny.utils.runtime_compat import ffmpeg_video_encoder_args
        ass_escaped = str(ass_temp).replace("\\", "/").replace(":", "\\:")
        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-vf", f"subtitles='{ass_escaped}'",
            *ffmpeg_video_encoder_args("veryfast", "18"),
            "-c:a", "copy",
            str(output_path)
        ]
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if ass_temp.exists():
            try:
                ass_temp.unlink()
            except Exception:
                pass

        if res.returncode == 0 and os.path.exists(output_path):
            return output_path
        return None

    # ─────────────────────────────────────────────────────────────────────────
    # REMOTION 2-SWORD KINETIC OVERLAY ENGINE (Option B)
    # ─────────────────────────────────────────────────────────────────────────

    def _probe_video_meta(self, video_path: str) -> Dict[str, Any]:
        """Probe width, height, fps, and duration of the target video via ffprobe."""
        import json as _json
        import subprocess as _sub

        meta = {"width": 1080, "height": 1080, "fps": 24, "duration": 60.0}
        try:
            cmd = [
                "ffprobe",
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate",
                "-show_entries", "format=duration",
                "-of", "json",
                str(video_path),
            ]
            out = _sub.check_output(cmd, text=True, stderr=_sub.STDOUT, timeout=20)
            data = _json.loads(out)
            streams = data.get("streams") or []
            if streams:
                st = streams[0]
                meta["width"] = int(st.get("width") or 1080)
                meta["height"] = int(st.get("height") or 1080)
                rate = str(st.get("r_frame_rate") or "24/1")
                if "/" in rate:
                    num, den = rate.split("/", 1)
                    fps_val = float(num) / max(1.0, float(den))
                else:
                    fps_val = float(rate)
                meta["fps"] = max(24, min(60, int(round(fps_val))))
            fmt_dur = (data.get("format") or {}).get("duration")
            if fmt_dur is not None:
                meta["duration"] = max(0.5, float(fmt_dur))
        except Exception as exc:
            print(f"[CAPTIONS] ffprobe warning ({exc}); using defaults {meta}")
        return meta

    def _prepare_remotion_transcript(
        self,
        words: List[Dict[str, Any]],
        max_duration: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """Normalize word dicts into Remotion transcriptSchema [{text, start, end}]."""
        import re as _re

        cleaned: List[Dict[str, Any]] = []
        for item in words or []:
            raw = str(item.get("word") or item.get("text") or "").strip()
            if not raw:
                continue
            if raw.startswith("[") and raw.endswith("]"):
                continue
            if _re.search(r"[\u3040-\u30ff\u4e00-\u9faf]", raw):
                continue
            try:
                st = max(0.0, float(item.get("start", 0.0)))
                en = float(item.get("end", st + 0.15))
            except (TypeError, ValueError):
                continue
            if max_duration is not None:
                if st >= max_duration:
                    continue
                en = min(en, max_duration)
            if en <= st:
                en = st + 0.08
            cleaned.append({
                "text": raw,
                "start": round(st, 3),
                "end": round(en, 3),
            })
        cleaned.sort(key=lambda w: (w["start"], w["end"]))
        return cleaned

    def burn_remotion_captions(
        self,
        video_path: str,
        words: List[Dict[str, Any]],
        output_path: str,
        title: Optional[str] = None,
        style: str = "ivy",
        mode: str = "auto",
        keywords: Optional[List[str]] = None,
        style_overrides: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Render Going Merry Remotion Option B transparent ProRes 4444 captions and composite via FFmpeg."""
        import json as _json
        import math as _math
        import os as _os
        import shutil as _shutil
        import subprocess as _sub
        import uuid as _uuid

        style_norm = str(style or "").strip().lower()
        if style_norm in ("ivy", "ivy_green", "ivy_blue", "ivy_pink", "ivy_violet", "ivy_gold"):
            try:
                return self.burn_playwright_ivy(
                    video_path=video_path,
                    words=words,
                    output_path=output_path,
                    style=style_norm,
                    keywords=keywords,
                    style_overrides=style_overrides,
                )
            except Exception as exc:
                print(f"[CAPTIONS] Ivy Chromium engine failed ({exc}); falling back to Native 2-Sword ASS Engine...")
                return self.burn_2sword_captions_fast(
                    video_path, words, output_path, mode=mode, style_overrides=style_overrides
                )

        remotion_dir = Path(getattr(self, "remotion_dir", Path(__file__).resolve().parent.parent / "remotion"))
        if not (remotion_dir / "package.json").exists() or not (remotion_dir / "node_modules").exists():
            raise FileNotFoundError(f"Remotion project/node_modules missing at {remotion_dir}")

        meta = self._probe_video_meta(video_path)
        width = meta["width"]
        height = meta["height"]
        fps = meta["fps"]
        duration = meta["duration"]
        duration_in_frames = max(1, int(_math.ceil(duration * fps)))

        transcript = self._prepare_remotion_transcript(words, max_duration=duration)
        if not transcript:
            print("[CAPTIONS] No transcript words to render; copying video cleanly.")
            _shutil.copy2(video_path, output_path)
            return str(output_path)

        template = "gum_gum" if style in ("gum_gum", "2sword", "default") else style
        if template not in {"delhi", "editor_masala", "gum_gum"}:
            template = "gum_gum"
        persona = mode if mode in {"auto", "A", "B"} else "auto"
        default_y = 50

        props: Dict[str, Any] = {
            "template": template,
            "personaMode": persona,
            "transparentOverlay": True,
            "durationInFrames": duration_in_frames,
            "fps": fps,
            "width": width,
            "height": height,
            "transcript": transcript,
            "keywords": [str(k).upper() for k in (keywords or []) if str(k).strip()],
            "textColor": "#FFFFFF",
            "line1Color": "#FFFFFF",
            "line2Color": "#FFFFFF",
            "keywordColor": "#00FF66",
            "heroColor": "#FFD700",
            "glowIntensity": 1.3,
            "shadowIntensity": 1.6,
            "fontSize": 46,
            "line1FontSize": 38,
            "line2FontSize": 46,
            "keywordFontSize": 50,
            "letterSpacing": 2,
            "popScaleAmount": 1.12,
            "lineGap": 4,
            "captionYPercent": default_y,
        }
        if style_overrides:
            props.update(style_overrides)

        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        tmp_dir = out_p.parent / f".remotion_tmp_{_uuid.uuid4().hex[:8]}"
        tmp_dir.mkdir(parents=True, exist_ok=True)

        props_file = tmp_dir / "props.json"
        overlay_mov = tmp_dir / "caption_overlay.mov"

        try:
            with open(props_file, "w", encoding="utf-8") as pf:
                _json.dump(props, pf, ensure_ascii=False)

            print(
                f"[CAPTIONS] Remotion Option B ({template}) rendering "
                f"{len(transcript)} words @ {width}x{height} {fps}fps ({duration:.2f}s)..."
            )
            remotion_cmd = [
                "npx",
                "remotion",
                "render",
                "src/index.ts",
                "ViralCaptionComponent",
                str(overlay_mov),
                f"--props={props_file}",
                "--codec=prores",
                "--prores-profile=4444",
                "--pixel-format=yuva444p10le",
                "--image-format=png",
            ]
            use_shell = _os.name == "nt"
            rem_res = _sub.run(
                remotion_cmd,
                cwd=str(remotion_dir),
                shell=use_shell,
                capture_output=True,
                text=True,
                timeout=900,
            )
            if rem_res.returncode != 0 or not overlay_mov.exists():
                err_tail = (rem_res.stderr or rem_res.stdout or "")[-1200:]
                raise RuntimeError(f"Remotion render failed (rc={rem_res.returncode}): {err_tail}")

            from thousand_sunny.utils.runtime_compat import ffmpeg_video_encoder_args
            print("[CAPTIONS] Compositing transparent Remotion overlay onto anime video...")
            comp_cmd = [
                "ffmpeg",
                "-y",
                "-i", str(video_path),
                "-i", str(overlay_mov),
                "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[v]",
                "-map", "[v]",
                "-map", "0:a?",
                *ffmpeg_video_encoder_args("fast", "18"),
                "-pix_fmt", "yuv420p",
                "-c:a", "copy",
                "-movflags", "+faststart",
                str(out_p),
            ]
            comp_res = _sub.run(comp_cmd, capture_output=True, text=True, timeout=300)
            if comp_res.returncode != 0 or not out_p.exists():
                raise RuntimeError(f"FFmpeg overlay composite failed: {(comp_res.stderr or '')[-800:]}")

            print(f"[CAPTIONS] Remotion Option B burn complete -> {out_p}")
            return str(out_p)
        finally:
            try:
                _shutil.rmtree(tmp_dir, ignore_errors=True)
            except Exception:
                pass

    def _chunk_words_two_line(
        self,
        transcript: List[Dict[str, Any]],
        max_words_per_chunk: int = 4,
        max_gap_sec: float = 0.45,
    ) -> List[Dict[str, Any]]:
        """Group words into natural Going Merry / Kaggle 2-to-3 word phrases without dangling single words."""
        if not transcript:
            return []

        phrases: List[List[Dict[str, Any]]] = []
        curr: List[Dict[str, Any]] = []
        for word in transcript:
            if not curr:
                curr.append(word)
                continue
            prev = curr[-1]
            gap = float(word.get("start", 0.0)) - float(prev.get("end", 0.0))
            raw_text = str(prev.get("text") or prev.get("word") or "").rstrip()
            ends_sentence = raw_text.endswith((".", "!", "?"))
            if gap > max_gap_sec or ends_sentence:
                phrases.append(curr)
                curr = [word]
            else:
                curr.append(word)
        if curr:
            phrases.append(curr)

        chunks: List[List[Dict[str, Any]]] = []
        for p in phrases:
            i = 0
            n = len(p)
            while i < n:
                rem = n - i
                if rem <= max_words_per_chunk:
                    take = rem
                elif rem == 5:
                    take = 2
                elif rem == 6:
                    take = 3
                else:
                    take = 3
                chunks.append(p[i:i+take])
                i += take

        out: List[Dict[str, Any]] = []
        for idx, group in enumerate(chunks):
            if len(group) <= 3:
                line1 = []
                line2 = group
            else:
                split_at = (len(group) + 1) // 2
                line1 = group[:split_at]
                line2 = group[split_at:]
            chunk_start = float(group[0].get("start", 0.0))
            chunk_end = float(group[-1].get("end", chunk_start + 0.3))
            out.append({
                "id": idx,
                "start": max(0.0, round(chunk_start - 0.05, 3)),
                "end": round(chunk_end, 3),
                "displayEnd": round(chunk_end + 0.35, 3),
                "words": group,
                "line1": line1,
                "line2": line2,
            })
        return out

    def _try_lightning_remotion(
        self,
        video_path: str,
        props: Dict[str, Any],
        output_path: str,
    ) -> Optional[str]:
        """Try Going Merry Lightning GPU Remotion server only if LIGHTNING_RENDER_URL responds within 2.5s."""
        import json as _json
        import os as _os
        import urllib.request as _req

        url = _os.environ.get("LIGHTNING_RENDER_URL", "").strip().rstrip("/")
        if not url:
            return None
        try:
            health = _req.Request(f"{url}/health", headers={"User-Agent": "ThousandSunny/2.0"})
            with _req.urlopen(health, timeout=2.5) as resp:
                if resp.status != 200:
                    return None
        except Exception:
            return None

        # Remote GPU server is awake; submit Option B transparent overlay render
        try:
            import subprocess as _sub
            import tempfile as _tf
            import uuid as _uuid

            payload = _json.dumps(props, ensure_ascii=False).encode("utf-8")
            render_req = _req.Request(
                f"{url}/render-captions",
                data=payload,
                headers={"Content-Type": "application/json", "User-Agent": "ThousandSunny/2.0"},
                method="POST",
            )
            tmp_dir = Path(_tf.gettempdir()) / f"ts_lightning_{_uuid.uuid4().hex[:8]}"
            tmp_dir.mkdir(parents=True, exist_ok=True)
            overlay_mov = tmp_dir / "lightning_overlay.mov"
            with _req.urlopen(render_req, timeout=300) as r:
                overlay_mov.write_bytes(r.read())

            from thousand_sunny.utils.runtime_compat import ffmpeg_video_encoder_args
            comp_cmd = [
                "ffmpeg", "-y",
                "-i", str(video_path),
                "-i", str(overlay_mov),
                "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[v]",
                "-map", "[v]", "-map", "0:a?",
                *ffmpeg_video_encoder_args("fast", "18"),
                "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart",
                str(output_path),
            ]
            res = _sub.run(comp_cmd, capture_output=True, text=True, timeout=300)
            if res.returncode == 0 and Path(output_path).exists():
                return str(output_path)
        except Exception as exc:
            print(f"[CAPTIONS] Lightning GPU render skipped ({exc}); trying local engine...")
        return None

    def burn_playwright_gum_gum(
        self,
        video_path: str,
        words: List[Dict[str, Any]],
        output_path: str,
        style: str = "gum_gum",
        keywords: Optional[List[str]] = None,
        style_overrides: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        Going Merry GumGumCaption transparent PNG frame compositor using Playwright Chromium
        and KOMIKAX_.ttf — produces identical look to Remotion Option B even when native
        remotion.exe binary is blocked by Windows Application Control.
        """
        import base64 as _b64
        import json as _json
        import math as _math
        import shutil as _shutil
        import subprocess as _sub
        import uuid as _uuid
        from playwright.sync_api import sync_playwright

        meta = self._probe_video_meta(video_path)
        width, height, fps, duration = meta["width"], meta["height"], meta["fps"], meta["duration"]
        total_frames = max(1, int(_math.ceil(duration * fps)))
        transcript = self._prepare_remotion_transcript(words, max_duration=duration)
        if not transcript:
            _shutil.copy2(video_path, output_path)
            return str(output_path)

        chunks = self._chunk_words_two_line(transcript)
        style_norm = str(style or "").strip().lower()
        if style_norm in ("ivy", "ivy_green", "ivy_blue", "ivy_pink", "ivy_violet", "ivy_gold"):
            return self.burn_playwright_ivy(
                video_path=video_path,
                words=words,
                output_path=output_path,
                style=style_norm,
                keywords=keywords,
                style_overrides=style_overrides,
            )

        remotion_dir = Path(getattr(self, "remotion_dir", Path(__file__).resolve().parent.parent / "remotion"))
        font_path = remotion_dir / "src" / "KOMIKAX_.ttf"
        if not font_path.exists():
            font_path = Path(__file__).resolve().parent.parent / "remotion" / "src" / "KOMIKAX_.ttf"

        font_css = ""
        if font_path.exists():
            b64_font = _b64.b64encode(font_path.read_bytes()).decode("ascii")
            font_css = (
                "@font-face { font-family: 'Komika Axis'; "
                f"src: url('data:font/truetype;base64,{b64_font}') format('truetype'); font-display: block; }}"
            )

        y_pct = (style_overrides or {}).get("captionYPercent", 50)
        l1_size = (style_overrides or {}).get("line1FontSize", 42)
        l2_size = (style_overrides or {}).get("line2FontSize", 54)
        line_gap = (style_overrides or {}).get("lineGap", 4)
        pop_scale = (style_overrides or {}).get("popScaleAmount", 1.15)
        letter_spacing = (style_overrides or {}).get("letterSpacing", 1.5)
        kw_upper = sorted({str(k).upper() for k in (keywords or []) if str(k).strip()})

        html_doc = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
{font_css}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: {width}px;
  height: {height}px;
  background: transparent;
  overflow: hidden;
  font-family: 'Komika Axis', 'Impact', 'Arial Black', sans-serif;
}}
#stage {{
  position: relative;
  width: {width}px;
  height: {height}px;
  background: transparent;
}}
#caption-wrap {{
  position: absolute;
  top: {y_pct}%;
  left: 0;
  right: 0;
  transform: translateY(-50%);
  display: flex;
  justify-content: center;
  align-items: center;
  pointer-events: none;
  padding: 0 24px;
}}
#caption-box {{
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: {line_gap}px;
}}
.row {{
  display: flex;
  flex-wrap: nowrap;
  justify-content: center;
}}
.word {{
  display: inline-block;
  margin: 0 6px;
  font-family: 'Komika Axis', 'Impact', 'Arial Black', sans-serif;
  font-weight: 900;
  letter-spacing: {letter_spacing}px;
  text-transform: uppercase;
  line-height: 1.2;
  user-select: none;
}}
.line1 .word {{ font-size: {l1_size}px; }}
.line2 .word {{ font-size: {l2_size}px; }}
</style>
</head>
<body>
<div id="stage"><div id="caption-wrap"><div id="caption-box"></div></div></div>
<script>
const CHUNKS = {_json.dumps(chunks, ensure_ascii=False)};
const KEYWORDS = new Set({_json.dumps(kw_upper)});
// Exact TWO_SWORD_ACCENT_COLORS from Composition.tsx lines 634-643
const ACCENTS = ["#FF2A4D", "#00FF66", "#2563EB", "#FFD700", "#00E5FF", "#FF007F", "#FF6B00", "#8B5CF6"];
const POP_SCALE = {pop_scale};

function hexToRgb(hex) {{
  const c = (hex || "#00FF66").startsWith("#") ? hex : "#00FF66";
  return [
    parseInt(c.slice(1, 3), 16) || 0,
    parseInt(c.slice(3, 5), 16) || 255,
    parseInt(c.slice(5, 7), 16) || 102,
  ];
}}

function buildGlowShadow(color, isGlowTarget) {{
  const outline = [
    "2px 2px 0px rgba(0,0,0,1)",
    "-2px -2px 0px rgba(0,0,0,1)",
    "2px -2px 0px rgba(0,0,0,1)",
    "-2px 2px 0px rgba(0,0,0,1)",
  ];
  if (!isGlowTarget) {{
    return outline.concat(["0 4px 16px rgba(0,0,0,0.95)"]).join(", ");
  }}
  const [r, g, b] = hexToRgb(color);
  return outline.concat([
    `0 0 12px rgba(${{r}},${{g}},${{b}},0.85)`,
    `0 0 32px rgba(${{r}},${{g}},${{b}},0.50)`,
    "0 4px 16px rgba(0,0,0,0.95)",
  ]).join(", ");
}}

function springPop(elapsed) {{
  // Matches Remotion spring(damping: 14, stiffness: 220, mass: 0.8) drop-in & settle
  if (elapsed <= 0) return 0;
  if (elapsed >= 0.28) return 1;
  const omega = 16.5;
  const zeta = 0.53;
  const wd = omega * Math.sqrt(1 - zeta * zeta);
  return 1 - Math.exp(-zeta * omega * elapsed) * (
    Math.cos(wd * elapsed) + (zeta / Math.sqrt(1 - zeta * zeta)) * Math.sin(wd * elapsed)
  );
}}

function findActiveChunk(t) {{
  // Exact Composition.tsx findLastIndexHelper(p => t >= p.startTime - 0.05) + endTime + 0.4
  let active = null;
  for (let i = CHUNKS.length - 1; i >= 0; i--) {{
    if (t >= CHUNKS[i].start) {{
      active = CHUNKS[i];
      break;
    }}
  }}
  if (active && t > active.displayEnd) return null;
  return active;
}}

function renderLine(words, cls, line1Color, accentColor, t) {{
  if (!words || words.length === 0) return "";
  const items = words.map(w => {{
    // Exact Kaggle / Going Merry word cleaning: UPPERCASE stripped of edge punctuation
    const displayText = (w.text || w.word || "").toUpperCase().trim().replace(/^[.,!?'"]+|[.,!?'"]+$/g, "");
    if (!displayText) return "";
    const norm = displayText.replace(/[^A-Z0-9']/g, "");
    const isKw = KEYWORDS.has(norm);
    const isActive = t >= w.start && t <= (w.end + 0.08);

    let color = "#FFFFFF";
    let isGlow = false;
    let scale = 1.0;
    let rot = 0;

    if (isActive) {{
      isGlow = true;
      const pop = springPop(t - w.start);
      scale = (POP_SCALE + (1.0 - POP_SCALE) * pop).toFixed(3);
      rot = isKw ? -2 : 0;
      // Going Merry HypeMontage emotion palette: Radiant Gold for God/Awakening, Blood Red for Danger
      if (["JOYBOY", "RETURNED", "GEAR", "FIVE", "PEAK", "DRUMS", "LIBERATION", "GOD", "SUN", "NIKA"].some(k => norm.includes(k))) {{
        color = "#FFD700";
      }} else if (["DEAD", "DIE", "LOST", "KILL"].some(k => norm.includes(k))) {{
        color = "#FF1A2A";
      }} else if (isKw) {{
        color = "#00F0FF";
      }} else {{
        color = accentColor;
      }}
    }} else if (cls === "line1") {{
      color = line1Color;
    }} else {{
      color = "#FFFFFF";
    }}

    const shadow = buildGlowShadow(color, isGlow);
    return `<span class="word" style="opacity:1; color:${{color}}; text-shadow:${{shadow}}; transform:scale(${{scale}}) rotate(${{rot}}deg);">${{displayText}}</span>`;
  }}).join("");
  return `<div class="row ${{cls}}">${{items}}</div>`;
}}

window.__renderTime = function(t) {{
  const box = document.getElementById("caption-box");
  const activeChunk = findActiveChunk(t);
  if (!activeChunk) {{
    box.innerHTML = "";
    box.style.opacity = "1";
    box.style.transform = "translateY(0px)";
    return false;
  }}
  const exitStart = activeChunk.end + 0.10;
  const exitProg = t > exitStart ? Math.min(1, (t - exitStart) / 0.30) : 0;
  box.style.opacity = (1 - exitProg).toFixed(3);
  box.style.transform = `translateY(${{(-exitProg * 8).toFixed(2)}}px)`;

  const accent = ACCENTS[activeChunk.id % ACCENTS.length];
  const html1 = renderLine(activeChunk.line1, "line1", "#FFFFFF", accent, t);
  const html2 = renderLine(activeChunk.line2, "line2", "#FFFFFF", accent, t);
  box.innerHTML = html1 + html2;
  return true;
}};
</script>
</body>
</html>"""

        def _is_frame_active(t_val: float) -> Optional[Dict[str, Any]]:
            active = None
            for c in reversed(chunks):
                if t_val >= c["start"]:
                    active = c
                    break
            if active and t_val <= active["displayEnd"]:
                return active
            return None

        return self._run_playwright_png_pipe(
            video_path=video_path,
            html_doc=html_doc,
            is_frame_active=_is_frame_active,
            meta=meta,
            output_path=output_path,
            render_fn="window.__renderTime",
            label=f"Going Merry GumGumCaption Chromium Engine: {len(chunks)} chunks / {len(transcript)} words",
            wait_for_network=False,
        )

    def _run_playwright_png_pipe(
        self,
        video_path: str,
        html_doc: str,
        is_frame_active,
        meta: Dict[str, Any],
        output_path: str,
        render_fn: str = "window.__renderTime",
        label: str = "Playwright Chromium Caption Engine",
        wait_for_network: bool = True,
    ) -> str:
        """Shared Playwright transparent PNG pipe compositor for Going Merry & tscaps styles."""
        import math as _math
        import shutil as _shutil
        import subprocess as _sub
        import uuid as _uuid
        from playwright.sync_api import sync_playwright

        width, height, fps, duration = meta["width"], meta["height"], meta["fps"], meta["duration"]
        total_frames = max(1, int(_math.ceil(duration * fps)))

        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        tmp_dir = out_p.parent / f".pw_captions_{_uuid.uuid4().hex[:8]}"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        ff_log = tmp_dir / "ffmpeg_overlay.log"

        print(f"[CAPTIONS] {label} @ {width}x{height} {fps}fps ({total_frames} frames)...")

        ff_proc = None
        try:
            from thousand_sunny.utils.runtime_compat import (
                ffmpeg_video_encoder_args,
                get_chromium_launch_kwargs,
                run_sync_in_clean_loop,
            )

            def _render_playwright_frames() -> Tuple[int, int]:
                nonlocal ff_proc
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(**get_chromium_launch_kwargs(headless=True))
                    page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
                    if wait_for_network:
                        try:
                            page.set_content(html_doc, wait_until="networkidle", timeout=5000)
                        except Exception:
                            page.set_content(html_doc, timeout=15000)
                    else:
                        page.set_content(html_doc)
                    page.evaluate("() => document.fonts.ready")

                    # Cache empty transparent PNG once so non-speaking frames stream instantly
                    page.evaluate(f"{render_fn}(-1.0)")
                    blank_png = page.screenshot(type="png", omit_background=True)

                    comp_cmd = [
                        "ffmpeg", "-y",
                        "-i", str(video_path),
                        "-f", "image2pipe",
                        "-vcodec", "png",
                        "-framerate", str(fps),
                        "-i", "pipe:0",
                        "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[v]",
                        "-map", "[v]",
                        "-map", "0:a?",
                        *ffmpeg_video_encoder_args("fast", "18"),
                        "-pix_fmt", "yuv420p",
                        "-c:a", "copy",
                        "-movflags", "+faststart",
                        str(out_p),
                    ]
                    with open(ff_log, "w", encoding="utf-8") as logf:
                        ff_proc = _sub.Popen(
                            comp_cmd,
                            stdin=_sub.PIPE,
                            stdout=_sub.DEVNULL,
                            stderr=logf,
                        )
                        assert ff_proc.stdin is not None
                        rendered_active = 0
                        for f_idx in range(total_frames):
                            t_sec = f_idx / float(fps)
                            if is_frame_active(t_sec) is None:
                                ff_proc.stdin.write(blank_png)
                            else:
                                page.evaluate(f"{render_fn}({t_sec:.4f})")
                                frame_png = page.screenshot(type="png", omit_background=True)
                                ff_proc.stdin.write(frame_png)
                                rendered_active += 1
                        ff_proc.stdin.close()
                        rc = ff_proc.wait(timeout=300)

                    browser.close()
                return rc, rendered_active

            rc, rendered_active = run_sync_in_clean_loop(_render_playwright_frames)

            if rc != 0 or not out_p.exists():
                err_txt = ff_log.read_text(encoding="utf-8", errors="ignore")[-800:] if ff_log.exists() else ""
                raise RuntimeError(f"FFmpeg Chromium pipe overlay failed (rc={rc}): {err_txt}")

            print(f"[CAPTIONS] Chromium composite complete ({rendered_active} caption frames) -> {out_p}")
            return str(out_p)
        finally:
            if ff_proc and ff_proc.poll() is None:
                try:
                    ff_proc.kill()
                except Exception:
                    pass
            try:
                _shutil.rmtree(tmp_dir, ignore_errors=True)
            except Exception:
                pass

    def _load_tscaps_assets(self, template_id: str) -> Dict[str, Any]:
        """Load compiled CSS and template.json directly from caption_styles/tscaps/templates/<template_id>/."""
        import json as _json

        project_root = Path(__file__).resolve().parent.parent.parent
        tpl_dir = project_root / "caption_styles" / "tscaps" / "templates" / template_id
        if not tpl_dir.exists():
            for p in Path(__file__).resolve().parents:
                cand = p / "caption_styles" / "tscaps" / "templates" / template_id
                if cand.exists():
                    tpl_dir = cand
                    break

        css_path = tpl_dir / "style.css"
        tpl_path = tpl_dir / "template.json"
        if not css_path.exists() or not tpl_path.exists():
            raise FileNotFoundError(
                f"tscaps '{template_id}' caption template assets not found at {tpl_dir}"
            )

        return {
            "dir": tpl_dir,
            "css": css_path.read_text(encoding="utf-8"),
            "template": _json.loads(tpl_path.read_text(encoding="utf-8")),
        }

    @staticmethod
    def _to_ivy_natural_case(tokens: List[Dict[str, Any]]) -> List[str]:
        """Normalizes ALL-CAPS ASR tokens into natural editorial sentence casing for Ivy while keeping proper names capitalized."""
        proper_names = {
            "I", "I'M", "I'LL", "I'VE", "I'D",
            "LUFFY", "LUFFY'S", "ACE", "ACE'S", "SABO", "MARCO", "ZORO", "SANJI",
            "NAMI", "YAMATO", "KAIDO", "SHANKS", "ROGER", "ROGER'S", "WHITEBEARD",
            "GARP", "AKAINU", "JOYBOY", "NIKA", "ONE", "PIECE", "MARINEFORD",
            "ONIGASHIMA", "WANO", "GOD", "PIRATE", "PIRATES", "KING"
        }
        all_upper = all(
            str(w.get("text") or w.get("word") or "").strip().isupper()
            for w in tokens
            if any(c.isalpha() for c in str(w.get("text") or w.get("word") or ""))
        )
        out = []
        for idx, w in enumerate(tokens):
            raw = str(w.get("text") or w.get("word") or "").strip()
            if not all_upper:
                out.append(raw)
                continue
            up = raw.upper()
            stripped = re.sub(r"[^A-Z0-9']", "", up)
            if stripped in proper_names:
                if stripped in ("I", "I'M", "I'LL", "I'VE", "I'D"):
                    out.append(up[0] + up[1:].lower())
                else:
                    out.append(up.title())
            elif idx == 0:
                out.append(raw.lower().capitalize())
            else:
                out.append(raw.lower())
        return out

    def _chunk_words_ivy(
        self,
        transcript: List[Dict[str, Any]],
        keywords: Optional[List[str]] = None,
        max_duration: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Implements tscaps 'Ivy' segmentSplitters + lineSplitter:
        - Clause pauses & optimal char limit (~4..21 chars)
        - Gap-free continuity between segments
        - Isolated-word rule: minPlainSegmentsBetween=2, minLetters=4, minSecondsOnScreen=0.6, pickBy='spoken-duration'
        """
        if not transcript:
            return []

        kw_upper = {str(k).upper().strip(".,!?\"'") for k in (keywords or []) if str(k).strip()}

        # 1. Clause + char-budget segmentation (maxChars=21, minChars=4)
        raw_segments: List[List[Dict[str, Any]]] = []
        curr: List[Dict[str, Any]] = []
        curr_chars = 0

        for idx, word in enumerate(transcript):
            txt = str(word.get("text") or word.get("word") or "").strip()
            if not txt:
                continue
            w_item = {
                "text": txt,
                "start": float(word.get("start", 0.0)),
                "end": float(word.get("end", float(word.get("start", 0.0)) + 0.25)),
            }
            if not curr:
                curr.append(w_item)
                curr_chars = len(txt)
                continue

            gap = w_item["start"] - curr[-1]["end"]
            prev_txt = curr[-1]["text"]
            clause_break = prev_txt.endswith((".", "!", "?", ";"))
            comma_break = prev_txt.endswith((",", ":")) and curr_chars >= 12
            next_chars = curr_chars + 1 + len(txt)

            if gap >= 0.45 or clause_break or comma_break or (next_chars > 21 and curr_chars >= 4):
                raw_segments.append(curr)
                curr = [w_item]
                curr_chars = len(txt)
            else:
                curr.append(w_item)
                curr_chars = next_chars

        if curr:
            raw_segments.append(curr)

        # 2. Apply gap_free + isolated-word selection (minPlainSegmentsBetween=2)
        out_segments: List[Dict[str, Any]] = []
        plain_since_iso = 2  # Allow opening hook segment to pop immediately

        for s_idx, group in enumerate(raw_segments):
            seg_start = float(group[0]["start"])
            raw_end = float(group[-1]["end"])
            next_start = float(raw_segments[s_idx + 1][0]["start"]) if (s_idx + 1 < len(raw_segments)) else None
            if next_start is not None and (next_start - raw_end) <= 0.85:
                seg_end = max(raw_end + 0.08, next_start)
            else:
                seg_end = raw_end + 0.35
            if max_duration is not None:
                seg_end = min(seg_end, float(max_duration))
            seg_dur = seg_end - seg_start

            cased_tokens = self._to_ivy_natural_case(group)

            # Decide if this segment gets an isolated Playfair neon-green punch word
            iso_idx: Optional[int] = None
            if plain_since_iso >= 2 and len(group) >= 2 and seg_dur >= 0.60:
                best_score = -1.0
                for wi, w in enumerate(group):
                    alpha = re.sub(r"[^A-Za-z]", "", cased_tokens[wi])
                    if len(alpha) < 4:
                        continue
                    spoken_dur = max(0.05, float(w["end"]) - float(w["start"]))
                    bonus = 0.12 if alpha.upper() in kw_upper else 0.0
                    score = spoken_dur + bonus
                    if score > best_score:
                        best_score = score
                        iso_idx = wi

            if iso_idx is not None:
                plain_since_iso = 0
            else:
                plain_since_iso += 1

            tagged_words: List[Dict[str, Any]] = []
            for wi, w in enumerate(group):
                w_txt = cased_tokens[wi]
                tags = []
                if iso_idx is not None and wi == iso_idx:
                    tags.extend(["emphasis", "isolated"])
                    w_txt = re.sub(r"[.,!?;:]+$", "", w_txt) or w_txt
                w_st = round(float(w["start"]), 3)
                w_en = round(max(w_st + 0.12, float(w["end"])), 3)
                tagged_words.append({
                    "id": wi,
                    "text": w_txt,
                    "start": w_st,
                    "end": w_en,
                    "tags": tags,
                    "is_isolated": bool(iso_idx is not None and wi == iso_idx),
                })

            if iso_idx is not None:
                if iso_idx == 0:
                    lines = [[tagged_words[0]], tagged_words[1:]]
                else:
                    rest = [w for idx2, w in enumerate(tagged_words) if idx2 != iso_idx]
                    lines = [rest, [tagged_words[iso_idx]]]
            else:
                lines = [tagged_words]

            out_segments.append({
                "index": s_idx,
                "start": round(seg_start, 3),
                "end": round(seg_end, 3),
                "has_isolated": iso_idx is not None,
                "lines": lines,
                "words": tagged_words,
            })

        return out_segments

    def burn_playwright_ivy(
        self,
        video_path: str,
        words: List[Dict[str, Any]],
        output_path: str,
        style: str = "ivy",
        keywords: Optional[List[str]] = None,
        style_overrides: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        Renders the exact tscaps 'Ivy' caption style from caption_styles/tscaps/templates/ivy/
        (heavy Inter 800 fade-in + Playfair Display 900 italic glowing accent word lifting onto its own row).
        """
        import json as _json
        import shutil as _shutil

        ivy_assets = self._load_tscaps_assets("ivy")
        ivy_css = ivy_assets["css"]
        ivy_tpl = ivy_assets["template"]

        meta = self._probe_video_meta(video_path)
        width, height, duration = meta["width"], meta["height"], meta["duration"]

        transcript = self._prepare_remotion_transcript(words, max_duration=duration)
        if not transcript:
            _shutil.copy2(video_path, output_path)
            return str(output_path)

        segments = self._chunk_words_ivy(transcript, keywords=keywords, max_duration=duration)
        if not segments:
            _shutil.copy2(video_path, output_path)
            return str(output_path)

        overrides = style_overrides or {}
        variant_colors = {
            "ivy": "#2bf52b",
            "ivy_green": "#2bf52b",
            "ivy_blue": "#3d8bff",
            "ivy_pink": "#ff3da8",
            "ivy_violet": "#a64dff",
            "ivy_gold": "#ffc933",
        }
        tag_color = str(overrides.get("tagColor") or variant_colors.get(str(style).lower(), "#2bf52b"))
        y_pct = float(overrides.get("captionYPercent", 55))
        # Scale slightly bigger inside square/9:10 frames while preserving Ivy's tight 4cqh default
        font_cqh = float(overrides.get("fontSizeCqh", 4.3 if abs(width - height) <= 160 else 3.8))

        html_doc = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400..900&family=Playfair+Display:ital,wght@1,900&display=swap" />
<style>
*, *::before, *::after {{
  box-sizing: border-box;
  margin: 0;
  padding: 0;
  animation-play-state: paused !important;
  animation-fill-mode: both !important;
}}
html, body {{
  width: {width}px;
  height: {height}px;
  background: transparent;
  overflow: hidden;
}}
#stage {{
  position: relative;
  width: {width}px;
  height: {height}px;
  container-type: size;
  background: transparent;
}}
.caption-overlay {{
  position: absolute;
  top: {y_pct}%;
  left: 5%;
  right: 5%;
  transform: translateY(-50%);
  display: flex;
  justify-content: center;
  align-items: center;
  pointer-events: none;
}}
.line {{
  white-space: nowrap;
}}
{ivy_css}
</style>
</head>
<body>
<div id="stage"><div class="caption-overlay" id="overlay"></div></div>
<script>
const SEGMENTS = {_json.dumps(segments, ensure_ascii=False)};
const TAG_COLOR = {_json.dumps(tag_color)};
const FONT_SIZE_CQH = {font_cqh:.2f};

function escHtml(s) {{
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}}

function findActiveSegment(t) {{
  for (let i = 0; i < SEGMENTS.length; i++) {{
    if (t >= SEGMENTS[i].start && t <= SEGMENTS[i].end) {{
      return SEGMENTS[i];
    }}
  }}
  return null;
}}

window.__renderIvyTime = function(t) {{
  const overlay = document.getElementById("overlay");
  const seg = findActiveSegment(t);
  if (!seg) {{
    overlay.innerHTML = "";
    return false;
  }}

  const lines = seg.lines || [];
  const allWords = seg.words || [];
  const lastWord = allWords[allWords.length - 1] || {{ text: "" }};
  let maxLineWidthEm = 3.5;
  lines.forEach(lw => {{
    const wEm = Math.max(3.5, lw.map(w => w.text).join(" ").length * 0.56);
    if (wEm > maxLineWidthEm) maxLineWidthEm = wEm;
  }});

  const segStyle = [
    `--tscaps-font-family: 'Inter', 'Segoe UI', Arial, sans-serif`,
    `--tscaps-font-weight: 800`,
    `--tscaps-font-size: ${{FONT_SIZE_CQH}}cqh`,
    `--tscaps-letter-spacing: -0.045em`,
    `--tscaps-word-spacing: 0.1em`,
    `--tscaps-line-spacing: 0em`,
    `--tscaps-primary-color: #ffffff`,
    `--tscaps-tag-color: ${{TAG_COLOR}}`,
    `--tscaps-tag-font-family: 'Playfair Display', Georgia, serif`,
    `--tscaps-tag-font-weight: 900`,
    `--tscaps-tag-font-scale: 1.6`,
    `--tscaps-shadow-distance: 0.04em`,
    `--tscaps-shadow-blur: 0.25em`,
    `--tscaps-shadow-color: #000000`,
    `--tscaps-glow-radius: 0.1em`,
    `--segment-index: ${{seg.index}}`,
    `--segment-char-count: ${{allWords.map(w => w.text).join(" ").length}}`,
    `--segment-width-em: ${{maxLineWidthEm.toFixed(2)}}`,
    `--word-count: ${{allWords.length}}`,
    `--last-word-char-count: ${{lastWord.text.length}}`,
    `--on-segment-starts: ${{(seg.start - t).toFixed(4)}}s`,
    `--on-segment-ends: ${{(seg.end - t).toFixed(4)}}s`,
    `--segment-duration: ${{(seg.end - seg.start).toFixed(4)}}s`,
  ].join("; ");

  const opensIso = lines.length > 1 && lines[0].length === 1 && lines[0][0].tags.includes("emphasis");
  const closesIso = lines.length > 1 && lines[lines.length - 1].length === 1 && lines[lines.length - 1][0].tags.includes("emphasis");
  const segClasses = [
    "segment",
    seg.index === 0 ? "first-segment-in-document" : "last-segment-in-document",
    opensIso ? "opens-with-isolated-line" : "",
    closesIso ? "closes-with-isolated-line" : "",
  ].filter(Boolean).join(" ");

  let prevLineWidthEm = 0;
  const linesHtml = lines.map((lineWords, lIdx) => {{
    const lStart = lineWords[0].start;
    const lEnd = lineWords[lineWords.length - 1].end;
    const lState = t < lStart ? "line-not-narrated-yet" : (t <= lEnd ? "line-being-narrated" : "line-already-narrated");
    const isIso = lineWords.length === 1 && lines.length > 1 && lineWords[0].tags.includes("emphasis");
    const lineClasses = [
      "line",
      lState,
      lIdx === 0 ? "first-line-in-segment" : "",
      lIdx === lines.length - 1 ? "last-line-in-segment" : "",
      isIso ? "isolated-line" : "",
    ].filter(Boolean).join(" ");

    const charCount = lineWords.map(w => w.text).join(" ").length;
    const scaleBias = isIso ? 0.95 : 0.56;
    const estWidthEm = Math.max(3.5, charCount * scaleBias);
    const lStyle = [
      `--line-char-count: ${{charCount}}`,
      `--line-width-em: ${{estWidthEm.toFixed(2)}}`,
      `--previous-line-width-em: ${{(prevLineWidthEm || estWidthEm).toFixed(2)}}`,
      `--word-count: ${{lineWords.length}}`,
      `--on-line-being-narrated-starts: ${{(lStart - t).toFixed(4)}}s`,
    ].join("; ");
    prevLineWidthEm = estWidthEm;

    const wordsHtml = lineWords.map((w, wIdx) => {{
      const wState = t < w.start ? "word-not-narrated-yet" : (t <= w.end ? "word-being-narrated" : "word-already-narrated");
      const wClasses = [
        "word",
        wState,
        ...(w.tags || []),
        wIdx === 0 ? "first-word-in-line" : "",
        wIdx === lineWords.length - 1 ? "last-word-in-line" : "",
        (lIdx === 0 && wIdx === 0) ? "first-word-in-segment" : "",
        (lIdx === lines.length - 1 && wIdx === lineWords.length - 1) ? "last-word-in-segment" : "",
      ].filter(Boolean).join(" ");

      const wStyle = [
        `--word-index: ${{wIdx}}`,
        `--word-char-count: ${{w.text.length}}`,
        `--on-word-being-narrated-starts: ${{(w.start - t).toFixed(4)}}s`,
        `--on-word-already-narrated-starts: ${{(w.end - t).toFixed(4)}}s`,
        `--word-being-narrated-duration: ${{(w.end - w.start).toFixed(4)}}s`,
      ].join("; ");

      const chars = Array.from(w.text);
      const inner = chars.map((ch, cIdx) => {{
        return `<span class="letter" style="--letter-index:${{cIdx}}; --letter-count:${{chars.length}};">${{escHtml(ch)}}</span>`;
      }}).join("");
      return `<span class="${{wClasses}}" style="${{wStyle}}">${{inner}}</span>`;
    }}).join("");

    return `<div class="${{lineClasses}}" style="${{lStyle}}">${{wordsHtml}}</div>`;
  }}).join("");

  overlay.innerHTML = `<div class="${{segClasses}}" style="${{segStyle}}">${{linesHtml}}</div>`;
  return true;
}};
</script>
</body>
</html>"""

        def _is_seg_active(t_val: float) -> Optional[Dict[str, Any]]:
            for seg in segments:
                if seg["start"] <= t_val <= seg["end"]:
                    return seg
            return None

        return self._run_playwright_png_pipe(
            video_path=video_path,
            html_doc=html_doc,
            is_frame_active=_is_seg_active,
            meta=meta,
            output_path=output_path,
            render_fn="window.__renderIvyTime",
            label=f"Ivy (tscaps Inter + Playfair Display) Chromium Engine: {len(segments)} segments / {len(transcript)} words",
            wait_for_network=True,
        )

    def burn_captions(
        self,
        video_path: str,
        words: List[Dict[str, Any]],
        output_path: str,
        title: Optional[str] = None,
        style: str = "ivy",
        mode: str = "auto",
        keywords: Optional[List[str]] = None,
        style_overrides: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        High-level dispatcher for Going Merry GumGumCaption Option B overlay:
        1) Remote Lightning GPU Remotion worker if LIGHTNING_RENDER_URL is healthy.
        2) Local Remotion CLI (`npx remotion render`) if permitted by host policy.
        3) Local Playwright Chromium + Komika Axis (`GumGumCaption`) transparent PNG overlay.
        4) Native 2-Sword ASS fallback if browser rendering unavailable.
        """
        import math as _math

        style_norm = str(style or "").strip().lower()
        if style_norm in ("ivy", "ivy_green", "ivy_blue", "ivy_pink", "ivy_violet", "ivy_gold"):
            try:
                return self.burn_playwright_ivy(
                    video_path=video_path,
                    words=words,
                    output_path=output_path,
                    style=style_norm,
                    keywords=keywords,
                    style_overrides=style_overrides,
                )
            except Exception as exc:
                print(f"[CAPTIONS] Ivy Chromium engine failed ({exc}); falling back to Native 2-Sword ASS Engine...")
                return self.burn_2sword_captions_fast(
                    video_path, words, output_path, mode=mode, style_overrides=style_overrides
                )

        meta = self._probe_video_meta(video_path)
        transcript = self._prepare_remotion_transcript(words, max_duration=meta["duration"])
        is_square = meta["width"] == meta["height"]
        props: Dict[str, Any] = {
            "template": "gum_gum" if style in ("gum_gum", "2sword", "default") else style,
            "personaMode": mode if mode in {"auto", "A", "B"} else "auto",
            "transparentOverlay": True,
            "durationInFrames": max(1, int(_math.ceil(meta["duration"] * meta["fps"]))),
            "fps": meta["fps"],
            "width": meta["width"],
            "height": meta["height"],
            "transcript": transcript,
            "keywords": [str(k).upper() for k in (keywords or []) if str(k).strip()],
            "captionYPercent": (style_overrides or {}).get("captionYPercent", 50),
        }
        if style_overrides:
            props.update(style_overrides)

        # Tier 1: Lightning GPU cluster (fast 2.5s health gate)
        lightning_out = self._try_lightning_remotion(video_path, props, output_path)
        if lightning_out:
            return lightning_out

        # Tier 2: Local Remotion CLI Option B
        if (Path(self.remotion_dir) / "package.json").exists():
            try:
                return self.burn_remotion_captions(
                    video_path=video_path,
                    words=words,
                    output_path=output_path,
                    title=title,
                    style=style,
                    mode=mode,
                    keywords=keywords,
                    style_overrides=style_overrides,
                )
            except Exception as exc:
                print(f"[CAPTIONS] Local Remotion CLI unavailable ({str(exc)[:140]}); switching to Going Merry Chromium GumGumCaption engine...")

        # Tier 3: Going Merry GumGumCaption via Playwright Chromium + KOMIKAX_.ttf
        try:
            return self.burn_playwright_gum_gum(
                video_path=video_path,
                words=words,
                output_path=output_path,
                style=style,
                keywords=keywords,
                style_overrides=style_overrides,
            )
        except Exception as exc:
            print(f"[CAPTIONS] Chromium caption engine failed ({exc}); falling back to Native 2-Sword ASS Engine...")
            return self.burn_2sword_captions_fast(
                video_path, words, output_path, mode=mode, style_overrides=style_overrides
            )
