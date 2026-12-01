from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, computed_field, field_validator


OrderStatus = Literal["pending_verify", "queued", "processing", "completed", "rejected"]
PaymentMethod = Literal["alipay", "wechat"]
PushProvider = Literal["none", "wxpusher", "serverchan", "wecom"]
FieldInputType = Literal["text", "textarea", "password"]
AgentStatus = Literal["pending", "active", "rejected", "disabled"]
BalanceActionType = Literal["topup", "adjust", "order_deduct", "order_refund"]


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
    can_order: bool = True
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
    # 代理分站信息（直营总站为 None；can_accept_orders 表示代理余额是否充足）
    agent_slug: str | None = None
    can_accept_orders: bool = True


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
    agent_id: int | None = None
    agent_name_snapshot: str = ""
    agent_slug_snapshot: str = ""
    product_name_snapshot: str
    quantity: int
    unit_price_cents_snapshot: int
    total_price_cents: int
    cost_unit_price_cents_snapshot: int = 0
    cost_total_cents: int = 0
    profit_cents: int = 0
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

    @computed_field
    @property
    def cost_total_yuan(self) -> float:
        return round(self.cost_total_cents / 100, 2)

    @computed_field
    @property
    def profit_yuan(self) -> float:
        return round(self.profit_cents / 100, 2)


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
    direct_orders: int = 0
    agent_orders: int = 0
    pending_agents: int = 0

    @computed_field
    @property
    def today_revenue_yuan(self) -> float:
        return round(self.today_revenue_cents / 100, 2)


# ==================== 代理分销相关模型 ====================


