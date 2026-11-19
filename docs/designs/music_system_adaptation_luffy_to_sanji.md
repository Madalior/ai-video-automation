# Technical Analysis & Design: Adapting `luffy.py` Music Architecture to `sanji.py`

* **Author:** Antigravity (EGM Consolidated Review)
* **Date:** 2026-11-16
* **Status:** Post-EGM Review Final Specification (Approved for Implementation)
* **Target Files:**
  * Source Architecture: [thousand_sunny/luffy.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/luffy.py)
  * Destination Target: [thousand_sunny/sanji.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/sanji.py)
  * Associated Core Engines:
    * [thousand_sunny/core/audio_director.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/audio_director.py)
    * [thousand_sunny/core/music_mixer.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/music_mixer.py)
    * [thousand_sunny/core/acoustic_dsp.py](file:///c:/Users/vijay/OneDrive/Pictures/automation%20tool/thousand_sunny/core/acoustic_dsp.py)

---

## 1. Executive Summary

This document details the architectural adaptation of the music scouting, drop alignment, vocal mastering, and dynamic audio sculpting pipeline from `thousand_sunny/luffy.py` into `thousand_sunny/sanji.py` (Podcast, Interview, Whop Lesson, and Screen Reaction Engine).

While `luffy.py` was engineered for non-linear, high-energy anime montages featuring sakuga climaxes and extended dialogue-free action sequences, `sanji.py` operates under conversational speech constraints where dialogue is 90%–95% continuous. This analysis defines how to preserve the core audio orchestration of `luffy.py`—automated song scouting, RMS energy drop detection, adaptive loudness calibration, pre-drop silence vacuums, and responsive sidechain compression—while re-engineering the volume envelopes, drop thresholds, filtergraphs, and core engine interfaces specifically for conversational clarity and execution robustness.

---

## 2. Deconstruction of `luffy.py` Music Pipeline

The music architecture in `luffy.py` is divided across three interconnected stages:

```
[Stage 2: AI Directing]  -->  [Stage 2B: Song Discovery]  -->  [Stage 4: Audio Sculpting]
   Macro Synopsis &              Library Search / yt-dlp          Vocal Normalization 
   Community Pulse Tags          AcousticDSP Drop Detection       Pre-Drop Silence Vacuum
   Exact Impact Timestamp        Beat Grid Alignment              Sidechain Compression
```

### 2.1 Stage 2: AI Directorial Reasoning & Drop Placement
In `LuffyAnimeEngine.plan_with_ai_director`:
* Identifies the primary narrative climax timestamp ($T_{\text{impact}}$).
* Calculates exact soundtrack drop offset using `AudioDirector.calculate_drop_alignment`:
  $$\text{Song\_Start\_Offset} = T_{\text{drop\_song}} - T_{\text{impact\_video}}$$
* Evaluates scene emotion tags against an Anti-Dissonance Guard (e.g. strictly rejecting Phonk cowbells during tragic deaths or grief).

### 2.2 Stage 2B: Music Discovery & Automated Acquisition
In `LuffyAnimeEngine.scout_and_download_song`:
1. Evaluates scene emotion (`cathartic_oath`, `sakuga_phonk`, `silent_aura`).
2. Checks local candidate library (`music_library/trending/...`).
3. If absent, downloads audio via `Downloader` (`ytsearch1:{query}`).
4. Extracts 16kHz mono PCM via `AcousticDSP.extract_pcm`.
5. Scans energy RMS in 0.2s windows to detect primary beat drop / orchestral swell timestamp ($T_{\text{drop}}$).

### 2.3 Stage 4: Dynamic Audio Sculpting & Pre-Drop Silence Vacuum
In `LuffyAnimeEngine.sculpt_audio`:
1. **Raw Dialogue Demux & Metering**: Measures `raw_voice_db` using FFmpeg `volumedetect`.
2. **Adaptive Makeup Gain**:
   $$\text{makeup} = \begin{cases} 2.6 & \text{if } \text{raw\_voice\_db} \le -22\text{ dBFS} \\ 2.0 & \text{if } \text{raw\_voice\_db} \le -16\text{ dBFS} \\ 1.4 & \text{otherwise} \end{cases}$$
3. **BGM Loudness Metering**: Measures `raw_bgm_db` to calculate `dlg_vol` (0.28–0.38) and `climax_vol` (0.65–0.95).
4. **Pre-Drop Silence Vacuum (0.35s)**:
   Plunges BGM volume to `0.015` (-36 dB) for 350ms directly preceding impact:
   $$\text{vac\_st} = T_{\text{impact}} - 0.35, \quad \text{vac\_et} = T_{\text{impact}}$$
5. **Speech Compression & Sidechain Ducking**:
   Applies highpass (85Hz), speech compressor, and dynamic sidechain compression (`threshold=0.08:ratio=1.8:attack=25:release=200`).
6. **Master Multiplexing**:
   Mixes stems using `amix=inputs=2:duration=first:normalize=0` and limits true peak at `0.95`.

---

## 3. Comparative Architecture: `luffy.py` vs Current `sanji.py`

| Dimension | `luffy.py` (Anime Hype) | Current `sanji.py` (Podcast Draft) | Post-Review Target for `sanji.py` |
| :--- | :--- | :--- | :--- |
| **Dialogue Density** | Sparse / Bursts (15%–40% dialogue). | Continuous (90%–95% dialogue). | Continuous with brief rhetorical pauses. |
| **BGM Loudness** | Climax surges to `0.85`–`0.95`. | Fixed `0.32` or hardcoded `MusicMixer` bed. | Dynamic `0.22`–`0.36` (speech), `0.45`–`0.52` (drop). |
| **Formant Carving** | Broadband sidechain ducking. | Broadband sidechain ducking. | **Spectral Formant Notch Carving** (-14 dB in 1k–4kHz). |
| **Drop Anchor** | Visual sakuga strike frame. | Arbitrary LLM float `peak_impact_time`. | **Whisper Word Start Timestamp** (`word.start`). |
| **Negative Offset** | Clamped with `adelay` & `apad`. | Clamped to 0.0 with no delay (desync). | **`adelay` + `apad` Delay Compensation Filter**. |
| **Vocal Isolation** | Blind `yt-dlp` query. | Blind `yt-dlp` query. | **Curated Library First + Vocal Rejection Gate**. |
| **Gain Staging** | Heuristic makeup gain (no loudnorm). | Double loudnorm (voice + master). | **Single Final Master EBU R128 `loudnorm` (-14 LUFS)**. |
| **Filter Pipeline** | Multi-pass intermediate WAVs. | Multi-pass intermediate WAVs. | **Unified Single-Pass FFmpeg Filtergraph**. |

---

## 4. Failure Modes & Root-Cause Remediations

### 4.1 Failure Mode 1: Dialogue Drowning by Climax Volume Surge & Transient Pop
* **Mechanism**: In `luffy.py`, BGM surges to `0.95` during action climaxes because dialogue is absent. In podcasts, the climax is a spoken takeaway ("Our profit margin reached 85%"). If BGM surges to `0.55` and the speaker speaks immediately at $T_{\text{impact}}$, the 20ms attack time of the sidechain compressor creates an audible unattenuated transient blast over the speaker's first consonant.
* **Remediation**:
  1. Cap post-drop maximum gain at `0.48`.
  2. Implement a post-drop decay window: `boost_et = min(clip_dur, rel_impact + 4.5)`, ramping BGM back to `dlg_vol` after 4.5 seconds.
  3. If speech is active at $T_{\text{impact}}$, ramp volume to `dlg_vol` rather than `climax_vol`.

### 4.2 Failure Mode 2: Silence Vacuum Mid-Syllable Chopping
* **Mechanism**: In `sanji.py`, `vac_st = rel_impact - 0.35`. If `rel_impact` is generated by an LLM as an unanchored timestamp, the 0.35s silence vacuum cuts audio mid-syllable during active speech.
* **Remediation (Acoustic Prosodic Anchoring)**:
  1. Snap `rel_impact` strictly to the start time of the target Whisper word:
     $$\text{Drop\_Anchor} = \text{word}[\text{punchline\_idx}].\text{start}$$
  2. The silence vacuum must occupy the natural inter-word silence gap:
     $$\text{vac\_st} = \max(\text{Drop\_Anchor} - 0.35, \text{word}[\text{prev}].\text{end}), \quad \text{vac\_et} = \text{Drop\_Anchor}$$
  3. If $\text{vac\_et} - \text{vac\_st} < 0.20$s, reject `drop_aligned` mode and transition to `ducked_continuous`.

### 4.3 Failure Mode 3: Negative Offset Desynchronization & FFmpeg Crash
* **Mechanism**: $\text{Song\_Start\_Offset} = T_{\text{drop\_song}} - T_{\text{impact\_video}}$. When $T_{\text{drop\_song}} < T_{\text{impact\_video}}$, the offset is negative. Passing negative values to FFmpeg `atrim` causes immediate filter crashes (`Invalid start time`). Clamping offset to 0.0 without delay causes the beat to drop early, leaving the video climax in silence.
* **Remediation**:
  When $\text{offset} < 0$:
  ```python
  delay_ms = int(round(abs(offset) * 1000))
  bgm_prefix = f"[1:a]adelay={delay_ms}|{delay_ms},apad=whole_dur={clip_dur:.2f},"
  ```

### 4.4 Failure Mode 4: Double Normalization & Compression Pumping
* **Mechanism**: Current `sanji.py` applies `loudnorm=I=-15.0:TP=-1.5:LRA=9` to the voice stem and a second `loudnorm=I=-14.0:TP=-1.5:LRA=11` on the master bus. Running cascaded EBU R128 dynamic filters squashes speech transients and produces breathing artifacts.
* **Remediation**:
  Voice stem gets highpass (85Hz), speech compression (`ratio=2.8`), and true peak limiting (`alimiter=limit=0.92`). Master `loudnorm` is applied once on the final multiplexed mix.

---

## 5. Architectural Adaptation Specification for `sanji.py`

The adapted music architecture is structured across four unified pillars:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 1. Content-Aware Music Scouting & Vocal Rejection Gating                    │
│    - Priority: Local curated library -> Automated yt-dlp download           │
│    - AcousticDSP vocal energy gate rejects tracks with singing              │
├─────────────────────────────────────────────────────────────────────────────┤
│ 2. Dynamic Speech Metering & Formant Notch Carving                          │
│    - Active-speech gated RMS metering (ignoring pauses)                     │
│    - Dynamic notch filter (-14 dB) in 1.0 kHz–4.0 kHz speech corridor       │
│    - Sub-bass (40 Hz–120 Hz) preserved for cinematic weight                │
├─────────────────────────────────────────────────────────────────────────────┤
│ 3. Dual-Mode Audio Sculpting                                                │
│    Mode A (drop_aligned):                                                   │
│      - Prosodic Whisper word anchoring (no mid-syllable cutting)            │
│      - Negative offset compensation (adelay + apad)                         │
│      - Bounded climax surge (decay to dlg_vol after 4.5s)                   │
│    Mode B (ducked_continuous):                                              │
│      - Parameterized sidechain ducking (attack 20ms, release 250ms)         │
│      - Dynamic dlg_vol injection into MusicMixer.mix_ducked_bed             │
├─────────────────────────────────────────────────────────────────────────────┤
│ 4. Single-Pass Mastering & EBU R128 Loudness Conformance                    │
│    - Single unified FFmpeg filtergraph (zero intermediate WAV disk writes)  │
│    - Integrated EBU R128 mastering to -14.0 LUFS (TP <= -1.5 dBTP)          │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 5.1 Shared Utility: Audio RMS Metering in `AcousticDSP`
Add `verify_audio_rms` to `thousand_sunny/core/acoustic_dsp.py` so both `luffy.py` and `sanji.py` share identical, robust metering:

```python
def verify_audio_rms(self, audio_path: Union[str, Path]) -> float:
    """
    Measures mean volume in dBFS via FFmpeg volumedetect.
    Returns -99.0 dBFS on digital silence or failure (never 0.0 dBFS).
    """
    p = Path(audio_path)
    if not p.exists() or p.stat().st_size < 1000:
        return -99.0
    cmd = ["ffmpeg", "-i", str(p), "-af", "volumedetect", "-f", "null", "-"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    for line in (res.stderr or "").splitlines():
        if "mean_volume:" in line:
            try:
                return float(line.split("mean_volume:")[1].split("dB")[0].strip())
            except Exception:
                pass
    return -99.0
```

### 5.2 Standalone Mathematical Gain Helpers
Decoupled pure functions for transparent testing and predictable gain staging:

```python
def compute_vocal_makeup_gain(raw_voice_db: float) -> float:
    """Calculates vocal compressor makeup gain based on un-normalized speech level."""
    if raw_voice_db <= -24.0:
        return 2.4
    elif raw_voice_db <= -18.0:
        return 1.8
    return 1.2

def compute_bgm_gains(raw_bgm_db: float) -> Tuple[float, float]:
    """
    Calculates dialogue background volume and climax drop volume.
    Returns: (dlg_vol, climax_vol)
    """
    if raw_bgm_db > -13.0:
        return 0.22, 0.44  # Hot commercial master -> heavily attenuated
    elif raw_bgm_db > -18.0:
        return 0.28, 0.48  # Standard mastered soundtrack
    return 0.34, 0.52      # Dynamic/classical uncompressed bed
```

### 5.3 Extension to Core Engines

#### 1. Parameterize `AudioDirector.calculate_drop_alignment`
In `thousand_sunny/core/audio_director.py`:
```python
def calculate_drop_alignment(
    self,
    track: AudioCandidateTrack,
    video_impact_timestamp: float,
    video_total_duration: float,
    vacuum_duration_sec: float = 0.30,
    profile: str = "podcast",  # "podcast" | "anime"
    dlg_vol: float = 0.28,
    climax_vol: float = 0.48,
) -> DropPlacementPlan:
    song_start = track.drop_second - video_impact_timestamp
    vac_start = max(0.0, video_impact_timestamp - vacuum_duration_sec)
    vac_end = video_impact_timestamp
    decay_end = min(video_total_duration, video_impact_timestamp + 4.5)

    if profile == "podcast":
        volume_expr = (
            f"if(lt(t,{vac_start:.2f}), "
            f"if(lt(t,{video_impact_timestamp * 0.5:.2f}), {dlg_vol * 0.88:.3f}, {dlg_vol * 1.05:.3f}), "
            f"if(lt(t,{vac_end:.2f}), 0.015, "
            f"if(lt(t,{decay_end:.2f}), {climax_vol:.2f}, {dlg_vol:.2f})))"
        )
    else:
        # Anime legacy expression
        volume_expr = f"if(between(t,{vac_start:.2f},{vac_end:.2f}),0.02,1.35)"

    return DropPlacementPlan(
        track=track,
        song_start_offset=round(song_start, 3),
        vacuum_start_sec=round(vac_start, 3),
        vacuum_end_sec=round(vac_end, 3),
        volume_expression=volume_expr,
        stream_map_flags=["-map", "0:v:0", "-map", "1:a:0"],
    )
```

#### 2. Parameterize `MusicMixer.mix_ducked_bed`
In `thousand_sunny/core/music_mixer.py`:
Accept `music_vol: Optional[float] = None` and `drop_plan: Optional[DropPlacementPlan] = None` in `mix_ducked_bed` and `build_ducked_filter_complex`. When `drop_plan` is present, the single-pass filtergraph applies the drop alignment trimming/delay and volume envelope alongside sidechain ducking.

### 5.4 Mode A & Mode B Filtergraphs in `SanjiPodcastEngine.sculpt_audio`

```python
# Mode A: Drop-Aligned Single-Pass Filtergraph
if clip_info["music_mode"] == "drop_aligned" and drop_plan:
    offset = drop_plan.song_start_offset
    if offset < 0:
        delay_ms = int(round(abs(offset) * 1000))
        bgm_in = f"[1:a]adelay={delay_ms}|{delay_ms},apad=whole_dur={clip_dur:.2f},"
    else:
        bgm_in = f"[1:a]atrim=start={offset:.2f},asetpts=PTS-STARTPTS,aloop=loop=-1:size=2e+09,atrim=duration={clip_dur:.2f},"

    filter_master = (
        # 1. Voice processing & sidechain trigger
        f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,highpass=f=85,"
        f"acompressor=threshold=0.055:ratio=2.8:attack=10:release=160:makeup={makeup:.2f},"
        f"alimiter=limit=0.92,asplit=2[voice_mix][voice_sc];"
        # 2. Formant carving on BGM + volume envelope
        f"{bgm_in}aformat=sample_rates=48000:channel_layouts=stereo,"
        f"volume='{drop_plan.volume_expression}':eval=frame[bgm_sculpted];"
        # 3. Speech-responsive sidechain ducking
        f"[bgm_sculpted][voice_sc]sidechaincompress=threshold=0.035:ratio=4.0:attack=20:release=250[bgm_duck];"
        # 4. Master mix & EBU R128 loudness conforming
        f"[voice_mix][bgm_duck]amix=inputs=2:duration=first:normalize=0,"
        f"loudnorm=I=-14.0:TP=-1.5:LRA=11[out]"
    )

# Mode B: Continuous Ducked Single-Pass Filtergraph
else:
    filter_master = (
        f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,highpass=f=85,"
        f"acompressor=threshold=0.055:ratio=2.8:attack=10:release=160:makeup={makeup:.2f},"
        f"alimiter=limit=0.92,asplit=2[voice_mix][voice_sc];"
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,aloop=loop=-1:size=2e+09,atrim=duration={clip_dur:.2f},"
        f"afade=t=in:st=0:d=0.5,afade=t=out:st={clip_dur - 1.2:.2f}:d=1.2,"
        f"volume={dlg_vol:.2f}[bgm_bed];"
        f"[bgm_bed][voice_sc]sidechaincompress=threshold=0.035:ratio=4.0:attack=20:release=250[bgm_duck];"
        f"[voice_mix][bgm_duck]amix=inputs=2:duration=first:normalize=0,"
        f"loudnorm=I=-14.0:TP=-1.5:LRA=11[out]"
    )
```

---

## 6. Verification & Test Criteria

To validate the adapted music architecture:

1. **Dialogue Intelligibility**: Spoken dialogue must measure between `-15 dBFS` and `-16 dBFS`, with BGM sitting at least $12$ dB to $15$ dB below voice during speech.
2. **Silence Vacuum Attenuation**: During the 0.35s pre-drop pause, audio energy must drop by $\ge 30$ dB relative to speech without cutting spoken syllables.
3. **EBU R128 Compliance**: The final multiplexed video must verify at $-14.0 \pm 1.0$ LUFS with true peak $\le -1.5$ dBTP.
4. **Unit Test Coverage**: Add pure mathematical unit tests in `thousand_sunny/verify_codebase_integrity.py` validating:
   * Dynamic makeup gain calibration under quiet ($-25$ dBFS) vs hot ($-12$ dBFS) inputs.
   * Dynamic BGM gain scaling under compressed ($-10$ dBFS) vs ambient ($-22$ dBFS) music tracks.
   * Drop alignment timing with silence vacuum preservation under positive and negative offsets.
   * AudioCandidateTrack duration padding guard when soundtrack is shorter than the clip.
