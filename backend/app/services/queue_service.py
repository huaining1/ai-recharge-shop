import math
from datetime import timedelta
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models import Order, ShopSetting, utc_now
from app.schemas import QueueInfoOut


ACTIVE_QUEUE_STATUSES = ("pending_verify", "queued", "processing")


def _compute_eta_bounds(raw_minutes: int) -> tuple[int, int]:
    """Convert raw estimated minutes into a practical optimistic-to-safe interval."""
    if raw_minutes <= 0:
        return 0, 0
    low = max(1, math.floor(raw_minutes * 0.85))
    high = max(low + 2, math.ceil(raw_minutes * 1.2) + 2)
    return low, high


def _format_queue_message(status: str, ahead_count: int, eta_min: int, eta_max: int, setting: ShopSetting) -> str:
    if status == "completed":
        return "该订单已充值完成，感谢您的惠顾。"
    if status == "rejected":
        return "订单存在异常或已被驳回，请查看下方备注并添加客服微信处理。"
    if not setting.is_open:
        return f"店主当前休息中（营业时间：{setting.business_hours_text}），将在恢复营业后按排队顺序处理。"
    if status == "processing":
        return "您的订单正在加紧为您充值处理中，请稍候片刻。"
    if ahead_count == 0:
        return f"您排在最前方！即将开始处理，预计约 {eta_min} ~ {eta_max} 分钟完成。"
    return f"前面还有 {ahead_count} 单未处理，预计约 {eta_min} ~ {eta_max} 分钟内轮到处理。"


def calculate_order_queue_info(db: Session, order: Order, setting: ShopSetting) -> QueueInfoOut:
    """Compute real-time ahead count and estimated wait time for a specific order."""
    if order.status in ("completed", "rejected"):
        return QueueInfoOut(
            ahead_count=0,
            eta_min_minutes=0,
            eta_max_minutes=0,
            estimated_finish_at=None,
            is_open=setting.is_open,
            business_hours_text=setting.business_hours_text,
            queue_message=_format_queue_message(order.status, 0, 0, 0, setting),
        )

    if order.status == "processing":
        own_minutes = order.estimated_minutes_snapshot or setting.default_minutes_per_order
        eta_min, eta_max = _compute_eta_bounds(own_minutes)
        finish_at = (utc_now() + timedelta(minutes=eta_max)) if setting.is_open else None
        return QueueInfoOut(
            ahead_count=0,
            eta_min_minutes=eta_min,
            eta_max_minutes=eta_max,
            estimated_finish_at=finish_at,
            is_open=setting.is_open,
            business_hours_text=setting.business_hours_text,
            queue_message=_format_queue_message(order.status, 0, eta_min, eta_max, setting),
        )

    ahead_orders = db.scalars(
        select(Order).where(
            Order.status.in_(ACTIVE_QUEUE_STATUSES),
            or_(
                Order.created_at < order.created_at,
                and_(Order.created_at == order.created_at, Order.id < order.id),
            ),
        )
    ).all()

    ahead_count = len(ahead_orders)
    ahead_minutes = sum(
        (item.estimated_minutes_snapshot or setting.default_minutes_per_order)
        for item in ahead_orders
    )
    own_minutes = order.estimated_minutes_snapshot or setting.default_minutes_per_order
    raw_minutes = ahead_minutes + own_minutes + max(0, setting.buffer_minutes)
    eta_min, eta_max = _compute_eta_bounds(raw_minutes)
    finish_at = (utc_now() + timedelta(minutes=eta_max)) if setting.is_open else None

    return QueueInfoOut(
        ahead_count=ahead_count,
        eta_min_minutes=eta_min,
        eta_max_minutes=eta_max,
        estimated_finish_at=finish_at,
        is_open=setting.is_open,
        business_hours_text=setting.business_hours_text,
        queue_message=_format_queue_message(order.status, ahead_count, eta_min, eta_max, setting),
    )


def calculate_global_queue_summary(db: Session, setting: ShopSetting) -> tuple[int, int, int]:
    """Return (active_queue_count, new_order_eta_min, new_order_eta_max) for storefront banner."""
    active_orders = db.scalars(
        select(Order).where(Order.status.in_(ACTIVE_QUEUE_STATUSES))
    ).all()
    active_count = len(active_orders)
    ahead_minutes = sum(
        (item.estimated_minutes_snapshot or setting.default_minutes_per_order)
        for item in active_orders
    )
    raw_minutes = ahead_minutes + setting.default_minutes_per_order + max(0, setting.buffer_minutes)
    eta_min, eta_max = _compute_eta_bounds(raw_minutes)
    return active_count, eta_min, eta_max
