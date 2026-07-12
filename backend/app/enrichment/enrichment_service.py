"""Enrichment orchestrator (Phase 7).

Given a match (competition / home / away / date) this service:

1. Reads injuries / lineups / live_odds / xG from SQLite.
2. Optionally calls the configured providers to refresh data
   (only when the caller asks — by default the service is read-only).
3. Returns a single `MatchEnrichment` Pydantic-friendly dict that
   the API serialises and the prediction service consumes.

If no provider has been enabled, the service still works: it just
returns `null` for the affected groups and a clear note in
`data_quality`. We **never** fabricate data.
"""
from __future__ import annotations

import logging
import os
import time
from typing import Any, Optional

from ..providers import provider_registry
from ..schemas.provider import (
    DataQualityBadge,
    LineupBlock,
    LineupPlayer,
    MatchEnrichment,
)
from . import (
    enrichment_storage,
    injury_service,
    lineup_service,
    live_odds_service,
    xg_service,
)

log = logging.getLogger(__name__)


DISCLAIMER = (
    "本结果仅为数据分析参考，不构成投注建议。"
    "所有增强数据均来自第三方 API 或用户手动导入。"
    "如果 API 未返回伤停、阵容、xG 或实时赔率，系统不会伪造。"
)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def get_match_enrichment(
    *,
    competition: str,
    home_team: str,
    away_team: str,
    match_date: Optional[str] = None,
    refresh: bool = False,
) -> MatchEnrichment:
    """Aggregate all enrichment data for the given match.

    `refresh=True` will also try to call configured providers (when
    enabled) for injuries, lineups, odds. The default is False to
    keep the request cheap.
    """
    if refresh:
        _maybe_refresh(competition=competition, home_team=home_team, away_team=away_team, match_date=match_date)

    injuries = injury_service.injury_summary(
        home_team=home_team, away_team=away_team, match_date=match_date,
    )
    lineups = lineup_service.lineup_summary(
        home_team=home_team, away_team=away_team,
    )
    odds = live_odds_service.aggregate_odds(
        competition=competition, match_date=match_date,
    )
    xg = xg_service.xg_summary(home_team=home_team, away_team=away_team)

    home_lineup = LineupBlock(
        formation=lineups.get("home_formation"),
        starting=[LineupPlayer(**_norm_lineup(p)) for p in lineups["home_block"]["starting"]],
        substitutes=[LineupPlayer(**_norm_lineup(p)) for p in lineups["home_block"]["substitutes"]],
        availability=lineups["home_block"]["availability"],
        provider=lineups["home_block"]["starting"][0]["provider"] if lineups["home_block"]["starting"] else "",
    )
    away_lineup = LineupBlock(
        formation=lineups.get("away_formation"),
        starting=[LineupPlayer(**_norm_lineup(p)) for p in lineups["away_block"]["starting"]],
        substitutes=[LineupPlayer(**_norm_lineup(p)) for p in lineups["away_block"]["substitutes"]],
        availability=lineups["away_block"]["availability"],
        provider=lineups["away_block"]["starting"][0]["provider"] if lineups["away_block"]["starting"] else "",
    )
    quality = DataQualityBadge(
        has_injuries=bool(injuries["home_injury_count"] or injuries["away_injury_count"]),
        has_lineups=lineups["home_lineup_available"] and lineups["away_lineup_available"],
        has_live_odds=bool(odds.get("market_average")),
        has_xg=(xg.get("availability") in ("ok", "partial")),
        providers_used=_providers_in_use(injuries, lineups, odds, xg),
        missing_groups=_missing_groups(injuries, lineups, odds, xg),
        last_updated=odds.get("last_updated") or _now(),
        freshness=odds.get("freshness", "unknown"),
        note=_quality_note(injuries, lineups, odds, xg),
    )
    fixture = _best_effort_fixture(competition, home_team, away_team, match_date)
    return MatchEnrichment(
        competition=competition,
        home_team=home_team,
        away_team=away_team,
        match_date=match_date,
        fixture=fixture,
        injuries={
            "home_team": [_norm_injury(r) for r in injuries["rows_home"]],
            "away_team": [_norm_injury(r) for r in injuries["rows_away"]],
        },
        lineups={"home_team": home_lineup, "away_team": away_lineup},
        live_odds=odds,
        xg=xg,
        data_quality=quality,
        disclaimer=DISCLAIMER,
    )


