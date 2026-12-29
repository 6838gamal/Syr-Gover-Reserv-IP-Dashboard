"""اتصال قاعدة البيانات + Base + get_db — مع دعم غياب القاعدة."""
from typing import Optional

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import OperationalError, ArgumentError

from .config import settings


def _normalize_db_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


DATABASE_URL = _normalize_db_url(settings.database_url)

connect_args = (
    {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
)

# ── حالة الاتصال ────────────────────────────────────────────
_db_ready: bool = False
_db_error: Optional[str] = None
_engine = None
_SessionLocal = None
Base = declarative_base()


def _build_engine():
    """ينشئ المحرك — لا يتصل فعلياً (lazy)."""
    global _engine, _SessionLocal
    if _engine is not None:
        return _engine
    try:
        _engine = create_engine(
            DATABASE_URL,
            connect_args=connect_args,
            pool_pre_ping=True,
            pool_recycle=300,
        )
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)
    except (ArgumentError, Exception) as e:
        _engine = None
        _SessionLocal = None
        raise e
    return _engine


def get_engine():
    """يعيد المحرك (ينشئه إن لم يكن)."""
    return _build_engine()


def get_session_factory():
    """يعيد SessionLocal (ينشئه إن لم يكن)."""
    if _SessionLocal is None:
        _build_engine()
    return _SessionLocal


def check_connection() -> tuple[bool, Optional[str]]:
    """
    يفحص الاتصال بقاعدة البيانات.
    يعيد (True, None) إن نجح، (False, "رسالة الخطأ") إن فشل.
    """
    global _db_ready, _db_error
    try:
        eng = get_engine()
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        _db_ready = True
        _db_error = None
        return True, None
    except Exception as e:
        _db_ready = False
        _db_error = str(e)
        return False, str(e)


def is_db_ready() -> bool:
    return _db_ready


def get_db_error() -> Optional[str]:
    return _db_error


def init_db() -> tuple[bool, Optional[str]]:
    """
    ينشئ الجداول إن لم تكن موجودة.
    لا يرفع استثناء — يعيد (نجاح؟, رسالة الخطأ).
    """
    global _db_ready, _db_error
    try:
        from . import models  # noqa: F401
        eng = get_engine()
        Base.metadata.create_all(bind=eng)
        _db_ready = True
        _db_error = None
        return True, None
    except Exception as e:
        _db_ready = False
        _db_error = str(e)
        return False, str(e)


def get_db():
    """
    Dependency — يعيد جلسة قاعدة بيانات.
    إن كانت القاعدة غير متاحة → يرفع HTTPException 503.
    """
    from fastapi import HTTPException

    if not _db_ready:
        # نحاول مرة أخرى (ربما عادت القاعدة)
        ok, err = check_connection()
        if not ok:
            raise HTTPException(
                status_code=503,
                detail=f"قاعدة البيانات غير متاحة: {err}",
            )

    SessionLocal = get_session_factory()
    if SessionLocal is None:
        raise HTTPException(status_code=503, detail="قاعدة البيانات غير متاحة")

    db = SessionLocal()
    try:
        yield db
    except OperationalError as e:
        raise HTTPException(
            status_code=503,
            detail=f"خطأ في قاعدة البيانات: {e}",
        )
    finally:
        db.close()
