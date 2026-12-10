"""
runtime_compat.py - Shared Linux/Kaggle & CUDA runtime compatibility helpers.

Centralizes cross-crew platform helpers (font resolution, GPU/CPU Whisper
caching, Demucs device selection, Chromium sandbox flags, optional NVENC
probing, YOLOv8 weight caching, and compact self-critique review proxies)
without altering the creative or editorial behavior of Luffy, Zoro, or Sanji.
"""

import asyncio
import os
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

_WHISPER_LOCK = threading.Lock()
_WHISPER_CACHE: Dict[Tuple[Any, str, str, str], Any] = {}

_YOLO_LOCK = threading.Lock()
_YOLO_CACHE: Dict[Tuple[Any, str], Any] = {}

_NVENC_LOCK = threading.Lock()
_NVENC_AVAILABLE: Optional[bool] = None


def resolve_whisper_device_and_compute() -> Tuple[str, str]:
    """Resolves faster-whisper device & compute type from environment variables."""
    dev = (os.getenv("WHISPER_DEVICE", "cpu") or "cpu").strip().lower()
    comp = (os.getenv("WHISPER_COMPUTE_TYPE") or ("float16" if dev == "cuda" else "int8")).strip()
    return dev, comp


def load_cached_whisper_model(model_size: str = "base") -> Any:
    """
    Loads and caches faster-whisper `WhisperModel`, honoring WHISPER_DEVICE /
    WHISPER_COMPUTE_TYPE with automatic fallback to cpu/int8.
    Cache keys include the resolved `WhisperModel` class identity so test mocks
    via sys.modules or unittest.mock are never bypassed by stale real instances.
    """
    from faster_whisper import WhisperModel

    dev, comp = resolve_whisper_device_and_compute()
    cache_key = (WhisperModel, model_size, dev, comp)

    with _WHISPER_LOCK:
        cached = _WHISPER_CACHE.get(cache_key)
        if cached is not None:
            return cached

    try:
        model = WhisperModel(model_size, device=dev, compute_type=comp)
    except Exception as exc:
        if dev != "cpu":
            print(f"  [WARN] faster-whisper {dev}/{comp} init failed ({exc}); falling back to cpu/int8.")
            model = WhisperModel(model_size, device="cpu", compute_type="int8")
        else:
            raise

    with _WHISPER_LOCK:
        _WHISPER_CACHE[cache_key] = model
    return model


def get_demucs_device() -> str:
    """Returns DEMUCS_DEVICE env override or 'cuda' when torch CUDA is available."""
    override = (os.getenv("DEMUCS_DEVICE", "") or "").strip().lower()
    if override in ("cuda", "cpu"):
        return override
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    return "cpu"


def get_chromium_launch_kwargs(headless: bool = True) -> Dict[str, Any]:
    """Builds Playwright Chromium launch kwargs with Linux/Docker sandbox guards."""
    kwargs: Dict[str, Any] = {"headless": headless}
    if os.name != "nt":
        kwargs["args"] = ["--no-sandbox", "--disable-dev-shm-usage"]
    return kwargs


