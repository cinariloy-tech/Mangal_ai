"""Gemini-powered Mangal AI development center."""
from __future__ import annotations
import ast, io, json, os, re, secrets, uuid, zipfile
from pathlib import Path
from typing import Any
from html.parser import HTMLParser
import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/dev", tags=["development-center"])
WORKSPACE = Path(os.getenv("MANGAL_WORKSPACE", "/tmp/mangal-projects")).resolve()
WORKSPACE.mkdir(parents=True, exist_ok=True)
PROJECTS: dict[str, dict[str, Any]] = {}
TASKS: dict[str, dict[str, Any]] = {}
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

def require_dev_token(authorization: str | None = Header(default=None)) -> None:
    expected = os.getenv("DEV_CENTER_TOKEN", "")
    if not expected:
        raise HTTPException(503, "Geliştirme merkezi henüz yapılandırılmadı.")
    supplied = (authorization or "").removeprefix("Bearer ").strip()
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(401, "Geliştirme merkezi erişim kodu geçersiz.")

class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=2000)
    kind: str = Field(default="general", pattern="^(web|game|python|general)$")
class TaskCreate(BaseModel):
    instruction: str = Field(min_length=5, max_length=12000)

class ProjectRestore(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=2000)
    kind: str = Field(default="general", pattern="^(web|game|python|general)$")
    files: dict[str, str] = Field(default_factory=dict)

def project_dir(pid: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", pid):
        raise HTTPException(404, "Proje bulunamadı.")
    p = (WORKSPACE / pid).resolve()
    if p.parent != WORKSPACE: raise HTTPException(400, "Geçersiz proje yolu.")
    return p




class _HTMLCheck(HTMLParser):
    pass

def static_checks(folder: Path, paths: list[str]) -> list[dict[str, str]]:
    results = []
    for rel in paths:
        p = safe_file(folder, rel)
        ext = p.suffix.lower()
        try:
            source = p.read_text(encoding="utf-8")
            if ext == ".py":
                ast.parse(source, filename=rel)
                detail = "Python sözdizimi geçerli; kod çalıştırılmadı."
            elif ext in {".html", ".htm"}:
                parser = _HTMLCheck()
                parser.feed(source)
                parser.close()
                detail = "HTML ayrıştırma kontrolü geçti."
            elif ext == ".json":
                json.loads(source)
                detail = "JSON biçimi geçerli."
            elif ext == ".css":
                if source.count("{") != source.count("}"):
                    raise ValueError("CSS süslü parantezleri eşleşmiyor.")
                detail = "CSS parantez kontrolü geçti."
            else:
                detail = "Bu dosya türü için otomatik sözdizimi kontrolü yok."
            results.append({"file": rel, "status": "passed", "detail": detail})
        except Exception as exc:
            results.append({"file": rel, "status": "failed", "detail": str(exc)[:240]})
    return results


def safe_file(folder: Path, rel: str) -> Path:
    if not rel or "\x00" in rel: raise HTTPException(400, "Dosya yolu geçersiz.")
    p = (folder / rel).resolve()
    if p == folder or folder not in p.parents or any(x.startswith(".") for x in Path(rel).parts):
        raise HTTPException(400, "Dosya yolu proje klasörünün dışına çıkamaz.")
    if p.suffix.lower() in {".exe",".dll",".so",".bin",".sh",".bat",".ps1"}:
        raise HTTPException(400, "Bu dosya türüne izin verilmiyor.")
    return p

async def gemini(prompt: str, *, json_mode: bool = False) -> str:
    key = os.getenv("GEMINI_API_KEY")
    if not key: raise HTTPException(503, "GEMINI_API_KEY Render'da ayarlanmamış.")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    payload: dict[str, Any] = {
        "contents":[{"role":"user","parts":[{"text":prompt}]}],
        "generationConfig":{"temperature":0.2,"maxOutputTokens":7000}
    }
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"
    async with httpx.AsyncClient(timeout=120) as client:
        try:
            r = await client.post(url, headers={"x-goog-api-key":key}, json=payload)
        except httpx.HTTPError as exc:
            raise HTTPException(502, f"Gemini bağlantı hatası: {type(exc).__name__}")
    if r.status_code >= 400:
        try: detail = r.json().get("error",{}).get("message","")
        except Exception: detail = ""
        raise HTTPException(502, f"Gemini API HTTP {r.status_code}: {detail[:240]}")
    try: return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError,IndexError,TypeError):
        raise HTTPException(502,"Gemini boş veya geçersiz yanıt döndürdü.")

def parse_json(raw: str) -> dict[str, Any]:
    try: obj = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        if not m: raise HTTPException(502,"Gemini JSON biçiminde yanıt vermedi.")
        try: obj = json.loads(m.group(0))
        except json.JSONDecodeError: raise HTTPException(502,"Gemini geçersiz JSON döndürdü.")
    if not isinstance(obj,dict): raise HTTPException(502,"Model yanıtı JSON nesnesi olmalı.")
    return obj

