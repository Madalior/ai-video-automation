"""
Going Merry — Local PC Google Drive Queue & Batch Upload/Schedule Helper
========================================================================
Run on your Windows PC whenever you're free to:
  1. Authorize Google Drive once (`--auth`)
  2. Inspect waiting clips & generated metadata per channel (`--list`)
  3. Pull queued videos + metadata.json locally (`--pull`) so you or
     Antigravity Browser can review/schedule them
  4. Batch-upload waiting clips using your saved PC Chrome/Edge sessions
     on Home WiFi (`--upload`), then move Drive items to GoingMerry_Done.
"""

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from dotenv import load_dotenv

load_dotenv(ROOT_DIR / ".env", override=False)

from clipper.core.drive_vault import (
    authorize_drive_interactive,
    download_queued_item,
    list_queued_items,
    mark_queued_item_done,
)
from clipper.core.telegram_notifier import notify_operator

PC_PULL_ROOT = ROOT_DIR / "temp" / "pc_schedule_queue"


def cmd_auth() -> None:
    tok = authorize_drive_interactive()
    print(f"[DRIVE] ✅ Authorized! Saved token to {tok}")
    print("[DRIVE] Sync this file to AWS (/app/youtube_tokens/gdrive_token.json) so cloud renders auto-upload to Drive.")


