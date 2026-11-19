# Podcast & Whop Content Engine (`thousand_sunny/sanji.py`)

*   **Author:** Vijay
*   **Status:** Approved
*   **Date:** 2026-11-16

--------------------------------------------------------------------------------

## Overview

`thousand_sunny/sanji.py` is the Content Type 3 (Podcasts, Interviews, Whop Courses & Reaction Videos) orchestrator.

It replicates the six-stage architecture of `thousand_sunny/luffy.py` (`telemetry -> AI director -> visual framing -> audio mastering -> captions -> multiplexing`), but solves conversational and screen-based challenges by directly reusing existing modules from `thousand_sunny/core`:
1.  **Face Tracking (1:1 Ratio):** Directly reuses `thousand_sunny/core/split_screen.py` (`PodcastFramingRenderer`, `build_scene_timeline` with a 1.2s speaker debounce, instant jump cuts, and `OneEuroFilter` head-centering).
2.  **Split-Screen Reactions:** Directly reuses `thousand_sunny/core/split_screen.py` (`WebcamSplitRenderer` with 4-corner webcam detection, top dashboard/gameplay, bottom facecam zoom, 4px divider, and static camera coordinates).
3.  **Remotion `GumGumCaption` Engine:** Directly reuses `thousand_sunny/core/caption_burner.py` and `thousand_sunny/remotion/src/Composition.tsx` (`KOMIKAX_.ttf`, 2-line spring pop scale, rotating neon accent colors).
4.  **Local-Only AI Directing:** Uses local Whisper transcripts and `AcousticDSP` decibel telemetry, bypassing online internet scraping.
5.  **Soundtrack Sourcing & Speech Ducking:** Uses `luffy.py`'s `scout_and_download_song` with `MusicMixer` continuous speech ducking (`-14 LUFS` ceiling) as the primary audio architecture.

--------------------------------------------------------------------------------

## The Problem

`luffy.py`'s anime pipeline fails on podcasts and Whop content for four reasons:

1.  **No Online Canon:** Private Whop courses and podcasts have no public Reddit or fandom summaries. `luffy.py`'s `HivemindScout` hallucinates or fails. Directing must rely entirely on local dialogue and vocal decibel energy.
2.  **Static 1:1 Center Crop Fails:** In two-speaker podcasts, static center cropping cuts off both speakers sitting across a table. In Whop dashboard tutorials or gaming streams, a single crop cuts off either the speaker's face or the screen they are discussing.
3.  **Caption Visual Capabilities:** Standard ASS subtitles lack dynamic React spring-scale transforms, per-word styling, and multi-layer glow drop shadows. Conversational video requires the Remotion Option B `GumGumCaption` component.
4.  **Music Drops Mask Dialogue:** Unmodulated beat drops overpower continuous speech explanations. BGM must duck under voice while reserving beat drops for natural speaker pauses.

--------------------------------------------------------------------------------

## Goals

*   **Architectural Parity with `luffy.py` (Conventions, Caching, and Audio Mastering):** Keep the same six stages, CLI argument naming conventions, caching scheme, and FFmpeg multiplexing (`-map 0:v:0 -map 1:a:0`).
*   **Active Face Tracking (1:1 1080x1080):**
    *   Directly reuse `thousand_sunny/core/split_screen.py` (`PodcastFramingRenderer`, `build_scene_timeline`, `allow_split=False`).
    *   Apply `speaker_debounce = 1.2s` to eliminate camera fluttering from breaths or mic bleed.
    *   Calibrate spatial seating during solo speaker turns; execute instant jump cuts between active speakers ($N \le 2$).
    *   Fall back to a centered wide two-shot crop if confidence is low, $N \ge 3$, or diarization is tokenless.
    *   Use `OneEuroFilter` smoothing (`face_tracker.py`) for single-speaker motion.
*   **Static Split Screen for Reactions & Dashboards:**
    *   Directly reuse `thousand_sunny/core/split_screen.py` (`WebcamSplitRenderer`) for gameplay or Whop dashboard walkthroughs with corner webcams.
    *   Lock camera coordinates `(top_x1, bot_x1)` and `(cam_cx, cam_cy)` to eliminate jitter.
    *   Separate panels with a 4px white dividing seam.
