from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth import (
    create_admin_token,
    hash_password,
    require_admin,
    require_admin_flexible,
    verify_admin_credentials,
)
from app.config import Settings, get_settings
from app.database import get_db
from app.models import (
    Agent,
    AgentBalanceLog,
    Order,
    Product,
    ShopSetting,
    default_initial_sold_count,
    utc_now,
)
from app.schemas import (
    AdminAgentBalanceAdjust,
    AdminAgentCreate,
    AdminAgentOut,
    AdminAgentStatusUpdate,
    AdminLoginRequest,
    AdminLoginResponse,
    AdminOrderStatsOut,
    AgentBalanceLogOut,
    FormEntryOut,
    OrderAdminOut,
    OrderStatusUpdate,
    ProductCreate,
    ProductOut,
    ProductUpdate,
    PushConfigSchema,
    PushTestResponse,
    ShopSettingsAdminOut,
    ShopSettingsUpdate,
)
from app.services.agent_service import (
    add_agent_balance_atomic,
    adjust_agent_balance_for_order_transition,
    validate_agent_slug,
)
from app.services.notify_service import (
    EffectivePushConfig,
    resolve_push_config,
    send_wechat_notification,
)
from app.services.queue_service import ACTIVE_QUEUE_STATUSES, calculate_order_queue_info
from app.services.shop_service import (
    desensitize_expired_orders,
    desensitize_order_entries,
    get_or_create_shop_setting,
)
from app.services.storage_service import (
    remove_file_quietly,
    safe_resolve_media_path,
    save_validated_image,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _qr_url(filename: str) -> str | None:
    return f"/api/media/qrcodes/{filename}" if filename else None


def _build_admin_order_out(db: Session, order: Order, setting: ShopSetting) -> OrderAdminOut:
    queue_info = calculate_order_queue_info(db, order, setting)
    entries = [FormEntryOut(**item) for item in (order.form_entries or [])]
    return OrderAdminOut(
        id=order.id,
        order_no=order.order_no,
        query_token=order.query_token,
        product_id=order.product_id,
        agent_id=order.agent_id,
        agent_name_snapshot=order.agent_name_snapshot,
        agent_slug_snapshot=order.agent_slug_snapshot,
        product_name_snapshot=order.product_name_snapshot,
        quantity=order.quantity,
        unit_price_cents_snapshot=order.unit_price_cents_snapshot,
        total_price_cents=order.total_price_cents,
        cost_unit_price_cents_snapshot=order.cost_unit_price_cents_snapshot,
        cost_total_cents=order.cost_total_cents,
        profit_cents=order.profit_cents,
        estimated_minutes_snapshot=order.estimated_minutes_snapshot,
        payment_method=order.payment_method,
        trade_no=order.trade_no,
        screenshot_url=f"/api/admin/screenshots/{order.screenshot_filename}",
        form_entries=entries,
        contact_info=order.contact_info,
        customer_remark=order.customer_remark,
        status=order.status,
        admin_remark=order.admin_remark,
        desensitized_at=order.desensitized_at,
        client_ip=order.client_ip,
        created_at=order.created_at,
        started_at=order.started_at,
        completed_at=order.completed_at,
        queue=queue_info,
    )


def _build_settings_out(setting: ShopSetting, env_settings: Settings) -> ShopSettingsAdminOut:
    eff = resolve_push_config(setting, env_settings)
    return ShopSettingsAdminOut(
        shop_name=setting.shop_name,
        announcement=setting.announcement,
        is_open=setting.is_open,
        business_hours_text=setting.business_hours_text,
        default_minutes_per_order=setting.default_minutes_per_order,
        buffer_minutes=setting.buffer_minutes,
        alipay_qr_url=_qr_url(setting.alipay_qr_filename),
        wechat_pay_qr_url=_qr_url(setting.wechat_pay_qr_filename),
        cs_wechat_qr_url=_qr_url(setting.cs_wechat_qr_filename),
        cs_wechat_id=setting.cs_wechat_id,
        auto_desensitize_hours=setting.auto_desensitize_hours,
        push_provider=eff.provider if eff.provider in ("none", "wxpusher", "serverchan", "wecom") else "none",
        push_config=PushConfigSchema(
            wxpusher_app_token=eff.wxpusher_app_token,
            wxpusher_uid=eff.wxpusher_uid,
            serverchan_sendkey=eff.serverchan_sendkey,
            wecom_webhook_url=eff.wecom_webhook_url,
            admin_base_url=eff.admin_base_url,
        ),
    )


@router.post("/login", response_model=AdminLoginResponse)
def admin_login(body: AdminLoginRequest, settings: Settings = Depends(get_settings)):
    if not verify_admin_credentials(body.username, body.password, settings):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号或密码错误")
    token = create_admin_token(body.username.strip(), settings)
    return AdminLoginResponse(
        access_token=token,
        expires_in_hours=settings.JWT_EXPIRE_HOURS,
        username=body.username.strip(),
    )


@router.get("/stats", response_model=AdminOrderStatsOut)
def get_admin_order_stats(
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rows = db.execute(select(Order.status, func.count(Order.id)).group_by(Order.status)).all()
    counts = {status_name: int(cnt) for status_name, cnt in rows}

    local_midnight = (
        datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    )
    today_orders_rows = db.execute(
        select(Order.status, Order.total_price_cents, Order.cost_total_cents, Order.agent_id).where(
            Order.created_at >= local_midnight
        )
    ).all()
    today_orders = len(today_orders_rows)
    today_completed = sum(1 for st, _, _, _ in today_orders_rows if st == "completed")
    # 总站营收口径：直营订单按实付金额，代理分站订单按总站供货成本金额
    today_revenue_cents = sum(
        (cost if (aid is not None or cost > 0) else total)
        for st, total, cost, aid in today_orders_rows
        if st != "rejected"
    )

    direct_orders = int(db.scalar(select(func.count(Order.id)).where(Order.agent_id.is_(None))) or 0)
    agent_orders = int(db.scalar(select(func.count(Order.id)).where(Order.agent_id.is_not(None))) or 0)
    pending_agents = int(db.scalar(select(func.count(Agent.id)).where(Agent.status == "pending")) or 0)

    pending_verify = counts.get("pending_verify", 0)
    queued = counts.get("queued", 0)
    processing = counts.get("processing", 0)
    completed = counts.get("completed", 0)
    rejected = counts.get("rejected", 0)

    return AdminOrderStatsOut(
        pending_verify=pending_verify,
        queued=queued,
        processing=processing,
        completed=completed,
        rejected=rejected,
        active_total=pending_verify + queued + processing,
        total_orders=sum(counts.values()),
        today_orders=today_orders,
        today_completed=today_completed,
        today_revenue_cents=today_revenue_cents,
        direct_orders=direct_orders,
        agent_orders=agent_orders,
        pending_agents=pending_agents,
    )


@router.get("/orders", response_model=list[OrderAdminOut])
def list_admin_orders(
    status_filter: str = Query(default="active"),
    source: str = Query(default="all"),
    q: str = Query(default=""),
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    setting = get_or_create_shop_setting(db)
    desensitize_expired_orders(db, setting.auto_desensitize_hours)

    stmt = select(Order)
    if status_filter == "active":
        stmt = stmt.where(Order.status.in_(ACTIVE_QUEUE_STATUSES))
    elif status_filter != "all":
        stmt = stmt.where(Order.status == status_filter)

    # 按订单来源筛选：all（全部）| direct（总站直营）| agent:<id> 或 agents（所有代理）
    if source == "direct":
        stmt = stmt.where(Order.agent_id.is_(None))
    elif source == "agents":
        stmt = stmt.where(Order.agent_id.is_not(None))
    elif source.startswith("agent:"):
        try:
            aid = int(source.split(":", 1)[1])
            stmt = stmt.where(Order.agent_id == aid)
        except ValueError:
            pass

    keyword = q.strip()
    if keyword:
        pattern = f"%{keyword}%"
        stmt = stmt.where(
            or_(
                Order.order_no.ilike(pattern),
                Order.trade_no.ilike(pattern),
                Order.product_name_snapshot.ilike(pattern),
                Order.contact_info.ilike(pattern),
                Order.agent_name_snapshot.ilike(pattern),
                Order.agent_slug_snapshot.ilike(pattern),
            )
        )

    if status_filter in ("active", "pending_verify", "queued", "processing"):
        stmt = stmt.order_by(Order.created_at.asc(), Order.id.asc())
    else:
        stmt = stmt.order_by(Order.created_at.desc(), Order.id.desc())

    orders = db.scalars(stmt.limit(300)).all()
    return [_build_admin_order_out(db, order, setting) for order in orders]


@router.patch("/orders/{order_id}/status", response_model=OrderAdminOut)
def update_order_status(
    order_id: int,
    body: OrderStatusUpdate,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订单不存在")

    prev_status = order.status
    next_status = body.status

    # 订单驳回时回退有限库存与已售数量；若从驳回状态恢复则重新扣减库存并补回销量
    if prev_status != "rejected" and next_status == "rejected" and order.product_id is not None:
        product = db.get(Product, order.product_id)
        if product is not None:
            if product.stock >= 0:
                product.stock += order.quantity
            product.sold_count = max(0, (product.sold_count or 0) - order.quantity)
    elif prev_status == "rejected" and next_status != "rejected" and order.product_id is not None:
        product = db.get(Product, order.product_id)
        if product is not None:
            if product.stock >= 0:
                if product.stock < order.quantity:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="商品库存不足，无法恢复该订单")
                product.stock -= order.quantity
            product.sold_count = (product.sold_count or 0) + order.quantity

    # 若为代理分站订单，驳回时退还代理余额，恢复时重新扣除成本余额
    adjust_agent_balance_for_order_transition(db, order, prev_status, next_status)

    order.status = next_status
    order.admin_remark = body.admin_remark.strip()

    now = utc_now()
    if next_status == "processing" and order.started_at is None:
        order.started_at = now
    if next_status == "completed":
        if order.started_at is None:
            order.started_at = now
        order.completed_at = now
    elif prev_status == "completed" and next_status != "completed":
        order.completed_at = None

    db.commit()
    db.refresh(order)
    setting = get_or_create_shop_setting(db)
    return _build_admin_order_out(db, order, setting)


@router.post("/orders/{order_id}/desensitize", response_model=OrderAdminOut)
def desensitize_order(
    order_id: int,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订单不存在")
    desensitize_order_entries(order)
    db.commit()
    db.refresh(order)
    setting = get_or_create_shop_setting(db)
    return _build_admin_order_out(db, order, setting)


@router.get("/screenshots/{filename}")
def get_admin_screenshot(
    filename: str,
    _admin: str = Depends(require_admin_flexible),
    settings: Settings = Depends(get_settings),
):
    file_path = safe_resolve_media_path(settings.screenshots_dir, filename)
    return FileResponse(file_path)


@router.get("/products", response_model=list[ProductOut])
def list_admin_products(_admin: str = Depends(require_admin), db: Session = Depends(get_db)):
    return db.scalars(select(Product).order_by(Product.sort_order.asc(), Product.id.asc())).all()


@router.post("/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    body: ProductCreate,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    product = Product(
        name=body.name.strip(),
        category=body.category.strip(),
        badge=body.badge.strip(),
        description=body.description.strip(),
        price_cents=body.price_cents,
        stock=body.stock,
        sold_count=body.sold_count if body.sold_count is not None else default_initial_sold_count(),
        estimated_minutes=body.estimated_minutes,
        form_fields=[f.model_dump() for f in body.form_fields],
        is_active=body.is_active,
        sort_order=body.sort_order,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.put("/products/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    body: ProductUpdate,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商品不存在")

    updates = body.model_dump(exclude_unset=True)
    if "form_fields" in updates and updates["form_fields"] is not None:
        updates["form_fields"] = [
            f.model_dump() if hasattr(f, "model_dump") else f for f in updates["form_fields"]
        ]
    for field_name, val in updates.items():
        if isinstance(val, str):
            val = val.strip()
        setattr(product, field_name, val)

    db.commit()
    db.refresh(product)
    return product


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: int,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商品不存在")
    db.delete(product)
    db.commit()


@router.get("/settings", response_model=ShopSettingsAdminOut)
def get_admin_settings(
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
    env_settings: Settings = Depends(get_settings),
):
    setting = get_or_create_shop_setting(db)
    return _build_settings_out(setting, env_settings)


@router.put("/settings", response_model=ShopSettingsAdminOut)
def update_admin_settings(
    body: ShopSettingsUpdate,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
    env_settings: Settings = Depends(get_settings),
):
    setting = get_or_create_shop_setting(db)
    setting.shop_name = body.shop_name
    setting.announcement = body.announcement
    setting.is_open = body.is_open
    setting.business_hours_text = body.business_hours_text
    setting.default_minutes_per_order = body.default_minutes_per_order
    setting.buffer_minutes = body.buffer_minutes
    setting.cs_wechat_id = body.cs_wechat_id
    setting.auto_desensitize_hours = body.auto_desensitize_hours
    setting.push_provider = body.push_provider
    setting.push_config = body.push_config.model_dump()
    db.commit()
    db.refresh(setting)
    return _build_settings_out(setting, env_settings)


@router.post("/settings/qrcode", response_model=ShopSettingsAdminOut)
async def upload_qrcode(
    qr_type: Literal["alipay", "wechat_pay", "cs_wechat"] = Form(...),
    file: UploadFile = File(...),
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
    env_settings: Settings = Depends(get_settings),
):
    max_bytes = env_settings.MAX_UPLOAD_MB * 1024 * 1024
    new_filename = await save_validated_image(
        upload=file,
        target_dir=env_settings.qrcodes_dir,
        max_bytes=max_bytes,
        max_dimension=1200,
    )

    setting = get_or_create_shop_setting(db)
    field_map = {
        "alipay": "alipay_qr_filename",
        "wechat_pay": "wechat_pay_qr_filename",
        "cs_wechat": "cs_wechat_qr_filename",
    }
    attr_name = field_map[qr_type]
    old_filename = getattr(setting, attr_name)
    setattr(setting, attr_name, new_filename)
    db.commit()
    db.refresh(setting)

    if old_filename and old_filename != new_filename:
        remove_file_quietly(env_settings.qrcodes_dir, old_filename)

    return _build_settings_out(setting, env_settings)


@router.delete("/settings/qrcode/{qr_type}", response_model=ShopSettingsAdminOut)
def delete_qrcode(
    qr_type: Literal["alipay", "wechat_pay", "cs_wechat"],
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
    env_settings: Settings = Depends(get_settings),
):
    setting = get_or_create_shop_setting(db)
    field_map = {
        "alipay": "alipay_qr_filename",
        "wechat_pay": "wechat_pay_qr_filename",
        "cs_wechat": "cs_wechat_qr_filename",
    }
    attr_name = field_map[qr_type]
    old_filename = getattr(setting, attr_name)
    setattr(setting, attr_name, "")
    db.commit()
    db.refresh(setting)
    if old_filename:
        remove_file_quietly(env_settings.qrcodes_dir, old_filename)
    return _build_settings_out(setting, env_settings)


class PushTestRequest(BaseModel):
    push_provider: Literal["none", "wxpusher", "serverchan", "wecom"] | None = None
    push_config: PushConfigSchema | None = None


@router.post("/settings/test-push", response_model=PushTestResponse)
async def test_wechat_push(
    body: PushTestRequest | None = None,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
    env_settings: Settings = Depends(get_settings),
):
    setting = get_or_create_shop_setting(db)
    eff = resolve_push_config(setting, env_settings)
    if body is not None:
        if body.push_provider is not None:
            eff.provider = body.push_provider
        if body.push_config is not None:
            eff = EffectivePushConfig(
                provider=eff.provider,
                wxpusher_app_token=(body.push_config.wxpusher_app_token or eff.wxpusher_app_token).strip(),
                wxpusher_uid=(body.push_config.wxpusher_uid or eff.wxpusher_uid).strip(),
                serverchan_sendkey=(body.push_config.serverchan_sendkey or eff.serverchan_sendkey).strip(),
                wecom_webhook_url=(body.push_config.wecom_webhook_url or eff.wecom_webhook_url).strip(),
                admin_base_url=(body.push_config.admin_base_url or eff.admin_base_url).strip(),
            )

    ok, msg = await send_wechat_notification(
        config=eff,
        title="AI充值卡网 · 微信推送测试消息",
        markdown_body="- **状态**：连接正常\n- **说明**：当客户付款并提交订单表单时，您将第一时间收到类似通知。",
        summary="微信推送通道测试成功",
    )
    return PushTestResponse(success=ok, provider=eff.provider, message=msg)


# ==================== 总站代理管理接口 ====================


def _build_admin_agent_out(db: Session, agent: Agent) -> AdminAgentOut:
    """组装总站后台的代理商信息及订单累计统计。"""
    rows = db.execute(
        select(Order.status, Order.total_price_cents, Order.cost_total_cents).where(Order.agent_id == agent.id)
    ).all()
    total_orders = len(rows)
    total_sales_cents = sum(sales for st, sales, _ in rows if st != "rejected")
    total_cost_cents = sum(cost for st, _, cost in rows if st != "rejected")
    return AdminAgentOut(
        id=agent.id,
        username=agent.username,
        slug=agent.slug,
        shop_name=agent.shop_name,
        contact_wechat=agent.contact_wechat,
        apply_remark=agent.apply_remark,
        status=agent.status,
        review_remark=agent.review_remark,
        balance_cents=agent.balance_cents,
        total_orders=total_orders,
        total_sales_cents=total_sales_cents,
        total_cost_cents=total_cost_cents,
        created_at=agent.created_at,
    )


@router.get("/agents", response_model=list[AdminAgentOut])
def list_admin_agents(
    status_filter: str = Query(default="all"),
    q: str = Query(default=""),
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """总站管理员查询代理商列表（支持按状态和关键词筛选）。"""
    stmt = select(Agent)
    if status_filter != "all":
        stmt = stmt.where(Agent.status == status_filter)
    keyword = q.strip()
    if keyword:
        pattern = f"%{keyword}%"
        stmt = stmt.where(
            or_(
                Agent.username.ilike(pattern),
                Agent.slug.ilike(pattern),
                Agent.shop_name.ilike(pattern),
                Agent.contact_wechat.ilike(pattern),
            )
        )
    agents = db.scalars(stmt.order_by(Agent.created_at.desc(), Agent.id.desc())).all()
    return [_build_admin_agent_out(db, ag) for ag in agents]


@router.post("/agents", response_model=AdminAgentOut, status_code=status.HTTP_201_CREATED)
def create_admin_agent(
    body: AdminAgentCreate,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """总站管理员手动新增代理账号（可直接开通并设置初始预充余额）。"""
    slug = validate_agent_slug(body.slug)
    if db.scalar(select(Agent.id).where(Agent.username == body.username)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该登录账号已存在")
    if db.scalar(select(Agent.id).where(Agent.slug == slug)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该分站标识已存在")

    agent = Agent(
        username=body.username,
        password_hash=hash_password(body.password),
        slug=slug,
        shop_name=body.shop_name,
        contact_wechat=body.contact_wechat,
        status=body.status,
        review_remark=body.review_remark,
        balance_cents=body.initial_balance_cents,
    )
    db.add(agent)
    db.flush()

    if body.initial_balance_cents > 0:
        db.add(
            AgentBalanceLog(
                agent_id=agent.id,
                change_cents=body.initial_balance_cents,
                balance_after_cents=body.initial_balance_cents,
                action_type="topup",
                remark="总站开通代理初始充值",
            )
        )

    db.commit()
    db.refresh(agent)
    return _build_admin_agent_out(db, agent)


@router.patch("/agents/{agent_id}/status", response_model=AdminAgentOut)
def update_admin_agent_status(
    agent_id: int,
    body: AdminAgentStatusUpdate,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """总站管理员审核代理申请、停用或重新启用代理。"""
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="代理账号不存在")
    agent.status = body.status
    agent.review_remark = body.review_remark.strip()
    db.commit()
    db.refresh(agent)
    return _build_admin_agent_out(db, agent)


@router.post("/agents/{agent_id}/balance", response_model=AdminAgentOut)
def adjust_admin_agent_balance(
    agent_id: int,
    body: AdminAgentBalanceAdjust,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """总站管理员为代理充值预存款或手动调账，并写入资金流水。"""
    if body.change_cents == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="变动金额不能为 0")

    agent = add_agent_balance_atomic(
        db=db,
        agent_id=agent_id,
        change_cents=body.change_cents,
        action_type=body.action_type,
        remark=body.remark.strip() or ("总站后台加款" if body.change_cents > 0 else "总站后台调账扣款"),
    )
    db.commit()
    db.refresh(agent)
    return _build_admin_agent_out(db, agent)


@router.get("/agents/{agent_id}/balance-logs", response_model=list[AgentBalanceLogOut])
def list_admin_agent_balance_logs(
    agent_id: int,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """查看指定代理的资金流水明细。"""
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="代理账号不存在")
    return db.scalars(
        select(AgentBalanceLog)
        .where(AgentBalanceLog.agent_id == agent_id)
        .order_by(AgentBalanceLog.created_at.desc(), AgentBalanceLog.id.desc())
        .limit(100)
    ).all()
