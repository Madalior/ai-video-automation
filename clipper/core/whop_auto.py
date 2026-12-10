"""
Whop Auto-Campaign Selector & Pipeline Helper
=============================================
Automatically selects the best active Whop Content Rewards campaign for Sanji
accounts (`whopcontent` mode) by syncing briefs from `campaigns/*.json` (and
optionally Whop API via WHOP_API_KEY) into SQLite `CampaignBrief`.
"""

import os
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List

from clipper.core.campaign_adapter import CampaignAdapter

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CAMPAIGNS_DIR = PROJECT_ROOT / "campaigns"


def sync_local_campaigns_to_db(db_session, user_id: int = 1) -> List[Any]:
    """Ensures JSON campaign briefs in `campaigns/` are loaded into CampaignBrief DB."""
    from web_app.models import CampaignBrief

    briefs = []
    if not CAMPAIGNS_DIR.exists():
        return briefs

    for json_path in sorted(CAMPAIGNS_DIR.glob("*.json")):
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except Exception:
            continue

        name = raw.get("campaign_name")
        if not name:
            continue

        existing = db_session.query(CampaignBrief).filter_by(campaign_name=name).first()
        if existing:
            briefs.append(existing)
            continue

        rules = raw.get("rules_and_restrictions", [])
        notes = "\n".join(rules) if isinstance(rules, list) else str(rules or "")
        if raw.get("required_overlay"):
            notes = f"Overlay: {raw['required_overlay']}\n" + notes
        if raw.get("required_bio_link"):
            notes = f"Bio Link: {raw['required_bio_link']}\n" + notes

        brief = CampaignBrief(
            user_id=user_id,
            campaign_name=name,
            campaign_url=raw.get("required_bio_link") or f"https://whop.com/discover/?q={json_path.stem}",
            cpm_rate=float(raw.get("cpm_rate") or 1.0),
            budget_remaining=float(raw.get("budget_remaining") or 1000.0),
            source_video_links=json.dumps(raw.get("source_video_links") or []),
            required_hashtags=json.dumps(raw.get("required_hashtags") or []),
            min_duration_sec=int(float(raw.get("min_duration_sec") or 20)),
            max_duration_sec=int(float(raw.get("max_duration_sec") or 60)),
            additional_notes=notes.strip(),
            status="active",
        )
        db_session.add(brief)
        briefs.append(brief)

    try:
        db_session.commit()
    except Exception:
        db_session.rollback()

    return briefs


def fetch_whop_api_campaigns() -> List[Dict[str, Any]]:
    """Optional live Whop API discovery if WHOP_API_KEY is configured."""
    api_key = os.getenv("WHOP_API_KEY", "").strip()
    if not api_key:
        return []
    try:
        import requests
        res = requests.get(
            "https://api.whop.com/api/v5/company/products",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=8,
        )
        if res.status_code == 200:
            data = res.json()
            return data.get("data", []) if isinstance(data, dict) else []
    except Exception as exc:
        print(f"[WHOP_AUTO] Live Whop API query notice: {exc}")
    return []


