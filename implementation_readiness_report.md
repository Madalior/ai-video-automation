# Stage 9: Implementation Readiness Test Report

* **Target File:** `docs/designs/anime_hype_engine_luffy.md` (Lines 260..328, `DetailedRange`)
* **Standard Applied:** `resources/document_standards/implementation-readiness-standard.md`
* **Reviewers:** `egm-implementation-readiness` (Pragmatic Tech Lead), `egm-codebase-details` (Pedantic Quality Auditor), `egm-style` (Technical Copy Editor)
* **Execution Mode:** Uninterrupted Full Flow

---

## Part 1: Pragmatic Tech Lead (`egm-implementation-readiness`) Findings

### Finding 1: Directorial Fallback Clause Violates User Mandate
* **Severity**: 🔴 Blocker
* **Affected Scope**: Line 270, `thousand_sunny/luffy.py`, and `thousand_sunny/core/unified_director.py`
* **Finding & Guidance**:
  * **Hurdle:** Line 270 instructs `plan_montage()` to *"invoke the LLM director (or consumes proven narrative storyboard for 1015)"*. This directly violates the explicit user mandate: *"if it falls error , so error , don't go with any other fallback script bcz it's the brain , expect the remaing is great"*. The engine's cognitive brain is the LLM. Falling back to deterministic scripts/storyboards hides failures, masks prompt regressions, and contradicts user instructions. Furthermore, lines 260–328 omit any failure and error-handling specification.
  * **Guidance:**
    1. Strike out the parenthetical clause `(or consumes proven narrative storyboard for 1015)` from `plan_montage()`.
    2. Explicitly specify the error-handling contract: when the LLM director API fails, times out, or produces unparseable JSON, the pipeline MUST immediately raise an explicit error (`DirectorialIntelligenceError` or `RuntimeError`) and terminate execution with a non-zero exit code.
    3. Include `thousand_sunny/core/unified_director.py` in the modified files list to remove or disable the catch-all deterministic fallback block (`if not response_json: ... _build_deterministic_masterpiece_plan()`).

### Finding 2: False Claims of File Creation / Modification State (Codebase Drift)
* **Severity**: 🔴 Blocker
* **Affected Scope**: Lines 264–284 (`Target Files to Create / Modify`, Items 1, 2, and 3)
* **Finding & Guidance**:
  * **Hurdle:** The plan misrepresents the workspace state by marking `thousand_sunny/luffy.py` as `(Create)` and `thousand_sunny/tests/test_luffy_orchestrator.py` as `(Create)`, and specifying setting `__version__ = "1.0.0"` in `thousand_sunny/__init__.py`.
    - `thousand_sunny/luffy.py` already exists (1,619 lines) with `LuffyAnimeEngine`.
    - `thousand_sunny/tests/test_luffy_orchestrator.py` already exists (237 lines).
    - `thousand_sunny/__init__.py` already exports `LuffyAnimeEngine` dynamically and is at version `"2.3.0"`. Setting it to `"1.0.0"` is a version regression.
    An implementer instructed to "Create" these files will either overwrite existing tested code or have to guess how to reconcile the existing 1,600+ line implementation with the new requirements.
  * **Guidance:**
    Change the scope for `thousand_sunny/luffy.py` and `thousand_sunny/tests/test_luffy_orchestrator.py` from `(Create)` to `(Modify)`. Provide an exact differential task list detailing what existing methods are being refactored, renamed, or added, and preserve `__version__ = "2.3.0"` in `__init__.py`.

