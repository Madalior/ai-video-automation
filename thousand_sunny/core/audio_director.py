"""
audio_director.py - Thousand Sunny V2 Audio Directorial & Drop Placement Engine
Specialized in mathematical drop alignment, audio vacuum sculpting, and stream multiplexing.

Key Architectural Innovations:
1. Exact Climax-to-Drop Placement Formula:
       Song_Start_Offset = T_drop_song - T_impact_video
   Aligns the millisecond of the musical climax directly with the visual impact frame.
2. 0.3s Pre-Drop Silence Vacuum:
   Generates a dynamic volume envelope that plunges audio to -40dB 300ms before impact,
   amplifying perceived loudness when the beat drops.
3. Safe FFmpeg Stream Multiplexing:
   Enforces `-map 0:v:0 -map 1:a:0` and `normalize=0` on `amix` to ensure soundtracks
   are never dropped or artificially halved in volume by FFmpeg defaults.
4. Mood Affinity & Anti-Dissonance Rules:
   Rejects jarring mismatches (e.g. aggressive phonk on dying samurai/grief) in favor of
   orchestral swells, neoclassical piano, or genre-appropriate scoring.
"""

import os
import sys
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

@dataclass
class AudioCandidateTrack:
    name: str
    file_path: str
    artist: str
    genre: str                      # "NEOCLASSICAL_ORCHESTRAL", "DRIFT_PHONK", "EPIC_ANIME_OST", "TRAP_BEATS"
    bpm: float
    drop_second: float              # Exact timestamp of the primary beat drop / orchestral swell
    full_duration_sec: float
    emotional_tags: List[str]       # ["grief", "catharsis", "triumph", "silent_aura", "sakuga"]
    best_suited_scenes: List[str]

@dataclass
class DropPlacementPlan:
    track: AudioCandidateTrack
    song_start_offset: float        # Exact second into the audio file to start playing (negative if delay required)
    song_end_offset: float          # End second in song
    video_impact_timestamp: float   # Second in the video edit where the hit lands
    video_total_duration: float
    vacuum_start_sec: float         # video_impact_timestamp - 0.30s
    vacuum_end_sec: float           # video_impact_timestamp
    volume_expression: str          # Evaluated FFmpeg volume filter expression
    stream_map_flags: List[str]     # ["-map", "0:v:0", "-map", "1:a:0"]
    music_entry_video_sec: float = 0.0
    bgm_volume_dialogue: float = 0.28
    bgm_volume_climax: float = 0.94
    audio_energy_arc: str = ""


def compute_vocal_makeup_gain(raw_voice_db: float) -> float:
    """Calculates vocal compressor makeup gain based on un-normalized speech level."""
    if raw_voice_db <= -24.0:
        return 2.4
    elif raw_voice_db <= -18.0:
        return 1.8
    return 1.2


def compute_bgm_gains(raw_bgm_db: float, profile: str = "standard") -> Tuple[float, float]:
    """
    Calculates dialogue background volume and climax drop volume.
    - standard: Conservative speech-bed gain (0.22 - 0.34) for uncompressed/orchestral masters.
    - podcast: Calibrated audible speech-bed gain (0.38 - 0.50) designed to sit clearly behind
               dialogue under gentle sidechain compression without being crushed into inaudibility.
    - anime: Viral anime edit mix where music is punchy and clearly heard (0.50 - 0.65)
             under dialogue, surging to (0.95 - 1.0) during climax and sakuga impacts.
    Returns: (dlg_vol, climax_vol)
    """
    if profile == "anime":
        if raw_bgm_db > -13.0:
            return 0.50, 0.95
        elif raw_bgm_db > -18.0:
            return 0.58, 0.98
        return 0.65, 1.00

    if profile == "podcast":
        if raw_bgm_db > -13.0:
            return 0.38, 0.65
        elif raw_bgm_db > -18.0:
            return 0.44, 0.72
        return 0.50, 0.80

    if raw_bgm_db > -13.0:
        return 0.22, 0.44  # Hot commercial master -> heavily attenuated
    elif raw_bgm_db > -18.0:
        return 0.28, 0.48  # Standard mastered soundtrack
    return 0.34, 0.52      # Dynamic/classical uncompressed bed

