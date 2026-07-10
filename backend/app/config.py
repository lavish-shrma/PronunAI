"""
Configuration — environment variables and constants.

Loads .env file via python-dotenv before reading os.getenv.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

_env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_env_path)

# Whisper model size — "base" for speed on laptops without GPU
# Options: "tiny", "base", "small", "medium", "large"
WHISPER_MODEL_SIZE: str = os.getenv("WHISPER_MODEL_SIZE", "base")

AUDIO_MIN_DURATION_SEC: float = 30.0
AUDIO_MAX_DURATION_SEC: float = 45.0
AUDIO_MAX_FILE_SIZE_MB: int = 10
AUDIO_MAX_FILE_SIZE_BYTES: int = AUDIO_MAX_FILE_SIZE_MB * 1024 * 1024

ALLOWED_AUDIO_TYPES: dict[str, str] = {
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/wave": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/m4a": ".m4a",
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/flac": ".flac",
}
