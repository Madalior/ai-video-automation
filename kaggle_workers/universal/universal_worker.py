"""
Going Merry — Universal 3-Crew Kaggle GPU Worker (Luffy + Zoro + Sanji)
========================================================================
Runs identically across ALL 3 Kaggle GPU accounts (`node_1`, `node_2`, `node_3`):
  1. Installs superset dependencies ONCE (`ffmpeg`, `fonts-dejavu-core`, Node 20,
     `faster-whisper`, `yt-dlp`, `demucs`, `telethon`, `ultralytics`, `lapx`,
     `scipy`, `playwright` + Chromium) & hydrates repo + Kaggle secrets/assets.
  2. Executes initial pushed job (`luffy` | `zoro` | `sanji`) using the exact
     native creative & self-heal parameters of that crew mate.
  3. Delivers finished MP4(s) to Hub (`/api/kaggle/deliver/<job_id>`) and copies
     backups to `/kaggle/working/output/<crew>/<job_id>/`.
  4. Immediately cleans `/tmp` source media & frees CUDA VRAM, then loops
     `/api/kaggle/claim-next?node=<node_id>` to consume remaining queued jobs of
     ANY crew type until empty or session reaches `MAX_SESSION_HOURS`.
"""

import gc
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List

SESSION_START = time.time()
WORKSPACE = Path("/kaggle/working") if Path("/kaggle/working").exists() else Path.cwd() / "kaggle_working"
INPUT_DIR = Path("/kaggle/input") if Path("/kaggle/input").exists() else Path.cwd() / "kaggle_input"
TMP_ROOT = Path("/tmp") if Path("/tmp").exists() else WORKSPACE / "tmp"
REPO_DIR = TMP_ROOT / "ai-video-automation"
OUTPUT_DIR = WORKSPACE / "output"
JOBS_TMP_ROOT = TMP_ROOT / "ts_universal_jobs"

BOOTSTRAP_CONFIG_JSON = """__BOOTSTRAP_CONFIG_JSON__"""


def load_initial_config() -> Dict[str, Any]:
    cfg: Dict[str, Any] = {}
    if "__BOOTSTRAP_CONFIG" not in BOOTSTRAP_CONFIG_JSON:
        try:
            cfg = json.loads(BOOTSTRAP_CONFIG_JSON)
        except Exception as exc:
            print(f"[UNIVERSAL_KAGGLE] Bootstrap JSON parse notice: {exc}")

    master_url = (cfg.get("aws_master_url") or os.getenv("AWS_MASTER_URL") or "").rstrip("/")
    job_id = cfg.get("job_id")
    token = cfg.get("cluster_token") or os.getenv("CLUSTER_SECRET_TOKEN") or ""
    if master_url and job_id:
        try:
            import requests
            res = requests.get(
                f"{master_url}/api/kaggle/job/{job_id}",
                headers={"X-Cluster-Token": token},
                timeout=12,
            )
            if res.status_code == 200:
                cfg.update(res.json().get("payload") or {})
        except Exception as exc:
            print(f"[UNIVERSAL_KAGGLE] Live payload sync notice (using bootstrap): {exc}")
    return cfg


def report_progress(cfg: Dict[str, Any], stage: str, status: str = "running", error_msg: str = ""):
    master_url = (cfg.get("aws_master_url") or os.getenv("AWS_MASTER_URL") or "").rstrip("/")
    job_id = cfg.get("job_id")
    if not master_url or not job_id:
        return
    try:
        import requests
        body: Dict[str, Any] = {"status": status, "stage_message": stage}
        if error_msg:
            body["error_msg"] = error_msg[:1000]
        requests.post(
            f"{master_url}/api/kaggle/progress/{job_id}",
            headers={"X-Cluster-Token": cfg.get("cluster_token") or os.getenv("CLUSTER_SECRET_TOKEN") or ""},
            json=body,
            timeout=10,
        )
    except Exception:
        pass

    if INPUT_DIR.exists():
        try:
            env_loaded = []
            for ef in sorted(INPUT_DIR.rglob("*runtime_keys*.env")):
                for ln in ef.read_text(encoding="utf-8", errors="ignore").splitlines():
                    s = ln.strip()
                    if not s or s.startswith("#") or "=" not in s:
                        continue
                    ek, ev = s.split("=", 1)
                    ek = ek.strip()
                    ev = ev.strip().strip('"').strip("'")
                    if ek and ev and not os.environ.get(ek):
                        os.environ[ek] = ev
                        env_loaded.append(ek)
            if env_loaded:
                print(f"[SECRETS] Hydrated {len(env_loaded)} key(s) from runtime_keys.env: {', '.join(sorted(set(env_loaded)))}")
        except Exception:
            pass


