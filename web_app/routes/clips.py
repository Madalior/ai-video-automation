"""
Clip routes — Thousand Sunny Mission Dispatch Hub
Supports Luffy (Anime Hype), Zoro (Stream & Reactions), Sanji (Podcasts & Whop)
"""
import os
from pathlib import Path
from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required, current_user
from web_app.app import db
from web_app.models import Clip, MonitoredInfluencer, AccountPersona
from clipper.core.stream_monitor import StreamMonitor

clips_bp = Blueprint("clips", __name__)


@clips_bp.route("/clips/new", methods=["GET", "POST"])
@login_required
def new_clip():
    project_root = Path(__file__).resolve().parent.parent.parent
    input_dir = project_root / "input"
    input_files = []
    if input_dir.exists():
        for f in input_dir.iterdir():
            if f.is_file() and f.suffix.lower() in [".mp4", ".mkv", ".mov", ".webm"]:
                input_files.append(f.name)
        input_files.sort()

    personas = AccountPersona.query.filter_by(user_id=current_user.id).all()
    if not personas:
        personas = AccountPersona.query.all()

    if request.method == "POST":
        engine            = request.form.get("engine", "luffy").lower().strip()
        source_url        = request.form.get("source_url", "").strip()
        local_file        = request.form.get("local_file", "").strip()
        bgm_query         = request.form.get("bgm_query", "").strip()
        aspect_ratio      = request.form.get("aspect_ratio", "1:1").strip()
        caption_engine    = request.form.get("caption_engine", "remotion").strip()
        num_clips         = int(request.form.get("num_clips", 1))
        platform          = request.form.get("platform", "all")
        account_id        = request.form.get("account_id", "").strip()
        follow_influencer = request.form.get("follow_influencer") in ["on", "true", "1"]
        auto_upload       = request.form.get("auto_upload") in ["on", "true", "1"]

        # Resolve primary media source (Local file or URL)
        final_video_file = None
        final_source_url = None

        if local_file and local_file != "none":
            final_video_file = str(input_dir / local_file)
            final_source_url = final_video_file
        elif source_url:
            final_source_url = source_url
            if os.path.exists(source_url):
                final_video_file = source_url
        else:
            flash("Please specify a video URL or select an existing input file.", "error")
            return render_template("new_clip.html", personas=personas, input_files=input_files)

        # 1. If Follow Influencer is requested (Zoro stream monitor)
        if follow_influencer and final_source_url and ("http://" in final_source_url or "https://" in final_source_url):
            try:
                monitor = StreamMonitor()
                meta = monitor.resolve_channel_metadata(final_source_url)
                existing = MonitoredInfluencer.query.filter_by(
                    user_id=current_user.id,
                    channel_url=meta["channel_url"]
                ).first()

                if not existing:
                    influencer = MonitoredInfluencer(
                        user_id=current_user.id,
                        channel_name=meta["channel_name"],
                        channel_handle=meta["channel_handle"],
                        channel_url=meta["channel_url"],
                        platform=meta["platform"],
                        num_clips=num_clips,
                        target_platform=platform,
                        auto_upload=auto_upload,
                        account_persona_id=account_id or None,
                        is_active=True
                    )
                    db.session.add(influencer)
                    db.session.commit()
                    flash(f"🌟 Following {meta['channel_name']}! Streams will be auto-clipped by {engine.upper()}.", "success")
                else:
                    existing.is_active = True
                    existing.num_clips = num_clips
                    existing.target_platform = platform
                    existing.auto_upload = auto_upload
                    if account_id: existing.account_persona_id = account_id
                    db.session.commit()
            except Exception as e:
                print(f"[CLIPS ROUTE] Follow notice: {e}")

        # 2. Queue the job for Background Worker Daemon
        title_tag = f"[{engine.upper()}] " + (Path(final_video_file).stem if final_video_file else "Mission Dispatch")
        clip = Clip(
            user_id=current_user.id,
            source_url=final_source_url or (final_video_file or "Mission"),
            title=title_tag,
            status="processing",
            account_persona_id=account_id or None
        )
        db.session.add(clip)
        db.session.commit()

        # Enqueue to Task Broker (SQLite QueueManager -> worker.py)
        try:
            from clipper.core.queue_manager import queue_manager
            queue_manager.enqueue("clip_job", {
                "engine": engine,
                "source_url": final_source_url,
                "video_file": final_video_file,
                "bgm_query": bgm_query if bgm_query else None,
                "aspect_ratio": aspect_ratio,
                "caption_engine": caption_engine,
                "num_clips": num_clips,
                "platform": platform,
                "auto_upload": auto_upload,
                "account_id": account_id or "acc_01",
                "user_id": current_user.id,
                "clip_id": clip.id
            })
            flash(f"🚀 Dispatched mission to {engine.upper()}! Worker daemon is rendering.", "success")
        except Exception as q_err:
            print(f"[CLIPS ROUTE] Queue error: {q_err}")
            flash(f"Error queueing job: {q_err}", "error")

        return redirect(url_for("dash.dashboard"))

    return render_template("new_clip.html", personas=personas, input_files=input_files)


@clips_bp.route("/clips/<int:clip_id>")
@login_required
def clip_detail(clip_id):
    clip = Clip.query.filter_by(id=clip_id, user_id=current_user.id).first_or_404()
    return render_template("clip_detail.html", clip=clip)
