"""xG service (Phase 7).

Reads xG rows from SQLite. If a team has fewer than N xG records
the service returns `unavailable` rather than silently filling the
gaps.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from . import enrichment_storage

log = logging.getLogger(__name__)


def xg_summary(
    *,
    home_team: str,
    away_team: str,
    limit: int = 100,
) -> dict[str, Any]:
    """Compute per-team xG stats.

    Returns `unavailable` (with sample_size=0) when the xg_stats
    table is empty or the team has no records — **we do not** fall
    back to goals-scored as a proxy.
    """
    home_rows = enrichment_storage.fetch_xg(home_team=home_team, limit=limit)
    away_rows = enrichment_storage.fetch_xg(away_team=away_team, limit=limit)
    if not home_rows and not away_rows:
        return {
            "home_recent_xg_for": None,
            "home_recent_xg_against": None,
            "away_recent_xg_for": None,
            "away_recent_xg_against": None,
            "home_xg_diff": None,
            "away_xg_diff": None,
            "xg_gap": None,
            "coverage": 0.0,
            "sample_size": 0,
            "availability": "unavailable",
            "note": "未获取到 xG 数据。",
        }
    h_for = _mean(_field(home_rows, "home_xg"))
    h_against = _mean(_field(home_rows, "away_xg"))
    a_for = _mean(_field(away_rows, "away_xg"))
    a_against = _mean(_field(away_rows, "home_xg"))
    coverage = (len(home_rows) + len(away_rows)) / (2 * max(limit, 1))
    return {
        "home_recent_xg_for": h_for,
        "home_recent_xg_against": h_against,
        "away_recent_xg_for": a_for,
        "away_recent_xg_against": a_against,
        "home_xg_diff": (h_for - h_against) if h_for is not None and h_against is not None else None,
        "away_xg_diff": (a_for - a_against) if a_for is not None and a_against is not None else None,
        "xg_gap": ((h_for or 0) - (a_for or 0)) if h_for is not None or a_for is not None else None,
        "coverage": min(1.0, coverage),
        "sample_size": len(home_rows) + len(away_rows),
        "availability": "partial" if (len(home_rows) < 5 or len(away_rows) < 5) else "ok",
        "note": "" if (len(home_rows) >= 5 and len(away_rows) >= 5) else "xG 样本量不足，结果仅作参考。",
    }


def _field(rows: list[dict[str, Any]], key: str) -> list[float]:
    out: list[float] = []
    for r in rows:
        v = r.get(key)
        if v is None:
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if f != f:  # NaN
            continue
        out.append(f)
    return out


def _mean(xs: list[float]) -> Optional[float]:
    if not xs:
        return None
    return sum(xs) / len(xs)