class AudioDirector:
    """
    Directorial Audio Engine for automated soundtrack curation,
    waveform alignment, and cinematic audio engineering.
    """

    # Verified Music Candidate Library
    DEFAULT_CANDIDATE_LIBRARY = [
        AudioCandidateTrack(
            name="Experience",
            file_path="input/experience_track.mp3",
            artist="Ludovico Einaudi",
            genre="NEOCLASSICAL_ORCHESTRAL",
            bpm=88.0,
            drop_second=120.80,     # Massive orchestral violin & percussion explosion
            full_duration_sec=142.80,
            emotional_tags=["grief", "nostalgia", "oath", "wrath", "catharsis", "sakuga", "cinematic"],
            best_suited_scenes=["One Piece 1015 Cold Walk & Red Roc", "Ace Dream & Yamato Tears", "Attack on Titan Dawn"]
        ),
        AudioCandidateTrack(
            name="Smoke - Cowbell Phonk",
            file_path="music_library/smoke_phonk.mp3",
            artist="Cowbell Cult",
            genre="DRIFT_PHONK",
            bpm=140.0,
            drop_second=16.00,      # Heavy 808 sub-bass punch
            full_duration_sec=51.20,
            emotional_tags=["disrespect", "hype", "speed", "combat", "slapstick"],
            best_suited_scenes=["Fast combat sparring", "Gym montage", "Short 15s cold walk disrespect"]
        ),
        AudioCandidateTrack(
            name="Oden's Dawn Orchestral",
            file_path="music_library/odens_dawn.mp3",
            artist="Samuel Kim / Toei",
            genre="EPIC_ANIME_OST",
            bpm=96.0,
            drop_second=48.50,
            full_duration_sec=180.00,
            emotional_tags=["prophecy", "dawn", "inherited_will", "tears", "triumph"],
            best_suited_scenes=["Oden Journal Reading", "Roger Laugh Tale Flashback"]
        ),
    ]

    def __init__(self, library: Optional[List[AudioCandidateTrack]] = None):
        self.library = library or self.DEFAULT_CANDIDATE_LIBRARY

    def select_best_track(self, narrative_theme: str, scene_emotion_tags: List[str]) -> AudioCandidateTrack:
        """
        Selects the optimal soundtrack based on narrative themes and community sentiment,
        strictly preventing tone-deaf mood collisions.
        """
        # Anti-Dissonance Guard: Despair / Grief / Death / Samurai crying blood MUST NEVER use Phonk
        is_grief_scene = any(t in ["grief", "tragedy", "tears", "dying_samurai", "oath"] for t in scene_emotion_tags)
        
        scored_tracks = []
        for track in self.library:
            score = 1.0
            # Mood penalty
            if is_grief_scene and track.genre == "DRIFT_PHONK":
                score -= 100.0  # Absolute rejection
            
            # Tag overlap
            matching_tags = set(track.emotional_tags).intersection(set(scene_emotion_tags))
            score += len(matching_tags) * 3.0

            if "ORCHESTRAL" in track.genre and is_grief_scene:
                score += 5.0
            
            scored_tracks.append((score, track))

        scored_tracks.sort(key=lambda x: x[0], reverse=True)
        return scored_tracks[0][1]

    def calculate_drop_alignment(
        self,
        track: AudioCandidateTrack,
        video_impact_timestamp: float,
        video_total_duration: float,
        vacuum_duration_sec: float = 0.30,
        profile: str = "anime",
        dlg_vol: float = 0.55,
        climax_vol: float = 0.98,
        music_entry_video_sec: float = 0.0,
        music_start_offset_sec: Optional[float] = None,
        audio_energy_arc: str = "",
    ) -> DropPlacementPlan:
        """
        Calculates frame-accurate audio drop placement with Musical Phrase/Bar Snapping:
            Song_Start = T_drop_song - T_impact_video (snapped to nearest musical bar)
        """
        raw_song_start = track.drop_second - video_impact_timestamp
        vacuum_start = max(0.0, video_impact_timestamp - vacuum_duration_sec)
        vacuum_end = video_impact_timestamp

        if music_start_offset_sec is not None and music_start_offset_sec >= 0.0:
            song_start = float(music_start_offset_sec)
        else:
            song_start = raw_song_start
            # Musical bar downbeat snapping if BPM is known
            if song_start > 0 and track.bpm and track.bpm > 40.0:
                bar_dur = 4.0 * (60.0 / track.bpm)
                snapped = round(round(song_start / bar_dur) * bar_dur, 2)
                if abs(snapped - song_start) <= min(1.2, bar_dur * 0.4):
                    song_start = snapped

        if profile == "podcast":
            # For podcast profile, preserve mathematical offset (negative if delay required)
            song_end = song_start + video_total_duration
            decay_end = min(video_total_duration, video_impact_timestamp + 4.5)
            vol_expr = (
                f"if(lt(t,{vacuum_start:.2f}), "
                f"if(lt(t,{video_impact_timestamp * 0.5:.2f}), {dlg_vol * 0.88:.3f}, {dlg_vol * 1.05:.3f}), "
                f"if(lt(t,{vacuum_end:.2f}), 0.015, "
                f"if(lt(t,{decay_end:.2f}), {climax_vol:.2f}, {dlg_vol:.2f})))"
            )
        else:
            # Anime volume curve with AI-tuned speech & climax gains
            if song_start < 0:
                song_start = 0.0

            song_end = song_start + video_total_duration
            if song_end > track.full_duration_sec:
                song_start = max(0.0, track.drop_second - video_impact_timestamp)

            t_oath = video_impact_timestamp * 0.40
            t_riser = video_impact_timestamp * 0.80
            vol_expr = (
                f"if(lt(t,{t_oath:.2f}), {dlg_vol:.2f}, "
                f"if(lt(t,{t_riser:.2f}), {dlg_vol * 1.15:.2f}, "
                f"if(lt(t,{vacuum_start:.2f}), {dlg_vol * 1.30:.2f}, "
                f"if(lt(t,{vacuum_end:.2f}), 0.01, "
                f"if(lt(t,{video_impact_timestamp + 10.0:.2f}), {climax_vol:.2f}, {dlg_vol * 1.05:.2f})))))"
            )

        return DropPlacementPlan(
            track=track,
            song_start_offset=round(song_start, 2),
            song_end_offset=round(song_end, 2),
            video_impact_timestamp=round(video_impact_timestamp, 2),
            video_total_duration=round(video_total_duration, 2),
            vacuum_start_sec=round(vacuum_start, 2),
            vacuum_end_sec=round(vacuum_end, 2),
            volume_expression=vol_expr,
            stream_map_flags=["-map", "0:v:0", "-map", "1:a:0"],
            music_entry_video_sec=round(max(0.0, music_entry_video_sec), 2),
            bgm_volume_dialogue=round(dlg_vol, 2),
            bgm_volume_climax=round(climax_vol, 2),
            audio_energy_arc=audio_energy_arc or ""
        )

    def sculpt_soundtrack_ffmpeg(
        self,
        plan: DropPlacementPlan,
        raw_music_path: str,
        output_sculpted_wav: str
    ) -> bool:
        """Renders sculpted audio stem using dynamic volume expression and fade curves."""
        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{plan.song_start_offset:.2f}",
            "-t", f"{plan.video_total_duration:.2f}",
            "-i", raw_music_path,
            "-af", f"volume='{plan.volume_expression}':eval=frame,afade=t=in:st=0:d=1.0,afade=t=out:st={plan.video_total_duration - 2.0:.2f}:d=2.0",
            "-ar", "48000",
            "-ac", "2",
            str(output_sculpted_wav)
        ]
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return res.returncode == 0 and os.path.exists(output_sculpted_wav)

    def master_and_multiplex(
        self,
        video_assembly_mp4: str,
        dialogue_audio_wav: str,
        sculpted_bgm_wav: str,
        output_final_mp4: str,
        subtitles_ass_path: Optional[str] = None
    ) -> bool:
        """
        Executes production-grade audio mastering and multiplexing:
        - Sidechain ducking of BGM behind anime dialogue
        - normalize=0 to preserve full acoustic punch
        - Explicit stream mapping -map 0:v:0 -map 1:a:0
        """
        mixed_audio_temp = Path(output_final_mp4).parent / "temp_master_audio.wav"

        # Step 1: Master audio mix
        filter_mix = (
            "[0:a]volume=1.3[voice];"
            "[1:a]volume=1.1[bgm];"
            "[bgm][voice]sidechaincompress=threshold=0.14:ratio=2.2:attack=60:release=280[ducked_bgm];"
            "[ducked_bgm][voice]amix=inputs=2:duration=first:normalize=0[mixed_out]"
        )

        cmd_mix = [
            "ffmpeg", "-y",
            "-i", dialogue_audio_wav,
            "-i", sculpted_bgm_wav,
            "-filter_complex", filter_mix,
            "-map", "[mixed_out]",
            str(mixed_audio_temp)
        ]
        r_mix = subprocess.run(cmd_mix, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if r_mix.returncode != 0 or not mixed_audio_temp.exists():
            return False

        # Step 2: Multiplex video and audio with subtitles
        cmd_render = [
            "ffmpeg", "-y",
            "-i", video_assembly_mp4,
            "-i", str(mixed_audio_temp),
        ]

        if subtitles_ass_path and os.path.exists(subtitles_ass_path):
            sub_esc = subtitles_ass_path.replace("\\", "/").replace(":", "\\:")
            cmd_render += ["-vf", f"subtitles='{sub_esc}'"]

        # EXPLICIT STREAM MAPPING (Guarantees zero dropped audio)
        cmd_render += [
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-c:a", "aac",
            "-b:a", "320k",
            "-ar", "48000",
            "-shortest",
            output_final_mp4
        ]

        r_render = subprocess.run(cmd_render, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if mixed_audio_temp.exists():
            try:
                mixed_audio_temp.unlink()
            except Exception:
                pass

        return r_render.returncode == 0 and os.path.exists(output_final_mp4)