def deliver_video(cfg: Dict[str, Any], video_path: Path, meta: Dict[str, Any]):
    crew = (cfg.get("crew") or meta.get("crew") or "unknown").lower()
    job_id = str(cfg.get("job_id") or f"local_{int(time.time())}")
    dest_dir = OUTPUT_DIR / crew / job_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    backup = dest_dir / video_path.name
    if video_path.resolve() != backup.resolve():
        shutil.copy2(video_path, backup)

    master_url = (cfg.get("aws_master_url") or os.getenv("AWS_MASTER_URL") or "").rstrip("/")
    if not master_url or not cfg.get("job_id"):
        return

    import requests
    print(f"[UNIVERSAL_KAGGLE] Delivering {backup.name} -> {master_url}/api/kaggle/deliver/{job_id}")
    with open(backup, "rb") as vf:
        res = requests.post(
            f"{master_url}/api/kaggle/deliver/{job_id}",
            headers={"X-Cluster-Token": cfg.get("cluster_token") or os.getenv("CLUSTER_SECRET_TOKEN") or ""},
            files={"video": (backup.name, vf, "video/mp4")},
            data={"metadata_json": json.dumps(meta)},
            timeout=300,
        )
    print(f"[UNIVERSAL_KAGGLE] Delivery HTTP {res.status_code}: {res.text[:240]}")


def load_kaggle_secrets():
    secret_keys = (
        "GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY",
        "NVIDIA_API_KEY", "OPENAI_API_KEY", "CLUSTER_SECRET_TOKEN",
        "AWS_MASTER_URL", "ANIME_SOURCE_URL_TEMPLATE", "ANIME_SOURCE_API_KEY",
        "ANIME_SOURCE_CMD_TEMPLATE", "TELEGRAM_API_ID", "TELEGRAM_API_HASH",
        "HUGGINGFACE_TOKEN", "GITHUB_TOKEN",
        "GROQ_MODEL_NAME", "GEMINI_MODEL_NAME", "GEMINI_VISION_MODEL",
    )
    try:
        from kaggle_secrets import UserSecretsClient
        client = UserSecretsClient()
        for key in secret_keys:
            try:
                val = client.get_secret(key)
                if val:
                    os.environ[key] = str(val).strip()
            except Exception:
                pass
    except Exception:
        pass

    if INPUT_DIR.exists():
        try:
            env_loaded = []
            for ef in sorted(INPUT_DIR.rglob("*runtime_keys*.env")):
                for ln in ef.read_text(encoding="utf-8", errors="ignore").splitlines():
                    s = ln.strip()
                    if not s or s.startswith("#") or "=" not in s:
                        continue
                    ek, ev = s.split("=", 1)
                    ek = ek.strip()
                    ev = ev.strip().strip('"').strip("'")
                    if ek and ev and not os.environ.get(ek):
                        os.environ[ek] = ev
                        env_loaded.append(ek)
            if env_loaded:
                print(f"[SECRETS] Hydrated {len(env_loaded)} key(s) from runtime_keys.env: {', '.join(sorted(set(env_loaded)))}")
        except Exception:
            pass


