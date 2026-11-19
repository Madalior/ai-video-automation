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
        margin_v: Optional[int] = None
    ) -> str:
        """
        Generates an Advanced SubStation Alpha (.ass) file faithfully reproducing
        the 2-Sword style caption architecture natively in Python.
        """
        keywords = keywords or set()
        res_x, res_y = (1080, 1920) if aspect_ratio == "9:16" else (1080, 1080)
        if margin_v is None:
            margin_v = 750 if aspect_ratio == "9:16" else 120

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
        aspect_ratio: str = "9:16"
    ) -> Optional[str]:
        """
        Fast native FFmpeg burn using generated 2-Sword ASS subtitles.
        Takes <2 seconds with 0 Node.js overhead.
        """
        if not os.path.exists(video_path):
            print(f"[CAPTIONS] Video not found: {video_path}")
            return None

        # 1. Detect keywords
        keywords = self.keyword_detector.detect(words, max_keywords=8)

        # 2. Generate ASS subtitle file
        ass_temp = Path(output_path).parent / f"temp_{Path(video_path).stem}_2sword.ass"
        self.generate_2sword_ass(words, str(ass_temp), keywords=keywords, aspect_ratio=aspect_ratio, mode=mode)

        # 3. FFmpeg subtitle filter
        ass_escaped = str(ass_temp).replace("\\", "/").replace(":", "\\:")
        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-vf", f"subtitles='{ass_escaped}'",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "18",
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
        style: str = "gum_gum",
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

            print("[CAPTIONS] Compositing transparent Remotion overlay onto anime video...")
            comp_cmd = [
                "ffmpeg",
                "-y",
                "-i", str(video_path),
                "-i", str(overlay_mov),
                "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[v]",
                "-map", "[v]",
                "-map", "0:a?",
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "18",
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

            comp_cmd = [
                "ffmpeg", "-y",
                "-i", str(video_path),
                "-i", str(overlay_mov),
                "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[v]",
                "-map", "[v]", "-map", "0:a?",
                "-c:v", "libx264", "-preset", "fast", "-crf", "18",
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

        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        tmp_dir = out_p.parent / f".pw_captions_{_uuid.uuid4().hex[:8]}"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        ff_log = tmp_dir / "ffmpeg_overlay.log"

        def _is_frame_active(t_val: float) -> Optional[Dict[str, Any]]:
            active = None
            for c in reversed(chunks):
                if t_val >= c["start"]:
                    active = c
                    break
            if active and t_val <= active["displayEnd"]:
                return active
            return None

        print(
            f"[CAPTIONS] Going Merry GumGumCaption Chromium Engine: "
            f"{len(chunks)} chunks / {len(transcript)} words @ {width}x{height} {fps}fps ({total_frames} frames)..."
        )

        ff_proc = None
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
                page.set_content(html_doc)
                page.evaluate("() => document.fonts.ready")

                # Cache empty transparent PNG once so non-speaking frames stream instantly
                page.evaluate("window.__renderTime(-1.0)")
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
                    "-c:v", "libx264",
                    "-preset", "fast",
                    "-crf", "18",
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
                        if _is_frame_active(t_sec) is None:
                            ff_proc.stdin.write(blank_png)
                        else:
                            page.evaluate(f"window.__renderTime({t_sec:.4f})")
                            frame_png = page.screenshot(type="png", omit_background=True)
                            ff_proc.stdin.write(frame_png)
                            rendered_active += 1
                    ff_proc.stdin.close()
                    rc = ff_proc.wait(timeout=300)

                browser.close()

            if rc != 0 or not out_p.exists():
                err_txt = ff_log.read_text(encoding="utf-8", errors="ignore")[-800:] if ff_log.exists() else ""
                raise RuntimeError(f"FFmpeg Chromium pipe overlay failed (rc={rc}): {err_txt}")

            print(f"[CAPTIONS] Going Merry GumGumCaption composite complete ({rendered_active} caption frames) -> {out_p}")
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

    def burn_captions(
        self,
        video_path: str,
        words: List[Dict[str, Any]],
        output_path: str,
        title: Optional[str] = None,
        style: str = "gum_gum",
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
            return self.burn_2sword_captions_fast(video_path, words, output_path, mode=mode)
