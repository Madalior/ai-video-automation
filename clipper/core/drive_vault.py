"""
Going Merry — Google Drive Vault & Per-Channel Platform Metadata Generator
==========================================================================
1. Generates tailored Title, Description, Tags, and Hashtags per platform
   (YouTube Shorts, Instagram Reels, Facebook Reels, TikTok) explicitly tagged
   with the target channel/account persona.
2. Uploads finished MP4 + metadata.json into structured Google Drive folders:
     GoingMerry_Queue / <account_id>__<channel_slug> / <clip_tag> /
3. Lets the local PC pull waiting videos + metadata from Drive whenever ready
   to schedule/upload and moves completed folders to GoingMerry_Done.
"""

import io
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
GDRIVE_TOKEN_PATH = PROJECT_ROOT / "youtube_tokens" / "gdrive_token.json"
CLIENT_SECRETS_PATH = PROJECT_ROOT / "client_secrets.json"
DRIVE_STAGING_ROOT = PROJECT_ROOT / "output" / "drive_queue"

GDRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.file"]
QUEUE_ROOT_NAME = "GoingMerry_Queue"
DONE_ROOT_NAME = "GoingMerry_Done"


def _slug(text: str, max_len: int = 42) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "_", (text or "").strip()).strip("_")
    return (clean or "item")[:max_len]


def _extract_json_block(raw: str) -> Optional[Dict[str, Any]]:
    if not raw:
        return None
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    else:
        brace = re.search(r"(\{.*\})", text, re.DOTALL)
        if brace:
            text = brace.group(1)
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


