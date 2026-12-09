"""
Platform Interactive Login Worker (Isolated Playwright Chromium)
================================================================
Launches a 100% isolated, clean Chromium browser window on screen for
Instagram, TikTok, or Facebook sign-in.
- Uses dedicated profile in LocalAppData to eliminate OneDrive sharing violations.
- Never touches or launches the user's personal Edge or Chrome profiles.
- Monitors authentication cookies in real time.
- Syncs session cookies to disk and updates Going Merry database.
"""

import os
import sys
import json
import time
import ctypes
import argparse
from pathlib import Path

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36"
)

PLATFORM_CONFIG = {
    "instagram": {
        "login_url": "https://www.instagram.com/",
        "auth_cookies": ["sessionid"],
        "name": "Instagram"
    },
    "tiktok": {
        "login_url": "https://www.tiktok.com/login",
        "auth_cookies": ["sessionid", "sid_guard"],
        "name": "TikTok"
    },
    "facebook": {
        "login_url": "https://www.facebook.com/login",
        "auth_cookies": ["c_user", "xs"],
        "name": "Facebook"
    },
    "youtube": {
        "login_url": "https://accounts.google.com/ServiceLogin?service=youtube&continue=https%3A%2F%2Fstudio.youtube.com%2F",
        "auth_cookies": ["LOGIN_INFO", "SAPISID", "SID", "SSID", "__Secure-3PAPISID", "__Secure-3PSID"],
        "name": "YouTube Studio"
    }
}



def get_safe_profile_dir(account_id: str, platform: str) -> Path:
    """
    Returns an isolated profile directory:
    - On Linux / Docker: /app/uploader_profiles/sessions/<account_id>/<platform>_profile
    - On Windows: LocalAppData outside OneDrive to prevent sharing violations
    """
    if sys.platform != "win32":
        safe_dir = PROJECT_ROOT / "uploader_profiles" / "sessions" / account_id / f"{platform}_profile"
    else:
        local_app_data = os.environ.get("LOCALAPPDATA", r"C:\Users\vijay\AppData\Local")
        safe_dir = Path(local_app_data) / "GoingMerry" / "profiles" / account_id / f"{platform}_profile"
    safe_dir.mkdir(parents=True, exist_ok=True)
    return safe_dir



def _clean_stale_locks(profile_dir: Path):
    """Remove stale Chromium/Edge lock files and kill any orphaned processes holding them."""
    if sys.platform != "win32":
        try:
            import subprocess
            subprocess.run(["pkill", "-9", "-f", "chrome"], capture_output=True)
            subprocess.run(["pkill", "-9", "-f", "chromium"], capture_output=True)
        except Exception:
            pass
    try:
        import psutil
        dir_str = str(profile_dir).lower()
        for p in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                cmd = " ".join(p.info.get('cmdline') or []).lower()
                pname = p.info['name'].lower()
                if dir_str in cmd and ('chrome' in pname or 'msedge' in pname or 'node' in pname):
                    p.kill()
            except Exception:
                pass
    except Exception:
        pass

    time.sleep(0.3)
    lock_names = ["lockfile", "SingletonLock", "SingletonSocket", "SingletonCookie", "LOCK"]
    for name in lock_names:
        for f in profile_dir.rglob(name):
            try:
                if f.is_file():
                    f.unlink()
            except Exception:
                pass


def _bring_window_to_front(target_title_substring: str = "instagram"):
    """Brings only the target platform window to the foreground without stealing personal browser windows."""
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        SW_RESTORE = 9
        def cb(hwnd, _):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buff, length + 1)
                    title = buff.value.lower()
                    # Only target the specific platform window, never random Chrome/Edge personal windows
                    if target_title_substring.lower() in title:
                        user32.ShowWindow(hwnd, SW_RESTORE)
                        user32.SetForegroundWindow(hwnd)
                        user32.BringWindowToTop(hwnd)
                        return False
            return True
        EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.c_int)
        user32.EnumWindows(EnumProc(cb), 0)
    except Exception:
        pass


