"""
Pronunciation Assessment API — Application entry point.

Serves the FastAPI app with CORS and routes.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from app.routes import router

app = FastAPI(
    title="Pronunciation Assessment API",
    description="Upload English audio (30-45s) and receive pronunciation scoring with mistake highlighting.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")

@app.get("/health")
async def health_check():
    return {"status": "ok"}

frontend_dist = Path(__file__).parent.parent / "frontend" / "dist"

if (frontend_dist / "assets").exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")

@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API route not found")
    
    file_path = frontend_dist / full_path
    if file_path.is_file():
        return FileResponse(file_path)
    
    # Fallback to index.html for React SPA client-side routing
    index_path = frontend_dist / "index.html"
    if index_path.is_file():
        return FileResponse(index_path)
        
    return {"message": "Frontend build not found. Please run 'npm run build' in the frontend directory."}
