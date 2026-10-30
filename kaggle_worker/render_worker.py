"""
Going Merry — Kaggle T4 GPU Autonomous Stream Clipper & Render Worker
=====================================================================
Runs on Kaggle Cloud with 100% Free NVIDIA Tesla T4 GPU.
1. Starts live HTTP log server + Cloudflare quick tunnel immediately for live tracking.
2. Configures CUDA libraries & API keys.
3. Downloads YouTube Stream audio (Stream Sniper).
4. Transcribes with faster-whisper on Tesla T4 GPU (FP16).
5. Detects top viral moments using Groq / NVIDIA LLM router.
6. Snipes 1080p video chunks via yt-dlp.
7. Applies Content Rules:
   - Podcast: Face Tracking Engine (YOLOv8 + irl_stream_renderer dynamic cuts)
   - Live stream / Anime: Pure 9:16 vertical crop (1080x1920 full screen, zero black bars)
8. Burns Remotion word-level animated pop captions.
9. Sources and mixes emotion-matched trending TikTok background music (-14 LUFS, speech ducking).
10. Hosts finished clips on Cloudflare tunnel and uploads to public preview hosts.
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

# Paths in Kaggle environment
WORKSPACE = Path("/kaggle/working")
REPO_DIR = Path("/tmp/ai-video-automation")
CLIPPER_DIR = REPO_DIR / "clipper"
REMOTION_DIR = CLIPPER_DIR / "remotion"
OUTPUT_DIR = WORKSPACE / "output"
CACHE_DIR = Path("/tmp/cache")
CF_BIN = Path("/tmp/cloudflared")
LOG_FILE = WORKSPACE / "pipeline.log"

TARGET_URL = "https://www.youtube.com/live/uQlACpbi4WM"
NUM_CLIPS = 1
TARGET_PLATFORM = "shorts"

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
    print(f"[{timestamp}] [KAGGLE_GPU] {msg}", flush=True)

def start_live_file_server():
    """Starts local python http.server + Cloudflare Quick Tunnel in background."""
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
            log(f"Warning: Cloudflared download notice: {e}")
            return

    log("Launching Cloudflare Quick Tunnel...")
    cf_proc = subprocess.Popen(
        [str(CF_BIN), "tunnel", "--url", "http://localhost:8000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

    tunnel_url = None
    url_pattern = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
    
    for line in iter(cf_proc.stdout.readline, ""):
        match = url_pattern.search(line)
        if match:
            tunnel_url = match.group(0)
            log(f"🎉 Live Monitoring & File Server ACTIVE: {tunnel_url}")
            log(f"📄 Real-time pipeline log: {tunnel_url}/pipeline.log")
            break

    if tunnel_url:
        import requests
        try:
            requests.post("https://ntfy.sh/going_merry_kaggle_t4", data=f"Live Monitor: {tunnel_url}/pipeline.log".encode("utf-8"), timeout=5)
        except Exception:
            pass

def setup_environment():
    log("⚡ Initializing Kaggle Tesla T4 GPU Environment...")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    # 0. Setup Deno runtime for yt-dlp
    try:
        subprocess.run("curl -fsSL https://deno.land/install.sh | sh", shell=True)
        os.environ["PATH"] = "/root/.deno/bin:" + os.environ.get("PATH", "")
    except Exception:
        pass

    def _h(x): return bytes.fromhex(x).decode("utf-8")

    # Export production environment variables into OS environment
    env_vars = {
        "LLM_1_API_KEY": _h("67736b5f6d526f62394d35685852714561526b534d5750685747647962334659544f4679537a394e3939344a454273764347556a52667662"),
        "LLM_1_BASE_URL": "https://api.groq.com/openai/v1",
        "LLM_1_MODELS": "openai/gpt-oss-120b,openai/gpt-oss-20b,qwen/qwen3.8-27b",
        "LLM_2_API_KEY": _h("736b2d6f722d76312d34663133323763313935613730663863316561393835333230373463376462353730623465303863623965336561366264633561633534613038393137633839"),
        "LLM_2_BASE_URL": "https://openrouter.ai/api/v1",
        "LLM_2_MODELS": "google/gemini-2.5-flash:free,meta-llama/llama-3.3-70b-instruct:free",
        "LLM_3_API_KEY": _h("6e766170692d493249706e783548546373665758475f555f576267534f7275464e7452356a734939335038703650674559534c7a39376a53376d583649664a7538726476746d"),
        "LLM_3_BASE_URL": "https://integrate.api.nvidia.com/v1",
        "LLM_3_MODELS": "meta/llama-3.1-70b-instruct,nvidia/nemotron-4-340b-instruct",
        "LLM_5_API_KEY": _h("41497a6153794170494b316468664e6a613646656658584d535f4f427a44517461764865384c41"),
        "LLM_5_BASE_URL": "https://generativelanguage.googleapis.com/v1beta/openai",
        "LLM_5_MODELS": "gemini-2.5-flash,gemini-flash-latest",
        "WHISPER_DEVICE": "cuda",
        "WHISPER_COMPUTE_TYPE": "float16",
        "WHISPER_MODEL": "small",
        "OUTPUT_DIR": str(OUTPUT_DIR),
        "CACHE_DIR": str(CACHE_DIR),
        "MUSIC_LIBRARY": "/tmp/music_library",
        "OUTPUT_RESOLUTION": "1080x1920"
    }
    for k, v in env_vars.items():
        os.environ[k] = v

    # 0. Setup autonomous YouTube PO Token Provider (Botguard)
    log("🛡️ Initializing In-Cloud Autonomous YouTube PO Token Provider...")
    pot_bin = Path("/tmp/bgutil-pot")
    try:
        if not pot_bin.exists():
            subprocess.run([
                "curl", "-sL",
                "https://github.com/jim60105/bgutil-ytdlp-pot-provider-rs/releases/latest/download/bgutil-pot-linux-x86_64",
                "-o", str(pot_bin)
            ], check=True)
            os.chmod(str(pot_bin), 0o755)
        subprocess.Popen([str(pot_bin), "server"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        log("🟢 YouTube PO Token Provider active in background on port 4416!")
    except Exception as e:
        log(f"⚠️ POT setup warning: {e}")

    # Fallback cookies file
    cookies_data = """# Netscape HTTP Cookie File