def _norm_lineup(r: dict[str, Any]) -> dict[str, Any]:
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


def _norm_injury(r: dict[str, Any]) -> dict[str, Any]:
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


def _providers_in_use(injuries: dict[str, Any], lineups: dict[str, Any],
                      odds: dict[str, Any], xg: dict[str, Any]) -> list[str]:
    out: set[str] = set()
    for k in ("rows_home", "rows_away"):
        for r in injuries.get(k) or []:
            if r.get("provider"):
                out.add(str(r["provider"]))
    for k in ("home_block", "away_block"):
        for r in lineups.get(k, {}).get("starting", []) or []:
            if r.get("provider"):
                out.add(str(r["provider"]))
    for it in (odds.get("items") or []):
        if it.get("provider"):
            out.add(str(it["provider"]))
    return sorted(out)


def _missing_groups(injuries: dict[str, Any], lineups: dict[str, Any],
                   odds: dict[str, Any], xg: dict[str, Any]) -> list[str]:
    miss: list[str] = []
    if not (injuries.get("home_injury_count") or injuries.get("away_injury_count")):
        miss.append("injuries")
    if not (lineups.get("home_lineup_available") and lineups.get("away_lineup_available")):
        miss.append("lineups")
    if not (odds.get("market_average") and (odds.get("market_average") or {}).get("home_odds")):
        miss.append("live_odds")
    if xg.get("availability") == "unavailable":
        miss.append("xg")
    return miss


def _quality_note(injuries: dict[str, Any], lineups: dict[str, Any],
                 odds: dict[str, Any], xg: dict[str, Any]) -> str:
    miss = _missing_groups(injuries, lineups, odds, xg)
    if not miss:
        return "增强数据已就绪。免费数据源可能仍缺少部分字段。"
    return (
        "以下增强数据组暂未获取到："
        + "、".join(miss)
        + "。系统不会伪造这些字段，仅作为数据缺失记录。"
    )


def _best_effort_fixture(competition: str, home_team: str, away_team: str, match_date: Optional[str]) -> dict[str, Any]:
    rows = enrichment_storage.fetch_fixtures(
        competition=competition, match_date=match_date, limit=20,
    )
    for r in rows:
        if (r.get("home_team") or "").lower() == home_team.lower() and \
           (r.get("away_team") or "").lower() == away_team.lower():
            return r
    return {}


def _maybe_refresh(
    *,
    competition: str,
    home_team: str,
    away_team: str,
    match_date: Optional[str],
) -> None:
    """Best-effort refresh from configured providers. Each failure is
    logged but does not raise."""
    for provider_name in ("api_football", "sportmonks", "football_data_org", "macauslot"):
        p = provider_registry.get_provider(provider_name)
        if p is None or not p.is_enabled():
            continue
        try:
            inj = p.get_injuries(competition=competition)
            if inj.success and isinstance(inj.data, list):
                enrichment_storage.upsert_injuries(inj.data)
            lineups_res = None
            # Lineups require a provider_match_id; we don't have a
            # robust internal→provider id mapping by default, so we
            # skip lineups here. They are usually populated via the
            # manual CSV importer or `run_enrichment_pipeline.py`.
            odds_res = p.get_odds(competition=competition, date=match_date)
            if odds_res.success and isinstance(odds_res.data, list):
                enrichment_storage.upsert_live_odds(odds_res.data)
        except Exception as exc:  # noqa: BLE001
            log.warning("Provider %s refresh failed: %s", provider_name, exc)
