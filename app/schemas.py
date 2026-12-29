"""Pydantic schemas — الطلبات والاستجابات."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ═══════════════════════════════════════════════════════════
#  Mobile API
# ═══════════════════════════════════════════════════════════

class SubscriptionStatusResponse(BaseModel):
    status: str
    code: Optional[str] = None          # ✅ كود الاشتراك (يُرسل عند الموافقة)
    message: str = ""
    approvedAt: Optional[str] = None
    expiresAt: Optional[str] = None


class ConfigResponse(BaseModel):
    ciphertext: str
    iv: str


# ═══════════════════════════════════════════════════════════
#  Admin API — Configs
# ═══════════════════════════════════════════════════════════

class ConfigCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    private_key: str = Field(..., min_length=1)
    address: str = Field(..., min_length=1)
    dns: str = Field(default="1.1.1.1")
    mtu: int = Field(default=1280, ge=576, le=1500)
    peer_public_key: str = Field(..., min_length=1)
    endpoint: str = Field(..., min_length=1)
    allowed_ips: str = Field(default="0.0.0.0/0, ::/0")
    persistent_keepalive: int = Field(default=25, ge=0, le=65535)


class ConfigUpdate(BaseModel):
    name: Optional[str] = None
    private_key: Optional[str] = None
    address: Optional[str] = None
    dns: Optional[str] = None
    mtu: Optional[int] = None
    peer_public_key: Optional[str] = None
    endpoint: Optional[str] = None
    allowed_ips: Optional[str] = None
    persistent_keepalive: Optional[int] = None


class ConfigOut(BaseModel):
    id: int
    name: str
    private_key: str
    address: str
    dns: str
    mtu: int
    peer_public_key: str
    endpoint: str
    allowed_ips: str
    persistent_keepalive: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ═══════════════════════════════════════════════════════════
#  Admin API — Subscriptions
# ═══════════════════════════════════════════════════════════

class SubscriptionCreate(BaseModel):
    """إنشاء/تحديث جهاز — المدير يُدخل device_id (مطلوب) و code (اختياري)."""
    device_id: str = Field(..., min_length=1, max_length=64)
    code: Optional[str] = Field(default=None, max_length=64)
    config_id: Optional[int] = None
    status: str = Field(default="pending", pattern="^(pending|approved|rejected)$")
    expires_at: Optional[str] = None
    message: str = ""


class SubscriptionUpdate(BaseModel):
    """تحديث جهاز — كل الحقول اختيارية."""
    code: Optional[str] = Field(default=None, max_length=64)
    config_id: Optional[int] = None
    status: Optional[str] = Field(
        default=None,
        pattern="^(pending|approved|rejected)$",
    )
    expires_at: Optional[str] = None
    message: Optional[str] = None


class SubscriptionOut(BaseModel):
    device_id: str
    code: Optional[str]
    status: str
    config_id: Optional[int]
    requested_at: Optional[datetime]
    approved_at: Optional[datetime]
    expires_at: Optional[datetime]
    message: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
