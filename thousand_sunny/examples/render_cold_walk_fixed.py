"""
render_cold_walk_fixed.py
Frame-perfect re-cut of One Piece 1015: "The Cold Walk & Ultimate Disrespect" (68.6s).

Fixes applied:
1. AUDIO MAP FIX: Explicitly pass `-map 0:v:0 -map 1:a:0` so FFmpeg actually muxes the mixed soundtrack instead of defaulting to raw input 0!
2. MIX NORMALIZATION FIX: Set `normalize=0` in amix so FFmpeg doesn't divide music volume in half!
3. FULL TRACK SOURCING: Uses full official 142.8s track (metamorphosis_full.mp3) with loud, punchy, driving volume throughout.
4. FRAME-PERFECT CUTS:
   - Shot 1 (1135.00s - 1143.90s): Complete Kaido dare ("Say it to our faces.") - zero cut syllables.
   - Shot 2 (1144.00s - 1152.50s): Pure slow-motion Cold Walk past Emperors.
   - Shot 3 (1206.20s - 1223.80s): Complete Kin'emon tears + Luffy oath ("Because you are my friend!").
   - Shot 4 (1228.80s - 1231.40s): Complete Kaido roar ("You ignoring me?!").
   - Shot 5 (1332.50s - 1345.00s): Real Red Roc punch (Gomu Gomu no... RED ROC! impact on Kaido's face).
   - Shot 6 (1360.00s - 1364.00s): Kaido crushed in crater aftermath.
   - Shot 7 (1364.00s - 1373.00s): Complete declaration Pt 1 ("I am Monkey D. Luffy, the man who will surpass you...").
   - Shot 8 (1375.50s - 1381.00s): Complete declaration Pt 2 ("And I'm gonna be KING OF THE PIRATES!").
"""

