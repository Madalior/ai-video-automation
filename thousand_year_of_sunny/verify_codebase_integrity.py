"""
verify_codebase_integrity.py - Thousand Sunny Codebase Verification Suite
Performs an exhaustive audit of:
1. Syntax validity across all Python files in thousand_sunny
2. Import integrity of the core package (thousand_sunny.core)
3. Algorithmic unit tests:
   - Strict Forward Chronology (Option 1) in RubiksMontageEngine
   - Mathematical Drop Alignment & 0.3s Vacuum in AudioDirector
   - Anti-Dissonance Mood Guard (Rejecting phonk on grief)
   - Boundary Sniping & Whisper Word Alignment in BoundarySniper
   - Unified Multimodal Director Plan Synthesis
"""

import os
import sys
import py_compile
import unittest
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

def audit_syntax_all_files():
    print("\n" + "=" * 80)
    print("1. COMPILATION AUDIT: SYNTAX CHECK ON ALL PYTHON FILES")
    print("=" * 80)
    sunny_dir = Path("thousand_sunny")
    py_files = sorted(list(sunny_dir.rglob("*.py")))
    
    total = len(py_files)
    passed = 0
    errors = []

    for f in py_files:
        # Ignore external node_modules if any
        if "node_modules" in str(f):
            continue
        try:
            py_compile.compile(str(f), doraise=True)
            passed += 1
        except py_compile.PyCompileError as e:
            errors.append((f, str(e)))

    print(f"[*] Audited {passed} / {len(py_files)} Python files in thousand_sunny/...")
    if errors:
        print(f"❌ {len(errors)} SYNTAX ERRORS DETECTED:")
        for path, err in errors:
            print(f"   • {path}: {err}")
        return False
    else:
        print(f"✅ ALL {passed} PYTHON FILES COMPILED CLEANLY WITH 0 SYNTAX ERRORS!")
        return True

def audit_core_imports():
    print("\n" + "=" * 80)
    print("2. IMPORT AUDIT: CORE MODULE INTEGRITY")
    print("=" * 80)
    modules_to_test = [
        "thousand_sunny.core",
        "thousand_sunny.core.rubiks_montage_engine",
        "thousand_sunny.core.audio_director",
        "thousand_sunny.core.unified_director",
        "thousand_sunny.core.boundary_sniper",
        "thousand_sunny.core.acoustic_dsp",
        "thousand_sunny.core.speech_engine",
        "thousand_sunny.core.shot_scanner",
        "thousand_sunny.core.shot_ledger_builder",
        "thousand_sunny.core.music_mixer",
        "thousand_sunny.core.speaker_detector",
        "thousand_sunny.core.face_tracker",
        "thousand_sunny.core.split_screen",
        "thousand_sunny.luffy",
        "thousand_sunny.sanji",
        "thousand_sunny.zoro",
    ]

    for mod_name in modules_to_test:
        try:
            __import__(mod_name)
            print(f"  ✅ Imported {mod_name:<45} OK")
        except Exception as e:
            print(f"  ❌ Failed to import {mod_name}: {e}")
            return False
    return True

