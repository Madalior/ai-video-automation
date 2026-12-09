"""
Going Merry — Platform Authentication API Routes
================================================
Handles real, physical multi-platform connection (YouTube Google OAuth,
Instagram, TikTok, Facebook Playwright persistent browser sessions)
across all 30+ creator personas.
"""

import os
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from web_app.app import db
from web_app.models import AccountPersona
from clipper.uploader.platform_auth_manager import PlatformAuthManager

platform_auth_bp = Blueprint("platform_auth", __name__)
auth_mgr = PlatformAuthManager()


# ── 1. GET Real Platform Status (Disk Truth, Zero Fantasy) ────────────────────
@platform_auth_bp.route("/api/accounts/<string:acc_id>/platform-status", methods=["GET"])
@login_required
def get_platform_status(acc_id):
    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account persona not found"}), 404

    status = auth_mgr.get_account_platform_status(acc_id)
    return jsonify({
        "success": True,
        "account_id": acc_id,
        "username": persona.username,
        "platforms": status
    })


# ── 2. POST Initiate Real Login (Opens Browser / OAuth) ───────────────────────
@platform_auth_bp.route("/api/accounts/<string:acc_id>/connect/<string:platform>", methods=["POST"])
@login_required
def connect_platform(acc_id, platform):
    import os
    from pathlib import Path

    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        persona = AccountPersona.query.filter_by(username=acc_id).first()
    if not persona:
        uid = current_user.id if hasattr(current_user, 'id') and current_user.is_authenticated else 1
        persona = AccountPersona(
            id=acc_id,
            user_id=uid,
            username=f"@{acc_id}",
            name=acc_id
        )
        db.session.add(persona)
        db.session.commit()

    platform = platform.lower().strip()
    if platform not in ("youtube", "instagram", "tiktok", "facebook"):
        return jsonify({"success": False, "message": f"Unsupported platform: {platform}"}), 400

    # For YouTube, try Google OAuth only when YOUTUBE_AUTH_MODE=oauth (avoid double-spawning browser mode)
    auth_method = request.args.get("method", "oauth").lower()
    yt_mode = os.environ.get("YOUTUBE_AUTH_MODE", "browser").lower()
    if platform == "youtube" and yt_mode == "oauth" and auth_method not in ("browser", "desktop", "vm"):
        result = auth_mgr.start_login(account_id=acc_id, platform=platform)
        if result.get("success") and result.get("auth_url"):
            return jsonify(result)
        # If OAuth failed or client_secrets unavailable, fall through to browser login for YouTube Studio

    # For browser-based platforms (Instagram, TikTok, Facebook, or YouTube Studio fallback)
    from clipper.uploader.platform_auth_manager import PROJECT_ROOT, SESSIONS_DIR
    import json as _json
    import time as _time

    # Cancel any previous stale login worker and clean locks
    was_running = auth_mgr.cancel_login(acc_id, platform)
    if was_running:
        _time.sleep(0.6)

    # Prepare profile directories and initial status
    profile_dir = SESSIONS_DIR / acc_id / f"{platform}_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    local_app_data = os.environ.get("LOCALAPPDATA", r"C:\Users\vijay\AppData\Local")
    safe_profile = Path(local_app_data) / "GoingMerry" / "profiles" / acc_id / f"{platform}_profile"
    safe_profile.mkdir(parents=True, exist_ok=True)

    for pdir in (profile_dir, safe_profile):
        vf = pdir / "vm_info.json"
        if vf.exists():
            try: vf.unlink()
            except Exception: pass
        for lf in ["lockfile", "SingletonLock", "SingletonSocket", "SingletonCookie", "LOCK"]:
            for f in pdir.rglob(lf):
                try:
                    if f.is_file(): f.unlink()
                except Exception:
                    pass

    # Keep existing cookie files intact during Re-Auth in case the user cancels;
    # completed logins overwrite them cleanly.

    init_status = {
        "status": "in_progress",
        "phase": "launching",
        "connected": False,
        "platform": platform,
        "account_id": acc_id,
        "message": f"Opening Chromium window for {platform.title()} login..."
    }
    for pdir in (profile_dir, safe_profile):
        try:
            with open(pdir / "status.json", "w", encoding="utf-8") as f:
                _json.dump(init_status, f, indent=2)
        except Exception:
            pass

    worker_script = PROJECT_ROOT / "clipper" / "uploader" / "platform_login_worker.py"
    
    # Check if running in Cloud / Linux / Docker or with VNC
    import sys
    is_linux_or_cloud = (sys.platform != "win32" or bool(os.environ.get("DISPLAY"))) and auth_method != "desktop"
    if os.environ.get("FORCE_DESKTOP") or auth_method == "desktop":
        is_linux_or_cloud = False
    
    # Calculate VNC URLs:
    proto = request.headers.get("X-Forwarded-Proto", request.scheme)
    host_only = request.host.split(":")[0]
    vnc_url = f"{proto}://{request.host}/vnc/vnc.html?autoconnect=true&resize=scale&path=websockify"
    vnc_url_alt = f"http://{host_only}:8080/vnc.html?autoconnect=true&resize=scale"
    vnc_url_6080 = f"http://{host_only}:6080/vnc.html?autoconnect=true&resize=scale"
    
    if is_linux_or_cloud:
        # 1. Cleanly terminate any previously stuck Chromium/Chrome processes on display :99
        import subprocess
        try:
            subprocess.run(["pkill", "-9", "-f", "platform_login_worker"], capture_output=True)
            subprocess.run(["pkill", "-9", "-f", "chrome"], capture_output=True)
            subprocess.run(["pkill", "-9", "-f", "chromium"], capture_output=True)
            _time.sleep(0.5)
        except Exception:
            pass

        # Launch worker in background with virtual display (Xvfb :99)
        python_bin = sys.executable
        cmd = [
            python_bin, "-u", str(worker_script),
            "--account-id", acc_id,
            "--platform", platform,
            "--profile-dir", str(profile_dir),
            "--timeout", "300"
        ]
        env = os.environ.copy()
        if "DISPLAY" not in env:
            env["DISPLAY"] = ":99"
        try:
            log_path = PROJECT_ROOT / "instance" / f"login_{acc_id}_{platform}.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_file = open(log_path, "a", encoding="utf-8")
            proc = subprocess.Popen(cmd, env=env, cwd=str(PROJECT_ROOT), stdout=log_file, stderr=log_file)
        except Exception:
            proc = subprocess.Popen(cmd, env=env, cwd=str(PROJECT_ROOT))
        
        # Track in ACTIVE_LOGIN_PROCESSES so cancel_login can cleanly kill it
        from clipper.uploader.platform_auth_manager import ACTIVE_LOGIN_PROCESSES
        ACTIVE_LOGIN_PROCESSES[(acc_id, platform)] = proc
        
        return jsonify({
            "success": True,
            "status": "started",
            "platform": platform,
            "account_id": acc_id,
            "vnc_url": vnc_url,
            "vnc_url_alt": vnc_url_alt,
            "vnc_url_6080": vnc_url_6080,
            "auth_url": None,
            "message": f"Cloud browser live for {platform.title()}! Showing interactive screen below..."
        })
    else:
        # Windows Local Mode: run virtual embedded browser inside dashboard modal by default,
        # or native visible PC browser window if method=desktop was explicitly requested.
        import subprocess
        from clipper.uploader.platform_auth_manager import ACTIVE_LOGIN_PROCESSES

        venv_python = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
        python_bin = str(venv_python if venv_python.exists() else Path(sys.executable))
        use_virtual = auth_method != "desktop"

        cmd = [
            python_bin, "-u", str(worker_script),
            "--account-id", acc_id,
            "--platform", platform,
            "--profile-dir", str(profile_dir),
            "--timeout", "600",
        ]
        if use_virtual:
            cmd.append("--virtual")

        try:
            if use_virtual:
                cflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                log_path = PROJECT_ROOT / "instance" / f"login_{acc_id}_{platform}.log"
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_f = None
                try:
                    log_f = open(log_path, "a", encoding="utf-8")
                    proc = subprocess.Popen(cmd, cwd=str(PROJECT_ROOT), stdout=log_f, stderr=log_f, creationflags=cflags)
                finally:
                    if log_f is not None:
                        try: log_f.close()
                        except Exception: pass
                ACTIVE_LOGIN_PROCESSES[(acc_id, platform)] = proc

                # Wait briefly for worker's virtual browser IPC port to bind (or error)
                vm_ready = None
                vm_err = None
                deadline = _time.time() + 12.0
                while _time.time() < deadline:
                    for pdir in (safe_profile, profile_dir):
                        vf = pdir / "vm_info.json"
                        if vf.exists():
                            try:
                                vm_ready = _json.loads(vf.read_text(encoding="utf-8"))
                                if vm_ready.get("port"):
                                    break
                            except Exception:
                                pass
                    if vm_ready:
                        break
                    if proc.poll() is not None:
                        for pdir in (safe_profile, profile_dir):
                            sf = pdir / "status.json"
                            if sf.exists():
                                try:
                                    st = _json.loads(sf.read_text(encoding="utf-8"))
                                    vm_err = st.get("error") or st.get("message")
                                    break
                                except Exception:
                                    pass
                        break
                    _time.sleep(0.25)

                if vm_ready:
                    return jsonify({
                        "success": True,
                        "status": "started",
                        "platform": platform,
                        "account_id": acc_id,
                        "auth_url": None,
                        "vnc_url": None,
                        "vm_frame_url": f"/api/accounts/{acc_id}/vm-frame/{platform}",
                        "vm_input_url": f"/api/accounts/{acc_id}/vm-input/{platform}",
                        "vm_width": vm_ready.get("width", 1024),
                        "vm_height": vm_ready.get("height", 680),
                        "message": f"Virtual {platform.title()} browser live! Log in inside the screen below."
                    })

                if vm_err:
                    return jsonify({"success": False, "error": vm_err}), 500

                return jsonify({
                    "success": True,
                    "status": "started",
                    "platform": platform,
                    "account_id": acc_id,
                    "auth_url": None,
                    "vnc_url": None,
                    "vm_frame_url": f"/api/accounts/{acc_id}/vm-frame/{platform}",
                    "vm_input_url": f"/api/accounts/{acc_id}/vm-input/{platform}",
                    "message": f"Starting virtual {platform.title()} browser..."
                })
            else:
                cflags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
                proc = subprocess.Popen(cmd, cwd=str(PROJECT_ROOT), creationflags=cflags)
                ACTIVE_LOGIN_PROCESSES[(acc_id, platform)] = proc
                return jsonify({
                    "success": True,
                    "status": "started",
                    "platform": platform,
                    "account_id": acc_id,
                    "auth_url": None,
                    "vnc_url": None,
                    "message": f"Clean browser window launched for {platform.title()}! Complete sign-in on your screen."
                })
        except Exception as e:
            return jsonify({
                "success": False,
                "error": f"Could not open login window: {str(e)}"
            }), 500


