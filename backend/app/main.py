from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import init_db
from app.web_portal import PORTAL_HTML
from app.routers import (
    admin,
    assets,
    audit,
    auth,
    categories,
    checklists,
    evidence,
    iot,
    notifications,
    quality,
    reports,
    work_orders,
)
from app.services.mqtt_listener import start_mqtt_listener, stop_mqtt_listener


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    start_mqtt_listener()
    yield
    stop_mqtt_listener()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="ProofOps AI – Universal Work Quality Verification Platform",
        description="AI-powered multi-industry work quality verification API with OpenCV/Vision, dynamic checklists, ESP32 IoT, configurable quality scoring, and ReportLab PDF reports.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    prefix = settings.API_PREFIX
    app.include_router(auth.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(categories.router, prefix=prefix)
    app.include_router(assets.router, prefix=prefix)
    app.include_router(checklists.router, prefix=prefix)
    app.include_router(work_orders.router, prefix=prefix)
    app.include_router(evidence.router, prefix=prefix)
    app.include_router(iot.router, prefix=prefix)
    app.include_router(quality.router, prefix=prefix)
    app.include_router(reports.router, prefix=prefix)
    app.include_router(notifications.router, prefix=prefix)
    app.include_router(audit.router, prefix=prefix)

    frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
    if frontend_dir.exists():
        app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

    @app.get("/", response_class=HTMLResponse, tags=["Web Portal"])
    def web_portal():
        index_file = frontend_dir / "index.html"
        if index_file.exists():
            return FileResponse(path=str(index_file), media_type="text/html")
        return HTMLResponse(content=PORTAL_HTML)

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        ico = frontend_dir / "favicon.svg"
        if ico.exists():
            return FileResponse(path=str(ico), media_type="image/svg+xml")
        return Response(status_code=204)

    @app.get("/health", tags=["Health"])
    def health_check():
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "ai_vision_provider": settings.AI_VISION_PROVIDER,
            "mqtt_enabled": settings.MQTT_ENABLED,
        }

    return app


app = create_app()
