"""
Going Merry — Kaggle Account 1 Worker: LUFFY (Anime Reels / Shorts)
====================================================================
Runs on Kaggle T4 GPU:
  1. Loads job config (embedded bootstrap + live AWS Master sync)
  2. Resolves anime episode by (anime_id, episode, sub|dub) via AnimeSourceResolver
     Supports: particular episode | popular episode | sequential (0..n)
  3. Runs LuffyAnimeEngine on Tesla T4 GPU
  4. Delivers finished MP4 back to AWS Master (/api/kaggle/deliver/<job_id>)
     and saves a copy in /kaggle/working/output/ for Kaggle API fallback pull.
"""

import os
import sys
import json
import shutil
import subprocess
from pathlib import Path

WORKSPACE = Path("/kaggle/working")
REPO_DIR = Path("/tmp/ai-video-automation")
OUTPUT_DIR = WORKSPACE / "output"
BOOTSTRAP_CONFIG_JSON = """__BOOTSTRAP_CONFIG_JSON__"""


def load_config() -> dict:
    cfg = {}
    if "__BOOTSTRAP_CONFIG" not in BOOTSTRAP_CONFIG_JSON:
        try:
            cfg = json.loads(BOOTSTRAP_CONFIG_JSON)
        except Exception as exc:
            print(f"[LUFFY_KAGGLE] Bootstrap JSON parse notice: {exc}")

    master_url = (cfg.get("aws_master_url") or "").rstrip("/")
    job_id = cfg.get("job_id")
    token = cfg.get("cluster_token", "")
    if master_url and job_id:
        try:
            import requests
            res = requests.get(
                f"{master_url}/api/kaggle/job/{job_id}",
                headers={"X-Cluster-Token": token},
                timeout=12,
            )
            if res.status_code == 200:
                live = res.json().get("payload") or {}
                cfg.update(live)
        except Exception as exc:
            print(f"[LUFFY_KAGGLE] Live job fetch notice (using bootstrap): {exc}")
    return cfg


def report_progress(cfg: dict, stage: str, status: str = "running"):
    master_url = (cfg.get("aws_master_url") or "").rstrip("/")
    job_id = cfg.get("job_id")
    if not master_url or not job_id:
        return
    try:
        import requests
        requests.post(
            f"{master_url}/api/kaggle/progress/{job_id}",
            headers={"X-Cluster-Token": cfg.get("cluster_token", "")},
            json={"status": status, "stage_message": stage},
            timeout=10,
        )
    except Exception:
        pass


def deliver_video_to_aws(cfg: dict, video_path: Path, meta: dict):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    backup = OUTPUT_DIR / video_path.name
    if video_path.resolve() != backup.resolve():
        shutil.copy2(video_path, backup)

    master_url = (cfg.get("aws_master_url") or "").rstrip("/")
    job_id = cfg.get("job_id")
    if not master_url or not job_id:
        return

    import requests
    print(f"[LUFFY_KAGGLE] Uploading rendered MP4 to AWS Master: {master_url}/api/kaggle/deliver/{job_id}")
    with open(backup, "rb") as vf:
        res = requests.post(
            f"{master_url}/api/kaggle/deliver/{job_id}",
            headers={"X-Cluster-Token": cfg.get("cluster_token", "")},
            files={"video": (backup.name, vf, "video/mp4")},
            data={"metadata_json": json.dumps(meta)},
            timeout=300,
        )
    print(f"[LUFFY_KAGGLE] AWS delivery status: HTTP {res.status_code} -> {res.text[:300]}")


def load_kaggle_secrets():
    try:
        from kaggle_secrets import UserSecretsClient
        client = UserSecretsClient()
        for key in (
            "GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY",
            "NVIDIA_API_KEY", "OPENAI_API_KEY", "CLUSTER_SECRET_TOKEN",
            "ANIME_SOURCE_URL_TEMPLATE", "ANIME_SOURCE_API_KEY", "TELEGRAM_API_ID", "TELEGRAM_API_HASH"
        ):
            try:
                val = client.get_secret(key)
                if val:
                    os.environ[key] = str(val).strip()
            except Exception:
                pass
    except Exception:
        pass


