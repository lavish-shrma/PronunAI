"""
Pronunciation Assessment — Local faster-whisper (confidence-based scoring).

Fully local pipeline, zero external API calls:
  1. faster-whisper (CTranslate2) transcribes audio with word-level timestamps.
  2. Word-level probability scores from Whisper serve as pronunciation
     confidence proxies. Low probability → likely mispronunciation or
     unclear segment.
  3. For reference-text mode, simple sequence alignment (difflib) compares
     the transcript against the expected text to flag omissions and
     insertions.

HONEST CAVEAT: This scoring approach is a confidence proxy, NOT a
purpose-built pronunciation grader. Whisper's word probability reflects
the model's transcription certainty — low confidence can stem from
background noise, unusual accents, or actual mispronunciation. It
cannot distinguish between these causes. A dedicated pronunciation
assessment engine (e.g., Azure Speech's phoneme-level grading) would
be more linguistically grounded, but this approach eliminates all
dependency on paid third-party services.
"""

import difflib
import logging
import re
import threading

# pyrefly: ignore [missing-import]
from faster_whisper import WhisperModel

from app.config import WHISPER_MODEL_SIZE

logger = logging.getLogger(__name__)

# ── Eager model loader (loads on module import / server startup) ──────
logger.info(
    "Loading faster-whisper '%s' model (eager load on startup, CPU/int8)...",
    WHISPER_MODEL_SIZE,
)
model = WhisperModel(
    WHISPER_MODEL_SIZE,
    device="cpu",
    compute_type="int8",
)
logger.info("faster-whisper model loaded successfully.")

def get_model():
    """Return the eagerly loaded model."""
    return model

class AssessmentError(Exception):
    """Raised when the assessment pipeline fails."""

    def __init__(self, message: str, error_code: str = "ASSESSMENT_ERROR"):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


def _normalize_text(text: str) -> list[str]:
    """Lowercase, strip punctuation, split into words."""
    text = text.lower()
    text = re.sub(r"[^\w\s']", "", text)  # Keep apostrophes for contractions
    return text.split()


def _align_with_reference(transcript_words: list[str], reference_words: list[str]) -> list[dict]:
    """
    Align transcript against reference text using SequenceMatcher.

    Returns a list of alignment entries with source type and indices.
    """
    def _strip_punct(w):
        """Strip punctuation and lowercase for comparison only."""
        return re.sub(r"[^\w']", "", w.lower())

    matcher = difflib.SequenceMatcher(
        None,
        [_strip_punct(w) for w in transcript_words],
        [_strip_punct(w) for w in reference_words],
    )

    alignment = []

    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                alignment.append({
                    "word": transcript_words[i],
                    "source": "match",
                    "ref_word": reference_words[j],
                    "transcript_idx": i,
                })
        elif op == "replace":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                alignment.append({
                    "word": transcript_words[i],
                    "source": "mismatch",
                    "ref_word": reference_words[j],
                    "transcript_idx": i,
                })
            if (i2 - i1) > (j2 - j1):
                for i in range(i1 + (j2 - j1), i2):
                    alignment.append({
                        "word": transcript_words[i],
                        "source": "insertion",
                        "ref_word": None,
                        "transcript_idx": i,
                    })
            elif (j2 - j1) > (i2 - i1):
                for j in range(j1 + (i2 - i1), j2):
                    alignment.append({
                        "word": reference_words[j],
                        "source": "omission",
                        "ref_word": reference_words[j],
                        "transcript_idx": None,
                    })
        elif op == "insert":
            for j in range(j1, j2):
                alignment.append({
                    "word": reference_words[j],
                    "source": "omission",
                    "ref_word": reference_words[j],
                    "transcript_idx": None,
                })
        elif op == "delete":
            for i in range(i1, i2):
                alignment.append({
                    "word": transcript_words[i],
                    "source": "insertion",
                    "ref_word": None,
                    "transcript_idx": i,
                })

    return alignment


def _confidence_to_accuracy(probability: float) -> float:
    """
    Map Whisper's word probability (0.0–1.0) to a 0–100 accuracy score.

    Whisper probabilities tend to cluster high (0.8–1.0) for clear speech.
    This mapping spreads the range for useful differentiation:
      - prob >= 0.9  → 85–100 (good)
      - prob 0.7–0.9 → 60–85  (acceptable)
      - prob 0.5–0.7 → 40–60  (poor)
      - prob < 0.5   → 0–40   (very poor)
    """
    if probability >= 0.9:
        return 85 + (probability - 0.9) * 150  # 85–100
    elif probability >= 0.7:
        return 60 + (probability - 0.7) * 125  # 60–85
    elif probability >= 0.5:
        return 40 + (probability - 0.5) * 100  # 40–60
    else:
        return max(0, probability * 80)  # 0–40


def _classify_word(error_type: str | None, accuracy_score: float) -> str:
    """Map error_type + accuracy_score to a frontend highlight category."""
    if error_type == "omission":
        return "omission"
    if error_type == "insertion":
        return "insertion"
    if error_type == "mispronunciation":
        return "mispronunciation"
    if error_type == "unclear":
        return "unclear"
    if accuracy_score >= 80:
        return "good"
    if accuracy_score >= 60:
        return "acceptable"
    return "poor"


