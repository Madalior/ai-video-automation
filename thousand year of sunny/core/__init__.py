"""
thousand_sunny.core - Thousand Sunny Autonomous Directorial & Video Engineering Core.
"""

from thousand_sunny.core.rubiks_montage_engine import (
    RubiksMontageEngine,
    EditorialTile,
    HypeCutCandidate,
    EpisodeYieldDecision
)
from thousand_sunny.core.audio_director import (
    AudioDirector,
    AudioCandidateTrack,
    DropPlacementPlan
)
from thousand_sunny.core.unified_director import (
    UnifiedMultimodalDirector,
    UnifiedDirectorialPlan,
    DirectorialShot,
    DirectorialIntelligenceError
)
from thousand_sunny.core.boundary_sniper import BoundarySniper
from thousand_sunny.core.keyword_caption_detector import CaptionKeywordDetector
from thousand_sunny.core.caption_burner import CaptionBurner, TWO_SWORD_ACCENT_COLORS
from thousand_sunny.core.acoustic_dsp import AcousticDSP
from thousand_sunny.core.speech_engine import SpeechEngine
from thousand_sunny.core.shot_scanner import ShotScanner
from thousand_sunny.core.shot_ledger_builder import ShotLedgerBuilder
from thousand_sunny.core.music_mixer import MusicMixer
from thousand_sunny.core.speaker_detector import SpeakerDetector
from thousand_sunny.core.face_tracker import FaceTracker, OneEuroFilter
from thousand_sunny.core.split_screen import (
    SmartReframer,
    SplitScreenFormatter,
    PodcastFramingRenderer,
    WebcamSplitRenderer,
    build_scene_timeline,
    compute_square_crop_box,
    detect_webcam_corner,
)

__all__ = [
    "RubiksMontageEngine",
    "EditorialTile",
    "HypeCutCandidate",
    "EpisodeYieldDecision",
    "AudioDirector",
    "AudioCandidateTrack",
    "DropPlacementPlan",
    "UnifiedMultimodalDirector",
    "UnifiedDirectorialPlan",
    "DirectorialShot",
    "BoundarySniper",
    "CaptionKeywordDetector",
    "CaptionBurner",
    "TWO_SWORD_ACCENT_COLORS",
    "AcousticDSP",
    "SpeechEngine",
    "ShotScanner",
    "ShotLedgerBuilder",
    "MusicMixer",
    "SpeakerDetector",
    "FaceTracker",
    "OneEuroFilter",
    "SmartReframer",
    "SplitScreenFormatter",
    "PodcastFramingRenderer",
    "WebcamSplitRenderer",
    "build_scene_timeline",
    "compute_square_crop_box",
    "detect_webcam_corner",
]
