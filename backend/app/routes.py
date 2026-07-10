"""
API Routes — /api/assess endpoint.

Handles audio upload, validation, and pronunciation assessment via
local Whisper model (fully offline, zero external API calls).
"""

import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app.audio_utils import (
    AudioValidationError,
    cleanup_temp_file,
    get_extension_for_content_type,
    save_temp_audio,
    validate_audio_duration,
    validate_file_size,
)
from app.speech_assessment import AssessmentError, assess_pronunciation

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/assess")
async def assess_pronunciation_endpoint(
    audio: UploadFile = File(..., description="Audio file (30-45 seconds, English speech)"),
    reference_text: str = Form(default="", description="Optional reference text for comparison"),
    consent: bool = Form(..., description="User consent for audio processing (required)"),
):
    """
    Upload an audio file and receive pronunciation assessment.

    - **audio**: Audio file (wav, mp3, m4a, webm, ogg, flac). Must be 30-45 seconds.
    - **reference_text**: Optional text the speaker was reading. Enables completeness scoring.
    - **consent**: Must be true. Confirms user consents to audio processing per DPDP Act.
    """

    if not consent:
        raise HTTPException(
            status_code=400,
            detail={
                "error_code": "CONSENT_REQUIRED",
                "message": "You must consent to audio processing before uploading.",
            },
        )

    content_type = audio.content_type or "application/octet-stream"
    try:
        extension = get_extension_for_content_type(content_type)
    except AudioValidationError as e:
        raise HTTPException(
            status_code=415,
            detail={"error_code": e.error_code, "message": e.message},
        )

    file_bytes = await audio.read()
    try:
        validate_file_size(len(file_bytes))
    except AudioValidationError as e:
        raise HTTPException(
            status_code=413,
            detail={"error_code": e.error_code, "message": e.message},
        )

    temp_path = None
    try:
        temp_path = save_temp_audio(file_bytes, extension)
        duration = validate_audio_duration(temp_path)

        assessment = assess_pronunciation(
            audio_file_path=temp_path,
            reference_text=reference_text.strip(),
        )

        result = {
            "status": "success",
            "audio_metadata": {
                "filename": audio.filename,
                "content_type": content_type,
                "file_size_bytes": len(file_bytes),
                "duration_seconds": round(duration, 2),
            },
            **assessment,
        }

        return JSONResponse(content=result, status_code=200)

    except AudioValidationError as e:
        raise HTTPException(
            status_code=422,
            detail={"error_code": e.error_code, "message": e.message},
        )
    except AssessmentError as e:
        logger.error("Assessment error: %s (%s)", e.message, e.error_code)
        raise HTTPException(
            status_code=502,
            detail={"error_code": e.error_code, "message": e.message},
        )
    except Exception as e:
        logger.exception("Unexpected error during audio processing")
        raise HTTPException(
            status_code=500,
            detail={
                "error_code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred. Please try again.",
            },
        )
    finally:
        # Mandatory cleanup to enforce DPDP Act compliance (no storage)
        if temp_path:
            cleanup_temp_file(temp_path)
            logger.info("Temp audio file cleaned up: %s", temp_path)

