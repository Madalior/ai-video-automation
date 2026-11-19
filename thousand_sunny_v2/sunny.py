"""
sunny.py - THOUSAND SUNNY V2 (The Flagship Autonomous Anime & Phonk Engine)
Implements THE THOUSAND SUNNY V2 BIBLE: Engineering 100% Human Emotion in Autonomous Edits
1. Zero-RAM Visual (scdet + YDIF) & Dual-Band Acoustic Extraction (Butterworth SOS 20-120Hz & 300-3500Hz)
2. Shot-Indexed Multimodal Ledger & AMV Director Prompt (gpt-oss-120b)
3. Two-Mode Audio Engine (htdemucs stem separation, Reverse Anchor Alignment: Phonk Start = S_drop - T_vacuum_end)
4. Deterministic Beat-Snap & Non-linear Velocity Solver (Fast Whoosh 2.4x -> Slow-Mo 0.4x on impact frame)
5. Psychoacoustic Audio Mastering & Remotion Dynamic Stage Choreography (EmotionalStageWrapper, 1:1 -> 3:4 Shatter)
"""

import os
import sys
import json
import argparse
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

SUNNY_V2_DIR = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')

from thousand_sunny_v2.core.acoustic_dsp import AcousticDSP, analyze_dual_band_audio
from thousand_sunny_v2.core.speech_engine import SpeechEngine
from thousand_sunny_v2.core.hybrid_director import HybridDirector
from thousand_sunny_v2.core.shot_scanner import ShotScanner, extract_visual_shots_and_motion
from thousand_sunny_v2.core.shot_ledger_builder import ShotLedgerBuilder
from thousand_sunny_v2.core.micro_solver import MicroSolver, build_act3_velocity_montage
from thousand_sunny_v2.core.audio_engine import AudioEngine
from thousand_sunny_v2.core.psychoacoustic_masterer import PsychoacousticMasterer
from thousand_sunny_v2.core.v2_orchestrator import V2HypeOrchestrator
from thousand_sunny_v2.core.stream_engine import StreamEngine
from thousand_sunny_v2.core.clip_cutter import ClipCutter
from thousand_sunny_v2.core.caption_burner import CaptionBurner
from thousand_sunny_v2.utils.model_scanner import scan_all_providers