def _read_vm_info(acc_id: str, platform: str):
    import json as _json
    from pathlib import Path
    from clipper.uploader.platform_auth_manager import SESSIONS_DIR
    local_app_data = os.environ.get("LOCALAPPDATA", r"C:\Users\vijay\AppData\Local")
    candidates = [
        Path(local_app_data) / "GoingMerry" / "profiles" / acc_id / f"{platform}_profile" / "vm_info.json",
        SESSIONS_DIR / acc_id / f"{platform}_profile" / "vm_info.json",
    ]
    for vf in candidates:
        if vf.exists():
            try:
                data = _json.loads(vf.read_text(encoding="utf-8"))
                if data.get("port"):
                    return data
            except Exception:
                pass
    return None


@platform_auth_bp.route("/api/accounts/<string:acc_id>/vm-frame/<string:platform>", methods=["GET"])
@login_required
def get_vm_frame(acc_id, platform):
    from flask import Response
    import urllib.request

    platform = platform.lower().strip()
    info = _read_vm_info(acc_id, platform)
    if not info:
        return Response(status=204)

    url = f"http://127.0.0.1:{int(info['port'])}/frame.jpg"
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            if resp.status == 204:
                return Response(status=204)
            jpg = resp.read()
            out = Response(jpg, status=200, mimetype="image/jpeg")
            out.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            if resp.headers.get("X-VM-Url"):
                out.headers["X-VM-Url"] = resp.headers.get("X-VM-Url")
            if resp.headers.get("X-VM-Title"):
                out.headers["X-VM-Title"] = resp.headers.get("X-VM-Title")
            if resp.headers.get("X-VM-FileChooser"):
                out.headers["X-VM-FileChooser"] = resp.headers.get("X-VM-FileChooser")
            return out
    except Exception:
        return Response(status=204)


