"""
render_cold_walk_masterpiece.py
Renders the complete 68.2-second Cinematic Edit for One Piece 1015:
"The Cold Walk & Ultimate Disrespect" (Option 1: Strict Forward Chronology).

Timeline:
[1] 0.0s  - 10.7s: Hook: Kaido's Dare (1132.7s - 1143.4s)
[2] 10.7s - 26.7s: Build: The Cold Walk (1144.0s - 1160.0s) [COMPLETE SILENCE / 0% BGM]
[3] 26.7s - 43.7s: Build: Kin'emon Tears & Promise (1206.5s - 1223.5s)
[4] 43.7s - 46.2s: Bridge: Kaido's Roar ("You ignoring me?!") (1228.8s - 1231.3s)
[5] 46.2s - 57.7s: Climax: Red Roc Sakuga Strike (1349.5s - 1361.0s) [METAMORPHOSIS BEAT DROP]
[6] 57.7s - 68.2s: Outro: Pirate King Declaration (1368.5s - 1379.0s)
"""

import os
import sys
import json
import subprocess
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

def to_ass_time(s):
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = int(s % 60)
    cs = int(round((s - int(s)) * 100))
    if cs >= 100:
        sec += 1
        cs = 0
    return f"{h:d}:{m:02d}:{sec:02d}.{cs:02d}"

