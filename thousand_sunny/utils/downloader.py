"""
Downloader — yt-dlp wrapper
Moved from: flowchart/common/youtube_footage.py
Downloads any video by URL, detects copyright from title/description.
"""

import os
import sys
import re
import json
import subprocess
from pathlib import Path
from typing import Optional

CACHE_DIR = Path(os.getenv("CACHE_DIR", "cache"))


# ── Copyright detection phrases ─────────────────────────────────────────────

SAFE_PHRASES = [
    "no copyright", "copyright free", "copyright-free", "royalty free",
    "royalty-free", "free to use", "free for commercial use", "cc0",
    "creative commons", "public domain", "free footage", "free stock",
    "you can use this", "feel free to use", "free background",
]

RISKY_PHRASES = [
    "all rights reserved", "licensed to youtube by", "provided to youtube by",
    "sony music", "universal music", "warner music", "official video",
    "official music video", "℗", "© 20",
]


def classify_copyright(title: str, description: str,
                       channel: str, license_field: str = "") -> dict:
    """
    Analyze title + description + channel to determine if video is safe to use.
    Returns: { safe: bool|None, confidence: str, reason: str }
    """
    text = f"{title} {description} {channel} {license_field}".lower()

    safe_found  = [p for p in SAFE_PHRASES  if p in text]
    risky_found = [p for p in RISKY_PHRASES if p in text]

    if "creative commons" in license_field.lower():
        return {"safe": True,  "confidence": "high",
                "reason": f"YouTube CC license field detected"}

    if risky_found and not safe_found:
        return {"safe": False, "confidence": "high",
                "reason": f"Risky: {risky_found[:2]}"}

    strong = [p for p in safe_found if p in [
        "no copyright", "cc0", "public domain", "royalty free",
        "free to use", "creative commons", "copyright free"
    ]]
    if strong:
        return {"safe": True, "confidence": "high",
                "reason": f"Safe signals: {strong[:2]}"}

    if safe_found:
        return {"safe": True, "confidence": "medium",
                "reason": f"Safe phrases: {safe_found[:2]}"}

    return {"safe": None, "confidence": "low",
            "reason": "No copyright signals found"}