def run_anime_hype_flow(
    video_path: str,
    output_dir: Path,
    provider: str = "groq",
    model_name: str = "openai/gpt-oss-120b",
    audio_mode: str = "native",
    phonk_path: Optional[str] = None
) -> List[str]:
    """
    Executes the Complete 5-Module Thousand Sunny V2 Pipeline.
    """
    print(f"\n==================================================================")
    print(f"⛵ THOUSAND SUNNY V2: 100% HUMAN EMOTIONAL ANIME MONTAGE ENGINE ⛵")
    print(f"==================================================================")
    print(f"[*] Input Video:      {video_path}")
    print(f"[*] AI Director:      {provider.upper()} ({model_name})")
    print(f"[*] Audio Engine:     {audio_mode.upper()} MODE" + (f" ({phonk_path})" if phonk_path else ""))
    t0 = time.time()

    dsp = AcousticDSP()
    speech = SpeechEngine()
    scanner = ShotScanner(cache_dir=str(SUNNY_V2_DIR / "cache"))
    ledger_builder = ShotLedgerBuilder()
    director = HybridDirector(model_name=model_name, provider=provider)
    solver = MicroSolver(fps=30)
    audio_engine = AudioEngine(cache_dir=SUNNY_V2_DIR / "cache")
    masterer = PsychoacousticMasterer()

    # -------------------------------------------------------------
    # MODULE 1: Dual-Band Acoustic DSP & Silence Vacuum Extraction
    # -------------------------------------------------------------
    print("\n[MODULE 1] 🎧 Dual-Band Acoustic Extraction (Butterworth 20-120Hz & 300-3500Hz)...")
    audio_wav = SUNNY_V2_DIR / "cache" / f"{Path(video_path).stem}_audio.wav"
    SUNNY_V2_DIR.joinpath("cache").mkdir(parents=True, exist_ok=True)

    if not audio_wav.exists():
        import subprocess
        print(f"[*] Extracting Japanese audio stream from {Path(video_path).name}...")
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(video_path), "-map", "0:a:1", "-c:a", "pcm_s16le", "-ar", "48000", str(audio_wav)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

    dsp_analysis = dsp.analyze_audio(str(audio_wav))
    print(f"[+] Audio Duration: {dsp_analysis['duration_sec']}s (~{dsp_analysis['duration_sec']/60:.1f} mins)")
    print(f"[+] Detected {len(dsp_analysis['silence_vacuums'])} sacred silence vacuums (< -42 dB)")
    print(f"[+] Detected {len(dsp_analysis['bass_onset_secs'])} sub-bass drum transients")

    # Word-level timestamps (Groq Whisper Turbo Cache)
    groq_words_cache = SUNNY_V2_DIR / "cache" / f"{Path(video_path).stem}_full_groq_words.json"
    parent_cache = PROJECT_ROOT / "cache" / f"{Path(video_path).stem}.srt"
    words = []

    if groq_words_cache.exists():
        print(f"[CACHE] Loading cached Whisper word tokens from {groq_words_cache.name}...")
        with open(groq_words_cache, "r", encoding="utf-8") as f:
            words = json.load(f)
    elif parent_cache.exists():
        print(f"[CACHE] Reading subtitle word timings from {parent_cache.name}...")
        import re
        text = parent_cache.read_text(encoding="utf-8", errors="ignore")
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
        print("[*] Transcribing audio via Groq Whisper Turbo Cloud...")
        words = speech.transcribe_full_stream(video_path)
        with open(groq_words_cache, "w", encoding="utf-8") as f:
            json.dump(words, f, indent=2, ensure_ascii=False)

    # -------------------------------------------------------------
    # MODULE 1.1: Zero-RAM Visual Shot & Sakuga Motion Scanner
    # -------------------------------------------------------------
    print("\n[MODULE 1.1] 🎥 Zero-RAM Visual Shot & Sakuga Motion Scanner (FFmpeg scdet + signalstats YDIF)...")
    shots_nami = scanner.scan_shots(video_path, 275.0, 7.0)
    shots_zunesha = scanner.scan_shots(video_path, 178.0, 6.0)
    shots_elev = scanner.scan_shots(video_path, 809.0, 17.5)
    shots_climax = scanner.scan_shots(video_path, 826.0, 23.0)
    all_shots = shots_nami + shots_zunesha + shots_elev + shots_climax
    print(f"[+] Cataloged {len(all_shots)} exact camera shots with internal impact frames (peak_motion_sec)")

    # -------------------------------------------------------------
    # MODULE 2: Shot-Indexed Multimodal Ledger & Director Prompt
    # -------------------------------------------------------------
    print("\n[MODULE 2] 📜 Synthesizing Shot-Indexed Multimodal Ledger & Consulting AI Director...")
    v2_ledger = ledger_builder.build_shot_indexed_ledger(words, dsp_analysis, all_shots)
    ledger_cache_file = SUNNY_V2_DIR / "cache" / f"{Path(video_path).stem}_v2_shot_ledger.txt"
    ledger_cache_file.write_text(v2_ledger, encoding="utf-8")
    print(f"[+] Saved Shot-Indexed Ledger to {ledger_cache_file.name}")

    plan = director.direct_full_episode_organic_short(v2_ledger)
    print(f"[+] Director 3-Act Blueprint: {plan.get('title', 'V2 Masterpiece')}")
    print(f"    • Music Vibe: {plan.get('music_vibe', 'native_ost_master')}")
    print(f"    • Target Duration: {plan.get('total_duration_sec', 54.0)}s")

    # -------------------------------------------------------------
    # MODULE 3: Two-Mode Audio Engine (Native OST vs Phonk Drop)
    # -------------------------------------------------------------
    print(f"\n[MODULE 3] 🎵 Two-Mode Audio Engine ({audio_mode.upper()})...")
    phonk_meta = None
    t_vacuum_end = float(plan.get("vacuum_end_sec", 826.00))

    actual_phonk = phonk_path
    if actual_phonk and not Path(actual_phonk).exists():
        fallback_track = Path("input/phonk_track.mp3")
        if fallback_track.exists():
            print(f"[*] Path '{actual_phonk}' not found directly, using '{fallback_track}'...")
            actual_phonk = str(fallback_track)

    if audio_mode.lower() == "phonk" and actual_phonk and Path(actual_phonk).exists():
        phonk_meta = audio_engine.analyze_phonk_track(actual_phonk)
        s_drop = phonk_meta["s_drop"]
        trim_start = audio_engine.compute_reverse_anchor(s_drop, t_vacuum_end)
        print(f"[+] Reverse Anchor Alignment: Phonk Trim Start = {s_drop:.2f}s - {t_vacuum_end:.2f}s = {trim_start:.2f}s")
        tier1_downbeats = phonk_meta.get("downbeats_sec", [])
        tier2_subbeats = phonk_meta.get("sub_beats_sec", [])
    else:
        # Mode A: Native Anime OST Mode (Drums of Liberation Sub-Bass Grid)
        print("[+] Native OST Mode: Sub-Bass Onset Detection for Drums of Liberation...")
        tier1_downbeats = dsp.detect_sub_bass_beats(dsp_analysis, 826.0, 848.2)
        tier2_subbeats = [b + 0.22 for b in tier1_downbeats]

    # -------------------------------------------------------------
    # MODULE 4: Deterministic Beat-Snap & Non-Linear Velocity Solver
    # -------------------------------------------------------------
    print("\n[MODULE 4] ⚡ Deterministic Beat-Snap & Non-linear Velocity Solver (Layer 5)...")
    solution = solver.solve_micro_pacing(plan, all_shots, tier1_downbeats, tier2_subbeats)

    print(f"[+] Micro-Pacing Solved:")
    print(f"    • Total Duration: {solution['total_duration_sec']}s (Strictly under 60s)")
    print(f"    • Dropped Static Filler: {solution['dropped_filler_sec']}s")
    print(f"    • Total Micro-Cuts: {solution['total_cuts']}")
    print(f"    • Velocity Cuts Calculated: {len(solution.get('velocity_cuts', []))}")
    for k, v in solution['acts_summary'].items():
        print(f"      - {k}: {v}s")

    # -------------------------------------------------------------
    # MODULE 5: Psychoacoustic Mastering & Dynamic Stage Remotion
    # -------------------------------------------------------------
    print("\n[MODULE 5] 🎭 Psychoacoustic Audio Mastering & Dynamic Stage Choreography...")
    proj_id = f"sunny_v2_gear5_{Path(video_path).stem}_{int(solution['total_duration_sec'])}"
    orchestrator = V2HypeOrchestrator(video_path, fps=30, project_id=proj_id)

    # Master audio track with 5-part psychoacoustic chain
    mastered_audio = SUNNY_V2_DIR / "cache" / f"{proj_id}_mastered_audio.m4a"
    reverb_st = float(solution['acts_summary']['act1_nami_dur']) - 1.4
    reverb_end = float(solution['acts_summary']['act1_nami_dur']) + 0.3
    drop_time = float(solution['acts_summary']['act1_nami_dur']) + float(solution['acts_summary']['act1_zunesha_dur']) + float(solution['acts_summary']['act2_elevation_dur'])

    try:
        masterer.master_audio(
            vocals_wav=str(audio_wav),
            music_wav=str(audio_wav),
            out_master_path=str(mastered_audio),
            reverb_start_sec=reverb_st,
            reverb_end_sec=reverb_end,
            vacuum_end_sec=drop_time,
            total_duration_sec=solution["total_duration_sec"]
        )
    except Exception as e:
        print(f"[!] Audio mastering warning: {e}. Continuing with standard audio stem...")

    # Build Remotion Storyboard Manifest
    vacuum_st = drop_time - 2.5
    manifest = orchestrator.build_v2_manifest(
        micro_segments=solution["micro_segments"],
        words=words,
        audio_wav=str(audio_wav),
        vacuum_start_sec=vacuum_st,
        drop_sec=drop_time,
        phonk_path=actual_phonk
    )

    out_file = output_dir / f"{Path(video_path).stem}_gear5_v2_bible_masterpiece.mp4"
    print(f"\n[*] Rendering Dynamic Stage Master Short to {out_file.name} (~{manifest['totalDurationInFrames']/30:.1f}s)...")
    orchestrator.render_short(str(out_file))

    print(f"\n==================================================================")
    print(f"🎉 MASTERPIECE RENDERED: {out_file}")
    print(f"⏱️ Total Execution Time: {time.time() - t0:.1f}s")
    print(f"==================================================================\n")
    return [str(out_file)]


