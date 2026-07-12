"""Match query service.

Thin wrapper over the repository layer. Validates inputs and converts
repository rows to Pydantic schemas.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..db import repositories as repo
from ..schemas.match import MatchItem, MatchListResponse

log = logging.getLogger(__name__)

DEFAULT_WORLDCUP_2026_DIR = r"F:\Web\足球量化AI\2026世界杯数据\worldcup2026"


def list_competitions(db: Session) -> list[dict[str, Any]]:
    return repo.list_competitions(db)


def list_teams(
    db: Session,
    *,
    competition: Optional[str] = None,
    season: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    if competition == "World Cup" and str(season or "").strip() == "2026":
        root = Path(os.environ.get("WORLDCUP_2026_LOCAL_DIR", DEFAULT_WORLDCUP_2026_DIR))
        teams = _teams_from_worldcup_2026_json(root, search=search, limit=limit)
        if teams:
            return teams

    return repo.list_teams(
        db,
        competition=competition,
        season=season,
        search=search,
        limit=limit,
    )


def _teams_from_worldcup_2026_json(
    root: Path,
    *,
    search: Optional[str] = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    """Load the real 2026 World Cup participant list from structured data.

    The database can contain historical teams, placeholder knockout rows and
    imported schedule duplicates. For 2026 candidate selection, the 48-team
    reference file is the authoritative local source.
    """
    path = root / "football.teams.json"
    if not path.exists():
        return []

    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("failed to load 2026 World Cup teams from %s: %s", path, exc)
        return []

    needle = (search or "").strip().lower()
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name_en") or "").strip()
        if not name or name.startswith("(") or name.upper().startswith("TBD"):
            continue
        if needle and needle not in name.lower():
            continue
        if name.lower() in seen:
            continue
        seen.add(name.lower())
        rows.append(
            {
                "team": name,
                "competition": "World Cup",
                "season": "2026",
                "group": item.get("groups") or None,
                "fifa_code": item.get("fifa_code") or None,
                "match_count": 0,
            }
        )

    return rows[: max(1, int(limit))]


def list_matches(
    db: Session,
    *,
    competition: Optional[str] = None,
    season: Optional[str] = None,
    team: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> MatchListResponse:
    raw = repo.list_matches(
        db,
        competition=competition,
        season=season,
        team=team,
        limit=limit,
        offset=offset,
    )
    items = [MatchItem(**row) for row in raw["items"]]
    return MatchListResponse(
        items=items,
        total=raw["total"],
        limit=raw["limit"],
        offset=raw["offset"],
    )
