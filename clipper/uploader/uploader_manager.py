"""
Local Multi-Account Uploader Manager
====================================
Drop-in replacement for PostizManager.
Manages automated browser-based dispatch across 30+ accounts for
YouTube Shorts, TikTok, and Instagram Reels.
"""

import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

from clipper.uploader.profiles_manager import ProfileManager
from clipper.uploader.browser_engine import BrowserEngine
from clipper.uploader.drivers.youtube_studio import YouTubeStudioUploader
from clipper.uploader.drivers.tiktok_web import TikTokWebUploader
from clipper.uploader.drivers.instagram_web import InstagramWebUploader
from clipper.uploader.drivers.facebook_web import FacebookWebUploader


class LocalUploaderManager:
    """
    Self-hosted, browser-backed social uploader manager.
    Zero Docker, Zero Cloud APIs, $0 cost. Supports 30+ accounts.
    """

    PLATFORM_MAPPING = {
        "shorts": "youtube",
        "yt": "youtube",
        "youtube": "youtube",
        "tiktok": "tiktok",
        "tt": "tiktok",
        "reels": "instagram",
        "ig": "instagram",
        "insta": "instagram",
        "instagram": "instagram",
        "fb": "facebook",
        "facebook": "facebook",
        "all": "all"
    }

    def __init__(self, profiles_dir: Optional[Path] = None):
        self.profile_mgr = ProfileManager(base_dir=profiles_dir)
        self.browser_engine = BrowserEngine(profile_manager=self.profile_mgr)

    def check_health(self) -> Dict[str, Any]:
        """Returns health status compatible with web dashboard."""
        accounts = self.profile_mgr.list_accounts()
        ready_count = sum(1 for a in accounts if a["has_session"])
        return {
            "online": True,
            "status_code": 200,
            "engine": "Playwright Real-Chrome",
            "accounts_count": len(accounts),
            "ready_sessions": ready_count,
            "message": f"Local Uploader Active: {len(accounts)} accounts configured ({ready_count} logged in)."
        }

    def get_integrations(self) -> List[Dict[str, Any]]:
        """Returns registered accounts in a format compatible with dashboard."""
        accounts = self.profile_mgr.list_accounts()
        integrations = []
        for acc in accounts:
            for platform in acc.get("platforms", ["youtube", "tiktok", "instagram"]):
                integrations.append({
                    "id": f"{acc['id']}_{platform}",
                    "account_id": acc["id"],
                    "identifier": platform,
                    "name": f"{acc['name']} ({platform.capitalize()})",
                    "status": "ready" if acc["has_session"] else "needs_login"
                })
        return integrations

    def publish_clip(
        self,
        video_path: str,
        title: str,
        caption: str = "",
        hashtags: Optional[List[str]] = None,
        target_platform: str = "all",
        account_id: str = "default",
        schedule_time: Optional[str] = None,
        headless: bool = True,
        platform_metadata: Optional[Dict[str, Any]] = None,
        privacy: str = "public",
        thumbnail_path: Optional[str] = None,
        page_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Dispatches a video upload to the requested platforms for an account.
        """
        target = self.PLATFORM_MAPPING.get(target_platform.lower(), target_platform.lower())
        results = {
            "timestamp": datetime.utcnow().isoformat(),
            "video_path": video_path,
            "account_id": account_id,
            "platforms": {}
        }

        # Normalize target platforms (supports comma-separated lists or 'all')
        platforms_to_run = []
        if target == "all":
            try:
                from clipper.uploader.platform_auth_manager import PlatformAuthManager
                status_map = PlatformAuthManager().get_account_platform_status(account_id)
                connected = [
                    p for p in ("youtube", "instagram", "tiktok", "facebook")
                    if status_map.get(p, {}).get("connected")
                ]
                platforms_to_run = connected or ["youtube", "instagram", "tiktok", "facebook"]
            except Exception:
                platforms_to_run = ["youtube", "instagram", "tiktok", "facebook"]
        elif "," in target:
            for part in target.split(","):
                mapped = self.PLATFORM_MAPPING.get(part.strip().lower(), part.strip().lower())
                if mapped in ("youtube", "instagram", "tiktok", "facebook") and mapped not in platforms_to_run:
                    platforms_to_run.append(mapped)
        else:
            platforms_to_run = [target]

        print(f"\n[LOCAL_UPLOADER] 🚀 Dispatching clip to [{account_id}] across: {platforms_to_run}")

        plat_meta = platform_metadata or {}

        # Execute upload per platform with its isolated persistent profile directory
        for plat in platforms_to_run:
            p_cfg = plat_meta.get(plat) or {}
            p_title = str(p_cfg.get("title") or title)
            p_caption = str(p_cfg.get("description") or p_cfg.get("caption") or caption)
            p_tags = p_cfg.get("tags") or p_cfg.get("hashtags") or hashtags
            p_privacy = str(p_cfg.get("privacy") or privacy or "public")

            try:
                with self.browser_engine.open_session(account_id=account_id, headless=headless, platform=plat) as (context, page):
                    if plat == "youtube":
                        yt = YouTubeStudioUploader(page)
                        results["platforms"]["youtube"] = yt.upload_short(
                            video_path=video_path,
                            title=p_title,
                            caption=p_caption,
                            hashtags=p_tags,
                            privacy=p_privacy,
                            thumbnail_path=thumbnail_path,
                            schedule_time=schedule_time,
                        )
                    elif plat == "tiktok":
                        tt = TikTokWebUploader(page)
                        results["platforms"]["tiktok"] = tt.upload_video(
                            video_path=video_path,
                            caption=p_caption,
                            hashtags=p_tags,
                            thumbnail_path=thumbnail_path,
                            schedule_time=schedule_time,
                        )
                    elif plat == "instagram":
                        ig = InstagramWebUploader(page)
                        results["platforms"]["instagram"] = ig.upload_reel(
                            video_path=video_path,
                            caption=p_caption,
                            hashtags=p_tags,
                            thumbnail_path=thumbnail_path,
                        )
                    elif plat == "facebook":
                        fb = FacebookWebUploader(page)
                        results["platforms"]["facebook"] = fb.upload_reel(
                            video_path=video_path,
                            caption=p_caption,
                            hashtags=p_tags,
                            title=p_title,
                            page_name=page_name,
                            schedule_time=schedule_time,
                        )
            except Exception as e:
                print(f"[LOCAL_UPLOADER] ❌ {plat.title()} upload failed: {e}")
                results["platforms"][plat] = {"status": "error", "message": str(e)}

        self.profile_mgr.update_last_upload(account_id)
        print(f"[LOCAL_UPLOADER] ✨ Finished upload run for [{account_id}].")
        return results