def _compute_fluency_score(words_data: list[dict], audio_duration: float) -> float:
    """
    Estimate fluency from word timing patterns.

    Factors:
      - Speaking rate (words per minute)
      - Gaps between words (hesitations)
    """
    if not words_data or audio_duration <= 0:
        return 50.0

    wpm = (len(words_data) / audio_duration) * 60
    wpm_score = 100.0
    if wpm < 80:
        wpm_score = max(30, wpm / 80 * 70)
    elif wpm > 200:
        wpm_score = max(50, 100 - (wpm - 200) / 2)

    gaps = []
    for i in range(1, len(words_data)):
        gap = words_data[i]["start"] - words_data[i - 1]["end"]
        gaps.append(gap)

    gap_score = 100.0
    if gaps:
        long_gaps = sum(1 for g in gaps if g > 0.5)
        gap_ratio = long_gaps / len(gaps)
        gap_score = max(30, 100 - gap_ratio * 100)

    return round(min(100, (wpm_score * 0.5 + gap_score * 0.5)), 1)


def assess_pronunciation(audio_file_path: str, reference_text: str = "") -> dict:
    """
    Run fully local pronunciation assessment using faster-whisper.

    Step 1: faster-whisper transcription with word-level timestamps + probabilities.
    Step 2: Confidence-based scoring (probability → accuracy score).
    Step 3: Optional reference text alignment for omission/insertion detection.

    Returns:
    {
        "mode": "free-form" | "reference",
        "overall_scores": { ... },
        "transcript": str,
        "words": [ ... ]
    }
    """
    model = get_model()
    mode = "reference" if reference_text.strip() else "free-form"

    logger.info("Transcribing with faster-whisper (%s model, CPU/int8)...", WHISPER_MODEL_SIZE)
    try:
        segments_gen, info = model.transcribe(
            audio_file_path,
            language="en",
            word_timestamps=True,
        )
        # Consume the generator into a list (faster-whisper uses lazy generators)
        segments = list(segments_gen)
    except Exception as e:
        logger.exception("faster-whisper transcription failed")
        raise AssessmentError(
            message=f"Transcription failed: {str(e)}",
            error_code="TRANSCRIPTION_ERROR",
        )

    transcript_parts = []
    whisper_words = []
    for segment in segments:
        transcript_parts.append(segment.text.strip())
        if segment.words:
            for w in segment.words:
                whisper_words.append({
                    "word": w.word.strip(),
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                    "probability": round(w.probability, 4),
                })

    transcript = " ".join(transcript_parts).strip()

    if not transcript:
        raise AssessmentError(
            "No speech detected in the audio. Please upload a clear recording of English speech.",
            error_code="NO_SPEECH_DETECTED",
        )

    logger.info("faster-whisper returned %d words, duration=%.1fs", len(whisper_words), info.duration)

    audio_duration = info.duration

    if mode == "reference":
        transcript_word_list = [w["word"] for w in whisper_words]
        reference_word_list = _normalize_text(reference_text)

        alignment = _align_with_reference(transcript_word_list, reference_word_list)

        words_output = []
        for entry in alignment:
            if entry["source"] == "omission":
                words_output.append({
                    "word": entry["word"],
                    "accuracy_score": 0,
                    "error_type": "omission",
                    "highlight": "omission",
                })
            elif entry["source"] == "insertion":
                idx = entry["transcript_idx"]
                prob = whisper_words[idx]["probability"] if idx is not None and idx < len(whisper_words) else 0.5
                accuracy = round(_confidence_to_accuracy(prob), 1)
                words_output.append({
                    "word": entry["word"],
                    "accuracy_score": accuracy,
                    "error_type": "insertion",
                    "highlight": "insertion",
                })
            elif entry["source"] == "mismatch":
                idx = entry["transcript_idx"]
                prob = whisper_words[idx]["probability"] if idx is not None and idx < len(whisper_words) else 0.5
                accuracy = round(min(_confidence_to_accuracy(prob), 55), 1)
                words_output.append({
                    "word": entry["word"],
                    "accuracy_score": accuracy,
                    "error_type": "mispronunciation",
                    "highlight": "mispronunciation",
                    "expected": entry["ref_word"],
                })
            else:  # match
                idx = entry["transcript_idx"]
                prob = whisper_words[idx]["probability"] if idx is not None and idx < len(whisper_words) else 0.9
                accuracy = round(_confidence_to_accuracy(prob), 1)
                error_type = None
                if accuracy < 60:
                    error_type = "unclear"
                words_output.append({
                    "word": entry["word"],
                    "accuracy_score": accuracy,
                    "error_type": error_type,
                    "highlight": _classify_word(error_type, accuracy),
                })

        ref_count = len(reference_word_list)
        omissions = sum(1 for w in words_output if w["error_type"] == "omission")
        completeness = round(((ref_count - omissions) / ref_count * 100) if ref_count > 0 else 100, 1)

    else:
        # Free-form: score purely from confidence
        words_output = []
        for w in whisper_words:
            accuracy = round(_confidence_to_accuracy(w["probability"]), 1)
            error_type = None
            if accuracy < 60:
                error_type = "unclear"
            words_output.append({
                "word": w["word"],
                "accuracy_score": accuracy,
                "error_type": error_type,
                "highlight": _classify_word(error_type, accuracy),
            })
        completeness = None

    scored_words = [w for w in words_output if w.get("error_type") != "omission"]
    accuracy_scores = [w["accuracy_score"] for w in scored_words] if scored_words else [50]

    avg_accuracy = round(sum(accuracy_scores) / len(accuracy_scores), 1)
    fluency = _compute_fluency_score(whisper_words, audio_duration)
    pronunciation = round(avg_accuracy * 0.6 + fluency * 0.4, 1)

    overall_scores = {
        "pronunciation_score": pronunciation,
        "accuracy_score": avg_accuracy,
        "fluency_score": fluency,
        "completeness_score": completeness,
    }

    return {
        "mode": mode,
        "overall_scores": overall_scores,
        "transcript": transcript,
        "words": words_output,
    }
