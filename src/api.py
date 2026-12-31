import logging
import sqlite3
from time import monotonic

from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from config import CONFIG
from readiness import telemetry_status

from database import (
    initialize_database,
    configure_database
)

from assets import (
    initialize_assets,
    get_assets,
    label_asset_and_get
)

from alerts import (
    initialize_alerts,
    acknowledge_alert
)

from traffic_database import (
    initialize_traffic_database,
    get_capture_flows
)

from repository import (
    fetch_one,
    get_overview,
    get_scans,
    get_scan,
    get_scan_devices,
    get_traffic,
    get_capture,
    get_protocols,
    get_asset,
    get_alert,
    get_alert_history
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.started_at = monotonic()
    try:
        initialize_database()
        configure_database()
        initialize_traffic_database()
        initialize_assets()
        initialize_alerts()
    except (sqlite3.Error, OSError, RuntimeError):
        logger.exception("Database initialization failed. The API will report storage readiness separately.")
    else:
        logger.info("Network Monitor API initialized.")

    yield

    logger.info("Network Monitor API stopped.")


APP_VERSION = "1.0.0"

app = FastAPI(
    title="Network Monitor API",
    description=(
        "REST API for network discovery, "
        "traffic telemetry, asset management "
        "and behavioral security monitoring."
    ),
    version=APP_VERSION,
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=CONFIG.api.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "PATCH"],
    allow_headers=["Content-Type"]
)


class AssetLabelRequest(BaseModel):
    label: str = Field(
        min_length=1,
        max_length=100
    )


@app.get("/")
def root():
    return {
        "application": "Network Monitor",
        "version": APP_VERSION,
        "documentation": "/docs"
    }


@app.get("/api/health")
def health():
    try:
        fetch_one("SELECT 1 AS healthy")

        return {
            "status": "healthy",
            "database": "connected",
            "version": APP_VERSION
        }

    except Exception:
        logger.exception("Database health check failed.")

        raise HTTPException(
            status_code=503,
            detail="Database unavailable."
        )


@app.get("/api/overview")
def overview():
    return get_overview()


@app.get("/api/live")
def live():
    return {"status": "alive"}


@app.get("/api/status")
def status(request: Request):
    started_at = getattr(request.app.state, "started_at", monotonic())
    return {
        "liveness": "alive",
        "version": request.app.version,
        **telemetry_status(uptime=monotonic() - started_at),
    }


@app.get("/api/ready")
def ready(request: Request):
    if status(request)["readiness"] != "ready":
        raise HTTPException(status_code=503, detail="Database schema unavailable.")
    return {"status": "ready"}


@app.get("/api/assets")
def assets():
    return get_assets()


@app.get("/api/assets/{asset_id}")
def asset_details(asset_id: int):
    asset = get_asset(asset_id)

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset not found."
        )

    return asset


@app.patch("/api/assets/{asset_id}/label")
def update_asset_label(
    asset_id: int,
    request: AssetLabelRequest
):
    label = request.label.strip()

    if not label:
        raise HTTPException(
            status_code=422,
            detail="Label cannot be empty."
        )

    asset = label_asset_and_get(asset_id, label)
    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset not found."
        )

    return asset


@app.get("/api/scans")
def scans(
    limit: int = Query(
        default=min(50, CONFIG.api.max_query_limit),
        ge=1,
        le=CONFIG.api.max_query_limit
    )
):
    return get_scans(limit)


@app.get("/api/scans/{scan_id}")
def scan_details(scan_id: int):
    scan = get_scan(scan_id)

    if scan is None:
        raise HTTPException(
            status_code=404,
            detail="Scan not found."
        )

    return scan


@app.get("/api/scans/{scan_id}/devices")
def scan_devices(scan_id: int):
    if get_scan(scan_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Scan not found."
        )

    return get_scan_devices(scan_id)


@app.get("/api/traffic")
def traffic(
    limit: int = Query(
        default=min(50, CONFIG.api.max_query_limit),
        ge=1,
        le=CONFIG.api.max_query_limit
    )
):
    return get_traffic(limit)


@app.get("/api/traffic/{capture_id}")
def traffic_details(capture_id: int):
    capture = get_capture(capture_id)

    if capture is None:
        raise HTTPException(
            status_code=404,
            detail="Capture not found."
        )

    return capture


@app.get("/api/traffic/{capture_id}/protocols")
def traffic_protocols(capture_id: int):
    if get_capture(capture_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Capture not found."
        )

    return get_protocols(capture_id)


@app.get("/api/traffic/{capture_id}/flows")
def traffic_flows(
    capture_id: int,
    limit: int = Query(
        default=min(CONFIG.capture.flow_display_limit, CONFIG.api.max_query_limit),
        ge=1,
        le=CONFIG.api.max_query_limit
    )
):
    if get_capture(capture_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Capture not found."
        )

    return get_capture_flows(
        capture_id,
        limit=limit
    )


@app.get("/api/alerts")
def alerts(
    limit: int = Query(
        default=min(100, CONFIG.api.max_query_limit),
        ge=1,
        le=CONFIG.api.max_query_limit
    ),
    status: Literal[
        "open", "resolved"
    ] | None = None,

    source: Literal[
        "active", "passive"
    ] | None = None,

    severity: Literal[
        "info", "low", "medium", "high", "critical"
    ] | None = None
):
    return get_alert_history(
        limit=limit,
        status=status,
        source=source,
        severity=severity
    )


@app.get("/api/alerts/{alert_id}")
def alert_details(alert_id: int):
    alert = get_alert(alert_id)

    if alert is None:
        raise HTTPException(
            status_code=404,
            detail="Alert not found."
        )

    return alert


@app.patch("/api/alerts/{alert_id}/acknowledge")
def acknowledge(alert_id: int):
    if get_alert(alert_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Alert not found."
        )

    acknowledge_alert(alert_id)

    return get_alert(alert_id)
