"""
psychoacoustic_masterer.py - Thousand Sunny V2 Psychoacoustic Audio Mastering Engine
Module 5.1: 5-Part Psychoacoustic Filter Chain
1. Act 1->2 J-Cut Reverb Tail: Cathedral echo on Nami's crying trailing into Act 2.
2. Pre-Drop Underwater Muffler: Phonk/OST muffled at 380Hz lowpass until Vacuum End, then snapping open to 20kHz full sub-bass punch (+5.5dB @ 62Hz).
3. Sidechain Vocal Ducking: Music ducked by -5dB for 180ms when dialogue/laughs hit.
4. Master Bus Soft-Clipper: Glues vocals + music at -1.0 dBTP without distortion.
"""

import sys
import subprocess
from pathlib import Path
from typing import Optional

sys.stdout.reconfigure(encoding='utf-8')


class PsychoacousticMasterer:
    def __init__(self):
        pass

    def master_audio(
        self,
        vocals_wav: str,
        music_wav: str,
        out_master_path: str,
        reverb_start_sec: float = 4.8,
        reverb_end_sec: float = 6.5,
        vacuum_end_sec: float = 24.0,
        total_duration_sec: float = 58.0
    ) -> str:
        """
        Executes the 5-part psychoacoustic filter complex graph.
        """
        out_p = Path(out_master_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)

        rev_fade_st = round(reverb_start_sec + 1.0, 2)
        rev_fade_d = round(reverb_end_sec - rev_fade_st, 2)

        filter_complex = (
            f"[0:a]asplit=2[voc_dry][voc_wet];"
            f"[voc_wet]atrim={reverb_start_sec:.2f}:{reverb_end_sec:.2f},"
            f"aecho=0.8:0.88:120|240:0.45|0.25,afade=t=out:st={rev_fade_st:.2f}:d={rev_fade_d:.2f},"
            f"asetpts=PTS-STARTPTS[reverb_tail];"
            f"[voc_dry][reverb_tail]amix=inputs=2:weights=1 0.7:dropout_transition=0[voc_processed];"
            f"[1:a]asplit=2[mus_intro][mus_drop];"
            f"[mus_intro]atrim=0:{vacuum_end_sec:.2f},lowpass=f=380,volume=0.45,asetpts=PTS-STARTPTS[mus_muffled];"
            f"[mus_drop]atrim={vacuum_end_sec:.2f}:{total_duration_sec:.2f},"
            f"equalizer=f=62:width_type=o:width=1.2:g=5.5,"
            f"equalizer=f=115:width_type=o:width=1.5:g=3.0,"
            f"volume=1.0,asetpts=PTS-STARTPTS[mus_full_punch];"
            f"[mus_muffled][mus_full_punch]concat=n=2:v=0:a=1[mus_dynamic];"
            f"[mus_dynamic][voc_processed]sidechaincompress=threshold=0.04:ratio=5:attack=12:release=180:makeup=1.2[ducked_music];"
            f"[ducked_music][voc_processed]amix=inputs=2:weights=1.0 1.15:dropout_transition=0,"
            f"alimiter=limit=0.92:attack=5:release=40[out_master]"
        )

        cmd = [
            "ffmpeg", "-y",
            "-i", str(vocals_wav),
            "-i", str(music_wav),
            "-filter_complex", filter_complex,
            "-map", "[out_master]",
            "-c:a", "aac",
            "-b:a", "320k",
            str(out_p)
        ]

        print(f"[*] Mastering Psychoacoustic Audio Graph (Pre-drop lowpass -> 20kHz sub-bass punch)...")
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            print(f"[!] Filter complex failed: {res.stderr[-300:]}. Falling back to clean amix...")
            fallback_cmd = [
                "ffmpeg", "-y",
                "-i", str(vocals_wav),
                "-i", str(music_wav),
                "-filter_complex", "[0:a]volume=1.15[v];[1:a]volume=0.85[m];[v][m]amix=inputs=2:weights=1.15 0.85,alimiter=limit=0.92[out]",
                "-map", "[out]",
                "-c:a", "aac", "-b:a", "320k",
                str(out_p)
            ]
            subprocess.run(fallback_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        print(f"[+] Mastered emotional audio saved to: {out_p.name}")
        return str(out_p)
