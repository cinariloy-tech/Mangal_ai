"""Local inference API for a trained MangalLM checkpoint, with a web homepage."""
import os
from pathlib import Path
import torch
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from mangal.model import MangalLM
from mangal.tokenizer import ByteTokenizer

app = FastAPI(title="Mangal AI API", version="0.1.0")
origins = os.getenv("CORS_ORIGINS", "*").split(",")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
tokenizer = ByteTokenizer()
device = "cuda" if torch.cuda.is_available() else "cpu"
model = None
status_message = "Henüz eğitilmiş model dosyası bulunamadı."

@app.on_event("startup")
def load_model():
    global model, status_message
    path = Path(os.getenv("MANGAL_CHECKPOINT", "checkpoints/mangal-small.pt"))
    if not path.exists():
        status_message = "Model eğitilmemiş. Önce train.py çalıştırılmalı."
        return
    try:
        checkpoint = torch.load(path, map_location=device, weights_only=True)
        model = MangalLM().to(device)
        model.load_state_dict(checkpoint["model"])
        model.eval()
        status_message = "Eğitilmiş deneysel model hazır."
    except Exception as exc:
        model = None
        status_message = f"Model yüklenemedi: {type(exc).__name__}"

@app.get("/")
def homepage():
    return FileResponse(Path(__file__).resolve().parent / "index.html", media_type="text/html")

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    max_new_tokens: int = Field(default=120, ge=1, le=300)

@app.get("/health")
def health():
    return {"ok": True, "model_loaded": model is not None, "device": device, "message": status_message}

@app.post("/chat")
def chat(request: ChatRequest):
    if model is None:
        return {"reply": "Henüz eğitilmiş bir Mangal AI modeli bağlı değil. Önce veri hazırlayıp train.py ile modeli eğitmelisin.", "model_loaded": False}
    prompt = "Kullanıcı: " + request.message + "\\nMangal:"
    ids = torch.tensor([tokenizer.encode(prompt)], dtype=torch.long, device=device)
    with torch.no_grad():
        output = model.generate(ids, max_new_tokens=request.max_new_tokens)
    generated = tokenizer.decode(output[0].tolist()[len(ids[0]):])
    reply = generated.split("\\nKullanıcı:")[0].strip()
    return {"reply": reply or "Şu an cevap üretemedim. Daha sonra tekrar dene.", "model_loaded": True}