*   **Remotion `GumGumCaption` Default:**
    *   Set `--caption-engine remotion` and `--style gum_gum` as the default.
    *   Render via Remotion Option B / Playwright Chromium (`Composition.tsx` + `KOMIKAX_.ttf`).
    *   Apply 2-line spring pop animations (`damping: 12, stiffness: 200`) and rotating neon colors.
    *   Position captions dynamically: `captionYPercent = 74` for 1:1 square video; `captionYPercent = 42` (lower third of upper panel) for 9:16 stacked split-screen.
*   **Local Telemetry AI Directing:**
    *   Bypass `HivemindScout`. Feed local Whisper transcript + `AcousticDSP` RMS decibel peaks to the LLM.
    *   Snap clip boundaries to natural speech pauses using `BoundarySniper`.
*   **Soundtrack Sourcing with Continuous Speech Ducking:**
    *   Acquire tracks via `scout_and_download_song`.
    *   Apply `MusicMixer` continuous sidechain ducking (`-14 LUFS` ceiling, `amix=...:normalize=0`) as the primary audio pipeline.
    *   Optional drop alignment (`Song_Start = T_drop - T_impact`) via `--auto-drop` when a natural pause ($\ge 0.35$s) precedes a key takeaway.

--------------------------------------------------------------------------------

## Non-Goals

*   **Online Internet Scraping:** No web searches or Reddit/wiki lookups.
*   **Anime Montage Shuffling:** No non-linear Rubik's montage engine.
*   **Manual Video Editing GUI:** Pure CLI automation only.
*   **Model Training:** Use existing YOLOv8n-face, PyAnnote 3.1, and Whisper models.

--------------------------------------------------------------------------------

## Settled Architectural Decisions

*   **Decision 1 (Aspect Ratio & Layout Precedence):** Podcast mode defaults to `1:1` (`1080x1080`); split-screen mode defaults to vertical `9:16` (`1080x1920` stack) with optional `1:1` side-by-side available via `--split-layout 1:1`. If `--aspect-ratio` is explicitly passed, it governs global container dimensions.
*   **Decision 2 (Webcam Detection Quadrants):** Automated split-screen detection inspects all four frame corners via `detect_webcam_corner()` in `thousand_sunny/core/split_screen.py`, with `--split-screen force` and `--split-screen off` overrides.
*   **Decision 3 (Subtitle Safe-Zone Anchor):** Subtitles anchor inside panel safe zones: `captionYPercent = 74` for 1:1 square video; `captionYPercent = 42` (lower third of upper dashboard/gameplay panel) for 9:16 stacked split-screen, preventing collisions with the 4px horizontal dividing seam.

--------------------------------------------------------------------------------

## Critical User Journeys (CUJs)

### CUJ 1: Multi-Speaker Talking-Head Podcast (1:1 Face Tracking)

*   **Given:** A 16:9 multi-speaker podcast video (`input/podcast_ep.mp4`).
*   **When:** The user runs `python -m thousand_sunny.sanji --video input/podcast_ep.mp4 --clips 3`.
*   **Then:**
    1.  Stage 1 extracts 16 kHz audio, runs Whisper word timestamps, calculates `AcousticDSP` vocal decibels, diarizes speakers, and calibrates spatial seating during initial solo turns.
    2.  Stage 2 scores clips from the transcript and vocal decibels, and snaps cuts with `BoundarySniper`.
    3.  Stage 2B sources background music with `scout_and_download_song`.
    4.  Stage 3 renders `1:1` (`1080x1080`) crops with instant jump cuts between active speakers (debounced at 1.2s; falls back to wide two-shot crop if $N \ge 3$ or tokenless).
    5.  Stage 4 applies dialogue normalization to `-15 dBFS` and continuous speech-ducked BGM (`-14 LUFS`).
    6.  Stage 5 burns Remotion `GumGumCaption` subtitles (`captionYPercent = 74`) with Komika Axis typography and rotating neon pop colors.
    7.  Stage 6 multiplexes with `-map 0:v:0 -map 1:a:0` and validates `1080x1080` geometry and `ebur128` loudness.

### CUJ 2: Whop Dashboard / Gaming Reaction (Split Screen)

