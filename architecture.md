# Livo AI Assessment — System Architecture

## Overview
This document outlines the architecture for the pronunciation assessment web application. The application allows users to upload a short English audio recording (30-45s) and receive pronunciation scores with word-level mistake highlighting.

## Core Components

### 1. Frontend (React + Vite)
- **Framework**: React, built with Vite for fast HMR and optimized production bundles.
- **Styling**: Vanilla CSS with modern, dark-mode glassmorphism design (no external CSS frameworks).
- **Functionality**:
  - File upload with immediate client-side validation using the Web Audio API to enforce the 30-45s duration limit *before* network transmission.
  - Explicit consent gate requiring users to check a box before submission.
  - Visualization of the JSON response, featuring score cards and a color-coded transcript (Good, Acceptable, Unclear, Mispronunciation).
  - Hover tooltips indicating the expected word when a mispronunciation is detected in reference mode.

### 2. Backend (FastAPI)
- **Framework**: FastAPI (Python).
- **Responsibilities**:
  - Validates audio size, duration, and format (wav, mp3, m4a, webm, flac).
  - Enforces user consent per the DPDP Act.
  - Handles transcription and pronunciation scoring.
  - Serves the static frontend SPA bundle in production.
- **Audio Processing**: `pydub` and `ffmpeg` handle format validation, duration checking, and conversion to WAV format for the STT engine.

### 3. Speech-to-Text & Pronunciation Engine
- **Engine**: `faster-whisper` (CTranslate2 based Whisper model).
- **Model Size**: Base model (optimized for CPU inference using INT8 quantization).
- **Execution Mode**: Fully local. Zero external API calls.

## Deployment & Hosting
- **Strategy**: Unified Docker deployment. The frontend is built in a Node.js stage, and the static files are copied to the Python backend stage. FastAPI serves both the API endpoints and the static frontend assets.
- **Platform**: Railway.app via GitHub integration.
- **Cold-Start Mitigation**: The `faster-whisper` model is eagerly downloaded into the Docker image at build-time. Furthermore, the model is loaded into memory at the module level when the server boots, ensuring the first incoming HTTP request does not suffer a 15+ second model initialization delay.

## DPDP Act Compliance
To align with the Digital Personal Data Protection (DPDP) Act:
1. **Explicit Consent**: The frontend requires the user to actively check a consent box. The backend verifies this boolean flag before processing any audio.
2. **Data Minimization & Retention**: Audio is temporarily saved to disk for processing and is guaranteed to be deleted immediately in a `finally` block, regardless of whether the assessment succeeds or fails. No data is stored persistently in databases or cloud storage.
3. **No Third-Party Sharing**: The STT engine runs 100% locally on the host container. User audio is never sent to OpenAI, Azure, or any third-party APIs.

## Architecture Trade-offs & Model Choice

During development, the choice of the speech-to-text (STT) and pronunciation scoring engine evolved significantly to balance cost, complexity, and performance:

1. **Attempt 1: Azure Speech SDK**
   - **Original Plan**: Use Azure's native pronunciation assessment feature, which provides highly accurate, linguistically grounded phoneme-level grading.
   - **Why Dropped**: Requires a paid subscription, Azure credentials, and billing verification. This violated the zero-cost constraint.

2. **Attempt 2: OpenAI Whisper API + GPT-4o**
   - **Alternative Plan**: Use Whisper API for transcription and word timestamps, followed by a GPT-4o LLM call to evaluate pronunciation based on transcript gaps and mismatches.
   - **Why Dropped**: Requires a paid OpenAI API key, which still violated the zero-cost constraint.

3. **Attempt 3: Local `openai-whisper`**
   - **Local Plan**: Run Whisper completely locally and use its internal word-level probability scores as a confidence proxy for pronunciation.
   - **Why Dropped**: The official `openai-whisper` package had broken dependencies (`pkg_resources` missing in newer `setuptools`), and its PyTorch backend is memory-heavy and slow on CPUs.

4. **Final Decision: Local `faster-whisper`**
   - **Final Stack**: We adopted `faster-whisper`, a reimplementation of Whisper using CTranslate2.
   - **Benefits**:
     - **Clean Install**: Avoids the broken dependency chain of `openai-whisper`.
     - **Performance**: Up to 4x faster on CPU, making it feasible for a laptop without a GPU.
     - **Zero Cost**: Runs entirely locally with no external APIs, subscriptions, or credit cards required.

### Scoring Method
We use Whisper's internal word-level probabilities as a proxy for pronunciation accuracy. Low confidence flags a likely mispronunciation or unclear segment. For reference-text mode, we use `difflib` sequence alignment (stripping all punctuation) to detect omissions and insertions against the expected text.

### Honest Caveat on Scoring Reliability
The current scoring system is a confidence proxy, not a purpose-built pronunciation grader. Whisper's probability reflects its transcription certainty. Low confidence could mean actual mispronunciation, but it could also stem from background noise, unusual accents, or segment boundaries.
For example, we observed false positives where short function words (e.g., "The", "a") or words at sentence boundaries receive low confidence scores despite being spoken correctly. A real-world deployment would require extensive testing against human speech (not TTS) and potentially a dedicated phoneme-level grader (like Azure) before trusting these scores for actual language learners.
