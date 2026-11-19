# Podcast & Whop Content Engine (`thousand_sunny/sanji.py`)

*   **Author:** Vijay
*   **Status:** Draft
*   **Date:** 2026-11-13

--------------------------------------------------------------------------------

## Overview

`thousand_sunny/sanji.py` is the Content Type 3 orchestrator for podcasts, interviews, Whop courses, and screen/gaming reactions.

It replicates the six-stage architecture of `thousand_sunny/luffy.py` (`telemetry -> AI director -> visual framing -> audio mastering -> captions -> multiplexing`), but solves conversational and screen-based challenges by directly reusing proven modules from Going Merry:
1.  **Face Tracking (1:1 Ratio):** Uses Going Merry's `opencv_renderer.py` and `face_tracker.py` (`speaker_debounce = 1.2s`, instant jump cuts, and `OneEuroFilter` head-centering).
2.  **Split-Screen Reactions:** Uses Going Merry's `streamer_webcam_renderer.py` (top panel dashboard/gameplay, bottom panel facecam zoom, 4px divider, static camera coordinates).
3.  **Real Gum Gum Captions:** Uses Going Merry's Kaggle Remotion Option B `GumGumCaption` (`Composition.tsx` / `KOMIKAX_.ttf`, 2-line spring pop scale, rotating neon accent colors).
4.  **Local-Only AI Directing:** Uses local Whisper transcripts + `AcousticDSP` decibel telemetry (no online internet scraping).
5.  **Soundtrack Sourcing:** Uses `luffy.py`'s `scout_and_download_song` with dual-mode audio (drop alignment on natural pauses, speech ducking on continuous talk).

--------------------------------------------------------------------------------

## The Problem

`luffy.py`'s anime pipeline fails on podcasts and Whop content for four reasons:

1.  **No Online Canon:** Private Whop courses and podcasts have no public Reddit or fandom summaries. `luffy.py`'s `HivemindScout` hallucinates or fails. Directing must rely entirely on local dialogue and vocal decibel energy.
2.  **Static 1:1 Center Crop Fails:** In two-speaker podcasts, static center cropping cuts off both speakers sitting across a table. In Whop dashboard tutorials or gaming streams, a single crop cuts off either the speaker's face or the screen they are discussing.
3.  **Caption Visual Degradation:** Static ASS subtitles lose viewer retention. Conversational video requires the real Remotion Option B `GumGumCaption` built during Kaggle development.
4.  **Music Drops Mask Dialogue:** Unmodulated beat drops overpower continuous speech explanations. BGM must duck under voice while reserving beat drops for natural speaker pauses.

--------------------------------------------------------------------------------

## Goals

*   **1:1 Strict Architecture Parity with `luffy.py`:** Keep the same six stages, CLI argument names, caching scheme, and FFmpeg multiplexing (`-map 0:v:0 -map 1:a:0`).
*   **Going Merry Face Tracking (`1:1` 1080x1080):**
    *   Port `opencv_renderer.py` (`build_scene_timeline`, `allow_split=False`).
    *   Apply `speaker_debounce = 1.2s` to eliminate camera fluttering from breaths or mic bleed.
    *   Execute instant jump cuts to the active speaker (no room sliding or panning).
    *   Use `OneEuroFilter` smoothing (`face_tracker.py`) for single-speaker motion.
*   **Going Merry Split Screen for Reactions & Dashboards:**
    *   Port `streamer_webcam_renderer.py` for gameplay or Whop dashboard walkthroughs with corner webcams.
    *   Lock camera coordinates (`static_lx`, `static_rx`) to eliminate jitter.
    *   Separate panels with a 4px white dividing seam.
*   **Real Kaggle `GumGumCaption` Default:**
    *   Set `--caption-engine remotion` and `--style gum_gum` as the default.
    *   Render via Remotion Option B / Playwright Chromium (`Composition.tsx` + `KOMIKAX_.ttf`).
    *   Apply 2-line spring pop animations (`damping: 12, stiffness: 200`) and rotating neon colors.
    *   Position captions dynamically (`captionYPercent = 74` for 1:1; above divider for split screen).
