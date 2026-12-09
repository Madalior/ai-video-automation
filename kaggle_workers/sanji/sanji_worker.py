"""
Going Merry — Kaggle Account 3 Worker: SANJI (Podcasts & Whop Content)
=====================================================================
Runs on Kaggle T4 GPU:
  1. Loads job config (embedded bootstrap + live AWS Master sync)
  2. Supports:
       - podcast: downloads user-specified podcast video URL
       - whop: uses auto-selected Whop campaign source links + compliance metadata
  3. Runs SanjiPodcastEngine on Tesla T4 GPU
  4. Delivers finished MP4 back to AWS Master (/api/kaggle/deliver/<job_id>)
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
            print(f"[SANJI_KAGGLE] Bootstrap JSON parse notice: {exc}")

    master_url = (cfg.get("aws_master_url") or "").rstrip("/")
    job_id = cfg.get("job_id")
    if master_url and job_id:
        try:
            import requests
            res = requests.get(
                f"{master_url}/api/kaggle/job/{job_id}",
                headers={"X-Cluster-Token": cfg.get("cluster_token", "")},
                timeout=12,
            )
            if res.status_code == 200:
                cfg.update(res.json().get("payload") or {})
        except Exception:
            pass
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
    with open(backup, "rb") as vf:
        requests.post(
            f"{master_url}/api/kaggle/deliver/{job_id}",
            headers={"X-Cluster-Token": cfg.get("cluster_token", "")},
            files={"video": (backup.name, vf, "video/mp4")},
            data={"metadata_json": json.dumps(meta)},
            timeout=300,
        )


def load_kaggle_secrets():
    try:
        from kaggle_secrets import UserSecretsClient
        client = UserSecretsClient()
        for key in (
            "GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY",
            "NVIDIA_API_KEY", "OPENAI_API_KEY", "CLUSTER_SECRET_TOKEN"
        ):
            try:
                val = client.get_secret(key)
                if val:
                    os.environ[key] = str(val).strip()
            except Exception:
                pass
    except Exception:
        pass


def setup_environment():
    load_kaggle_secrets()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    subprocess.run("apt-get update -qq && apt-get install -y -qq ffmpeg curl git", shell=True)
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-q",
         "faster-whisper", "yt-dlp", "requests", "python-dotenv", "openai", "google-genai", "ultralytics", "opencv-python-headless", "nvidia-cublas-cu12", "nvidia-cudnn-cu12"],
        check=True,
    )
    if not REPO_DIR.exists():
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/Madalior/ai-video-automation.git", str(REPO_DIR)], check=True)
    else:
        subprocess.run(["git", "-C", str(REPO_DIR), "pull", "origin", "main"])
    os.environ["WHISPER_DEVICE"] = "cuda"
    os.environ["WHISPER_COMPUTE_TYPE"] = "float16"


def main():
    cfg = load_config()
    report_progress(cfg, "Booting Sanji Podcast/Whop GPU Environment...")
    setup_environment()

    sys.path.insert(0, str(REPO_DIR))
    os.chdir(str(REPO_DIR))

    from thousand_sunny.utils.downloader import Downloader
    from thousand_sunny.sanji import SanjiPodcastEngine

    mode = (cfg.get("content_type") or "podcast").lower().strip()
    whop_campaign = cfg.get("whop_campaign") or {}
    video_url = (cfg.get("podcast_url") or "").strip()

    if not video_url and whop_campaign:
        links = whop_campaign.get("source_video_links") or []
        if links:
            video_url = links[0]

    local_video = None
    if video_url:
        report_progress(cfg, f"Downloading source video ({mode})...")
        dl = Downloader()
        local_video = dl.download_video(video_url)

    if not local_video or not Path(local_video).exists():
        vault = REPO_DIR / "campaigns" / "raw_footage" / "authentic_vault_clip.mp4"
        if vault.exists():
            local_video = str(vault)
        else:
            raise RuntimeError(f"No downloadable source video found for Sanji ({mode}): {video_url}")

    report_progress(cfg, f"Rendering {mode} clips with SanjiPodcastEngine on T4 GPU...")
    engine = SanjiPodcastEngine(
        video_path=str(local_video),
        output_dir=str(OUTPUT_DIR),
        num_clips=int(cfg.get("num_clips") or 1),
        aspect_ratio=cfg.get("aspect_ratio") or "9:16",
        caption_engine=cfg.get("caption_engine") or "ass",
    )
    res = engine.run()
    generated = [Path(r) for r in res] if isinstance(res, list) else ([Path(res)] if res else [])
    if not generated:
        raise RuntimeError("SanjiPodcastEngine produced no output clips.")

    title_prefix = whop_campaign.get("campaign_name") if whop_campaign else "Podcast Highlight"
    for idx, clip_p in enumerate(generated, 1):
        deliver_video_to_aws(
            cfg,
            clip_p,
            {
                "title": f"{title_prefix} #{idx}",
                "source_url": video_url,
                "whop_campaign": whop_campaign,
                "crew": "sanji",
            },
        )
    print("[SANJI_KAGGLE] Done!")


if __name__ == "__main__":
    main()
