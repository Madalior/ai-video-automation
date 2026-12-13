"""
Browser Automation Engine for Multi-Account Uploader
====================================================
Launches and manages persistent Playwright browser sessions with
anti-detection stealth settings and optional proxy routing.
"""

import os
import sys
import json
import time
from pathlib import Path
from typing import Optional, Dict, Any
from contextlib import contextmanager
try:
    from patchright.sync_api import sync_playwright, BrowserContext, Page
    USING_PATCHRIGHT = True
except ImportError:
    from playwright.sync_api import sync_playwright, BrowserContext, Page
    USING_PATCHRIGHT = False
from clipper.uploader.profiles_manager import ProfileManager


DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36"
)

PLATFORM_LOGIN_URLS = {
    "youtube": "https://studio.youtube.com",
    "tiktok": "https://www.tiktok.com/creator-center/upload",
    "instagram": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "twitter": "https://x.com/login",
    "x": "https://x.com/login"
}


class BrowserEngine:
    """
    Manages Playwright persistent browser contexts.
    Each account gets its own isolated disk-backed user data directory.
    """

    def __init__(self, profile_manager: Optional[ProfileManager] = None):
        self.profile_mgr = profile_manager or ProfileManager()

    @contextmanager
    def open_session(
        self,
        account_id: str,
        headless: bool = True,
        slow_mo: int = 50,
        platform: Optional[str] = None
    ):
        """
        Context manager yielding (context, page) for an isolated account profile.
        Automatically saves cookies, local storage, and history on exit.
        """
        account = self.profile_mgr.get_account(account_id)
        if not account:
            # Auto-register if not present
            self.profile_mgr.add_account(account_id)
            account = self.profile_mgr.get_account(account_id)

        # Workspace session directory
        session_dir = self.profile_mgr.base_dir / "sessions" / account_id
        session_dir.mkdir(parents=True, exist_ok=True)

        platform_str = (platform or "").lower()

        if sys.platform != "win32":
            if platform_str:
                safe_session_dir = session_dir / f"{platform_str}_profile"
            else:
                safe_session_dir = session_dir / "uploader_session"
            use_channel = None
        else:
            local_app_data = os.environ.get("LOCALAPPDATA", r"C:\Users\vijay\AppData\Local")
            
            # Locate the correct persistent profile directory
            if platform_str:
                candidate_dirs = [
                    Path(local_app_data) / "GoingMerry" / "profiles" / account_id / f"{platform_str}_profile",
                    session_dir / f"{platform_str}_profile",
                    Path(local_app_data) / "GoingMerry" / "profiles" / account_id / "uploader_session",
                    session_dir / "uploader_session"
                ]
            else:
                candidate_dirs = [
                    Path(local_app_data) / "GoingMerry" / "profiles" / account_id / "youtube_profile",
                    Path(local_app_data) / "GoingMerry" / "profiles" / account_id / "uploader_session",
                    session_dir / "uploader_session"
                ]

            safe_session_dir = next((d for d in candidate_dirs if d.exists()), candidate_dirs[0])

            # Select browser channel (Chrome is mandatory for Google/YouTube App-Bound encryption)
            chrome_exe_candidates = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            ]
            has_chrome = any(os.path.exists(p) for p in chrome_exe_candidates)

            edge_exe_candidates = [
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            ]
            has_edge = any(os.path.exists(p) for p in edge_exe_candidates)

            use_channel = "chrome" if has_chrome else ("msedge" if has_edge else None)

        safe_session_dir.mkdir(parents=True, exist_ok=True)

        # Clear stale locks
        for lf in ["lockfile", "SingletonLock", "SingletonSocket", "SingletonCookie", "LOCK"]:
            for f in safe_session_dir.rglob(lf):
                try:
                    if f.is_file(): f.unlink()
                except Exception:
                    pass

        # Resolve Proxy: Account Proxy > Environment Proxy > Auto-Detect Home SOCKS5 Tunnel
        proxy_config = None
        custom_proxy = (
            account.get("proxy")
            or os.environ.get("UPLOAD_PROXY")
            or os.environ.get("YOUTUBE_PROXY")
            or os.environ.get("INSTAGRAM_PROXY")
        )
        use_home_tunnel = os.environ.get("USE_HOME_TUNNEL", "true").lower() in ["true", "1", "yes"]

        if custom_proxy:
            proxy_config = {"server": custom_proxy}
            print(f"[BROWSER] 🌐 Using configured proxy: {custom_proxy}")
        elif use_home_tunnel and ((sys.platform != "win32") or (os.environ.get("FORCE_LOCAL_PROXY") == "1")):
            # Check if local home tunnel is responsive on host.docker.internal, 172.17.0.1, or 127.0.0.1
            tunnel_port = int(os.environ.get("SOCKS_TUNNEL_PORT", 1080))
            candidates = ["host.docker.internal", "172.17.0.1", "127.0.0.1"]
            tunnel_host = None
            
            import socket
            for h in candidates:
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    s.settimeout(0.4)
                    res = s.connect_ex((h, tunnel_port))
                    s.close()
                    if res == 0:
                        tunnel_host = h
                        break
                except Exception:
                    pass

            if tunnel_host:
                proxy_config = {"server": f"socks5://{tunnel_host}:{tunnel_port}"}
                print(f"[BROWSER] 🛡️ Stealth Home Gateway ACTIVE! Routing browser via Home SOCKS5 ({tunnel_host}:{tunnel_port})")
            else:
                is_cloud_env = sys.platform != "win32" or bool(os.environ.get("AWS_REGION") or os.environ.get("EC2_INSTANCE_ID") or os.environ.get("CLOUD_ENV"))
                strict_residential = os.environ.get("STRICT_RESIDENTIAL_IP", "true").lower() in ["true", "1", "yes"]
                if is_cloud_env and strict_residential and not os.environ.get("ALLOW_DATACENTER_IP"):
                    print("\n" + "=" * 70)
                    print("[BROWSER] 🛑 BLOCKED: Strict Residential IP Protection Triggered!")
                    print("[BROWSER] The Home SOCKS5 Tunnel (port 1080) is offline.")
                    print("[BROWSER] Connecting from AWS's datacenter IP will cause Instagram shadowbans.")
                    print("[BROWSER] 👉 Run this 1-line command on your PC to upload safely:")
                    print("          ssh -R 0.0.0.0:1080 aws")
                    print("=" * 70 + "\n")
                    raise RuntimeError("Upload blocked by Residential IP Guard: Home tunnel on port 1080 is offline. Run 'ssh -R 0.0.0.0:1080 aws' on your PC to upload safely.")
                else:
                    print("[BROWSER] 🏠 Local residential IP active (Direct PC connection).")

        chrome_args = [
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-infobars",
            "--disable-features=IsolateOrigins,site-per-process",
            "--start-maximized"
        ]
        if sys.platform != "win32":
            chrome_args.extend([
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu"
            ])
            if os.environ.get("DISPLAY"):
                headless = False

        playwright = sync_playwright().start()
        try:
            launch_kwargs = {
                "user_data_dir": str(safe_session_dir),
                "headless": headless,
                "args": chrome_args,
                "slow_mo": slow_mo,
                "viewport": {"width": 1920, "height": 1080} if headless else None,
                "locale": "en-US",
                "permissions": ["clipboard-read", "clipboard-write"],
                "ignore_default_args": ["--enable-automation"],
            }
            if os.environ.get("TZ_OVERRIDE"):
                launch_kwargs["timezone_id"] = os.environ["TZ_OVERRIDE"]
            if not use_channel and not USING_PATCHRIGHT:
                launch_kwargs["user_agent"] = DEFAULT_USER_AGENT
            if proxy_config:
                launch_kwargs["proxy"] = proxy_config
            if use_channel:
                launch_kwargs["channel"] = use_channel

            context = playwright.chromium.launch_persistent_context(**launch_kwargs)

            page = context.pages[0] if context.pages else context.new_page()
            if not USING_PATCHRIGHT:
                page.add_init_script("""
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    });
                """)

            # Load any saved cookies from workspace or localappdata into context
            local_app_data = os.environ.get("LOCALAPPDATA", "")
            cookie_candidates = []
            if platform_str:
                cookie_candidates.append(self.profile_mgr.base_dir / "accounts" / f"{account_id}_{platform_str}_storage_state.json")
                cookie_candidates.append(self.profile_mgr.base_dir / "accounts" / f"{account_id}_{platform_str}_cookies.json")
                cookie_candidates.append(session_dir / f"{platform_str}_profile" / "cookies.json")
                if local_app_data:
                    cookie_candidates.append(Path(local_app_data) / "GoingMerry" / "profiles" / account_id / f"{platform_str}_profile" / "cookies.json")

            cookie_candidates.extend([
                self.profile_mgr.base_dir / "accounts" / f"{account_id}_cookies.json",
                session_dir / "cookies.json",
                safe_session_dir / "cookies.json",
            ])
            if not platform_str:
                cookie_candidates.insert(0, self.profile_mgr.base_dir / "accounts" / f"{account_id}_youtube_cookies.json")
                cookie_candidates.insert(1, self.profile_mgr.base_dir / "accounts" / f"{account_id}_instagram_cookies.json")
            if local_app_data and not platform_str:
                cookie_candidates.append(Path(local_app_data) / "GoingMerry" / "profiles" / account_id / "youtube_profile" / "cookies.json")
                cookie_candidates.append(Path(local_app_data) / "GoingMerry" / "profiles" / account_id / "instagram_profile" / "cookies.json")

            for ck_file in cookie_candidates:
                if ck_file.exists():
                    try:
                        with open(ck_file, "r", encoding="utf-8") as f:
                            saved_cookies = json.load(f)
                        if isinstance(saved_cookies, dict) and isinstance(saved_cookies.get("cookies"), list):
                            saved_cookies = saved_cookies["cookies"]
                        if isinstance(saved_cookies, list) and saved_cookies:
                            valid_cookies = []
                            for c in saved_cookies:
                                if isinstance(c, dict) and "name" in c and "value" in c:
                                    cookie_entry = {
                                        "name": c["name"],
                                        "value": c["value"],
                                        "path": c.get("path", "/")
                                    }
                                    if "domain" in c and c["domain"]:
                                        cookie_entry["domain"] = c["domain"]
                                    if "secure" in c: cookie_entry["secure"] = c["secure"]
                                    if "httpOnly" in c: cookie_entry["httpOnly"] = c["httpOnly"]
                                    s_site = c.get("sameSite")
                                    if s_site in ["Strict", "Lax", "None"]:
                                        cookie_entry["sameSite"] = s_site
                                    if "expires" in c and c["expires"] is not None and c["expires"] > 0:
                                        cookie_entry["expires"] = c["expires"]
                                    valid_cookies.append(cookie_entry)
                            if valid_cookies:
                                context.add_cookies(valid_cookies)
                                print(f"[BROWSER_ENGINE] Loaded {len(valid_cookies)} cookies from {ck_file.name}")
                            if platform_str:
                                break
                    except Exception as ce:
                        print(f"[BROWSER_ENGINE] Notice loading cookies from {ck_file}: {ce}")

            yield context, page

        finally:
            try:
                # Persist fresh storage_state snapshot on exit (SAU session freshness pattern)
                if platform_str:
                    accounts_dir = self.profile_mgr.base_dir / "accounts"
                    accounts_dir.mkdir(parents=True, exist_ok=True)
                    state_path = accounts_dir / f"{account_id}_{platform_str}_storage_state.json"
                    context.storage_state(path=str(state_path))
            except Exception:
                pass
            try:
                context.close()
            except Exception:
                pass
            playwright.stop()

    def interactive_login(self, account_id: str, platform: str = "youtube") -> bool:
        """
        Opens a visible Google Chrome window with the specified profile.
        Allows the user to log in manually. Once closed, the session is saved permanently.
        """
        target_url = PLATFORM_LOGIN_URLS.get(platform.lower(), "https://studio.youtube.com")
        print("\n" + "=" * 65)
        print(f"🔑 1-TIME LOGIN SESSION FOR ACCOUNT: [{account_id.upper()}]")
        print(f"🎯 Target Platform: {platform.capitalize()} ({target_url})")
        print("=" * 65)
        print("Opening Google Chrome window...")
        print("👉 Log into your account in the browser.")
        print("👉 When finished and logged in, simply close the browser window (or press Enter in terminal).\n")

        with self.open_session(account_id=account_id, headless=False, slow_mo=0) as (context, page):
            page.goto(target_url, wait_until="domcontentloaded", timeout=60000)
            
            # Wait for user to finish (either close browser OR press Enter in terminal)
            print("[BROWSER] Chrome is open. Waiting for you to complete login...")
            print("👉 Press [ENTER] in this terminal when you are done logging in, OR simply close the browser window.")

            import threading
            user_finished = threading.Event()

            def wait_for_enter():
                try:
                    input()
                    user_finished.set()
                except Exception:
                    pass

            t = threading.Thread(target=wait_for_enter, daemon=True)
            t.start()

            try:
                while not user_finished.is_set() and len(context.pages) > 0 and not page.is_closed():
                    time.sleep(0.5)
            except Exception:
                pass


            # Auto-save cookies across all targets
            try:
                cookies = context.cookies()
                accounts_dir = self.profile_mgr.base_dir / "accounts"
                accounts_dir.mkdir(parents=True, exist_ok=True)
                
                target_cookie_files = [
                    accounts_dir / f"{account_id}_cookies.json",
                    accounts_dir / f"{account_id}_{platform}_cookies.json",
                    session_dir / "cookies.json",
                    session_dir / f"{platform}_profile" / "cookies.json",
                    safe_session_dir / "cookies.json",
                ]
                for cf in target_cookie_files:
                    try:
                        cf.parent.mkdir(parents=True, exist_ok=True)
                        with open(cf, "w", encoding="utf-8") as f:
                            json.dump(cookies, f, indent=2)
                    except Exception:
                        pass
                print(f"[BROWSER] 🍪 Saved {len(cookies)} cookies across all profile directories.")

                # Extract handle
                detected_handle = ""
                cookie_map = {c.get("name"): c.get("value") for c in cookies if isinstance(c, dict)}
                if platform == "instagram":
                    if "ds_user" in cookie_map:
                        detected_handle = f"@{cookie_map['ds_user']}"
                    elif "ds_user_id" in cookie_map:
                        detected_handle = f"user_{cookie_map['ds_user_id']}"
                elif platform == "facebook":
                    if "c_user" in cookie_map:
                        detected_handle = f"fb_{cookie_map['c_user']}"
                elif platform == "tiktok":
                    if "sessionid" in cookie_map:
                        detected_handle = "@tiktok_creator"
                elif platform == "youtube":
                    if any(k in cookie_map for k in ["LOGIN_INFO", "SAPISID", "SID", "SSID", "__Secure-3PAPISID"]):
                        detected_handle = f"@{account_id} (YouTube Studio)"

                # Write status.json
                st_data = {
                    "status": "connected",
                    "connected": True,
                    "platform": platform,
                    "account_id": account_id,
                    "handle": detected_handle or f"@{platform.capitalize()} Profile",
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "message": f"Successfully connected to {platform.title()}!"
                }
                for st_dir in [session_dir / f"{platform}_profile", safe_session_dir]:
                    try:
                        st_dir.mkdir(parents=True, exist_ok=True)
                        with open(st_dir / "status.json", "w", encoding="utf-8") as f:
                            json.dump(st_data, f, indent=2)
                    except Exception:
                        pass

                # Update database
                try:
                    from web_app.app import app, db
                    from web_app.models import AccountPersona, SocialAccount
                    with app.app_context():
                        persona = AccountPersona.query.filter_by(id=account_id).first()
                        if persona:
                            setattr(persona, f"{platform}_status", "connected")
                            if detected_handle:
                                setattr(persona, f"{platform}_handle", detected_handle)
                            soc = SocialAccount.query.filter_by(user_id=persona.user_id, platform=platform).first()
                            if not soc:
                                soc = SocialAccount(
                                    user_id=persona.user_id,
                                    platform=platform,
                                    channel_name=detected_handle or f"{persona.username}_{platform[:2]}",
                                    is_active=True
                                )
                                db.session.add(soc)
                            else:
                                soc.channel_name = detected_handle or soc.channel_name
                                soc.is_active = True
                            db.session.commit()
                            print(f"[BROWSER] 💾 Database updated for persona '{account_id}' -> {platform} connected!")
                except Exception as db_err:
                    print(f"[BROWSER] DB notice: {db_err}")

            except Exception as e:
                print(f"[BROWSER] Warning saving cookies: {e}")

        print(f"[BROWSER] ✅ Session saved successfully for account '{account_id}'!\n")
        return True