*   **Local Telemetry AI Directing:**
    *   Bypass `HivemindScout`. Feed local Whisper transcript + `AcousticDSP` RMS decibel peaks to the LLM.
    *   Snap clip boundaries to natural speech pauses using `BoundarySniper`.
*   **`luffy.py` Music Sourcing with Dual-Mode Sculpting:**
    *   Acquire tracks via `scout_and_download_song`.
    *   When a natural pause (`>= 0.35s`) precedes a takeaway, apply `AudioDirector` drop alignment (`0.35s` silence vacuum).
    *   When speech is continuous, apply `MusicMixer` sidechain ducking (`-14 LUFS` ceiling).

--------------------------------------------------------------------------------

## Non-Goals

*   **Online Internet Scraping:** No web searches or Reddit/wiki lookups.
*   **Anime Montage Shuffling:** No non-linear Rubik's montage engine.
*   **Manual Video Editing GUI:** Pure CLI automation only.
*   **Model Training:** Use existing YOLOv8n-face, PyAnnote 3.1, and Whisper models.

--------------------------------------------------------------------------------

## Open Questions

*   **Question 1 (Split-Screen Target Aspect Ratio):** Should split-screen mode default to vertical `9:16` (`1080x1920` stack) or square `1:1` (`1080x1080` stack), or support both through `--split-layout`?
*   **Question 2 (Webcam Detection Quadrant):** Should automated split-screen detection scan all four corners or support an explicit `--webcam-corner` override?
*   **Question 3 (Split-Screen Subtitle Anchor):** In split-screen mode, should `GumGumCaption` anchor directly on the 4px dividing seam or over the lower third of the bottom panel?

--------------------------------------------------------------------------------

## Critical User Journeys (CUJs)

### CUJ 1: Multi-Speaker Talking-Head Podcast (1:1 Face Tracking)

*   **Given:** A 16:9 multi-speaker podcast video (`input/podcast_ep.mp4`).
*   **When:** The user runs `python -m thousand_sunny.sanji --video input/podcast_ep.mp4 --clips 3`.
*   **Then:**
    1.  Stage 1 extracts 16 kHz audio, runs Whisper word timestamps, calculates `AcousticDSP` vocal decibels, and diarizes speakers.
    2.  Stage 2 scores clips from the transcript and vocal decibels, and snaps cuts with `BoundarySniper`.
    3.  Stage 2B sources trending BGM with `scout_and_download_song`.
    4.  Stage 3 renders `1:1` (`1080x1080`) crops with instant jump cuts between speakers (debounced at 1.2s).
    5.  Stage 4 applies dialogue normalization and speech-ducked BGM (or drop alignment).
    6.  Stage 5 burns real Remotion `GumGumCaption` subtitles with Komika Axis typography and neon pop words.
    7.  Stage 6 multiplexes with `-map 0:v:0 -map 1:a:0` and validates geometry and loudness.

### CUJ 2: Whop Dashboard / Gaming Reaction (Split Screen)

*   **Given:** A video showing a computer screen/dashboard or game with a corner facecam (`input/whop_lesson.mp4`).
*   **When:** The user runs `python -m thousand_sunny.sanji --video input/whop_lesson.mp4 --split-screen force`.
*   **Then:**
    1.  The engine identifies the corner webcam and isolates the main content display.
    2.  Stage 2 selects high-value instructional clips from spoken dialogue and acoustic emphasis.
    3.  Stage 3 renders a dual-panel split screen with locked static camera positions and a 4px white divider.
    4.  Stage 4 mixes speech-ducked background music.
    5.  Stage 5 burns `GumGumCaption` kinetic titles in a non-occluding safe zone.
    6.  Stage 6 verifies final resolution and loudness, writing verified MP4 deliverables.


--------------------------------------------------------------------------------

## Technical Plan (Architecture)

### Architectural Overview

`thousand_sunny/sanji.py` implements `SanjiPodcastEngine` following the exact 6-stage lifecycle of `thousand_sunny/luffy.py`. Each stage reuses pre-built, tested modules from Going Merry and `thousand_sunny/core`:

