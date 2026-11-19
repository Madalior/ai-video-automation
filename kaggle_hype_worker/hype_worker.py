"""
Going Merry — Kaggle Tesla T4 GPU Autonomous Hype Montage Runner
================================================================
Renders 3-Act Narrative Multi-Scene Anime Montages in Pure 1:1 Square Layout:
1. Starts live HTTP file server + Cloudflare quick tunnel for real-time progress.
2. Ingests video (YouTube URL or direct media link).
3. Transcribes using faster-whisper with word-level timestamps (Tesla T4 GPU float16).
4. Executes 3-Act Narrative Mining (Prophecy Hook -> Heartbeat Build -> Gear 5 Climax).
5. Slices CFR short-GOP subclips with raised-cosine audio crossfades.
6. Projects timestamps through the Piecewise Linear Time-Warping Matrix.
7. Renders the Remotion HypeMontage in Pure 1:1 (Native 1080x1080 Center + Top/Bottom HUD).
8. Exports deliverable to /kaggle/working/output/ for automatic download.
"""

import os
import sys
import time
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

WORKSPACE = Path("/kaggle/working")
REPO_DIR = Path("/tmp/ai-video-automation")
CLIPPER_DIR = REPO_DIR / "clipper"
REMOTION_DIR = CLIPPER_DIR / "remotion"
OUTPUT_DIR = WORKSPACE / "output"
CACHE_DIR = Path("/tmp/cache")
CF_BIN = Path("/tmp/cloudflared")
LOG_FILE = WORKSPACE / "pipeline.log"

TARGET_URL = "https://www.youtube.com/watch?v=uQlACpbi4WM"
PROJECT_TITLE = "Gear5_Hype_Short"


class TeeLogger:
    def __init__(self, stream, log_path):
        self.stream = stream
        self.log_path = log_path

    def write(self, data):
        self.stream.write(data)
        self.stream.flush()
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(data)
        except Exception:
            pass

    def flush(self):
        self.stream.flush()

sys.stdout = TeeLogger(sys.stdout, LOG_FILE)
sys.stderr = TeeLogger(sys.stderr, LOG_FILE)


def log(msg: str):
    timestamp = time.strftime("%H:%M:%S")
    print(f"[{timestamp}] [KAGGLE_HYPE_GPU] {msg}", flush=True)


def start_live_file_server():
    log("🚀 Launching local HTTP file & log server on port 8000...")
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    LOG_FILE.touch(exist_ok=True)

    def _srv():
        subprocess.run([sys.executable, "-m", "http.server", "8000", "--directory", str(WORKSPACE)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t = threading.Thread(target=_srv, daemon=True)
    t.start()

    if not CF_BIN.exists():
        log("Downloading Cloudflare Tunnel binary...")
        try:
            subprocess.run([
                "curl", "-sL",
                "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
                "-o", str(CF_BIN)
            ], check=True)
            os.chmod(str(CF_BIN), 0o755)
        except Exception as e:
            log(f"Cloudflared notice: {e}")
            return

    log("Launching Cloudflare Quick Tunnel...")
    cf_proc = subprocess.Popen(
        [str(CF_BIN), "tunnel", "--url", "http://localhost:8000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

    url_pattern = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
    for line in iter(cf_proc.stdout.readline, ""):
        match = url_pattern.search(line)
        if match:
            tunnel_url = match.group(0)
            log(f"🎉 Live Monitoring & File Server ACTIVE: {tunnel_url}")
            log(f"📄 Real-time pipeline log: {tunnel_url}/pipeline.log")
            break


def setup_environment():
    log("⚡ Initializing Kaggle Tesla T4 GPU Environment...")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    subprocess.run("apt-get update -qq && apt-get install -y -qq ffmpeg curl git", shell=True)
    subprocess.run("pip install -q faster-whisper yt-dlp requests python-dotenv", shell=True)

    if not REPO_DIR.exists():
        log("Cloning latest Going Merry repository from GitHub...")
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/Madalior/ai-video-automation.git", str(REPO_DIR)], check=True)

    log("Verifying Node.js and Remotion...")
    try:
        subprocess.run(["node", "-v"], check=True, stdout=subprocess.DEVNULL)
    except Exception:
        log("Installing Node.js 20 LTS...")
        subprocess.run("curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && apt-get install -y nodejs", shell=True, check=True)

    log("Ensuring Remotion NPM packages...")
    subprocess.run("npm install --silent", cwd=str(REMOTION_DIR), shell=True)


def download_source_video(url: str, out_path: Path) -> Path:
    log(f"📥 Downloading source video from: {url}...")
    if out_path.exists() and out_path.stat().st_size > 1000:
        log("Using cached source video.")
        return out_path

    cmd = [
        "yt-dlp",
        "-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "--merge-output-format", "mp4",
        "-o", str(out_path),
        url
    ]
    subprocess.run(cmd, check=True)
    log(f"Download complete: {out_path.stat().st_size / (1024*1024):.1f} MB")
    return out_path


def run_pipeline():
    start_live_file_server()
    setup_environment()

    source_video = CACHE_DIR / "source_episode.mp4"
    download_source_video(TARGET_URL, source_video)

    log("🎤 Running faster-whisper on GPU (float16)...")
    from faster_whisper import WhisperModel
    model = WhisperModel("base", device="cuda", compute_type="float16")
    segments, _ = model.transcribe(str(source_video), word_timestamps=True, vad_filter=True)

    words = []
    for s in segments:
        if s.words:
            for w in s.words:
                words.append({"word": w.word.strip(), "start": w.start, "end": w.end})
    log(f"Extracted {len(words)} timestamped words.")

    # 3-Act Emotional Arc for Pure 1:1 Layout
    acts = [
        {"act": "HOOK", "start": 136.0, "end": 143.0, "impact": "flash_shake", "zoom": 1.0},
        {"act": "CONFLICT", "start": 785.0, "end": 803.0, "impact": "subtle_zoom", "zoom": 1.0},
        {"act": "CLIMAX", "start": 804.0, "end": 823.0, "impact": "flash_shake", "zoom": 1.0}
    ]

    sys.path.insert(0, str(REPO_DIR))
    from clipper.core.hype_orchestrator import HypeOrchestrator

    orchestrator = HypeOrchestrator(str(source_video), fps=30)
    manifest = orchestrator.build_hype_manifest(acts, words)

    out_file = OUTPUT_DIR / f"{PROJECT_TITLE}.mp4"
    log(f"🎬 Rendering Pure 1:1 Hype Montage into {out_file.name}...")
    orchestrator.render_short(str(out_file))

    log(f"🎉 RENDER COMPLETE! Output saved to: {out_file}")
    log(f"Deliverable size: {out_file.stat().st_size / (1024*1024):.1f} MB")


if __name__ == "__main__":
    run_pipeline()
