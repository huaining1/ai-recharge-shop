from typing import Literal
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth import create_agent_token, hash_password, require_agent, verify_password
from app.config import Settings, get_settings
from app.database import get_db
from app.models import Agent, AgentBalanceLog, AgentProductPrice, Order, Product
from app.schemas import (
    AgentBalanceLogOut,
    AgentLoginRequest,
    AgentLoginResponse,
    AgentPasswordUpdate,
    AgentProductItemOut,
    AgentProductPriceUpdate,
    AgentProfileOut,
    AgentProfileUpdate,
    AgentRegisterRequest,
    AgentRegisterResponse,
    AgentStatsOut,
    OrderAgentOut,
)
from app.services.agent_service import (
    build_agent_order_out,
    build_agent_profile_out,
    validate_agent_slug,
)
from app.services.queue_service import ACTIVE_QUEUE_STATUSES
from app.services.shop_service import get_or_create_shop_setting
from app.services.storage_service import remove_file_quietly, save_validated_image

router = APIRouter(prefix="/api/agent", tags=["agent"])


def _to_agent_product_item(product: Product, custom: AgentProductPrice | None) -> AgentProductItemOut:
    """将总站商品与代理个性化定价组合为代理商品列表项。"""
    sale_price = custom.sale_price_cents if custom is not None else product.price_cents
    is_enabled = custom.is_enabled if custom is not None else True
    return AgentProductItemOut(
        product_id=product.id,
        name=product.name,
        category=product.category,
        badge=product.badge,
        description=product.description,
        cost_cents=product.price_cents,
        sale_price_cents=sale_price,
        profit_cents=sale_price - product.price_cents,
        is_enabled=is_enabled,
        is_active_by_admin=product.is_active,
        stock=product.stock,
        sold_count=product.sold_count,
        estimated_minutes=product.estimated_minutes,
    )


@router.post("/register", response_model=AgentRegisterResponse, status_code=status.HTTP_201_CREATED)
def register_agent(body: AgentRegisterRequest, db: Session = Depends(get_db)):
    """代理自助注册申请，提交后进入待总站审核状态。"""
    slug = validate_agent_slug(body.slug)

    if db.scalar(select(Agent.id).where(Agent.username == body.username)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该登录账号已被使用，请更换")
    if db.scalar(select(Agent.id).where(Agent.slug == slug)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该分站专属标识已被占用，请更换")

    agent = Agent(
        username=body.username,
        password_hash=hash_password(body.password),
        slug=slug,
        shop_name=body.shop_name,
        contact_wechat=body.contact_wechat,
        apply_remark=body.apply_remark,
        status="pending",
        balance_cents=0,
    )
    db.add(agent)
    db.commit()
    db.refresh(agent)

    return AgentRegisterResponse(
        id=agent.id,
        username=agent.username,
        slug=agent.slug,
        shop_name=agent.shop_name,
        status=agent.status,
        message="代理申请已提交，请等待总站管理员审核通过后登录",
    )


@router.post("/login", response_model=AgentLoginResponse)
def login_agent(
    body: AgentLoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """代理登录接口：校验密码与审核状态后签发 JWT。"""
    agent = db.scalar(select(Agent).where(Agent.username == body.username.strip()))
    if agent is None or not verify_password(body.password, agent.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="代理账号或密码错误")

    if agent.status == "pending":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您的代理申请正在审核中，请等待总站管理员通过后登录",
        )
    if agent.status == "rejected":
        reason = f"：{agent.review_remark}" if agent.review_remark else ""
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"您的代理申请未通过{reason}")
    if agent.status != "active":
        reason = f"：{agent.review_remark}" if agent.review_remark else ""
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"您的代理账号已被停用{reason}")

    token = create_agent_token(agent, settings)
    return AgentLoginResponse(
        access_token=token,
        expires_in_hours=settings.JWT_EXPIRE_HOURS,
        agent_id=agent.id,
        username=agent.username,
        slug=agent.slug,
        shop_name=agent.shop_name,
    )


