"""
Audio validation utilities.

Handles server-side enforcement of:
- File size limit (10 MB)
- Audio duration (30–45 seconds)
- Supported file formats
"""

import os
import tempfile
from pathlib import Path

from pydub import AudioSegment
from pydub.exceptions import CouldntDecodeError

from app.config import (
    ALLOWED_AUDIO_TYPES,
    AUDIO_MAX_DURATION_SEC,
    AUDIO_MAX_FILE_SIZE_BYTES,
    AUDIO_MIN_DURATION_SEC,
)


class AudioValidationError(Exception):
    """Raised when audio fails validation."""

    def __init__(self, message: str, error_code: str):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


def get_extension_for_content_type(content_type: str) -> str:
    """
    Map a MIME content type to a file extension.
    Raises AudioValidationError if the type is not supported.
    """
    # Normalize: strip parameters like '; codecs=opus'
    base_type = content_type.split(";")[0].strip().lower()

    if base_type not in ALLOWED_AUDIO_TYPES:
        supported = ", ".join(sorted(set(ALLOWED_AUDIO_TYPES.values())))
        raise AudioValidationError(
            message=f"Unsupported audio format: '{base_type}'. Supported formats: {supported}",
            error_code="UNSUPPORTED_FORMAT",
        )
    return ALLOWED_AUDIO_TYPES[base_type]


def validate_file_size(file_size: int) -> None:
    """Reject files larger than the configured max size."""
    if file_size > AUDIO_MAX_FILE_SIZE_BYTES:
        max_mb = AUDIO_MAX_FILE_SIZE_BYTES / (1024 * 1024)
        actual_mb = file_size / (1024 * 1024)
        raise AudioValidationError(
            message=f"File too large: {actual_mb:.1f} MB. Maximum allowed: {max_mb:.0f} MB.",
            error_code="FILE_TOO_LARGE",
        )


def validate_audio_duration(file_path: str) -> float:
    """
    Read the audio file and validate its duration is within 30–45 seconds.

    Returns the duration in seconds if valid.
    Raises AudioValidationError if out of range or unreadable.
    """
    try:
        audio = AudioSegment.from_file(file_path)
    except CouldntDecodeError:
        raise AudioValidationError(
            message="Could not decode the audio file. Please upload a valid audio file.",
            error_code="DECODE_ERROR",
        )
    except Exception as e:
        raise AudioValidationError(
            message=f"Error reading audio file: {str(e)}",
            error_code="READ_ERROR",
        )

    duration_sec = len(audio) / 1000.0

    if duration_sec < AUDIO_MIN_DURATION_SEC:
        raise AudioValidationError(
            message=f"Audio too short: {duration_sec:.1f}s. Minimum duration is {AUDIO_MIN_DURATION_SEC:.0f} seconds.",
            error_code="TOO_SHORT",
        )

    if duration_sec > AUDIO_MAX_DURATION_SEC:
        raise AudioValidationError(
            message=f"Audio too long: {duration_sec:.1f}s. Maximum duration is {AUDIO_MAX_DURATION_SEC:.0f} seconds.",
            error_code="TOO_LONG",
        )

    return duration_sec


def save_temp_audio(file_bytes: bytes, extension: str) -> str:
    """
    Save uploaded audio bytes to a temporary file.
    Returns the path to the temp file. Caller is responsible for cleanup.
    """
    tmp = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=extension,
        prefix="pronunc_",
    )
    try:
        tmp.write(file_bytes)
        tmp.flush()
        return tmp.name
    finally:
        tmp.close()


def cleanup_temp_file(file_path: str) -> None:
    """Delete a temporary file if it exists. Silently ignores missing files."""
    try:
        if file_path and os.path.exists(file_path):
            os.unlink(file_path)
    except OSError:
        pass  # Best-effort cleanup


