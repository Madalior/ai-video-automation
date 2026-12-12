"""
Going Merry — Database Models
"""
from datetime import datetime
from flask_login import UserMixin
from web_app.app import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(80), unique=True, nullable=False)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    niche         = db.Column(db.String(50), default="gaming")
    niche_prompt  = db.Column(db.Text, default="")
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    social_accounts       = db.relationship("SocialAccount", backref="user", lazy=True, cascade="all, delete-orphan")
    account_personas      = db.relationship("AccountPersona", backref="user", lazy=True, cascade="all, delete-orphan")
    system_settings       = db.relationship("SystemSetting", backref="user", lazy=True, cascade="all, delete-orphan")
    clips                 = db.relationship("Clip", backref="user", lazy=True, cascade="all, delete-orphan")
    upload_jobs           = db.relationship("UploadJob", backref="user", lazy=True, cascade="all, delete-orphan")
    monitored_influencers = db.relationship("MonitoredInfluencer", backref="user", lazy=True, cascade="all, delete-orphan")
    campaign_briefs       = db.relationship("CampaignBrief", backref="user", lazy=True, cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User {self.username}>"


class AccountPersona(db.Model):
    """
    Groups and isolates multiple social media channels (YouTube, Instagram, Facebook, TikTok)
    under a specific account username / channel identity.
    Matches user requirement: 'separate the accounts that this username account have these yt, ig, fb and other platform'.
    """
    __tablename__ = "account_personas"

    id               = db.Column(db.String(50), primary_key=True)   # e.g. "acc_01", "acc_02"
    user_id          = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    username         = db.Column(db.String(80), nullable=False)     # e.g. "@SpeedViralClips"
    name             = db.Column(db.String(120), default="")        # e.g. "Speed Clips Network"
    gmail            = db.Column(db.String(120), default="")        # Linked operator Gmail address
    content_type     = db.Column(db.String(50), default="whop_content") # whop_content | upload_based
    niche            = db.Column(db.String(50), default="general")
    fleet            = db.Column(db.String(50), default="whop")
    proxy            = db.Column(db.String(250), default="")
    # Platform handles & statuses
    youtube_handle   = db.Column(db.String(120), default="")
    youtube_status   = db.Column(db.String(30), default="not_connected")    # not_connected | connected
    instagram_handle = db.Column(db.String(120), default="")
    instagram_status = db.Column(db.String(30), default="not_connected")
    facebook_handle  = db.Column(db.String(120), default="")
    facebook_status  = db.Column(db.String(30), default="not_connected")
    tiktok_handle    = db.Column(db.String(120), default="")
    tiktok_status    = db.Column(db.String(30), default="not_connected")

    # Crew Content Configuration (Luffy / Zoro / Sanji)
    anime_name            = db.Column(db.String(200), default="")
    anime_id              = db.Column(db.String(64), default="")
    anime_audio_type      = db.Column(db.String(16), default="sub")       # sub | dub
    anime_mode            = db.Column(db.String(32), default="particular")# particular | popular | sequential
    anime_target_episode  = db.Column(db.Integer, default=1)
    anime_episode_cursor  = db.Column(db.Integer, default=0)              # 0..n sequential tracker
    anime_total_episodes  = db.Column(db.Integer, default=0)

    streamer_name         = db.Column(db.String(160), default="")
    streamer_url          = db.Column(db.Text, default="")
    stream_mode           = db.Column(db.String(32), default="recent")    # recent | popular

    podcast_url           = db.Column(db.Text, default="")
    whop_campaign_id      = db.Column(db.Integer, nullable=True)
    whop_campaign_name    = db.Column(db.String(250), default="")

    # Daily Upload Schedule
    videos_per_day        = db.Column(db.Integer, default=1)
    upload_times_json     = db.Column(db.Text, default='["18:00"]')
    schedule_timezone     = db.Column(db.String(64), default="Asia/Kolkata")
    schedule_platforms    = db.Column(db.String(120), default="all")
    schedule_enabled      = db.Column(db.Boolean, default=False)
    last_scheduled_dispatch = db.Column(db.DateTime, nullable=True)

    # Cached Follower / Subscriber & Monthly Views Telemetry
    youtube_subscribers   = db.Column(db.Integer, default=0)
    instagram_followers   = db.Column(db.Integer, default=0)
    facebook_followers    = db.Column(db.Integer, default=0)
    tiktok_followers      = db.Column(db.Integer, default=0)
    monthly_views_cache   = db.Column(db.Integer, default=0)
    metrics_updated_at    = db.Column(db.DateTime, nullable=True)

    is_active        = db.Column(db.Boolean, default=True)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    clips                 = db.relationship("Clip", backref="account_persona", lazy=True)
    monitored_influencers = db.relationship("MonitoredInfluencer", backref="account_persona", lazy=True)

    def __repr__(self):
        return f"<AccountPersona {self.id} ({self.username})>"

    def to_dict(self):
        # Fetch verified disk reality (zero fantasy)
        disk_status = {}
        try:
            from clipper.uploader.platform_auth_manager import PlatformAuthManager
            disk_status = PlatformAuthManager().get_account_platform_status(self.id)
        except Exception:
            pass

        yt_info = disk_status.get("youtube", {})
        ig_info = disk_status.get("instagram", {})
        fb_info = disk_status.get("facebook", {})
        tt_info = disk_status.get("tiktok", {})

        import json as _json
        try:
            upload_times = _json.loads(self.upload_times_json or '["18:00"]')
            if not isinstance(upload_times, list):
                upload_times = ["18:00"]
        except Exception:
            upload_times = ["18:00"]

        yt_subs = max(int(yt_info.get("subscribers") or 0), int(self.youtube_subscribers or 0))
        ig_fols = int(self.instagram_followers or 0)
        fb_fols = int(self.facebook_followers or 0)
        tt_fols = int(self.tiktok_followers or 0)

        def _pick_handle(plat: str, disk_h: str, db_h: str, fallback: str) -> str:
            import re as _re
            def _is_generic(v: str) -> bool:
                s = (v or "").strip().lower()
                if not s or "profile" in s or _re.search(r"_(yt|ig|fb|tt)$", s):
                    return True
                if plat == "instagram" and _re.fullmatch(r"@?user_\d+", s):
                    return True
                if plat == "facebook" and _re.fullmatch(r"@?fb_\d+", s):
                    return True
                return False
            for cand in (db_h, disk_h):
                if cand and not _is_generic(cand):
                    return cand
            return disk_h or db_h or fallback

        monthly_views = max(int(self.monthly_views_cache or 0), int(yt_info.get("views_28d") or 0))

        return {
            "id": self.id,
            "username": self.username,
            "name": self.name or self.username,
            "gmail": self.gmail,
            "content_type": self.content_type,
            "niche": self.niche,
            "fleet": self.fleet,
            "proxy": self.proxy,
            "anime": {
                "name": self.anime_name or "",
                "id": self.anime_id or "",
                "audio_type": self.anime_audio_type or "sub",
                "mode": self.anime_mode or "particular",
                "target_episode": int(self.anime_target_episode or 1),
                "episode_cursor": int(self.anime_episode_cursor or 0),
                "total_episodes": int(self.anime_total_episodes or 0),
            },
            "streamer": {
                "name": self.streamer_name or "",
                "url": self.streamer_url or "",
                "mode": self.stream_mode or "recent",
            },
            "podcast": {
                "url": self.podcast_url or "",
            },
            "whop": {
                "campaign_id": self.whop_campaign_id,
                "campaign_name": self.whop_campaign_name or "",
            },
            "schedule": {
                "enabled": bool(self.schedule_enabled),
                "videos_per_day": int(self.videos_per_day or 1),
                "upload_times": upload_times,
                "timezone": self.schedule_timezone or "Asia/Kolkata",
                "platforms": self.schedule_platforms or "all",
                "last_dispatch": self.last_scheduled_dispatch.isoformat() if self.last_scheduled_dispatch else None,
            },
            "metrics": {
                "youtube_subscribers": yt_subs,
                "instagram_followers": ig_fols,
                "facebook_followers": fb_fols,
                "tiktok_followers": tt_fols,
                "total_followers": yt_subs + ig_fols + fb_fols + tt_fols,
                "monthly_views": monthly_views,
                "updated_at": self.metrics_updated_at.isoformat() if self.metrics_updated_at else None,
            },
            "platforms": {
                "youtube": {
                    "handle": _pick_handle("youtube", yt_info.get("handle", ""), self.youtube_handle or "", f"{self.username}_yt"),
                    "status": "connected" if yt_info.get("connected") else "not_connected",
                    "connected": yt_info.get("connected", False),
                    "channel_title": yt_info.get("channel_title", ""),
                    "subscribers": yt_subs
                },
                "instagram": {
                    "handle": _pick_handle("instagram", ig_info.get("handle", ""), self.instagram_handle or "", f"{self.username}_ig"),
                    "status": "connected" if ig_info.get("connected") else "not_connected",
                    "connected": ig_info.get("connected", False),
                    "followers": ig_fols
                },
                "facebook": {
                    "handle": _pick_handle("facebook", fb_info.get("handle", ""), self.facebook_handle or "", f"{self.username}_fb"),
                    "status": "connected" if fb_info.get("connected") else "not_connected",
                    "connected": fb_info.get("connected", False),
                    "followers": fb_fols
                },
                "tiktok": {
                    "handle": _pick_handle("tiktok", tt_info.get("handle", ""), self.tiktok_handle or "", f"{self.username}_tt"),
                    "status": "connected" if tt_info.get("connected") else "not_connected",
                    "connected": tt_info.get("connected", False),
                    "followers": tt_fols
                },
            },
            "is_active": self.is_active,
            "clips_count": len(self.clips) if self.clips else 0,
            "monitored_influencers": [
                {
                    "id": inf.id,
                    "channel_name": inf.channel_name,
                    "channel_handle": inf.channel_handle,
                    "platform": inf.platform,
                    "is_active": inf.is_active
                }
                for inf in self.monitored_influencers
            ] if self.monitored_influencers else []
        }


class SystemSetting(db.Model):
    """
    Key-value store for user/system configuration (e.g. viral view criteria, Telegram credentials).
    """
    __tablename__ = "system_settings"

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    key        = db.Column(db.String(100), nullable=False)
    value      = db.Column(db.Text, default="")
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<SystemSetting {self.key}={self.value[:20]}>"


class SocialAccount(db.Model):
    __tablename__ = "social_accounts"

    id             = db.Column(db.Integer, primary_key=True)
    user_id        = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    platform       = db.Column(db.String(20), nullable=False)  # instagram, tiktok, youtube, facebook
    channel_name   = db.Column(db.String(120), default="")
    channel_id     = db.Column(db.String(120), default="")
    follower_count = db.Column(db.Integer, default=0)
    cookies_json   = db.Column(db.Text, default="")             # encrypted browser cookies
    is_active      = db.Column(db.Boolean, default=True)
    added_at       = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<SocialAccount {self.platform} ({self.channel_name}) for user {self.user_id}>"


class MonitoredInfluencer(db.Model):
    """
    Influencers / Creators that Going Merry follows and monitors daily for completed livestreams.
    """
    __tablename__ = "monitored_influencers"

    id              = db.Column(db.Integer, primary_key=True)
    user_id         = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    channel_name    = db.Column(db.String(120), nullable=False)   # e.g. "IShowSpeed"
    channel_handle  = db.Column(db.String(120), default="")       # e.g. "@IShowSpeed"
    channel_url     = db.Column(db.Text, nullable=False)          # streams tab or channel url
    platform        = db.Column(db.String(30), default="youtube") # youtube | twitch | kick
    is_active       = db.Column(db.Boolean, default=True)
    num_clips       = db.Column(db.Integer, default=5)            # Clips to generate per stream
    target_platform = db.Column(db.String(30), default="all")     # all | tiktok | shorts | reels
    auto_upload     = db.Column(db.Boolean, default=True)
    last_checked_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_stream_id  = db.Column(db.String(100), default="")
    account_persona_id = db.Column(db.String(50), db.ForeignKey("account_personas.id"), nullable=True)
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    streams = db.relationship("ProcessedStream", backref="influencer", lazy=True, cascade="all, delete-orphan")

    def __repr__(self):
        return f"<MonitoredInfluencer {self.channel_name} ({self.platform})>"

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "channel_name": self.channel_name,
            "channel_handle": self.channel_handle,
            "channel_url": self.channel_url,
            "platform": self.platform,
            "is_active": self.is_active,
            "num_clips": self.num_clips,
            "target_platform": self.target_platform,
            "auto_upload": self.auto_upload,
            "account_persona_id": self.account_persona_id,
            "account_persona_username": self.account_persona.username if self.account_persona else None,
            "last_checked_at": self.last_checked_at.isoformat() if self.last_checked_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class ProcessedStream(db.Model):
    """
    Individual completed livestreams fetched by StreamMonitor to prevent duplicate processing.
    """
    __tablename__ = "processed_streams"

    id                 = db.Column(db.Integer, primary_key=True)
    influencer_id      = db.Column(db.Integer, db.ForeignKey("monitored_influencers.id"), nullable=False)
    account_persona_id = db.Column(db.String(50), nullable=True)
    stream_id          = db.Column(db.String(100), nullable=False)     # YouTube video ID or Twitch VOD ID
    stream_title       = db.Column(db.String(250), default="")
    stream_url         = db.Column(db.Text, nullable=False)
    duration           = db.Column(db.Float, default=0.0)
    status             = db.Column(db.String(30), default="queued")    # queued | processing | completed | failed
    clip_count         = db.Column(db.Integer, default=0)
    created_at         = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at       = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return f"<ProcessedStream {self.stream_id} - {self.status}>"


class Clip(db.Model):
    __tablename__ = "clips"

    id             = db.Column(db.Integer, primary_key=True)
    user_id        = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    source_url     = db.Column(db.Text, nullable=False)
    clip_path      = db.Column(db.Text, default="")
    title          = db.Column(db.String(200), default="")
    hook           = db.Column(db.Text, default="")
    score          = db.Column(db.Integer, default=0)
    start_time     = db.Column(db.Float, default=0.0)
    end_time       = db.Column(db.Float, default=0.0)
    duration       = db.Column(db.Float, default=0.0)
    hashtags       = db.Column(db.Text, default="")   # JSON list
    status         = db.Column(db.String(20), default="processing")  # processing | ready | uploading | posted | failed
    post_url       = db.Column(db.Text, default="")   # Live URL on YouTube/TikTok/Reels
    views          = db.Column(db.Integer, default=0)
    likes          = db.Column(db.Integer, default=0)
    comments       = db.Column(db.Integer, default=0)
    shares         = db.Column(db.Integer, default=0)
    scheduled_time = db.Column(db.String(30), default="")
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)
    last_tracked_at= db.Column(db.DateTime, nullable=True)

    # Multi-account persona & Viral tracking
    account_persona_id   = db.Column(db.String(50), db.ForeignKey("account_personas.id"), nullable=True)
    platform             = db.Column(db.String(30), default="youtube")
    crew                 = db.Column(db.String(20), default="luffy")
    kaggle_job_id        = db.Column(db.String(64), default="")
    drive_folder_id      = db.Column(db.String(120), default="")
    drive_url            = db.Column(db.Text, default="")
    metadata_json        = db.Column(db.Text, default="")
    published_at         = db.Column(db.DateTime, nullable=True)
    is_viral             = db.Column(db.Boolean, default=False)
    viral_criteria_views = db.Column(db.Integer, default=1000)
    viral_alert_sent     = db.Column(db.Boolean, default=False)
    viral_notified_at    = db.Column(db.DateTime, nullable=True)

    # Relationships
    upload_jobs = db.relationship("UploadJob", backref="clip", lazy=True, cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Clip {self.title[:30]} score={self.score}>"


class UploadJob(db.Model):
    __tablename__ = "upload_jobs"

    id          = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    clip_id     = db.Column(db.Integer, db.ForeignKey("clips.id"), nullable=False)
    platform    = db.Column(db.String(20), nullable=False)  # instagram, tiktok, youtube, facebook
    caption     = db.Column(db.Text, default="")
    status      = db.Column(db.String(20), default="pending")  # pending | uploading | done | failed
    error_msg   = db.Column(db.Text, default="")
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)
    uploaded_at = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return f"<UploadJob {self.platform} status={self.status}>"