*   **Given:** A video showing a computer screen/dashboard or game with a corner facecam (`input/whop_lesson.mp4`).
*   **When:** The user runs `python -m thousand_sunny.sanji --video input/whop_lesson.mp4 --split-screen force`.
*   **Then:**
    1.  The engine identifies the corner webcam via `detect_webcam_corner()` and isolates the main content display.
    2.  Stage 2 selects high-retention instructional clips from spoken dialogue and acoustic emphasis.
    3.  Stage 3 renders a dual-panel split screen (`1080x1920` for 9:16 stack) with locked static camera positions and a 4px white divider.
    4.  Stage 4 mixes speech-ducked background music (`-14 LUFS`).
    5.  Stage 5 burns `GumGumCaption` kinetic titles anchored safely at `captionYPercent = 42`.
    6.  Stage 6 verifies final `1080x1920` resolution and loudness, writing verified MP4 deliverables.

--------------------------------------------------------------------------------

## Technical Plan (Architecture)

### Architectural Overview

`thousand_sunny/sanji.py` implements `SanjiPodcastEngine` following the exact 6-stage lifecycle of `thousand_sunny/luffy.py`. Each stage reuses native modules from `thousand_sunny/core`:

```mermaid
flowchart TD
    IN["Input Video (Podcast / Whop / Reaction)"] --> S1

    subgraph S1["Stage 1: Telemetry Sweep"]
        A1["AcousticDSP (RMS Curves & Vocal Peaks)"]
        A2["SpeechEngine (Whisper Word Timestamps)"]
        A3["SpeakerDetector (PyAnnote 3.1 Speaker Turns)"]
        A4["Sparse Visual Probe (Corner Webcam Check)"]
    end

    S1 --> S2["Stage 2: Local AI Director & BoundarySniper\n(Transcript + Vocal Decibels, No Internet)"]
    S2 --> S2B["Stage 2B: Soundtrack Discovery\n(scout_and_download_song)"]

    S2B --> S3{"Stage 3: Video Framing (JIT Dense Tracking)"}
    S3 -->|"Podcast 1:1"| F1["thousand_sunny.core.split_screen (PodcastFramingRenderer)\n(1080x1080, 1.2s Debounce, Instant Jump Cuts)"]
    S3 -->|"Dashboard / React"| F2["thousand_sunny.core.split_screen (WebcamSplitRenderer)\n(Static Split Screen, 4px Divider)"]

    F1 --> S4["Stage 4: Audio Sculpting\n(MusicMixer Speech Ducking, -14 LUFS Ceiling)"]
    F2 --> S4

    S4 --> S5["Stage 5: Remotion GumGumCaption\n(Composition.tsx, KOMIKAX_.ttf, Layout-Aware Y)"]
    S5 --> S6["Stage 6: Multiplex & Verify\n(-map 0:v:0 -map 1:a:0, Dynamic Layout Check & ebur128)"]
    S6 --> OUT["Verified Output Deliverables"]
```

---

### Detailed Stage Specifications

#### Stage 1: Autonomous Telemetry & Frame Tracking
*   **Audio Telemetry (`AcousticDSP`):** Extracts 16 kHz mono audio stem, computes frame-by-frame RMS decibel curves, and indexes silence intervals ($\ge 0.35$s).
*   **Speech Telemetry (`SpeechEngine`):** Runs Whisper to produce millisecond-accurate word-level timestamps `[{word, start, end}]`.
*   **Speaker Diarization (`SpeakerDetector`):** Runs PyAnnote 3.1 diarization to segment speech into speaker turns `[{speaker, start, end}]`. If tokenless or unavailable, defaults cleanly to centered wide two-shot crop.
*   **Spatial Seating Calibration:** During solo speaker turns (identified by PyAnnote), correlates vocal energy with detected face bounding boxes to map `speaker_id` to horizontal position ($N \le 2$).
*   **Sparse Visual Probe:** Evaluates keyframes every 10s to detect presence and quadrant of corner webcam.
*   **Caching:** Persists Stage 1 telemetry under `thousand_sunny/cache/sanji_podcast_engine/<video_stem>/telemetry.json`.

#### Stage 2: Local AI Directing & Soundtrack Discovery
*   **Local Directing Payload:** Eliminates `HivemindScout`. Synthesizes:
    *   *Dataset 1 (Topic Structure):* Summarized high-level outline of the local transcript.
    *   *Dataset 2 (Dialogue + Decibel Telemetry):* Word-grouped sentences with attached `vocal_db` scores and active `speaker_id`.
