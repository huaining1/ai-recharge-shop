from datetime import datetime, timezone
import hmac
import json
import secrets
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import Order, Product, utc_now
from app.schemas import (
    FormEntryOut,
    OrderCreateResponse,
    OrderPublicTrackOut,
    ProductOut,
    ShopOverviewOut,
)
from app.services.notify_service import notify_new_order_async, resolve_push_config
from app.services.queue_service import calculate_global_queue_summary, calculate_order_queue_info
from app.services.shop_service import (
    get_or_create_shop_setting,
    mask_entries_for_public,
    mask_middle,
    order_rate_limiter,
)
from app.services.storage_service import (
    remove_file_quietly,
    safe_resolve_media_path,
    save_validated_image,
)

router = APIRouter(prefix="/api", tags=["public"])


def _qr_url(filename: str) -> str | None:
    return f"/api/media/qrcodes/{filename}" if filename else None


def _generate_order_no() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    suffix = secrets.token_hex(2).upper()
    return f"ORD{stamp}{suffix}"


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client and request.client.host:
        return request.client.host[:64]
    return "unknown"


@router.get("/health")
def health_check():
    return {"status": "ok", "timestamp": utc_now().isoformat()}


@router.get("/shop/overview", response_model=ShopOverviewOut)
def get_shop_overview(db: Session = Depends(get_db)):
    setting = get_or_create_shop_setting(db)
    active_count, eta_min, eta_max = calculate_global_queue_summary(db, setting)
    return ShopOverviewOut(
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
        active_queue_count=active_count,
        new_order_eta_min=eta_min,
        new_order_eta_max=eta_max,
    )


@router.get("/products", response_model=list[ProductOut])
def list_public_products(db: Session = Depends(get_db)):
    products = db.scalars(
        select(Product)
        .where(Product.is_active.is_(True))
        .order_by(Product.sort_order.asc(), Product.id.asc())
    ).all()
    return products


@router.post("/orders", response_model=OrderCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    request: Request,
    background_tasks: BackgroundTasks,
    product_id: int = Form(...),
    quantity: int = Form(1),
    payment_method: str = Form(...),
    trade_no: str = Form(...),
    form_data_json: str = Form("{}"),
    contact_info: str = Form(""),
    customer_remark: str = Form(""),
    screenshot: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    client_ip = _extract_client_ip(request)
    if not order_rate_limiter.allow(client_ip, settings.RATE_LIMIT_PER_MIN):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="提交过于频繁，请一分钟后再试",
        )

    if quantity < 1 or quantity > 99:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="购买数量需在 1 ~ 99 之间")

    normalized_method = payment_method.strip().lower()
    if normalized_method not in ("alipay", "wechat"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="付款方式仅支持 alipay 或 wechat")

    normalized_trade_no = "".join(trade_no.split())
    if len(normalized_trade_no) < 4 or len(normalized_trade_no) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请填写有效的转账单号（至少 4 位字符）",
        )

    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商品不存在或已下架")

    if product.stock != -1 and product.stock < quantity:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该商品当前库存不足")

    existing_order = db.scalar(select(Order).where(Order.trade_no == normalized_trade_no))
    if existing_order is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该转账单号已提交过订单，请勿重复提交；如需查看进度请使用原订单号查询",
        )

    try:
        raw_form_data = json.loads(form_data_json or "{}")
        if not isinstance(raw_form_data, dict):
            raise ValueError("form_data_json must be a JSON object")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="表单数据格式无效") from exc

    form_entries: list[dict] = []
    schema_fields = product.form_fields or []
    for field in schema_fields:
        key = str(field.get("key") or "")
        label = str(field.get("label") or key)
        required = bool(field.get("required", True))
        sensitive = bool(field.get("sensitive", False))
        value = str(raw_form_data.get(key) or "").strip()
        if required and not value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"请填写「{label}」",
            )
        if value:
            form_entries.append(
                {
                    "key": key,
                    "label": label,
                    "value": value[:1000],
                    "sensitive": sensitive,
                }
            )

    # Fallback if admin cleared all custom fields on a product but customer entered an account field
    if not schema_fields and raw_form_data:
        for key, val in raw_form_data.items():
            cleaned = str(val or "").strip()
            if cleaned:
                form_entries.append(
                    {
                        "key": str(key)[:40],
                        "label": str(key)[:60],
                        "value": cleaned[:1000],
                        "sensitive": False,
                    }
                )

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    screenshot_filename = await save_validated_image(
        upload=screenshot,
        target_dir=settings.screenshots_dir,
        max_bytes=max_bytes,
    )

    setting = get_or_create_shop_setting(db)
    unit_price = product.price_cents
    total_price = unit_price * quantity
    est_minutes = max(1, (product.estimated_minutes or setting.default_minutes_per_order))

    order = Order(
        order_no=_generate_order_no(),
        query_token=secrets.token_urlsafe(9),
        product_id=product.id,
        product_name_snapshot=product.name,
        quantity=quantity,
        unit_price_cents_snapshot=unit_price,
        total_price_cents=total_price,
        estimated_minutes_snapshot=est_minutes,
        payment_method=normalized_method,
        trade_no=normalized_trade_no,
        screenshot_filename=screenshot_filename,
        form_entries=form_entries,
        contact_info=contact_info.strip()[:120],
        customer_remark=customer_remark.strip()[:500],
        status="pending_verify",
        client_ip=client_ip,
    )

    try:
        # 扣减有限库存并累加商品已售出数量
        if product.stock != -1:
            product.stock -= quantity
        product.sold_count = (product.sold_count or 0) + quantity
        db.add(order)
        db.commit()
        db.refresh(order)
    except IntegrityError as exc:
        db.rollback()
        remove_file_quietly(settings.screenshots_dir, screenshot_filename)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="订单提交冲突（可能存在重复转账单号），请检查后重试",
        ) from exc
    except Exception:
        db.rollback()
        remove_file_quietly(settings.screenshots_dir, screenshot_filename)
        raise

    queue_info = calculate_order_queue_info(db, order, setting)
    push_cfg = resolve_push_config(setting, settings)
    background_tasks.add_task(
        notify_new_order_async,
        push_cfg,
        order.order_no,
        order.product_name_snapshot,
        order.quantity,
        round(order.total_price_cents / 100, 2),
        order.payment_method,
        order.trade_no,
        queue_info.ahead_count,
        order.contact_info,
    )

    return OrderCreateResponse(
        order_no=order.order_no,
        query_token=order.query_token,
        product_name=order.product_name_snapshot,
        quantity=order.quantity,
        total_price_cents=order.total_price_cents,
        payment_method=order.payment_method,
        trade_no=order.trade_no,
        status=order.status,
        created_at=order.created_at,
        queue=queue_info,
    )


