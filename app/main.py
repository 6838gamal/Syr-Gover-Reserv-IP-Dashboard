"""
SY VPN Server — FastAPI

- /                → templates/index.html (لوحة الإدارة)
- /static/...      → static/ (CSS/JS)
- /api/...         → نقاط النهاية (Mobile + Admin)
"""
import os
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from .database import init_db
from .routers import mobile, admin


app = FastAPI(title="SY VPN Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── API ─────────────────────────────────────────────────────
app.include_router(mobile.router)
app.include_router(admin.router)

# ── Static & Templates ──────────────────────────────────────
# __file__ = /app/app/main.py
# THIS_DIR = /app/app
# ROOT_DIR = /app   ← static/ و templates/ هنا (بجوار app/)
THIS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(THIS_DIR)


def _resolve_dir(name: str) -> str:
    """يبحث عن المجلد في جذر المشروع أولاً، ثم داخل app/."""
    for base in (ROOT_DIR, THIS_DIR):
        candidate = os.path.join(base, name)
        if os.path.isdir(candidate):
            return candidate
    # إن لم يوجد → أنشئ داخل ROOT_DIR لتجنب الخطأ
    fallback = os.path.join(ROOT_DIR, name)
    os.makedirs(fallback, exist_ok=True)
    return fallback


STATIC_DIR = _resolve_dir("static")
TEMPLATES_DIR = _resolve_dir("templates")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/health")
def health():
    return {"ok": True}