@router.get("/profile", response_model=AgentProfileOut)
def get_agent_profile(agent: Agent = Depends(require_agent)):
    """获取当前登录代理的基本资料、分站信息与预充余额。"""
    return build_agent_profile_out(agent)


@router.put("/profile", response_model=AgentProfileOut)
def update_agent_profile(
    body: AgentProfileUpdate,
    agent: Agent = Depends(require_agent),
    db: Session = Depends(get_db),
):
    """代理修改自己的分站店铺名称、公告与客服微信号。"""
    agent.shop_name = body.shop_name
    agent.announcement = body.announcement
    agent.contact_wechat = body.contact_wechat
    db.commit()
    db.refresh(agent)
    return build_agent_profile_out(agent)


@router.put("/password")
def update_agent_password(
    body: AgentPasswordUpdate,
    agent: Agent = Depends(require_agent),
    db: Session = Depends(get_db),
):
    """代理修改登录密码。"""
    if not verify_password(body.old_password, agent.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="原密码不正确")
    agent.password_hash = hash_password(body.new_password)
    db.commit()
    return {"message": "密码已更新"}


@router.post("/qrcode", response_model=AgentProfileOut)
async def upload_agent_qrcode(
    qr_type: Literal["alipay", "wechat_pay", "cs_wechat"] = Form(...),
    file: UploadFile = File(...),
    agent: Agent = Depends(require_agent),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """代理上传自己的支付宝/微信收款码或客服微信二维码。"""
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    new_filename = await save_validated_image(
        upload=file,
        target_dir=settings.qrcodes_dir,
        max_bytes=max_bytes,
        max_dimension=1200,
    )
    field_map = {
        "alipay": "alipay_qr_filename",
        "wechat_pay": "wechat_pay_qr_filename",
        "cs_wechat": "cs_wechat_qr_filename",
    }
    attr_name = field_map[qr_type]
    old_filename = getattr(agent, attr_name)
    setattr(agent, attr_name, new_filename)
    db.commit()
    db.refresh(agent)

    if old_filename and old_filename != new_filename:
        remove_file_quietly(settings.qrcodes_dir, old_filename)
    return build_agent_profile_out(agent)


@router.delete("/qrcode/{qr_type}", response_model=AgentProfileOut)
def delete_agent_qrcode(
    qr_type: Literal["alipay", "wechat_pay", "cs_wechat"],
    agent: Agent = Depends(require_agent),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """代理删除已上传的二维码图片。"""
    field_map = {
        "alipay": "alipay_qr_filename",
        "wechat_pay": "wechat_pay_qr_filename",
        "cs_wechat": "cs_wechat_qr_filename",
    }
    attr_name = field_map[qr_type]
    old_filename = getattr(agent, attr_name)
    setattr(agent, attr_name, "")
    db.commit()
    db.refresh(agent)
    if old_filename:
        remove_file_quietly(settings.qrcodes_dir, old_filename)
    return build_agent_profile_out(agent)


@router.get("/products", response_model=list[AgentProductItemOut])
def list_agent_products(agent: Agent = Depends(require_agent), db: Session = Depends(get_db)):
    """获取总站已上架商品列表，附带代理自定义售价与单笔预估利润。"""
    products = db.scalars(
        select(Product)
        .where(Product.is_active.is_(True))
        .order_by(Product.sort_order.asc(), Product.id.asc())
    ).all()
    customs = db.scalars(
        select(AgentProductPrice).where(AgentProductPrice.agent_id == agent.id)
    ).all()
    custom_map = {c.product_id: c for c in customs}
    return [_to_agent_product_item(prod, custom_map.get(prod.id)) for prod in products]


@router.put("/products/{product_id}", response_model=AgentProductItemOut)
def update_agent_product_price(
    product_id: int,
    body: AgentProductPriceUpdate,
    agent: Agent = Depends(require_agent),
    db: Session = Depends(get_db),
):
    """代理自由设定某商品在自己分站的售价及上下架状态（成本固定为总站设定的价格）。"""
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="总站商品不存在或已下架")

    custom = db.scalar(
        select(AgentProductPrice).where(
            AgentProductPrice.agent_id == agent.id,
            AgentProductPrice.product_id == product_id,
        )
    )
    if custom is None:
        custom = AgentProductPrice(
            agent_id=agent.id,
            product_id=product_id,
            sale_price_cents=body.sale_price_cents,
            is_enabled=body.is_enabled,
        )
        db.add(custom)
    else:
        custom.sale_price_cents = body.sale_price_cents
        custom.is_enabled = body.is_enabled

    db.commit()
    db.refresh(custom)
    return _to_agent_product_item(product, custom)


@router.get("/stats", response_model=AgentStatsOut)
def get_agent_stats(agent: Agent = Depends(require_agent), db: Session = Depends(get_db)):
    """统计代理名下订单数量、累计销售额、成本支出与毛利。"""
    rows = db.execute(
        select(Order.status, Order.total_price_cents, Order.cost_total_cents, Order.profit_cents).where(
            Order.agent_id == agent.id
        )
    ).all()

    total_orders = len(rows)
    active_orders = sum(1 for st, _, _, _ in rows if st in ACTIVE_QUEUE_STATUSES)
    completed_orders = sum(1 for st, _, _, _ in rows if st == "completed")
    rejected_orders = sum(1 for st, _, _, _ in rows if st == "rejected")
    # 已驳回订单已退回成本，不计入有效销售与成本汇总
    total_sales_cents = sum(sales for st, sales, _, _ in rows if st != "rejected")
    total_cost_cents = sum(cost for st, _, cost, _ in rows if st != "rejected")
    total_profit_cents = sum(profit for st, _, _, profit in rows if st != "rejected")

    return AgentStatsOut(
        balance_cents=agent.balance_cents,
        total_orders=total_orders,
        active_orders=active_orders,
        completed_orders=completed_orders,
        rejected_orders=rejected_orders,
        total_sales_cents=total_sales_cents,
        total_cost_cents=total_cost_cents,
        total_profit_cents=total_profit_cents,
    )


@router.get("/orders", response_model=list[OrderAgentOut])
def list_agent_orders(
    status_filter: str = Query(default="all"),
    q: str = Query(default=""),
    agent: Agent = Depends(require_agent),
    db: Session = Depends(get_db),
):
    """代理查看自己名下的订单列表（严格隐藏客户账号密码、截图与联系方式等敏感隐私）。"""
    stmt = select(Order).where(Order.agent_id == agent.id)
    if status_filter == "active":
        stmt = stmt.where(Order.status.in_(ACTIVE_QUEUE_STATUSES))
    elif status_filter != "all":
        stmt = stmt.where(Order.status == status_filter)

    keyword = q.strip()
    if keyword:
        pattern = f"%{keyword}%"
        # 仅支持按订单号或商品名搜索，不暴露交易流水号与客户联系信息
        stmt = stmt.where(
            or_(
                Order.order_no.ilike(pattern),
                Order.product_name_snapshot.ilike(pattern),
            )
        )

    stmt = stmt.order_by(Order.created_at.desc(), Order.id.desc())
    orders = db.scalars(stmt.limit(300)).all()
    setting = get_or_create_shop_setting(db)
    return [build_agent_order_out(db, order, setting) for order in orders]


@router.get("/balance-logs", response_model=list[AgentBalanceLogOut])
def list_agent_balance_logs(
    agent: Agent = Depends(require_agent),
    db: Session = Depends(get_db),
):
    """获取当前代理的预充成本余额资金流水明细。"""
    return db.scalars(
        select(AgentBalanceLog)
        .where(AgentBalanceLog.agent_id == agent.id)
        .order_by(AgentBalanceLog.created_at.desc(), AgentBalanceLog.id.desc())
        .limit(100)
    ).all()
