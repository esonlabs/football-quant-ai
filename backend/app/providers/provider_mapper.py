"""Provider data normaliser (Phase 7).

Maps raw third-party payloads into the standard internal fields
defined in `app.schemas.provider`. The mappers are **explicit** and
return a dict with all fields; missing fields stay None.

This module is deliberately pure-Python with no I/O — it is unit-
testable by passing dict fixtures in.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Standard enums
# ---------------------------------------------------------------------------
MATCH_STATUSES = {
    "scheduled", "live", "halftime", "finished",
    "postponed", "cancelled", "abandoned", "unknown",
}
INJURY_STATUSES = {
    "out", "doubtful", "questionable", "suspended", "returned", "unknown",
}
SEVERITY_LEVELS = {"low", "medium", "high", "unknown"}
MARKET_TYPES = {"1x2", "asian_handicap", "over_under", "both_teams_to_score", "unknown"}


def _norm_enum(value: Any, allowed: set[str], default: str = "unknown") -> str:
    if value is None:
        return default
    s = str(value).strip().lower()
    return s if s in allowed else default


# ---------------------------------------------------------------------------
# Mappers
# ---------------------------------------------------------------------------
def map_fixture(provider: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Normalise a raw provider fixture into the standard fields."""
    return {
        "provider": provider,
        "provider_match_id": str(raw.get("id") or raw.get("match_id") or raw.get("fixture_id") or ""),
        "competition": raw.get("competition") or raw.get("league_name"),
        "season": raw.get("season"),
        "match_date": raw.get("match_date") or raw.get("date") or raw.get("kickoff_date"),
        "kickoff_time": raw.get("kickoff_time") or raw.get("time") or raw.get("kickoff"),
        "home_team": raw.get("home_team") or raw.get("home") or raw.get("home_name"),
        "away_team": raw.get("away_team") or raw.get("away") or raw.get("away_name"),
        "home_score": raw.get("home_score") or raw.get("home_goals"),
        "away_score": raw.get("away_score") or raw.get("away_goals"),
        "match_status": _norm_enum(
            raw.get("status") or raw.get("match_status") or raw.get("state"),
            MATCH_STATUSES,
        ),
        "minute": raw.get("minute") or raw.get("match_minute"),
        "venue": raw.get("venue") or raw.get("stadium"),
        "city": raw.get("city"),
        "country": raw.get("country"),
        "referee": raw.get("referee"),
        "source": raw.get("source") or provider,
        "data_quality": raw.get("data_quality") or "ok",
        "fetched_at": raw.get("fetched_at"),
    }


def map_injury(provider: str, raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider": provider,
        "provider_injury_id": str(raw.get("id") or raw.get("injury_id") or ""),
        "provider_match_id": raw.get("match_id") or raw.get("fixture_id"),
        "competition": raw.get("competition"),
        "season": raw.get("season"),
        "match_date": raw.get("match_date"),
        "team": raw.get("team") or raw.get("team_name"),
        "player_name": raw.get("player_name") or raw.get("player") or raw.get("name"),
        "player_id": str(raw.get("player_id") or ""),
        "injury_type": raw.get("injury_type") or raw.get("type"),
        "injury_reason": raw.get("reason") or raw.get("injury_reason"),
        "status": _norm_enum(raw.get("status"), INJURY_STATUSES),
        "expected_return_date": raw.get("expected_return") or raw.get("return_date"),
        "severity": _norm_enum(raw.get("severity") or raw.get("level"), SEVERITY_LEVELS),
        "is_key_player": bool(raw.get("is_key_player") or raw.get("key_player") or False),
        "source": raw.get("source") or provider,
        "data_quality": raw.get("data_quality") or "ok",
        "fetched_at": raw.get("fetched_at"),
    }


def map_lineup_player(provider: str, raw: dict[str, Any]) -> dict[str, Any]:
    is_starting = bool(raw.get("is_starting") or raw.get("starter"))
    is_sub = bool(raw.get("is_substitute") or raw.get("substitute"))
    return {
        "provider": provider,
        "provider_match_id": raw.get("match_id") or raw.get("fixture_id"),
        "competition": raw.get("competition"),
        "season": raw.get("season"),
        "match_date": raw.get("match_date"),
        "team": raw.get("team") or raw.get("team_name"),
        "player_name": raw.get("player_name") or raw.get("player") or raw.get("name"),
        "player_id": str(raw.get("player_id") or ""),
        "position": raw.get("position"),
        "shirt_number": raw.get("shirt_number") or raw.get("number"),
        "is_starting": is_starting,
        "is_substitute": is_sub,
        "formation": raw.get("formation"),
        "minutes_played": raw.get("minutes") or raw.get("minutes_played"),
        "source": raw.get("source") or provider,
        "data_quality": raw.get("data_quality") or "ok",
        "fetched_at": raw.get("fetched_at"),
    }


def map_live_odds(provider: str, raw: dict[str, Any]) -> dict[str, Any]:
    home_odds = raw.get("home_odds") or raw.get("home") or raw.get("odds_home")
    draw_odds = raw.get("draw_odds") or raw.get("draw") or raw.get("odds_draw")
    away_odds = raw.get("away_odds") or raw.get("away") or raw.get("odds_away")
    overround: Optional[float] = None
    if home_odds and draw_odds and away_odds:
        try:
            overround = (1.0 / float(home_odds) + 1.0 / float(draw_odds) + 1.0 / float(away_odds)) - 1.0
        except (TypeError, ValueError, ZeroDivisionError):
            overround = None
    return {
        "provider": provider,
        "provider_match_id": raw.get("match_id") or raw.get("fixture_id"),
        "competition": raw.get("competition"),
        "season": raw.get("season"),
        "match_date": raw.get("match_date"),
        "home_team": raw.get("home_team") or raw.get("home_name"),
        "away_team": raw.get("away_team") or raw.get("away_name"),
        "bookmaker": raw.get("bookmaker") or raw.get("bookie") or "unknown",
        "market_type": _norm_enum(raw.get("market_type") or raw.get("market"), MARKET_TYPES),
        "home_odds": _safe_float(home_odds),
        "draw_odds": _safe_float(draw_odds),
        "away_odds": _safe_float(away_odds),
        "overround": overround,
        "odds_timestamp": raw.get("timestamp") or raw.get("odds_timestamp") or raw.get("updated"),
        "source": raw.get("source") or provider,
        "data_quality": raw.get("data_quality") or "ok",
        "fetched_at": raw.get("fetched_at"),
    }


def map_xg(provider: str, raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider": provider,
        "provider_match_id": raw.get("match_id") or raw.get("fixture_id"),
        "competition": raw.get("competition"),
        "season": raw.get("season"),
        "match_date": raw.get("match_date"),
        "home_team": raw.get("home_team") or raw.get("home"),
        "away_team": raw.get("away_team") or raw.get("away"),
        "home_xg": _safe_float(raw.get("home_xg") or raw.get("xg_home")),
        "away_xg": _safe_float(raw.get("away_xg") or raw.get("xg_away")),
        "home_np_xg": _safe_float(raw.get("home_np_xg")),
        "away_np_xg": _safe_float(raw.get("away_np_xg")),
        "source": raw.get("source") or provider,
        "data_quality": raw.get("data_quality") or "ok",
        "fetched_at": raw.get("fetched_at"),
    }


def _safe_float(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f:  # NaN
        return None
    return f
