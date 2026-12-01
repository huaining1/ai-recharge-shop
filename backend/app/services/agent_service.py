from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Agent, AgentBalanceLog, AgentProductPrice, Order, Product, ShopSetting
from app.schemas import AgentProfileOut, OrderAgentOut
from app.services.queue_service import calculate_order_queue_info

# 保留路由关键字，防止代理分站路径冲突
RESERVED_AGENT_SLUGS = frozenset(
    {
        "admin",
        "agent",
        "api",
        "assets",
        "checkout",
        "docs",
        "health",
        "login",
        "media",
        "openapi",
        "public",
        "redoc",
        "register",
        "s",
        "static",
        "track",
    }
)


def qr_url(filename: str) -> str | None:
    """将收款码/客服码文件名拼接为公开访问 URL。"""
    return f"/api/media/qrcodes/{filename}" if filename else None


def validate_agent_slug(slug: str) -> str:
    """校验代理分站后缀，拦截系统保留字。"""
    normalized = (slug or "").strip().lower()
    if normalized in RESERVED_AGENT_SLUGS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该分站标识为系统保留关键字，请更换其他英文或数字标识",
        )
    return normalized


def get_active_agent_by_slug(db: Session, slug: str) -> Agent:
    """根据分站后缀获取已激活的代理账号，未找到或未激活时返回明确错误。"""
    normalized = (slug or "").strip().lower()
    agent = db.scalar(select(Agent).where(Agent.slug == normalized))
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="该代理分站不存在")
    if agent.status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="该代理分站暂未开通或已暂停营业")
    return agent


def get_agent_product_config(db: Session, agent_id: int, product: Product) -> tuple[int, bool]:
    """返回代理针对指定商品的（实际售价分值, 是否在分站上架）。未单独配置时默认等于成本价且上架。"""
    custom = db.scalar(
        select(AgentProductPrice).where(
            AgentProductPrice.agent_id == agent_id,
            AgentProductPrice.product_id == product.id,
        )
    )
    if custom is None:
        return product.price_cents, True
    return custom.sale_price_cents, custom.is_enabled


def deduct_agent_balance_atomic(
    db: Session,
    agent_id: int,
    cost_cents: int,
    action_type: str,
    related_order_no: str = "",
    remark: str = "",
    require_active: bool = True,
) -> Agent:
    """原子扣减代理预充成本余额并写入资金流水；余额不足时抛出 400。"""
    if cost_cents < 0:
        raise ValueError("cost_cents 必须为非负整数")

    conditions = [Agent.id == agent_id, Agent.balance_cents >= cost_cents]
    if require_active:
        conditions.append(Agent.status == "active")

    res = db.execute(
        update(Agent).where(*conditions).values(balance_cents=Agent.balance_cents - cost_cents)
    )
    if res.rowcount != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="当前分站可用发货额度不足（请联系分站客服或由代理向总站充值后再提交）",
        )

    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="代理账号不存在")
    db.refresh(agent)

    db.add(
        AgentBalanceLog(
            agent_id=agent.id,
            change_cents=-cost_cents,
            balance_after_cents=agent.balance_cents,
            action_type=action_type,
            related_order_no=related_order_no,
            remark=remark,
        )
    )
    return agent


def add_agent_balance_atomic(
    db: Session,
    agent_id: int,
    change_cents: int,
    action_type: str,
    related_order_no: str = "",
    remark: str = "",
) -> Agent:
    """原子增加或调整代理余额并写入资金流水。"""
    if change_cents < 0:
        return deduct_agent_balance_atomic(
            db=db,
            agent_id=agent_id,
            cost_cents=-change_cents,
            action_type=action_type,
            related_order_no=related_order_no,
            remark=remark,
            require_active=False,
        )

    res = db.execute(
        update(Agent)
        .where(Agent.id == agent_id)
        .values(balance_cents=Agent.balance_cents + change_cents)
    )
    if res.rowcount != 1:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="代理账号不存在")

    agent = db.get(Agent, agent_id)
    assert agent is not None
    db.refresh(agent)

    db.add(
        AgentBalanceLog(
            agent_id=agent.id,
            change_cents=change_cents,
            balance_after_cents=agent.balance_cents,
            action_type=action_type,
            related_order_no=related_order_no,
            remark=remark,
        )
    )
    return agent


def adjust_agent_balance_for_order_transition(
    db: Session,
    order: Order,
    prev_status: str,
    next_status: str,
) -> None:
    """当总站驳回代理订单或从驳回恢复时，自动退还或重新扣除代理的成本余额。"""
    if order.agent_id is None or order.cost_total_cents <= 0:
        return

    if prev_status != "rejected" and next_status == "rejected":
        add_agent_balance_atomic(
            db=db,
            agent_id=order.agent_id,
            change_cents=order.cost_total_cents,
            action_type="order_refund",
            related_order_no=order.order_no,
            remark=f"订单 {order.order_no} 被驳回，自动退回供货成本",
        )
    elif prev_status == "rejected" and next_status != "rejected":
        deduct_agent_balance_atomic(
            db=db,
            agent_id=order.agent_id,
            cost_cents=order.cost_total_cents,
            action_type="order_deduct",
            related_order_no=order.order_no,
            remark=f"订单 {order.order_no} 从驳回状态恢复，重新扣除供货成本",
            require_active=False,
        )


def build_agent_profile_out(agent: Agent) -> AgentProfileOut:
    """构造代理个人资料与收款码响应对象。"""
    return AgentProfileOut(
        id=agent.id,
        username=agent.username,
        slug=agent.slug,
        shop_name=agent.shop_name,
        announcement=agent.announcement,
        contact_wechat=agent.contact_wechat,
        status=agent.status,
        balance_cents=agent.balance_cents,
        alipay_qr_url=qr_url(agent.alipay_qr_filename),
        wechat_pay_qr_url=qr_url(agent.wechat_pay_qr_filename),
        cs_wechat_qr_url=qr_url(agent.cs_wechat_qr_filename),
        created_at=agent.created_at,
    )


def build_agent_order_out(db: Session, order: Order, setting: ShopSetting) -> OrderAgentOut:
    """构造代理端订单脱敏视图，仅暴露订单号、商品、状态、成本/售价/利润与总站回执。"""
    queue_info = calculate_order_queue_info(db, order, setting)
    return OrderAgentOut(
        id=order.id,
        order_no=order.order_no,
        product_name_snapshot=order.product_name_snapshot,
        quantity=order.quantity,
        payment_method=order.payment_method,
        status=order.status,
        admin_remark=order.admin_remark,
        unit_price_cents_snapshot=order.unit_price_cents_snapshot,
        total_price_cents=order.total_price_cents,
        cost_unit_price_cents_snapshot=order.cost_unit_price_cents_snapshot,
        cost_total_cents=order.cost_total_cents,
        profit_cents=order.profit_cents,
        created_at=order.created_at,
        started_at=order.started_at,
        completed_at=order.completed_at,
        queue=queue_info,
    )