class TestThousandSunnyAlgorithms(unittest.TestCase):

    def test_rubiks_option1_forward_chronology(self):
        """Test strict Option 1 forward chronological flow constraint."""
        from thousand_sunny.core.rubiks_montage_engine import RubiksMontageEngine, EditorialTile

        engine = RubiksMontageEngine(target_duration_range=(60.0, 90.0), strict_forward_flow=True)
        
        # Chronological tiles
        h = EditorialTile(id="H", role="HOOK", theme_color="AURA", start_sec=1135.0, end_sec=1143.9, duration=8.9)
        b1 = EditorialTile(id="B1", role="BUILD", theme_color="SILENT_AURA", start_sec=1144.0, end_sec=1152.5, duration=8.5)
        b2 = EditorialTile(id="B2", role="BUILD", theme_color="TRAGEDY", start_sec=1206.2, end_sec=1223.8, duration=17.6)
        p = EditorialTile(id="P", role="CLIMAX", theme_color="COMBAT", start_sec=1332.5, end_sec=1345.0, duration=12.5, impact_landmark_sec=1338.0)
        o = EditorialTile(id="O", role="OUTRO", theme_color="AURA", start_sec=1364.0, end_sec=1381.0, duration=17.0)

        # 1. Forward flow passes
        self.assertTrue(engine._is_forward_chronological([h, b1, b2, p, o]))

        # 2. Backward time jump strictly rejected
        reverse_jump = [h, b2, b1, p, o]
        self.assertFalse(engine._is_forward_chronological(reverse_jump))

        # 3. Overlapping timestamps strictly rejected
        overlap_h = EditorialTile(id="OH", role="HOOK", theme_color="AURA", start_sec=1135.0, end_sec=1145.0, duration=10.0)
        self.assertFalse(engine._is_forward_chronological([overlap_h, b1, b2, p, o]))

        # 4. End-to-end combinatorial solving
        candidates = engine.solve_option1_forward_flow(
            hooks=[h],
            buildups=[b1, b2],
            climaxes=[p],
            outros=[o],
            allow_double_build=True
        )
        self.assertGreater(len(candidates), 0)
        winner = candidates[0]
        self.assertAlmostEqual(winner.total_duration_sec, 64.5, delta=0.5)
        self.assertEqual(winner.recipe_type, "5_STAGE")

    def test_audio_drop_placement_math(self):
        """Test exact drop alignment formula: Song_Start = T_drop_song - T_impact_video."""
        from thousand_sunny.core.audio_director import AudioDirector, AudioCandidateTrack

        director = AudioDirector()
        track = AudioCandidateTrack(
            name="Experience",
            file_path="input/experience_track.mp3",
            artist="Ludovico Einaudi",
            genre="NEOCLASSICAL_ORCHESTRAL",
            bpm=88.0,
            drop_second=120.80,
            full_duration_sec=142.80,
            emotional_tags=["grief", "catharsis"],
            best_suited_scenes=["One Piece 1015"]
        )

        impact_video = 43.10
        total_dur = 68.60
        plan = director.calculate_drop_alignment(track, impact_video, total_dur, vacuum_duration_sec=0.30)

        # Expected start offset = 120.80 - 43.10 = 77.70
        self.assertAlmostEqual(plan.song_start_offset, 77.70, places=2)
        # Vacuum starts at 43.10 - 0.30 = 42.80
        self.assertAlmostEqual(plan.vacuum_start_sec, 42.80, places=2)
        self.assertAlmostEqual(plan.vacuum_end_sec, 43.10, places=2)
        # Check volume expression contains vacuum volume (0.01 or 0.02)
        self.assertTrue("0.01" in plan.volume_expression or "0.02" in plan.volume_expression)
        # Check explicit stream mapping
        self.assertEqual(plan.stream_map_flags, ["-map", "0:v:0", "-map", "1:a:0"])

    def test_anti_dissonance_mood_guard(self):
        """Test that AudioDirector strictly rejects Phonk when grief/tragedy tags are present."""
        from thousand_sunny.core.audio_director import AudioDirector

        director = AudioDirector()
        # Scene of Kin'emon weeping blood
        chosen = director.select_best_track(
            narrative_theme="TRAGIC_VOW",
            scene_emotion_tags=["grief", "tragedy", "tears", "oath"]
        )
        self.assertEqual(chosen.name, "Experience")
        self.assertNotEqual(chosen.genre, "DRIFT_PHONK")

    def test_boundary_sniping_dialogue_padding(self):
        """Test BoundarySniper aligns word boundaries and avoids chopped syllables."""
        from thousand_sunny.core.boundary_sniper import BoundarySniper

        sniper = BoundarySniper()
        sample_words = [
            {"word": "Say", "start_sec": 1142.0, "end_sec": 1142.3},
            {"word": "it", "start_sec": 1142.4, "end_sec": 1142.6},
            {"word": "to", "start_sec": 1142.7, "end_sec": 1142.9},
            {"word": "our", "start_sec": 1143.0, "end_sec": 1143.2},
            {"word": "faces", "start_sec": 1143.3, "end_sec": 1143.65},
        ]
        
        # When cut request ends at 1143.40 (chopping "faces")
        aligned_start, aligned_end, txt = sniper.align_dialogue_window(
            sample_words, start_sec=1142.0, end_sec=1143.40, post_pad_sec=0.25
        )
        # The aligned end must extend past 1143.65 + 0.25 = 1143.90
        self.assertGreaterEqual(aligned_end, 1143.90)
        self.assertIn("faces", txt)

    def test_unified_directorial_plan_synthesis(self):
        """Test UnifiedMultimodalDirector produces a complete valid plan."""
        from thousand_sunny.core.unified_director import UnifiedMultimodalDirector

        director = UnifiedMultimodalDirector()
        plan = director.direct_cinematic_edit(
            macro_synopsis="Episode 1015 Megumi Ishitani Masterpiece",
            fan_sentiment="Reddit demands orchestral music, not phonk.",
            telemetry_cues=[
                {"start_sec": 1135.0, "end_sec": 1143.9, "duration": 8.9, "speaker": "Kaido", "text": "Dare"},
                {"start_sec": 1144.0, "end_sec": 1152.5, "duration": 8.5, "speaker": "Luffy", "text": "Cold Walk"},
                {"start_sec": 1206.2, "end_sec": 1223.8, "duration": 17.6, "speaker": "Kinemon", "text": "Oath"},
                {"start_sec": 1332.5, "end_sec": 1345.0, "duration": 12.5, "speaker": "Luffy", "text": "Red Roc"},
                {"start_sec": 1364.0, "end_sec": 1381.0, "duration": 17.0, "speaker": "Luffy", "text": "Pirate King"},
            ]
        )

        self.assertIsNotNone(plan)
        self.assertGreater(plan.target_duration_sec, 60.0)
        self.assertIn(plan.audio_plan.track.name, ["Experience", "Oden's Dawn Orchestral"])
        # Invariant formula verification: Song_Start is aligned to drop with downbeat bar snapping
        expected_offset = max(0.0, round(plan.audio_plan.track.drop_second - plan.audio_plan.video_impact_timestamp, 2))
        self.assertTrue(abs(plan.audio_plan.song_start_offset - expected_offset) <= 4.0)
        self.assertGreaterEqual(len(plan.shots), 5)

    def test_keyword_caption_detector(self):
        """Test CaptionKeywordDetector rules and trigger word extraction."""
        from thousand_sunny.core.keyword_caption_detector import CaptionKeywordDetector

        detector = CaptionKeywordDetector()
        sample_words = [
            {"word": "Luffy", "text": "Luffy", "start": 0.0, "end": 0.5},
            {"word": "delivered", "text": "delivered", "start": 0.5, "end": 0.9},
            {"word": "an", "text": "an", "start": 0.9, "end": 1.1},
            {"word": "insane", "text": "insane", "start": 1.1, "end": 1.5},
            {"word": "100%", "text": "100%", "start": 1.5, "end": 2.0},
            {"word": "punch", "text": "punch", "start": 2.0, "end": 2.4},
        ]
        keywords = detector.detect(sample_words, max_keywords=5)
        # Should detect proper noun 'LUFFY', trigger 'INSANE', and stat '100'
        self.assertIn("LUFFY", keywords)
        self.assertIn("INSANE", keywords)

    def test_2sword_caption_generation(self):
        """Test 2-Sword ASS subtitle generation, rotating accent colors, and line splitting."""
        from thousand_sunny.core.caption_burner import CaptionBurner, TWO_SWORD_ACCENT_COLORS
        from pathlib import Path

        burner = CaptionBurner()
        sample_words = [
            {"text": "THIS", "start": 0.0, "end": 0.3},
            {"text": "IS", "start": 0.3, "end": 0.5},
            {"text": "INSANE", "start": 0.5, "end": 0.9},
            {"text": "SPEED", "start": 0.9, "end": 1.3},
        ]
        test_ass = Path("thousand_sunny/cache/test_2sword.ass")
        test_ass.parent.mkdir(parents=True, exist_ok=True)

        ass_file = burner.generate_2sword_ass(
            sample_words,
            str(test_ass),
            keywords={"INSANE", "SPEED"},
            aspect_ratio="9:16",
            mode="influencer"
        )
        self.assertTrue(Path(ass_file).exists())
        content = Path(ass_file).read_text(encoding="utf-8")

        # Verify 2-Sword Styles & Headers
        self.assertIn("Style: Line1White", content)
        self.assertIn("Style: Line2Accent", content)
        self.assertIn("PlayResY: 1920", content)
        self.assertIn("THIS", content)
        self.assertIn("INSANE", content)

        if test_ass.exists():
            test_ass.unlink()

    def test_zoro_stream_engine_architecture(self):
        """Test ZoroStreamEngine initialization, modular wiring, and pipeline stages."""
        from thousand_sunny.zoro import ZoroStreamEngine

        engine = ZoroStreamEngine(
            video_path="input/speed_stream.mp4",
            output_dir="output/test_zoro_shorts",
            target_clips=2,
            aspect_ratio="9:16",
            style="gum_gum",
            enable_face_tracking=False,
            use_cache=True
        )

        self.assertIsNotNone(engine.dsp)
        self.assertIsNotNone(engine.speech_engine)
        self.assertIsNotNone(engine.director)
        self.assertIsNotNone(engine.caption_burner)
        self.assertIsNotNone(engine.keyword_detector)
        self.assertEqual(engine.aspect_ratio, "9:16")
        self.assertEqual(engine.style, "gum_gum")
        self.assertEqual(engine.target_clips, 2)

    def test_sanji_podcast_engine_local_directing_and_dual_music(self):
        """Test SanjiPodcastEngine local-only prompt, pause-gated Dual-Mode music, and package export."""
        from thousand_sunny import SanjiPodcastEngine

        engine = SanjiPodcastEngine(
            video_path="input/whop_lesson.mp4",
            output_dir="output/test_sanji_shorts",
            num_clips=2,
            split_screen="auto",
            split_layout="9:16",
            caption_style="gum_gum",
            caption_engine="auto",
        )
        words = [
            {"word": "Pricing", "start": 1.0, "end": 1.4},
            {"word": "wins", "start": 1.45, "end": 1.8},
            {"word": "90%", "start": 1.85, "end": 2.2},
            {"word": "of", "start": 2.25, "end": 2.4},
            {"word": "deals.", "start": 2.45, "end": 2.8},
            {"word": "Period.", "start": 3.40, "end": 3.8},
        ]
        dsp = {
            "duration_sec": 45.0,
            "frames": [{"time_sec": 1.5, "db": -18.0, "vocal_db": -16.5}],
            "silence_vacuums": [],
        }
        turns = [{"start": 0.5, "end": 4.0, "speaker": "SPEAKER_00"}]
        prompt = engine.build_local_director_prompt(words, dsp, turns)
        self.assertIn("Local Transcript Topic Context", prompt)
        self.assertIn("vocal=-16.5dB", prompt)
        self.assertNotIn("Reddit", prompt)
        self.assertNotIn("HivemindScout", prompt)

        gaps = engine.extract_silence_gaps(dsp, words, min_gap=0.35)
        self.assertEqual(len(gaps), 1)
        self.assertAlmostEqual(gaps[0]["duration_sec"], 0.60, places=2)

        mode_drop, pause_hit = engine.select_music_mode({"peak_impact_time": 3.45}, gaps)
        self.assertEqual(mode_drop, "drop_aligned")
        self.assertIsNotNone(pause_hit)

        mode_duck, no_pause = engine.select_music_mode({"peak_impact_time": 2.2}, gaps)
        self.assertEqual(mode_duck, "ducked_continuous")
        self.assertIsNone(no_pause)

    def test_sanji_hybrid_framing_geometry_and_corner_detection(self):
        """Test 1:1 podcast crop geometry, 1.2s speaker debounce, and 4-corner webcam detection."""
        from thousand_sunny.core.split_screen import (
            build_scene_timeline,
            compute_square_crop_box,
            detect_webcam_corner,
        )
        from thousand_sunny.core.music_mixer import MusicMixer
        from thousand_sunny.core.speaker_detector import SpeakerDetector

        # 1. Exact 1:1 crop box inside 1920x1080
        x1, y1, cw, ch = compute_square_crop_box(0.85, src_w=1920, src_h=1080, out_w=1080, out_h=1080)
        self.assertEqual(cw, 1080)
        self.assertEqual(ch, 1080)
        self.assertEqual(x1, 840)

        # 2. Podcast timeline: allow_split=False + 1.2s speaker debounce filters brief bleed
        turns = [
            {"start": 0.0, "end": 2.0, "speaker": "SPEAKER_00"},
            {"start": 2.0, "end": 2.5, "speaker": "SPEAKER_01"},  # 0.5s cough/bleed -> debounced
            {"start": 2.5, "end": 5.0, "speaker": "SPEAKER_00"},
        ]
        timeline = build_scene_timeline(turns, fps=10.0, total_frames=50, allow_split=False, speaker_debounce=1.2)
        self.assertTrue(all(pt["mode"] == "single" for pt in timeline))
        self.assertEqual(timeline[22]["speaker"], "SPEAKER_00")

        # 3. Top-right corner webcam detection vs centered studio podcast
        top_right_frames = [
            {"f": i * 5, "faces": [{"id": 1, "x": 0.86, "box": [1550, 40, 180, 180]}]}
            for i in range(6)
        ]
        corner = detect_webcam_corner(top_right_frames, src_w=1920, src_h=1080)
        self.assertIsNotNone(corner)
        self.assertEqual(corner["corner"], "top_right")

        podcast_frames = [
            {"f": i * 5, "faces": [
                {"id": 1, "x": 0.28, "box": [420, 260, 220, 260]},
                {"id": 2, "x": 0.72, "box": [1260, 260, 220, 260]},
            ]}
            for i in range(6)
        ]
        self.assertIsNone(detect_webcam_corner(podcast_frames, src_w=1920, src_h=1080))

        # 4. Ducked music filter graph includes sidechaincompress and normalize=0
        fc = MusicMixer.build_ducked_filter_complex(duration=40.0)
        self.assertIn("sidechaincompress=threshold=0.030:ratio=4.50", fc)
        self.assertIn("amix=inputs=2:duration=first:normalize=0", fc)

        # 5. SpeakerDetector graceful fallback when HUGGINGFACE_TOKEN absent
        spk_det = SpeakerDetector(hf_token="")
        self.assertEqual(spk_det.detect("nonexistent_audio.wav"), [])

    def test_sanji_defaults_and_caption_dispatch(self):
        """Test SanjiPodcastEngine default parameters, backward-compatible aliases, CLI parser, and seating calibration."""
        from thousand_sunny.sanji import SanjiPodcastEngine, build_arg_parser
        from thousand_sunny.core.split_screen import PodcastFramingRenderer

        # 1. Default initialization
        engine_default = SanjiPodcastEngine(video_path="input/test_podcast.mp4")
        self.assertEqual(engine_default.caption_engine, "remotion")
        self.assertEqual(engine_default.style, "gum_gum")
        self.assertEqual(engine_default.caption_style, "gum_gum")
        self.assertEqual(engine_default.aspect_ratio, "1:1")
        self.assertEqual(engine_default.num_clips, 3)
        self.assertEqual(engine_default.clips, 3)
        self.assertEqual(engine_default.split_screen, "auto")
        self.assertEqual(engine_default.split_layout, "9:16")

        # 2. Backward-compatible aliases
        engine_aliases_1 = SanjiPodcastEngine(
            video_path="input/test_podcast.mp4",
            clips=5,
            style="delhi",
            model_name="gpt-4o",
            aspect_ratio="9:16",
        )
        self.assertEqual(engine_aliases_1.num_clips, 5)
        self.assertEqual(engine_aliases_1.clips, 5)
        self.assertEqual(engine_aliases_1.style, "delhi")
        self.assertEqual(engine_aliases_1.caption_style, "delhi")
        self.assertEqual(engine_aliases_1.model_name, "gpt-4o")
        self.assertEqual(engine_aliases_1.llm_model, "gpt-4o")
        self.assertEqual(engine_aliases_1.aspect_ratio, "9:16")

        engine_aliases_2 = SanjiPodcastEngine(
            video_path="input/test_podcast.mp4",
            num_clips=2,
            caption_style="editor_masala",
            llm_model="claude-3-5",
        )
        self.assertEqual(engine_aliases_2.num_clips, 2)
        self.assertEqual(engine_aliases_2.clips, 2)
        self.assertEqual(engine_aliases_2.style, "editor_masala")
        self.assertEqual(engine_aliases_2.caption_style, "editor_masala")
        self.assertEqual(engine_aliases_2.model_name, "claude-3-5")
        self.assertEqual(engine_aliases_2.llm_model, "claude-3-5")

        # 3. CLI argument parser validation
        parser = build_arg_parser()
        args = parser.parse_args(["--aspect-ratio", "9:16", "--caption-engine", "remotion", "--clips", "4", "--style", "delhi"])
        self.assertEqual(args.aspect_ratio, "9:16")
        self.assertEqual(args.caption_engine, "remotion")
        self.assertEqual(args.clips, 4)
        self.assertEqual(args.style, "delhi")

        # 4. Solo-turn acoustic seating calibration (N <= 2 vs N >= 3 fallback)
        turns_2 = [
            {"speaker": "SPEAKER_00", "start": 0.0, "end": 2.0},
            {"speaker": "SPEAKER_01", "start": 2.5, "end": 4.5},
        ]
        lookup = {0: [{"x": 0.24}], 10: [{"x": 0.26}], 25: [{"x": 0.76}], 35: [{"x": 0.74}]}
        cal_2 = PodcastFramingRenderer.calibrate_speaker_seating(turns_2, lookup, fps=10.0)
        self.assertAlmostEqual(cal_2["SPEAKER_00"], 0.25, places=2)
        self.assertAlmostEqual(cal_2["SPEAKER_01"], 0.75, places=2)

        turns_3 = [
            {"speaker": "SPEAKER_00", "start": 0.0, "end": 2.0},
            {"speaker": "SPEAKER_01", "start": 2.5, "end": 4.5},
            {"speaker": "SPEAKER_02", "start": 5.0, "end": 7.0},
        ]
        cal_3 = PodcastFramingRenderer.calibrate_speaker_seating(turns_3, lookup, fps=10.0)
        self.assertEqual(cal_3, {})  # Falls back cleanly to wide two-shot crop

    def test_zoro_stream_engine_contract(self):
        """Test ZoroStreamEngine dual-mode layout routing, caption Y anchoring, and composition integrity."""
        from thousand_sunny.zoro import ZoroStreamEngine

        # 1. Mode A: IRL Real-World Stream (1:1 Square, caption Y=50%)
        engine_irl = ZoroStreamEngine(
            video_path="input/speed_stadium_vlog.mp4",
            stream_type="irl",
            target_clips=1
        )
        self.assertEqual(engine_irl.stream_type, "irl")
        self.assertEqual(engine_irl.resolved_aspect, "1:1")
        self.assertEqual(engine_irl.caption_y_percent, 50)
        self.assertEqual(engine_irl.vacuum_duration_sec, 0.30)

        # 2. Mode B: React / Gameplay Stream (9:16 Split Screen, caption Y=44% above divider)
        engine_react = ZoroStreamEngine(
            video_path="input/speed_gameplay.mp4",
            stream_type="react",
            target_clips=1
        )
        self.assertEqual(engine_react.stream_type, "react")
        self.assertEqual(engine_react.resolved_aspect, "9:16")
        self.assertEqual(engine_react.caption_y_percent, 44)
        self.assertEqual(engine_react.vacuum_duration_sec, 0.30)

        # 3. Auto-detection Keyword Heuristic
        engine_auto_irl = ZoroStreamEngine(
            video_path="input/speed_football_match.mp4",
            stream_type="auto"
        )
        self.assertEqual(engine_auto_irl.stream_type, "irl")
        self.assertEqual(engine_auto_irl.resolved_aspect, "1:1")

        engine_auto_react = ZoroStreamEngine(
            video_path="input/kai_cenat_discord.mp4",
            stream_type="auto"
        )
        self.assertEqual(engine_auto_react.stream_type, "react")
        self.assertEqual(engine_auto_react.resolved_aspect, "9:16")

        # 4. Core Module Composition Integrity
        self.assertIsNotNone(engine_react.dsp)
        self.assertIsNotNone(engine_react.boundary_sniper)
        self.assertIsNotNone(engine_react.audio_director)
        self.assertIsNotNone(engine_react.music_mixer)
        self.assertIsNotNone(engine_react.caption_burner)
        self.assertIsNotNone(engine_react.keyword_detector)

    def test_podcast_music_gain_staging_math(self):
        """Test pure math helpers for vocal makeup gain and BGM level calibration."""
        from thousand_sunny.core.audio_director import compute_vocal_makeup_gain, compute_bgm_gains

        # 1. Quiet speaker (-26 dBFS) -> aggressive makeup
        self.assertEqual(compute_vocal_makeup_gain(-26.0), 2.4)
        # 2. Moderate speaker (-20 dBFS)
        self.assertEqual(compute_vocal_makeup_gain(-20.0), 1.8)
        # 3. Hot/intelligible speaker (-14 dBFS)
        self.assertEqual(compute_vocal_makeup_gain(-14.0), 1.2)

        # 4. Loud mastered commercial track (-10 dBFS) -> heavy speech attenuation
        dlg_hot, climax_hot = compute_bgm_gains(-10.0)
        self.assertEqual(dlg_hot, 0.22)
        self.assertEqual(climax_hot, 0.44)

        # 5. Moderate track (-16 dBFS)
        dlg_mid, climax_mid = compute_bgm_gains(-16.0)
        self.assertEqual(dlg_mid, 0.28)
        self.assertEqual(climax_mid, 0.48)

        # 6. Quiet dynamic/ambient bed (-22 dBFS)
        dlg_quiet, climax_quiet = compute_bgm_gains(-22.0)
        self.assertEqual(dlg_quiet, 0.34)
        self.assertEqual(climax_quiet, 0.52)

        # 7. Podcast profile calibrated audible gains (never crushed)
        dlg_pod_hot, climax_pod_hot = compute_bgm_gains(-10.0, profile="podcast")
        self.assertEqual(dlg_pod_hot, 0.38)
        self.assertEqual(climax_pod_hot, 0.65)

        dlg_pod_mid, climax_pod_mid = compute_bgm_gains(-16.0, profile="podcast")
        self.assertEqual(dlg_pod_mid, 0.44)
        self.assertEqual(climax_pod_mid, 0.72)

        dlg_pod_quiet, climax_pod_quiet = compute_bgm_gains(-22.0, profile="podcast")
        self.assertEqual(dlg_pod_quiet, 0.50)
        self.assertEqual(climax_pod_quiet, 0.80)

    def test_podcast_drop_alignment_profile(self):
        """Test podcast-specific drop alignment with bounded climax surge and negative offsets."""
        from thousand_sunny.core.audio_director import AudioDirector, AudioCandidateTrack

        director = AudioDirector()
        track = AudioCandidateTrack(
            name="Ambient Chill",
            file_path="music_library/test_chill.mp3",
            artist="Artist",
            genre="PODCAST_BED",
            bpm=90.0,
            drop_second=15.0,
            full_duration_sec=120.0,
            emotional_tags=["podcast", "chill"],
            best_suited_scenes=["interview"]
        )

        # Case A: Positive Offset (drop at 15s, video impact at 10s -> song start = +5s)
        plan_a = director.calculate_drop_alignment(
            track=track,
            video_impact_timestamp=10.0,
            video_total_duration=40.0,
            vacuum_duration_sec=0.35,
            profile="podcast",
            dlg_vol=0.28,
            climax_vol=0.48
        )
        # Offset mathematically 5.0s, bar-snapped to downbeat 5.33s at 90 BPM
        self.assertIn(round(plan_a.song_start_offset, 2), [5.0, 5.33])
        self.assertAlmostEqual(plan_a.vacuum_start_sec, 9.65, places=2)
        self.assertAlmostEqual(plan_a.vacuum_end_sec, 10.0, places=2)
        # Volume expression contains vacuum volume (0.015) and bounded climax
        self.assertIn("0.015", plan_a.volume_expression)
        self.assertIn("0.48", plan_a.volume_expression)

        # Case B: Negative Offset (drop at 15s, video impact at 25s -> song start = -10s)
        plan_b = director.calculate_drop_alignment(
            track=track,
            video_impact_timestamp=25.0,
            video_total_duration=40.0,
            vacuum_duration_sec=0.35,
            profile="podcast",
            dlg_vol=0.28,
            climax_vol=0.48
        )
        self.assertAlmostEqual(plan_b.song_start_offset, -10.0, places=2)
        self.assertAlmostEqual(plan_b.vacuum_start_sec, 24.65, places=2)

    def test_sanji_podcast_engine_music_contract(self):
        """Test SanjiPodcastEngine audio contract, AI music scout, and AcousticDSP verify_audio_rms integration."""
        from thousand_sunny.sanji import SanjiPodcastEngine
        from thousand_sunny.core.audio_director import AudioCandidateTrack

        engine = SanjiPodcastEngine(
            video_path="input/podcast_ep.mp4",
            clips=1,
            split_screen="auto"
        )
        self.assertTrue(hasattr(engine, "verify_audio_rms"))
        self.assertTrue(hasattr(engine.dsp, "verify_audio_rms"))
        self.assertTrue(hasattr(engine, "scout_song_with_ai"))
        self.assertTrue(hasattr(engine, "scout_and_download_song"))
        # Non-existent file returns -99.0 dBFS (never 0.0)
        self.assertEqual(engine.verify_audio_rms("non_existent_file.wav"), -99.0)

        # Test prompt incorporates Dataset 4 music anatomy when active_track is passed
        track = AudioCandidateTrack(
            name="Futuristic Nexus",
            file_path="music_library/test_nexus.mp3",
            artist="AI Music Scout",
            genre="Cinematic Ambient Tech",
            bpm=95.0,
            drop_second=58.2,
            full_duration_sec=180.0,
            emotional_tags=["tech", "focus"],
            best_suited_scenes=["interview"]
        )
        words = [{"word": "Open", "start": 0.0, "end": 0.4}, {"word": "source.", "start": 0.5, "end": 0.9}]
        dsp = {"duration_sec": 10.0, "frames": []}
        turns = [{"start": 0.0, "end": 1.0, "speaker": "SPEAKER_00"}]
        prompt = engine.build_local_director_prompt(words, dsp, turns, active_track=track)
        self.assertIn("DATASET 4: CURATED MUSIC TRACK ANATOMY", prompt)
        self.assertIn("Futuristic Nexus", prompt)
        self.assertIn("58.20s", prompt)

    def test_sanji_rubiks_montage_engine_integration(self):
        """Test SanjiPodcastEngine dedicated SanjiRubiksMontageEngine copy, post-Rubik's Dataset 4 per-clip music, and word time-warping."""
        from thousand_sunny.sanji import SanjiPodcastEngine
        from thousand_sunny.core.sanji_rubiks_engine import SanjiRubiksMontageEngine
        from thousand_sunny.core.audio_director import AudioCandidateTrack

        engine = SanjiPodcastEngine(
            video_path="input/podcast_ep.mp4",
            clips=2,
            edit_mode="rubiks",
            auto_song=False,
        )
        self.assertTrue(hasattr(engine, "montage_engine"))
        self.assertIsInstance(engine.montage_engine, SanjiRubiksMontageEngine)
        self.assertTrue(hasattr(engine, "extract_editorial_tiles"))
        self.assertTrue(hasattr(engine, "plan_hype_cuts_with_rubiks"))
        self.assertTrue(hasattr(engine, "build_rubiks_combination_dataset4_prompt"))
        self.assertTrue(hasattr(engine, "direct_music_for_rubiks_clip"))
        self.assertTrue(hasattr(engine, "assemble_shots"))
        self.assertTrue(hasattr(engine, "extract_assembly_words"))

        words = [
            {"word": "Why", "start": 0.0, "end": 0.3},
            {"word": "is", "start": 0.3, "end": 0.5},
            {"word": "AI", "start": 0.5, "end": 0.8},
            {"word": "so", "start": 0.8, "end": 1.0},
            {"word": "crucial?", "start": 1.0, "end": 1.5},
            {"word": "Because", "start": 3.0, "end": 3.4},
            {"word": "it", "start": 3.4, "end": 3.6},
            {"word": "empowers", "start": 3.6, "end": 4.1},
            {"word": "billions", "start": 4.1, "end": 4.5},
            {"word": "of", "start": 4.5, "end": 4.7},
            {"word": "people.", "start": 4.7, "end": 5.2},
            {"word": "That", "start": 6.5, "end": 6.8},
            {"word": "is", "start": 6.8, "end": 7.0},
            {"word": "the", "start": 7.0, "end": 7.2},
            {"word": "real", "start": 7.2, "end": 7.5},
            {"word": "takeaway.", "start": 7.5, "end": 8.0},
        ]
        dsp = {
            "duration_sec": 10.0,
            "frames": [
                {"time_sec": 1.0, "vocal_db": -16.0},
                {"time_sec": 4.0, "vocal_db": -14.0},
                {"time_sec": 7.5, "vocal_db": -15.5},
            ]
        }
        turns = [{"start": 0.0, "end": 10.0, "speaker": "SPEAKER_00"}]

        hooks, buildups, climaxes, outros = engine.extract_editorial_tiles(words, dsp, turns)
        self.assertTrue(len(hooks) >= 1)
        self.assertTrue(len(climaxes) >= 1)

        # Verify flexible 2_STAGE (Hook -> Climax Q&A) and quality-gated 1_STAGE recipes work
        from thousand_sunny.core.sanji_rubiks_engine import SanjiEditorialTile
        flex_solver = SanjiRubiksMontageEngine(target_duration_range=(12.0, 45.0), strict_forward_flow=True)
        q_hook = SanjiEditorialTile(
            id="h_q", role="HOOK", theme_color="QUESTION",
            start_sec=0.0, end_sec=4.0, duration=4.0,
            speaker="HOST", transcript="Why do 90% of AI startups fail?", vocal_db=-17.0,
        )
        ans_climax = SanjiEditorialTile(
            id="c_a", role="CLIMAX", theme_color="PUNCHLINE",
            start_sec=5.0, end_sec=21.0, duration=16.0,
            speaker="GUEST", transcript="Because they build features nobody wants.",
            impact_landmark_sec=13.0, vocal_db=-14.5,
        )
        flex_cands = flex_solver.solve_option1_forward_flow([q_hook], [], [ans_climax], [])
        recipe_types = {c.recipe_type for c in flex_cands}
        self.assertIn("2_STAGE", recipe_types)
        self.assertIn("1_STAGE", recipe_types)
        # Fast Q&A (Host -> Guest) should outscore standalone rant
        self.assertEqual(flex_cands[0].recipe_type, "2_STAGE")
        self.assertEqual(flex_cands[0].theme_storyline, "QA_MIC_DROP")

        # Verify post-Rubik's Dataset 4 prompt uses assembled timeline (0.0s -> total_dur)
        sample_clip = {
            "clip_id": 1,
            "title": "Interview Revelation",
            "theme_storyline": "INTERVIEW_REVELATION",
            "recipe_type": "3_STAGE",
            "duration_sec": 12.0,
            "peak_impact_time": 9.5,
            "shots": [
                {"role": "HOOK", "speaker": "SPEAKER_00", "vocal_db": -18.0, "asm_start": 0.0, "asm_end": 4.0, "duration": 4.0, "text": "Why is AI so crucial?"},
                {"role": "BUILD", "speaker": "SPEAKER_01", "vocal_db": -20.0, "asm_start": 4.0, "asm_end": 8.0, "duration": 4.0, "text": "Because it empowers billions of people."},
                {"role": "CLIMAX", "speaker": "SPEAKER_01", "vocal_db": -14.5, "asm_start": 8.0, "asm_end": 12.0, "duration": 4.0, "text": "That is the real takeaway."},
            ],
        }
        track_a = AudioCandidateTrack(
            name="Dark Synth Pulse",
            file_path="music_library/dark_synth.mp3",
            artist="AI Music Scout",
            genre="Ambient Tech",
            bpm=98.0,
            drop_second=14.2,
            full_duration_sec=120.0,
            emotional_tags=["tech"],
            best_suited_scenes=["podcast"],
        )
        d4_prompt = engine.build_rubiks_combination_dataset4_prompt(sample_clip, active_track=track_a)
        self.assertIn("DATASET 4: CURATED MUSIC TRACK ANATOMY", d4_prompt)
        self.assertIn("ASSEMBLED TIMELINE", d4_prompt)
        self.assertIn("Dark Synth Pulse", d4_prompt)
        self.assertIn("08.00s - 12.00s | CLIMAX", d4_prompt)

        # Verify per-clip track resolution isolates each combination's soundtrack
        track_b = AudioCandidateTrack(
            name="Warm Minimal Piano",
            file_path="music_library/warm_piano.mp3",
            artist="AI Music Scout",
            genre="Neoclassical",
            bpm=84.0,
            drop_second=21.0,
            full_duration_sec=140.0,
            emotional_tags=["reflective"],
            best_suited_scenes=["podcast"],
        )
        engine._clip_tracks[1] = track_a
        engine._clip_tracks[2] = track_b
        # Even if file doesn't exist on disk, test metadata reconstruction when curated_track_path exists
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as fa, tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as fb:
            p_a, p_b = fa.name, fb.name
        try:
            track_a.file_path = p_a
            track_b.file_path = p_b
            resolved_1 = engine._resolve_clip_track({"clip_id": 1})
            resolved_2 = engine._resolve_clip_track({"clip_id": 2})
            self.assertEqual(resolved_1.name, "Dark Synth Pulse")
            self.assertEqual(resolved_2.name, "Warm Minimal Piano")
            self.assertNotEqual(resolved_1.file_path, resolved_2.file_path)
        finally:
            for p in (p_a, p_b):
                try:
                    os.unlink(p)
                except OSError:
                    pass

        # Test word time-warping across multi-shot cuts
        cues = [
            {"start_t": 0.0, "end_t": 1.5, "shot": {"start_sec": 0.0, "end_sec": 1.5}},
            {"start_t": 1.5, "end_t": 3.7, "shot": {"start_sec": 3.0, "end_sec": 5.2}},
        ]
        warped = engine.extract_assembly_words(words, cues)
        self.assertTrue(len(warped) >= 8)
        # First shot word 'Why' starts at 0.0
        self.assertEqual(warped[0]["word"], "Why")
        self.assertAlmostEqual(warped[0]["start"], 0.0, places=2)
        # Second shot word 'Because' was at 3.0 in source; in assembled video should start at 1.5
        because_tok = next((w for w in warped if w["word"] == "Because"), None)
        self.assertIsNotNone(because_tok)
        self.assertAlmostEqual(because_tok["start"], 1.5, places=2)



