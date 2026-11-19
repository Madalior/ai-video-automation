# Universal Anime Engine Deep Audit: `luffy.py`, `thousand_sunny/core/`, and `clipper/`

* **Target Goal:** Transform `thousand_sunny/luffy.py` into a fully autonomous, universal engine capable of ingesting and editing **any episode from any anime** end-to-end.
* **Architectural Invariant:** Preserve and protect the 5-dataset LLM payload, Rubik's cube forward montage solver, mathematical audio vacuum sculpting, and kinetic subtitles.
* **Directorial Invariant:** Strict fail-fast brain contract (zero deterministic fallback scripts).

---

## 1. Audit of `luffy.py` & All 13 Subsystems in `thousand_sunny/core/`

| Subsystem File | Class / Responsibility | Current Status in `luffy.py` | Readiness for Any Anime | Action Needed |
| :--- | :--- | :--- | :--- | :--- |
| **`luffy.py`** | Master Orchestrator | Active (1,619 lines) | **Blocked by 4 hardcoded bottlenecks:**<br>1. Intercepts 1015/1071 storyboards<br>2. Filters dialogue to 1130s–1385s<br>3. Hardcodes song as *Experience*<br>4. Hardcodes One Piece hero words | Remove episode-specific bypasses; route all runs through dynamic telemetry; move 1015/1071 to `--preset` flags for unit tests. |
| **`core/unified_director.py`** | 5-Dataset LLM Director, Climax Sanitation | Active | **Blocked by silent fallback:** Line 185 catches Gemini errors and runs `_build_deterministic_masterpiece_plan()`. | Remove silent fallback; raise `DirectorialIntelligenceError` on API failure; maintain `sanitize_climax_shots_with_visual_telemetry`. |
| **`core/rubiks_montage_engine.py`**| Combinatorial Editorial Solver (Option 1) | Active | **Fully General-Purpose:** Enforces forward chronological flow, colorway harmony (Hook $\to$ Build $\to$ Climax $\to$ Aftermath), and prevents time-travel paradoxes. | Keep 100% intact. Wire directly to dynamic shot lists. |
| **`core/audio_director.py`** | Mathematical Drop Placement, Silence Vacuum | Active | **Fully General-Purpose:** Implements `Song_Start = T_drop - T_impact`, dynamic $-40\text{ dB}$ vacuum, $+4\text{ dB}$ boost, dialogue ducking, and `normalize=0`. | Keep 100% intact. Ensure $T_{\text{impact}}$ is dynamically provided by the director. |
| **`core/motion_analyzer.py`** | Farneback Optical Flow, Kinetic Scoring | Active | **General-Purpose:** Computes kinetic scores and directional chaos across scene cuts. | Optimize frame extraction (batch FFmpeg calls) to prevent latency blowout on 24-minute episodes. |
| **`core/acoustic_dsp.py`** | Audio Signal Processing, Drop Detection | Active | **General-Purpose:** Scans PCM arrays to find volume thresholds and energy peaks. | Connect to any candidate BGM track to automatically find $T_{\text{drop}}$. |
| **`core/boundary_sniper.py`** | Scene Cut Snapping (`gt(scene,0.25)`) | Active | **General-Purpose:** Snaps speech boundaries to visual cuts without drift. | Keep intact. |
| **`core/speech_engine.py`** | Groq Whisper Large V3 Turbo | Active | **General-Purpose:** Rapid word-level transcription with local fallback. | Keep intact; ensure full-episode chunking handles 20+ minute audio cleanly. |
| **`core/caption_burner.py`** | Remotion & ASS Subtitle Burning | Active | **General-Purpose:** Renders styled 2-Sword / Radiant Gold typography. | Keep intact. |
| **`core/caption_keyword_detector.py`**| Hero Keyword Detection | **Dormant:** Initialized in `__init__`, but bypassed in `run()` in favor of hardcoded One Piece words (`RED ROC`, `PIRATES`). | **Wire into `run()`:** Dynamically extract hero words from any anime dialogue (e.g. `DOMAIN EXPANSION`, `HOLLOW PURPLE`, `BANKAI`, `SUN BREATHING`). |
| **`core/sandwich_sniper.py`** | Dialogue Bookend Trapping | **Dormant in default `run()`:** Only called if `--scene-query` is passed. | Connect to automatically anchor the highest-energy dialogue scenes without manual query. |
| **`core/shot_action_scanner.py`** | Face Presence & Action Tagging | **Dormant:** Initialized in `__init__`, unused in main loop. | Use to detect character faces for mobile 9:16 / 1:1 action-centered framing. |
| **`core/hivemind_scout.py`** | Reddit / Social Community Pulse | **Dormant in default `run()`:** Hardcoded synopsis/pulse strings are used instead. | Connect to scrape or infer community pulse dynamically for the target anime title. |
| **`core/downloader.py`** | YouTube / Web Video Downloader | Active for `--auto-song` | **General-Purpose:** Downloads audio tracks. | Keep intact. |

---

## 2. Audit of Remaining Files in `clipper/`

The `clipper/` directory contains tools built for multi-platform short-form automation. Several components directly solve open requirements for our universal anime motive:

| `clipper/` File | Key Capabilities | Relevance to Universal Anime Motive |
| :--- | :--- | :--- |
| **`clipper/core/content_classifier.py`** | Contains regex dictionaries for anime detection (`jujutsu kaisen`, `demon slayer`, `naruto`, `bleach`, `chainsaw man`, `attack on titan`, `solo leveling`, etc.). | **High Value:** Ingest into `luffy.py` to automatically detect the anime franchise name from the input video filename, enabling dynamic synopsis generation for Dataset 1. |
| **`clipper/core/emotional_director.py`** | Uses Groq open-source LLM inference (`qwen/qwen3.8-27b`) with a system prompt specialized in anime AMVs (*Hook $\to$ Tension Monologue $\to$ Micro-Silence $\to$ Explosive Climax*). | **High Value:** Serves as a reference prompt structure and secondary LLM inference provider for the directorial brain. |
| **`clipper/core/hype_orchestrator.py`** | Defines storyboard scene data structures, Piecewise Linear Time-Warping for drift-free subtitles, and visual impact effects (`subtle_zoom`, `flash_shake`, `inverted_impact`). | **High Value:** Can supply visual shake/impact effects on the beat drop frame ($T_{\text{impact}}$). |
| **`clipper/mediapipe_tracker.py` & `face_tracker.py`** | Computer vision face and character tracking across frames. | **Medium Value:** Enables dynamic horizontal panning in 9:16 vertical video so speaking characters remain in frame instead of relying on a static center crop. |
| **`clipper/core/tiktok_trending_scraper.py`** | Scrapes viral TikTok and Instagram sounds and hashtags. | **Medium Value:** Enhances `HivemindScout` to find trending anime sounds automatically. |
| **`clipper/remotion/`** | Complete Remotion React project (`HypeMontage.tsx`, `SmartReframer.tsx`, `Root.tsx`) and anime fonts (`KOMIKAX_`, `Brunson`, `Shelley`). | **Already Active:** Powers `luffy.py` Option B Remotion rendering. |
| **`clipper/uploader/`** | Headless browser automation for YouTube Shorts, TikTok, and Instagram Reels with scheduling and cookie management. | **Future Cruises:** Ready to be wired into a post-render `--upload` flag once the video edit completes. |

---

## 3. Synthesis: Connecting the Architecture to the Universal Motive

Our core motive—**`luffy.py` editing any episode from any anime end-to-end**—is achieved by establishing this unified 5-step data flow:

```
                  INPUT: Any Anime Video + Any Music Track
                                     │
    ┌────────────────────────────────┼────────────────────────────────┐
    ▼                                ▼                                ▼
[Anime Identification]       [Speech Transcription]          [Visual Scene Cuts]
clipper/content_classifier   core/speech_engine (Whisper)   core/boundary_sniper
Extracts series title        Word-level speech tokens        Frame-accurate cut points
    │                                │                                │
    │                                ▼                                ▼
    │                   [Dynamic Dialogue Clusters]        [MotionAnalyzer CV]
    │                   Groups speech by density & pauses  Optical flow kinetic scoring
    │                                │                                │
    └────────────────────────────────┼────────────────────────────────┘
                                     ▼
                        [AcousticDSP Audio Analysis]
                        Detects candidate BGM beat drops (T_drop)
                                     │
                                     ▼
                ┌──────────────────────────────────────────┐
                │ 5-DATASET MULTIMODAL PAYLOAD TO GEMINI   │
                │ 1. Macro Synopsis (Dynamic from series)  │
                │ 2. Fan Sentiment (Pacing & tension rules)│
                │ 3. Dialogue Clusters (Micro-telemetry)   │
                │ 4. Candidate Music Anatomy (T_drop)      │
                │ 5. Kinetic Sakuga Cuts (MotionAnalyzer)  │
                └────────────────────┬─────────────────────┘
                                     ▼
                    [UnifiedMultimodalDirector (Brain)]
                    Selects 50s-90s narrative sequence
                    Aligns emotional oath to beat drop
                    FAIL-FAST: Raises DirectorialIntelligenceError
                    if LLM API or JSON parsing fails
                                     │
                                     ▼
                        [RubiksMontageEngine]
                        Enforces Option 1 Forward Chronological Flow
                        (Hook ➔ Build-up ➔ Climax ➔ Aftermath)
                                     │
                                     ▼
                         [AudioDirector Dynamics]
                        Pre-drop silence vacuum: [T_impact - 0.3s, T_impact]
                        +4 dB step gain boost at T_impact
                        Dynamic dialogue ducking
                                     │
                                     ▼
                      [CaptionBurner / Remotion Engine]
                      CaptionKeywordDetector extracts hero words
                      Renders 2-Sword / Radiant Gold kinetic subtitles
                                     │
                                     ▼
                          FINISHED ANIME EDIT
```

---

## 4. Specific Action Items to Complete the Engine

1. **Purge Fallbacks & Hardcoded Interceptors:**
   - In `thousand_sunny/luffy.py`: Move `get_proven_1015_storyboard()` and `get_proven_1071_storyboard()` behind explicit `--preset 1015` and `--preset 1071` CLI flags for unit tests. Default path must always run the live multi-modal director.
   - In `thousand_sunny/core/unified_director.py`: Delete `_build_deterministic_masterpiece_plan()`. If Gemini fails, raise `DirectorialIntelligenceError`.
2. **Replace Hardcoded Dialogue Window (`1130s-1385s`):**
   - Add dynamic dialogue clustering in `luffy.py` to identify the most dialogue-dense and dramatic scenes across the entire episode.
3. **Automate Music Drop Detection for Any Song:**
   - In `luffy.py`, run `AcousticDSP.extract_pcm()` on the provided music file to compute candidate beat drop seconds dynamically.
4. **Wire `CaptionKeywordDetector` for Hero Word Extraction:**
   - Replace the hardcoded One Piece word array with `self.keyword_detector.detect_keywords()` to pull hero names and attack keywords from the AI director's selected script.
5. **Optimize `MotionAnalyzer` Frame Extraction:**
   - Batch frame extraction using single FFmpeg calls for cuts $\ge 0.5\text{s}$ to prevent timeout on 24-minute episodes.
6. **Integrate Anime Title Detection from `clipper/core/content_classifier.py`:**
   - Use `detect_content_type` and anime keyword matching to identify the anime franchise from the video filename.
