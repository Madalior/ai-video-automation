"""
Per-Account Analytics & Social Telemetry Sync
=============================================
Provides real metrics (without fake simulation numbers) for each AccountPersona:
  1. Last 3 videos' views, likes, status, platform, and URLs
  2. This month's total views (summed across account clips created/published this month)
  3. Subscriber & follower counts across YouTube, Instagram, Facebook, and TikTok
"""

import re
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path

from clipper.uploader.platform_auth_manager import PlatformAuthManager, YOUTUBE_TOKENS_DIR, SESSIONS_DIR

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def parse_human_count(raw_val: Any) -> Optional[int]:
    """Parses compact social counts like '1.5K', '2,340', '2.4M', or '2' into an integer."""
    if raw_val is None or isinstance(raw_val, bool):
        return None
    if isinstance(raw_val, (int, float)):
        return max(0, int(raw_val))
    txt = str(raw_val).strip().upper().replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*([KMB]?)", txt)
    if not m:
        return None
    try:
        num = float(m.group(1))
    except ValueError:
        return None
    mult = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}.get(m.group(2), 1)
    return max(0, int(round(num * mult)))


def is_placeholder_handle(platform: str, handle: Optional[str]) -> bool:
    """Returns True if a handle is a generic fallback rather than the real username/channel."""
    h = (handle or "").strip()
    if not h:
        return True
    low = h.lower()
    if low in ("live", "offline", f"@{platform} profile", f"{platform} profile"):
        return True
    if "profile" in low and low.startswith("@"):
        return True
    if platform == "instagram" and re.fullmatch(r"@?user_\d+", low):
        return True
    if platform == "facebook" and re.fullmatch(r"@?fb_\d+", low):
        return True
    if re.search(r"_(yt|ig|fb|tt)$", low):
        return True
    return False


def _extract_yt_dlp_info(target_url: str) -> Optional[Dict[str, Any]]:
    if not target_url or not target_url.startswith(("http://", "https://")):
        return None
    try:
        import yt_dlp
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": False,
            "socket_timeout": 12,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            return ydl.extract_info(target_url, download=False)
    except Exception:
        return None


