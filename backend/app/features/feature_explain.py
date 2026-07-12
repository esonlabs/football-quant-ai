"""特征解释（Feature Explain）。

把上层的特征 dict 自动翻译成中文自然语言。规则尽量克制，不夸张、不
给出保证，只描述观测到的事实。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

log = logging.getLogger(__name__)


def _fmt(v: Optional[float], digits: int = 2, suffix: str = "") -> str:
    if v is None:
        return "未知"
    try:
        if v != v:
            return "未知"
    except Exception:
        return "未知"
    return f"{v:.{digits}f}{suffix}"


def _sign_word(x: Optional[float]) -> str:
    if x is None:
        return "未知"
    if x > 0.05:
        return "略高"
    if x < -0.05:
        return "略低"
    return "接近"


def build_feature_explanation(
    *,
    home_team: str,
    away_team: str,
    feature_payload: dict[str, Any],
    probability_before: Optional[dict[str, float]] = None,
    probability_after: Optional[dict[str, float]] = None,
) -> str:
    """根据特征 dict 生成中文解释。

    始终包含：近期状态、主客场差异、攻防表现、ELO 时间衰减结果、
    数据缺失提示。绝不使用「稳赢」「必中」类诱导词。
    """
    m = (feature_payload or {}).get("matchup_features") or {}
    h = ((feature_payload or {}).get("home_team_features") or {}).get("form") or {}
    a = ((feature_payload or {}).get("away_team_features") or {}).get("form") or {}
    q = (feature_payload or {}).get("feature_quality") or {}
    elo = (feature_payload or {}).get("elo") or {}

    parts: list[str] = []

    # 1. 近期状态
    h5 = h.get("last_5_form") or "—"
    a5 = a.get("last_5_form") or "—"
    h_pts = h.get("last_5_points")
    a_pts = a.get("last_5_points")
    if h5 and a5 and h5 != "—" and a5 != "—":
        parts.append(
            f"主队 {home_team} 近 5 场为 {h5}（累计 {h_pts if h_pts is not None else '?'} 分），"
            f"客队 {away_team} 近 5 场为 {a5}（累计 {a_pts if a_pts is not None else '?'} 分）。"
        )

    # 2. 主客场差异
    h_home = h.get("home_last_5_form") or "—"
    a_away = a.get("away_last_5_form") or "—"
    if h_home != "—" and a_away != "—":
        parts.append(
            f"主队近 5 个主场表现 {h_home}，客队近 5 个客场表现 {a_away}；"
            f"主客场强度差（场均积分）约为 {_fmt(m.get('home_away_strength_gap'))}。"
        )

    # 3. 进攻/防守
    gf_gap = m.get("goals_for_gap_last_5")
    ga_gap = m.get("goals_against_gap_last_5")
    pts_gap = m.get("points_per_match_gap_last_5")
    if gf_gap is not None or ga_gap is not None or pts_gap is not None:
        parts.append(
            f"近 5 场场均进球差 {_fmt(gf_gap)}，场均失球差 {_fmt(ga_gap)}，"
            f"场均积分差 {_fmt(pts_gap)}；"
            f"主队场均进球 {_fmt(m.get('home_goals_for_per_match_last_5'))}，"
            f"场均失球 {_fmt(m.get('home_goals_against_per_match_last_5'))}；"
            f"客队场均进球 {_fmt(m.get('away_goals_for_per_match_last_5'))}，"
            f"场均失球 {_fmt(m.get('away_goals_against_per_match_last_5'))}。"
        )

    # 4. ELO 时间衰减
    h_d = elo.get("home_decay_elo")
    a_d = elo.get("away_decay_elo")
    gap = elo.get("decay_elo_gap")
    if h_d is not None and a_d is not None:
        parts.append(
            f"时间衰减 ELO（半衰期 {int(elo.get('half_life_days') or 365)} 天）："
            f"主队 {_fmt(h_d, 0)}，客队 {_fmt(a_d, 0)}，差距 {_fmt(gap, 0)}。"
            f"近期比赛权重更高，更能反映当前真实水平。"
        )

    # 5. 稳定性 / 概率修正
    vol_gap = m.get("form_volatility_gap")
    if vol_gap is not None:
        if abs(vol_gap) > 0.5:
            parts.append(
                f"双方状态波动差较大（{_fmt(vol_gap)}），模型置信度因此略有下调。"
            )
    if probability_before and probability_after:
        bh = probability_before.get("home_win")
        ah = probability_after.get("home_win")
        if bh is not None and ah is not None:
            shift = (ah - bh) * 100
            if abs(shift) >= 0.5:
                direction = "上调" if shift > 0 else "下调"
                parts.append(
                    f"特征层小幅概率校准：主胜概率{direction} {abs(shift):.1f} 个百分点"
                    f"（{_fmt(bh * 100, 1, '%')} → {_fmt(ah * 100, 1, '%')}），"
                    f"最大调整幅度 {0.06 * 100:.0f}%。"
                )

    # 6. 数据缺失提醒
    missing = q.get("missing_feature_groups") or []
    free_missing = [x for x in missing if x in ("xg", "injuries", "lineups")]
    if free_missing:
        parts.append(
            "当前免费数据源未提供 "
            + "、".join({"xg": "xG", "injuries": "伤停", "lineups": "首发阵容"}.get(x, x) for x in free_missing)
            + "，因此本次分析未纳入这些因素。"
        )

    if not parts:
        return (
            "暂未取到足够的特征信息，无法生成详细解释。"
            "建议确认该赛事是否已落库主客两队的历史比赛数据。"
        )

    return " ".join(parts)
