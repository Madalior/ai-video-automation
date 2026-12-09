# Luffy End-to-End Architecture & Complete Dependency Reference

**Luffy** is Thousand Sunny's narrative-driven anime short-form editor. It takes a full anime episode (MP4/MKV, subbed or dubbed, or fetched from Telegram) plus music tracks, and outputs a story-coherent `50s–90s` vertical/square edit with drop-synced audio, silence vacuums, and **Ivy (`Inter`)** kinetic captions.

There are two sibling Luffy entrypoints sharing the same core modules:

| Script | Class & Loop Model | AI Director Module | Default Aspect & Style | Primary Caller |
| :--- | :--- | :--- | :--- | :--- |
| [thousand_sunny/luffy.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/luffy.py) | `LuffyAnimeEngine` (Single-Pass: Stages 0 -> 1 -> 2 -> 3 -> 4 -> 5 -> 6) | [unified_director.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/unified_director.py) | `--aspect 9:10`, `--style ivy` | CLI, [__init__.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/__init__.py#L8-L10), [worker.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/worker.py#L104) |
| [thousand_sunny/luffy_agent.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/luffy_agent.py) | `LuffyAnimeEngine` (**Autonomous Self-Critique Loop:** Stages 3–4 + Canvas -> Watch & Critique MP4 -> Recut up to `max_iterations=3`) | [unified_director_agent.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/unified_director_agent.py) | `--aspect 9:10`, `--style ivy` | Direct CLI (flagship agentic pipeline) |

> **Note on [sunny.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/sunny.py):** Although `sunny.py` imports `UnifiedMultimodalDirector`, `RubiksMontageEngine`, and `AudioDirector`, its `run_anime_hype_flow()` uses legacy `HybridDirector` + `MicroSolver` and does **not** invoke `LuffyAnimeEngine`.

---

## 1. End-to-End Execution Pipeline (Step by Step)

```text
Stage 0 (Optional) : Telethon fetches episode from @English_Anime_Sharing_Bot -> input/*.mp4
        |
        v
Stage 1            : Extract Dialogues, Words & Shot Boundaries
                     (Cache -> .srt -> Embedded 0:s:0 subs -> Groq/Whisper 20m MP3 chunks + FFmpeg gt(scene,0.25))
        |
        v
Stage 1B (Optional): Resolve 19:00 timestamp mismatch (SandwichSniper + BoundarySniper cut snap)
        |
        v
Stage 2            : Story-First AI Directing (5 Datasets)
                     (HivemindScout 4-Pillar DNA -> MotionAnalyzer Optical Flow ->
                      Rubik's Cube Option 1 Solver -> Dataset 4 Music Match + yt-dlp/DSP -> Gemini Storyboard)
        |
        v
+---> Stage 3      : Precision Slicing & Concat (Guard 1 word pad + Guard 2 zero-overlap + Lanczos crop -> assembly.mp4)
|       |
|       v
|     Stage 4      : Speech-First Audio Sculpt (Demucs vocal stem -> Drop Alignment + Bar Snap ->
|       |            0.30s Silence Vacuum -> Sidechain Mix -> master_audio.wav)
|       v
|     Canvas Draft : Build master_no_subs.mp4 (9:10 = 120px PIL white Hook Banner + 1080x1080 box, zero blur)
|       |
|       v
|     Self-Critique (luffy_agent.py only): Gemini File API watches/listens to master_no_subs.mp4
|       |--- score < 8.5 & not approved --> Recut storyboard & loop back to Stage 3 (max 3 passes)
+-------+
        | Approved / Single-Pass
        v
Stage 5A           : Post-Assembly Word Sync (1071 map OR Faster-Whisper on boosted Demucs vocals + per-shot gap-fill)
        |
        v
Stage 5B           : Keyword Detection + CaptionBurner (Primary: Ivy tscaps Inter/Playfair via Playwright Chromium -> FFmpeg pipe)
        |
        v
Stage 6            : Loudness QA (FFmpeg volumedetect) + Cleanup shot_*.mp4 (+ Gemini remote file delete in luffy_agent.py)
```

### Stage 0 — Optional Episode Acquisition (`fetch_episode_from_telegram`)
- Runs when `--telegram-episode <num>` or `--telegram-random` is passed (`luffy.py:2758`, `luffy_agent.py:2809`).
- Calls `fetch_episode_sync()` in [fetch_telegram_anime.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/fetch_telegram_anime.py) over **Telethon MTProto** to scan `@English_Anime_Sharing_Bot` (`limit=50`).
- Reuses an existing file if `input/onepiece_<ep>.mp4|mkv` matches the Telegram document byte size; otherwise downloads it and binds `self.video_path` / `self.output_path`.

### Stage 1 — Multimodal Telemetry Extraction (`extract_telemetry`)
Runs in `luffy.py:291–476` / `luffy_agent.py:299–484`:
1. **Dialogue & Word Resolution (4 Tiers):**
   - **Tier 1 (JSON Cache):** Scans `thousand_sunny/cache/`, `cache/`, and `self.work_dir` for `*{stem}*words*.json`, `*{stem}*groq_words*.json`, and `*{stem}*dialogue*.json`.
   - **Tier 2 (Sidecar `.srt`):** Parses matching `*{stem}*.srt` via `_parse_srt()`.
   - **Tier 3 (Embedded Subtitles):** Extracts `0:s:0` via `ffmpeg` in `_extract_episode_subtitles()`, strips ASS `{tags}` and `"on top"` signs, and linearly projects word timestamps.
   - **Tier 4 (Full-Stream Cloud ASR):** Calls `SpeechEngine.transcribe_full_stream(chunk_duration_min=20.0)` ([speech_engine.py#L141](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/speech_engine.py#L141)) — slices audio into 20-minute `48k` mono `16kHz` MP3s under `25 MB`, transcribes on **Groq `whisper-large-v3-turbo`** (`faster-whisper` local fallback), groups words into natural sentences via `_group_words_into_sentences(pause_split_sec=0.65, max_words=22)`, and saves `{stem}_dialogues.json` + `{stem}_words.json`.
   - Automatically upgrades legacy 8-word blind-chopped caches (`chop_ratio >= 0.50`).
2. **Visual Shot Boundaries:** Loads `scene_tokens_{stem}.json` / `{stem}_scenes.json` / `*{stem}*shots_*.json` or runs `BoundarySniper.detect_scene_boundaries(threshold=0.25)` (`ffmpeg scale=320:-1,select='gt(scene,0.25)'`) and caches `{stem}_scenes.json`.

### Stage 1B — 19:00 Timestamp Mismatch Bypass (`resolve_scene_frame_mismatch`)
- Runs if `--scene-query` is passed (`luffy.py:482`, `luffy_agent.py:490`).
- Uses `SandwichSniper.find_dialogue_timestamp()` to locate dialogue bookends and `BoundarySniper.snap_to_scene_cut(..., search_window_sec=0.60)` to snap to exact camera cuts. *(Note: currently uses built-in default bookend phrases and logs the snapped window without injecting cuts back into Stage 2.)*

### Stage 2 — Story-First AI Directing (`plan_with_ai_director`)
Runs in `luffy.py:1358–1673` / `luffy_agent.py:1366–1702`:
1. **Preset Fast-Paths (if `--preset 1015` or `1071`):** Returns deterministic proven storyboards (`get_proven_1015_storyboard()` / `get_proven_1071_storyboard()`).
2. **Franchise & Layer 0 Episode DNA (`_detect_anime_identity` + `HivemindScout`):**
   - Matches filename against One Piece, JJK, Demon Slayer, Chainsaw Man, AoT, Bleach, Naruto, or generic fallback.
   - Calls `HivemindScout.scout_episode_dna()` (cached at `{stem}_hivemind_dna.json`), querying **Sakugabooru API** (`post.json`) and prompting **Google Gemini** (`response_mime_type="application/json"`) using `dialogues[:30]` (`<=4000` chars) to build the 4 Pillars (MAL/Wiki Stakes, Reddit/Iconic Lines/Traps, YouTube Reaction Peaks/Vibe, Sakugabooru Highlights).
3. **Preview Stripping, Clustering & Motion Analysis:**
   - `_cluster_and_select_dialogues()` runs `_strip_op_ed_previews()` (drops `"next time on"`, `"to be continued"`, `"bartolomeo's secret room"` in the final 18% of runtime). Keeps all lines if `<= 350`, or clusters by `> 3.5s` silence pauses and keeps top dramatic clusters up to `180` lines.
   - `MotionAnalyzer.analyze_video_scenes()` streams a single low-res `ffmpeg` `160x90 @ 2fps` `bgr24` pass, computing OpenCV Farneback optical flow + HSV histogram cut rejection to classify every cut (`SAKUGA_COMBAT`, `DYNAMIC_ACTION`, `DIALOGUE_SCENE`, `FILLER_TEXTURE`, `STATIC_SCENERY`), cached to `{video_path.stem}_visual_cues.json`.
4. **Step 1 — Rubik's Cube First (`_solve_rubiks_storylines`):**
   - Converts dialogue cues (`gap <= 5.0s`, `span <= 24.0s`) into `EditorialTile`s + top 6 sakuga tiles, boosts tiles near Layer 0 reaction peaks/quotes, takes top 12 priority tiles, and calls `RubiksMontageEngine.solve_option1_forward_flow()` (`25s–90s`) to derive `rubiks_emotion` and `rubiks_tags` **before** choosing music.
5. **Step 2 — Dataset 4 Music Selection Second (`_detect_or_load_bgm_track`):**
   - Honors `--song` (`Downloader.download_audio_only("ytsearch1:...")` + `_analyze_audio_track_dsp()` RMS climax detection via `AcousticDSP.extract_pcm()`) or explicit `--bgm`.
   - Otherwise scans local library (`input/`, `music_library/`, `work_dir/downloads/`) in `_build_multi_genre_music_catalog()`, scores tracks via `AudioDirector.select_best_track()`, and enforces the **Anti-Dissonance Guard** (strips Phonk tracks on `grief`/`oath` edits).
6. **Step 3 — AI Storyboard Synthesis (`UnifiedMultimodalDirector`):**
   - Loads `{stem}_directorial_plan.json` if cached, else calls `UnifiedMultimodalDirector.direct_cinematic_edit()` combining Macro Synopsis + Rubik's Blueprint, Fandom Pulse, Dialogue Telemetry, and Music Catalog.
   - Post-processes shots via `_deduplicate_and_clean_shots()`, `_pad_dialogue_shots()`, `_enforce_duration_bounds(50.0, 90.0)`, `sanitize_climax_shots_with_visual_telemetry()`, and `AudioDirector.calculate_drop_alignment()`.
   - `_plan_to_shots_and_bgm()` optionally downloads the AI-selected trending track via `yt-dlp`, re-aligns its acoustic drop, and returns `shots` + `bgm_plan`.

### Stages 3, 4 & Self-Critique Loop
- **Stage 3 — `assemble_shots` (`luffy.py:1791`, `luffy_agent.py:1820`):**
  - Picks English audio track (`_get_best_audio_map()`), expands cut edges with **Guard 1** (`BoundarySniper.align_dialogue_window(pre_pad=0.15, post_pad=0.35)`), prevents frame duplication with **Guard 2** (`>= 0.04s` gap clamp), slices `24 fps` crops (`9:10`/`1:1` -> `1080x1080`; `9:16` -> `1080x810` `4:3`; `9:16-crop` -> `1080x1920`), and concats to `assembly.mp4`.
- **Stage 4 — `sculpt_audio` (`luffy.py:2255`, `luffy_agent.py:2319`):**
  - Extracts `anime_audio.wav` (`48kHz stereo`), runs **Demucs (`htdemucs -d cpu --two-stems vocals`)** in `isolate_dialogue_stem()` (FFmpeg `dialoguenhance` fallback).
  - Computes `start_offset` and `bgm_delay_sec` to slam `song_drop_offset` onto `impact_t` (snapped to musical bars if `BPM > 40`); builds a low-passed looping intro bed if `bgm_delay_sec > 1.5s`; applies **`0.30s` pre-drop silence vacuum** (`0.001` gain) and climax boost during `[sakuga]` windows; compresses speech (`+4dB @ 3.2kHz EQ`, `acompressor`, `alimiter`) and ducks BGM (`sidechaincompress`) into `master_audio.wav`.
- **Canvas Draft (`_build_canvas_preview`):**
  - **`9:10` (default):** Renders `1080x120` white top Hook Banner via `Pillow` (`ariblk.ttf` / `impact.ttf` / `arialbd.ttf`), pads `assembly.mp4` (`1080x1080`) below it (`1080x1200`, zero blur), outputs `master_no_subs.mp4`, anchors captions at `Y=55%`.
  - **`9:16`:** Composites `4:3` `1080x810` onto blurred darkened `1080x1920` ambient canvas (`Y=68%`).
- **Multimodal Self-Critique Loop (`luffy_agent.py` lines `3002–3076` only):**
  - `unified_director.watch_and_critique_edit()` uploads `master_no_subs.mp4` via Gemini `files.upload()` (OpenRouter omni fallback `<=18 MB`) inside the same persistent chat session, saves `{stem}_agent_critique_iter_{i}.json`, and if `not approved` (`score < 8.5`) and `revised_plan` exists, caches `{stem}_refined_plan.json` and re-runs Stages 3–4 + Canvas.

### Stage 5 — Word Sync & Kinetic Captions
- **Stage 5A (`extract_assembly_words`):** Uses deterministic timings for `1071`, otherwise normalizes Demucs `vocals.wav` -> `asr_boosted_vocals.wav` (`highpass=90, loudnorm`), transcribes with `faster-whisper` (`base int8`, lenient VAD `threshold=0.25`), corrects anime words (`ODIN->ODEN`, etc.), and runs per-shot gap-filling from embedded subs / Stage 1 `episode_words` / shot text -> `assembly_words.json`.
- **Stage 5B (`CaptionBurner.burn_captions`):** Combines franchise `hero_keywords`, per-shot `gold_keyphrase`s, and `CaptionKeywordDetector.detect(max_keywords=10)`, then dispatches:
  1. **`ivy` / `ivy_green` / `ivy_blue` / `ivy_pink` / `ivy_violet` / `ivy_gold` (Primary Default):** `burn_playwright_ivy()` loads [style.css](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/caption_styles/tscaps/templates/ivy/style.css) + [template.json](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/caption_styles/tscaps/templates/ivy/template.json), chunks via `_chunk_words_ivy()`, renders **`Inter`** + glowing isolated **`Playfair Display`** italic accent rows in headless **Playwright Chromium**, and streams RGBA PNG frames over `image2pipe` into `ffmpeg` (`Burn 2-Sword ASS` fallback).
  2. **`suki`:** `burn_playwright_suki()` using `caption_styles/tscaps/templates/suki/`.
  3. **Non-Ivy (`gum_gum`, `delhi`, `editor_masala`):** Lightning GPU HTTP -> Local `npx remotion render` (`ProRes 4444`) -> Playwright `GumGumCaption` (`KOMIKAX_.ttf`) -> `2-Sword ASS`.
  4. **`--caption-engine ass`:** `generate_subtitles()` + `multiplex_and_render()` compiles `.ass` and burns via FFmpeg `subtitles` filter.

### Stage 6 — Loudness QA & Cleanup
- `verify_audio_rms(final_mp4)` checks master loudness via `ffmpeg -af volumedetect`.
- `cleanup()` deletes `shot_*.mp4` temp clips (unless `--keep-intermediates`).
- `luffy_agent.py` additionally calls `unified_director.cleanup_remote_files()` to delete uploaded draft MP4s from Gemini File API.

---

## 2. Complete Map of All Files Called / Used

### A. Python Modules Imported & Called by Luffy
| Module Path | Symbols Used | Role |
| :--- | :--- | :--- |
| [thousand_sunny/luffy.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/luffy.py) | `LuffyAnimeEngine`, `to_ass_timestamp` | Single-pass orchestrator CLI & package export |
| [thousand_sunny/luffy_agent.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/luffy_agent.py) | `LuffyAnimeEngine`, `to_ass_timestamp` | Autonomous self-critique orchestrator CLI |
| [fetch_telegram_anime.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/fetch_telegram_anime.py) | `fetch_episode_sync` | Stage 0 Telegram MTProto episode fetcher |
| [thousand_sunny/core/speech_engine.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/speech_engine.py) | `SpeechEngine` | Stage 1 chunked MP3 transcription (Groq / local Whisper) |
| [thousand_sunny/core/boundary_sniper.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/boundary_sniper.py) | `BoundarySniper` | FFmpeg `gt(scene,0.25)` cuts, cut snapping, Guard 1 word padding |
| [thousand_sunny/core/sandwich_sniper.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/sandwich_sniper.py) | `SandwichSniper` | Stage 1B dialogue bookend matching |
| [thousand_sunny/core/hivemind_scout.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/hivemind_scout.py) | `HivemindScout` | Stage 2 Layer 0 4-Pillar Episode DNA + Sakugabooru API |
| [thousand_sunny/core/motion_analyzer.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/motion_analyzer.py) | `MotionAnalyzer`, `VisualSceneCue` | OpenCV Farneback optical flow + HSV cut classification |
| [thousand_sunny/core/rubiks_montage_engine.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/rubiks_montage_engine.py) | `RubiksMontageEngine`, `EditorialTile`, `HypeCutCandidate` | Option 1 forward chronological storyline solver |
| [thousand_sunny/core/audio_director.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/audio_director.py) | `AudioDirector`, `AudioCandidateTrack`, `DropPlacementPlan` | Track emotion matching, Anti-Dissonance Guard, drop alignment |
| [thousand_sunny/core/acoustic_dsp.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/acoustic_dsp.py) | `AcousticDSP` | Streams `16kHz` mono PCM for track RMS drop surge detection |
| [thousand_sunny/core/unified_director.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/unified_director.py) | `UnifiedMultimodalDirector`, `UnifiedDirectorialPlan`, `DirectorialShot`, `DirectorialIntelligenceError` | `luffy.py` AI storyboarding + presets + duration/anti-echo/climax gates |
| [thousand_sunny/core/unified_director_agent.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/unified_director_agent.py) | `UnifiedMultimodalDirector`, `UnifiedDirectorialPlan`, `DirectorialShot`, `DirectorialIntelligenceError` | `luffy_agent.py` persistent chat director + video watch/critique |
| [thousand_sunny/core/keyword_caption_detector.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/keyword_caption_detector.py) | `CaptionKeywordDetector` | Highlights proper nouns & hype keywords (LLM + rule fallback) |
| [thousand_sunny/core/caption_burner.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/caption_burner.py) | `CaptionBurner` | Ivy (`tscaps`), Suki, Lightning, Remotion, GumGum, 2-Sword ASS renderer |
| [thousand_sunny/utils/downloader.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/utils/downloader.py) | `Downloader` | Searches & downloads BGM audio (`yt-dlp` -> `.m4a` cache) |
| [thousand_sunny/utils/llm_router.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/utils/llm_router.py) | `get_llm_configs` | Transitively called by `CaptionKeywordDetector._detect_with_llm` |
| [thousand_sunny/core/shot_scanner.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/shot_scanner.py) | `ShotScanner` | Initialized in `LuffyAnimeEngine.__init__` (`work_dir/shots`) — idle |

### B. External Callers That Invoke Luffy
- [thousand_sunny/__init__.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/__init__.py#L8-L10) — exposes `LuffyAnimeEngine` (`luffy.py`).
- [worker.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/worker.py#L103-L116) + [clipper/core/queue_manager.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/clipper/core/queue_manager.py) + [web_app/models.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/web_app/models.py#L361-L381) — dequeues `clip_job` items from SQLite/Redis and runs `LuffyAnimeEngine.run()` for local files.

### C. Asset, Config, Cache & Output Files Touched
- **Caption Templates & Fonts:**
  - [caption_styles/tscaps/templates/ivy/style.css](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/caption_styles/tscaps/templates/ivy/style.css) & [template.json](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/caption_styles/tscaps/templates/ivy/template.json) (primary default `ivy` style)
  - [caption_styles/tscaps/templates/suki/style.css](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/caption_styles/tscaps/templates/suki/style.css) & [template.json](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/caption_styles/tscaps/templates/suki/template.json) (`suki` style)
  - `thousand_sunny/remotion/` (`package.json`, `src/index.ts`, `src/KOMIKAX_.ttf`) for non-Ivy Remotion / GumGum captions
  - `C:/Windows/Fonts/{ariblk.ttf,impact.ttf,arialbd.ttf}` for `9:10` top white Hook Banner
- **Music Assets:** `input/experience_track.mp3`, `input/montagem_kuro.mp3`, `music_library/trending/exciting/metamorphosis_full.mp3`, `input/phonk_track.mp3`, plus extra `.mp3`/`.m4a` tracks under `music_library/` and `work_dir/downloads/`.
- **Cache & Working Directory (`thousand_sunny/cache/luffy_anime_engine/` + `thousand_sunny/cache/`):**
  - `{stem}_dialogues.json`, `{stem}_words.json`, `{stem}_scenes.json`, `{stem}_subs.ass`
  - `{stem}_hivemind_dna.json`, `{stem}_visual_cues.json`, `{stem}_directorial_plan.json`
  - (`luffy_agent.py` only): `{stem}_agent_critique_iter_{i}.json`, `{stem}_refined_plan.json`
  - Intermediates: `shot_{idx}_{id}.mp4`, `concat_list.txt`, `assembly.mp4`, `{stem}_anime_audio.wav`, `demucs_separated/htdemucs/{stem}_anime_audio/vocals.wav`, `bgm_slice.wav`, `bgm_intro_bed.wav`, `bgm_full_bed.wav`, `bgm_sculpted.wav`, `master_audio.wav`, `hook_banner.png`, `master_no_subs.mp4`, `asr_boosted_vocals.wav`, `assembly_words.json`, `subtitles.ass`

---

## 3. Complete Map of All External APIs, Binaries & Env Vars

### Cloud & Web APIs Called at Runtime
| External Service / Endpoint | Calling Module & Function | Purpose & Fallback | Env Vars / Auth |
| :--- | :--- | :--- | :--- |
| **Google Gemini API** (`google.genai` `models.generate_content`, `chats.create`, `files.upload/get/delete`) | `HivemindScout.scout_episode_dna`, `UnifiedMultimodalDirector.direct_cinematic_edit`, `watch_and_critique_edit` | Stage 2 Episode DNA JSON; initial storyboarding (`gemini-3-flash-preview` / `gemini-2.5-flash` / `gemini-3.5-flash-lite`); `luffy_agent.py` draft MP4 upload & video review | `GEMINI_API_KEY`, `GEMINI_MODEL_NAME` |
| **Groq Whisper API** (`https://api.groq.com/openai/v1/audio/transcriptions`) | `SpeechEngine.transcribe_chunk_groq` | Stage 1 full-episode ASR via `whisper-large-v3-turbo` (`verbose_json`); falls back to local `faster-whisper` (`base int8`) | `GROQ_API_KEY` |
| **OpenRouter API** (`https://openrouter.ai/api/v1/chat/completions`) | `UnifiedMultimodalDirector` (`unified_director_agent.py`), `CaptionKeywordDetector` via `llm_router.py` | Backup for Gemini directing & `<=18 MB` draft video critique (`nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`); backup keyword detection (`nvidia/nemotron-3-super:free`); rule-based fallback | `OPENROUTER_API_KEY`, `LLM_1..5_*`, `NVIDIA_*` |
| **Sakugabooru API** (`https://www.sakugabooru.com/post.json`) | `HivemindScout.fetch_sakugabooru_cuts` | Fetches top-scored animation cuts, animators & tags for Episode DNA | Public HTTP GET (`User-Agent`) |
| **Telegram MTProto** (`@English_Anime_Sharing_Bot`) | `fetch_telegram_anime.download_episode` (`telethon`) | Stage 0 specific/random episode `.mp4`/`.mkv` download | `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `telegram_anime_session` |
| **YouTube Audio Search & Fetch** (`ytsearch1:...` via `yt-dlp`) | `Downloader.download_audio_only` | Downloads trending AI-selected or `--song` BGM tracks to `.m4a` | Optional `YTDLP_COOKIES` / `cookies.txt` |
| **Google Fonts CSS** (`https://fonts.googleapis.com/css2?family=Inter...&family=Playfair+Display...`) | `CaptionBurner.burn_playwright_ivy` | Loads `Inter` (`400..900`) & `Playfair Display` (`900 italic`) in Chromium for `ivy` captions (falls back on timeout) | None (public HTTPS) |
| **Lightning GPU Worker** (`${LIGHTNING_RENDER_URL}/health` & `/render-captions`) | `CaptionBurner._try_lightning_remotion` | Optional remote ProRes 4444 caption renderer for non-Ivy templates (`2.5s` health check) | `LIGHTNING_RENDER_URL` |
| *(Defined helper, unused by Luffy)* **AniSkip API** (`https://api.aniskip.com/v2/skip-times/...`) | `HivemindScout.get_aniskip_times` | OP/ED skip lookup (available on `HivemindScout`, not automatically called by `luffy.py`) | Public HTTP GET |

### Local CLI Binaries & Python Libraries
- **`ffmpeg` & `ffprobe`:** Episode probing, `gt(scene,0.25)` shot cuts, 20m ASR MP3 chunking, Lanczos shot slicing, `concat` assembly, Demucs fallback (`dialoguenhance`), BGM slicing/looping, sidechain audio mastering, `volumedetect` loudness check, `160x90` / `320x180` `rawvideo` CV pipes, `image2pipe` RGBA overlay compositing, and `.ass` subtitle burn.
- **`yt-dlp`** (`sys.executable -m yt_dlp` / CLI): `--dump-json` metadata + audio download.
- **`demucs` (`htdemucs`):** CPU 2-stem vocal/OST separation (`-d cpu --two-stems vocals`).
- **`faster-whisper` (`WhisperModel("base", device="cpu", compute_type="int8")`):** Stage 5A post-assembly acoustic word timing + Stage 1 local ASR fallback.
- **`playwright` (Chromium):** Renders transparent PNG caption streams for `ivy*` / `suki` / `gum_gum`.
- **`npx remotion render`:** Local Tier-2 ProRes 4444 overlay renderer (when Remotion CLI is used for non-Ivy styles).
- **`opencv-python` (`cv2`), `numpy`, `scipy`, `Pillow`:** Motion optical flow/histograms, PCM DSP math, and `1080x120` Hook Banner PNG generation.

---

## 4. Quick CLI Reference

```powershell
# Flagship Autonomous Self-Critique Agent (default: --aspect 9:10, --style ivy [Font: Inter])
.venv\Scripts\python.exe thousand_sunny\luffy_agent.py --video "path\to\episode.mp4"

# Fast Single-Pass Pipeline (default: --aspect 9:10, --style ivy [Font: Inter])
.venv\Scripts\python.exe thousand_sunny\luffy.py --video "path\to\episode.mp4"

# Common overrides
.venv\Scripts\python.exe thousand_sunny\luffy_agent.py `
  --video "path\to\episode.mp4" `
  --aspect 9:10 `
  --style ivy `
  --hook-text "ONLY ANIME CAN BREAK YOU`nIN JUST 60 SECONDS" `
  --song "Ludovico Einaudi Experience"
```