def auto_select_campaign(db_session, user_id: int = 1, exclude_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """
    Automatically selects the highest-CPM active Whop campaign for a Sanji
    `whopcontent` account and returns a rich structured dict for UI & Kaggle worker.
    """
    from web_app.models import CampaignBrief

    sync_local_campaigns_to_db(db_session, user_id=user_id)
    query = db_session.query(CampaignBrief).filter_by(status="active")
    if exclude_id is not None:
        filtered = query.filter(CampaignBrief.id != exclude_id).order_by(CampaignBrief.cpm_rate.desc()).all()
        candidates = filtered or query.order_by(CampaignBrief.cpm_rate.desc()).all()
    else:
        candidates = query.order_by(CampaignBrief.cpm_rate.desc()).all()

    if not candidates:
        return None

    chosen = candidates[0]
    return serialize_campaign(chosen)


def serialize_campaign(brief) -> Dict[str, Any]:
    """Serializes a CampaignBrief SQLAlchemy row + matching JSON metadata into a UI/worker dict."""
    if not brief:
        return {}

    def _safe_json_list(val: str) -> List[str]:
        try:
            parsed = json.loads(val or "[]")
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []

    # Match local JSON brief if present to include rich fields like required_overlay
    matched_raw: Dict[str, Any] = {}
    if CAMPAIGNS_DIR.exists():
        for jp in CAMPAIGNS_DIR.glob("*.json"):
            try:
                data = json.loads(jp.read_text(encoding="utf-8"))
                if data.get("campaign_name") == brief.campaign_name:
                    matched_raw = data
                    break
            except Exception:
                continue

    return {
        "id": brief.id,
        "campaign_name": brief.campaign_name,
        "campaign_url": brief.campaign_url,
        "cpm_rate": float(brief.cpm_rate or 0.0),
        "budget_remaining": float(brief.budget_remaining or 0.0),
        "required_hashtags": _safe_json_list(brief.required_hashtags),
        "required_overlay": matched_raw.get("required_overlay", ""),
        "required_bio_link": matched_raw.get("required_bio_link", brief.campaign_url),
        "required_tag": matched_raw.get("required_tag", ""),
        "source_video_links": _safe_json_list(brief.source_video_links),
        "min_duration_sec": int(brief.min_duration_sec or 20),
        "max_duration_sec": int(brief.max_duration_sec or 60),
        "description": matched_raw.get("description", ""),
        "rules": matched_raw.get("rules_and_restrictions") or (brief.additional_notes.splitlines() if brief.additional_notes else []),
        "status": brief.status,
    }


def run_whop_pipeline_for_account(account_id: str, video_url: Optional[str] = None) -> Dict[str, Any]:
    """
    Executes a Whop Content Rewards render for an account using SanjiPodcastEngine
    and its auto-selected CampaignBrief.
    """
    from web_app.app import app, db
    from web_app.models import AccountPersona, CampaignBrief
    from thousand_sunny.sanji import SanjiPodcastEngine
    from thousand_sunny.utils.downloader import Downloader

    with app.app_context():
        persona = AccountPersona.query.filter_by(id=account_id).first()
        if not persona:
            raise ValueError(f"AccountPersona '{account_id}' not found.")

        brief = None
        if persona.whop_campaign_id:
            brief = CampaignBrief.query.get(persona.whop_campaign_id)
        if not brief:
            sel = auto_select_campaign(db.session, user_id=persona.user_id)
            if sel:
                brief = CampaignBrief.query.get(sel["id"])
                persona.whop_campaign_id = sel["id"]
                persona.whop_campaign_name = sel["campaign_name"]
                db.session.commit()

        campaign_data = serialize_campaign(brief) if brief else {}
        source_links = campaign_data.get("source_video_links") or []
        target_url = video_url or (source_links[0] if source_links else None)

        local_video = None
        if target_url and target_url.startswith(("http://", "https://")):
            dl = Downloader()
            local_video = dl.download_video(target_url)

        if not local_video or not os.path.exists(str(local_video)):
            vault = PROJECT_ROOT / "campaigns" / "raw_footage" / "authentic_vault_clip.mp4"
            if vault.exists():
                local_video = str(vault)
            else:
                raise FileNotFoundError("No downloadable source video found for selected Whop campaign.")

        adapter = CampaignAdapter(campaign_data or None)
        out_dir = PROJECT_ROOT / "output" / "whop" / account_id
        out_dir.mkdir(parents=True, exist_ok=True)
        engine = SanjiPodcastEngine(
            video_path=str(local_video),
            output_dir=str(out_dir),
            num_clips=1,
            aspect_ratio="9:16",
            caption_engine="remotion",
        )
        res = engine.run()
        files = [str(r) for r in res] if isinstance(res, list) else ([str(res)] if res else [])
        return {
            "account_id": account_id,
            "campaign": campaign_data.get("campaign_name", adapter.campaign_name),
            "files": files,
            "completed_at": datetime.utcnow().isoformat(),
        }
