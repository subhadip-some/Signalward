from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from config import get_settings
from database.connection import get_connection, init_db
from routes.alert_routes import router as alert_router
from routes.dashboard_routes import router as dashboard_router
from routes.monitor_routes import router as monitor_router
from scheduler.monitoring_jobs import scan_due_monitors
from scheduler.scheduler import SchedulerManager
from services.change_detector import ChangeDetector
from services.content_service import ContentService
from services.discovery_service import DiscoveryService
from services.notification_service import NotificationService
from services.pipeline_service import PipelineService
from services.relevance_service import RelevanceService
from services.tavily_client import TavilyClient

BASE_DIR = Path(__file__).resolve().parent
scheduler_mgr = SchedulerManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    db_path = settings.get("DB_PATH", str(BASE_DIR / "signalward.db"))
    init_db(db_path)
    scheduler_mgr.start()

    api_key = settings.get("TAVILY_API_KEY") or None
    mock_mode = settings.get("MOCK_MODE", True)
    tavily = TavilyClient(api_key=api_key, mock_mode=mock_mode)
    pipeline = PipelineService(
        discovery=DiscoveryService(search_client=tavily),
        content=ContentService(contents_client=tavily),
        detector=ChangeDetector(),
        relevance=RelevanceService(research_client=tavily),
        notification=NotificationService(
            alert_repo=None,
            webhook_url=settings.get("WEBHOOK_URL") or "",
        ),
    )

    async def _monitor_scan_job():
        from database.repositories import AlertRepo, MonitorRepo, SnapshotRepo

        conn = get_connection(db_path)
        try:
            await scan_due_monitors(
                pipeline,
                MonitorRepo(conn),
                SnapshotRepo(conn),
                AlertRepo(conn),
            )
        finally:
            conn.close()

    scheduler_mgr.add_job(
        _monitor_scan_job,
        "interval",
        seconds=60,
        id="monitor_scan",
        replace_existing=True,
    )
    try:
        yield
    finally:
        scheduler_mgr.shutdown()


app = FastAPI(title="Signalward", lifespan=lifespan)

app.include_router(dashboard_router)
app.include_router(monitor_router)
app.include_router(alert_router)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
