"""نقاط نهاية لوحة الإدارة."""
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..schemas import (
    ConfigCreate,
    ConfigUpdate,
    ConfigOut,
    SubscriptionCreate,
    SubscriptionOut,
    SubscriptionUpdate,
)
from ..services import vpn_service


router = APIRouter(prefix="/api/admin/vpn", tags=["SY VPN Admin"])


def verify_admin_key(x_admin_key: Optional[str] = Header(None)):
    if not settings.admin_api_key:
        return
    if not x_admin_key or x_admin_key != settings.admin_api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Key")


# ── Configs ─────────────────────────────────────────────────

@router.post("/configs", response_model=dict, dependencies=[Depends(verify_admin_key)])
def create_config(data: ConfigCreate, db: Session = Depends(get_db)):
    cfg = vpn_service.create_config(db, data)
    return {"id": cfg.id, "name": cfg.name}


@router.get("/configs", response_model=dict, dependencies=[Depends(verify_admin_key)])
def list_configs(db: Session = Depends(get_db)):
    items = vpn_service.list_configs(db)
    return {"items": [ConfigOut.model_validate(c).model_dump() for c in items]}


@router.get("/configs/{config_id}", response_model=ConfigOut, dependencies=[Depends(verify_admin_key)])
def get_config(config_id: int, db: Session = Depends(get_db)):
    cfg = vpn_service.get_config(db, config_id)
    if not cfg:
        raise HTTPException(status_code=404, detail="الإعدادات غير موجودة")
    return cfg


@router.put("/configs/{config_id}", response_model=dict, dependencies=[Depends(verify_admin_key)])
def update_config(config_id: int, data: ConfigUpdate, db: Session = Depends(get_db)):
    cfg = vpn_service.update_config(db, config_id, data)
    if not cfg:
        raise HTTPException(status_code=404, detail="الإعدادات غير موجودة")
    return {"ok": True, "id": cfg.id}


@router.delete("/configs/{config_id}", response_model=dict, dependencies=[Depends(verify_admin_key)])
def delete_config(config_id: int, db: Session = Depends(get_db)):
    ok = vpn_service.delete_config(db, config_id)
    if not ok:
        raise HTTPException(status_code=404, detail="الإعدادات غير موجودة")
    return {"ok": True}


# ── Subscriptions ───────────────────────────────────────────

@router.post("/subscriptions", response_model=dict, dependencies=[Depends(verify_admin_key)])
def upsert_subscription(data: SubscriptionCreate, db: Session = Depends(get_db)):
    sub = vpn_service.upsert_subscription(db, data)
    return {"ok": True, "code": sub.code, "status": sub.status}


@router.put("/subscriptions/{code}", response_model=dict, dependencies=[Depends(verify_admin_key)])
def update_subscription(
    code: str,
    data: SubscriptionUpdate,
    db: Session = Depends(get_db),
):
    """تحديث كود اشتراك — config_id / status / expires_at / message."""
    sub = vpn_service.update_subscription(db, code, data)
    if not sub:
        raise HTTPException(status_code=404, detail="الكود غير موجود")
    return {"ok": True, "code": sub.code, "status": sub.status}


@router.post("/subscriptions/{code}/approve", response_model=dict, dependencies=[Depends(verify_admin_key)])
def approve_subscription(
    code: str,
    config_id: Optional[int] = None,
    expires_at: Optional[str] = None,
    db: Session = Depends(get_db),
):
    sub = vpn_service.approve_subscription(db, code, config_id, expires_at)
    if not sub:
        raise HTTPException(status_code=404, detail="الكود غير موجود")
    return {"ok": True, "code": sub.code, "status": sub.status}


@router.post("/subscriptions/{code}/reject", response_model=dict, dependencies=[Depends(verify_admin_key)])
def reject_subscription(code: str, db: Session = Depends(get_db)):
    sub = vpn_service.reject_subscription(db, code)
    if not sub:
        raise HTTPException(status_code=404, detail="الكود غير موجود")
    return {"ok": True, "code": sub.code, "status": sub.status}


@router.get("/subscriptions", response_model=dict, dependencies=[Depends(verify_admin_key)])
def list_subscriptions(db: Session = Depends(get_db)):
    items = vpn_service.list_subscriptions(db)
    return {"items": [SubscriptionOut.model_validate(s).model_dump() for s in items]}


@router.get("/subscriptions/{code}", response_model=SubscriptionOut, dependencies=[Depends(verify_admin_key)])
def get_subscription(code: str, db: Session = Depends(get_db)):
    sub = vpn_service.get_subscription(db, code)
    if not sub:
        raise HTTPException(status_code=404, detail="الكود غير موجود")
    return sub


@router.delete("/subscriptions/{code}", response_model=dict, dependencies=[Depends(verify_admin_key)])
def delete_subscription(code: str, db: Session = Depends(get_db)):
    ok = vpn_service.delete_subscription(db, code)
    if not ok:
        raise HTTPException(status_code=404, detail="الكود غير موجود")
    return {"ok": True}
