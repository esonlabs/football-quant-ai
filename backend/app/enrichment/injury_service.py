"""Injury service (Phase 7).

Reads injury rows from the SQLite table populated by the providers /
manual CSV importer and produces a small, structured impact summary
that the prediction model can use as a *small* adjustment feature.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from . import enrichment_storage

log = logging.getLogger(__name__)


SEVERITY_SCORE = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "unknown": 1,  # treat unknown as low so we don't punish uncertainty
}


def _is_for_team(row: dict[str, Any], team: str) -> bool:
    if not team:
        return False
    t = (row.get("team") or "").strip().lower()
    return t == team.strip().lower()


def _is_relevant(row: dict[str, Any], match_date: Optional[str]) -> bool:
    if not match_date:
        return True
    md = (row.get("match_date") or "").strip()
    if not md:
        # Indefinite injuries (no match_date) are still relevant
        return True
    return md <= match_date


def injury_summary(
    *,
    home_team: str,
    away_team: str,
    match_date: Optional[str] = None,
) -> dict[str, Any]:
    """Compute the per-team injury impact summary used by the prediction.

    Returns a dict with `home_*` / `away_*` counts, severity scores,
    and `injury_impact_gap` (positive ⇒ away team worse off, slight
    edge to home). If the injury table is empty, returns None for
    most fields — the model is supposed to interpret "no data" as
    "unknown", never as "no injuries".
    """
    rows = enrichment_storage.fetch_injuries(match_date=match_date, limit=2000)
    home_rows = [r for r in rows if _is_for_team(r, home_team) and _is_relevant(r, match_date)]
    away_rows = [r for r in rows if _is_for_team(r, away_team) and _is_relevant(r, match_date)]

    def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
        severity = 0
        key_player_out = 0
        suspended = 0
        for r in rows:
            sev = (r.get("severity") or "unknown").lower()
            severity += SEVERITY_SCORE.get(sev, 1)
            if r.get("is_key_player"):
                key_player_out += 1
            if (r.get("status") or "").lower() in ("out", "suspended"):
                suspended += 1
            if r.get("is_key_player") and (r.get("status") or "").lower() in ("out", "suspended"):
                severity += 2  # extra key-player penalty
        return {
            "count": len(rows),
            "key_player_out_count": key_player_out,
            "suspended_count": suspended,
            "severity_score": severity,
        }

    h = _summary(home_rows)
    a = _summary(away_rows)
    impact_gap = a["severity_score"] - h["severity_score"]
    return {
        "home_team": home_team,
        "away_team": away_team,
        "home_injury_count": h["count"],
        "away_injury_count": a["count"],
        "home_key_player_out_count": h["key_player_out_count"],
        "away_key_player_out_count": a["key_player_out_count"],
        "home_suspended_count": h["suspended_count"],
        "away_suspended_count": a["suspended_count"],
        "home_injury_severity_score": h["severity_score"],
        "away_injury_severity_score": a["severity_score"],
        "injury_impact_gap": impact_gap,
        "rows_home": home_rows,
        "rows_away": away_rows,
    }
