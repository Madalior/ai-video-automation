"""
AWS <-> Kaggle 3-Crew Worker Bridge Routes
========================================
Receives job syncs, real-time progress, and finished MP4 deliverables from the
3 Kaggle GPU worker accounts (Luffy, Zoro, Sanji) so AWS can store & publish
via the Home Residential SOCKS5 Proxy.
"""

import os
import json
from datetime import datetime
from pathlib import Path
from flask import Blueprint, request, jsonify
from flask_login import login_required

from web_app.app import db
from web_app.models import KaggleJob, Clip, AccountPersona
from clipper.core.event_bus import bus
from clipper.core.kaggle_fleet import kaggle_fleet

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
KAGGLE_OUTPUT_ROOT = PROJECT_ROOT / "output" / "kaggle"

kaggle_bridge_bp = Blueprint("kaggle_bridge", __name__)


def _verify_cluster_token() -> bool:
    expected = os.getenv("CLUSTER_SECRET_TOKEN", "going_merry_gpu_secret_2026")
    provided = (
        request.headers.get("X-Cluster-Token")
        or request.form.get("auth_token")
        or request.args.get("auth_token")
        or ""
    )
    return bool(expected and provided == expected)


@kaggle_bridge_bp.route("/api/kaggle/fleet-status", methods=["GET"])
@login_required
def get_kaggle_fleet_status():
    """Returns connection status of the 3 Kaggle crew slots + pool nodes + recent jobs."""
    recent = KaggleJob.query.order_by(KaggleJob.created_at.desc()).limit(15).all()
    return jsonify({
        "success": True,
        "fleet": kaggle_fleet.get_fleet_summary(),
        "pool_nodes": kaggle_fleet.get_pool_summary(),
        "recent_jobs": [j.to_dict() for j in recent],
    })


@kaggle_bridge_bp.route("/api/kaggle/claim-next", methods=["GET", "POST"])
def claim_next_kaggle_job():
    """
    Atomically claims the next unclaimed `queued` job across ANY crew (Luffy/Zoro/Sanji)
    so a booted Universal Kaggle GPU node can loop cleanly without cold-booting per clip.
    """
    if not _verify_cluster_token():
        return jsonify({"success": False, "error": "Unauthorized"}), 401

    req_data = request.get_json(silent=True) or {}
    node_id = (
        request.args.get("node")
        or req_data.get("node")
        or "universal_node"
    ).strip()
    crew_filter = (
        request.args.get("crew")
        or req_data.get("crew")
        or ""
    ).strip().lower()

    claimed = kaggle_fleet.claim_next_queued_job(node_id=node_id, crew_filter=crew_filter, db_session=db.session)
    if not claimed:
        return jsonify({"success": True, "has_job": False})

    return jsonify({
        "success": True,
        "has_job": True,
        **claimed,
    })


@kaggle_bridge_bp.route("/api/kaggle/job/<string:job_id>", methods=["GET"])
def get_kaggle_job_payload(job_id):
    """Called by a booting Kaggle worker to pull the latest job configuration."""
    if not _verify_cluster_token():
        return jsonify({"success": False, "error": "Unauthorized"}), 401

    job = KaggleJob.query.filter_by(job_id=job_id).first()
    if not job:
        return jsonify({"success": False, "error": "Job not found"}), 404

    job.status = "running"
    job.stage_message = "Worker connected and fetching mission payload"
    job.updated_at = datetime.utcnow()
    db.session.commit()

    return jsonify({
        "success": True,
        "job_id": job.job_id,
        "crew": job.crew,
        "payload": json.loads(job.payload_json or "{}"),
    })


@kaggle_bridge_bp.route("/api/kaggle/progress/<string:job_id>", methods=["POST"])
def update_kaggle_progress(job_id):
    """Receives live stage messages from Kaggle workers and emits SSE events."""
    if not _verify_cluster_token():
        return jsonify({"success": False, "error": "Unauthorized"}), 401

    job = KaggleJob.query.filter_by(job_id=job_id).first()
    if not job:
        return jsonify({"success": False, "error": "Job not found"}), 404

    data = request.get_json(silent=True) or {}
    if data.get("status"):
        job.status = data["status"]
    if data.get("stage_message"):
        job.stage_message = str(data["stage_message"])[:240]
    if data.get("error_msg"):
        job.error_msg = str(data["error_msg"])
    job.updated_at = datetime.utcnow()
    db.session.commit()

    bus.emit("kaggle.progress", {
        "job_id": job.job_id,
        "account_id": job.account_persona_id,
        "crew": job.crew,
        "status": job.status,
        "stage_message": job.stage_message,
    })
    return jsonify({"success": True})


