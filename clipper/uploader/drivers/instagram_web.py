"""
Instagram Web Reels Playwright Automation Driver
================================================
Automates Instagram Reels uploads directly via web session.
Upgraded with 2026 selectors & /api/v1/media/configure response confirmation
adapted from dreammis/social-auto-upload (language-independent ._ac76 header
controls, Lexical caption input, exact mp4 file input, JSON confirmation).
"""

import json
import random
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError


class InstagramWebUploader:
    """Automates uploading Reels to Instagram via Playwright."""

    IG_URL = "https://www.instagram.com/"
    # Excludes cover image inputs during editing
    INSTAGRAM_MEDIA_INPUT = 'input[type="file"][accept*="video/mp4"]'
    # Header action (Next -> Next -> Share) without icon SVGs (Back button contains SVG)
    INSTAGRAM_PRIMARY_ACTION = '._ac76 [role="button"]:not(:has(svg))'

    def __init__(self, page: Page):
        self.page = page

    def _human_jitter(self, min_sec: float = 1.2, max_sec: float = 2.8) -> None:
        self.page.wait_for_timeout(int(random.uniform(min_sec, max_sec) * 1000))

    @staticmethod
    def parse_response_payload(body: str) -> Dict[str, Any]:
        """Strips Meta's anti-JSON-hijacking 'for (;;);' prefix before parsing JSON."""
        if body.startswith("for (;;);"):
            body = body[len("for (;;);"):]
        return json.loads(body)

    def is_logged_in(self) -> bool:
        """Checks if current session is authenticated into Instagram."""
        try:
            self.page.goto(self.IG_URL, wait_until="domcontentloaded", timeout=25000)
            self.page.wait_for_timeout(3000)
            u = (self.page.url or "").lower()
            if any(tok in u for tok in ("accounts/login", "accounts/suspended", "checkpoint", "challenge", "two_factor", "/confirm")):
                return False
            return (
                self.page.locator('a[href^="/direct/inbox/"]').count() > 0
                or self.page.locator("svg[aria-label='New post']").count() > 0
                or self.page.locator("span:has-text('Create')").count() > 0
                or self.page.locator("svg[aria-label='Home']").count() > 0
            )
        except Exception as e:
            print(f"[INSTAGRAM_BOT] Login check error: {e}")
            return False

    def _dismiss_popups(self) -> None:
        # Notification prompt from SAU + generic 'Not Now' / 'Cancel' fallback
        try:
            notif = self.page.get_by_role("dialog").filter(
                has=self.page.locator('img[src^="/images/instagram/xig/ico/xxhdpi_launcher.png"]')
            )
            if notif.count() > 0 and notif.first.is_visible(timeout=1500):
                notif.locator("._a9-z > button").nth(1).click(timeout=2000)
                self.page.wait_for_timeout(800)
        except Exception:
            pass

        for popup_text in ("Not Now", "Not now", "Cancel"):
            try:
                btn = self.page.locator(f"button:has-text('{popup_text}')").first
                if btn.is_visible(timeout=1000):
                    btn.click(timeout=2000)
                    self.page.wait_for_timeout(700)
            except Exception:
                pass

    def _open_create_dialog(self) -> bool:
        # SAU approach: 4 navigation popups (Notifications, Create, Settings, Meta)
        try:
            nav_popups = self.page.locator('a._a6hd[href="#"]').filter(
                has=self.page.locator("[aria-selected]")
            )
            if nav_popups.count() >= 2:
                nav_popups.nth(1).click(timeout=5000)
                self._human_jitter(1.0, 1.8)
                if self.page.locator(self.INSTAGRAM_MEDIA_INPUT).count() > 0 or self.page.locator("input[type='file']").count() > 0:
                    return True
        except Exception:
            pass

        # Fallback: SVG / Create button + optional Post sub-menu
        create_btn = self.page.locator(
            "svg[aria-label='New post'], span:has-text('Create'), div[role='button']:has-text('Create'), a:has-text('Create')"
        ).first
        create_btn.wait_for(state="visible", timeout=15000)
        self._human_jitter(0.7, 1.4)
        create_btn.click()
        self._human_jitter(1.0, 1.8)
        try:
            post_sub = self.page.locator("span:has-text('Post'), div:has-text('Post')").first
            if post_sub.is_visible(timeout=2000):
                post_sub.click(timeout=3000)
                self.page.wait_for_timeout(1000)
        except Exception:
            pass
        return True

    def _advance_wizard_step(self, dialog, step_name: str) -> None:
        heading = dialog.locator("._ac76 [role='heading']")
        prev_heading = ""
        try:
            if heading.count() > 0:
                prev_heading = heading.first.inner_text().strip()
        except Exception:
            pass

        action = dialog.locator(self.INSTAGRAM_PRIMARY_ACTION)
        if action.count() > 0 and action.first.is_visible(timeout=5000):
            action.first.click()
            self.page.wait_for_timeout(2000)
            if prev_heading and heading.count() > 0:
                try:
                    for _ in range(12):
                        if heading.first.inner_text().strip() != prev_heading:
                            break
                        self.page.wait_for_timeout(1000)
                except Exception:
                    pass
            return

        next_btn = self.page.locator("div[role='button']:has-text('Next'), button:has-text('Next')").first
        next_btn.wait_for(state="visible", timeout=15000)
        next_btn.click()
        self.page.wait_for_timeout(2200)
        print(f"[INSTAGRAM_BOT] Advanced wizard step: {step_name}")

    def upload_reel(
        self,
        video_path: str,
        caption: str = "",
        hashtags: Optional[List[str]] = None,
        thumbnail_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Uploads a vertical video as an Instagram Reel and verifies via /api/v1/media/configure or DOM."""
        video_file = Path(video_path).resolve()
        if not video_file.exists():
            return {"status": "error", "platform": "instagram", "message": f"Video file not found: {video_path}"}

        print(f"[INSTAGRAM_BOT] 🚀 Starting upload for: {video_file.name}")

        hashtags = [str(h).strip().lstrip("#") for h in (hashtags or []) if str(h).strip().lstrip("#")]
        tag_str = " ".join(f"#{h}" for h in hashtags)
        full_caption = f"{caption.strip()}\n\n{tag_str}".strip()[:2200]

        self.page.goto(self.IG_URL, wait_until="domcontentloaded", timeout=45000)
        self.page.wait_for_timeout(3000)

        u = (self.page.url or "").lower()
        if any(tok in u for tok in ("accounts/login", "accounts/suspended", "checkpoint", "challenge", "two_factor", "/confirm")):
            return {
                "status": "error",
                "platform": "instagram",
                "message": "Instagram session needs login or verification checkpoint. Re-open Connect Instagram in dashboard.",
            }

        shots_dir = Path(__file__).resolve().parent.parent.parent.parent / "output"
        shots_dir.mkdir(parents=True, exist_ok=True)
        self._dismiss_popups()

        try:
            self.page.mouse.wheel(0, random.randint(150, 380))
            self._human_jitter(1.2, 2.2)
        except Exception:
            pass

        try:
            self._open_create_dialog()
        except PlaywrightTimeoutError:
            try:
                self.page.screenshot(path=str(shots_dir / "ig_err_no_create.png"))
            except Exception:
                pass
            return {"status": "error", "platform": "instagram", "message": "Could not open Instagram 'Create' dialog."}

        self.page.wait_for_timeout(1200)

        # Attach MP4 via exact accept filter first (avoids cover input)
        dialog = self.page.get_by_role("dialog").first
        file_input = self.page.locator(self.INSTAGRAM_MEDIA_INPUT).first
        if file_input.count() == 0:
            file_input = self.page.locator("input[type='file']").first
        file_input.wait_for(state="attached", timeout=15000)
        file_input.set_input_files(str(video_file))
        self.page.wait_for_timeout(3000)

        # Dismiss Reels NUX dialog if present (reels_nux_icon from SAU or OK button)
        try:
            reels_intro = self.page.get_by_role("dialog").filter(
                has=self.page.locator('img[src^="/images/instagram/clips/reels_nux_icon.png"]')
            )
            if reels_intro.count() > 0 and reels_intro.first.is_visible(timeout=2000):
                reels_intro.locator("._a9-z div > button").first.click(timeout=2000)
                self.page.wait_for_timeout(800)
        except Exception:
            pass
        ok_btn = self.page.locator("button:has-text('OK'), button:has-text('Continue')").first
        try:
            if ok_btn.is_visible(timeout=1500):
                ok_btn.click()
                self.page.wait_for_timeout(800)
        except Exception:
            pass

        # Step 1: Crop screen -> select Original/9:16 if visible -> advance
        try:
            crop_btn = self.page.locator("svg[aria-label='Select crop'], button:has(svg[aria-label='Select crop'])").first
            if crop_btn.is_visible(timeout=3000):
                crop_btn.click()
                self.page.wait_for_timeout(600)
                orig_opt = self.page.locator("span:has-text('Original'), div[role='button']:has-text('Original'), span:has-text('9:16')").first
                if orig_opt.is_visible(timeout=2000):
                    orig_opt.click()
                    self.page.wait_for_timeout(600)
        except Exception:
            pass
        self._advance_wizard_step(dialog, "Crop -> Edit")

        # Step 2: Optional Reel Cover / Thumbnail on Edit screen -> advance to Caption
        if thumbnail_path and Path(thumbnail_path).is_file():
            try:
                cover = dialog.locator('input[type="file"][accept="image/jpeg,image/png"]').first
                if cover.count() > 0:
                    cover.set_input_files(str(Path(thumbnail_path).resolve()))
                    self.page.wait_for_timeout(1500)
                    print("[INSTAGRAM_BOT] 🖼️ Attached Reel cover image.")
            except Exception as exc:
                print(f"[INSTAGRAM_BOT] Reel cover skipped: {exc}")
        self._advance_wizard_step(dialog, "Edit -> Caption")

        # Step 3: Fill Caption into Lexical editor (SAU exact selector + fallback)
        print("[INSTAGRAM_BOT] Filling Caption...")
        try:
            caption_area = dialog.locator('[contenteditable="true"][role="textbox"][data-lexical-editor="true"]').first
            if caption_area.count() == 0:
                caption_area = self.page.locator("div[aria-label*='caption'], div[role='textbox'], div[contenteditable='true']").first
            caption_area.wait_for(state="visible", timeout=12000)
            caption_area.click()
            self._human_jitter(0.6, 1.2)
            try:
                caption_area.fill(full_caption)
            except Exception:
                self.page.keyboard.insert_text(full_caption)
            self._human_jitter(1.5, 2.5)
        except Exception as cap_err:
            print(f"[INSTAGRAM_BOT] Caption warning: {cap_err}")

        # Step 4: Listen to /api/v1/media/configure BEFORE clicking Share
        configure_events: List[Dict[str, Any]] = []

        def on_response(response):
            try:
                if response.request.method == "POST" and urlparse(response.url).path.startswith("/api/v1/media/configure"):
                    raw = response.text()
                    configure_events.append(self.parse_response_payload(raw))
            except Exception:
                pass

        self.page.on("response", on_response)
        reel_url = ""
        shared_confirmed = False
        try:
            self._human_jitter(1.8, 3.0)
            share_btn = dialog.locator(self.INSTAGRAM_PRIMARY_ACTION).first
            if share_btn.count() == 0 or not share_btn.is_visible(timeout=3000):
                share_btn = self.page.locator("div[role='button']:has-text('Share'), button:has-text('Share')").last
            share_btn.wait_for(state="visible", timeout=15000)
            try:
                share_btn.click(force=True, timeout=8000)
            except Exception:
                self.page.evaluate("(btn) => btn.click()", share_btn.element_handle())

            print("[INSTAGRAM_BOT] Waiting for Meta /api/v1/media/configure confirmation (up to 150s)...")
            start_wait = time.time()
            while time.time() - start_wait < 150:
                self.page.wait_for_timeout(2500)
                # 1. Exact API payload check (SAU pattern)
                for ev in list(configure_events):
                    body = ev.get("payload", ev)
                    if body.get("statusCode") == 202:
                        continue
                    media = body.get("media") or {}
                    if media.get("code") and media.get("id"):
                        reel_url = f"{self.IG_URL}reel/{media['code']}/"
                        shared_confirmed = True
                        break
                if shared_confirmed:
                    break

                # 2. DOM confirmation fallback
                try:
                    success_locators = self.page.locator(
                        "span:has-text('Your reel has been shared'), "
                        "span:has-text('Your post has been shared'), "
                        "div:has-text('Your reel has been shared'), "
                        "img[alt*='Animated checkmark'], img[alt*='checkmark']"
                    )
                    if success_locators.count() > 0:
                        shared_confirmed = True
                        break
                    if dialog.is_visible() and "has been shared" in dialog.inner_text().lower():
                        shared_confirmed = True
                        break
                except Exception:
                    pass
        finally:
            try:
                self.page.remove_listener("response", on_response)
            except Exception:
                pass

        try:
            self.page.screenshot(path=str(shots_dir / "ig_step7_after_share.png"))
        except Exception:
            pass

        if shared_confirmed:
            print(f"[INSTAGRAM_BOT] ✅ Reel shared cleanly: {reel_url or 'Meta confirmed'}")
            return {
                "status": "success",
                "platform": "instagram",
                "url": reel_url,
                "caption": full_caption,
                "message": "Instagram Reel uploaded and confirmed.",
            }

        return {
            "status": "unverified",
            "platform": "instagram",
            "url": self.page.url,
            "message": "Share clicked; confirmation timed out after 150s. Check profile before retrying.",
        }
