# Consolidated EGM Review Report: Music System Adaptation (`luffy.py` -> `sanji.py`)

* **Target Document:** [docs/designs/music_system_adaptation_luffy_to_sanji.md](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/docs/designs/music_system_adaptation_luffy_to_sanji.md)
* **Author / Synthesizer:** Antigravity (EGM Review Coordinator)
* **Date:** 2026-11-16
* **Status:** Complete 8-Persona Consolidated Review (Stages 5, 6, 7, and 9)
* **Review Swarm Roster:**
  1. `egm-structural` (Structural Layout & Template Validator)
  2. `egm-comprehension` (Naive Reader & Zero-Assumption Persona)
  3. `egm-style` (Technical Copy Editor)
  4. `egm-inventive-catalyst` (TRIZ Contradiction Solver & Innovation Persona)
  5. `egm-design` (Hostile Design Critic & Failure Mode Analyst)
  6. `egm-zoom-out` (Skeptical Architect & Altitude/Simplicity Auditor)
  7. `egm-implementation-readiness` (Pragmatic Tech Lead & Execution Auditor)
  8. `egm-codebase-details` (Pedantic Codebase Quality Auditor)

---

## 1. Executive Summary & Review Verdict

### Final Verdict: ⚠️ REVISION REQUIRED BEFORE EXECUTION (BLOCKERS IDENTIFIED)

The core architectural direction of adapting `thousand_sunny/luffy.py`'s music intelligence to `thousand_sunny/sanji.py` is sound: conversational speech constraints (90%–95% dialogue density) require fundamentally different gain curves, drop thresholds, and sidechain parameters than anime montage sakuga climaxes.

However, the 8 review personas unanimously identified critical flaws in the draft proposal:
1. **Runtime Execution Blockers:** The proposal references non-existent methods (`verify_audio_rms` in `SanjiPodcastEngine`), undefined variables (`bgm_slice_wav`), and unhandled negative time offsets that crash FFmpeg (`Invalid start time`).
2. **Acoustic Speech Clashes:** Silence vacuums cutting mid-word without phonetic anchoring, 25ms unattenuated transient blasts over the first consonant of a punchline, and indefinite climax volume persistence.
3. **Architectural Duplication (Core Engine Bypass):** Copy-pasting procedural FFmpeg scripts and magic-number heuristics into `sanji.py` rather than parameterizing `AudioDirector` and `MusicMixer`.
4. **DSP Gain Staging Collisions:** Layering arbitrary heuristic makeup gain on top of `loudnorm` (EBU R128), causing double-compression and audible pumping.

---

## 2. Unified Review Matrix