@platform_auth_bp.route("/api/accounts/<string:acc_id>/vm-input/<string:platform>", methods=["POST"])
@login_required
def send_vm_input(acc_id, platform):
    import json as _json
    import urllib.request

    platform = platform.lower().strip()
    info = _read_vm_info(acc_id, platform)
    if not info:
        return jsonify({"success": False, "message": "Virtual browser session not ready"}), 404

    payload = request.get_json(silent=True) or {}
    body = _json.dumps(payload).encode("utf-8")
    url = f"http://127.0.0.1:{int(info['port'])}/input"
    try:
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            return jsonify({"success": resp.status == 200})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 502


@platform_auth_bp.route("/api/accounts/<string:acc_id>/vm-upload/<string:platform>", methods=["POST"])
@login_required
def upload_vm_file(acc_id, platform):
    import json as _json
    import time as _time
    import urllib.request
    from pathlib import Path
    from werkzeug.utils import secure_filename

    platform = platform.lower().strip()
    info = _read_vm_info(acc_id, platform)
    if not info:
        return jsonify({"success": False, "message": "Virtual browser session not ready"}), 404

    files = request.files.getlist("files") or ([request.files["file"]] if "file" in request.files else [])
    files = [f for f in files if f and f.filename]
    if not files:
        return jsonify({"success": False, "message": "No file selected."}), 400

    local_app_data = os.environ.get("LOCALAPPDATA", r"C:\Users\vijay\AppData\Local")
    upload_dir = Path(local_app_data) / "GoingMerry" / "profiles" / acc_id / f"{platform}_profile" / "_vm_uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    saved_paths = []
    max_bytes = 20 * 1024 * 1024
    for idx, f in enumerate(files[:4]):
        safe_name = secure_filename(f.filename) or f"upload_{idx}.bin"
        dst = upload_dir / f"{int(_time.time())}_{idx}_{safe_name}"
        f.save(str(dst))
        if dst.stat().st_size > max_bytes:
            dst.unlink(missing_ok=True)
            return jsonify({"success": False, "message": f"{safe_name} exceeds 20 MB limit."}), 400
        saved_paths.append(str(dst))

    body = _json.dumps({"action": "set_files", "paths": saved_paths}).encode("utf-8")
    url = f"http://127.0.0.1:{int(info['port'])}/input"
    try:
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            return jsonify({
                "success": resp.status == 200,
                "count": len(saved_paths),
                "message": f"Uploaded {len(saved_paths)} file(s) to virtual browser!"
            })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 502


