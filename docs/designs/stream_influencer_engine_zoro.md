# Universal Stream & Influencer Engine (`thousand_sunny/zoro.py`)

*   **Author:** Vijay
*   **Status:** Approved
*   **Date:** 2026-11-13

--------------------------------------------------------------------------------

## Overview

The Universal Stream & Influencer Engine (`thousand_sunny/zoro.py`) is an autonomous short-form video generation system for livestream and creator content (such as IShowSpeed, Kai Cenat, gaming streams, Discord reactions, and outdoor IRL vlogs).

It adopts the complete end-to-end architecture of `thousand_sunny/luffy.py`, using the exact same 4-Dataset AI Directorial reasoning, boundary sniping, chronological assembly, pre-drop digital silence vacuum, audio sculpting, and middle-screen `GumGumCaption` engine.

The sole architectural variation between Luffy (anime) and Zoro (stream) resides in Stage 3 Video Framing:
1.  **Real-World / IRL Streams (e.g., Speed in a stadium, outdoor travel):** Formats to a `1:1` square canvas (`1080x1080`) with active subject centering.
2.  **Screen React & Gameplay Streams (e.g., gameplay with corner webcam, desktop reactions):** Formats to a `9:16` vertical split screen (`1080x1920`), stacking the streamer webcam in the top `1080x960` partition and the game/reaction feed in the bottom `1080x960` partition.

--------------------------------------------------------------------------------

## The Problem

Standard video clipping tools fail on multi-hour livestream recordings due to three primary limitations:

1.  **Fixed Framing Failure Across Stream Modalities:** A single framing rule cannot handle different stream types. Applying a standard center crop to a gameplay stream hides either the gameplay or the streamer's reaction face. Conversely, forcing an outdoor IRL event (such as a stadium vlog) into a split screen creates an empty or duplicate frame when only one visual stream exists.
2.  **RAM Exhaustion on Multi-Hour VODs:** Livestream recordings run between 2 and 6 hours. Running continuous speech-to-text or heavy visual processing across entire files causes memory overflow and CPU exhaustion.
3.  **Severed Reaction Peaks & Climax Mismatches:** Livestreamers transition abruptly from whispering to screaming and desk-slamming. Naive slicing clips words and laughs mid-syllable, while uncompressed audio clips and distorts on mobile hardware.

--------------------------------------------------------------------------------

## Goals

*   **Complete Architectural Parity with `luffy.py`:** Use the exact same 5-stage pipeline:
    1.  Stage 1: Multimodal Telemetry Ingestion & Boundary Sniping (`BoundarySniper` + `SandwichSniper`).
    2.  Stage 2: 4-Dataset AI Director Brain (`UnifiedMultimodalDirector` emitting chronological JSON cuts + drop sync).
    3.  Stage 3: Precision Video Assembly with dual-mode framing (`1:1` IRL vs. `9:16` Split Screen).
    4.  Stage 4: Audio Sculpting with a 0.30s pre-drop digital silence vacuum and sidechain ducking.
    5.  Stage 5: Ground-truth middle-screen kinetic captions (`GumGumCaption` at 50% vertical center).
    6.  Stage 6: Bulletproof FFmpeg multiplexing (`-map 0:v:0 -map 1:a:0`) and loudness verification.
*   **Two-Mode Framing Router:**
    *   **Mode A (Real-World IRL):** `1:1` (`1080x1080`) center stage with Lanczos scaling.
    *   **Mode B (React / Gameplay with Webcam):** `9:16` (`1080x1920`) split screen (Top `1080x960` facecam, Bottom `1080x960` screen).
*   **Enforced Climax Constraints:** Total cut duration strictly clamped to **50.0s – 90.0s**, strict forward chronology ($t_1 < t_2 < \dots < t_n$), and exact music drop alignment ($T_{\text{impact}} \approx T_{\text{drop}}$).

--------------------------------------------------------------------------------

## Non-Goals

*   **Interactive Manual Scrubbing:** The pipeline runs autonomously via CLI flags without a GUI editor.
*   **Online Episodic Lore Scraping:** Streams do not follow scripted fictional canon; directorial selection relies on stream context, chat hype markers, and acoustic telemetry.
*   **Arbitrary Tri-Screen or Multi-Cam Switching:** Supports single-feed IRL and dual-feed webcam-plus-screen layouts, not broadcast-grade multi-cam switchers.

--------------------------------------------------------------------------------

## Open Questions & Resolved Decisions

*   **Question 1 (Mode Selection Strategy - RESOLVED):** How should stream classification (`irl_1x1` vs. `react_split_9x16`) be determined?
    *   *Decision:* Hybrid resolution with `--stream-type auto|irl|react` CLI option (defaulting to `auto`). In `auto` mode, an empirical keyword heuristic checks filename and metadata (`irl`, `stadium`, `match`, `football`, `vlog`, `outdoor`, `walk`, `travel` -> `irl` / `1:1`; all others default to `react` / `9:16`). Explicit CLI flags (`--stream-type irl` or `--stream-type react`) override heuristic routing.
