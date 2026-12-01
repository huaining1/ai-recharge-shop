from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import database
from app.config import PROJECT_ROOT, get_settings
from app.database import Base
from app.routers import admin, agent, public
from app.services.shop_service import (
    desensitize_expired_orders,
    get_or_create_shop_setting,
    seed_initial_data,
)


def create_app(seed_demo: bool = True) -> FastAPI:
    """Create and configure FastAPI application instance."""
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        engine = database.get_engine()
        Base.metadata.create_all(bind=engine)
        database.ensure_schema_migrations(engine)
        with database.SessionLocal() as db:
            if seed_demo:
                seed_initial_data(db)
            setting = get_or_create_shop_setting(db)
            desensitize_expired_orders(db, setting.auto_desensitize_hours)
        yield
        database.get_engine().dispose()

    app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

    if settings.CORS_ORIGINS:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.CORS_ORIGINS,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.include_router(public.router)
    app.include_router(agent.router)
    app.include_router(admin.router)

    # Serve compiled Vue frontend in production/single-container mode when dist exists
    dist_dir = Path(PROJECT_ROOT / "frontend" / "dist")
    assets_dir = dist_dir / "assets"
    if dist_dir.is_dir():
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API endpoint not found")
            candidate = (dist_dir / full_path).resolve()
            if full_path and candidate.is_file() and dist_dir.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