def _hydrate_repo():
    if REPO_DIR.exists():
        shutil.rmtree(REPO_DIR, ignore_errors=True)

    if INPUT_DIR.exists():
        for cand in INPUT_DIR.rglob("zoro.py"):
            if cand.parent.name == "thousand_sunny" and (cand.parent.parent / "thousand_sunny").exists():
                shutil.copytree(cand.parent.parent, REPO_DIR, dirs_exist_ok=True)
                print(f"[REPO] Hydrated codebase from attached Kaggle Dataset folder: {cand.parent.parent}")
                return

        for cand_zip in INPUT_DIR.rglob("*.zip"):
            try:
                with zipfile.ZipFile(cand_zip, "r") as zf:
                    match = next((n for n in zf.namelist() if n.endswith("thousand_sunny/zoro.py")), None)
                    if match:
                        extract_tmp = TMP_ROOT / "_repo_unzip"
                        shutil.rmtree(extract_tmp, ignore_errors=True)
                        zf.extractall(extract_tmp)
                        prefix = match[:-len("thousand_sunny/zoro.py")].strip("/")
                        src_root = extract_tmp / prefix if prefix else extract_tmp
                        shutil.copytree(src_root, REPO_DIR, dirs_exist_ok=True)
                        shutil.rmtree(extract_tmp, ignore_errors=True)
                        print(f"[REPO] Hydrated codebase from zip dataset: {cand_zip.name}")
                        return
            except Exception as z_err:
                print(f"[WARN] Skipped zip {cand_zip.name}: {z_err}")

    git_url = "https://github.com/Madalior/ai-video-automation.git"
    gh_tok = os.getenv("GITHUB_TOKEN", "").strip()
    env_git = os.environ.copy()
    if gh_tok:
        askpass = TMP_ROOT / "_git_askpass.sh"
        askpass.write_text("#!/bin/sh\nprintf '%s\\n' \"$GITHUB_TOKEN\"\n", encoding="utf-8")
        os.chmod(askpass, 0o700)
        env_git["GIT_ASKPASS"] = str(askpass)
        env_git["GIT_TERMINAL_PROMPT"] = "0"
        subprocess.run(["git", "clone", "--depth", "1", git_url.replace("https://", "https://x-access-token@"), str(REPO_DIR)], env=env_git, check=True)
        askpass.unlink(missing_ok=True)
    else:
        subprocess.run(["git", "clone", "--depth", "1", git_url, str(REPO_DIR)], env=env_git, check=True)
    print(f"[REPO] Cloned {git_url} -> {REPO_DIR}")


def _bootstrap_from_hub(cfg: Dict[str, Any]) -> None:
    """Fetches missing runtime AI/Telegram keys and session assets from AWS Hub over HTTPS."""
    master_url = (cfg.get("aws_master_url") or os.getenv("AWS_MASTER_URL") or "").rstrip("/")
    token = cfg.get("cluster_token") or os.getenv("CLUSTER_SECRET_TOKEN") or ""
    if not master_url or not token:
        return
    try:
        import base64
        import requests
        res = requests.get(
            f"{master_url}/api/kaggle/bootstrap-assets",
            headers={"X-Cluster-Token": token},
            timeout=15,
        )
        if res.status_code != 200:
            return
        data = res.json()
        hydrated = []
        for ek, ev in (data.get("env") or {}).items():
            if ek and ev and not os.environ.get(ek):
                os.environ[ek] = str(ev)
                hydrated.append(ek)
        if hydrated:
            print(f"[BOOTSTRAP] Synced {len(hydrated)} runtime key(s) from Hub.")
        tg_b64 = data.get("telegram_session_b64")
        if tg_b64:
            tg_target = REPO_DIR / "telegram_anime_session.session"
            tg_target.parent.mkdir(parents=True, exist_ok=True)
            tg_target.write_bytes(base64.b64decode(tg_b64))
            os.environ["TELEGRAM_SESSION_FILE"] = str(tg_target.with_suffix(""))
            print("[BOOTSTRAP] Synced Telegram anime session from Hub.")
    except Exception as exc:
        print(f"[BOOTSTRAP] Hub asset sync notice: {exc}")


