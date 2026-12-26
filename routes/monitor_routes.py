from __future__ import annotations

from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, HTTPException, Request

from config import get_settings
from database.connection import get_connection
from database.models import MonitorCreate, MonitorOut, MonitorUpdate
from database.repositories import (
    AlertRepo,
    MonitorRepo,
    SnapshotRepo,
)
from services.change_detector import ChangeDetector
from services.content_service import ContentService
from services.discovery_service import DiscoveryService
from services.notification_service import NotificationService
from services.pipeline_service import PipelineService
from services.relevance_service import RelevanceService
from services.tavily_client import TavilyClient
from utils.hashing import sha256_hash

router = APIRouter()


def _conn():
    settings = get_settings()
    return get_connection(settings.get("DB_PATH", "signalward.db"))


def _pipeline(conn):
    settings = get_settings()
    api_key = settings.get("TAVILY_API_KEY") or None
    mock_mode = settings.get("MOCK_MODE", True)
    tavily = TavilyClient(api_key=api_key, mock_mode=mock_mode)
    return PipelineService(
        discovery=DiscoveryService(search_client=tavily),
        content=ContentService(contents_client=tavily),
        detector=ChangeDetector(),
        relevance=RelevanceService(research_client=tavily),
        notification=NotificationService(
            alert_repo=AlertRepo(conn), webhook_url=settings.get("WEBHOOK_URL") or ""
        ),
    )


@router.get("/api/monitors", response_model=list[MonitorOut])
def list_monitors():
    conn = _conn()
    try:
        return MonitorRepo(conn).list_all()
    finally:
        conn.close()


@router.post("/api/monitors", response_model=MonitorOut, status_code=201)
def create_monitor(payload: MonitorCreate):
    conn = _conn()
    try:
        repo = MonitorRepo(conn)
        mid = repo.create(payload.model_dump())
        return repo.get(mid)
    finally:
        conn.close()


@router.get("/api/monitors/{monitor_id}", response_model=MonitorOut)
def get_monitor(monitor_id: int):
    conn = _conn()
    try:
        monitor = MonitorRepo(conn).get(monitor_id)
        if not monitor:
            raise HTTPException(status_code=404, detail="Monitor not found")
        return monitor
    finally:
        conn.close()


@router.patch("/api/monitors/{monitor_id}", response_model=MonitorOut)
def update_monitor(monitor_id: int, payload: MonitorUpdate):
    conn = _conn()
    try:
        repo = MonitorRepo(conn)
        if not repo.get(monitor_id):
            raise HTTPException(status_code=404, detail="Monitor not found")
        fields = {
            k: v
            for k, v in payload.model_dump(exclude_unset=True).items()
            if v is not None
        }
        repo.update(monitor_id, fields)
        return repo.get(monitor_id)
    finally:
        conn.close()


@router.delete("/api/monitors/{monitor_id}", status_code=204)
def delete_monitor(monitor_id: int):
    conn = _conn()
    try:
        if not MonitorRepo(conn).delete(monitor_id):
            raise HTTPException(status_code=404, detail="Monitor not found")
    finally:
        conn.close()
    return None


@router.post("/api/check")
async def check_monitor(request: Request):
    body = await request.json()
    monitor_id = body.get("monitor_id")
    conn = _conn()
    try:
        if monitor_id is not None:
            monitor = MonitorRepo(conn).get(monitor_id)
            if not monitor:
                raise HTTPException(status_code=404, detail="Monitor not found")
        else:
            target = (body.get("target") or "").strip()
            if not target:
                raise HTTPException(status_code=400, detail="Target is required")
            monitor = {
                "id": None,
                "name": target,
                "target": target,
                "keywords": body.get("keywords", []),
            }
        try:
            result = await _pipeline(conn).run_monitor(
                monitor,
                snapshot_repo=SnapshotRepo(conn),
                alert_repo=AlertRepo(conn),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=502, detail=f"Upstream API error: {exc}"
            ) from exc
        return result
    finally:
        conn.close()


@router.post("/api/simulate")
async def simulate_monitor(request: Request):
    body = await request.json()
    monitor_id = body.get("monitor_id")
    conn = _conn()
    try:
        if monitor_id is not None:
            monitor = MonitorRepo(conn).get(monitor_id)
            if not monitor:
                raise HTTPException(status_code=404, detail="Monitor not found")
        else:
            target = (body.get("target") or "").strip() or "https://example.com"
            monitor = {
                "id": None,
                "name": target,
                "target": target,
                "keywords": body.get("keywords", []),
            }

        settings = get_settings()
        pipeline = _pipeline(conn)
        snap_repo = SnapshotRepo(conn)
        alert_repo = AlertRepo(conn)

        if not settings.get("MOCK_MODE", True):
            try:
                result = await pipeline.simulate(
                    monitor, snapshot_repo=snap_repo, alert_repo=alert_repo
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            except httpx.HTTPError as exc:
                raise HTTPException(
                    status_code=502, detail=f"Upstream API error: {exc}"
                ) from exc
            return {"simulation": result}

        # In mock mode, synthesize a realistic content update so the user can
        # preview change detection, unified diff rendering, and alert creation.
        url = await pipeline.discovery.resolve_url(monitor.get("target", ""))
        latest = snap_repo.get_latest(monitor["id"]) if monitor.get("id") else None
        if latest is not None:
            previous_md = latest["markdown"]
            title = monitor.get("name") or url
        else:
            fetched = await pipeline.content.fetch(url)
            previous_md = fetched["markdown"]
            title = fetched.get("title") or monitor.get("name") or url
            if monitor.get("id"):
                snap_repo.create(
                    monitor["id"], url, previous_md, fetched["hash"]
                )

        kw_note = (
            f"Matching keywords: {', '.join(monitor['keywords'])}."
            if monitor.get("keywords")
            else "Simulated policy & pricing revision."
        )
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] + " UTC"
        if "## Section A" in previous_md:
            simulated_md = previous_md.replace(
                "Some stable baseline content for change-detection testing.",
                f"Updated content detected during simulation ({stamp}). {kw_note}",
            )
            if simulated_md == previous_md:
                simulated_md = (
                    previous_md.rstrip()
                    + f"\n\n### Simulated Update ({stamp})\n{kw_note}\n"
                )
        else:
            simulated_md = (
                previous_md.rstrip()
                + f"\n\n### Simulated Update ({stamp})\n{kw_note}\n"
            )

        diff_res = pipeline.detector.detect(previous_md, simulated_md)
        relevance = pipeline.relevance.tier2_filter(
            simulated_md, monitor.get("keywords", [])
        )
        alert = None
        if diff_res["changed"] and relevance.get("relevant"):
            alert = {
                "monitor_id": monitor.get("id"),
                "url": url,
                "title": f"[Simulated] {title}",
                "summary": diff_res["diff_truncated"][:500],
                "severity": "high" if relevance["score"] > 0.7 else "medium",
                "diff": diff_res["diff_truncated"],
            }
            pipeline.notification.alert_repo = alert_repo
            await pipeline.notification.dispatch(alert)

        if monitor.get("id"):
            snap_repo.create(
                monitor["id"], url, simulated_md, sha256_hash(simulated_md)
            )

        return {
            "simulation": {
                "monitor_id": monitor.get("id"),
                "url": url,
                "changed": diff_res["changed"],
                "reason": diff_res["reason"],
                "diff": diff_res["diff_truncated"],
                "similarity": diff_res["similarity"],
                "relevance": relevance,
                "alert": alert,
            }
        }
    finally:
        conn.close()
