from functools import lru_cache
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AI充值小站"
    DATA_DIR: str = ""
    DATABASE_URL: str = ""

    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin123456"
    JWT_SECRET: str = "dev-insecure-secret-change-in-production"
    JWT_EXPIRE_HOURS: int = 72

    MAX_UPLOAD_MB: int = 5
    RATE_LIMIT_PER_MIN: int = 6
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    PUSH_PROVIDER: str = "none"
    WXPUSHER_APP_TOKEN: str = ""
    WXPUSHER_UID: str = ""
    SERVERCHAN_SENDKEY: str = ""
    WECOM_WEBHOOK_URL: str = ""
    ADMIN_BASE_URL: str = "http://localhost:5173/admin"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, value):
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                import json

                return json.loads(raw)
            return [item.strip() for item in raw.split(",") if item.strip()]
        return value

    @property
    def resolved_data_dir(self) -> Path:
        if self.DATA_DIR:
            candidate = Path(self.DATA_DIR)
            if not candidate.is_absolute():
                candidate = (BACKEND_DIR / candidate).resolve()
            return candidate
        return (PROJECT_ROOT / "data").resolve()

    @property
    def screenshots_dir(self) -> Path:
        return self.resolved_data_dir / "uploads" / "screenshots"

    @property
    def qrcodes_dir(self) -> Path:
        return self.resolved_data_dir / "uploads" / "qrcodes"

    @property
    def resolved_database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        db_path = self.resolved_data_dir / "app.db"
        return f"sqlite:///{db_path.as_posix()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