@kaggle_bridge_bp.route("/api/kaggle/bootstrap-assets", methods=["GET"])
def get_kaggle_bootstrap_assets():
    """Serves runtime AI/source keys and Telegram session over HTTPS to authenticated Kaggle workers."""
    if not _verify_cluster_token():
        return jsonify({"success": False, "error": "Unauthorized"}), 401

    import base64
    env_keys = (
        "GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "NVIDIA_API_KEY",
        "OPENAI_API_KEY", "TELEGRAM_API_ID", "TELEGRAM_API_HASH", "HUGGINGFACE_TOKEN",
        "WHOP_API_KEY", "ANIME_SOURCE_URL_TEMPLATE", "ANIME_SOURCE_API_KEY",
        "ANIME_SOURCE_CMD_TEMPLATE", "GEMINI_MODEL_NAME", "GEMINI_VISION_MODEL", "GROQ_MODEL_NAME",
    )
    env_payload = {k: os.getenv(k, "").strip() for k in env_keys if os.getenv(k, "").strip()}

    tg_b64 = ""
    for tg_cand in (
        PROJECT_ROOT / "telegram_anime_session.session",
        PROJECT_ROOT / "instance" / "telegram_anime_session.session",
    ):
        if tg_cand.exists():
            try:
                tg_b64 = base64.b64encode(tg_cand.read_bytes()).decode("ascii")
                break
            except Exception:
                tg_b64 = ""

    return jsonify({"success": True, "env": env_payload, "telegram_session_b64": tg_b64})


def finalize_delivered_clip(clip, persona, video_path: Path, base_title: str, crew: str, source_url: str = "", whop_campaign=None, extra_meta=None) -> dict:
    """
    Generates per-platform channel metadata, stages/uploads video + metadata.json
    to Google Drive, updates Clip record, and notifies Telegram.
    """
    from clipper.core.drive_vault import generate_channel_metadata, upload_clip_to_drive
    from clipper.core.telegram_notifier import send_clip_ready_alert

    meta = generate_channel_metadata(
        persona=persona or {"id": clip.account_persona_id or "default", "name": clip.account_persona_id or "Channel"},
        base_title=base_title,
        crew=crew,
        source_url=source_url,
        whop_campaign=whop_campaign,
        clip_id=clip.id,
        extra_meta=extra_meta,
    )
    drive_res = upload_clip_to_drive(video_path, meta)

    yt_m = meta.get("youtube") or {}
    clip.title = yt_m.get("title") or clip.title
    clip.hook = yt_m.get("description") or clip.hook
    clip.hashtags = json.dumps(yt_m.get("tags") or [])
    clip.metadata_json = json.dumps(meta, ensure_ascii=False)
    clip.drive_folder_id = drive_res.get("folder_id", "")
    clip.drive_url = drive_res.get("folder_url", "")
    clip.status = "in_drive" if drive_res.get("uploaded_to_drive") else "ready"
    db.session.commit()

    pending_cnt = Clip.query.filter(Clip.status.in_(["ready", "in_drive"])).count()
    send_clip_ready_alert(meta, drive_res, pending_count=pending_cnt)
    return {"metadata": meta, "drive": drive_res}


@kaggle_bridge_bp.route("/api/kaggle/deliver/<string:job_id>", methods=["POST"])
def deliver_kaggle_video(job_id):
    """Receives rendered MP4 from Kaggle worker, generates channel metadata, saves to Drive & pings Telegram."""
    if not _verify_cluster_token():
        return jsonify({"success": False, "error": "Unauthorized"}), 401

    job = KaggleJob.query.filter_by(job_id=job_id).first()
    if not job:
        return jsonify({"success": False, "error": "Job not found"}), 404

    if "video" not in request.files:
        return jsonify({"success": False, "error": "Missing video file"}), 400

    video_file = request.files["video"]
    meta_raw = request.form.get("metadata_json", "{}")
    try:
        meta = json.loads(meta_raw)
    except Exception:
        meta = {}

    acc_id = job.account_persona_id or "default"
    dest_dir = KAGGLE_OUTPUT_ROOT / acc_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{job_id}_{Path(video_file.filename or 'render.mp4').name}"
    dest_path = dest_dir / safe_name
    video_file.save(str(dest_path))

    persona = AccountPersona.query.filter_by(id=acc_id).first()
    uid = persona.user_id if persona else 1
    payload = json.loads(job.payload_json or "{}")
    base_title = meta.get("title") or f"[{job.crew.upper()}] {dest_path.stem}"
    src_url = meta.get("source_url") or payload.get("streamer_url") or payload.get("podcast_url") or f"kaggle://{job.kaggle_kernel_slug}"

    clip = Clip(
        user_id=uid,
        account_persona_id=acc_id,
        source_url=src_url,
        clip_path=str(dest_path),
        title=base_title,
        status="ready",
        platform=payload.get("target_platform") or "all",
        crew=job.crew,
        kaggle_job_id=job.job_id,
    )
    db.session.add(clip)
    db.session.flush()

    fin = finalize_delivered_clip(
        clip=clip,
        persona=persona,
        video_path=dest_path,
        base_title=base_title,
        crew=job.crew,
        source_url=src_url,
        whop_campaign=meta.get("whop_campaign") or payload.get("whop_campaign"),
        extra_meta=meta,
    )

    drive_info = fin.get("drive") or {}
    job.status = "rendered"
    job.error_msg = ""
    job.output_video_path = str(dest_path)
    job.stage_message = (
        f"Saved to Google Drive ({safe_name})" if drive_info.get("uploaded_to_drive")
        else f"Delivered {safe_name} to AWS Vault"
    )
    job.completed_at = datetime.utcnow()
    job.updated_at = datetime.utcnow()

    # If Luffy sequential mode (0..n), advance episode cursor on delivery
    if persona and job.crew == "luffy" and persona.anime_mode == "sequential":
        ep_done = meta.get("episode_num") or payload.get("episode_num")
        if ep_done is not None:
            persona.anime_episode_cursor = max(int(persona.anime_episode_cursor or 0), int(ep_done))

    db.session.commit()

    bus.emit("kaggle.delivered", {
        "job_id": job.job_id,
        "account_id": acc_id,
        "crew": job.crew,
        "clip_id": clip.id,
        "filename": safe_name,
        "drive_url": clip.drive_url,
    })

    # Cloud auto-upload runs only if explicitly opted in (default: PC uploads via Drive vault)
    cloud_auto_upload = os.getenv("CLOUD_AUTO_UPLOAD", "false").strip().lower() in ("1", "true", "yes")
    if cloud_auto_upload and payload.get("auto_upload"):
        try:
            from clipper.core.queue_manager import queue_manager
            queue_manager.enqueue("upload_job", {
                "clip_id": clip.id,
                "account_id": acc_id,
                "platform": payload.get("target_platform") or (persona.schedule_platforms if persona else "all") or "all",
            })
        except Exception as q_err:
            print(f"[KAGGLE_BRIDGE] Auto-upload enqueue notice: {q_err}")

    return jsonify({
        "success": True,
        "clip_id": clip.id,
        "path": str(dest_path),
        "drive_url": clip.drive_url,
        "uploaded_to_drive": drive_info.get("uploaded_to_drive", False),
    })