### Finding 3: Missing Phased Decomposition and Checkpoints
* **Severity**: 🔴 Blocker
* **Affected Scope**: Lines 260–302 (`## Detailed Implementation Plan`)
* **Finding & Guidance**:
  * **Hurdle:** The plan contains no phased decomposition or incremental checkpoints, violating the Target Standard requirement: *"The plan must partition the work into logical, incremental phases. Each phase must leave the codebase in a stable, buildable, and testable state."* The current text is a flat, unsequenced list of files and bulleted responsibilities.
  * **Guidance:**
    Break the implementation into explicit sequential phases:
    - **Phase 1: Directorial Brain Strict Error Mode** (Remove fallback scripts in `unified_director.py` and enforce fail-fast exceptions).
    - **Phase 2: Orchestrator Interface & CLI Alignment** (Refactor `luffy.py` methods to match canonical signatures, wire up strict error propagation, and expose CLI flags).
    - **Phase 3: Test Suite Updates & Validation** (Update `test_luffy_orchestrator.py` with mock failure tests and verify end-to-end telemetry).
    Each phase must have a concrete verification command to confirm system stability before moving to the next.

### Finding 4: Zero-Decision Rule Violations in Method Specifications
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 267–275 (`LuffyAnimeEngine` method specifications)
* **Finding & Guidance**:
  * **Hurdle:** Violates the Zero-Decision Rule. The method declarations omit typed signatures, argument lists, return contracts, and execution rules:
    - `__init__(video_path, bgm_path, output_path, config)`: `config` is unelaborated. What keys are supported, what are their defaults, and how do they map to CLI arguments?
    - `extract_telemetry()`: Missing parameter list and return type. What exact hash calculation is used for cache validation?
    - `plan_montage()`: Consumes what data structure? What schema does it return?
    - `assemble_video()`: Does it use stream copy (`-c copy`) or intermediate re-encoding (e.g. `-c:v libx264 -crf 17`)? Leaving this choice unstated forces the developer to make an architectural trade-off.
    - CLI `main()`: Missing defaults, types, and required vs. optional constraints for `--style`, `--aspect`, `--use-cache`, and `--keep-intermediates`.
  * **Guidance:**
    Document complete Python method signatures with type annotations, docstrings, and explicit dataclass/dictionary return schemas for every method in `LuffyAnimeEngine`. Explicitly define the video assembly FFmpeg encoding flags and CLI default arguments.

### Finding 5: Test Plan Lacks Edge Cases, Error Assertions, and Programmatic Tooling
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 285–293 & 305–324 (`Unit & Integration Test Suite` & `Verification Plan`)
* **Finding & Guidance**:
  * **Hurdle:** The test plan lacks edge cases, error assertions, and programmatic validation tooling:
    - Zero tests verify that an LLM failure raises an error and halts execution without triggering a fallback script.
    - No tests verify behavior when Whisper fails, scene detection returns 0 cuts, or input media paths are invalid.
    - Verification Plan items (Lines 321–322: *"Audio track exhibits 0.3s silence vacuum... master audio RMS >= 0.250 with zero clipping"*) have no programmatic verification steps.
  * **Guidance:**
    1. Add mandatory edge-case test cases in `test_luffy_orchestrator.py`: `test_llm_director_failure_raises_exception()` (verifying fail-fast without fallback), `test_invalid_media_inputs()`, and `test_whisper_telemetry_cache_invalidation()`.
    2. Provide an automated audio measurement snippet or CLI command (e.g., using `ffmpeg -af astats` or Python `numpy`/`scipy` RMS calculation script) to programmatically assert `RMS >= 0.250` and `True Peak <= -0.1 dBFS`.

### Finding 6: Unspecified Snippets for README Modifications
* **Severity**: 🟢 Nit
* **Affected Scope**: Lines 294–301 (`README.md (Modify)`)
* **Finding & Guidance**:
  * **Hurdle:** The proposed changes describe topics in bullet points rather than providing the exact markdown snippet and target heading placement.
  * **Guidance:**
    Provide the exact markdown snippet and target heading placement.

---

## Part 2: Pedantic Quality Auditor (`egm-codebase-details`) Findings