class CampaignBrief(db.Model):
    """
    Structured extraction of a Whop Content Rewards campaign.
    Contains every requirement the AI browser agent read from the campaign page.
    """
    __tablename__ = "campaign_briefs"

    id                    = db.Column(db.Integer, primary_key=True)
    user_id               = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    campaign_name         = db.Column(db.String(250), nullable=False)
    campaign_url          = db.Column(db.Text, nullable=False)
    cpm_rate              = db.Column(db.Float, default=1.0)         # $ per 1000 views
    budget_remaining      = db.Column(db.Float, default=0.0)         # $ left in bounty pool
    # Source material
    source_video_links    = db.Column(db.Text, default="[]")         # JSON list of URLs
    # Content requirements
    required_hashtags     = db.Column(db.Text, default="[]")         # JSON list e.g. ["#brand", "#ad"]
    required_sound_name   = db.Column(db.String(250), default="")    # Name of required TikTok sound
    required_sound_url    = db.Column(db.Text, default="")           # URL to download the sound
    sound_volume_level    = db.Column(db.String(50), default="")     # e.g. "70%", "background", "full"
    min_duration_sec      = db.Column(db.Integer, default=15)
    max_duration_sec      = db.Column(db.Integer, default=90)
    # Audience demographics
    tier1_enabled         = db.Column(db.Boolean, default=False)
    tier1_min_pct         = db.Column(db.Integer, default=40)        # 40% Tier-1 country views
    tier1_countries       = db.Column(db.Text, default='["US","UK","CA","AU","NZ","DE","FR"]')
    # Verification
    verification_required = db.Column(db.Boolean, default=False)     # TikTok Video Pre-Check
    analytics_screenshot  = db.Column(db.Boolean, default=False)     # Needs demographic screenshot
    # Posting rules
    posting_platforms     = db.Column(db.Text, default='["tiktok","youtube_shorts","instagram_reels"]')
    forbidden_content     = db.Column(db.Text, default="[]")         # JSON list of banned topics
    keep_public_days      = db.Column(db.Integer, default=90)        # Keep post visible X days
    additional_notes      = db.Column(db.Text, default="")           # Free-text extra rules
    # Status tracking
    status                = db.Column(db.String(30), default="active")  # active | paused | depleted | completed
    clips_submitted       = db.Column(db.Integer, default=0)
    total_views_earned    = db.Column(db.Integer, default=0)
    total_earnings        = db.Column(db.Float, default=0.0)
    created_at            = db.Column(db.DateTime, default=datetime.utcnow)
    last_scanned_at       = db.Column(db.DateTime, nullable=True)

    # Relationships
    submissions = db.relationship("CampaignSubmission", backref="campaign", lazy=True, cascade="all, delete-orphan")

    def __repr__(self):
        return f"<CampaignBrief {self.campaign_name} CPM=${self.cpm_rate}>"


