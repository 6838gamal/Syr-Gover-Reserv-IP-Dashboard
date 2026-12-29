"""
SY VPN Server — FastAPI

- /                → templates/index.html (لوحة الإدارة)
- /static/...      → static/ (CSS/JS)
- /api/...         → نقاط النهاية (Mobile + Admin)
- /health          → حالة الخادم + قاعدة البيانات
"""
import os
from fastapi import FastAPI, Request, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import database
from .database import get_db
from .routers import mobile, admin
from .config import settings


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
THIS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(THIS_DIR)


def _resolve_dir(name: str) -> str:
    for base in (ROOT_DIR, THIS_DIR):
        candidate = os.path.join(base, name)
        if os.path.isdir(candidate):
            return candidate
    fallback = os.path.join(ROOT_DIR, name)
    os.makedirs(fallback, exist_ok=True)
    return fallback


STATIC_DIR = _resolve_dir("static")
TEMPLATES_DIR = _resolve_dir("templates")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


@app.on_event("startup")
def on_startup():
    """
    يحاول إنشاء الجداول — لكن لا يُسقط التطبيق إن فشل.
    إن فشلت القاعدة، يبدأ الخادم ويعرض الواجهة "لا يوجد اتصال".
    """
    ok, err = database.init_db()
    if ok:
        print("[startup] ✅ قاعدة البيانات جاهزة")
    else:
        print(f"[startup] ⚠️ قاعدة البيانات غير متاحة: {err}")
        print("[startup] الخادم سيبدأ — الواجهة ستعرض 'لا يوجد اتصال'")


@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    """
    يعرض لوحة الإدارة مع حقن ADMIN_API_KEY في <meta> تلقائياً.
    هذا آمن لأن اللوحة على خادمك الخاص (Render) — وليست تطبيقاً عاماً.
    """
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "admin_key": settings.admin_api_key or "",
        },
    )


@app.get("/health")
def health():
    """حالة الخادم + قاعدة البيانات."""
    ok, err = database.check_connection()
    return JSONResponse(
        status_code=200 if ok else 503,
        content={
            "ok": True,
            "db": {
                "connected": ok,
                "error": err,
            },
            "service": "SY VPN Server",
        },
    )


@app.get("/api/db-status")
def db_status():
    """نقطة بسيطة لعرض حالة القاعدة (للواجهة)."""
    ok, err = database.check_connection()
    return {
        "connected": ok,
        "error": err,
    }


# ═══════════════════════════════════════════════════════════
#  ⚠️ نقطة مؤقتة — احذفها بعد الترحيل
# ═══════════════════════════════════════════════════════════
@app.post("/api/admin/db/migrate-device-id")
def migrate_device_id(
    request: Request,
    db: Session = Depends(get_db),
):
    """
    ⚠️ للتطوير فقط — احذفها بعد الاستخدام.

    ترحيل جدول vpn_subscriptions من الشكل القديم (code مفتاح أساسي)
    إلى الشكل الجديد (device_id مفتاح أساسي، code nullable).

    الطريقة:
    1. احذف الجدول القديم (DROP TABLE)
    2. أعد تشغيل الخادم → init_db() يُنشئ الجدول الجديد

    تتطلب X-Admin-Key في الهيدر.
    """
    # تحقق من مفتاح الإدارة
    admin_key = request.headers.get("X-Admin-Key")
    if settings.admin_api_key and admin_key != settings.admin_api_key:
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid or missing X-Admin-Key"},
        )

    try:
        # احذف الجدول القديم
        db.execute(text("DROP TABLE IF EXISTS vpn_subscriptions CASCADE"))
        db.commit()
        return {
            "ok": True,
            "message": "✅ تم حذف جدول vpn_subscriptions — أعد نشر الخادم (أو أعد تشغيله) ليُنشئ الجدول الجديد",
            "next_step": "أعد نشر الخادم على Render → init_db() سيُنشئ الجدول بالشكل الجديد",
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"ok": False, "error": str(e)},
        )


@app.post("/api/admin/db/recreate-subscriptions")
def recreate_subscriptions(
    request: Request,
    db: Session = Depends(get_db),
):
    """
    ⚠️ للتطوير فقط — احذفها بعد الاستخدام.

    يحذف جدول vpn_subscriptions ثم يُعيد إنشاءه فوراً (بدون إعادة نشر).
    مفيد إذا كنت تريد الترحيل بسرعة.
    """
    admin_key = request.headers.get("X-Admin-Key")
    if settings.admin_api_key and admin_key != settings.admin_api_key:
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid or missing X-Admin-Key"},
        )

    try:
        # 1) احذف الجدول القديم
        db.execute(text("DROP TABLE IF EXISTS vpn_subscriptions CASCADE"))
        db.commit()

        # 2) أعد إنشاء الجداول من models.py
        from . import models  # noqa: F401
        eng = database.get_engine()
        database.Base.metadata.create_all(bind=eng)

        return {
            "ok": True,
            "message": "✅ تم حذف الجدول وإعادة إنشائه بالشكل الجديد",
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"ok": False, "error": str(e)},
        )
