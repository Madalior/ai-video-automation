# Goldfish Annotated Review Report

**Status:** resolved  
**Target:** `docs/designs/podcast_whop_engine_sanji.md` (`full file`, Lines 1–326)  
**Resolution Summary:** 19 accepted fixes applied to design document, 2 contested items retained/abandoned per architecture principles (IC-2 dynamic split abandoned, CRIT-M7 ffmpeg filtergraph abandoned), 0 escalated, 0 declined. Design finalized and ready for Phase 1–4 implementation.

## Prioritized Findings & AI Suggestions

### Issue 1: Breaking Parameter Renaming in `SanjiPodcastEngine.__init__` [`egm-implementation-readiness`, `egm-codebase-details`] - Severity: Blocker
*   **Affected Scope:** [Lines 271–292](docs/designs/podcast_whop_engine_sanji.md#L271-L292) (`## Component Contracts & CLI Schema`)
*   **Discrepancy Description:** The proposed constructor signature in the design document introduces breaking parameter renames (`clips` vs `num_clips`, `style` vs `caption_style`, `model_name` vs `llm_model`, adds `aspect_ratio`, drops `work_dir`).
*   **Rationale:** Existing call-sites in `thousand_sunny/sunny.py` (L167–174) and `thousand_sunny/verify_codebase_integrity.py` (L299–305) invoke `SanjiPodcastEngine` with keyword arguments `num_clips`, `caption_style`, and `llm_model`. Changing the signature without alias resolution causes immediate `TypeError` runtime failures across the codebase.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The critique accurately identifies an interface breaking change. Implementing backward-compatible alias resolution preserves both the clean CLI parameter naming and existing callers.
*   ***Proposed Edit:***
    *   Location: Lines 271–292 (`#### 2. SanjiPodcastEngine Class Signature`)
    *   Change: Update constructor signature and add alias resolution logic:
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
        ```

---

### Issue 2: Missing CLI Argument `--aspect-ratio` [`egm-codebase-details`, `egm-implementation-readiness`] - Severity: Blocker
*   **Affected Scope:** [Lines 258–268](docs/designs/podcast_whop_engine_sanji.md#L258-L268) (`#### 1. CLI Interface`)
*   **Discrepancy Description:** The CLI example specifies `--aspect-ratio 1:1`, but `build_arg_parser()` in `thousand_sunny/sanji.py` does not define this flag, causing `argparse.ArgumentError: unrecognized arguments: --aspect-ratio 1:1`.
*   **Rationale:** The CLI command documented in the specification cannot be executed without adding the argument to `build_arg_parser()`. Layout precedence between `--aspect-ratio` and `--split-layout` must also be defined.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Adding `--aspect-ratio` with choices `["1:1", "9:16"]` (default `"1:1"`) enables seamless CLI usage while preserving `--split-layout` for dual-panel configurations.
*   ***Proposed Edit:***
    *   Location: Lines 245 and Lines 258–268
    *   Change: Add `--aspect-ratio` specification to Phase 1 in the Implementation Plan and define layout precedence: in podcast mode, `aspect_ratio` governs canvas dimensions (`1080x1080` vs `1080x1920`); in split-screen mode, `split_layout` defines panel orientation (`9:16` vertical stack vs `1:1` side-by-side).

---

### Issue 3: Broken Algorithm Pseudocode & Non-Existent Function [`egm-codebase-details`, `egm-implementation-readiness`] - Severity: Blocker
*   **Affected Scope:** [Lines 296–307](docs/designs/podcast_whop_engine_sanji.md#L296-L307) (`#### 3. Framing Decision Rules`)
*   **Discrepancy Description:** `build_podcast_frame_plan` does not exist, and the pseudocode invokes `build_scene_timeline` without passing the mandatory positional argument `total_frames: int`. Furthermore, the comment incorrectly asserts that `build_scene_timeline` yields spatial coordinates.
*   **Rationale:** `build_scene_timeline` requires `total_frames: int` and only returns speaker assignment states (`mode`, `speaker`). Spatial coordinates are calculated downstream by `compute_square_crop_box` inside `PodcastFramingRenderer.render`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Aligning pseudocode with the real signature of `thousand_sunny/core/split_screen.py` clarifies the two-step rendering process.
*   ***Proposed Edit:***
    *   Location: Lines 294–307
    *   Change: Replace `#### 3. Framing Decision Rules` with:
        ```python
        # In thousand_sunny/core/split_screen.py (PodcastFramingRenderer.render execution trace):
        timeline = build_scene_timeline(
            speaker_turns=speaker_turns,
            fps=fps,
            total_frames=total_frames,
            allow_split=False,
            speaker_debounce=1.2,
        )
        for frame_idx, state in enumerate(timeline):
            active_speaker = state["speaker"]
            target_cx = calibrated_speaker_coords.get(active_speaker, fallback_center_x)
            crop_box = compute_square_crop_box(target_cx, source_w, source_h)
        ```

---

### Issue 4: Complete Absence of Mandatory "Risks & Limits" Section [`egm-design`] - Severity: Blocker
*   **Affected Scope:** [Lines 1–238](docs/designs/podcast_whop_engine_sanji.md#L1-L238) (`FeatureRange`)
*   **Discrepancy Description:** The specification completely omits a `## Risks & Limits` section, violating the mandatory Feature Specification Standard.
*   **Rationale:** Potential failure modes (tokenless PyAnnote degradation, YouTube bot blocks on song sourcing, Chromium memory leaks) are left without documented mitigations.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** A dedicated section establishes failure boundaries, offline fallbacks, and operational safeguards.
*   ***Proposed Edit:***
    *   Location: Insert before `## Non-Functional Requirements` (around Line 227)
    *   Change: Add:
        ```markdown
        --------------------------------------------------------------------------------

        ## Risks & Limits

        *   **Tokenless Diarization Degradation:** When `HUGGINGFACE_TOKEN` is unset or PyAnnote fails, the engine falls back to a centered wide two-shot crop (`1080x1080`) rather than attempting ungrounded speaker jump cuts.
        *   **Offline / Network Sourcing Resilience:** If YouTube soundtrack acquisition fails due to network outage or bot detection, the engine falls back to local ambient beds in `thousand_sunny/assets/audio/` without halting pipeline execution.
        *   **Headless Browser Resource Limits:** Playwright Chromium caption generation executes with `--disable-gpu` and explicit page recycling per clip to avoid memory leaks. If Chromium is unavailable, the engine cascades cleanly to native ASS burning.
        *   **Multi-Speaker Capacity Limit:** Active jump-cut tracking is bounded to $N \le 2$ primary speakers. For group discussions ($N \ge 3$), the engine defaults to a centered wide two-shot crop to prevent visual disorganization.
        ```

---

### Issue 5: Spatial-Acoustic Grounding Failure in Multi-Speaker Diarization [`egm-design`, `egm-inventive-catalyst`] - Severity: Blocker
*   **Affected Scope:** [Lines 36–40, 163–169](docs/designs/podcast_whop_engine_sanji.md#L36-L40) (`Face Tracking & Stage 3`)
*   **Discrepancy Description:** The design couples chronological PyAnnote speaker turns (`SPEAKER_00`, `SPEAKER_01`) directly to left-to-right sorted face bounding boxes (`sorted_faces[0]`, `sorted_faces[1]`).
*   **Rationale:** PyAnnote assigns speaker cluster IDs chronologically based on who speaks first in the audio file, having zero spatial awareness of physical seating. If the person seated on the right speaks first, PyAnnote assigns them `SPEAKER_00`, and the camera cuts to the silent person on the left 100% of the time.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Calibrating acoustic energy during solo vocal turns grounds speaker IDs to actual physical face positions without requiring heavy deep-learning lip-sync models.
*   ***Proposed Edit:***
    *   Location: Stage 3 Mode A (Lines 163–169) & Goals (Lines 36–40)
    *   Change: Specify that during Stage 1/3, the engine correlates vocal energy during initial solo speaker intervals with face bounding box positions to build a persistent `speaker_to_coord` mapping matrix. If confidence is low or $N \ge 3$, default to a centered wide two-shot crop.

---

### Issue 6: Undefined External Codebase & File Paths ("Going Merry") [`egm-comprehension`, `egm-zoom-out`] - Severity: Blocker
*   **Affected Scope:** [Lines 13–16, 243–251](docs/designs/podcast_whop_engine_sanji.md#L13-L16) (`Overview & Target Files`)
*   **Discrepancy Description:** The document refers to "Going Merry" as an external codebase and schedules phantom porting tasks for modules that already exist natively in `thousand_sunny/core/split_screen.py`.
*   **Rationale:** Codebase inspection reveals that `PodcastFramingRenderer`, `WebcamSplitRenderer`, and `build_scene_timeline` are already fully implemented in `thousand_sunny/core/split_screen.py`. Framing them as unported external code clutters the plan with phantom tasks.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Updating the document to declare direct reuse of `thousand_sunny.core.split_screen` eliminates confusion and establishes clean codebase reuse.
*   ***Proposed Edit:***
    *   Location: Overview (Lines 13–16) and Target Files Table (Lines 243–251)
    *   Change: Replace all references to "porting from Going Merry" with direct reuse of `thousand_sunny.core.split_screen` and `thousand_sunny.core.speaker_detector`.

---

### Issue 7: Undefined Audio Alignment Variables & Drop Alignment Role [`egm-comprehension`, `egm-zoom-out`] - Severity: Blocker
*   **Affected Scope:** [Lines 53–56, 177–182](docs/designs/podcast_whop_engine_sanji.md#L53-L56) (`Stage 4 Audio Sculpting`)
*   **Discrepancy Description:** Variables `T_drop` and `T_impact` are undefined, and porting anime battle drop alignment into conversational podcast dialogue violates YAGNI.
*   **Rationale:** Natural pauses $\ge 0.35$s occur continuously in normal speech; gating drops on a 0.35s pause causes jarring, false-positive beat drops during educational explanations. Continuous speech ducking via `MusicMixer` (`-14 LUFS` ceiling) solves 100% of the speech clarity requirement.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Define `T_drop` and `T_impact` formally, and designate `MusicMixer` continuous speech ducking as the primary universal audio architecture, making pause drop alignment an optional flag (`--auto-drop`).
*   ***Proposed Edit:</a>
    *   Location: Stage 4 (Lines 177–182) and Goals (Lines 53–56)
    *   Change: Define `T_drop` (timestamp of maximum acoustic energy peak in music stem) and `T_impact` (timestamp of climax emphasis in speech). Standardize on `MusicMixer` continuous ducking as default; make drop alignment opt-in.

---

### Issue 8: Split-Screen Resolution & Quality Gate Contradiction [`egm-design`, `egm-comprehension`] - Severity: Major
*   **Affected Scope:** [Lines 71, 194–196, 232, 321](docs/designs/podcast_whop_engine_sanji.md#L71) (`Stage 6 & Verification`)
*   **Discrepancy Description:** Split-screen mode outputs a `1080x1920` (9:16) stacked layout, but Stage 6 and the Verification Plan mandate an invariant `1080x1080` check, causing all split-screen clips to fail quality verification.
*   **Rationale:** The verification assertions must be layout-aware.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Parameterizing Stage 6 and the Verification Plan to assert `1080x1080` for podcast mode and `1080x1920` for split-screen stacked mode resolves the contradiction.
*   ***Proposed Edit:***
    *   Location: Stage 6 (Line 195), NFRs (Line 232), and Verification Plan (Line 321)
    *   Change: Assert expected resolution dynamically: `1080x1080` for 1:1 podcast mode, and `1080x1920` for 9:16 stacked split-screen mode.

---

### Issue 9: Split-Screen Subtitle Divider Collision [`egm-design`] - Severity: Major
*   **Affected Scope:** [Lines 49, 190](docs/designs/podcast_whop_engine_sanji.md#L49) (`Stage 5 Caption Engine`)
*   **Discrepancy Description:** Setting `captionYPercent = 74` or centering captions around the midline in a 9:16 stacked split screen causes kinetic text and shadows to collide directly with the 4px horizontal divider line at $Y = 960$ (50%).
*   **Rationale:** Subtitles must anchor inside designated panel safe zones away from seam lines.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Setting `captionYPercent = 42` for 9:16 stacked split screens places captions cleanly in the lower third of the upper dashboard panel without divider collision.
*   ***Proposed Edit:***
    *   Location: Lines 49 and 190
    *   Change: Update vertical positioning rule: `captionYPercent = 74` for 1:1 square video; `captionYPercent = 42` (lower third of upper panel) for 9:16 stacked split-screen video.

---

### Issue 10: False Assertion Regarding Tokenless Diarization Fallback [`egm-design`] - Severity: Major
*   **Affected Scope:** [Lines 150–151, 233](docs/designs/podcast_whop_engine_sanji.md#L150-L151) (`Stage 1 & NFRs`)
*   **Discrepancy Description:** Claiming that tokenless execution falls back to "spatial face-box clustering" is false; in code, tokenless execution returns `[]`, which freezes the camera on the leftmost face.
*   **Rationale:** The documentation must accurately reflect fallback behavior.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Documenting that tokenless execution cleanly defaults to a centered wide two-shot crop ensures graceful degradation without misleading the reader.
*   ***Proposed Edit:***
    *   Location: Lines 150–151 and Line 233
    *   Change: Replace "spatial face-box clustering" with: "falls back cleanly to a centered wide two-shot crop (`1080x1080`) encompassing both speakers without jump cuts."

---

### Issue 11: Dogmatic "Rejected by Author" Phrasing [`egm-design`] - Severity: Major
*   **Affected Scope:** [Lines 200–226](docs/designs/podcast_whop_engine_sanji.md#L200-L226) (`## Alternatives Considered`)
*   **Discrepancy Description:** All alternative rejections conclude with dogmatic, circular statements (`"Reason for Rejection: Rejected by author: The engine must deliver..."`) violating the Feature Specification Standard.
*   **Rationale:** Rejections must cite measurable engineering trade-offs (render latency, compute footprint, dependency reliability).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Replacing author mandates with technical trade-offs aligns the document with professional engineering standards.
*   ***Proposed Edit:***
    *   Location: Lines 206, 213, 218, 224
    *   Change: Rewrite rejections to cite quantifiable trade-offs: render latency (2s ASS vs 120s Remotion), mobile viewport constraints, and compute overhead.

---

### Issue 12: Uncalibrated Audience Retention Claims [`egm-style`] - Severity: Major
*   **Affected Scope:** [Lines 28, 205–206, 224](docs/designs/podcast_whop_engine_sanji.md#L28) (`Problem & Alternatives`)
*   **Discrepancy Description:** Assertions like "Static ASS subtitles lose viewer retention" and "maintain maximum engagement" are uncalibrated marketing claims.
*   **Rationale:** Technical specifications should focus on objective functional capabilities (e.g., dynamic spring-scale transforms, per-word keyframing, multi-layer CSS drop shadows).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Calibrating the language grounds the design in verifiable rendering capabilities.
*   ***Proposed Edit:***
    *   Location: Lines 28, 205–206, 224
    *   Change: Replace audience retention claims with objective functional differences: "Standard ASS subtitles lack dynamic React spring-scale transforms, per-word styling, and multi-layer glow drop shadows."

---

### Issue 13: Promotional Authenticity Modifiers & Subjective Jargon [`egm-style`] - Severity: Major
*   **Affected Scope:** [Lines 13, 16, 28, 45, 89, 158, 183](docs/designs/podcast_whop_engine_sanji.md#L13)
*   **Discrepancy Description:** Overuse of promotional modifiers ("Real", "True", "authentic", "clean", "proven") and subjective jargon ("ranks viral segments", "hook strength").
*   **Rationale:** Technical copy must be factual, dry, and objective.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Dropping promotional adjectives and calibrating scoring descriptions to concrete telemetry metrics (vocal RMS peaks, topical density) produces professional engineering documentation.
*   ***Proposed Edit:***
    *   Location: Throughout Lines 13–195
    *   Change: Drop "Real", "True", "authentic", "clean", "proven"; rephrase scoring to: "The director ranks candidate segments based on vocal decibel energy, prompt-directed topical density, and boundary silence intervals."

---

### Issue 14: Lack of Phased Implementation Structure [`egm-implementation-readiness`] - Severity: Major
*   **Affected Scope:** [Lines 241–251](docs/designs/podcast_whop_engine_sanji.md#L241-L251) (`## Detailed Implementation Plan`)
*   **Discrepancy Description:** The implementation plan provides only a high-level file summary table without sequential phases or execution steps.
*   **Rationale:** An implementer needs phased, actionable steps to execute the work without making independent architectural decisions.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Structuring the implementation into 4 sequential phases provides clear execution guidance.
*   ***Proposed Edit:***
    *   Location: Lines 241–253
    *   Change: Add 4 sequential implementation phases:
        - Phase 1: Parameter & CLI Argument Normalization (Aliases & `--aspect-ratio`).
        - Phase 2: Hybrid Framing & Geometry Routing (`split_screen.py` integration).
        - Phase 3: Audio Mastering & Remotion Option B Dispatch (`caption_burner.py`).
        - Phase 4: Codebase Integrity Suite Extensions & Test Assertion Verification.

---

### Issue 15: Reconcile Verification Plan Assertions [`egm-implementation-readiness`, `egm-codebase-details`] - Severity: Major
*   **Affected Scope:** [Lines 313–318](docs/designs/podcast_whop_engine_sanji.md#L313-L318) (`### Verification Plan`)
*   **Discrepancy Description:** The verification plan demands asserting `caption_engine="remotion"` default, but `sanji.py` line 77 currently defaults to `"auto"`. Furthermore, tests are listed as needing creation when they already exist.
*   **Rationale:** Verification assertions must match planned codebase modifications.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Clearly specify that `caption_engine` in `sanji.py` will transition its default from `"auto"` to `"remotion"`, and provide the exact test method signature to add to `TestThousandSunnyAlgorithms`.
*   ***Proposed Edit:</a>
    *   Location: Lines 313–318
    *   Change: State the transition of `caption_engine` default to `"remotion"`, and add explicit test method `test_sanji_defaults_and_caption_dispatch`.

---

### Issue 16: Dynamic Banter Split-Screen Engine Proposal [`egm-inventive-catalyst`] - Severity: Major
*   **Affected Scope:** Stage 3 Framing (`Going Merry Face Tracking`)
*   **Discrepancy Description:** Reviewer proposed dynamically splitting into dual-viewport panels whenever speaker exchange frequency exceeds $\ge 3$ turns in 4 seconds.
*   **Rationale:** On mobile 1:1 square screens, dual-panel slivers look cramped and visually frantic. Going Merry deliberately established `allow_split=False` with `speaker_debounce = 1.2s` to eliminate camera fluttering during banter.
*   ***AI Suggestion:*** CONTEST
*   ***Justification:*** The proposal introduces visual instability and violates the 1:1 mobile viewing standard established in `reference_bank/finalized_tracking_engine/README.md`.
*   ***Proposed Edit:***
    *   Location: None (Contested; retain debounced 1:1 jump cuts).

---

### Issue 17: Replacing OpenCV Loops with Complex FFmpeg Filtergraphs [`egm-design`] - Severity: Major
*   **Affected Scope:** Stage 3 Framing
*   **Discrepancy Description:** Reviewer demanded replacing Python OpenCV loops with complex native FFmpeg filtergraphs.
*   **Rationale:** The processing latency was caused by dense face tracking across 2-hour videos in Stage 1. By adopting JIT visual tracking strictly on the 2–3 selected 30–60s clips in Stage 3, OpenCV frame execution completes in under 15 seconds per clip. Assembling hundreds of dynamic keyframed crop parameters in FFmpeg strings is brittle and unmaintainable.
*   ***AI Suggestion:*** CONTEST
*   ***Justification:*** JIT visual tracking resolves the performance bottleneck cleanly without premature filtergraph optimization.
*   ***Proposed Edit:***
    *   Location: None (Contested; retain OpenCV for JIT clip framing).

---

### Issue 18: Audio Loudness Standards Inconsistency [`egm-design`] - Severity: Nit
*   **Affected Scope:** [Lines 178, 181, 195, 231](docs/designs/podcast_whop_engine_sanji.md#L178) (`Stage 4, Stage 6, NFRs`)
*   **Discrepancy Description:** Conflates digital peak decibels (`dBFS`) with integrated loudness (`LUFS`). FFmpeg `volumedetect` only inspects sample peaks.
*   **Rationale:** Integrated loudness requires `ebur128` filtering.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Standardizing audio validation on `ebur128` ($I = -14.0 \pm 1.0\text{ LUFS}$, $\text{TP} \le -1.5\text{ dBTP}$) aligns with broadcast standards.
*   ***Proposed Edit:***
    *   Location: Lines 195, 231, 322
    *   Change: Standardize audio validation on `ebur128`.

---

### Issue 19: Obsolete Variable References `(static_lx, static_rx)` [`egm-codebase-details`] - Severity: Nit
*   **Affected Scope:** [Line 247](docs/designs/podcast_whop_engine_sanji.md#L247)
*   **Discrepancy Description:** Cites non-existent variable names `(static_lx, static_rx)`.
*   **Rationale:** In `thousand_sunny/core/split_screen.py`, coordinates are named `(top_x1, bot_x1)` and `(cam_cx, cam_cy)`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Aligning terminology with codebase implementation.
*   ***Proposed Edit:***
    *   Location: Line 247
    *   Change: Replace `(static_lx, static_rx)` with `(top_x1, bot_x1)` and `(cam_cx, cam_cy)`.

---

### Issue 20: Formatting Inconsistencies & Alternative Numbering [`egm-structural`] - Severity: Nit
*   **Affected Scope:** [Lines 143, 202–220](docs/designs/podcast_whop_engine_sanji.md#L143)
*   **Discrepancy Description:** Inconsistent horizontal rules, colons inside bold tags, and numeric alternative headings (`Alternative 1:`) instead of alphabetical (`Alternative A:`).
*   **Rationale:** Blueprint template compliance.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Cleaning up Markdown syntax and headings matches project conventions.
*   ***Proposed Edit:***
    *   Location: Lines 143, 202–220
    *   Change: Standardize section dividers, move colons outside bold tags, and renumber alternatives alphabetically (`Alternative A:`, `Alternative B:`, etc.).

---

### Issue 21: Trailing Watermark Removal [`egm-style`] - Severity: Nit
*   **Affected Scope:** [Line 326](docs/designs/podcast_whop_engine_sanji.md#L326)
*   **Discrepancy Description:** Trailing conversational watermark `*Drafted with EGM*`.
*   **Rationale:** Unnecessary metadata.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Clean documentation footer.
*   ***Proposed Edit:***
    *   Location: Line 326
    *   Change: Delete line.