# ── 3. GET Active Login Progress (Polling) ────────────────────────────────────
@platform_auth_bp.route("/api/accounts/<string:acc_id>/login-status/<string:platform>", methods=["GET"])
@login_required
def check_login_progress(acc_id, platform):
    platform = platform.lower().strip()
    result = auth_mgr.get_login_progress(account_id=acc_id, platform=platform)
    
    # If connected, ensure DB is in sync (status, real handle, and stats)
    if result.get("connected"):
        persona = AccountPersona.query.filter_by(id=acc_id).first()
        if persona:
            from clipper.core.account_analytics import is_placeholder_handle
            details = result.get("details") or {}
            det_handle = details.get("handle") or ""
            setattr(persona, f"{platform}_status", "connected")
            if det_handle and not is_placeholder_handle(platform, det_handle):
                setattr(persona, f"{platform}_handle", det_handle)
            if platform == "youtube" and details.get("subscribers"):
                persona.youtube_subscribers = max(int(persona.youtube_subscribers or 0), int(details["subscribers"]))
            db.session.commit()

    return jsonify(result)


# ── 4. POST Force Verification / Manual "Done" ────────────────────────────────
# ── 4. POST Force Verification / Manual "Done" ────────────────────────────────
@platform_auth_bp.route("/api/accounts/<string:acc_id>/confirm-login/<string:platform>", methods=["POST"])
@login_required
def confirm_login(acc_id, platform):
    import os, json, time, shutil
    from pathlib import Path
    from web_app.models import SocialAccount

    platform = platform.lower().strip()
    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account persona not found"}), 404

    local_app_data = os.environ.get("LOCALAPPDATA", r"C:\Users\vijay\AppData\Local")
    safe_profile = Path(local_app_data) / "GoingMerry" / "profiles" / acc_id / f"{platform}_profile"
    from clipper.uploader.platform_auth_manager import SESSIONS_DIR, PROJECT_ROOT
    ws_profile = SESSIONS_DIR / acc_id / f"{platform}_profile"
    ws_session_root = SESSIONS_DIR / acc_id
    accounts_dir = PROJECT_ROOT / "uploader_profiles" / "accounts"

    # Signal worker to flush and finish
    for pdir in (safe_profile, ws_profile):
        st_file = pdir / "status.json"
        if st_file.exists() or pdir.exists():
            try:
                pdir.mkdir(parents=True, exist_ok=True)
                with open(st_file, "w", encoding="utf-8") as f:
                    json.dump({"verified_by": "user_confirmation", "status": "connected", "connected": True}, f)
            except Exception:
                pass

    # Give worker a moment to flush if still running
    time.sleep(1.5)

    # Sync any cookies found in safe_profile to workspace
    src_ck = safe_profile / "cookies.json"
    if src_ck.exists():
        for dst_ck in [
            ws_profile / "cookies.json",
            ws_session_root / "cookies.json",
            accounts_dir / f"{acc_id}_cookies.json",
            accounts_dir / f"{acc_id}_{platform}_cookies.json"
        ]:
            try:
                dst_ck.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_ck, dst_ck)
            except Exception:
                pass

    # Check true physical status
    status = auth_mgr.get_account_platform_status(acc_id).get(platform, {})

    if not status.get("connected"):
        return jsonify({
            "success": False,
            "connected": False,
            "message": f"Could not detect an active {platform.title()} login session. Please ensure you are logged in in the Chrome window."
        }), 400

    handle = status.get("handle") or ""
    if not handle or "profile" in handle.lower():
        handle = getattr(persona, f"{platform}_handle", "") or f"@{platform.capitalize()} Profile"
    setattr(persona, f"{platform}_status", "connected")
    setattr(persona, f"{platform}_handle", handle)
    if platform == "youtube" and status.get("subscribers"):
        persona.youtube_subscribers = max(int(persona.youtube_subscribers or 0), int(status["subscribers"]))

    # Update or create SocialAccount record
    soc = SocialAccount.query.filter_by(user_id=persona.user_id, platform=platform).first()
    if not soc:
        soc = SocialAccount(
            user_id=persona.user_id,
            platform=platform,
            channel_name=handle,
            is_active=True
        )
        db.session.add(soc)
    else:
        soc.channel_name = handle
        soc.is_active = True

    db.session.commit()
    auth_mgr.cancel_login(acc_id, platform)
    return jsonify({
        "success": True,
        "connected": True,
        "message": f"Verified! {platform.title()} session saved for {handle}.",
        "details": status
    })


