import json
from fastapi.testclient import TestClient

from app.config import get_settings
from tests.conftest import make_test_png_bytes


def _submit_order(
    client: TestClient,
    product_id: int,
    trade_no: str,
    account: str = "buyer@example.com",
    password: str = "super_secret_pw",
    quantity: int = 1,
    payment_method: str = "alipay",
):
    img_bytes = make_test_png_bytes()
    return client.post(
        "/api/orders",
        data={
            "product_id": str(product_id),
            "quantity": str(quantity),
            "payment_method": payment_method,
            "trade_no": trade_no,
            "form_data_json": json.dumps({"account": account, "password": password}),
            "contact_info": "wx_buyer_01",
            "customer_remark": "请尽快处理",
        },
        files={"screenshot": ("pay.png", img_bytes, "image/png")},
    )


def test_storefront_overview_and_demo_products(client: TestClient):
    overview = client.get("/api/shop/overview")
    assert overview.status_code == 200
    ov = overview.json()
    assert ov["is_open"] is True
    assert ov["active_queue_count"] == 0

    products = client.get("/api/products")
    assert products.status_code == 200
    items = products.json()
    assert len(items) >= 3
    assert items[0]["price_yuan"] == round(items[0]["price_cents"] / 100, 2)


def test_order_submission_queue_position_and_status_updates(client: TestClient, admin_headers: dict):
    products = client.get("/api/products").json()
    prod_id = products[0]["id"]

    r1 = _submit_order(client, prod_id, "ALI202612010001")
    r2 = _submit_order(client, prod_id, "ALI202612010002")
    r3 = _submit_order(client, prod_id, "ALI202612010003")
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r3.status_code == 201

    o1, o2, o3 = r1.json(), r2.json(), r3.json()
    assert o1["queue"]["ahead_count"] == 0
    assert o2["queue"]["ahead_count"] == 1
    assert o3["queue"]["ahead_count"] == 2
    assert o3["queue"]["eta_min_minutes"] > o1["queue"]["eta_min_minutes"]

    # Admin fetches active queue in FIFO order
    admin_orders = client.get("/api/admin/orders?status_filter=active", headers=admin_headers).json()
    assert [o["order_no"] for o in admin_orders] == [o1["order_no"], o2["order_no"], o3["order_no"]]

    # Reject order 1 -> order 3 ahead_count should decrease to 1
    upd1 = client.patch(
        f"/api/admin/orders/{admin_orders[0]['id']}/status",
        headers=admin_headers,
        json={"status": "rejected", "admin_remark": "截图不清晰"},
    )
    assert upd1.status_code == 200

    track3 = client.get(
        "/api/orders/track",
        params={"order_no": o3["order_no"], "token": o3["query_token"]},
    ).json()
    assert track3["queue"]["ahead_count"] == 1

    # Complete order 2 -> order 3 ahead_count should drop to 0
    upd2 = client.patch(
        f"/api/admin/orders/{admin_orders[1]['id']}/status",
        headers=admin_headers,
        json={"status": "completed", "admin_remark": "已完成充值"},
    )
    assert upd2.status_code == 200

    track3_after = client.get(
        "/api/orders/track",
        params={"order_no": o3["order_no"], "token": o3["query_token"]},
    ).json()
    assert track3_after["queue"]["ahead_count"] == 0

    # Toggle shop to resting -> queue_message should reflect non-business hours
    current_settings = client.get("/api/admin/settings", headers=admin_headers).json()
    current_settings["is_open"] = False
    client.put("/api/admin/settings", headers=admin_headers, json=current_settings)

    track3_rest = client.get(
        "/api/orders/track",
        params={"order_no": o3["order_no"], "token": o3["query_token"]},
    ).json()
    assert track3_rest["queue"]["is_open"] is False
    assert "休息中" in track3_rest["queue"]["queue_message"]


