"""
Going Merry — New 3-Place Command Center Routes
===============================================
Serves the redesigned Command Center while preserving legacy routes separately:
  Place 1: Password Lock Screen (/login via auth_bp)
  Place 2: Connect Account (Name + IG/FB/YT/TikTok + 4 Content Types)
  Place 3: Connected Accounts & Monitor Details (Per-account workspace, crew controls,
           last 3 videos, monthly views, followers/subscribers, daily schedule,
           and 3-account Kaggle API dispatch + AWS Home SOCKS5 Proxy upload)
"""

import os
import json
import uuid
import socket
from datetime import datetime
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user

from web_app.app import db
from web_app.models import (
    AccountPersona, MonitoredInfluencer, Clip, CampaignBrief, KaggleJob, migrate_db
)
from clipper.core.anime_source import AnimeSourceResolver
from clipper.core.whop_auto import auto_select_campaign, serialize_campaign
from clipper.core.account_analytics import get_account_telemetry, sync_account_metrics
from clipper.core.kaggle_fleet import kaggle_fleet, resolve_crew_for_content_type
from clipper.core.stream_monitor import StreamMonitor

command_bp = Blueprint("command", __name__)


def _check_socks5_proxy_status() -> dict:
    port = int(os.environ.get("SOCKS_TUNNEL_PORT", 1080))
    candidates = ["host.docker.internal", "172.17.0.1", "127.0.0.1"]
    for host in candidates:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.35)
                if s.connect_ex((host, port)) == 0:
                    return {
                        "active": True,
                        "proxy_url": f"socks5://{host}:{port}",
                        "host": host,
                        "port": port,
                    }
        except Exception:
            continue
    return {"active": False, "proxy_url": None, "host": None, "port": port}


def _normalize_content_type(raw_type: str) -> tuple[str, str]:
    ct = (raw_type or "anime").lower().strip()
    if ct in ("anime", "luffy", "luffy_anime", "follow_telegram"):
        return "anime", "luffy"
    if ct in ("livestream", "stream", "live_streamer", "zoro", "zoro_stream", "follow_influencer"):
        return "livestream", "zoro"
    if ct in ("podcast", "sanji_podcast"):
        return "podcast", "sanji"
    if ct in ("whop", "whopcontent", "whop_content"):
        return "whop", "sanji"
    return "anime", "luffy"


def _serialize_account_full(persona: AccountPersona) -> dict:
    base = persona.to_dict()
    norm_ct, crew = _normalize_content_type(persona.content_type)
    base["normalized_content_type"] = norm_ct
    base["crew"] = crew
    base["telemetry"] = get_account_telemetry(persona, db.session)

    if norm_ct == "whop":
        brief = None
        if persona.whop_campaign_id:
            brief = CampaignBrief.query.get(persona.whop_campaign_id)
        if not brief:
            sel = auto_select_campaign(db.session, user_id=persona.user_id)
            if sel:
                persona.whop_campaign_id = sel["id"]
                persona.whop_campaign_name = sel["campaign_name"]
                db.session.commit()
                base["whop"]["campaign_id"] = sel["id"]
                base["whop"]["campaign_name"] = sel["campaign_name"]
                base["whop"]["campaign_details"] = sel
            else:
                base["whop"]["campaign_details"] = {}
        else:
            base["whop"]["campaign_details"] = serialize_campaign(brief)

    recent_jobs = (
        KaggleJob.query
        .filter_by(account_persona_id=persona.id)
        .order_by(KaggleJob.created_at.desc())
        .limit(5)
        .all()
    )
    base["kaggle_jobs"] = [j.to_dict() for j in recent_jobs]
    return base


@command_bp.route("/api/v2/proxy-status", methods=["GET"])
@login_required
def api_proxy_status():
    return jsonify({"success": True, "proxy": _check_socks5_proxy_status()})


@command_bp.route("/api/v2/accounts", methods=["GET"])
@login_required
def api_list_accounts():
    migrate_db()
    uid = current_user.id if current_user and hasattr(current_user, "id") else 1
    personas = AccountPersona.query.filter_by(user_id=uid).order_by(AccountPersona.created_at.desc()).all()
    if not personas:
        personas = AccountPersona.query.order_by(AccountPersona.created_at.desc()).all()
    return jsonify({
        "success": True,
        "accounts": [_serialize_account_full(p) for p in personas],
        "kaggle_fleet": kaggle_fleet.get_fleet_summary(),
        "proxy": _check_socks5_proxy_status(),
    })