```mermaid
flowchart TD
    IN["Input Video (Podcast / Whop / Reaction)"] --> S1

    subgraph S1["Stage 1: Telemetry Sweep"]
        A1["AcousticDSP (RMS Curves & Vocal Peaks)"]
        A2["SpeechEngine (Whisper Word Timestamps)"]
        A3["SpeakerDetector (PyAnnote 3.1 Speaker Turns)"]
        A4["FaceTracker (YOLOv8n-face Tracking Data)"]
    end

    S1 --> S2["Stage 2: Local AI Director & BoundarySniper\n(Transcript + Vocal Decibels, No Internet)"]
    S2 --> S2B["Stage 2B: Trending Song Discovery\n(luffy.py scout_and_download_song)"]

    S2B --> S3{"Stage 3: Video Framing"}
    S3 -->|"Podcast 1:1"| F1["Going Merry opencv_renderer.py\n(1080x1080, 1.2s Debounce, Instant Jump Cuts)"]
    S3 -->|"Dashboard / React"| F2["Going Merry streamer_webcam_renderer.py\n(Static Split Screen, 4px Divider)"]

    F1 --> S4{"Stage 4: Audio Sculpting"}
    F2 --> S4
    S4 -->|"Pause >= 0.35s"| D1["AudioDirector Drop Alignment\n(0.35s Silence Vacuum)"]
    S4 -->|"Continuous Speech"| D2["MusicMixer Speech Ducking\n(-14 LUFS Ceiling)"]

    D1 --> S5["Stage 5: Kaggle GumGumCaption\n(Composition.tsx, KOMIKAX_.ttf, Spring Pop)"]
    D2 --> S5

    S5 --> S6["Stage 6: Multiplex & Verify\n(-map 0:v:0 -map 1:a:0, FFprobe & VolumeCheck)"]
    S6 --> OUT["Verified Output Deliverables"]
```

---

### Detailed Stage Specifications

#### Stage 1: Autonomous Telemetry & Frame Tracking
*   **Audio Telemetry (`AcousticDSP`):** Extracts 16 kHz mono audio stem, computes frame-by-frame RMS decibel curves, and indexes silence intervals (`>= 0.35s`).
*   **Speech Telemetry (`SpeechEngine`):** Runs Whisper to produce millisecond-accurate word-level timestamps `[{word, start, end}]`.
*   **Speaker Diarization (`SpeakerDetector`):** Reuses Going Merry's PyAnnote 3.1 diarization to segment speech into speaker turns `[{speaker, start, end}]`. If PyAnnote token is missing, falls back to spatial face clustering.
*   **Visual Tracking (`FaceTracker`):** Runs YOLOv8n-face to log bounding boxes and centers `[{f, faces: [{x, y, w, h}]}]`.
*   **Caching:** Persists all Stage 1 telemetry under `thousand_sunny/cache/sanji_podcast_engine/<video_stem>/telemetry.json`.

#### Stage 2: Local AI Directing & Trending Song Discovery
*   **Local Directing Payload:** Eliminates `HivemindScout`. Synthesizes:
    *   *Dataset 1 (Topic Structure):* Summarized high-level outline of the local transcript.
    *   *Dataset 2 (Dialogue + Decibel Telemetry):* Word-grouped sentences with attached `vocal_db` scores and active `speaker_id`.
*   **LLM Director Evaluation:** The director ranks viral segments based on hook strength, high-energy vocal spikes, and complete educational takeaways.
*   **Boundary Sniping (`BoundarySniper`):** Snaps raw LLM timestamps to adjacent speech silence gaps and visual scene cuts (`gt(scene,0.25)`), preventing mid-sentence truncation.
*   **Trending Song Discovery:** Reuses `luffy.py`'s `scout_and_download_song` and `Downloader` to pull matched instrumental background audio from YouTube.

