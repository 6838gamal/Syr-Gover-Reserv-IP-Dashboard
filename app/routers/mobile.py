"""نقاط النهاية التي يتصل بها تطبيق Android."""
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..schemas import SubscriptionStatusResponse, ConfigResponse
from ..services import vpn_service


router = APIRouter(prefix="/api", tags=["SY VPN Mobile"])


def verify_mobile_key(x_api_key: Optional[str] = Header(None)):
    if not settings.mobile_api_key:
        return
    if not x_api_key or x_api_key != settings.mobile_api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")


@router.post(
    "/subscription/register",
    response_model=dict,
    dependencies=[Depends(verify_mobile_key)],
)
def register_device(
    device_id: str = Query(..., description="معرّف الجهاز الفريد (UUID)"),
    db: Session = Depends(get_db),
):
    """تسجيل جهاز جديد بحالة pending (idempotent).

    - إن كان الجهاز موجوداً: يُعيده كما هو دون تعديل.
    - إن لم يكن موجوداً: يُنشئ سجلاً جديداً بحالة pending.
    - لا يُولّد code — المدير يُولّده عند الموافقة.
    """
    sub = vpn_service.ensure_subscription(db, device_id)
    return {
        "ok": True,
        "device_id": sub.device_id,
        "status": sub.status,
    }


@router.get(
    "/subscription/status",
    response_model=SubscriptionStatusResponse,
    dependencies=[Depends(verify_mobile_key)],
)
def subscription_status(
    device_id: str = Query(..., description="معرّف الجهاز الفريد (UUID)"),
    db: Session = Depends(get_db),
):
    return vpn_service.resolve_status(db, device_id)


@router.get(
    "/config",
    response_model=ConfigResponse,
    dependencies=[Depends(verify_mobile_key)],
)
def get_config(
    device_id: str = Query(..., description="معرّف الجهاز الفريد (UUID)"),
    db: Session = Depends(get_db),
):
    return vpn_service.resolve_config(db, device_id)