*   **Question 2 (Webcam Aspect Ratio in Split Screen - RESOLVED):** In the top `1080x960` slot, how should the webcam be cropped?
    *   *Decision:* Crop to fill `9:8` (`1080x960`) with `force_original_aspect_ratio=increase,crop=1080:960` to guarantee edge-to-edge immersion without letterboxing or black pillar bars.
*   **Question 3 (Middle Caption Collision in Split Screen - RESOLVED):** In `9:16` split screen, $Y=960$ is the exact dividing line between the top facecam and bottom gameplay. Where should captions sit?
    *   *Decision:* Layout-aware vertical anchoring: `1:1` IRL centers at `top: 50%` ($Y=540$), while `9:16` split screen anchors at `top: 44%` ($Y=844$), placing captions in the lower margin of the top facecam partition and clearing the $Y=960$ divider seam by 116px.

--------------------------------------------------------------------------------

## Critical User Journeys (CUJs)

### CUJ 1: Real-World IRL Stream (1:1 Ratio)

*   **Given:** A 16:9 video of an outdoor stream (e.g., Speed in a stadium watching a football match).
*   **When:** The user runs `python thousand_sunny/zoro.py --video input/speed_stadium.mp4 --stream-type irl`.
*   **Then:**
    1.  Stage 1 extracts acoustic telemetry and speech tokens.
    2.  Stage 2 constructs the 4 datasets and outputs a 50s-90s forward chronological cut plan aligned to a music drop.
    3.  Stage 3 crops each cut in `1:1` (`1080x1080`) centered on the subject with 50ms in / 160ms out micro-fades.
    4.  Stage 4 applies vocal compression, a 0.3s silence vacuum, and sidechain ducked music.
    5.  Stage 5 burns middle captions at `top: 50%` with Komika Axis font and cycling neon accents.
    6.  Stage 6 outputs verified `1080x1080` MP4 files.

### CUJ 2: Stream React / Gameplay with Webcam (9:16 Split Screen)

*   **Given:** A 16:9 recording of a gaming stream or desktop reaction with a corner webcam.
*   **When:** The user runs `python thousand_sunny/zoro.py --video input/speed_gameplay.mp4 --stream-type react`.
*   **Then:**
    1.  Stage 1 indexes audio energy peaks and dialogue boundaries.
    2.  Stage 2 AI director mines the peak reaction build-up, scream climax, and resolution.
    3.  Stage 3 extracts the webcam into the top `1080x960` partition and the gameplay into the bottom `1080x960` partition of a `1080x1920` canvas.
    4.  Stage 4 clamps scream decibels above `-6 dBFS`, drops the soundtrack during the pre-scream vacuum, and surges on impact.
    5.  Stage 5 burns middle captions without covering the streamer face or critical in-game HUD elements.
    6.  Stage 6 outputs verified `1080x1920` vertical MP4 files.

--------------------------------------------------------------------------------

## Technical Plan (Architecture)

### Architectural Data Flow

```mermaid
flowchart TD
    subgraph S1["STAGE 1: Multimodal Telemetry & Boundary Sniping"]
        A["Stream VOD (MP4/MKV)"] --> B["Dialogue Ingestion & Whisper Micro-ASR"]
        A --> C["AcousticDSP (NumPy 16kHz Energy Sweep)"]
        B & C --> D["BoundarySniper (Snaps cut points to speech pauses)"]
    end

    subgraph S2["STAGE 2: The 4-Dataset AI Director Brain"]
        D --> E["Unified Multimodal Director (Gemini 2.5 Flash / Groq)"]
        F1["Dataset 1: Stream Context & Stakes"] --> E
        F2["Dataset 2: Chat Pulse & Meme Catchphrases"] --> E
        F3["Dataset 3: Micro-Telemetry (Words, Decibels, Cuts)"] --> E
        F4["Dataset 4: Soundtrack Anatomy & Drop Timing"] --> E
        E --> G["Directorial Blueprint (JSON)\nChronological Cuts + Drop Sync (50s-90s)"]
    end

    subgraph S3["STAGE 3: Dual-Mode Video Assembly"]
        G --> H{"Stream Type?"}
        H -->|"Real-World IRL"| I1["1:1 Lanczos Square Stage (1080x1080)"]
        H -->|"React / Gameplay"| I2["9:16 Split Screen (Top: Cam, Bottom: Game)"]
        I1 & I2 --> J["Boundary Micro-Fades (50ms In / 160ms Out)"]
        J --> K["Lossless Concatenation -> assembly.mp4"]
    end

    subgraph S4["STAGE 4: Audio Sculpting & Silence Vacuum"]
        K --> L["Vocal Demux & High-Pass Compression (85Hz, soft-knee)"]
        F4 --> M["BGM Sculpting & Pre-Drop Silence Vacuum (0.3s)"]
        L & M --> N["Adaptive Sidechain Ducking -> master_audio.wav"]
    end

    subgraph S5["STAGE 5: Ground-Truth Middle Captions"]
        K --> O["Word-Level Timing Synchronization"]
        O --> P["Going Merry GumGumCaption Engine\n(Top: 50% Center, Komika Axis, Neon Bloom)"]
        N & P --> Q["Final Masterpiece (output.mp4)"]
    end
```

