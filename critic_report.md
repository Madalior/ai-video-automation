# Stage 7: Critic Review Report

* **Target File:** `docs/designs/anime_hype_engine_luffy.md` (Lines 1..259, `FeatureRange`)
* **Standard Applied:** `resources/document_standards/feature-spec-standard.md`
* **Reviewers:** `egm-design` (Hostile Design Critic), `egm-structural` (Structural Layout Validator), `egm-style` (Technical Copy Editor)
* **Execution Mode:** Uninterrupted Full Flow

---

## Part 1: Hostile Design Critic (`egm-design`) Findings

### Finding 1: Absence of Mandatory "Risks & Mitigations" Section
* **Severity**: 🔴 Blocker
* **Affected Scope**: `docs/designs/anime_hype_engine_luffy.md`, Lines 1–259 (Document Structure)
* **Finding & Recommendation**:
  * **Finding**: Complete absence of the mandatory **"Risks & Mitigations"** section. The Feature Specification Standard explicitly mandates: *"The specification must explicitly call out its own constraints. It must identify potential failure modes, security implications, scalability limits, and how they will be mitigated."* The specification transitions directly from Non-Functional Requirements (Line 243) to Detailed Implementation Plan (Line 260) without addressing failure modes, API rate limits, FFmpeg subprocess failures, or disk storage overflow during intermediate video concatenation.
  * **Recommendation**: Add a dedicated `## Risks & Mitigations` section before the Detailed Implementation Plan analyzing key operational risks: LLM API service degradation, visual scene cut false positives/negatives, temporal desynchronization during stream concatenation, and disk exhaustion during CRF 17 intermediate rendering.

### Finding 2: Unmitigated Failure Mode and Violation of Directorial Fail-Fast Mandate
* **Severity**: 🔴 Blocker
* **Affected Scope**: Lines 101–106, 168–187, and 270 (Stage 2: LLM Narrative & Music Directing)
* **Finding & Recommendation**:
  * **Finding**: Unmitigated failure mode and violation of the User Mandate. The specification describes Stage 2 as an idealized LLM generation step but omits the failure boundary contract. Line 270 implicitly anticipates bypassing the model: `invokes the LLM director (or consumes proven narrative storyboard for 1015)`. In the actual codebase (`thousand_sunny/core/unified_director.py:251-258` and `thousand_sunny/luffy.py:621-631`), API failures or specific episode names trigger silent deterministic fallbacks (`_build_deterministic_masterpiece_plan()`, `get_proven_1015_storyboard()`). This masks directorial failures and executes canned hardcoded scripts instead of the autonomous brain.
  * **Recommendation**: Formally define a **Fail-Fast Directorial Contract** in the specification:
    1. Disallow canned storyboard fallbacks.
    2. If the LLM call fails (network drop, bad API key, schema parsing error, or duration outside the 50s–90s bounds), the pipeline must raise an explicit `DirectorialIntelligenceError` and exit immediately with a non-zero exit code.
    3. Explicitly remove mentions of fallback template storyboard consumption from the architecture and implementation responsibilities.

### Finding 3: Violation of Alternatives Rule (Subjective Attribution without Links)
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 217, 224, 231, 238 (Alternatives Considered)
* **Finding & Recommendation**:
  * **Finding**: Violation of the **Alternatives Rule** in the Feature Specification Standard: *"Rejection rationales must state concrete technical or scope trade-offs and must not attribute a rejection to a maintainer without linking their issue, discussion, or PR."* All four alternatives (A, B, C, D) state `Reason for Rejection: Rejected by author: ...` with informal conversational quotes (e.g., `'leave this job too to llm, it know well the song instead relay on some vocal'`) without linking any tracking issue, discussion, or PR, and without presenting quantitative engineering criteria.
  * **Recommendation**: Replace subjective maintainer attribution with objective technical trade-offs. Detail concrete failure conditions:
    - *Alternative A*: Document specific acoustic onset failure modes on polyphonic orchestral arrangements (e.g., early triggers on string crescendos vs. sakuga impact frames).
    - *Alternative B*: Frame trade-offs in terms of narrative state machines vs. kinetic montage retention metrics.
    - *Alternative C*: Document benchmarked dynamic range compression (dB attenuation and clipping artifacts) of standard FFmpeg `amix` vs. discrete multi-stage stem ducking.
    - *Alternative D*: Document viewport occlusion percentages on 9:16 / 1:1 viewports for platform UI chrome.