#### Stage 3: Forward Framing Assembly (Going Merry Ports)
*   **Mode A — `1:1` Podcast Face Tracking (`1080x1080`):**
    *   Direct port of Going Merry's `opencv_renderer.py`:
        *   `build_scene_timeline(speaker_turns, fps, allow_split=False, speaker_debounce=1.2)`
        *   Turns under `1.2s` are debounced into the previous speaker, filtering out coughs and mic bleed.
        *   Camera cuts switch via **instant jump cut** directly to the active speaker's centered coordinates (zero room dragging).
        *   Single-speaker framing smooths motion via `OneEuroFilter` (`face_tracker.py`).
        *   Output frame: `1080x1080` square with zero letterboxing.
*   **Mode B — Static Split Screen (`streamer_webcam_renderer.py`):**
    *   Activated when a corner webcam is detected alongside screen content (or forced via `--split-screen force`).
    *   Top panel (`1080x960` or top half) isolates the main gameplay/dashboard display.
    *   Bottom panel (`1080x960` or bottom half) zooms into the corner webcam.
    *   Camera coordinates (`static_lx`, `static_rx`) remain 100% locked to prevent jitter.
    *   Draws a 4px solid white divider line separating panels.

#### Stage 4: Dialogue-First Audio Sculpting
*   **Voice Normalization:** Passes spoken voice stem through `highpass=f=85`, `acompressor`, and `alimiter` to hit `-15 dBFS`.
*   **Dual-Mode BGM Routing:**
    *   *Drop Alignment (AudioDirector):* If `AcousticDSP` detects a natural pause `>= 0.35s` before the peak takeaway, aligns the BGM drop (`Song_Start = T_drop - T_impact`), applies a `0.35s` silence vacuum in that pause, and releases the drop.
    *   *Speech Ducking (MusicMixer):* For continuous talking, ducks BGM via `sidechaincompress` under speech (`-14 LUFS` output ceiling, `amix=...:normalize=0`).

#### Stage 5: True Kaggle Remotion `GumGumCaption` Engine
*   **Primary Engine:** Defaults to `--caption-engine remotion` with `--style gum_gum`.
*   **Kaggle Option B Pipeline:**
    *   Calls `CaptionBurner.burn_captions()` pointing to `thousand_sunny/remotion/src/Composition.tsx`.
    *   Font: Komika Axis (`KOMIKAX_.ttf`).
    *   Animation: 2-line spring pop scale (`damping: 12, stiffness: 200`).
    *   Colors: Line 1 clean bold white (`#FFFFFF`); Line 2 kinetic emphasis with rotating neon accents (`#FF2A4D`, `#00FF66`, `#2563EB`, `#FFD700`, `#00E5FF`, `#FF007F`, `#FF6B00`, `#8B5CF6`).
    *   Vertical Placement: `captionYPercent = 74` for `1:1` square video; anchors above the 4px divider for split screen.
    *   4-Tier Fallback: Remote Lightning GPU -> Local Remotion CLI -> Playwright Chromium (`burn_playwright_gum_gum`) -> Native 2-Sword ASS.

#### Stage 6: Multiplexing & Validation
*   **Stream Multiplexing:** Assembles final video via FFmpeg with `-map 0:v:0 -map 1:a:0 -c:v libx264 -crf 18 -preset fast -c:a aac -b:a 320k -ar 48000`.
*   **Quality Gate:** Runs FFmpeg `volumedetect` (verifying max volume `> -2.0 dBFS` and no clipping) and `ffprobe` (verifying resolution `1080x1080`, `30 fps`, and SAR `1:1`).


--------------------------------------------------------------------------------

## Alternatives Considered

### Alternative 1: Pure Native ASS Subtitles (Bypassing Remotion)

*   **Pros:** Renders in under 2 seconds via FFmpeg; requires no Node.js or Chromium runtime.
*   **Cons:** Cannot reproduce Remotion React spring physics (`damping: 12, stiffness: 200`), individual word pop scaling, or multi-layer glow drop shadows. Results in flat, generic text that lowers short-form viewer retention.
*   **Reason for Rejection:** Rejected by author: The engine must deliver the authentic Kaggle Remotion Option B `GumGumCaption` (`Composition.tsx` + `KOMIKAX_.ttf`) that was built and verified over weeks of testing. Native ASS is retained strictly as a last-resort fallback.