*   **LLM Director Evaluation:** The director ranks candidate segments based on vocal decibel energy, prompt-directed topical density, and boundary silence intervals.
*   **Boundary Sniping (`BoundarySniper`):** Snaps raw LLM timestamps to adjacent speech silence gaps and visual scene cuts (`gt(scene,0.25)`), preventing mid-sentence truncation.
*   **Soundtrack Sourcing:** Reuses `luffy.py`'s `scout_and_download_song` and `Downloader` to pull matched instrumental background audio from YouTube, falling back to local ambient beds in `thousand_sunny/assets/audio/` if offline.

#### Stage 3: Forward Framing Assembly
*   **Just-In-Time (JIT) Tracking:** Executes dense per-frame YOLOv8n-face tracking strictly on selected 30–60s clip slices, eliminating full-video CV overhead.
*   **Mode A — `1:1` Podcast Face Tracking (`1080x1080`):**
    *   Directly reuses `thousand_sunny.core.split_screen` (`PodcastFramingRenderer`):
        *   `build_scene_timeline(speaker_turns, fps, total_frames, allow_split=False, speaker_debounce=1.2)`
        *   Turns under `1.2s` are debounced into the previous speaker, filtering out coughs and mic bleed.
        *   Cuts switch via **instant jump cut** directly to the active speaker's centered coordinates without panning interpolation.
        *   Single-speaker framing smooths motion via `OneEuroFilter` (`face_tracker.py`).
        *   If $N \ge 3$ or spatial confidence is low, defaults to centered wide two-shot crop.
        *   Output frame: `1080x1080` square with zero letterboxing.
*   **Mode B — Static Split Screen (`WebcamSplitRenderer`):**
    *   Activated when a corner webcam is detected alongside screen content (or forced via `--split-screen force`).
    *   Top panel (`1080x960`) isolates the main gameplay/dashboard display.
    *   Bottom panel (`1080x960`) zooms into the corner webcam.
    *   Camera coordinates `(top_x1, bot_x1)` and `(cam_cx, cam_cy)` remain static to eliminate jitter.
    *   Draws a 4px solid white divider line separating panels (`1080x1920` vertical output).

#### Stage 4: Dialogue-First Audio Sculpting
*   **Voice Normalization:** Passes spoken voice stem through `highpass=f=85`, `acompressor`, and `alimiter` to hit `-15 dBFS`.
*   **Continuous Speech Ducking (`MusicMixer`):** Default audio architecture ducks BGM continuously under speech via `sidechaincompress` (`threshold=0.03:ratio=4.5`, `-14 LUFS` output ceiling, `amix=...:normalize=0`).
*   **Optional Drop Alignment (`AudioDirector`):** If enabled via `--auto-drop` and `AcousticDSP` detects a natural pause $\ge 0.35$s before a climax takeaway, aligns BGM drop (`Song_Start = T_drop - T_impact`, where `T_drop` is music energy drop timestamp and `T_impact` is dialogue climax timestamp), applying a `0.35s` silence vacuum in that pause.

#### Stage 5: Remotion `GumGumCaption` Engine
*   **Primary Engine:** Defaults to `--caption-engine remotion` with `--style gum_gum`.
*   **Remotion Option B Pipeline:**
    *   Calls `CaptionBurner.burn_captions()` pointing to `thousand_sunny/remotion/src/Composition.tsx`.
    *   Font: Komika Axis (`KOMIKAX_.ttf`).
    *   Animation: 2-line spring pop scale (`damping: 12, stiffness: 200`).
    *   Colors: Line 1 bold white (`#FFFFFF`); Line 2 kinetic emphasis with rotating neon accents (`#FF2A4D`, `#00FF66`, `#2563EB`, `#FFD700`, `#00E5FF`, `#FF007F`, `#FF6B00`, `#8B5CF6`).
    *   Vertical Placement: `captionYPercent = 74` for 1:1 square video; `captionYPercent = 42` (lower third of upper panel) for 9:16 stacked split-screen.
    *   4-Tier Fallback: Remote Lightning GPU -> Local Remotion CLI -> Playwright Chromium (`burn_playwright_gum_gum`) -> Native ASS.

#### Stage 6: Multiplexing & Validation
*   **Stream Multiplexing:** Assembles final video via FFmpeg with `-map 0:v:0 -map 1:a:0 -c:v libx264 -crf 18 -preset fast -c:a aac -b:a 320k -ar 48000`.
*   **Quality Gate:** Runs `ffprobe` (verifying `1080x1080` for podcast mode, `1080x1920` for split-screen mode, `30 fps`, SAR `1:1`) and `ebur128` (verifying integrated loudness $I = -14.0 \pm 1.0\text{ LUFS}$ and true peak $\text{TP} \le -1.5\text{ dBTP}$).