@command_bp.route("/api/v2/accounts/connect", methods=["POST"])
@login_required
def api_connect_account():
    """
    Place 2: Connect Account endpoint.
    Collects account name, content type (anime | livestream | podcast | whop),
    and conditional fields (anime name/id, streamer url).
    """
    migrate_db()
    data = request.get_json(silent=True) or request.form
    uid = current_user.id if current_user and hasattr(current_user, "id") else 1

    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"success": False, "message": "Account name is required."}), 400

    norm_ct, crew = _normalize_content_type(data.get("content_type", "anime"))
    raw_handle = (data.get("username") or name).strip().replace(" ", "")
    username = raw_handle if raw_handle.startswith("@") else f"@{raw_handle}"
    persona_id = f"acc_{uuid.uuid4().hex[:8]}"

    anime_name = (data.get("anime_name") or "").strip()
    anime_id = (data.get("anime_id") or "").strip()
    anime_audio = "dub" if (data.get("anime_audio_type") or "").lower().strip() == "dub" else "sub"
    anime_total_eps = 0

    if norm_ct == "anime":
        if not anime_id:
            return jsonify({"success": False, "message": "Anime ID number is required for anime content."}), 400
        if not anime_name:
            meta = AnimeSourceResolver().resolve_anime_metadata(anime_id)
            anime_name = meta["title"]
            anime_total_eps = meta.get("total_episodes", 0)
        elif anime_id.isdigit():
            meta = AnimeSourceResolver().resolve_anime_metadata(anime_id, fallback_name=anime_name)
            anime_total_eps = meta.get("total_episodes", 0)

    streamer_url = (data.get("streamer_url") or "").strip()
    streamer_name = (data.get("streamer_name") or "").strip()
    if norm_ct == "livestream":
        if not streamer_url:
            return jsonify({"success": False, "message": "Streamer URL is required for live streamer content."}), 400
        if not streamer_name:
            try:
                meta = StreamMonitor().resolve_channel_metadata(streamer_url)
                streamer_name = meta.get("channel_name") or meta.get("channel_handle") or "Streamer"
            except Exception:
                streamer_name = "Streamer"

    whop_id = None
    whop_name = ""
    if norm_ct == "whop":
        sel = auto_select_campaign(db.session, user_id=uid)
        if sel:
            whop_id = sel["id"]
            whop_name = sel["campaign_name"]

    yt_h = (data.get("youtube_handle") or "").strip()
    ig_h = (data.get("instagram_handle") or "").strip()
    fb_h = (data.get("facebook_handle") or "").strip()
    tt_h = (data.get("tiktok_handle") or "").strip()

    persona = AccountPersona(
        id=persona_id,
        user_id=uid,
        username=username,
        name=name,
        content_type=norm_ct,
        niche=norm_ct,
        fleet=crew,
        youtube_handle=yt_h,
        instagram_handle=ig_h,
        facebook_handle=fb_h,
        tiktok_handle=tt_h,
        anime_name=anime_name,
        anime_id=anime_id,
        anime_audio_type=anime_audio,
        anime_mode="particular",
        anime_target_episode=1,
        anime_episode_cursor=0,
        anime_total_episodes=anime_total_eps,
        streamer_name=streamer_name,
        streamer_url=streamer_url,
        stream_mode="recent",
        whop_campaign_id=whop_id,
        whop_campaign_name=whop_name,
        videos_per_day=1,
        upload_times_json='["18:00"]',
        schedule_timezone=os.getenv("DEFAULT_TIMEZONE", "Asia/Kolkata"),
        schedule_platforms="all",
        schedule_enabled=False,
    )
    db.session.add(persona)

    if norm_ct == "livestream" and streamer_url:
        try:
            meta = StreamMonitor().resolve_channel_metadata(streamer_url)
            inf = MonitoredInfluencer(
                user_id=uid,
                channel_name=streamer_name or meta["channel_name"],
                channel_handle=meta.get("channel_handle", ""),
                channel_url=meta.get("channel_url", streamer_url),
                platform=meta.get("platform", "youtube"),
                account_persona_id=persona_id,
                is_active=True,
                auto_upload=True,
            )
            db.session.add(inf)
        except Exception as inf_err:
            print(f"[COMMAND_CENTER] Influencer link notice: {inf_err}")

    db.session.commit()

    # Sync with ProfileManager so browser sessions work immediately
    try:
        from clipper.uploader.profiles_manager import ProfileManager
        ProfileManager().add_account(
            account_id=persona_id,
            name=name,
            platforms=["youtube", "instagram", "tiktok", "facebook"],
            fleet=crew,
            niche=norm_ct,
        )
    except Exception as pm_err:
        print(f"[COMMAND_CENTER] ProfileManager notice: {pm_err}")

    return jsonify({
        "success": True,
        "account": _serialize_account_full(persona),
        "message": f"Account '{name}' connected and assigned to {crew.upper()}!",
    })