def run_unit_tests():
    print("\n" + "=" * 80)
    print("3. ALGORITHMIC & ARCHITECTURAL UNIT TESTS")
    print("=" * 80)
    suite = unittest.TestLoader().loadTestsFromTestCase(TestThousandSunnyAlgorithms)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return result.wasSuccessful()

def main():
    print("=" * 80)
    print("🛡️ THOUSAND SUNNY - CODEBASE INTEGRITY & RECORDING VERIFICATION")
    print("=" * 80)

    syntax_ok = audit_syntax_all_files()
    imports_ok = audit_core_imports()
    tests_ok = run_unit_tests()

    print("\n" + "=" * 80)
    print("📋 FINAL CODEBASE AUDIT SUMMARY")
    print("=" * 80)
    print(f"  • Syntax Validation:   {'PASSED ✅' if syntax_ok else 'FAILED ❌'}")
    print(f"  • Module Imports:      {'PASSED ✅' if imports_ok else 'FAILED ❌'}")
    print(f"  • Algorithmic Tests:   {'PASSED ✅' if tests_ok else 'FAILED ❌'}")

    if syntax_ok and imports_ok and tests_ok:
        print("\n🎉 ALL CODE FILES ARE OFFICIALLY RECORDED, CONSOLIDATED, AND VERIFIED!")
        sys.exit(0)
    else:
        print("\n❌ ISSUES DETECTED DURING CODEBASE AUDIT.")
        sys.exit(1)

if __name__ == "__main__":
    main()