# ── 4b. POST Sync All Existing Sessions (from sessions/ directory) ────────────
@platform_auth_bp.route("/api/accounts/<string:acc_id>/sync-existing-sessions", methods=["POST"])
@login_required
def sync_existing_sessions(acc_id):
    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account persona not found"}), 404

    # Trigger disk check on all platforms which auto-copies from sessions/
    status = auth_mgr.get_account_platform_status(acc_id)
    updated = []

    for plat in ("instagram", "tiktok", "facebook"):
        if status.get(plat, {}).get("connected"):
            setattr(persona, f"{plat}_status", "connected")
            updated.append(plat)

    db.session.commit()
    return jsonify({
        "success": True,
        "updated_platforms": updated,
        "platforms": status,
        "message": f"Synced existing sessions for {persona.username}! Connected: {', '.join(updated) if updated else 'None found on disk'}"
    })


# ── 5. POST Cancel Active Login ───────────────────────────────────────────────
@platform_auth_bp.route("/api/accounts/<string:acc_id>/cancel-login/<string:platform>", methods=["POST"])
@login_required
def cancel_login(acc_id, platform):
    import sys, subprocess
    from pathlib import Path
    from clipper.uploader.platform_auth_manager import SESSIONS_DIR
    platform = platform.lower().strip()
    auth_mgr.cancel_login(acc_id, platform)
    local_app_data = os.environ.get("LOCALAPPDATA", r"C:\Users\vijay\AppData\Local")
    for pdir in (
        Path(local_app_data) / "GoingMerry" / "profiles" / acc_id / f"{platform}_profile",
        SESSIONS_DIR / acc_id / f"{platform}_profile",
    ):
        vf = pdir / "vm_info.json"
        if vf.exists():
            try: vf.unlink()
            except Exception: pass
    if sys.platform != "win32":
        try:
            subprocess.run(["pkill", "-9", "-f", "platform_login_worker"], capture_output=True)
            subprocess.run(["pkill", "-9", "-f", "chrome"], capture_output=True)
            subprocess.run(["pkill", "-9", "-f", "chromium"], capture_output=True)
        except Exception:
            pass
    return jsonify({
        "success": True,
        "message": f"Cancelled login window for {platform.title()}."
    })


