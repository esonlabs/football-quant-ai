"""Data quality reporting for the enrichment pipeline (Phase 7)."""
from __future__ import annotations

import logging
from typing import Any, Optional

from . import enrichment_storage

log = logging.getLogger(__name__)


def build_quality_report(
    *,
    competition: Optional[str] = None,
    season: Optional[str] = None,
    provider: Optional[str] = None,
) -> dict[str, Any]:
    """Aggregate per-table coverage and write a row to
    `data_quality_reports`."""
    fixtures = enrichment_storage.fetch_fixtures(
        competition=competition, season=season, limit=2000,
    )
    injuries = enrichment_storage.fetch_injuries(
        competition=competition, season=season, limit=2000,
    )
    lineups = enrichment_storage.fetch_lineups(
        competition=competition, limit=2000,
    )
    odds = enrichment_storage.fetch_live_odds(
        competition=competition, season=season, limit=2000,
    )
    xg = enrichment_storage.fetch_xg(
        competition=competition, season=season, limit=2000,
    )

    summary: dict[str, Any] = {
        "fixtures": _summarize_fixtures(fixtures),
        "injuries": _summarize_injuries(injuries),
        "lineups": _summarize_lineups(lineups),
        "live_odds": _summarize_odds(odds),
        "xg_stats": _summarize_xg(xg),
    }
    missing_groups: list[str] = []
    if summary["injuries"]["total"] == 0:
        missing_groups.append("injuries")
    if summary["lineups"]["total"] == 0:
        missing_groups.append("lineups")
    if summary["live_odds"]["total"] == 0:
        missing_groups.append("live_odds")
    if summary["xg_stats"]["total"] == 0:
        missing_groups.append("xg")
    summary["missing_groups"] = missing_groups
    summary["providers_used"] = _providers_used(
        fixtures, injuries, lineups, odds, xg,
    )
    enrichment_storage.write_quality_report(
        report_type="enrichment",
        provider=provider,
        competition=competition,
        season=season,
        total=int(sum(v["total"] for v in summary.values() if isinstance(v, dict))),
        complete=int(sum(v.get("complete", 0) for v in summary.values() if isinstance(v, dict))),
        partial=int(sum(v.get("partial", 0) for v in summary.values() if isinstance(v, dict))),
        missing_fields=missing_groups,
    )
    return summary


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _summarize_fixtures(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(rows)
    complete = sum(1 for r in rows if r.get("home_team") and r.get("away_team") and r.get("match_date"))
    return {"total": total, "complete": complete, "partial": total - complete}


def _summarize_injuries(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(rows)
    complete = sum(1 for r in rows if r.get("team") and r.get("player_name"))
    return {"total": total, "complete": complete, "partial": total - complete}


def _summarize_lineups(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(rows)
    starters = sum(1 for r in rows if r.get("is_starting"))
    return {"total": total, "complete": starters, "partial": total - starters}


def _summarize_odds(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(rows)
    complete = sum(
        1 for r in rows
        if r.get("home_odds") and r.get("draw_odds") and r.get("away_odds")
    )
    return {"total": total, "complete": complete, "partial": total - complete}


def _summarize_xg(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(rows)
    complete = sum(1 for r in rows if r.get("home_xg") is not None and r.get("away_xg") is not None)
    return {"total": total, "complete": complete, "partial": total - complete}


def _providers_used(*groups: list[dict[str, Any]]) -> list[str]:
    seen: set[str] = set()
    for g in groups:
        for r in g:
            p = r.get("provider")
            if p:
                seen.add(str(p))
    return sorted(seen)
