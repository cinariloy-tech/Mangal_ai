"""Mangal AI development center: Gemini plans/reviews, Groq writes code.

This first iteration deliberately edits files only inside isolated project folders.
It does not execute generated code or publish projects automatically.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import uuid
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/dev", tags=["development-center"])
WORKSPACE = Path(os.getenv("MANGAL_WORKSPACE", "/tmp/mangal-projects")).resolve()
WORKSPACE.mkdir(parents=True, exist_ok=True)
PROJECTS: dict[str, dict[str, Any]] = {}
TASKS: dict[str, dict[str, Any]] = {}


def require_dev_token(authorization: str | None = Header(default=None)) -> None:
    expected = os.getenv("DEV_CENTER_TOKEN", "")
    if not expected:
        raise HTTPException(503, "Geliştirme merkezi henüz yapılandırılmadı.")
    supplied = (authorization or "").removeprefix("Bearer ").strip()
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(401, "Geliştirme merkezi erişim anahtarı geçersiz.")


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=2000)
    kind: str = Field(default="web", pattern="^(web|game|python|general)$")


class TaskCreate(BaseModel):
    instruction: str = Field(min_length=5, max_length=12000)


def _project_dir(project_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", project_id):
        raise HTTPException(404, "Proje bulunamadı.")
    path = (WORKSPACE / project_id).resolve()
    if path.parent != WORKSPACE:
        raise HTTPException(400, "Geçersiz proje yolu.")
    return path


def _safe_file(project_dir: Path, relative: str) -> Path:
    candidate = (project_dir / relative).resolve()
    if candidate == project_dir or project_dir not in candidate.parents:
        raise HTTPException(400, "Dosya yolu proje klasörünün dışına çıkamaz.")
    if any(part.startswith(".") for part in Path(relative).parts):
        raise HTTPException(400, "Gizli dosyalara erişilemez.")
    return candidate


async def _gemini(prompt: str) -> str:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise HTTPException(503, "Gemini API anahtarı Render ortamında ayarlanmamış.")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            url, params={"key": key},
            json={"contents": [{"parts": [{"text": prompt}]}],
                  "generationConfig": {"temperature": 0.2, "maxOutputTokens": 5000}},
        )
    if response.status_code >= 400:
        raise HTTPException(502, f"Gemini isteği başarısız: HTTP {response.status_code}")
    data = response.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError):
        raise HTTPException(502, "Gemini geçerli bir metin yanıtı döndürmedi.")


async def _groq(prompt: str) -> str:
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise HTTPException(503, "Groq API anahtarı Render ortamında ayarlanmamış.")
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model,
                  "messages": [{"role": "system", "content": "You are a careful senior software engineer. Return only valid JSON, no markdown."},
                               {"role": "user", "content": prompt}],
                  "temperature": 0.2},
        )
    if response.status_code >= 400:
        raise HTTPException(502, f"Groq isteği başarısız: HTTP {response.status_code}")
    data = response.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise HTTPException(502, "Groq geçerli bir yanıt döndürmedi.")


def _json_from_model(raw: str) -> dict[str, Any]:
    cleaned = raw.strip()
    cleaned = re.sub(r"^\x60{3}(?:json)?\s*|\s*\x60{3}$", "", cleaned, flags=re.I)
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if not match:
            raise HTTPException(502, "Model yanıtında JSON bulunamadı.")
        try:
            value = json.loads(match.group(0))
        except json.JSONDecodeError:
            raise HTTPException(502, "Model geçerli JSON üretmedi.")
    if not isinstance(value, dict):
        raise HTTPException(502, "Model yanıtı JSON nesnesi olmalı.")
    return value


@router.get("/health")
async def dev_health(_: None = Depends(require_dev_token)):
    return {
        "ok": True,
        "planner_reviewer": "Gemini",
        "coder": "Groq",
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
        "groq_configured": bool(os.getenv("GROQ_API_KEY")),
        "workspace": "ephemeral",
        "execution": "disabled",
        "note": "Üretilen kod henüz otomatik çalıştırılmaz veya yayınlanmaz."
    }


@router.post("/projects")
async def create_project(body: ProjectCreate, _: None = Depends(require_dev_token)):
    project_id = uuid.uuid4().hex
    folder = _project_dir(project_id)
    folder.mkdir(parents=True, exist_ok=False)
    record = {"id": project_id, "name": body.name, "description": body.description,
              "kind": body.kind, "files": [], "status": "ready"}
    PROJECTS[project_id] = record
    return record


@router.get("/projects")
async def list_projects(_: None = Depends(require_dev_token)):
    return list(PROJECTS.values())


@router.get("/projects/{project_id}/files")
async def list_project_files(project_id: str, _: None = Depends(require_dev_token)):
    folder = _project_dir(project_id)
    if project_id not in PROJECTS or not folder.exists():
        raise HTTPException(404, "Proje bulunamadı.")
    items = []
    for path in folder.rglob("*"):
        if path.is_file() and not any(p.startswith(".") for p in path.relative_to(folder).parts):
            items.append({"path": path.relative_to(folder).as_posix(), "bytes": path.stat().st_size})
    return items


@router.get("/projects/{project_id}/files/{file_path:path}")
async def read_project_file(project_id: str, file_path: str, _: None = Depends(require_dev_token)):
    folder = _project_dir(project_id)
    if project_id not in PROJECTS:
        raise HTTPException(404, "Proje bulunamadı.")
    path = _safe_file(folder, file_path)
    if not path.is_file() or path.stat().st_size > 500_000:
        raise HTTPException(404, "Dosya bulunamadı veya dosya çok büyük.")
    return {"path": file_path, "content": path.read_text(encoding="utf-8")}


@router.post("/projects/{project_id}/tasks")
async def run_project_task(project_id: str, body: TaskCreate, _: None = Depends(require_dev_token)):
    project = PROJECTS.get(project_id)
    folder = _project_dir(project_id)
    if not project or not folder.exists():
        raise HTTPException(404, "Proje bulunamadı.")

    current_files = {}
    for path in folder.rglob("*"):
        if path.is_file() and not any(p.startswith(".") for p in path.relative_to(folder).parts):
            rel = path.relative_to(folder).as_posix()
            if path.stat().st_size <= 100_000:
                current_files[rel] = path.read_text(encoding="utf-8", errors="replace")

    task_id = uuid.uuid4().hex
    TASKS[task_id] = {"id": task_id, "project_id": project_id, "status": "planning",
                      "instruction": body.instruction, "plan": None, "review": None, "changed_files": []}
    plan_prompt = (
        "You are Gemini, the technical lead for a software project. Analyze the task and current files. "
        "Return JSON with keys summary (string), steps (array of strings), risks (array of strings), "
        "acceptance_checks (array of strings). Do not write code.\n"
        f"PROJECT: {json.dumps(project, ensure_ascii=False)}\n"
        f"FILES: {json.dumps(current_files, ensure_ascii=False)}\n"
        f"USER TASK: {body.instruction}"
    )
    plan = _json_from_model(await _gemini(plan_prompt))
    TASKS[task_id]["plan"] = plan
    TASKS[task_id]["status"] = "coding"

    coder_prompt = (
        "Implement the task described below. Return ONLY JSON with key files, an array of objects "
        "with path and content strings. Include complete file contents for each changed/new file. "
        "Never include secrets, hidden files, absolute paths, parent traversal, executable shell scripts, "
        "or files outside the project. Do not claim tests were run.\n"
        f"PROJECT: {json.dumps(project, ensure_ascii=False)}\n"
        f"PLAN: {json.dumps(plan, ensure_ascii=False)}\n"
        f"CURRENT FILES: {json.dumps(current_files, ensure_ascii=False)}\n"
        f"USER TASK: {body.instruction}"
    )
    generated = _json_from_model(await _groq(coder_prompt))
    files = generated.get("files")
    if not isinstance(files, list) or len(files) > 30:
        raise HTTPException(502, "Groq dosya değişikliklerini beklenen biçimde döndürmedi.")

    changed = []
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("content"), str):
            raise HTTPException(502, "Groq dosya çıktısı geçersiz.")
        rel = item["path"]
        if len(item["content"]) > 200_000:
            raise HTTPException(413, "Tek dosya için 200 KB sınırı aşıldı.")
        path = _safe_file(folder, rel)
        if path.suffix.lower() in {".exe", ".dll", ".so", ".bin", ".sh", ".bat", ".ps1"}:
            raise HTTPException(400, "Bu dosya türünün oluşturulmasına izin verilmiyor.")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(item["content"], encoding="utf-8")
        changed.append(rel)

    review_prompt = (
        "You are Gemini, reviewing code written by Groq. Review only the provided diff/files for "
        "obvious bugs, security issues, and whether the request is met. Return JSON with keys "
        "approved (boolean), findings (array of strings), next_steps (array of strings). "
        "Do not claim you executed tests.\n"
        f"REQUEST: {body.instruction}\nPLAN: {json.dumps(plan, ensure_ascii=False)}\n"
        f"CHANGED FILES: {json.dumps({k: (folder / k).read_text(encoding='utf-8') for k in changed}, ensure_ascii=False)}"
    )
    review = _json_from_model(await _gemini(review_prompt))
    TASKS[task_id].update({"status": "reviewed", "review": review, "changed_files": changed})
    return TASKS[task_id]


@router.get("/tasks/{task_id}")
async def get_task(task_id: str, _: None = Depends(require_dev_token)):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(404, "Görev bulunamadı.")
    return task
