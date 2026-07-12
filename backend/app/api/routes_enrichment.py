"""Enrichment API routes (Phase 7 + Phase 8: 仅 admin 可触发同步)。"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth.dependencies import UserContext, require_admin_user
from ..core.config import PROCESSED_DIR
from ..db.database import get_db
from ..enrichment import (
    enrichment_service,
    enrichment_storage,
    fixture_sync_service,
    injury_service,
    lineup_service,
    live_odds_service,
    xg_service,
)
from ..enrichment import data_quality_service
from ..providers import provider_registry
from ..schemas.provider import (
    EnrichmentReportResponse,
    EnrichmentSyncRequest,
    EnrichmentSyncResponse,
    EnrichmentReportResponse as EnrichmentReportResp,
    InjuryItem,
    InjuriesResponse,
    LineupBlock,
    LineupsResponse,
    LiveOddsEntry,
    LiveOddsResponse,
    MatchEnrichment,
    XGResponse,
)

log = logging.getLogger(__name__)
router = APIRouter(tags=["enrichment"])


def _require_db(db: Optional[Session]) -> None:
    if db is None:
        raise HTTPException(status_code=503, detail="后端数据库不可用，请先生成 SQLite。")


# ---------------------------------------------------------------------------
# Sync（仅 admin）
# ---------------------------------------------------------------------------
@router.post(
    "/enrichment/sync",
    response_model=EnrichmentSyncResponse,
    summary="触发一次增强数据同步（仅 admin）",
)
def sync(
    req: EnrichmentSyncRequest,
    ctx: UserContext = Depends(require_admin_user),
) -> EnrichmentSyncResponse:
    p = provider_registry.get_provider(req.provider)
    if p is None:
        raise HTTPException(status_code=404, detail=f"未知 provider: {req.provider}")
    if not p.is_configured():
        return EnrichmentSyncResponse(
            provider=req.provider,
            synced={},
            failed=["provider_not_configured"],
            note="Provider 未配置 API Key，已跳过同步。",
        )
    if p.is_paid and not p.is_enabled():
        return EnrichmentSyncResponse(
            provider=req.provider,
            synced={},
            failed=["provider_disabled"],
            note="付费 provider 未启用（ENABLE_PAID_PROVIDERS=false），已跳过同步。",
        )
    synced: dict[str, int] = {}
    failed: list[str] = []
    cached_hits = 0
    for t in (req.sync_types or []):
        if t == "fixtures":
            res = fixture_sync_service.sync_fixtures(
                provider=req.provider,
                competition=req.competition or "Premier League",
                season=req.season,
                date=req.date,
            )
            synced["fixtures"] = int(res.get("synced") or 0)
            if res.get("cached"):
                cached_hits += 1
            failed.extend(res.get("failed") or [])
        elif t == "injuries":
            inj = p.get_injuries(competition=req.competition or "Premier League", season=req.season)
            if inj.success and isinstance(inj.data, list) and inj.data:
                n = enrichment_storage.upsert_injuries(inj.data)
                synced["injuries"] = n
                if inj.cached:
                    cached_hits += 1
            else:
                failed.append(f"injuries: {inj.error or 'no_data'}")
        elif t == "lineups":
            # Lineups require a provider_match_id. We try to look one
            # up from `fixtures_enriched`, otherwise we report a
            # clear error.
            rows = enrichment_storage.fetch_fixtures(
                competition=req.competition, match_date=req.date, limit=20,
            )
            total = 0
            any_ok = False
            for r in rows:
                pmid = r.get("provider_match_id")
                if not pmid:
                    continue
                lu = p.get_lineups(pmid)
                if lu.success and isinstance(lu.data, list) and lu.data:
                    total += enrichment_storage.upsert_lineups(lu.data)
                    any_ok = True
                    if lu.cached:
                        cached_hits += 1
            if any_ok:
                synced["lineups"] = total
            else:
                failed.append("lineups: no_match_id")
        elif t == "odds":
            odds = p.get_odds(competition=req.competition, date=req.date)
            if odds.success and isinstance(odds.data, list) and odds.data:
                n = enrichment_storage.upsert_live_odds(odds.data)
                synced["odds"] = n
                if odds.cached:
                    cached_hits += 1
            else:
                failed.append(f"odds: {odds.error or 'no_data'}")
        elif t == "xg":
            # xG is provider-specific; we delegate to provider_registry
            # dispatch.
            from ..providers.provider_registry import call_method
            xg_res = call_method(req.provider, "get_xg", provider_match_id=req.date or "")
            if xg_res.success and isinstance(xg_res.data, list) and xg_res.data:
                n = enrichment_storage.upsert_xg(xg_res.data)
                synced["xg"] = n
            else:
                failed.append(f"xg: {xg_res.error or 'no_data'}")
        else:
            failed.append(f"unknown_type:{t}")
    note = (
        f"部分数据来自缓存（{cached_hits} 次命中）。"
        if cached_hits else "本次同步全部走实时接口或本地 SQLite。"
    )
    return EnrichmentSyncResponse(
        provider=req.provider,
        synced=synced,
        failed=failed,
        cached=cached_hits > 0,
        note=note,
    )


# ---------------------------------------------------------------------------
# Match enrichment
# ---------------------------------------------------------------------------
@router.get(
    "/enrichment/match",
    response_model=MatchEnrichment,
    summary="获取单场比赛的聚合增强数据",
)
def get_match(
    competition: str = Query(...),
    home_team: str = Query(...),
    away_team: str = Query(...),
    match_date: Optional[str] = Query(None),
    refresh: bool = Query(False, description="是否在响应前尝试从 provider 拉取最新数据"),
) -> MatchEnrichment:
    return enrichment_service.get_match_enrichment(
        competition=competition,
        home_team=home_team,
        away_team=away_team,
        match_date=match_date,
        refresh=refresh,
    )


# ---------------------------------------------------------------------------
# Per-group endpoints
# ---------------------------------------------------------------------------
@router.get(
    "/enrichment/injuries",
    response_model=InjuriesResponse,
    summary="查询伤停列表",
)
def get_injuries(
    team: Optional[str] = Query(None),
    competition: Optional[str] = Query(None),
    season: Optional[str] = Query(None),
    match_date: Optional[str] = Query(None),
    limit: int = Query(200, ge=1, le=2000),
) -> InjuriesResponse:
    rows = enrichment_storage.fetch_injuries(
        team=team, competition=competition, season=season, match_date=match_date, limit=limit,
    )
    items = [InjuryItem(**_norm_injury_row(r)) for r in rows]
    return InjuriesResponse(
        items=items,
        total=len(items),
        provider=rows[0]["provider"] if rows else "",
        cached=False,
    )


@router.get(
    "/enrichment/lineups",
    response_model=LineupsResponse,
    summary="查询阵容",
)
def get_lineups(
    home_team: str = Query(...),
    away_team: str = Query(...),
    provider_match_id: Optional[str] = Query(None),
) -> LineupsResponse:
    summary = lineup_service.lineup_summary(
        home_team=home_team, away_team=away_team, provider_match_id=provider_match_id,
    )
    home_block = LineupBlock(
        formation=summary.get("home_formation"),
        starting=[_norm_lineup_row(p) for p in summary["home_block"]["starting"]],
        substitutes=[_norm_lineup_row(p) for p in summary["home_block"]["substitutes"]],
        availability=summary["home_block"]["availability"],
        provider=summary["home_block"]["starting"][0]["provider"] if summary["home_block"]["starting"] else "",
    )
    away_block = LineupBlock(
        formation=summary.get("away_formation"),
        starting=[_norm_lineup_row(p) for p in summary["away_block"]["starting"]],
        substitutes=[_norm_lineup_row(p) for p in summary["away_block"]["substitutes"]],
        availability=summary["away_block"]["availability"],
        provider=summary["away_block"]["starting"][0]["provider"] if summary["away_block"]["starting"] else "",
    )
    return LineupsResponse(
        home_team=home_block,
        away_team=away_block,
        provider=home_block.provider or away_block.provider,
        cached=False,
        note="" if (home_block.availability != "unavailable" or away_block.availability != "unavailable") else "暂未获取到阵容。",
    )


@router.get(
    "/enrichment/odds",
    response_model=LiveOddsResponse,
    summary="查询实时/赛前 1X2 赔率",
)
def get_odds(
    competition: Optional[str] = Query(None),
    season: Optional[str] = Query(None),
    match_date: Optional[str] = Query(None),
    provider_match_id: Optional[str] = Query(None),
    freshness_minutes: Optional[int] = Query(None, ge=1, le=720),
) -> LiveOddsResponse:
    agg = live_odds_service.aggregate_odds(
        competition=competition,
        season=season,
        match_date=match_date,
        provider_match_id=provider_match_id,
        freshness_minutes=freshness_minutes,
    )
    items = [LiveOddsEntry(**i) for i in (agg.get("items") or [])]
    return LiveOddsResponse(
        items=items,
        total=len(items),
        freshness=agg.get("freshness") or "unavailable",
        provider=items[0].provider if items else "",
        cached=False,
    )


@router.get(
    "/enrichment/xg",
    response_model=XGResponse,
    summary="查询 xG 统计",
)
def get_xg(
    home_team: str = Query(...),
    away_team: str = Query(...),
) -> XGResponse:
    s = xg_service.xg_summary(home_team=home_team, away_team=away_team)
    return XGResponse(
        home_xg=s.get("home_recent_xg_for"),
        away_xg=s.get("away_recent_xg_for"),
        home_np_xg=s.get("home_recent_xg_against"),
        away_np_xg=s.get("away_recent_xg_against"),
        coverage=float(s.get("coverage") or 0.0),
        sample_size=int(s.get("sample_size") or 0),
        provider="",
        cached=False,
    )


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
@router.get(
    "/enrichment/report",
    response_model=EnrichmentReportResponse,
    summary="读取增强数据报告 (Markdown)",
)
def get_report() -> EnrichmentReportResponse:
    path = Path(PROCESSED_DIR) / "enrichment_report.md"
    if not path.exists():
        return EnrichmentReportResponse(
            report_markdown=_empty_report(),
            disclaimer="本结果仅为数据分析参考，不构成投注建议。",
            generated_at=None,
        )
    try:
        return EnrichmentReportResponse(
            report_markdown=path.read_text(encoding="utf-8"),
            disclaimer="本结果仅为数据分析参考，不构成投注建议。",
            generated_at=None,
        )
    except OSError as exc:
        log.warning("Failed to read enrichment report: %s", exc)
        raise HTTPException(status_code=500, detail="读取报告失败")


def _empty_report() -> str:
    return (
        "# Football Quant AI 增强数据报告\n\n"
        "## 状态\n\n"
        "尚未运行增强数据同步。请通过命令行运行：\n\n"
        "```bash\n"
        "python backend/scripts/run_enrichment_pipeline.py \\\n"
        "  --provider api_football \\\n"
        "  --competition \"Premier League\" \\\n"
        "  --season \"2026-2027\" \\\n"
        "  --sync fixtures injuries odds\n"
        "```\n\n"
        "## 风险与限制\n\n"
        "- 第三方 API 数据覆盖取决于套餐、授权范围和供应商返回结果。\n"
        "- 系统不会伪造伤停、阵容、xG 或实时赔率。\n"
        "- 增强数据仅用于概率分析参考，不构成投注建议。\n"
    )


def _norm_injury_row(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider": r.get("provider", ""),
        "provider_injury_id": r.get("provider_injury_id"),
        "provider_match_id": r.get("provider_match_id"),
        "competition": r.get("competition"),
        "season": r.get("season"),
        "match_date": r.get("match_date"),
        "team": r.get("team", ""),
        "player_name": r.get("player_name", ""),
        "player_id": r.get("player_id"),
        "injury_type": r.get("injury_type"),
        "injury_reason": r.get("injury_reason"),
        "status": r.get("status") or "unknown",
        "expected_return_date": r.get("expected_return_date"),
        "severity": r.get("severity") or "unknown",
        "is_key_player": bool(r.get("is_key_player")),
        "source": r.get("source") or r.get("provider", ""),
        "data_quality": r.get("data_quality") or "ok",
        "fetched_at": r.get("fetched_at"),
    }


def _norm_lineup_row(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider": r.get("provider", ""),
        "provider_match_id": r.get("provider_match_id"),
        "competition": r.get("competition"),
        "season": r.get("season"),
        "match_date": r.get("match_date"),
        "team": r.get("team", ""),
        "player_name": r.get("player_name", ""),
        "player_id": r.get("player_id"),
        "position": r.get("position"),
        "shirt_number": r.get("shirt_number"),
        "is_starting": bool(r.get("is_starting")),
        "is_substitute": bool(r.get("is_substitute")),
        "formation": r.get("formation"),
        "minutes_played": r.get("minutes_played"),
        "source": r.get("source") or r.get("provider", ""),
        "data_quality": r.get("data_quality") or "ok",
        "fetched_at": r.get("fetched_at"),
    }