--------------------------------------------------------------------------------

## Alternatives Considered

### Alternative A: Pure Native ASS Subtitles (Bypassing Remotion)

*   **Pros:** Renders in under 2 seconds via FFmpeg; requires no Node.js or Chromium runtime.
*   **Cons:** Cannot reproduce Remotion React spring physics (`damping: 12, stiffness: 200`), individual word pop scaling, or multi-layer glow drop shadows.
*   **Reason for Rejection:** The standard ASS format lacks dynamic React spring-scale transforms and per-word kinetic keyframing required for short-form retention. Native ASS is retained strictly as a last-resort fallback.

### Alternative B: Static 1:1 Center Cropping (Inheriting `luffy.py` Slicing Directly)

*   **Pros:** Zero computer vision computation; instant FFmpeg `crop=in_h:in_h` slicing.
*   **Cons:** In two-speaker podcast interviews, a static center crop captures the empty space between chairs and cuts off both speakers. In Whop dashboard tutorials, it cuts off either the speaker's facecam or the chart/code they are explaining.
*   **Reason for Rejection:** Multi-speaker conversational video requires active-speaker face tracking, while screen-and-webcam reactions require split-screen formatting.

### Alternative C: Online Internet Lore Scraping (`HivemindScout`)

*   **Pros:** Retains 100% code reuse of `luffy.py` Stage 2.
*   **Cons:** Private Whop courses, internal business coaching, and long-tail podcasts do not exist in public Reddit, wiki, or YouTube comment threads. Scraping queries yield irrelevant noise or hallucinated topics.
*   **Reason for Rejection:** Directing for Content Type 3 must derive exclusively from local Whisper dialogue transcripts and `AcousticDSP` decibel telemetry.

### Alternative D: Smooth Camera Sliding Between Speakers

*   **Pros:** Creates continuous virtual camera motion across the wide shot.
*   **Cons:** Smooth panning introduces virtual camera motion across unpopulated intermediate coordinates (empty table/room) without informative content.
*   **Reason for Rejection:** Instant jump cuts immediately snap the viewport to the active speaker's detected bounding box debounced at 1.2s, maintaining visual clarity.

--------------------------------------------------------------------------------

## Risks & Limits

*   **Tokenless Diarization Degradation:** When `HUGGINGFACE_TOKEN` is unset or PyAnnote fails, the engine falls back to a centered wide two-shot crop (`1080x1080`) encompassing both speakers without jump cuts.
*   **Offline / Network Sourcing Resilience:** If YouTube soundtrack acquisition fails due to network outage or bot detection, the engine falls back to local ambient beds in `thousand_sunny/assets/audio/` without halting pipeline execution.
*   **Headless Browser Resource Limits:** Playwright Chromium caption generation executes with `--disable-gpu` and explicit page recycling per clip to avoid memory leaks. If Chromium is unavailable, the engine cascades cleanly to native ASS burning.
*   **Multi-Speaker Capacity Limit:** Active jump-cut tracking is bounded to $N \le 2$ primary speakers. For group discussions ($N \ge 3$), the engine defaults to a centered wide two-shot crop to prevent visual disorganization.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Dialogue Clarity & Loudness Limits:** Spoken voice stem is normalized toward `-15 dBFS`. Continuous sidechain ducking (`MusicMixer`) maintains dialogue intelligibility under a `-14 LUFS` output ceiling with no digital clipping (`ebur128` integrated loudness $I = -14.0 \pm 1.0\text{ LUFS}$, $\text{TP} \le -1.5\text{ dBTP}$).
*   **Visual Geometry & Aspect Fidelity:** Standard podcast exports must verify via `ffprobe` at exact `1080x1080` (`1:1`), `30 fps`, `yuv420p`, and SAR `1:1`. Split-screen exports must verify at exact `1080x1920` (`9:16`) with sharp dividing boundaries.
*   **Offline / Token-Free Resilience:** If `HUGGINGFACE_TOKEN` is unset or `pyannote.audio` is unavailable, `SpeakerDetector` degrades cleanly to a centered wide two-shot crop without halting the pipeline.
*   **Caption Engine Reliability:** `CaptionBurner.burn_captions` defaults to `--caption-engine remotion` (`Composition.tsx`), automatically cascading through Remote Lightning GPU -> Local Remotion CLI -> Playwright Chromium -> Native ASS without crashing if Node.js or Chromium dependencies are missing.
*   **Deterministic Caching:** Stage 1 Whisper word timestamps, `AcousticDSP` RMS curves, and visual tracking data cache under `thousand_sunny/cache/sanji_podcast_engine/<stem>/` so re-renders bypass compute-intensive ML inference.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Target Files to Create / Modify

