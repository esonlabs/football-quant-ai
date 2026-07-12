"""球队状态序列（Team Form）。

把一支球队的历史比赛结果序列化为形如 'W-W-D-L-W' 的字符串，并计算
总积分等指标。

本模块与 rolling_features 的区别：
- team_form 关注 *序列本身*（W/D/L 顺序、积分趋势），
  供前端可视化展示。
- rolling_features 关注 *窗口内聚合统计*，供模型使用。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any, Iterable, Optional

log = logging.getLogger(__name__)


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


def _to_int(v: Any) -> Optional[int]:
    if v is None:
        return None
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return None


def _result_for(team: str, row: dict[str, Any]) -> Optional[str]:
    ht = row.get("home_team")
    at = row.get("away_team")
    hs = _to_int(row.get("home_score"))
    as_ = _to_int(row.get("away_score"))
    if ht != team and at != team:
        return None
    if hs is None or as_ is None:
        return None
    if ht == team:
        return "W" if hs > as_ else ("D" if hs == as_ else "L")
    return "W" if as_ > hs else ("D" if as_ == hs else "L")


def _is_home(team: str, row: dict[str, Any]) -> Optional[bool]:
    ht = row.get("home_team")
    at = row.get("away_team")
    if ht == team:
        return True
    if at == team:
        return False
    return None


@dataclass
class TeamFormResult:
    """一支球队的状态序列。"""
    team: str
    last_5_form: str = ""  # 例如 "W-W-D-L-W"
    last_10_form: str = ""
    home_last_5_form: str = ""
    away_last_5_form: str = ""
    last_5_points: Optional[int] = None
    last_10_points: Optional[int] = None
    last_5_points_trend: list[int] = field(default_factory=list)
    last_5_goal_diff_trend: list[int] = field(default_factory=list)
    matches_used: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_team_form(
    team: str,
    matches: Iterable[dict[str, Any]],
    *,
    prediction_date: Optional[str] = None,
) -> TeamFormResult:
    """生成一支球队的状态序列。

    参数
    ----
    prediction_date : str | None
        形如 'YYYY-MM-DD'。若指定则只使用该日期之前的比赛。
    """
    res = TeamFormResult(team=team)
    pd_dt = _parse_date(prediction_date) if prediction_date else None
    rows: list[dict[str, Any]] = []
    for m in matches:
        if pd_dt is not None:
            d = _parse_date(m.get("match_date"))
            if d is None or d > pd_dt:
                continue
        r = _result_for(team, m)
        if r is None:
            continue
        rows.append({"row": m, "result": r})

    rows.sort(key=lambda x: _parse_date(x["row"].get("match_date")) or datetime.min)
    res.matches_used = len(rows)
    if not rows:
        return res

    def fmt(rs: list[dict[str, Any]]) -> str:
        return "-".join(x["result"] for x in rs)

    def points(rs: list[dict[str, Any]]) -> int:
        return sum(3 if x["result"] == "W" else 1 if x["result"] == "D" else 0 for x in rs)

    last5 = rows[-5:]
    last10 = rows[-10:]
    res.last_5_form = fmt(last5)
    res.last_10_form = fmt(last10)
    res.last_5_points = points(last5)
    res.last_10_points = points(last10)

    home_last5 = [x for x in rows if _is_home(team, x["row"]) is True][-5:]
    away_last5 = [x for x in rows if _is_home(team, x["row"]) is False][-5:]
    res.home_last_5_form = fmt(home_last5)
    res.away_last_5_form = fmt(away_last5)

    # 趋势：逐场累计积分
    cum = 0
    trend: list[int] = []
    for x in last5:
        cum += 3 if x["result"] == "W" else 1 if x["result"] == "D" else 0
        trend.append(cum)
    res.last_5_points_trend = trend
    # 趋势：逐场净胜球
    gd_trend: list[int] = []
    for x in last5:
        ht = x["row"].get("home_team")
        at = x["row"].get("away_team")
        hs = _to_int(x["row"].get("home_score")) or 0
        as_ = _to_int(x["row"].get("away_score")) or 0
        gd = (hs - as_) if ht == team else (as_ - hs)
        gd_trend.append(gd)
    res.last_5_goal_diff_trend = gd_trend
    return res
