import os
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
import secrets
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).parent
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")

app = FastAPI(title="Mangal AI", version="0.1.0", description="Personal, modular AI workspace")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

# Single-user protection. Set MANGAL_ACCESS_PASSWORD in the hosting dashboard.
ACCESS_PASSWORD = os.getenv("MANGAL_ACCESS_PASSWORD", "")

@app.middleware("http")
async def single_user_gate(request: Request, call_next):
    if request.url.path == "/api/health":
        return await call_next(request)
    if not ACCESS_PASSWORD:
        return JSONResponse(
            status_code=503,
            content={"detail": "Mangal AI is locked until its owner sets MANGAL_ACCESS_PASSWORD in the hosting environment."}
        )
    auth = request.headers.get("authorization", "")
    scheme = ""
    try:
        scheme, token = auth.split(" ", 1)
        import base64
        decoded = base64.b64decode(token).decode("utf-8")
        username, password = decoded.split(":", 1)
    except Exception:
        username, password = "", ""
    if scheme.lower() != "basic" or username != "owner" or not secrets.compare_digest(password, ACCESS_PASSWORD):
        return JSONResponse(
            status_code=401,
            content={"detail": "Owner login required."},
            headers={"WWW-Authenticate": 'Basic realm="Mangal AI"'}
        )
    return await call_next(request)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    model: Optional[str] = None
    history: list[dict] = Field(default_factory=list)


@app.get("/")
async def home():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/health")
async def health():
    ollama_ok = False
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            response = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            ollama_ok = response.is_success
    except Exception:
        pass
    return {
        "ok": True,
        "app": "Mangal AI",
        "version": app.version,
        "inference": "connected" if ollama_ok else "not_connected",
        "model": DEFAULT_MODEL,
        "note": "The web app is running. Connect an Ollama server to enable model responses."
    }


@app.get("/api/models")
async def models():
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            response.raise_for_status()
            data = response.json()
        return {"models": [m.get("name") for m in data.get("models", [])], "default": DEFAULT_MODEL}
    except Exception:
        return {"models": [], "default": DEFAULT_MODEL, "error": "Ollama server is not reachable."}


@app.post("/api/chat")
async def chat(body: ChatRequest):
    prompt = body.message.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    messages = [{"role": "system", "content": (
        "You are Mangal AI, a helpful, honest, careful assistant. "
        "Answer in the user's language. Never claim to have performed actions you did not perform. "
        "If uncertain, say so. Explain clearly and distinguish facts from guesses."
    )}]
    for item in body.history[-16:]:
        role = item.get("role")
        content = item.get("content")
        if role in ("user", "assistant") and isinstance(content, str):
            messages.append({"role": role, "content": content[:12000]})
    messages.append({"role": "user", "content": prompt})
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json={"model": body.model or DEFAULT_MODEL, "messages": messages, "stream": False},
            )
            response.raise_for_status()
            data = response.json()
        answer = data.get("message", {}).get("content", "").strip()
        if not answer:
            raise HTTPException(status_code=502, detail="The model returned an empty response.")
        return {"answer": answer, "model": body.model or DEFAULT_MODEL}
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="AI model is not connected. The Mangal AI website is running, but no Ollama inference server is reachable. Configure OLLAMA_BASE_URL to an Ollama server."
        )
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="The model took too long to respond.")
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Ollama error: {exc.response.text[:500]}")


@app.get("/api/image/status")
async def image_status():
    return {
        "available": False,
        "message": "Image generation module is reserved for a local Stable Diffusion / ComfyUI backend. No image model is bundled in this web service."
    }
