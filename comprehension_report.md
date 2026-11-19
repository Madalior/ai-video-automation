# Stage 6: Comprehension Test Report

* **Target File:** `docs/designs/anime_hype_engine_luffy.md` (Lines 1..328)
* **Reviewer:** `egm-comprehension` (Comprehension Goldfish / Naive Reader)
* **Execution Mode:** Uninterrupted Full Flow

---

## Paraphrase

### What this proposes
The document proposes implementing an autonomous, single-command Python CLI orchestrator (`thousand_sunny/luffy.py` / `LuffyAnimeEngine`) that automates short-form anime video editing by ingesting long-form anime video footage and a background music track. It defines a five-stage pipeline: extracting visual scene cuts and speech timestamps, prompting an LLM to select an 8-shot forward chronological montage and align musical cues, assembling the video cuts, sculpting audio dynamics (including a 0.3-second pre-drop silence vacuum and climax boost), and rendering a 1080x1080 Lanczos square video with styled kinetic ASS subtitles. The design also includes package exports, README documentation updates, and integration tests to validate output duration, RMS loudness, and caching behavior.

### How the existing system works, per this document
According to the document, the existing "Thousand Sunny architecture" contains a suite of modular core components (`BoundarySniper`, `UnifiedMultimodalDirector`, `RubiksMontageEngine`, `AudioDirector`, `KeywordCaptionDetector`, and `CaptionBurner`) alongside sibling pipelines (`influencer.py`, `podcast.py`) and a verification utility (`verify_codebase_integrity.py`). Conventional editing approaches in this space rely on basic acoustic decibel thresholding, spectral peak analysis, and random cut shuffling, which cause narrative incoherence and misalign musical climaxes. The architecture also includes a local `cache/` system to persist Whisper transcriptions and scene cut frame lists indexed by video hash to avoid redundant computation.

---

## Audit Findings

