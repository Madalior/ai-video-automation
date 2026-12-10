"""
sanji_suki_captions.py - Dedicated Suki Caption Engine for Sanji
==============================================================
Isolated Suki (`caption_styles/tscaps/templates/suki/`) caption renderer for Sanji
so shared modules used by Luffy and Zoro remain untouched.

Matches `caption_styles/tscaps/preview.html` Suki 1:1 in structure, scale,
and motion:
- 2-line unified Suki lockup (one consistent anchor in the frame, never split
  into two separate top + bottom captions):
    * Line 1 (`first-line-in-segment`): all other words tucked above the left edge,
      each sliding in horizontally with `tscaps-smear-in` right when spoken
      (`--entrance-fade: 0` so upcoming words stay hidden until spoken).
    * Line 2 (`isolated-line`): one huge tightly-tracked heavy Inter punch word
      dropping in via `tscaps-suki-headline-in` in Suki's palette gradient.
- Continuous per-frame Chromium rendering during every active CSS keyframe window
  (plus lossless state caching during settled hold frames) composited natively over
  the original video via FFmpeg `overlay=0:0`.
"""

import json
import math
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional


class SanjiSukiCaptionEngine:
    """Standalone Playwright + FFmpeg transparent PNG overlay renderer matching tscaps Suki."""

    def __init__(self, template_id: str = "suki"):
        self.template_id = template_id

    @staticmethod
    def _probe_video_meta(video_path: str) -> Dict[str, Any]:
        meta = {
            "width": 1080,
            "height": 1920,
            "fps": 30.0,
            "fps_str": "30",
            "duration": 15.0,
        }
        try:
            cmd = [
                "ffprobe",
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate,avg_frame_rate",
                "-show_entries", "format=duration",
                "-of", "json",
                str(video_path),
            ]
            out = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT, timeout=20)
            data = json.loads(out)
            streams = data.get("streams") or []
            if streams:
                st = streams[0]
                meta["width"] = int(st.get("width") or 1080)
                meta["height"] = int(st.get("height") or 1920)
                rate = str(st.get("avg_frame_rate") or st.get("r_frame_rate") or "30/1")
                if rate in ("0/0", "0/1", ""):
                    rate = str(st.get("r_frame_rate") or "30/1")
                if "/" in rate:
                    num, den = rate.split("/", 1)
                    fps_val = float(num) / max(1.0, float(den))
                else:
                    fps_val = float(rate)
                if 10.0 <= fps_val <= 120.0:
                    meta["fps"] = fps_val
                    meta["fps_str"] = rate
            fmt_dur = (data.get("format") or {}).get("duration")
            if fmt_dur is not None:
                meta["duration"] = max(0.5, float(fmt_dur))
        except Exception as exc:
            print(f"[SANJI-SUKI] ffprobe warning ({exc}); using defaults {meta}")
        return meta

    def _load_suki_assets(self) -> Dict[str, Any]:
        """Load compiled CSS and template.json directly from caption_styles/tscaps/templates/suki/."""
        tpl_dir = Path(__file__).resolve().parent.parent / "caption_styles" / "tscaps" / "templates" / self.template_id
        if not tpl_dir.exists():
            for p in Path(__file__).resolve().parents:
                cand = p / "caption_styles" / "tscaps" / "templates" / self.template_id
                if cand.exists():
                    tpl_dir = cand
                    break

        css_path = tpl_dir / "style.css"
        tpl_path = tpl_dir / "template.json"
        if not css_path.exists() or not tpl_path.exists():
            raise FileNotFoundError(f"Suki caption template assets not found at {tpl_dir}")

        return {
            "dir": tpl_dir,
            "css": css_path.read_text(encoding="utf-8"),
            "template": json.loads(tpl_path.read_text(encoding="utf-8")),
        }

    @staticmethod
    def _prepare_transcript(
        words: List[Dict[str, Any]],
        max_duration: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        cleaned: List[Dict[str, Any]] = []
        for item in words or []:
            raw = str(item.get("word") or item.get("text") or "").strip()
            if not raw:
                continue
            if raw.startswith("[") and raw.endswith("]"):
                continue
            if re.search(r"[\u3040-\u30ff\u4e00-\u9faf]", raw):
                continue
            try:
                st = max(0.0, float(item.get("start", 0.0)))
                en = float(item.get("end", st + 0.25))
            except (TypeError, ValueError):
                continue
            if max_duration is not None:
                if st >= max_duration:
                    continue
                en = min(en, max_duration)
            if en <= st:
                en = st + 0.12
            cleaned.append({
                "text": raw,
                "start": round(st, 3),
                "end": round(en, 3),
            })
        cleaned.sort(key=lambda w: (w["start"], w["end"]))
        return cleaned

    @staticmethod
    def _chunk_words_suki(
        transcript: List[Dict[str, Any]],
        keywords: Optional[List[str]] = None,
        max_duration: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Segments transcript into Suki phrases (~8..24 chars, matching suki/template.json)
        and builds `preview.html`'s exact 2-line isolated-word structure:
        - Line 1: remaining words tucked small over the left edge (`[w for w != target]`)
        - Line 2: 1 huge tightly-tracked Inter punch word (`[target]`)
        """
        if not transcript:
            return []

        kw_upper = {str(k).upper().strip(".,!?\"'") for k in (keywords or []) if str(k).strip()}
        stopwords = {
            "THE", "AND", "THAT", "THIS", "WITH", "FROM", "YOUR", "WHAT", "HAVE",
            "THEY", "THEM", "WILL", "ABOUT", "JUST", "LIKE", "WHEN", "THEN", "THERE",
            "THEIR", "WOULD", "COULD", "SHOULD", "BEING", "WHERE", "WHICH", "WHILE",
            "THESE", "THOSE", "BECAUSE", "REALLY", "GONNA", "WANNA", "GOTTA",
            "THATS", "WHATS", "HERES", "THERES", "YOURE", "THEYRE", "DONT",
            "DIDNT", "CANT", "WONT", "ISNT", "ARENT", "WASNT", "WERENT",
            "LETS", "IM", "IVE", "YOULL", "WEVE", "THEYVE", "WELL", "ALSO",
            "BRO", "MAN", "DUDE", "YEAH", "OKAY", "ALRIGHT", "RIGHT", "HERE",
            "WAIT", "LOOK", "SOME", "MORE", "VERY", "MUCH", "INTO", "OVER",
            "ONLY", "EVEN", "STILL", "SAID", "TELL", "TOLD", "KNOW", "MEAN",
            "BEEN", "THAN", "EACH", "SUCH", "MAKE", "MADE", "TAKE", "TOOK",
            "IT", "ITS", "IS", "ARE", "WAS", "WERE", "BE", "DO", "DID", "SO",
            "TO", "OF", "IN", "ON", "AT", "BY", "OR", "AS", "IF", "UP", "OUT",
            "HOW", "WHY", "WHO", "HAS", "HAD", "NOT", "BUT", "FOR", "YOU",
        }
        # Exact Suki editorial palette from caption_styles/tscaps/templates/suki/template.json
        suki_palette = ["#ffffff", "#ffa06e", "#ffffff", "#c792f4", "#ff7f66"]

        def _is_strong_punch(tok: str) -> bool:
            alpha = re.sub(r"[^A-Za-z0-9]", "", tok)
            up = alpha.upper()
            if up in stopwords or len(alpha) < 4:
                return False
            return (up in kw_upper) or (len(alpha) >= 5) or bool(re.match(r"^\$?\d[\d,\.%]*[KkMmBb]?$", tok.rstrip(".,!?;:")))

        # 1. Clause + punch-word segmentation: keep phrases grammatical and break right after
        # strong punch words (when preceded by >=1 setup word) so Line 2 speaks naturally last!
        raw_segments: List[List[Dict[str, Any]]] = []
        curr: List[Dict[str, Any]] = []
        curr_chars = 0

        for idx, w in enumerate(transcript):
            txt = w["text"]
            if not curr:
                curr.append(w)
                curr_chars = len(txt)
                continue

            prev = curr[-1]
            gap = w["start"] - prev["end"]
            prev_txt = prev["text"].rstrip()
            clause_end = prev_txt.endswith((".", "!", "?", ";", ":"))
            comma_end = prev_txt.endswith(",") and curr_chars >= 8
            projected = curr_chars + 1 + len(txt)
            should_break_before = (
                gap > 0.45
                or clause_end
                or comma_end
                or (projected > 22 and curr_chars >= 7)
                or len(curr) >= 5
            )

            if should_break_before:
                raw_segments.append(curr)
                curr = [w]
                curr_chars = len(txt)
                continue

            curr.append(w)
            curr_chars = projected

            # Close right on a strong punch word ONLY if segment already meets ~0.72s min screen time
            # and the next word does not immediately close the current sentence.
            curr_dur = float(w["end"]) - float(curr[0]["start"])
            has_next_pair = (idx + 2) < len(transcript)
            next_ends_sentence = (
                (idx + 1) < len(transcript)
                and transcript[idx + 1]["text"].rstrip().endswith((".", "!", "?"))
            )
            if (
                len(curr) >= 2
                and curr_chars >= 7
                and curr_dur >= 0.72
                and _is_strong_punch(txt)
                and has_next_pair
                and not next_ends_sentence
            ):
                next_gap = transcript[idx + 1]["start"] - w["end"]
                if next_gap <= 0.65:
                    raw_segments.append(curr)
                    curr = []
                    curr_chars = 0

        if curr:
            raw_segments.append(curr)

        # Avoid ultra-brief (<0.60s) 1-word fragments by merging when gap is small
        merged_segments: List[List[Dict[str, Any]]] = []
        for seg_words in raw_segments:
            seg_dur = float(seg_words[-1]["end"]) - float(seg_words[0]["start"])
            if (
                len(seg_words) == 1
                and merged_segments
                and (not _is_strong_punch(seg_words[0]["text"]) or seg_dur < 0.60)
                and not merged_segments[-1][-1]["text"].rstrip().endswith((".", "!", "?"))
                and len(merged_segments[-1]) <= 4
                and (seg_words[0]["start"] - merged_segments[-1][-1]["end"]) <= 0.85
            ):
                merged_segments[-1].extend(seg_words)
            else:
                merged_segments.append(seg_words)

        out_segments: List[Dict[str, Any]] = []
        for s_idx, group in enumerate(merged_segments):
            seg_start = float(group[0]["start"])
            seg_raw_end = float(group[-1]["end"])

            # Gap-free continuity matching suki/template.json
            if s_idx + 1 < len(merged_segments):
                next_start = float(merged_segments[s_idx + 1][0]["start"])
                gap_next = next_start - seg_raw_end
                if 0.0 <= gap_next <= 0.85:
                    seg_end = next_start
                else:
                    seg_end = seg_raw_end + 0.35
            else:
                seg_end = seg_raw_end + 0.40

            if max_duration is not None:
                seg_end = min(float(max_duration), seg_end)
            seg_end = max(seg_start + 0.30, seg_end)

            # Pick isolated punch word ONLY at end (or start) of phrase so word order & grammar stay 100% intact
            # and Line 1 always finishes building BEFORE Line 2 drops in when punch is last!
            punch_idx: Optional[int] = None
            if len(group) >= 2:
                last_txt = group[-1]["text"]
                last_alpha = re.sub(r"[^A-Za-z0-9]", "", last_txt)
                if len(last_alpha) >= 4 and last_alpha.upper() not in stopwords:
                    punch_idx = len(group) - 1
                elif len(group) >= 2:
                    # Only promote an inner strong punch word if it won't leave a broken fragment,
                    # otherwise render cleanly as an impactful 1-line phrase
                    first_txt = group[0]["text"]
                    if _is_strong_punch(first_txt) and len(group) == 2:
                        punch_idx = 0

            # Keep Line 1 words concise
            tagged_words: List[Dict[str, Any]] = []
            for wi, w in enumerate(group):
                raw_tok = w["text"]
                clean_tok = re.sub(r"^[\"\']+|[\"\']+$", "", raw_tok)
                no_punct = re.sub(r"[.,!?;:]+$", "", clean_tok)
                alpha_tok = re.sub(r"[^A-Za-z0-9]", "", no_punct)
                up_tok = alpha_tok.upper()

                tags: List[str] = []
                is_punch = (punch_idx is not None and wi == punch_idx)
                if is_punch:
                    tags.extend(["emphasis", "spotlight", "accent"])
                elif re.match(r"^\$?\d[\d,\.%]*[KkMmBb]?$", no_punct):
                    tags.extend(["number", "stat"])
                elif (
                    wi > 0
                    and len(alpha_tok) >= 3
                    and (
                        (up_tok in kw_upper and up_tok not in stopwords)
                        or (clean_tok[:1].isupper() and not group[wi - 1]["text"].endswith((".", "!", "?")))
                    )
                ):
                    tags.append("entity")

                w_st = round(float(w["start"]), 3)
                if wi + 1 < len(group):
                    w_en = round(max(w_st + 0.08, float(group[wi + 1]["start"])), 3)
                else:
                    w_en = round(max(w_st + 0.12, seg_end), 3)

                tagged_words.append({
                    "id": wi,
                    "text": no_punct if is_punch else clean_tok,
                    "start": w_st,
                    "end": w_en,
                    "tags": tags,
                    "is_punch": is_punch,
                })

            # Exact `preview.html` 2-line isolated-word structure: [rest_words, [punch_word]]
            if punch_idx is not None and len(tagged_words) >= 2:
                rest_words = [w for i2, w in enumerate(tagged_words) if i2 != punch_idx]
                punch_word = tagged_words[punch_idx]
                lines = [rest_words, [punch_word]]
            else:
                lines = [tagged_words]

            exit_dur = round(min(0.12, max(0.07, (seg_end - seg_start) * 0.10)), 3)
            punch_words_in_seg = [w for w in tagged_words if w.get("is_punch")]
            if punch_words_in_seg:
                punch_rem = max(0.20, seg_end - float(punch_words_in_seg[0]["start"]) - exit_dur)
            else:
                punch_rem = max(0.24, (seg_end - seg_start) * 0.5)
            big_word_dur = round(min(0.24, max(0.14, punch_rem * 0.58)), 3)
            out_segments.append({
                "index": s_idx,
                "start": round(seg_start, 3),
                "end": round(seg_end, 3),
                "exitDuration": exit_dur,
                "bigWordDuration": big_word_dur,
                "highlightColor": suki_palette[s_idx % len(suki_palette)],
                "lines": lines,
                "words": tagged_words,
            })

        return out_segments

    def burn_suki_captions(
        self,
        video_path: str,
        words: List[Dict[str, Any]],
        output_path: str,
        keywords: Optional[List[str]] = None,
        style_overrides: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        Renders `preview.html`-faithful Suki Inter captions (exact `tscaps-smear-in`,
        `tscaps-suki-headline-in`, `tscaps-suki-word-out` / `punch-out` keyframes at full scale)
        via Chromium transparent PNG overlay and FFmpeg `overlay=0:0`.
        """
        from playwright.sync_api import sync_playwright

        suki_assets = self._load_suki_assets()
        suki_css = suki_assets["css"]

        meta = self._probe_video_meta(video_path)
        width = meta["width"]
        height = meta["height"]
        fps = meta["fps"]
        fps_str = meta["fps_str"]
        duration = meta["duration"]

        transcript = self._prepare_transcript(words, max_duration=duration)
        if not transcript:
            print("[SANJI-SUKI] WARNING: Empty transcript; copying video cleanly.")
            shutil.copy2(video_path, output_path)
            return str(output_path)

        segments = self._chunk_words_suki(transcript, keywords=keywords, max_duration=duration)
        if not segments:
            shutil.copy2(video_path, output_path)
            return str(output_path)

        overrides = style_overrides or {}
        is_square = abs(width - height) <= 16

        # Single cohesive anchor position (72% lower third for full-frame, 43% above divider for split)
        if "captionYPercent" in overrides:
            y_val = float(overrides["captionYPercent"])
            anchor_pct = y_val if 20 <= y_val <= 84 else (74 if is_square else 72)
        else:
            anchor_pct = 74 if is_square else 72

        # Bold readable Suki scale matching `preview.html` proportions on 1080p canvases
        # On 1080x1920: 3.6cqh = 69px small words, punch word up to 2.9em = ~195px!
        # On 1080x1080: 5.4cqh = 58px small words, punch word up to 2.8em = ~162px!
        default_cqh = 5.4 if is_square else 3.6
        font_cqh = float(overrides.get("fontSizeCqh", default_cqh))

        variant_override = overrides.get("highlightColor")
        if variant_override:
            for seg in segments:
                seg["highlightColor"] = str(variant_override)

        html_doc = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800;900&display=swap" />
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
  top: {anchor_pct}%;
  left: 5%;
  right: 5%;
  transform: translateY(-50%);
  display: flex;
  justify-content: center;
  align-items: center;
  pointer-events: none;
}}
.segment {{
  padding: 2.5em 1.25em 0.5em;
  margin: -2.5em -1.25em -0.5em;
}}
.line {{
  white-space: nowrap;
}}
{suki_css}