| File Path | Action | Rationale & Scope of Changes |
| :--- | :--- | :--- |
| `thousand_sunny/sanji.py` | Align / Update | Implement backward-compatible parameter aliases in `SanjiPodcastEngine.__init__`, add `--aspect-ratio` to `build_arg_parser()`, integrate `split_screen.py` routines, wire JIT visual tracking, and set `caption_engine="remotion"` default. |
| `thousand_sunny/core/split_screen.py` | Reuse / Verify | Directly reuse `PodcastFramingRenderer` (1:1 jump cuts debounced at 1.2s) and `WebcamSplitRenderer` (4-corner webcam detection, `(top_x1, bot_x1)`, 4px divider). Add solo-turn seating calibration ($N \le 2$). |
| `thousand_sunny/core/speaker_detector.py` | Reuse / Verify | Directly reuse PyAnnote 3.1 diarization producing `speaker_turns` `[{speaker, start, end}]`, confirming graceful fallback to wide two-shot crop when tokenless. |
| `thousand_sunny/core/caption_burner.py` | Reuse / Verify | Directly reuse `burn_captions()` pointing to `thousand_sunny/remotion/src/Composition.tsx` (`GumGumCaption` + `KOMIKAX_.ttf`) with layout-aware Y-percent (`Y=74` for 1:1, `Y=42` for 9:16). |
| `thousand_sunny/sunny.py` | Verify | Confirm `--mode podcast` and `--mode whop` route cleanly to `SanjiPodcastEngine`. |
| `thousand_sunny/verify_codebase_integrity.py` | Extend | Add unit test `test_sanji_defaults_and_caption_dispatch` verifying default instantiation (`caption_engine="remotion"`, `style="gum_gum"`, `aspect_ratio="1:1"`). |

---

### Sequential Implementation Phases

#### Phase 1: Parameter & CLI Argument Normalization
*   Update `SanjiPodcastEngine.__init__` in `thousand_sunny/sanji.py` to support backward-compatible aliases: `clips` $\leftrightarrow$ `num_clips`, `style` $\leftrightarrow$ `caption_style`, `model_name` $\leftrightarrow$ `llm_model`, and `work_dir`.
*   Add `--aspect-ratio` (`choices=["1:1", "9:16"]`, default `"1:1"`) to `build_arg_parser()`.
*   Establish layout precedence: in podcast mode, `aspect_ratio` governs canvas geometry; in split-screen mode, `split_layout` defines panel stacking (`9:16` vertical stack vs `1:1` side-by-side).

#### Phase 2: Hybrid Framing & Geometry Routing
*   Directly wire Stage 3 in `sanji.py` to `thousand_sunny/core/split_screen.py` (`PodcastFramingRenderer` and `WebcamSplitRenderer`).
*   Implement JIT visual tracking: sparse probe in Stage 1, deferring dense YOLOv8n-face tracking to Stage 3 across selected 30–60s clip windows.
*   Incorporate solo-turn acoustic-spatial calibration in `PodcastFramingRenderer`: bound jump cuts to $N \le 2$ speakers, falling back to centered wide two-shot crop if confidence is low or $N \ge 3$.

#### Phase 3: Audio Mastering & Remotion Caption Dispatch
*   Configure Stage 4 to route dialogue through `MusicMixer` continuous speech ducking (`-14 LUFS` ceiling) as the primary audio pipeline.
*   Update Stage 5 to pass layout-aware Y-anchor coordinates to `CaptionBurner`: `captionYPercent = 74` for 1:1 square video; `captionYPercent = 42` (lower third of upper panel) for 9:16 stacked split-screen.
*   Set default `caption_engine = "remotion"` and `style = "gum_gum"`.

