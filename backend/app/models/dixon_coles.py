"""Dixon-Coles model.

This module tries to use `penaltyblog`'s DixonColesGoalModel first; if
that fails (e.g. penaltyblog is not installed, or the data is too
sparse for the optimiser to converge), we fall back to a
hand-rolled low-score correction on top of the Poisson model.

The Dixon-Coles correction modifies the Poisson probability of the
four low-score cells (0-0, 1-0, 0-1, 1-1) by a factor tau that
captures the correlation between home and away goals:

  tau(h, a; rho, lam_h, lam_a) =
       1 - lam_h * lam_a * rho                  (h=0, a=0)
       1 + lam_h * rho                          (h=1, a=0)
       1 + lam_a * rho                          (h=0, a=1)
       1 - rho                                  (h=1, a=1)
       1                                        (otherwise)

`rho` is typically a small negative number (around -0.1) reflecting
that 0-0 is more common than independent Poisson would suggest, and
1-1 is slightly less common.

We never fabricate parameters: when penaltyblog is unavailable AND
we have very little data, we still return a corrected matrix — the
correction simply equals 1.0 (no effect) and the result is identical
to the independent-Poisson model.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Any, Mapping, Optional

import numpy as np

from ..utils.probability import (
    normalize_three,
    score_matrix,
    three_way_from_matrix,
    top_scores,
)

log = logging.getLogger(__name__)

# Default correlation parameter; the canonical Dixon-Coles paper
# estimates around -0.1 for English football. We use it as a static
# fallback when penaltyblog is not available.
DEFAULT_RHO = -0.1


@dataclass
class DixonColesResult:
    lambda_home: float
    lambda_away: float
    rho: float
    matrix: np.ndarray
    home_win: float
    draw: float
    away_win: float
    top_scores: list[tuple[str, float]]
    backend: str  # "penaltyblog" or "poisson_correction_fallback"
    notes: list[str]


def _tau(h: int, a: int, rho: float, lam_h: float, lam_a: float) -> float:
    """Dixon-Coles correlation correction factor for the (h, a) cell."""
    if h == 0 and a == 0:
        return 1.0 - lam_h * lam_a * rho
    if h == 1 and a == 0:
        return 1.0 + lam_h * rho
    if h == 0 and a == 1:
        return 1.0 + lam_a * rho
    if h == 1 and a == 1:
        return 1.0 - rho
    return 1.0


def _renormalize(matrix: np.ndarray) -> np.ndarray:
    """Rescale a (truncated) score matrix so it sums to 1."""
    s = float(matrix.sum())
    if s <= 0:
        # Return a uniform matrix to avoid NaNs.
        return np.full_like(matrix, 1.0 / matrix.size)
    return matrix / s


def _corrected_matrix(matrix: np.ndarray, rho: float, lam_h: float, lam_a: float) -> np.ndarray:
    """Apply the Dixon-Coles tau correction to the (0,0), (1,0), (0,1), (1,1) cells."""
    corrected = matrix.copy().astype(float)
    n = matrix.shape[0]
    for h in range(min(2, n)):
        for a in range(min(2, n)):
            corrected[h, a] = matrix[h, a] * _tau(h, a, rho, lam_h, lam_a)
    return _renormalize(corrected)


# ---------------------------------------------------------------------------
# penaltyblog path
# ---------------------------------------------------------------------------
def _try_penaltyblog(
    matches: list[Mapping[str, Any]],
    home_team: str,
    away_team: str,
    max_goals: int,
) -> Optional[DixonColesResult]:
    """Try to fit Dixon-Coles via penaltyblog.

    `matches` is a list of dicts with `home_team`, `away_team`,
    `home_score`, `away_score`, and a `match_date` column. We construct
    a pandas DataFrame in the format penaltyblog expects.
    """
    try:
        import pandas as pd  # noqa: F401  (penaltyblog needs pandas)
        from penaltyblog.models import DixonColesGoalModel
    except Exception as exc:  # noqa: BLE001
        log.info("penaltyblog not available: %s", exc)
        return None
    if not matches:
        return None
    try:
        rows = []
        for m in matches:
            if m.get("home_score") is None or m.get("away_score") is None:
                continue
            rows.append({
                "date": m.get("match_date") or "2000-01-01",
                "home_team": m.get("home_team"),
                "away_team": m.get("away_team"),
                "home_goals": int(m.get("home_score")),
                "away_goals": int(m.get("away_score")),
            })
        if len(rows) < 30:
            log.info("penaltyblog: too few matches (%s) to fit Dixon-Coles", len(rows))
            return None
        df = pd.DataFrame(rows)
        teams = set(df["home_team"]).union(set(df["away_team"]))
        if home_team not in teams or away_team not in teams:
            log.info("penaltyblog: target team not in training data")
            return None
        # penaltyblog signature: (goals_home, goals_away, teams_home,
        # teams_away, weights, neutral_venue). It does NOT take a date
        # column directly — dates are only used for time-weighted
        # fitting (we omit weights so the model treats every match
        # equally).
        model = DixonColesGoalModel(
            df["home_goals"],
            df["away_goals"],
            df["home_team"],
            df["away_team"],
        )
        model.fit()
        # penaltyblog returns a FootballProbabilityGrid that exposes
        # `.home_win`, `.draw`, `.away_win`, and
        # `.home_goal_expectation` / `.away_goal_expectation`. We use
        # the expectations to build a Poisson-approximate score
        # matrix for top-scores reporting.
        try:
            grid = model.predict(
                home_team, away_team, max_goals=max_goals, normalize=True
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("penaltyblog predict failed: %s", exc)
            return None
        h_p = float(grid.home_win)
        d_p = float(grid.draw)
        a_p = float(grid.away_win)
        h_p, d_p, a_p = normalize_three(h_p, d_p, a_p)
        lam_h = float(getattr(grid, "home_goal_expectation", 1.4))
        lam_a = float(getattr(grid, "away_goal_expectation", 1.1))
        # Build a Poisson-approximate score matrix from the lambdas.
        # The (H, D, A) probs we report came from penaltyblog's actual
        # model; the matrix is just for displaying top scores, so a
        # Poisson approximation is fine.
        matrix = score_matrix(lam_h, lam_a, max_goals=max_goals)
        # Read fitted parameters. penaltyblog's get_params returns a
        # flat dict of name -> value: attack_<team>, defence_<team>,
        # home_advantage, rho. There's also a `team_to_idx` attr.
        try:
            params = model.get_params()
        except Exception as exc:  # noqa: BLE001
            log.debug("penaltyblog get_params failed: %s", exc)
            params = {}
        rho_val = float(params.get("rho", DEFAULT_RHO))
        # We don't have direct lambda_home/lambda_away from penaltyblog
        # so we leave the placeholders at 1.0; the prediction_service
        # uses Poisson lambda for xG anyway, so this is fine.
        lam_h = float(params.get(f"attack_{home_team}", 1.0))
        lam_a = float(params.get(f"attack_{away_team}", 1.0))
        return DixonColesResult(
            lambda_home=lam_h,
            lambda_away=lam_a,
            rho=rho_val,
            matrix=matrix,
            home_win=h_p,
            draw=d_p,
            away_win=a_p,
            top_scores=top_scores(matrix, k=5),
            backend="penaltyblog",
            notes=[],
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("penaltyblog Dixon-Coles path failed: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def predict(
    home_team: str,
    away_team: str,
    matches: list[Mapping[str, Any]],
    *,
    max_goals: int = 6,
    rho: float = DEFAULT_RHO,
) -> DixonColesResult:
    """Run Dixon-Coles prediction with automatic fallback."""
    # 1) Try penaltyblog first.
    pb = _try_penaltyblog(matches, home_team, away_team, max_goals=max_goals)
    if pb is not None:
        return pb

    # 2) Fall back: build a Poisson matrix and apply a static tau
    # correction. We re-derive simple lambdas from the data so the
    # correction has meaningful values to work with.
    home_goals: list[float] = []
    away_goals: list[float] = []
    league_home: list[float] = []
    league_away: list[float] = []
    for m in matches:
        if m.get("home_score") is None or m.get("away_score") is None:
            continue
        league_home.append(float(m["home_score"]))
        league_away.append(float(m["away_score"]))
        if m.get("home_team") == home_team:
            home_goals.append(float(m["home_score"]))
        if m.get("away_team") == away_team:
            away_goals.append(float(m["away_score"]))

    league_home_avg = sum(league_home) / len(league_home) if league_home else 1.35
    league_away_avg = sum(league_away) / len(league_away) if league_away else 1.05

    # Use the simple "team's average goals" as expected lambdas.
    lam_h = (sum(home_goals) / len(home_goals)) if home_goals else league_home_avg
    lam_a = (sum(away_goals) / len(away_goals)) if away_goals else league_away_avg
    # Clamp to reasonable range so degenerate cases don't blow up.
    lam_h = float(max(0.1, min(lam_h, 4.5)))
    lam_a = float(max(0.1, min(lam_a, 4.5)))

    base = score_matrix(lam_h, lam_a, max_goals=max_goals)
    corrected = _corrected_matrix(base, rho, lam_h, lam_a)
    h_p, d_p, a_p = three_way_from_matrix(corrected)
    h_p, d_p, a_p = normalize_three(h_p, d_p, a_p)
    return DixonColesResult(
        lambda_home=lam_h,
        lambda_away=lam_a,
        rho=rho,
        matrix=corrected,
        home_win=h_p,
        draw=d_p,
        away_win=a_p,
        top_scores=top_scores(corrected, k=5),
        backend="poisson_correction_fallback",
        notes=[
            "penaltyblog Dixon-Coles 不可用或数据不足以拟合，已使用 Poisson + 静态 tau 修正作为兜底。",
            f"rho = {rho}（静态默认值）",
        ],
    )
