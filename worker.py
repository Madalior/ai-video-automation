"""
Going Merry — Background Queue Worker Daemon
============================================
Corresponds to the WORKERS layer in architecture_flowchart.md.

Listens to the task broker (REDIS / SQLite QueueManager) and executes:
1. 'clip_job': Individual video / stream clipping via going_merry.sail()
2. 'stream_job': Newly finished livestreams detected by StreamMonitor
3. 'whop_job': Whop Content Rewards end-to-end ingestion & submission

Usage:
  python worker.py              # Run worker (continuous polling)
  python worker.py --once       # Process exactly one pending job and exit
  python worker.py --stats      # Inspect current queue status
"""

import os
import sys
import time
import argparse
import traceback
from datetime import datetime
from pathlib import Path

# Add project root
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from clipper.core.queue_manager import queue_manager

# Ensure UTF-8 output on Windows
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def process_clip_job(payload: dict) -> dict:
    """Executes a Thousand Sunny clip job (Luffy, Zoro, or Sanji)."""
    from web_app.app import app, db
    from web_app.models import Clip, AccountPersona

    engine       = payload.get("engine", "").lower().strip()
    source_url   = payload.get("source_url")
    video_file   = payload.get("video_file")
    num_clips    = int(payload.get("num_clips", 1))
    platform     = payload.get("platform", "all")
    auto_upload  = bool(payload.get("auto_upload", False))
    preview      = bool(payload.get("preview", False))
    user_id      = payload.get("user_id", 1)
    clip_id      = payload.get("clip_id")
    account_id   = payload.get("account_id") or "acc_01"
    aspect_ratio = payload.get("aspect_ratio", "1:1")
    caption_engine = payload.get("caption_engine", "remotion")
    bgm_query    = payload.get("bgm_query")

    # 1. Resolve Engine
    if not engine:
        with app.app_context():
            persona = AccountPersona.query.filter_by(id=account_id).first()
            p_type = getattr(persona, "content_type", "") if persona else ""
            if "anime" in p_type or "luffy" in p_type or "telegram" in p_type:
                engine = "luffy"
            elif "stream" in p_type or "zoro" in p_type or "influencer" in p_type:
                engine = "zoro"
            elif "podcast" in p_type or "sanji" in p_type or "whop" in p_type:
                engine = "sanji"
            else:
                engine = "luffy"

    print(f"\n[WORKER] 🚀 Processing {engine.upper()} mission: source={source_url or video_file} | aspect={aspect_ratio} | upload={auto_upload} | account={account_id}")

    with app.app_context():
        clip_rec = Clip.query.get(clip_id) if clip_id else None
        if clip_rec:
            clip_rec.status = "processing"
            db.session.commit()

    # 2. Resolve media file on disk
    target_media = video_file
    if not target_media or not os.path.exists(target_media):
        if source_url and os.path.exists(source_url):
            target_media = source_url
        elif source_url and ("http://" in source_url or "https://" in source_url):
            from thousand_sunny.utils.downloader import Downloader
            print(f"[WORKER] 📥 Downloading remote media: {source_url}")
            dl = Downloader()
            dl_path = dl.download_video(source_url)
            target_media = str(dl_path) if dl_path else None

    if not target_media or not os.path.exists(target_media):
        sample = ROOT_DIR / "input" / "onepiece_1015.mp4"
        if sample.exists():
            target_media = str(sample)
        else:
            raise FileNotFoundError(f"Media file not found for job: {source_url or video_file}")

    # 3. Dispatch to Specialized Straw Hat Engine
    generated_clips = []
    if engine == "luffy":
        from thousand_sunny.luffy_agent import LuffyAnimeEngine
        out_name = f"output/luffy_{Path(target_media).stem}_masterpiece.mp4"
        luffy_eng = LuffyAnimeEngine(
            video_path=target_media,
            output_path=out_name,
            aspect_ratio=aspect_ratio,
            song_query=bgm_query,
            caption_engine=caption_engine,
            auto_song=True if not bgm_query else True,
        )
        res = luffy_eng.run()
        if res:
            generated_clips = [str(res)] if isinstance(res, (str, Path)) else [str(r) for r in res]
    elif engine == "zoro":
        from thousand_sunny.zoro import ZoroStreamEngine
        zoro_eng = ZoroStreamEngine(
            video_path=target_media,
            aspect_ratio=aspect_ratio,
            clips=num_clips,
            song_query=bgm_query,
            caption_engine=caption_engine,
        )
        res = zoro_eng.run()
        if res:
            generated_clips = [str(r) for r in res] if isinstance(res, list) else [str(res)]
    elif engine == "sanji":
        from thousand_sunny.sanji import SanjiPodcastEngine
        sanji_eng = SanjiPodcastEngine(
            video_path=target_media,
            clips=num_clips,
            num_clips=num_clips,
            aspect_ratio=aspect_ratio,
            song_query=bgm_query,
            caption_engine=caption_engine,
        )
        res = sanji_eng.run()
        if res:
            generated_clips = [str(r) for r in res] if isinstance(res, list) else [str(res)]
    else:
        from going_merry import sail
        generated_clips = sail(
            url=source_url,
            video_file=video_file,
            num_clips=num_clips,
            platform=platform,
            upload=False,
            preview=preview,
            user_id=user_id,
            clip_id=clip_id,
            account_id=account_id or "acc_01"
        )

    # 4. Auto-Upload via Local Multi-Account Persistent Chrome Session
    upload_status = "ready"
    uploaded_url = ""
    uploaded_plat = platform
    if auto_upload and generated_clips:
        try:
            from clipper.uploader.uploader_manager import LocalUploaderManager
            uploader = LocalUploaderManager()
            for clip_path in generated_clips:
                print(f"[WORKER] 📤 Dispatching upload to account [{account_id}]...")
                up_res = uploader.publish_clip(
                    video_path=str(clip_path),
                    title=f"Viral #{engine.upper()} Edit",
                    caption=f"Autonomous short by Thousand Sunny {engine.upper()}",
                    target_platform=platform,
                    account_id=account_id,
                    headless=True
                )
                print(f"[WORKER] Upload result: {up_res.get('platforms')}")
                plat_map = up_res.get("platforms") or {}
                for p_name, p_res in plat_map.items():
                    if isinstance(p_res, dict) and p_res.get("status") in ("success", "uploaded"):
                        uploaded_plat = p_name
                        if not uploaded_url and p_res.get("url"):
                            uploaded_url = p_res["url"]
                        upload_status = "posted"
        except Exception as up_err:
            print(f"[WORKER] ⚠️ Upload notice: {up_err}")

    # 5. Update Database Record
    with app.app_context():
        clip_rec = Clip.query.get(clip_id) if clip_id else None
        if clip_rec:
            clip_rec.status = upload_status
            if generated_clips:
                clip_rec.clip_path = str(generated_clips[0])
            if uploaded_url:
                clip_rec.post_url = uploaded_url
            if upload_status == "posted":
                clip_rec.platform = uploaded_plat
                clip_rec.published_at = datetime.utcnow()
            db.session.commit()

    return {
        "engine": engine,
        "clips_generated": len(generated_clips),
        "files": generated_clips,
        "completed_at": datetime.utcnow().isoformat()
    }