@command_bp.route("/api/v2/accounts/<string:acc_id>/config", methods=["POST"])
@login_required
def api_update_account_config(acc_id):
    """Place 3: Update channel nature (content_type), handle labels, or anime/streamer/podcast/whop settings."""
    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account not found."}), 404

    data = request.get_json(silent=True) or request.form
    if data.get("content_type"):
        new_ct, new_crew = _normalize_content_type(data.get("content_type"))
        persona.content_type = new_ct
        persona.niche = new_ct
        persona.fleet = new_crew
        if new_ct == "whop" and not persona.whop_campaign_id:
            sel = auto_select_campaign(db.session, user_id=persona.user_id)
            if sel:
                persona.whop_campaign_id = sel["id"]
                persona.whop_campaign_name = sel["campaign_name"]

    norm_ct, crew = _normalize_content_type(persona.content_type)

    if data.get("name"):
        persona.name = data["name"].strip()

    for plat_field in ("youtube_handle", "instagram_handle", "facebook_handle", "tiktok_handle"):
        if plat_field in data:
            setattr(persona, plat_field, (data.get(plat_field) or "").strip())

    if norm_ct == "anime":
        if "anime_name" in data:
            persona.anime_name = (data.get("anime_name") or "").strip()
        if "anime_id" in data:
            new_id = (data.get("anime_id") or "").strip()
            if new_id and new_id != persona.anime_id:
                persona.anime_id = new_id
                meta = AnimeSourceResolver().resolve_anime_metadata(new_id, fallback_name=persona.anime_name)
                if not data.get("anime_name"):
                    persona.anime_name = meta["title"]
                persona.anime_total_episodes = meta.get("total_episodes", 0)
        if data.get("anime_audio_type") in ("sub", "dub"):
            persona.anime_audio_type = data["anime_audio_type"]
        if data.get("anime_mode") in ("particular", "popular", "sequential"):
            persona.anime_mode = data["anime_mode"]
        if data.get("anime_target_episode") is not None:
            try:
                persona.anime_target_episode = max(0, int(data["anime_target_episode"]))
            except (TypeError, ValueError):
                pass
        if data.get("anime_episode_cursor") is not None:
            try:
                persona.anime_episode_cursor = max(0, int(data["anime_episode_cursor"]))
            except (TypeError, ValueError):
                pass
        if data.get("anime_total_episodes") is not None:
            try:
                persona.anime_total_episodes = max(0, int(data["anime_total_episodes"]))
            except (TypeError, ValueError):
                pass

    elif norm_ct == "livestream":
        if "streamer_name" in data:
            persona.streamer_name = (data.get("streamer_name") or "").strip()
        if "streamer_url" in data:
            new_url = (data.get("streamer_url") or "").strip()
            persona.streamer_url = new_url
            if new_url and not data.get("streamer_name"):
                try:
                    meta = StreamMonitor().resolve_channel_metadata(new_url)
                    persona.streamer_name = meta.get("channel_name") or persona.streamer_name
                except Exception:
                    pass
            # Keep MonitoredInfluencer synced
            inf = MonitoredInfluencer.query.filter_by(account_persona_id=persona.id).first()
            if inf and new_url:
                inf.channel_url = new_url
                inf.channel_name = persona.streamer_name or inf.channel_name
        if data.get("stream_mode") in ("recent", "popular"):
            persona.stream_mode = data["stream_mode"]

    elif norm_ct == "podcast":
        if "podcast_url" in data:
            persona.podcast_url = (data.get("podcast_url") or "").strip()

    elif norm_ct == "whop":
        if data.get("reroll_campaign"):
            sel = auto_select_campaign(db.session, user_id=persona.user_id, exclude_id=persona.whop_campaign_id)
            if sel:
                persona.whop_campaign_id = sel["id"]
                persona.whop_campaign_name = sel["campaign_name"]

    db.session.commit()
    return jsonify({
        "success": True,
        "account": _serialize_account_full(persona),
        "message": f"Updated {crew.upper()} configuration for {persona.name}.",
    })


