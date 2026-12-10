"""
Facebook Web Reels Playwright Automation Driver
===============================================
Automates Facebook Reels uploads directly via authenticated Playwright session
(using facebook_profile cookies & Home Residential SOCKS5 Proxy on AWS).
"""

import random
from pathlib import Path
from typing import Dict, List, Optional, Any
from playwright.sync_api import Page


class FacebookWebUploader:
    """Automates uploading Reels to Facebook via Playwright."""

    FB_URL = "https://www.facebook.com"
    REELS_CREATE_URL = "https://www.facebook.com/reels/create"

    def __init__(self, page: Page):
        self.page = page

    def _human_jitter(self, min_sec: float = 1.5, max_sec: float = 3.5):
        jitter_ms = int(random.uniform(min_sec, max_sec) * 1000)
        self.page.wait_for_timeout(jitter_ms)

    def is_logged_in(self) -> bool:
        """Checks if current session is authenticated into Facebook."""
        try:
            self.page.goto(self.FB_URL, wait_until="domcontentloaded", timeout=25000)
            self.page.wait_for_timeout(3000)
            u = (self.page.url or "").lower()
            if any(tok in u for tok in ("/login", "/checkpoint", "/confirmemail", "/two_step_verification", "/recover", "/suspended")):
                return False
            return (
                self.page.locator("input[name='email']").count() == 0
                and (
                    self.page.locator("[aria-label='Create']").count() > 0
                    or self.page.locator("[aria-label='Your profile']").count() > 0
                    or "facebook.com" in self.page.url
                )
            )
        except Exception as exc:
            print(f"[FACEBOOK_BOT] Login check error: {exc}")
            return False

    def upload_reel(
        self,
        video_path: str,
        caption: str = "",
        hashtags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Uploads a vertical short video as a Facebook Reel."""
        video_file = Path(video_path).resolve()
        if not video_file.exists():
            return {"status": "error", "platform": "facebook", "message": f"Video file not found: {video_path}"}

        print(f"[FACEBOOK_BOT] 🚀 Starting Reel upload for: {video_file.name}")
        hashtags = hashtags or []
        tag_str = " ".join(h if h.startswith("#") else f"#{h}" for h in hashtags)
        full_caption = f"{caption.strip()}\n\n{tag_str}".strip()[:2200]

        self.page.goto(self.REELS_CREATE_URL, wait_until="domcontentloaded", timeout=45000)
        self.page.wait_for_timeout(3500)

        u = (self.page.url or "").lower()
        if any(tok in u for tok in ("/login", "/checkpoint", "/confirmemail", "/two_step_verification", "/recover", "/suspended")):
            return {
                "status": "error",
                "platform": "facebook",
                "message": "Facebook session expired or verification/checkpoint required. Re-connect Facebook via dashboard.",
            }

        try:
            file_input = self.page.locator("input[type='file']").first
            file_input.wait_for(state="attached", timeout=25000)
            file_input.set_input_files(str(video_file))
            self._human_jitter(3.0, 5.0)
        except Exception as exc:
            try:
                out_dir = Path(__file__).resolve().parent.parent.parent.parent / "output"
                out_dir.mkdir(parents=True, exist_ok=True)
                self.page.screenshot(path=str(out_dir / "fb_err_no_file_input.png"))
            except Exception:
                pass
            return {"status": "error", "platform": "facebook", "message": f"Could not attach Reel file ({self.page.url}): {exc}"}

        # Step through Next -> Next if multi-step Reels modal appears
        for _ in range(2):
            try:
                next_btn = self.page.locator("div[role='button']:has-text('Next'), button:has-text('Next')").first
                if next_btn.is_visible(timeout=4000):
                    next_btn.click()
                    self._human_jitter(1.5, 2.5)
            except Exception:
                break

        # Fill Reel description / caption
        if full_caption:
            try:
                cap_box = self.page.locator(
                    "div[aria-label*='Describe'], div[contenteditable='true'][role='textbox'], textarea"
                ).first
                if cap_box.is_visible(timeout=8000):
                    cap_box.click()
                    self.page.keyboard.type(full_caption, delay=15)
                    self._human_jitter(1.0, 2.0)
            except Exception as cap_err:
                print(f"[FACEBOOK_BOT] Caption notice: {cap_err}")

        # Click Share / Publish / Post and verify completion
        try:
            share_btn = self.page.locator(
                "div[role='button']:has-text('Share reel'), "
                "div[role='button']:has-text('Share'), "
                "div[role='button']:has-text('Publish'), "
                "div[role='button']:has-text('Post'), "
                "button:has-text('Share'), button:has-text('Publish'), button:has-text('Post')"
            ).last
            share_btn.wait_for(state="visible", timeout=20000)
            share_btn.click()

            confirmed = False
            for _ in range(20):
                self.page.wait_for_timeout(3000)
                cur_u = (self.page.url or "").lower()
                try:
                    txt = (self.page.locator("body").inner_text() or "").lower()
                except Exception:
                    txt = ""
                if "/reels/create" not in cur_u or any(k in txt for k in ("your reel is being processed", "reel shared", "your post is now published", "shared your reel")):
                    confirmed = True
                    break

            print(f"[FACEBOOK_BOT] {'✅ Facebook Reel confirmed!' if confirmed else '⚠️ Share clicked, processing continues.'}")
            return {
                "status": "success" if confirmed else "unverified",
                "platform": "facebook",
                "url": self.page.url,
                "message": "Reel published to Facebook." if confirmed else "Share clicked; confirmation timed out.",
            }
        except Exception as exc:
            return {"status": "error", "platform": "facebook", "message": f"Share button failed: {exc}"}
