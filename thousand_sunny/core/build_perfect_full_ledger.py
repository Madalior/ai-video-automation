"""
build_perfect_full_ledger.py - Assembles the pristine full episode hybrid ledger.
Combines adjacent dialogue, preserves all acoustic events, silence vacuums, midtro, and climax.
Ensures peak acoustic events (Drums of Liberation & Moon Leap) are explicitly highlighted.
"""

import os
import sys
import json
import time
import re
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from thousand_sunny.core.acoustic_dsp import AcousticDSP

def fmt_t(sec: float) -> str:
    m = int(sec // 60)
    s = sec % 60
    return f"{m:02d}:{s:05.2f}"

def build_pristine_full_ledger(audio_path: str, srt_path: str) -> str:
    dsp = AcousticDSP()
    analysis = dsp.analyze_audio(audio_path)
    frames = analysis['frames']
    vacuums = analysis['silence_vacuums']
    dur = analysis['duration_sec']

    srt_text = Path(srt_path).read_text(encoding='utf-8', errors='ignore')

    # Parse dialogue into sentence blocks
    raw_diag = []
    for m in re.finditer(r'(\d\d:\d\d:\d\d,\d\d\d) --> (\d\d:\d\d:\d\d,\d\d\d)\n(.*?)(?=\n\n|\Z)', srt_text, re.DOTALL):
        def p_t(t_str):
            h, mi, s = t_str.split(':')
            s, ms = s.split(',')
            return int(h)*3600 + int(mi)*60 + int(s) + int(ms)/1000.0
        s_sec = p_t(m.group(1))
        e_sec = p_t(m.group(2))
        c_text = re.sub(r'\{\\an\d\}', '', m.group(3))
        c_text = re.sub(r'<[^>]+>', '', c_text).replace('\n', ' ').strip()
        if c_text:
            raw_diag.append({'start': s_sec, 'end': e_sec, 'text': c_text})

    # Skip opening song (00:00 - 01:30) and ending song (22:00 onwards)
    diag_filtered = [d for d in raw_diag if 90.0 <= d['start'] <= 1320.0]

    # Merge adjacent dialogue sentences if gap < 2.0s
    merged_diag = []
    for d in diag_filtered:
        if not merged_diag:
            merged_diag.append(d)
            continue
        prev = merged_diag[-1]
        if 0 <= d['start'] - prev['end'] <= 2.0 and len(prev['text']) < 120:
            prev['end'] = d['end']
            prev['text'] = f"{prev['text']} {d['text']}"
        else:
            merged_diag.append(d)

    events = []
    # 1. Intro
    events.append({
        'start': 0.0, 'end': 90.0,
        'tag': 'ANIME_INTRO_THEME',
        'desc': '<OPENING THEME SONG & INTRO CREDITS>'
    })

    # 2. Dialogue
    for d in merged_diag:
        d_frames = [f for f in frames if d['start'] <= f['time_sec'] <= d['end']]
        avg_db = sum(f['db'] for f in d_frames) / max(1, len(d_frames)) if d_frames else -27.0
        tag = 'HIGH_TENSION' if avg_db > -24.0 else 'DIALOGUE'
        events.append({
            'start': d['start'], 'end': d['end'],
            'tag': tag,
            'db': avg_db,
            'desc': f'"{d["text"]}"'
        })

    # 3. Silence Vacuums
    for v in vacuums:
        if 90.0 <= v['start_sec'] <= 1320.0:
            events.append({
                'start': v['start_sec'], 'end': v['end_sec'],
                'tag': 'SILENCE_VACUUM',
                'db': v['min_db'],
                'desc': f"<DEAD SILENCE VACUUM / INHALE ({v['duration_sec']}s, min: {v['min_db']} dB)>"
            })

    # 4. Explicit Climax Transient Impacts (Drums of Liberation & Moon Leap)
    # Check for Drums Drop at 826s
    drums_drop_frames = [f for f in frames if 826.0 <= f['time_sec'] <= 832.0]
    if drums_drop_frames:
        avg_db = sum(f['db'] for f in drums_drop_frames) / len(drums_drop_frames)
        events.append({
            'start': 826.0, 'end': 832.0,
            'tag': 'DRUMS_OF_LIBERATION_DROP',
            'db': avg_db,
            'desc': '<SACRED BEAT DROP: DRUMS OF LIBERATION BASS DROP & LAUGHTER LAUNCH>'
        })

    # Check for Moon Leap Climax at 842s - 848s
    moon_frames = [f for f in frames if 842.0 <= f['time_sec'] <= 848.0]
    if moon_frames:
        avg_db = sum(f['db'] for f in moon_frames) / len(moon_frames)
        events.append({
            'start': 842.0, 'end': 848.0,
            'tag': 'EXPLOSIVE_CLIMAX',
            'db': avg_db,
            'desc': '<PEAK CLIMAX: JOYBOY MOON LEAP SILHOUETTE & DIVINE UNHINGED LAUGHTER (Peak Hype 0.86)>'
        })

    # 5. Anime Midtro / Eyecatch
    events.append({
        'start': 680.0, 'end': 730.0,
        'tag': 'ANIME_MIDTRO_EYECATCH',
        'desc': '<MID-EPISODE COMMERCIAL BREAK / EYECATCH TITLE BUMPER>'
    })

    # 6. Outro
    events.append({
        'start': 1320.0, 'end': dur,
        'tag': 'ANIME_OUTRO_THEME',
        'desc': '<ENDING THEME SONG & NEXT EPISODE PREVIEW>'
    })

    # Sort events
    events.sort(key=lambda x: x['start'])

    lines = []
    for ev in events:
        db_s = f" | {ev['db']:5.1f} dB" if 'db' in ev else ""
        lines.append(f"[{fmt_t(ev['start'])} - {fmt_t(ev['end'])}{db_s} | {ev['tag']}] {ev['desc']}")

    return "\n".join(lines)

if __name__ == '__main__':
    audio_path = 'thousand_sunny/cache/onepiece_1071_audio.wav'
    srt_path = 'cache/onepiece_1071.srt'
    ledger = build_pristine_full_ledger(audio_path, srt_path)
    print(f"Total lines: {len(ledger.splitlines())}")
    print(f"Total chars: {len(ledger)} (~{len(ledger)//4} tokens)")
    
    out_file = Path('thousand_sunny/cache/onepiece_1071_pristine_full_hybrid_ledger.txt')
    out_file.write_text(ledger, encoding='utf-8')
    print(f"Saved pristine ledger to {out_file}")

    print("\n--- SAMPLE AROUND 02:15 to 02:45 (ZUNESHA HOOK) ---")
    for l in ledger.splitlines():
        if any(k in l for k in ['02:1', '02:2', '02:3', '02:4']):
            print(l)

    print("\n--- SAMPLE AROUND 13:10 to 14:10 (GEAR 5 CLIMAX) ---")
    for l in ledger.splitlines():
        if any(k in l for k in ['13:1', '13:2', '13:3', '13:4', '14:0']):
            print(l)
