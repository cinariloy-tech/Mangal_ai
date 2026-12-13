import os
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).parent
DEFAULT_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
DEFAULT_BASE_URL = "https://router.huggingface.co/v1"
SYSTEM_PROMPT = (
    "Sen Mangal AI'sin. Türkçe konuşmayı tercih et; kullanıcı başka bir dil isterse o dile geç. "
    "Açık, doğal, saygılı ve yardımcı ol. Soruyu doğrudan yanıtla. "
    "Bilmediğin bilgileri uydurma; emin değilsen bunu açıkça söyle. "
    "Gerektiğinde adım adım açıklama yap, ancak gereksiz uzatma."
)

app = FastAPI(title="Mangal AI", version="1.0.0")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

RATE_LIMIT = 30
RATE_WINDOW_SECONDS = 60
_request_times: dict[str, deque[float]] = defaultdict(deque)


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    history: list[Message] = Field(default_factory=list, max_length=30)


def settings() -> tuple[str, str, str, str | None]:
    base_url = os.getenv("AI_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    model = os.getenv("AI_MODEL", DEFAULT_MODEL)
    provider = os.getenv("AI_PROVIDER", "Hugging Face Inference")
    api_key = os.getenv("HF_TOKEN") or os.getenv("AI_API_KEY")
    return base_url, model, provider, api_key


def check_rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    bucket = _request_times[ip]
    while bucket and now - bucket[0] > RATE_WINDOW_SECONDS:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Çok sık mesaj gönderildi. Biraz bekleyip tekrar dene.")
    bucket.append(now)


@app.get("/")
async def home():
    return FileResponse(
        ROOT / "static" / "index.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )


@app.get("/api/health")
async def health():
    base_url, model, provider, api_key = settings()
    is_local = "localhost" in base_url or "127.0.0.1" in base_url
    return {
        "ok": True,
        "provider": provider,
        "model": model,
        "configured": bool(api_key) or is_local,
        "language": "multilingual (Turkish supported)",
    }


@app.post("/api/chat")
async def chat(body: ChatRequest, request: Request):
    check_rate_limit(request)
    base_url, model, provider, api_key = settings()
    is_local = "localhost" in base_url or "127.0.0.1" in base_url
    if not api_key and not is_local:
        raise HTTPException(
            status_code=503,
            detail="Model bağlantısı henüz ayarlanmamış. Yönetici Hugging Face token'ını sunucu ortam değişkenlerine eklemeli.",
        )

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for item in body.history[-20:]:
        messages.append({"role": item.role, "content": item.content})
    messages.append({"role": "user", "content": body.message})

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 2048,
        "stream": False,
    }

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=20.0)) as client:
            response = await client.post(
                f"{base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Model yanıt vermek için çok uzun süre bekledi. Tekrar deneyebilirsin.")
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Model sunucusuna bağlanılamadı: {type(exc).__name__}.")

    if response.is_error:
        try:
            provider_message = response.json().get("error", {}).get("message", "Model isteği reddetti.")
        except (ValueError, AttributeError):
            provider_message = "Model isteği reddetti."
        status = response.status_code if response.status_code in (400, 401, 403, 404, 429) else 502
        raise HTTPException(
            status_code=status,
            detail=f"{provider} ({response.status_code}): {str(provider_message)[:350]}",
        )

    try:
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        if isinstance(content, list):
            answer = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict) and part.get("type") == "text"
            )
        else:
            answer = str(content or "")
        if not answer.strip():
            raise ValueError("empty response")
    except (KeyError, IndexError, TypeError, ValueError):
        raise HTTPException(status_code=502, detail="Model boş veya okunamayan bir yanıt döndürdü.")

    return {"answer": answer.strip(), "model": model, "provider": provider}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