@router.get("/health")
async def dev_health(_: None = Depends(require_dev_token)):
    return {"ok":True,"planner":"Gemini","coder":"Gemini","reviewer":"Gemini","model":MODEL,
            "gemini_configured":bool(os.getenv("GEMINI_API_KEY")),
            "execution":"disabled","storage":"ephemeral",
            "note":"Kodlar güvenli biçimde dosyalara yazılır; otomatik çalıştırma ve yayınlama henüz etkin değil."}

@router.post("/projects")
async def create_project(body: ProjectCreate, _: None = Depends(require_dev_token)):
    pid=uuid.uuid4().hex; folder=project_dir(pid); folder.mkdir(parents=True,exist_ok=False)
    rec={"id":pid,"name":body.name,"description":body.description,"kind":body.kind,"status":"ready"}
    PROJECTS[pid]=rec
    return rec

@router.get("/projects")
async def list_projects(_: None = Depends(require_dev_token)):
    return list(PROJECTS.values())

@router.post("/projects/restore")
async def restore_project(body: ProjectRestore, _: None = Depends(require_dev_token)):
    if len(body.files) > 40:
        raise HTTPException(413, "Yedekte 40 dosyadan fazla dosya var.")
    total = sum(len(v.encode("utf-8")) for v in body.files.values())
    if total > 1_500_000:
        raise HTTPException(413, "Proje yedeği 1.5 MB sınırını aşıyor.")
    pid = uuid.uuid4().hex
    folder = project_dir(pid)
    folder.mkdir(parents=True, exist_ok=False)
    validated = []
    for rel, content in body.files.items():
        if not isinstance(rel, str) or not isinstance(content, str) or len(content) > 180_000:
            raise HTTPException(400, "Yedek dosyası geçersiz veya çok büyük.")
        validated.append((safe_file(folder, rel), content))
    for path, content in validated:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    record = {"id": pid, "name": body.name, "description": body.description,
              "kind": body.kind, "status": "restored"}
    PROJECTS[pid] = record
    return record


@router.get("/projects/{pid}/export")
async def export_project(pid: str, _: None = Depends(require_dev_token)):
    folder = project_dir(pid)
    if pid not in PROJECTS or not folder.exists():
        raise HTTPException(404, "Proje bulunamadı.")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for p in folder.rglob("*"):
            if p.is_file() and not any(x.startswith(".") for x in p.relative_to(folder).parts):
                if p.stat().st_size > 500_000:
                    raise HTTPException(413, "Projede 500 KB üzeri dosya var; dışa aktarma durduruldu.")
                archive.write(p, p.relative_to(folder).as_posix())
    buffer.seek(0)
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", PROJECTS[pid]["name"]).strip("-") or "mangal-project"
    return StreamingResponse(buffer, media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}.zip"'})

@router.get("/projects/{pid}/files")
async def list_files(pid: str, _: None = Depends(require_dev_token)):
    folder=project_dir(pid)
    if pid not in PROJECTS or not folder.exists(): raise HTTPException(404,"Proje bulunamadı.")
    return [{"path":p.relative_to(folder).as_posix(),"bytes":p.stat().st_size}
            for p in folder.rglob("*") if p.is_file() and not any(x.startswith(".") for x in p.relative_to(folder).parts)]

@router.get("/projects/{pid}/files/{rel:path}")
async def read_file(pid: str, rel: str, _: None = Depends(require_dev_token)):
    folder=project_dir(pid)
    if pid not in PROJECTS: raise HTTPException(404,"Proje bulunamadı.")
    p=safe_file(folder,rel)
    if not p.is_file() or p.stat().st_size>500_000: raise HTTPException(404,"Dosya bulunamadı veya çok büyük.")
    return {"path":rel,"content":p.read_text(encoding="utf-8",errors="replace")}

