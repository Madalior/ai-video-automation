"""
run_kaggle_hype.py - 1-Click Kaggle Cloud GPU Launcher for Hype Montages
========================================================================
Pushes the 3-Act Hype Montage pipeline to Kaggle Cloud with NVIDIA Tesla T4 GPU:
1. Updates target video URL / project parameters in kaggle_hype_worker/hype_worker.py
2. Pushes kernel metadata & code to Kaggle (vibezzzak/going-merry-hype-runner)
3. Monitors execution progress & Tesla T4 GPU logs in real-time
4. Automatically downloads the finished 9:16 vertical short to your local output folder.

Usage:
  python run_kaggle_hype.py --url "https://www.youtube.com/watch?v=..."
"""

import sys
import os
import re
import time
import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKER_DIR = ROOT / "kaggle_hype_worker"
WORKER_SCRIPT = WORKER_DIR / "hype_worker.py"
OUTPUT_DIR = ROOT / "output"
VENV_KAGGLE = ROOT / ".venv" / "Scripts" / "kaggle.exe"
KAGGLE_BIN = str(VENV_KAGGLE) if VENV_KAGGLE.exists() else "kaggle"
KERNEL_ID = "vibezzzak/going-merry-hype-montage-gpu-runner"


def update_worker_script(url: str, title: str):
    if not WORKER_SCRIPT.exists():
        raise FileNotFoundError(f"Worker script not found at {WORKER_SCRIPT}")
    text = WORKER_SCRIPT.read_text(encoding="utf-8")
    text = re.sub(r'TARGET_URL\s*=\s*["\'].*?["\']', f'TARGET_URL = "{url}"', text)
    text = re.sub(r'PROJECT_TITLE\s*=\s*["\'].*?["\']', f'PROJECT_TITLE = "{title}"', text)
    WORKER_SCRIPT.write_text(text, encoding="utf-8")
    print(f"[*] Updated {WORKER_SCRIPT.name} -> Target: {url} | Title: {title}")


def push_kernel():
    print(f"[*] Pushing kernel code to Kaggle ({KERNEL_ID})...")
    cmd = [KAGGLE_BIN, "kernels", "push", "-p", str(WORKER_DIR)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"[ERROR] Failed to push kernel:\n{res.stderr}")
        sys.exit(1)
    print(f"[+] {res.stdout.strip() or 'Kernel pushed successfully!'}")


def wait_for_completion(poll_interval: int = 25) -> bool:
    print(f"[*] Waiting for Kaggle Tesla T4 GPU to render Hype Montage...")
    start_time = time.time()
    last_status = None

    while True:
        res = subprocess.run([KAGGLE_BIN, "kernels", "status", KERNEL_ID], capture_output=True, text=True)
        out = res.stdout.strip()
        elapsed = int(time.time() - start_time)
        mins, secs = divmod(elapsed, 60)

        if "KernelWorkerStatus.RUNNING" in out or "running" in out.lower():
            if last_status != "RUNNING":
                print(f"[ACTIVE] [{mins:02d}:{secs:02d}] Tesla T4 GPU active & rendering Remotion frames...")
                last_status = "RUNNING"
            else:
                print(f"         [{mins:02d}:{secs:02d}] Still rendering on Cloud GPU...", flush=True)
        elif "KernelWorkerStatus.COMPLETE" in out or "complete" in out.lower():
            print(f"\n[SUCCESS] [{mins:02d}:{secs:02d}] Kaggle GPU execution COMPLETED!")
            return True
        elif "error" in out.lower():
            print(f"\n[ERROR] [{mins:02d}:{secs:02d}] Kaggle execution failed with status: {out}")
            return False
        else:
            print(f"         [{mins:02d}:{secs:02d}] Status: {out}")

        time.sleep(poll_interval)


def download_deliverables():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[*] Downloading final deliverables from Kaggle to {OUTPUT_DIR}...")
    cmd = [KAGGLE_BIN, "kernels", "output", KERNEL_ID, "-p", str(OUTPUT_DIR)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"[!] Notice during download: {res.stderr.strip()}")
    else:
        print(f"[SUCCESS] Download completed! Deliverable files:")
        for f in OUTPUT_DIR.glob("*.mp4"):
            print(f"  -> {f.name} ({f.stat().st_size / (1024*1024):.1f} MB)")


def main():
    parser = argparse.ArgumentParser(description="Run Hype Montage on Kaggle GPU")
    parser.add_argument("--url", type=str, default="https://www.youtube.com/watch?v=uQlACpbi4WM", help="Video source URL")
    parser.add_argument("--title", type=str, default="Gear5_Hype_Short", help="Output project title")
    parser.add_argument("--push-only", action="store_true", help="Push kernel without waiting")
    args = parser.parse_args()

    update_worker_script(args.url, args.title)
    push_kernel()

    if args.push_only:
        print(f"[+] Kernel pushed. Monitor at: https://www.kaggle.com/code/{KERNEL_ID}")
        return

    success = wait_for_completion()
    if success:
        download_deliverables()


if __name__ == "__main__":
    main()