def setup_environment(cfg: dict):
    load_kaggle_secrets()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    subprocess.run("apt-get update -qq && apt-get install -y -qq ffmpeg curl git fonts-dejavu-core", shell=True)
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-q",
         "faster-whisper", "yt-dlp", "requests", "python-dotenv", "openai", "google-genai", "telethon",
         "demucs", "scipy", "numpy", "Pillow", "playwright", "opencv-python-headless",
         "nvidia-cublas-cu12", "nvidia-cudnn-cu12"],
        check=True,
    )
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=False)
    subprocess.run([sys.executable, "-m", "playwright", "install-deps", "chromium"], check=False)
    if not REPO_DIR.exists():
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/Madalior/ai-video-automation.git", str(REPO_DIR)], check=True)
    else:
        subprocess.run(["git", "-C", str(REPO_DIR), "pull", "origin", "main"])

    if cfg.get("anime_source_url_template"):
        os.environ["ANIME_SOURCE_URL_TEMPLATE"] = cfg["anime_source_url_template"]
    if cfg.get("anime_source_cmd_template"):
        os.environ["ANIME_SOURCE_CMD_TEMPLATE"] = cfg["anime_source_cmd_template"]
    os.environ["WHISPER_DEVICE"] = "cuda"
    os.environ["WHISPER_COMPUTE_TYPE"] = "float16"


def main():
    cfg = load_config()
    report_progress(cfg, "Booting Luffy Anime GPU Environment...")
    setup_environment(cfg)

    sys.path.insert(0, str(REPO_DIR))
    os.chdir(str(REPO_DIR))

    from clipper.core.anime_source import AnimeSourceResolver
    from thousand_sunny.luffy_agent import LuffyAnimeEngine

    anime_id = str(cfg.get("anime_id") or "21").strip()
    anime_name = cfg.get("anime_name") or "Anime"
    audio_type = cfg.get("anime_audio_type") or "sub"
    episode_num = int(cfg.get("episode_num") or 1)
    mode = cfg.get("anime_mode") or "particular"

    resolver = AnimeSourceResolver(
        source_url_template=cfg.get("anime_source_url_template"),
        source_cmd_template=cfg.get("anime_source_cmd_template"),
    )
    if mode == "popular" and not cfg.get("episode_locked"):
        pop = resolver.pick_popular_episode(anime_id)
        episode_num = int(pop.get("episode") or episode_num)
        report_progress(cfg, f"Selected popular episode #{episode_num} for {anime_name}")

    report_progress(cfg, f"Downloading {anime_name} (ID {anime_id}) Ep {episode_num} [{audio_type}]...")
    ep_file = resolver.download_episode(
        anime_id=anime_id,
        episode_num=episode_num,
        audio_type=audio_type,
        output_dir=str(REPO_DIR / "input"),
        anime_name=anime_name,
    )
    if not ep_file or not Path(ep_file).exists():
        raise RuntimeError(f"Anime source download failed for anime_id={anime_id}, ep={episode_num}, audio={audio_type}")

    report_progress(cfg, f"Rendering {anime_name} Ep {episode_num} with LuffyAnimeEngine on T4 GPU...")
    out_mp4 = OUTPUT_DIR / f"luffy_{anime_id}_ep{episode_num}_{audio_type}.mp4"
    engine = LuffyAnimeEngine(
        video_path=str(ep_file),
        output_path=str(out_mp4),
        aspect_ratio=cfg.get("aspect_ratio") or "9:10",
        style=cfg.get("caption_style") or "ivy",
        caption_engine=cfg.get("caption_engine") or "remotion",
        auto_song=True,
        song_query=cfg.get("song_query"),
        synopsis=cfg.get("synopsis") or None,
        max_iterations=int(cfg.get("max_iterations") or 3),
        min_score=float(cfg.get("min_score") or 8.5),
    )
    final_path = Path(engine.run())
    deliver_video_to_aws(
        cfg,
        final_path,
        {
            "title": f"{anime_name} Ep {episode_num} ({audio_type.upper()})",
            "anime_id": anime_id,
            "episode_num": episode_num,
            "audio_type": audio_type,
            "crew": "luffy",
        },
    )
    print("[LUFFY_KAGGLE] Done!")


if __name__ == "__main__":
    main()