def run_stream_flow(video_path: str, target_clips: int, output_dir: Path):
    """Executes the Two-Pass Hierarchical Pipeline for 3+ Hour Streams (Speed/Kai)."""
    print(f"\n[SUNNY V2] 🎙️ Mode: LIVE STREAM / TALK / GAMING ({target_clips} clips)")
    stream_engine = StreamEngine(cache_dir=str(SUNNY_V2_DIR / "cache"))
    clips = stream_engine.process_long_stream(video_path, target_clips=target_clips)

    cutter = ClipCutter()
    burner = CaptionBurner()
    speech = SpeechEngine()

    rendered_clips = []
    for idx, c in enumerate(clips, 1):
        raw_clip_name = f"clip_{idx:02d}_{int(c['start_sec'])}_{int(c['end_sec'])}.mp4"
        raw_clip_path = SUNNY_V2_DIR / "cache" / raw_clip_name

        print(f"\n[*] Slicing Clip {idx}/{len(clips)}: {c['start_sec']}s - {c['end_sec']}s...")
        cutter.cut_clip(video_path, str(raw_clip_path), c["start_sec"], c["end_sec"])

        print(f"[*] Generating animated captions via Groq Whisper Turbo for Clip {idx}...")
        clip_words = speech.transcribe_window(str(raw_clip_path), 0.0, c["duration_sec"])

        final_clip_name = f"{Path(video_path).stem}_sunny_v2_stream_{idx:02d}.mp4"
        final_clip_path = output_dir / final_clip_name

        print(f"[*] Burning dynamic karaoke captions to {final_clip_name}...")
        burner.burn_captions(str(raw_clip_path), clip_words, str(final_clip_path), title=c["title"])
        rendered_clips.append(str(final_clip_path))

    print(f"\n[DONE] 🚀 Thousand Sunny V2 rendered {len(rendered_clips)} viral shorts in {output_dir}!")
    return rendered_clips