class Downloader:
    """
    Download videos from any URL using yt-dlp.
    Supports copyright pre-check on YouTube videos.
    """

    def __init__(self, cache_dir: str = None):
        self.cache_dir = Path(cache_dir or CACHE_DIR / "downloads")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ytdlp_cmd = self._resolve_ytdlp_cmd()

    def _resolve_ytdlp_cmd(self) -> list:
        # 1. Python module (most reliable across Windows App Control policies)
        try:
            r = subprocess.run([sys.executable, "-m", "yt_dlp", "--version"], capture_output=True, text=True, timeout=5)
            if r.returncode == 0:
                print(f"[DOWNLOADER] yt-dlp v{r.stdout.strip()} (module) ready")
                return [sys.executable, "-m", "yt_dlp"]
        except Exception:
            pass

        # 2. Direct command on PATH
        try:
            r = subprocess.run(["yt-dlp", "--version"], capture_output=True, text=True, timeout=5)
            if r.returncode == 0:
                print(f"[DOWNLOADER] yt-dlp v{r.stdout.strip()} ready")
                return ["yt-dlp"]
        except Exception:
            pass

        # 3. Virtualenv Scripts/bin path
        script_dir = Path(sys.prefix) / ("Scripts" if sys.platform == "win32" else "bin")
        cand_exe = script_dir / ("yt-dlp.exe" if sys.platform == "win32" else "yt-dlp")
        if cand_exe.exists():
            try:
                r = subprocess.run([str(cand_exe), "--version"], capture_output=True, text=True, timeout=5)
                if r.returncode == 0:
                    print(f"[DOWNLOADER] yt-dlp v{r.stdout.strip()} ready at {cand_exe}")
                    return [str(cand_exe)]
            except Exception:
                pass

        print("[DOWNLOADER] yt-dlp not found — run: pip install yt-dlp")
        return [sys.executable, "-m", "yt_dlp"]

    def _get_cookie_args(self) -> list:
        cookie_file = os.getenv("YTDLP_COOKIES")
        if not cookie_file:
            candidates = [
                Path("cookies.txt"),
                Path("/kaggle/working/cookies.txt"),
                self.cache_dir / "cookies.txt",
                Path(__file__).parent.parent.parent / "kaggle_worker" / "cookies.txt",
                Path(__file__).parent.parent.parent / "cookies.txt"
            ]
            for cand in candidates:
                if cand.exists() and cand.stat().st_size > 10:
                    cookie_file = str(cand.resolve())
                    break
        if cookie_file:
            return ["--cookies", cookie_file]
        return []

    def get_info(self, url: str) -> Optional[dict]:
        """Fetch video metadata without downloading."""
        try:
            cmd = self.ytdlp_cmd + ["--dump-json", "--no-download", "--no-warnings"] + self._get_cookie_args() + [url]
            r = subprocess.run(
                cmd,
                capture_output=True, text=True, timeout=30
            )
            if r.returncode == 0 and r.stdout.strip():
                data = json.loads(r.stdout.strip().split("\n")[0])
                return {
                    "id":          data.get("id", ""),
                    "title":       data.get("title", ""),
                    "description": (data.get("description") or "")[:1000],
                    "channel":     data.get("uploader", ""),
                    "duration":    data.get("duration", 0),
                    "url":         url,
                    "license":     data.get("license", ""),
                    "tags":        data.get("tags", []),
                }
        except Exception as e:
            print(f"[DOWNLOADER] get_info error: {e}")
        return None

    def check_copyright(self, url: str) -> dict:
        """
        Check if a YouTube video is safe to use before downloading.
        """
        info = self.get_info(url)
        if not info:
            return {"safe": None, "confidence": "low", "reason": "Could not fetch metadata"}

        result = classify_copyright(
            title       = info.get("title", ""),
            description = info.get("description", ""),
            channel     = info.get("channel", ""),
            license_field = info.get("license", ""),
        )
        result["title"]    = info.get("title", "")
        result["duration"] = info.get("duration", 0)
        return result

    def download(self, url: str, output_path: str = None,
                 max_height: int = 1080,
                 check_copyright: bool = True) -> Optional[str]:
        """
        Download a video from URL.

        Args:
            url: Video URL (YouTube or direct)
            output_path: Where to save (auto if None)
            max_height: Max video resolution (720 or 1080)
            check_copyright: Warn if not safe to use

        Returns:
            Local file path or None on failure
        """
        if check_copyright and ("youtube.com" in url or "youtu.be" in url):
            check = self.check_copyright(url)
            if check["safe"] is False:
                print(f"[DOWNLOADER] [WARN] Copyright risk detected!")
                print(f"[DOWNLOADER]   Reason: {check['reason']}")
                print(f"[DOWNLOADER]   Title:  {check.get('title', '')}")
                print(f"[DOWNLOADER]   Proceeding anyway — use at your own risk.")
            elif check["safe"] is True:
                print(f"[DOWNLOADER] [OK] Copyright safe: {check['reason']}")
            else:
                print(f"[DOWNLOADER] [UNCRT] No copyright info — use with caution")

        if output_path is None:
            info = self.get_info(url)
            vid_id = info["id"] if info else "video"
            output_path = str(self.cache_dir / f"{vid_id}.mp4")

        if os.path.exists(output_path) and os.path.getsize(output_path) > 10000:
            print(f"[DOWNLOADER] [CACHE] {os.path.basename(output_path)}")
            return output_path

        print(f"[DOWNLOADER] Downloading: {url[:80]}")

        ffmpeg_ok = self._check_ffmpeg()
        cmd = self.ytdlp_cmd + [
            url,
            "-f", f"bestvideo[height<={max_height}][ext=mp4]+bestaudio[ext=m4a]/best[height<={max_height}][ext=mp4]/best",
            "--merge-output-format", "mp4",
            "-o", output_path,
            "--no-warnings", "--quiet",
        ] + self._get_cookie_args()
        if not ffmpeg_ok:
            cmd = self.ytdlp_cmd + [
                url,
                "-f", f"best[height<={max_height}][ext=mp4]/best",
                "-o", output_path,
                "--no-warnings", "--quiet",
                "--max-filesize", "500M"
            ] + self._get_cookie_args()

        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            if os.path.exists(output_path) and os.path.getsize(output_path) > 10000:
                size = os.path.getsize(output_path) / (1024*1024)
                print(f"[DOWNLOADER] Done: {os.path.basename(output_path)} ({size:.1f} MB)")
                return output_path
            print(f"[DOWNLOADER] Failed: {(r.stderr or r.stdout)[:200]}")
        except subprocess.TimeoutExpired:
            print("[DOWNLOADER] Timeout")
        except Exception as e:
            print(f"[DOWNLOADER] Error: {e}")
        return None

    def download_audio_only(self, url: str, output_path: str = None) -> Optional[str]:
        """
        Download only the audio of a video (extremely fast, small file size).
        """
        if output_path is None:
            info = self.get_info(url)
            import hashlib
            fallback_id = hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
            vid_id = info["id"] if (info and info.get("id")) else fallback_id
            output_path = str(self.cache_dir / f"{vid_id}.m4a")

        if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
            print(f"[DOWNLOADER] [CACHE] {os.path.basename(output_path)}")
            return output_path

        print(f"[DOWNLOADER] Downloading Audio Only: {url[:80]}")

        cmd = self.ytdlp_cmd + [
            url,
            "-f", "ba[ext=m4a]/140/ba/b",
            "-o", output_path,
            "--no-warnings",
        ] + self._get_cookie_args()

        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
                size = os.path.getsize(output_path) / (1024*1024)
                print(f"[DOWNLOADER] Audio Done: {os.path.basename(output_path)} ({size:.1f} MB)")
                return output_path
            print(f"[DOWNLOADER] Failed: {(r.stderr or r.stdout)[:200]}")
        except subprocess.TimeoutExpired:
            print("[DOWNLOADER] Timeout")
        except Exception as e:
            print(f"[DOWNLOADER] Error: {e}")
        return None

    def download_video_section(self, url: str, start_sec: float, end_sec: float, output_path: str) -> Optional[str]:
        """
        Download a specific time range of a video directly from YouTube.
        Requires yt-dlp to use ffmpeg under the hood.
        """
        print(f"[DOWNLOADER] Sniping video section: {start_sec}s to {end_sec}s")

        def _sec_to_ts(s: float) -> str:
            h = int(s // 3600)
            m = int((s % 3600) // 60)
            sec = s % 60
            return f"{h:02d}:{m:02d}:{sec:06.3f}"

        section = f"*{_sec_to_ts(start_sec)}-{_sec_to_ts(end_sec)}"

        cmd = self.ytdlp_cmd + [
            "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080][ext=mp4]/best",
            "--download-sections", section,
            "--force-keyframes-at-cuts",
            "--merge-output-format", "mp4",
            "-o", output_path,
            url,
            "--no-warnings",
        ] + self._get_cookie_args()

        try:
            # Network ffmpeg slicing for remote sections
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
                size = os.path.getsize(output_path) / (1024*1024)
                print(f"[DOWNLOADER] Sniped chunk: {os.path.basename(output_path)} ({size:.1f} MB)")
                return output_path
            print(f"[DOWNLOADER] Snipe Failed: {(r.stderr or r.stdout)[:200]}")
        except subprocess.TimeoutExpired:
            print("[DOWNLOADER] Snipe network timeout. Falling back to local cut...")
        except Exception as e:
            print(f"[DOWNLOADER] Snipe Error: {e}")
            
        print("[DOWNLOADER] Falling back to downloading full video and cutting locally...")
        full_vid = str(self.cache_dir / "temp_full_vid.mp4")
        if not os.path.exists(full_vid):
            full_cmd = self.ytdlp_cmd + [
                "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080][ext=mp4]/b",
                "--merge-output-format", "mp4", "-o", full_vid, url, "--quiet"
            ]
            subprocess.run(full_cmd, timeout=600)
            
        if os.path.exists(full_vid):
            print("[DOWNLOADER] Cutting locally with ffmpeg...")
            dur = max(0.5, end_sec - start_sec)
            # Try ultrafast stream copy first
            copy_cmd = [
                "ffmpeg", "-y",
                "-ss", f"{start_sec:.3f}",
                "-i", full_vid,
                "-t", f"{dur:.3f}",
                "-c", "copy",
                "-avoid_negative_ts", "make_zero",
                output_path
            ]
            try:
                subprocess.run(copy_cmd, capture_output=True, timeout=60)
                if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
                    return output_path
            except Exception:
                pass

            # Fast re-encode fallback
            cut_cmd = [
                "ffmpeg", "-y",
                "-ss", f"{start_sec:.3f}",
                "-i", full_vid,
                "-t", f"{dur:.3f}",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k",
                "-avoid_negative_ts", "make_zero",
                output_path
            ]
            subprocess.run(cut_cmd, capture_output=True, timeout=300)
            
            if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
                return output_path
                
        return None

    def _check_ffmpeg(self) -> bool:
        try:
            r = subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=5)
            return r.returncode == 0
        except Exception:
            return False