class CampaignSubmission(db.Model):
    """
    Tracks each individual clip submitted to a Whop campaign.
    Records the live post URL, submission status, and view count.
    """
    __tablename__ = "campaign_submissions"

    id              = db.Column(db.Integer, primary_key=True)
    campaign_id     = db.Column(db.Integer, db.ForeignKey("campaign_briefs.id"), nullable=False)
    clip_id         = db.Column(db.Integer, db.ForeignKey("clips.id"), nullable=True)
    platform        = db.Column(db.String(30), nullable=False)        # tiktok | youtube_shorts | instagram_reels
    live_post_url   = db.Column(db.Text, default="")                  # The actual TikTok/YT/IG link
    whop_status     = db.Column(db.String(30), default="pending")     # pending | submitted | approved | rejected
    rejection_reason= db.Column(db.Text, default="")
    views_at_submit = db.Column(db.Integer, default=0)
    earnings        = db.Column(db.Float, default=0.0)
    screenshot_path = db.Column(db.Text, default="")                  # Path to analytics screenshot
    submitted_at    = db.Column(db.DateTime, nullable=True)
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<CampaignSubmission {self.platform} {self.whop_status}>"


class TaskQueueItem(db.Model):
    """
    Persistent message queue table corresponding to the REDIS layer in architecture_flowchart.md.
    Provides bulletproof FIFO job queuing whether Redis is running or using local SQLite fallback.
    """
    __tablename__ = "task_queue_items"

    id           = db.Column(db.Integer, primary_key=True)
    job_id       = db.Column(db.String(64), unique=True, nullable=False)
    job_type     = db.Column(db.String(32), nullable=False)  # clip_job | stream_job | whop_job
    payload_json = db.Column(db.Text, nullable=False, default="{}")
    status       = db.Column(db.String(24), default="queued") # queued | processing | completed | failed
    priority     = db.Column(db.Integer, default=0)
    result_json  = db.Column(db.Text, default="{}")
    error_msg    = db.Column(db.Text, default="")
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)
    started_at   = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return f"<TaskQueueItem {self.job_id} ({self.job_type}) [{self.status}]>"