### 1. Data Injected into the AI (The 4 Datasets)

1.  **Dataset 1: Stream Context & Stakes**
    *   Streamer identity, environment, and situational stakes (e.g., *Speed attending FA Cup final in stadium*, *Kai Cenat room chaos*, *Ranked game clutch*).
2.  **Dataset 2: Chat Pulse & Meme Catchphrases**
    *   Hype markers, chat spam triggers (W / L / KEKW / CHAT IS THIS REAL), and memorable streamer catchphrases.
3.  **Dataset 3: Micro-Telemetry (Dialogue & Acoustic Energy)**
    *   Exact Whisper word timestamps, vocal decibel curves, and scene cut timestamps from FFmpeg `gt(scene,0.25)`.
4.  **Dataset 4: Soundtrack Anatomy (AcousticDSP)**
    *   Track BPM, full duration, and exact drop seconds ($T_{\text{drop}}$) for viral Phonk (e.g., Montagem Kuro Drop 1 at `15.95s`, Drop 2 at `46.65s`) or Brazilian Phonk/Carti beats.

### 2. Directorial Plan Output Format (JSON)

The AI Director responds with a strictly validated JSON structure:

```json
{
  "title": "Speed Stadium Chaos: Climax Reaction",
  "narrative_arc": "Stadium Entrance -> Tension Build -> Pre-Drop Inhale -> Peak Scream Climax -> Aftermath",
  "stream_type": "irl",
  "chosen_music_track": "Montagem Kuro",
  "chosen_music_start_offset_sec": 0.0,
  "video_impact_timestamp_sec": 46.65,
  "rationale": "Chronological 65s escalation: building crowd tension directly into Drop 2 at 46.65s on peak reaction scream.",
  "shots": [
    {
      "shot_id": "01_entrance",
      "start_sec": 12.40,
      "end_sec": 18.20,
      "speaker": "Speed",
      "text": "Look at the stadium right now!",
      "emotional_frequency": "BUILDUP",
      "gold_keyphrase": "STADIUM"
    },
    {
      "shot_id": "05_silence_vacuum",
      "start_sec": 44.50,
      "end_sec": 46.65,
      "speaker": "Speed",
      "text": "[PRE-DROP SILENCE VACUUM - Crowd breath pause]",
      "emotional_frequency": "VACUUM",
      "gold_keyphrase": ""
    },
    {
      "shot_id": "06_scream_climax",
      "start_sec": 46.65,
      "end_sec": 54.00,
      "speaker": "Speed",
      "text": "[PEAK SCREAM REACTION DROP]",
      "emotional_frequency": "CLIMAX",
      "gold_keyphrase": "GOAL"
    }
  ]
}
```

### 3. Stage 3 Video Slicing & Dual-Mode Framing

*   **Mode A (Real-World IRL - `1:1`):**
    *   Filter: `crop=ih:ih:(iw-ih)/2:0,scale=1080:1080:flags=lanczos,fps=30`
    *   Active subject tracking via `yolov8n-face` adjusts the horizontal crop center `X` with a `1€` smoothing filter.
*   **Mode B (React / Gameplay with Webcam - `9:16 Split Screen`):**
    *   Identifies webcam coordinates `(wx, wy, ww, wh)` via `detect_webcam_corner` or splits video into dual 1080x960 panes.
    *   Top panel: Crops webcam and scales to `1080x960`.
    *   Bottom panel: Crops main screen/gameplay and scales to `1080x960`.
    *   Stacks panels vertically into `1080x1920`.
*   **Boundary Micro-Fades:** Each cut receives `50ms` audio fade-in and `160ms` audio fade-out (`afade=t=in:st=0:d=0.05,afade=t=out:st=dur-0.16:d=0.16`).

### 4. Stage 4 Audio Sculpting

*   **Vocal Channel:** Demuxed, high-pass filtered at 85 Hz, soft-knee compressed above `-6 dBFS` with brickwall limiter (`alimiter=limit=0.92:attack=2:release=50`).
*   **Soundtrack Channel:**
    *   Dialogue volume ducked to `0.30x` (`-20 dBFS` mean).
    *   Pre-Drop Silence Vacuum: 0.30s before the impact timestamp ($T_{\text{impact}} - 0.30\text{s} \to T_{\text{impact}}$), music and ambient gain drop to near-zero (`0.015x`).
    *   Impact Surge: At $T_{\text{impact}}$, music surges to full volume.