### 1. Severity: 🔴 Blocker
* **Affected Scope:** Stage 2: 4-Dataset LLM Narrative & Music Directing (Lines 95–106, 125–135, 168–174)
* **Discrepancy Description & Rationale:** 
  Stage 2 states that the LLM system prompt ingests four contextual datasets: (1) visual scene cut catalog, (2) dialogue transcript with character attribution (Kaido, Luffy, Kin'emon) and English translations, (3) visual intensity telemetry (scene motion, lighting, and sakuga attack tags), and (4) target BGM track anatomy. However, Stage 1 (Lines 95–100, 163–167) only executes Whisper transcription and FFmpeg visual scene cut detection (`gt(scene,0.25)`). Whisper only generates audio speech-to-text; it does not output speaker diarization / character attribution, nor does Stage 1 produce English translations. Furthermore, neither FFmpeg cut detection nor Whisper produces visual motion vectors, lighting measurements, or "sakuga attack tags," and no tool is specified to extract "BGM track anatomy." The document specifies these rich inputs as prerequisites for Stage 2 without defining or linking any components responsible for generating them.

### 2. Severity: 🔴 Blocker
* **Affected Scope:** Overview (Lines 11–18), Component Details (Lines 174–198), and Detailed Implementation Plan (Lines 270–274)
* **Discrepancy Description & Rationale:**
  The document presents `luffy.py` as a general autonomous engine capable of ingesting arbitrary anime video footage and music tracks (Lines 11, 39). However, the architecture and implementation specifications hardcode the pipeline to a single One Piece Episode 1015 sequence set to Ludovico Einaudi's *Experience*:
  - BGM slicing is hardcoded to `77.70s - 146.30s` with a drop at `120.80s` (Lines 175–177).
  - The shot list is hardcoded to 8 specific One Piece scenes with fixed second intervals (Lines 178–186).
  - The method `sculpt_audio()` in `LuffyAnimeEngine` explicitly hardcodes constructing the 0.3s silence vacuum at `42.80s-43.10s` and climax boost at `43.10s` (Line 272).
  - The verification plan asserts that total duration must match $68.6\text{s} \pm 0.2\text{s}$ with a vacuum at $42.8\text{s}-43.1\text{s}$ (Lines 319–321).
  The document does not explain how the pipeline dynamically determines climax timing ($T_{\text{impact}}$) or shot boundaries for arbitrary input videos and songs, creating a direct conflict between the generic CLI contract and the hardcoded implementation.

### 3. Severity: 🔴 Blocker
* **Affected Scope:** Stage 4: Audio Sculpting (Lines 192–199), Alternative C (Lines 228–230), and `LuffyAnimeEngine.sculpt_audio` (Line 272)
* **Discrepancy Description & Rationale:**
  Stage 4 states that `AudioDirector` "isolates and normalizes dialogue lines from the anime audio stream" and generates intermediate stems such as `anime_audio.wav` and `bgm_sculpted.wav`. Anime video files contain mixed audio tracks where dialogue, sound effects, and existing background music are interleaved into a single stereo stream. The document mentions no vocal stem separation tool, library (e.g., Demucs, Spleeter), or DSP filter, leaving the mechanism for isolating dialogue completely unexplained.

### 4. Severity: 🟡 Major
* **Affected Scope:** Stage 2: `UnifiedMultimodalDirector` (Lines 101–105), Pipeline Driver (Lines 160–162), and Non-Goals (Line 54)
* **Discrepancy Description & Rationale:**
  The document states that the pipeline relies on "LLM APIs via prompt engineering" (Line 54) and checks "LLM API keys" (Line 161). However, it never defines which LLM provider (OpenAI, Anthropic, Google GenAI), model family/version, required environment variable names, or JSON output schemas are used. Furthermore, there is no explanation of how network latency, API rate limits, or malformed LLM responses are handled.

### 5. Severity: 🟡 Major
* **Affected Scope:** Stage 5: High-Precision Rendering (Lines 202–203) and `LuffyAnimeEngine.burn_and_multiplex` (Line 273)
* **Discrepancy Description & Rationale:**
  The document specifies that the video is cropped from 16:9 to 1:1 square format (1080x1080) "using high-quality Lanczos scaling centered on action coordinates." Standard FFmpeg Lanczos filters scale frames geometrically but cannot identify "action coordinates." The document does not describe what model or algorithm detects the action coordinates, how those coordinates are formatted, or how FFmpeg's `crop` filter is parameterized per shot.

### 6. Severity: 🟡 Major
* **Affected Scope:** CUJ 2: Fast Re-Render from Cached Telemetry (Lines 73–78)
* **Discrepancy Description & Rationale:**
  CUJ 2 specifies executing `python -m thousand_sunny.luffy --use-cache --style gum_gum`. This command passes neither `--video` nor `--bgm`. However, Line 166 states that cached telemetry in `cache/` is indexed by video MD5 hash. Without passing an input video file or hash parameter to the CLI, the pipeline cannot determine which cached telemetry directory to read.

### 7. Severity: 🟡 Major
* **Affected Scope:** CUJ 2 (Line 76), Pipeline Driver CLI Interface (Line 159), and Detailed Implementation Plan (Line 275)
* **Discrepancy Description & Rationale:**
  The CLI arguments list `--style` (with example value `gum_gum`) and `--aspect`, but neither parameter is defined anywhere in the design:
  - It is unexplained what `--style` configures (font choices, pacing, ducking thresholds) or what valid options exist besides `gum_gum`.
  - It is unexplained what `--aspect` supports (e.g., `1:1`, `9:16`), especially since Stage 5 and the Non-Functional Requirements strictly prescribe 1080x1080 square output.

### 8. Severity: 🟡 Major
* **Affected Scope:** Status (Line 4) and Open Questions (Lines 58–62)
* **Discrepancy Description & Rationale:**
  The document status is marked "Approved" (Line 4), yet Section "Open Questions" leaves two fundamental system behaviors unresolved:
  - Question 1: Whether cache reuse should be automatic by hash matching or require `--force-recompute`.
  - Question 2: How custom BGM tracks should be ingested when LLM world knowledge is sparse (manual override schema vs. audio analysis metadata).
  Leaving architectural behavior undetermined in an approved document causes ambiguity during implementation.

### 9. Severity: 🟢 Nit
* **Affected Scope:** The Problem (Lines 29–33), Goals (Lines 40–45), Stage 5 (Line 201), and Alternative D (Line 238)
* **Discrepancy Description & Rationale:**
  The document repeatedly uses undefined domain jargon and internal names:
  - "Sakuga" (e.g., "sakuga climax", "sakuga impacts", "sakuga attack tags") is Japanese animation terminology for high-quality key animation, but is never defined for readers outside anime production.
  - "2-sword ASS kinetic subtitles" / "2-sword Radiant Gold preset": "2-sword" is introduced without explanation of whether it refers to a two-line layout, an animation transition, or a thematic visual preset.

### 10. Severity: 🟢 Nit
* **Affected Scope:** Overview (Line 16), Goals (Line 41), Stage 3 (Line 108), and Component Details (Lines 178–190)
* **Discrepancy Description & Rationale:**
  The engine component is named `RubiksMontageEngine` and the process is referred to as "Option 1 forward Rubik's cube assembly". A Rubik's cube is an analogy for permutation and rearranging scrambled states, whereas the document describes a straightforward chronological concatenation of sequential cuts. Furthermore, labeling it "Option 1" implies that other options (e.g., Option 2, Option 3) exist in the system, but no alternatives are defined.

### 11. Severity: 🟢 Nit
* **Affected Scope:** Performance & Latency (Line 246) and Telemetry Extraction (Lines 164–165)
* **Discrepancy Description & Rationale:**
  Line 246 requires full first-pass Whisper telemetry and scene cut extraction for an episode to complete in under 6 minutes on "standard consumer CPU hardware." The document does not specify the Whisper implementation (`faster-whisper`, `whisper.cpp`, `openai-whisper`) or model size (`base`, `small`, `medium`, `large-v3`). Transcribing a ~24-minute Japanese audio file with word timestamps on a consumer CPU within 6 minutes is unrealistic with standard Whisper models unless an optimized quantized engine (such as `faster-whisper` on INT8) is explicitly mandated.

### 12. Severity: 🟢 Nit
* **Affected Scope:** The Problem (Line 28)
* **Discrepancy Description & Rationale:**
  Line 28 references results "demonstrated in prior experiments" where guessing the drop of *Experience* via vocal decibels misplaced the climax. No link, artifact path, or benchmark data is provided to substantiate or contextualize these prior experiments.
