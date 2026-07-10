# PronunAI — English Speech Assessment

PronunAI is a full-stack web application that provides instant, AI-powered pronunciation feedback on spoken English. 

It runs completely locally using `faster-whisper` (CTranslate2), avoiding any paid third-party API dependencies (like OpenAI or Azure) while delivering fast, word-level pronunciation scoring, accuracy tracking, and fluency metrics.

## Features
- **Zero-Cost Local AI:** Powered by `faster-whisper` for fast inference on CPUs.
- **Pronunciation Scoring:** Calculates Overall Pronunciation, Accuracy, and Fluency based on word-level confidence probabilities.
- **Reference-Text Mode:** Employs precise sequence alignment to flag exact insertions and omissions when reading from a script.
- **Word-Level Highlighting:** Color-coded transcript providing visual feedback on good, acceptable, unclear, and mispronounced words.
- **Client-Side Validation:** Uses the Web Audio API to enforce the 30–45 second recording limits before using any network bandwidth.
- **DPDP Act Compliant:** Enforces explicit user consent and guarantees zero data retention by aggressively cleaning up audio files post-processing.

## Tech Stack
- **Frontend:** React, Vite, CSS (Glassmorphism design)
- **Backend:** FastAPI, Python, pydub, ffmpeg
- **AI Engine:** faster-whisper (Base model, INT8 quantization)
- **Deployment:** Multi-stage Dockerfile (Railway ready)

## How to Run Locally

### Prerequisites
- Node.js (v18+)
- Python (3.10+)
- `ffmpeg` installed and available in your system PATH

### 1. Start the Frontend
```bash
cd frontend
npm install
npm run dev
```

### 2. Start the Backend
Open a new terminal in the project root:
```bash
cd backend
python -m venv venv
# Windows: .\venv\Scripts\activate
# Mac/Linux: source venv/bin/activate

pip install -r requirements.txt
python -m uvicorn main:app --reload --port 8000
```

The app will be available at `http://localhost:5173`.

## Architecture Details
For a deep dive into the system design, model trade-offs (and why we moved away from Azure/OpenAI APIs), and the honest caveats of confidence-based pronunciation scoring, please see the [architecture.md](architecture.md) document.
