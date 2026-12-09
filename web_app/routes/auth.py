"""Auth routes — 3-attempt passcode lock screen, login, logout, and legacy overview."""
from datetime import datetime, timedelta
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user
from web_app.app import db, bcrypt
from web_app.models import User, LoginAttempt, migrate_db

auth_bp = Blueprint("auth", __name__)

MAX_PASSCODE_ATTEMPTS = 3
LOCKOUT_MINUTES = 15
MASTER_PASSCODE = "Booma@07"


def _get_client_ip() -> str:
    cf_ip = request.headers.get("CF-Connecting-IP", "").strip()
    if cf_ip:
        return cf_ip
    xff = request.headers.get("X-Forwarded-For", "").strip()
    if xff:
        return xff.split(",")[0].strip()
    return (request.remote_addr or "127.0.0.1").strip()


def _get_or_create_attempt_record(ip_addr: str) -> LoginAttempt:
    migrate_db()
    rec = LoginAttempt.query.filter_by(ip_address=ip_addr).first()
    if not rec:
        rec = LoginAttempt(ip_address=ip_addr, failed_attempts=0)
        db.session.add(rec)
        db.session.commit()
    return rec


@auth_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dash.dashboard"))
    return redirect(url_for("auth.login"))


@auth_bp.route("/overview")
def overview():
    return render_template("landing.html")


@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dash.dashboard"))

    ip_addr = _get_client_ip()
    attempt_rec = _get_or_create_attempt_record(ip_addr)
    now = datetime.utcnow()

    # Clear expired lockout automatically
    if attempt_rec.locked_until and attempt_rec.locked_until <= now:
        attempt_rec.failed_attempts = 0
        attempt_rec.locked_until = None
        db.session.commit()

    is_locked = bool(attempt_rec.locked_until and attempt_rec.locked_until > now)
    remaining_seconds = int((attempt_rec.locked_until - now).total_seconds()) if is_locked else 0
    attempts_left = max(0, MAX_PASSCODE_ATTEMPTS - int(attempt_rec.failed_attempts or 0))

    if request.method == "POST":
        if is_locked:
            mins = max(1, (remaining_seconds + 59) // 60)
            flash(f"Access locked after {MAX_PASSCODE_ATTEMPTS} wrong attempts. Retry in {mins} minute(s).", "error")
            return render_template(
                "login.html",
                locked=True,
                remaining_seconds=remaining_seconds,
                attempts_left=0,
                max_attempts=MAX_PASSCODE_ATTEMPTS,
            ), 429

        passcode = (
            request.form.get("passcode", "")
            or request.form.get("password", "")
        ).strip()

        if passcode == MASTER_PASSCODE:
            attempt_rec.failed_attempts = 0
            attempt_rec.locked_until = None
            attempt_rec.last_attempt_at = now
            db.session.commit()

            master_user = User.query.first()
            if not master_user:
                pw_hash = bcrypt.generate_password_hash(MASTER_PASSCODE).decode("utf-8")
                master_user = User(username="captain", email="captain@goingmerry.ai", password_hash=pw_hash)
                db.session.add(master_user)
                db.session.commit()

            login_user(master_user, remember=True)
            next_page = request.args.get("next")
            return redirect(next_page or url_for("dash.dashboard"))

        # Wrong passcode -> increment attempt counter
        attempt_rec.failed_attempts = int(attempt_rec.failed_attempts or 0) + 1
        attempt_rec.last_attempt_at = now

        if attempt_rec.failed_attempts >= MAX_PASSCODE_ATTEMPTS:
            attempt_rec.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            db.session.commit()
            remaining_seconds = LOCKOUT_MINUTES * 60
            flash(f"Unauthorized entry blocked: 3/3 failed attempts. Locked for {LOCKOUT_MINUTES} minutes.", "error")
            return render_template(
                "login.html",
                locked=True,
                remaining_seconds=remaining_seconds,
                attempts_left=0,
                max_attempts=MAX_PASSCODE_ATTEMPTS,
            ), 429

        db.session.commit()
        attempts_left = MAX_PASSCODE_ATTEMPTS - attempt_rec.failed_attempts
        flash(f"Invalid passcode. {attempts_left} attempt(s) remaining.", "error")

    return render_template(
        "login.html",
        locked=is_locked,
        remaining_seconds=remaining_seconds,
        attempts_left=attempts_left,
        max_attempts=MAX_PASSCODE_ATTEMPTS,
    )


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Console locked. Enter passcode to re-enter.", "info")
    return redirect(url_for("auth.login"))