import os
import sys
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
    print("🎬 RENDERING FIXED FRAME-PERFECT MASTERPIECE: ONE PIECE 1015")
    print("   Total Target: ~68.6s | Pure 1080x1080 Lanczos Crop")
    print("   Soundtrack: Full Official METAMORPHOSIS (142.8s) with Punchy Mix")
    print("   Audio Fix: Explicit -map 0:v:0 -map 1:a:0 & normalize=0")
    print("=" * 80)

    video_source = Path("input/onepiece_1015.mp4")
    music_source = Path("music_library/trending/exciting/metamorphosis_full.mp3")
    cache_dir = Path("thousand_sunny/cache/render_cold_walk_fixed")
    output_dir = Path("thousand_sunny/output")
    output_file = output_dir / "1015_cold_walk_perfect_68s.mp4"

    cache_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Exact, verified frame-accurate shot list
    shots = [
        {
            "id": "01_kaido_dare",
            "start_sec": 1135.00,
            "end_sec": 1143.90,
            "duration": 8.90,
            "speaker": "Kaido",
            "text": "Come on, kid! Where's that bravado? Say it to our faces!"
        },
        {
            "id": "02_cold_walk",
            "start_sec": 1144.00,
            "end_sec": 1152.50,
            "duration": 8.50,
            "speaker": "Luffy",
            "text": "[SILENT AURA - The Cold Walk past Kaido and Big Mom]"
        },
        {
            "id": "03_kinemon_oath",
            "start_sec": 1206.20,
            "end_sec": 1223.80,
            "duration": 17.60,
            "speaker": "Kin'emon & Luffy",
            "text": "Kin'emon: Will you deliver this country? / Luffy: Of course I will, because you are my friend!"
        },
        {
            "id": "04_kaido_roar",
            "start_sec": 1228.80,
            "end_sec": 1231.40,
            "duration": 2.60,
            "speaker": "Kaido",
            "text": "You ignoring me?!"
        },
        {
            "id": "05_red_roc_sakuga",
            "start_sec": 1332.50,
            "end_sec": 1345.00,
            "duration": 12.50,
            "speaker": "Luffy",
            "text": "Gomu Gomu no... RED ROC!!"
        },
        {
            "id": "06_crater_aftermath",
            "start_sec": 1360.00,
            "end_sec": 1364.00,
            "duration": 4.00,
            "speaker": "Kaido",
            "text": "[Kaido buried in skull roof crater]"
        },
        {
            "id": "07_declaration_pt1",
            "start_sec": 1364.00,
            "end_sec": 1373.00,
            "duration": 9.00,
            "speaker": "Luffy",
            "text": "I am Monkey D. Luffy, the man who will surpass you..."
        },
        {
            "id": "08_declaration_pt2",
            "start_sec": 1375.50,
            "end_sec": 1381.00,
            "duration": 5.50,
            "speaker": "Luffy",
            "text": "And I'm gonna be KING OF THE PIRATES!"
        }
    ]

    total_duration = sum(s["duration"] for s in shots)
    print(f"\n[STEP 1] Slicing {len(shots)} frame-perfect shots (Total duration: {total_duration:.2f}s)...")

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

        clip_out = cache_dir / f"shot_{idx:02d}_{s['id']}.mp4"
        clip_paths.append(clip_out)

        print(f"  [{idx+1}/{len(shots)}] {s['id']}: {s['start_sec']:.2f}s -> {s['end_sec']:.2f}s ({dur:.2f}s) | {s['speaker']}")

        # 1:1 Center Crop & High Quality Lanczos scale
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
    print("\n[STEP 2] Concatenating assembled video...")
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
    print("\n[STEP 3] Engineering loud, punchy, dynamic soundtrack...")
    
    # Extract anime original audio
    vocal_wav = cache_dir / "anime_audio.wav"
    subprocess.run([
        "ffmpeg", "-y", "-i", str(assembly_mp4), "-vn", "-ar", "48000", "-ac", "2", str(vocal_wav)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Volume automation curve for METAMORPHOSIS:
    # 0.0 - 8.9s: 0.70 (Punchy, audible phonk intro under Kaido's dare)
    # 8.9 - 17.4s: 0.35 (Controlled atmospheric bass groove during Cold Walk)
    # 17.4 - 35.0s: 0.65 (Building emotion during Kin'emon tears)
    # 35.0 - 37.6s: 0.85 (Kaido roar riser)
    # 37.6 - 42.8s: 0.95 (Red Roc windup building tension)
    # 42.8 - 43.1s: 0.05 (0.3s vacuum right before punch)
    # 43.1 - 54.1s: 1.25 (EXPLOSIVE 808 BEAT DROP on Red Roc Impact!)
    # 54.1 - 68.6s: 0.70 (Driving rhythm under declaration, smooth fade)
    volume_expr = (
        "if(lt(t,8.9), 0.70, "
        "if(lt(t,17.4), 0.35, "
        "if(lt(t,35.0), 0.65, "
        "if(lt(t,37.6), 0.85, "
        "if(lt(t,42.8), 0.95, "
        "if(lt(t,43.1), 0.05, "
        "if(lt(t,54.1), 1.25, 0.70)))))))"
    )

    bgm_sculpted = cache_dir / "bgm_sculpted.wav"
    cmd_sculpt = [
        "ffmpeg", "-y",
        "-ss", "0",
        "-t", f"{total_duration:.2f}",
        "-i", str(music_source),
        "-af", f"volume='{volume_expr}':eval=frame,afade=t=in:st=0:d=0.5,afade=t=out:st={total_duration-2.0:.2f}:d=2.0",
        "-ar", "48000",
        "-ac", "2",
        str(bgm_sculpted)
    ]
    subprocess.run(cmd_sculpt, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Clean Audio Mix: Anime Dialogue + Punchy Phonk BGM
    master_audio = cache_dir / "master_audio.wav"
    # IMPORTANT: normalize=0 prevents amix from halving the volumes!
    filter_mix = (
        "[0:a]volume=1.3[voice];"
        "[1:a]volume=1.1[bgm];"
        "[bgm][voice]sidechaincompress=threshold=0.15:ratio=2.0:attack=60:release=250[ducked_bgm];"
        "[ducked_bgm][voice]amix=inputs=2:duration=first:normalize=0[mixed_out]"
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

    # 4. Floating ASS Subtitles
    print("\n[STEP 4] Generating floating radiant ASS subtitles...")
    ass_path = cache_dir / "subtitles.ass"
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write("[Script Info]\nTitle: One Piece 1015 Fixed Masterpiece\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1080\nScaledBorderAndShadow: yes\n\n")
        f.write("[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n")
        f.write("Style: Dialogue,Trebuchet MS,44,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,2.0,2,40,40,110,1\n")
        f.write("Style: GoldPunch,Trebuchet MS,52,&H0032B2FA,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4.5,2.5,2,40,40,110,1\n\n")
        f.write("[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")

        for cue in timeline_cues:
            txt = cue["shot"]["text"]
            if "[SILENT AURA" in txt or "[Kaido buried" in txt:
                continue
            
            st_str = to_ass_time(cue["start_t"] + 0.1)
            et_str = to_ass_time(cue["end_t"] - 0.1)

            disp_txt = txt
            for gold_word in ["RED ROC", "KING OF THE PIRATES", "friend", "faces", "Monkey D. Luffy"]:
                if gold_word.lower() in disp_txt.lower():
                    disp_txt = disp_txt.replace(gold_word, f"{{\\c&H0032B2FA&\\b1}}{gold_word}{{\\rDialogue}}")

            f.write(f"Dialogue: 0,{st_str},{et_str},Dialogue,,0,0,0,,{disp_txt}\n")

    # 5. Final Multiplex Render with EXPLICIT STREAM MAPPING
    print("\n[STEP 5] Multiplexing video, dynamic audio, and burning subtitles...")
    sub_arg = str(ass_path).replace("\\", "/").replace(":", "\\:")
    cmd_render = [
        "ffmpeg", "-y",
        "-i", str(assembly_mp4),
        "-i", str(master_audio),
        "-vf", f"subtitles='{sub_arg}'",
        "-map", "0:v:0",
        "-map", "1:a:0",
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
    print(f"🎉 MASTERPIECE RENDER COMPLETE (AUDIO MAP FIXED)!")
    print(f"   Output File: {output_file.resolve()}")
    print(f"   Duration:    {total_duration:.2f} seconds")
    print(f"   File Size:   {size_mb:.2f} MB")
    print("=" * 80)

if __name__ == "__main__":
    main()
