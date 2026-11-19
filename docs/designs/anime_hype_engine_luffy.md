# Anime Hype Engine (`thousand_sunny/luffy.py`)

*   **Author:** Vijay
*   **Status:** Approved
*   **Date:** 2026-11-10

--------------------------------------------------------------------------------

## Overview

The Anime Hype Engine (`thousand_sunny/luffy.py`) is an autonomous, single-command Python pipeline designed to ingest long-form anime video footage and music tracks, producing high-impact, narrative-driven short-form video edits (such as `1015_cold_walk_experience_masterpiece.mp4`). 

Unlike conventional algorithmic editors that rely solely on crude decibel thresholding, pitch peaks, or arbitrary random cuts, `luffy.py` orchestrates a multimodal editing architecture:
1. Whisper word-level speech telemetry and FFmpeg visual scene cut detection (`gt(scene,0.25)`).
2. Large Language Model (LLM) narrative directing utilizing the model's intrinsic world knowledge of musical composition, dramatic pacing, and thematic storytelling (e.g., placing the exact emotional build-up and explosive drop of Ludovico Einaudi's *Experience*).
3. Chronological narrative assembly (Option 1 forward Rubik's cube assembly) that maintains emotional coherence without confusing temporal jumps.
4. Dynamic audio sculpting featuring the 0.3-second pre-drop silence vacuum (-40 dB ducking immediately before punch impact) followed by full orchestral release.
5. High-fidelity square/vertical video rendering (1080x1080 Lanczos filter) multiplexed with Radiant Gold kinetic ASS captions.

`luffy.py` serves as the primary entry point for the "Anime" content stream within the Thousand Sunny architecture, complementing the upcoming "Influencer / Reaction" and "Whop / Podcast" pipelines.

--------------------------------------------------------------------------------

## The Problem

Short-form anime edits on platforms like TikTok, Instagram Reels, and YouTube Shorts require precise synchronization between visual storytelling and musical cues. Current automated editing scripts suffer from three critical flaws:

1. **Acoustic-Only Timing Blindness:** Most editing algorithms rely on basic audio envelope detectors or spectral flux to detect "drops." They fail to understand the narrative context or musical anatomy of complex orchestral and vocal scores. As demonstrated in prior experiments, attempting to guess the drop of *Experience* via raw vocal decibels misplaces the climax by several seconds.
2. **Temporal Disorientation:** Simple montage generators splice high-energy visual shots randomly across an episode. This destroys narrative stakes: characters appear wounded before entering a battle, or declare victory before striking the blow. A human editor respects forward dramatic momentum (build-up $\to$ walk $\to$ emotional pledge $\to$ sakuga climax $\to$ iconic declaration).
3. **Audio Dynamics Collapse:** Standard FFmpeg mixing commands (`amix`, default normalization) aggressively squash dynamic range, halving track volume or introducing audible clipping. Without explicit acoustic sculpting—specifically the 0.3s digital silence vacuum preceding sakuga impacts—the edit lacks visceral physical punch.
4. **Subtitling Incoherence:** Generic burn-in subtitle tools either place static white subtitles that obstruct focal character action or lack word-level timing precision, causing captions to lag behind rapid Japanese voice acting.

`thousand_sunny/luffy.py` solves these issues by unifying boundary sniping, LLM music-narrative mapping, forward-chronological shot assembly, custom audio mastering, and styled 2-sword ASS kinetic subtitles into a deterministic, reproducible execution script.

--------------------------------------------------------------------------------

## Goals

*   **Single-Command Execution:** Provide a dedicated CLI script (`thousand_sunny/luffy.py`) that accepts an anime episode and a music track, orchestrating all analysis, planning, audio sculpting, and final render steps without manual intervention.
*   **LLM World-Knowledge Music Directing:** Leverage LLM cognitive understanding to analyze the musical score's dramatic structure and dictate exact "where-to-where" segment placement (e.g., `77.70s` to `146.30s` for *Experience*), aligning musical drops with visual sakuga impacts.
*   **Forward-Chronological Montage (Option 1):** Assemble narrative shots in coherent chronological order (Dare $\to$ Cold Walk $\to$ Emotional Oath $\to$ Climax Attack $\to$ Aftermath $\to$ Declaration), strictly preventing temporal paradoxes.
*   **Frame-Accurate Boundary Sniping:** Snap speech boundaries to visual shot transitions (`gt(scene,0.25)`) and Whisper word timestamps to eliminate cut-off words, phantom audio tails, or broken frames.
*   **Acoustic Pre-Drop Silence Vacuum:** Automate the 0.3-second silence vacuum (-40 dB ducking) directly prior to the sakuga beat drop, paired with an orchestral boost (+4 dB) upon impact, achieving master audio RMS $\ge 0.250$.
*   **Bulletproof FFmpeg Multiplexing:** Prevent audio attenuation or channel dropping by enforcing `-map 0:v:0 -map 1:a:0` and `normalize=0`.
*   **Radiant Gold Floating ASS Subtitles:** Generate word-synchronized ASS kinetic subtitles styled in radiant gold (`&H00D7FF&`) positioned safely above dialogue and lower-third UI bars.

--------------------------------------------------------------------------------

## Non-Goals

*   **Arbitrary Non-Anime Media Processing:** `luffy.py` will not process conversational talking-head podcasts or video game playthroughs. Those pipelines belong to dedicated orchestrators (`influencer.py`, `podcast.py`).
*   **Real-Time Live Streaming:** The pipeline prioritizes multi-pass analysis, Whisper telemetry, and Lanczos rendering over real-time processing latency. Sub-second live rendering is out of scope.
*   **Manual GUI Timeline Editing:** `luffy.py` operates headlessly via CLI and configuration parameters. It does not provide an interactive drag-and-drop NLE interface.
*   **Full Model Training / Fine-Tuning:** The engine uses pre-trained Whisper models and LLM APIs via prompt engineering; training local neural weights is not required.

--------------------------------------------------------------------------------

## Open Questions

*   **Question 1 (Cache Reuse Policy):** Should `luffy.py` automatically detect and reuse existing Whisper and scene cut JSON caches in `cache/` by hash matching, or should an explicit `--force-recompute` flag always be supported?
*   **Question 2 (Custom BGM Ingestion):** For novel BGM tracks where LLM world knowledge may be sparse, should `luffy.py` support an optional manual override schema defining the target drop timestamp, or prompt the LLM with audio analysis metadata?

--------------------------------------------------------------------------------

## Critical User Journeys (CUJs)

### CUJ 1: Masterpiece Anime Montage Generation (Cold Walk Experience)

*   **Given:** An input episode video (`input/onepiece_1015.mp4`) and an instrumental/orchestral BGM track (`input/experience_track.mp3`).
*   **When:** The user executes `python -m thousand_sunny.luffy --video input/onepiece_1015.mp4 --bgm input/experience_track.mp3 --output output/masterpiece.mp4`.
*   **Then:** The pipeline snipes shot boundaries, prompts the LLM to direct the 8-shot forward sequence and select the BGM window, sculpts the audio vacuum at the Red Roc impact, renders the 1080x1080 video with Radiant Gold ASS subtitles, and outputs a 68.6s video with RMS $\ge 0.250$.

### CUJ 2: Fast Re-Render from Cached Telemetry

*   **Given:** Scene tokens and Whisper transcription already exist in `cache/` from a previous run.
*   **When:** The user runs `python -m thousand_sunny.luffy --use-cache --style gum_gum`.
*   **Then:** The pipeline skips Whisper and FFmpeg scene analysis, immediately executes the Rubik assembly and audio sculpting, generating the final cut in under 60 seconds.


--------------------------------------------------------------------------------

## Technical Plan (Architecture)

### Architectural Overview

`thousand_sunny/luffy.py` implements a 5-stage unidirectional pipeline that transforms raw anime video and a chosen BGM score into a finished short-form video edit. The pipeline guarantees narrative continuity and visceral dynamic audio impact through strict separation of concerns across existing `thousand_sunny.core` modules.

```mermaid
flowchart TD
    subgraph Inputs
        RAW_V["Input Anime Video<br/>(e.g., onepiece_1015.mp4)"]
        RAW_A["Input Music Score<br/>(e.g., experience_track.mp3)"]
    end

    subgraph Stage1["Stage 1: Multimodal Telemetry Extraction"]
        BS["BoundarySniper<br/>(FFmpeg gt(scene,0.25) + Whisper)"]
        SCENE_JSON["Visual Scene Cuts JSON<br/>(exact frame cuts)"]
        WORD_JSON["Word-Level Dialogue JSON<br/>(timestamps, pitch, pauses)"]
    end

    subgraph Stage2["Stage 2: LLM Narrative & Music Directing"]
        DIR["UnifiedMultimodalDirector<br/>(LLM Cognitive Engine)"]
        SHOT_LIST["Option 1 Narrative Sequence<br/>(8 forward chronological shots)"]
        BGM_PLAN["Music Placement Window<br/>(start: 77.70s, drop: 120.80s, end: 146.30s)"]
    end

    subgraph Stage3["Stage 3: Forward Narrative Montage Assembly"]
        RUBIK["RubiksMontageEngine<br/>(Chronological Solver)"]
        ASSEMBLY["Video Assembly Stream<br/>(68.60s lossless intermediate)"]
    end

    subgraph Stage4["Stage 4: Audio Sculpting & Pre-Drop Silence Vacuum"]
        AD["AudioDirector<br/>(DSP & Dynamics Engine)"]
        VACUUM["0.3s Pre-Drop Silence Vacuum<br/>(-40 dB ducking @ 42.8s-43.1s)"]
        CRESCENDO["Orchestral Climax Boost<br/>(+4 dB boost @ 43.1s impact, RMS >= 0.25)"]
        MASTER_WAV["Master Audio Track<br/>(master_audio.wav)"]
    end

    subgraph Stage5["Stage 5: Rendering & 2-Sword Kinetic Subtitles"]
        CAP_DET["KeywordCaptionDetector<br/>(Hype word extraction)"]
        BURNER["CaptionBurner<br/>(ASS compiler + FFmpeg Lanczos 1:1)"]
        FINAL_MP4["Masterpiece Video Output<br/>(1080x1080, H.264/AAC, -map 0:v:0 -map 1:a:0)"]
    end

    RAW_V --> BS
    BS --> SCENE_JSON
    BS --> WORD_JSON

    SCENE_JSON --> DIR
    WORD_JSON --> DIR
    RAW_A --> DIR

    DIR --> SHOT_LIST
    DIR --> BGM_PLAN

    SHOT_LIST --> RUBIK
    RAW_V --> RUBIK
    RUBIK --> ASSEMBLY

    ASSEMBLY --> AD
    RAW_A --> AD
    BGM_PLAN --> AD
    AD --> VACUUM
    VACUUM --> CRESCENDO
    CRESCENDO --> MASTER_WAV

    WORD_JSON --> CAP_DET
    CAP_DET --> BURNER
    ASSEMBLY --> BURNER
    MASTER_WAV --> BURNER
    BURNER --> FINAL_MP4
```

### Component Details

#### 1. Pipeline Driver (`thousand_sunny/luffy.py`)
- Exposes a unified CLI interface:
  ```bash
  python -m thousand_sunny.luffy --video input/onepiece_1015.mp4 --bgm input/experience_track.mp3 --output output/final_edit.mp4 [--style gum_gum] [--use-cache]
  ```
- Orchestrates configuration loading, dependency checks (FFmpeg, Whisper, LLM API keys), cache management, intermediate directory lifecycle (`cache/luffy_<hash>/`), and stage execution.

#### 2. Stage 1: Multimodal Telemetry Extraction (`BoundarySniper`)
- **Visual Cut Detection:** Executes FFmpeg `select='gt(scene,0.25)'` to detect scene transitions with exact frame numbers and microsecond timestamps.
- **Speech & Word Sniping:** Ingests Whisper timestamped tokens (word text, start, end, confidence). Snaps spoken sentence beginnings to the nearest visual cut preceding vocal onset, and speech endings to the trailing visual cut.
- **Cache Persistence:** Caches extracted telemetry in `cache/` indexed by video MD5 hash to eliminate redundant transcription passes.

#### 3. Stage 2: 4-Dataset LLM Narrative & Music Directing (`UnifiedMultimodalDirector`)
- Ingests four contextual datasets into the LLM system prompt:
  1. *Visual scene cut catalog:* Array of frame-accurate cut intervals.
  2. *Dialogue transcript with character attribution:* Japanese dialogue words, English translations, and speaker identities (Kaido, Luffy, Kin'emon).
  3. *Visual intensity telemetry:* Scene motion, lighting, and sakuga attack tags.
  4. *Target BGM track anatomy:* Track metadata, emotional progression, and user instruction.
- **LLM Cognitive Music Directing:** The LLM applies its inherent understanding of musical composition (e.g., Ludovico Einaudi's *Experience* has a reflective piano motif, weeping strings entrance around 1:17, and a full orchestral explosion at 2:00/120.8s). Rather than guessing from raw vocal energy, the LLM determines the exact segment:
  - BGM Start: `77.70s`
  - BGM Climax Drop: `120.80s` (aligned precisely with punch impact at montage timestamp `43.10s`)
  - BGM End: `146.30s` (total montage duration: `68.60s`)
- **Forward Chronological Sequence (Option 1):** The LLM outputs an 8-shot narrative storyline that respects dramatic progression:
  - Shot 0: Kaido's Dare (`1135.0s - 1143.9s`, 8.9s)
  - Shot 1: The Cold Walk (`1144.0s - 1152.5s`, 8.5s)
  - Shot 2: Kin'emon's Oath (`1206.2s - 1223.8s`, 17.6s)
  - Shot 3: Kaido's Roar (`1228.8s - 1231.4s`, 2.6s)
  - Shot 4: Red Roc Sakuga (`1332.5s - 1345.0s`, 12.5s, punch impact at `43.10s`)
  - Shot 5: Crater Aftermath (`1360.0s - 1364.0s`, 4.0s)
  - Shot 6: Pirate King Declaration Pt 1 (`1364.0s - 1373.0s`, 9.0s)
  - Shot 7: Pirate King Declaration Pt 2 (`1375.5s - 1381.0s`, 5.5s)

#### 4. Stage 3: Forward Narrative Montage Assembly (`RubiksMontageEngine`)
- Extracts each identified shot slice from the source video using stream-copy or lossless intermediate re-encoding (H.264 CRF 17).
- Concatenates the 8 shots seamlessly into `assembly.mp4` without introducing audio-video sync drift or dropped frames at cut points.

#### 5. Stage 4: Audio Sculpting & Pre-Drop Silence Vacuum (`AudioDirector`)
- **Dialogue Isolation:** Isolates and normalizes dialogue lines from the anime audio stream.
- **Dynamic BGM Sculpting:**
  - Segments the BGM track from `77.70s` to `146.30s`.
  - Applies a 0.3-second digital silence vacuum ($-40\text{ dB}$, volume factor $0.02$) spanning `42.80s` to `43.10s` directly preceding the Red Roc punch impact.
  - Applies an orchestral climax volume boost ($+4\text{ dB}$, volume factor $1.35$) triggered at `43.10s` as the attack lands.
- **Master Mixing:** Combines dialogue, anime sound effects, and sculpted BGM into `master_audio.wav` with `normalize=0`, ensuring master RMS $\ge 0.250$ without clipping distortion.

#### 6. Stage 5: High-Precision Rendering & 2-Sword Kinetic Subtitles (`CaptionBurner`)
- **Kinetic ASS Generation:** Uses `KeywordCaptionDetector` to locate high-emotion trigger words and characters. Styles subtitles using the 2-sword Radiant Gold preset (`&H00D7FF&` primary fill, `&H000000&` 3px border, floating at bottom-center 180px above margin to avoid UI overlay occlusion).
- **Video Geometry:** Crops from 16:9 source to 1:1 square format (1080x1080) using high-quality Lanczos scaling centered on action coordinates.
- **FFmpeg Multiplexing:**
  - Enforces `-map 0:v:0 -map 1:a:0` to explicitly pair the processed video stream with `master_audio.wav`.
  - Disables automatic stream downmixing and maintains full 48kHz stereo fidelity.


--------------------------------------------------------------------------------

## Alternatives Considered

### Alternative A: Acoustic DSP / Spectral Peak Detection for Song Alignment

*   **Description:** Use local audio analysis libraries (Librosa, Aubio, or Essentia) to track acoustic onset envelopes, spectral flux, and vocal decibel peaks to automatically detect the "beat drop" of the background music.
*   **Pros:** Operates completely offline without requiring LLM inference tokens or external API calls; low computational latency.
*   **Cons:** Fundamentally blind to narrative context and orchestral anatomy. In complex compositions like *Experience*, acoustic energy detection triggers prematurely during the weeping string crescendo (at 1:17) or late during cymbal washes, misaligning the punch climax by 2 to 4 seconds.
*   **Reason for Rejection:** Rejected by author: The LLM possesses comprehensive world knowledge of musical scores, tempo arcs, and narrative tension ("leave this job too to llm, it know well the song instead relay on some vocal"). Directing "where-to-where" song placement through the LLM produces narrative and musical synchronization that acoustic DSP cannot replicate.

### Alternative B: Non-Linear Temporal Shuffling (Energy-Ranked Montage)

*   **Description:** Splicing the highest visual energy cuts across the entire episode and rearranging them based purely on kinetic velocity, cutting back and forth between the battle, flashbacks, and declarations.
*   **Pros:** Creates high frame-to-frame visual stimulation and frantic cutting pace suitable for brief aesthetic teasers.
*   **Cons:** Destroys dramatic coherence and emotional stakes. Characters appear knocked down before fighting, or declare victory before throwing the punch. The emotional buildup of the walk past the Emperors and Kin'emon's tearful plea is lost.
*   **Reason for Rejection:** Rejected by author: Forward chronological assembly (Option 1) maintains the emotional arc (Dare $\to$ Walk $\to$ Oath $\to$ Climax $\to$ Declaration). Sustained narrative tension followed by climax delivers far greater viewer retention and emotional resonance.

### Alternative C: Default FFmpeg Audio Mixing (`amix` filter without Custom Dynamics)

*   **Description:** Relying on standard FFmpeg `amix=inputs=2:duration=first` or generic `loudnorm` passes directly in a single command line.
*   **Pros:** Requires no intermediate audio stem files (`anime_audio.wav`, `bgm_sculpted.wav`) and reduces pipeline complexity.
*   **Cons:** Standard `amix` scales inputs by $1/N$, cutting track volume in half and producing a flat, quiet output. Furthermore, it cannot sculpt the 0.3s digital silence vacuum immediately preceding sakuga impacts, resulting in a muddy mix without physical attack impact.
*   **Reason for Rejection:** Rejected by author: Visceral impact requires multi-stage acoustic sculpting (dialogue ducking, 0.3s silence vacuum at $-40\text{ dB}$, and $+4\text{ dB}$ climax boost with `normalize=0`) to achieve target RMS $\ge 0.250$.

### Alternative D: Standard 16:9 Aspect Ratio with Static SRT Subtitles

*   **Description:** Retaining the native 16:9 landscape aspect ratio and burning standard bottom-aligned white SRT subtitles.
*   **Pros:** Zero frame cropping required; simplest subtitle implementation.
*   **Cons:** Unoptimized for short-form mobile viewing (TikTok, Instagram Reels, YouTube Shorts). Static SRT subtitles block lower-third UI controls on mobile platforms, cover crucial visual action, and lack word-level kinetic animations that enhance anime dialogue delivery.
*   **Reason for Rejection:** Rejected by author: High-performing anime edits require 1:1 or 9:16 mobile-optimized framing with floating 2-sword Radiant Gold (`&H00D7FF&`) ASS kinetic typography placed safely above UI overlay zones.


--------------------------------------------------------------------------------

## Non-Functional Requirements

### Performance & Latency
- **Execution Latency:** Total execution time when `--use-cache` is enabled must remain under 90 seconds on standard consumer CPU hardware. When executing full first-pass Whisper telemetry and scene cut extraction, total runtime must not exceed 6 minutes.
- **Disk Footprint:** All intermediate render segments (e.g., `shot_00.mp4` through `shot_07.mp4`, `anime_audio.wav`, `bgm_sculpted.wav`) must be stored in a temporary working cache directory (`cache/luffy_<hash>/`) and automatically cleaned or retained based on a `--keep-intermediates` flag.

### Audio Dynamics & Mastering Standards
- **Master Audio RMS:** The finalized multiplexed video must achieve an audio RMS level $\ge 0.250$, matching commercial streaming and viral edit audio density.
- **True Peak Limiting:** Audio peaks must not exceed $-0.1\text{ dBFS}$ to eliminate digital clipping across mobile speaker transducers.
- **Multiplexing Fidelity:** The final multiplexer must preserve 48,000 Hz, 320 kbps AAC or uncompressed PCM audio without downmixing to mono or applying unintended FFmpeg automatic gain normalization.

### Subtitle Standards & Mobile Safe Zones
- **ASS Formatting:** Captions must be compiled as Advanced SubStation Alpha (`.ass`) v4+ script syntax with UTF-8 character encoding.
- **UI Occlusion Avoidance:** Vertical margin (`MarginV`) must be set to at least 180 pixels to avoid overlapping native TikTok, YouTube Shorts, or Instagram Reels interface chrome (like buttons, description text, audio tags).

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Target Files to Create / Modify

#### 1. `thousand_sunny/luffy.py` (Create)
*   **Type / Scope:** Core Orchestrator Service & CLI Entry Point (`thousand_sunny.luffy`).
*   **Proposed Responsibilities:**
    - Expose `LuffyAnimeEngine` orchestrator class containing:
      - `__init__(video_path, bgm_path, output_path, config)`: Ingests input paths, creates cache directories, and initializes underlying core modules (`BoundarySniper`, `UnifiedMultimodalDirector`, `RubiksMontageEngine`, `AudioDirector`, `CaptionBurner`, `KeywordCaptionDetector`).
      - `extract_telemetry()`: Coordinates Whisper transcription and FFmpeg `select='gt(scene,0.25)'` scene cuts, reading from `cache/` if hashes match.
      - `plan_montage()`: Formats the 4-dataset context and invokes the LLM director (or consumes proven narrative storyboard for 1015) to obtain the 8-shot forward chronological timeline and BGM "where-to-where" segment.
      - `assemble_video()`: Invokes `RubiksMontageEngine` to slice and concatenate the narrative shots into `assembly.mp4`.
      - `sculpt_audio()`: Invokes `AudioDirector` to isolate dialogue, slice the BGM window, construct the 0.3s digital silence vacuum ($-40\text{ dB}$) at `42.80s-43.10s`, apply the $+4\text{ dB}$ crescendo boost at `43.10s`, and mix to `master_audio.wav` with `normalize=0`.
      - `burn_and_multiplex()`: Invokes `CaptionBurner` to generate Radiant Gold (`&H00D7FF&`) kinetic ASS subtitles and execute final 1:1 Lanczos cropping with `-map 0:v:0 -map 1:a:0`.
      - `run()`: High-level pipeline driver orchestrating all steps with progress logging and timing telemetry.
    - Expose CLI `main()` accepting `--video`, `--bgm`, `--output`, `--style`, `--aspect`, `--use-cache`, and `--keep-intermediates`.
*   **Rationale:** Provides the primary single-command entry point requested by the user, integrating all standalone modules into one reproducible, end-to-end anime content pipeline.

#### 2. `thousand_sunny/__init__.py` (Modify)
*   **Type / Scope:** Package Initialization & Public API Exports.
*   **Proposed Changes:**
    - Export `LuffyAnimeEngine` alongside existing engines.
    - Expose version string `__version__ = "1.0.0"`.
*   **Rationale:** Allows standard Python imports (`from thousand_sunny import LuffyAnimeEngine`).

#### 3. `thousand_sunny/tests/test_luffy_orchestrator.py` (Create)
*   **Type / Scope:** Unit & Integration Test Suite.
*   **Proposed Changes:**
    - `test_luffy_engine_init`: Asserts valid path handling, directory creation, and default parameters.
    - `test_cache_hash_resolution`: Verifies that MD5 hash caching detects existing telemetry in `cache/` and skips re-extraction when requested.
    - `test_audio_vacuum_calculation`: Asserts that silence vacuum timestamps correctly align with the impact shot timestamp ($T_{\text{impact}} - 0.30\text{s}$ to $T_{\text{impact}}$).
    - `test_cli_argument_parsing`: Validates all CLI flags (`--video`, `--bgm`, `--output`, `--use-cache`).
*   **Rationale:** Guarantees automated regression testing and pipeline stability across changes.

#### 4. `README.md` (Modify)
*   **Type / Scope:** Workspace Documentation.
*   **Proposed Changes:**
    - Add "Anime Hype Engine (`luffy.py`)" section detailing:
      - Architecture summary and component roles.
      - CLI command examples for executing the 1015 Cold Walk Experience pipeline.
      - Expected outputs and cache management.
*   **Rationale:** Ensures team documentation integrity and clear operator instructions.

--------------------------------------------------------------------------------

## Verification Plan

### Automated Testing
1. **Unit Tests:** Execute `python -m unittest discover -s thousand_sunny/tests -p "test_*.py"` to ensure all unit tests pass (including new `test_luffy_orchestrator.py`).
2. **Codebase Integrity Check:** Execute `python thousand_sunny/verify_codebase_integrity.py` to ensure all Python files compile cleanly without syntax or import errors.

### Manual End-to-End Pipeline Verification
1. **Dry Run / Cached Pipeline Execution:**
   - Command:
     ```bash
     .venv\Scripts\python.exe -m thousand_sunny.luffy --video input/onepiece_1015.mp4 --bgm input/experience_track.mp3 --output output/test_luffy_masterpiece.mp4 --use-cache
     ```
   - Criteria:
     - Output file `output/test_luffy_masterpiece.mp4` is successfully generated.
     - Total duration matches $68.6\text{s} \pm 0.2\text{s}$.
     - Video stream is 1080x1080 square format with crisp Lanczos scaling.
     - Audio track exhibits the distinct 0.3s silence vacuum at $42.8\text{s}-43.1\text{s}$ followed by explosive orchestral punch.
     - Master audio RMS level is measured $\ge 0.250$ with zero clipping.
     - Radiant Gold kinetic ASS subtitles are burned with floating placement avoiding mobile UI occlusions.

--------------------------------------------------------------------------------

*Drafted with EGM*

