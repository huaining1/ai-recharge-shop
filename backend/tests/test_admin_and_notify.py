import json
from datetime import timedelta
from fastapi.testclient import TestClient

from app import database
from app.models import Order, utc_now
from app.services.shop_service import desensitize_expired_orders, order_rate_limiter
from tests.conftest import make_test_png_bytes


def test_admin_auth_guard(client: TestClient):
    assert client.get("/api/admin/orders").status_code == 401
    assert client.get("/api/admin/products").status_code == 401
    assert client.get("/api/admin/settings").status_code == 401


def test_qrcode_upload_and_delete(client: TestClient, admin_headers: dict):
    img_bytes = make_test_png_bytes((16, 185, 129))
    upload_resp = client.post(
        "/api/admin/settings/qrcode",
        headers=admin_headers,
        data={"qr_type": "cs_wechat"},
        files={"file": ("cs.png", img_bytes, "image/png")},
    )
    assert upload_resp.status_code == 200
    qr_url = upload_resp.json()["cs_wechat_qr_url"]
    assert qr_url and qr_url.startswith("/api/media/qrcodes/")

    media_resp = client.get(qr_url)
    assert media_resp.status_code == 200
    assert media_resp.headers["content-type"].startswith("image/")

    del_resp = client.delete("/api/admin/settings/qrcode/cs_wechat", headers=admin_headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["cs_wechat_qr_url"] is None


def test_manual_and_auto_desensitization(client: TestClient, admin_headers: dict):
    prod_id = client.get("/api/products").json()[0]["id"]
    img_bytes = make_test_png_bytes()
    created = client.post(
        "/api/orders",
        data={
            "product_id": str(prod_id),
            "quantity": "1",
            "payment_method": "alipay",
            "trade_no": "DESENS_001",
            "form_data_json": json.dumps({"account": "user@test.com", "password": "SecretPassword!"}),
        },
        files={"screenshot": ("pay.png", img_bytes, "image/png")},
    ).json()

    orders = client.get("/api/admin/orders?status_filter=active", headers=admin_headers).json()
    order_id = orders[0]["id"]
    assert any(e["value"] == "SecretPassword!" for e in orders[0]["form_entries"])

    # Manual desensitize
    desens_resp = client.post(f"/api/admin/orders/{order_id}/desensitize", headers=admin_headers)
    assert desens_resp.status_code == 200
    assert all(
        e["value"] == "***已清理***" for e in desens_resp.json()["form_entries"] if e["sensitive"]
    )

    # Create second order and test automatic expiration scrub
    created2 = client.post(
        "/api/orders",
        data={
            "product_id": str(prod_id),
            "quantity": "1",
            "payment_method": "wechat",
            "trade_no": "DESENS_002",
            "form_data_json": json.dumps({"account": "user2@test.com", "password": "SecretPassword2!"}),
        },
        files={"screenshot": ("pay2.png", img_bytes, "image/png")},
    ).json()

    with database.SessionLocal() as db:
        from sqlalchemy import select

        ord2 = db.scalar(select(Order).where(Order.order_no == created2["order_no"]))
        ord2.status = "completed"
        ord2.completed_at = utc_now() - timedelta(hours=48)
        db.commit()

        cleaned = desensitize_expired_orders(db, hours=24)
        assert cleaned == 1
        db.refresh(ord2)
        pw_entry = next(e for e in ord2.form_entries if e["key"] == "password")
        assert pw_entry["value"] == "***已清理***"


def test_wechat_push_wxpusher_and_wecom(client: TestClient, admin_headers: dict, monkeypatch):
    sent_calls = []

    class FakeResponse:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    async def fake_post(self, url, **kwargs):
        sent_calls.append({"url": url, "kwargs": kwargs})
        if "wxpusher.zjiecode.com" in url:
            return FakeResponse(200, {"code": 1000, "msg": "处理成功"})
        if "qyapi.weixin.qq.com" in url:
            return FakeResponse(200, {"errcode": 0, "errmsg": "ok"})
        return FakeResponse(200, {"code": 0})

    monkeypatch.setattr("httpx.AsyncClient.post", fake_post)

    # Save WxPusher config and send test push
    settings_payload = client.get("/api/admin/settings", headers=admin_headers).json()
    settings_payload["push_provider"] = "wxpusher"
    settings_payload["push_config"]["wxpusher_app_token"] = "AT_DEMO_TOKEN"
    settings_payload["push_config"]["wxpusher_uid"] = "UID_DEMO_01"
    put_resp = client.put("/api/admin/settings", headers=admin_headers, json=settings_payload)
    assert put_resp.status_code == 200

    test_resp = client.post("/api/admin/settings/test-push", headers=admin_headers)
    assert test_resp.status_code == 200
    assert test_resp.json()["success"] is True

    # Submit a real order -> should trigger background WxPusher notification
    prod_id = client.get("/api/products").json()[0]["id"]
    img_bytes = make_test_png_bytes()
    order_resp = client.post(
        "/api/orders",
        data={
            "product_id": str(prod_id),
            "quantity": "1",
            "payment_method": "alipay",
            "trade_no": "PUSH_TEST_001",
            "form_data_json": json.dumps({"account": "push@example.com", "password": "pw"}),
        },
        files={"screenshot": ("pay.png", img_bytes, "image/png")},
    )
    assert order_resp.status_code == 201
    assert any("wxpusher.zjiecode.com" in call["url"] for call in sent_calls)

    # Test WeCom fallback via test-push override
    wecom_resp = client.post(
        "/api/admin/settings/test-push",
        headers=admin_headers,
        json={
            "push_provider": "wecom",
            "push_config": {
                "wecom_webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=demo"
            },
        },
    )
    assert wecom_resp.status_code == 200
    assert wecom_resp.json()["success"] is True


def test_rate_limit_blocks_burst_orders(client: TestClient, monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "2")
    get_settings.cache_clear()
    order_rate_limiter.clear()

    prod_id = client.get("/api/products").json()[0]["id"]
    img_bytes = make_test_png_bytes()

    for idx in range(2):
        r = client.post(
            "/api/orders",
            data={
                "product_id": str(prod_id),
                "quantity": "1",
                "payment_method": "alipay",
                "trade_no": f"RATE_OK_{idx}",
                "form_data_json": json.dumps({"account": "u@example.com", "password": "pw"}),
            },
            files={"screenshot": ("pay.png", img_bytes, "image/png")},
        )
        assert r.status_code == 201

    blocked = client.post(
        "/api/orders",
        data={
            "product_id": str(prod_id),
            "quantity": "1",
            "payment_method": "alipay",
            "trade_no": "RATE_BLOCKED_3",
            "form_data_json": json.dumps({"account": "u@example.com", "password": "pw"}),
        },
        files={"screenshot": ("pay.png", img_bytes, "image/png")},
    )
    assert blocked.status_code == 429


def test_admin_stats_endpoint(client: TestClient, admin_headers: dict):
    assert client.get("/api/admin/stats").status_code == 401
    prod = client.get("/api/products").json()[0]
    img_bytes = make_test_png_bytes()

    r1 = client.post(
        "/api/orders",
        data={
            "product_id": str(prod["id"]),
            "quantity": "1",
            "payment_method": "alipay",
            "trade_no": "STATS_001",
            "form_data_json": json.dumps({"account": "s1@example.com", "password": "pw"}),
        },
        files={"screenshot": ("pay.png", img_bytes, "image/png")},
    )
    assert r1.status_code == 201

    r2 = client.post(
        "/api/orders",
        data={
            "product_id": str(prod["id"]),
            "quantity": "1",
            "payment_method": "wechat",
            "trade_no": "STATS_002",
            "form_data_json": json.dumps({"account": "s2@example.com", "password": "pw"}),
        },
        files={"screenshot": ("pay.png", img_bytes, "image/png")},
    )
    assert r2.status_code == 201

    orders = client.get("/api/admin/orders?status_filter=active", headers=admin_headers).json()
    client.patch(
        f"/api/admin/orders/{orders[0]['id']}/status",
        headers=admin_headers,
        json={"status": "completed", "admin_remark": "done"},
    )

    stats_resp = client.get("/api/admin/stats", headers=admin_headers)
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["pending_verify"] == 1
    assert stats["completed"] == 1
    assert stats["active_total"] == 1
    assert stats["total_orders"] == 2
    assert stats["today_orders"] == 2
    assert stats["today_completed"] == 1
    assert stats["today_revenue_cents"] == prod["price_cents"] * 2