#### Phase 4: Codebase Integrity Suite Extensions
*   Add `test_sanji_defaults_and_caption_dispatch` to `thousand_sunny/verify_codebase_integrity.py`.
*   Update Stage 6 Quality Gate in `sanji.py` to dynamically assert `1080x1080` for podcast mode and `1080x1920` for split-screen mode via `ffprobe`, alongside `ebur128` integrated loudness validation.

---

### Component Contracts & CLI Schema

#### 1. CLI Interface (`thousand_sunny/sanji.py`)

```bash
python -m thousand_sunny.sanji \
  --video input/podcast_ep.mp4 \
  --clips 3 \
  --aspect-ratio 1:1 \
  --split-screen auto \
  --split-layout 9:16 \
  --caption-engine remotion \
  --style gum_gum \
  --auto-song \
  --use-cache
```

#### 2. `SanjiPodcastEngine` Class Signature

```python
class SanjiPodcastEngine:
    def __init__(
        self,
        video_path: str = "input/podcast_ep.mp4",
        output_dir: str = "output/sanji",
        clips: Optional[int] = None,
        num_clips: int = 3,
        aspect_ratio: str = "1:1",
        bgm_path: Optional[str] = None,
        auto_song: bool = True,
        song_query: Optional[str] = None,
        split_screen: str = "auto",        # "auto" | "force" | "off"
        split_layout: str = "9:16",        # "9:16" | "1:1"
        style: Optional[str] = None,
        caption_style: str = "gum_gum",    # "gum_gum" | "delhi" | "editor_masala"
        caption_engine: str = "remotion",  # "remotion" | "playwright" | "ass"
        use_cache: bool = True,
        keep_intermediates: bool = False,
        model_name: Optional[str] = None,
        llm_model: Optional[str] = None,
        work_dir: Optional[str] = None,
    ):
        self.num_clips = max(1, int(clips if clips is not None else num_clips))
        self.style = style or caption_style or "gum_gum"
        self.caption_style = self.style
        self.aspect_ratio = aspect_ratio
        self.model_name = model_name or llm_model
        self.llm_model = self.model_name
        self.caption_engine = caption_engine
        self.work_dir = Path(work_dir) if work_dir else Path("thousand_sunny/cache/sanji_podcast_engine")

    def run(self) -> List[str]: ...
```

#### 3. Framing Decision Rules (1:1 Jump-Cut Timeline Execution Trace)

```python
# In thousand_sunny/core/split_screen.py (PodcastFramingRenderer.render):
timeline = build_scene_timeline(
    speaker_turns=speaker_turns,
    fps=fps,
    total_frames=total_frames,
    allow_split=False,
    speaker_debounce=1.2,  # Merges micro-turns < 1.2s into prior speaker
)

for frame_idx, state in enumerate(timeline):
    active_speaker = state["speaker"]
    target_cx = calibrated_speaker_coords.get(active_speaker, fallback_center_x)
    crop_box = compute_square_crop_box(target_cx, source_w, source_h)
```

---

### Verification Plan

1.  **Codebase Integrity Suite (`thousand_sunny/verify_codebase_integrity.py`):**
    *   Verify `SanjiPodcastEngine` instantiates with default `caption_engine="remotion"`, `style="gum_gum"`, and `aspect_ratio="1:1"`.
    *   Verify backward-compatible alias resolution (`clips` $\leftrightarrow$ `num_clips`, `style` $\leftrightarrow$ `caption_style`, `model_name` $\leftrightarrow$ `llm_model`).
    *   Verify `build_scene_timeline` debounces turns $< 1.2$s and `compute_square_crop_box` generates clamped 1080x1080 coordinates.
    *   Verify audio router applies `MusicMixer` continuous ducking (`-14 LUFS` ceiling).
    *   Run test suite: `python -m unittest thousand_sunny/verify_codebase_integrity.py` and require exit code 0.
2.  **End-to-End Smoke Test:**
    *   Execute `python -m thousand_sunny.sanji --video input/huberman_podcast_clean.mp4 --clips 1 --use-cache`.
    *   Probe output with `ffprobe` to verify resolution dynamically matches layout (`1080x1080` for podcast, `1080x1920` for split-screen) and `yuv420p` encoding.
    *   Probe output with `volumedetect` to verify peak headroom (`max_volume < 0.0 dBFS`) and absence of clipping; verify dialogue loudness ceiling (`-14 LUFS`) via `ebur128`.