@command_bp.route("/api/v2/accounts/<string:acc_id>/schedule", methods=["POST"])
@login_required
def api_update_schedule(acc_id):
    """Place 3: Configure videos/day, upload times, timezone, and target platforms."""
    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account not found."}), 404

    data = request.get_json(silent=True) or {}
    try:
        vpd = max(1, min(12, int(data.get("videos_per_day", persona.videos_per_day or 1))))
    except (TypeError, ValueError):
        vpd = 1

    raw_times = data.get("upload_times") or ["18:00"]
    if isinstance(raw_times, str):
        raw_times = [t.strip() for t in raw_times.split(",") if t.strip()]
    clean_times = [str(t).strip() for t in raw_times if str(t).strip()][:vpd] or ["18:00"]

    persona.videos_per_day = vpd
    persona.upload_times_json = json.dumps(clean_times)
    persona.schedule_timezone = (data.get("timezone") or persona.schedule_timezone or "Asia/Kolkata").strip()
    persona.schedule_platforms = (data.get("platforms") or persona.schedule_platforms or "all").strip()
    persona.schedule_enabled = bool(data.get("enabled", True))
    db.session.commit()

    return jsonify({
        "success": True,
        "account": _serialize_account_full(persona),
        "message": f"Schedule saved: {vpd} video(s)/day at {', '.join(clean_times)}.",
    })


@command_bp.route("/api/v2/accounts/<string:acc_id>/sync-metrics", methods=["POST"])
@login_required
def api_sync_metrics(acc_id):
    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account not found."}), 404

    data = request.get_json(silent=True) or {}
    fetch_social = bool(data.get("fetch_social_profiles", False))
    telemetry = sync_account_metrics(persona, db.session, fetch_social_profiles=fetch_social)
    return jsonify({
        "success": True,
        "telemetry": telemetry,
        "account": _serialize_account_full(persona),
        "message": "Synced views, monthly total, and follower/subscriber counts.",
    })


@command_bp.route("/api/v2/accounts/<string:acc_id>/discover", methods=["GET"])
@login_required
def api_discover_content(acc_id):
    """Fetches anime episodes/popularity or streamer recent/popular VODs for preview."""
    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account not found."}), 404

    norm_ct, _ = _normalize_content_type(persona.content_type)
    if norm_ct == "anime":
        resolver = AnimeSourceResolver()
        meta = resolver.resolve_anime_metadata(persona.anime_id, fallback_name=persona.anime_name)
        popular = resolver.list_popular_episodes(persona.anime_id, limit=5)
        if meta.get("total_episodes"):
            persona.anime_total_episodes = meta["total_episodes"]
            db.session.commit()
        return jsonify({"success": True, "metadata": meta, "popular_episodes": popular})

    if norm_ct == "livestream":
        mode = request.args.get("mode", persona.stream_mode or "recent")
        fetch_mode = "viral" if mode == "popular" else "latest"
        streams = StreamMonitor().fetch_archive_or_viral_streams(persona.streamer_url, mode=fetch_mode, limit=5)
        return jsonify({"success": True, "mode": mode, "streams": streams})

    if norm_ct == "whop":
        sel = auto_select_campaign(db.session, user_id=persona.user_id)
        return jsonify({"success": True, "campaign": sel or {}})

    return jsonify({"success": True})