def process_stream_job(payload: dict) -> dict:
    """Executes an influencer completed stream job."""
    from going_merry import sail
    from web_app.app import app, db
    from web_app.models import ProcessedStream

    stream_url    = payload.get("stream_url")
    stream_id     = payload.get("stream_id")
    influencer_id = payload.get("influencer_id")
    channel_name  = payload.get("channel_name", "Influencer")
    num_clips     = int(payload.get("num_clips", 3))
    platform      = payload.get("target_platform", "all")
    auto_upload   = bool(payload.get("auto_upload", True))
    account_id    = payload.get("account_id") or payload.get("account_persona_id")

    print(f"\n[WORKER] 📡 Processing detected stream for '{channel_name}': {stream_url} (ID: {stream_id}) | Account: [{account_id or 'default'}]")

    with app.app_context():
        stream_rec = ProcessedStream.query.filter_by(stream_id=stream_id).first()
        if stream_rec:
            stream_rec.status = "processing"
            if not account_id and stream_rec.account_persona_id:
                account_id = stream_rec.account_persona_id
            db.session.commit()

    try:
        generated = sail(
            url          = stream_url,
            num_clips    = num_clips,
            platform     = platform,
            upload       = auto_upload,
            split_screen = True,  # autonomous smart reframing
            add_blur_bg  = True,
            account_id   = account_id or "acc_01",
        )

        with app.app_context():
            stream_rec = ProcessedStream.query.filter_by(stream_id=stream_id).first()
            if stream_rec:
                stream_rec.status = "completed"
                stream_rec.clip_count = len(generated)
                stream_rec.completed_at = datetime.utcnow()
                db.session.commit()

        return {
            "stream_id": stream_id,
            "clips_generated": len(generated),
            "files": generated
        }

    except Exception as e:
        with app.app_context():
            stream_rec = ProcessedStream.query.filter_by(stream_id=stream_id).first()
            if stream_rec:
                stream_rec.status = "failed"
                db.session.commit()
        raise e


