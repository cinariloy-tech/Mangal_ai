import ast
import json
import math
import operator
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).parent
app = FastAPI(title="Mangal AI", version="0.3.0", description="Gemini-powered AI workspace")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

from devcenter import router as devcenter_router, gemini as gemini_call
app.include_router(devcenter_router)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    history: list[dict[str, str]] = Field(default_factory=list)
    agent_mode: bool = False


class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=100000)


@app.get("/")
@app.head("/")
async def home():
    return FileResponse(ROOT / "static" / "index.html", headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0", "Pragma": "no-cache"})


@app.get("/api/health")
async def health():
    return {
        "ok": True,
        "app": "Mangal AI",
        "version": app.version,
        "core": "Mangal Core 0.4",
        "gemini_configured": bool(__import__("os").getenv("GEMINI_API_KEY")),
        "capabilities": ["safe_calculator", "unit_converter", "text_analysis", "json_formatter", "study_helper"],
        "language_model": "Gemini API",
        "chat_backend": "gemini_live",
        "image_model": "not_installed",
    }


_ALLOWED_BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
}


def safe_calculate(expression: str) -> float | int:
    tree = ast.parse(expression.replace("^", "**"), mode="eval")

    def visit(node: ast.AST) -> float | int:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 8 or abs(left) > 100000):
                raise ValueError("Üs veya taban çok büyük.")
            result = _ALLOWED_BINOPS[type(node.op)](left, right)
            if not math.isfinite(float(result)) or abs(result) > 10**15:
                raise ValueError("Sonuç sınırı aşıyor.")
            return result
        raise ValueError("Desteklenmeyen matematik ifadesi.")
    return visit(tree)


def calculator_reply(text: str) -> str | None:
    cleaned = text.strip()
    for prefix in ("hesapla", "kaç eder", "sonuç", "calculate"):
        if cleaned.casefold().startswith(prefix):
            cleaned = cleaned[len(prefix):].strip(" :?=")
            break
    if not re.fullmatch(r"[0-9\s()+*/.%^-]+", cleaned):
        return None
    try:
        value = safe_calculate(cleaned)
        return f"Sonuç: {value:g}" if isinstance(value, float) else f"Sonuç: {value}"
    except ZeroDivisionError:
        return "Sıfıra bölme yapılamaz."
    except Exception:
        return "Bu matematik ifadesini çözemiyorum. İşlemi kontrol edip tekrar dene."


def convert_units(text: str) -> str | None:
    match = re.search(r"(-?\d+(?:[.,]\d+)?)\s*(km|m|cm|mm|kg|g|mg|l|ml|saat|dakika|saniye)\s*(?:kaç|to|in)?\s*(km|m|cm|mm|kg|g|mg|l|ml|saat|dakika|saniye)", text.casefold())
    if not match:
        return None
    value = float(match.group(1).replace(",", "."))
    src, dst = match.group(2), match.group(3)
    groups = {
        "length": {"km": 1000, "m": 1, "cm": .01, "mm": .001},
        "mass": {"kg": 1000, "g": 1, "mg": .001},
        "volume": {"l": 1000, "ml": 1},
        "time": {"saat": 3600, "dakika": 60, "saniye": 1},
    }
    for units in groups.values():
        if src in units and dst in units:
            result = value * units[src] / units[dst]
            return f"{value:g} {src} = {result:g} {dst}"
    return "Bu iki birim birbirine dönüştürülemiyor."


def analyze_text(text: str) -> dict[str, Any]:
    words = re.findall(r"\b[\w'-]+\b", text, flags=re.UNICODE)
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    paragraphs = [p for p in re.split(r"\n\s*\n", text.strip()) if p]
    return {
        "characters": len(text),
        "characters_without_spaces": len(re.sub(r"\s", "", text)),
        "words": len(words),
        "sentences": len(sentences),
        "paragraphs": len(paragraphs),
        "reading_minutes": round(len(words) / 200, 1),
    }