def find_bold_banner_font() -> Optional[str]:
    """Resolves a bold sans font across Windows, Linux/Kaggle, and bundled repo fonts."""
    candidates = [
        "C:/Windows/Fonts/ariblk.ttf",
        "C:/Windows/Fonts/impact.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        str(_PROJECT_ROOT / "thousand_sunny" / "remotion" / "src" / "Brunson.ttf"),
        str(_PROJECT_ROOT / "thousand_sunny" / "remotion" / "src" / "KOMIKAX_.ttf"),
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    return None


def get_cached_yolo_model(model_path: Path) -> Any:
    """Loads and caches ultralytics.YOLO weights cleanly across shots/cuts."""
    from ultralytics import YOLO

    resolved = str(Path(model_path).resolve())
    cache_key = (YOLO, resolved)
    with _YOLO_LOCK:
        cached = _YOLO_CACHE.get(cache_key)
        if cached is not None:
            return cached
    model = YOLO(resolved)
    with _YOLO_LOCK:
        _YOLO_CACHE[cache_key] = model
    return model


def can_use_nvenc() -> bool:
    """
    Checks once whether FFmpeg h264_nvenc works in the current runtime.
    Set THOUSAND_SUNNY_USE_NVENC=0 to force software libx264.
    """
    global _NVENC_AVAILABLE

    toggle = (os.getenv("THOUSAND_SUNNY_USE_NVENC", "1") or "1").strip().lower()
    if toggle in ("0", "false", "no", "off"):
        return False

    is_mocked = getattr(subprocess.run, "__module__", "") != "subprocess"

    with _NVENC_LOCK:
        if not is_mocked and _NVENC_AVAILABLE is not None:
            return _NVENC_AVAILABLE

        ok = False
        try:
            res = subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-f", "lavfi", "-i", "color=c=black:s=64x64:d=0.04",
                    "-c:v", "h264_nvenc", "-f", "null", "-",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
            ok = (res.returncode == 0)
        except Exception:
            ok = False

        if is_mocked:
            return ok

        _NVENC_AVAILABLE = ok
        return _NVENC_AVAILABLE


def ffmpeg_video_encoder_args(preset: str = "fast", crf: str = "18") -> List[str]:
    """
    Returns FFmpeg H.264 encoder flags matching visual quality while using
    h264_nvenc automatically when available in Linux/Kaggle GPU containers.
    """
    if can_use_nvenc():
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(crf)]
    return ["-c:v", "libx264", "-preset", str(preset), "-crf", str(crf)]


def build_review_proxy_mp4(
    draft_mp4: Path,
    proxy_out: Path,
    aspect_ratio: str = "9:16",
    min_size_mb: float = 4.0,
) -> Path:
    """
    Builds a compact ~3-5 MB 540p crf=28 proxy MP4 for Multimodal Watch-and-Critique
    (staying comfortably below OpenRouter's 18 MB base64 ceiling) without modifying the
    full-resolution master used by caption burning and final export.
    """
    if not draft_mp4 or not draft_mp4.exists():
        return draft_mp4

    try:
        size_mb = draft_mp4.stat().st_size / (1024 * 1024)
    except OSError:
        return draft_mp4

    if size_mb <= min_size_mb:
        return draft_mp4

    ar = (aspect_ratio or "9:16").strip()
    if ar == "1:1":
        scale_vf = "scale=540:540:flags=bilinear"
    elif ar == "9:10":
        scale_vf = "scale=540:600:flags=bilinear"
    else:
        scale_vf = "scale=540:960:flags=bilinear"

    attempts = [ffmpeg_video_encoder_args(preset="ultrafast", crf="28")]
    if attempts[0][1] != "libx264":
        attempts.append(["-c:v", "libx264", "-preset", "ultrafast", "-crf", "28"])

    for v_args in attempts:
        try:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(draft_mp4),
                    "-vf", f"{scale_vf},fps=24",
                    *v_args,
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "96k", "-ar", "44100",
                    str(proxy_out),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=60,
                check=True,
            )
            if proxy_out.exists() and proxy_out.stat().st_size > 1024:
                return proxy_out
        except Exception:
            continue
    return draft_mp4


def run_sync_in_clean_loop(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """
    Runs a synchronous callable (such as Playwright sync_playwright) directly unless
    the current thread already has a running asyncio event loop (e.g. IPython /
    Kaggle / Jupyter notebooks), in which case it dispatches to a dedicated worker
    thread so sync Playwright API calls do not raise an asyncio loop error.
    """
    try:
        asyncio.get_running_loop()
        has_running_loop = True
    except RuntimeError:
        has_running_loop = False

    if not has_running_loop:
        return fn(*args, **kwargs)

    result_box: List[Any] = []
    error_box: List[BaseException] = []

    def _runner() -> None:
        try:
            result_box.append(fn(*args, **kwargs))
        except BaseException as exc:
            error_box.append(exc)

    worker = threading.Thread(target=_runner, daemon=True)
    worker.start()
    worker.join()
    if error_box:
        raise error_box[0]
    return result_box[0] if result_box else None