def process_whop_job(payload: dict) -> dict:
    """Executes a Whop Content Rewards pipeline job."""
    from clipper.core.whop_auto import run_whop_pipeline_for_account

    account_id = payload.get("account_id") or "acc_01"
    video_url = payload.get("source_url") or payload.get("video_url")

    print(f"\n[WORKER] 💰 Processing Whop Content Rewards bounty job for [{account_id}]...")
    return run_whop_pipeline_for_account(account_id=account_id, video_url=video_url)


def process_upload_job(payload: dict) -> dict:
    """Uploads a rendered Clip across target platforms via LocalUploaderManager & Home SOCKS5 Proxy."""
    from web_app.app import app, db
    from web_app.models import Clip
    from clipper.uploader.uploader_manager import LocalUploaderManager

    clip_id = payload.get("clip_id")
    account_id = payload.get("account_id") or "acc_01"
    platform = payload.get("platform") or "all"

    with app.app_context():
        clip = Clip.query.get(clip_id)
        if not clip or not clip.clip_path or not os.path.exists(clip.clip_path):
            raise FileNotFoundError(f"Clip #{clip_id} not found or video file missing on disk.")
        clip.status = "uploading"
        db.session.commit()
        video_path = clip.clip_path
        title = clip.title or "Going Merry Short"

    uploader = LocalUploaderManager()
    res = uploader.publish_clip(
        video_path=video_path,
        title=title,
        caption=title,
        target_platform=platform,
        account_id=account_id,
        headless=True,
    )

    plat_results = res.get("platforms") or {}
    any_success = False
    first_url = ""
    first_plat = platform
    for p_name, p_res in plat_results.items():
        if isinstance(p_res, dict) and p_res.get("status") in ("success", "uploaded"):
            any_success = True
            if not first_url and p_res.get("url"):
                first_url = p_res["url"]
            first_plat = p_name

    with app.app_context():
        clip = Clip.query.get(clip_id)
        if clip:
            clip.status = "posted" if any_success else "failed"
            if first_url:
                clip.post_url = first_url
            if first_plat:
                clip.platform = first_plat
            if any_success:
                clip.published_at = datetime.utcnow()
            db.session.commit()

    return {"clip_id": clip_id, "account_id": account_id, "success": any_success, "platforms": plat_results}


_LAST_SLOT_TRIGGERED: dict = {}