/* Unified Suki Video Refinements: preserve exact preview.html look & animations while eliminating collisions/glitches */
.segment {{
  --suki-headline-gap: 0px !important;
}}
.first-line-in-segment:not(.last-line-in-segment) {{
  align-self: flex-start;
  margin-inline: 0.35em 0 !important;
  margin-bottom: 0.04em !important;
  font-weight: 700 !important;
}}
.first-line-in-segment:not(.last-line-in-segment) > .word {{
  transform-origin: left center !important;
  --entrance-stretch: 1.8;
  --entrance-smear: 0.14em;
  --entrance-fade: 0;
  --entrance-duration: 0.14s;
  text-shadow:
    0 3px 10px rgba(0, 0, 0, 0.95),
    1.5px 1.5px 0 rgba(0, 0, 0, 0.85),
    -1.5px -1.5px 0 rgba(0, 0, 0, 0.85),
    0 6px 20px rgba(0, 0, 0, 0.85);
}}
.first-line-in-segment + .line.last-line-in-segment {{
  margin-bottom: 0 !important;
}}
:is(.first-line-in-segment + .line, .line:has(> .first-word-in-segment.last-word-in-segment)) {{
  font-size: clamp(1.75em, 74cqw / var(--line-width-em, 4), 2.95em) !important;
  font-weight: 800 !important;
  letter-spacing: -0.055em !important;
  line-height: 1.04 !important;
}}
:is(.first-line-in-segment + .line, .line:has(> .first-word-in-segment.last-word-in-segment)) > .word {{
  mix-blend-mode: normal !important;
  filter: drop-shadow(0 6px 20px rgba(0, 0, 0, 0.88)) drop-shadow(0 0 3px rgba(0, 0, 0, 0.92));
  text-shadow: none !important;
}}
/* Single-line multi-word segments (no isolated punch word): display cleanly centered as bold Inter */
.first-line-in-segment.last-line-in-segment:not(:has(> .first-word-in-segment.last-word-in-segment)) {{
  display: flex !important;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0;
  font-size: clamp(1.35em, 70cqw / var(--line-width-em, 4), 1.65em) !important;
  font-weight: 800 !important;
  letter-spacing: -0.03em !important;
}}
.first-line-in-segment.last-line-in-segment:not(:has(> .first-word-in-segment.last-word-in-segment)) > .word {{
  grid-area: auto !important;
  visibility: visible !important;
  transform-origin: left center !important;
  --entrance-stretch: 1.8;
  --entrance-smear: 0.14em;
  --entrance-fade: 0;
  --entrance-duration: 0.14s;
  --word-entrance-animation: tscaps-smear-in var(--entrance-duration) var(--on-word-being-narrated-starts) linear both;
  --word-exit-animation: tscaps-suki-word-out var(--tscaps-exit-duration, 0.14s) calc(var(--on-segment-ends, 0s) - var(--tscaps-exit-duration, 0.14s)) ease-in both;
  animation: var(--word-entrance-animation, none), var(--word-exit-animation, none);
  text-shadow:
    0 3px 10px rgba(0, 0, 0, 0.95),
    1.5px 1.5px 0 rgba(0, 0, 0, 0.85),
    -1.5px -1.5px 0 rgba(0, 0, 0, 0.85),
    0 6px 20px rgba(0, 0, 0, 0.85);
}}
.first-line-in-segment.last-line-in-segment:not(:has(> .first-word-in-segment.last-word-in-segment)) > :is(.entity, .number, .stat) {{
  mix-blend-mode: normal !important;
  filter: drop-shadow(0 4px 14px rgba(0, 0, 0, 0.90));
  text-shadow: none !important;
}}
/* Keep Suki shutter-drop cadence without plunging to opacity:0 mid-word on crisp 30fps playback */
@keyframes tscaps-suki-headline-in {{
  0% {{
    opacity: 0;
    translate: 0 calc(var(--tscaps-big-word-drop, 0.16em) * -1);
  }}
  26% {{
    opacity: 0.84;
  }}
  44% {{
    opacity: 0.52;
  }}
  65% {{
    opacity: 1;
  }}
  100% {{
    opacity: 1;
    translate: 0 0;
  }}
}}
</style>
</head>
<body>
<div id="stage"><div class="caption-overlay" id="overlay"></div></div>
<script>
const SEGMENTS = {json.dumps(segments, ensure_ascii=False)};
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

