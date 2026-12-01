from collections import defaultdict
from datetime import timedelta
from threading import Lock
import time
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Order, Product, ShopSetting, utc_now


DEFAULT_DEMO_PRODUCTS = [
    {
        "name": "ChatGPT Plus 个人代充（月卡）",
        "category": "OpenAI / ChatGPT",
        "badge": "热销",
        "description": "官方正规渠道代充 1 个月 Plus 会员，支持老号续费或新号开通。",
        "price_cents": 15800,
        "stock": -1,
        "estimated_minutes": 5,
        "sort_order": 10,
        "form_fields": [
            {
                "key": "account",
                "label": "ChatGPT 登录邮箱",
                "type": "text",
                "required": True,
                "sensitive": False,
                "placeholder": "例如: name@gmail.com",
            },
            {
                "key": "password",
                "label": "登录密码（如谷歌授权请备注）",
                "type": "password",
                "required": True,
                "sensitive": True,
                "placeholder": "代充完成后支持自动脱敏清理",
            },
        ],
    },
    {
        "name": "Claude Pro 个人代充（月卡）",
        "category": "Anthropic / Claude",
        "badge": "人工稳充",
        "description": "官方正规卡代充 1 个月 Claude Pro，请提前确认账号可正常登录。",
        "price_cents": 16800,
        "stock": -1,
        "estimated_minutes": 6,
        "sort_order": 20,
        "form_fields": [
            {
                "key": "account",
                "label": "Claude 登录邮箱 / Session",
                "type": "text",
                "required": True,
                "sensitive": True,
                "placeholder": "填写登录邮箱或临时接码说明",
            },
        ],
    },
    {
        "name": "Cursor Pro 会员代充（月卡）",
        "category": "AI 编程工具",
        "badge": "程序员推荐",
        "description": "Cursor Pro 官方月度订阅代充，支持提供付款链接或账密代付。",
        "price_cents": 15500,
        "stock": -1,
        "estimated_minutes": 5,
        "sort_order": 30,
        "form_fields": [
            {
                "key": "account",
                "label": "Cursor 邮箱或 Stripe 支付链接",
                "type": "textarea",
                "required": True,
                "sensitive": True,
                "placeholder": "推荐复制 Cursor 结账页链接，无需提供密码",
            },
        ],
    },
]


def get_or_create_shop_setting(db: Session) -> ShopSetting:
    """Return singleton ShopSetting row, creating default if missing."""
    setting = db.get(ShopSetting, 1)
    if setting is None:
        setting = ShopSetting(id=1)
        db.add(setting)
        db.commit()
        db.refresh(setting)
    return setting


def seed_initial_data(db: Session) -> None:
    """Ensure default shop setting exists and populate demo products on first boot."""
    get_or_create_shop_setting(db)
    existing_product = db.scalar(select(Product.id).limit(1))
    if existing_product is None:
        for item in DEFAULT_DEMO_PRODUCTS:
            db.add(Product(**item))
        db.commit()


def desensitize_order_entries(order: Order) -> bool:
    """Replace sensitive entry values in an order with a masked placeholder."""
    changed = False
    new_entries = []
    for entry in (order.form_entries or []):
        copied = dict(entry)
        if copied.get("sensitive") and copied.get("value") != "***已清理***":
            copied["value"] = "***已清理***"
            changed = True
        new_entries.append(copied)

    if changed or order.desensitized_at is None:
        order.form_entries = new_entries
        order.desensitized_at = utc_now()
        return True
    return False


def desensitize_expired_orders(db: Session, hours: int) -> int:
    """Automatically scrub sensitive fields on completed orders older than `hours`."""
    if hours <= 0:
        return 0
    cutoff = utc_now() - timedelta(hours=hours)
    targets = db.scalars(
        select(Order).where(
            Order.status == "completed",
            Order.desensitized_at.is_(None),
            Order.completed_at.is_not(None),
            Order.completed_at <= cutoff,
        )
    ).all()

    count = 0
    for order in targets:
        if desensitize_order_entries(order):
            count += 1
    if count > 0:
        db.commit()
    return count


def mask_middle(text: str) -> str:
    """Mask middle characters of non-sensitive fields for public order lookup."""
    raw = (text or "").strip()
    if not raw:
        return ""
    if "@" in raw:
        local, domain = raw.split("@", 1)
        prefix = local[:2] if len(local) > 2 else local[:1]
        return f"{prefix}***@{domain}"
    if len(raw) <= 4:
        return raw[0] + "***"
    return f"{raw[:2]}***{raw[-2:]}"


def mask_entries_for_public(entries: list[dict]) -> list[dict]:
    """Protect sensitive credentials completely and lightly mask regular identifiers."""
    masked = []
    for entry in (entries or []):
        is_sensitive = bool(entry.get("sensitive"))
        val = str(entry.get("value") or "")
        display_val = "******（已加密保护）" if is_sensitive else mask_middle(val)
        masked.append(
            {
                "key": entry.get("key", ""),
                "label": entry.get("label", ""),
                "value": display_val,
                "sensitive": is_sensitive,
            }
        )
    return masked


class SlidingWindowRateLimiter:
    """Simple thread-safe in-memory per-IP rate limiter for order submission."""

    def __init__(self) -> None:
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    def allow(self, key: str, limit_per_minute: int) -> bool:
        if limit_per_minute <= 0:
            return True
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            recent = [t for t in self._hits[key] if t > cutoff]
            if len(recent) >= limit_per_minute:
                self._hits[key] = recent
                return False
            recent.append(now)
            self._hits[key] = recent
            return True

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


order_rate_limiter = SlidingWindowRateLimiter()