def setup_superset_environment(cfg: Dict[str, Any]):
    load_kaggle_secrets()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    JOBS_TMP_ROOT.mkdir(parents=True, exist_ok=True)

    has_gpu = (
        bool(shutil.which("nvidia-smi"))
        and subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True).returncode == 0
    )

    subprocess.run("apt-get update -qq && apt-get install -y -qq ffmpeg curl git fonts-dejavu-core", shell=True)
    if shutil.which("node") is None:
        subprocess.run("curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && apt-get install -y -qq nodejs", shell=True, check=False)

    pip_pkgs = [
        "faster-whisper>=1.0.0",
        "yt-dlp>=2025.1.0",
        "requests>=2.31.0",
        "python-dotenv>=1.0.0",
        "openai>=1.0.0",
        "google-genai>=1.0.0",
        "ultralytics>=8.0.0",
        "lapx>=0.5.0",
        "opencv-python-headless>=4.8.0",
        "scipy>=1.10.0",
        "numpy>=1.24.0",
        "Pillow>=10.0.0",
        "soundfile>=0.12.0",
        "playwright>=1.45.0",
        "telethon>=1.36.0",
        "demucs>=4.0.0",
    ]
    if has_gpu:
        pip_pkgs.extend(["nvidia-cublas-cu12", "nvidia-cudnn-cu12"])
    subprocess.run([sys.executable, "-m", "pip", "install", "-q"] + pip_pkgs, check=True)
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=False)
    subprocess.run([sys.executable, "-m", "playwright", "install-deps", "chromium"], check=False)

    _bootstrap_from_hub(cfg)
    _hydrate_repo()

    # Configure attached Kaggle runtime assets (cookies + Telegram session)
    if INPUT_DIR.exists():
        cookie_cands = list(INPUT_DIR.rglob("*cookies*.txt"))
        if cookie_cands:
            os.environ["YTDLP_COOKIES"] = str(cookie_cands[0])
            yt_cfg = Path.home() / ".config" / "yt-dlp"
            yt_cfg.mkdir(parents=True, exist_ok=True)
            (yt_cfg / "config").write_text(f"--cookies {cookie_cands[0]}\n", encoding="utf-8")

        tg_cands = list(INPUT_DIR.rglob("*telegram_anime*.session"))
        if tg_cands:
            tg_target = REPO_DIR / "telegram_anime_session.session"
            shutil.copy2(tg_cands[0], tg_target)
            os.environ["TELEGRAM_SESSION_FILE"] = str(tg_target.with_suffix(""))

    if cfg.get("anime_source_url_template"):
        os.environ["ANIME_SOURCE_URL_TEMPLATE"] = cfg["anime_source_url_template"]
    if cfg.get("anime_source_cmd_template"):
        os.environ["ANIME_SOURCE_CMD_TEMPLATE"] = cfg["anime_source_cmd_template"]

    os.environ["WHISPER_DEVICE"] = "cuda" if has_gpu else "cpu"
    os.environ["WHISPER_COMPUTE_TYPE"] = "float16" if has_gpu else "int8"
    os.environ["DEMUCS_DEVICE"] = "cuda" if has_gpu else "cpu"
    if not has_gpu:
        os.environ["THOUSAND_SUNNY_USE_NVENC"] = "0"

    if str(REPO_DIR) not in sys.path:
        sys.path.insert(0, str(REPO_DIR))
    os.chdir(str(REPO_DIR))


def _free_gpu_and_cleanup(job_dir: Path):
    shutil.rmtree(job_dir, ignore_errors=True)
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass

    if INPUT_DIR.exists():
        try:
            env_loaded = []
            for ef in sorted(INPUT_DIR.rglob("*runtime_keys*.env")):
                for ln in ef.read_text(encoding="utf-8", errors="ignore").splitlines():
                    s = ln.strip()
                    if not s or s.startswith("#") or "=" not in s:
                        continue
                    ek, ev = s.split("=", 1)
                    ek = ek.strip()
                    ev = ev.strip().strip('"').strip("'")
                    if ek and ev and not os.environ.get(ek):
                        os.environ[ek] = ev
                        env_loaded.append(ek)
            if env_loaded:
                print(f"[SECRETS] Hydrated {len(env_loaded)} key(s) from runtime_keys.env: {', '.join(sorted(set(env_loaded)))}")
        except Exception:
            pass