| ID | Category | Severity | Reviewer | Core Finding Summary | Remediation Required |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **B-01** | Acoustic / Audio | 🔴 **Blocker** | `egm-design`, `egm-catalyst` | **Drop Alignment & Silence Vacuum Snapping Failure:** Vacuum cuts mid-word if estimated by LLM. | Bind drop anchor strictly to Whisper word start timestamp: `Drop_Anchor = word[punchline].start`. Place vacuum in inter-word gap. |
| **B-02** | Codebase Integrity | 🔴 **Blocker** | `egm-codebase`, `egm-techlead` | **Missing Method `verify_audio_rms`:** Calling `self.verify_audio_rms` in `SanjiPodcastEngine` triggers `AttributeError`. | Migrate `verify_audio_rms` to `AcousticDSP` or define it explicitly in `sanji.py`. |
| **B-03** | DSP / Metering | 🔴 **Blocker** | `egm-codebase`, `egm-zoom-out` | **Measurement Ordering Flaw:** Measuring pre-normalized `dialogue_wav` makes makeup gain permanently 1.4x (dead logic). | Measure raw audio from `reframed_mp4` *before* normalization, or eliminate heuristic makeup in favor of `loudnorm`. |
| **B-04** | DSP / FFmpeg | 🔴 **Blocker** | `egm-design`, `egm-techlead` | **Negative Offset Desynchronization & Crash:** When $T_{\text{drop}} < T_{\text{impact}}$, negative offset crashes FFmpeg `atrim`. | Clamp offset to 0.0 and inject `adelay={delay_ms}\|{delay_ms},apad=whole_dur={clip_dur}`. |
| **B-05** | Sourcing / Audio | 🔴 **Blocker** | `egm-design` | **Vocal Contamination via Blind `yt-dlp`:** Downloaded tracks with singing clash in 300Hz-3.4kHz vocal corridor. | Local curated library first; add vocal energy rejection gating using `AcousticDSP` spectral flux. |
| **B-06** | Codebase Integrity | 🔴 **Blocker** | `egm-codebase`, `egm-techlead` | **Undeclared Variable `bgm_slice_wav`:** Variable referenced without prior extraction. | Document explicit extraction or analyze `track.file_path` directly. |
| **B-07** | FFmpeg / Duration | 🔴 **Blocker** | `egm-techlead`, `egm-zoom-out` | **Track Shorter Than Clip Causes Silence:** If BGM < clip duration, `amix` cuts audio early. | Enforce looping (`aloop=loop=-1:size=2e+09`) and duration padding (`apad=whole_dur=...`). |
| **M-01** | Architecture | 🟡 **Major** | `egm-zoom-out` | **Core Engine Bypass:** Monolithic filter logic duplicated in `sanji.py` instead of reusing `AudioDirector` & `MusicMixer`. | Parameterize `AudioDirector.calculate_drop_alignment(profile="podcast")` and pass plan to `MusicMixer`. |
| **M-02** | Acoustic / Audio | 🟡 **Major** | `egm-zoom-out`, `egm-design` | **Acoustic Transient Burst / Syllable Pop:** 25ms compressor attack creates a volume spike over punchline start. | Ramp BGM volume smoothly or hold at `dlg_vol` during speech resumption. |
| **M-03** | Acoustic / Audio | 🟡 **Major** | `egm-codebase`, `egm-techlead` | **Unbounded Climax Volume Persistence:** `volume_expr` leaves BGM at `climax_vol` indefinitely after the drop. | Add decay window `boost_et = min(clip_dur, rel_impact + 5.0)` decaying back to `dlg_vol`. |
| **M-04** | DSP / Mastering | 🟡 **Major** | `egm-design`, `egm-zoom-out` | **Double Loudnorm & Compressor Conflict:** Vocal stem loudnorm + master bus loudnorm causes pumping. | Apply dynamic EQ/highpass on vocal stem; apply `loudnorm` once on the final multiplexed mix. |
| **M-05** | DSP / Loudness | 🟡 **Major** | `egm-design` | **Un-Gated Mean RMS Distorts Makeup Gain:** Pauses drag down mean RMS, over-amplifying room noise. | Gate loudness measurement strictly by active Whisper word timestamps or VAD. |
| **M-06** | Architecture / API | 🟡 **Major** | `egm-comprehension`, `egm-codebase` | **Missing Mode B Spec & API Incompatibility:** Mode B omitted in Sec 5; `mix_ducked_bed` lacks `music_vol` param. | Document Mode B filtergraph; update `MusicMixer.mix_ducked_bed` to accept dynamic `music_vol`. |
| **M-07** | FFmpeg Filter | 🟡 **Major** | `egm-codebase` | **Malformed Input Pad in `sanji.py` `bgm_af`:** Missing `[1:a]` causes stream specifier error. | Prefix filtergraph with `[1:a]atrim=start=...`. |
| **M-08** | Codebase Integrity | 🟡 **Major** | `egm-codebase` | **Dead Logic in `makeup`:** Calculated `makeup` is not passed to `af_voice`. | Update `af_voice` string to inject `makeup={makeup:.2f}`. |
| **M-09** | FFmpeg / Audio | 🟡 **Major** | `egm-techlead` | **Sample Rate & Channel Mismatch:** Mixed 44.1k/48k or mono/stereo causes filtergraph failure. | Mandate `aformat=sample_rates=48000:channel_layouts=stereo` on all inputs. |
| **M-10** | Simplicity / YAGNI | 🟡 **Major** | `egm-zoom-out`, `egm-comprehension` | **Premature Genre Taxonomy:** Hardcoded 3-tier taxonomy is redundant with AI Director. | Let LLM Director output contextual mood query directly; provide clean fallbacks. |
| **M-11** | TRIZ Innovation | 🟡 **Major** | `egm-catalyst` | **Formant Notch Carving vs Broadband Ducking:** Ducking entire track loses acoustic weight. | Apply dynamic notch (-12 dB) at 1.0 kHz–4.0 kHz vocal presence zone, leaving sub-bass intact. |
| **N-01** | Structure | 🟢 **Nit** | `egm-structural` | **Incomplete Section Hierarchy:** Missing Sections 5.3 and 5.4 corresponding to diagram boxes. | Add Section 5.3 (Song Scouting) and Section 5.4 (Mastering Conformance). |
| **N-02** | Style | 🟢 **Nit** | `egm-style` | **Anthropomorphic Fluff & Uncalibrated Claims:** Words like "sacred", "guarantees zero dropped audio". | Refactor to precise engineering language ("enforces stream mapping"). |
| **N-03** | Testing | 🟢 **Nit** | `egm-techlead`, `egm-codebase` | **Untestable Inline Logic:** Unit tests in Sec 6 require running full video pipeline. | Decouple pure math helpers (`calculate_makeup_gain`, `calculate_bgm_levels`) for unit testing. |
| **N-04** | FFmpeg Filter | 🟢 **Nit** | `egm-techlead` | **Missing `:eval=frame` & Vacuum Guard:** Missing per-frame evaluation flag and early drop guard. | Add `:eval=frame` and fallback to Mode B if `rel_impact < 1.0s`. |

---

## 3. Deep-Dive on Critical Findings & Architectural Remediations

