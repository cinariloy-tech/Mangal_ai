import asyncio
import os
import random
import time
from collections import deque
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).parent
STATIC = ROOT / "static"
MAX_QUEUE = 15
ROUND_SECONDS = 60
MEMBER_SECONDS = 300
GRID_W, GRID_H = 7, 5

state = {
    "round": 1, "status": "iğne aranıyor", "hay": 18, "found": 0,
    "likes": 0, "comments": 0, "cheer": 0, "queue": [], "active": None,
    "logs": deque(maxlen=30), "needle_cell": None, "searched": [], "players": [],
    "last_event": "Samanlık hazır. İğne samanların arasına saklandı!"
}
clients = set()
seen_messages = set()
last_user_comment = {}
stop_event = asyncio.Event()


def log(message):
    state["logs"].appendleft({"text": message, "at": int(time.time())})


def new_round():
    state["round"] += 1
    state["hay"] = max(18, state["hay"])
    state["needle_cell"] = random.randrange(GRID_W * GRID_H)
    state["searched"] = []
    state["active"] = None
    state["last_event"] = "Yeni tur başladı! İğne samanların arasında."
    log(state["last_event"])


def snapshot():
    return {
        "round": state["round"], "status": state["status"], "hay": state["hay"],
        "found": state["found"], "likes": state["likes"], "comments": state["comments"],
        "cheer": state["cheer"], "queue": list(state["queue"]), "active": state["active"],
        "logs": list(state["logs"]), "searched": list(state["searched"]),
        "players": list(state["players"]), "needle_cell": state["needle_cell"], "last_event": state["last_event"],
        "max_queue": MAX_QUEUE, "round_seconds": ROUND_SECONDS
    }


async def broadcast():
    if not clients:
        return
    payload = snapshot()
    dead = []
    for ws in list(clients):
        try:
            await ws.send_json(payload)
        except Exception:
            dead.append(ws)
    for ws in dead:
        clients.discard(ws)


def add_to_queue(name, is_member=False):
    name = (name or "İzleyici").strip()[:28]
    if any(p["name"].casefold() == name.casefold() for p in state["queue"]) or (state["active"] and state["active"]["name"].casefold() == name.casefold()):
        return "Zaten sıradasın."
    if len(state["queue"]) + (1 if state["active"] else 0) >= MAX_QUEUE:
        return "Sıra dolu! En fazla 15 kişi katılabilir."
    state["queue"].append({"name": name, "seconds": MEMBER_SECONDS if is_member else ROUND_SECONDS, "member": is_member})
    msg = f"{name} sıraya katıldı" + (" (kanal üyesi: 5 dk)" if is_member else " (1 dk)")
    log(msg)
    return msg


def process_chat_message(author, message, is_member=False):
    text = (message or "").strip()
    name = (author or "İzleyici")[:28]
    if not text:
        return
    key = f"{name}:{text}:{int(time.time() // 3)}"
    if key in seen_messages:
        return
    seen_messages.add(key)
    if len(seen_messages) > 4000:
        seen_messages.clear()

    command = text.casefold()
    if command in ("!katıl", "!katil", "katıl", "katil"):
        add_to_queue(name, is_member)
        return

    now = time.time()
    if now - last_user_comment.get(name, 0) < 8:
        return
    last_user_comment[name] = now
    state["comments"] += 1
    state["cheer"] += 1
    if state["cheer"] >= 10:
        state["cheer"] = 0
        if state["active"]:
            state["active"]["seconds"] += 10
            log("Sohbet desteği! Yardım süresine 10 saniye eklendi.")
        else:
            log("Sohbet desteği doldu! Sıradaki yardımcıya +10 saniye.")
            state["bonus_next"] = 10
    else:
        log(f"{name}: sohbete destek verdi.")


async def youtube_access_token(client):
    refresh = os.getenv("YOUTUBE_REFRESH_TOKEN")
    client_id = os.getenv("YOUTUBE_CLIENT_ID")
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET")
    if not all((refresh, client_id, client_secret)):
        return None
    try:
        response = await client.post("https://oauth2.googleapis.com/token", data={
            "client_id": client_id, "client_secret": client_secret,
            "refresh_token": refresh, "grant_type": "refresh_token"
        })
        response.raise_for_status()
        return response.json().get("access_token")
    except Exception as exc:
        log(f"YouTube kimlik doğrulama hatası: {type(exc).__name__}")
        return None


async def discover_live_chat(client, token):
    explicit = os.getenv("YOUTUBE_LIVE_CHAT_ID")
    if explicit:
        return explicit
    try:
        response = await client.get(
            "https://www.googleapis.com/youtube/v3/liveBroadcasts",
            params={"part": "snippet", "broadcastStatus": "active", "mine": "true"},
            headers={"Authorization": f"Bearer {token}"}
        )
        response.raise_for_status()
        items = response.json().get("items", [])
        if items:
            return items[0].get("snippet", {}).get("liveChatId")
    except Exception as exc:
        log(f"Aktif yayın bulunamadı: {type(exc).__name__}")
    return None


