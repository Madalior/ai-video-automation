"""
fetch_telegram_anime.py - Automated Anime Fetcher via Telegram MTProto
Directly downloads anime episodes from Telegram channels & bot chats.
"""

import os
import re
import sys
import json
import random
import asyncio
from pathlib import Path
from dotenv import load_dotenv
from telethon import TelegramClient

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
load_dotenv()

API_ID = int(os.getenv("TELEGRAM_API_ID", "38405840"))
API_HASH = os.getenv("TELEGRAM_API_HASH", "f4fbe82dae9571225d56aaad91cf8349")
_ROOT = Path(__file__).resolve().parent
_DEFAULT_TG_SESSION = (
    str(_ROOT / "instance" / "telegram_anime_session")
    if (_ROOT / "instance" / "telegram_anime_session.session").exists()
    and not (_ROOT / "telegram_anime_session.session").exists()
    else str(_ROOT / "telegram_anime_session")
)
SESSION_FILE = os.getenv("TELEGRAM_SESSION_FILE", _DEFAULT_TG_SESSION)


def _match_episode_number(fname: str, episode_num: int) -> bool:
    """Matches episode numbers across formats: E1071, Ep 1014.mkv, EP.1012.v0.mp4, _1015_."""
    return bool(re.search(rf'(?:^|[^0-9])(?:e|ep\.?\s*)?{episode_num}(?:[^0-9]|$)', fname, re.IGNORECASE))


def _extract_episode_number(fname: str):
    """Extracts an integer episode number from Telegram anime filenames."""
    m = re.search(r'(?:ep\.?\s*|e)(\d{2,4})(?:[^0-9]|$)', fname, re.IGNORECASE)
    if m:
        return int(m.group(1))
    return None


async def download_episode(episode_num=1071, output_dir="input", random_pick=False, exclude_episodes=None):
    client = TelegramClient(SESSION_FILE, API_ID, API_HASH)
    await client.connect()
    
    if not await client.is_user_authorized():
        print("[ERROR] Session not authorized. Please run authentication first.")
        await client.disconnect()
        return None

    os.makedirs(output_dir, exist_ok=True)
    exclude_set = set(exclude_episodes or [1004, 1015, 1066, 1071])
    
    bot = await client.get_entity('@English_Anime_Sharing_Bot')
    target_msg = None
    matched_fname = None

    if random_pick:
        print(f"[*] Scanning @English_Anime_Sharing_Bot for random unseen One Piece episode (excluding {sorted(exclude_set)})...")
        candidates = []
        async for m in client.iter_messages(bot, limit=50):
            if m.media and hasattr(m.media, 'document'):
                doc = m.media.document
                for attr in doc.attributes:
                    if hasattr(attr, 'file_name'):
                        fname = attr.file_name
                        ep_n = _extract_episode_number(fname)
                        if ep_n and ep_n not in exclude_set and (fname.lower().endswith((".mp4", ".mkv"))):
                            candidates.append((ep_n, m, fname, doc.size))
        if not candidates:
            print("[ERROR] No candidate episodes found in recent bot messages.")
            await client.disconnect()
            return None
        chosen_ep, target_msg, matched_fname, total_bytes = random.choice(candidates)
        episode_num = chosen_ep
        print(f"[RANDOM PICK] Selected Episode {episode_num}: Message {target_msg.id} | {matched_fname} ({total_bytes / (1024*1024):.1f} MB)")
    else:
        print(f"[*] Searching for Episode {episode_num} in bot messages...")
        async for m in client.iter_messages(bot, limit=50):
            if m.media and hasattr(m.media, 'document'):
                doc = m.media.document
                for attr in doc.attributes:
                    if hasattr(attr, 'file_name'):
                        fname = attr.file_name
                        if _match_episode_number(fname, episode_num):
                            target_msg = m
                            matched_fname = fname
                            print(f"[FOUND] Message {m.id}: {fname} ({doc.size / (1024*1024):.1f} MB)")
                            break
            if target_msg:
                break
            
    if not target_msg and not random_pick:
        print(f"[!] Episode {episode_num} not found in recent bot messages. Sending batch start command...")
        await client.send_message(bot, "/start Z2V0LTUyNDUwMjI2ODI3NjYwMjAtNTI2NDA1NTQyMzU5MzQ3NQ")
        await asyncio.sleep(5)
        async for m in client.iter_messages(bot, limit=30):
            if m.media and hasattr(m.media, 'document'):
                doc = m.media.document
                for attr in doc.attributes:
                    if hasattr(attr, 'file_name') and _match_episode_number(attr.file_name, episode_num):
                        target_msg = m
                        matched_fname = attr.file_name
                        print(f"[FOUND] Message {m.id}: {attr.file_name} ({doc.size / (1024*1024):.1f} MB)")
                        break
            if target_msg:
                break

    if not target_msg:
        print(f"[ERROR] Could not find Episode {episode_num}.")
        await client.disconnect()
        return None

    ext = Path(matched_fname).suffix.lower() if matched_fname else ".mkv"
    if ext not in (".mp4", ".mkv"):
        ext = ".mkv"
    out_file = os.path.join(output_dir, f"onepiece_{episode_num}{ext}")

    total_bytes = target_msg.media.document.size
    if os.path.exists(out_file) and os.path.getsize(out_file) == total_bytes:
        print(f"[CACHED] Episode {episode_num} already downloaded: {out_file} ({total_bytes / (1024*1024):.1f} MB)")
        await client.disconnect()
        return out_file

    print(f"[*] Starting download of Episode {episode_num} -> {out_file} ({total_bytes / (1024*1024):.1f} MB)")

    last_pct = [0]
    def progress_callback(current, total):
        pct = int((current / total) * 100)
        if pct >= last_pct[0] + 10 or pct == 100:
            last_pct[0] = pct
            mb_curr = current / (1024 * 1024)
            mb_tot = total / (1024 * 1024)
            print(f"[PROGRESS] {pct}% ({mb_curr:.1f} MB / {mb_tot:.1f} MB)", flush=True)

    await client.download_media(target_msg, file=out_file, progress_callback=progress_callback)
    print(f"\n[SUCCESS] Download completed! Saved to: {out_file}")
    
    await client.disconnect()
    return out_file


def fetch_episode_sync(episode_num=None, output_dir="input", random_pick=False, exclude_episodes=None):
    """Synchronous wrapper callable directly by LuffyAnimeEngine (safe inside Jupyter/Kaggle loops)."""
    coro = download_episode(
        episode_num=episode_num or 1071,
        output_dir=output_dir,
        random_pick=random_pick,
        exclude_episodes=exclude_episodes,
    )
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


if __name__ == "__main__":
    ep = 1071
    if len(sys.argv) > 1:
        try:
            ep = int(sys.argv[1])
        except ValueError:
            pass
    asyncio.run(download_episode(ep))
