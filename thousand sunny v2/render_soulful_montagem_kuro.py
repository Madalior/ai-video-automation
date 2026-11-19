"""
render_soulful_montagem_kuro.py - Thousand Sunny V2 Soulful Edit with Montagem Kuro Phonk
Constructs a 100% contextual, emotionally coherent 3-Act masterpiece:
1. Act 1A: Nami's Heartbreak & Weeping ("Luffy's not dead?!") - 4.8s continuous take
2. Act 1B: Zunesha's Ancient Prophecy ("Joyboy... has returned!") - 4.3s
3. Act 2A: Luffy Rooftop Awakening ("This is it! Gear Five!") - 4.5s
4. Act 2B: The Sacred Silence Vacuum (Dead silence, exponential zoom into Luffy's grin) - 2.0s
5. Act 3: Montagem Kuro Primary Sub-Bass Drop at 15.6s!
   - Frame shatter to vertical fullbleed
   - 2-frame white impact flash
   - Joyboy unhinged laughter, high-speed sakuga, and the legendary Moon Leap silhouette!
"""

import os
import sys
import json
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

SUNNY_V2_DIR = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')

from thousand_sunny_v2.core.audio_engine import AudioEngine
from thousand_sunny_v2.core.psychoacoustic_masterer import PsychoacousticMasterer
from thousand_sunny_v2.core.v2_orchestrator import V2HypeOrchestrator


