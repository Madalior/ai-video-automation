import json
import sqlite3
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "web_app" / "going_merry.db"
ACCOUNTS_JSON = BASE / "uploader_profiles" / "accounts.json"

conn = sqlite3.connect(str(DB_PATH))
c = conn.cursor()

existing = [r[0] for r in c.execute("SELECT id FROM account_personas").fetchall()]
print("Existing personas:", existing)

if ACCOUNTS_JSON.exists():
    with open(ACCOUNTS_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    for acc_id, acc in data.get("accounts", {}).items():
        if acc_id not in existing:
            notes = acc.get("notes", "")
            gmail = ""
            if "Gmail:" in notes:
                gmail = notes.split("Gmail:")[1].split("|")[0].strip()

            fleet = acc.get("fleet", "luffy")
            if fleet in ("whop", "normal"):
                fleet = "sanji"
            content_type = "sanji_podcast" if fleet == "sanji" else ("zoro_stream" if fleet == "zoro" else "luffy_anime")
            acc_name = acc.get("name", acc_id)
            username = f"@{acc_name}"

            c.execute("""
                INSERT INTO account_personas (
                    id, user_id, username, name, gmail, content_type, niche, fleet, proxy,
                    youtube_handle, youtube_status, instagram_handle, instagram_status,
                    facebook_handle, facebook_status, tiktok_handle, tiktok_status,
                    is_active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                acc_id, 1, username, acc_name, gmail, content_type,
                acc.get("niche", "general") or "general", fleet, acc.get("proxy", ""),
                f"{username}_yt", "connected" if acc_id == "acc_7a6cba33" else "not_connected",
                f"{username}_ig", "not_connected",
                f"{username}_fb", "not_connected",
                f"{username}_tt", "not_connected",
                1, datetime.utcnow()
            ))
            print(f"Synced account: {acc_id} ({username}) -> fleet: {fleet}")

conn.commit()

# Also verify existing clips in database
clips = c.execute("SELECT id, title, clip_path, status FROM clips").fetchall()
print(f"Total clips in DB: {len(clips)}")
for cl in clips:
    print(cl)

conn.close()
