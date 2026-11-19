"""
Thousand Sunny - Autonomous Video Clipping & Editorial Directing Engine (2026).
"""

__version__ = "2.3.0"

def __getattr__(name: str):
    if name == "LuffyAnimeEngine":
        from thousand_sunny.luffy import LuffyAnimeEngine
        return LuffyAnimeEngine
    if name == "ZoroStreamEngine":
        from thousand_sunny.zoro import ZoroStreamEngine
        return ZoroStreamEngine
    if name == "SanjiPodcastEngine":
        from thousand_sunny.sanji import SanjiPodcastEngine
        return SanjiPodcastEngine
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = ["LuffyAnimeEngine", "ZoroStreamEngine", "SanjiPodcastEngine", "__version__"]
