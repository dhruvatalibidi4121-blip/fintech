from __future__ import annotations

import logging
import time
import uuid
from collections import defaultdict, deque
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.migrations import run_startup_migrations
from app.api import (
    admin,
    ai,
    applications,
    auth,
    catalog,
    dashboard,
    demand,
    financial,
    geospatial,
    institutional,
    loans,
    market,
    network,
    payments,
    reports,
    subscriptions,
    users,
)
from app.integrations import bank_service
from app.models import User
from app.seed_demo import seed_demo_data
from app.services import catalog as catalog_seed
from app.services import subscriptions as subscription_seed

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("gram-setu")

app = FastAPI(
    title="GRAM-SETU AI",
    version="1.0.0",
    description=(
        "AI-powered hyperlocal business intelligence and financial advisory for "
        "rural entrepreneurs. Estimates are clearly labelled; AI output is advisory only."
    ),
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

_cors_origins = settings.cors_origins
if "*" in _cors_origins:
    logger.warning("CORS '*' with credentials is unsafe; credentials disabled for wildcard origin")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def _error_payload(request: Request, code: str, message: str, details=None) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    payload: dict[str, Any] = {"error": {"code": code, "message": message, "request_id": request_id}}
    if details is not None:
        payload["error"]["details"] = details
    # Keep FastAPI's conventional `detail` key for existing clients.
    payload["detail"] = message if not isinstance(details, list) else details
    return payload


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    details = [
        {"loc": list(err.get("loc", [])), "msg": err.get("msg", "Invalid value"), "type": err.get("type", "")}
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content=_error_payload(request, "validation_error", "Request validation failed", details),
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return JSONResponse(
        status_code=exc.status_code,
        headers=getattr(exc, "headers", None),
        content=_error_payload(request, "http_error", message),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", None)
    logger.exception(
        "Unhandled error request_id=%s method=%s path=%s",
        request_id, request.method, request.url.path,
    )
    return JSONResponse(
        status_code=500,
        content=_error_payload(
            request,
            "internal_error",
            f"An internal error occurred. Reference: {request_id}",
        ),
    )


_rate_buckets: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    if request.url.path.startswith("/api/") and not request.url.path.startswith("/api/docs"):
        ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "unknown")
        ip = ip.split(",")[0].strip()
        now = time.time()
        bucket = _rate_buckets[ip]
        while bucket and now - bucket[0] > 60:
            bucket.popleft()
        if len(bucket) >= settings.RATE_LIMIT_PER_MINUTE:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please slow down."},
            )
        bucket.append(now)
    return await call_next(request)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(self)"
    if settings.ENV != "development":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(engine)
    run_startup_migrations()
    db = SessionLocal()
    try:
        catalog_seed.seed(db)
        subscription_seed.seed_plans(db)
        if not db.query(User).first():
            seed_demo_data(db)
        logger.info("Database ready and reference data seeded")
    finally:
        db.close()
    bank_service.log_configuration()


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "env": settings.ENV,
        "llm": settings.ai_provider if settings.llm_enabled else "rule-based-fallback",
        "llm_model": settings.ai_model if settings.llm_enabled else None,
        "database": settings.DATABASE_URL.split("://")[0],
        "bank_integration": bank_service.connect_status()["state"],
    }


for router in (
    auth.router,
    users.router,
    subscriptions.plans_router,
    subscriptions.router,
    payments.router,
    catalog.router,
    market.router,
    geospatial.router,
    demand.router,
    network.router,
    loans.router,
    reports.router,
    ai.router,
    dashboard.router,
    applications.router,
    financial.router,
    institutional.router,
    admin.router,
):
    app.include_router(router, prefix="/api")
