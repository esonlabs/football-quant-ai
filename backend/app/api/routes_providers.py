"""Provider API routes (Phase 7)."""
from __future__ import annotations

import logging
import time
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db.database import get_db
from ..providers import provider_cache, provider_health, provider_registry
from ..schemas.provider import (
    ProviderHealthResponse,
    ProviderHealthEntry,
    ProviderInfo,
    ProviderTestRequest,
    ProviderTestResponse,
    ProvidersResponse,
)

log = logging.getLogger(__name__)
router = APIRouter(tags=["providers"])


def _require_db(db: Optional[Session]) -> None:
    if db is None:
        raise HTTPException(status_code=503, detail="后端数据库不可用，请先生成 SQLite。")


DISCLAIMER = (
    "本系统不会伪造伤停、阵容、xG 或实时赔率。"
    "所有第三方 API 数据覆盖取决于套餐、授权范围和供应商返回结果。"
)


# ---------------------------------------------------------------------------
# List providers
# ---------------------------------------------------------------------------
@router.get("/providers", response_model=ProvidersResponse, summary="列出已注册的数据源")
def list_providers() -> ProvidersResponse:
    rows = provider_registry.provider_info()
    items = [
        ProviderInfo(
            provider=r["provider"],
            configured=r["configured"],
            enabled=r["enabled"],
            is_paid=r["is_paid"],
            capabilities=r.get("capabilities") or [],
            mode=r.get("mode") or "",
            rate_limit=r.get("rate_limit") or {},
            note=r.get("note") or "",
        )
        for r in rows
    ]
    return ProvidersResponse(
        providers=items,
        free_mode_only=provider_registry.free_mode_only(),
        disclaimer=DISCLAIMER,
    )


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@router.get("/providers/health", response_model=ProviderHealthResponse, summary="数据源健康检查")
def providers_health() -> ProviderHealthResponse:
    rows = provider_health.check_all(provider_registry.all_providers())
    items = [
        ProviderHealthEntry(
            provider=r["provider"],
            configured=r["configured"],
            enabled=r["enabled"],
            health=r["health"],
            last_success=r.get("last_success"),
            last_error=r.get("last_error"),
            used_today=int(r.get("used_today") or 0),
            daily_limit=int(r.get("daily_limit") or 0),
            cache_hit_rate=float(r.get("cache_hit_rate") or 0.0),
        )
        for r in rows
    ]
    return ProviderHealthResponse(
        providers=items,
        free_mode_only=provider_registry.free_mode_only(),
        disclaimer=DISCLAIMER,
    )


# ---------------------------------------------------------------------------
# Test
# ---------------------------------------------------------------------------
@router.post("/providers/test", response_model=ProviderTestResponse, summary="测试单个数据源")
def test_provider(req: ProviderTestRequest) -> ProviderTestResponse:
    p = provider_registry.get_provider(req.provider)
    if p is None:
        raise HTTPException(status_code=404, detail=f"未找到 provider: {req.provider}")
    started = time.time()
    if not p.is_configured():
        return ProviderTestResponse(
            provider=p.provider_name,
            configured=False,
            enabled=False,
            success=False,
            message="Provider 未配置 API Key，系统将使用免费公开数据模式。",
        )
    if p.is_paid and not p.is_enabled():
        return ProviderTestResponse(
            provider=p.provider_name,
            configured=True,
            enabled=False,
            success=False,
            message="付费 provider 未启用（ENABLE_PAID_PROVIDERS=false）。",
        )
    try:
        result = p.get_fixtures(competition=req.competition or "Premier League", season=req.season)
    except Exception as exc:  # noqa: BLE001
        log.warning("test_provider failed: %s", exc)
        return ProviderTestResponse(
            provider=p.provider_name,
            configured=True,
            enabled=True,
            success=False,
            message=f"调用失败: {exc}",
        )
    elapsed = (time.time() - started) * 1000
    sample = result.data[0] if isinstance(result.data, list) and result.data else None
    return ProviderTestResponse(
        provider=p.provider_name,
        configured=True,
        enabled=True,
        success=bool(result.success),
        message=result.error or ("OK" if result.success else "Provider returned no data"),
        sample=sample if isinstance(sample, dict) else None,
        elapsed_ms=round(elapsed, 1),
    )
