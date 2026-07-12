"""Lineup service (Phase 7).

Reads lineup rows from SQLite and produces a simple availability /
completeness summary. We do NOT compute player-quality scores in
Phase 7 (would require market values / FIFA-style ratings, not in
free sources).
"""
from __future__ import annotations

import logging
from collections import Counter
from typing import Any, Optional

from . import enrichment_storage

log = logging.getLogger(__name__)


def lineup_summary(
    *,
    home_team: str,
    away_team: str,
    provider_match_id: Optional[str] = None,
) -> dict[str, Any]:
    """Compute lineup availability for both teams."""
    home_rows = enrichment_storage.fetch_lineups(
        team=home_team, provider_match_id=provider_match_id, limit=200,
    )
    away_rows = enrichment_storage.fetch_lineups(
        team=away_team, provider_match_id=provider_match_id, limit=200,
    )

    def _block(rows: list[dict[str, Any]]) -> dict[str, Any]:
        starters = [r for r in rows if r.get("is_starting")]
        subs = [r for r in rows if r.get("is_substitute")]
        # 11 starters is the canonical completeness threshold; if we
        # have fewer, the lineup is partial / unavailable.
        availability = "complete" if len(starters) >= 11 else (
            "partial" if len(starters) > 0 else "unavailable"
        )
        formation = rows[0].get("formation") if rows else None
        positions = Counter(
            (r.get("position") or "unknown") for r in starters
        )
        return {
            "formation": formation,
            "starting": starters,
            "substitutes": subs,
            "availability": availability,
            "starting_count": len(starters),
            "substitutes_count": len(subs),
            "positions": dict(positions),
        }

    home = _block(home_rows)
    away = _block(away_rows)
    # Lineup completeness score: 0..1, computed as the average of
    # `min(starting/11, 1)` for both teams. When unavailable the score
    # is 0 (model is told "we don't know").
    def _team_score(block: dict[str, Any]) -> float:
        if block["availability"] == "unavailable":
            return 0.0
        return min(block["starting_count"] / 11.0, 1.0)

    home_score = _team_score(home)
    away_score = _team_score(away)
    completeness_gap = home_score - away_score
    return {
        "home_team": home_team,
        "away_team": away_team,
        "home_lineup_available": home["availability"] != "unavailable",
        "away_lineup_available": away["availability"] != "unavailable",
        "home_starting_count": home["starting_count"],
        "away_starting_count": away["starting_count"],
        "home_formation": home["formation"],
        "away_formation": away["formation"],
        "home_missing_lineup_slots": max(0, 11 - home["starting_count"]),
        "away_missing_lineup_slots": max(0, 11 - away["starting_count"]),
        "lineup_completeness_score": (home_score + away_score) / 2.0,
        "lineup_completeness_gap": completeness_gap,
        "home_block": home,
        "away_block": away,
    }
