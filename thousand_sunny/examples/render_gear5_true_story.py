"""
render_gear5_true_story.py - Renders the definitive Gear 5 emotional story cut.
Addresses all user concerns:
1. Narrative Context: Despair -> Prophecy -> Awakening/Melting -> Crazy Smile -> Gear 5 Declaration -> Moon Climax
2. Restores the iconic Luffy Turning Part (191.8s - 219.5s)
3. Un-chokes the dialogue: Japanese audio (0:a:1) normalized to -14 LUFS, zero clashing BGM track
4. Clean English word-level karaoke subtitles
"""

import os
import sys
import json
import re
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REMOTION_DIR = PROJECT_ROOT / "clipper" / "remotion"
PUBLIC_DIR = REMOTION_DIR / "public"
GENERATED_DIR = PUBLIC_DIR / "generated"
PROPS_DIR = PUBLIC_DIR / "props"
OUTPUT_DIR = PROJECT_ROOT / "thousand_sunny" / "output"

GENERATED_DIR.mkdir(parents=True, exist_ok=True)
PROPS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

VIDEO_PATH = PROJECT_ROOT / "input" / "onepiece_1071.mkv"
SRT_PATH = PROJECT_ROOT / "thousand_sunny" / "cache" / "onepiece_1071_subs.srt"
FPS = 30
PROJ_ID = "gear5_pure1x1_masterpiece"

# 1. Parse official English subtitles
print("[*] Parsing official subtitles...")
srt_text = SRT_PATH.read_text(encoding="utf-8", errors="ignore")

def parse_time(t_str):
    h, m, s = t_str.split(':')
    s, ms = s.split(',')
    return int(h)*3600 + int(m)*60 + int(s) + int(ms)/1000.0

subs = []
for m in re.finditer(r'(\d\d:\d\d:\d\d,\d\d\d) --> (\d\d:\d\d:\d\d,\d\d\d)\n(.*?)(?=\n\n|\Z)', srt_text, re.DOTALL):
    s_sec = parse_time(m.group(1))
    e_sec = parse_time(m.group(2))
    content = re.sub(r'\{\\an\d\}', '', m.group(3))
    content = re.sub(r'<[^>]+>', '', content).replace('\n', ' ').strip()
    subs.append((s_sec, e_sec, content))

# 2. Define the 6 Narrative Scenes (Total ~56.4s)
scenes_def = [
    {
        "id": "scene_00_nami",
        "act": "HOOK_DESPAIR",
        "start": 275.6,
        "end": 280.2,
        "stage_mode": "1:1_box",
        "impact": "subtle_zoom",
        "zoom": 1.04,
        "gain_db": 3.0,
    },
    {
        "id": "scene_01_zunesha",
        "act": "HOOK_PROPHECY",
        "start": 178.0,
        "end": 183.0,
        "stage_mode": "1:1_box",
        "impact": "subtle_zoom",
        "zoom": 1.05,
        "gain_db": 3.0,
    },
    {
        "id": "scene_02_luffy_melting",
        "act": "TURNING_AWAKENING",
        "start": 191.8,
        "end": 208.6,
        "stage_mode": "1:1_box",
        "impact": "subtle_zoom",
        "zoom": 1.06,
        "gain_db": 4.0,  # Luffy whisper boost
    },
    {
        "id": "scene_03_luffy_smile",
        "act": "TURNING_UNHINGED_SMILE",
        "start": 212.0,
        "end": 219.5,
        "stage_mode": "1:1_push_1.15x",
        "impact": "subtle_zoom",
        "zoom": 1.10,
        "gain_db": 4.0,
    },
    {
        "id": "scene_04_gear5_roar",
        "act": "ELEVATION_ROAR",
        "start": 810.0,
        "end": 817.5,
        "stage_mode": "1:1_push_1.15x",
        "impact": "subtle_zoom",
        "zoom": 1.12,
        "gain_db": 3.0,
    },
    {
        "id": "scene_05_moon_climax",
        "act": "CLIMAX_MOON_DANCE",
        "start": 838.5,
        "end": 853.5,
        "stage_mode": "fullscreen_vertical_break",
        "impact": "flash_shake",
        "zoom": 1.20,
        "gain_db": 3.0,
    }
]

# 3. Slice Video and Audio Stems
print("[*] Slicing high-fidelity video and normalized Japanese audio stems...")
scenes_payload = []
cumulative_ms = 0.0

