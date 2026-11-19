# ⛵ THOUSAND SUNNY V2 (The Emotional Anime & Phonk Engine)
### Implementation of the Thousand Sunny V2 Bible • 100% Human Emotion in Autonomous Edits

Thousand Sunny V2 treats emotion not as an abstract feeling, but as **synchronization physics**:
1. **Narrative Contrast:** Despair and heartbreak colliding into divine joy.
2. **Acoustic Decompression:** Muffled narrow spectrum (`380 Hz`) exploding into full-spectrum sub-bass (+5.5 dB @ 62 Hz).
3. **Internal Peak Locking:** The exact frame of highest visual motion (`peak_motion_sec` impact frame) landing within $\pm 30\text{ ms}$ (1 frame) of the musical downbeat.
4. **Non-Linear Time Warping:** Fast acceleration into movement (`1.25x – 2.6x`) followed by slow-motion impact recovery (`0.4x – 0.9x`).
5. **Unbroken Musical Continuity:** Character voices bleeding across visual cuts with cathedral reverb tails while the underlying beat/OST never stutters.

---

## 🏛️ Architecture: The 5 Bible Modules

```
                    ┌──────────────────────────────────────────────┐
                    │            Input Episode / Video             │
                    └──────────────────────┬───────────────────────┘
                                           │
                ┌──────────────────────────┴──────────────────────────┐
                ▼                                                     ▼
     [Module 1.1: Visual Scanner]                           [Module 1.2: Dual-Band DSP]
     FFmpeg scdet + signalstats YDIF                        Butterworth SOS: 20-120Hz & 300-3500Hz
     Extracts exact camera cuts &                           Detects Sub-Bass Onsets, Vocal DB,
     peak_motion_sec (THE IMPACT FRAME!)                    and Sacred Silence Vacuums (< -42 dB)
                │                                                     │
                └──────────────────────────┬──────────────────────────┘
                                           │
                                           ▼
                       [Module 2: Shot-Indexed Multimodal Ledger]
                       Fuses Whisper Words, Dual-Band dB, and Visual Motion
                       Flags SAKUGA_EXPLOSIVE vs STATIC_FILLER (< 3.0)
                                           │
                                           ▼
                       [Module 2.1: AMV Director Prompt]
                       gpt-oss-120b / Nemotron-550B
                       Enforces 3-Act Contrast Curve, J/L Cuts, and Sub-60s Runtime
                                           │
                                           ▼
                       [Module 3: Two-Mode Audio Engine]
                       Stem Separation via Demucs (htdemucs)
                       Mode A: Uncut continuous anime OST accompaniment bed
                       Mode B: External Phonk track with Reverse Anchor Alignment:
                               Phonk Start = S_drop - T_vacuum_end
                                           │
                                           ▼
                       [Module 4: Beat-Snap & Velocity Solver]
                       Maps Sakuga shots onto Tier-1 Downbeats & Tier-2 Sub-Beats
                       Non-linear Time Warping: Fast Ramp (2.4x) -> Slow-Mo (0.4x)
                       Snaps peak_motion_sec to beat within +-30ms (1 frame)
                                           │
                                           ▼
                       [Module 5: Psychoacoustic Mastering & Dynamic Stage]
                       • 5-Stage FFmpeg Master: Reverb tail, 380Hz lowpass muffler,
                         +5.5dB @ 62Hz sub-bass punch, sidechain ducking, limiter
                       • Remotion EmotionalStageWrapper:
                         1:1 Square -> 1.18x Vacuum Push -> 3:4 Vertical Frame Shatter
                         2-frame white flash + beat-synced spring bounce
```

---

## 🚀 CLI Usage

```bash
# 1. Run Anime Emotional Hype Montage (Native Anime OST Bed)
python thousand_sunny_v2/sunny.py -i input/onepiece_1071.mkv -m hype --audio-mode native

# 2. Run Anime Phonk Montage (External Phonk Track with Reverse Anchor Alignment)
python thousand_sunny_v2/sunny.py -i input/onepiece_1071.mkv -m hype --audio-mode phonk --phonk-track "path/to/phonk.mp3"

# 3. Run V2 Bible Verification Test Suite
python thousand_sunny_v2/test_v2_pipeline.py
```

---

## 📁 Directory Structure

```
thousand_sunny_v2/
├── core/
│   ├── acoustic_dsp.py           # Module 1.2: Dual-Band Butterworth SOS & Onset Detection
│   ├── shot_scanner.py           # Module 1.1: Zero-RAM Visual Scanner & Impact Frames
│   ├── shot_ledger_builder.py    # Module 2: Shot-Indexed Multimodal Ledger Builder
│   ├── hybrid_director.py        # Module 2.1: AMV Director with gpt-oss-120b System Prompt
│   ├── audio_engine.py           # Module 3: Demucs Stem Separation & Reverse Anchor Alignment
│   ├── micro_solver.py           # Module 4: Non-linear Velocity Time Warping Solver
│   ├── psychoacoustic_masterer.py# Module 5.1: 5-Part Psychoacoustic Mastering Bus
│   ├── v2_orchestrator.py        # Module 5: Storyboard Manifest & Remotion Orchestration
│   ├── speech_engine.py          # Groq Whisper Turbo transcription
│   └── stream_engine.py          # Two-Pass Hierarchical scanner for live streams
├── remotion/
│   └── src/
│       ├── EmotionalStageWrapper.tsx # Dynamic stage shatter, vacuum squeeze, beat bounce
│       ├── HypeMontage.tsx           # Multi-scene composition
│       └── Root.tsx                  # Remotion root registration
├── test_v2_pipeline.py           # End-to-end unit and integration test suite
└── sunny.py                      # Main CLI entrypoint
```

> **Note:** The original `thousand_sunny` folder is preserved untouched. Both `thousand_sunny_v2` and `thousand sunny v2` (Windows junction) point to this implementation.