### Finding 4: Unscalable Context Ingestion and Missing Token Budget
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 168–187 (Stage 2: 4-Dataset Context Ingestion)
* **Finding & Recommendation**:
  * **Finding**: Unscalable context ingestion and missing token/quota budget. The specification states that Stage 2 ingests the visual scene cut catalog, full dialogue transcript with character attribution, visual intensity telemetry, and BGM track anatomy for an entire long-form episode (20–24 minutes). A 24-minute episode produces 500–1,500 visual cuts and thousands of Whisper word tokens. Passing this raw unwindowed telemetry into an LLM prompt:
    1. Consumes 40k–100k+ tokens per run, triggering model TPM/RPM rate limits and excessive API costs.
    2. Causes attention dilution and hallucinated timestamps outside valid cut bounds.
    3. In the codebase, this unscalable design forced hardcoded timestamp filters (`1130 <= start_sec <= 1385` in `luffy.py:502-517`), defeating the universal autonomous claim.
  * **Recommendation**: Specify a formal **Telemetry Pruning & Candidate Clustering Layer** in Stage 2:
    - Impose a strict prompt budget ceiling (e.g., $\le 12\text{k}$ prompt tokens).
    - Define automated heuristic pre-filtering: identify high-density narrative speech windows and supply only the top-N candidate cuts from `MotionAnalyzer` rather than the entire 24-minute raw array.

### Finding 5: Underspecified Computer Vision Extraction Causing SLA Blowout
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 14, 96–98, 168–173, 246 (Visual Intensity Telemetry & Latency Budget)
* **Finding & Recommendation**:
  * **Finding**: Underspecified Computer Vision extraction causing execution latency blowout. The spec requires visual intensity telemetry (scene motion, lighting, sakuga tags) as an input to directing. In `thousand_sunny/core/motion_analyzer.py`, this is computed by sampling frames across cuts. Across an episode with 1,000 cuts, sequential FFmpeg frame extraction and optical flow calculation can take 10–15 minutes, directly violating the Non-Functional Requirement latency limit of $\le 6\text{ minutes}$ for cold execution (Line 246).
  * **Recommendation**: Clarify the operational boundary of `MotionAnalyzer` in Stage 1/2:
    - Limit visual motion analysis to pre-filtered candidate windows (e.g., cuts $> 0.5\text{s}$ or cuts within dialogue clusters).
    - Specify batch frame sampling or OpenCV GPU/hardware-accelerated decoding to meet the sub-6-minute SLA.

### Finding 6: API Resiliency Policy (Retry Boundaries)
* **Severity**: 🟢 Nit
* **Affected Scope**: Lines 101–106, 158–161, 246 (API Resiliency Policy)
* **Finding & Recommendation**:
  * **Finding**: Lack of client-side network resiliency rules for the LLM directing engine. While template fallbacks are forbidden, the design does not specify client retry policies for transient HTTP 503/429 errors or API timeouts.
  * **Recommendation**: Document an explicit API Resiliency Policy: specify exponential backoff with jitter (max 2 retries, 30s timeout) for transient network/server errors before declaring a fatal directing failure.

---

## Part 2: Structural Layout Validator (`egm-structural`) Findings

### Finding 1: Missing Mandatory Section: `Risks & Mitigations`
* **Severity**: 🔴 Blocker
* **Affected Scope**: Missing Section (Expected within Lines 1–259)
* **Discrepancy Description & Rationale**: The Feature Specification Standard explicitly mandates `Risks & Limits` / `Risks & Mitigations`. The document omits this section entirely, transitioning directly from Non-Functional Requirements to Detailed Implementation Plan.

### Finding 2: Rejection Attributed to Maintainer without Links
* **Severity**: 🔴 Blocker
* **Affected Scope**: Lines 210–240 (Alternatives Considered)
* **Discrepancy Description & Rationale**: Every alternative begins with `Rejected by author:` without linking to an issue, discussion, or PR, and quotes informal chat text.

