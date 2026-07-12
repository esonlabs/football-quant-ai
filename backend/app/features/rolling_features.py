"""滚动窗口特征（Rolling Features）。

为指定球队在指定比赛日期之前，根据其历史比赛计算若干个滚动窗口下的
进攻、防守、稳定性等指标。

设计要点：
- 只使用 prediction_date 之前的比赛，绝不偷看未来数据。
- 字段若不存在（例如 xG、伤停、阵容）则返回 NaN，不做伪造。
- 数据不足时返回的特征保留为 NaN 并附带 has_data=False 标记。
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any, Iterable, Literal, Optional

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 类型定义
# ---------------------------------------------------------------------------
RollingWindow = Literal["last_3", "last_5", "last_10", "season_to_date"]
VenueType = Literal["overall", "home_only", "away_only"]


# 字段归一化辅助：比赛中可能存放的列名（兼容不同数据源）
# 不区分大小写。
_HOME_SHOTS_KEYS = ("home_shots", "home_s", "hs_shots", "hs")
_AWAY_SHOTS_KEYS = ("away_shots", "away_s", "as_shots", "as")
_HOME_SOT_KEYS = ("home_shots_on_target", "home_sot", "hst", "home_target")
_AWAY_SOT_KEYS = ("away_shots_on_target", "away_sot", "ast", "away_target")
_HOME_XG_KEYS = ("home_xg", "homexg", "home_expected_goals", "hxg")
_AWAY_XG_KEYS = ("away_xg", "awayxg", "away_expected_goals", "axg")
_HOME_CORNERS_KEYS = ("home_corners", "home_corner", "hc")
_AWAY_CORNERS_KEYS = ("away_corners", "away_corner", "ac")
_HOME_FOULS_KEYS = ("home_fouls", "home_foul", "hf")
_AWAY_FOULS_KEYS = ("away_fouls", "away_foul", "af")
_HOME_YC_KEYS = ("home_yellow_cards", "home_yellow", "hy")
_AWAY_YC_KEYS = ("away_yellow_cards", "away_yellow", "ay")
_HOME_RC_KEYS = ("home_red_cards", "home_red", "hr")
_AWAY_RC_KEYS = ("away_red_cards", "away_red", "ar")


# ---------------------------------------------------------------------------
# 数据类
# ---------------------------------------------------------------------------
@dataclass
class RollingFeature:
    """单个滚动窗口下的特征字典（兼容 JSON 序列化）。"""
    matches_played: Optional[int] = None
    wins: Optional[int] = None
    draws: Optional[int] = None
    losses: Optional[int] = None
    win_rate: Optional[float] = None
    draw_rate: Optional[float] = None
    loss_rate: Optional[float] = None
    points: Optional[int] = None
    points_per_match: Optional[float] = None
    goals_for: Optional[int] = None
    goals_against: Optional[int] = None
    goal_difference: Optional[int] = None
    goals_for_per_match: Optional[float] = None
    goals_against_per_match: Optional[float] = None
    goal_difference_per_match: Optional[float] = None
    clean_sheets: Optional[int] = None
    clean_sheet_rate: Optional[float] = None
    failed_to_score: Optional[int] = None
    failed_to_score_rate: Optional[float] = None

    # 进攻特征（可选）
    shots_for: Optional[int] = None
    shots_against: Optional[int] = None
    shots_for_per_match: Optional[float] = None
    shots_against_per_match: Optional[float] = None
    shots_on_target_for: Optional[int] = None
    shots_on_target_against: Optional[int] = None
    shots_on_target_for_per_match: Optional[float] = None
    shots_on_target_against_per_match: Optional[float] = None
    shot_conversion_rate: Optional[float] = None
    shots_on_target_rate: Optional[float] = None
    xg_for: Optional[float] = None
    xg_against: Optional[float] = None
    xg_for_per_match: Optional[float] = None
    xg_against_per_match: Optional[float] = None
    xg_difference_per_match: Optional[float] = None

    # 防守与纪律特征（可选）
    corners_for: Optional[int] = None
    corners_against: Optional[int] = None
    corners_for_per_match: Optional[float] = None
    corners_against_per_match: Optional[float] = None
    fouls_for: Optional[int] = None
    fouls_against: Optional[int] = None
    yellow_cards_for: Optional[int] = None
    yellow_cards_against: Optional[int] = None
    red_cards_for: Optional[int] = None
    red_cards_against: Optional[int] = None
    cards_per_match: Optional[float] = None

    # 稳定性特征
    goals_for_std_last_5: Optional[float] = None
    goals_against_std_last_5: Optional[float] = None
    goal_difference_std_last_5: Optional[float] = None
    points_std_last_5: Optional[float] = None
    form_volatility: Optional[float] = None

    # 元数据
    has_data: bool = False
    data_warning: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        """转为可被 JSON 序列化的字典，NaN -> None。"""
        out: dict[str, Any] = {}
        for k, v in asdict(self).items():
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                out[k] = None
            else:
                out[k] = v
        return out


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def _to_float(v: Any) -> Optional[float]:
    """安全地把任意值转 float，失败则返回 None。"""
    if v is None:
        return None
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _to_int(v: Any) -> Optional[int]:
    f = _to_float(v)
    if f is None:
        return None
    return int(round(f))


def _parse_date(s: Any) -> Optional[datetime]:
    if not s:
        return None
    if isinstance(s, datetime):
        return s
    if isinstance(s, str):
        for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y/%m/%d"):
            try:
                return datetime.strptime(s[: len(fmt) + 2 if fmt != "%Y-%m-%d" else 10], fmt)
            except ValueError:
                continue
        # 退化：截取前 10 个字符按 %Y-%m-%d 解析
        try:
            return datetime.strptime(s[:10], "%Y-%m-%d")
        except ValueError:
            return None
    return None


def _safe_get(row: dict[str, Any], keys: tuple[str, ...]) -> Any:
    """大小写不敏感地查找一个字段。"""
    if not row:
        return None
    lower = {str(k).lower(): v for k, v in row.items()}
    for k in keys:
        v = lower.get(k.lower())
        if v is not None:
            return v
    return None


def _safe_div(num: Optional[float], den: Optional[float]) -> Optional[float]:
    if num is None or den is None or den == 0:
        return None
    return num / den


def _std(xs: list[float]) -> Optional[float]:
    """总体标准差（n），数据不足返回 None。"""
    if len(xs) < 2:
        return None
    mean = sum(xs) / len(xs)
    var = sum((x - mean) ** 2 for x in xs) / len(xs)
    return math.sqrt(var)


# ---------------------------------------------------------------------------
# 球队视角转换
# ---------------------------------------------------------------------------
@dataclass
class _TeamView:
    """把任意一场比赛按"主队/客队"切到指定球队视角。"""
    is_home: bool
    goals_for: int
    goals_against: int
    result: str  # "W" / "D" / "L"
    points: int
    match_date: Optional[datetime]
    season: Optional[str]
    shots_for: Optional[int]
    shots_against: Optional[int]
    shots_on_target_for: Optional[int]
    shots_on_target_against: Optional[int]
    xg_for: Optional[float]
    xg_against: Optional[float]
    corners_for: Optional[int]
    corners_against: Optional[int]
    fouls_for: Optional[int]
    fouls_against: Optional[int]
    yellow_cards_for: Optional[int]
    yellow_cards_against: Optional[int]
    red_cards_for: Optional[int]
    red_cards_against: Optional[int]


def _to_team_view(team: str, row: dict[str, Any]) -> Optional[_TeamView]:
    """把数据库返回的一行比赛转成以 `team` 视角的统计。"""
    ht = row.get("home_team")
    at = row.get("away_team")
    hs = _to_int(row.get("home_score"))
    as_ = _to_int(row.get("away_score"))
    if not ht or not at or hs is None or as_ is None:
        return None
    if team != ht and team != at:
        return None
    is_home = (team == ht)
    if is_home:
        gf, ga = hs, as_
        result = "W" if hs > as_ else ("D" if hs == as_ else "L")
    else:
        gf, ga = as_, hs
        result = "W" if as_ > hs else ("D" if as_ == hs else "L")
    points = 3 if result == "W" else (1 if result == "D" else 0)
    return _TeamView(
        is_home=is_home,
        goals_for=gf,
        goals_against=ga,
        result=result,
        points=points,
        match_date=_parse_date(row.get("match_date")),
        season=row.get("season"),
        shots_for=_to_int(_safe_get(row, _HOME_SHOTS_KEYS if is_home else _AWAY_SHOTS_KEYS)),
        shots_against=_to_int(_safe_get(row, _AWAY_SHOTS_KEYS if is_home else _HOME_SHOTS_KEYS)),
        shots_on_target_for=_to_int(_safe_get(row, _HOME_SOT_KEYS if is_home else _AWAY_SOT_KEYS)),
        shots_on_target_against=_to_int(_safe_get(row, _AWAY_SOT_KEYS if is_home else _HOME_SOT_KEYS)),
        xg_for=_to_float(_safe_get(row, _HOME_XG_KEYS if is_home else _AWAY_XG_KEYS)),
        xg_against=_to_float(_safe_get(row, _AWAY_XG_KEYS if is_home else _HOME_XG_KEYS)),
        corners_for=_to_int(_safe_get(row, _HOME_CORNERS_KEYS if is_home else _AWAY_CORNERS_KEYS)),
        corners_against=_to_int(_safe_get(row, _AWAY_CORNERS_KEYS if is_home else _HOME_CORNERS_KEYS)),
        fouls_for=_to_int(_safe_get(row, _HOME_FOULS_KEYS if is_home else _AWAY_FOULS_KEYS)),
        fouls_against=_to_int(_safe_get(row, _AWAY_FOULS_KEYS if is_home else _HOME_FOULS_KEYS)),
        yellow_cards_for=_to_int(_safe_get(row, _HOME_YC_KEYS if is_home else _AWAY_YC_KEYS)),
        yellow_cards_against=_to_int(_safe_get(row, _AWAY_YC_KEYS if is_home else _HOME_YC_KEYS)),
        red_cards_for=_to_int(_safe_get(row, _HOME_RC_KEYS if is_home else _AWAY_RC_KEYS)),
        red_cards_against=_to_int(_safe_get(row, _AWAY_RC_KEYS if is_home else _HOME_RC_KEYS)),
    )


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------
def _filter_matches(
    team: str,
    matches: Iterable[dict[str, Any]],
    *,
    prediction_date: Optional[datetime],
    venue: VenueType,
) -> list[_TeamView]:
    """把比赛按球队、主客、日期过滤为列表。"""
    out: list[_TeamView] = []
    for m in matches:
        v = _to_team_view(team, m)
        if v is None:
            continue
        if venue == "home_only" and not v.is_home:
            continue
        if venue == "away_only" and v.is_home:
            continue
        if prediction_date is not None and v.match_date is not None:
            if v.match_date > prediction_date:
                continue
        out.append(v)
    # 按时间升序
    out.sort(key=lambda v: (v.match_date or datetime.min))
    return out


def _select_window(
    views: list[_TeamView],
    *,
    window: RollingWindow,
    prediction_date: Optional[datetime],
) -> list[_TeamView]:
    """从有序比赛中截取指定窗口的子集。"""
    if window == "season_to_date":
        if prediction_date is None:
            return views[-50:]  # 退化窗口
        # 找到与 prediction_date 同年同季（用 7-1 / 1-1 划分欧足联常见的跨年赛季）
        target_year = prediction_date.year
        target_month = prediction_date.month
        # 赛季起始：欧足联常见 7 月或 8 月起算，简化处理：>=7 月则 season = target_year
        # <=6 月则 season = target_year-1
        if target_month >= 7:
            season_start = datetime(target_year, 7, 1)
        else:
            season_start = datetime(target_year - 1, 7, 1)
        return [v for v in views if v.match_date and v.match_date >= season_start]
    n_map = {"last_3": 3, "last_5": 5, "last_10": 10}
    n = n_map.get(window, 5)
    return views[-n:]


def _aggregate(views: list[_TeamView], *, stability_window: int = 5) -> RollingFeature:
    """把一组比赛聚合为 RollingFeature。"""
    feat = RollingFeature()
    if not views:
        feat.has_data = False
        feat.data_warning = "该窗口内没有可用的历史比赛"
        return feat

    n = len(views)
    wins = sum(1 for v in views if v.result == "W")
    draws = sum(1 for v in views if v.result == "D")
    losses = sum(1 for v in views if v.result == "L")
    pts = sum(v.points for v in views)
    gf = sum(v.goals_for for v in views)
    ga = sum(v.goals_against for v in views)
    cs = sum(1 for v in views if v.goals_against == 0)
    fts = sum(1 for v in views if v.goals_for == 0)

    feat.matches_played = n
    feat.wins = wins
    feat.draws = draws
    feat.losses = losses
    feat.win_rate = wins / n
    feat.draw_rate = draws / n
    feat.loss_rate = losses / n
    feat.points = pts
    feat.points_per_match = pts / n
    feat.goals_for = gf
    feat.goals_against = ga
    feat.goal_difference = gf - ga
    feat.goals_for_per_match = gf / n
    feat.goals_against_per_match = ga / n
    feat.goal_difference_per_match = (gf - ga) / n
    feat.clean_sheets = cs
    feat.clean_sheet_rate = cs / n
    feat.failed_to_score = fts
    feat.failed_to_score_rate = fts / n

    # 进攻特征
    shots_for = [v.shots_for for v in views if v.shots_for is not None]
    shots_against = [v.shots_against for v in views if v.shots_against is not None]
    if shots_for:
        feat.shots_for = sum(shots_for)
        feat.shots_for_per_match = sum(shots_for) / n
    if shots_against:
        feat.shots_against = sum(shots_against)
        feat.shots_against_per_match = sum(shots_against) / n
    sot_for = [v.shots_on_target_for for v in views if v.shots_on_target_for is not None]
    sot_against = [v.shots_on_target_against for v in views if v.shots_on_target_against is not None]
    if sot_for:
        feat.shots_on_target_for = sum(sot_for)
        feat.shots_on_target_for_per_match = sum(sot_for) / n
    if sot_against:
        feat.shots_on_target_against = sum(sot_against)
        feat.shots_on_target_against_per_match = sum(sot_against) / n
    # 射门命中率/射正转化率（仅在 shots_for 不为 0 且两数据都齐备时计算）
    if feat.shots_for and feat.shots_on_target_for is not None and feat.shots_for > 0:
        feat.shots_on_target_rate = feat.shots_on_target_for / feat.shots_for
    if feat.shots_on_target_for and feat.goals_for is not None and feat.shots_on_target_for > 0:
        feat.shot_conversion_rate = feat.goals_for / feat.shots_on_target_for

    xg_for = [v.xg_for for v in views if v.xg_for is not None]
    xg_against = [v.xg_against for v in views if v.xg_against is not None]
    if xg_for:
        s = sum(xg_for)
        feat.xg_for = round(s, 3)
        feat.xg_for_per_match = round(s / n, 3)
    if xg_against:
        s = sum(xg_against)
        feat.xg_against = round(s, 3)
        feat.xg_against_per_match = round(s / n, 3)
    if feat.xg_for_per_match is not None and feat.xg_against_per_match is not None:
        feat.xg_difference_per_match = round(
            feat.xg_for_per_match - feat.xg_against_per_match, 3
        )

    # 角球 / 犯规 / 卡片
    cf = [v.corners_for for v in views if v.corners_for is not None]
    ca = [v.corners_against for v in views if v.corners_against is not None]
    if cf:
        feat.corners_for = sum(cf)
        feat.corners_for_per_match = sum(cf) / n
    if ca:
        feat.corners_against = sum(ca)
        feat.corners_against_per_match = sum(ca) / n

    ff = [v.fouls_for for v in views if v.fouls_for is not None]
    fa = [v.fouls_against for v in views if v.fouls_against is not None]
    if ff:
        feat.fouls_for = sum(ff)
    if fa:
        feat.fouls_against = sum(fa)

    yc_for = [v.yellow_cards_for for v in views if v.yellow_cards_for is not None]
    yc_against = [v.yellow_cards_against for v in views if v.yellow_cards_against is not None]
    rc_for = [v.red_cards_for for v in views if v.red_cards_for is not None]
    rc_against = [v.red_cards_against for v in views if v.red_cards_against is not None]
    if yc_for:
        feat.yellow_cards_for = sum(yc_for)
    if yc_against:
        feat.yellow_cards_against = sum(yc_against)
    if rc_for:
        feat.red_cards_for = sum(rc_for)
    if rc_against:
        feat.red_cards_against = sum(rc_against)
    cards_total = sum(x or 0 for x in [
        feat.yellow_cards_for, feat.yellow_cards_against,
        feat.red_cards_for, feat.red_cards_against,
    ])
    if cards_total:
        feat.cards_per_match = cards_total / n

    # 稳定性特征：仅在样本 >= 2 时计算
    last_for_stab = views[-stability_window:]
    if len(last_for_stab) >= 2:
        gf_list = [v.goals_for for v in last_for_stab]
        ga_list = [v.goals_against for v in last_for_stab]
        gd_list = [v.goals_for - v.goals_against for v in last_for_stab]
        pts_list = [float(v.points) for v in last_for_stab]
        feat.goals_for_std_last_5 = _std(gf_list)
        feat.goals_against_std_last_5 = _std(ga_list)
        feat.goal_difference_std_last_5 = _std(gd_list)
        feat.points_std_last_5 = _std(pts_list)
        if feat.points_std_last_5 is not None and feat.goal_difference_std_last_5 is not None:
            feat.form_volatility = feat.points_std_last_5 + feat.goal_difference_std_last_5

    feat.has_data = True
    return feat


# ---------------------------------------------------------------------------
# 对外主接口
# ---------------------------------------------------------------------------
def compute_rolling_features(
    team: str,
    matches: Iterable[dict[str, Any]],
    *,
    window: RollingWindow = "last_5",
    venue: VenueType = "overall",
    prediction_date: Optional[str] = None,
) -> RollingFeature:
    """计算指定球队、指定窗口与场地类型的滚动特征。

    参数
    ----
    team : str
        球队名（已归一化）。
    matches : Iterable[dict]
        该球队相关的历史比赛。每条至少包含 home_team / away_team / home_score / away_score / match_date。
    window : {"last_3","last_5","last_10","season_to_date"}
    venue : {"overall","home_only","away_only"}
    prediction_date : str | None
        形如 'YYYY-MM-DD'。仅使用 <= 该日期的比赛。若为 None 则取全集（用于回测/特征缓存）。
    """
    pd_dt: Optional[datetime] = _parse_date(prediction_date) if prediction_date else None
    pool = _filter_matches(team, matches, prediction_date=pd_dt, venue=venue)
    selected = _select_window(pool, window=window, prediction_date=pd_dt)
    feat = _aggregate(selected)
    if pd_dt is None:
        log.debug(
            "compute_rolling_features team=%s window=%s venue=%s matches=%d",
            team, window, venue, len(selected),
        )
    return feat
