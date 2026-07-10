# ── Stage 1: Build the React frontend ─────────────────────────────────
FROM node:20-slim AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --production=false
COPY frontend/ ./
RUN npm run build

# ── Stage 2: Python backend + serve static frontend ──────────────────
FROM python:3.12-slim
WORKDIR /app

# System dependencies: ffmpeg for audio format conversion
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg && \
    rm -rf /var/lib/apt/lists/*

# Python dependencies (install first for Docker layer caching)
COPY backend/requirements.txt ./backend/
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copy backend source
COPY backend/app/ ./backend/app/
COPY backend/main.py ./backend/

# Copy built frontend from Stage 1
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Pre-download the faster-whisper model at build time so first request is fast
RUN python -c "from faster_whisper import WhisperModel; WhisperModel('base', device='cpu', compute_type='int8')" && \
    echo "Model pre-downloaded successfully"

# Railway provides PORT env var; default to 8000
ENV PORT=8000
EXPOSE $PORT

# Run from the backend directory so Python imports resolve correctly
WORKDIR /app/backend
CMD uvicorn main:app --host 0.0.0.0 --port $PORT --workers 1
