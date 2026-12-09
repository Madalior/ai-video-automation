"""
Stream Monitor
==============
Automated 24/7 background monitor for YouTube and Twitch creators.
Detects when an influencer finishes a livestream, extracts the completed VOD,
and queues it for autonomous clipping with Going Merry.

Zero-cost architecture: Uses fast yt-dlp flat-playlist queries (no YouTube Data API quota used).
"""

import os
import sys
import re
import json
import subprocess
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path

# Ensure UTF-8 stdout on Windows
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


class StreamMonitor:
    """
    Monitors creators across YouTube and Twitch for newly ended livestreams.
    """

    def __init__(self):
        from clipper.utils.downloader import resolve_ytdlp_cmd
        self.ytdlp_cmd = resolve_ytdlp_cmd()
        self._check_dependencies()

    def _check_dependencies(self):
        try:
            r = subprocess.run([*self.ytdlp_cmd, "--version"], capture_output=True, text=True, timeout=15)
            if r.returncode == 0:
                print(f"[STREAM MONITOR] yt-dlp v{r.stdout.strip()} ready")
        except Exception:
            print("[STREAM MONITOR] [WARN] yt-dlp check skipped or not found.")

    @staticmethod
    def normalize_channel_url(raw_url: str) -> Dict[str, str]:
        """
        Takes any YouTube or Twitch link (watch URL, channel handle, or stream link)
        and normalizes it into a direct streams / VOD archive URL.
        
        Returns:
            {
                "platform": "youtube" | "twitch" | "kick" | "unknown",
                "channel_url": normalized streams URL,
                "handle": creator handle/name
            }
        """
        url = raw_url.strip()

        # YouTube handling
        if "youtube.com" in url or "youtu.be" in url:
            # Handle formats like:
            # https://www.youtube.com/@IShowSpeed
            # https://www.youtube.com/@IShowSpeed/live
            # https://www.youtube.com/watch?v=...
            handle_match = re.search(r"@([a-zA-Z0-9_\-]+)", url)
            if handle_match:
                handle = f"@{handle_match.group(1)}"
                return {
                    "platform": "youtube",
                    "channel_url": f"https://www.youtube.com/{handle}/streams",
                    "handle": handle
                }
            
            # If standard watch URL, yt-dlp can resolve the channel uploader
            return {
                "platform": "youtube",
                "channel_url": url,
                "handle": ""
            }

        # Twitch handling
        elif "twitch.tv" in url:
            match = re.search(r"twitch\.tv/([a-zA-Z0-9_]+)", url)
            if match:
                channel = match.group(1).lower()
                # Skip reserved paths
                if channel not in ["directory", "videos", "downloads", "settings"]:
                    return {
                        "platform": "twitch",
                        "channel_url": f"https://www.twitch.tv/{channel}/videos?filter=archives",
                        "handle": channel
                    }

        # Telegram Channel handling
        elif "t.me/" in url or "telegram.me/" in url:
            clean_url = url.split("?")[0].rstrip("/")
            tg_match = re.search(r"(?:t\.me|telegram\.me)/(?:s/)?([a-zA-Z0-9_]+)", clean_url)
            channel_name = tg_match.group(1) if tg_match else "channel"
            handle = f"@{channel_name}"
            preview_url = f"https://t.me/s/{channel_name}"
            return {
                "platform": "telegram",
                "channel_url": preview_url,
                "handle": handle
            }

        # Kick handling
        elif "kick.com/" in url:
            clean_url = url.split("?")[0].rstrip("/")
            kick_match = re.search(r"kick\.com/([a-zA-Z0-9_]+)", clean_url)
            handle = f"@{kick_match.group(1)}" if kick_match else ""
            return {
                "platform": "kick",
                "channel_url": url,
                "handle": handle
            }

        return {
            "platform": "unknown",
            "channel_url": url,
            "handle": ""
        }

    def resolve_channel_metadata(self, url: str) -> Dict[str, str]:
        """
        Queries channel title and handle via fast Telegram web preview or yt-dlp.
        """
        info = self.normalize_channel_url(url)

        # Fast path for Telegram public channel web feed (~0.2s)
        if info["platform"] == "telegram":
            try:
                import urllib.request
                import html as html_lib
                req = urllib.request.Request(info["channel_url"], headers={"User-Agent": "Mozilla/5.0"})
                page_html = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="replace")
                title_m = re.search(r'<meta property="og:title" content="([^"]+)"', page_html)
                if title_m:
                    tg_title = html_lib.unescape(title_m.group(1)).strip()
                    if tg_title and "Telegram: Contact" not in tg_title:
                        return {
                            "platform": "telegram",
                            "channel_name": tg_title,
                            "channel_handle": info.get("handle") or tg_title,
                            "channel_url": info["channel_url"]
                        }
            except Exception as tg_err:
                print(f"[STREAM MONITOR] [WARN] Fast Telegram metadata check fallback: {tg_err}")

        try:
            cmd = [
                *self.ytdlp_cmd,
                "--flat-playlist",
                "--playlist-end", "1",
                "--dump-json",
                info["channel_url"]
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            if r.returncode == 0 and r.stdout.strip():
                first_line = r.stdout.strip().split("\n")[0]
                data = json.loads(first_line)
                
                channel_title = (
                    data.get("playlist_uploader") or 
                    data.get("playlist_channel") or 
                    data.get("uploader") or 
                    data.get("channel") or
                    data.get("playlist_title") or
                    data.get("playlist") or
                    info.get("handle") or
                    "Creator"
                )
                handle = data.get("playlist_uploader_id") or info.get("handle") or channel_title
                
                return {
                    "platform": info["platform"],
                    "channel_name": channel_title,
                    "channel_handle": handle,
                    "channel_url": info["channel_url"]
                }
        except Exception as e:
            print(f"[STREAM MONITOR] [WARN] Metadata resolution error for {url}: {e}")

        return {
            "platform": info["platform"],
            "channel_name": info.get("handle") or "Creator",
            "channel_handle": info.get("handle") or "",
            "channel_url": info["channel_url"]
        }

    def fetch_completed_streams(self, channel_url: str, limit: int = 5) -> List[Dict]:
        """
        Scans a creator's stream tab or Telegram channel and returns list of COMPLETED streams/episodes.
        
        Filters for:
        - Telegram: Video/media episode posts from `https://t.me/s/<channel>`
        - YouTube: `was_live: True` or `live_status == 'was_live'`
        - Twitch: Past Broadcasts VODs
        """
        completed = []

        # Fast path for Public Telegram Channels (~0.2s)
        if "t.me/" in channel_url or "telegram.me/" in channel_url:
            try:
                import urllib.request
                import html as html_lib
                norm = self.normalize_channel_url(channel_url)
                preview_url = norm["channel_url"]
                req = urllib.request.Request(preview_url, headers={"User-Agent": "Mozilla/5.0"})
                page_html = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="replace")
                blocks = page_html.split('data-post="')[1:]
                for b in reversed(blocks):
                    post_id = b.split('"')[0]  # e.g. "durov/552"
                    btn_m = re.search(r'href="(https://t\.me/[^"]+Bot\?start=[^"]+)"[^>]*>.*?dir="auto">([^<]+)<', b, re.DOTALL)
                    has_video = ("<video" in b or "tgme_widget_message_video" in b or "tgme_widget_message_document" in b or btn_m is not None)
                    if not has_video:
                        continue
                    dur_m = re.search(r'tgme_widget_message_video_duration[^>]*>([^<]+)<', b)
                    dur_sec = 180.0
                    if dur_m:
                        parts = [int(x) for x in dur_m.group(1).strip().split(":") if x.isdigit()]
                        if len(parts) == 2:
                            dur_sec = float(parts[0] * 60 + parts[1])
                        elif len(parts) == 3:
                            dur_sec = float(parts[0] * 3600 + parts[1] * 60 + parts[2])
                    text_m = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', b, re.DOTALL)
                    raw_text = re.sub(r'<[^>]+>', ' ', text_m.group(1)).strip() if text_m else ""
                    if btn_m:
                        btn_url = btn_m.group(1)
                        btn_label = html_lib.unescape(btn_m.group(2).strip())
                        clean_title = btn_label
                        media_url = btn_url
                    else:
                        clean_title = html_lib.unescape(re.sub(r'\s+', ' ', raw_text))[:80] or f"Telegram Episode #{post_id.split('/')[-1]}"
                        vid_m = re.search(r'<video[^>]+src="([^"]+)"', b)
                        media_url = vid_m.group(1) if vid_m else f"https://t.me/{post_id}"
                    completed.append({
                        "stream_id": post_id.replace("/", "_"),
                        "title": clean_title,
                        "url": media_url,
                        "duration": dur_sec,
                        "thumbnails": [],
                    })
                    if len(completed) >= limit:
                        break
                if completed:
                    return completed
            except Exception as tg_err:
                print(f"[STREAM MONITOR] [WARN] Fast Telegram stream scan fallback: {tg_err}")

        try:
            cmd = [
                *self.ytdlp_cmd,
                "--flat-playlist",
                "--playlist-end", str(limit),
                "--dump-json",
                channel_url
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            if r.returncode != 0:
                print(f"[STREAM MONITOR] [ERROR] yt-dlp error querying {channel_url}:\n{r.stderr[:200]}")
                return []

            lines = r.stdout.strip().split("\n")
            for line in lines:
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                    stream_id = data.get("id")
                    title = data.get("title", "Untitled Stream")
                    duration = data.get("duration") or 0.0
                    webpage_url = data.get("url") or data.get("webpage_url")
                    
                    if not webpage_url and stream_id:
                        if "twitch.tv" in channel_url:
                            webpage_url = f"https://www.twitch.tv/videos/{stream_id}"
                        else:
                            webpage_url = f"https://www.youtube.com/watch?v={stream_id}"

                    # Detection checks:
                    # 1. YouTube was_live flag
                    # 2. Twitch VOD (has TwitchVod extractor or /videos/)
                    is_ended_stream = False
                    
                    if data.get("was_live") is True or data.get("live_status") == "was_live":
                        is_ended_stream = True
                    elif "twitch" in channel_url and data.get("ie_key") == "TwitchVod":
                        is_ended_stream = True
                    elif "t.me" in channel_url or "telegram" in channel_url:
                        is_ended_stream = True
                    elif duration and duration > 300 and data.get("is_live") is not True:
                        # Stream archive with valid duration that is not currently live
                        is_ended_stream = True

                    if is_ended_stream and stream_id:
                        completed.append({
                            "stream_id": stream_id,
                            "title": title,
                            "url": webpage_url,
                            "duration": float(duration),
                            "view_count": int(data.get("view_count") or 0),
                            "thumbnails": data.get("thumbnails") or [],
                        })
                except json.JSONDecodeError:
                    continue

        except Exception as e:
            print(f"[STREAM MONITOR] [ERROR] Failed to fetch streams for {channel_url}: {e}")

        return completed

    def fetch_archive_or_viral_streams(
        self,
        channel_url: str,
        mode: str = "viral",
        limit: int = 3,
        offset_or_post_id: Optional[int] = None
    ) -> List[Dict]:
        """
        Fetches either:
        - `mode="viral"`: Most-viewed past viral streams / episodes sorted by view count.
        - `mode="old_archive"`: Older archived episodes / past streams (using Telegram `?before=` or playlist offset).
        - `mode="latest"`: Standard most recent streams/episodes.
        """
        if mode == "latest" and not offset_or_post_id:
            return self.fetch_completed_streams(channel_url, limit=limit)

        # 1. Telegram Channel Archive / Viral Handling
        if "t.me/" in channel_url or "telegram.me/" in channel_url:
            try:
                import urllib.request
                import html as html_lib
                norm = self.normalize_channel_url(channel_url)
                preview_url = norm["channel_url"]

                if mode == "old_archive":
                    if offset_or_post_id and offset_or_post_id > 0:
                        target_url = f"{preview_url}?before={offset_or_post_id + 15}"
                    else:
                        # Auto-hop backwards into older archive page
                        req0 = urllib.request.Request(preview_url, headers={"User-Agent": "Mozilla/5.0"})
                        html0 = urllib.request.urlopen(req0, timeout=8).read().decode("utf-8", errors="replace")
                        before_m = re.search(r'data-before="(\d+)"', html0)
                        before_id = int(before_m.group(1)) if before_m else 100
                        target_url = f"{preview_url}?before={before_id}"
                else:
                    target_url = preview_url

                req = urllib.request.Request(target_url, headers={"User-Agent": "Mozilla/5.0"})
                page_html = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="replace")
                blocks = page_html.split('data-post="')[1:]
                candidates = []

                for b in reversed(blocks):
                    post_id = b.split('"')[0]
                    btn_m = re.search(r'href="(https://t\.me/[^"]+Bot\?start=[^"]+)"[^>]*>.*?dir="auto">([^<]+)<', b, re.DOTALL)
                    has_video = ("<video" in b or "tgme_widget_message_video" in b or "tgme_widget_message_document" in b or btn_m is not None)
                    if not has_video and len(blocks) > 3:
                        continue

                    dur_m = re.search(r'tgme_widget_message_video_duration[^>]*>([^<]+)<', b)
                    dur_sec = 180.0
                    if dur_m:
                        parts = [int(x) for x in dur_m.group(1).strip().split(":") if x.isdigit()]
                        if len(parts) == 2:
                            dur_sec = float(parts[0] * 60 + parts[1])
                        elif len(parts) == 3:
                            dur_sec = float(parts[0] * 3600 + parts[1] * 60 + parts[2])

                    # Parse Telegram views (e.g., "1.4M", "320K", "15200")
                    views_m = re.search(r'tgme_widget_message_views[^>]*>([^<]+)<', b)
                    views_val = 0
                    if views_m:
                        v_str = views_m.group(1).strip().upper()
                        try:
                            if "M" in v_str:
                                views_val = int(float(v_str.replace("M", "")) * 1_000_000)
                            elif "K" in v_str:
                                views_val = int(float(v_str.replace("K", "")) * 1_000)
                            else:
                                views_val = int(re.sub(r"[^\d]", "", v_str) or 0)
                        except Exception:
                            views_val = 0

                    text_m = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', b, re.DOTALL)
                    raw_text = re.sub(r'<[^>]+>', ' ', text_m.group(1)).strip() if text_m else ""
                    clean_title = html_lib.unescape(re.sub(r'\s+', ' ', raw_text))[:80] or f"Episode #{post_id.split('/')[-1]}"
                    tag_prefix = "🔥 [VIRAL TG]" if mode == "viral" else "📜 [OLD EPISODE]"
                    vid_m = re.search(r'<video[^>]+src="([^"]+)"', b)
                    media_url = vid_m.group(1) if vid_m else f"https://t.me/{post_id}"

                    candidates.append({
                        "stream_id": f"{post_id.replace('/', '_')}_{mode}",
                        "title": f"{tag_prefix} {clean_title}",
                        "url": media_url,
                        "duration": dur_sec,
                        "view_count": views_val,
                        "thumbnails": [],
                    })

                if mode == "viral":
                    candidates.sort(key=lambda x: x.get("view_count", 0), reverse=True)

                return candidates[:limit]
            except Exception as tg_err:
                print(f"[STREAM MONITOR] [WARN] Telegram archive/viral scan error: {tg_err}")

        # 2. YouTube / Twitch Archive & Viral Stream Handling
        try:
            cmd = [*self.ytdlp_cmd, "--flat-playlist", "--dump-json"]
            if mode == "old_archive":
                start_idx = offset_or_post_id if (offset_or_post_id and offset_or_post_id > 0) else 8
                cmd.extend(["--playlist-start", str(start_idx), "--playlist-end", str(start_idx + limit + 3)])
            else:
                # Fetch larger window (15) to sort by highest view_count for viral mode
                cmd.extend(["--playlist-end", str(max(limit * 4, 15))])
            cmd.append(channel_url)

            r = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
            if r.returncode != 0:
                return self.fetch_completed_streams(channel_url, limit=limit)

            candidates = []
            for line in r.stdout.strip().split("\n"):
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                    stream_id = data.get("id")
                    if not stream_id:
                        continue
                    title = data.get("title", "Archived Stream")
                    duration = float(data.get("duration") or 3600.0)
                    views = int(data.get("view_count") or 0)
                    webpage_url = data.get("url") or data.get("webpage_url") or f"https://www.youtube.com/watch?v={stream_id}"
                    tag_prefix = f"🔥 [VIRAL {views:,} views]" if mode == "viral" and views else ("📜 [OLD STREAM]" if mode == "old_archive" else "")
                    candidates.append({
                        "stream_id": f"{stream_id}_{mode}",
                        "title": f"{tag_prefix} {title}".strip(),
                        "url": webpage_url,
                        "duration": duration,
                        "view_count": views,
                        "thumbnails": data.get("thumbnails") or [],
                    })
                except Exception:
                    continue

            if mode == "viral":
                candidates.sort(key=lambda x: x.get("view_count", 0), reverse=True)

            return candidates[:limit]
        except Exception as e:
            print(f"[STREAM MONITOR] [ERROR] Archive/viral fetch failed: {e}")
            return self.fetch_completed_streams(channel_url, limit=limit)

    def check_and_enqueue_streams(self, db_session) -> List[Dict]:
        """
        Iterates over all active MonitoredInfluencer records in the DB,
        finds newly finished livestreams, and registers them in ProcessedStream.
        
        Returns:
            List of newly discovered stream task dicts ready for pipeline execution.
        """
        from web_app.models import MonitoredInfluencer, ProcessedStream

        active_influencers = db_session.query(MonitoredInfluencer).filter_by(is_active=True).all()
        print(f"[STREAM MONITOR] [SCAN] Checking {len(active_influencers)} followed influencers...")

        new_jobs = []

        for influencer in active_influencers:
            print(f"[STREAM MONITOR] [SCAN] Checking '{influencer.channel_name}' ({influencer.channel_url})...")
            streams = self.fetch_completed_streams(influencer.channel_url, limit=3)

            for s in streams:
                stream_id = s["stream_id"]

                # Check if we already processed or queued this stream
                existing = db_session.query(ProcessedStream).filter_by(
                    influencer_id=influencer.id,
                    stream_id=stream_id
                ).first()

                if not existing:
                    print(f"[STREAM MONITOR] [NEW STREAM] Detected: '{s['title']}' (ID: {stream_id})")
                    
                    # Create DB record
                    new_stream_record = ProcessedStream(
                        influencer_id=influencer.id,
                        stream_id=stream_id,
                        stream_title=s["title"],
                        stream_url=s["url"],
                        duration=s["duration"],
                        status="queued"
                    )
                    db_session.add(new_stream_record)
                    influencer.last_stream_id = stream_id
                    influencer.last_checked_at = datetime.utcnow()
                    db_session.commit()

                    job_payload = {
                        "influencer_id": influencer.id,
                        "user_id": influencer.user_id,
                        "channel_name": influencer.channel_name,
                        "stream_id": stream_id,
                        "stream_url": s["url"],
                        "stream_title": s["title"],
                        "num_clips": influencer.num_clips,
                        "target_platform": influencer.target_platform,
                        "auto_upload": influencer.auto_upload
                    }
                    new_jobs.append(job_payload)

                    # Enqueue to QueueManager (Flowchart: MONITOR --> REDIS)
                    try:
                        from clipper.core.queue_manager import queue_manager
                        queue_manager.enqueue("stream_job", job_payload)
                    except Exception as q_err:
                        print(f"[STREAM MONITOR] [WARN] Could not enqueue to QueueManager: {q_err}")

            influencer.last_checked_at = datetime.utcnow()

        db_session.commit()
        print(f"[STREAM MONITOR] [DONE] Scan complete. {len(new_jobs)} new stream(s) queued.")
        return new_jobs

    def run_monitor_daemon(self, interval_seconds: int = 1800, stop_event=None):
        """
        Runs continuous 24/7 scanning daemon.
        Checks for completed streams every interval_seconds (default: 30 minutes / 1800s).
        """
        import time
        from web_app.app import app, db
        print(f"\n[STREAM MONITOR] 🛰️  Starting 24/7 Stream Monitor Daemon (Interval: {interval_seconds}s / {interval_seconds/60:.1f}m)...")
        print("[STREAM MONITOR] Press Ctrl+C to stop.\n")

        while not (stop_event and stop_event.is_set()):
            try:
                now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
                print(f"\n[STREAM MONITOR] [{now_str}] 🔎 Running scheduled stream check...")
                with app.app_context():
                    new_jobs = self.check_and_enqueue_streams(db.session)
                    if new_jobs:
                        print(f"[STREAM MONITOR] 🚀 Successfully queued {len(new_jobs)} new stream(s) to Task Broker.")
                    else:
                        print("[STREAM MONITOR] 💤 No newly finished streams detected.")
            except Exception as e:
                print(f"[STREAM MONITOR] [ERROR] Daemon cycle encountered an error: {e}")

            for _ in range(int(interval_seconds)):
                if stop_event and stop_event.is_set():
                    break
                time.sleep(1)

        print("[STREAM MONITOR] 🛑 Stream monitor daemon stopped cleanly.")


# ─────────────────────────────────────────────────────────────────────────────
# CLI TEST
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    monitor = StreamMonitor()
    target_url = sys.argv[1] if len(sys.argv) > 1 else "https://www.youtube.com/@IShowSpeed"
    
    print(f"\n--- Testing StreamMonitor on: {target_url} ---")
    meta = monitor.resolve_channel_metadata(target_url)
    print("Resolved Metadata:", json.dumps(meta, indent=2))
    
    print("\nFetching latest completed streams...")
    completed = monitor.fetch_completed_streams(meta["channel_url"], limit=3)
    for i, c in enumerate(completed, 1):
        print(f"[{i}] ID: {c['stream_id']} | Title: {c['title']} | Duration: {c['duration']}s | URL: {c['url']}")
