"""
sandwich_sniper.py - Layer 2: Dialogue Sandwich & Gemini Vision Sniper
Part of the Thousand Sunny V2 Autonomous Cinematic Video Engine.

Resolves zero-dialogue "Silent Aura" scenes (like Luffy walking past the Emperors)
even when web timestamps drift.
1. Traps the silent scene between pre-anchor and post-anchor dialogue lines in local Whisper.
2. Slices the exact 45-60s candidate video window.
3. Uses Gemini Vision to watch the clip and pinpoint the exact start, end, and peak aura frames.
"""

import os
import sys
import json
import time
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from dotenv import load_dotenv

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
load_dotenv(override=True)

class SandwichSniper:
    def __init__(self, api_key: Optional[str] = None, model_name: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model_name = model_name or os.getenv("GEMINI_MODEL_NAME", "gemini-3.5-flash")

    @staticmethod
    def find_dialogue_timestamp(dialogues: list, target_phrase: str) -> Optional[Dict[str, Any]]:
        """Finds the dialogue entry in local transcript matching target phrase."""
        target_lower = target_phrase.lower().strip()
        best_match = None
        best_score = 0
        
        target_words = set(target_lower.split())
        for d in dialogues:
            d_text = d.get("text", "").lower()
            d_words = set(d_text.split())
            common = target_words.intersection(d_words)
            score = len(common)
            if score > best_score and score >= max(1, len(target_words) // 2):
                best_score = score
                best_match = d
                
        return best_match

    def locate_silent_scene(
        self,
        video_path: Path,
        dialogues: list,
        pre_quote: str,
        post_quote: str,
        visual_prompt: str,
        cache_dir: Optional[Path] = None
    ) -> Dict[str, Any]:
        """
        Traps the silent scene between pre_quote and post_quote,
        then uses Gemini Vision to pinpoint the exact visual action.
        """
        cache_dir = cache_dir or Path("thousand_sunny/cache/sniper")
        cache_dir.mkdir(parents=True, exist_ok=True)

        print(f"[*] Layer 2 Sniper: Finding pre-anchor quote ('{pre_quote}') and post-anchor quote ('{post_quote}')...")
        
        pre_d = self.find_dialogue_timestamp(dialogues, pre_quote)
        post_d = self.find_dialogue_timestamp(dialogues, post_quote)

        if not pre_d or not post_d:
            raise ValueError(f"Could not locate bookend quotes in local transcript. Pre: {pre_d}, Post: {post_d}")

        t_start = pre_d["end_sec"]
        t_end = post_d["start_sec"]
        dur = t_end - t_start

        print(f"[FOUND] Silent scene trapped between: {t_start:.2f}s and {t_end:.2f}s (duration: {dur:.2f}s)")

        # Slice candidate window with small buffer
        buffer_s = 2.0
        slice_start = max(0.0, t_start - buffer_s)
        slice_dur = dur + (2 * buffer_s)
        candidate_clip = cache_dir / f"silent_candidate_{int(slice_start)}_{int(slice_dur)}.mp4"

        print(f"[*] Extracting candidate video window ({slice_dur:.2f}s) for Gemini Vision...")
        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{slice_start:.3f}",
            "-t", f"{slice_dur:.3f}",
            "-i", str(video_path),
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "23",
            "-an",
            str(candidate_clip)
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # Send to Gemini Vision
        print(f"[*] Uploading clip to Gemini Vision API ({candidate_clip.stat().st_size / (1024*1024):.2f} MB)...")
        import google.genai as genai
        client = genai.Client(api_key=self.api_key)

        uploaded_file = client.files.upload(file=str(candidate_clip))
        
        # Wait until video processing is completed
        print("[*] Waiting for Gemini video ingestion...")
        while uploaded_file.state.name == "PROCESSING":
            time.sleep(2)
            uploaded_file = client.files.get(name=uploaded_file.name)

        if uploaded_file.state.name == "FAILED":
            raise RuntimeError("Gemini failed to process video file.")

        print(f"[SUCCESS] Video ready! Asking Gemini Vision: '{visual_prompt}'...")
        prompt = f"""{visual_prompt}
Respond STRICTLY with valid JSON:
{{
  "scene_description": "...",
  "rel_start_sec": 0.0,
  "rel_end_sec": 0.0,
  "peak_aura_frame_sec": 0.0
}}"""

        response = client.models.generate_content(
            model=self.model_name,
            contents=[uploaded_file, prompt],
            config={"response_mime_type": "application/json"}
        )

        # Cleanup remote file
        try:
            client.files.delete(name=uploaded_file.name)
        except Exception:
            pass

        data = json.loads(response.text.strip())
        rel_s = float(data.get("rel_start_sec", 0.0))
        rel_e = float(data.get("rel_end_sec", dur))

        abs_start = round(slice_start + rel_s, 3)
        abs_end = round(slice_start + rel_e, 3)

        result = {
            "abs_start_sec": abs_start,
            "abs_end_sec": abs_end,
            "duration": round(abs_end - abs_start, 3),
            "peak_aura_sec": round(slice_start + float(data.get("peak_aura_frame_sec", rel_s)), 3),
            "description": data.get("scene_description", "")
        }

        print(f"\n[SNIPER LOCK] Exact silent scene pinned at: {abs_start:.2f}s -> {abs_end:.2f}s!")
        print(f"  Description: {result['description']}")
        return result

if __name__ == "__main__":
    sniper = SandwichSniper()
    with open("thousand_sunny/cache/onepiece_1015_dialogues.json", "r", encoding="utf-8") as f:
        dialogues = json.load(f)

    # Test on Episode 1015 "The Cold Walk"
    video_path = Path("input/onepiece_1015.mp4")
    pre_line = "Say it to our faces"
    post_line = "Can you carry the weight for me"
    v_prompt = "Find the exact timestamps where Luffy, wearing a black coat and straw hat, walks directly between Kaido and Big Mom in slow motion without looking at them."

    res = sniper.locate_silent_scene(video_path, dialogues, pre_line, post_line, v_prompt)
    print("Sniper Result:", json.dumps(res, indent=2))

