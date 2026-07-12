"""Repository layer: thin SQL accessors that don't leak ORM internals
to the service layer.

We use raw SQL via SQLAlchemy's `text()` rather than the ORM models
defined in Phase 1's `scripts/schemas.py` — that keeps the API server
decoupled from the fetcher's internal table layout, and avoids a
circular import (the API lives outside `scripts/`).
"""
from __future__ import annotations

import logging
from typing import Any, Iterable, Optional

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ..utils.team_normalizer import normalize_team_name

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Competitions
# ---------------------------------------------------------------------------
def list_competitions(db: Session) -> list[dict[str, Any]]:
    """Return all competitions with row counts and season spans."""
    if db is None:
        return []
    rows = db.execute(text("""
        SELECT c.name AS competition,
               c.country AS country,
               COUNT(m.id) AS match_count,
               COUNT(DISTINCT m.season) AS season_count
        FROM competitions c
        LEFT JOIN matches m ON m.competition_id = c.id
        GROUP BY c.id
        ORDER BY match_count DESC
    """)).fetchall()
    return [
        {
            "competition": r.competition,
            "country": r.country,
            "match_count": int(r.match_count or 0),
            "season_count": int(r.season_count or 0),
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Teams
# ---------------------------------------------------------------------------
def list_teams(
    db: Session,
    *,
    competition: Optional[str] = None,
    season: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    """Return distinct teams with match counts.

    Filtering is applied via joins on matches.
    Optimized with CTE to avoid slow OR condition in JOIN.
    """
    if db is None:
        return []
    where = ["1=1"]
    params: dict[str, Any] = {"limit": int(limit)}
    if competition:
        where.append("c.name = :competition")
        params["competition"] = competition
    if season:
        where.append("tm.season = :season")
        params["season"] = season
    if search:
        where.append("LOWER(t.name) LIKE :search")
        params["search"] = f"%{search.lower()}%"

    sql = text(f"""
        WITH team_matches AS (
            SELECT home_team_id AS team_id, id AS match_id, competition_id, season
            FROM matches
            UNION ALL
            SELECT away_team_id AS team_id, id AS match_id, competition_id, season
            FROM matches
        )
        SELECT t.name AS team,
               c.name AS competition,
               COUNT(tm.match_id) AS match_count
        FROM team_matches tm
        JOIN teams t ON tm.team_id = t.id
        JOIN competitions c ON tm.competition_id = c.id
        WHERE {' AND '.join(where)}
        GROUP BY t.id, c.id
        ORDER BY match_count DESC
        LIMIT :limit
    """)
    rows = db.execute(sql, params).fetchall()
    return [
        {
            "team": r.team,
            "competition": r.competition,
            "match_count": int(r.match_count or 0),
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Matches
# ---------------------------------------------------------------------------
def list_matches(
    db: Session,
    *,
    competition: Optional[str] = None,
    season: Optional[str] = None,
    team: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """Return paginated matches + total count."""
    if db is None:
        return {"items": [], "total": 0, "limit": limit, "offset": offset}

    where = ["1=1"]
    params: dict[str, Any] = {"limit": int(limit), "offset": int(offset)}
    if competition:
        where.append("c.name = :competition")
        params["competition"] = competition
    if season:
        where.append("m.season = :season")
        params["season"] = season
    if team:
        norm_team = normalize_team_name(team) or team
        where.append("(th.name = :team OR ta.name = :team)")
        params["team"] = norm_team

    where_sql = " AND ".join(where)

    # Total count
    total_sql = text(f"""
        SELECT COUNT(*) AS n
        FROM matches m
        JOIN competitions c ON m.competition_id = c.id
        LEFT JOIN teams th ON m.home_team_id = th.id
        LEFT JOIN teams ta ON m.away_team_id = ta.id
        WHERE {where_sql}
    """)
    total = int(db.execute(total_sql, params).scalar() or 0)

    # Page
    page_sql = text(f"""
        SELECT m.id AS id,
               c.name AS competition,
               m.season AS season,
               m.tournament_year AS tournament_year,
               m.match_date AS match_date,
               m.round AS round,
               th.name AS home_team,
               ta.name AS away_team,
               m.home_score AS home_score,
               m.away_score AS away_score,
               m.full_time_result AS full_time_result,
               m.half_time_home_score AS half_time_home_score,
               m.half_time_away_score AS half_time_away_score,
               m.home_shots AS home_shots,
               m.away_shots AS away_shots,
               m.home_corners AS home_corners,
               m.away_corners AS away_corners,
               m.home_odds AS home_odds,
               m.draw_odds AS draw_odds,
               m.away_odds AS away_odds,
               m.stadium AS stadium,
               m.city AS city,
               m.country AS country,
               m.source AS source,
               m.data_quality AS data_quality
        FROM matches m
        JOIN competitions c ON m.competition_id = c.id
        LEFT JOIN teams th ON m.home_team_id = th.id
        LEFT JOIN teams ta ON m.away_team_id = ta.id
        WHERE {where_sql}
        ORDER BY m.match_date DESC, m.id DESC
        LIMIT :limit OFFSET :offset
    """)
    rows = db.execute(page_sql, params).fetchall()
    items = [dict(r._mapping) for r in rows]
    # Convert dates / non-JSON-safe types
    for it in items:
        if it.get("match_date") is not None:
            it["match_date"] = str(it["match_date"])
    return {"items": items, "total": total, "limit": limit, "offset": offset}


# ---------------------------------------------------------------------------
# Coverage logs
# ---------------------------------------------------------------------------
def list_coverage_logs(db: Session, limit: int = 200) -> list[dict[str, Any]]:
    if db is None:
        return []
    rows = db.execute(text("""
        SELECT source, competition, season, status, message,
               row_count, created_at
        FROM coverage_logs
        ORDER BY id DESC
        LIMIT :limit
    """), {"limit": int(limit)}).fetchall()
    out = []
    for r in rows:
        out.append({
            "source": r.source,
            "competition": r.competition,
            "season": r.season,
            "status": r.status,
            "message": r.message,
            "row_count": r.row_count,
            "created_at": str(r.created_at) if r.created_at else None,
        })
    return out


# ---------------------------------------------------------------------------
# Lookup helpers used by the prediction service
# ---------------------------------------------------------------------------
def team_id_by_name(db: Session, name: str) -> Optional[int]:
    if db is None or not name:
        return None
    norm_name = normalize_team_name(name) or name
    row = db.execute(text("SELECT id FROM teams WHERE name = :n LIMIT 1"), {"n": norm_name}).fetchone()
    return int(row.id) if row else None


def competition_id_by_name(db: Session, name: str) -> Optional[int]:
    if db is None or not name:
        return None
    row = db.execute(text("SELECT id FROM competitions WHERE name = :n LIMIT 1"), {"n": name}).fetchone()
    return int(row.id) if row else None


def team_match_history(
    db: Session,
    team_name: str,
    *,
    limit: int = 200,
) -> list[dict[str, Any]]:
    """Return the most recent matches for a team (home OR away), oldest
    first. We order ASCENDING by date so callers can walk forward in
    time when computing rolling stats.
    """
    if db is None or not team_name:
        return []
    norm_team = normalize_team_name(team_name) or team_name
    sql = text("""
        SELECT m.match_date AS match_date,
               m.season AS season,
               c.name AS competition,
               th.name AS home_team,
               ta.name AS away_team,
               m.home_score AS home_score,
               m.away_score AS away_score,
               m.full_time_result AS full_time_result
        FROM matches m
        JOIN teams th ON m.home_team_id = th.id
        JOIN teams ta ON m.away_team_id = ta.id
        LEFT JOIN competitions c ON m.competition_id = c.id
        WHERE (th.name = :team OR ta.name = :team)
          AND m.home_score IS NOT NULL
          AND m.away_score IS NOT NULL
        ORDER BY m.match_date ASC
        LIMIT :limit
    """)
    rows = db.execute(sql, {"team": norm_team, "limit": int(limit)}).fetchall()
    out = []
    for r in rows:
        out.append({
            "match_date": str(r.match_date) if r.match_date else None,
            "season": r.season,
            "competition": r.competition,
            "home_team": r.home_team,
            "away_team": r.away_team,
            "home_score": r.home_score,
            "away_score": r.away_score,
            "full_time_result": r.full_time_result,
        })
    return out


def league_recent_matches(
    db: Session,
    competition: str,
    *,
    limit: int = 5000,
) -> list[dict[str, Any]]:
    """Return all matches for a competition (for league-average goals)."""
    if db is None or not competition:
        return []
    sql = text("""
        SELECT m.match_date AS match_date,
               th.name AS home_team,
               ta.name AS away_team,
               m.home_score AS home_score,
               m.away_score AS away_score,
               m.home_odds AS home_odds,
               m.draw_odds AS draw_odds,
               m.away_odds AS away_odds
        FROM matches m
        JOIN competitions c ON m.competition_id = c.id
        LEFT JOIN teams th ON m.home_team_id = th.id
        LEFT JOIN teams ta ON m.away_team_id = ta.id
        WHERE c.name = :competition
          AND m.home_score IS NOT NULL
          AND m.away_score IS NOT NULL
        ORDER BY m.match_date ASC
        LIMIT :limit
    """)
    rows = db.execute(sql, {"competition": competition, "limit": int(limit)}).fetchall()
    out = []
    for r in rows:
        out.append({
            "match_date": str(r.match_date) if r.match_date else None,
            "home_team": r.home_team,
            "away_team": r.away_team,
            "home_score": int(r.home_score),
            "away_score": int(r.away_score),
            "home_odds": r.home_odds,
            "draw_odds": r.draw_odds,
            "away_odds": r.away_odds,
        })
    return out
