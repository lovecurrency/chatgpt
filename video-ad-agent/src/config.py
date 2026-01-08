"""
Configuration management for the Video Ad Generator.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class Config:
    """Application configuration."""

    # API Keys
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY", "")
    ELEVENLABS_API_KEY: str = os.getenv("ELEVENLABS_API_KEY", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

    # Paths
    BASE_DIR: Path = Path(__file__).parent.parent
    OUTPUT_DIR: Path = BASE_DIR / "outputs"
    TEMP_DIR: Path = BASE_DIR / "temp"

    # Video Generation (Veo 2)
    VEO_API_ENDPOINT: str = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "veo-2.0-generate-001:predictLongRunning"
    )
    VEO_CLIP_DURATION: int = 8  # seconds per clip
    VEO_RATE_LIMIT_DELAY: float = 20.0  # seconds between requests

    # TTS (ElevenLabs)
    ELEVENLABS_API_URL: str = "https://api.elevenlabs.io/v1/text-to-speech"
    DEFAULT_VOICE_ID: str = "nPczCjzI2devNBz1zQrb"  # Alexandra
    TTS_SETTINGS: dict = {
        "stability": 0.35,
        "similarity_boost": 0.75,
        "style": 0.60,
    }

    # Video Settings
    DEFAULT_AD_DURATION: int = 30  # seconds
    DEFAULT_STYLE: str = "luxury"
    TRANSITION_DURATION: float = 0.3  # seconds

    # Audio Settings
    VOICE_VOLUME: float = 1.0
    MUSIC_VOLUME: float = 0.1
    TARGET_LOUDNESS: float = -14  # LUFS

    # Evaluation
    MIN_EVALUATION_SCORE: int = 7
    MAX_REVISIONS: int = 3

    @classmethod
    def ensure_dirs(cls) -> None:
        """Create output and temp directories if they don't exist."""
        cls.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        cls.TEMP_DIR.mkdir(parents=True, exist_ok=True)

    @classmethod
    def validate(cls) -> list[str]:
        """Validate required configuration. Returns list of missing keys."""
        missing = []
        if not cls.GOOGLE_API_KEY:
            missing.append("GOOGLE_API_KEY")
        if not cls.ELEVENLABS_API_KEY:
            missing.append("ELEVENLABS_API_KEY")
        return missing


# Create singleton instance
config = Config()