### Alternative 2: Static 1:1 Center Cropping (Inheriting `luffy.py` Slicing Directly)

*   **Pros:** Zero computer vision computation; instant FFmpeg `crop=in_h:in_h` slicing.
*   **Cons:** In two-speaker podcast interviews, a static center crop captures the empty space between chairs and cuts off both speakers. In Whop dashboard tutorials, it cuts off either the speaker's facecam or the chart/code they are explaining.
*   **Reason for Rejection:** Rejected by author: Conversational video requires Going Merry's active-speaker face tracking (`opencv_renderer.py`), while screen-and-webcam reactions require split-screen formatting (`streamer_webcam_renderer.py`).

### Alternative 3: Online Internet Lore Scraping (`HivemindScout`)

*   **Pros:** Retains 100% code reuse of `luffy.py` Stage 2.
*   **Cons:** Private Whop courses, internal business coaching, and long-tail podcasts do not exist in public Reddit, wiki, or YouTube comment threads. Scraping queries yield irrelevant noise or hallucinated topics.
*   **Reason for Rejection:** Rejected by author: Directing for Content Type 3 must derive exclusively from local Whisper dialogue transcripts and `AcousticDSP` decibel telemetry.

### Alternative 4: Smooth Camera Sliding / Panning Between Speakers

*   **Pros:** Creates continuous virtual camera motion across the wide shot.
*   **Cons:** Testing in Going Merry showed that sliding across an empty studio table or room between speakers looks disorienting and unnatural on mobile screens.
*   **Reason for Rejection:** Rejected by author: Going Merry established that instant jump cuts debounced at 1.2s mirror professional human editing and maintain maximum engagement.


--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Dialogue Clarity & Loudness Limits:** Spoken voice stem is normalized toward `-15 dBFS`. When background music plays, continuous sidechain ducking (`MusicMixer`) maintains dialogue intelligibility under a `-14 LUFS` output ceiling with no digital clipping (`normalize=0`).
*   **Visual Geometry & Aspect Fidelity:** Standard podcast exports must verify via `ffprobe` at exact `1080x1080` (`1:1`), `30 fps` (or native integer rate), `yuv420p`, and SAR `1:1`. Split-screen exports must verify at exact `1080x1920` (or `1080x1080`) with sharp dividing boundaries.
*   **Offline / Token-Free Resilience:** If `HUGGINGFACE_TOKEN` is unset or `pyannote.audio` is unavailable, `SpeakerDetector` degrades gracefully to spatial face-box clustering without halting the pipeline.
*   **Caption Engine Reliability:** `CaptionBurner.burn_captions` defaults to `--caption-engine remotion` (`Composition.tsx`), automatically cascading through Remote Lightning GPU -> Local Remotion CLI -> Playwright Chromium -> Native ASS without crashing if Node.js or Chromium dependencies are missing.
*   **Deterministic Caching:** Stage 1 Whisper word timestamps, `AcousticDSP` RMS curves, and visual tracking data cache under `thousand_sunny/cache/sanji_podcast_engine/<stem>/` so re-renders bypass heavy ML extraction.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Target Files to Create / Modify

