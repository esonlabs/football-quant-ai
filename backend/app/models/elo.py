"""Elo rating model for football teams.

Implements a standard Elo update over historical matches. We compute
each team's rating by replaying the matches in chronological order
(starting from an initial 1500 for every team), then derive the
three-way (H, D, A) probability for an upcoming fixture by:

  E_home = 1 / (1 + 10^((R_away - R_home - HCA) / 400))
  E_away = 1 - E_home

To split this into H / D / A we use a draw-rate function (typical Elo
extensions use a constant draw probability). This is the same trick
used by clubElo.com and similar: draw probability depends on the
rating gap; closer teams draw more often.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Optional

log = logging.getLogger(__name__)


# Default parameters; can be tuned by the service layer if needed.
DEFAULT_K = 20.0
DEFAULT_HOME_ADVANTAGE = 60.0  # Elo points added to home side
DEFAULT_INITIAL_RATING = 1500.0


@dataclass
class EloState:
    """Holds ratings for all teams observed so far.

    `initial_ratings` is an optional seed (e.g. ClubElo snapshot) that
    overrides the default 1500 starting point for *known* teams. Unknown
    teams still fall back to DEFAULT_INITIAL_RATING. This lets us warm-
    start the replay with real-world ratings instead of starting every
    team from the same baseline.
    """
    ratings: dict[str, float] = field(default_factory=dict)
    k: float = DEFAULT_K
    home_advantage: float = DEFAULT_HOME_ADVANTAGE
    initial_ratings: dict[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # Seed ratings from the external snapshot so get() can return
        # the real value before the first update_from_match call.
        for team, r in self.initial_ratings.items():
            self.ratings.setdefault(team, float(r))

    def get(self, team: str) -> float:
        return self.ratings.get(team, DEFAULT_INITIAL_RATING)

    def update_from_match(
        self,
        home: str,
        away: str,
        home_goals: int,
        away_goals: int,
        *,
        match_date: Optional[str] = None,
        stage: Optional[str] = None,
    ) -> None:
        """Update ratings using the actual result of a played match.

        stage: 比赛阶段(用于 K 系数加权)
        - None / 未知: 1.0 (基线)
        - "Group ..." (小组赛): 1.0
        - "Round of 16": 1.1
        - "Quarter-finals": 1.2
        - "Semi-finals": 1.5
        - "Final" / "Third-place": 2.0
        """
        R_h = self.get(home)
        R_a = self.get(away)
        # Expected score for home side
        E_h = 1.0 / (1.0 + 10 ** ((R_a - (R_h + self.home_advantage)) / 400.0))
        E_a = 1.0 - E_h
        # Actual score (1 = win, 0.5 = draw, 0 = loss for home)
        if home_goals > away_goals:
            S_h, S_a = 1.0, 0.0
        elif home_goals < away_goals:
            S_h, S_a = 0.0, 1.0
        else:
            S_h = S_a = 0.5
        # stage-aware K 权重
        stage_w = _stage_weight(stage)
        k_eff = self.k * stage_w
        delta = k_eff * (S_h - E_h)
        self.ratings[home] = R_h + delta
        self.ratings[away] = R_a - delta


# ---------------------------------------------------------------------------
# Stage 权重(阶段越重要,K 越大,赛后 ELO 变化越剧烈)
# ---------------------------------------------------------------------------
_STAGE_WEIGHTS: dict[str, float] = {
    "final": 2.0,
    "third-place": 1.5,
    "semi-finals": 1.5,
    "quarter-finals": 1.2,
    "round of 16": 1.1,
}


def _stage_weight(stage: Optional[str]) -> float:
    """把 stage 字符串映射到 K 权重。"""
    if not stage:
        return 1.0
    s = str(stage).strip().lower()
    return _STAGE_WEIGHTS.get(s, 1.0)


def build_elo_state(
    matches: Iterable[Mapping[str, Any]],
    *,
    k: float = DEFAULT_K,
    home_advantage: float = DEFAULT_HOME_ADVANTAGE,
    initial_ratings: Optional[Mapping[str, float]] = None,
) -> EloState:
    """Replay a chronological sequence of matches to derive ratings.

    `matches` is an iterable of dict-like rows with at least
    `home_team`, `away_team`, `home_score`, `away_score`. We sort
    ascending by `match_date` if available.

    `initial_ratings` is an optional {team_name: elo} seed (e.g. from a
    ClubElo snapshot). Teams present in this mapping start at their real
    Elo instead of the 1500 baseline; teams absent still fall back to
    1500. Pass an empty dict to disable seeding.
    """
    state = EloState(
        k=k,
        home_advantage=home_advantage,
        initial_ratings=dict(initial_ratings) if initial_ratings else {},
    )
    sorted_matches = sorted(
        list(matches),
        key=lambda m: (m.get("match_date") or "", m.get("id") or 0),
    )
    n_updated = 0
    for m in sorted_matches:
        ht = m.get("home_team")
        at = m.get("away_team")
        hs = m.get("home_score")
        as_ = m.get("away_score")
        if not ht or not at or hs is None or as_ is None:
            continue
        try:
            state.update_from_match(
                ht, at, int(hs), int(as_),
                match_date=m.get("match_date"),
                stage=m.get("stage"),
            )
            n_updated += 1
        except (TypeError, ValueError) as exc:
            log.debug("Skipping malformed match for Elo: %s (%s)", m, exc)
            continue
    log.info("Elo state built from %s matches", n_updated)
    return state


def predict_three_way(
    state: EloState,
    home: str,
    away: str,
) -> dict[str, float]:
    """Return {'home_win', 'draw', 'away_win'} probabilities.

    Draw probability is derived from the rating gap: closer teams draw
    more often. We anchor the draw rate to 0.26 when the gap is 0 and
    fall to ~0.15 when |gap| > 300. The function is symmetric in
    (home, away) draw-wise.
    """
    R_h = state.get(home) + state.home_advantage
    R_a = state.get(away)
    E_h = 1.0 / (1.0 + 10 ** ((R_a - R_h) / 400.0))
    E_a = 1.0 - E_h
    # Draw rate (anchored): wider gap => less likely to draw.
    gap = abs(R_h - R_a)
    # exp decay: gap=0 -> 0.27, gap=200 -> 0.21, gap=400 -> 0.16
    draw_rate = 0.27 * math.exp(-gap / 700.0)
    draw_rate = max(0.10, min(0.32, draw_rate))
    # Allocate the remaining 1-draw_rate between home/away by their
    # expected-score shares.
    p_h = (1.0 - draw_rate) * E_h
    p_a = (1.0 - draw_rate) * E_a
    p_d = draw_rate
    # Normalize (defensive)
    s = p_h + p_d + p_a
    return {"home_win": p_h / s, "draw": p_d / s, "away_win": p_a / s}
