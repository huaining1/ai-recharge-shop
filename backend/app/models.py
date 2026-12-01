from datetime import datetime, timezone
import random
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
)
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
    # 代理归属与分销结算快照（直营订单 agent_id 为空）
    agent_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    agent_name_snapshot: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    agent_slug_snapshot: Mapped[str] = mapped_column(String(50), default="", nullable=False)

    product_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unit_price_cents_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    total_price_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    cost_unit_price_cents_snapshot: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_total_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    profit_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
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


class Agent(Base):
    """分销代理商表：支持独立分站链接、自由定价、自有收款码与预充成本余额。"""

    __tablename__ = "agents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    # 分站访问后缀，例如 xiaoming -> /s/xiaoming
    slug: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    shop_name: Mapped[str] = mapped_column(String(100), nullable=False)
    announcement: Mapped[str] = mapped_column(
        Text,
        default="欢迎自助下单！付款后请上传截图与转账单号，提交即可查看总站实时排队进度。",
        nullable=False,
    )
    contact_wechat: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    apply_remark: Mapped[str] = mapped_column(String(500), default="", nullable=False)

    # 状态：pending（待审核）| active（已开通）| rejected（已拒绝）| disabled（已停用）
    status: Mapped[str] = mapped_column(String(20), index=True, default="pending", nullable=False)
    review_remark: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    # 代理预充成本余额（单位：分），每单按总站商品成本价自动扣减
    balance_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    alipay_qr_filename: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    wechat_pay_qr_filename: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    cs_wechat_qr_filename: Mapped[str] = mapped_column(String(120), default="", nullable=False)

    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, onupdate=utc_now, nullable=False)


class AgentProductPrice(Base):
    """代理分站商品定价表：记录各代理对每个商品的自定义售价与上架开关。"""

    __tablename__ = "agent_product_prices"
    __table_args__ = (UniqueConstraint("agent_id", "product_id", name="uq_agent_product"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # 代理自定义零售价（分），可高于或低于总站成本价
    sale_price_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, onupdate=utc_now, nullable=False)


class AgentBalanceLog(Base):
    """代理预充余额资金流水表：记录总站加款、下单扣成本、驳回退回及人工调账。"""

    __tablename__ = "agent_balance_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    change_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    # topup（总站加款）| adjust（余额调整）| order_deduct（下单扣成本）| order_refund（驳回退回成本）
    action_type: Mapped[str] = mapped_column(String(30), nullable=False)
    related_order_no: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    remark: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True, default=utc_now, nullable=False)
