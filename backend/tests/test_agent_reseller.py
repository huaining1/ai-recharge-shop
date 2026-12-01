import json
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.config import get_settings
from app.database import ensure_schema_migrations
from tests.conftest import make_test_png_bytes


def _register_and_approve_agent(
    client: TestClient,
    admin_headers: dict,
    username: str = "agent_ming",
    slug: str = "ming",
    shop_name: str = "小明 AI 代充铺",
    balance_cents: int = 0,
) -> tuple[int, dict[str, str]]:
    """辅助函数：注册代理、总站审核通过，可选充值初始余额并返回代理 ID 与请求头。"""
    reg = client.post(
        "/api/agent/register",
        json={
            "username": username,
            "password": "agent_password_123",
            "slug": slug,
            "shop_name": shop_name,
            "contact_wechat": "wx_ming_888",
            "apply_remark": "微信社群推广",
        },
    )
    assert reg.status_code == 201
    agent_id = reg.json()["id"]

    # 审核通过
    approve = client.patch(
        f"/api/admin/agents/{agent_id}/status",
        headers=admin_headers,
        json={"status": "active", "review_remark": "同意入驻"},
    )
    assert approve.status_code == 200

    if balance_cents > 0:
        topup = client.post(
            f"/api/admin/agents/{agent_id}/balance",
            headers=admin_headers,
            json={"change_cents": balance_cents, "action_type": "topup", "remark": "测试充值"},
        )
        assert topup.status_code == 200

    login = client.post(
        "/api/agent/login",
        json={"username": username, "password": "agent_password_123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return agent_id, {"Authorization": f"Bearer {token}"}


def test_agent_register_approval_and_login_guards(client: TestClient, admin_headers: dict):
    """校验代理注册保留词拦截、待审核禁止登录与停用拦截逻辑。"""
    bad_slug = client.post(
        "/api/agent/register",
        json={
            "username": "agent_bad",
            "password": "password123",
            "slug": "admin",
            "shop_name": "非法分站",
            "contact_wechat": "wx_bad",
        },
    )
    assert bad_slug.status_code == 400

    reg = client.post(
        "/api/agent/register",
        json={
            "username": "agent_pending",
            "password": "password123",
            "slug": "pending-shop",
            "shop_name": "待审核店铺",
            "contact_wechat": "wx_pending",
        },
    )
    assert reg.status_code == 201
    agent_id = reg.json()["id"]
    assert reg.json()["status"] == "pending"

    # 待审核状态不可登录也不可访问分站
    assert (
        client.post("/api/agent/login", json={"username": "agent_pending", "password": "password123"}).status_code
        == 403
    )
    assert client.get("/api/s/pending-shop/overview").status_code == 403

    # 审核通过后可登录
    client.patch(
        f"/api/admin/agents/{agent_id}/status",
        headers=admin_headers,
        json={"status": "active", "review_remark": "通过"},
    )
    login = client.post("/api/agent/login", json={"username": "agent_pending", "password": "password123"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/agent/profile", headers=headers).status_code == 200

    # 停用后已有 Token 立即失效
    client.patch(
        f"/api/admin/agents/{agent_id}/status",
        headers=admin_headers,
        json={"status": "disabled", "review_remark": "违规停用"},
    )
    assert client.get("/api/agent/profile", headers=headers).status_code == 403


def test_agent_custom_pricing_including_below_cost_and_qr_codes(client: TestClient, admin_headers: dict):
    """校验代理可自由定价（高于或低于总站成本价均可）及上传分站自有收款码。"""
    _agent_id, agent_headers = _register_and_approve_agent(client, admin_headers, balance_cents=50000)

    agent_prods = client.get("/api/agent/products", headers=agent_headers).json()
    assert len(agent_prods) >= 3
    p1, p2, p3 = agent_prods[0], agent_prods[1], agent_prods[2]

    # 商品 1 加价销售，商品 2 低于总站成本做活动，商品 3 在分站隐藏
    r1 = client.put(
        f"/api/agent/products/{p1['product_id']}",
        headers=agent_headers,
        json={"sale_price_cents": p1["cost_cents"] + 3000, "is_enabled": True},
    )
    assert r1.status_code == 200
    assert r1.json()["profit_cents"] == 3000

    r2 = client.put(
        f"/api/agent/products/{p2['product_id']}",
        headers=agent_headers,
        json={"sale_price_cents": 5000, "is_enabled": True},
    )
    assert r2.status_code == 200
    assert r2.json()["profit_cents"] == 5000 - p2["cost_cents"]

    r3 = client.put(
        f"/api/agent/products/{p3['product_id']}",
        headers=agent_headers,
        json={"sale_price_cents": p3["cost_cents"], "is_enabled": False},
    )
    assert r3.status_code == 200

    public_prods = client.get("/api/s/ming/products").json()
    ids = [item["id"] for item in public_prods]
    assert p1["product_id"] in ids
    assert p2["product_id"] in ids
    assert p3["product_id"] not in ids
    assert next(x for x in public_prods if x["id"] == p1["product_id"])["price_cents"] == p1["cost_cents"] + 3000
    assert next(x for x in public_prods if x["id"] == p2["product_id"])["price_cents"] == 5000

    # 代理上传自有收款码与客服码
    qr_resp = client.post(
        "/api/agent/qrcode",
        headers=agent_headers,
        data={"qr_type": "cs_wechat"},
        files={"file": ("cs.png", make_test_png_bytes(), "image/png")},
    )
    assert qr_resp.status_code == 200
    ov = client.get("/api/s/ming/overview").json()
    assert ov["cs_wechat_qr_url"] == qr_resp.json()["cs_wechat_qr_url"]
    assert ov["cs_wechat_id"] == "wx_ming_888"


def test_agent_order_balance_deduction_refund_and_privacy_isolation(client: TestClient, admin_headers: dict):
    """校验方案 A 余额扣款、驳回退款、总站统一发货及代理后台严密隐私隔离。"""
    agent_id, agent_headers = _register_and_approve_agent(client, admin_headers, balance_cents=0)
    prod = client.get("/api/products").json()[0]
    cost_cents = prod["price_cents"]
    sale_cents = cost_cents + 2500

    # 设置代理售价
    client.put(
        f"/api/agent/products/{prod['id']}",
        headers=agent_headers,
        json={"sale_price_cents": sale_cents, "is_enabled": True},
    )

    img_bytes = make_test_png_bytes()

    # 余额不足 0 元时提交分站订单应被拒绝，且不能产生孤儿截图文件
    before_files = list(get_settings().screenshots_dir.iterdir())
    no_bal_resp = client.post(
        "/api/orders",
        data={
            "product_id": str(prod["id"]),
            "quantity": "1",
            "payment_method": "alipay",
            "trade_no": "AGENT_NO_BAL_001",
            "form_data_json": json.dumps({"account": "buyer@test.com", "password": "BuyerSecretPassword!"}),
            "contact_info": "wx_buyer_secret",
            "customer_remark": "敏感留言",
            "agent_slug": "ming",
        },
        files={"screenshot": ("pay.png", img_bytes, "image/png")},
    )
    assert no_bal_resp.status_code == 400
    assert len(list(get_settings().screenshots_dir.iterdir())) == len(before_files)

    # 总站给代理充值足够 2 件商品的成本余额
    topup_amount = cost_cents * 2
    client.post(
        f"/api/admin/agents/{agent_id}/balance",
        headers=admin_headers,
        json={"change_cents": topup_amount, "action_type": "topup", "remark": "首充成本"},
    )

    # 客户从代理分站下单购买 2 件
    order_resp = client.post(
        "/api/orders",
        data={
            "product_id": str(prod["id"]),
            "quantity": "2",
            "payment_method": "wechat",
            "trade_no": "AGENT_ORDER_001",
            "form_data_json": json.dumps({"account": "buyer@test.com", "password": "BuyerSecretPassword!"}),
            "contact_info": "wx_buyer_secret",
            "customer_remark": "请尽快处理",
            "agent_slug": "ming",
        },
        files={"screenshot": ("pay.png", img_bytes, "image/png")},
    )
    assert order_resp.status_code == 201
    created_ord = order_resp.json()
    assert created_ord["total_price_cents"] == sale_cents * 2

    # 代理余额应准确归零
    profile_after = client.get("/api/agent/profile", headers=agent_headers).json()
    assert profile_after["balance_cents"] == 0

    # 客户查单页应展示该代理的客服微信号
    track_res = client.get(
        "/api/orders/track",
        params={"order_no": created_ord["order_no"], "token": created_ord["query_token"]},
    ).json()
    assert track_res["cs_wechat_id"] == "wx_ming_888"

    # 总站订单队列能看到代理来源、成本、买家密码与截图
    admin_orders = client.get("/api/admin/orders?status_filter=active&source=agents", headers=admin_headers).json()
    assert len(admin_orders) == 1
    admin_ord = admin_orders[0]
    assert admin_ord["agent_id"] == agent_id
    assert admin_ord["cost_total_cents"] == cost_cents * 2
    assert admin_ord["profit_cents"] == 2500 * 2
    assert any(e["value"] == "BuyerSecretPassword!" for e in admin_ord["form_entries"])

    # 代理后台订单列表仅暴露订单号、商品、状态、成本/售价/利润与总站回执，严禁泄漏买家敏感字段
    agent_orders = client.get("/api/agent/orders", headers=agent_headers).json()
    assert len(agent_orders) == 1
    ag_ord = agent_orders[0]
    assert ag_ord["order_no"] == created_ord["order_no"]
    assert ag_ord["total_price_cents"] == sale_cents * 2
    assert ag_ord["cost_total_cents"] == cost_cents * 2
    assert ag_ord["profit_cents"] == 2500 * 2
    for forbidden_key in ("form_entries", "contact_info", "customer_remark", "screenshot_url", "trade_no"):
        assert forbidden_key not in ag_ord
    assert "BuyerSecretPassword!" not in json.dumps(ag_ord, ensure_ascii=False)
    assert "wx_buyer_secret" not in json.dumps(ag_ord, ensure_ascii=False)

    # 总站驳回订单并填回执 -> 自动退回代理成本余额，代理可见回执
    rej_resp = client.patch(
        f"/api/admin/orders/{admin_ord['id']}/status",
        headers=admin_headers,
        json={"status": "rejected", "admin_remark": "客户未转款，已驳回"},
    )
    assert rej_resp.status_code == 200

    profile_refunded = client.get("/api/agent/profile", headers=agent_headers).json()
    assert profile_refunded["balance_cents"] == topup_amount
    agent_orders_after = client.get("/api/agent/orders", headers=agent_headers).json()
    assert agent_orders_after[0]["admin_remark"] == "客户未转款，已驳回"

    # 总站从驳回恢复 -> 重新扣除代理成本余额
    restore_resp = client.patch(
        f"/api/admin/orders/{admin_ord['id']}/status",
        headers=admin_headers,
        json={"status": "completed", "admin_remark": "核对无误已完成充值"},
    )
    assert restore_resp.status_code == 200
    assert client.get("/api/agent/profile", headers=agent_headers).json()["balance_cents"] == 0

    agent_stats = client.get("/api/agent/stats", headers=agent_headers).json()
    assert agent_stats["completed_orders"] == 1
    assert agent_stats["total_sales_cents"] == sale_cents * 2
    assert agent_stats["total_cost_cents"] == cost_cents * 2
    assert agent_stats["total_profit_cents"] == 2500 * 2

    logs = client.get("/api/agent/balance-logs", headers=agent_headers).json()
    assert [l["action_type"] for l in logs] == ["order_deduct", "order_refund", "order_deduct", "topup"]


def test_legacy_sqlite_migration_adds_sold_count_and_order_agent_columns(tmp_path):
    """校验旧版 SQLite 表结构在升级迁移时能自动补全销量与代理结算列。"""
    db_path = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", future=True)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name VARCHAR(120) NOT NULL,
                    price_cents INTEGER NOT NULL
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_no VARCHAR(40) NOT NULL,
                    unit_price_cents_snapshot INTEGER NOT NULL,
                    total_price_cents INTEGER NOT NULL
                )
                """
            )
        )
        conn.execute(text("INSERT INTO products (name, price_cents) VALUES ('Legacy Pro', 10000)"))
        conn.execute(
            text(
                "INSERT INTO orders (order_no, unit_price_cents_snapshot, total_price_cents) "
                "VALUES ('ORD_LEGACY_1', 10000, 20000)"
            )
        )

    ensure_schema_migrations(engine)

    with engine.connect() as conn:
        prod_row = conn.execute(text("SELECT sold_count FROM products WHERE id = 1")).fetchone()
        assert prod_row is not None and 50 <= prod_row[0] <= 100

        ord_row = conn.execute(
            text(
                "SELECT cost_unit_price_cents_snapshot, cost_total_cents, profit_cents "
                "FROM orders WHERE order_no = 'ORD_LEGACY_1'"
            )
        ).fetchone()
        assert ord_row == (10000, 20000, 0)
    engine.dispose()
