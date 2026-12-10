"""
render_rubiks_trio.py - Batch Render the 3 Rubik's Cube Hype Cuts
Outputs:
1. thousand_sunny/output/1015_01_oden_dream_hype.mp4 (~20.7s)
2. thousand_sunny/output/1015_02_cold_walk_disrespect.mp4 (~19.9s)
3. thousand_sunny/output/1015_03_oath_red_roc_sakuga.mp4 (~21.2s)
"""

import os
import sys
sys.path.insert(0, ".")
import json
import subprocess
from pathlib import Path
from thousand_sunny.core.rubiks_montage_engine import RubiksMontageEngine, EditorialTile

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

def render_single_hype_cut(manifest: dict, video_source: Path, bgm_source: Path, output_file: Path, cache_dir: Path):
    print("=" * 70)
    print(f"🎬 RENDERING: {manifest['title']} ({manifest['total_duration_sec']}s)")
    print(f"   Theme: {manifest['theme']}")
    print(f"   Target: {output_file.name}")
    print("=" * 70)

    cache_dir.mkdir(parents=True, exist_ok=True)
    clip_paths = []
    curr_t = 0.0
    timeline_cues = []

    # 1. Slice shots
    for idx, shot in enumerate(manifest['timeline']):
        s_in = shot['start_sec']
        s_out = shot['end_sec']
        dur = shot['duration_sec']

        timeline_cues.append({
            "start_t": curr_t,
            "end_t": curr_t + dur,
            "shot": shot
        })
        curr_t += dur

        clip_out = cache_dir / f"slot_{idx}_{shot['slot']}.mp4"
        clip_paths.append(clip_out)

        print(f"  [{shot['slot']}] {s_in:.2f}s -> {s_out:.2f}s ({dur:.2f}s) | {shot['speaker']}")
        
        vf = "crop=720:720:(in_w-720)/2:0,scale=1080:1080:flags=lanczos,fps=24"
        cmd_cut = [
            "ffmpeg", "-y",
            "-ss", f"{s_in:.3f}",
            "-to", f"{s_out:.3f}",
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

    # 2. Concat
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

    # 3. Audio & Beat Sync
    # Find Payoff start time in timeline
    payoff_cue = timeline_cues[2]
    payoff_start_t = payoff_cue["start_t"]
    impact_offset = manifest['timeline'][2].get('impact_offset', 3.0)
    impact_timeline_t = payoff_start_t + impact_offset

    # Experience climax drop in the track is around 120.80s
    # Align so 120.80s in BGM hits exactly on impact_timeline_t
    bgm_start_in_track = max(0.0, 120.80 - impact_timeline_t)
    print(f"  [BEAT SYNC] Climax impact hits at {impact_timeline_t:.2f}s! BGM track start = {bgm_start_in_track:.2f}s")

    bgm_cut = cache_dir / "bgm.wav"
    total_dur = manifest['total_duration_sec']
    cmd_bgm = [
        "ffmpeg", "-y",
        "-ss", f"{bgm_start_in_track:.2f}",
        "-t", f"{total_dur:.2f}",
        "-i", str(bgm_source),
        "-af", f"afade=t=in:st=0:d=1.0,afade=t=out:st={total_dur-1.5:.2f}:d=1.5",
        "-ar", "48000",
        "-ac", "2",
        str(bgm_cut)
    ]
    subprocess.run(cmd_bgm, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Vocal track
    vocal_wav = cache_dir / "vocal.wav"
    cmd_vocal = [
        "ffmpeg", "-y",
        "-i", str(assembly_mp4),
        "-vn",
        "-ar", "48000",
        "-ac", "2",
        str(vocal_wav)
    ]
    subprocess.run(cmd_vocal, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Sidechain mix
    master_wav = cache_dir / "master_audio.wav"
    filter_dsp = (
        "[0:a]volume=1.4[vocal];"
        "[1:a]volume=0.9[music];"
        "[music][vocal]sidechaincompress=threshold=0.08:ratio=3.5:attack=50:release=350[ducked_music];"
        "[ducked_music][vocal]amix=inputs=2:duration=first:dropout_transition=2[out_audio]"
    )
    cmd_mix = [
        "ffmpeg", "-y",
        "-i", str(vocal_wav),
        "-i", str(bgm_cut),
        "-filter_complex", filter_dsp,
        "-map", "[out_audio]",
        str(master_wav)
    ]
    subprocess.run(cmd_mix, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # 4. Floating ASS Subtitles
    ass_path = cache_dir / "subs.ass"
    gold_phrase = manifest['subtitles']['keyphrase_gold']
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write("[Script Info]\nTitle: Thousand Sunny Rubik Hype Cut\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1080\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n")
        f.write("[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n")
        f.write("Style: Dialogue,Trebuchet MS,46,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,2.0,2,40,40,110,1\n")
        f.write("Style: RadiantGold,Trebuchet MS,52,&H0032B2FA,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4.0,2.5,2,40,40,110,1\n\n")
        f.write("[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
        
        for cue in timeline_cues:
            txt = cue['shot']['text'].strip()
            if not txt or txt.startswith("[DEAD SILENCE"):
                continue
            
            # Format radiant gold highlight if present
            disp_txt = txt
            for word in gold_phrase.split():
                if len(word) > 2 and word.lower() in disp_txt.lower():
                    # Replace with gold styled tag
                    import re
                    disp_txt = re.sub(re.escape(word), f"{{\\\\c&H0032B2FA&\\\\b1}}{word}{{\\\\rDialogue}}", disp_txt, flags=re.IGNORECASE)
            
            st_str = to_ass_time(cue['start_t'] + 0.1)
            et_str = to_ass_time(cue['end_t'] - 0.1)
            f.write(f"Dialogue: 0,{st_str},{et_str},Dialogue,,0,0,0,,{disp_txt}\n")

    # 5. Final Render
    print("  [*] Multiplexing and burning subtitles...")
    sub_arg = str(ass_path).replace("\\", "/").replace(":", "\\:")
    cmd_render = [
        "ffmpeg", "-y",
        "-i", str(assembly_mp4),
        "-i", str(master_wav),
        "-vf", f"subtitles='{sub_arg}'",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "17",
        "-c:a", "aac",
        "-b:a", "320k",
        "-ar", "48000",
        "-shortest",
        str(output_file)
    ]
    subprocess.run(cmd_render, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    size_mb = output_file.stat().st_size / (1024 * 1024)
    print(f"🎉 COMPLETED: {output_file.name} ({size_mb:.2f} MB, {total_dur:.2f}s)\n")

def main():
    print("🚀 LAUNCHING THOUSAND SUNNY RUBIK'S CUBE TRIO RENDERER\n")
    
    video_source = Path("input/onepiece_1015.mp4")
    bgm_source = Path("input/experience_track.mp3")
    output_dir = Path("thousand_sunny/output")
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Tiles from Episode 1015
    hooks = [
        EditorialTile(id="H_ACE", role="HOOK", theme_color="MYTHIC_LORE", start_sec=467.06, end_sec=472.58, duration=5.52, speaker="Ace", transcript="Even so, I won't let anyone else laugh... Because I believe in Luffy!", vocal_db=-12.4),
        EditorialTile(id="H_KAIDO", role="HOOK", theme_color="TENSION_DARE", start_sec=1138.50, end_sec=1143.94, duration=5.44, speaker="Kaido", transcript="Tell us what you're gonna be! Say it to our faces!", vocal_db=-8.5, has_subbass=True),
        EditorialTile(id="H_KINEMON", role="HOOK", theme_color="DESPAIR", start_sec=1206.90, end_sec=1213.72, duration=6.82, speaker="Kin'emon", transcript="Can you carry the weight for me? Will you deliver this country?", vocal_db=-9.8)
    ]

    builds = [
        EditorialTile(id="B_YAMATO", role="BUILD", theme_color="MYTHIC_LORE", start_sec=488.38, end_sec=496.60, duration=8.22, speaker="Yamato", transcript="Those are the exact words the King of the Pirates said... The words that moved Oden's heart.", vocal_db=-14.2),
        EditorialTile(id="B_COLD_WALK", role="BUILD", theme_color="SILENT_AURA", start_sec=1141.44, end_sec=1148.94, duration=7.50, speaker="Luffy", transcript="[DEAD SILENCE - The Cold Walk past Kaido and Big Mom]", vocal_db=-42.0, has_subbass=True),
        EditorialTile(id="B_OATH", role="BUILD", theme_color="SACRED_OATH", start_sec=1216.04, end_sec=1223.46, duration=7.42, speaker="Luffy", transcript="Of course I will! This is my friend's country!", vocal_db=-10.1)
    ]

    payoffs = [
        EditorialTile(id="P_ODEN", role="PAYOFF", theme_color="ROARING_SAKUGA", start_sec=780.00, end_sec=787.00, duration=7.00, speaker="Oden", transcript="In 20 years, strong young pirates will lead us to a new era!", vocal_db=-11.0, has_subbass=True),
        EditorialTile(id="P_RED_ROC", role="PAYOFF", theme_color="ROARING_SAKUGA", start_sec=1338.00, end_sec=1345.00, duration=7.00, speaker="Luffy", transcript="Gomu Gomu no... RED ROC!!", impact_landmark_sec=1341.20, vocal_db=-6.5, has_subbass=True),
        EditorialTile(id="P_PIRATE_KING", role="PAYOFF", theme_color="SILENT_AURA", start_sec=1373.50, end_sec=1380.50, duration=7.00, speaker="Luffy", transcript="I'm Monkey D. Luffy. The man who will surpass you both and become the King of the Pirates!", impact_landmark_sec=1378.00, vocal_db=-8.0, has_subbass=True)
    ]

    engine = RubiksMontageEngine()
    candidates = engine.solve_cube(hooks, builds, payoffs, bgm_drop_sec=14.0)
    decision = engine.arbitrate_final_yield(candidates, max_yield=3)

    filenames = [
        "1015_01_oden_dream_hype.mp4",
        "1015_02_cold_walk_disrespect.mp4",
        "1015_03_oath_red_roc_sakuga.mp4"
    ]

    for idx, edit in enumerate(decision.selected_edits):
        manifest = engine.generate_remotion_manifest(edit)
        out_file = output_dir / filenames[idx]
        cache_sub = Path(f"thousand_sunny/cache/rubik_run_{idx+1}")
        render_single_hype_cut(manifest, video_source, bgm_source, out_file, cache_sub)

    print("=" * 70)
    print("✨ ALL 3 HYPE CUTS FULLY RENDERED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    main()
