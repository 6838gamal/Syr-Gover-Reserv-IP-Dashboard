"""جداول قاعدة البيانات — SQLAlchemy."""
from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import relationship

from .database import Base


class VpnConfig(Base):
    """إعدادات WireGuard — حقول منفصلة تطابق VpnConfig في التطبيق."""
    __tablename__ = "vpn_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), nullable=False)
    private_key = Column(Text, nullable=False)
    address = Column(String(128), nullable=False)
    dns = Column(String(128), nullable=False, default="1.1.1.1")
    mtu = Column(Integer, nullable=False, default=1280)
    peer_public_key = Column(Text, nullable=False)
    endpoint = Column(String(256), nullable=False)
    allowed_ips = Column(String(256), nullable=False, default="0.0.0.0/0, ::/0")
    persistent_keepalive = Column(Integer, nullable=False, default=25)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    subscriptions = relationship("VpnSubscription", back_populates="config")

    def to_conf_text(self) -> str:
        """يبني نص .conf بصيغة wg-quick."""
        return (
            "[Interface]\n"
            f"PrivateKey = {self.private_key}\n"
            f"Address = {self.address}\n"
            f"DNS = {self.dns}\n"
            f"MTU = {self.mtu}\n"
            "\n"
            "[Peer]\n"
            f"PublicKey = {self.peer_public_key}\n"
            f"Endpoint = {self.endpoint}\n"
            f"AllowedIPs = {self.allowed_ips}\n"
            f"PersistentKeepalive = {self.persistent_keepalive}\n"
        )


class VpnSubscription(Base):
    """أجهزة مسجّلة — كل جهاز له device_id فريد، وكود اشتراك (code) يُولّد عند الموافقة."""
    __tablename__ = "vpn_subscriptions"

    # ✅ معرّف الجهاز — يُرسله التطبيق تلقائياً (المفتاح الأساسي)
    device_id = Column(String(64), primary_key=True)

    # ✅ كود الاشتراك — يُولّده المدير عند الموافقة (فريد، لكن nullable)
    code = Column(String(64), unique=True, index=True, nullable=True)

    config_id = Column(Integer, ForeignKey("vpn_configs.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(32), nullable=False, default="pending")
    requested_at = Column(DateTime, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    message = Column(Text, nullable=True, default="")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    config = relationship("VpnConfig", back_populates="subscriptions")


Index("idx_vpn_subscriptions_status", VpnSubscription.status)
Index("idx_vpn_subscriptions_updated", VpnSubscription.updated_at.desc())
