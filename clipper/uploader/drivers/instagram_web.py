"""
Instagram Web Reels Playwright Automation Driver
================================================
Automates Instagram Reels uploads directly via web session.
Bypasses Meta Graph API business verification.
"""

import time
import random
from pathlib import Path
from typing import Dict, List, Optional, Any
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError


class InstagramWebUploader:
    """
    Automates uploading Reels to Instagram via Playwright.
    """

    IG_URL = "https://www.instagram.com"

    def __init__(self, page: Page):
        self.page = page

    def _human_jitter(self, min_sec: float = 1.5, max_sec: float = 3.5):
        """Randomized pause to mimic natural human behavioral latency."""
        jitter_ms = int(random.uniform(min_sec, max_sec) * 1000)
        self.page.wait_for_timeout(jitter_ms)

    def is_logged_in(self) -> bool:
        """Checks if current session is authenticated into Instagram."""
        try:
            self.page.goto(self.IG_URL, wait_until="domcontentloaded", timeout=25000)
            self.page.wait_for_timeout(3000)
            u = (self.page.url or "").lower()
            if any(tok in u for tok in ("accounts/login", "accounts/suspended", "checkpoint", "challenge", "two_factor", "/confirm")):
                return False
            # Look for create icon or profile icon
            return (
                self.page.locator("svg[aria-label='New post']").count() > 0 or
                self.page.locator("span:has-text('Create')").count() > 0 or
                self.page.locator("svg[aria-label='Home']").count() > 0
            )
        except Exception as e:
            print(f"[INSTAGRAM_BOT] Login check error: {e}")
            return False

    def upload_reel(
        self,
        video_path: str,
        caption: str = "",
        hashtags: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Uploads a vertical video as an Instagram Reel.
        """
        video_file = Path(video_path).resolve()
        if not video_file.exists():
            return {"status": "error", "message": f"Video file not found: {video_path}"}

        print(f"[INSTAGRAM_BOT] 🚀 Starting upload for: {video_file.name}")

        hashtags = hashtags or []
        tag_str = " ".join(h if h.startswith("#") else f"#{h}" for h in hashtags)
        full_caption = f"{caption.strip()}\n\n{tag_str}".strip()[:2200]

        # 1. Navigate to Instagram
        self.page.goto(self.IG_URL, wait_until="domcontentloaded", timeout=45000)
        self.page.wait_for_timeout(3000)

        u = (self.page.url or "").lower()
        if any(tok in u for tok in ("accounts/login", "accounts/suspended", "checkpoint", "challenge", "two_factor", "/confirm")):
            return {
                "status": "error",
                "message": "Instagram session needs login or verification checkpoint. Re-open Connect Instagram in dashboard."
            }

        shots_dir = Path(__file__).resolve().parent.parent.parent.parent / "output"
        shots_dir.mkdir(parents=True, exist_ok=True)
        try:
            self.page.screenshot(path=str(shots_dir / "ig_step1_nav.png"))
        except Exception:
            pass

        # Dismiss common popups (Save Info / Notifications)
        for popup_text in ["Not Now", "Not now", "Cancel"]:
            try:
                btn = self.page.locator(f"button:has-text('{popup_text}')").first
                if btn.is_visible():
                    btn.click(timeout=2000)
                    self.page.wait_for_timeout(1000)
            except Exception:
                pass

        # 2. Click 'Create' (+) button with natural browsing simulation
        print("[INSTAGRAM_BOT] Simulating natural browsing before Create...")
        try:
            self.page.mouse.wheel(0, random.randint(180, 420))
            self._human_jitter(1.8, 3.2)
        except Exception:
            pass

        print("[INSTAGRAM_BOT] Opening Create Dialog...")
        create_btn = self.page.locator("svg[aria-label='New post'], span:has-text('Create'), div[role='button']:has-text('Create'), a:has-text('Create')").first
        try:
            create_btn.wait_for(state="visible", timeout=15000)
            self._human_jitter(0.8, 1.6)
            create_btn.click()
            self._human_jitter(1.2, 2.4)
            # If sub-menu appears (Post / Live video), click Post
            post_sub = self.page.locator("span:has-text('Post'), div:has-text('Post')").first
            if post_sub.is_visible():
                post_sub.click(timeout=3000)
        except PlaywrightTimeoutError:
            try: self.page.screenshot(path=str(shots_dir / "ig_err_no_create.png"))
            except Exception: pass
            return {"status": "error", "message": "Could not find 'Create' button on Instagram."}

        self.page.wait_for_timeout(1500)
        try: self.page.screenshot(path=str(shots_dir / "ig_step2_create_dialog.png"))
        except Exception: pass

        # 3. Upload File
        print(f"[INSTAGRAM_BOT] Uploading video: {video_file.name}...")
        file_input = self.page.locator("input[type='file']").first
        file_input.wait_for(state="attached", timeout=15000)
        file_input.set_input_files(str(video_file))

        self.page.wait_for_timeout(4000)
        try: self.page.screenshot(path=str(shots_dir / "ig_step3_file_attached.png"))
        except Exception: pass

        # Handle 'Video posts are now shared as reels' modal if it appears
        ok_btn = self.page.locator("button:has-text('OK'), button:has-text('Continue')").first
        if ok_btn.is_visible():
            ok_btn.click()
            self.page.wait_for_timeout(1000)

        # 4. Select Original / 9:16 aspect ratio on Crop screen if available, then click 'Next'
        print("[INSTAGRAM_BOT] Navigating crop screen...")
        try:
            crop_btn = self.page.locator("svg[aria-label='Select crop'], button:has(svg[aria-label='Select crop'])").first
            if crop_btn.is_visible(timeout=4000):
                crop_btn.click()
                self.page.wait_for_timeout(800)
                orig_opt = self.page.locator("span:has-text('Original'), div[role='button']:has-text('Original'), span:has-text('9:16')").first
                if orig_opt.is_visible(timeout=2000):
                    orig_opt.click()
                    self.page.wait_for_timeout(800)
        except Exception:
            pass
        try:
            next_btn1 = self.page.locator("div[role='button']:has-text('Next'), button:has-text('Next')").first
            next_btn1.wait_for(state="visible", timeout=15000)
            next_btn1.click()
            self.page.wait_for_timeout(2500)
        except Exception as e:
            print(f"[INSTAGRAM_BOT] Next 1 notice: {e}")

        try: self.page.screenshot(path=str(shots_dir / "ig_step4_crop.png"))
        except Exception: pass

        # 5. Click 'Next' (Filter/Cover screen)
        try:
            next_btn2 = self.page.locator("div[role='button']:has-text('Next'), button:has-text('Next')").first
            next_btn2.wait_for(state="visible", timeout=10000)
            next_btn2.click()
            self.page.wait_for_timeout(2500)
        except Exception as e:
            print(f"[INSTAGRAM_BOT] Next 2 notice: {e}")

        try: self.page.screenshot(path=str(shots_dir / "ig_step5_cover.png"))
        except Exception: pass

        # 6. Add Caption with humanized typing cadence
        print("[INSTAGRAM_BOT] Setting Caption (human typing cadence)...")
        try:
            caption_area = self.page.locator("div[aria-label*='caption'], div[role='textbox'], div[contenteditable='true']").first
            caption_area.wait_for(state="visible", timeout=10000)
            caption_area.click()
            self._human_jitter(0.8, 1.8)
            
            # Type words with natural micro-delays
            words = full_caption.split(" ")
            for idx, w in enumerate(words):
                chunk = w + (" " if idx < len(words) - 1 else "")
                self.page.keyboard.insert_text(chunk)
                if random.random() < 0.2:
                    self.page.wait_for_timeout(random.randint(50, 180))
            
            self._human_jitter(2.0, 3.5)
        except Exception as cap_err:
            print(f"[INSTAGRAM_BOT] Caption set notice: {cap_err}")

        try: self.page.screenshot(path=str(shots_dir / "ig_step6_caption_set.png"))
        except Exception: pass

        # 7. Click 'Share' with natural human delay
        print("[INSTAGRAM_BOT] Clicking Share (human latency)...")
        self._human_jitter(2.5, 4.5)
        share_btn = self.page.locator("div[role='button']:has-text('Share'), button:has-text('Share')").last
        share_btn.wait_for(state="visible", timeout=15000)
        try:
            share_btn.click(force=True, timeout=8000)
        except Exception:
            self.page.evaluate("(btn) => btn.click()", share_btn.element_handle())

        # Wait for 'Reel shared' confirmation (poll up to 120 seconds)
        print("[INSTAGRAM_BOT] Video uploading to Meta servers... Waiting for confirmation (up to 120s)...")
        shared_confirmed = False
        start_wait = time.time()
        while time.time() - start_wait < 120:
            self.page.wait_for_timeout(3000)
            elapsed = int(time.time() - start_wait)
            try:
                # 1. Check for specific success text or checkmark
                success_locators = self.page.locator(
                    "span:has-text('Your reel has been shared'), "
                    "span:has-text('Your post has been shared'), "
                    "div:has-text('Your reel has been shared'), "
                    "div:has-text('Your post has been shared'), "
                    "img[alt*='Animated checkmark'], "
                    "img[alt*='checkmark']"
                )
                if success_locators.count() > 0:
                    shared_confirmed = True
                    print(f"[INSTAGRAM_BOT] ✅ Detected confirmation: 'Your reel has been shared' after {elapsed}s!")
                    break

                # 2. Check if 'has been shared' appears in dialog text
                dialog = self.page.locator("div[role='dialog']").first
                if dialog.is_visible():
                    d_text = dialog.inner_text().lower()
                    if "has been shared" in d_text or "reel shared" in d_text:
                        shared_confirmed = True
                        print(f"[INSTAGRAM_BOT] ✅ Detected confirmation in dialog text after {elapsed}s!")
                        break

                if elapsed % 15 < 4:
                    print(f"[INSTAGRAM_BOT] Still uploading/processing... ({elapsed}s elapsed)")
            except Exception:
                pass

        try: self.page.screenshot(path=str(shots_dir / "ig_step7_after_share.png"))
        except Exception: pass

        if shared_confirmed:
            self.page.wait_for_timeout(3000)
            print("[INSTAGRAM_BOT] ✅ Reel shared successfully on Instagram!")
            return {
                "status": "success",
                "platform": "instagram",
                "caption": full_caption
            }
        else:
            print("[INSTAGRAM_BOT] ⚠️ Share button clicked, but confirmation checkmark was not verified within 120s.")
            return {
                "status": "unverified",
                "platform": "instagram",
                "message": "Share was clicked; confirmation dialog timed out. Check ig_step7_after_share.png for state."
            }