class LoginAttempt(db.Model):
    """
    Tracks failed passcode attempts by client IP to enforce a strict 3-attempt lock gate.
    """
    __tablename__ = "login_attempts"

    id              = db.Column(db.Integer, primary_key=True)
    ip_address      = db.Column(db.String(64), unique=True, nullable=False)
    failed_attempts = db.Column(db.Integer, default=0)
    locked_until    = db.Column(db.DateTime, nullable=True)
    last_attempt_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<LoginAttempt {self.ip_address} fails={self.failed_attempts}>"


class KaggleJob(db.Model):
    """
    Tracks remote GPU rendering missions dispatched to the 3 crew Kaggle accounts
    (Luffy = Anime, Zoro = Streams, Sanji = Podcasts & Whop).
    """
    __tablename__ = "kaggle_jobs"

    id                 = db.Column(db.Integer, primary_key=True)
    job_id             = db.Column(db.String(64), unique=True, nullable=False)
    account_persona_id = db.Column(db.String(50), db.ForeignKey("account_personas.id"), nullable=True)
    crew               = db.Column(db.String(20), nullable=False)        # luffy | zoro | sanji
    kaggle_account     = db.Column(db.String(120), default="")
    kaggle_kernel_slug = db.Column(db.String(200), default="")
    payload_json       = db.Column(db.Text, nullable=False, default="{}")
    status             = db.Column(db.String(30), default="queued")      # queued | pushed | running | rendered | uploaded | failed
    stage_message      = db.Column(db.String(250), default="")
    output_video_path  = db.Column(db.Text, default="")
    error_msg          = db.Column(db.Text, default="")
    created_at         = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at         = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at       = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return f"<KaggleJob {self.job_id} crew={self.crew} status={self.status}>"

    def to_dict(self):
        return {
            "job_id": self.job_id,
            "account_persona_id": self.account_persona_id,
            "crew": self.crew,
            "kaggle_account": self.kaggle_account,
            "kaggle_kernel_slug": self.kaggle_kernel_slug,
            "status": self.status,
            "stage_message": self.stage_message,
            "output_video_path": self.output_video_path,
            "error_msg": self.error_msg,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


def seed_master_user(username: str = "admin", password: str = "Booma@07", email: str = "captain@goingmerry.ai") -> User:
    """
    Ensures master account exists matching flowchart credentials (default password: Booma@07).
    """
    from web_app.app import bcrypt
    user = User.query.filter_by(username=username).first()
    if not user:
        pw_hash = bcrypt.generate_password_hash(password).decode("utf-8")
        user = User(username=username, email=email, password_hash=pw_hash)
        db.session.add(user)
        db.session.commit()
        print(f"[AUTH] Master user '{username}' seeded successfully.")
    return user


def migrate_db():
    """
    Safely ensures all required tables and columns exist in SQLite without data loss.
    """
    from web_app.app import app, db
    import json
    import os

    with app.app_context():
        db.create_all()
        try:
            conn = db.engine.raw_connection()
            cur = conn.cursor()
            
            # Check clips columns
            cur.execute("PRAGMA table_info(clips)")
            existing_clip_cols = {row[1] for row in cur.fetchall()}
            clip_cols = [
                ("post_url", "TEXT DEFAULT ''"),
                ("views", "INTEGER DEFAULT 0"),
                ("likes", "INTEGER DEFAULT 0"),
                ("comments", "INTEGER DEFAULT 0"),
                ("shares", "INTEGER DEFAULT 0"),
                ("scheduled_time", "TEXT DEFAULT ''"),
                ("last_tracked_at", "DATETIME"),
                ("account_persona_id", "VARCHAR(50) DEFAULT ''"),
                ("is_viral", "BOOLEAN DEFAULT 0"),
                ("viral_criteria_views", "INTEGER DEFAULT 1000"),
                ("viral_alert_sent", "BOOLEAN DEFAULT 0"),
                ("viral_notified_at", "DATETIME"),
                ("platform", "VARCHAR(30) DEFAULT 'youtube'"),
                ("crew", "VARCHAR(20) DEFAULT 'luffy'"),
                ("kaggle_job_id", "VARCHAR(64) DEFAULT ''"),
                ("drive_folder_id", "VARCHAR(120) DEFAULT ''"),
                ("drive_url", "TEXT DEFAULT ''"),
                ("metadata_json", "TEXT DEFAULT ''"),
                ("published_at", "DATETIME"),
            ]
            for col_name, col_def in clip_cols:
                if col_name not in existing_clip_cols:
                    cur.execute(f"ALTER TABLE clips ADD COLUMN {col_name} {col_def}")

            # Check social_accounts columns
            cur.execute("PRAGMA table_info(social_accounts)")
            existing_acc_cols = {row[1] for row in cur.fetchall()}
            acc_cols = [
                ("channel_name", "VARCHAR(120) DEFAULT ''"),
                ("channel_id", "VARCHAR(120) DEFAULT ''"),
                ("follower_count", "INTEGER DEFAULT 0"),
            ]
            for col_name, col_def in acc_cols:
                if col_name not in existing_acc_cols:
                    cur.execute(f"ALTER TABLE social_accounts ADD COLUMN {col_name} {col_def}")

            # Check account_personas columns
            cur.execute("PRAGMA table_info(account_personas)")
            existing_persona_cols = {row[1] for row in cur.fetchall()}
            persona_cols = [
                ("gmail", "VARCHAR(120) DEFAULT ''"),
                ("content_type", "VARCHAR(50) DEFAULT 'whop_content'"),
                ("anime_name", "VARCHAR(200) DEFAULT ''"),
                ("anime_id", "VARCHAR(64) DEFAULT ''"),
                ("anime_audio_type", "VARCHAR(16) DEFAULT 'sub'"),
                ("anime_mode", "VARCHAR(32) DEFAULT 'particular'"),
                ("anime_target_episode", "INTEGER DEFAULT 1"),
                ("anime_episode_cursor", "INTEGER DEFAULT 0"),
                ("anime_total_episodes", "INTEGER DEFAULT 0"),
                ("streamer_name", "VARCHAR(160) DEFAULT ''"),
                ("streamer_url", "TEXT DEFAULT ''"),
                ("stream_mode", "VARCHAR(32) DEFAULT 'recent'"),
                ("podcast_url", "TEXT DEFAULT ''"),
                ("whop_campaign_id", "INTEGER"),
                ("whop_campaign_name", "VARCHAR(250) DEFAULT ''"),
                ("videos_per_day", "INTEGER DEFAULT 1"),
                ("upload_times_json", "TEXT DEFAULT '[\"18:00\"]'"),
                ("schedule_timezone", "VARCHAR(64) DEFAULT 'Asia/Kolkata'"),
                ("schedule_platforms", "VARCHAR(120) DEFAULT 'all'"),
                ("schedule_enabled", "BOOLEAN DEFAULT 0"),
                ("last_scheduled_dispatch", "DATETIME"),
                ("youtube_subscribers", "INTEGER DEFAULT 0"),
                ("instagram_followers", "INTEGER DEFAULT 0"),
                ("facebook_followers", "INTEGER DEFAULT 0"),
                ("tiktok_followers", "INTEGER DEFAULT 0"),
                ("monthly_views_cache", "INTEGER DEFAULT 0"),
                ("metrics_updated_at", "DATETIME"),
            ]
            for col_name, col_def in persona_cols:
                if col_name not in existing_persona_cols:
                    cur.execute(f"ALTER TABLE account_personas ADD COLUMN {col_name} {col_def}")

            # Check monitored_influencers columns
            cur.execute("PRAGMA table_info(monitored_influencers)")
            existing_inf_cols = {row[1] for row in cur.fetchall()}
            if "account_persona_id" not in existing_inf_cols:
                cur.execute("ALTER TABLE monitored_influencers ADD COLUMN account_persona_id VARCHAR(50) DEFAULT ''")

            # Check processed_streams columns
            cur.execute("PRAGMA table_info(processed_streams)")
            existing_ps_cols = {row[1] for row in cur.fetchall()}
            if "account_persona_id" not in existing_ps_cols:
                cur.execute("ALTER TABLE processed_streams ADD COLUMN account_persona_id VARCHAR(50) DEFAULT ''")

            # Auto-link unassigned influencers to first follow_influencer persona if available
            cur.execute("SELECT id FROM account_personas WHERE content_type = 'follow_influencer' LIMIT 1")
            influencer_persona = cur.fetchone()
            if influencer_persona:
                persona_id_val = influencer_persona[0]
                cur.execute("UPDATE monitored_influencers SET account_persona_id = ? WHERE account_persona_id IS NULL OR account_persona_id = ''", (persona_id_val,))
                cur.execute("UPDATE processed_streams SET account_persona_id = ? WHERE account_persona_id IS NULL OR account_persona_id = ''", (persona_id_val,))

            conn.commit()
            conn.close()

            # Seed default AccountPersona and SystemSetting if missing
            first_user = User.query.first()
            if first_user:
                # Seed system settings if missing
                setting_keys = {
                    "viral_views_criteria": "1000",
                    "telegram_bot_token": os.getenv("TELEGRAM_BOT_TOKEN", ""),
                    "telegram_chat_id": os.getenv("TELEGRAM_CHAT_ID", ""),
                }
                for k, v in setting_keys.items():
                    existing_s = SystemSetting.query.filter_by(user_id=first_user.id, key=k).first()
                    if not existing_s:
                        db.session.add(SystemSetting(user_id=first_user.id, key=k, value=v))

                db.session.commit()

        except Exception as e:
            print(f"[DB] Migration notice: {e}")


def authenticate_credentials(username: str, password: str) -> bool:
    """
    Validates credentials against database users and flowchart password requirement.
    Matches Flowchart Node: 'create a USERNAME and password must be: Booma@07'
    """
    from web_app.app import bcrypt
    if not username or not password:
        return False
    
    migrate_db()

    # Check against database
    clean_user = username.strip().lower()
    email_candidate = clean_user if "@" in clean_user else f"{clean_user}@goingmerry.ai"
    user = User.query.filter(
        (User.username == clean_user) | 
        (User.email == clean_user) | 
        (User.email == email_candidate)
    ).first()
    
    if user:
        if bcrypt.check_password_hash(user.password_hash, password):
            return True
        # Flowchart rule: If master password Booma@07 is provided, sync password and authenticate
        if password == "Booma@07":
            user.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")
            try:
                db.session.commit()
                return True
            except Exception:
                db.session.rollback()
                return False
        return False

    # New user: If password is Booma@07, automatically create and authenticate
    if password == "Booma@07":
        pw_hash = bcrypt.generate_password_hash(password).decode("utf-8")
        actual_email = email_candidate
        if User.query.filter_by(email=actual_email).first():
            import time
            actual_email = f"{clean_user}_{int(time.time())}@goingmerry.ai"
        new_user = User(username=clean_user, email=actual_email, password_hash=pw_hash)
        db.session.add(new_user)
        try:
            db.session.commit()
            print(f"[AUTH] Flowchart user '{clean_user}' created and authenticated.")
            return True
        except Exception:
            db.session.rollback()
            return False

    return False
