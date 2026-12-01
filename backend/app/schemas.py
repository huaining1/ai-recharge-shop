from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, computed_field, field_validator


OrderStatus = Literal["pending_verify", "queued", "processing", "completed", "rejected"]
PaymentMethod = Literal["alipay", "wechat"]
PushProvider = Literal["none", "wxpusher", "serverchan", "wecom"]
FieldInputType = Literal["text", "textarea", "password"]


class FormFieldSchema(BaseModel):
    """Dynamic form field definition configured per product."""

    key: str = Field(..., min_length=1, max_length=40, pattern=r"^[a-zA-Z0-9_]+$")
    label: str = Field(..., min_length=1, max_length=60)
    type: FieldInputType = "text"
    required: bool = True
    sensitive: bool = False
    placeholder: str = Field(default="", max_length=120)


class ProductBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    category: str = Field(default="AI 会员代充", max_length=60)
    badge: str = Field(default="", max_length=40)
    description: str = Field(default="", max_length=2000)
    price_cents: int = Field(..., gt=0, le=100_000_000)
    stock: int = Field(default=-1, ge=-1)
    estimated_minutes: int = Field(default=5, ge=1, le=1440)
    form_fields: list[FormFieldSchema] = Field(default_factory=list)
    is_active: bool = True
    sort_order: int = 0


class ProductCreate(ProductBase):
    sold_count: int | None = Field(default=None, ge=0)


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = Field(default=None, max_length=60)
    badge: str | None = Field(default=None, max_length=40)
    description: str | None = Field(default=None, max_length=2000)
    price_cents: int | None = Field(default=None, gt=0, le=100_000_000)
    stock: int | None = Field(default=None, ge=-1)
    sold_count: int | None = Field(default=None, ge=0)
    estimated_minutes: int | None = Field(default=None, ge=1, le=1440)
    form_fields: list[FormFieldSchema] | None = None
    is_active: bool | None = None
    sort_order: int | None = None


class ProductOut(BaseModel):
    id: int
    name: str
    category: str
    badge: str
    description: str
    price_cents: int
    stock: int
    sold_count: int
    estimated_minutes: int
    form_fields: list[FormFieldSchema]
    is_active: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def price_yuan(self) -> float:
        return round(self.price_cents / 100, 2)


class QueueInfoOut(BaseModel):
    ahead_count: int
    eta_min_minutes: int
    eta_max_minutes: int
    estimated_finish_at: datetime | None = None
    is_open: bool
    business_hours_text: str
    queue_message: str


class ShopOverviewOut(BaseModel):
    shop_name: str
    announcement: str
    is_open: bool
    business_hours_text: str
    default_minutes_per_order: int
    buffer_minutes: int
    alipay_qr_url: str | None = None
    wechat_pay_qr_url: str | None = None
    cs_wechat_qr_url: str | None = None
    cs_wechat_id: str
    active_queue_count: int
    new_order_eta_min: int
    new_order_eta_max: int


class FormEntryOut(BaseModel):
    key: str
    label: str
    value: str
    sensitive: bool = False


class OrderCreateResponse(BaseModel):
    order_no: str
    query_token: str
    product_name: str
    quantity: int
    total_price_cents: int
    payment_method: PaymentMethod
    trade_no: str
    status: OrderStatus
    created_at: datetime
    queue: QueueInfoOut

    @computed_field
    @property
    def total_price_yuan(self) -> float:
        return round(self.total_price_cents / 100, 2)


class OrderPublicTrackOut(BaseModel):
    order_no: str
    product_name: str
    quantity: int
    total_price_cents: int
    payment_method: PaymentMethod
    trade_no_masked: str
    form_entries: list[FormEntryOut]
    contact_info_masked: str
    customer_remark: str
    status: OrderStatus
    admin_remark: str
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    queue: QueueInfoOut
    cs_wechat_qr_url: str | None = None
    cs_wechat_id: str

    @computed_field
    @property
    def total_price_yuan(self) -> float:
        return round(self.total_price_cents / 100, 2)


class OrderAdminOut(BaseModel):
    id: int
    order_no: str
    query_token: str
    product_id: int | None
    product_name_snapshot: str
    quantity: int
    unit_price_cents_snapshot: int
    total_price_cents: int
    estimated_minutes_snapshot: int
    payment_method: PaymentMethod
    trade_no: str
    screenshot_url: str
    form_entries: list[FormEntryOut]
    contact_info: str
    customer_remark: str
    status: OrderStatus
    admin_remark: str
    desensitized_at: datetime | None = None
    client_ip: str
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    queue: QueueInfoOut

    @computed_field
    @property
    def total_price_yuan(self) -> float:
        return round(self.total_price_cents / 100, 2)


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
    admin_remark: str = Field(default="", max_length=500)


class AdminLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=60)
    password: str = Field(..., min_length=1, max_length=120)


class AdminLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_hours: int
    username: str


class PushConfigSchema(BaseModel):
    wxpusher_app_token: str = ""
    wxpusher_uid: str = ""
    serverchan_sendkey: str = ""
    wecom_webhook_url: str = ""
    admin_base_url: str = ""


class ShopSettingsAdminOut(BaseModel):
    shop_name: str
    announcement: str
    is_open: bool
    business_hours_text: str
    default_minutes_per_order: int
    buffer_minutes: int
    alipay_qr_url: str | None = None
    wechat_pay_qr_url: str | None = None
    cs_wechat_qr_url: str | None = None
    cs_wechat_id: str
    auto_desensitize_hours: int
    push_provider: PushProvider
    push_config: PushConfigSchema


class ShopSettingsUpdate(BaseModel):
    shop_name: str = Field(..., min_length=1, max_length=100)
    announcement: str = Field(default="", max_length=2000)
    is_open: bool = True
    business_hours_text: str = Field(default="09:00 - 23:30", max_length=120)
    default_minutes_per_order: int = Field(default=5, ge=1, le=240)
    buffer_minutes: int = Field(default=2, ge=0, le=120)
    cs_wechat_id: str = Field(default="", max_length=80)
    auto_desensitize_hours: int = Field(default=24, ge=0, le=720)
    push_provider: PushProvider = "none"
    push_config: PushConfigSchema = Field(default_factory=PushConfigSchema)

    @field_validator("shop_name", "cs_wechat_id", "business_hours_text", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class PushTestResponse(BaseModel):
    success: bool
    provider: str
    message: str


class AdminOrderStatsOut(BaseModel):
    pending_verify: int
    queued: int
    processing: int
    completed: int
    rejected: int
    active_total: int
    total_orders: int
    today_orders: int
    today_completed: int
    today_revenue_cents: int

    @computed_field
    @property
    def today_revenue_yuan(self) -> float:
        return round(self.today_revenue_cents / 100, 2)