async def youtube_chat_loop():
    async with httpx.AsyncClient(timeout=25) as client:
        while not stop_event.is_set():
            token = await youtube_access_token(client)
            if not token:
                await asyncio.sleep(15)
                continue
            chat_id = await discover_live_chat(client, token)
            if not chat_id:
                await asyncio.sleep(12)
                continue
            page_token = None
            log("YouTube canlı sohbet bağlantısı kuruldu.")
            while not stop_event.is_set():
                try:
                    params = {"liveChatId": chat_id, "part": "snippet,authorDetails", "maxResults": 200}
                    if page_token:
                        params["pageToken"] = page_token
                    response = await client.get(
                        "https://www.googleapis.com/youtube/v3/liveChat/messages",
                        params=params, headers={"Authorization": f"Bearer {token}"}
                    )
                    if response.status_code == 401:
                        break
                    if response.status_code == 404:
                        chat_id = None
                        break
                    response.raise_for_status()
                    data = response.json()
                    page_token = data.get("nextPageToken")
                    for item in data.get("items", []):
                        details = item.get("authorDetails", {})
                        snippet = item.get("snippet", {})
                        process_chat_message(
                            details.get("displayName", "İzleyici"),
                            snippet.get("displayMessage", ""),
                            bool(details.get("isChatSponsor"))
                        )
                    await broadcast()
                    await asyncio.sleep(max(2, data.get("pollingIntervalMillis", 5000) / 1000))
                except Exception as exc:
                    log(f"Sohbet bağlantısı yenileniyor: {type(exc).__name__}")
                    await asyncio.sleep(8)
                    break


async def youtube_like_loop():
    video_id = os.getenv("YOUTUBE_VIDEO_ID")
    if not video_id:
        return
    async with httpx.AsyncClient(timeout=15) as client:
        while not stop_event.is_set():
            try:
                token = await youtube_access_token(client)
                if token:
                    response = await client.get(
                        "https://www.googleapis.com/youtube/v3/videos",
                        params={"part": "statistics", "id": video_id},
                        headers={"Authorization": f"Bearer {token}"}
                    )
                    response.raise_for_status()
                    items = response.json().get("items", [])
                    if items:
                        count = int(items[0].get("statistics", {}).get("likeCount", 0))
                        previous = state.get("yt_like_count")
                        if previous is not None and count > previous:
                            delta = min(count - previous, 100)
                            state["hay"] += delta
                            state["likes"] += delta
                            log(f"{delta} yeni beğeni! Samanlığa {delta} çuval eklendi.")
                        state["yt_like_count"] = count
            except Exception as exc:
                log(f"Beğeni sayısı okunamadı: {type(exc).__name__}")
            await asyncio.sleep(30)


async def game_loop():
    state["needle_cell"] = random.randrange(GRID_W * GRID_H)
    while not stop_event.is_set():
        if state["active"] is None and state["queue"]:
            state["active"] = state["queue"].pop(0)
            bonus = state.pop("bonus_next", 0)
            state["active"]["seconds"] += bonus
            state["active"]["started"] = time.time()
            state["players"] = [{"name": state["active"]["name"], "cell": random.randrange(GRID_W * GRID_H)}]
            log(f"{state['active']['name']} samanlığa yardıma geldi!")
        active = state["active"]
        if active:
            active["seconds"] -= 1
            if active["seconds"] % 3 == 0:
                cell = random.randrange(GRID_W * GRID_H)
                if cell not in state["searched"]:
                    state["searched"].append(cell)
                if cell == state["needle_cell"]:
                    state["found"] += 1
                    name = active["name"]
                    state["last_event"] = f"🪡 {name} iğneyi buldu!"
                    log(state["last_event"])
                    await broadcast()
                    await asyncio.sleep(5)
                    state["active"] = None
                    new_round()
                else:
                    state["players"] = [{"name": active["name"], "cell": cell}]
            elif active["seconds"] <= 0:
                log(f"{active['name']} yardım süresini tamamladı.")
                state["active"] = None
                state["players"] = []
        await broadcast()
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app):
    stop_event.clear()
    tasks = [asyncio.create_task(game_loop()), asyncio.create_task(youtube_chat_loop()), asyncio.create_task(youtube_like_loop())]
    yield
    stop_event.set()
    for task in tasks:
        task.cancel()
    for task in tasks:
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Samanlıkta İğne Avı", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
async def home():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/api/state")
async def get_state():
    return snapshot()


@app.get("/api/health")
async def health():
    return {"ok": True, "youtube_configured": bool(os.getenv("YOUTUBE_REFRESH_TOKEN") and os.getenv("YOUTUBE_CLIENT_ID") and os.getenv("YOUTUBE_CLIENT_SECRET")), "game": "running"}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    await ws.send_json(snapshot())
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        clients.discard(ws)
    except Exception:
        clients.discard(ws)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