def run_daily_schedule_tick():
    """
    Checks all AccountPersonas with daily schedules enabled.
    At configured HH:MM upload times (respecting videos_per_day), either:
      - Uploads an existing 'ready' clip via AWS Home SOCKS5 Proxy, OR
      - Dispatches a fresh Kaggle GPU render job for that account's crew.
    """
    import json
    from zoneinfo import ZoneInfo
    from web_app.app import app, db
    from web_app.models import AccountPersona, Clip, CampaignBrief
    from clipper.core.kaggle_fleet import kaggle_fleet, resolve_crew_for_content_type
    from clipper.core.anime_source import AnimeSourceResolver
    from clipper.core.whop_auto import auto_select_campaign, serialize_campaign

    with app.app_context():
        scheduled_accounts = AccountPersona.query.filter_by(is_active=True, schedule_enabled=True).all()
        now_utc = datetime.utcnow()

        for persona in scheduled_accounts:
            try:
                try:
                    tz = ZoneInfo(persona.schedule_timezone or "Asia/Kolkata")
                except Exception:
                    tz = ZoneInfo("UTC")

                now_local = datetime.now(tz)
                today_key = now_local.strftime("%Y-%m-%d")
                hhmm_now = now_local.strftime("%H:%M")

                try:
                    upload_times = json.loads(persona.upload_times_json or '["18:00"]')
                    if not isinstance(upload_times, list):
                        upload_times = ["18:00"]
                except Exception:
                    upload_times = ["18:00"]

                vpd = max(1, int(persona.videos_per_day or 1))
                active_slots = [str(t).strip() for t in upload_times[:vpd] if str(t).strip()]
                if hhmm_now not in active_slots:
                    continue

                slot_token = f"{persona.id}:{today_key}:{hhmm_now}"
                if _LAST_SLOT_TRIGGERED.get(slot_token):
                    continue

                # Count uploads/dispatches already done today (UTC day approximation)
                day_start_utc = datetime(now_utc.year, now_utc.month, now_utc.day)
                posted_today = (
                    Clip.query
                    .filter_by(account_persona_id=persona.id)
                    .filter(Clip.status.in_(["uploading", "posted"]))
                    .filter(Clip.created_at >= day_start_utc)
                    .count()
                )
                if posted_today >= vpd:
                    continue

                _LAST_SLOT_TRIGGERED[slot_token] = True

                # 1. If a ready rendered clip already exists on disk -> queue upload immediately
                ready_clip = (
                    Clip.query
                    .filter_by(account_persona_id=persona.id, status="ready")
                    .order_by(Clip.created_at.asc())
                    .first()
                )
                if ready_clip and ready_clip.clip_path and os.path.exists(ready_clip.clip_path):
                    print(f"[SCHEDULER] ⏰ Slot {hhmm_now} due for {persona.name} -> queuing ready clip #{ready_clip.id} for upload")
                    queue_manager.enqueue("upload_job", {
                        "clip_id": ready_clip.id,
                        "account_id": persona.id,
                        "platform": persona.schedule_platforms or "all",
                    })
                    persona.last_scheduled_dispatch = now_utc
                    db.session.commit()
                    continue

                # 2. Otherwise trigger crew's Kaggle GPU worker with auto_upload=True
                crew = resolve_crew_for_content_type(persona.content_type)
                job_params = {
                    "content_type": persona.content_type,
                    "auto_upload": True,
                    "target_platform": persona.schedule_platforms or "all",
                    "aspect_ratio": "9:16",
                    "num_clips": 1,
                }
                if crew == "luffy":
                    mode = persona.anime_mode or "particular"
                    if mode == "popular":
                        pop = AnimeSourceResolver().pick_popular_episode(persona.anime_id)
                        ep_num = int(pop.get("episode") or 1)
                    elif mode == "sequential":
                        ep_num = int(persona.anime_episode_cursor or 0) + 1
                    else:
                        ep_num = int(persona.anime_target_episode or 1)
                    job_params.update({
                        "anime_id": persona.anime_id,
                        "anime_name": persona.anime_name,
                        "anime_audio_type": persona.anime_audio_type or "sub",
                        "anime_mode": mode,
                        "episode_num": ep_num,
                        "episode_locked": True,
                    })
                elif crew == "zoro":
                    job_params.update({
                        "streamer_name": persona.streamer_name,
                        "streamer_url": persona.streamer_url,
                        "stream_mode": persona.stream_mode or "recent",
                    })
                else:
                    if persona.content_type == "whop":
                        brief = CampaignBrief.query.get(persona.whop_campaign_id) if persona.whop_campaign_id else None
                        c_dict = serialize_campaign(brief) if brief else (auto_select_campaign(db.session, user_id=persona.user_id) or {})
                        job_params["whop_campaign"] = c_dict
                    else:
                        if not persona.podcast_url:
                            continue
                        job_params["podcast_url"] = persona.podcast_url

                print(f"[SCHEDULER] ⏰ Slot {hhmm_now} due for {persona.name} -> dispatching Kaggle {crew.upper()} job")
                kaggle_fleet.dispatch_job(crew=crew, account_persona=persona, job_params=job_params, db_session=db.session)
                persona.last_scheduled_dispatch = now_utc
                db.session.commit()
            except Exception as sched_err:
                print(f"[SCHEDULER] ⚠️ Tick error for {persona.id}: {sched_err}")