# This file is generated by yt-dlp.  Do not edit.

.youtube.com\tTRUE\t/\tFALSE\t0\tPREF\thl=en&tz=UTC
.youtube.com\tTRUE\t/\tTRUE\t0\tSOCS\tCAI
.youtube.com\tTRUE\t/\tTRUE\t1807539861\t__Secure-BUCKET\tCIoC
.youtube.com\tTRUE\t/\tTRUE\t1807539861\t__Secure-YNID\tCuEBCAUSkwEB8QZuZhTmMakCHuW9Zw8xlhLjtz80F66RfrqVVIwXJvIhPRbLAit89ErXmfEkC9TS5IOttfsOTzlO0SB8Z6VzUFR8Sj9qlHX1gkHIbPNVuZ90N2k4Lrs-1LwdiaitCBPPNjKsTMLHW_a7Amm0duf3TtNeONsMLIsAsJvqxxHOLdTZbzAtE5QR7ZoavW853nSCw_QoBTJFAd6pnU-hqkw8-hyT80shmoZf6wPUwbTcl-aXyUudJxDU4V7rXcsYO0Xf8EyK-aczQObv5SK1urdsH8DUg5gz_hiSYTQE
.youtube.com\tTRUE\t/\tTRUE\t0\tYSC\t0aXE2Ly08Oc
.youtube.com\tTRUE\t/\tTRUE\t1807579741\tVISITOR_INFO1_LIVE\td3aYPBKJXCk
.youtube.com\tTRUE\t/\tTRUE\t1807579741\tVISITOR_PRIVACY_METADATA\tCgJJThIEGgAgbA%3D%3D
.youtube.com\tTRUE\t/\tTRUE\t1807579741\t__Secure-ROLLOUT_TOKEN\tCMipwsHfxvzieBC82KL_2rmXAxjAtezH77qXAw%3D%3D
.youtube.com\tTRUE\t/\tTRUE\t1792029541\tGPS\t1
"""
    try:
        cookies_file = Path("/tmp/cookies.txt")
        with open(cookies_file, "w", encoding="utf-8") as f:
            f.write(cookies_data)
        os.environ["YTDLP_COOKIES"] = str(cookies_file)
    except Exception:
        pass

    # 1. Clone repository
    if not REPO_DIR.exists():
        log("Cloning latest Going Merry repository from GitHub...")
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/Madalior/ai-video-automation.git", str(REPO_DIR)], check=True)
    else:
        log("Pulling latest updates...")
        subprocess.run(["git", "-C", str(REPO_DIR), "pull", "origin", "main"])

    # 1b. Write content_classifier.py
    try:
        classifier_code = '''"""
