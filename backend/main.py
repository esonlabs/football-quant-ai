"""FastAPI application entry point.

Run with:

    cd football-quant-ai/backend
    pip install -r requirements.txt
    uvicorn main:app --reload

Swagger UI: http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    routes_admin,
    routes_admin_cache,
    routes_auth,
    routes_backtest,
    routes_billing,
    routes_coverage,
    routes_competitions,
    routes_enrichment,
    routes_health,
    routes_matches,
    routes_odds,
    routes_predict,
    routes_predict_v2,
    routes_predict_worldcup,
    routes_providers,
    routes_reports,
    routes_seo,
    routes_teams,
    routes_user,
    routes_worldcup_teams,
)
from app.billing import plan_service
from app.core.config import API_DESCRIPTION, API_TITLE, API_VERSION, CORS_ORIGINS
from app.core.logging_config import configure_logging, get_logger
from app.db.database import get_engine
from app.user import user_storage

configure_logging()
log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown hooks."""
    log.info("Football Quant AI API starting (version %s)", API_VERSION)
    try:
        engine = get_engine()
        if engine is not None:
            user_storage.ensure_tables(engine)
            # 写入默认套餐（free / pro_monthly / pro_yearly / admin）
            try:
                n = plan_service.seed_plans()
                log.info("Plans seeded: %s", n)
            except Exception as exc:  # noqa: BLE001
                log.warning("seed_plans failed: %s", exc)
        else:
            log.warning("DB engine is None; phase 8 tables not ensured")
    except Exception as exc:  # noqa: BLE001
        log.exception("Startup init failed: %s", exc)
    yield
    log.info("Football Quant AI API shutting down")


app = FastAPI(
    title=API_TITLE,
    description=API_DESCRIPTION,
    version=API_VERSION,
    lifespan=lifespan,
)

# CORS — wide open for development; tighten in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    # The CORS specification does not allow credentialed responses with a
    # wildcard origin. Keep wildcard support for explicitly public APIs while
    # preventing an invalid browser configuration.
    allow_credentials="*" not in CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Mount all routes under /api.
app.include_router(routes_health.router, prefix="/api")
app.include_router(routes_competitions.router, prefix="/api")
app.include_router(routes_teams.router, prefix="/api")
app.include_router(routes_matches.router, prefix="/api")
app.include_router(routes_coverage.router, prefix="/api")
app.include_router(routes_predict.router, prefix="/api")
app.include_router(routes_predict_v2.router, prefix="/api")
app.include_router(routes_predict_worldcup.router, prefix="/api")
app.include_router(routes_backtest.router, prefix="/api")
app.include_router(routes_odds.router, prefix="/api")
app.include_router(routes_providers.router, prefix="/api")
app.include_router(routes_enrichment.router, prefix="/api")

# 第九阶段: 公开 SEO 接口
app.include_router(routes_seo.router, prefix="/api")

# 第八阶段
app.include_router(routes_auth.router, prefix="/api")
app.include_router(routes_billing.router, prefix="/api")
app.include_router(routes_user.router, prefix="/api")
app.include_router(routes_worldcup_teams.router, prefix="/api")
app.include_router(routes_reports.router, prefix="/api")
app.include_router(routes_admin.router, prefix="/api")
app.include_router(routes_admin_cache.router, prefix="/api")


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    """Friendly root response with links to the docs."""
    return {
        "service": API_TITLE,
        "version": API_VERSION,
        "docs": "/docs",
        "openapi": "/openapi.json",
        "health": "/api/health",
    }


@app.exception_handler(Exception)
async def _unhandled_exception_handler(request, exc):  # noqa: ANN001
    """Catch-all handler so a single bad request never kills the worker."""
    log.exception("Unhandled error on %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"error": "服务器内部错误"},
    )