@router.get("/orders/track", response_model=OrderPublicTrackOut)
def track_order(
    order_no: str = Query(..., min_length=4, max_length=40),
    token: str | None = Query(default=None),
    trade_no: str | None = Query(default=None),
    credential: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    order = db.scalar(select(Order).where(Order.order_no == order_no.strip()))
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到该订单，请核对订单号")

    token_ok = bool(token and hmac.compare_digest(token.strip(), order.query_token))
    normalized_trade = "".join((trade_no or "").split())
    trade_ok = bool(normalized_trade and hmac.compare_digest(normalized_trade, order.trade_no))
    cred_raw = (credential or "").strip()
    cred_no_ws = "".join((credential or "").split())
    cred_ok = bool(
        (cred_raw and hmac.compare_digest(cred_raw, order.query_token))
        or (cred_no_ws and hmac.compare_digest(cred_no_ws, order.trade_no))
    )

    if not token_ok and not trade_ok and not cred_ok:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="查询凭证无效，请核对专属查询码或付款转账单号",
        )

    setting = get_or_create_shop_setting(db)
    queue_info = calculate_order_queue_info(db, order, setting)
    masked_entries = [FormEntryOut(**item) for item in mask_entries_for_public(order.form_entries)]

    return OrderPublicTrackOut(
        order_no=order.order_no,
        product_name=order.product_name_snapshot,
        quantity=order.quantity,
        total_price_cents=order.total_price_cents,
        payment_method=order.payment_method,
        trade_no_masked=mask_middle(order.trade_no),
        form_entries=masked_entries,
        contact_info_masked=mask_middle(order.contact_info),
        customer_remark=order.customer_remark,
        status=order.status,
        admin_remark=order.admin_remark,
        created_at=order.created_at,
        started_at=order.started_at,
        completed_at=order.completed_at,
        queue=queue_info,
        cs_wechat_qr_url=_qr_url(setting.cs_wechat_qr_filename),
        cs_wechat_id=setting.cs_wechat_id,
    )


@router.get("/media/qrcodes/{filename}")
def get_qrcode_image(filename: str, settings: Settings = Depends(get_settings)):
    file_path = safe_resolve_media_path(settings.qrcodes_dir, filename)
    return FileResponse(file_path)