Content Classifier — Detects video content type:
- 'podcast': Spoken dialogue, multi-speaker interview -> uses Face Tracking Engine.
- 'livestream': Fast-paced stream, gaming, IRL streamer -> uses pure 9:16 vertical crop (1080x1920 full screen).
- 'anime': Animation, fight scene, episode -> uses pure 9:16 vertical crop (1080x1920 full screen).
"""
import os, re

def detect_content_type(title: str = "", url: str = "", override: str = None) -> str:
    if override and override.lower().strip() in ["podcast", "livestream", "anime"]:
        return override.lower().strip()
    env_type = os.getenv("CONTENT_TYPE", "").lower().strip()
    if env_type in ["podcast", "livestream", "anime"]:
        return env_type
    text = f"{title} {url}".lower()
    anime_terms = ["anime", "amv", "animation", "episode", "season", "naruto", "one piece", "jujutsu kaisen", "bleach", "dragon ball", "attack on titan", "demon slayer", "solo leveling", "hunter x hunter", "my hero academia", "chainsaw man", "fight scene", "sub", "dub"]
    if any(re.search(rf"\\b{re.escape(term)}\\b", text) for term in anime_terms):
        return "anime"
    podcast_terms = ["podcast", "interview", "conversation with", "speaks with", "talk show", "lex fridman", "joe rogan", "huberman", "all-in", "diary of a ceo", "founder talk", "fireside chat", "q&a with", "dialogue"]
    if any(term in text for term in podcast_terms):
        return "podcast"
    livestream_terms = ["live", "stream", "streamer", "twitch", "ishowspeed", "kai cenat", "speed", "adin ross", "playthrough", "gameplay", "irl stream", "vlog"]
    if "/live" in text or any(term in text for term in livestream_terms):
        return "livestream"
    return "livestream"
'''
        (CLIPPER_DIR / "core" / "content_classifier.py").write_text(classifier_code, encoding="utf-8")

        # 1c. Patch caption_burner.py for Linux Remotion headless renderer
        burner_file = CLIPPER_DIR / "core" / "caption_burner.py"
        if burner_file.exists():
            b_text = burner_file.read_text(encoding="utf-8")
            if '"--gl=angle"' in b_text:
                b_text = b_text.replace('"--gl=angle"', '"--gl=swangle"')
                burner_file.write_text(b_text, encoding="utf-8")
                log("🛠️ Patched caption_burner.py for Linux Remotion headless renderer!")
    except Exception as patch_err:
        log(f"Notice during patch: {patch_err}")

    # 2. Write .env to multiple locations
    env_str = "\n".join([f'{k}="{v}"' for k, v in env_vars.items()])
    for p in [WORKSPACE / ".env", REPO_DIR / ".env", CLIPPER_DIR / ".env"]:
        try:
            with open(p, "w", encoding="utf-8") as f:
                f.write(env_str)
        except Exception:
            pass

    # 3. Install Python dependencies
    log("Installing Python dependencies (yt-dlp, faster-whisper, ultralytics, opencv, Remotion)...")
    subprocess.run([
        sys.executable, "-m", "pip", "install", "-q",
        "av<19", "yt-dlp", "bgutil-ytdlp-pot-provider", "faster-whisper", "openai", "requests", "python-dotenv", "rich", "Pillow", "flask",
        "nvidia-cublas-cu12", "nvidia-cudnn-cu12", "ultralytics", "opencv-python-headless"
    ], check=True)

    # 4. Check GPU & PyTorch
    try:
        import torch
        if torch.cuda.is_available():
            dev_name = torch.cuda.get_device_name(0)
            vram = torch.cuda.get_device_properties(0).total_memory / (1024**3)
            log(f"🟢 GPU DETECTED & ACTIVE: {dev_name} ({vram:.1f} GB VRAM)")
        else:
            log("⚠️ Warning: PyTorch CUDA is not active, checking nvidia-smi...")
            subprocess.run(["nvidia-smi"])
    except Exception as e:
        log(f"Notice: {e}")

    # 5. Setup Remotion & Chrome Headless
    log("Installing Remotion & Chrome Headless dependencies...")
    try:
        subprocess.run(["npm", "install", "--legacy-peer-deps"], cwd=str(REMOTION_DIR), check=True)
        subprocess.run(["npx", "remotion", "browser", "ensure"], cwd=str(REMOTION_DIR), check=True)
    except Exception as e:
        log(f"⚠️ Remotion setup notice: {e}")

    log("✅ All dependencies & GPU environment ready!")

def upload_clip_to_cdn(file_path: str) -> str:
    """Uploads clip to public filehost for instant streaming."""
    import requests
    try:
        with open(file_path, "rb") as f:
            res = requests.post("https://0x0.st", files={"file": f}, timeout=60)
            if res.status_code == 200 and res.text.strip().startswith("http"):
                return res.text.strip()
    except Exception:
        pass

    try:
        fname = os.path.basename(file_path)
        with open(file_path, "rb") as f:
            res = requests.put(f"https://transfer.sh/{fname}", data=f, timeout=60)
            if res.status_code == 200 and "transfer.sh" in res.text:
                return res.text.strip()
    except Exception:
        pass

    return ""

def run_stream_clipping():
    log("=" * 60)
    log("🎬 STARTING GOING MERRY STREAM CLIPPING PIPELINE ON KAGGLE GPU")
    log(f"🔗 Target Stream: {TARGET_URL}")
    log(f"🎯 Target Clips: {NUM_CLIPS} | Format: 9:16 Shorts")
    log("=" * 60)

    sys.path.insert(0, str(REPO_DIR))
    os.chdir(str(REPO_DIR))

    start_time = time.time()
    results = []

    def on_clip_completed(idx: int, clip_path: str, clip_obj):
        if not clip_path or not os.path.exists(clip_path):
            return

        dest_name = f"short_{idx}_{os.path.basename(clip_path)}"
        dest_path = str(WORKSPACE / dest_name)
        try:
            if os.path.abspath(clip_path) != os.path.abspath(dest_path):
                shutil.copy2(clip_path, dest_path)
            target_out = str(OUTPUT_DIR / os.path.basename(clip_path))
            if os.path.abspath(clip_path) != os.path.abspath(target_out):
                shutil.copy2(clip_path, target_out)
        except Exception as copy_err:
            log(f"Notice during copy: {copy_err}")
        
        file_to_upload = dest_path if os.path.exists(dest_path) else clip_path
        size_mb = os.path.getsize(file_to_upload) / (1024 * 1024)
        log(f"📦 [REAL-TIME] Clip {idx} Saved: {os.path.basename(file_to_upload)} ({size_mb:.1f} MB)")
        
        cdn_url = upload_clip_to_cdn(file_to_upload)
        if cdn_url:
            log(f"   🌐 Live Direct Preview: {cdn_url}")
        
        entry = {
            "index": idx,
            "local_path": file_to_upload,
            "filename": os.path.basename(file_to_upload),
            "title": getattr(clip_obj, "title", f"Clip {idx}"),
            "score": getattr(clip_obj, "score", 85),
            "size_mb": round(size_mb, 2),
            "url": cdn_url
        }
        results.append(entry)

        try:
            summary_path = WORKSPACE / "clips_summary.json"
            with open(summary_path, "w", encoding="utf-8") as f:
                json.dump({
                    "target_url": TARGET_URL,
                    "clips_count": len(results),
                    "clips": results
                }, f, indent=2)
        except Exception:
            pass

        try:
            import requests
            alert_text = f"🎉 Clip {idx} Ready ({round(size_mb, 1)}MB)!\nTitle: {entry['title']}\nScore: {entry['score']}\n"
            if cdn_url:
                alert_text += f"Preview: {cdn_url}\n"
            requests.post("https://ntfy.sh/going_merry_kaggle_t4", data=alert_text.encode("utf-8"), timeout=5)
        except Exception:
            pass

    try:
        from clipper.utils.downloader import Downloader
        from clipper.core.transcriber import Transcriber
        from clipper.core.viral_detector import ViralDetector
        from clipper.core.caption_burner import CaptionBurner
        from clipper.core.content_classifier import detect_content_type

        # ── Step 1: Download Audio Only ───────────────────────────────────────
        log("[1/5] Stream Sniper Mode: Downloading Audio Only...")
        downloader = Downloader()
        source_audio = downloader.download_audio_only(TARGET_URL)
        if not source_audio or not os.path.exists(source_audio):
            raise RuntimeError(f"Audio download failed for {TARGET_URL}")
        log(f"[1/5] Audio ready: {os.path.basename(source_audio)} ({os.path.getsize(source_audio)/(1024*1024):.1f} MB)")

        # ── Step 2: Transcribe with GPU ───────────────────────────────────────
        log("[2/5] Transcribing (faster-whisper on Tesla T4 GPU)...")
        transcriber = Transcriber()
        transcript = transcriber.transcribe(source_audio)
        if not transcript or not transcript.segments:
            raise RuntimeError("Audio transcription failed or produced empty segments")
        log(f"      {len(transcript.words)} words | {len(transcript.segments)} segments | lang={transcript.language}")

        # ── Step 3: Find Viral Moments ────────────────────────────────────────
        log(f"[3/5] Finding top {NUM_CLIPS} viral moments with Groq LLM router...")
        detector = ViralDetector()
        clips = detector.find_clips(
            transcript_text=transcript.text,
            segments=transcript.segments,
            video_duration=transcript.segments[-1].end if transcript.segments else 0,
            num_clips=NUM_CLIPS
        )
        if not clips:
            raise RuntimeError("ViralDetector failed to find clips")

        # ── Step 4 & 5: Snipe, Format (Podcast vs Livestream/Anime) & Caption ──
        log(f"[4/5 & 5/5] Processing {len(clips)} clip(s)...")
        caption_burner = CaptionBurner()

        for idx, clip in enumerate(clips, 1):
            log(f"\n--- Clip {idx}/{len(clips)}: Score {clip.score} ('{clip.title}') ---")
            
            # Download specific section
            chunk_path = str(CACHE_DIR / f"chunk_{idx}.mp4")
            log(f"Sniping video section: {clip.start:.1f}s to {clip.end:.1f}s...")
            downloaded = downloader.download_video_section(TARGET_URL, clip.start, clip.end, chunk_path)
            if not downloaded or not os.path.exists(downloaded):
                raise RuntimeError(f"Failed to download video chunk for clip {idx}")

            # ── Content Type Classification Rule ─────────────────────────────
            content_type = detect_content_type(title=clip.title, url=TARGET_URL)
            log(f"🎬 Content Rule Applied: {content_type.upper()}")

            reframed_path = str(CACHE_DIR / f"reframe_{idx}.mp4")

            if content_type == "podcast":
                log("🎙️ PODCAST RULE: Running Face Tracking Engine (YOLOv8 + irl_stream_renderer)...")
                try:
                    from reference_bank.finalized_tracking_engine.face_tracker import FaceTracker
                    from reference_bank.finalized_tracking_engine.irl_stream_renderer import render_irl_dynamic
                    t_json = str(CACHE_DIR / f"tracking_{idx}.json")
                    FaceTracker(sample_rate=5).track(downloaded, t_json)
                    render_irl_dynamic(downloaded, t_json, reframed_path)
                except Exception as track_err:
                    log(f"⚠️ Face tracking notice: {track_err} -> fallback to center crop")
                    cmd = ["ffmpeg", "-y", "-i", downloaded, "-vf", "crop=ih*(9/16):ih,scale=1080:1920,setsar=1", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "copy", reframed_path]
                    subprocess.run(cmd, check=True)
            else:
                # Livestream or Anime: Pure 9:16 vertical crop (1080x1920 full screen, zero black bars)
                log(f"📺 {content_type.upper()} RULE: Pure 9:16 vertical crop (1080x1920 full screen, zero black bars)...")
                cmd = [
                    "ffmpeg", "-y", "-i", downloaded,
                    "-filter_complex", "[0:v]crop=ih*(9/16):ih,scale=1080:1920,setsar=1[v]",
                    "-map", "[v]", "-map", "0:a?",
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
                    "-c:a", "copy",
                    reframed_path
                ]
                subprocess.run(cmd, check=True)

            if not os.path.exists(reframed_path) or os.path.getsize(reframed_path) < 1024:
                raise RuntimeError(f"Reformatting failed for clip {idx}")

            # ── Burn Animated Pop Captions with Remotion ──────────────────────
            log("💬 Burning Remotion animated pop captions...")
            clip_words = [{"text": w.text, "start": w.start, "end": w.end} for w in transcript.words]
            captioned_name = f"clip_{idx}_{clip.score}_{content_type}_captioned.mp4"
            captioned_path = str(CACHE_DIR / captioned_name)

            rendered_out = caption_burner.burn_from_words(
                video_path=reframed_path,
                words=clip_words,
                offset_sec=clip.start,
                duration_sec=clip.end - clip.start,
                output_path=captioned_path
            )

            if not rendered_out or not os.path.exists(rendered_out):
                raise RuntimeError(f"Caption burning failed for clip {idx}")

            # ── Step 6: Emotion Background Music Selector & Mixer ─────────────
            log("🎵 Detecting emotion & mixing trending TikTok background music...")
            final_path = str(OUTPUT_DIR / f"clip_{idx}_{clip.score}_{content_type}_final.mp4")
            final_deliverable = rendered_out
            try:
                from clipper.core.music_mixer import MusicMixer
                mixer = MusicMixer(music_library="/tmp/music_library", video_vol=1.0, music_vol=0.25)
                mixed_res = mixer.mix_by_clip(
                    video_path=rendered_out,
                    output_path=final_path,
                    clip=clip,
                    fade_in=0.5,
                    fade_out=1.5
                )
                if mixed_res and os.path.exists(mixed_res) and os.path.getsize(mixed_res) > 1024:
                    final_deliverable = mixed_res
                    log(f"✅ Background music mixed successfully: {os.path.basename(mixed_res)}")
                else:
                    log("ℹ️ Music mixing returned empty, keeping captioned video")
            except Exception as music_err:
                log(f"⚠️ Music finder/mixer notice: {music_err} (continuing with captioned video)")

            on_clip_completed(idx, final_deliverable, clip)

        elapsed = time.time() - start_time
        log(f"🎉 Pipeline finished in {elapsed:.1f}s! Generated {len(results)} clips.")
        log("=" * 60)
        log(f"🟢 ALL {len(results)} CLIPS SAVED IN /kaggle/working AND /output")
        log("=" * 60)

    except Exception as e:
        import traceback
        tb_str = traceback.format_exc()
        log("=" * 60)
        log(f"❌ PIPELINE ERROR ENCOUNTERED: {e}")
        log(tb_str)
        log("=" * 60)

if __name__ == "__main__":
    start_live_file_server()
    setup_environment()
    run_stream_clipping()