### 3.1 [B-01 & M-02] Acoustic Prosodic Drop Anchoring & Transient Clamping
* **Problem:** In conversational audio, an LLM-estimated `peak_impact_time` can land in the middle of a spoken word. Cutting audio 0.35s prior to this arbitrary float cuts the speaker mid-syllable. Furthermore, when the vacuum ends at $t = \text{rel\_impact}$, surging BGM to `0.50` creates a 25ms unattenuated transient spike before sidechain compression engages.
* **Remediation:**
  1. **Prosodic Snapping:** When `music_mode == "drop_aligned"`, snap `rel_impact` strictly to the start of the punchline word:
     $$\text{Drop\_Anchor} = \text{word}[\text{punchline\_start}].\text{start}$$
  2. **Inter-Word Silence Vacuum:** The vacuum must occupy the natural pause between the preceding word and the punchline:
     $$\text{vac\_st} = \max(\text{Drop\_Anchor} - 0.35, \text{word}[\text{prev}].\text{end}), \quad \text{vac\_et} = \text{Drop\_Anchor}$$
  3. **Transient Suppression:** If speech resumes immediately at `Drop_Anchor`, BGM volume must not spike to `climax_vol`. It must ramp gently to `dlg_vol`, or only surge to `climax_vol` if the speaker pauses for $\ge 0.5$s post-drop.

### 3.2 [B-02 & B-06] Shared Audio Metering in `AcousticDSP`
* **Problem:** `self.verify_audio_rms` is called in `SanjiPodcastEngine` but only exists in `LuffyAnimeEngine`. `bgm_slice_wav` is referenced without extraction.
* **Remediation:**
  1. Add `verify_audio_rms(audio_path: Union[str, Path]) -> float` to `thousand_sunny/core/acoustic_dsp.py`, returning `-99.0` on silence/failure.
  2. Slicing logic must be formalized or avoided entirely by passing `track.file_path` directly to `MusicMixer` with trim parameters.

### 3.3 [B-04 & B-07] Mathematical Offset Clamping & Duration Padding
* **Problem:** When $T_{\text{drop\_song}} < T_{\text{impact\_video}}$, $\text{Song\_Start\_Offset} < 0$. Passing negative values to FFmpeg `atrim` causes immediate filter crashes. If the song is shorter than the clip, mixing aborts early.
* **Remediation:**
  ```python
  if song_start_offset < 0:
      delay_sec = abs(song_start_offset)
      delay_ms = int(round(delay_sec * 1000))
      bgm_prefix = f"[1:a]adelay={delay_ms}|{delay_ms},apad=whole_dur={clip_dur:.2f},"
  else:
      bgm_prefix = f"[1:a]atrim=start={song_start_offset:.2f},asetpts=PTS-STARTPTS,aloop=loop=-1:size=2e+09,atrim=duration={clip_dur:.2f},"
  ```

### 3.4 [M-01 & M-06] Reusing Core Engines (`AudioDirector` & `MusicMixer`)
* **Problem:** Instead of maintaining disparate FFmpeg filtergraph strings in `luffy.py`, `sanji.py`, and `zoro.py`, core functionality must reside in `AudioDirector` and `MusicMixer`.
* **Remediation:**
  1. **`AudioDirector.calculate_drop_alignment`**:
     Add `profile: str = "anime"` parameter. When `profile="podcast"`, generate podcast-safe volume expressions (dialogue gain = 0.28, climax gain = 0.48, post-drop decay = 4.5s).
  2. **`MusicMixer.mix_ducked_bed`**:
     Add `music_vol: Optional[float] = None` and `drop_plan: Optional[DropPlacementPlan] = None` to the method signature. This combines looping, drop-vacuum envelope, sidechain ducking, and `-14 LUFS` mastering into a **single FFmpeg pass**.

### 3.5 [M-11] Spectral Formant Notch Carving (TRIZ Innovation)
* **Problem:** Standard sidechain ducking attenuates the entire music spectrum broadband. When BGM is ducked to 0.22, basslines and kick drums vanish, leaving the podcast feeling flat and thin.
* **Remediation:**
  Split ducking into dual bands:
  - Band 1 (Vocal corridor 1.0 kHz–4.0 kHz): Ducked heavily (-14 dB) via sidechain compressor or dynamic peaking EQ.
  - Band 2 (Sub-bass 40 Hz–120 Hz and Air >8 kHz): Ducked gently (-4 dB to -6 dB).
  This keeps the cinematic warmth and modern low-end punch while keeping spoken words 100% intelligible.

---

## 4. Traceability & Action Item Plan

All findings from this review will be directly resolved in:
1. **Design Document Update:** `docs/designs/music_system_adaptation_luffy_to_sanji.md` (and mirrored to `<Artifact Directory Path>`).
2. **Core Engine Parameterization:** `thousand_sunny/core/audio_director.py` and `thousand_sunny/core/music_mixer.py`.
3. **Podcast Engine Refactoring:** `thousand_sunny/sanji.py` (`sculpt_audio` and `scout_and_download_song`).
4. **Verification Suite Expansion:** `thousand_sunny/verify_codebase_integrity.py` (adding pure math tests for gain curves and drop offsets).