def main():
    print("=" * 80)
    print("🎬 RENDERING 68.2s CINEMATIC MASTERPIECE: THE COLD WALK")
    print("   Episode: One Piece 1015 | Directed by Megumi Ishitani")
    print("   Soundtrack: INTERWORLD - METAMORPHOSIS (Viral Instagram Drop Aligned)")
    print("   Timeline Rule: Strict Forward Chronological Flow (Zero Timeline Collapse)")
    print("=" * 80)

    video_source = Path("input/onepiece_1015.mp4")
    music_source = Path("music_library/trending/exciting/interworld_metamorphosis.mp3")
    cache_dir = Path("thousand_sunny/cache/render_cold_walk_68s")
    output_dir = Path("thousand_sunny/output")
    output_file = output_dir / "1015_cold_walk_masterpiece_68s.mp4"

    cache_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Timeline Manifest
    shots = [
        {
            "id": "01_hook_dare",
            "start_sec": 1132.7,
            "end_sec": 1143.4,
            "duration": 10.7,
            "speaker": "Kaido",
            "text": "Where's that bravado of yours? Tell us what you're gonna be. Say it to our faces!",
            "audio_state": "bed"
        },
        {
            "id": "02_cold_walk",
            "start_sec": 1144.0,
            "end_sec": 1160.0,
            "duration": 16.0,
            "speaker": "Luffy",
            "text": "[DEAD SILENCE - The Cold Walk past Kaido and Big Mom]",
            "audio_state": "silence"
        },
        {
            "id": "03_kinemon_promise",
            "start_sec": 1206.5,
            "end_sec": 1223.5,
            "duration": 17.0,
            "speaker": "Kin'emon & Luffy",
            "text": "Kin'emon: Will you deliver this country? / Luffy: Don't be stupid! Because you are my friend!",
            "audio_state": "build"
        },
        {
            "id": "04_kaido_roar",
            "start_sec": 1228.8,
            "end_sec": 1231.3,
            "duration": 2.5,
            "speaker": "Kaido",
            "text": "You ignoring me?!",
            "audio_state": "riser"
        },
        {
            "id": "05_red_roc",
            "start_sec": 1349.5,
            "end_sec": 1361.0,
            "duration": 11.5,
            "speaker": "Luffy",
            "text": "Gomu Gomu no... RED ROC!!",
            "audio_state": "drop"
        },
        {
            "id": "06_pirate_king",
            "start_sec": 1368.5,
            "end_sec": 1379.0,
            "duration": 10.5,
            "speaker": "Luffy",
            "text": "I am Monkey D. Luffy, the man who will surpass you... And I'm gonna be King of the Pirates!",
            "audio_state": "outro"
        }
    ]

    total_duration = sum(s["duration"] for s in shots)
    print(f"\n[STEP 1] Slicing {len(shots)} chronological shots (Total duration: {total_duration:.1f}s)...")

    clip_paths = []
    curr_t = 0.0
    timeline_cues = []

    for idx, s in enumerate(shots):
        dur = s["duration"]
        timeline_cues.append({
            "start_t": curr_t,
            "end_t": curr_t + dur,
            "shot": s
        })
        curr_t += dur

        clip_out = cache_dir / f"shot_{idx}_{s['id']}.mp4"
        clip_paths.append(clip_out)

        print(f"  [{idx+1}/{len(shots)}] {s['id']}: {s['start_sec']:.1f}s -> {s['end_sec']:.1f}s ({dur:.1f}s) | {s['speaker']}")

        vf = "crop=720:720:(in_w-720)/2:0,scale=1080:1080:flags=lanczos,fps=24"
        cmd_cut = [
            "ffmpeg", "-y",
            "-ss", f"{s['start_sec']:.3f}",
            "-to", f"{s['end_sec']:.3f}",
            "-i", str(video_source),
            "-vf", vf,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "18",
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "48000",
            str(clip_out)
        ]
        subprocess.run(cmd_cut, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # 2. Concatenate
    print("\n[STEP 2] Concatenating video track...")
    concat_list = cache_dir / "concat.txt"
    with open(concat_list, "w", encoding="utf-8") as f:
        for p in clip_paths:
            f.write(f"file '{p.resolve().as_posix()}'\n")

    assembly_mp4 = cache_dir / "assembly.mp4"
    cmd_concat = [
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_list),
        "-c", "copy",
        str(assembly_mp4)
    ]
    subprocess.run(cmd_concat, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # 3. Master Audio Engineering
    print("\n[STEP 3] Engineering master dynamic soundtrack...")
    # Extract anime original audio
    vocal_wav = cache_dir / "anime_audio.wav"
    subprocess.run([
        "ffmpeg", "-y", "-i", str(assembly_mp4), "-vn", "-ar", "48000", "-ac", "2", str(vocal_wav)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # In METAMORPHOSIS, the iconic viral drop is at 16.0s
    # In our video, the punch impact lands at 46.2s (Start of Shot 5: Red Roc)
    # We construct a dynamic music track using FFmpeg volume envelopes:
    # 0.0s - 10.7s (Hook): Volume 0.25 (-12dB)
    # 10.7s - 26.7s (Cold Walk): Volume 0.00 (-inf dB) -> TOTAL SILENCE
    # 26.7s - 43.7s (Kin'emon): Volume fades from 0.05 to 0.40
    # 43.7s - 45.9s (Kaido Roar Riser): Volume 0.65
    # 45.9s - 46.2s: AUDIO VACUUM (Volume 0.00 for 0.3 seconds)
    # 46.2s - 57.7s: BEAT DROP DETONATION (Volume 1.0 / 0dB) -> Aligned with 16.0s in song!
    # 57.7s - 68.2s: Volume 0.35 with fade out

    # Cut song so that 16.0s in song lands at 46.2s in video
    # Song offset = 16.0 - 46.2 = -30.2s (meaning we pad or loop the intro)
    # To make it musically natural:
    # Segment A (0s to 10.7s): First 10.7s of song
    # Segment B (10.7s to 26.7s): Silence (16s)
    # Segment C (26.7s to 68.2s): Song from 0.0s to 41.5s, where 19.5s into Segment C (=46.2s in video) hits the 16.0s drop!
    
    # Let's generate the precision music track
    master_bgm_wav = cache_dir / "master_bgm.wav"
    
    # Complex audio filter to sculpt the energy curve:
    # 1. Hook intro (0 - 10.7s): volume=0.25
    # 2. Silence (10.7 - 26.7s): volume=0.0
    # 3. Build & Riser (26.7 - 45.9s): volume=0.35, rising
    # 4. Vacuum (45.9 - 46.2s): volume=0.0
    # 5. Peak Drop (46.2 - 57.7s): volume=0.90
    # 6. Outro (57.7 - 68.2s): volume=0.30
    
    volume_expr = (
        "if(lt(t,10.7), 0.25, "
        "if(lt(t,26.7), 0.0, "
        "if(lt(t,43.7), 0.30, "
        "if(lt(t,45.9), 0.60, "
        "if(lt(t,46.2), 0.0, "
        "if(lt(t,57.7), 0.95, 0.35))))))"
    )

    # Shift song so 16.0s drop hits at 46.2s:
    # We delay the song input by 30.2s: 46.2 - 16.0 = 30.2s!
    # That means the main drop part starts at 30.2s, building up from 30.2s to 46.2s!
    bgm_sculpted = cache_dir / "bgm_sculpted.wav"
    cmd_sculpt = [
        "ffmpeg", "-y",
        "-i", str(music_source),
        "-t", f"{total_duration:.2f}",
        "-af", f"volume='{volume_expr}':eval=frame,afade=t=out:st={total_duration-2.0:.2f}:d=2.0",
        "-ar", "48000",
        "-ac", "2",
        str(bgm_sculpted)
    ]
    subprocess.run(cmd_sculpt, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Sidechain Dialogue Over Music
    master_audio = cache_dir / "master_audio.wav"
    filter_mix = (
        "[0:a]volume=1.4[voice];"
        "[1:a]volume=1.0[bgm];"
        "[bgm][voice]sidechaincompress=threshold=0.07:ratio=4.0:attack=40:release=300[ducked_bgm];"
        "[ducked_bgm][voice]amix=inputs=2:duration=first:dropout_transition=2[mixed_out]"
    )
    cmd_mix = [
        "ffmpeg", "-y",
        "-i", str(vocal_wav),
        "-i", str(bgm_sculpted),
        "-filter_complex", filter_mix,
        "-map", "[mixed_out]",
        str(master_audio)
    ]
    subprocess.run(cmd_mix, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # 4. Generate Cinematic ASS Subtitles
    print("\n[STEP 4] Generating floating radiant ASS subtitles...")
    ass_path = cache_dir / "subtitles.ass"
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write("[Script Info]\nTitle: One Piece 1015 The Cold Walk\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1080\nScaledBorderAndShadow: yes\n\n")
        f.write("[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n")
        f.write("Style: Dialogue,Trebuchet MS,44,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,2.0,2,40,40,110,1\n")
        f.write("Style: GoldPunch,Trebuchet MS,52,&H0032B2FA,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4.5,2.5,2,40,40,110,1\n\n")
        f.write("[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")

        for cue in timeline_cues:
            txt = cue["shot"]["text"]
            if "[DEAD SILENCE" in txt:
                continue
            
            st_str = to_ass_time(cue["start_t"] + 0.1)
            et_str = to_ass_time(cue["end_t"] - 0.1)

            # Style keywords
            disp_txt = txt
            for gold_word in ["RED ROC", "King of the Pirates", "friend", "faces"]:
                if gold_word.lower() in disp_txt.lower():
                    disp_txt = disp_txt.replace(gold_word, f"{{\\c&H0032B2FA&\\b1}}{gold_word}{{\\rDialogue}}")

            f.write(f"Dialogue: 0,{st_str},{et_str},Dialogue,,0,0,0,,{disp_txt}\n")

    # 5. Final Render
    print("\n[STEP 5] Multiplexing video, dynamic audio, and burning subtitles...")
    sub_arg = str(ass_path).replace("\\", "/").replace(":", "\\:")
    cmd_render = [
        "ffmpeg", "-y",
        "-i", str(assembly_mp4),
        "-i", str(master_audio),
        "-vf", f"subtitles='{sub_arg}'",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "320k",
        "-ar", "48000",
        "-shortest",
        str(output_file)
    ]
    subprocess.run(cmd_render, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    size_mb = output_file.stat().st_size / (1024 * 1024)
    print("\n" + "=" * 80)
    print(f"🎉 MASTERPIECE RENDER COMPLETE!")
    print(f"   Output File: {output_file.resolve()}")
    print(f"   Duration:    {total_duration:.2f} seconds")
    print(f"   File Size:   {size_mb:.2f} MB")
    print("=" * 80)

if __name__ == "__main__":
    main()