def sync_local_status_to_hub(account_id: str, hub_url: str = "") -> bool:
    """
    Syncs safe PC login status + @handles (NO cookies or secrets) to the live AWS dashboard
    so https://app.sarkaricalc.me shows accounts connected on PC as Connected.
    """
    from clipper.uploader.platform_auth_manager import PlatformAuthManager

    hub = (hub_url or os.getenv("GOING_MERRY_HUB_URL") or "https://app.sarkaricalc.me").rstrip("/")
    token = os.getenv("CLUSTER_SECRET_TOKEN", "going_merry_gpu_secret_2026")
    raw_status = PlatformAuthManager().get_account_platform_status(account_id)

    payload_plats = {}
    for plat in ("youtube", "instagram", "facebook", "tiktok"):
        st = raw_status.get(plat) or {}
        if st.get("connected"):
            payload_plats[plat] = {
                "connected": True,
                "handle": st.get("handle") or "",
                "channel_title": st.get("channel_title") or "",
            }

    if not payload_plats:
        print(f"[SYNC] No connected local platforms found for '{account_id}' to sync.")
        return False

    body = json.dumps({"account_id": account_id, "platforms": payload_plats}).encode("utf-8")
    req = urllib.request.Request(
        f"{hub}/api/pc/sync-platform-status",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Cluster-Token": token,
            "User-Agent": "GoingMerry-PCSync/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        if res.get("success"):
            print(f"[SYNC] ✅ Dashboard updated ({hub}) -> {', '.join(res.get('synced') or [])}")
            return True
        print(f"[SYNC] ⚠️ Hub returned error: {res}")
        return False
    except Exception as exc:
        print(f"[SYNC] ⚠️ Could not reach AWS dashboard ({hub}): {exc}")
        return False


def cmd_connect(account_id: str, platforms: str = "youtube", hub_url: str = "") -> None:
    from clipper.uploader.browser_engine import BrowserEngine

    acc_id = account_id.strip() or "acc_test_demo"
    raw = platforms.strip().lower() or "youtube"
    if raw == "all":
        plat_list = ["youtube", "instagram", "facebook", "tiktok"]
    else:
        plat_list = [p.strip() for p in raw.split(",") if p.strip()]

    engine = BrowserEngine()
    for plat in plat_list:
        ok = engine.interactive_login(account_id=acc_id, platform=plat, auto_detect=True)
        print(f"[CONNECT] {plat.title()} ({acc_id}): {'✅ saved' if ok else '⚠️ closed before confirmation'}")

    sync_local_status_to_hub(acc_id, hub_url=hub_url)


def cmd_list(account_id: str | None = None) -> None:
    items = list_queued_items(account_id=account_id)
    if not items:
        print("[DRIVE] Queue is empty (no waiting videos).")
        return
    print(f"\n=== WAITING CLIPS IN QUEUE ({len(items)}) ===")
    for idx, it in enumerate(items, 1):
        meta = it.get("metadata") or {}
        acct = meta.get("target_account") or {}
        handles = acct.get("handles") or {}
        yt = meta.get("youtube") or {}
        print(f"\n[{idx}] {it['video_name']} ({it['source']})")
        print(f"    Account ID : {acct.get('account_id', '?')} ({acct.get('channel_name', '')})")
        print(f"    Channels   : YT={handles.get('youtube', '')} | IG={handles.get('instagram', '')} | FB={handles.get('facebook', '')}")
        print(f"    YT Title   : {yt.get('title', '')}")
        print(f"    Tags       : {', '.join(yt.get('tags') or [])}")
        if it.get("folder_url"):
            print(f"    Drive URL  : {it['folder_url']}")


def cmd_pull(account_id: str | None = None) -> None:
    items = list_queued_items(account_id=account_id)
    if not items:
        print("[DRIVE] Nothing to pull.")
        return
    for idx, it in enumerate(items, 1):
        acct = (it.get("metadata") or {}).get("target_account") or {}
        acc_folder = acct.get("account_id") or "default"
        dest = PC_PULL_ROOT / acc_folder
        mp4 = download_queued_item(it, dest)
        print(f"[{idx}/{len(items)}] Pulled -> {mp4}")
        print(f"         Copy-paste sheet -> {mp4.parent / 'COPY_PASTE.txt'}")


def cmd_done(account_id: str | None = None, delete_drive_video: bool = False) -> None:
    items = list_queued_items(account_id=account_id)
    if not items:
        print("[DRIVE] Queue is already empty.")
        return
    for idx, it in enumerate(items, 1):
        mark_queued_item_done(it, delete_video=delete_drive_video)
        print(f"[{idx}/{len(items)}] Archived to GoingMerry_Done -> {it['folder_name']}")


def cmd_upload(
    account_id: str | None = None,
    platforms: str = "",
    visible: bool = True,
    delete_drive_video: bool = False,
    schedule_time: str = "",
    privacy: str = "public",
    fb_page: str = "",
) -> None:
    from clipper.uploader.uploader_manager import LocalUploaderManager

    items = list_queued_items(account_id=account_id)
    if not items:
        print("[DRIVE] Nothing waiting in queue.")
        return

    uploader = LocalUploaderManager()
    for idx, it in enumerate(items, 1):
        meta = it.get("metadata") or {}
        acct = meta.get("target_account") or {}
        acc_id = str(acct.get("account_id") or account_id or "default")
        target_plats = platforms or str(acct.get("schedule_platforms") or "all")
        dest = PC_PULL_ROOT / acc_id
        mp4_path = download_queued_item(it, dest)

        yt = meta.get("youtube") or {}
        ig = meta.get("instagram") or {}
        title = yt.get("title") or mp4_path.stem
        caption = yt.get("description") or ig.get("caption") or title
        tags = yt.get("tags") or ig.get("hashtags") or []

        print(f"\n[{idx}/{len(items)}] Uploading '{title}' for [{acc_id}] -> {target_plats}")
        res = uploader.publish_clip(
            video_path=str(mp4_path),
            title=title,
            caption=caption,
            hashtags=tags,
            target_platform=target_plats,
            account_id=acc_id,
            schedule_time=schedule_time or None,
            headless=not visible,
            platform_metadata=meta,
            privacy=privacy,
            page_name=fb_page or None,
        )
        plat_map = res.get("platforms") or {}
        ok_urls = []
        for p_name, p_res in plat_map.items():
            if isinstance(p_res, dict) and p_res.get("status") in ("success", "uploaded"):
                ok_urls.append(f"{p_name.upper()}: {p_res.get('url') or 'uploaded'}")

        if ok_urls:
            mark_queued_item_done(it, delete_video=delete_drive_video)
            summary = " | ".join(ok_urls)
            print(f"[DONE] Moved to GoingMerry_Done -> {summary}")
            notify_operator(f"✅ <b>Scheduled/Uploaded on PC</b>\n🎬 {title}\n👤 <code>{acc_id}</code>\n🔗 {summary}")
        else:
            print(f"[WARN] No platform reported success; keeping item in queue: {json.dumps(plat_map, default=str)[:300]}")


def main():
    p = argparse.ArgumentParser(description="Going Merry PC Google Drive Queue Helper")
    p.add_argument("--auth", action="store_true", help="Authorize Google Drive access once")
    p.add_argument("--connect", default="", help="Open clean Chrome to connect account (e.g. youtube, instagram, facebook, tiktok, all)")
    p.add_argument("--sync-dashboard", action="store_true", help="Sync PC connected account status & handles to AWS dashboard")
    p.add_argument("--hub", default="", help="Dashboard URL override (default: https://app.sarkaricalc.me)")
    p.add_argument("--list", action="store_true", help="List waiting videos + metadata in Drive queue")
    p.add_argument("--pull", action="store_true", help="Download waiting clips + COPY_PASTE.txt to temp/pc_schedule_queue")
    p.add_argument("--done", action="store_true", help="Archive waiting Drive queue items into GoingMerry_Done after manual upload")
    p.add_argument("--upload", action="store_true", help="Download & upload waiting clips via local browser profiles")
    p.add_argument("--account", default="", help="Filter by account_id (e.g. acc_test_demo)")
    p.add_argument("--platforms", default="", help="Override platforms (e.g. youtube,instagram,facebook)")
    p.add_argument("--schedule", default="", help="Optional schedule datetime (YYYY-MM-DD HH:MM)")
    p.add_argument("--privacy", default="public", help="YouTube privacy (public, unlisted, private)")
    p.add_argument("--fb-page", default="", help="Optional Facebook Page name via Meta Business Suite")
    p.add_argument("--headless", action="store_true", help="Run uploads headless instead of visible Chrome")
    p.add_argument("--prune-drive", action="store_true", help="Delete heavy MP4 from Drive after successful upload")
    args = p.parse_args()

    acc_filter = args.account.strip() or None
    if args.auth:
        cmd_auth()
    elif args.connect:
        cmd_connect(account_id=acc_filter or "acc_test_demo", platforms=args.connect, hub_url=args.hub.strip())
    elif args.sync_dashboard:
        sync_local_status_to_hub(account_id=acc_filter or "acc_test_demo", hub_url=args.hub.strip())
    elif args.pull:
        cmd_pull(account_id=acc_filter)
    elif args.done:
        cmd_done(account_id=acc_filter, delete_drive_video=args.prune_drive)
    elif args.upload:
        cmd_upload(
            account_id=acc_filter,
            platforms=args.platforms.strip(),
            visible=not args.headless,
            delete_drive_video=args.prune_drive,
            schedule_time=args.schedule.strip(),
            privacy=args.privacy.strip(),
            fb_page=args.fb_page.strip(),
        )
    else:
        cmd_list(account_id=acc_filter)


if __name__ == "__main__":
    main()
