"""Poisson goal model (Maher / Dyson).

A standard independent-Poisson model that decomposes expected goals
into:

  lambda_home = league_avg_home_goals * home_attack * away_defense
  lambda_away = league_avg_away_goals * away_attack * home_defense

where each team's attack/defense is a strength multiplier relative
to the league average. Strengths are estimated from observed
home/away goals, with shrinkage to 1.0 (the league mean) for teams
with very few matches.

Output
------
- Expected goals for both teams
- Probability matrix P(home=i, away=j) for i,j in 0..max_goals
- Three-way (H, D, A) outcome probabilities
- Top-K most likely scorelines
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional

import numpy as np

from ..utils.probability import (
    normalize_three,
    score_matrix,
    three_way_from_matrix,
    top_scores,
)

log = logging.getLogger(__name__)

# Shrinkage weight: how much we pull a team with few matches toward
# the league average. With `w` matches and `alpha` weight, the
# effective attack is `(w * observed + alpha * 1) / (w + alpha)`.
# alpha = 20 means a team needs 20 matches before its strength has
# roughly 50% weight.
DEFAULT_SHRINKAGE_ALPHA = 20.0


@dataclass
class LeagueStats:
    league_avg_home_goals: float
    league_avg_away_goals: float
    n_matches: int


@dataclass
class TeamStrength:
    home_attack: float
    home_defense: float
    away_attack: float
    away_defense: float
    n_matches: int


def _safe_mean(xs: Iterable[float]) -> float:
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    if not xs:
        return 1.0
    return sum(xs) / len(xs)


def compute_league_stats(matches: Iterable[Mapping[str, Any]]) -> LeagueStats:
    """Compute the league-average home and away goals per match."""
    home_goals: list[float] = []
    away_goals: list[float] = []
    n = 0
    for m in matches:
        hs = m.get("home_score")
        as_ = m.get("away_score")
        if hs is None or as_ is None:
            continue
        try:
            home_goals.append(float(hs))
            away_goals.append(float(as_))
            n += 1
        except (TypeError, ValueError):
            continue
    if n == 0:
        # Sensible default for a generic football league.
        return LeagueStats(league_avg_home_goals=1.35, league_avg_away_goals=1.05, n_matches=0)
    return LeagueStats(
        league_avg_home_goals=_safe_mean(home_goals),
        league_avg_away_goals=_safe_mean(away_goals),
        n_matches=n,
    )


def compute_team_strength(
    team: str,
    matches: Iterable[Mapping[str, Any]],
    alpha: float = DEFAULT_SHRINKAGE_ALPHA,
) -> TeamStrength:
    """Estimate the team's attack/defense multipliers from observed
    home/away goals, with shrinkage to 1.0 for small samples.
    """
    # home: team is home_team; away: team is away_team.
    home_scored: list[float] = []  # goals scored by team when home
    home_conceded: list[float] = []  # goals conceded by team when home
    away_scored: list[float] = []
    away_conceded: list[float] = []
    n = 0
    for m in matches:
        ht = m.get("home_team")
        at = m.get("away_team")
        hs = m.get("home_score")
        as_ = m.get("away_score")
        if hs is None or as_ is None:
            continue
        try:
            hs_i = float(hs)
            as_i = float(as_)
        except (TypeError, ValueError):
            continue
        n += 1
        if ht == team:
            home_scored.append(hs_i)
            home_conceded.append(as_i)
        elif at == team:
            away_scored.append(as_i)
            away_conceded.append(hs_i)
    # League averages (relative)
    # We pass through compute_league_stats lazily by reusing the same data.
    league = compute_league_stats(matches)
    if league.n_matches == 0:
        # Fall back to neutral strengths.
        return TeamStrength(1.0, 1.0, 1.0, 1.0, n_matches=n)

    # Observed averages
    home_scored_avg = _safe_mean(home_scored) if home_scored else league.league_avg_home_goals
    home_conceded_avg = _safe_mean(home_conceded) if home_conceded else league.league_avg_away_goals
    away_scored_avg = _safe_mean(away_scored) if away_scored else league.league_avg_away_goals
    away_conceded_avg = _safe_mean(away_conceded) if away_conceded else league.league_avg_home_goals

    # Attack = scored / league_avg
    if league.league_avg_home_goals > 0:
        raw_home_attack = home_scored_avg / league.league_avg_home_goals
    else:
        raw_home_attack = 1.0
    if league.league_avg_away_goals > 0:
        raw_away_attack = away_scored_avg / league.league_avg_away_goals
    else:
        raw_away_attack = 1.0
    # Defense = conceded / league_avg_conceded_when_at_that_side
    # We use the *opposite* league average as a proxy for expected
    # conceded: when at home, expected conceded is the league's
    # away-goal average (and vice versa).
    if league.league_avg_away_goals > 0:
        raw_home_defense = home_conceded_avg / league.league_avg_away_goals
    else:
        raw_home_defense = 1.0
    if league.league_avg_home_goals > 0:
        raw_away_defense = away_conceded_avg / league.league_avg_home_goals
    else:
        raw_away_defense = 1.0

    # Apply shrinkage toward 1.0
    n_home = len(home_scored)
    n_away = len(away_scored)

    def shrink(raw: float, n_obs: int) -> float:
        if n_obs + alpha <= 0:
            return 1.0
        return (n_obs * raw + alpha * 1.0) / (n_obs + alpha)

    return TeamStrength(
        home_attack=shrink(raw_home_attack, n_home),
        home_defense=shrink(raw_home_defense, n_home),
        away_attack=shrink(raw_away_attack, n_away),
        away_defense=shrink(raw_away_defense, n_away),
        n_matches=n,
    )


def predict(
    home_strength: TeamStrength,
    away_strength: TeamStrength,
    league: LeagueStats,
    *,
    max_goals: int = 6,
) -> dict[str, Any]:
    """Build the Poisson score matrix and return probabilities.

    Returned dict has keys:
        lambda_home, lambda_away, matrix, home_win, draw, away_win, top_scores
    """
    lam_h = max(0.05, league.league_avg_home_goals * home_strength.home_attack * away_strength.away_defense)
    lam_a = max(0.05, league.league_avg_away_goals * away_strength.away_attack * home_strength.home_defense)
    matrix = score_matrix(lam_h, lam_a, max_goals=max_goals)
    h, d, a = three_way_from_matrix(matrix)
    h, d, a = normalize_three(h, d, a)
    return {
        "lambda_home": float(lam_h),
        "lambda_away": float(lam_a),
        "matrix": matrix,
        "home_win": h,
        "draw": d,
        "away_win": a,
        "top_scores": top_scores(matrix, k=5),
    }
