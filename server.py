"""Mangal AI search homepage served by FastAPI."""
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse

app = FastAPI(title="Mangal AI Search", version="1.0.0")

@app.get("/")
def homepage():
    return FileResponse(Path(__file__).resolve().parent / "index.html", media_type="text/html")

@app.get("/health")
def health():
    return {"ok": True, "model_loaded": False, "message": "Google tarzı arama ana sayfası aktif."}

@app.post("/chat")
def chat():
    return {"reply": "Mangal AI artık arama ana sayfası olarak çalışıyor. Arama yapmak için ana sayfayı kullan.", "model_loaded": False}
