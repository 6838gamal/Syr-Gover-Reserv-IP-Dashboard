"""خدمة التشفير — AES-256-GCM بمفتاح SHA256(device_id|sharedSecret)."""
import os
import base64
import hashlib

from fastapi import HTTPException

from ..config import settings


def derive_key(device_id: str) -> bytes:
    if not settings.vpn_shared_secret:
        raise HTTPException(
            status_code=500,
            detail="VPN_SHARED_SECRET غير مضبوط في البيئة",
        )
    return hashlib.sha256(
        f"{device_id}|{settings.vpn_shared_secret}".encode("utf-8")
    ).digest()


def encrypt_text(plain: str, device_id: str) -> dict:
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="مكتبة cryptography غير مثبتة على الخادم",
        )

    key = derive_key(device_id)
    iv = os.urandom(12)
    ct_and_tag = AESGCM(key).encrypt(iv, plain.encode("utf-8"), None)
    return {
        "ciphertext": base64.b64encode(ct_and_tag).decode("ascii"),
        "iv": base64.b64encode(iv).decode("ascii"),
    }