for idx, sc in enumerate(scenes_def):
    s_sec = sc["start"]
    e_sec = sc["end"]
    dur_sec = e_sec - s_sec
    comp_dur_ms = dur_sec * 1000.0

    vid_file = f"{PROJ_ID}_s{idx:02d}.mp4"
    aud_file = f"{PROJ_ID}_s{idx:02d}.wav"
    vid_path = GENERATED_DIR / vid_file
    aud_path = GENERATED_DIR / aud_file

    # Slice Video
    if not vid_path.exists() or vid_path.stat().st_size < 1000:
        pre_seek = max(0.0, s_sec - 1.5)
        fine_seek = s_sec - pre_seek
        cmd_v = [
            "ffmpeg", "-y",
            "-ss", f"{pre_seek:.3f}",
            "-i", str(VIDEO_PATH),
            "-ss", f"{fine_seek:.3f}",
            "-t", f"{dur_sec:.3f}",
            "-vf", f"fps={FPS},scale=1920:1080:flags=lanczos,setpts=PTS-STARTPTS,format=yuv420p",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "16",
            "-g", "15",
            "-bf", "0",
            "-an",
            str(vid_path)
        ]
        subprocess.run(cmd_v, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Slice Japanese Audio with loudnorm & microfades (Zero dialogue choking)
    if not aud_path.exists() or aud_path.stat().st_size < 1000:
        fade_out_st = max(0.0, dur_sec - 0.05)
        af = f"aresample=async=1,loudnorm=I=-14:LRA=7:tp=-1,afade=t=in:d=0.04:curve=qsin,afade=t=out:st={fade_out_st:.3f}:d=0.04:curve=qsin"
        cmd_a = [
            "ffmpeg", "-y",
            "-ss", f"{s_sec:.3f}",
            "-i", str(VIDEO_PATH),
            "-map", "0:a:1",  # Japanese audio stream!
            "-t", f"{dur_sec:.3f}",
            "-af", af,
            "-c:a", "pcm_s16le",
            "-ar", "48000",
            str(aud_path)
        ]
        subprocess.run(cmd_a, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    start_frame = round((cumulative_ms / 1000.0) * FPS)
    end_frame = round(((cumulative_ms + comp_dur_ms) / 1000.0) * FPS)
    dur_frames = max(1, end_frame - start_frame)

    # Subtitle word projection
    scene_words = []
    for sub_s, sub_e, content in subs:
        if max(sub_s, s_sec) < min(sub_e, e_sec):
            raw_words = content.split()
            dur_sub = max(0.1, sub_e - sub_s)
            w_dur = dur_sub / len(raw_words) if raw_words else dur_sub
            for i, w in enumerate(raw_words):
                w_start = sub_s + i * w_dur
                w_end = sub_s + (i + 1) * w_dur
                if w_end > s_sec and w_start < e_sec:
                    clamped_s = max(w_start, s_sec)
                    clamped_e = min(w_end, e_sec)
                    comp_s = cumulative_ms + (clamped_s - s_sec) * 1000.0
                    comp_e = cumulative_ms + (clamped_e - s_sec) * 1000.0
                    clean_w = w.strip(".,!?\"'").upper()
                    if clean_w:
                        is_kw = clean_w in ["LUFFY", "DEAD", "JOYBOY", "RETURNED", "GEAR", "FIVE", "FUN", "PEAK", "STAND"]
                        scene_words.append({
                            "word": clean_w,
                            "compStartMs": round(comp_s, 1),
                            "compEndMs": round(comp_e, 1),
                            "isKeyword": is_kw
                        })

    crop_kfs = [
        {"clipOffsetMs": 0, "centerX": 960, "zoom": sc["zoom"]},
        {"clipOffsetMs": round(comp_dur_ms, 1), "centerX": 960, "zoom": sc["zoom"] + 0.05}
    ]

    scenes_payload.append({
        "id": sc["id"],
        "act": sc["act"],
        "videoSrc": f"generated/{vid_file}",
        "vocalStemSrc": f"generated/{aud_file}",
        "sourceStartMs": s_sec * 1000.0,
        "sourceEndMs": e_sec * 1000.0,
        "startFrame": start_frame,
        "durationInFrames": dur_frames,
        "playbackRate": 1.0,
        "vocalGainDb": sc["gain_db"],
        "impactEffect": sc["impact"],
        "stageMode": sc["stage_mode"],
        "cropKeyframes": crop_kfs,
        "words": scene_words
    })

    cumulative_ms += comp_dur_ms

total_frames = sum(s["durationInFrames"] for s in scenes_payload)
print(f"[+] Total Duration: {total_frames / FPS:.2f}s ({total_frames} frames)")

manifest = {
    "projectId": PROJ_ID,
    "fps": FPS,
    "width": 1080,
    "height": 1920,
    "totalDurationInFrames": total_frames,
    "bgmTrack": {
        "src": "",  # Anime's authentic sound design speaks for itself! Zero clashing BGM!
        "baseVolume": 0.0,
        "duckedVolume": 0.0,
        "beatFrames": list(range(18, total_frames, 18)),
        "beatDropFrame": round(36.8 * FPS)
    },
    "scenes": scenes_payload
}

manifest_file = PROPS_DIR / f"{PROJ_ID}_manifest.json"
with open(manifest_file, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)

print(f"[+] Manifest created at {manifest_file.name}")

# 4. Render with Remotion
out_mp4 = OUTPUT_DIR / "onepiece_1071_gear5_pure1x1_masterpiece.mp4"
npx_cmd = "npx.cmd" if sys.platform == "win32" else "npx"
cmd = [
    npx_cmd, "remotion", "render",
    "src/index.ts",
    "HypeMontage",
    str(out_mp4.resolve()),
    f"--props={str(manifest_file.resolve())}",
    "--codec=h264",
    "--crf=16",
    "--pixel-format=yuv420p",
    "--concurrency=50%"
]

print(f"[*] Rendering Masterpiece Video to {out_mp4.name}...")
subprocess.run(cmd, cwd=str(REMOTION_DIR), check=True, shell=(sys.platform == "win32"))
print(f"\n[DONE] [SUCCESS] Render completed: {out_mp4}")