### Finding 1: Direct Mandate Violation on Fallback Scripts
* **Severity**: 🔴 Blocker
* **Affected Scope**: Line 270, `thousand_sunny/luffy.py:621-631`, `thousand_sunny/core/unified_director.py:185-191`
* **Discrepancy Description & Rationale**: The Detailed Implementation Plan states in line 270 that the orchestrator *"invokes the LLM director (or consumes proven narrative storyboard for 1015)"*. In the codebase, `luffy.py:621-631` unconditionally intercepts Episode 1015 / 1071 runs and bypasses the AI director via hardcoded deterministic storyboards (`get_proven_1015_storyboard()`, `get_proven_1071_storyboard()`). Furthermore, `unified_director.py:185-191` catches API exceptions to quietly fall back to `_build_deterministic_masterpiece_plan()`. The plan must document removing/disabling these silent fallback bypasses so that any LLM directing failure raises an explicit runtime error.

### Finding 2: False Claims of File Creation / Modification State
* **Severity**: 🔴 Blocker
* **Affected Scope**: Lines 264, 285, 294
* **Discrepancy Description & Rationale**:
  - Line 264 marks `thousand_sunny/luffy.py` as `(Create)`, but it already exists as an active 1,619-line orchestrator.
  - Line 285 marks `thousand_sunny/tests/test_luffy_orchestrator.py` as `(Create)`, but it already exists as a 237-line test suite.
  - Line 294 marks `README.md` as `(Modify)` to add an "Anime Hype Engine (`luffy.py`)" section, but `README.md` lines 261–280 already contain this exact section with CLI usage and architecture descriptions.

### Finding 3: Package Version Downgrade and Redundant Export Proposal
* **Severity**: 🔴 Blocker
* **Affected Scope**: Lines 278–283, `thousand_sunny/__init__.py:5-19`
* **Discrepancy Description & Rationale**:
  - `LuffyAnimeEngine` is already exported via lazy `__getattr__` and `__all__` in `thousand_sunny/__init__.py:8-19`.
  - The package version is already at `__version__ = "2.3.0"`. Setting it to `"1.0.0"` would regress the package version across all existing submodules.

### Finding 4: Non-Existent Method Names and Signatures in `LuffyAnimeEngine`
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 267–274, `thousand_sunny/luffy.py:66-118`
* **Discrepancy Description & Rationale**:
  - Document specifies `plan_montage()`; actual method is `plan_with_ai_director(dialogues, scenes) -> Tuple[List[Dict[str, Any]], DropPlacementPlan]`.
  - Document specifies `assemble_video()`; actual method is `assemble_shots(shots, words=words) -> Tuple[Path, List[Dict[str, Any]], float]`.
  - Document specifies `burn_and_multiplex()`; actual methods are `generate_subtitles(timeline_cues) -> Path` and `multiplex_and_render(assembly_mp4, master_audio, ass_path) -> Path`, or `caption_burner.burn_captions(...)`.
  - Constructor takes explicit keyword arguments (`aspect_ratio`, `style`, `caption_engine`, `use_cache`, `keep_intermediates`, `work_dir`, `model_name`, `auto_song`, `song_query`, `scene_query`), not a generic `config` dict.
  - Core submodules initialized in `__init__` omitted from the plan: `HivemindScout`, `SandwichSniper`, `ShotScanner`, `AcousticDSP`, `MotionAnalyzer`, `Downloader`, and `SpeechEngine`.

### Finding 5: False Claim of MD5 Hash Caching & Non-Existent Test Reference
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 269, 289, `thousand_sunny/luffy.py:169-204`
* **Discrepancy Description & Rationale**: Telemetry caching in `luffy.py` does not compute or compare MD5 hashes; it searches for filename patterns (`*{stem}*words*.json`, `scene_tokens_{stem}.json`, etc.). Furthermore, `test_cache_hash_resolution` does not exist in `test_luffy_orchestrator.py`.