@kaggle_bridge_bp.route("/api/pc/sync-platform-status", methods=["POST"])
def sync_pc_platform_status():
    """
    Receives safe connection status metadata (handle + connected flag, NO cookies/secrets)
    from local PC `pc_drive_sync.py --connect` so the AWS dashboard reflects PC sessions.
    """
    if not _verify_cluster_token():
        return jsonify({"success": False, "error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}
    acc_id = str(data.get("account_id") or "").strip()
    if not acc_id:
        return jsonify({"success": False, "error": "account_id is required"}), 400

    platforms_in = data.get("platforms") or {}
    if not isinstance(platforms_in, dict):
        return jsonify({"success": False, "error": "platforms must be a dict"}), 400

    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        persona = AccountPersona.query.filter_by(username=acc_id).first()

    from web_app.models import SocialAccount
    synced = []
    sessions_root = PROJECT_ROOT / "uploader_profiles" / "sessions" / acc_id
    yt_tokens_dir = PROJECT_ROOT / "youtube_tokens"

    for plat in ("youtube", "instagram", "facebook", "tiktok"):
        info = platforms_in.get(plat)
        if not isinstance(info, dict):
            continue
        is_conn = bool(info.get("connected"))
        handle = str(info.get("handle") or "").strip()
        prof_dir = sessions_root / f"{plat}_profile"
        st_path = prof_dir / "status.json"

        if is_conn:
            prof_dir.mkdir(parents=True, exist_ok=True)
            st_payload = {
                "status": "connected",
                "connected": True,
                "platform": plat,
                "account_id": acc_id,
                "handle": handle or f"@{plat.capitalize()} Profile",
                "source": "pc_local_session",
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "message": f"Connected on PC ({plat.title()} Home WiFi session)",
            }
            st_path.write_text(json.dumps(st_payload, indent=2), encoding="utf-8")

            if plat == "youtube":
                ch_title = str(info.get("channel_title") or "").strip()
                if ch_title:
                    yt_tokens_dir.mkdir(parents=True, exist_ok=True)
                    ch_file = yt_tokens_dir / f"channel_{acc_id}.json"
                    ch_data = {"title": ch_title, "custom_url": handle}
                    ch_file.write_text(json.dumps(ch_data, indent=2), encoding="utf-8")

            if persona:
                setattr(persona, f"{plat}_status", "connected")
                if handle:
                    setattr(persona, f"{plat}_handle", handle)
                soc = SocialAccount.query.filter_by(user_id=persona.user_id, platform=plat).first()
                if not soc:
                    soc = SocialAccount(
                        user_id=persona.user_id,
                        platform=plat,
                        channel_name=handle or f"{persona.username}_{plat[:2]}",
                        is_active=True,
                    )
                    db.session.add(soc)
                else:
                    if handle:
                        soc.channel_name = handle
                    soc.is_active = True
            synced.append(f"{plat}:connected")
        else:
            if st_path.exists():
                try:
                    st_path.unlink()
                except Exception:
                    pass
            if persona:
                setattr(persona, f"{plat}_status", "not_connected")
            synced.append(f"{plat}:disconnected")

    if persona:
        db.session.commit()

    return jsonify({"success": True, "account_id": acc_id, "synced": synced})