*   **Mastering:** Mixed via `amix=inputs=2:duration=first:normalize=0` with `alimiter=limit=0.95`.

### 5. Stage 5 Ground-Truth Middle Captions (`GumGumCaption`)

*   **Position:** Layout-aware vertical positioning:
    *   `1:1` IRL Mode: `top: 50%` (`captionYPercent: 50`), exactly centered on the square canvas.
    *   `9:16` Split-Screen Mode: `top: 44%` (`captionYPercent: 44`), placed in the lower margin of the top facecam partition, clearing the $Y=960$ divider seam.
*   **Typography & Styling:**
    *   Font: `Komika Axis` (900 bold, upright).
    *   Line 1: 38px pure white (`#FFFFFF`).
    *   Line 2: 50px rotating neon accents (`#FF2A4D`, `#00FF66`, `#2563EB`, `#FFD700`, `#00E5FF`, `#FF007F`, `#FF6B00`, `#8B5CF6`).
    *   Non-dialogue action/climax shots (`[PRE-DROP SILENCE VACUUM]`, `[PEAK SCREAM]`) remain uncaptioned.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Memory Efficiency:** Coarse-to-fine acoustic indexing processes multi-hour VOD audio in 16kHz mono stem sweeps with <100 MB RAM, eliminating Groq 25 MB payload limits and memory crashes.
*   **Execution Time:** Pre-clustering reaction zones allows targeted Micro-ASR only on candidate windows (60s-90s), completing clipping within <60s per clip.
*   **Audio Safety:** Scream spikes are clamped below -6 dBFS by brickwall limiting to prevent mobile audio distortion.
*   **Video Quality:** H.264 CRF 18 with 320k AAC 48kHz stereo master audio.

--------------------------------------------------------------------------------

## Verification Plan

*   **Syntax & Imports:** `verify_codebase_integrity.py` audits syntax across all files and verifies core module imports including `thousand_sunny.zoro`.
*   **Unit Tests:** Contract test in `verify_codebase_integrity.py` verifies stream mode resolution (`auto`, `irl`, `react`), aspect ratio routing (`1:1` vs `9:16`), caption vertical positioning ($Y=50\%$ vs $Y=44\%$), and 0.30s silence vacuum configuration.
*   **Real-Time Stream Verification:** Render `input/speed_stream.mp4` via `zoro.py` and verify:
    1. Output geometry matches target aspect ratio (`1080x1080` for 1:1, `1080x1920` for 9:16).
    2. Audio stream is mastered at 48kHz with valid EBU R128 loudness.
    3. Kinetic subtitles render without intersecting layout seams.

--------------------------------------------------------------------------------

## Alternatives Considered

### Alternative A: Uniform 9:16 Center Crop for All Stream Content
*   **Pros:** Simpler code path; only one aspect ratio to maintain.
*   **Cons:** Severely degrades gameplay reactions by cutting off either the game action or the webcam face.
*   **Reason for Rejection:** Rejected by author: Gaming and reaction content requires split-screen representation to retain visual context.

### Alternative B: Bottom-Screen Captions for Livestreams
*   **Pros:** Traditional subtitling placement.
*   **Cons:** Obscured by TikTok, YouTube Shorts, and Instagram Reels interface overlays (like buttons, comments, audio discs, and descriptions).
*   **Reason for Rejection:** Rejected by author: Middle captions (`top: 50%`) prevent UI button collisions and match viral short-form retention standards.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Files to be Modified / Created

1.  **`thousand_sunny/zoro.py`**:
    *   *Rationale:* Update `ZoroStreamEngine` to mirror `LuffyAnimeEngine`'s exact 5-stage pipeline, integrating the 4-Dataset AI Director, audio sculpting with the 0.3s silence vacuum, middle captions at `top: 50%`, and the `1:1` vs. `9:16` split-screen framing router.
2.  **`thousand_sunny/sunny.py`**:
    *   *Rationale:* Update `run_influencer_flow` to pass `--stream-type irl|react|auto` to `ZoroStreamEngine`.
3.  **`thousand_sunny/core/split_screen.py`**:
    *   *Rationale:* Ensure `SplitScreenFormatter` supports clean `1080x960` top/bottom stack geometry with 50ms/160ms micro-fade boundaries.
4.  **`thousand_sunny/verify_codebase_integrity.py`**:
    *   *Rationale:* Add test case verifying Zoro's 4-Dataset prompt generation, drop placement math, and dual-mode framing router (`1:1` vs `9:16`).
