import os, re, asyncio, subprocess, threading, time
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT=Path(__file__).parent
process=None
lock=threading.Lock()
started_at=None

class StartRequest(BaseModel):
    pin:str
    stream_key:str

class StopRequest(BaseModel):
    pin:str

def stop_stream():
    global process, started_at
    with lock:
        if process and process.poll() is None:
            process.terminate()
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired: process.kill()
        process=None
        started_at=None

@asynccontextmanager
async def lifespan(app):
    yield
    stop_stream()

app=FastAPI(title="Halay Canlı Yayın",lifespan=lifespan)
app.mount("/static",StaticFiles(directory=ROOT/"static"),name="static")

@app.get("/",response_class=HTMLResponse)
async def home():
    return (ROOT/"static"/"index.html").read_text(encoding="utf-8")

@app.get("/api/status")
async def status():
    running=bool(process and process.poll() is None)
    return {"streaming":running,"ffmpeg":bool(__import__("shutil").which("ffmpeg"))}

@app.post("/api/start")
async def start(req:StartRequest):
    global process, started_at
    pin=os.getenv("ADMIN_PIN","")
    if not pin or req.pin != pin:
        raise HTTPException(403,"Yönetici PIN'i hatalı veya Render'da ADMIN_PIN ayarlanmamış.")
    key=req.stream_key.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,80}",key):
        raise HTTPException(400,"Yayın anahtarı biçimi geçersiz.")
    if not __import__("shutil").which("ffmpeg"):
        raise HTTPException(503,"FFmpeg sunucuda kurulu değil.")
    with lock:
        if process and process.poll() is None:
            return {"ok":True,"message":"Yayın zaten açık."}
        url="rtmp://a.rtmp.youtube.com/live2/"+key
        cmd=["ffmpeg","-hide_banner","-loglevel","error","-re","-f","lavfi","-i","testsrc2=size=1280x720:rate=25","-f","lavfi","-i","anullsrc=channel_layout=stereo:sample_rate=44100","-c:v","libx264","-preset","ultrafast","-tune","zerolatency","-b:v","2500k","-maxrate","2500k","-bufsize","5000k","-pix_fmt","yuv420p","-g","50","-c:a","aac","-b:a","128k","-f","flv",url]
        process=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        started_at=time.time()
        time.sleep(.5)
        if process.poll() is not None:
            process=None
            raise HTTPException(500,"FFmpeg yayını başlatamadı. Anahtarı ve yayın ayarlarını kontrol et.")
    return {"ok":True,"message":"Yayın başlatıldı. YouTube önizlemesinin gelmesi biraz sürebilir."}

@app.post("/api/stop")
async def stop(req:StopRequest):
    if not os.getenv("ADMIN_PIN") or req.pin != os.getenv("ADMIN_PIN"):
        raise HTTPException(403,"Yönetici PIN'i hatalı.")
    stop_stream()
    return {"ok":True,"message":"Yayın durduruldu."}

@app.get("/api/health")
async def health():
    return {"ok":True,"ffmpeg":bool(__import__("shutil").which("ffmpeg"))}
