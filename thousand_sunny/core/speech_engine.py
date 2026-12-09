"""
speech_engine.py - Thousand Sunny Low-RAM Speech Engine
Zero Local RAM footprint via Groq Whisper Large V3 Turbo, with faster-whisper local fallback.
Computes word-level timestamps, speech velocity (WPM), and emotional cadence.
Supports transcribing 4+ hour live streams via 25-minute chunked streaming under the 25 MB limit.
"""

import os
import sys
import json
import time
import subprocess
import urllib.request
from pathlib import Path
from typing import List, Dict, Any, Optional

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")


class SpeechEngine:
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GROQ_API_KEY", "") or GROQ_API_KEY

    def transcribe_chunk_groq(
        self,
        audio_file_path: str,
        task: str = "transcribe",
        language: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Transcribes (or translates non-English speech to English) an audio chunk via Groq Whisper.
        Uses 0 MB local RAM and takes ~0.5s - 8s on Groq LPUs.
        Returns word-level token objects.
        """
        use_translate = (task == "translate")
        boundary = '----WebKitFormBoundaryThousandSunny777'
        body = bytearray()

        def add_field(name: str, val: str):
            body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{val}\r\n'.encode('utf-8'))

        # Groq /audio/translations requires whisper-large-v3; /audio/transcriptions supports turbo
        add_field('model', 'whisper-large-v3' if use_translate else 'whisper-large-v3-turbo')
        add_field('response_format', 'verbose_json')
        if not use_translate and language:
            add_field('language', language)

        ext = Path(audio_file_path).suffix.lower().replace('.', '') or 'mp3'
        mime = 'audio/mpeg' if ext == 'mp3' else f'audio/{ext}'

        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="audio.{ext}"\r\nContent-Type: {mime}\r\n\r\n'.encode('utf-8'))
        with open(audio_file_path, 'rb') as f:
            body.extend(f.read())
        body.extend(f'\r\n--{boundary}--\r\n'.encode('utf-8'))

        endpoint = 'translations' if use_translate else 'transcriptions'
        url = f'https://api.groq.com/openai/v1/audio/{endpoint}'
        req = urllib.request.Request(
            url,
            data=bytes(body),
            headers={
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': f'multipart/form-data; boundary={boundary}',
                'User-Agent': 'Mozilla/5.0'
            }
        )

        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                detected_lang = str(data.get("language") or "").strip().lower()
                raw_text = str(data.get("text") or "")
                non_ascii_ratio = (sum(1 for ch in raw_text if ord(ch) > 127) / max(1, len(raw_text))) if raw_text else 0.0
                # If untagged non-English speech (e.g. Japanese subbed anime) was transcribed as Japanese,
                # automatically translate via /audio/translations into English words.
                if not use_translate and language is None and (
                    (detected_lang and detected_lang not in ("en", "english")) or non_ascii_ratio > 0.25
                ):
                    print(f"  [*] Groq detected non-English speech ({detected_lang or 'non-ASCII'}); translating chunk to English...")
                    return self.transcribe_chunk_groq(audio_file_path, task="translate", language=None)

                raw_segments = data.get("segments", [])
                words = []
                for seg in raw_segments:
                    seg_words = seg.get("words", [])
                    if seg_words:
                        for w in seg_words:
                            words.append({
                                "word": w.get("word", "").strip(),
                                "start": round(float(w.get("start", 0.0)), 3),
                                "end": round(float(w.get("end", 0.0)), 3)
                            })
                    else:
                        text_tokens = seg.get("text", "").split()
                        s = float(seg.get("start", 0.0))
                        e = float(seg.get("end", s + 1.0))
                        dur = max(0.1, (e - s) / max(1, len(text_tokens)))
                        for i, tok in enumerate(text_tokens):
                            words.append({
                                "word": tok.strip(".,!?\"'"),
                                "start": round(s + i * dur, 3),
                                "end": round(s + (i + 1) * dur, 3)
                            })
                return words
        except Exception as e:
            print(f"[!] Groq Whisper Turbo failed: {e}. Falling back to local whisper...")
            return self.transcribe_chunk_local(audio_file_path, task=task, language=language)

    def transcribe_chunk_local(
        self,
        wav_chunk_path: str,
        task: str = "transcribe",
        language: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Fallback to local faster-whisper (honors WHISPER_DEVICE / WHISPER_COMPUTE_TYPE with cpu/int8 fallback)."""
        try:
            from thousand_sunny.utils.runtime_compat import load_cached_whisper_model
            model = load_cached_whisper_model("base")
            fw_kwargs: Dict[str, Any] = {"word_timestamps": True, "vad_filter": True}
            if task == "translate":
                fw_kwargs["task"] = "translate"
            if language and task != "translate":
                fw_kwargs["language"] = language
            segments, _ = model.transcribe(wav_chunk_path, **fw_kwargs)
            words = []
            for seg in segments:
                if seg.words:
                    for w in seg.words:
                        words.append({
                            "word": w.word.strip(),
                            "start": round(float(w.start), 3),
                            "end": round(float(w.end), 3)
                        })
            return words
        except Exception as e:
            print(f"[!] Local whisper also failed: {e}")
            return []

    def transcribe_window(self, source_audio: str, start_sec: float, end_sec: float, temp_dir: str = "cache") -> List[Dict[str, Any]]:
        """Extracts a micro-slice of audio and transcribes it in ~0.5s."""
        dur = max(0.5, end_sec - start_sec)
        os.makedirs(temp_dir, exist_ok=True)
        chunk_file = Path(temp_dir) / f"chunk_{int(start_sec)}_{int(end_sec)}.wav"

        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{start_sec:.3f}",
            "-i", str(source_audio),
            "-t", f"{dur:.3f}",
            "-ac", "1",
            "-ar", "16000",
            str(chunk_file)
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        rel_words = self.transcribe_chunk_groq(str(chunk_file))
        if chunk_file.exists():
            chunk_file.unlink()

        # Shift word timestamps back to absolute video time
        abs_words = []
        for w in rel_words:
            abs_words.append({
                "word": w["word"],
                "start": round(start_sec + w["start"], 3),
                "end": round(start_sec + w["end"], 3)
            })
        return abs_words

    def transcribe_full_stream(
        self,
        video_or_audio_path: str,
        chunk_duration_min: float = 25.0,
        temp_dir: str = "cache/stream_chunks",
        task: str = "transcribe",
        language: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Transcribes a 4+ hour live stream on Groq Cloud with ZERO local RAM.
        Slices audio into 25-minute compressed MP3 chunks (~9 MB each, under 25 MB limit).
        Stitches timestamps with absolute stream offsets.
        """
        temp_path = Path(temp_dir)
        temp_path.mkdir(parents=True, exist_ok=True)

        # 1. Get total duration via ffprobe
        probe_cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video_or_audio_path)
        ]
        total_sec = float(subprocess.check_output(probe_cmd).decode('utf-8').strip())
        chunk_sec = chunk_duration_min * 60.0
        num_chunks = int(total_sec // chunk_sec) + (1 if total_sec % chunk_sec > 0 else 0)

        print(f"\n[STREAM ASR] Transcribing {total_sec/3600:.2f} hours stream on Groq Cloud...")
        print(f"[STREAM ASR] Slicing into {num_chunks} chunks of {chunk_duration_min} mins each (<10 MB MP3s)...")

        all_stream_words = []
        for idx in range(num_chunks):
            start_t = idx * chunk_sec
            end_t = min(total_sec, start_t + chunk_sec)
            dur_t = end_t - start_t

            chunk_mp3 = temp_path / f"chunk_{idx:03d}_{int(start_t)}_{int(end_t)}.mp3"
            print(f"[*] Extracting chunk {idx+1}/{num_chunks} [{start_t/60:.1f}m - {end_t/60:.1f}m]...")

            # Extract 48k mono MP3 (high quality, low bitrate, ~9 MB for 25 min)
            extract_cmd = [
                "ffmpeg", "-y",
                "-ss", f"{start_t:.3f}",
                "-i", str(video_or_audio_path),
                "-t", f"{dur_t:.3f}",
                "-vn",
                "-c:a", "libmp3lame",
                "-b:a", "48k",
                "-ac", "1",
                "-ar", "16000",
                str(chunk_mp3)
            ]
            subprocess.run(extract_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

            sz_mb = chunk_mp3.stat().st_size / (1024 * 1024)
            print(f"[*] Uploading chunk {idx+1} ({sz_mb:.2f} MB) to Groq Whisper Turbo...")
            t0 = time.time()
            chunk_words = self.transcribe_chunk_groq(str(chunk_mp3), task=task, language=language)
            dt = time.time() - t0
            print(f"[+] Chunk {idx+1} finished in {dt:.2f}s ({len(chunk_words)} words transcribed).")

            # Shift timestamps by chunk offset
            for w in chunk_words:
                all_stream_words.append({
                    "word": w["word"],
                    "start": round(start_t + w["start"], 3),
                    "end": round(start_t + w["end"], 3)
                })

            if chunk_mp3.exists():
                chunk_mp3.unlink()

        print(f"\n[DONE] 🎉 Transcribed complete {total_sec/3600:.2f} hour stream! Total words: {len(all_stream_words)}")
        return all_stream_words

    @staticmethod
    def calculate_speech_cadence(words: List[Dict[str, Any]], window_sec: float = 3.0) -> List[Dict[str, Any]]:
        """Calculates Words-Per-Minute across windows to identify rage / rapid speech bursts."""
        if not words:
            return []
        cadence_markers = []
        t_start = words[0]["start"]
        t_end = words[-1]["end"]
        curr = t_start
        while curr < t_end:
            win_words = [w for w in words if curr <= w["start"] < curr + window_sec]
            wpm = (len(win_words) / window_sec) * 60.0
            tag = "NORMAL"
            if wpm > 210:
                tag = "RAPID_RAGE_OR_HYPE"
            elif wpm < 80:
                tag = "SLOW_TENSION"
            cadence_markers.append({
                "time_sec": round(curr, 1),
                "wpm": round(wpm, 1),
                "tag": tag
            })
            curr += window_sec
        return cadence_markers