### Finding 3: Blueprint Header Naming Deviation
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 24, 37, 49, 82
* **Discrepancy Description & Rationale**: Deviates from canonical section names: `## The Problem` instead of `## Problem Statement`, split `## Goals` and `## Non-Goals` instead of unified `## Goals & Non-Goals`, and `## Technical Plan (Architecture)` instead of `## Proposed Architecture`.

### Finding 4: Link Compliance Gaps
* **Severity**: 🟢 Nit
* **Affected Scope**: Lines 1, 11, 20, 60, 156, 163, 168, 188, 192, 200
* **Discrepancy Description & Rationale**: Target codebase files and directory paths are written as backtick literals instead of clickable markdown links.

---

## Part 3: Technical Copy Editor (`egm-style`) Findings

### Finding 1: Anthropomorphic Framing of LLM Functionality
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 15, 40, 102, 174, 217
* **Style Rationale**: Phrasing such as "intrinsic world knowledge," "cognitive understanding," "LLM Cognitive Engine," and "inherent understanding of musical composition" attributes conscious cognition to static model weights and prompt completions. Replace with precise technical descriptions: prompt-driven semantic retrieval of pre-trained musical structure data and user-provided segment boundary constraints.

### Finding 2: Uncalibrated System Guarantees and Retention Claims
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 86, 224
* **Style Rationale**: Line 86 asserts: *"The pipeline guarantees narrative continuity and visceral dynamic audio impact..."* An automated heuristic/LLM pipeline cannot guarantee narrative coherence across arbitrary inputs. Line 224 asserts viewer retention without telemetry or A/B testing evidence. Calibrate claims to measured behavior.

### Finding 3: Informal Author Chat Quote Embedded in Technical Rationale
* **Severity**: 🟡 Major
* **Affected Scope**: Line 217
* **Style Rationale**: Quotes informal scratch notes verbatim: *`("leave this job too to llm, it know well the song instead relay on some vocal")`*. Technical specifications must maintain an objective engineering tone throughout.

### Finding 4: Theatrical Jargon and Metaphorical Terminology
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 16–17, 30, 43, 108, 114, 192, 196–197
* **Style Rationale**: Non-standard phrases such as "forward Rubik's cube assembly," "0.3-second pre-drop silence vacuum," "audio sculpting," and "full orchestral release" obscure standard DSP and editing mechanics. Standardize to: "0.3-second pre-impact attenuation (-40 dB ducking)," "dynamic ducking and un-ducking," "gain boost (+4 dB)," and "monotonic chronological concatenation."

### Finding 5: Stylized Preset Branding Presented as Architectural Goals
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 18, 33, 45, 200–201, 238
* **Style Rationale**: Terms like "Radiant Gold kinetic ASS captions," "2-sword ASS kinetic subtitles," and "2-sword Radiant Gold preset" treat internal aesthetic theme names as functional engineering specifications. Describe technical subtitle parameters directly.

### Finding 6: Pejorative and Loaded Critique in Problem Statement
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 13, 28–31
* **Style Rationale**: Headings and subjective language—such as "crude decibel thresholding," "arbitrary random cuts," "Acoustic-Only Timing Blindness," "Temporal Disorientation," and "destroys narrative stakes"—read as opinionated critique rather than neutral problem definitions. Reframe objectively around technical limitations.

### Finding 7: Uncalibrated Mastering Standard Comparison
* **Severity**: 🟡 Major
* **Affected Scope**: Line 250
* **Style Rationale**: Equating an audio RMS level $\ge 0.250$ with "commercial streaming standards" is technically inaccurate. Commercial broadcast/streaming standards normalize to integrated LUFS (-14 to -16 LUFS), whereas $\ge 0.250$ RMS corresponds to heavy dynamic compression (~ -12 dBFS RMS). Clarify that this is a project-specific social media loudness target.

### Finding 8: Hyperbolic Promotional Buzzwords
* **Severity**: 🟢 Nit
* **Affected Scope**: Lines 11, 41, 44, 67, 71, 122
* **Style Rationale**: Repetition of "masterpiece", "Bulletproof FFmpeg Multiplexing", "strictly preventing temporal paradoxes", and "snipes shot boundaries" introduces marketing hyperbole into technical specifications.
