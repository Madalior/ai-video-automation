"""
Anime Source Resolver — Universal Anime Episode & Popularity Resolver
=====================================================================
Resolves anime metadata (title, total episodes 0..n, popular episodes) by
MyAnimeList / AniList anime_id using Jikan API, and downloads episodes via the
configured Anime Source endpoint/command using (anime_id, episode_num, sub|dub).

Configuration via environment variables (.env):
  - ANIME_SOURCE_URL_TEMPLATE: HTTP URL/API with placeholders:
      {anime_id}, {episode}, {audio} (where audio is 'sub' or 'dub')
      Example: https://your-anime-api.example/download?id={anime_id}&ep={episode}&type={audio}
  - ANIME_SOURCE_CMD_TEMPLATE: Optional CLI command with the same placeholders + {output}
  - ANIME_SOURCE_API_KEY: Optional Bearer/X-API-Key header for protected sources
"""

import os
import re
import json
import time
import subprocess
import urllib.request
from pathlib import Path
from typing import Dict, Any, Optional, List


JIKAN_BASE = "https://api.jikan.moe/v4"


def _http_get_json(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 12) -> Optional[Dict[str, Any]]:
    req_headers = {"User-Agent": "GoingMerry/2.0 (AnimeResolver)"}
    if headers:
        req_headers.update(headers)
    try:
        req = urllib.request.Request(url, headers=req_headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception as exc:
        print(f"[ANIME_SOURCE] HTTP JSON lookup notice ({url}): {exc}")
        return None


class AnimeSourceResolver:
    """
    Handles anime metadata discovery (by anime_id) and episode download
    by (anime_id, episode_number, sub|dub).
    """

    def __init__(self, source_url_template: Optional[str] = None, source_cmd_template: Optional[str] = None):
        self.source_url_template = (
            source_url_template
            or os.getenv("ANIME_SOURCE_URL_TEMPLATE")
            or os.getenv("ANIME_SOURCE_API_URL")
            or ""
        ).strip()
        self.source_cmd_template = (
            source_cmd_template
            or os.getenv("ANIME_SOURCE_CMD_TEMPLATE")
            or ""
        ).strip()
        self.api_key = os.getenv("ANIME_SOURCE_API_KEY", "").strip()

    def resolve_anime_metadata(self, anime_id: str, fallback_name: str = "") -> Dict[str, Any]:
        """Fetches anime title and episode count from Jikan/MAL API by anime_id."""
        clean_id = str(anime_id or "").strip()
        meta = {
            "anime_id": clean_id,
            "title": fallback_name.strip() or (f"Anime #{clean_id}" if clean_id else "Unknown Anime"),
            "total_episodes": 0,
            "score": None,
            "status": "",
        }
        if not clean_id.isdigit():
            return meta

        data = _http_get_json(f"{JIKAN_BASE}/anime/{clean_id}")
        item = (data or {}).get("data") or {}
        if item:
            meta["title"] = item.get("title_english") or item.get("title") or meta["title"]
            meta["total_episodes"] = int(item.get("episodes") or 0)
            meta["score"] = item.get("score")
            meta["status"] = item.get("status", "")
        return meta

    def pick_popular_episode(self, anime_id: str) -> Dict[str, Any]:
        """
        Determines the highest-scored / most popular episode for an anime_id via Jikan API.
        Falls back to episode 1 if episode ratings are unavailable.
        """
        clean_id = str(anime_id or "").strip()
        if not clean_id.isdigit():
            return {"episode": 1, "title": "Episode 1", "score": None, "reason": "default_non_numeric_id"}

        best_ep: Optional[Dict[str, Any]] = None
        # Check up to first 3 pages and latest page of episodes for scored peaks
        for page in (1, 2, 3):
            data = _http_get_json(f"{JIKAN_BASE}/anime/{clean_id}/episodes?page={page}")
            episodes = (data or {}).get("data") or []
            if not episodes:
                break
            for ep in episodes:
                ep_num = ep.get("mal_id")
                score = ep.get("score") or 0.0
                if ep_num is None:
                    continue
                if best_ep is None or float(score) > float(best_ep.get("score") or 0.0):
                    best_ep = {
                        "episode": int(ep_num),
                        "title": ep.get("title") or f"Episode {ep_num}",
                        "score": float(score) if score else None,
                        "reason": "jikan_highest_scored",
                    }
            pagination = (data or {}).get("pagination") or {}
            if not pagination.get("has_next_page"):
                break

        if best_ep and best_ep.get("score"):
            return best_ep

        # Known iconic fallback if Jikan has no per-episode scores (e.g. long-running series)
        if clean_id == "21":
            return {"episode": 1015, "title": "Episode 1015 (Roof Piece)", "score": 9.9, "reason": "iconic_fallback"}
        return best_ep or {"episode": 1, "title": "Episode 1", "score": None, "reason": "default_fallback"}

    def list_popular_episodes(self, anime_id: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Returns top episodes sorted by Jikan community score."""
        clean_id = str(anime_id or "").strip()
        if not clean_id.isdigit():
            return []
        collected: List[Dict[str, Any]] = []
        for page in (1, 2):
            data = _http_get_json(f"{JIKAN_BASE}/anime/{clean_id}/episodes?page={page}")
            for ep in (data or {}).get("data") or []:
                if ep.get("mal_id") is not None:
                    collected.append({
                        "episode": int(ep["mal_id"]),
                        "title": ep.get("title") or f"Episode {ep['mal_id']}",
                        "score": float(ep.get("score") or 0.0),
                    })
            if not ((data or {}).get("pagination") or {}).get("has_next_page"):
                break
        collected.sort(key=lambda x: x["score"], reverse=True)
        return collected[:limit]

    def build_download_url(self, anime_id: str, episode_num: int, audio_type: str = "sub") -> str:
        """Builds the concrete source download/API URL from ANIME_SOURCE_URL_TEMPLATE."""
        audio = "dub" if str(audio_type).lower().strip() == "dub" else "sub"
        if not self.source_url_template:
            return ""
        return (
            self.source_url_template
            .replace("{anime_id}", str(anime_id))
            .replace("{id}", str(anime_id))
            .replace("{episode}", str(episode_num))
            .replace("{ep}", str(episode_num))
            .replace("{audio}", audio)
            .replace("{sub_dub}", audio)
        )

    def download_episode(
        self,
        anime_id: str,
        episode_num: int,
        audio_type: str = "sub",
        output_dir: str = "input",
        anime_name: str = "",
    ) -> Optional[str]:
        """
        Downloads a specific anime episode by (anime_id, episode_num, sub|dub).
        Priority:
          1. Configured ANIME_SOURCE_CMD_TEMPLATE
          2. Configured ANIME_SOURCE_URL_TEMPLATE (direct media, HLS .m3u8, or JSON {url})
          3. Telegram fallback for One Piece (anime_id == '21')
        """
        audio = "dub" if str(audio_type).lower().strip() == "dub" else "sub"
        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", (anime_name or f"anime_{anime_id}")).strip("_").lower()
        target_mp4 = out_dir / f"{slug}_ep{episode_num}_{audio}.mp4"

        if target_mp4.exists() and target_mp4.stat().st_size > 100_000:
            print(f"[ANIME_SOURCE] Using cached episode: {target_mp4}")
            return str(target_mp4)

        # 1. Custom CLI command source
        if self.source_cmd_template:
            cmd_str = (
                self.source_cmd_template
                .replace("{anime_id}", str(anime_id))
                .replace("{episode}", str(episode_num))
                .replace("{audio}", audio)
                .replace("{sub_dub}", audio)
                .replace("{output}", str(target_mp4))
            )
            print(f"[ANIME_SOURCE] Running source command for anime_id={anime_id} ep={episode_num} ({audio})...")
            res = subprocess.run(cmd_str, shell=True, capture_output=True, text=True, timeout=600)
            if res.returncode == 0 and target_mp4.exists() and target_mp4.stat().st_size > 10_000:
                return str(target_mp4)
            print(f"[ANIME_SOURCE] Source command failed: {res.stderr[-400:]}")

        # 2. HTTP / API source URL
        url = self.build_download_url(anime_id=anime_id, episode_num=episode_num, audio_type=audio)
        if url:
            print(f"[ANIME_SOURCE] Fetching anime_id={anime_id} ep={episode_num} ({audio}) from source...")
            headers = {"User-Agent": "GoingMerry/2.0"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
                headers["X-API-Key"] = self.api_key

            media_url = url
            # Check if endpoint returns JSON metadata pointing to stream/download URL
            try:
                import requests
                head_or_get = requests.get(url, headers=headers, stream=True, timeout=30)
                ctype = (head_or_get.headers.get("Content-Type") or "").lower()
                if "application/json" in ctype:
                    payload = head_or_get.json()
                    media_url = (
                        payload.get("download_url")
                        or payload.get("stream_url")
                        or payload.get("url")
                        or ((payload.get("sources") or [{}])[0].get("url") if isinstance(payload.get("sources"), list) else "")
                        or media_url
                    )
                elif head_or_get.status_code == 200 and ("video/" in ctype or "octet-stream" in ctype):
                    with open(target_mp4, "wb") as out_f:
                        for chunk in head_or_get.iter_content(chunk_size=65536):
                            if chunk:
                                out_f.write(chunk)
                    if target_mp4.exists() and target_mp4.stat().st_size > 10_000:
                        return str(target_mp4)
            except Exception as exc:
                print(f"[ANIME_SOURCE] Direct probe notice: {exc}")

            # Download HLS/m3u8 or generic video URL via yt-dlp / ffmpeg
            if media_url:
                dl_res = subprocess.run(
                    ["yt-dlp", "-f", "best[ext=mp4]/best", "--merge-output-format", "mp4", "-o", str(target_mp4), media_url],
                    capture_output=True, text=True, timeout=600
                )
                if dl_res.returncode == 0 and target_mp4.exists() and target_mp4.stat().st_size > 10_000:
                    return str(target_mp4)

                ff_res = subprocess.run(
                    ["ffmpeg", "-y", "-i", media_url, "-c", "copy", str(target_mp4)],
                    capture_output=True, text=True, timeout=600
                )
                if ff_res.returncode == 0 and target_mp4.exists() and target_mp4.stat().st_size > 10_000:
                    return str(target_mp4)

        # 3. Built-in cross-platform zokoanime.video Playwright HLS fetcher
        if str(anime_id).strip().isdigit():
            zoko_file = self._download_via_zokoanime(
                anime_id=str(anime_id).strip(),
                episode_num=int(episode_num),
                audio=audio,
                target_mp4=target_mp4,
            )
            if zoko_file:
                return zoko_file

        # 4. Legacy Telegram fallback for One Piece (MAL ID 21)
        if str(anime_id).strip() == "21" or "one piece" in anime_name.lower():
            try:
                from fetch_telegram_anime import fetch_episode_sync
                print(
                    f"[ANIME_SOURCE] Falling back to Telegram for One Piece Ep {episode_num} "
                    f"(requested audio_type={audio}; bot archive dictates available audio tracks)..."
                )
                tg_file = fetch_episode_sync(episode_num=int(episode_num), output_dir=str(out_dir))
                if tg_file and Path(tg_file).exists() and Path(tg_file).stat().st_size > 10_000:
                    return str(tg_file)
            except Exception as exc:
                print(f"[ANIME_SOURCE] Telegram fallback notice: {exc}")

        return None

    def _download_via_zokoanime(self, anime_id: str, episode_num: int, audio: str, target_mp4: Path, timeout_sec: int = 45) -> Optional[str]:
        """Captures master.m3u8 from zokoanime.video using headless Playwright Chromium and downloads via yt-dlp."""
        page_url = f"https://zokoanime.video/stream/mal/{anime_id}/{episode_num}/{audio}"
        stream_url = None
        print(f"[ANIME_SOURCE] Probing {page_url} for master.m3u8...")
        try:
            try:
                from patchright.sync_api import sync_playwright
            except ImportError:
                from playwright.sync_api import sync_playwright
        except ImportError:
            print("[ANIME_SOURCE] Playwright not installed; skipping zokoanime source.")
            return None

        try:
            with sync_playwright() as p:
                launch_args = ["--disable-blink-features=AutomationControlled"]
                if os.name == "posix":
                    launch_args.extend(["--no-sandbox", "--disable-dev-shm-usage"])
                browser = p.chromium.launch(headless=True, args=launch_args)
                try:
                    context = browser.new_context(
                        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
                        viewport={"width": 1280, "height": 720},
                    )
                    page = context.new_page()

                    def _on_req(req):
                        nonlocal stream_url
                        if stream_url:
                            return
                        try:
                            from urllib.parse import urlparse
                            if urlparse(req.url).path.endswith("master.m3u8"):
                                stream_url = req.url
                        except Exception:
                            pass

                    page.on("request", _on_req)
                    page.goto(page_url, wait_until="domcontentloaded", timeout=30000)

                    deadline = time.time() + timeout_sec
                    clicked = False
                    start_t = time.time()
                    while not stream_url and time.time() < deadline:
                        if not clicked and (time.time() - start_t) > 5.0:
                            try:
                                page.mouse.click(400, 300)
                            except Exception:
                                pass
                            clicked = True
                        page.wait_for_timeout(400)
                finally:
                    browser.close()
        except Exception as exc:
            print(f"[ANIME_SOURCE] zokoanime browser probe notice: {exc}")
            return None

        if not stream_url:
            print(f"[ANIME_SOURCE] master.m3u8 not captured for {page_url}.")
            return None

        print(f"[ANIME_SOURCE] Captured HLS stream -> downloading {target_mp4.name}...")
        try:
            import yt_dlp
            out_stem = str(target_mp4.with_suffix(""))
            ydl_opts = {
                "outtmpl": out_stem + ".%(ext)s",
                "format": "best",
                "hls_prefer_native": True,
                "retries": 5,
                "quiet": True,
                "no_warnings": True,
                "http_headers": {
                    "Referer": "https://zokoanime.video/",
                    "Origin": "https://zokoanime.video",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
                },
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([stream_url])
            if target_mp4.exists() and target_mp4.stat().st_size > 10_000:
                return str(target_mp4)
            # Handle if yt-dlp produced non-.mp4 extension
            for cand in target_mp4.parent.glob(f"{target_mp4.stem}.*"):
                if cand.is_file() and cand.stat().st_size > 10_000:
                    return str(cand)
        except Exception as dl_err:
            print(f"[ANIME_SOURCE] zokoanime download notice: {dl_err}")
        return None
