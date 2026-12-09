"""
package_kaggle_bundle.py - Creates a lean ZIP bundle of all repo folders required
by Luffy, Zoro, and Sanji for private Kaggle Dataset upload across all 3 accounts.

Includes:
  - thousand_sunny/ (including assets/sfx, remotion/src, yolov8n-face.pt, excluding heavy cache/output)
  - clipper/        (campaign_adapter, llm_router, stream_monitor, anime_source, whop_auto, music modules, queue_manager)
  - caption_styles/ (tscaps templates + fonts/assets)
  - campaigns/      (Whop campaign JSON briefs)
  - music_library/  (fallback trending tracks)
  - fetch_telegram_anime.py, worker.py, yolov8n-face.pt, requirements.txt, package.json
  - Small fallback MP3s in input/*.mp3 (excluding large raw .mp4/.mkv episodes and VODs!)

Explicitly excludes `.venv/`, `node_modules/`, `__pycache__/`, `.git/`, `.env`,
sessions/tokens/cookies (mount those in a separate tiny Secrets Dataset!),
and temporary/output video files.
"""

import argparse
import zipfile
from pathlib import Path
from typing import List, Tuple

PROJECT_ROOT = Path(__file__).absolute().parent.parent

REQUIRED_DIRS = (
    "thousand_sunny",
    "clipper",
    "caption_styles",
    "campaigns",
    "music_library",
)

REQUIRED_ROOT_FILES = (
    "fetch_telegram_anime.py",
    "worker.py",
    "requirements.txt",
    "package.json",
    "yolov8n-face.pt",
)

SKIP_DIR_PARTS = {
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".git",
    "cache",
    "temp",
    "output",
    "test_output",
    "raw_footage",
    "generated",
    "build",
    "dist",
    ".pytest_cache",
}

SKIP_SUFFIXES = {
    ".pyc", ".pyo", ".log", ".tmp", ".session", ".session-journal",
    ".mp4", ".mkv", ".mov", ".avi", ".webm",
}


def collect_bundle_files(root: Path = PROJECT_ROOT) -> List[Tuple[Path, str]]:
    """Collects (absolute_path, archive_relative_posix_path) entries cleanly."""
    collected: List[Tuple[Path, str]] = []
    seen = set()

    def _add(p: Path):
        if not p.is_file():
            return
        rel = p.relative_to(root)
        if any(part in SKIP_DIR_PARTS for part in rel.parts):
            return
        if p.suffix.lower() in SKIP_SUFFIXES or p.name == ".env":
            return
        posix = rel.as_posix()
        if posix not in seen:
            seen.add(posix)
            collected.append((p, posix))

    for d_name in REQUIRED_DIRS:
        d_path = root / d_name
        if d_path.exists():
            for child in sorted(d_path.rglob("*")):
                _add(child)

    for f_name in REQUIRED_ROOT_FILES:
        f_path = root / f_name
        if f_path.exists():
            _add(f_path)

    # Keep small fallback soundtrack MP3s/WAVs in input/ while skipping large source videos
    input_dir = root / "input"
    if input_dir.exists():
        for aud in sorted(input_dir.iterdir()):
            if aud.is_file() and aud.suffix.lower() in {".mp3", ".wav"}:
                _add(aud)

    return collected


def build_bundle(output_zip: Path, dry_run: bool = False, root: Path = PROJECT_ROOT) -> Path:
    entries = collect_bundle_files(root=root)
    total_bytes = sum(p.stat().st_size for p, _ in entries)
    if dry_run:
        print(f"[DRY RUN] {len(entries)} files ({total_bytes / (1024*1024):.2f} MB uncompressed) -> {output_zip}")
        return output_zip

    output_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for src_p, arcname in entries:
            zf.write(src_p, arcname=arcname)

    zip_mb = output_zip.stat().st_size / (1024 * 1024)
    print(f"[BUNDLE] Wrote {len(entries)} files -> {output_zip} ({zip_mb:.2f} MB compressed)")
    return output_zip


def main():
    parser = argparse.ArgumentParser(description="Package Thousand Sunny 3-Crew codebase for Kaggle Private Dataset")
    parser.add_argument("--out", type=str, default=str(PROJECT_ROOT / "temp" / "thousand_sunny_kaggle_bundle.zip"), help="Output zip path")
    parser.add_argument("--dry-run", action="store_true", help="Inspect file count and size without writing archive")
    args = parser.parse_args()
    build_bundle(Path(args.out), dry_run=args.dry_run)


if __name__ == "__main__":
    main()
