"""
Going Merry — 1-Click Kaggle Cloud GPU Runner
==============================================
Executes the full pipeline 100% on Kaggle Cloud with NVIDIA Tesla T4 GPU:
1. Audio Stream Sniper & Whisper FP16 Chunked Transcription
2. LLM Virality Scoring & Peak Moment Identification
3. Pure 9:16 Vertical Reframing (Full screen, zero black bars) / Dynamic Face Tracking
4. Remotion 60fps Animated Pop Captions with Keyword Highlighting
5. Emotion-Matched Trending TikTok Background Music (-14 LUFS, volume ducking)
6. Automatic download of completed video deliverable to your local output folder.

Usage:
  python run_kaggle.py --url "https://www.youtube.com/watch?v=..."
  python run_kaggle.py --url "https://www.youtube.com/live/..." --clips 1
"""

import sys
import os
import re
import time
import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKER_SCRIPT = ROOT / "kaggle_worker" / "render_worker.py"
OUTPUT_DIR = ROOT / "output" / "single_clip"
VENV_KAGGLE = ROOT / ".venv" / "Scripts" / "kaggle.exe"
KAGGLE_BIN = str(VENV_KAGGLE) if VENV_KAGGLE.exists() else "kaggle"
KERNEL_ID = "vibezzzak/going-merry-gpu-runner"

def update_worker_script(url: str, num_clips: int):
    if not WORKER_SCRIPT.exists():
        raise FileNotFoundError(f"Worker script not found at {WORKER_SCRIPT}")
    text = WORKER_SCRIPT.read_text(encoding="utf-8")
    text = re.sub(r'TARGET_URL\s*=\s*["\'].*?["\']', f'TARGET_URL = "{url}"', text)
    text = re.sub(r'NUM_CLIPS\s*=\s*\d+', f'NUM_CLIPS = {num_clips}', text)
    WORKER_SCRIPT.write_text(text, encoding="utf-8")
    print(f" [CONFIG] Updated {WORKER_SCRIPT.name} -> Target: {url} | Clips: {num_clips}")

def push_kernel():
    print(f" [KAGGLE] Pushing kernel code to {KERNEL_ID}...")
    cmd = [KAGGLE_BIN, "kernels", "push", "-p", str(ROOT / "kaggle_worker")]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"❌ Failed to push kernel:\n{res.stderr}")
        sys.exit(1)
    print(f" {res.stdout.strip() or 'Kernel pushed successfully!'}")

def wait_for_completion(poll_interval: int = 30) -> bool:
    print(f"⏳ [MONITOR] Waiting for Kaggle Tesla T4 GPU to complete pipeline...")
    start_time = time.time()
    last_status = None
    
    while True:
        res = subprocess.run([KAGGLE_BIN, "kernels", "status", KERNEL_ID], capture_output=True, text=True)
        out = res.stdout.strip()
        elapsed = int(time.time() - start_time)
        mins, secs = divmod(elapsed, 60)
        
        if "KernelWorkerStatus.RUNNING" in out or "running" in out.lower():
            if last_status != "RUNNING":
                print(f"🟢 [{mins:02d}:{secs:02d}] Cloud GPU active and rendering...")
                last_status = "RUNNING"
            else:
                print(f"   [{mins:02d}:{secs:02d}] Still rendering on Tesla T4 GPU...", flush=True)
        elif "KernelWorkerStatus.COMPLETE" in out or "complete" in out.lower():
            print(f"🎉 [{mins:02d}:{secs:02d}] Kaggle GPU execution COMPLETED!")
            return True
        elif "error" in out.lower():
            print(f"❌ [{mins:02d}:{secs:02d}] Kaggle execution failed with status: {out}")
            return False
        else:
            print(f"   [{mins:02d}:{secs:02d}] Status: {out}")
            
        time.sleep(poll_interval)

def download_deliverables():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"📦 [DOWNLOAD] Downloading final deliverables to {OUTPUT_DIR}...")
    cmd = [KAGGLE_BIN, "kernels", "output", KERNEL_ID, "-p", str(OUTPUT_DIR)]
    subprocess.run(cmd, check=True)
    
    mp4s = sorted(OUTPUT_DIR.glob("short_*.mp4"), key=os.path.getmtime, reverse=True)
    if mp4s:
        latest = mp4s[0]
        size_mb = latest.stat().st_size / (1024 * 1024)
        print(f"\n{'=' * 60}")
        print(f"🎬 FINAL SHORT DELIVERED SUCCESSFULLY!")
        print(f"   📁 File: {latest.name} ({size_mb:.1f} MB)")
        print(f"   📂 Path: {latest.resolve()}")
        print(f"{'=' * 60}\n")
    else:
        print(f"⚠️ Files downloaded, please check {OUTPUT_DIR}")

def main():
    parser = argparse.ArgumentParser(description="1-Click Kaggle Cloud GPU Stream Clipper & Short Generator")
    parser.add_argument("--url", "-u", type=str, required=True, help="YouTube Live Stream or Video URL")
    parser.add_argument("--clips", "-c", type=int, default=1, help="Number of viral shorts to produce (default: 1)")
    args = parser.parse_args()

    print(f"\n{'=' * 60}")
    print(f"🚀 GOING MERRY — KAGGLE CLOUD GPU RUNNER")
    print(f"🎯 Target URL: {args.url}")
    print(f"🎬 Format: Pure 9:16 Vertical + Remotion Captions + Trending Music")
    print(f"{'=' * 60}\n")

    update_worker_script(args.url, args.clips)
    push_kernel()
    success = wait_for_completion()
    if success:
        download_deliverables()
    else:
        print("❌ Cloud run encountered an error. Check Kaggle logs.")

if __name__ == "__main__":
    main()

