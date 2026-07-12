"""时间衰减 ELO（Time-decay Elo）。

在传统 Elo 的基础上加入指数衰减算子：
    decay_weight = exp(-lambda * days_ago)
    effective_k  = base_k * decay_weight
    new_rating   = old + effective_k * (actual - expected)

lambda = ln(2) / half_life_days。
默认半衰期 365 天，含义：
- 365 天前的比赛权重 ≈ 0.5
- 730 天前的比赛权重 ≈ 0.25
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable, Mapping, Optional

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 默认参数
# ---------------------------------------------------------------------------
DEFAULT_BASE_RATING = 1500.0
DEFAULT_BASE_K = 32.0
DEFAULT_HOME_ADVANTAGE = 60.0
DEFAULT_HALF_LIFE_DAYS = 365.0
DEFAULT_MIN_DECAY_WEIGHT = 0.05


@dataclass
class DecayEloConfig:
    """可调的时间衰减 ELO 参数。"""
    base_rating: float = DEFAULT_BASE_RATING
    base_k: float = DEFAULT_BASE_K
    home_advantage: float = DEFAULT_HOME_ADVANTAGE
    half_life_days: float = DEFAULT_HALF_LIFE_DAYS
    min_decay_weight: float = DEFAULT_MIN_DECAY_WEIGHT


@dataclass
class DecayEloState:
    """时间衰减 ELO 的状态对象。"""
    ratings: dict[str, float] = field(default_factory=dict)
    decay_ratings: dict[str, float] = field(default_factory=dict)
    config: DecayEloConfig = field(default_factory=DecayEloConfig)

    def get(self, team: str) -> float:
        return self.ratings.get(team, self.config.base_rating)

    def get_decay(self, team: str) -> float:
        return self.decay_ratings.get(team, self.config.base_rating)


def _parse_date(s: Any) -> Optional[datetime]:
    if not s:
        return None
    if isinstance(s, datetime):
        return s
    if isinstance(s, str):
        try:
            return datetime.strptime(s[:10], "%Y-%m-%d")
        except ValueError:
            return None
    return None


def _days_between(a: datetime, b: datetime) -> int:
    return abs((a - b).days)


def _safe_int(v: Any) -> Optional[int]:
    if v is None:
        return None
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# 构建历史
# ---------------------------------------------------------------------------
def build_decay_elo_state(
    matches: Iterable[Mapping[str, Any]],
    *,
    config: Optional[DecayEloConfig] = None,
    as_of: Optional[str] = None,
) -> DecayEloState:
    """重放历史比赛，生成时间衰减 ELO 状态。

    参数
    ----
    matches : 可迭代的比赛字典列表。每条至少包含
        home_team, away_team, home_score, away_score, match_date (YYYY-MM-DD)。
    config : DecayEloConfig
        参数对象；若 None 使用默认值。
    as_of : str | None
        形如 'YYYY-MM-DD'。仅使用 <= 该日期的比赛。
    """
    cfg = config or DecayEloConfig()
    state = DecayEloState(config=cfg)
    matches_sorted = sorted(
        list(matches), key=lambda m: (m.get("match_date") or "", m.get("id") or 0),
    )
    as_of_dt = _parse_date(as_of)
    lambda_decay = math.log(2.0) / max(cfg.half_life_days, 1.0)
    n = 0
    for m in matches_sorted:
        ht = m.get("home_team")
        at = m.get("away_team")
        hs = _safe_int(m.get("home_score"))
        as_ = _safe_int(m.get("away_score"))
        if not ht or not at or hs is None or as_ is None:
            continue
        md = _parse_date(m.get("match_date"))
        if as_of_dt is not None and md is not None and md > as_of_dt:
            continue
        if md is None:
            # 没有日期时视为最近（避免完全丢弃）但使用最大权重
            days_ago = 0
        else:
            days_ago = _days_between(md, as_of_dt) if as_of_dt else 0
        # 衰减权重（带下限）
        decay = math.exp(-lambda_decay * days_ago)
        if decay < cfg.min_decay_weight:
            decay = cfg.min_decay_weight

        R_h = state.get(ht)
        R_a = state.get(at)
        E_h = 1.0 / (1.0 + 10 ** ((R_a - (R_h + cfg.home_advantage)) / 400.0))
        if hs > as_:
            S_h = 1.0
        elif hs < as_:
            S_h = 0.0
        else:
            S_h = 0.5

        # 普通 Elo 更新
        delta = cfg.base_k * (S_h - E_h)
        state.ratings[ht] = R_h + delta
        state.ratings[at] = R_a - delta

        # 衰减 Elo 更新
        R_h_d = state.get_decay(ht)
        R_a_d = state.get_decay(at)
        E_h_d = 1.0 / (1.0 + 10 ** ((R_a_d - (R_h_d + cfg.home_advantage)) / 400.0))
        eff_k = cfg.base_k * decay
        delta_d = eff_k * (S_h - E_h_d)
        state.decay_ratings[ht] = R_h_d + delta_d
        state.decay_ratings[at] = R_a_d - delta_d
        n += 1
    log.info("DecayElo state built from %s matches (as_of=%s)", n, as_of)
    return state


# ---------------------------------------------------------------------------
# 预测辅助
# ---------------------------------------------------------------------------
def predict_decay_elo(
    state: DecayEloState,
    home: str,
    away: str,
) -> dict[str, Any]:
    """同时返回普通 ELO 与时间衰减 ELO 的相关数值。

    返回 dict 字段：
      home_elo, away_elo, home_decay_elo, away_decay_elo,
      elo_gap, decay_elo_gap, half_life_days, home_advantage。
    """
    h = state.get(home)
    a = state.get(away)
    h_d = state.get_decay(home)
    a_d = state.get_decay(away)
    return {
        "home_elo": round(h, 2),
        "away_elo": round(a, 2),
        "home_decay_elo": round(h_d, 2),
        "away_decay_elo": round(a_d, 2),
        "elo_gap": round(h - a, 2),
        "decay_elo_gap": round(h_d - a_d, 2),
        "half_life_days": state.config.half_life_days,
        "home_advantage": state.config.home_advantage,
    }