def test_duplicate_trade_no_rejected_without_orphan_files(client: TestClient):
    prod_id = client.get("/api/products").json()[0]["id"]
    first = _submit_order(client, prod_id, "WX999888777")
    assert first.status_code == 201

    screenshots_before = list(get_settings().screenshots_dir.iterdir())
    dup = _submit_order(client, prod_id, "  WX999 888777 ")
    assert dup.status_code == 409
    screenshots_after = list(get_settings().screenshots_dir.iterdir())
    assert len(screenshots_after) == len(screenshots_before)


def test_finite_stock_and_rejection_restores_stock(client: TestClient, admin_headers: dict):
    create_resp = client.post(
        "/api/admin/products",
        headers=admin_headers,
        json={
            "name": "限量 API 额度包",
            "category": "API",
            "price_cents": 9900,
            "stock": 2,
            "estimated_minutes": 4,
            "form_fields": [
                {"key": "account", "label": "账户邮箱", "type": "text", "required": True, "sensitive": False}
            ],
            "is_active": True,
            "sort_order": 1,
        },
    )
    assert create_resp.status_code == 201
    prod_id = create_resp.json()["id"]

    ok_resp = _submit_order(client, prod_id, "TRADE_STOCK_1", quantity=2)
    assert ok_resp.status_code == 201
    assert ok_resp.json()["total_price_cents"] == 19800

    out_of_stock = _submit_order(client, prod_id, "TRADE_STOCK_2", quantity=1)
    assert out_of_stock.status_code == 400

    # Reject first order -> stock should restore to 2
    orders = client.get("/api/admin/orders?status_filter=active", headers=admin_headers).json()
    target = next(o for o in orders if o["trade_no"] == "TRADE_STOCK_1")
    client.patch(
        f"/api/admin/orders/{target['id']}/status",
        headers=admin_headers,
        json={"status": "rejected", "admin_remark": "无效单"},
    )

    retry_resp = _submit_order(client, prod_id, "TRADE_STOCK_3", quantity=1)
    assert retry_resp.status_code == 201


def test_invalid_image_rejected(client: TestClient):
    prod_id = client.get("/api/products").json()[0]["id"]
    resp = client.post(
        "/api/orders",
        data={
            "product_id": str(prod_id),
            "quantity": "1",
            "payment_method": "wechat",
            "trade_no": "FAKE_IMG_001",
            "form_data_json": json.dumps({"account": "a@b.com", "password": "secret"}),
        },
        files={"screenshot": ("fake.png", b"not a real png payload", "image/png")},
    )
    assert resp.status_code == 400


def test_privacy_isolation_and_sensitive_masking(client: TestClient):
    prod_id = client.get("/api/products").json()[0]["id"]
    created = _submit_order(
        client,
        prod_id,
        "PRIV_TRADE_123456",
        account="alice.wang@gmail.com",
        password="MyPlainPassword999",
    ).json()

    # Wrong token -> 403
    bad_track = client.get(
        "/api/orders/track",
        params={"order_no": created["order_no"], "token": "wrong_token"},
    )
    assert bad_track.status_code == 403

    # Valid query via trade_no fallback
    good_track = client.get(
        "/api/orders/track",
        params={"order_no": created["order_no"], "trade_no": "PRIV_TRADE_123456"},
    )
    assert good_track.status_code == 200
    body = good_track.json()
    values_by_key = {item["key"]: item["value"] for item in body["form_entries"]}
    assert "MyPlainPassword999" not in values_by_key["password"]
    assert "alice.wang@gmail.com" != values_by_key["account"]
    assert "***" in values_by_key["account"]


def test_track_order_with_12_char_trade_no_via_credential(client: TestClient):
    prod_id = client.get("/api/products").json()[0]["id"]
    trade_no_12 = "TX2026120199"  # exactly 12 chars
    created = _submit_order(client, prod_id, trade_no_12).json()

    resp = client.get(
        "/api/orders/track",
        params={"order_no": created["order_no"], "credential": trade_no_12},
    )
    assert resp.status_code == 200
    assert resp.json()["order_no"] == created["order_no"]

    resp_by_token = client.get(
        "/api/orders/track",
        params={"order_no": created["order_no"], "credential": created["query_token"]},
    )
    assert resp_by_token.status_code == 200
