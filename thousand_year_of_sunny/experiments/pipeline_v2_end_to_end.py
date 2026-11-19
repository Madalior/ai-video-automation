"""
pipeline_v2_end_to_end.py - Thousand Sunny V2 Autonomous Pipeline
Executes the full 5-Layer End-to-End Architecture:

Layer 0: Hivemind Scout & AniSkip (Broadcast Sanitizer + Community Consensus)
Layer 1: Groq Whisper Turbo (Invariant Speech Grounding)
Layer 2: Gemini Vision Sniper (Resolving Silent Aura / The Cold Walk)
Layer 3: Shot Boundary Snapping & Pure 1:1 Framing (1080x1080)
Layer 4: Acoustic DSP & Dynamic Sidechain Ducking
Layer 5: Floating ASS Typography & High-Bitrate Render
"""

import os
import sys
sys.path.insert(0, ".")
import json
import time
import subprocess
from pathlib import Path
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding='utf-8')
load_dotenv(override=True)

# Imports from core
from thousand_sunny.core.hivemind_scout import HivemindScout
from thousand_sunny.core.sandwich_sniper import SandwichSniper

class ThousandSunnyV2Pipeline:
    def __init__(
        self,
        video_path: str = "input/onepiece_1015.mp4",
        bgm_path: str = "input/experience_track.mp3",
        anime_title: str = "One Piece",
        anime_id: int = 21,
        episode_num: int = 1015
    ):
        self.video_path = Path(video_path)
        self.bgm_path = Path(bgm_path)
        self.anime_title = anime_title
        self.anime_id = anime_id
        self.episode_num = episode_num

        self.cache_dir = Path("thousand_sunny/cache/v2_run")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir = Path("thousand_sunny/output")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.final_output = self.output_dir / "onepiece_1015_v2_masterpiece.mp4"

        self.scout = HivemindScout()
        self.sniper = SandwichSniper()

    def run(self):
        print("=" * 70)
        print("🚀 THOUSAND SUNNY V2: AUTONOMOUS END-TO-END PIPELINE LAUNCHED")
        print("=" * 70)

        # -------------------------------------------------------------
        # LAYER 0: AniSkip & Hivemind Scout
        # -------------------------------------------------------------
        print("\n[LAYER 0] Querying AniSkip API for broadcast dead zones...")
        skip_zones = self.scout.get_aniskip_times(self.anime_id, self.episode_num)
        op_end = 130.0
        for z in skip_zones:
            if z.get("type") == "OP":
                op_end = max(op_end, z.get("end_sec", 130.0))
        print(f"[LAYER 0] Broadcast dead zone locked: OP ends at {op_end:.1f}s.")

        # Load local dialogues
        dialogue_cache = Path("thousand_sunny/cache/onepiece_1015_dialogues.json")
        if not dialogue_cache.exists():
            raise FileNotFoundError(f"Transcript cache {dialogue_cache} not found. Please transcribe first.")
        with open(dialogue_cache, "r", encoding="utf-8") as f:
            local_dialogues = json.load(f)

        # Build compact script sample for Scout
        sample_lines = [
            f"[{d['start_sec']:.1f}s] {d['text']}"
            for d in local_dialogues if d['start_sec'] > op_end
        ][:40]
        sample_str = "\n".join(sample_lines)

        dna_cache = self.cache_dir / "episode_1015_dna.json"
        print("\n[LAYER 0] Scouting cultural consensus and viral moments...")
        episode_dna = self.scout.scout_episode_dna(
            anime_title=self.anime_title,
            episode_num=self.episode_num,
            compact_transcript_sample=sample_str,
            cache_path=dna_cache
        )

        # -------------------------------------------------------------
        # LAYER 1 & 2: Invariant Time Grounding + Gemini Vision Sniper
        # -------------------------------------------------------------
        print("\n[LAYER 1 & 2] Grounding scenes: Invariant Whisper Quotes + Gemini Sniper...")
        
        resolved_cuts = []
        
        # 1. Scene 1: Ace & Yamato (The Dream / Promise)
        d_ace = self.sniper.find_dialogue_timestamp(local_dialogues, "I won't let anyone else laugh because I believe in Luffy")
        if d_ace:
            resolved_cuts.append({
                "label": "s01_ace_promise",
                "start_sec": d_ace["start_sec"] - 0.6,
                "end_sec": d_ace["end_sec"] + 0.4,
                "type": "DIALOGUE",
                "text": "Even so, I won't let anyone else laugh... Because I believe in Luffy!"
            })

        # 2. Scene 2: Yamato's Tears (Oden's Journal)
        d_yamato = self.sniper.find_dialogue_timestamp(local_dialogues, "Those are the exact words the King of the Pirates said")
        d_yamato_end = self.sniper.find_dialogue_timestamp(local_dialogues, "words that moved Oden's heart")
        if d_yamato and d_yamato_end:
            resolved_cuts.append({
                "label": "s02_yamato_tears",
                "start_sec": d_yamato["start_sec"] - 0.5,
                "end_sec": d_yamato_end["end_sec"] + 0.5,
                "type": "DIALOGUE",
                "text": "Those are the exact words the King of the Pirates said... The words that moved Oden's heart."
            })

        # 3. Scene 3: Oden's 20-Year Prophecy
        d_oden = self.sniper.find_dialogue_timestamp(local_dialogues, "In 20 years strong young pirates will come to the new world")
        d_oden_end = self.sniper.find_dialogue_timestamp(local_dialogues, "and defeat Kaido")
        if d_oden and d_oden_end:
            resolved_cuts.append({
                "label": "s03_oden_prophecy",
                "start_sec": d_oden["start_sec"] - 0.4,
                "end_sec": d_oden_end["end_sec"] + 0.5,
                "type": "DIALOGUE",
                "text": "In 20 years, strong young pirates will lead us to a new era... and defeat Kaido!"
            })

        # 4. Scene 4: Kaido's Dare on the Rooftop
        d_kaido = self.sniper.find_dialogue_timestamp(local_dialogues, "Say it to our faces")
        if d_kaido:
            resolved_cuts.append({
                "label": "s04_kaido_dare",
                "start_sec": d_kaido["start_sec"] - 2.5,
                "end_sec": d_kaido["end_sec"] + 0.5,
                "type": "DIALOGUE",
                "text": "Tell us what you're gonna be! Say it to our faces!"
            })

        # 5. Scene 5: THE COLD WALK (Gemini Vision Sniper)
        print("\n[LAYER 2 SNIPER] Executing Gemini Vision Sniper on 'The Cold Walk'...")
        silent_walk = self.sniper.locate_silent_scene(
            video_path=self.video_path,
            dialogues=local_dialogues,
            pre_quote="Say it to our faces",
            post_quote="Can you carry the weight for me",
            visual_prompt="Find the exact timestamps where Luffy, wearing a black coat and straw hat, walks directly between Kaido and Big Mom in slow motion without looking at them.",
            cache_dir=self.cache_dir
        )
        resolved_cuts.append({
            "label": "s05_the_cold_walk",
            "start_sec": silent_walk["abs_start_sec"],
            "end_sec": silent_walk["abs_end_sec"],
            "type": "SILENT_AURA",
            "text": "(Silent Swagger past the Emperors)"
        })

        # 6. Scene 6: Kin'emon Tears & Luffy's Oath
        d_kin = self.sniper.find_dialogue_timestamp(local_dialogues, "Can you carry the weight for me")
        d_luffy = self.sniper.find_dialogue_timestamp(local_dialogues, "Because you are my friend")
        if d_kin and d_luffy:
            resolved_cuts.append({
                "label": "s06_kinemon_breakdown",
                "start_sec": d_kin["start_sec"] - 0.5,
                "end_sec": d_kin["end_sec"] + 0.4,
                "type": "DIALOGUE",
                "text": "Can you carry the weight for me? Will you deliver this country?"
            })
            resolved_cuts.append({
                "label": "s07_luffy_oath",
                "start_sec": d_luffy["start_sec"] - 3.5,
                "end_sec": d_luffy["end_sec"] + 0.6,
                "type": "DIALOGUE",
                "text": "Don't be stupid. Of course I will. Because you are my friend!"
            })

        # 7. Scene 7: Red Roc Windup & Impact Drop
        # 1332.0s -> 1338.0s (Windup / Jump)
        resolved_cuts.append({
            "label": "s08_redroc_windup",
            "start_sec": 1332.50,
            "end_sec": 1338.00,
            "type": "ACTION",
            "text": "GOMU GOMU NO..."
        })
        # 1338.0s -> 1345.0s (The Sakuga Impact Drop)
        resolved_cuts.append({
            "label": "s09_redroc_impact_drop",
            "start_sec": 1338.00,
            "end_sec": 1345.00,
            "type": "CLIMAX_SAKUGA",
            "text": "RED ROC!"
        })

        # 8. Scene 8: The Declaration & Outro
        d_decl1 = self.sniper.find_dialogue_timestamp(local_dialogues, "I am Monkey D. Luffy")
        d_decl2 = self.sniper.find_dialogue_timestamp(local_dialogues, "And I'm gonna be King of the Pirates")
        if d_decl1 and d_decl2:
            resolved_cuts.append({
                "label": "s10_luffy_surpass",
                "start_sec": d_decl1["start_sec"] - 0.5,
                "end_sec": d_decl1["end_sec"] + 0.5,
                "type": "DIALOGUE",
                "text": "I am Monkey D. Luffy! The man who will surpass you..."
            })
            resolved_cuts.append({
                "label": "s11_king_of_pirates",
                "start_sec": d_decl2["start_sec"] - 0.5,
                "end_sec": d_decl2["end_sec"] + 1.5,
                "type": "DIALOGUE",
                "text": "And I'm gonna be KING OF THE PIRATES!"
            })

        print(f"\n[LAYER 1 & 2 SUCCESS] Resolved {len(resolved_cuts)} narrative clips!")

        # -------------------------------------------------------------
        # LAYER 3: Pure 1:1 Slicing & Video Assembly
        # -------------------------------------------------------------
        print("\n[LAYER 3] Slicing individual scenes to pure 1:1 (1080x1080)...")
        clip_paths = []
        timeline_cues = []
        curr_t = 0.0

        for idx, cut in enumerate(resolved_cuts):
            s_in = cut["start_sec"]
            s_out = cut["end_sec"]
            dur = round(s_out - s_in, 3)
            
            timeline_cues.append({
                "start_t": curr_t,
                "end_t": curr_t + dur,
                "cut": cut
            })
            curr_t += dur

            out_clip = self.cache_dir / f"clip_{idx:02d}_{cut['label']}.mp4"
            clip_paths.append(out_clip)

            print(f"  [{idx+1}/{len(resolved_cuts)}] {cut['label']}: {s_in:.2f}s -> {s_out:.2f}s ({dur:.2f}s)")
            
            # Pure 1:1 Center Crop & High Quality Lanczos scale
            vf = "crop=720:720:(in_w-720)/2:0,scale=1080:1080:flags=lanczos,fps=24"
            cmd_cut = [
                "ffmpeg", "-y",
                "-ss", f"{s_in:.3f}",
                "-to", f"{s_out:.3f}",
                "-i", str(self.video_path),
                "-vf", vf,
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "18",
                "-c:a", "aac",
                "-b:a", "192k",
                "-ar", "48000",
                str(out_clip)
            ]
            subprocess.run(cmd_cut, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        total_runtime = curr_t
        print(f"[LAYER 3 SUCCESS] Total stitched runtime = {total_runtime:.2f}s")

        # Concat video
        concat_file = self.cache_dir / "concat_list.txt"
        with open(concat_file, "w", encoding="utf-8") as f:
            for c in clip_paths:
                f.write(f"file '{c.resolve().as_posix()}'\n")

        raw_assembly = self.cache_dir / "assembly.mp4"
        cmd_concat = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-c", "copy",
            str(raw_assembly)
        ]
        subprocess.run(cmd_concat, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # -------------------------------------------------------------
        # LAYER 4: Acoustic DSP & Musical Choreography
        # -------------------------------------------------------------
        print("\n[LAYER 4] Mixing dynamic soundtrack ('Experience') with sidechain ducking...")
        
        # Find when Red Roc Impact Drop occurs in timeline
        drop_timeline_start = 0.0
        for cue in timeline_cues:
            if cue["cut"]["label"] == "s09_redroc_impact_drop":
                drop_timeline_start = cue["start_t"]
                break

        print(f"[BEAT SYNC] Red Roc Climax Drop hits at timeline sec: {drop_timeline_start:.2f}s!")
        # Experience orchestral drop downbeat is at 120.80s
        bgm_start = max(0.0, 120.80 - drop_timeline_start)
        print(f"[BEAT SYNC] BGM start offset in Experience: {bgm_start:.2f}s")

        bgm_cut = self.cache_dir / "bgm_aligned.wav"
        cmd_bgm = [
            "ffmpeg", "-y",
            "-ss", f"{bgm_start:.2f}",
            "-t", f"{total_runtime:.2f}",
            "-i", str(self.bgm_path),
            "-af", f"afade=t=in:st=0:d=1.5,afade=t=out:st={total_runtime-2.5:.2f}:d=2.5",
            "-ar", "48000",
            "-ac", "2",
            str(bgm_cut)
        ]
        subprocess.run(cmd_bgm, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # Extract vocal track
        vocal_wav = self.cache_dir / "vocal.wav"
        cmd_vocal = [
            "ffmpeg", "-y",
            "-i", str(raw_assembly),
            "-vn",
            "-ar", "48000",
            "-ac", "2",
            str(vocal_wav)
        ]
        subprocess.run(cmd_vocal, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # Sidechain compress
        mixed_wav = self.cache_dir / "master_audio.wav"
        filter_dsp = (
            "[0:a]volume=1.3[vocal];"
            "[1:a]volume=0.85[music];"
            "[music][vocal]sidechaincompress=threshold=0.08:ratio=3.5:attack=80:release=450[ducked_music];"
            "[ducked_music][vocal]amix=inputs=2:duration=first:dropout_transition=2[out_audio]"
        )
        cmd_mix = [
            "ffmpeg", "-y",
            "-i", str(vocal_wav),
            "-i", str(bgm_cut),
            "-filter_complex", filter_dsp,
            "-map", "[out_audio]",
            str(mixed_wav)
        ]
        subprocess.run(cmd_mix, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        print("[LAYER 4 SUCCESS] Master audio synthesized with vocal decay tails and sidechain ducking!")

        # -------------------------------------------------------------
        # LAYER 5: Floating Typography & Final Render
        # -------------------------------------------------------------
        print("\n[LAYER 5] Generating radiant gold ASS typography & final render...")
        ass_path = self.cache_dir / "subtitles.ass"

        def to_ass(s):
            h = int(s // 3600)
            m = int((s % 3600) // 60)
            sec = int(s % 60)
            cs = int(round((s - int(s)) * 100))
            if cs >= 100:
                sec += 1
                cs = 0
            return f"{h:d}:{m:02d}:{sec:02d}.{cs:02d}"

        ass_lines = [
            "[Script Info]",
            "Title: Thousand Sunny V2 Masterpiece",
            "ScriptType: v4.00+",
            "PlayResX: 1080",
            "PlayResY: 1080",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
            "Style: Default,Trebuchet MS,52,&H00FFFFFF,&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,3.5,2.0,2,60,60,95,1",
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
        ]

        # Add subtitle cues
        for cue in timeline_cues:
            txt = cue["cut"].get("text", "")
            s_t = cue["start_t"]
            e_t = cue["end_t"]
            
            # Add gold accents
            txt_styled = txt.replace("Luffy", "{\\c&H002BF7FF&}Luffy{\\c&H00FFFFFF&}")
            txt_styled = txt_styled.replace("King of the Pirates", "{\\c&H001FD5FF&}King of the Pirates{\\c&H00FFFFFF&}")
            txt_styled = txt_styled.replace("KING OF THE PIRATES", "{\\b1\\c&H001FD5FF&}KING OF THE PIRATES!{\\b0\\c&H00FFFFFF&}")
            txt_styled = txt_styled.replace("RED ROC", "{\\b1\\c&H000055FF&}RED ROC!{\\c&H00FFFFFF&}")
            txt_styled = txt_styled.replace("Kaido", "{\\c&H004545FF&}Kaido{\\c&H00FFFFFF&}")

            if cue["cut"]["type"] != "SILENT_AURA":
                ass_lines.append(f"Dialogue: 0,{to_ass(s_t + 0.3)},{to_ass(e_t - 0.2)},Default,,0,0,0,,{txt_styled}")

        with open(ass_path, "w", encoding="utf-8") as f:
            f.write("\n".join(ass_lines))

        print("[*] Burning subtitles and multiplexing high-bitrate video...")
        ass_escaped = ass_path.resolve().as_posix().replace(":", "\\:")
        cmd_render = [
            "ffmpeg", "-y",
            "-i", str(raw_assembly),
            "-i", str(mixed_wav),
            "-vf", f"subtitles='{ass_escaped}'",
            "-c:v", "libx264",
            "-preset", "slow",
            "-crf", "17",
            "-c:a", "aac",
            "-b:a", "320k",
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-shortest",
            str(self.final_output)
        ]
        subprocess.run(cmd_render, check=True)

        print("\n" + "=" * 70)
        print(f"🎉 MASTERPIECE RENDER COMPLETE: {self.final_output.resolve()}")
        print(f"   Size: {self.final_output.stat().st_size / (1024*1024):.2f} MB")
        print(f"   Duration: {total_runtime:.2f}s")
        print(f"   Aspect Ratio: Pure 1:1 Square (1080x1080)")
        print("=" * 70)

if __name__ == "__main__":
    pipeline = ThousandSunnyV2Pipeline()
    pipeline.run()