def run_interactive_login(account_id: str, platform: str, timeout_sec: int = 300, virtual: bool = False):
    import queue
    import base64
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    platform = platform.lower().strip()
    config = PLATFORM_CONFIG.get(platform)
    if not config:
        print(json.dumps({"success": False, "error": f"Unsupported platform: {platform}"}))
        return False

    # Also log worker output cleanly to instance/login_<acc>_<plat>.log without breaking Playwright stdout IPC
    log_path = PROJECT_ROOT / "instance" / f"login_{account_id}_{platform}.log"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass

    # 1. LocalAppData safe profile (outside OneDrive sync)
    safe_profile = get_safe_profile_dir(account_id, platform)
    _clean_stale_locks(safe_profile)

    # 2. Workspace mirror directory (for Going Merry status & dispatcher checks)
    workspace_profile = PROJECT_ROOT / "uploader_profiles" / "sessions" / account_id / f"{platform}_profile"
    workspace_profile.mkdir(parents=True, exist_ok=True)
    _clean_stale_locks(workspace_profile)

    def write_status(data):
        for target_dir in (safe_profile, workspace_profile):
            try:
                status_file = target_dir / "status.json"
                with open(status_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            except Exception as err:
                print(f"[{platform.upper()}_WORKER] Error writing status.json to {target_dir}: {err}")

    def write_vm_info(data):
        for target_dir in (safe_profile, workspace_profile):
            try:
                vf = target_dir / "vm_info.json"
                if data is None:
                    if vf.exists():
                        vf.unlink()
                else:
                    with open(vf, "w", encoding="utf-8") as f:
                        json.dump(data, f, indent=2)
            except Exception:
                pass

    write_vm_info(None)

    # Write initial launching status
    write_status({
        "status": "in_progress",
        "phase": "launching",
        "connected": False,
        "platform": platform,
        "account_id": account_id,
        "virtual": virtual,
        "message": f"Starting {'virtual Chromium' if virtual else 'browser'} for {config['name']}..."
    })

    print(f"[{platform.upper()}_WORKER] Starting {'virtual' if virtual else 'desktop'} login for {platform} (Account: {account_id})")
    print(f"[{platform.upper()}_WORKER] Isolated Profile (Safe Local Disk): {safe_profile}")

    action_queue: "queue.Queue[dict]" = queue.Queue()
    vm_state = {
        "frame": b"",
        "url": config["login_url"],
        "title": config["name"],
        "width": 1024,
        "height": 680,
        "file_requested": False,
    }
    vm_lock = threading.Lock()
    pending_file_chooser = {"fc": None, "ts": 0.0}
    hooked_pages = set()
    httpd = None

    if virtual:
        class _VmHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def do_GET(self):
                if self.path.startswith("/frame"):
                    with vm_lock:
                        frame = vm_state["frame"]
                        cur_url = vm_state["url"]
                        cur_title = vm_state["title"]
                        file_req = bool(vm_state.get("file_requested"))
                    if not frame:
                        self.send_response(204)
                        self.end_headers()
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(frame)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-VM-Url", cur_url[:500])
                    self.send_header("X-VM-Title", cur_title[:200])
                    self.send_header("X-VM-FileChooser", "1" if file_req else "0")
                    self.end_headers()
                    self.wfile.write(frame)
                    return

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                with vm_lock:
                    info = {
                        "url": vm_state["url"],
                        "title": vm_state["title"],
                        "width": vm_state["width"],
                        "height": vm_state["height"],
                        "file_requested": bool(vm_state.get("file_requested")),
                    }
                self.wfile.write(json.dumps(info).encode("utf-8"))

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0") or 0)
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    payload = json.loads(raw.decode("utf-8"))
                except Exception:
                    payload = {}
                action_queue.put(payload)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"ok":true}')

        class _VmServer(ThreadingHTTPServer):
            allow_reuse_address = True

        httpd = _VmServer(("127.0.0.1", 0), _VmHandler)
        vm_port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        write_vm_info({"port": vm_port, "width": 1024, "height": 680, "platform": platform})
        print(f"[{platform.upper()}_WORKER] Virtual stream IPC active on 127.0.0.1:{vm_port}")

    external_browser_proc = None
    cdp_browser = None

    def _find_real_browser_exe():
        if sys.platform != "win32":
            return None, None
        pref = os.environ.get("GOING_MERRY_BROWSER", "").lower().strip()
        candidates_map = {
            "chrome": [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            ],
            "edge": [
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            ],
            "brave": [
                r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
                os.path.join(os.environ.get("LOCALAPPDATA", ""), r"BraveSoftware\Brave-Browser\Application\brave.exe"),
            ],
        }
        order = ["chrome", "edge", "brave"]
        if pref in candidates_map:
            order = [pref] + [k for k in order if k != pref]
        names = {"chrome": "Google Chrome", "edge": "Microsoft Edge", "brave": "Brave Browser"}
        for key in order:
            for exe in candidates_map[key]:
                if exe and os.path.exists(exe):
                    return exe, names[key]
        return None, None

    def _close_browser_cleanly(ctx=None, cdp_br=None, ext_proc=None, pg=None):
        if ext_proc is not None:
            # Ask browser via CDP Browser.close so SQLite Cookies WAL flushes properly
            try:
                if ctx and pg and not pg.is_closed():
                    ctx.new_cdp_session(pg).send("Browser.close")
            except Exception:
                pass
            if cdp_br is not None:
                try:
                    cdp_br.close()
                except Exception:
                    pass
            try:
                ext_proc.wait(timeout=3.5)
            except Exception:
                try:
                    import psutil
                    parent = psutil.Process(ext_proc.pid)
                    for child in parent.children(recursive=True):
                        try: child.kill()
                        except Exception: pass
                    parent.kill()
                except Exception:
                    try: ext_proc.kill()
                    except Exception: pass
        elif ctx is not None:
            try:
                ctx.close()
            except Exception:
                pass

    try:
        try:
            from patchright.sync_api import sync_playwright
            using_patchright = True
        except ImportError:
            from playwright.sync_api import sync_playwright
            using_patchright = False

        real_exe, real_browser_name = _find_real_browser_exe()
        chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        chrome_exe_x86 = r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
        edge_exe_candidates = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
        has_chrome = os.path.exists(chrome_exe) or os.path.exists(chrome_exe_x86)
        has_edge = any(os.path.exists(p) for p in edge_exe_candidates)

        if has_chrome:
            use_channel = "chrome"
            browser_name = "Google Chrome"
        elif has_edge:
            use_channel = "msedge"
            browser_name = "Microsoft Edge"
        else:
            use_channel = None
            browser_name = "Chromium"

        with sync_playwright() as p:
            import socket as _sock
            import subprocess as _sp

            # Proxy routing: custom env proxy always honored; auto-tunnel only on cloud/Linux or when explicitly enabled
            proxy_server = None
            custom_proxy = os.environ.get("UPLOAD_PROXY") or os.environ.get("LOGIN_PROXY")
            use_auto_proxy = (sys.platform != "win32") or (os.environ.get("FORCE_LOCAL_PROXY") == "1")
            if custom_proxy:
                proxy_server = custom_proxy
                print(f"[{platform.upper()}_WORKER] 🌐 Using configured proxy: {custom_proxy}")
            elif use_auto_proxy:
                tunnel_port = int(os.environ.get("SOCKS_TUNNEL_PORT", 1080))
                for h in ("host.docker.internal", "172.17.0.1", "127.0.0.1"):
                    try:
                        s = _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM)
                        s.settimeout(0.3)
                        res = s.connect_ex((h, tunnel_port))
                        s.close()
                        if res == 0:
                            proxy_server = f"socks5://{h}:{tunnel_port}"
                            print(f"[{platform.upper()}_WORKER] 🛡️ Stealth Home Gateway ACTIVE! Routing login browser via Home SOCKS5 ({h}:{tunnel_port})")
                            break
                    except Exception:
                        pass

            context = None
            use_real_cdp = (sys.platform == "win32") and bool(real_exe) and (os.environ.get("USE_REAL_CDP", "1") != "0")

            if use_real_cdp:
                try:
                    with _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM) as s:
                        s.bind(("127.0.0.1", 0))
                        debug_port = s.getsockname()[1]

                    os_args = [
                        real_exe,
                        f"--remote-debugging-port={debug_port}",
                        f"--user-data-dir={safe_profile}",
                        "--no-first-run",
                        "--no-default-browser-check",
                    ]
                    if os.environ.get("ALLOW_BROWSER_EXTENSIONS", "0") != "1":
                        os_args.append("--disable-extensions")
                    if proxy_server:
                        os_args.append(f"--proxy-server={proxy_server}")
                    if virtual:
                        os_args.extend([
                            "--window-size=1024,680",
                            "--window-position=-2400,-2400",
                            "--disable-features=CalculateNativeWinOcclusion",
                            "--disable-backgrounding-occluded-windows",
                            "--disable-renderer-backgrounding",
                            "--disable-background-timer-throttling",
                        ])
                    else:
                        # Reset any previous virtual (-2400,-2400) window placement saved in Chromium Preferences
                        pref_file = safe_profile / "Default" / "Preferences"
                        if pref_file.exists():
                            try:
                                pref_data = json.loads(pref_file.read_text(encoding="utf-8", errors="ignore"))
                                wp = (pref_data.get("browser") or {}).get("window_placement")
                                if isinstance(wp, dict) and (wp.get("left", 0) < 0 or wp.get("top", 0) < 0):
                                    wp.update({"left": 40, "top": 40, "right": 1320, "bottom": 840, "maximized": False})
                                    pref_file.write_text(json.dumps(pref_data), encoding="utf-8")
                            except Exception:
                                pass
                        os_args.extend(["--window-size=1280,800", "--window-position=40,40"])
                    os_args.append("about:blank")

                    browser_name = real_browser_name
                    print(f"[{platform.upper()}_WORKER] Launching unmodified {browser_name} + {'Patchright' if using_patchright else 'Playwright'} CDP (port {debug_port})...")
                    si = _sp.STARTUPINFO()
                    si.dwFlags |= _sp.STARTF_USESHOWWINDOW
                    si.wShowWindow = 1  # SW_SHOWNORMAL: never inherit SW_HIDE from background server tasks
                    popen_flags = 0 if virtual else (getattr(_sp, "DETACHED_PROCESS", 0) | getattr(_sp, "CREATE_NEW_PROCESS_GROUP", 0))
                    external_browser_proc = _sp.Popen(
                        os_args,
                        stdout=_sp.DEVNULL,
                        stderr=_sp.DEVNULL,
                        startupinfo=si,
                        creationflags=popen_flags,
                    )

                    for _ in range(40):
                        if external_browser_proc.poll() is not None:
                            raise RuntimeError(f"{browser_name} exited early (code={external_browser_proc.returncode})")
                        try:
                            cdp_browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{debug_port}")
                            break
                        except Exception:
                            time.sleep(0.25)

                    if cdp_browser is None or not cdp_browser.contexts:
                        raise RuntimeError("Could not attach CDP to real desktop browser")
                    context = cdp_browser.contexts[0]
                except Exception as cdp_boot_err:
                    print(f"[{platform.upper()}_WORKER] Real CDP launch notice ({cdp_boot_err}), falling back to Patchright persistent context...")
                    _close_browser_cleanly(None, cdp_browser, external_browser_proc, None)
                    cdp_browser = None
                    external_browser_proc = None
                    context = None

            if context is None:
                launch_args = [
                    '--disable-blink-features=AutomationControlled',
                    '--no-first-run',
                    '--no-default-browser-check',
                    '--disable-infobars',
                ]
                if virtual:
                    launch_args.extend([
                        '--window-size=1024,680',
                        '--window-position=-2400,-2400',
                        '--disable-features=CalculateNativeWinOcclusion',
                        '--disable-backgrounding-occluded-windows',
                        '--disable-renderer-backgrounding',
                        '--disable-background-timer-throttling',
                    ])
                else:
                    launch_args.extend(['--start-maximized', '--window-size=1280,800', '--window-position=40,40'])
                if sys.platform != "win32":
                    launch_args.extend([
                        '--no-sandbox',
                        '--disable-dev-shm-usage',
                        '--disable-gpu',
                    ])
                launch_kwargs = {
                    "user_data_dir": str(safe_profile),
                    "headless": False,
                    "ignore_default_args": ["--enable-automation"],
                    "args": launch_args,
                }
                if not use_channel:
                    launch_kwargs["user_agent"] = DEFAULT_USER_AGENT
                if virtual:
                    launch_kwargs["viewport"] = {"width": 1024, "height": 680}
                else:
                    launch_kwargs["no_viewport"] = True
                if proxy_server:
                    launch_kwargs["proxy"] = {"server": proxy_server}
                if use_channel:
                    launch_kwargs["channel"] = use_channel
                    print(f"[{platform.upper()}_WORKER] Launching {browser_name} via {'Patchright' if using_patchright else 'Playwright'} (channel='{use_channel}')...")
                else:
                    print(f"[{platform.upper()}_WORKER] Launching bundled Chromium via {'Patchright' if using_patchright else 'Playwright'}...")

                try:
                    context = p.chromium.launch_persistent_context(**launch_kwargs)
                except Exception as ch_err:
                    if "channel" in launch_kwargs:
                        print(f"[{platform.upper()}_WORKER] Channel '{launch_kwargs['channel']}' failed ({ch_err}), falling back to bundled Chromium...")
                        launch_kwargs.pop("channel", None)
                        browser_name = "Chromium"
                        context = p.chromium.launch_persistent_context(**launch_kwargs)
                    else:
                        raise

            pages = context.pages
            page = pages[0] if pages else context.new_page()
            cdp = None
            if virtual:
                try:
                    cdp = context.new_cdp_session(page)
                    if external_browser_proc is not None:
                        cdp.send("Emulation.setDeviceMetricsOverride", {
                            "width": 1024,
                            "height": 680,
                            "deviceScaleFactor": 1,
                            "mobile": False,
                        })
                except Exception as cdp_err:
                    print(f"[{platform.upper()}_WORKER] CDP init notice: {cdp_err}")

            def _attach_virtual_hooks(target_page):
                if not virtual or target_page is None:
                    return
                pid = id(target_page)
                if pid in hooked_pages:
                    return
                hooked_pages.add(pid)

                def _on_fc(fc):
                    pending_file_chooser["fc"] = fc
                    pending_file_chooser["ts"] = time.time()
                    with vm_lock:
                        vm_state["file_requested"] = True
                    print(f"[{platform.upper()}_WORKER] 📎 File picker requested in virtual browser!")

                try:
                    target_page.on("filechooser", _on_fc)
                    target_page.on("crash", lambda *_: print(f"[{platform.upper()}_WORKER] ⚠️ Page crash event detected!"))
                except Exception:
                    pass

            _attach_virtual_hooks(page)

            # Only inject webdriver patch on legacy Playwright fallback (Patchright & Real CDP already report False natively)
            if not using_patchright and external_browser_proc is None:
                page.add_init_script("""
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    });
                """)

            print(f"[{platform.upper()}_WORKER] Navigating to {config['login_url']}...")
            try:
                page.goto(
                    config["login_url"],
                    wait_until="commit" if virtual else "domcontentloaded",
                    timeout=15000 if virtual else 30000,
                )
            except Exception as nav_err:
                print(f"[{platform.upper()}_WORKER] Initial nav note: {nav_err}")

            # Prevent Meta OIDC from hijacking Instagram to Facebook login
            if platform == "instagram" and "facebook.com" in page.url:
                print(f"[INSTAGRAM_WORKER] Detected Meta OIDC redirect to Facebook ({page.url}). Forcing return to pure Instagram...")
                try:
                    time.sleep(1)
                    page.goto("https://www.instagram.com/", wait_until="domcontentloaded", timeout=20000)
                except Exception as ig_err:
                    print(f"[INSTAGRAM_WORKER] Re-nav note: {ig_err}")

            if not virtual:
                page.bring_to_front()
                time.sleep(1)
                _bring_window_to_front()

            write_status({
                "status": "in_progress",
                "phase": "waiting_for_user",
                "connected": False,
                "platform": platform,
                "account_id": account_id,
                "virtual": virtual,
                "message": f"Live {browser_name} stream ready! Sign into {config['name']} inside the virtual screen."
                if virtual else f"Clean {browser_name} open! Please enter your credentials for {config['name']}."
            })

            print(f"[{platform.upper()}_WORKER] {'Virtual screen' if virtual else 'Isolated window'} active! Waiting for sign-in ({timeout_sec}s timeout)...")
            start_time = time.time()
            logged_in = False
            detected_handle = ""
            last_tick = 0
            last_cookie_check = 0.0
            last_frame_cap = 0.0
            last_good_cookies = []
            last_good_url = ""
            auth_stable_since = None
            last_gate_note = ""

            def _is_auth_gate(plat: str, cur_url: str, pg) -> bool:
                u = (cur_url or "").lower()
                if not u or u.startswith("about:") or u.startswith("chrome-error:"):
                    return True
                gate_map = {
                    "instagram": (
                        "/accounts/login", "/accounts/onetap", "/accounts/suspended",
                        "/accounts/disabled", "/accounts/confirm", "/challenge",
                        "/two_factor", "/consent", "/checkpoint", "/appeal",
                        "/identity", "coig_ufac", "auth.meta.com", "accountscenter.meta.com",
                    ),
                    "facebook": (
                        "/checkpoint", "/two_step_verification", "/login",
                        "/recover", "/consent", "authentication",
                        "/confirmemail", "/confirm_email", "/confirm",
                        "/reg", "/r.php", "/suspended", "/disabled",
                        "/appeal", "/identity", "/accountquality",
                        "/help/contact", "auth.meta.com", "accountscenter.meta.com",
                    ),
                    "tiktok": ("/login", "captcha", "verify", "passport"),
                    "youtube": ("accounts.google.com", "/signin", "servicelogin", "myaccount.google.com"),
                }
                if any(tok in u for tok in gate_map.get(plat, ())):
                    return True
                if pg is not None:
                    try:
                        if plat == "facebook":
                            code_inputs = pg.locator("input[name='code'], #code_in_cliff").count()
                            if code_inputs > 0:
                                return True
                        snippet = pg.evaluate("() => (document.body && document.body.innerText || '').slice(0, 1200).toLowerCase()")
                        gate_phrases = (
                            "confirm you're human",
                            "confirm you’re human",
                            "confirm you're a real person",
                            "confirm you’re a real person",
                            "confirm it's you",
                            "confirm your identity",
                            "confirm your account",
                            "confirm your email",
                            "enter the confirmation code",
                            "to confirm your account",
                            "i didn't get the code",
                            "didn't get the code",
                            "start video selfie",
                            "take a video selfie",
                            "upload your id",
                            "upload a photo id",
                            "upload a photo of yourself",
                            "upload an image",
                            "we suspended your account",
                            "your account has been suspended",
                            "we locked your account",
                            "your account has been disabled",
                            "we need more info",
                            "two-factor authentication",
                            "check your notifications on another device",
                            "approve login",
                            "enter the security code",
                            "suspicious login",
                        )
                        if any(gp in snippet for gp in gate_phrases):
                            return True
                    except Exception:
                        # Pause auto-close checks while the page DOM is mid-navigation/redirect
                        return True
                return False

            def _capture_vm_frame():
                nonlocal cdp
                if not virtual:
                    return
                try:
                    if not cdp:
                        cdp = context.new_cdp_session(page)
                    shot = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 68, "fromSurface": True})
                    jpg = base64.b64decode(shot.get("data", ""))
                    with vm_lock:
                        if jpg:
                            vm_state["frame"] = jpg
                        try:
                            vm_state["url"] = page.url or vm_state["url"]
                            vm_state["title"] = page.title() or vm_state["title"]
                        except Exception:
                            pass
                except Exception:
                    try:
                        jpg = page.screenshot(type="jpeg", quality=68)
                        with vm_lock:
                            if jpg:
                                vm_state["frame"] = jpg
                    except Exception:
                        pass

            def _process_vm_actions():
                nonlocal page, cdp
                # Follow newest web popup/tab (OAuth/SSO), never browser extension/internal tabs
                try:
                    if context.pages:
                        newest = context.pages[-1]
                        n_url = (newest.url or "").lower() if not newest.is_closed() else ""
                        if (
                            newest != page
                            and not newest.is_closed()
                            and not n_url.startswith(("chrome-extension://", "extension://", "edge://", "chrome://", "devtools://", "about:"))
                        ):
                            page = newest
                            cdp = context.new_cdp_session(page)
                            _attach_virtual_hooks(page)
                except Exception:
                    pass

                while not action_queue.empty():
                    try:
                        act = action_queue.get_nowait()
                    except queue.Empty:
                        break
                    kind = (act.get("action") or "").lower()
                    try:
                        if kind == "click":
                            x = float(act.get("x", 0))
                            y = float(act.get("y", 0))
                            btn = act.get("button", "left")
                            page.mouse.click(x, y, button=btn)
                        elif kind == "dblclick":
                            page.mouse.dblclick(float(act.get("x", 0)), float(act.get("y", 0)))
                        elif kind == "wheel":
                            page.mouse.wheel(float(act.get("dx", 0)), float(act.get("dy", 0)))
                        elif kind == "text":
                            txt = str(act.get("text", ""))
                            if txt:
                                page.keyboard.type(txt, delay=15)
                        elif kind == "key":
                            key_name = str(act.get("key", ""))
                            if key_name:
                                page.keyboard.press(key_name)
                        elif kind == "goto":
                            target_url = str(act.get("url", "")).strip()
                            if target_url:
                                if not target_url.startswith(("http://", "https://")):
                                    target_url = "https://" + target_url
                                page.goto(target_url, wait_until="domcontentloaded", timeout=25000)
                        elif kind == "back":
                            page.go_back(wait_until="domcontentloaded", timeout=15000)
                        elif kind == "reload":
                            page.reload(wait_until="domcontentloaded", timeout=20000)
                        elif kind == "set_files":
                            paths = [str(pth) for pth in (act.get("paths") or []) if pth and Path(str(pth)).exists()]
                            fc = pending_file_chooser.get("fc")
                            if paths:
                                if fc is not None:
                                    fc.set_files(paths)
                                else:
                                    fi = page.locator("input[type='file']").first
                                    if fi.count() > 0:
                                        fi.set_input_files(paths)
                            pending_file_chooser["fc"] = None
                            with vm_lock:
                                vm_state["file_requested"] = False
                            _capture_vm_frame()
                        elif kind == "clear_file_request":
                            pending_file_chooser["fc"] = None
                            with vm_lock:
                                vm_state["file_requested"] = False
                        elif kind == "show_on_screen" and cdp:
                            try:
                                win = cdp.send("Browser.getWindowForTarget")
                                cdp.send("Browser.setWindowBounds", {
                                    "windowId": win["windowId"],
                                    "bounds": {"left": 60, "top": 60, "width": 1100, "height": 760, "windowState": "normal"}
                                })
                                page.bring_to_front()
                            except Exception:
                                pass
                    except Exception as act_err:
                        print(f"[{platform.upper()}_WORKER] Action '{kind}' notice: {act_err}")

            _capture_vm_frame()

            while time.time() - start_time < timeout_sec:
                # Check if external desktop browser or page was closed by user
                try:
                    if external_browser_proc is not None and external_browser_proc.poll() is not None:
                        print(f"[{platform.upper()}_WORKER] External {browser_name} window closed by user.")
                        break
                    if not context.pages or (page and page.is_closed()):
                        if context.pages:
                            page = context.pages[-1]
                            if virtual:
                                try: cdp = context.new_cdp_session(page)
                                except Exception: pass
                        else:
                            print(f"[{platform.upper()}_WORKER] Browser page was closed by user.")
                            break
                except Exception:
                    break

                if virtual:
                    _process_vm_actions()
                    now_f = time.time()
                    if now_f - last_frame_cap >= 0.18:
                        last_frame_cap = now_f
                        _capture_vm_frame()

                now_c = time.time()
                if now_c - last_cookie_check >= (1.2 if virtual else 0.0):
                    last_cookie_check = now_c
                else:
                    time.sleep(0.08)
                    continue

                try:
                    current_url = page.url.lower() if page else ""
                    if current_url and not current_url.startswith("about:"):
                        last_good_url = current_url
                    cookies = context.cookies()
                    if cookies:
                        last_good_cookies = cookies

                    cookie_names = {c.get("name") for c in cookies}

                    if platform == "instagram":
                        # Strict check: MUST have domain sessionid AND NOT be on Meta suspended/challenge/login/consent gate
                        ig_has_session = any(
                            isinstance(c, dict)
                            and "instagram.com" in str(c.get("domain", "")).lower()
                            and c.get("name") == "sessionid"
                            for c in cookies
                        )
                        if ig_has_session:
                            if _is_auth_gate("instagram", current_url, page):
                                auth_stable_since = None
                                if last_gate_note != current_url:
                                    last_gate_note = current_url
                                    print(f"[INSTAGRAM_WORKER] ⏳ On verification/checkpoint screen ({current_url[:80]}), keeping browser open...")
                                    write_status({
                                        "status": "in_progress",
                                        "phase": "waiting_for_user",
                                        "connected": False,
                                        "platform": platform,
                                        "account_id": account_id,
                                        "message": "Instagram verification/checkpoint detected — complete it in the browser (or click OPEN DIRECT CHROME ON PC)."
                                    })
                            else:
                                ig_id_fallback = ""
                                for c in cookies:
                                    if c.get("name") == "ds_user" and c.get("value"):
                                        detected_handle = f"@{str(c['value']).lstrip('@')}"
                                    elif c.get("name") == "ds_user_id" and c.get("value"):
                                        ig_id_fallback = f"user_{c['value']}"
                                if not detected_handle or detected_handle.startswith("user_"):
                                    try:
                                        from clipper.core.account_analytics import extract_live_platform_metrics, is_placeholder_handle
                                        probe = extract_live_platform_metrics(page, "instagram", cookies=cookies, navigate=False)
                                        if probe.get("handle") and not is_placeholder_handle("instagram", probe["handle"]):
                                            detected_handle = probe["handle"]
                                    except Exception:
                                        pass
                                if not detected_handle and ig_id_fallback:
                                    detected_handle = ig_id_fallback
                                if auth_stable_since is None:
                                    auth_stable_since = time.time()
                                    write_status({
                                        "status": "in_progress",
                                        "phase": "verifying_redirect",
                                        "connected": False,
                                        "platform": platform,
                                        "account_id": account_id,
                                        "handle": detected_handle or "@Instagram Profile",
                                        "message": "Login detected — confirming Instagram stays unlocked (3s)..."
                                    })
                                elif (time.time() - auth_stable_since) >= 3.0:
                                    logged_in = True
                                    print(f"[{platform.upper()}_WORKER] ✅ Instagram session verified! (handle: {detected_handle or 'authenticated'})")
                                    write_status({
                                        "status": "in_progress",
                                        "phase": "saving_session",
                                        "connected": False,
                                        "platform": platform,
                                        "account_id": account_id,
                                        "handle": detected_handle or "@Instagram Profile",
                                        "message": f"Saving verified session cookies for {detected_handle or 'Instagram'}..."
                                    })
                                    break
                        else:
                            auth_stable_since = None

                    elif platform == "tiktok":
                        if current_url.startswith("chrome-error://"):
                            auth_stable_since = None
                            if last_gate_note != "chrome-error":
                                last_gate_note = "chrome-error"
                                write_status({
                                    "status": "in_progress",
                                    "phase": "waiting_for_user",
                                    "connected": False,
                                    "platform": platform,
                                    "account_id": account_id,
                                    "message": "TikTok unreachable on this network — turn on VPN or configure UPLOAD_PROXY/LOGIN_PROXY, then reload."
                                })
                        else:
                            tt_has_session = any(
                                isinstance(c, dict)
                                and "tiktok.com" in str(c.get("domain", "")).lower()
                                and c.get("name") in ("sessionid", "sid_guard")
                                for c in cookies
                            )
                            if tt_has_session and not _is_auth_gate("tiktok", current_url, page):
                                if not detected_handle:
                                    try:
                                        from clipper.core.account_analytics import extract_live_platform_metrics
                                        tt_probe = extract_live_platform_metrics(page, "tiktok", cookies=cookies, navigate=False)
                                        if tt_probe.get("handle"):
                                            detected_handle = tt_probe["handle"]
                                    except Exception:
                                        pass
                                if auth_stable_since is None:
                                    auth_stable_since = time.time()
                                    write_status({
                                        "status": "in_progress",
                                        "phase": "verifying_redirect",
                                        "connected": False,
                                        "platform": platform,
                                        "account_id": account_id,
                                        "handle": detected_handle or "@TikTok Profile",
                                        "message": "TikTok login detected — confirming session (2.5s)..."
                                    })
                                elif (time.time() - auth_stable_since) >= 2.5:
                                    logged_in = True
                                    print(f"[{platform.upper()}_WORKER] ✅ TikTok session verified! ({detected_handle or 'authenticated'})")
                                    write_status({
                                        "status": "in_progress",
                                        "phase": "saving_session",
                                        "connected": False,
                                        "platform": platform,
                                        "account_id": account_id,
                                        "handle": detected_handle or "@TikTok Profile",
                                        "message": f"Saving verified TikTok session for {detected_handle or 'TikTok'}..."
                                    })
                                    break
                            else:
                                auth_stable_since = None

                    elif platform == "facebook":
                        fb_cookie_map = {
                            c.get("name"): c.get("value")
                            for c in cookies
                            if isinstance(c, dict)
                            and "facebook.com" in str(c.get("domain", "")).lower()
                            and c.get("name")
                        }
                        fb_has_session = bool(fb_cookie_map.get("c_user") and fb_cookie_map.get("xs"))
                        if fb_has_session:
                            if _is_auth_gate("facebook", current_url, page):
                                auth_stable_since = None
                                if last_gate_note != current_url:
                                    last_gate_note = current_url
                                    print(f"[FACEBOOK_WORKER] ⏳ On verification/checkpoint screen ({current_url[:80]}), keeping browser open...")
                                    write_status({
                                        "status": "in_progress",
                                        "phase": "waiting_for_user",
                                        "connected": False,
                                        "platform": platform,
                                        "account_id": account_id,
                                        "message": "Facebook checkpoint/2FA detected — approve or complete it in the browser (or click OPEN DIRECT CHROME ON PC)."
                                    })
                            else:
                                for c in cookies:
                                    if c.get("name") == "c_user":
                                        detected_handle = f"fb_{c['value']}"
                                if auth_stable_since is None:
                                    auth_stable_since = time.time()
                                    write_status({
                                        "status": "in_progress",
                                        "phase": "verifying_redirect",
                                        "connected": False,
                                        "platform": platform,
                                        "account_id": account_id,
                                        "handle": detected_handle or "@Facebook Page",
                                        "message": "Login detected — confirming Facebook stays unlocked (3s)..."
                                    })
                                elif (time.time() - auth_stable_since) >= 3.0:
                                    logged_in = True
                                    print(f"[{platform.upper()}_WORKER] ✅ Facebook session verified!")
                                    write_status({
                                        "status": "in_progress",
                                        "phase": "saving_session",
                                        "connected": False,
                                        "platform": platform,
                                        "account_id": account_id,
                                        "handle": detected_handle or "@Facebook Page",
                                        "message": "Saving verified Facebook session cookies..."
                                    })
                                    break
                        else:
                            auth_stable_since = None

                    elif platform == "youtube":
                        is_studio = (
                            "studio.youtube.com" in current_url 
                            and "accounts.google.com" not in current_url 
                            and "signin" not in current_url
                            and "servicelogin" not in current_url
                        )
                        if is_studio:
                            # Give YouTube Studio time to fully render and write persistent tokens
                            try:
                                create_icon = page.locator("#create-icon, [aria-label*='Create'], #avatar-btn, ytcp-entity-page").first
                                create_icon.wait_for(state="visible", timeout=20000)
                            except Exception:
                                pass

                            try:
                                ch_elem = page.locator("#channel-title, #entity-name, ytcp-entity-page #entity-name, [aria-label*='Channel']").first
                                if ch_elem.count() > 0:
                                    detected_handle = ch_elem.inner_text().strip()
                            except Exception:
                                pass
                            if not detected_handle:
                                detected_handle = f"@{account_id} (YouTube Studio)"

                            print(f"[{platform.upper()}_WORKER] ✅ YouTube Studio loaded! ({detected_handle}) - Allowing 6s for auth tokens to settle...")
                            write_status({
                                "status": "in_progress",
                                "phase": "saving_session",
                                "connected": False,
                                "platform": platform,
                                "account_id": account_id,
                                "handle": detected_handle,
                                "message": f"YouTube Studio loaded! Saving Google session tokens for {detected_handle}..."
                            })
                            time.sleep(6)
                            logged_in = True
                            break

                except Exception:
                    pass

                # Also check status.json in case user clicked "I HAVE FINISHED LOGGING IN" in dashboard
                for st_dir in (workspace_profile, safe_profile):
                    st_file = st_dir / "status.json"
                    if st_file.exists():
                        try:
                            with open(st_file, "r", encoding="utf-8") as f:
                                st = json.load(f)
                            if st.get("verified_by") == "user_confirmation":
                                print(f"[{platform.upper()}_WORKER] Confirmed connected via dashboard button!")
                                logged_in = True
                                break
                        except Exception:
                            pass
                if logged_in:
                    break

                elapsed = int(time.time() - start_time)
                if elapsed - last_tick >= 10:
                    last_tick = elapsed
                    print(f"[{platform.upper()}_WORKER] Waiting for login ({elapsed}s / {timeout_sec}s)...")

                time.sleep(0.12 if virtual else 1.5)

            # Final cookie extraction
            final_cookies = []
            try:
                final_cookies = context.cookies()
            except Exception:
                final_cookies = last_good_cookies

            if not final_cookies and last_good_cookies:
                final_cookies = last_good_cookies

            # If closed after login, verify strictly from last good cookies AND last non-gate URL
            if not logged_in and final_cookies and not _is_auth_gate(platform, last_good_url, None):
                c_names = {c.get("name") for c in final_cookies}
                if platform == "instagram" and any(isinstance(c, dict) and "instagram.com" in str(c.get("domain", "")).lower() and c.get("name") == "sessionid" for c in final_cookies):
                    logged_in = True
                    for c in final_cookies:
                        if c.get("name") == "ds_user":
                            detected_handle = f"@{c['value']}"
                        elif c.get("name") == "ds_user_id" and not detected_handle:
                            detected_handle = f"user_{c['value']}"
                elif platform == "tiktok" and any(isinstance(c, dict) and "tiktok.com" in str(c.get("domain", "")).lower() and c.get("name") in ("sessionid", "sid_guard") for c in final_cookies):
                    logged_in = True
                elif platform == "facebook":
                    fb_ck = {
                        c.get("name"): c.get("value")
                        for c in final_cookies
                        if isinstance(c, dict) and "facebook.com" in str(c.get("domain", "")).lower() and c.get("name")
                    }
                    if fb_ck.get("c_user") and fb_ck.get("xs"):
                        logged_in = True
                        if not detected_handle:
                            detected_handle = f"fb_{fb_ck['c_user']}"
                elif platform == "youtube" and any(k in c_names for k in ["LOGIN_INFO", "SAPISID", "SID", "SSID", "__Secure-3PAPISID", "__Secure-3PSID"]):
                    logged_in = True
                    if not detected_handle:
                        detected_handle = f"@{account_id} (YouTube Studio)"

            if logged_in:
                # Harvest real handle, subscriber/follower count, and views BEFORE closing live browser
                live_metrics = {}
                try:
                    if page and not page.is_closed():
                        from clipper.core.account_analytics import (
                            extract_live_platform_metrics,
                            is_placeholder_handle,
                            save_youtube_channel_snapshot,
                        )
                        live_metrics = extract_live_platform_metrics(
                            page, platform, cookies=final_cookies, navigate=True
                        )
                        live_h = live_metrics.get("handle")
                        if live_h and (not detected_handle or not is_placeholder_handle(platform, live_h)):
                            if is_placeholder_handle(platform, detected_handle) or not is_placeholder_handle(platform, live_h):
                                detected_handle = live_h
                        if platform == "youtube" and live_metrics:
                            save_youtube_channel_snapshot(account_id, live_metrics)
                except Exception as stat_err:
                    print(f"[{platform.upper()}_WORKER] Live metrics notice: {stat_err}")

                # Close browser FIRST so Windows/Chromium unlocks and flushes Default/Network/Cookies
                _close_browser_cleanly(context, cdp_browser, external_browser_proc, page)
                external_browser_proc = None
                cdp_browser = None
                time.sleep(0.5)

                # Save cookies to disk across all targets
                if final_cookies:
                    accounts_dir = PROJECT_ROOT / "uploader_profiles" / "accounts"
                    accounts_dir.mkdir(parents=True, exist_ok=True)
                    account_session_root = PROJECT_ROOT / "uploader_profiles" / "sessions" / account_id
                    account_session_root.mkdir(parents=True, exist_ok=True)

                    target_cookie_files = [
                        safe_profile / "cookies.json",
                        workspace_profile / "cookies.json",
                        account_session_root / f"{platform}_profile" / "cookies.json",
                        accounts_dir / f"{account_id}_{platform}_cookies.json"
                    ]
                    for cf in target_cookie_files:
                        try:
                            cf.parent.mkdir(parents=True, exist_ok=True)
                            with open(cf, "w", encoding="utf-8") as f:
                                json.dump(final_cookies, f, indent=2)
                        except Exception as ck_err:
                            print(f"[{platform.upper()}_WORKER] Warning saving to {cf}: {ck_err}")

                    # Merge (never overwrite) into shared combined cookie jars so platforms never erase each other
                    for shared_cf in (account_session_root / "cookies.json", accounts_dir / f"{account_id}_cookies.json"):
                        try:
                            merged = {}
                            if shared_cf.exists():
                                for old_c in json.loads(shared_cf.read_text(encoding="utf-8")):
                                    if isinstance(old_c, dict):
                                        merged[(old_c.get("domain", ""), old_c.get("name", ""), old_c.get("path", "/"))] = old_c
                            for new_c in final_cookies:
                                if isinstance(new_c, dict):
                                    merged[(new_c.get("domain", ""), new_c.get("name", ""), new_c.get("path", "/"))] = new_c
                            shared_cf.parent.mkdir(parents=True, exist_ok=True)
                            shared_cf.write_text(json.dumps(list(merged.values()), indent=2), encoding="utf-8")
                        except Exception as merge_err:
                            print(f"[{platform.upper()}_WORKER] Shared cookie merge notice: {merge_err}")

                    # Sync Chromium Cookies DB only to platform-specific dirs after context.close()
                    try:
                        import shutil
                        src_net = safe_profile / "Default" / "Network"
                        dst_targets = [
                            workspace_profile / "Default" / "Network",
                            account_session_root / f"{platform}_profile" / "Default" / "Network"
                        ]
                        if src_net.exists():
                            for dst_net in dst_targets:
                                dst_net.mkdir(parents=True, exist_ok=True)
                                for item in ["Cookies", "Cookies-journal"]:
                                    if (src_net / item).exists():
                                        shutil.copy2(src_net / item, dst_net / item)
                    except Exception as copy_err:
                        print(f"[{platform.upper()}_WORKER] Cookie DB sync notice: {copy_err}")

                    print(f"[{platform.upper()}_WORKER] Saved {len(final_cookies)} session cookies across all workspace paths.")

                # Update database BEFORE signaling connected to status.json
                try:
                    from web_app.app import app, db
                    from web_app.models import AccountPersona, SocialAccount

                    with app.app_context():
                        persona = AccountPersona.query.filter_by(id=account_id).first()
                        if persona:
                            from datetime import datetime
                            fol_count = live_metrics.get("followers") if isinstance(live_metrics, dict) else None
                            sub_count = live_metrics.get("subscribers") if isinstance(live_metrics, dict) else None
                            views_28d = live_metrics.get("views_28d") if isinstance(live_metrics, dict) else None

                            if platform == "instagram":
                                persona.instagram_status = "connected"
                                if detected_handle: persona.instagram_handle = detected_handle
                                if fol_count is not None: persona.instagram_followers = int(fol_count)
                            elif platform == "tiktok":
                                persona.tiktok_status = "connected"
                                if detected_handle: persona.tiktok_handle = detected_handle
                                if fol_count is not None: persona.tiktok_followers = int(fol_count)
                            elif platform == "facebook":
                                persona.facebook_status = "connected"
                                if detected_handle: persona.facebook_handle = detected_handle
                                if fol_count is not None: persona.facebook_followers = int(fol_count)
                            elif platform == "youtube":
                                persona.youtube_status = "connected"
                                if detected_handle: persona.youtube_handle = detected_handle
                                if sub_count is not None: persona.youtube_subscribers = int(sub_count)
                                if views_28d is not None:
                                    persona.monthly_views_cache = max(int(persona.monthly_views_cache or 0), int(views_28d))

                            if fol_count is not None or sub_count is not None:
                                persona.metrics_updated_at = datetime.utcnow()

                            soc = SocialAccount.query.filter_by(user_id=persona.user_id, platform=platform).first()
                            stat_val = int(sub_count if sub_count is not None else (fol_count or 0))
                            if not soc:
                                soc = SocialAccount(
                                    user_id=persona.user_id,
                                    platform=platform,
                                    channel_name=detected_handle or f"{persona.username}_{platform[:2]}",
                                    follower_count=stat_val,
                                    is_active=True
                                )
                                db.session.add(soc)
                            else:
                                if detected_handle:
                                    soc.channel_name = detected_handle
                                if fol_count is not None or sub_count is not None:
                                    soc.follower_count = stat_val
                                soc.is_active = True

                            db.session.commit()
                            print(f"[{platform.upper()}_WORKER] Updated DB for persona '{account_id}' -> connected ({detected_handle})")
                except Exception as db_err:
                    print(f"[{platform.upper()}_WORKER] DB update notice: {db_err}")

                result = {
                    "success": True,
                    "status": "connected",
                    "connected": True,
                    "phase": "completed",
                    "platform": platform,
                    "account_id": account_id,
                    "handle": detected_handle or f"@{platform.capitalize()} Profile",
                    "profile_dir": str(safe_profile),
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "message": f"Successfully connected to {config['name']}!"
                }
                write_status(result)
                _clean_stale_locks(safe_profile)
                print(json.dumps(result))
                return True

            else:
                _close_browser_cleanly(context, cdp_browser, external_browser_proc, page)
                external_browser_proc = None
                cdp_browser = None

                _clean_stale_locks(safe_profile)
                result = {
                    "success": False,
                    "status": "not_connected",
                    "connected": False,
                    "platform": platform,
                    "account_id": account_id,
                    "error": "Login window was closed or timed out before completion (no session detected)."
                }
                write_status(result)
                print(json.dumps(result))
                return False

    except Exception as e:
        err_msg = str(e)
        print(f"[{platform.upper()}_WORKER] Exception: {err_msg}")
        try:
            with open(log_path, "a", encoding="utf-8") as lf:
                lf.write(f"[{time.strftime('%H:%M:%S')}] Exception: {err_msg}\n")
        except Exception:
            pass
        _clean_stale_locks(safe_profile)
        result = {
            "success": False,
            "status": "error",
            "connected": False,
            "platform": platform,
            "account_id": account_id,
            "error": err_msg
        }
        write_status(result)
        print(json.dumps(result))
        return False
    finally:
        if external_browser_proc is not None:
            _close_browser_cleanly(None, cdp_browser, external_browser_proc, None)
        try:
            import shutil
            shutil.rmtree(safe_profile / "_vm_uploads", ignore_errors=True)
        except Exception:
            pass
        write_vm_info(None)
        if httpd:
            try:
                httpd.shutdown()
                httpd.server_close()
            except Exception:
                pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Interactive Platform Login Worker")
    parser.add_argument("--account-id", type=str, required=True, help="Unique account persona ID")
    parser.add_argument("--platform", type=str, required=True, choices=["instagram", "tiktok", "facebook", "youtube"])
    parser.add_argument("--profile-dir", type=str, default="", help="Custom persistent profile directory")
    parser.add_argument("--timeout", type=int, default=300, help="Login timeout in seconds (default: 300)")
    parser.add_argument("--virtual", action="store_true", help="Stream live virtual browser frames & input over loopback HTTP")
    args = parser.parse_args()

    run_interactive_login(
        account_id=args.account_id,
        platform=args.platform,
        timeout_sec=args.timeout,
        virtual=args.virtual,
    )
