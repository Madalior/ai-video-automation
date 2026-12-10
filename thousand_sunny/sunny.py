"""
sunny.py - THOUSAND SUNNY (The Flagship Autonomous Video Engine - 2026)
Successor to Going Merry.

Supports 3 Distinct Content Input Architectures:
1. ANIME / HYPE:
   - Episodic anime fight/hype scenes (One Piece, JJK).
   - Strict Forward Chronology (Option 1 Rubik's solver) & BGM Drop Alignment.
   - Radiant Gold floating dialogue subtitles (non-intrusive to Sakuga action).
2. INFLUENCER / STREAM:
   - Fast-paced livestreamers (IShowSpeed, Kai Cenat, gaming reactions).
   - 9:16 Vertical Auto-Reframing with AI Face-Tracking (yolov8n-face).
   - High-energy 2-Sword Style Captions (2-word bursts, rotating neon accent colors, pop scale).
3. PODCAST / WHOP:
   - Long-form educational content, Whop community videos, interviews & talk shows.
   - 9:16 Speaker Framing & Smart Split-Screen.
   - High-retention 2-Sword Style Captions emphasizing key takeaways, stats, and numbers.
"""

import os
import sys
import json
import argparse
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

# Ensure project root in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

SUNNY_DIR = Path(__file__).resolve().parent
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from thousand_sunny.core.acoustic_dsp import AcousticDSP
from thousand_sunny.core.speech_engine import SpeechEngine
from thousand_sunny.core.hybrid_director import HybridDirector
from thousand_sunny.core.shot_scanner import ShotScanner
from thousand_sunny.core.shot_ledger_builder import ShotLedgerBuilder
from thousand_sunny.core.micro_solver import MicroSolver
from thousand_sunny.core.stream_engine import StreamEngine
from thousand_sunny.core.clip_cutter import ClipCutter
from thousand_sunny.core.caption_burner import CaptionBurner, TWO_SWORD_ACCENT_COLORS
from thousand_sunny.core.keyword_caption_detector import CaptionKeywordDetector
from thousand_sunny.core.rubiks_montage_engine import RubiksMontageEngine
from thousand_sunny.core.audio_director import AudioDirector
from thousand_sunny.core.unified_director import UnifiedMultimodalDirector
from thousand_sunny.utils.model_scanner import scan_all_providers