class AgentRegisterRequest(BaseModel):
    """代理自助注册申请表单。"""

    username: str = Field(..., min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(..., min_length=6, max_length=120)
    slug: str = Field(..., min_length=2, max_length=40, pattern=r"^[a-zA-Z0-9-]+$")
    shop_name: str = Field(..., min_length=1, max_length=100)
    contact_wechat: str = Field(..., min_length=1, max_length=80)
    apply_remark: str = Field(default="", max_length=500)

    @field_validator("username", "shop_name", "contact_wechat", "apply_remark", mode="before")
    @classmethod
    def strip_fields(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("slug", mode="before")
    @classmethod
    def normalize_slug(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class AgentRegisterResponse(BaseModel):
    id: int
    username: str
    slug: str
    shop_name: str
    status: AgentStatus
    message: str


class AgentLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=60)
    password: str = Field(..., min_length=1, max_length=120)


class AgentLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_hours: int
    agent_id: int
    username: str
    slug: str
    shop_name: str


class AgentProfileOut(BaseModel):
    id: int
    username: str
    slug: str
    shop_name: str
    announcement: str
    contact_wechat: str
    status: AgentStatus
    balance_cents: int
    alipay_qr_url: str | None = None
    wechat_pay_qr_url: str | None = None
    cs_wechat_qr_url: str | None = None
    created_at: datetime

    @computed_field
    @property
    def balance_yuan(self) -> float:
        return round(self.balance_cents / 100, 2)


class AgentProfileUpdate(BaseModel):
    shop_name: str = Field(..., min_length=1, max_length=100)
    announcement: str = Field(default="", max_length=2000)
    contact_wechat: str = Field(default="", max_length=80)

    @field_validator("shop_name", "contact_wechat", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class AgentPasswordUpdate(BaseModel):
    old_password: str = Field(..., min_length=1, max_length=120)
    new_password: str = Field(..., min_length=6, max_length=120)


class AgentProductItemOut(BaseModel):
    """代理商品定价视图：展示总站成本价与代理自定义售价、预计利润。"""

    product_id: int
    name: str
    category: str
    badge: str
    description: str
    cost_cents: int
    sale_price_cents: int
    profit_cents: int
    is_enabled: bool
    is_active_by_admin: bool
    stock: int
    sold_count: int
    estimated_minutes: int

    @computed_field
    @property
    def cost_yuan(self) -> float:
        return round(self.cost_cents / 100, 2)

    @computed_field
    @property
    def sale_price_yuan(self) -> float:
        return round(self.sale_price_cents / 100, 2)

    @computed_field
    @property
    def profit_yuan(self) -> float:
        return round(self.profit_cents / 100, 2)


class AgentProductPriceUpdate(BaseModel):
    """代理更新单个商品的自由售价与分站上架状态。"""

    sale_price_cents: int = Field(..., gt=0, le=100_000_000)
    is_enabled: bool = True


class AgentBalanceLogOut(BaseModel):
    id: int
    change_cents: int
    balance_after_cents: int
    action_type: str
    related_order_no: str
    remark: str
    created_at: datetime

    @computed_field
    @property
    def change_yuan(self) -> float:
        return round(self.change_cents / 100, 2)

    @computed_field
    @property
    def balance_after_yuan(self) -> float:
        return round(self.balance_after_cents / 100, 2)


class OrderAgentOut(BaseModel):
    """代理后台订单脱敏视图：仅包含订单号、商品、状态、成本/售价/利润与总站回执。"""

    id: int
    order_no: str
    product_name_snapshot: str
    quantity: int
    payment_method: PaymentMethod
    status: OrderStatus
    admin_remark: str
    unit_price_cents_snapshot: int
    total_price_cents: int
    cost_unit_price_cents_snapshot: int
    cost_total_cents: int
    profit_cents: int
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    queue: QueueInfoOut

    @computed_field
    @property
    def total_price_yuan(self) -> float:
        return round(self.total_price_cents / 100, 2)

    @computed_field
    @property
    def cost_total_yuan(self) -> float:
        return round(self.cost_total_cents / 100, 2)

    @computed_field
    @property
    def profit_yuan(self) -> float:
        return round(self.profit_cents / 100, 2)


class AgentStatsOut(BaseModel):
    balance_cents: int
    total_orders: int
    active_orders: int
    completed_orders: int
    rejected_orders: int
    total_sales_cents: int
    total_cost_cents: int
    total_profit_cents: int

    @computed_field
    @property
    def balance_yuan(self) -> float:
        return round(self.balance_cents / 100, 2)

    @computed_field
    @property
    def total_sales_yuan(self) -> float:
        return round(self.total_sales_cents / 100, 2)

    @computed_field
    @property
    def total_cost_yuan(self) -> float:
        return round(self.total_cost_cents / 100, 2)

    @computed_field
    @property
    def total_profit_yuan(self) -> float:
        return round(self.total_profit_cents / 100, 2)


class AdminAgentOut(BaseModel):
    id: int
    username: str
    slug: str
    shop_name: str
    contact_wechat: str
    apply_remark: str
    status: AgentStatus
    review_remark: str
    balance_cents: int
    total_orders: int
    total_sales_cents: int
    total_cost_cents: int
    created_at: datetime

    @computed_field
    @property
    def balance_yuan(self) -> float:
        return round(self.balance_cents / 100, 2)

    @computed_field
    @property
    def total_sales_yuan(self) -> float:
        return round(self.total_sales_cents / 100, 2)

    @computed_field
    @property
    def total_cost_yuan(self) -> float:
        return round(self.total_cost_cents / 100, 2)


class AdminAgentCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(..., min_length=6, max_length=120)
    slug: str = Field(..., min_length=2, max_length=40, pattern=r"^[a-zA-Z0-9-]+$")
    shop_name: str = Field(..., min_length=1, max_length=100)
    contact_wechat: str = Field(default="", max_length=80)
    initial_balance_cents: int = Field(default=0, ge=0, le=100_000_000)
    status: AgentStatus = "active"
    review_remark: str = Field(default="", max_length=500)

    @field_validator("username", "shop_name", "contact_wechat", "review_remark", mode="before")
    @classmethod
    def strip_fields(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("slug", mode="before")
    @classmethod
    def normalize_slug(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class AdminAgentStatusUpdate(BaseModel):
    status: AgentStatus
    review_remark: str = Field(default="", max_length=500)


class AdminAgentBalanceAdjust(BaseModel):
    change_cents: int = Field(..., ge=-100_000_000, le=100_000_000)
    action_type: Literal["topup", "adjust"] = "topup"
    remark: str = Field(default="", max_length=500)