def generate_channel_metadata(
    persona: Any,
    base_title: str,
    crew: str = "luffy",
    source_url: str = "",
    whop_campaign: Optional[Dict[str, Any]] = None,
    clip_id: Optional[int] = None,
    extra_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Produces channel-bound, platform-specific upload metadata (YouTube title/desc/tags,
    Instagram/Facebook/TikTok captions/hashtags) with AI + deterministic fallback.
    """
    extra = extra_meta or {}
    if isinstance(persona, dict):
        acc_id = str(persona.get("id") or "default")
        acc_name = str(persona.get("name") or persona.get("username") or acc_id)
        yt_handle = str(persona.get("youtube_handle") or "")
        ig_handle = str(persona.get("instagram_handle") or "")
        fb_handle = str(persona.get("facebook_handle") or "")
        tt_handle = str(persona.get("tiktok_handle") or "")
        niche = str(persona.get("niche") or "general")
        content_type = str(persona.get("content_type") or crew)
        sched_plats = str(persona.get("schedule_platforms") or "all")
        anime_name = str(persona.get("anime_name") or "")
        streamer_name = str(persona.get("streamer_name") or "")
    else:
        acc_id = str(getattr(persona, "id", None) or "default")
        acc_name = str(getattr(persona, "name", None) or getattr(persona, "username", None) or acc_id)
        yt_handle = str(getattr(persona, "youtube_handle", "") or "")
        ig_handle = str(getattr(persona, "instagram_handle", "") or "")
        fb_handle = str(getattr(persona, "facebook_handle", "") or "")
        tt_handle = str(getattr(persona, "tiktok_handle", "") or "")
        niche = str(getattr(persona, "niche", "general") or "general")
        content_type = str(getattr(persona, "content_type", crew) or crew)
        sched_plats = str(getattr(persona, "schedule_platforms", "all") or "all")
        anime_name = str(getattr(persona, "anime_name", "") or "")
        streamer_name = str(getattr(persona, "streamer_name", "") or "")

    whop = whop_campaign or {}
    req_tags = [str(t).lstrip("#").strip() for t in (whop.get("required_hashtags") or []) if str(t).strip()]
    req_bio = str(whop.get("required_bio_link") or "").strip()
    clean_title = re.sub(r"\s+", " ", (base_title or f"{acc_name} Clip").strip())[:90]

    # Deterministic baseline guarantees valid metadata even offline
    crew_tags = {
        "luffy": ["anime", "animeedits", "shorts", "viral", "amv"],
        "zoro": ["livestream", "clips", "gaming", "funny", "shorts"],
        "sanji": ["podcast", "clips", "motivation", "mindset", "shorts"],
    }.get(crew.lower(), ["shorts", "viral", "clips"])
    if anime_name:
        crew_tags.insert(0, re.sub(r"[^a-zA-Z0-9]", "", anime_name.lower()))
    if streamer_name:
        crew_tags.insert(0, re.sub(r"[^a-zA-Z0-9]", "", streamer_name.lower()))

    merged_tags = []
    for t in req_tags + crew_tags:
        tl = t.lower().strip()
        if tl and tl not in merged_tags:
            merged_tags.append(tl)

    yt_title = clean_title if "#shorts" in clean_title.lower() else f"{clean_title[:82]} #Shorts"
    yt_desc = (
        f"{clean_title}\n\n"
        f"Channel: {yt_handle or acc_name}\n"
        + (f"Link: {req_bio}\n" if req_bio else "")
        + "\n"
        + " ".join(f"#{t}" for t in merged_tags[:8])
    ).strip()

    ai_meta: Optional[Dict[str, Any]] = None
    try:
        from thousand_sunny.utils.llm_router import call_llm_with_fallback
        context_lines = [
            f"Crew: {crew}",
            f"Channel/Brand Name: {acc_name}",
            f"Niche/Content Type: {niche} / {content_type}",
            f"Clip Title Hint: {clean_title}",
        ]
        if anime_name:
            context_lines.append(f"Anime: {anime_name} (Episode {extra.get('episode_num', '')} {extra.get('audio_type', '')})")
        if streamer_name:
            context_lines.append(f"Streamer: {streamer_name}")
        if whop.get("campaign_name"):
            context_lines.append(f"Whop Campaign: {whop.get('campaign_name')} | Required hashtags: {req_tags} | Link: {req_bio}")

        prompt = (
            "Create social media upload metadata as strict JSON only (no markdown outside JSON).\n"
            "Target schema:\n"
            "{\n"
            '  "youtube": {"title": "<=92 chars punchy title ending with #Shorts", "description": "2-4 line engaging SEO description + hashtags", "tags": ["8 to 12 concise tags without #"]},\n'
            '  "instagram": {"caption": "engaging hook + CTA (without hashtags block)", "hashtags": ["10 to 14 hashtags without #"]},\n'
            '  "facebook": {"caption": "conversational Reels hook + CTA", "hashtags": ["5 to 8 hashtags without #"]},\n'
            '  "tiktok": {"caption": "short viral TikTok hook", "hashtags": ["5 to 8 hashtags without #"]}\n'
            "}\n\nContext:\n" + "\n".join(context_lines)
        )
        raw = call_llm_with_fallback(
            [{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=700,
            timeout=12.0,
        )
        ai_meta = _extract_json_block(raw)
    except Exception:
        ai_meta = None

    def _clean_tags(raw_list: Any, fallback: List[str], limit: int) -> List[str]:
        out: List[str] = list(req_tags)
        if isinstance(raw_list, list):
            for item in raw_list:
                s = re.sub(r"[^a-zA-Z0-9_]", "", str(item).lstrip("#").strip()).lower()
                if s and s not in out:
                    out.append(s)
        for fb in fallback:
            if fb not in out:
                out.append(fb)
        return out[:limit]

    yt_block = (ai_meta or {}).get("youtube") if isinstance((ai_meta or {}).get("youtube"), dict) else {}
    ig_block = (ai_meta or {}).get("instagram") if isinstance((ai_meta or {}).get("instagram"), dict) else {}
    fb_block = (ai_meta or {}).get("facebook") if isinstance((ai_meta or {}).get("facebook"), dict) else {}
    tt_block = (ai_meta or {}).get("tiktok") if isinstance((ai_meta or {}).get("tiktok"), dict) else {}

    final_yt_title = str(yt_block.get("title") or yt_title).strip()[:98]
    if "#short" not in final_yt_title.lower():
        final_yt_title = f"{final_yt_title[:89]} #Shorts"

    return {
        "schema_version": 1,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "clip_id": clip_id,
        "crew": crew,
        "source_url": source_url,
        "target_account": {
            "account_id": acc_id,
            "channel_name": acc_name,
            "schedule_platforms": sched_plats,
            "handles": {
                "youtube": yt_handle,
                "instagram": ig_handle,
                "facebook": fb_handle,
                "tiktok": tt_handle,
            },
        },
        "youtube": {
            "title": final_yt_title,
            "description": str(yt_block.get("description") or yt_desc).strip()[:4500],
            "tags": _clean_tags(yt_block.get("tags"), merged_tags, 12),
            "privacy": "public",
        },
        "instagram": {
            "caption": str(ig_block.get("caption") or clean_title).strip()[:1800],
            "hashtags": _clean_tags(ig_block.get("hashtags"), merged_tags + ["reels", "fyp"], 14),
        },
        "facebook": {
            "caption": str(fb_block.get("caption") or clean_title).strip()[:1800],
            "hashtags": _clean_tags(fb_block.get("hashtags"), merged_tags[:8] + ["reels"], 8),
        },
        "tiktok": {
            "caption": str(tt_block.get("caption") or clean_title).strip()[:1800],
            "hashtags": _clean_tags(tt_block.get("hashtags"), merged_tags[:6] + ["fyp"], 8),
        },
    }


def _get_drive_service():
    if not GDRIVE_TOKEN_PATH.exists():
        return None
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(str(GDRIVE_TOKEN_PATH), GDRIVE_SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            GDRIVE_TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
            GDRIVE_TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
        else:
            return None
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def is_drive_configured() -> bool:
    try:
        return _get_drive_service() is not None
    except Exception:
        return False


def authorize_drive_interactive() -> Path:
    """Runs one-time browser OAuth on local PC and saves youtube_tokens/gdrive_token.json."""
    if not CLIENT_SECRETS_PATH.exists():
        raise FileNotFoundError(f"Missing {CLIENT_SECRETS_PATH}")
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS_PATH), GDRIVE_SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    GDRIVE_TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    GDRIVE_TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    return GDRIVE_TOKEN_PATH


def _ensure_drive_folder(service, name: str, parent_id: Optional[str] = None) -> str:
    safe_name = name.replace("'", "\\'")
    q = f"name = '{safe_name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    if parent_id:
        q += f" and '{parent_id}' in parents"
    else:
        q += " and 'root' in parents"
    res = service.files().list(q=q, spaces="drive", fields="files(id, name)", pageSize=5).execute()
    files = res.get("files") or []
    if files:
        return files[0]["id"]
    body: Dict[str, Any] = {
        "name": name,
        "mimeType": "application/vnd.google-apps.folder",
    }
    if parent_id:
        body["parents"] = [parent_id]
    created = service.files().create(body=body, fields="id").execute()
    return created["id"]


def _upload_drive_file(service, local_path: Path, folder_id: str, mime_type: str) -> Dict[str, Any]:
    from googleapiclient.http import MediaFileUpload
    media = MediaFileUpload(str(local_path), mimetype=mime_type, resumable=True)
    body = {"name": local_path.name, "parents": [folder_id]}
    return service.files().create(body=body, media_body=media, fields="id, webViewLink").execute()


def upload_clip_to_drive(video_path: str | Path, metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Stages <video>.mp4 + metadata.json locally and uploads both to Google Drive under:
      GoingMerry_Queue / <account_id>__<channel_name> / <clip_tag> /
    Never raises if Drive isn't authorized yet; returns staging details cleanly.
    """
    src_video = Path(video_path)
    if not src_video.exists():
        raise FileNotFoundError(f"Rendered video missing: {src_video}")

    acct = metadata.get("target_account") or {}
    acc_id = str(acct.get("account_id") or "default")
    ch_name = str(acct.get("channel_name") or acc_id)
    yt_title = str((metadata.get("youtube") or {}).get("title") or src_video.stem)
    clip_id = metadata.get("clip_id") or int(datetime.utcnow().timestamp())

    acc_folder_name = f"{_slug(acc_id, 24)}__{_slug(ch_name, 30)}"
    clip_folder_name = f"{clip_id}_{_slug(yt_title, 40)}"

    staging_dir = DRIVE_STAGING_ROOT / acc_folder_name / clip_folder_name
    staging_dir.mkdir(parents=True, exist_ok=True)
    staged_video = staging_dir / src_video.name
    if src_video.resolve() != staged_video.resolve():
        shutil.copy2(src_video, staged_video)
    staged_meta = staging_dir / "metadata.json"
    staged_meta.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    staged_copy_paste = staging_dir / "COPY_PASTE.txt"
    staged_copy_paste.write_text(format_copy_paste_text(metadata, video_name=src_video.name), encoding="utf-8")

    result: Dict[str, Any] = {
        "uploaded_to_drive": False,
        "staging_dir": str(staging_dir),
        "staged_video": str(staged_video),
        "staged_meta": str(staged_meta),
        "staged_copy_paste": str(staged_copy_paste),
        "folder_id": "",
        "folder_url": "",
        "video_file_id": "",
        "meta_file_id": "",
        "error": "",
    }

    try:
        service = _get_drive_service()
        if not service:
            result["error"] = "Google Drive OAuth token (youtube_tokens/gdrive_token.json) not configured yet."
            return result

        queue_root_id = _ensure_drive_folder(service, QUEUE_ROOT_NAME)
        acc_folder_id = _ensure_drive_folder(service, acc_folder_name, parent_id=queue_root_id)
        clip_folder_id = _ensure_drive_folder(service, clip_folder_name, parent_id=acc_folder_id)

        vid_res = _upload_drive_file(service, staged_video, clip_folder_id, "video/mp4")
        meta_res = _upload_drive_file(service, staged_meta, clip_folder_id, "application/json")
        try:
            _upload_drive_file(service, staged_copy_paste, clip_folder_id, "text/plain")
        except Exception:
            pass

        result.update({
            "uploaded_to_drive": True,
            "folder_id": clip_folder_id,
            "folder_url": f"https://drive.google.com/drive/folders/{clip_folder_id}",
            "video_file_id": vid_res.get("id", ""),
            "meta_file_id": meta_res.get("id", ""),
        })
    except Exception as exc:
        result["error"] = str(exc)
    return result


def list_queued_items(account_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Lists all waiting video bundles in Google Drive GoingMerry_Queue (or local staging fallback)."""
    items: List[Dict[str, Any]] = []
    service = None
    try:
        service = _get_drive_service()
    except Exception:
        service = None

    if service:
        q_root = _ensure_drive_folder(service, QUEUE_ROOT_NAME)
        acc_folders = service.files().list(
            q=f"'{q_root}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false",
            fields="files(id, name)",
            pageSize=50,
        ).execute().get("files") or []

        for af in acc_folders:
            if account_id and not af["name"].startswith(f"{_slug(account_id, 24)}__"):
                continue
            clip_folders = service.files().list(
                q=f"'{af['id']}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false",
                fields="files(id, name, createdTime)",
                orderBy="createdTime asc",
                pageSize=50,
            ).execute().get("files") or []
            for cf in clip_folders:
                children = service.files().list(
                    q=f"'{cf['id']}' in parents and trashed = false",
                    fields="files(id, name, size, mimeType)",
                    pageSize=10,
                ).execute().get("files") or []
                vid_f = next((c for c in children if c["name"].lower().endswith(".mp4")), None)
                meta_f = next((c for c in children if c["name"] == "metadata.json"), None)
                if not vid_f:
                    continue
                meta: Dict[str, Any] = {}
                if meta_f:
                    try:
                        raw = service.files().get_media(fileId=meta_f["id"]).execute()
                        meta = json.loads(raw.decode("utf-8"))
                    except Exception:
                        meta = {}
                items.append({
                    "source": "drive",
                    "account_folder_id": af["id"],
                    "account_folder_name": af["name"],
                    "folder_id": cf["id"],
                    "folder_name": cf["name"],
                    "folder_url": f"https://drive.google.com/drive/folders/{cf['id']}",
                    "video_file_id": vid_f["id"],
                    "video_name": vid_f["name"],
                    "video_size": int(vid_f.get("size") or 0),
                    "metadata": meta,
                })
        return items

    if DRIVE_STAGING_ROOT.exists():
        for af in sorted(DRIVE_STAGING_ROOT.iterdir()):
            if not af.is_dir():
                continue
            if account_id and not af.name.startswith(f"{_slug(account_id, 24)}__"):
                continue
            for cf in sorted(af.iterdir()):
                if not cf.is_dir():
                    continue
                mp4 = next(cf.glob("*.mp4"), None)
                mf = cf / "metadata.json"
                if not mp4:
                    continue
                meta = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else {}
                items.append({
                    "source": "local_staging",
                    "folder_id": str(cf),
                    "folder_name": cf.name,
                    "video_path": str(mp4),
                    "video_name": mp4.name,
                    "video_size": mp4.stat().st_size,
                    "metadata": meta,
                })
    return items


def format_copy_paste_text(metadata: Dict[str, Any], video_name: str = "") -> str:
    """Renders a clean copy-paste text sheet for manual native uploading across platforms."""
    acct = metadata.get("target_account") or {}
    handles = acct.get("handles") or {}
    yt = metadata.get("youtube") or {}
    ig = metadata.get("instagram") or {}
    fb = metadata.get("facebook") or {}
    tt = metadata.get("tiktok") or {}

    ig_tags = " ".join(f"#{str(t).lstrip('#')}" for t in (ig.get("hashtags") or []))
    fb_tags = " ".join(f"#{str(t).lstrip('#')}" for t in (fb.get("hashtags") or []))
    tt_tags = " ".join(f"#{str(t).lstrip('#')}" for t in (tt.get("hashtags") or []))

    lines = [
        "================================================================",
        f"GOING MERRY // UPLOAD SHEET — {acct.get('channel_name') or acct.get('account_id', '')}",
        "================================================================",
        f"Account ID       : {acct.get('account_id', '')}",
        f"Video File       : {video_name}",
        f"Target Platforms : {acct.get('schedule_platforms', 'all')}",
        f"Handles          : YT={handles.get('youtube', '')} | IG={handles.get('instagram', '')} | FB={handles.get('facebook', '')} | TT={handles.get('tiktok', '')}",
        "",
        "--- [1] YOUTUBE SHORTS ---",
        f"Title       : {yt.get('title', '')}",
        f"Tags        : {', '.join(yt.get('tags') or [])}",
        f"Description :\n{yt.get('description', '')}",
        "",
        "--- [2] INSTAGRAM REELS ---",
        f"{ig.get('caption', '')}\n{ig_tags}".strip(),
        "",
        "--- [3] FACEBOOK REELS ---",
        f"{fb.get('caption', '')}\n{fb_tags}".strip(),
        "",
        "--- [4] TIKTOK ---",
        f"{tt.get('caption', '')}\n{tt_tags}".strip(),
        "",
    ]
    return "\n".join(lines)


def download_queued_item(item: Dict[str, Any], dest_dir: Path) -> Path:
    """Downloads queued MP4 + metadata.json + COPY_PASTE.txt into dest_dir on PC and returns local MP4 path."""
    target_dir = Path(dest_dir) / item["folder_name"]
    target_dir.mkdir(parents=True, exist_ok=True)
    if item.get("metadata"):
        (target_dir / "metadata.json").write_text(json.dumps(item["metadata"], indent=2, ensure_ascii=False), encoding="utf-8")
        (target_dir / "COPY_PASTE.txt").write_text(
            format_copy_paste_text(item["metadata"], video_name=item.get("video_name", "")),
            encoding="utf-8",
        )

    local_mp4 = target_dir / item["video_name"]
    if item.get("source") == "local_staging" and item.get("video_path"):
        if Path(item["video_path"]).resolve() != local_mp4.resolve():
            shutil.copy2(item["video_path"], local_mp4)
        return local_mp4

    service = _get_drive_service()
    if not service:
        raise RuntimeError("Google Drive service unavailable.")
    from googleapiclient.http import MediaIoBaseDownload

    request = service.files().get_media(fileId=item["video_file_id"])
    with io.FileIO(local_mp4, "wb") as fh:
        downloader = MediaIoBaseDownload(fh, request, chunksize=8 * 1024 * 1024)
        done = False
        while not done:
            _, done = downloader.next_chunk()
    return local_mp4


def mark_queued_item_done(item: Dict[str, Any], delete_video: bool = False) -> None:
    """Moves a Drive folder from GoingMerry_Queue to GoingMerry_Done (optionally removing heavy MP4)."""
    if item.get("source") == "local_staging":
        src = Path(item["folder_id"])
        if src.exists():
            done_dir = PROJECT_ROOT / "output" / "drive_done" / src.parent.name
            done_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(done_dir / src.name))
        return

    service = _get_drive_service()
    if not service:
        return
    done_root_id = _ensure_drive_folder(service, DONE_ROOT_NAME)
    acc_done_id = _ensure_drive_folder(service, item.get("account_folder_name") or "default", parent_id=done_root_id)
    folder_id = item["folder_id"]
    prev_parent = item.get("account_folder_id")
    update_kwargs: Dict[str, Any] = {"fileId": folder_id, "addParents": acc_done_id, "fields": "id, parents"}
    if prev_parent:
        update_kwargs["removeParents"] = prev_parent
    service.files().update(**update_kwargs).execute()
    if delete_video and item.get("video_file_id"):
        try:
            service.files().delete(fileId=item["video_file_id"]).execute()
        except Exception:
            pass
