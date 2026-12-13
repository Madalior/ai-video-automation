"""
Facebook Web Reels & Meta Business Suite Playwright Driver
==========================================================
Automates Facebook Reels / Home Video uploads AND Meta Business Suite
Facebook Page Reels + Scheduling, adapting 2026 selectors & GraphQL
verification from dreammis/social-auto-upload.
"""

import random
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from urllib.parse import parse_qs

from playwright.sync_api import Page


class FacebookWebUploader:
    """Automates uploading & scheduling Reels/videos to Facebook via Playwright."""

    FB_URL = "https://www.facebook.com/"
    REELS_CREATE_URL = "https://www.facebook.com/reels/create"
    META_BUSINESS_URL = "https://business.facebook.com/latest/composer/"
    # Matches Facebook Home composer attachment input (excludes avatar/cover inputs)
    FACEBOOK_MEDIA_INPUT = 'input[type="file"][accept*="image/"][accept*="video/"]'

    def __init__(self, page: Page):
        self.page = page

    def _human_jitter(self, min_sec: float = 1.2, max_sec: float = 2.8) -> None:
        self.page.wait_for_timeout(int(random.uniform(min_sec, max_sec) * 1000))

    @staticmethod
    def _parse_schedule(schedule_time: Optional[Union[str, datetime]]) -> Optional[datetime]:
        if not schedule_time:
            return None
        if isinstance(schedule_time, datetime):
            return schedule_time.replace(tzinfo=None)
        raw = str(schedule_time).strip().replace("Z", "")
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                return datetime.strptime(raw[:19], fmt)
            except ValueError:
                continue
        return datetime.fromisoformat(raw).replace(tzinfo=None)

    def is_logged_in(self) -> bool:
        """Checks if current session is authenticated into Facebook."""
        try:
            self.page.goto(self.FB_URL, wait_until="domcontentloaded", timeout=25000)
            self.page.wait_for_timeout(3000)
            u = (self.page.url or "").lower()
            if any(
                tok in u
                for tok in ("/login", "/checkpoint", "/confirmemail", "/two_step_verification", "/recover", "/suspended", "/authentication/")
            ):
                return False
            return (
                self.page.locator("input[name='email']").count() == 0
                and (
                    self.page.locator(self.FACEBOOK_MEDIA_INPUT).count() > 0
                    or self.page.locator("[aria-label='Create']").count() > 0
                    or self.page.locator("[aria-label='Your profile']").count() > 0
                    or "facebook.com" in u
                )
            )
        except Exception as exc:
            print(f"[FACEBOOK_BOT] Login check error: {exc}")
            return False

    def _dismiss_guidance_cards(self) -> None:
        try:
            close_buttons = self.page.locator('[data-surface$="lib:GeoGuidanceCard"] [role="button"]:not([aria-label]):visible')
            for i in range(close_buttons.count()):
                try:
                    close_buttons.nth(i).click(timeout=2000)
                    self.page.wait_for_timeout(400)
                except Exception:
                    pass
        except Exception:
            pass

    def _upload_via_business_suite(
        self,
        video_file: Path,
        title: str,
        caption: str,
        hashtags: List[str],
        page_name: Optional[str] = None,
        schedule_dt: Optional[datetime] = None,
    ) -> Optional[Dict[str, Any]]:
        """Attempts Facebook Page upload & native scheduling via Meta Business Suite (SAU selectors)."""
        print("[FACEBOOK_BOT] Trying Meta Business Suite Composer...")
        self.page.goto(self.META_BUSINESS_URL, wait_until="domcontentloaded", timeout=45000)
        self.page.wait_for_timeout(3500)
        u = (self.page.url or "").lower()
        if any(tok in u for tok in ("/login", "checkpoint", "two_step_verification")) or (
            self.page.locator('input[name="email"]').count() > 0 and self.page.locator('input[name="email"]').first.is_visible()
        ):
            return None

        if self.page.locator('a[href*="/latest/home"]').count() == 0:
            return None

        self._dismiss_guidance_cards()

        # Select Page if page_name supplied
        if page_name:
            try:
                combo = self.page.locator(
                    '[data-surface$="bizweb_create_post:left_panel"] [role="combobox"][aria-haspopup="listbox"]'
                ).filter(has=self.page.locator('img[alt="Facebook"]')).first
                if combo.is_visible(timeout=5000) and page_name not in combo.inner_text():
                    combo.click()
                    opt = self.page.get_by_role("option", name=page_name, exact=True)
                    if opt.count() > 0:
                        opt.first.click()
                        self.page.wait_for_timeout(1000)
            except Exception as exc:
                print(f"[FACEBOOK_BOT] Business Page switch notice: {exc}")

        # Attach video inside bizweb_create_post:media
        media = self.page.locator('[data-surface$="lib:bizweb_create_post:media"]').first
        if media.count() == 0:
            return None

        try:
            trigger = media.get_by_role("button").nth(0)
            with self.page.expect_file_chooser(timeout=15000) as fc_info:
                trigger.click()
            fc_info.value.set_files(str(video_file))
        except Exception:
            file_in = self.page.locator("input[type='file']").first
            file_in.wait_for(state="attached", timeout=15000)
            file_in.set_input_files(str(video_file))

        # Wait for Reel wizard or 100% upload
        try:
            self.page.locator('[data-surface$="lib:bizweb_create_reel"]').wait_for(timeout=60000)
            self._dismiss_guidance_cards()
            self.page.get_by_text("100%", exact=True).wait_for(state="visible", timeout=180000)
        except Exception:
            self.page.wait_for_timeout(4000)

        # Fill caption & title
        tag_str = " ".join(f"#{t}" for t in hashtags)
        full_text = f"{title}\n\n{caption}\n\n{tag_str}".strip()[:2200] if title and title not in caption else f"{caption}\n\n{tag_str}".strip()[:2200]
        reels_title = self.page.locator('[data-surface$="bizweb_create_reel:left_panel"] input[type="text"]:not([role]):visible').first
        if reels_title.count() > 0 and title:
            try:
                reels_title.fill(title[:100])
            except Exception:
                pass

        editor = self.page.locator('[contenteditable="true"]:visible').first
        if editor.count() > 0:
            editor.click()
            editor.fill(full_text)

        # Advance Reel wizard steps (0 -> 1 -> 2)
        for _ in range(2):
            actions = self.page.locator('[data-surface$="bizweb_create_reel:footer"] [role="button"]:not([aria-label])')
            if actions.count() >= 2:
                btn = actions.nth(1)
                for _ in range(60):
                    if btn.is_enabled():
                        break
                    self.page.wait_for_timeout(1000)
                btn.click()
                self.page.wait_for_timeout(1500)

        # Native schedule if requested
        if schedule_dt is not None:
            try:
                region = self.page.locator('[data-surface$="bizweb_create_reel:left_panel"]')
                modes = region.locator('[role="button"][aria-pressed]').locator('xpath=self::*[not(ancestor::*[@role="grid"])]')
                if modes.count() >= 3:
                    modes.nth(1).click()
                    self.page.wait_for_timeout(800)
                    date_input = region.locator("input[placeholder]:not([role])").first
                    date_input.click()
                    day = region.locator('[role="grid"][aria-labelledby]').get_by_role("button").filter(
                        has_text=re.compile(fr"^{schedule_dt.day}$")
                    ).first
                    if day.count() > 0:
                        day.click()
                    hour = region.locator('[role="spinbutton"][aria-valuemax="23"], [role="spinbutton"][aria-valuemax="12"]').first
                    minute = region.locator('[role="spinbutton"][aria-valuemax="59"]').first
                    if hour.count() > 0 and minute.count() > 0:
                        twelve_hr = hour.get_attribute("aria-valuemax") == "12"
                        val_hr = (schedule_dt.hour % 12 or 12) if twelve_hr else schedule_dt.hour
                        for ctrl, val in ((hour, val_hr), (minute, schedule_dt.minute)):
                            ctrl.click()
                            for d in f"{val:02d}":
                                ctrl.press(d)
                            ctrl.press("Tab")
            except Exception as sched_err:
                print(f"[FACEBOOK_BOT] Business schedule note: {sched_err}")

        # Submit and monitor BusinessComposerStoryCreationMutation
        footer_actions = self.page.locator('[data-surface$="bizweb_create_reel:footer"] [role="button"]:not([aria-label])')
        if footer_actions.count() >= 2:
            submit_btn = footer_actions.nth(1)
        else:
            submit_btn = self.page.locator('[data-surface$="lib:bizweb_create_post:footer"] [role="button"]').last

        gql_ok = False
        try:
            with self.page.expect_response(
                lambda r: "/api/graphql" in r.url
                and parse_qs(r.request.post_data or "").get("fb_api_req_friendly_name")
                == ["BusinessComposerStoryCreationMutation"],
                timeout=90000,
            ) as resp_info:
                submit_btn.click()
            payload = resp_info.value.json()
            if not payload.get("errors"):
                gql_ok = True
        except Exception as exc:
            print(f"[FACEBOOK_BOT] Business GraphQL watch note: {exc}")

        return {
            "status": "success" if gql_ok else "unverified",
            "platform": "facebook",
            "mode": "business_suite",
            "url": self.page.url,
            "schedule_time": schedule_dt.isoformat() if schedule_dt else None,
            "message": "Published via Meta Business Suite." if gql_ok else "Submitted in Meta Business Suite; verify in planner.",
        }

    def _upload_via_home_composer(self, video_file: Path, full_caption: str) -> Dict[str, Any]:
        """Fallback personal profile video upload via Facebook Home Composer (SAU selectors)."""
        print("[FACEBOOK_BOT] Falling back to Facebook Home Video Composer...")
        self.page.goto(self.FB_URL, wait_until="domcontentloaded", timeout=45000)
        self.page.wait_for_timeout(3000)
        file_input = self.page.locator(self.FACEBOOK_MEDIA_INPUT).first
        file_input.wait_for(state="attached", timeout=20000)
        file_input.set_input_files(str(video_file))

        editor = self.page.locator('[role="dialog"][aria-modal="true"] [contenteditable="true"][role="textbox"]:visible').first
        editor.wait_for(state="visible", timeout=30000)
        editor.click()
        editor.fill(full_caption)
        self._human_jitter(1.0, 1.8)

        form = self.page.locator('[role="dialog"][aria-modal="true"] form').first
        publish_btn = form.get_by_role("button").last
        for _ in range(90):
            err_alert = self.page.locator('[role="dialog"] [role="alert"]').first
            if err_alert.count() > 0 and err_alert.is_visible():
                msg = err_alert.inner_text().strip()
                if msg:
                    return {"status": "error", "platform": "facebook", "message": f"Facebook error: {msg}"}
            if publish_btn.is_enabled():
                break
            self.page.wait_for_timeout(1000)

        publish_btn.click()
        success_pattern = re.compile(r"Your post has been published|你的帖子已发布|你的帖子已成功分享", re.I)
        for _ in range(45):
            self.page.wait_for_timeout(1500)
            if self.page.get_by_text(success_pattern).count() > 0:
                return {"status": "success", "platform": "facebook", "url": self.page.url, "message": "Published via Facebook Home composer."}
        return {"status": "unverified", "platform": "facebook", "url": self.page.url, "message": "Home composer Post clicked; check feed."}

    def upload_reel(
        self,
        video_path: str,
        caption: str = "",
        hashtags: Optional[List[str]] = None,
        title: str = "",
        page_name: Optional[str] = None,
        schedule_time: Optional[Union[str, datetime]] = None,
    ) -> Dict[str, Any]:
        """Uploads a video/Reel via Business Suite (if Page/schedule given) or Personal Reels/Home."""
        video_file = Path(video_path).resolve()
        if not video_file.exists():
            return {"status": "error", "platform": "facebook", "message": f"Video file not found: {video_path}"}

        print(f"[FACEBOOK_BOT] 🚀 Starting Reel upload for: {video_file.name}")
        clean_tags = [str(h).strip().lstrip("#") for h in (hashtags or []) if str(h).strip().lstrip("#")]
        tag_str = " ".join(f"#{t}" for t in clean_tags)
        full_caption = f"{caption.strip()}\n\n{tag_str}".strip()[:2200]
        schedule_dt = self._parse_schedule(schedule_time)

        # If Page name or native schedule is requested, try Meta Business Suite first
        if page_name or schedule_dt is not None:
            biz_res = self._upload_via_business_suite(
                video_file, title=title, caption=caption, hashtags=clean_tags, page_name=page_name, schedule_dt=schedule_dt
            )
            if biz_res is not None:
                return biz_res

        # Standard Personal Reels workflow
        self.page.goto(self.REELS_CREATE_URL, wait_until="domcontentloaded", timeout=45000)
        self.page.wait_for_timeout(3500)

        u = (self.page.url or "").lower()
        if any(tok in u for tok in ("/login", "/checkpoint", "/confirmemail", "/two_step_verification", "/recover", "/suspended", "/authentication/")):
            return {
                "status": "error",
                "platform": "facebook",
                "message": "Facebook session expired or verification/checkpoint required. Re-connect Facebook via dashboard.",
            }

        try:
            file_input = self.page.locator("input[type='file']").first
            file_input.wait_for(state="attached", timeout=18000)
            file_input.set_input_files(str(video_file))
            self._human_jitter(2.5, 4.0)
        except Exception:
            # Automatic fallback to SAU's Personal Home Composer if /reels/create is unavailable
            return self._upload_via_home_composer(video_file, full_caption)

        for _ in range(2):
            try:
                next_btn = self.page.locator("div[role='button']:has-text('Next'), button:has-text('Next')").first
                if next_btn.is_visible(timeout=4000):
                    next_btn.click()
                    self._human_jitter(1.5, 2.5)
            except Exception:
                break

        if full_caption:
            try:
                cap_box = self.page.locator(
                    "div[aria-label*='Describe'], div[contenteditable='true'][role='textbox'], textarea"
                ).first
                if cap_box.is_visible(timeout=8000):
                    cap_box.click()
                    try:
                        cap_box.fill(full_caption)
                    except Exception:
                        self.page.keyboard.type(full_caption, delay=12)
                    self._human_jitter(1.0, 1.8)
            except Exception as cap_err:
                print(f"[FACEBOOK_BOT] Caption notice: {cap_err}")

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
            for _ in range(25):
                self.page.wait_for_timeout(3000)
                cur_u = (self.page.url or "").lower()
                try:
                    txt = (self.page.locator("body").inner_text() or "").lower()
                except Exception:
                    txt = ""
                if "/reels/create" not in cur_u or any(
                    k in txt for k in ("your reel is being processed", "reel shared", "your post is now published", "shared your reel")
                ):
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