# ── 5b. POST Reset Virtual Screen (Kills all stuck windows) ───────────────────
@platform_auth_bp.route("/api/platform/reset-display", methods=["POST"])
@login_required
def reset_virtual_display():
    import sys, subprocess
    from clipper.uploader.platform_auth_manager import ACTIVE_LOGIN_PROCESSES
    for key in list(ACTIVE_LOGIN_PROCESSES.keys()):
        try:
            auth_mgr.cancel_login(key[0], key[1])
        except Exception:
            pass
    if sys.platform != "win32":
        try:
            subprocess.run(["pkill", "-9", "-f", "platform_login_worker"], capture_output=True)
            subprocess.run(["pkill", "-9", "-f", "chrome"], capture_output=True)
            subprocess.run(["pkill", "-9", "-f", "chromium"], capture_output=True)
        except Exception:
            pass
    return jsonify({
        "success": True,
        "message": "Virtual display cleared. Any stuck browser windows terminated."
    })


# ── 6. POST Disconnect Platform ───────────────────────────────────────────────
@platform_auth_bp.route("/api/accounts/<string:acc_id>/disconnect/<string:platform>", methods=["POST"])
@login_required
def disconnect_platform(acc_id, platform):
    platform = platform.lower().strip()
    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account persona not found"}), 404

    result = auth_mgr.disconnect_platform(account_id=acc_id, platform=platform)
    setattr(persona, f"{platform}_status", "not_connected")
    db.session.commit()
    return jsonify(result)


