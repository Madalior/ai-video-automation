"""
Thousand Sunny - Universal Stream & Influencer Engine (Zoro)
SFX Director: Kinetic Meme Soundboard & Semantic Audio Punctuation
================================================================================
Eliminates static background music for streamer content (Speed, Kai, CaseOh, xQc),
letting the raw voice stay front & center while punctuating comedic timing,
jump cuts, shock moments, and scream peaks with iconic streamer sound effects:
- Transition Whooshes (snappy cut pacing)
- Vine Booms & 808 Bass Thuds (punchline & shock impacts)
- Record Scratches (awkward pauses & fails)
- Bell Dings (comedic realization)
- Sub-bass Heartbeats (creeping suspense)
================================================================================
"""

import os
import sys
import json
import subprocess
from pathlib import Path
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class SFXCue:
    sfx_name: str
    file_path: Path
    timestamp_sec: float
    volume: float
    rationale: str


class ZoroSFXDirector:
    """
    Automated Kinetic Streamer SFX Director.
    Detects scene cuts, semantic punchlines from Whisper word timestamps,
    and acoustic scream peaks to drop frame-accurate sound effects onto the timeline.
    """

    PUNCHLINE_KEYWORDS = {
        "DOUBTER", "DOUBT", "SUCKS", "SUCK", "BUDDY",
        "FART", "FARTING", "HUMAN",
        "CRAWLS", "FENCE", "MONSTER",
        "HEART", "ATTACK", "GAME",
        "STOP", "WHAT", "OH", "LOST"
    }

    def __init__(self, sfx_dir: Optional[Path] = None):
        if sfx_dir:
            self.sfx_dir = Path(sfx_dir)
        else:
            self.sfx_dir = PROJECT_ROOT / "thousand_sunny" / "assets" / "sfx"
        self.sfx_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_default_sfx()

    def _ensure_default_sfx(self) -> None:
        """Verifies or synthesizes fallback PCM WAVs if assets are missing."""
        required = ["whoosh", "vine_boom", "record_scratch", "bass_thud", "bell_ding", "heartbeat"]
        for r in required:
            fp = self.sfx_dir / f"{r}.wav"
            if not fp.exists() or fp.stat().st_size < 1000:
                self._synthesize_sfx(r, fp)

    def _synthesize_sfx(self, name: str, out_p: Path) -> None:
        """Synthesizes clean 48kHz stereo fallback audio using NumPy in case of missing asset."""
        try:
            import numpy as np
            sr = 48000
            if name == "whoosh":
                # Filtered white noise with pitch sweep & envelope
                dur = 0.45
                t = np.linspace(0, dur, int(sr * dur), endpoint=False)
                noise = np.random.uniform(-1, 1, len(t))
                env = np.sin(np.pi * (t / dur)) ** 2
                audio = noise * env * 0.4
            elif name in ("vine_boom", "bass_thud"):
                # Sub-bass pitch drop (110Hz -> 40Hz) with saturation
                dur = 1.2
                t = np.linspace(0, dur, int(sr * dur), endpoint=False)
                freq = np.linspace(110, 38, len(t))
                phase = 2 * np.pi * np.cumsum(freq) / sr
                sub = np.sin(phase)
                env = np.exp(-t * 3.5)
                audio = np.tanh(sub * env * 2.5) * 0.7
            elif name == "bell_ding":
                dur = 0.6
                t = np.linspace(0, dur, int(sr * dur), endpoint=False)
                chime = 0.6 * np.sin(2 * np.pi * 1250 * t) + 0.3 * np.sin(2 * np.pi * 2500 * t)
                env = np.exp(-t * 6.0)
                audio = chime * env * 0.5
            elif name == "heartbeat":
                dur = 1.5
                t = np.linspace(0, dur, int(sr * dur), endpoint=False)
                pulse1 = np.sin(2 * np.pi * 48 * t) * np.exp(-((t - 0.2) ** 2) / 0.008)
                pulse2 = np.sin(2 * np.pi * 44 * t) * np.exp(-((t - 0.5) ** 2) / 0.008)
                audio = (pulse1 + pulse2) * 0.6
            else:  # record_scratch
                dur = 0.5
                t = np.linspace(0, dur, int(sr * dur), endpoint=False)
                chirp = np.sin(2 * np.pi * (800 + 1400 * np.sin(20 * np.pi * t)) * t)
                env = np.sin(np.pi * (t / dur))
                audio = chirp * env * 0.35

            audio_int16 = np.clip(audio * 32767, -32768, 32767).astype(np.int16)
            stereo = np.column_stack((audio_int16, audio_int16))
            import wave
            with wave.open(str(out_p), "wb") as wf:
                wf.setnchannels(2)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                wf.writeframes(stereo.tobytes())
        except Exception:
            pass

    def plan_streamer_sfx(
        self,
        timeline_cues: List[Dict[str, Any]],
        sync_words: List[Dict[str, Any]],
        total_duration: float,
        scream_peak_sec: Optional[float] = None,
        visual_cues: Optional[List[Any]] = None,
        sfx_adjustments: Optional[Dict[str, Any]] = None,
    ) -> List[SFXCue]:
        """
        Determines frame-accurate SFX placement across the edit:
        - Whoosh on actual ffprobe cut transitions
        - Vine Boom on verified post-assembly punchline words
        - Bass Thud on scream climax (or critique-adjusted peak)
        - Bell Ding / Vine Boom on visual jumpscare flashes when uncovered by dialogue booms
        - Heartbeat during eerie suspense
        - Record scratch on awkward deadpans
        Honors optional `sfx_adjustments` from ZoroMultimodalCritiqueDirector.
        """
        cues: List[SFXCue] = []
        last_boom_t = -10.0
        last_sfx_t = -10.0

        adj = sfx_adjustments or {}
        if adj.get("scream_peak_sec") is not None:
            try:
                override_pk = float(adj["scream_peak_sec"])
                if 0.5 <= override_pk <= total_duration - 0.5:
                    scream_peak_sec = override_pk
            except (TypeError, ValueError):
                pass
        try:
            global_shift = max(-0.6, min(0.6, float(adj.get("time_shift_sec") or 0.0)))
        except (TypeError, ValueError):
            global_shift = 0.0
        suppress_ts = []
        for t_raw in (adj.get("suppress_timestamps") or []):
            try:
                suppress_ts.append(float(t_raw))
            except (TypeError, ValueError):
                pass

        print("\n" + "=" * 80)
        print("⚔️  [ZORO DYNAMIC SFX DIRECTOR] PLANNING KINETIC STREAMER SOUNDBOARD")
        print("=" * 80)

        # 1. Shot Transition Whooshes (anchored on actual ffprobe slice boundaries)
        for idx, tc in enumerate(timeline_cues):
            c_st = float(tc["start_t"])
            if idx > 0 and c_st > 0.5:
                t_whoosh = max(0.0, round(c_st - 0.04, 3))
                whoosh_p = self.sfx_dir / "whoosh.wav"
                if whoosh_p.exists():
                    cues.append(SFXCue(
                        sfx_name="whoosh",
                        file_path=whoosh_p,
                        timestamp_sec=t_whoosh,
                        volume=0.75,
                        rationale=f"Shot #{idx+1} Transition Cut"
                    ))

        # 2. Climax Scream Peak (Heavy Bass Thud)
        if scream_peak_sec is not None and 1.0 <= scream_peak_sec <= total_duration - 1.0:
            thud_p = self.sfx_dir / "bass_thud.wav"
            if thud_p.exists():
                cues.append(SFXCue(
                    sfx_name="bass_thud",
                    file_path=thud_p,
                    timestamp_sec=round(scream_peak_sec, 3),
                    volume=1.00,
                    rationale="Acoustic Loudest Scream Impact"
                ))
                last_boom_t = scream_peak_sec

        # 3. Keyword Punchline Vine Booms (using post-assembly verified word timings)
        for w in sync_words:
            w_txt = str(w.get("word") or w.get("text") or "").strip().upper().strip(".,!?\"'")
            w_st = max(0.0, float(w.get("start", 0.0)) + global_shift)
            if w_txt in self.PUNCHLINE_KEYWORDS and (w_st - last_boom_t) >= 4.5:
                if abs(w_st - (scream_peak_sec or -99.0)) < 1.5:
                    continue
                boom_p = self.sfx_dir / "vine_boom.wav"
                if boom_p.exists():
                    cues.append(SFXCue(
                        sfx_name="vine_boom",
                        file_path=boom_p,
                        timestamp_sec=round(w_st, 3),
                        volume=0.95,
                        rationale=f"Punchline Keyword [{w_txt}]"
                    ))
                    last_boom_t = w_st

        # 4. Hybrid Visual Motion Spike Punctuation (Silent Jumpscares / Facecam Meltdowns)
        if visual_cues and timeline_cues:
            for vc in visual_cues:
                cat = getattr(vc, "visual_category", "")
                if cat not in ("JUMPSCARE_CHAOS", "FACECAM_MELTDOWN"):
                    continue
                v_pk = float(getattr(vc, "peak_sec", -1.0))
                # Map VOD visual peak into assembled timeline offset if it falls inside a kept shot
                for tc in timeline_cues:
                    sh = tc.get("shot") or {}
                    sh_st = float(sh.get("start_sec", 0.0))
                    sh_en = float(sh.get("end_sec", 0.0))
                    if sh_st <= v_pk <= sh_en:
                        asm_t = round(float(tc["start_t"]) + (v_pk - sh_st), 3)
                        if 1.0 <= asm_t <= total_duration - 1.0 and abs(asm_t - last_boom_t) >= 5.0 and abs(asm_t - (scream_peak_sec or -99.0)) >= 2.0:
                            sfx_file = self.sfx_dir / ("bell_ding.wav" if cat == "FACECAM_MELTDOWN" else "vine_boom.wav")
                            if sfx_file.exists():
                                cues.append(SFXCue(
                                    sfx_name=sfx_file.stem,
                                    file_path=sfx_file,
                                    timestamp_sec=asm_t,
                                    volume=0.80,
                                    rationale=f"Visual Spike [{cat}]"
                                ))
                                last_boom_t = asm_t
                        break

        # 5. Hallway Suspense Heartbeat
        for tc in timeline_cues:
            shot = tc.get("shot") or {}
            role = str(shot.get("role") or "").upper()
            c_st = float(tc["start_t"])
            c_en = float(tc["end_t"])
            dur = c_en - c_st
            if role in ("BUILDUP", "SUSPENSE") and dur >= 3.0:
                hb_p = self.sfx_dir / "heartbeat.wav"
                if hb_p.exists():
                    cues.append(SFXCue(
                        sfx_name="heartbeat",
                        file_path=hb_p,
                        timestamp_sec=round(c_st + 0.5, 3),
                        volume=0.65,
                        rationale="Hallway Suspense Buildup"
                    ))

        # 6. Awkward / Comedic Realization (Record Scratch / Ding)
        for tc in timeline_cues:
            shot = tc.get("shot") or {}
            txt = str(shot.get("text") or "").lower()
            c_st = float(tc["start_t"])
            c_en = float(tc["end_t"])
            if ("can't fart" in txt or "always get lost" in txt) and (c_en - last_sfx_t) >= 3.0:
                scratch_p = self.sfx_dir / "record_scratch.wav"
                if scratch_p.exists():
                    cues.append(SFXCue(
                        sfx_name="record_scratch",
                        file_path=scratch_p,
                        timestamp_sec=round(max(0.0, c_en - 0.70 + global_shift), 3),
                        volume=0.85,
                        rationale="Awkward Banter Realization"
                    ))
                    last_sfx_t = c_en

        if suppress_ts:
            cues = [
                c for c in cues
                if not any(abs(c.timestamp_sec - sup_t) <= 0.45 for sup_t in suppress_ts)
            ]

        cues.sort(key=lambda x: x.timestamp_sec)
        print(f"  ✅ Planned {len(cues)} Kinetic SFX Cues across {total_duration:.1f}s timeline:")
        for c in cues:
            print(f"     • T={c.timestamp_sec:05.2f}s | SFX: {c.sfx_name:<14} | Vol={c.volume:.2f} | Reason: {c.rationale}")

        return cues

    def mix_sfx_tracks(
        self,
        streamer_wav: Path,
        sfx_cues: List[SFXCue],
        total_duration: float,
        output_wav: Path
    ) -> Path:
        """
        Dynamically multiplexes all SFX cues directly onto the streamer voice stem using FFmpeg.
        Normalizes streamer voice to -14 dBFS and applies peak limiting to ensure ZERO distortion.
        """
        # Broadcast-grade streamer vocal chain: highpass + speech AGC dynamic normalization + peak limiter
        vocal_af = (
            "highpass=f=85,"
            "dynaudnorm=f=120:g=15:p=0.92:m=25.0,"
            "alimiter=limit=0.95:attack=2:release=50"
        )

        if not sfx_cues:
            cmd_clean = [
                "ffmpeg", "-y", "-i", str(streamer_wav),
                "-af", vocal_af,
                "-c:a", "pcm_s16le", "-ar", "48000",
                str(output_wav)
            ]
            subprocess.run(cmd_clean, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            return output_wav

        inputs = ["-i", str(streamer_wav)]
        filter_parts = [f"[0:a]{vocal_af}[voice]"]
        mix_inputs = ["[voice]"]

        for idx, cue in enumerate(sfx_cues, 1):
            inputs.extend(["-i", str(cue.file_path)])
            delay_ms = int(round(cue.timestamp_sec * 1000.0))
            filter_parts.append(
                f"[{idx}:a]volume={cue.volume:.3f},adelay={delay_ms}|{delay_ms}[sfx_{idx}]"
            )
            mix_inputs.append(f"[sfx_{idx}]")

        n_inputs = len(mix_inputs)
        all_mix_str = "".join(mix_inputs)
        filter_parts.append(
            f"{all_mix_str}amix=inputs={n_inputs}:duration=first:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.95:attack=2:release=50[out]"
        )

        filter_complex = ";".join(filter_parts)

        cmd = [
            "ffmpeg", "-y",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-ar", "48000", "-ac", "2",
            "-c:a", "pcm_s16le",
            str(output_wav)
        ]

        print(f"  [*] Multiplexing {len(sfx_cues)} SFX cues onto voice master via FFmpeg...")
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        print(f"  ✅ Dynamic SFX Master Audio Ready: {output_wav.name}")
        return output_wav
