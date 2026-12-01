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
        product_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(products)")).fetchall()}
        # 旧库若缺少 sold_count 字段，自动补列并为已有商品回填 50~100 随机初始销量
        if product_cols and "sold_count" not in product_cols:
            conn.execute(text("ALTER TABLE products ADD COLUMN sold_count INTEGER NOT NULL DEFAULT 0"))
            product_ids = [row[0] for row in conn.execute(text("SELECT id FROM products")).fetchall()]
            for pid in product_ids:
                conn.execute(
                    text("UPDATE products SET sold_count = :cnt WHERE id = :pid"),
                    {"cnt": random.randint(50, 100), "pid": pid},
                )

        order_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(orders)")).fetchall()}
        if order_cols:
            # 升级支持代理分销字段：为历史订单补齐默认归属与成本快照
            order_migrations = [
                ("agent_id", "ALTER TABLE orders ADD COLUMN agent_id INTEGER"),
                ("agent_name_snapshot", "ALTER TABLE orders ADD COLUMN agent_name_snapshot VARCHAR(100) NOT NULL DEFAULT ''"),
                ("agent_slug_snapshot", "ALTER TABLE orders ADD COLUMN agent_slug_snapshot VARCHAR(50) NOT NULL DEFAULT ''"),
                ("cost_unit_price_cents_snapshot", "ALTER TABLE orders ADD COLUMN cost_unit_price_cents_snapshot INTEGER NOT NULL DEFAULT 0"),
                ("cost_total_cents", "ALTER TABLE orders ADD COLUMN cost_total_cents INTEGER NOT NULL DEFAULT 0"),
                ("profit_cents", "ALTER TABLE orders ADD COLUMN profit_cents INTEGER NOT NULL DEFAULT 0"),
            ]
            added_cost_cols = False
            for col_name, ddl in order_migrations:
                if col_name not in order_cols:
                    conn.execute(text(ddl))
                    if col_name == "cost_total_cents":
                        added_cost_cols = True
            if added_cost_cols:
                conn.execute(
                    text(
                        "UPDATE orders SET "
                        "cost_unit_price_cents_snapshot = unit_price_cents_snapshot, "
                        "cost_total_cents = total_price_cents, "
                        "profit_cents = 0 "
                        "WHERE cost_total_cents = 0"
                    )
                )