def reply(message: str) -> str:
    text = message.strip()
    low = text.casefold()
    calc = calculator_reply(text)
    if calc:
        return calc
    conversion = convert_units(text)
    if conversion:
        return conversion
    if any(x in low for x in ("nasılsın", "nasilsin", "naber", "ne haber", "how are you")):
        return "İyiyim, teşekkür ederim! 😊 Sen nasılsın? Bugün ne yapmak istersin?"
    if any(x in low for x in ("iyi misin", "iyimis in", "keyfin nasıl", "keyfin nasil")):
        return "İyiyim, teşekkür ederim! Sana nasıl yardımcı olabilirim?"
    if any(x in low for x in ("merhaba", "selam", "iyi akşamlar", "günaydın")):
        return "Merhaba! Ben Mangal AI'nin API'siz çalışan ilk çekirdeğiyim. Şu anda hesaplama, birim dönüştürme ve bazı metin araçlarını kullanabiliyorum. Henüz genel amaçlı eğitilmiş bir dil modelim yok."
    if any(x in low for x in ("kimsin", "ne yapabilirsin", "yeteneklerin")):
        return ("Mangal Core 0.2 şu anda güvenli matematik hesaplama, uzunluk/kütle/hacim/zaman dönüştürme, "
                "metin istatistikleri ve JSON biçimlendirme araçlarını çalıştırır. Serbest sohbet, güncel bilgi "
                "ve görsel üretimi için gerekli modeller henüz eklenmedi.")
    if "yardım" in low or low in ("/help", "help"):
        return ("Kullanabileceğin örnekler:\n• 2^5 * 4\n• 7.5 km m\n• 250 g kg\n"
                "• 'metin analizi' sekmesinde metin istatistikleri\n• 'JSON aracı' sekmesinde JSON doğrulama.\n"
                "Bu çekirdek ChatGPT gibi serbest metin üreten bir model değildir.")
    return ("Bu mesajı anlamlandıracak eğitilmiş bir dil modeli henüz bu sunucuda bulunmuyor. "
            "Şu an yalnızca tanımlı yerel araçları çalıştırabiliyorum. Sana yanlış bilgi uydurmak yerine "
            "bu sınırı açıkça belirtiyorum. Gelişmiş sohbet için model mimarisi, eğitim verisi ve ciddi GPU "
            "hesaplama kaynağı gerekiyor; ücretli API veya Ollama kullanmadan bu kaynakları ayrıca kurmamız gerekir.")


@app.post("/api/chat")
async def chat(body: ChatRequest):
    history = []
    for item in body.history[-12:]:
        role = item.get("role", "user")
        content = item.get("content", "")
        if role in ("user", "assistant") and isinstance(content, str) and content and "Bu mesajı anlamlandıracak eğitilmiş bir dil modeli" not in content:
            history.append({"role": "model" if role == "assistant" else "user", "parts": [{"text": content[:6000]}]})
    prompt = (
        "Sen Mangal AI'sin. Türkçe konuş; yazılım geliştirme, dersler ve genel sorularda yardımcı ol. "
        "Bilmediğin bilgiyi uydurma. Kod istenirse çalışır, eksiksiz ve güvenli örnekler üret. "
        "Kullanıcıya açık ve anlaşılır cevap ver.\n\n"
        + "\n".join(("Kullanıcı: " if x["role"] == "user" else "Mangal AI: ") + x["parts"][0]["text"] for x in history)
        + "\nKullanıcı: " + body.message
    )
    if body.agent_mode:
        plan = await gemini_call("Sen Mangal AI proje yöneticisisin. Kullanıcının isteğini kısa analiz et, önemli noktaları ve cevap planını çıkar. Türkçe.\n\n" + prompt)
        draft = await gemini_call("Sen Mangal AI uzmanısın. Aşağıdaki planı ve isteği kullanarak kullanıcıya doğrudan, faydalı yanıt hazırla.\nPLAN:\n" + plan + "\n\n" + prompt)
        answer = await gemini_call("Sen bağımsız kalite denetçisisin. Taslak yanıtın soruyu gerçekten cevaplayıp cevaplamadığını, hatalı iddia veya eksik adım olup olmadığını kontrol et. Gerekirse düzeltip yalnızca son yanıtı Türkçe ver.\nİSTEK:\n" + body.message + "\nTASLAK:\n" + draft)
        return {"answer": answer, "model": "Gemini multi-agent", "source": "gemini", "agent_mode": True}
    answer = await gemini_call(prompt)
    return {"answer": answer, "model": "Gemini API", "source": "gemini", "agent_mode": False}


@app.post("/api/text/analyze")
async def text_analyze(body: TextRequest):
    return analyze_text(body.text)


@app.post("/api/json/format")
async def json_format(body: TextRequest):
    try:
        value = json.loads(body.text)
        return {"valid": True, "formatted": json.dumps(value, ensure_ascii=False, indent=2)}
    except json.JSONDecodeError as exc:
        return {"valid": False, "error": f"JSON hatası: satır {exc.lineno}, sütun {exc.colno}: {exc.msg}"}


@app.post("/api/calculate")
async def calculate(body: TextRequest):
    try:
        return {"result": safe_calculate(body.text)}
    except ZeroDivisionError:
        raise HTTPException(status_code=400, detail="Sıfıra bölme yapılamaz.")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/image/status")
async def image_status():
    return {
        "available": False,
        "status": "model_required",
        "message": "Görsel üretim modeli henüz sunucuya kurulmadı. Bu sekme hazır arayüzdür; gerçek görsel üretimi için model ağırlıkları ve GPU gerekir."
    }
