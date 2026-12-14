import os, re, asyncio, subprocess, threading, time, json, urllib.request, urllib.parse
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT=Path(__file__).parent
process=None
lock=threading.Lock()
chat_lock=threading.Lock()
players=[]
seen_messages=set()
chat_state={"connected":False,"message":"YouTube OAuth ayarları bekleniyor.","live_chat_id":None,"next_page_token":None,"poll_ms":3000,"total":0}
chat_thread=None
chat_stop=threading.Event()

class StartRequest(BaseModel):
    stream_key:str
class StopRequest(BaseModel):
    pass
class ConnectRequest(BaseModel):
    video_url:str

def api_call(url, token):
    req=urllib.request.Request(url,headers={"Authorization":"Bearer "+token})
    with urllib.request.urlopen(req,timeout=15) as r: return json.loads(r.read().decode())
def refresh_access_token():
    data=urllib.parse.urlencode({
      "client_id":os.environ["YOUTUBE_CLIENT_ID"],
      "client_secret":os.environ["YOUTUBE_CLIENT_SECRET"],
      "refresh_token":os.environ["YOUTUBE_REFRESH_TOKEN"],
      "grant_type":"refresh_token"
    }).encode()
    req=urllib.request.Request("https://oauth2.googleapis.com/token",data=data,headers={"Content-Type":"application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req,timeout=15) as r: return json.loads(r.read().decode())["access_token"]
def find_live_chat(token):
    url="https://www.googleapis.com/youtube/v3/liveBroadcasts?part=id,snippet,contentDetails&broadcastStatus=active&mine=true"
    data=api_call(url,token)
    for item in data.get("items",[]):
      chat_id=item.get("snippet",{}).get("liveChatId")
      if chat_id:return chat_id
    return None
def chat_worker(requested_chat_id=None):
    global chat_state,players
    try:
      token=refresh_access_token()
      chat_id=requested_chat_id or os.getenv("YOUTUBE_LIVE_CHAT_ID") or find_live_chat(token)
      if not chat_id:
        chat_state.update(connected=False,message="Aktif YouTube canlı yayını bulunamadı. Yayını açıp tekrar deneyin.")
        return
      chat_state.update(connected=True,message="YouTube canlı sohbetine bağlandı.",live_chat_id=chat_id)
      page=None
      while not chat_stop.is_set():
        url="https://www.googleapis.com/youtube/v3/liveChat/messages?part=id,snippet,authorDetails&liveChatId="+urllib.parse.quote(chat_id)+"&maxResults=200"
        if page:url+="&pageToken="+urllib.parse.quote(page)
        try:
          data=api_call(url,token)
        except Exception as e:
          chat_state.update(connected=False,message="Sohbet bağlantısı kesildi: "+str(e)[:160])
          time.sleep(5)
          token=refresh_access_token()
          chat_state.update(connected=True,message="YouTube sohbetine yeniden bağlandı.")
          continue
        page=data.get("nextPageToken",page)
        chat_state["poll_ms"]=max(1000,int(data.get("pollingIntervalMillis",3000)))
        for item in data.get("items",[]):
          mid=item.get("id")
          if not mid or mid in seen_messages:continue
          seen_messages.add(mid)
          snippet=item.get("snippet",{})
          author=item.get("authorDetails",{})
          msg=(snippet.get("displayMessage") or "").strip().lower()
          channel=author.get("channelId")
          name=author.get("displayName","İzleyici")
          if msg=="!katıl" and channel:
            with chat_lock:
              if not any(p["channel_id"]==channel for p in players) and len(players)<30:
                players.append({"channel_id":channel,"name":name[:32],"joined_at":time.time(),"member":bool(author.get("isChatSponsor"))})
                chat_state["total"]+=1
        chat_state["next_page_token"]=page
        time.sleep(chat_state["poll_ms"]/1000)
    except Exception as e:
      chat_state.update(connected=False,message="YouTube OAuth bağlantısı kurulamadı: "+str(e)[:180])
def start_chat(requested_chat_id=None):
    global chat_thread
    required=["YOUTUBE_CLIENT_ID","YOUTUBE_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN"]
    missing=[x for x in required if not os.getenv(x)]
    if missing:
      chat_state.update(connected=False,message="Render ayarları eksik: "+", ".join(missing))
      return
    if chat_thread and chat_thread.is_alive():return
    chat_stop.clear()
    chat_thread=threading.Thread(target=chat_worker,args=(requested_chat_id,),daemon=True)
    chat_thread.start()
def stop_stream():
    global process
    with lock:
        if process and process.poll() is None:
            process.terminate()
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired: process.kill()
        process=None

@asynccontextmanager
async def lifespan(app):
    start_chat()
    yield
    chat_stop.set()
    stop_stream()

app=FastAPI(title="Halay Meydanı",lifespan=lifespan)
app.mount("/static",StaticFiles(directory=ROOT/"static"),name="static")
@app.get("/",response_class=HTMLResponse)
async def home(): return (ROOT/"static"/"index.html").read_text(encoding="utf-8")
@app.get("/api/status")
async def status():
    running=bool(process and process.poll() is None)
    return {"streaming":running,"ffmpeg":bool(__import__("shutil").which("ffmpeg")),"chat_connected":chat_state["connected"],"chat_message":chat_state["message"]}
@app.get("/api/game-state")
async def game_state():
    with chat_lock: current=[{"name":p["name"],"member":p["member"]} for p in players]
    return {"players":current,"count":len(current),"total":chat_state["total"],"chat_connected":chat_state["connected"],"chat_message":chat_state["message"]}
@app.post("/api/connect-chat")
async def connect_chat(req:ConnectRequest):
    global chat_thread
    match=re.search(r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/live/)([A-Za-z0-9_-]{11})",req.video_url.strip())
    if not match: raise HTTPException(400,"Geçerli bir YouTube canlı yayın bağlantısı gir.")
    required=["YOUTUBE_CLIENT_ID","YOUTUBE_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN"]
    missing=[x for x in required if not os.getenv(x)]
    if missing: raise HTTPException(503,"YouTube OAuth ayarları eksik: "+", ".join(missing))
    try:
      token=refresh_access_token()
      video=api_call("https://www.googleapis.com/youtube/v3/videos?part=liveStreamingDetails&id="+match.group(1),token)
      items=video.get("items",[])
      chat_id=items[0].get("liveStreamingDetails",{}).get("activeLiveChatId") if items else None
      if not chat_id: raise HTTPException(404,"Bu bağlantıda aktif canlı sohbet bulunamadı. Yayın açık olmalı.")
      chat_stop.set()
      if chat_thread and chat_thread.is_alive(): chat_thread.join(timeout=1)
      chat_stop.clear()
      chat_state.update(connected=False,message="Yayın sohbetine bağlanılıyor…")
      chat_thread=threading.Thread(target=chat_worker,args=(chat_id,),daemon=True)
      chat_thread.start()
      return {"ok":True,"message":"Yayın sohbetine bağlanma başlatıldı."}
    except HTTPException: raise
    except Exception as e: raise HTTPException(502,"YouTube bağlantısı kurulamadı: "+str(e)[:160])

@app.post("/api/start")
async def start(req:StartRequest):
    global process
    key=req.stream_key.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,80}",key): raise HTTPException(400,"Yayın anahtarı biçimi geçersiz.")
    if not __import__("shutil").which("ffmpeg"): raise HTTPException(503,"FFmpeg sunucuda kurulu değil.")
    with lock:
      if process and process.poll() is None:return {"ok":True,"message":"Yayın zaten açık."}
      url="rtmp://a.rtmp.youtube.com/live2/"+key
      # Temporary stream test pattern: game canvas capture and mix audio are not wired yet.
      cmd=["ffmpeg","-hide_banner","-loglevel","error","-re","-f","lavfi","-i","testsrc2=size=1080x1920:rate=30","-f","lavfi","-i","anullsrc=channel_layout=stereo:sample_rate=44100","-c:v","libx264","-preset","ultrafast","-tune","zerolatency","-b:v","4500k","-maxrate","4500k","-bufsize","9000k","-pix_fmt","yuv420p","-g","60","-c:a","aac","-b:a","128k","-f","flv",url]
      process=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
      time.sleep(.5)
      if process.poll() is not None:
        process=None
        raise HTTPException(500,"FFmpeg yayını başlatamadı. Anahtarı ve yayın ayarlarını kontrol et.")
    return {"ok":True,"message":"Dikey 1080x1920 test yayını başlatıldı. Bu sürüm 3D oyun görüntüsü yerine test deseni ve sessiz ses gönderir."}
@app.post("/api/stop")
async def stop(req:StopRequest):
    stop_stream()
    return {"ok":True,"message":"Yayın durduruldu."}
@app.get("/api/health")
async def health():return {"ok":True,"ffmpeg":bool(__import__("shutil").which("ffmpeg")),"chat_connected":chat_state["connected"]}
