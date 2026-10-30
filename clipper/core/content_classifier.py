"""
Content Classifier — Detects video content type to apply formatting rules:
- 'podcast': Spoken dialogue, multi-speaker interview -> uses Face Tracking Engine (dynamic 9:16 cuts).
- 'livestream': Fast-paced stream, gaming, IRL streamer -> uses pure 9:16 vertical crop (1080x1920 full screen, zero black bars).
- 'anime': Animation, fight scene, episode -> uses pure 9:16 vertical crop (1080x1920 full screen, zero black bars).
"""

import os
import re


def detect_content_type(title: str = "", url: str = "", override: str = None) -> str:
    """
    Classifies content into 'podcast', 'livestream', or 'anime'.
    Respects explicit manual override or CONTENT_TYPE env variable.
    """
    if override and override.lower().strip() in ["podcast", "livestream", "anime"]:
        return override.lower().strip()

    env_type = os.getenv("CONTENT_TYPE", "").lower().strip()
    if env_type in ["podcast", "livestream", "anime"]:
        return env_type

    text = f"{title} {url}".lower()

    # 1. Anime Detection
    anime_terms = [
        "anime", "amv", "animation", "episode", "season", "naruto", "one piece",
        "jujutsu kaisen", "bleach", "dragon ball", "attack on titan", "demon slayer",
        "solo leveling", "hunter x hunter", "my hero academia", "chainsaw man",
        "op ", "ed ", "fight scene", "sub", "dub"
    ]
    if any(re.search(rf"\b{re.escape(term)}\b", text) for term in anime_terms):
        return "anime"

    # 2. Podcast Detection
    podcast_terms = [
        "podcast", "interview", "conversation with", "speaks with", "talk show",
        "lex fridman", "joe rogan", "huberman", "all-in", "diary of a ceo",
        "founder talk", "fireside chat", "q&a with", "dialogue"
    ]
    if any(term in text for term in podcast_terms):
        return "podcast"

    # 3. Livestream Detection (or default for streamers / live URLs)
    livestream_terms = [
        "live", "stream", "streamer", "twitch", "ishowspeed", "kai cenat",
        "speed", "adin ross", "playthrough", "gameplay", "irl stream", "vlog"
    ]
    if "/live" in text or any(term in text for term in livestream_terms):
        return "livestream"

    # Default fallback: livestream
    return "livestream"

