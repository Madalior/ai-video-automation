"""
YouTube Studio Playwright Automation Driver
===========================================
Automates video and Short uploads directly to YouTube Creator Studio
using saved Chrome/Patchright browser profiles. Patterns & 2026 Studio
selectors adapted from dreammis/social-auto-upload (tag insertion,
hashtag autocomplete dismissal, strict upload-complete wait, scheduling).
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from playwright.sync_api import Page


class YouTubeStudioUploader:
    """Automates uploading & scheduling to YouTube Creator Studio via Playwright."""

    STUDIO_URL = "https://studio.youtube.com/?approve_browser_access=true"
    UPLOAD_URL = "https://www.youtube.com/upload"
    STUDIO_UPLOAD_URL = "https://studio.youtube.com/?d=ud"
    VISIBILITY = {"public": "PUBLIC", "unlisted": "UNLISTED", "private": "PRIVATE"}

    def __init__(self, page: Page):
        self.page = page

    def is_logged_in(self) -> bool:
        """Checks if the current session is authenticated into YouTube Studio."""
        try:
            self.page.goto(self.STUDIO_URL, wait_until="domcontentloaded", timeout=25000)
            self.page.wait_for_timeout(3000)
            current_url = (self.page.url or "").lower()
            if "accounts.google.com" in current_url or "/signin" in current_url:
                return False
            return (
                "/channel/" in current_url
                or self.page.locator("#create-icon").count() > 0
                or self.page.locator("ytcp-button#create-icon").count() > 0
                or "studio.youtube.com" in current_url
            )
        except Exception as e:
            print(f"[YOUTUBE_BOT] Login check error: {e}")
            return False

    def _dismiss_autocomplete(self) -> None:
        """Closes #hashtag / @mention dropdowns that block Next/Publish buttons."""
        try:
            self.page.evaluate(
                "() => { const a = document.activeElement; if (a && a.blur) a.blur(); }"
            )
        except Exception:
            pass
        try:
            dropdown = self.page.locator("tp-yt-iron-dropdown:visible")
            if dropdown.count() > 0:
                self.page.keyboard.press("Escape")
                self.page.wait_for_timeout(200)
        except Exception:
            pass

    def _fill_editable(self, selector: str, text: str) -> None:
        """Fills a YouTube Studio contenteditable box cleanly via fill() then dismisses autocomplete."""
        box = self.page.locator(selector).first
        box.wait_for(state="visible", timeout=30000)
        box.click()
        self.page.keyboard.press("Control+A")
        self.page.keyboard.press("Delete")
        try:
            box.fill(text)
        except Exception:
            box.type(text, delay=6)
        self.page.wait_for_timeout(350)
        self._dismiss_autocomplete()

    def _click_if_present(self, selector: str, timeout: int = 4000) -> bool:
        try:
            el = self.page.locator(selector).first
            el.wait_for(state="visible", timeout=timeout)
            el.click()
            return True
        except Exception:
            return False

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

    def _apply_schedule(self, dt: datetime) -> bool:
        """Selects YouTube Studio Schedule visibility option and fills date + time."""
        try:
            sched_radio = self.page.locator(
                "#schedule-radio-button, tp-yt-paper-radio-button[name='SCHEDULE']"
            ).first
            sched_radio.wait_for(state="visible", timeout=8000)
            sched_radio.scroll_into_view_if_needed()
            sched_radio.click(force=True)
            self.page.wait_for_timeout(1000)

            date_trigger = self.page.locator(
                "#datepicker-trigger, ytcp-date-picker #trigger, ytcp-text-dropdown-trigger"
            ).first
            if date_trigger.is_visible(timeout=4000):
                date_trigger.click()
                self.page.wait_for_timeout(600)
                date_input = self.page.locator(
                    "ytcp-date-picker input, tp-yt-iron-input input[aria-label*='date'], input[placeholder*='Date']"
                ).first
                if date_input.is_visible(timeout=3000):
                    date_input.click()
                    self.page.keyboard.press("Control+A")
                    self.page.keyboard.type(dt.strftime("%b %d, %Y"), delay=10)
                    self.page.keyboard.press("Enter")
                    self.page.wait_for_timeout(600)

            time_input = self.page.locator(
                "ytcp-time-of-day-picker input, input[aria-label*='Time']"
            ).first
            if time_input.is_visible(timeout=4000):
                time_input.click()
                self.page.keyboard.press("Control+A")
                self.page.keyboard.type(dt.strftime("%H:%M"), delay=10)
                self.page.keyboard.press("Enter")
                self.page.wait_for_timeout(600)
            print(f"[YOUTUBE_BOT] ⏰ Schedule configured for {dt.strftime('%Y-%m-%d %H:%M')}")
            return True
        except Exception as exc:
            print(f"[YOUTUBE_BOT] ⚠️ Schedule picker fallback to public visibility: {exc}")
            return False

    def _wait_upload_complete(self, max_polls: int = 300) -> bool:
        """Waits until browser upload finishes before Publish (prevents mid-transfer aborts)."""
        last = ""
        for _ in range(max_polls):
            status_text = ""
            for sel in (".progress-label", "span.progress-label", "ytcp-video-upload-progress", "[class*='progress-label']"):
                loc = self.page.locator(sel).first
                try:
                    if loc.count() > 0:
                        status_text = loc.inner_text().strip()
                        if status_text:
                            break
                except Exception:
                    pass

            dialog_text = ""
            try:
                dialog_text = self.page.locator("ytcp-uploads-dialog, [role='dialog']").first.inner_text()
            except Exception:
                pass

            combined = f"{status_text} {dialog_text}"
            if any(
                term in combined
                for term in (
                    "Upload complete",
                    "Processing",
                    "Checks complete",
                    "Checks finished",
                    "Finished processing",
                    "上传完成",
                    "处理",
                    "检查",
                )
            ):
                print(f"[YOUTUBE_BOT] ✅ Upload transmission complete: '{status_text or 'Upload complete'}'")
                return True

            if status_text and status_text != last:
                print(f"[YOUTUBE_BOT] ⏳ Upload progress: {status_text[:50]}")
                last = status_text

            self.page.wait_for_timeout(2000)

        print("[YOUTUBE_BOT] ⚠️ Timed out waiting for upload completion text; attempting Publish.")
        return False

    def upload_short(
        self,
        video_path: str,
        title: str,
        caption: str = "",
        hashtags: Optional[List[str]] = None,
        privacy: str = "public",
        wait_for_processing: bool = False,
        thumbnail_path: Optional[str] = None,
        schedule_time: Optional[Union[str, datetime]] = None,
    ) -> Dict[str, Any]:
        """Uploads a video or Short to YouTube Studio via authenticated browser session."""
        video_file = Path(video_path).resolve()
        if not video_file.exists():
            return {"status": "error", "platform": "youtube", "message": f"Video file not found: {video_path}"}

        print(f"[YOUTUBE_BOT] 🚀 Starting upload for: {video_file.name}")
        raw_tags = [str(h).strip().lstrip("#") for h in (hashtags or []) if str(h).strip().lstrip("#")]
        tag_str = " ".join(f"#{t}" for t in raw_tags)

        final_title = title.strip()
        if "#shorts" not in final_title.lower() and "#short" not in final_title.lower():
            if len(final_title) <= 92:
                final_title = f"{final_title} #shorts"
        final_title = final_title[:100]

        full_description = f"{caption.strip()}\n\n{tag_str}".strip()[:4900]
        parsed_sched = self._parse_schedule(schedule_time)

        # Navigate directly to Upload interface (with redirect wait)
        self.page.goto(self.STUDIO_UPLOAD_URL, wait_until="domcontentloaded", timeout=45000)
        for _ in range(5):
            if "studio.youtube.com" in (self.page.url or "") and "accounts.google.com" not in (self.page.url or ""):
                break
            self.page.wait_for_timeout(2000)

        skip_btn = self.page.locator("a:has-text('Skip to YouTube Studio')").first
        if skip_btn.is_visible():
            skip_btn.click()
            self.page.wait_for_timeout(3500)

        if "accounts.google.com" in (self.page.url or ""):
            acct_btn = self.page.locator("[data-identifier], [data-email], div[role='link']:has-text('@gmail.com')").first
            if acct_btn.is_visible():
                try:
                    acct_btn.click()
                    self.page.wait_for_timeout(5000)
                except Exception:
                    pass

        if "accounts.google.com" in (self.page.url or "") or "/signin" in (self.page.url or "").lower():
            return {
                "status": "error",
                "platform": "youtube",
                "message": "Session expired or not logged in. Run Connect YouTube first.",
            }

        # Dismiss overlays & previous drafts
        for dismiss_sel in ("#dismiss-button", "ytcp-button:has-text('Dismiss')", "ytcp-button:has-text('Got it')"):
            self._click_if_present(dismiss_sel, timeout=1000)

        cancel_btn = self.page.locator(
            "button:has-text('Cancel upload'), ytcp-button:has-text('Cancel upload'), [aria-label*='Cancel upload']"
        ).first
        if cancel_btn.is_visible():
            try:
                cancel_btn.click(force=True)
                self.page.wait_for_timeout(1500)
                confirm_btn = self.page.locator("ytcp-button:has-text('Cancel upload'), button:has-text('Cancel upload')").first
                if confirm_btn.is_visible():
                    confirm_btn.click(force=True)
                    self.page.wait_for_timeout(2500)
            except Exception:
                pass

        file_input = self.page.locator("input[type='file']").first
        for _ in range(15):
            if file_input.count() > 0:
                break
            btn = self.page.locator(
                "#upload-button, [aria-label*='Upload'], ytcp-button#upload-button, "
                "ytcp-button:has-text('Upload videos'), button:has-text('Upload videos'), "
                "ytcp-button:has-text('Create'), button:has-text('Create')"
            ).first
            try:
                if btn.is_visible():
                    btn.click(force=True)
                    self.page.wait_for_timeout(2000)
            except Exception:
                pass
            self.page.wait_for_timeout(1000)

        print(f"[YOUTUBE_BOT] Uploading binary ({video_file.stat().st_size / (1024 * 1024):.1f} MB)...")
        file_input = self.page.locator("input[type='file']").first
        file_input.wait_for(state="attached", timeout=45000)
        file_input.set_input_files(str(video_file))

        # Wait for Details dialog (#title-textarea)
        self.page.locator("#title-textarea, #textbox[aria-label*='title']").first.wait_for(state="visible", timeout=60000)
        self.page.wait_for_timeout(1200)

        # Fill Title & Description (SAU autocomplete-safe fill)
        print("[YOUTUBE_BOT] Filling Title & Description...")
        self._fill_editable(
            "#title-textarea #textbox, ytcp-mention-textbox#title-textarea #textbox, #textbox[aria-label*='title']",
            final_title,
        )
        if full_description:
            self._fill_editable(
                "#description-textarea #textbox, ytcp-mention-textbox#description-textarea #textbox, #textbox[aria-label*='description']",
                full_description,
            )

        # Optional Thumbnail upload
        if thumbnail_path and Path(thumbnail_path).is_file():
            try:
                thumb_input = self.page.locator(
                    "#file-loader input[type='file'], ytcp-thumbnail-uploader input[type='file']"
                ).first
                thumb_input.wait_for(state="attached", timeout=15000)
                thumb_input.set_input_files(str(Path(thumbnail_path).resolve()))
                self.page.wait_for_timeout(1500)
                print("[YOUTUBE_BOT] 🖼️ Thumbnail attached.")
            except Exception as exc:
                print(f"[YOUTUBE_BOT] Thumbnail skipped: {exc}")

        # Audience: Not made for kids
        if not self._click_if_present("tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']", timeout=8000):
            not_fk = self.page.locator("tp-yt-paper-radio-button").filter(has_text="not made for kids").first
            try:
                not_fk.scroll_into_view_if_needed(timeout=4000)
                not_fk.click(force=True)
            except Exception:
                pass

        # Studio SEO Tags (under "Show more" #toggle-button — from SAU)
        if raw_tags:
            try:
                if self._click_if_present("#toggle-button", timeout=5000):
                    self.page.wait_for_timeout(700)
                    tag_input = self.page.locator(
                        "#tags-container #text-input, ytcp-form-input-container#tags-container input"
                    ).first
                    if tag_input.is_visible(timeout=4000):
                        tag_input.scroll_into_view_if_needed()
                        tag_input.click()
                        tag_input.type(",".join(raw_tags)[:480] + ",", delay=4)
                        self.page.wait_for_timeout(400)
            except Exception as exc:
                print(f"[YOUTUBE_BOT] Tags skipped: {exc}")

        # Grab preview link before advancing
        video_url = ""
        try:
            url_elem = self.page.locator("a.ytcp-video-info, .video-url-fadeable a, a[href*='youtu.be']").first
            if url_elem.is_visible():
                video_url = url_elem.get_attribute("href") or url_elem.inner_text().strip()
        except Exception:
            pass

        # Advance wizard steps to Visibility
        priv_upper = self.VISIBILITY.get(privacy.strip().lower(), "PUBLIC")
        for step_idx in range(5):
            self.page.wait_for_timeout(900)
            done_btn = self.page.locator("#done-button:not([hidden]), ytcp-button#done-button:not([hidden])").first
            vis_radio = self.page.locator(f"tp-yt-paper-radio-button[name='{priv_upper}']").first
            if (done_btn.count() > 0 and done_btn.is_visible()) or (vis_radio.count() > 0 and vis_radio.is_visible()):
                break

            monetization_off = self.page.locator("tp-yt-paper-radio-button[name='OFF'], [name='OFF']").first
            if monetization_off.count() > 0 and monetization_off.is_visible():
                try:
                    monetization_off.click(force=True)
                    self.page.wait_for_timeout(400)
                    save_mon = self.page.locator("ytcp-button:has-text('Save'), #save-button").first
                    if save_mon.is_visible():
                        save_mon.click(force=True)
                except Exception:
                    pass

            next_button = self.page.locator(
                "#next-button:not([hidden]), ytcp-button#next-button:not([hidden]), "
                "ytcp-button:has-text('Next'), button:has-text('Next')"
            ).first
            if next_button.count() == 0 or not next_button.is_visible():
                break
            for _ in range(15):
                is_disabled = (
                    next_button.get_attribute("aria-disabled") == "true"
                    or next_button.get_attribute("disabled") is not None
                )
                if not is_disabled:
                    break
                self.page.wait_for_timeout(800)
            next_button.scroll_into_view_if_needed()
            next_button.click(force=True)
            self.page.wait_for_timeout(1500)

        # Visibility / Schedule selection
        scheduled_ok = False
        if parsed_sched is not None:
            scheduled_ok = self._apply_schedule(parsed_sched)

        if not scheduled_ok:
            vis_radio = self.page.locator(f"tp-yt-paper-radio-button[name='{priv_upper}'], [name='{priv_upper}']").first
            if not vis_radio.is_visible():
                vis_radio = self.page.locator("tp-yt-paper-radio-button").filter(has_text=priv_upper.capitalize()).first
            if vis_radio.is_visible():
                vis_radio.scroll_into_view_if_needed()
                vis_radio.click(force=True)
                self.page.wait_for_timeout(800)

        # Mandatory: wait for upload transmission to reach 100% before Publish
        self._wait_upload_complete(max_polls=450 if wait_for_processing else 300)

        # Click Publish / Schedule
        print("[YOUTUBE_BOT] Clicking Publish / Schedule...")
        done_button = self.page.locator(
            "#done-button:not([hidden]), ytcp-button#done-button:not([hidden]), #done-button, "
            "ytcp-button:has-text('Publish'), button:has-text('Publish'), "
            "ytcp-button:has-text('Schedule'), button:has-text('Schedule')"
        ).first
        done_button.wait_for(state="attached", timeout=25000)
        for _ in range(25):
            if done_button.is_visible():
                is_disabled = (
                    done_button.get_attribute("aria-disabled") == "true"
                    or done_button.get_attribute("disabled") is not None
                )
                if not is_disabled:
                    break
            self.page.wait_for_timeout(1000)

        done_button.scroll_into_view_if_needed()
        done_button.click(force=True)
        self.page.wait_for_timeout(6000)

        try:
            out_dir = Path(__file__).resolve().parent.parent.parent.parent / "output"
            out_dir.mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(out_dir / "yt_published_confirmation.png"))
        except Exception:
            pass

        if not video_url:
            for url_sel in (
                "a.ytcp-video-info",
                "a#share-url",
                ".video-url-fadeable a",
                "a[href*='youtu.be']",
                "a[href*='youtube.com/watch']",
            ):
                try:
                    share_el = self.page.locator(url_sel).first
                    if share_el.is_visible():
                        video_url = share_el.get_attribute("href") or share_el.inner_text().strip()
                        if video_url:
                            break
                except Exception:
                    pass

        self._click_if_present("#close-button, ytcp-button#close-button, ytcp-button:has-text('Close'), button:has-text('Close')", timeout=4000)

        print(f"[YOUTUBE_BOT] ✅ Published cleanly: {video_url or 'YouTube Studio confirmed'}")
        return {
            "status": "success",
            "platform": "youtube",
            "url": video_url,
            "title": final_title,
            "privacy": "scheduled" if scheduled_ok else privacy,
            "schedule_time": parsed_sched.isoformat() if scheduled_ok and parsed_sched else None,
        }