@command_bp.route("/api/v2/accounts/<string:acc_id>/trigger", methods=["POST"])
@login_required
def api_trigger_worker(acc_id):
    """Triggers the crew-matched Kaggle GPU worker (Luffy, Zoro, or Sanji) with dashboard inputs."""
    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account not found."}), 404

    data = request.get_json(silent=True) or {}
    norm_ct, crew = _normalize_content_type(persona.content_type)
    auto_upload = bool(data.get("auto_upload", False))
    target_platform = (data.get("target_platform") or persona.schedule_platforms or "all").strip()

    job_params = {
        "content_type": norm_ct,
        "auto_upload": auto_upload,
        "target_platform": target_platform,
        "aspect_ratio": data.get("aspect_ratio") or "9:16",
        "num_clips": int(data.get("num_clips") or 1),
    }

    if norm_ct == "anime":
        mode = data.get("anime_mode") or persona.anime_mode or "particular"
        audio_type = data.get("anime_audio_type") or persona.anime_audio_type or "sub"
        anime_id = (data.get("anime_id") or persona.anime_id or "").strip()
        anime_name = (data.get("anime_name") or persona.anime_name or "Anime").strip()

        if mode == "particular":
            ep_num = int(data.get("episode_num") or persona.anime_target_episode or 1)
            persona.anime_target_episode = ep_num
        elif mode == "popular":
            pop = AnimeSourceResolver().pick_popular_episode(anime_id)
            ep_num = int(pop.get("episode") or 1)
        else:  # sequential (0..n)
            start_ep = int(data.get("episode_num") if data.get("episode_num") is not None else (persona.anime_episode_cursor or 0))
            max_ep = int(data.get("max_episode") or persona.anime_total_episodes or 0)
            ep_num = start_ep
            if max_ep and ep_num > max_ep:
                return jsonify({"success": False, "message": f"Sequential range completed up to episode {max_ep}."}), 400

        persona.anime_mode = mode
        persona.anime_audio_type = audio_type
        db.session.commit()

        job_params.update({
            "anime_id": anime_id,
            "anime_name": anime_name,
            "anime_audio_type": audio_type,
            "anime_mode": mode,
            "episode_num": ep_num,
            "episode_locked": True,
        })

    elif norm_ct == "livestream":
        stream_mode = data.get("stream_mode") or persona.stream_mode or "recent"
        persona.stream_mode = stream_mode
        db.session.commit()
        job_params.update({
            "streamer_name": persona.streamer_name,
            "streamer_url": data.get("streamer_url") or persona.streamer_url,
            "stream_mode": stream_mode,
            "target_video_url": (data.get("target_video_url") or "").strip(),
        })

    elif norm_ct == "podcast":
        podcast_url = (data.get("podcast_url") or persona.podcast_url or "").strip()
        if not podcast_url:
            return jsonify({"success": False, "message": "Please enter a Podcast Video URL first."}), 400
        persona.podcast_url = podcast_url
        db.session.commit()
        job_params.update({"podcast_url": podcast_url})

    elif norm_ct == "whop":
        brief = CampaignBrief.query.get(persona.whop_campaign_id) if persona.whop_campaign_id else None
        if not brief:
            sel = auto_select_campaign(db.session, user_id=persona.user_id)
            campaign_dict = sel or {}
            if sel:
                persona.whop_campaign_id = sel["id"]
                persona.whop_campaign_name = sel["campaign_name"]
                db.session.commit()
        else:
            campaign_dict = serialize_campaign(brief)
        job_params.update({"whop_campaign": campaign_dict})

    res = kaggle_fleet.dispatch_job(
        crew=crew,
        account_persona=persona,
        job_params=job_params,
        db_session=db.session,
    )
    return jsonify(res), (200 if res.get("success") else 400)


@command_bp.route("/api/v2/accounts/<string:acc_id>/upload-latest", methods=["POST"])
@login_required
def api_upload_latest_clip(acc_id):
    """Uploads the newest rendered ('ready') clip for this account via AWS + Home Proxy."""
    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account not found."}), 404

    clip = (
        Clip.query
        .filter_by(account_persona_id=acc_id, status="ready")
        .order_by(Clip.created_at.desc())
        .first()
    )
    if not clip or not clip.clip_path or not os.path.exists(clip.clip_path):
        return jsonify({"success": False, "message": "No rendered 'ready' clip found on disk for this account."}), 404

    data = request.get_json(silent=True) or {}
    platform = (data.get("platform") or persona.schedule_platforms or "all").strip()

    from clipper.core.queue_manager import queue_manager
    job_id = queue_manager.enqueue("upload_job", {
        "clip_id": clip.id,
        "account_id": acc_id,
        "platform": platform,
    })
    return jsonify({
        "success": True,
        "queue_job_id": job_id,
        "clip_id": clip.id,
        "message": f"Queued '{clip.title}' for residential proxy upload on [{platform}].",
    })


@command_bp.route("/api/v2/accounts/<string:acc_id>/delete", methods=["POST", "DELETE"])
@login_required
def api_delete_account(acc_id):
    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account not found."}), 404
    db.session.delete(persona)
    db.session.commit()
    try:
        from clipper.uploader.profiles_manager import ProfileManager
        ProfileManager().delete_account(acc_id)
    except Exception:
        pass
    return jsonify({"success": True, "message": f"Account {acc_id} deleted."})
