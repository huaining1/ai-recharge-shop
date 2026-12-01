from io import BytesIO
from fastapi.testclient import TestClient
from PIL import Image
import pytest

from app.config import get_settings
from app.database import reconfigure_database
from app.main import create_app
from app.services.shop_service import order_rate_limiter


def make_test_png_bytes(color: tuple[int, int, int] = (34, 139, 230)) -> bytes:
    """Generate a valid in-memory PNG image for upload tests."""
    buf = BytesIO()
    img = Image.new("RGB", (240, 320), color=color)
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Isolated FastAPI TestClient backed by temporary SQLite and upload storage."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("ADMIN_USERNAME", "testadmin")
    monkeypatch.setenv("ADMIN_PASSWORD", "testpass123")
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-key-for-automated-tests-only")
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "100")
    monkeypatch.setenv("PUSH_PROVIDER", "none")

    get_settings.cache_clear()
    settings = get_settings()
    reconfigure_database(settings)
    order_rate_limiter.clear()

    app = create_app(seed_demo=True)
    with TestClient(app) as test_client:
        yield test_client

    get_settings.cache_clear()
    order_rate_limiter.clear()


@pytest.fixture()
def admin_headers(client: TestClient) -> dict[str, str]:
    """Authenticate as admin and return Authorization header dict."""
    resp = client.post(
        "/api/admin/login",
        json={"username": "testadmin", "password": "testpass123"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