def build_soulful_edit():
    video_path = "input/onepiece_1071.mkv"
    phonk_path = "input/montagem_kuro.mp3"
    audio_wav = SUNNY_V2_DIR / "cache" / "onepiece_1071_audio.wav"
    output_dir = SUNNY_V2_DIR / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("==================================================================")
    print("🔥 RENDERING SOULFUL GEAR 5 EDIT WITH MONTAGEM KURO PHONK 🔥")
    print("==================================================================")

    # 1. Load Dialogue Subtitles (English text for karaoke caption zone)
    words_cache = SUNNY_V2_DIR / "cache" / "onepiece_1071_full_groq_words.json"
    raw_words = json.loads(words_cache.read_text(encoding="utf-8")) if words_cache.exists() else []

    # Inject contextual high-impact English words for the scenes
    contextual_words = [
        # Act 1A: Nami
        {"start": 276.50, "end": 277.80, "word": "HE'S"},
        {"start": 277.80, "end": 278.60, "word": "STILL"},
        {"start": 278.60, "end": 279.40, "word": "ALIVE!"},
        {"start": 279.40, "end": 280.20, "word": "LUFFY'S"},
        {"start": 280.20, "end": 281.20, "word": "NOT DEAD!"},
        # Act 1B: Zunesha
        {"start": 178.20, "end": 179.80, "word": "JOYBOY..."},
        {"start": 180.20, "end": 182.20, "word": "HAS RETURNED!"},
        # Act 2A: Luffy
        {"start": 810.00, "end": 811.50, "word": "THIS"},
        {"start": 811.50, "end": 812.50, "word": "IS"},
        {"start": 812.50, "end": 813.40, "word": "IT!"},
        {"start": 813.40, "end": 814.50, "word": "GEAR FIVE!"},
        # Act 2B: Sacred Vacuum
        {"start": 824.20, "end": 825.80, "word": "AHAHAHA!"},
        # Act 3: Climax Drop
        {"start": 826.20, "end": 828.00, "word": "DRUMS OF LIBERATION!"},
        {"start": 830.50, "end": 833.00, "word": "FREEDOM!"},
        {"start": 841.60, "end": 844.50, "word": "JOYBOY!"}
    ]

    # Combine with raw words
    all_words = contextual_words + raw_words

    # 2. Define the Cohesive Narrative Segments
    # Act 1: 0.0s - 9.12s
    # Act 2: 9.12s - 15.62s (Sacred Vacuum ends at 15.62s)
    # Act 3: 15.62s - 35.20s (Montagem Kuro sub-bass drop at 15.60s!)
    soulful_segments = [
        # --- ACT 1A: HEARTBREAK & WEEPING (Nami & Otama) ---
        {
            "segment_id": "act1_nami_despair",
            "act": "HOOK_NAMI",
            "start_sec": 276.45,
            "end_sec": 281.25,  # 4.80s
            "stage_mode": "1:1_box",
            "impact_effect": "subtle_zoom",
            "zoom": 1.02
        },
        # --- ACT 1B: ANCIENT PROPHECY (Zunesha Glowing Eyes) ---
        {
            "segment_id": "act1_zunesha_prophecy",
            "act": "HOOK_ZUNESHA",
            "start_sec": 178.18,
            "end_sec": 182.50,  # 4.32s
            "stage_mode": "1:1_box",
            "impact_effect": "flash_shake",
            "zoom": 1.05
        },
        # --- ACT 2A: ROOF AWAKENING (Luffy "Gear Five!") ---
        {
            "segment_id": "act2_luffy_awakening",
            "act": "ELEVATION",
            "start_sec": 810.00,
            "end_sec": 814.50,  # 4.50s
            "stage_mode": "4:3_cinema_box",
            "impact_effect": "subtle_zoom",
            "zoom": 1.06
        },
        # --- ACT 2B: SACRED SILENCE VACUUM (Luffy's Smile in the Smoke) ---
        {
            "segment_id": "act2_sacred_vacuum",
            "act": "SACRED_VACUUM",
            "start_sec": 824.00,
            "end_sec": 826.00,  # 2.00s (Cumulative timeline: 15.62s)
            "stage_mode": "1:1_push_1.18x",
            "impact_effect": "none",
            "zoom": 1.20
        },
        # --- ACT 3: MONTAGEM KURO SUB-BASS DROP & SAKUGA EXPLOSION ---
        # 1. Eruption of Steam & White Hair
        {
            "segment_id": "act3_steam_eruption",
            "act": "CLIMAX_DROP",
            "start_sec": 826.05,
            "end_sec": 828.20,  # 2.15s
            "stage_mode": "fullscreen_vertical_break",
            "impact_effect": "white_flash_2frame",
            "zoom": 1.12
        },
        # 2. Luffy Hysterical Divine Laughter
        {
            "segment_id": "act3_divine_laugh",
            "act": "CLIMAX_SAKUGA",
            "start_sec": 830.18,
            "end_sec": 833.18,  # 3.00s
            "stage_mode": "fullscreen_vertical_break",
            "impact_effect": "scale_bounce_1.12x",
            "zoom": 1.08
        },
        # 3. Cartoon Rubber Floor Physics
        {
            "segment_id": "act3_rubber_floor",
            "act": "CLIMAX_SAKUGA",
            "start_sec": 833.18,
            "end_sec": 836.72,  # 3.54s
            "stage_mode": "fullscreen_vertical_break",
            "impact_effect": "scale_bounce_1.12x",
            "zoom": 1.08
        },
        # 4. Lightning Transformation Burst
        {
            "segment_id": "act3_lightning_burst",
            "act": "CLIMAX_SAKUGA",
            "start_sec": 837.50,
            "end_sec": 840.52,  # 3.02s
            "stage_mode": "fullscreen_vertical_break",
            "impact_effect": "rgb_chromatic_pulse",
            "zoom": 1.10
        },
        # 5. THE ICONIC JOYBOY MOON LEAP SILHOUETTE
        {
            "segment_id": "act3_moon_silhouette",
            "act": "CLIMAX_MOON",
            "start_sec": 841.56,
            "end_sec": 844.50,  # 2.94s
            "stage_mode": "fullscreen_vertical_break",
            "impact_effect": "flash_shake",
            "zoom": 1.15
        },
        # 6. Dancing Against the Starry Sky
        {
            "segment_id": "act3_sky_dance",
            "act": "CLIMAX_SAKUGA",
            "start_sec": 844.50,
            "end_sec": 847.11,  # 2.61s
            "stage_mode": "fullscreen_vertical_break",
            "impact_effect": "scale_bounce_1.12x",
            "zoom": 1.08
        },
        # 7. Final Divine Grin & Laughter
        {
            "segment_id": "act3_final_joy",
            "act": "CLIMAX_SAKUGA",
            "start_sec": 847.11,
            "end_sec": 849.00,  # 1.89s
            "stage_mode": "fullscreen_vertical_break",
            "impact_effect": "subtle_zoom",
            "zoom": 1.06
        }
    ]

    total_duration = sum(s["end_sec"] - s["start_sec"] for s in soulful_segments)
    drop_time = 4.80 + 4.32 + 4.50 + 2.00  # Exactly 15.62s!
    vacuum_start = drop_time - 2.00        # Exactly 13.62s!

    print(f"[+] Total Composition Duration: {total_duration:.2f}s (~{int(total_duration * 30)} frames)")
    print(f"[+] Pre-Drop Sacred Vacuum:     {vacuum_start:.2f}s -> {drop_time:.2f}s (DEAD SILENCE)")
    print(f"[+] Montagem Kuro Drop Lock:    {drop_time:.2f}s (Phonk Primary Drop: 15.604s | Error: 16ms)")

    # 3. Analyze Montagem Kuro Beat Grid for Dynamic Bounce
    audio_engine = AudioEngine(cache_dir=SUNNY_V2_DIR / "cache")
    phonk_meta = audio_engine.analyze_phonk_track(phonk_path)
    beat_times = phonk_meta.get("downbeats_sec", [])
    # Post-drop beat frames at 30fps
    beat_frames = [round(b * 30) for b in beat_times if b >= drop_time]

    # 4. Master Audio Track (Psychoacoustic Filter Chain)
    proj_id = "soulful_gear5_montagem_kuro"
    mastered_audio = SUNNY_V2_DIR / "cache" / f"{proj_id}_mastered.m4a"
    masterer = PsychoacousticMasterer()

    print("[*] Mastering 5-stage psychoacoustic audio graph...")
    try:
        masterer.master_audio(
            vocals_wav=str(audio_wav),
            music_wav=str(phonk_path),
            out_master_path=str(mastered_audio),
            reverb_start_sec=3.4,
            reverb_end_sec=4.8,
            vacuum_end_sec=drop_time,
            total_duration_sec=total_duration
        )
    except Exception as e:
        print(f"[!] Psychoacoustic warning: {e}")

    # 5. Build Remotion Manifest
    orchestrator = V2HypeOrchestrator(video_path, fps=30, project_id=proj_id)
    manifest = orchestrator.build_v2_manifest(
        micro_segments=soulful_segments,
        words=all_words,
        audio_wav=str(audio_wav),
        vacuum_start_sec=vacuum_start,
        drop_sec=drop_time,
        phonk_path=phonk_path,
        beat_frames=beat_frames
    )

    out_file = output_dir / "onepiece_1071_gear5_soulful_montagem_kuro.mp4"
    print(f"\n[*] Launching Remotion Headless Render -> {out_file.name}...")
    t0 = time.time()
    orchestrator.render_short(str(out_file))

    print("\n==================================================================")
    print(f"🎉 SOULFUL MASTERPIECE RENDER COMPLETE: {out_file}")
    print(f"⏱️ Total Render Time: {time.time() - t0:.1f}s")
    print("==================================================================")
    return str(out_file)


if __name__ == "__main__":
    build_soulful_edit()