# ── 7. POST Live Connection Test ──────────────────────────────────────────────
@platform_auth_bp.route("/api/accounts/<string:acc_id>/test/<string:platform>", methods=["POST"])
@login_required
def test_platform_connection(acc_id, platform):
    platform = platform.lower().strip()
    result = auth_mgr.test_connection(account_id=acc_id, platform=platform)
    return jsonify(result)


# ── 8. POST Import Cookies JSON (From Existing Logged-in Brave/Chrome Session) ──
@platform_auth_bp.route("/api/accounts/<string:acc_id>/import-cookies/<string:platform>", methods=["POST"])
@login_required
def import_platform_cookies(acc_id, platform):
    import json as _json
    import time as _time
    from pathlib import Path
    from web_app.models import SocialAccount
    from clipper.uploader.platform_auth_manager import PROJECT_ROOT, SESSIONS_DIR

    platform = platform.lower().strip()
    if platform not in ("youtube", "instagram", "tiktok", "facebook"):
        return jsonify({"success": False, "message": f"Unsupported platform: {platform}"}), 400

    persona = AccountPersona.query.filter_by(id=acc_id).first()
    if not persona:
        return jsonify({"success": False, "message": "Account persona not found"}), 404

    body = request.get_json(silent=True) or {}
    raw_cookies = body.get("cookies")
    if isinstance(raw_cookies, str):
        try:
            raw_cookies = _json.loads(raw_cookies)
        except Exception as e:
            return jsonify({"success": False, "message": f"Invalid JSON: {e}"}), 400
    if isinstance(raw_cookies, dict) and "cookies" in raw_cookies:
        raw_cookies = raw_cookies["cookies"]
    if not isinstance(raw_cookies, list) or not raw_cookies:
        return jsonify({"success": False, "message": "Paste a non-empty JSON array of exported cookies."}), 400

    same_site_map = {"strict": "Strict", "lax": "Lax", "none": "None", "no_restriction": "None"}
    normalized = []
    for c in raw_cookies:
        if not isinstance(c, dict) or not c.get("name"):
            continue
        entry = {
            "name": str(c["name"]),
            "value": str(c.get("value", "")),
            "path": c.get("path") or "/",
        }
        if c.get("domain"):
            entry["domain"] = str(c["domain"])
        if "secure" in c:
            entry["secure"] = bool(c["secure"])
        if "httpOnly" in c:
            entry["httpOnly"] = bool(c["httpOnly"])
        ss = str(c.get("sameSite") or "").lower()
        if ss in same_site_map:
            entry["sameSite"] = same_site_map[ss]
        exp = c.get("expires") or c.get("expirationDate")
        if isinstance(exp, (int, float)) and exp > 0:
            entry["expires"] = float(exp)
        normalized.append(entry)

    domain_rules = {
        "instagram": ("instagram.com",),
        "tiktok": ("tiktok.com",),
        "facebook": ("facebook.com",),
        "youtube": ("youtube.com", "google.com"),
    }
    req_keys = {
        "instagram": ("sessionid",),
        "tiktok": ("sessionid", "sid_guard"),
        "facebook": ("c_user", "xs"),
        "youtube": ("LOGIN_INFO", "SAPISID", "SID", "SSID"),
    }
    allowed_domains = domain_rules[platform]
    domain_cookies = [c for c in normalized if any(d in str(c.get("domain", "")).lower() for d in allowed_domains)]
    c_map = {c["name"]: c["value"] for c in domain_cookies}
    has_req = (bool(c_map.get("c_user")) and bool(c_map.get("xs"))) if platform == "facebook" else any(k in c_map for k in req_keys[platform])
    if not has_req:
        needed = ", ".join(req_keys[platform])
        return jsonify({
            "success": False,
            "message": f"No logged-in {platform.title()} auth cookie found ({needed}). Make sure you are signed in before exporting cookies."
        }), 400

    # Stop any running login browser window before saving
    auth_mgr.cancel_login(acc_id, platform)

    detected_handle = ""
    if platform == "instagram":
        if "ds_user" in c_map:
            detected_handle = f"@{c_map['ds_user']}"
        elif "ds_user_id" in c_map:
            detected_handle = f"user_{c_map['ds_user_id']}"
    elif platform == "facebook" and "c_user" in c_map:
        detected_handle = f"fb_{c_map['c_user']}"
    elif platform == "youtube":
        detected_handle = persona.youtube_handle or f"@{acc_id} (YouTube)"
    else:
        detected_handle = f"@{acc_id} ({platform.title()})"

    local_app_data = os.environ.get("LOCALAPPDATA", r"C:\Users\vijay\AppData\Local")
    safe_profile = Path(local_app_data) / "GoingMerry" / "profiles" / acc_id / f"{platform}_profile"
    ws_profile = SESSIONS_DIR / acc_id / f"{platform}_profile"
    acc_root = SESSIONS_DIR / acc_id
    accounts_dir = PROJECT_ROOT / "uploader_profiles" / "accounts"

    for cf in (
        safe_profile / "cookies.json",
        ws_profile / "cookies.json",
        accounts_dir / f"{acc_id}_{platform}_cookies.json",
    ):
        cf.parent.mkdir(parents=True, exist_ok=True)
        cf.write_text(_json.dumps(normalized, indent=2), encoding="utf-8")

    # Merge into shared cookie jars
    for shared_cf in (acc_root / "cookies.json", accounts_dir / f"{acc_id}_cookies.json"):
        merged = {}
        if shared_cf.exists():
            try:
                for old_c in _json.loads(shared_cf.read_text(encoding="utf-8")):
                    if isinstance(old_c, dict):
                        merged[(old_c.get("domain", ""), old_c.get("name", ""), old_c.get("path", "/"))] = old_c
            except Exception:
                pass
        for nc in normalized:
            merged[(nc.get("domain", ""), nc["name"], nc.get("path", "/"))] = nc
        shared_cf.parent.mkdir(parents=True, exist_ok=True)
        shared_cf.write_text(_json.dumps(list(merged.values()), indent=2), encoding="utf-8")

    status_payload = {
        "success": True,
        "status": "connected",
        "connected": True,
        "phase": "completed",
        "platform": platform,
        "account_id": acc_id,
        "handle": detected_handle,
        "timestamp": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
        "message": f"Imported {len(normalized)} cookies — {platform.title()} connected!",
    }
    for pdir in (safe_profile, ws_profile):
        vf = pdir / "vm_info.json"
        if vf.exists():
            try: vf.unlink()
            except Exception: pass
        (pdir / "status.json").write_text(_json.dumps(status_payload, indent=2), encoding="utf-8")

    setattr(persona, f"{platform}_status", "connected")
    if detected_handle:
        setattr(persona, f"{platform}_handle", detected_handle)

    soc = SocialAccount.query.filter_by(user_id=persona.user_id, platform=platform).first()
    if not soc:
        soc = SocialAccount(user_id=persona.user_id, platform=platform, channel_name=detected_handle, is_active=True)
        db.session.add(soc)
    else:
        soc.channel_name = detected_handle
        soc.is_active = True
    db.session.commit()

    return jsonify({
        "success": True,
        "connected": True,
        "handle": detected_handle,
        "count": len(normalized),
        "message": f"Imported {len(normalized)} cookies! {platform.title()} connected as {detected_handle}.",
    })