def _extract_instagram_identity_and_followers(page, cookies=None, navigate: bool = True) -> Dict[str, Any]:
    """Extracts the logged-in Instagram account's real @username and follower count."""
    out: Dict[str, Any] = {}
    username = ""

    # 1. Cookie ds_user if present
    for c in (cookies or []):
        if isinstance(c, dict) and c.get("name") == "ds_user" and c.get("value"):
            cand = str(c["value"]).strip().lstrip("@")
            if cand and not re.fullmatch(r"user_\d+", cand, re.I):
                username = cand
                break

    try:
        if navigate and ("instagram.com" not in (page.url or "").lower()):
            page.goto("https://www.instagram.com/", wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(2500)
    except Exception:
        pass

    # 2. Extract viewer username from embedded HTML viewer JSON or non-<main> nav profile link
    if not username:
        try:
            dom_res = page.evaluate("""() => {
                const html = document.documentElement ? document.documentElement.innerHTML : '';
                let viewer = '';
                const patterns = [
                    /"viewer"\\s*:\\s*\\{\\s*"user"\\s*:\\s*\\{[^}]*"username"\\s*:\\s*"([^"]+)"/,
                    /"viewerId"\\s*:\\s*"\\d+"[^}]*"username"\\s*:\\s*"([^"]+)"/,
                    /"username"\\s*:\\s*"([^"]+)"[^}]*"viewerId"\\s*:\\s*"\\d+"/
                ];
                for (const re of patterns) {
                    const m = html.match(re);
                    if (m && m[1]) { viewer = m[1]; break; }
                }
                let navUser = '';
                const skip = new Set(['explore', 'reels', 'direct', 'accounts', 'stories', 'p', 'reel', 'popular']);
                for (const a of document.querySelectorAll('a[href]')) {
                    if (a.closest('main')) continue;
                    const href = a.getAttribute('href') || '';
                    const m = href.match(/^\\/([A-Za-z0-9._]{2,30})\\/$/);
                    if (!m || skip.has(m[1].toLowerCase())) continue;
                    const txt = (a.innerText || '').trim().toLowerCase();
                    const img = a.querySelector("img[alt*='profile picture']");
                    if (img || txt === 'profile' || txt === m[1].toLowerCase()) {
                        navUser = m[1];
                        break;
                    }
                }
                return { viewer, navUser };
            }""")
            if isinstance(dom_res, dict):
                username = (dom_res.get("viewer") or dom_res.get("navUser") or "").strip().lstrip("@")
        except Exception:
            pass

    if username:
        out["handle"] = f"@{username}"
        if navigate:
            try:
                target = f"https://www.instagram.com/{username}/"
                if f"/{username.lower()}" not in (page.url or "").lower():
                    page.goto(target, wait_until="domcontentloaded", timeout=25000)
                    page.wait_for_timeout(2500)
                html = page.content()
                txt = page.evaluate("() => (document.body ? document.body.innerText : '')")
                m = (
                    re.search(r'"edge_followed_by"\s*:\s*\{\s*"count"\s*:\s*(\d+)', html)
                    or re.search(r'"follower_count"\s*:\s*(\d+)', html)
                    or re.search(r'"followerCount"\s*:\s*(\d+)', html)
                )
                if m:
                    out["followers"] = int(m.group(1))
                else:
                    # Prefer explicit header link or og:description over body bio text
                    header_fol = page.evaluate("""() => {
                        const a = document.querySelector("header a[href$='/followers/'], a[href$='/followers/']");
                        if (a && a.innerText) return a.innerText;
                        const ul = document.querySelector("header ul, main header section");
                        if (ul && ul.innerText) return ul.innerText;
                        const og = document.querySelector("meta[property='og:description'], meta[name='description']");
                        return og ? (og.getAttribute('content') || '') : '';
                    }""")
                    m2 = re.search(r"([\d.,]+\s*[KMB]?)\s+followers?\b", header_fol or "", re.IGNORECASE)
                    if not m2:
                        m2 = re.search(r"([\d.,]+\s*[KMB]?)\s+followers?\b", txt[:500], re.IGNORECASE)
                    if m2:
                        parsed = parse_human_count(m2.group(1))
                        if parsed is not None:
                            out["followers"] = parsed
            except Exception:
                pass

    return out


def _extract_youtube_studio_stats(page, navigate: bool = True) -> Dict[str, Any]:
    """Extracts YouTube Studio channel title, channel ID, subscribers, 28d views, and recent videos."""
    out: Dict[str, Any] = {}
    try:
        if navigate and ("studio.youtube.com" not in (page.url or "").lower()):
            page.goto("https://studio.youtube.com/", wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(3500)
    except Exception:
        pass

    cur_url = page.url or ""
    if "accounts.google.com" in cur_url.lower() or "signin" in cur_url.lower():
        return out

    m_cid = re.search(r"/channel/(UC[A-Za-z0-9_-]+)", cur_url)
    if m_cid:
        out["channel_id"] = m_cid.group(1)

    try:
        for sel in ("#channel-title", "#entity-name", "ytcp-entity-page #entity-name"):
            loc = page.locator(sel).first
            if loc.count() > 0:
                val = loc.inner_text().strip()
                if val and len(val) < 120:
                    out["channel_title"] = val
                    out["handle"] = val
                    break
    except Exception:
        pass

    try:
        body_txt = page.evaluate("() => (document.body ? document.body.innerText : '')")
    except Exception:
        body_txt = ""

    if body_txt:
        # Fallback title after 'Your channel'
        if not out.get("channel_title"):
            m_t = re.search(r"Your channel\s*\n\s*([^\n]{1,100})", body_txt)
            if m_t:
                out["channel_title"] = m_t.group(1).strip()
                out["handle"] = m_t.group(1).strip()

        m_sub = re.search(r"Current subscribers\s*\n+\s*([\d.,]+\s*[KMB]?)", body_txt, re.IGNORECASE)
        if m_sub:
            subs = parse_human_count(m_sub.group(1))
            if subs is not None:
                out["subscribers"] = subs

        m_views = re.search(r"Last 28 days\s*\n+\s*Views\s+([\d.,]+\s*[KMB]?)", body_txt, re.IGNORECASE)
        if m_views:
            v28 = parse_human_count(m_views.group(1))
            if v28 is not None:
                out["views_28d"] = v28

        # Map Studio video titles -> real watch URLs if visible in DOM
        vid_url_by_title: Dict[str, str] = {}
        try:
            vlinks = page.evaluate("""() => Array.from(document.querySelectorAll("a[href*='/video/']")).map(a => ({
                href: a.getAttribute('href') || '',
                txt: (a.innerText || '').trim()
            }))""")
            for item in (vlinks or []):
                m_vid = re.search(r"/video/([A-Za-z0-9_-]{6,})", item.get("href", ""))
                t_key = (item.get("txt") or "").strip().lower()
                if m_vid and t_key and t_key not in vid_url_by_title:
                    vid_url_by_title[t_key] = f"https://www.youtube.com/watch?v={m_vid.group(1)}"
        except Exception:
            pass

        # Parse Published videos snippet if visible on Studio dashboard
        recent = []
        pub_idx = body_txt.find("Published videos")
        if pub_idx >= 0:
            after = body_txt[pub_idx:].splitlines()[1:25]
            lines = [ln.strip() for ln in after if ln.strip()]
            i = 0
            while i < len(lines) and len(recent) < 3:
                ln = lines[i]
                if ln in ("Go to videos", "Channel analytics"):
                    break
                if i + 1 < len(lines) and re.fullmatch(r"[\d.,]+\s*[KMB]?", lines[i + 1], re.I):
                    vw = parse_human_count(lines[i + 1]) or 0
                    matched_url = vid_url_by_title.get(ln.lower(), "")
                    if not matched_url:
                        for tk, u_val in vid_url_by_title.items():
                            if ln.lower()[:30] in tk or tk[:30] in ln.lower():
                                matched_url = u_val
                                break
                    recent.append({
                        "title": ln,
                        "views": vw,
                        "platform": "youtube",
                        "status": "published",
                        "post_url": matched_url,
                    })
                    i += 2
                    while i < len(lines) and re.fullmatch(r"[\d.,]+\s*[KMB]?", lines[i], re.I):
                        i += 1
                    continue
                i += 1
        if recent:
            out["recent_videos"] = recent

    # Optional: try public handle (@...) when navigating
    if navigate and out.get("channel_id"):
        try:
            html = page.content()
            m_handle = re.search(r'"channelHandle"\s*:\s*"(@[^"]+)"', html) or re.search(r'youtube\.com/(@[A-Za-z0-9._-]+)', html)
            if m_handle:
                out["custom_url"] = m_handle.group(1)
        except Exception:
            pass

    return out


def _extract_facebook_identity_and_followers(page, navigate: bool = True) -> Dict[str, Any]:
    """Extracts logged-in Facebook profile/Page name and follower/friend count."""
    out: Dict[str, Any] = {}
    try:
        if navigate:
            page.goto("https://www.facebook.com/me", wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(3000)
        u = page.url or ""
        if any(tok in u.lower() for tok in ("/login", "/checkpoint", "/confirmemail", "/recover", "/suspended")):
            return out
        html = page.content()
        # 1. Most reliable: Facebook's embedded CurrentUserInitialData / NAME JSON
        m_cu = re.search(r'"CurrentUserInitialData"\s*,\s*\[\]\s*,\s*\{[^}]*"NAME"\s*:\s*"([^"]+)"', html)
        if not m_cu:
            m_cu = re.search(r'"USER_ID"\s*:\s*"\d+"[^}]*"NAME"\s*:\s*"([^"]+)"', html)
        if m_cu:
            try:
                decoded_name = json.loads(f'"{m_cu.group(1)}"').strip()
            except Exception:
                decoded_name = m_cu.group(1).strip()
            if decoded_name and decoded_name.lower() not in ("facebook", "notifications", "log in to facebook"):
                out["handle"] = decoded_name

        # 2. Fallback: Vanity URL slug or non-notification Page h1/title
        if not out.get("handle"):
            m_slug = re.search(r"facebook\.com/([A-Za-z0-9.]{3,60})(?:[/?#]|$)", u)
            if m_slug and m_slug.group(1).lower() not in ("profile.php", "me", "home.php", "watch", "reels", "friends", "groups"):
                out["handle"] = m_slug.group(1)
            try:
                for el_txt in page.locator("div[role='main'] h1, h1").all_inner_texts():
                    t = el_txt.strip()
                    if t and len(t) < 80 and t.lower() not in ("notifications", "facebook", "log in to facebook", "home"):
                        out["handle"] = t
                        break
            except Exception:
                pass
            if not out.get("handle"):
                title_txt = re.sub(r"^\(\d+\)\s*", "", (page.title() or "")).split("|")[0].strip()
                if title_txt and title_txt.lower() not in ("facebook", "notifications", "log in to facebook"):
                    out["handle"] = title_txt

        # 3. Extract follower/friend count from header links or JSON
        txt = page.evaluate("""() => {
            const links = Array.from(document.querySelectorAll("a[href*='/followers'], a[href*='/friends'], a[href*='sk=followers']")).map(a => a.innerText || '').join(' | ');
            const body = (document.body ? document.body.innerText : '').slice(0, 900);
            return links + '\\n' + body;
        }""")
        m = (
            re.search(r'"followers_count"\s*:\s*(\d+)', html)
            or re.search(r'"follower_count"\s*:\s*(\d+)', html)
            or re.search(r'"subscriber_count"\s*:\s*(\d+)', html)
            or re.search(r"([\d.,]+\s*[KMB]?)\s+(?:followers?|friends?)\b", txt, re.IGNORECASE)
        )
        if m:
            val = parse_human_count(m.group(1))
            if val is not None:
                out["followers"] = val
    except Exception:
        pass
    return out


def _extract_tiktok_identity_and_followers(page, navigate: bool = True) -> Dict[str, Any]:
    """Extracts ONLY the logged-in TikTok viewer's @uniqueId and followerCount (never feed creators)."""
    out: Dict[str, Any] = {}
    try:
        if navigate and ("tiktok.com" not in (page.url or "").lower()):
            page.goto("https://www.tiktok.com/", wait_until="domcontentloaded", timeout=20000)
            page.wait_for_timeout(2500)

        # Scope strictly to logged-in app-context or nav profile link, never For You feed creator objects
        uid = page.evaluate("""() => {
            const navA = document.querySelector("a[data-e2e='nav-profile'][href*='/@'], nav a[href*='/@']");
            if (navA) {
                const m = (navA.getAttribute('href') || '').match(/\\/@([A-Za-z0-9._]+)/);
                if (m && m[1]) return m[1];
            }
            const html = document.documentElement ? document.documentElement.innerHTML : '';
            const appMatch = html.match(/"webapp\\.app-context"\\s*:\\s*\\{[^}]*"uniqueId"\\s*:\\s*"([^"]+)"/)
                || html.match(/"user"\\s*:\\s*\\{[^}]*"uid"\\s*:\\s*"\\d+"[^}]*"uniqueId"\\s*:\\s*"([^"]+)"/)
                || html.match(/"uniqueId"\\s*:\\s*"([^"]+)"[^}]*"secUid"/);
            return appMatch ? appMatch[1] : '';
        }""")
        uid = (uid or "").strip().lstrip("@")
        if not uid and navigate:
            try:
                page.goto("https://www.tiktok.com/tiktokstudio", wait_until="domcontentloaded", timeout=20000)
                page.wait_for_timeout(2500)
                uid = page.evaluate("""() => {
                    const m = (document.documentElement.innerHTML || '').match(/"uniqueId"\\s*:\\s*"([^"]+)"/);
                    return m ? m[1] : '';
                }""") or ""
                uid = uid.strip().lstrip("@")
            except Exception:
                pass

        if uid:
            out["handle"] = f"@{uid}"
            if navigate:
                page.goto(f"https://www.tiktok.com/@{uid}", wait_until="domcontentloaded", timeout=20000)
                page.wait_for_timeout(2500)
            fol_raw = page.evaluate("""(targetUid) => {
                const el = document.querySelector("[data-e2e='followers-count'], strong[title='Followers']");
                if (el && el.innerText) return el.innerText.trim();
                const html = document.documentElement ? document.documentElement.innerHTML : '';
                const esc = targetUid.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&');
                const m = html.match(new RegExp('"uniqueId"\\\\s*:\\\\s*"' + esc + '"[\\\\s\\\\S]{0,1200}?"followerCount"\\\\s*:\\\\s*(\\\\d+)'));
                if (m && m[1]) return m[1];
                const hdr = document.querySelector("[data-e2e='user-page'], main header");
                return hdr ? hdr.innerText.slice(0, 500) : '';
            }""", uid)
            if fol_raw:
                m_f = re.search(r"([\d.,]+\s*[KMB]?)\s*(?:Followers)?", str(fol_raw), re.I)
                if m_f:
                    val = parse_human_count(m_f.group(1))
                    if val is not None:
                        out["followers"] = val
    except Exception:
        pass
    return out


def extract_live_platform_metrics(page, platform: str, cookies=None, navigate: bool = True) -> Dict[str, Any]:
    """Unified extractor used by both login worker and analytics sync across all 4 platforms."""
    plat = (platform or "").lower().strip()
    if plat == "instagram":
        return _extract_instagram_identity_and_followers(page, cookies=cookies, navigate=navigate)
    if plat == "youtube":
        return _extract_youtube_studio_stats(page, navigate=navigate)
    if plat == "facebook":
        return _extract_facebook_identity_and_followers(page, navigate=navigate)
    if plat == "tiktok":
        return _extract_tiktok_identity_and_followers(page, navigate=navigate)
    return {}


def save_youtube_channel_snapshot(account_id: str, stats: Dict[str, Any]) -> None:
    """Persists YouTube Studio / OAuth channel snapshot JSON so telemetry & auth stay synced."""
    if not stats:
        return
    YOUTUBE_TOKENS_DIR.mkdir(parents=True, exist_ok=True)
    ch_file = YOUTUBE_TOKENS_DIR / f"channel_{account_id}.json"
    existing = {}
    if ch_file.exists():
        try:
            existing = json.loads(ch_file.read_text(encoding="utf-8"))
        except Exception:
            existing = {}
    existing.update({k: v for k, v in {
        "title": stats.get("channel_title") or stats.get("handle") or existing.get("title", "YouTube Channel"),
        "id": stats.get("channel_id") or existing.get("id", ""),
        "custom_url": stats.get("custom_url") or existing.get("custom_url", ""),
        "subscriber_count": stats["subscribers"] if stats.get("subscribers") is not None else existing.get("subscriber_count", 0),
        "views_28d": stats["views_28d"] if stats.get("views_28d") is not None else existing.get("views_28d", 0),
        "recent_videos": stats.get("recent_videos") or existing.get("recent_videos", []),
        "updated_at": datetime.utcnow().isoformat(),
    }.items() if v is not None})
    ch_file.write_text(json.dumps(existing, indent=2), encoding="utf-8")


def _update_platform_handle_on_disk(account_id: str, platform: str, new_handle: str) -> None:
    """Keeps status.json handle in sync across platform profile directories."""
    if not new_handle or is_placeholder_handle(platform, new_handle):
        return
    from clipper.uploader.platform_auth_manager import get_platform_profile_dirs
    safe_dir, ws_dir = get_platform_profile_dirs(account_id, platform)
    for pdir in dict.fromkeys((safe_dir, ws_dir)):
        st_file = pdir / "status.json"
        if st_file.exists():
            try:
                data = json.loads(st_file.read_text(encoding="utf-8"))
                if data.get("handle") != new_handle:
                    data["handle"] = new_handle
                    st_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
            except Exception:
                pass


def _scrape_social_identity_and_followers_playwright(account_id: str, platform: str) -> Dict[str, Any]:
    """Opens the platform's persistent BrowserEngine session to read real handle & follower/sub counts."""
    try:
        from clipper.uploader.browser_engine import BrowserEngine
        engine = BrowserEngine()
        with engine.open_session(account_id=account_id, headless=True, platform=platform) as (ctx, page):
            try:
                cookies = ctx.cookies()
            except Exception:
                cookies = []
            return extract_live_platform_metrics(page, platform, cookies=cookies, navigate=True)
    except Exception as exc:
        print(f"[ANALYTICS] {platform} profile sync notice for {account_id}: {exc}")
        return {}


def get_account_telemetry(persona, db_session) -> Dict[str, Any]:
    """Computes last 3 videos, this month's total views, and platform follower stats."""
    from web_app.models import Clip

    now = datetime.utcnow()
    month_start = datetime(now.year, now.month, 1)

    all_clips = (
        db_session.query(Clip)
        .filter_by(account_persona_id=persona.id)
        .order_by(Clip.created_at.desc())
        .all()
    )

    last_three = []
    for c in all_clips[:3]:
        last_three.append({
            "id": c.id,
            "title": c.title or f"Video #{c.id}",
            "platform": c.platform or "youtube",
            "crew": c.crew or persona.fleet or "luffy",
            "views": int(c.views or 0),
            "likes": int(c.likes or 0),
            "comments": int(c.comments or 0),
            "status": c.status or "ready",
            "post_url": c.post_url or getattr(c, "drive_url", "") or "",
            "drive_url": getattr(c, "drive_url", "") or "",
            "clip_path": c.clip_path or "",
            "created_at": c.created_at.strftime("%Y-%m-%d %H:%M") if c.created_at else "",
        })

    monthly_views = 0
    for c in all_clips:
        ts = c.published_at or c.created_at
        if ts and ts >= month_start:
            monthly_views += int(c.views or 0)

    yt_subs = int(persona.youtube_subscribers or 0)
    channel_data: Dict[str, Any] = {}
    channel_json = YOUTUBE_TOKENS_DIR / f"channel_{persona.id}.json"
    if channel_json.exists():
        try:
            channel_data = json.loads(channel_json.read_text(encoding="utf-8"))
            yt_subs = max(yt_subs, int(channel_data.get("subscriber_count") or 0))
        except Exception:
            channel_data = {}

    if not last_three and isinstance(channel_data.get("recent_videos"), list):
        for idx, rv in enumerate(channel_data["recent_videos"][:3]):
            if isinstance(rv, dict) and rv.get("title"):
                last_three.append({
                    "id": f"studio_{idx}",
                    "title": rv["title"],
                    "platform": rv.get("platform", "youtube"),
                    "crew": persona.fleet or "sanji",
                    "views": int(rv.get("views") or 0),
                    "likes": 0,
                    "comments": 0,
                    "status": rv.get("status", "published"),
                    "post_url": rv.get("post_url", ""),
                    "clip_path": "",
                    "created_at": channel_data.get("updated_at", "")[:16].replace("T", " "),
                })

    monthly_views = max(monthly_views, int(persona.monthly_views_cache or 0), int(channel_data.get("views_28d") or 0))

    ig_fols = int(persona.instagram_followers or 0)
    fb_fols = int(persona.facebook_followers or 0)
    tt_fols = int(persona.tiktok_followers or 0)

    return {
        "account_id": persona.id,
        "last_three_videos": last_three,
        "this_month_views": monthly_views,
        "total_all_time_views": sum(int(c.views or 0) for c in all_clips),
        "total_clips": len(all_clips),
        "followers": {
            "youtube_subscribers": yt_subs,
            "instagram_followers": ig_fols,
            "facebook_followers": fb_fols,
            "tiktok_followers": tt_fols,
            "total_followers": yt_subs + ig_fols + fb_fols + tt_fols,
        },
        "metrics_updated_at": persona.metrics_updated_at.isoformat() if persona.metrics_updated_at else None,
    }


def sync_account_metrics(persona, db_session, fetch_social_profiles: bool = False) -> Dict[str, Any]:
    """
    Refreshes real view counts for the account's clips via yt-dlp and updates
    subscriber/follower counts from OAuth / disk / optional browser profile checks.
    """
    from web_app.models import Clip

    clips = (
        db_session.query(Clip)
        .filter_by(account_persona_id=persona.id)
        .order_by(Clip.created_at.desc())
        .limit(25)
        .all()
    )

    for clip in clips:
        if not clip.post_url or not clip.post_url.startswith("http"):
            continue
        info = _extract_yt_dlp_info(clip.post_url)
        if not info:
            continue
        clip.views = max(int(clip.views or 0), int(info.get("view_count") or 0))
        clip.likes = max(int(clip.likes or 0), int(info.get("like_count") or 0))
        clip.comments = max(int(clip.comments or 0), int(info.get("comment_count") or 0))
        clip.last_tracked_at = datetime.utcnow()
        fol = int(info.get("channel_follower_count") or 0)
        if fol > 0:
            plat = (clip.platform or "").lower()
            if "youtube" in plat or "youtu" in clip.post_url:
                persona.youtube_subscribers = max(int(persona.youtube_subscribers or 0), fol)
            elif "tiktok" in plat or "tiktok.com" in clip.post_url:
                persona.tiktok_followers = max(int(persona.tiktok_followers or 0), fol)
            elif "instagram" in plat or "instagram.com" in clip.post_url:
                persona.instagram_followers = max(int(persona.instagram_followers or 0), fol)

    # Refresh YouTube OAuth channel stats if token exists
    auth_mgr = PlatformAuthManager()
    disk_status = auth_mgr.get_account_platform_status(persona.id)
    if disk_status.get("youtube", {}).get("subscribers"):
        persona.youtube_subscribers = max(
            int(persona.youtube_subscribers or 0),
            int(disk_status["youtube"]["subscribers"] or 0),
        )

    studio_views_28d = 0
    if fetch_social_profiles:
        from web_app.models import SocialAccount
        from clipper.uploader.platform_auth_manager import ACTIVE_LOGIN_PROCESSES
        for plat in ("youtube", "instagram", "tiktok", "facebook"):
            if not disk_status.get(plat, {}).get("connected"):
                continue
            active_item = ACTIVE_LOGIN_PROCESSES.get((persona.id, plat))
            active_proc = active_item[0] if isinstance(active_item, tuple) else active_item
            if active_proc is not None and active_proc.poll() is None:
                continue
            stats = _scrape_social_identity_and_followers_playwright(persona.id, plat)
            if not stats:
                continue
            real_handle = stats.get("handle")
            if real_handle and not is_placeholder_handle(plat, real_handle):
                setattr(persona, f"{plat}_handle", real_handle)
                _update_platform_handle_on_disk(persona.id, plat, real_handle)
                soc = SocialAccount.query.filter_by(user_id=persona.user_id, platform=plat).first()
                if soc:
                    soc.channel_name = real_handle
            if plat == "youtube":
                if stats.get("subscribers") is not None:
                    persona.youtube_subscribers = int(stats["subscribers"])
                if stats.get("views_28d") is not None:
                    studio_views_28d = max(studio_views_28d, int(stats["views_28d"]))
                save_youtube_channel_snapshot(persona.id, stats)
            else:
                fol_val = stats.get("followers")
                if fol_val is not None:
                    setattr(persona, f"{plat}_followers", int(fol_val))
                    soc = SocialAccount.query.filter_by(user_id=persona.user_id, platform=plat).first()
                    if soc:
                        soc.follower_count = int(fol_val)

    # Recompute monthly views cache (combine DB clips with live channel 28-day views if present)
    now = datetime.utcnow()
    month_start = datetime(now.year, now.month, 1)
    clip_monthly_views = sum(
        int(c.views or 0)
        for c in clips
        if (c.published_at or c.created_at) and (c.published_at or c.created_at) >= month_start
    )
    channel_json = YOUTUBE_TOKENS_DIR / f"channel_{persona.id}.json"
    if channel_json.exists() and studio_views_28d == 0:
        try:
            studio_views_28d = int(json.loads(channel_json.read_text(encoding="utf-8")).get("views_28d") or 0)
        except Exception:
            pass
    persona.monthly_views_cache = max(clip_monthly_views, studio_views_28d)
    persona.metrics_updated_at = now
    db_session.commit()

    return get_account_telemetry(persona, db_session)