@router.post("/projects/{pid}/tasks")
async def run_task(pid: str, body: TaskCreate, _: None = Depends(require_dev_token)):
    project=PROJECTS.get(pid); folder=project_dir(pid)
    if not project or not folder.exists(): raise HTTPException(404,"Proje bulunamadı.")
    current={}
    for p in folder.rglob("*"):
        if p.is_file() and not any(x.startswith(".") for x in p.relative_to(folder).parts) and p.stat().st_size<=80_000:
            current[p.relative_to(folder).as_posix()]=p.read_text(encoding="utf-8",errors="replace")
    tid=uuid.uuid4().hex
    task={"id":tid,"project_id":pid,"status":"planning","instruction":body.instruction,"changed_files":[]}
    TASKS[tid]=task
    plan=parse_json(await gemini(
        "You are the project manager and architect. Analyze the request and existing project. "
        "Return JSON keys summary, steps (array), risks (array), acceptance_checks (array). Do not write code.\n"
        f"PROJECT={json.dumps(project,ensure_ascii=False)}\nFILES={json.dumps(current,ensure_ascii=False)}\nTASK={body.instruction}",json_mode=True))
    task["plan"]=plan; task["status"]="coding"
    generated=parse_json(await gemini(
        "You are the implementation engineer. Implement the user request according to the plan. "
        "Return JSON exactly with key files: array of {path,content}. Include complete contents for changed files. "
        "Do not run code, claim tests, include secrets, hidden files, binaries, shell scripts or paths outside the project. "
        "Keep the project type and existing style.\n"
        f"PROJECT={json.dumps(project,ensure_ascii=False)}\nPLAN={json.dumps(plan,ensure_ascii=False)}\n"
        f"FILES={json.dumps(current,ensure_ascii=False)}\nTASK={body.instruction}",json_mode=True))
    files=generated.get("files")
    if not isinstance(files,list) or not files or len(files)>25: raise HTTPException(502,"Gemini dosya listesi üretmedi veya sınırı aştı.")
    validated=[]
    for item in files:
        if not isinstance(item,dict) or not isinstance(item.get("path"),str) or not isinstance(item.get("content"),str):
            raise HTTPException(502,"Gemini dosya çıktısı geçersiz.")
        if len(item["content"])>180_000: raise HTTPException(413,"Dosya 180 KB sınırını aşıyor.")
        p=safe_file(folder,item["path"])
        validated.append((p,item["path"],item["content"]))
    # Validate every item before writing any file.
    for p,rel,content in validated:
        p.parent.mkdir(parents=True,exist_ok=True); p.write_text(content,encoding="utf-8")
    task["changed_files"]=[rel for _,rel,_ in validated]
    task["checks"] = static_checks(folder, task["changed_files"])
    task["status"]="reviewing"
    changed={rel:content for _,rel,content in validated}
    review=parse_json(await gemini(
        "You are an independent senior reviewer. Review these changes against the request and static checks. "
        "Return JSON keys approved (boolean), findings (array), next_steps (array). Never claim code was executed.\n"
        f"REQUEST={body.instruction}\nPLAN={json.dumps(plan,ensure_ascii=False)}\n"
        f"STATIC_CHECKS={json.dumps(task['checks'],ensure_ascii=False)}\nCHANGES={json.dumps(changed,ensure_ascii=False)}",json_mode=True))
    if review.get("approved") is not True or any(x["status"] == "failed" for x in task["checks"]):
        task["status"] = "repairing"
        repaired = parse_json(await gemini(
            "You are the implementation engineer. Apply one repair pass based on reviewer findings and static checks. "
            "Return JSON with key files: array of {path,content}; complete file contents only. Do not run code or claim execution. "
            "Do not add hidden files, binaries, shell scripts, or paths outside the project.\\n"
            f"REQUEST={body.instruction}\\nREVIEW={json.dumps(review,ensure_ascii=False)}\\n"
            f"CHECKS={json.dumps(task['checks'],ensure_ascii=False)}\\nCURRENT={json.dumps(changed,ensure_ascii=False)}",json_mode=True))
        repair_files = repaired.get("files")
        if isinstance(repair_files, list) and 0 < len(repair_files) <= 25:
            fixed = []
            for item in repair_files:
                if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("content"), str):
                    raise HTTPException(502, "Gemini düzeltme çıktısı geçersiz.")
                if len(item["content"]) > 180_000:
                    raise HTTPException(413, "Düzeltilen dosya 180 KB sınırını aşıyor.")
                fixed.append((safe_file(folder, item["path"]), item["path"], item["content"]))
            for path, rel, content in fixed:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
                if rel not in task["changed_files"]:
                    task["changed_files"].append(rel)
                changed[rel] = content
            task["checks"] = static_checks(folder, task["changed_files"])
            review = parse_json(await gemini(
                "Independently re-review this one repaired implementation. Return JSON keys approved (boolean), findings (array), next_steps (array). "
                "Never claim runtime execution.\\n"
                f"REQUEST={body.instruction}\\nCHECKS={json.dumps(task['checks'],ensure_ascii=False)}\\n"
                f"FILES={json.dumps(changed,ensure_ascii=False)}",json_mode=True))
    task.update({"status":"reviewed" if review.get("approved") is True and all(x["status"] != "failed" for x in task["checks"]) else "needs_attention","review":review})
    return task

@router.get("/tasks/{tid}")
async def get_task(tid: str, _: None = Depends(require_dev_token)):
    if tid not in TASKS: raise HTTPException(404,"Görev bulunamadı.")
    return TASKS[tid]

@router.get("/verify")
async def verify_gemini(_: None = Depends(require_dev_token)):
    # A minimal real generation request confirms both the saved key and model access.
    answer = await gemini("Reply with exactly: MANGAL_GEMINI_OK")
    return {"ok": "MANGAL_GEMINI_OK" in answer, "model": MODEL, "response": answer[:80]}
