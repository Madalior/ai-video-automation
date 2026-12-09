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


@kaggle_bridge_bp.route("/api/kaggle/deliver/<string:job_id>", methods=["POST"])
def deliver_kaggle_video(job_id):
    """Receives rendered MP4 from Kaggle T4 GPU and registers a Clip ready for upload."""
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

    clip = Clip(
        user_id=uid,
        account_persona_id=acc_id,
        source_url=meta.get("source_url") or payload.get("streamer_url") or payload.get("podcast_url") or f"kaggle://{job.kaggle_kernel_slug}",
        clip_path=str(dest_path),
        title=meta.get("title") or f"[{job.crew.upper()}] {dest_path.stem}",
        status="ready",
        platform=payload.get("target_platform") or "all",
        crew=job.crew,
        kaggle_job_id=job.job_id,
    )
    db.session.add(clip)

    job.status = "rendered"
    job.output_video_path = str(dest_path)
    job.stage_message = f"Delivered {safe_name} to AWS Master"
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
    })

    # Optional immediate auto-upload if requested by trigger
    if payload.get("auto_upload"):
        try:
            from clipper.core.queue_manager import queue_manager
            queue_manager.enqueue("upload_job", {
                "clip_id": clip.id,
                "account_id": acc_id,
                "platform": payload.get("target_platform") or (persona.schedule_platforms if persona else "all") or "all",
            })
        except Exception as q_err:
            print(f"[KAGGLE_BRIDGE] Auto-upload enqueue notice: {q_err}")

    return jsonify({"success": True, "clip_id": clip.id, "path": str(dest_path)})
