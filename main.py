import os
import ast
import operator
import re
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
import secrets
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).parent
DEFAULT_MODEL = "Mangal Core 0.1"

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
    return {
        "ok": True,
        "app": "Mangal AI",
        "version": app.version,
        "inference": "connected",
        "model": DEFAULT_MODEL,
        "note": "Built-in deterministic core is active. A trained language model is not included yet."
    }


@app.get("/api/models")
async def models():
    return {"models": [DEFAULT_MODEL], "default": DEFAULT_MODEL}


_ALLOWED_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}


def safe_calculate(expression: str):
    tree = ast.parse(expression, mode="eval")

    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 8:
                raise ValueError("Exponent is too large.")
            result = _ALLOWED_BINOPS[type(node.op)](left, right)
            if abs(result) > 10**15:
                raise ValueError("Result is too large.")
            return result
        raise ValueError("Unsupported expression.")
    return visit(tree)


def built_in_reply(message: str) -> str:
    text = message.strip()
    lower = text.casefold()
    if re.fullmatch(r"[0-9\\s()+*/.%^-]+", text):
        try:
            expr = text.replace("^", "**")
            return f"Sonuç: {safe_calculate(expr)}"
        except Exception:
            pass
    math_match = re.search(r"(?:kaç eder|hesapla|sonuç)[: ]*(.*)", lower)
    if math_match and re.fullmatch(r"[0-9\\s()+*/.%^-]+", math_match.group(1).strip()):
        try:
            return f"Sonuç: {safe_calculate(math_match.group(1).replace('^', '**'))}"
        except Exception:
            return "Bu işlemi güvenli hesaplayıcıyla çözemiyorum."
    if any(word in lower for word in ("merhaba", "selam", "sa")):
        return "Merhaba! Ben Mangal AI'nin ilk yerel çekirdeğiyim. Şu anda temel hesaplama ve basit komutları çalıştırabiliyorum."
    if any(q in lower for q in ("kimsin", "kendini tanıt", "ne yapabilirsin")):
        return ("Ben Mangal AI. Bu sürümde harici model veya API kullanmıyorum. "
                "Şimdilik güvenli matematik hesaplama ve temel yanıtlar sunan küçük bir çekirdeğim; "
                "henüz büyük bir dil modeli değilim.")
    if lower in ("yardım", "/help", "help"):
        return "Şimdilik desteklenenler: temel matematik işlemleri (+, -, *, /, üs, parantez), selamlama ve sistem hakkında bilgi. Daha gelişmiş dil modeli henüz geliştirilmedi."
    return ("Bu isteği henüz anlayacak eğitilmiş bir dil modelim yok. Mangal Core şu anda yalnızca temel "
            "hesaplama ve birkaç basit komutu destekliyor. Bunu ChatGPT düzeyinde bir model gibi göstermeyeceğim.")


@app.post("/api/chat")
async def chat(body: ChatRequest):
    prompt = body.message.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    return {"answer": built_in_reply(prompt), "model": DEFAULT_MODEL}


@app.get("/api/image/status")
async def image_status():
    return {
        "available": False,
        "message": "Image generation module is reserved for a local Stable Diffusion / ComfyUI backend. No image model is bundled in this web service."
    }