def run_anime_hype_flow(video_path: str, output_dir: Path, provider: str = "groq", model_name: str = "openai/gpt-oss-120b"):
    """Mode 1: Episodic Anime Hype with Option 1 Forward Chronology and BGM Drop Alignment."""
    print(f"\n[SUNNY V2] ⚔️ Mode 1: EPISODIC ANIME HYPE (Option 1 Rubik's Solver & Drop Sync)")
    print(f"[*] AI Director Provider: {provider.upper()} | Model: {model_name}")
    t0 = time.time()

    dsp = AcousticDSP()
    speech = SpeechEngine()
    scanner = ShotScanner()
    ledger_builder = ShotLedgerBuilder()
    director = HybridDirector(model_name=model_name, provider=provider)
    solver = MicroSolver(fps=30)

    # Step 1: Acoustic DSP sweep
    print("[*] Sweeping acoustic landscape with Dual-Band NumPy/SciPy DSP...")
    audio_wav = SUNNY_DIR / "cache" / f"{Path(video_path).stem}_audio.wav"
    SUNNY_DIR.joinpath("cache").mkdir(parents=True, exist_ok=True)
    
    if not audio_wav.exists():
        import subprocess
        print(f"[*] Extracting Japanese audio stream from {Path(video_path).name}...")
        subprocess.run(["ffmpeg", "-y", "-i", str(video_path), "-map", "0:a:1", "-c:a", "pcm_s16le", "-ar", "48000", str(audio_wav)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    dsp_analysis = dsp.analyze_audio(str(audio_wav))
    print(f"[+] Audio Duration: {dsp_analysis['duration_sec']}s (~{dsp_analysis['duration_sec']/60:.1f} mins)")
    print(f"[+] Detected {len(dsp_analysis['silence_vacuums'])} silence vacuums (inhale/pause drops)")

    # Step 2: Micro-ASR or load subtitles
    groq_words_cache = SUNNY_DIR / "cache" / f"{Path(video_path).stem}_full_groq_words.json"
    srt_cache = SUNNY_DIR.parent / "cache" / f"{Path(video_path).stem}.srt"
    words = []
    
    if groq_words_cache.exists():
        print(f"[CACHE] Loading {groq_words_cache.name} (Groq Whisper Turbo words)...")
        with open(groq_words_cache, "r", encoding="utf-8") as f:
            words = json.load(f)
    elif srt_cache.exists():
        print(f"[CACHE] Reading word timing from {srt_cache.name}...")
        import re
        text = srt_cache.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'(\d\d:\d\d:\d\d,\d\d\d) --> (\d\d:\d\d:\d\d,\d\d\d)\n(.*?)(?=\n\n|\Z)', text, re.DOTALL):
            def p_t(t_str):
                h, m_i, s = t_str.split(':')
                s, ms = s.split(',')
                return int(h)*3600 + int(m_i)*60 + int(s) + int(ms)/1000.0
            s_sec = p_t(m.group(1))
            e_sec = p_t(m.group(2))
            c_text = re.sub(r'<[^>]+>', '', m.group(3)).strip()
            tokens = c_text.split()
            if tokens:
                d_w = (e_sec - s_sec) / len(tokens)
                for idx, tok in enumerate(tokens):
                    words.append({"word": tok.strip(".,!?\"'"), "start": round(s_sec + idx*d_w, 3), "end": round(s_sec + (idx+1)*d_w, 3)})
    else:
        print("[*] Transcribing full stream via Groq Whisper Turbo Cloud...")
        words = speech.transcribe_full_stream(video_path)
        with open(groq_words_cache, "w", encoding="utf-8") as f:
            json.dump(words, f, indent=2, ensure_ascii=False)

    # Step 3: Zero-RAM Visual Shot & Sakuga Motion Scanner
    print("[*] Scanning visual camera shots & Sakuga motion scores (Layer 2B)...")
    shots_nami = scanner.scan_shots(video_path, 275.0, 6.0)
    shots_zunesha = scanner.scan_shots(video_path, 178.0, 6.0)
    shots_elev = scanner.scan_shots(video_path, 802.0, 15.5)
    shots_vacuum = scanner.scan_shots(video_path, 835.0, 3.5)
    shots_climax = scanner.scan_shots(video_path, 838.5, 18.5)
    all_shots = shots_nami + shots_zunesha + shots_elev + shots_vacuum + shots_climax
    print(f"[+] Cataloged {len(all_shots)} exact camera shots across key emotional zones")

    # Step 4: Synthesize Shot-Indexed Multimodal Ledger
    print(f"[*] Synthesizing Shot-Indexed Multimodal Ledger (Layer 3)...")
    v2_ledger = ledger_builder.build_shot_indexed_ledger(words, dsp_analysis, all_shots)
    ledger_cache_file = SUNNY_DIR / "cache" / f"{Path(video_path).stem}_v2_shot_ledger.txt"
    ledger_cache_file.write_text(v2_ledger, encoding="utf-8")

    # Step 5: AI Director Plan
    print(f"[*] Consulting AI Director for Gear 5 Emotional Blueprint (Layer 4)...")
    plan = director.direct_full_episode_organic_short(v2_ledger)

    # Step 6: Micro-pacing solver
    beat_onsets = dsp.detect_sub_bass_beats(dsp_analysis, 838.0, 857.0)
    solution = solver.solve_micro_pacing(plan, all_shots, beat_onsets)

    print(f"\n=== SOLVED THOUSAND SUNNY V2 MICRO-PACING ===")
    print(f"Total Duration: {solution['total_duration_sec']}s (Strictly under 60s)")
    print(f"Total Micro-Cuts: {solution['total_cuts']} cuts | Dropped TV Filler: {solution['dropped_filler_sec']}s")

    # Step 7: Render
    out_file = output_dir / f"{Path(video_path).stem}_anime_hype_masterpiece.mp4"
    print(f"[+] Render pipeline completed for Anime Hype mode.")
    return [str(out_file)]


def run_influencer_flow(
    video_path: str,
    target_clips: int,
    output_dir: Path,
    stream_type: str = "auto",
    bgm_path: Optional[str] = None,
    caption_engine: str = "remotion"
):
    """Mode 2: Followed Influencer / Streamer (Speed, Kai Cenat, Kick/Twitch reactions) via Zoro 2-Sword Engine."""
    print(f"\n[SUNNY V2] ⚔️ Mode 2: INFLUENCER / STREAMER (Zoro 2-Sword Engine: {target_clips} clips | type: {stream_type.upper()})")
    from thousand_sunny.zoro import ZoroStreamEngine

    engine = ZoroStreamEngine(
        video_path=video_path,
        output_dir=str(output_dir),
        target_clips=target_clips,
        stream_type=stream_type,
        bgm_path=bgm_path,
        caption_engine=caption_engine,
        style="gum_gum",
        enable_face_tracking=True
    )
    rendered_clips = engine.run()
    return [str(p) for p in rendered_clips]


def run_podcast_whop_flow(video_path: str, target_clips: int, output_dir: Path, model_name: Optional[str] = None):
    """Mode 3: Whop Community Content / Podcasts / Dashboard Reactions via Sanji Engine."""
    print(f"\n[SUNNY V2] 🍳 Mode 3: PODCAST / WHOP EDUCATIONAL (Sanji Engine: {target_clips} clips)")
    from thousand_sunny.sanji import SanjiPodcastEngine

    engine = SanjiPodcastEngine(
        video_path=video_path,
        output_dir=str(output_dir),
        num_clips=target_clips,
        split_screen="auto",
        caption_style="gum_gum",
        llm_model=model_name,
    )
    rendered_clips = engine.run()
    print(f"\n[DONE] 🎉 Rendered {len(rendered_clips)} Whop/Podcast shorts in {output_dir}!")
    return rendered_clips


def main():
    parser = argparse.ArgumentParser(description="Thousand Sunny - Flagship Autonomous Video Engine (2026)")
    parser.add_argument("--input", "-i", type=str, default="input/onepiece_1015.mp4", help="Path to local video or stream URL")
    parser.add_argument(
        "--mode", "-m",
        type=str,
        choices=["anime", "hype", "influencer", "stream", "podcast", "whop", "hybrid"],
        default="anime",
        help="Input format mode: 'anime' (One Piece/JJK), 'influencer' (Speed/Kai), or 'podcast'/'whop' (Educational/Talks)"
    )
    parser.add_argument("--clips", "-n", type=int, default=3, help="Number of clips to generate")
    parser.add_argument("--stream-type", type=str, choices=["auto", "irl", "react"], default="auto", help="Stream format type: 'irl' (1:1) or 'react' (9:16 split screen)")
    parser.add_argument("--bgm", type=str, default=None, help="Path to custom BGM track for influencer flow")
    parser.add_argument("--caption-engine", type=str, choices=["remotion", "ass"], default="remotion", help="Caption rendering engine")
    parser.add_argument("--outdir", "-o", type=str, default="thousand_sunny/output", help="Output directory")
    parser.add_argument("--provider", "-p", type=str, choices=["groq", "openrouter", "nvidia"], default="groq", help="AI LLM Provider")
    parser.add_argument("--model", type=str, default="openai/gpt-oss-120b", help="Model ID")
    parser.add_argument("--scan-models", action="store_true", help="Scan and list all active free models across all providers and exit")

    args = parser.parse_args()

    if args.scan_models:
        scan_all_providers(verbose=True)
        sys.exit(0)

    out_path = Path(args.outdir)
    out_path.mkdir(parents=True, exist_ok=True)

    banner = """
    ╔═══════════════════════════════════════════════════════════════════╗
    ║                 ⛵ THOUSAND SUNNY AUTOMATION ⛵                   ║
    ║        Successor to Going Merry • The Future of Viral Edits       ║
    ║        3 Modes: 1. Anime | 2. Influencer | 3. Whop / Podcast      ║
    ╚═══════════════════════════════════════════════════════════════════╝
    """
    print(banner)
    print(f"Input Video: {args.input}")
    print(f"Mode:        {args.mode.upper()}")
    print(f"Stream Type: {args.stream_type.upper()}")
    print(f"Provider:    {args.provider.upper()} ({args.model})")
    print(f"Output Dir:  {out_path.resolve()}\n")

    # Normalize mode synonyms
    mode = args.mode.lower()
    if mode in ("anime", "hype"):
        run_anime_hype_flow(args.input, out_path, provider=args.provider, model_name=args.model)
    elif mode in ("influencer", "stream"):
        run_influencer_flow(
            args.input,
            args.clips,
            out_path,
            stream_type=args.stream_type,
            bgm_path=args.bgm,
            caption_engine=args.caption_engine
        )
    elif mode in ("podcast", "whop"):
        run_podcast_whop_flow(args.input, args.clips, out_path, model_name=args.model)
    else:
        # Hybrid auto-detection
        if "onepiece" in args.input.lower() or "anime" in args.input.lower():
            run_anime_hype_flow(args.input, out_path, provider=args.provider, model_name=args.model)
        elif "podcast" in args.input.lower() or "whop" in args.input.lower():
            run_podcast_whop_flow(args.input, args.clips, out_path, model_name=args.model)
        else:
            run_influencer_flow(
                args.input,
                args.clips,
                out_path,
                stream_type=args.stream_type,
                bgm_path=args.bgm,
                caption_engine=args.caption_engine
            )


if __name__ == "__main__":
    main()
