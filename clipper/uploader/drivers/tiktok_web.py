"""
TikTok Studio Playwright Automation Driver
==========================================
Automates video uploads & scheduling to TikTok Studio
(https://www.tiktok.com/tiktokstudio/upload?lang=en) using saved profiles.
Updated with 2026 selectors, DraftEditor hashtag binding, thumbnail cover
support, native schedule picker, and post ID capture from dreammis/social-auto-upload.
"""

import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from playwright.sync_api import Page


class TikTokWebUploader:
    """Automates uploading & scheduling to TikTok Studio via Playwright."""

    UPLOAD_URL = "https://www.tiktok.com/tiktokstudio/upload?lang=en"

    def __init__(self, page: Page):
        self.page = page

    @staticmethod
    def _parse_schedule(schedule_time: Optional[Union[str, datetime]]) -> Optional[datetime]:
        if not schedule_time:
            return None
        if isinstance(schedule_time, datetime):
            return schedule_time
        raw = str(schedule_time).strip().replace("Z", "")
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                return datetime.strptime(raw[:19], fmt)
            except ValueError:
                continue
        return datetime.fromisoformat(raw)

    def _get_base_locator(self):
        if self.page.locator('iframe[data-tt="Upload_index_iframe"], iframe[src*="upload"]').count() > 0:
            return self.page.frame_locator('iframe[data-tt="Upload_index_iframe"], iframe[src*="upload"]').first
        return self.page

    def is_logged_in(self) -> bool:
        """Checks if current session is authenticated into TikTok Studio."""
        try:
            self.page.goto(self.UPLOAD_URL, wait_until="domcontentloaded", timeout=25000)
            self.page.wait_for_timeout(3000)
            u = (self.page.url or "").lower()
            if any(tok in u for tok in ("/login", "captcha", "verify", "passport")):
                return False
            return (
                self.page.locator("input[type='file']").count() > 0
                or self.page.locator('iframe[data-tt="Upload_index_iframe"], iframe[src*="upload"]').count() > 0
                or "tiktokstudio" in u
                or "creator-center" in u
            )
        except Exception as e:
            print(f"[TIKTOK_BOT] Login check error: {e}")
            return False

    def _fill_caption_and_hashtags(self, base, caption: str, tags: List[str]) -> None:
        """Uses TikTok's DraftEditor + Space/Backspace trick from SAU so #hashtags bind."""
        editor = base.locator(
            'div.public-DraftEditor-content, .notranslate[contenteditable="true"], [contenteditable="true"]'
        ).first
        editor.wait_for(state="visible", timeout=35000)
        editor.click()
        self.page.keyboard.press("End")
        self.page.keyboard.press("Control+A")
        self.page.keyboard.press("Delete")
        self.page.wait_for_timeout(400)

        if caption.strip():
            self.page.keyboard.insert_text(caption.strip()[:1600])
            self.page.keyboard.press("Enter")
            self.page.wait_for_timeout(400)

        for tag in tags[:10]:
            clean = tag.strip().lstrip("#")
            if not clean:
                continue
            self.page.keyboard.press("End")
            self.page.keyboard.insert_text(f"#{clean} ")
            self.page.keyboard.press("Space")
            self.page.wait_for_timeout(450)
            self.page.keyboard.press("Backspace")
            self.page.keyboard.press("End")

    def _set_schedule_time(self, base, publish_dt: datetime) -> None:
        """Sets TikTok Studio native schedule date + 5-min rounded time picker (SAU logic)."""
        sched_el = base.get_by_label("Schedule")
        sched_el.wait_for(state="visible", timeout=10000)
        sched_el.click(force=True)
        allow_btn = base.locator("div.TUXButton-content >> text=Allow")
        if allow_btn.count() > 0:
            allow_btn.first.click()

        picker = base.locator("div.scheduled-picker")
        picker.locator("div.TUXInputBox").nth(1).click()
        cal_month = base.locator("div.calendar-wrapper span.month-title").inner_text().strip()
        n_cal_month = datetime.strptime(cal_month, "%B").month
        if n_cal_month != publish_dt.month:
            arrow_idx = -1 if n_cal_month < publish_dt.month else 0
            base.locator("div.calendar-wrapper span.arrow").nth(arrow_idx).click()

        valid_days = base.locator("div.calendar-wrapper span.day.valid")
        for i in range(valid_days.count()):
            day_el = valid_days.nth(i)
            if day_el.inner_text().strip() == str(publish_dt.day):
                day_el.click()
                break

        picker.locator("div.TUXInputBox").nth(0).click()
        hour_str = publish_dt.strftime("%H")
        minute_str = f"{int(publish_dt.minute / 5) * 5:02d}"
        self.page.wait_for_timeout(600)
        base.locator(f"span.tiktok-timepicker-left:has-text('{hour_str}')").first.click()
        self.page.wait_for_timeout(600)
        base.locator(f"span.tiktok-timepicker-right:has-text('{minute_str}')").first.click()
        print(f"[TIKTOK_BOT] ⏰ Schedule configured for {publish_dt.strftime('%Y-%m-%d %H:%M')}")

    def _wait_upload_ready(self, base, video_file: Path, max_polls: int = 120) -> None:
        """Waits until Post button is enabled; retries if TikTok Studio shows 'Select file' error."""
        post_btn = base.locator(
            'div.button-group > button >> text=Post, button[data-e2e="post_video_button"], div.button-group button'
        ).first
        for _ in range(max_polls):
            try:
                if post_btn.count() > 0 and post_btn.get_attribute("disabled") is None and post_btn.get_attribute("aria-disabled") != "true":
                    return
                retry_btn = base.locator('button[aria-label="Select file"]')
                if retry_btn.count() > 0 and retry_btn.first.is_visible():
                    print("[TIKTOK_BOT] Retrying video upload after transient error...")
                    with self.page.expect_file_chooser(timeout=10000) as fc_info:
                        retry_btn.first.click()
                    fc_info.value.set_files(str(video_file))
            except Exception:
                pass
            self.page.wait_for_timeout(2000)

    def upload_video(
        self,
        video_path: str,
        caption: str = "",
        hashtags: Optional[List[str]] = None,
        thumbnail_path: Optional[str] = None,
        schedule_time: Optional[Union[str, datetime]] = None,
    ) -> Dict[str, Any]:
        """Uploads a video to TikTok Studio cleanly."""
        video_file = Path(video_path).resolve()
        if not video_file.exists():
            return {"status": "error", "platform": "tiktok", "message": f"Video file not found: {video_path}"}

        print(f"[TIKTOK_BOT] 🚀 Starting upload for: {video_file.name}")
        clean_tags = [str(h).strip().lstrip("#") for h in (hashtags or []) if str(h).strip().lstrip("#")]
        sched_dt = self._parse_schedule(schedule_time)

        try:
            self.page.goto(self.UPLOAD_URL, wait_until="domcontentloaded", timeout=15000)
            self.page.wait_for_timeout(2500)
        except Exception as e:
            err_str = str(e)
            if any(tok in err_str for tok in ("ERR_CONNECTION_TIMED_OUT", "ERR_NAME_NOT_RESOLVED", "Timeout")):
                return {
                    "status": "skipped",
                    "platform": "tiktok",
                    "message": "TikTok unreachable without proxy (regional network block).",
                }
            raise

        u = (self.page.url or "").lower()
        if any(tok in u for tok in ("/login", "captcha", "verify", "passport")):
            return {
                "status": "error",
                "platform": "tiktok",
                "message": "TikTok session expired or verification required. Re-connect TikTok via dashboard.",
            }

        try:
            self.page.wait_for_selector(
                'iframe[data-tt="Upload_index_iframe"], div.upload-container, input[type="file"]',
                timeout=15000,
            )
        except Exception:
            pass

        base = self._get_base_locator()

        # Attach MP4 via Select video file_chooser (SAU 2026 Studio pattern) or direct input[type=file]
        upload_btn = base.locator('button:has-text("Select video"):visible').first
        if upload_btn.count() > 0:
            try:
                with self.page.expect_file_chooser(timeout=15000) as fc_info:
                    upload_btn.click()
                fc_info.value.set_files(str(video_file))
            except Exception:
                file_in = base.locator("input[type='file']").first
                file_in.wait_for(state="attached", timeout=20000)
                file_in.set_input_files(str(video_file))
        else:
            file_in = base.locator("input[type='file']").first
            file_in.wait_for(state="attached", timeout=25000)
            file_in.set_input_files(str(video_file))

        try:
            self._fill_caption_and_hashtags(base, caption, clean_tags)
        except Exception as exc:
            print(f"[TIKTOK_BOT] Caption notice: {exc}")

        self._wait_upload_ready(base, video_file)

        if thumbnail_path and Path(thumbnail_path).is_file():
            try:
                base.locator(".cover-container").click()
                base.locator(".cover-edit-container >> text=Upload cover").click()
                with self.page.expect_file_chooser(timeout=10000) as fc_info:
                    base.locator(".upload-image-upload-area").click()
                fc_info.value.set_files(str(Path(thumbnail_path).resolve()))
                base.locator("div.cover-edit-panel:not(.hide-panel)").get_by_role("button", name="Confirm").click()
                self.page.wait_for_timeout(2000)
            except Exception as exc:
                print(f"[TIKTOK_BOT] Cover skipped: {exc}")

        if sched_dt is not None:
            try:
                self._set_schedule_time(base, sched_dt)
            except Exception as exc:
                print(f"[TIKTOK_BOT] Schedule fallback to immediate Post: {exc}")

        # Click Post and capture content URL/ID
        post_btn = base.locator(
            'div.button-group button, button[data-e2e="post_video_button"], button:has-text("Post")'
        ).first
        post_btn.wait_for(state="visible", timeout=20000)
        self.page.wait_for_timeout(1500)
        post_btn.click()

        confirmed = False
        video_id = None
        for _ in range(25):
            self.page.wait_for_timeout(2500)
            cur_u = (self.page.url or "").lower()
            if "/tiktokstudio/content" in cur_u:
                confirmed = True
                try:
                    link = base.locator(
                        'div[data-tt="components_PostTable_Container"] div[data-tt="components_PostInfoCell_Container"] a'
                    ).first
                    if link.count() > 0:
                        href = link.get_attribute("href") or ""
                        m = re.search(r"video/(\d+)", href)
                        if m:
                            video_id = m.group(1)
                except Exception:
                    pass
                break
            try:
                txt = (base.locator("body").inner_text() or "").lower()
                if any(k in txt for k in ("your video has been uploaded", "manage your posts", "video uploaded", "post another video")):
                    confirmed = True
                    break
            except Exception:
                pass

        return {
            "status": "success" if confirmed else "unverified",
            "platform": "tiktok",
            "video_id": video_id,
            "url": f"https://www.tiktok.com/@/video/{video_id}" if video_id else self.page.url,
            "caption": caption,
        }
