"""特征组合（Feature Builder）。

把上层的滚动特征、状态序列与时间衰减 ELO 拼成预测接口可直接消费的
结构。包含:

- home_team_features: 主队 4 个窗口 × 2 个场地类型
- away_team_features: 客队
- matchup_features:  对位差值与 home_away 强度差
- feature_quality:  数据完备性元数据

所有字段在缺失时返回 None，绝不伪造。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any, Iterable, Optional

from .elo_decay import DecayEloState, predict_decay_elo
from .rolling_features import (
    RollingFeature,
    RollingWindow,
    VenueType,
    compute_rolling_features,
)
from .team_form import TeamFormResult, compute_team_form

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 数据类
# ---------------------------------------------------------------------------
@dataclass
class FeatureQuality:
    """数据完备性元数据。"""
    home_matches_available: int
    away_matches_available: int
    has_xg: bool
    has_shots: bool
    has_corners: bool
    has_cards: bool
    missing_feature_groups: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MatchupFeatures:
    """比赛对位特征。"""
    home_win_rate_gap_last_5: Optional[float] = None
    points_per_match_gap_last_5: Optional[float] = None
    goals_for_gap_last_5: Optional[float] = None
    goals_against_gap_last_5: Optional[float] = None
    form_volatility_gap: Optional[float] = None
    home_away_strength_gap: Optional[float] = None
    decay_elo_gap: Optional[float] = None
    # 附加：用于前端的便捷字段
    home_points_per_match_last_5: Optional[float] = None
    away_points_per_match_last_5: Optional[float] = None
    home_goals_for_per_match_last_5: Optional[float] = None
    away_goals_for_per_match_last_5: Optional[float] = None
    home_goals_against_per_match_last_5: Optional[float] = None
    away_goals_against_per_match_last_5: Optional[float] = None
    home_win_rate_last_5: Optional[float] = None
    away_win_rate_last_5: Optional[float] = None
    home_volatility: Optional[float] = None
    away_volatility: Optional[float] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------
def _safe_sub(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None:
        return None
    return a - b


def _xf(v: Optional[float]) -> Optional[float]:
    """把内部 None / NaN 统一成对外 None。"""
    if v is None:
        return None
    try:
        if v != v:  # NaN
            return None
    except Exception:
        return None
    return float(v)


def _build_team_block(
    team: str,
    matches: Iterable[dict[str, Any]],
    *,
    prediction_date: Optional[str],
) -> dict[str, Any]:
    """计算一支球队 4 窗口 × 2 场地类型的全部特征 + 状态序列。"""
    windows: list[RollingWindow] = ["last_3", "last_5", "last_10", "season_to_date"]
    venues: list[VenueType] = ["overall", "home_only", "away_only"]
    out: dict[str, Any] = {"windows": {}, "form": None}
    last_overall_5: Optional[RollingFeature] = None
    home_5: Optional[RollingFeature] = None
    away_5: Optional[RollingFeature] = None
    for w in windows:
        out["windows"][w] = {}
        for v in venues:
            feat = compute_rolling_features(
                team, matches, window=w, venue=v, prediction_date=prediction_date,
            )
            out["windows"][w][v] = feat.to_dict()
            if w == "last_5" and v == "overall":
                last_overall_5 = feat
            if w == "last_5" and v == "home_only":
                home_5 = feat
            if w == "last_5" and v == "away_only":
                away_5 = feat
    out["form"] = compute_team_form(team, matches, prediction_date=prediction_date).to_dict()
    out["_last_overall_5"] = last_overall_5
    out["_home_5"] = home_5
    out["_away_5"] = away_5
    return out


def _detect_data_flags(matches: list[dict[str, Any]]) -> dict[str, bool]:
    """检查字段覆盖情况。"""
    has_xg = False
    has_shots = False
    has_corners = False
    has_cards = False
    for m in matches:
        if m.get("home_xg") is not None or m.get("away_xg") is not None:
            has_xg = True
        if m.get("home_shots") is not None or m.get("away_shots") is not None:
            has_shots = True
        if m.get("home_corners") is not None or m.get("away_corners") is not None:
            has_corners = True
        if (
            m.get("home_yellow_cards") is not None
            or m.get("away_yellow_cards") is not None
            or m.get("home_red_cards") is not None
            or m.get("away_red_cards") is not None
        ):
            has_cards = True
    return {
        "has_xg": has_xg,
        "has_shots": has_shots,
        "has_corners": has_corners,
        "has_cards": has_cards,
    }


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------
def build_matchup_features(
    *,
    competition: str,
    home_team: str,
    away_team: str,
    matches: list[dict[str, Any]],
    decay_elo_state: DecayEloState,
    prediction_date: Optional[str] = None,
) -> dict[str, Any]:
    """构建一场比赛的完整特征集合。"""
    home_block = _build_team_block(home_team, matches, prediction_date=prediction_date)
    away_block = _build_team_block(away_team, matches, prediction_date=prediction_date)

    # 对位差值
    matchup = MatchupFeatures()
    h5 = home_block.get("_last_overall_5")
    a5 = away_block.get("_last_overall_5")
    hh5 = home_block.get("_home_5")
    ha5 = away_block.get("_away_5")

    if h5 and a5:
        matchup.home_win_rate_last_5 = _xf(h5.win_rate)
        matchup.away_win_rate_last_5 = _xf(a5.win_rate)
        matchup.home_win_rate_gap_last_5 = _xf(_safe_sub(h5.win_rate, a5.win_rate))
        matchup.points_per_match_gap_last_5 = _xf(_safe_sub(h5.points_per_match, a5.points_per_match))
        matchup.goals_for_gap_last_5 = _xf(_safe_sub(h5.goals_for_per_match, a5.goals_for_per_match))
        matchup.goals_against_gap_last_5 = _xf(_safe_sub(h5.goals_against_per_match, a5.goals_against_per_match))
        matchup.form_volatility_gap = _xf(_safe_sub(h5.form_volatility, a5.form_volatility))
        matchup.home_points_per_match_last_5 = _xf(h5.points_per_match)
        matchup.away_points_per_match_last_5 = _xf(a5.points_per_match)
        matchup.home_goals_for_per_match_last_5 = _xf(h5.goals_for_per_match)
        matchup.away_goals_for_per_match_last_5 = _xf(a5.goals_for_per_match)
        matchup.home_goals_against_per_match_last_5 = _xf(h5.goals_against_per_match)
        matchup.away_goals_against_per_match_last_5 = _xf(a5.goals_against_per_match)
        matchup.home_volatility = _xf(h5.form_volatility)
        matchup.away_volatility = _xf(a5.form_volatility)

    if hh5 and ha5:
        matchup.home_away_strength_gap = _xf(_safe_sub(
            hh5.points_per_match, ha5.points_per_match,
        ))

    elo_view = predict_decay_elo(decay_elo_state, home_team, away_team)
    matchup.decay_elo_gap = _xf(elo_view.get("decay_elo_gap"))

    # 数据质量
    flags = _detect_data_flags(matches)
    missing: list[str] = []
    if not flags["has_xg"]:
        missing.append("xg")
    missing.extend(["injuries", "lineups"])  # 免费源不提供

    home_matches = len({
        (m.get("match_date"), m.get("home_team"), m.get("away_team"))
        for m in matches
        if m.get("home_team") == home_team or m.get("away_team") == home_team
    })
    away_matches = len({
        (m.get("match_date"), m.get("home_team"), m.get("away_team"))
        for m in matches
        if m.get("home_team") == away_team or m.get("away_team") == away_team
    })
    quality = FeatureQuality(
        home_matches_available=home_matches,
        away_matches_available=away_matches,
        has_xg=flags["has_xg"],
        has_shots=flags["has_shots"],
        has_corners=flags["has_corners"],
        has_cards=flags["has_cards"],
        missing_feature_groups=missing,
    )

    # 拆出纯对外字段（去掉内部占位）
    home_block.pop("_last_overall_5", None)
    home_block.pop("_home_5", None)
    home_block.pop("_away_5", None)
    away_block.pop("_last_overall_5", None)
    away_block.pop("_home_5", None)
    away_block.pop("_away_5", None)

    return {
        "competition": competition,
        "home_team": home_team,
        "away_team": away_team,
        "prediction_date": prediction_date,
        "home_team_features": home_block,
        "away_team_features": away_block,
        "matchup_features": matchup.to_dict(),
        "elo": elo_view,
        "feature_quality": quality.to_dict(),
    }
