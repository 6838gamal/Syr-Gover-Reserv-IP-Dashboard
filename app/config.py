"""إعدادات الخادم — تُقرأ من متغيرات البيئة."""
import os


class Settings:
    # ── قاعدة البيانات ──────────────────────────────────────
    # إن كان DATABASE_URL فارغاً أو غير مضبوط → SQLite محلي.
    database_url: str = (
        os.getenv("DATABASE_URL", "").strip()
        or "sqlite:///./sy_vpn.db"
    )

    # ── التشفير ─────────────────────────────────────────────
    vpn_shared_secret: str = os.getenv("VPN_SHARED_SECRET", "").strip()

    # ── مفاتيح API ──────────────────────────────────────────
    mobile_api_key: str = os.getenv("MOBILE_API_KEY", "").strip()
    admin_api_key: str = os.getenv("ADMIN_API_KEY", "").strip()

    # ── المهلات ─────────────────────────────────────────────
    request_timeout_sec: int = int(os.getenv("REQUEST_TIMEOUT_SEC", "15"))


settings = Settings()