### Finding 6: Omission of Critical CLI Arguments and Primary Remotion Engine
* **Severity**: 🟡 Major
* **Affected Scope**: Line 275, `thousand_sunny/luffy.py:1522-1565`
* **Discrepancy Description & Rationale**: The plan documents basic CLI options but omits active CLI arguments present in `luffy.py`: `--caption-engine` (choices: `remotion` [default] or `ass`), `--model`, `--auto-song`, `--song-query`, `--scene-query`. Furthermore, `luffy.py` uses Remotion (`Going Merry Remotion Option B`) as its default rendering engine, with ASS subtitles as an alternative mode, whereas the plan only describes ASS burning via FFmpeg Lanczos.

### Finding 7: Test Suite Scope Drift and Non-Existent Test Names
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 285–293, `thousand_sunny/tests/test_luffy_orchestrator.py`
* **Discrepancy Description & Rationale**: The plan lists test names that do not match the codebase (`test_luffy_engine_init` vs `test_engine_initialization`, `test_cache_hash_resolution` which does not exist, `test_cli_argument_parsing` which does not exist), and omits actual critical tests already implemented (`test_ass_timestamp_formatting`, `test_subtitles_generation`, `test_two_sword_caption_generation`, `test_song_scouting_and_drop_detection`, `test_1071_duration_enforced_50_to_90`).

### Finding 8: Missing `thousand_sunny.luffy` in Verification Module Audit
* **Severity**: 🟢 Nit
* **Affected Scope**: Line 309, `thousand_sunny/verify_codebase_integrity.py:62-78`
* **Discrepancy Description & Rationale**: `verify_codebase_integrity.py` audits core imports for `thousand_sunny.sanji` and `thousand_sunny.zoro`, but omits `thousand_sunny.luffy`. Adding `thousand_sunny.luffy` ensures full parity.

---

## Part 3: Technical Copy Editor (`egm-style`) Findings

### Finding 1: Promotional Hyperbole in Verification Plan
* **Severity**: 🟡 Major
* **Affected Scope**: Lines 321–323
* **Style Rationale**: Line 321 uses emotive phrasing ("distinct 0.3s silence vacuum", "explosive orchestral punch") instead of precise, testable acoustic targets. Line 323 employs decorative buzzwords ("Radiant Gold", "floating placement") without actionable parameters. Calibrate to exact measurable targets: attenuation $\le -40\text{ dBFS}$ from $42.8\text{s}$ to $43.1\text{s}$, step gain $+4\text{ dB}$ at $43.1\text{s}$, ASS color `&H00D7FF&`, and `MarginV \ge 180\text{ px}`.

### Finding 2: Uncalibrated Claim on Test Suite Guarantees
* **Severity**: 🟡 Major
* **Affected Scope**: Line 292
* **Style Rationale**: Stating that tests "guarantee pipeline stability across changes" is an unprovable overpromise. Calibrate to: "Validates core orchestration logic and guards against regressions across pipeline modifications."

### Finding 3: Jargon and Colloquial Phrasing
* **Severity**: 🟢 Nit
* **Affected Scope**: Lines 270–273
* **Style Rationale**: Replace "proven narrative storyboard" with "preconfigured storyboard", "where-to-where segment" with "start/end timestamp interval", "digital silence vacuum" with "-40 dB attenuation window", and "crescendo boost" with "+4 dB gain boost".

### Finding 4: Subjective Test Artifact Naming
* **Severity**: 🟢 Nit
* **Affected Scope**: Lines 299, 315, 318, 320
* **Style Rationale**: Replace `test_luffy_masterpiece.mp4` with neutral naming `test_luffy_output.mp4`, "1015 Cold Walk Experience pipeline" with "Episode 1015 benchmark pipeline", and "crisp Lanczos scaling" with exact resolution 1080x1080 and filter `flags=lanczos`.

### Finding 5: Non-Technical Footer
* **Severity**: 🟢 Nit
* **Affected Scope**: Line 327
* **Style Rationale**: Drop `*Drafted with EGM*` attribution artifact from engineering design specification.
