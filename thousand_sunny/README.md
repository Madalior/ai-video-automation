# ⛵ THOUSAND SUNNY (The Next-Gen Video Factory)
### Successor to Going Merry • High-Speed, Low-RAM Multimodal Clipping

Thousand Sunny is built from the ground up to solve the emotional blindness of traditional clipping tools and eliminate the heavy RAM/CPU overhead of full-length transcription.

---

## 🚀 Key Architectural Advantages

1. **Dual Ingestion (Acoustic DSP + Low-RAM Speech):**
   * **Local NumPy DSP:** Scans 3 hours of audio in ~6 seconds (0 MB RAM overhead).
   * **Silence Vacuum Detector:** Identifies pregnant pauses, breath inhales, and volume drops ($<-45\text{ dB}$) right before climaxes.
   * **Groq Whisper Large V3 Turbo:** Micro-transcribes only candidate moments in ~0.5s with **0 MB local RAM**.
2. **Organic Multimodal Director (Groq Qwen 2.5):**
   * Reads an Enriched Timeline containing both spoken text and acoustic decibel pressure.
   * **Zero Ugly Hard Cuts:** Renders the elevation, the silence vacuum, and the payoff as a **single, fluid, continuous master take**.
   * **Organic Timing:** Respects natural human cadence instead of rigid, artificial timers.
3. **The Universal 4-Phase Pacing Arc:**
   * **Phase 1: Natural Hook** (Snaps to opening sentence premise).
   * **Phase 2: Uncut Elevation** (The 70% climb: mounting tension, accelerating WPM, vocal strain).
   * **Phase 3: The Silence Vacuum** (Preserves the natural inhale / deadpan pause).
   * **Phase 4: The Payoff** (Plays out to natural emotional decay).
4. **Dedicated Modes:**
   * **`--mode hype`:** Anime & fight scenes with the **Native 1:1 Stage** (1080x1080 center stage on 9:16 canvas, BGM sidechain ducking, spring impact shakes).
   * **`--mode stream`:** 3+ hour live streams (Speed, Kai Cenat, IRL, gaming) with **Two-Pass Hierarchical sweeping**, YOLO face-tracking, and animated word captions.
   * **`--mode hybrid`:** Auto-detects content format and routes to the ideal pipeline.

---

## 💻 CLI Usage

```bash
# 1. Run Anime Emotional Hype Cut (One Piece Gear 5 / JJK / Solo Leveling)
python thousand_sunny/sunny.py -i input/onepiece_1071.mkv -m hype

# 2. Run Live Stream / Podcast Clipper (Speed, Kai Cenat, 3+ Hour VODs)
python thousand_sunny/sunny.py -i input/speed_stream.mp4 -m stream -n 5

# 3. Auto-Detect Hybrid Mode
python thousand_sunny/sunny.py -i input/video.mp4 -m hybrid
```

---

## 📁 Project Structure

```
thousand_sunny/
├── core/
│   ├── acoustic_dsp.py       # NumPy/FFmpeg decibels, flux & silence vacuums
│   ├── speech_engine.py      # Groq Whisper Turbo (0 MB RAM) & WPM cadence
│   ├── hybrid_director.py    # Organic Multimodal Fusion Director (Qwen 2.5)
│   ├── stream_engine.py      # Two-Pass Hierarchical scanner for 3+ hr streams
│   ├── clip_cutter.py        # Frame-accurate CFR short-GOP slicing
│   ├── caption_burner.py     # Dynamic animated karaoke caption burner
│   ├── face_tracker.py       # YOLOv8-face tracking & 9:16 smart reframing
│   ├── split_screen.py       # Dual-speaker & gameplay layout generator
│   └── music_mixer.py        # Sidechain audio ducking & music overlay
├── remotion/                 # Native 1:1 square stage & kinetic motion engine
├── utils/                    # Downloader, YouTube/Telegram connectors
├── output/                   # Final rendered shorts ready for upload
├── cache/                    # Fast temporary audio chunks & scratch data
└── sunny.py                  # Captain & unified entry point
```
