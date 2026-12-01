from datetime import datetime, timezone
import random
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def default_initial_sold_count() -> int:
    """为首次创建的商品生成 50~100 之间的随机初始已售数量。"""
    return random.randint(50, 100)


def utc_now() -> datetime:
    """Return current UTC timestamp with timezone info."""
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """Store timestamps in SQLite and always restore UTC-aware datetimes."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    def process_result_value(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class Product(Base):
    """Sellable AI recharge product."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(60), default="AI 会员代充", nullable=False)
    badge: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    price_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    stock: Mapped[int] = mapped_column(Integer, default=-1, nullable=False)
    sold_count: Mapped[int] = mapped_column(Integer, default=default_initial_sold_count, nullable=False)
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    form_fields: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, onupdate=utc_now, nullable=False)


class Order(Base):
    """Customer recharge order with screenshot proof and queue state."""

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_no: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    query_token: Mapped[str] = mapped_column(String(32), nullable=False)

    product_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    product_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unit_price_cents_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    total_price_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_minutes_snapshot: Mapped[int] = mapped_column(Integer, default=5, nullable=False)

    payment_method: Mapped[str] = mapped_column(String(20), nullable=False)
    trade_no: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    screenshot_filename: Mapped[str] = mapped_column(String(120), nullable=False)

    # Stored as [{"key": str, "label": str, "value": str, "sensitive": bool}]
    form_entries: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    contact_info: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    customer_remark: Mapped[str] = mapped_column(String(500), default="", nullable=False)

    # pending_verify | queued | processing | completed | rejected
    status: Mapped[str] = mapped_column(String(24), index=True, default="pending_verify", nullable=False)
    admin_remark: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    desensitized_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    client_ip: Mapped[str] = mapped_column(String(64), default="", nullable=False)

    created_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True, default=utc_now, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class ShopSetting(Base):
    """Singleton store configuration table."""

    __tablename__ = "shop_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    shop_name: Mapped[str] = mapped_column(String(100), default="AI 极速充值小站", nullable=False)
    announcement: Mapped[str] = mapped_column(
        Text,
        default="支持支付宝 / 微信扫码付款，提交截图和单号后自动计算前方排队人数与预计时间。",
        nullable=False,
    )
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    business_hours_text: Mapped[str] = mapped_column(String(120), default="09:00 - 23:30", nullable=False)
    default_minutes_per_order: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    buffer_minutes: Mapped[int] = mapped_column(Integer, default=2, nullable=False)

    alipay_qr_filename: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    wechat_pay_qr_filename: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    cs_wechat_qr_filename: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    cs_wechat_id: Mapped[str] = mapped_column(String(80), default="", nullable=False)

    auto_desensitize_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    push_provider: Mapped[str] = mapped_column(String(30), default="none", nullable=False)
    push_config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