| File Path | Action | Rationale & Scope of Changes |
| :--- | :--- | :--- |
| `thousand_sunny/sanji.py` | Align / Update | Enforce strict parity with `thousand_sunny/luffy.py`. Ensure default `caption_engine="remotion"` with style `gum_gum`, integrate Going Merry's `opencv_renderer.py` 1.2s debounced jump-cut logic for 1:1 framing, enforce local Whisper + `AcousticDSP` decibel directing (no `HivemindScout`), and wire `scout_and_download_song` with dual-mode audio mastering. |
| `thousand_sunny/core/speaker_detector.py` | Verify | Confirm PyAnnote 3.1 speaker diarization cleanly produces `speaker_turns` `[{speaker, start, end}]` and degrades gracefully when no token is present. |
| `thousand_sunny/core/split_screen.py` | Verify / Update | Confirm `PodcastFramingRenderer` executes 1:1 jump cuts debounced at 1.2s from Going Merry, and `WebcamSplitRenderer` isolates 4-corner webcams with locked static camera coordinates (`static_lx`, `static_rx`) and a 4px divider. |
| `thousand_sunny/core/caption_burner.py` | Verify | Ensure `burn_captions()` correctly executes Remotion Option B via `thousand_sunny/remotion/src/Composition.tsx` (`GumGumCaption` + `KOMIKAX_.ttf`), Playwright Chromium, and ASS fallbacks with correct `captionYPercent`. |
| `thousand_sunny/sunny.py` | Verify | Confirm `--mode podcast` and `--mode whop` route directly to `SanjiPodcastEngine`. |
| `thousand_sunny/verify_codebase_integrity.py` | Extend | Add automated integrity tests for local-only directing payloads, 1:1 jump-cut timeline debouncing, dual-mode audio pause gating, and Remotion caption engine dispatch. |

---

### Component Contracts & CLI Schema

#### 1. CLI Interface (`thousand_sunny/sanji.py`)

```text
python -m thousand_sunny.sanji \
  --video input/podcast_ep.mp4 \
  --clips 3 \
  --aspect-ratio 1:1 \
  --split-screen auto \
  --caption-engine remotion \
  --style gum_gum \
  --auto-song \
  --use-cache
```

#### 2. `SanjiPodcastEngine` Class Signature

```text
class SanjiPodcastEngine:
    def __init__(
        self,
        video_path: str = "input/podcast_ep.mp4",
        output_dir: str = "output/sanji",
        clips: int = 3,
        aspect_ratio: str = "1:1",
        bgm_path: Optional[str] = None,
        auto_song: bool = True,
        song_query: Optional[str] = None,
        split_screen: str = "auto",        # "auto" | "force" | "off"
        split_layout: str = "9:16",        # "9:16" | "1:1"
        style: str = "gum_gum",            # "gum_gum" | "delhi" | "editor_masala"
        caption_engine: str = "remotion",  # "remotion" | "playwright" | "ass"
        use_cache: bool = True,
        keep_intermediates: bool = False,
        model_name: Optional[str] = None
    )
    def run(self) -> List[str]
```

#### 3. Framing Decision Rules (Going Merry Logic)

```text
FUNCTION build_podcast_frame_plan(speaker_turns, face_tracks, fps, allow_split=False):
    # Port of Going Merry opencv_renderer.py
    timeline = build_scene_timeline(
        speaker_turns=speaker_turns,
        fps=fps,
        allow_split=allow_split,
        speaker_debounce=1.2  # Merge micro-turns < 1.2s into previous speaker
    )
    # Every frame receives exact speaker coordinates; cuts execute as instant jump cuts
    RETURN timeline
```

---

### Verification Plan

1.  **Codebase Integrity Suite (`thousand_sunny/verify_codebase_integrity.py`):**
    *   Verify `SanjiPodcastEngine` instantiates with default `caption_engine="remotion"` and `style="gum_gum"`.
    *   Verify AI Director payload contains local Whisper transcripts + `AcousticDSP` decibel values, without any external network calls to `HivemindScout`.
    *   Verify `build_scene_timeline` merges turns `< 1.2s` and produces instant jump-cut coordinates.
    *   Verify audio router triggers drop alignment iff a pause `>= 0.35s` precedes the peak takeaway, defaulting to sidechain ducking otherwise.
    *   Run command: `.venv\Scripts\python.exe thousand_sunny\verify_codebase_integrity.py` and require 100% test pass rate.
2.  **End-to-End Smoke Test:**
    *   Execute `python -m thousand_sunny.sanji --video input/huberman_podcast_clean.mp4 --clips 1 --use-cache`.
    *   Probe output with `ffprobe` to verify `1080x1080` resolution and `yuv420p` encoding.
    *   Probe output with `volumedetect` to verify dialogue clarity and absence of audio clipping.

--------------------------------------------------------------------------------

*Drafted with EGM*