def main():
    parser = argparse.ArgumentParser(description="Thousand Sunny V2 - Flagship Autonomous Anime & Phonk Engine")
    parser.add_argument("--input", "-i", type=str, default="input/onepiece_1071.mkv", help="Path to local video or stream URL")
    parser.add_argument("--mode", "-m", type=str, choices=["hype", "stream", "hybrid"], default="hype", help="Clipping mode: 'hype' or 'stream'")
    parser.add_argument("--audio-mode", type=str, choices=["native", "phonk"], default="native", help="Audio mode: 'native' (anime OST bed) or 'phonk'")
    parser.add_argument("--phonk-track", type=str, default=None, help="Path to external Phonk track (for --audio-mode phonk)")
    parser.add_argument("--clips", "-n", type=int, default=3, help="Number of clips to generate")
    parser.add_argument("--outdir", "-o", type=str, default="thousand_sunny_v2/output", help="Output directory")
    parser.add_argument("--provider", "-p", type=str, choices=["groq", "openrouter", "nvidia"], default="groq", help="AI LLM Provider")
    parser.add_argument("--model", type=str, default="openai/gpt-oss-120b", help="Model ID")
    parser.add_argument("--scan-models", action="store_true", help="Scan and list active free models")

    args = parser.parse_args()

    if args.scan_models:
        scan_all_providers(verbose=True)
        sys.exit(0)

    out_path = Path(args.outdir)
    out_path.mkdir(parents=True, exist_ok=True)

    banner = """
    ╔═══════════════════════════════════════════════════════════════════╗
    ║                ⛵ THOUSAND SUNNY V2 BIBLE ENGINE ⛵               ║
    ║      Engineering 100% Human Emotion in Autonomous Anime Edits     ║
    ╚═══════════════════════════════════════════════════════════════════╝
    """
    print(banner)

    if args.mode == "hype":
        run_anime_hype_flow(
            args.input,
            out_path,
            provider=args.provider,
            model_name=args.model,
            audio_mode=args.audio_mode,
            phonk_path=args.phonk_track
        )
    elif args.mode == "stream":
        run_stream_flow(args.input, args.clips, out_path)
    else:
        if "onepiece" in args.input.lower() or "anime" in args.input.lower():
            run_anime_hype_flow(
                args.input,
                out_path,
                provider=args.provider,
                model_name=args.model,
                audio_mode=args.audio_mode,
                phonk_path=args.phonk_track
            )
        else:
            run_stream_flow(args.input, args.clips, out_path)


if __name__ == "__main__":
    main()