window.__renderSukiTime = function(t) {{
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
    const wEm = Math.max(3.5, lw.map(w => w.text).join(" ").length * 0.60);
    if (wEm > maxLineWidthEm) maxLineWidthEm = wEm;
  }});

  const segStyle = [
    `--tscaps-font-family: 'Inter', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif`,
    `--tscaps-font-weight: 700`,
    `--tscaps-font-size: ${{FONT_SIZE_CQH}}cqh`,
    `--tscaps-letter-spacing: -0.015em`,
    `--tscaps-word-spacing: 0.09em`,
    `--tscaps-line-spacing: 0em`,
    `--tscaps-headline-y: 0.18`,
    `--tscaps-highlight-color: ${{seg.highlightColor}}`,
    `--tscaps-highlight-color-1: ${{seg.highlightColor}}`,
    `--tscaps-tag-color: ${{seg.highlightColor}}`,
    `--tscaps-primary-color: #ffffff`,
    `--tscaps-big-word-duration: ${{(seg.bigWordDuration ?? 0.22)}}s`,
    `--tscaps-big-word-drop: 0.16em`,
    `--tscaps-exit-duration: ${{(seg.exitDuration ?? 0.14)}}s`,
    `--segment-index: ${{seg.index}}`,
    `--segment-char-count: ${{allWords.map(w => w.text).join(" ").length}}`,
    `--segment-width-em: ${{maxLineWidthEm.toFixed(2)}}`,
    `--word-count: ${{allWords.length}}`,
    `--last-word-char-count: ${{lastWord.text.length}}`,
    `--on-segment-starts: ${{(seg.start - t).toFixed(4)}}s`,
    `--on-segment-ends: ${{(seg.end - t).toFixed(4)}}s`,
    `--segment-duration: ${{(seg.end - seg.start).toFixed(4)}}s`,
    `--segment-anchor-y: 0.72`,
    `--segment-anchor-origin-y: 50%`,
  ].join("; ");

  const closesIso = lines.length > 1 && lines[lines.length - 1].length === 1;
  const segClasses = [
    "segment",
    seg.index === 0 ? "first-segment-in-document" : "last-segment-in-document",
    closesIso ? "closes-with-isolated-line" : "",
  ].filter(Boolean).join(" ");

  let prevLineWidthEm = 0;
  const linesHtml = lines.map((lineWords, lIdx) => {{
    const lStart = lineWords[0].start;
    const lEnd = lineWords[lineWords.length - 1].end;
    const lState = t < lStart ? "line-not-narrated-yet" : (t <= lEnd ? "line-being-narrated" : "line-already-narrated");
    const isIso = lineWords.length === 1 && lines.length > 1;
    const lineClasses = [
      "line",
      lState,
      lIdx === 0 ? "first-line-in-segment" : "",
      lIdx === lines.length - 1 ? "last-line-in-segment" : "",
      isIso ? "isolated-line" : "",
    ].filter(Boolean).join(" ");

    const charCount = lineWords.map(w => w.text).join(" ").length;
    const estWidthEm = Math.max(3.5, charCount * 0.60);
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

      return `<span class="${{wClasses}}" style="${{wStyle}}">${{escHtml(w.text)}}</span>`;
    }}).join("");

    return `<div class="${{lineClasses}}" style="${{lStyle}}">${{wordsHtml}}</div>`;
  }}).join("");

  overlay.innerHTML = `<div class="${{segClasses}}" style="${{segStyle}}">${{linesHtml}}</div>`;
  return true;
}};
</script>
</body>
</html>"""

        def _get_seg_and_anim(t_val: float) -> tuple:
            """
            Returns (seg, is_animating, hold_key):
            - If any word entrance or segment exit keyframe is actively changing at `t_val`,
              `is_animating=True` -> render exact continuous `t_val` frame (smooth preview.html animation!).
            - If all started words have completed their entrance and segment exit hasn't begun,
              `is_animating=False` -> safe lossless PNG cache hit!
            """
            for seg in segments:
                if seg["start"] <= t_val <= seg["end"]:
                    exit_dur = float(seg.get("exitDuration", 0.14))
                    in_exit = t_val >= (seg["end"] - exit_dur - 0.02)
                    animating = in_exit
                    started_ids = []
                    for w in seg["words"]:
                        dur = 0.28 if w.get("is_punch") else 0.16
                        if 0.0 <= (t_val - w["start"]) <= dur:
                            animating = True
                        if t_val >= w["start"]:
                            started_ids.append(w["id"])
                    hold_key = None if animating else (seg["index"], tuple(started_ids))
                    return (seg, animating, hold_key)
            return (None, False, None)

        total_frames = max(1, int(math.ceil(duration * fps)) + 4)
        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        tmp_dir = out_p.parent / f".pw_suki_{uuid.uuid4().hex[:8]}"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        ff_log = tmp_dir / "ffmpeg_suki.log"

        print(
            f"[SANJI-SUKI] Rendering preview.html-matched Suki animations: {len(segments)} phrases / {len(transcript)} words "
            f"@ {width}x{height} {fps:.2f}fps ({total_frames} frames)..."
        )

        ff_proc = None
        try:
            from thousand_sunny.utils.runtime_compat import (
                ffmpeg_video_encoder_args,
                get_chromium_launch_kwargs,
                run_sync_in_clean_loop,
            )

            hold_cache: Dict[Any, bytes] = {}

            def _render_suki_frames() -> Tuple[int, int]:
                nonlocal ff_proc
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(**get_chromium_launch_kwargs(headless=True))
                    page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
                    try:
                        page.set_content(html_doc, wait_until="networkidle", timeout=15000)
                    except Exception:
                        page.set_content(html_doc, timeout=15000)
                    page.evaluate("() => document.fonts.ready")

                    page.evaluate("window.__renderSukiTime(-1.0)")
                    blank_png = page.screenshot(type="png", omit_background=True)
                    rendered_captures = 0

                    comp_cmd = [
                        "ffmpeg", "-y",
                        "-i", str(video_path),
                        "-f", "image2pipe",
                        "-vcodec", "png",
                        "-framerate", fps_str,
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
                        ff_proc = subprocess.Popen(
                            comp_cmd,
                            stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL,
                            stderr=logf,
                        )
                        assert ff_proc.stdin is not None

                        for f_idx in range(total_frames):
                            t_sec = f_idx / fps
                            seg, animating, hold_key = _get_seg_and_anim(t_sec)
                            if seg is None:
                                ff_proc.stdin.write(blank_png)
                            elif not animating and hold_key in hold_cache:
                                ff_proc.stdin.write(hold_cache[hold_key])
                            else:
                                page.evaluate(f"window.__renderSukiTime({t_sec:.4f})")
                                png_bytes = page.screenshot(type="png", omit_background=True)
                                rendered_captures += 1
                                if not animating and hold_key is not None:
                                    hold_cache[hold_key] = png_bytes
                                ff_proc.stdin.write(png_bytes)

                        ff_proc.stdin.close()
                        rc = ff_proc.wait(timeout=300)

                    browser.close()
                return rc, rendered_captures

            rc, rendered_captures = run_sync_in_clean_loop(_render_suki_frames)

            if rc != 0 or not out_p.exists():
                err_txt = ff_log.read_text(encoding="utf-8", errors="ignore")[-800:] if ff_log.exists() else ""
                raise RuntimeError(f"FFmpeg Suki PNG overlay failed (rc={rc}): {err_txt}")

            print(
                f"[SANJI-SUKI] Composite complete ({rendered_captures} Chromium captures, {len(hold_cache)} cached holds across {total_frames} frames) -> {out_p}"
            )
            return str(out_p)
        finally:
            if ff_proc and ff_proc.poll() is None:
                try:
                    ff_proc.kill()
                except Exception:
                    pass
            try:
                shutil.rmtree(tmp_dir, ignore_errors=True)
            except Exception:
                pass
