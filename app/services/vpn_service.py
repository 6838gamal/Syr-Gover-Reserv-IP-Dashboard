"""منطق الأعمال — إدارة الإعدادات والاشتراكات."""
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc

from ..models import VpnConfig, VpnSubscription
from ..schemas import ConfigCreate, ConfigUpdate, SubscriptionCreate
from .crypto_service import encrypt_text


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_code(code: str) -> str:
    return (code or "").strip().upper()


def _parse_dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    s = value.strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


# ── Configs ─────────────────────────────────────────────────

def create_config(db: Session, data: ConfigCreate) -> VpnConfig:
    cfg = VpnConfig(
        name=data.name,
        private_key=data.private_key,
        address=data.address,
        dns=data.dns,
        mtu=data.mtu,
        peer_public_key=data.peer_public_key,
        endpoint=data.endpoint,
        allowed_ips=data.allowed_ips,
        persistent_keepalive=data.persistent_keepalive,
    )
    db.add(cfg)
    db.commit()
    db.refresh(cfg)
    return cfg


def list_configs(db: Session) -> list[VpnConfig]:
    return db.query(VpnConfig).order_by(desc(VpnConfig.id)).all()


def get_config(db: Session, config_id: int) -> Optional[VpnConfig]:
    return db.query(VpnConfig).filter(VpnConfig.id == config_id).first()


def update_config(db: Session, config_id: int, data: ConfigUpdate) -> Optional[VpnConfig]:
    cfg = get_config(db, config_id)
    if not cfg:
        return None
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(cfg, field, value)
    db.commit()
    db.refresh(cfg)
    return cfg


def delete_config(db: Session, config_id: int) -> bool:
    cfg = get_config(db, config_id)
    if not cfg:
        return False
    db.delete(cfg)
    db.commit()
    return True


# ── Subscriptions ───────────────────────────────────────────

def upsert_subscription(db: Session, data: SubscriptionCreate) -> VpnSubscription:
    code = _normalize_code(data.code)
    expires = _parse_dt(data.expires_at)
    now = _now()

    sub = db.query(VpnSubscription).filter(VpnSubscription.code == code).first()
    if sub:
        sub.config_id = data.config_id
        sub.status = data.status
        sub.expires_at = expires
        sub.message = data.message
        sub.updated_at = now
    else:
        sub = VpnSubscription(
            code=code,
            config_id=data.config_id,
            status=data.status,
            requested_at=now,
            approved_at=now if data.status == "approved" else None,
            expires_at=expires,
            message=data.message,
            created_at=now,
            updated_at=now,
        )
        db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


def ensure_subscription(db: Session, code: str) -> VpnSubscription:
    """يُعيد الاشتراك إن وُجد، أو يُنشئه بحالة pending إن لم يوجد.

    Idempotent: استدعاؤها عدة مرات بنفس الكود آمن.
    """
    normalized = _normalize_code(code)
    sub = db.query(VpnSubscription).filter(VpnSubscription.code == normalized).first()
    if sub:
        return sub

    now = _now()
    sub = VpnSubscription(
        code=normalized,
        config_id=None,
        status="pending",
        requested_at=now,
        approved_at=None,
        expires_at=None,
        message=None,
        created_at=now,
        updated_at=now,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


def list_subscriptions(db: Session) -> list[VpnSubscription]:
    return db.query(VpnSubscription).order_by(desc(VpnSubscription.updated_at)).all()


def get_subscription(db: Session, code: str) -> Optional[VpnSubscription]:
    return db.query(VpnSubscription).filter(VpnSubscription.code == _normalize_code(code)).first()


def update_subscription(
    db: Session,
    code: str,
    data,   # SubscriptionUpdate
) -> Optional[VpnSubscription]:
    """تحديث كود اشتراك — الحقول المُرسلة فقط."""
    sub = get_subscription(db, code)
    if not sub:
        return None

    now = _now()
    fields = data.model_dump(exclude_unset=True)

    if "config_id" in fields:
        sub.config_id = fields["config_id"]

    if "status" in fields and fields["status"] is not None:
        sub.status = fields["status"]
        if fields["status"] == "approved" and sub.approved_at is None:
            sub.approved_at = now

    if "expires_at" in fields:
        # None صريح → امسح التاريخ
        sub.expires_at = _parse_dt(fields["expires_at"])

    if "message" in fields and fields["message"] is not None:
        sub.message = fields["message"]

    sub.updated_at = now
    db.commit()
    db.refresh(sub)
    return sub


def approve_subscription(
    db: Session,
    code: str,
    config_id: Optional[int] = None,
    expires_at: Optional[str] = None,
) -> Optional[VpnSubscription]:
    sub = get_subscription(db, code)
    if not sub:
        return None
    now = _now()
    sub.status = "approved"
    if sub.approved_at is None:
        sub.approved_at = now
    if config_id is not None:
        sub.config_id = config_id
    expires = _parse_dt(expires_at)
    if expires is not None:
        sub.expires_at = expires
    sub.updated_at = now
    db.commit()
    db.refresh(sub)
    return sub


def reject_subscription(db: Session, code: str) -> Optional[VpnSubscription]:
    sub = get_subscription(db, code)
    if not sub:
        return None
    sub.status = "rejected"
    sub.updated_at = _now()
    db.commit()
    db.refresh(sub)
    return sub


def delete_subscription(db: Session, code: str) -> bool:
    sub = get_subscription(db, code)
    if not sub:
        return False
    db.delete(sub)
    db.commit()
    return True


# ── Mobile ──────────────────────────────────────────────────

def resolve_status(db: Session, code: str) -> dict:
    sub = get_subscription(db, code)
    if not sub:
        raise HTTPException(status_code=404, detail="لا توجد بيانات اشتراك")

    now = _now()
    status = (sub.status or "pending").lower()
    expires = sub.expires_at
    if expires and expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)

    if status == "approved" and expires and now >= expires:
        status = "expired"

    return {
        "status": status,
        "message": sub.message or "",
        "approvedAt": _iso(sub.approved_at),
        "expiresAt": _iso(expires),
    }


def resolve_config(db: Session, code: str) -> dict:
    sub = get_subscription(db, code)
    if not sub:
        raise HTTPException(status_code=404, detail="لا توجد بيانات اشتراك")

    status = (sub.status or "pending").lower()
    if status != "approved":
        raise HTTPException(status_code=403, detail="الاشتراك غير مفعّل")

    now = _now()
    expires = sub.expires_at
    if expires and expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires and now >= expires:
        raise HTTPException(status_code=403, detail="انتهت صلاحية الاشتراك")

    if not sub.config_id:
        raise HTTPException(status_code=404, detail="لا توجد إعدادات مرتبطة بالكود")

    cfg = get_config(db, sub.config_id)
    if not cfg:
        raise HTTPException(status_code=404, detail="لا توجد إعدادات مرتبطة بالكود")

    conf_text = cfg.to_conf_text()
    return encrypt_text(conf_text, _normalize_code(code))