def _resolve_input_media(path_hint: Any) -> Any:
    if not path_hint:
        return None
    p = Path(str(path_hint))
    if p.exists():
        return str(p)
    if INPUT_DIR.exists():
        match = next(INPUT_DIR.rglob(p.name), None)
        if match and match.is_file():
            print(f"[INPUT] Resolved {path_hint} -> {match}")
            return str(match)
    return str(path_hint)


def _execute_luffy_job(cfg: Dict[str, Any], job_dir: Path):
    from clipper.core.anime_source import AnimeSourceResolver
    from thousand_sunny.luffy_agent import LuffyAnimeEngine

    anime_id = str(cfg.get("anime_id") or "21").strip()
    anime_name = cfg.get("anime_name") or "Anime"
    audio_type = cfg.get("anime_audio_type") or "sub"
    episode_num = int(cfg.get("episode_num") or 1)
    mode = (cfg.get("anime_mode") or "particular").lower()

    ep_file = _resolve_input_media(cfg.get("video_path"))
    if not ep_file or not Path(ep_file).exists():
        resolver = AnimeSourceResolver(
            source_url_template=cfg.get("anime_source_url_template"),
            source_cmd_template=cfg.get("anime_source_cmd_template"),
        )
        if mode == "popular" and not cfg.get("episode_locked"):
            pop = resolver.pick_popular_episode(anime_id)
            episode_num = int(pop.get("episode") or episode_num)
        report_progress(cfg, f"[LUFFY] Fetching {anime_name} Ep {episode_num} [{audio_type}]...")
        ep_file = resolver.download_episode(
            anime_id=anime_id,
            episode_num=episode_num,
            audio_type=audio_type,
            output_dir=str(job_dir / "source"),
            anime_name=anime_name,
        )
    if not ep_file or not Path(ep_file).exists():
        raise RuntimeError(f"Anime source download failed for anime_id={anime_id}, ep={episode_num}, audio={audio_type}")

    out_mp4 = job_dir / "out" / f"luffy_{anime_id}_ep{episode_num}_{audio_type}.mp4"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    report_progress(cfg, f"[LUFFY] Self-heal directing & rendering Ep {episode_num}...")
    engine = LuffyAnimeEngine(
        video_path=str(ep_file),
        output_path=str(out_mp4),
        work_dir=str(job_dir / "work"),
        aspect_ratio=cfg.get("aspect_ratio") or "9:10",
        style=cfg.get("caption_style") or "ivy",
        caption_engine=cfg.get("caption_engine") or "remotion",
        auto_song=True,
        song_query=cfg.get("song_query"),
        synopsis=cfg.get("synopsis") or f"{anime_name} Episode {episode_num}",
    )
    final_path = Path(engine.run())
    deliver_video(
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


def _execute_zoro_job(cfg: Dict[str, Any], job_dir: Path):
    from clipper.core.stream_monitor import StreamMonitor
    from thousand_sunny.zoro import ZoroStreamEngine

    streamer_url = (cfg.get("streamer_url") or "").strip()
    stream_mode = (cfg.get("stream_mode") or "recent").lower().strip()
    target_vod_url = (cfg.get("target_video_url") or "").strip()
    stream_title = cfg.get("streamer_name") or "Stream Highlight"

    if not target_vod_url and streamer_url:
        monitor = StreamMonitor()
        fetch_mode = "viral" if stream_mode == "popular" else "latest"
        report_progress(cfg, f"[ZORO] Scanning {streamer_url} ({stream_mode})...")
        streams = monitor.fetch_archive_or_viral_streams(streamer_url, mode=fetch_mode, limit=1)
        target_vod_url = streams[0]["url"] if streams else streamer_url
        if streams and streams[0].get("title"):
            stream_title = streams[0]["title"]

    local_vod = _resolve_input_media(cfg.get("video_path"))
    if not local_vod or not Path(local_vod).exists():
        if not target_vod_url:
            raise RuntimeError("No streamer URL or target VOD URL provided for Zoro worker.")
        report_progress(cfg, f"[ZORO] Downloading VOD + Live Chat: {stream_title[:48]}...")
        vod_mp4 = job_dir / "source" / "vod_stream.mp4"
        vod_mp4.parent.mkdir(parents=True, exist_ok=True)
        dl_cmd = [
            sys.executable, "-m", "yt_dlp",
            "-f", "bestvideo[height<=720][vcodec^=avc1]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best",
            "--merge-output-format", "mp4",
            "-c", "--newline", "-o", str(vod_mp4),
        ]
        if os.getenv("YTDLP_COOKIES", "").strip() and Path(os.getenv("YTDLP_COOKIES", "")).exists():
            dl_cmd.extend(["--cookies", os.environ["YTDLP_COOKIES"]])
        dl_cmd.append(target_vod_url)
        subprocess.run(dl_cmd, check=True)
        # Optional YouTube Live Chat for ZoroChatVelocityScout
        chat_cmd = [sys.executable, "-m", "yt_dlp", "--write-subs", "--sub-langs", "live_chat", "--skip-download", "-o", str(vod_mp4.with_suffix(""))]
        if os.getenv("YTDLP_COOKIES", "").strip() and Path(os.getenv("YTDLP_COOKIES", "")).exists():
            chat_cmd.extend(["--cookies", os.environ["YTDLP_COOKIES"]])
        chat_cmd.append(target_vod_url)
        subprocess.run(chat_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=90)
        local_vod = str(vod_mp4)

    out_dir = job_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    report_progress(cfg, "[ZORO] Self-heal directing & slicing stream highlights...")
    use_sfx = bool(cfg.get("sfx_mode", True)) and not cfg.get("song_query")
    engine = ZoroStreamEngine(
        video_path=str(local_vod),
        output_dir=str(out_dir),
        work_dir=str(job_dir / "work"),
        aspect_ratio=cfg.get("aspect_ratio"),
        stream_type=cfg.get("stream_type") or "auto",
        clips=int(cfg.get("num_clips") or 1),
        sfx_mode=use_sfx,
        song_query=cfg.get("song_query"),
        caption_engine=cfg.get("caption_engine") or "remotion",
        keep_intermediates=False,
    )
    res = engine.run()
    generated = [Path(r) for r in res] if isinstance(res, list) else ([Path(res)] if res else [])
    if not generated:
        raise RuntimeError("ZoroStreamEngine returned no clips.")

    for idx, clip_p in enumerate(generated, 1):
        deliver_video(
            cfg,
            clip_p,
            {
                "title": f"{stream_title} #{idx}",
                "source_url": target_vod_url,
                "stream_mode": stream_mode,
                "crew": "zoro",
            },
        )


def _execute_sanji_job(cfg: Dict[str, Any], job_dir: Path):
    from thousand_sunny.sanji import SanjiPodcastEngine
    from thousand_sunny.utils.downloader import Downloader

    mode = (cfg.get("content_type") or "podcast").lower().strip()
    whop_campaign = cfg.get("whop_campaign") or {}
    video_url = (cfg.get("podcast_url") or cfg.get("target_video_url") or "").strip()

    if not video_url and whop_campaign:
        links = whop_campaign.get("source_video_links") or []
        if links:
            video_url = links[0]

    local_video = _resolve_input_media(cfg.get("video_path"))
    if (not local_video or not Path(local_video).exists()) and video_url:
        report_progress(cfg, f"[SANJI] Downloading source ({mode})...")
        local_video = Downloader(cache_dir=str(job_dir / "source")).download_video(video_url)

    if not local_video or not Path(local_video).exists():
        vault = REPO_DIR / "campaigns" / "raw_footage" / "authentic_vault_clip.mp4"
        if vault.exists():
            local_video = str(vault)
        else:
            raise RuntimeError(f"No source video available for Sanji ({mode}): {video_url}")

    out_dir = job_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    report_progress(cfg, f"[SANJI] Self-heal directing {mode} highlights...")
    engine = SanjiPodcastEngine(
        video_path=str(local_video),
        output_dir=str(out_dir),
        work_dir=str(job_dir / "work"),
        num_clips=int(cfg.get("num_clips") or 1),
        aspect_ratio=cfg.get("aspect_ratio") or "1:1",
        style=cfg.get("caption_style") or "gum_gum",
        caption_engine=cfg.get("caption_engine") or "remotion",
        whop=(mode == "whop" or bool(whop_campaign)),
        campaign=cfg.get("campaign"),
        song_query=cfg.get("song_query"),
        keep_intermediates=False,
    )
    res = engine.run()
    generated = [Path(r) for r in res] if isinstance(res, list) else ([Path(res)] if res else [])
    if not generated:
        raise RuntimeError("SanjiPodcastEngine produced no output clips.")

    title_prefix = (whop_campaign or {}).get("campaign_name") or "Podcast Highlight"
    for idx, clip_p in enumerate(generated, 1):
        deliver_video(
            cfg,
            clip_p,
            {
                "title": f"{title_prefix} #{idx}",
                "source_url": video_url,
                "whop_campaign": whop_campaign,
                "crew": "sanji",
            },
        )


def execute_single_job(cfg: Dict[str, Any]):
    crew = (cfg.get("crew") or "luffy").lower().strip()
    job_id = str(cfg.get("job_id") or f"job_{int(time.time())}")
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", job_id)
    job_dir = JOBS_TMP_ROOT / safe_id
    job_dir.mkdir(parents=True, exist_ok=True)
    try:
        if cfg.get("anime_source_url_template"):
            os.environ["ANIME_SOURCE_URL_TEMPLATE"] = cfg["anime_source_url_template"]
        if cfg.get("anime_source_cmd_template"):
            os.environ["ANIME_SOURCE_CMD_TEMPLATE"] = cfg["anime_source_cmd_template"]

        if crew == "luffy":
            _execute_luffy_job(cfg, job_dir)
        elif crew == "zoro":
            _execute_zoro_job(cfg, job_dir)
        elif crew == "sanji":
            _execute_sanji_job(cfg, job_dir)
        else:
            raise ValueError(f"Unsupported crew '{crew}'")
    except Exception as exc:
        report_progress(cfg, f"Failed: {exc}", status="failed", error_msg=str(exc))
        raise
    finally:
        _free_gpu_and_cleanup(job_dir)


def claim_next_job_from_hub(node_id: str, initial_cfg: Dict[str, Any]) -> Dict[str, Any]:
    master_url = (initial_cfg.get("aws_master_url") or os.getenv("AWS_MASTER_URL") or "").rstrip("/")
    token = initial_cfg.get("cluster_token") or os.getenv("CLUSTER_SECRET_TOKEN") or ""
    if not master_url:
        return {}
    try:
        import requests
        res = requests.post(
            f"{master_url}/api/kaggle/claim-next",
            headers={"X-Cluster-Token": token},
            json={"node": node_id},
            timeout=15,
        )
        if res.status_code == 200:
            data = res.json()
            if data.get("has_job") and isinstance(data.get("payload"), dict):
                return data["payload"]
    except Exception as exc:
        print(f"[UNIVERSAL_KAGGLE] claim-next notice: {exc}")
    return {}


def main():
    cfg = load_initial_config()
    node_id = str(cfg.get("node_id") or os.getenv("KAGGLE_NODE_ID") or "universal_node")
    report_progress(cfg, f"Booting Universal 3-Crew GPU Worker ({node_id})...")
    setup_superset_environment(cfg)

    max_hours = float(os.getenv("MAX_SESSION_HOURS", "10.5"))
    if cfg.get("crew"):
        execute_single_job(cfg)

    # Drain any queued Luffy / Zoro / Sanji jobs back-to-back while session budget remains
    while (time.time() - SESSION_START) < (max_hours * 3600.0):
        next_cfg = claim_next_job_from_hub(node_id, cfg)
        if not next_cfg:
            break
        print(f"[UNIVERSAL_KAGGLE] Claimed queued {next_cfg.get('crew', '').upper()} job {next_cfg.get('job_id')} on {node_id}")
        try:
            execute_single_job(next_cfg)
        except Exception as job_err:
            print(f"[UNIVERSAL_KAGGLE] Job {next_cfg.get('job_id')} error: {job_err}")

    print(f"[UNIVERSAL_KAGGLE] Worker session complete ({(time.time() - SESSION_START)/60:.1f} min).")


if __name__ == "__main__":
    main()