def execute_job(job: dict) -> bool:
    """Dispatches a single job to its respective runner."""
    job_id   = job["job_id"]
    job_type = job["job_type"]
    payload  = job.get("payload", {})

    print(f"\n{'=' * 60}")
    print(f"[WORKER] Starting Job: {job_id} [{job_type}]")
    print(f"{'=' * 60}")

    try:
        if job_type == "clip_job":
            res = process_clip_job(payload)
        elif job_type == "stream_job":
            res = process_stream_job(payload)
        elif job_type == "whop_job":
            res = process_whop_job(payload)
        elif job_type == "upload_job":
            res = process_upload_job(payload)
        else:
            raise ValueError(f"Unknown job type: {job_type}")

        queue_manager.complete_job(job_id, res)
        print(f"[WORKER] ✅ Job {job_id} completed successfully.")
        return True

    except Exception as e:
        err = f"{e}\n{traceback.format_exc()}"
        print(f"[WORKER] ❌ Job {job_id} failed: {e}")
        queue_manager.fail_job(job_id, err)
        return False


def run_worker_loop(poll_interval: float = 3.0, once: bool = False):
    """Continuously pulls jobs from QueueManager and processes them."""
    try:
        from web_app.app import app  # noqa: F401
        from web_app.models import migrate_db
        migrate_db()
    except Exception as mig_err:
        print(f"[WORKER] DB migration notice: {mig_err}")

    print("\n" + "═" * 60)
    print("  GOING MERRY — BACKGROUND WORKER DAEMON")
    print(f"  Backend: {queue_manager.mode.upper()} | Polling: {poll_interval}s | PID: {os.getpid()}")
    print("═" * 60)

    stats = queue_manager.get_queue_stats()
    print(f"[WORKER] Queue Status: {stats.get('queued', 0)} queued | {stats.get('total', 0)} total jobs.")
    print("[WORKER] Waiting for jobs... (Press Ctrl+C to stop)\n")

    last_schedule_check = 0.0
    try:
        while True:
            now_mono = time.monotonic()
            if not once and (now_mono - last_schedule_check) >= 25.0:
                last_schedule_check = now_mono
                try:
                    run_daily_schedule_tick()
                except Exception as tick_err:
                    print(f"[WORKER] Schedule tick warning: {tick_err}")

            job = queue_manager.dequeue(timeout=int(poll_interval))

            if job:
                execute_job(job)
                if once:
                    print("[WORKER] Processed single job (--once). Exiting.")
                    break
            else:
                if once:
                    print("[WORKER] No pending jobs found. Exiting.")
                    break
                time.sleep(poll_interval)

    except KeyboardInterrupt:
        print("\n[WORKER] Stopping worker gracefully...")


def main():
    parser = argparse.ArgumentParser(description="Going Merry — Background Queue Worker")
    parser.add_argument("--once", action="store_true", help="Process one job and exit")
    parser.add_argument("--interval", type=float, default=3.0, help="Polling interval in seconds (default: 3.0)")
    parser.add_argument("--stats", action="store_true", help="Display queue statistics and recent jobs")

    args = parser.parse_args()

    if args.stats:
        stats = queue_manager.get_queue_stats()
        print("\n" + "═" * 50)
        print("  GOING MERRY — QUEUE STATISTICS")
        print("═" * 50)
        print(f"  Mode:       {stats.get('mode')}")
        print(f"  Queued:     {stats.get('queued')}")
        print(f"  Processing: {stats.get('processing')}")
        print(f"  Completed:  {stats.get('completed')}")
        print(f"  Failed:     {stats.get('failed')}")
        print(f"  Total:      {stats.get('total')}")
        print("\nRecent Jobs:")
        recent = queue_manager.list_recent_jobs(limit=10)
        for r in recent:
            print(f"  [{r['status'].upper():<10}] {r['job_id']} | {r['job_type']} | {r['created_at']}")
        print("═" * 50)
        return

    run_worker_loop(poll_interval=args.interval, once=args.once)


if __name__ == "__main__":
    main()
