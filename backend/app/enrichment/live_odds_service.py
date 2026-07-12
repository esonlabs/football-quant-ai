"""Live odds service (Phase 7).

Aggregates 1X2 odds across multiple bookmakers and computes a
market-average view. Used both by the enrichment endpoint and by
`odds_service.analyze_odds_value` to provide fresh odds if the user
didn't supply manual ones.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Optional

from . import enrichment_storage

log = logging.getLogger(__name__)


def stale_minutes() -> int:
    """How long an odds row is considered fresh."""
    try:
        return int(os.environ.get("LIVE_ODDS_STALE_MINUTES", "30") or 30)
    except (TypeError, ValueError):
        return 30


def _mean(xs: list[float]) -> Optional[float]:
    if not xs:
        return None
    return sum(xs) / len(xs)


def aggregate_odds(
    *,
    competition: Optional[str] = None,
    season: Optional[str] = None,
    match_date: Optional[str] = None,
    provider_match_id: Optional[str] = None,
    freshness_minutes: Optional[int] = None,
) -> dict[str, Any]:
    """Aggregate all 1X2 odds into a market-average view.

    Returns the per-bookmaker rows plus a `market_average` entry.
    """
    rows = enrichment_storage.fetch_live_odds(
        competition=competition,
        season=season,
        match_date=match_date,
        provider_match_id=provider_match_id,
        freshness_minutes=freshness_minutes,
        limit=2000,
    )
    if not rows:
        return {
            "items": [],
            "market_average": None,
            "freshness": "unavailable",
            "last_updated": None,
            "note": "未获取到实时赔率。",
        }
    # Group by bookmaker
    grouped: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        bm = r.get("bookmaker") or "unknown"
        grouped.setdefault(bm, []).append(r)

    bookmaker_summaries: list[dict[str, Any]] = []
    homes: list[float] = []
    draws: list[float] = []
    aways: list[float] = []
    for bm, items in grouped.items():
        # Use the freshest entry per bookmaker.
        items_sorted = sorted(
            items,
            key=lambda x: x.get("odds_timestamp") or "",
            reverse=True,
        )
        latest = items_sorted[0]
        h = _to_float(latest.get("home_odds"))
        d = _to_float(latest.get("draw_odds"))
        a = _to_float(latest.get("away_odds"))
        bookmaker_summaries.append({
            "bookmaker": bm,
            "home_odds": h,
            "draw_odds": d,
            "away_odds": a,
            "odds_timestamp": latest.get("odds_timestamp"),
            "provider": latest.get("provider"),
        })
        if h is not None:
            homes.append(h)
        if d is not None:
            draws.append(d)
        if a is not None:
            aways.append(a)
    market_average = None
    if homes or draws or aways:
        market_average = {
            "home_odds": _mean(homes),
            "draw_odds": _mean(draws),
            "away_odds": _mean(aways),
        }
    freshness = _classify_freshness(rows, freshness_minutes)
    last_updated = max(
        (r.get("odds_timestamp") or r.get("fetched_at") or "") for r in rows
    ) or None
    return {
        "items": bookmaker_summaries,
        "market_average": market_average,
        "freshness": freshness,
        "last_updated": last_updated,
        "note": "",
    }


def _to_float(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f:
        return None
    return f


def _classify_freshness(rows: list[dict[str, Any]], freshness_minutes: Optional[int] = None) -> str:
    if not rows:
        return "unavailable"
    limit = freshness_minutes if freshness_minutes is not None else stale_minutes()
    from datetime import datetime, timedelta
    cutoff = datetime.utcnow() - timedelta(minutes=max(1, int(limit)))
    for r in rows:
        ts = r.get("odds_timestamp")
        if not ts:
            continue
        try:
            d = datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            continue
        if d >= cutoff:
            return "fresh"
    return "stale"
