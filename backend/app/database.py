from collections.abc import Generator
from pathlib import Path
import random
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import Settings, get_settings


class Base(DeclarativeBase):
    """Base ORM class."""


def create_app_engine(settings: Settings | None = None):
    cfg = settings or get_settings()
    cfg.resolved_data_dir.mkdir(parents=True, exist_ok=True)
    cfg.screenshots_dir.mkdir(parents=True, exist_ok=True)
    cfg.qrcodes_dir.mkdir(parents=True, exist_ok=True)

    db_url = cfg.resolved_database_url
    connect_args = {}
    if db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(db_url, connect_args=connect_args, future=True)

    if db_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.close()

    return engine


_engine = create_app_engine()
SessionLocal = sessionmaker(bind=_engine, autocommit=False, autoflush=False, expire_on_commit=False)


def reconfigure_database(settings: Settings) -> None:
    """Re-bind database engine and sessionmaker (primarily for isolated tests)."""
    global _engine, SessionLocal
    _engine.dispose()
    _engine = create_app_engine(settings)
    SessionLocal = sessionmaker(bind=_engine, autocommit=False, autoflush=False, expire_on_commit=False)


def get_engine():
    return _engine


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_schema_migrations(engine=None) -> None:
    """为已存在的 SQLite 数据库执行轻量级增量字段迁移。"""
    target_engine = engine or _engine
    with target_engine.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(products)")).fetchall()}
        # 旧库若缺少 sold_count 字段，自动补列并为已有商品回填 50~100 随机初始销量
        if cols and "sold_count" not in cols:
            conn.execute(text("ALTER TABLE products ADD COLUMN sold_count INTEGER NOT NULL DEFAULT 0"))
            product_ids = [row[0] for row in conn.execute(text("SELECT id FROM products")).fetchall()]
            for pid in product_ids:
                conn.execute(
                    text("UPDATE products SET sold_count = :cnt WHERE id = :pid"),
                    {"cnt": random.randint(50, 100), "pid": pid},
                )
