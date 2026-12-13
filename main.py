import os
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).parent
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
app = FastAPI(title="Mangal AI")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    history: list[Message] = Field(default_factory=list)


@app.get("/")
async def home():
    return FileResponse(
        ROOT / "static" / "index.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )


@app.get("/api/health")
async def health():
    return {
        "ok": True,
        "provider": "Google Gemini",
        "model": MODEL,
        "api_key_configured": bool(os.getenv("GEMINI_API_KEY")),
    }


@app.post("/api/chat")
async def chat(body: ChatRequest):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise HTTPException(
            status_code=503,
            detail="Gemini API anahtarı Render ortam değişkenlerinde bulunamadı.",
        )

    contents = []
    for item in body.history[-20:]:
        contents.append({
            "role": "model" if item.role == "assistant" else "user",
            "parts": [{"text": item.content}],
        })
    contents.append({"role": "user", "parts": [{"text": body.message}]})

    payload = {
        "systemInstruction": {
            "parts": [{
                "text": (
                    "Sen Mangal AI'sin. Kullanıcıyla doğal, açık ve yardımcı bir dille Türkçe konuş. "
                    "Soruyu doğrudan cevapla. Bilmediğin şeyi uydurma. Kullanıcı başka dil isterse o dili kullan."
                )
            }]
        },
        "contents": contents,
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 4096},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=15.0)) as client:
            response = await client.post(
                url,
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json=payload,
            )
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Gemini yanıt vermek için çok uzun süre bekledi. Tekrar dene.")
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Gemini bağlantı hatası: {type(exc).__name__}.")

    if response.is_error:
        try:
            message = response.json().get("error", {}).get("message", "Google Gemini isteği reddetti.")
        except Exception:
            message = "Google Gemini isteği reddetti."
        status = 503 if response.status_code in (429, 500, 503) else 502
        raise HTTPException(status_code=status, detail=f"Gemini API ({response.status_code}): {message[:500]}")

    try:
        data = response.json()
        answer = "".join(part.get("text", "") for part in data["candidates"][0]["content"]["parts"])
        if not answer.strip():
            raise ValueError("empty")
    except (KeyError, IndexError, TypeError, ValueError):
        raise HTTPException(status_code=502, detail="Gemini boş veya okunamayan bir yanıt döndürdü.")

    return {"answer": answer, "model": MODEL, "provider": "Gemini"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
