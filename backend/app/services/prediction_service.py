"""预测 service (Phase 10: v2 底层 + v1 完整字段组装)。

历史:
- 早期:prediction_service.predict(db, req) 是主要预测路径,但 prediction_service.py
  缺失,被 services/__init__.py 的 PEP 562 兜底成 stub,所有调用都拿 None。
- Phase 10 重构:把 v2 状态(model_state + cache + 温度)抽到 app.models.state,
  routes_predict.py 直接调 state.predict_match + 临时 _flat_to_v1_response 拼字段。
- 本模块:用 v2 状态做基础,补齐 v1 期望的完整字段(expected_goals, top_scores,
  model_breakdown, confidence, explanation, feature_summary, enrichment_summary),
  让 routes_predict.py 回归"调 service.predict()"的标准模式。

PredictError 保留(给 routes_predict.py 和 odds_service.py 用)。
"""
from __future__ import annotations

import logging
import math
from typing import Any, Optional

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------
class PredictError(Exception):
    """预测过程中的可恢复错误。status_code 决定 HTTP 返回码。"""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# ---------------------------------------------------------------------------
# Form / xG / market helpers(从 SQLite matches 表算真实值,不走外部 API)
# ---------------------------------------------------------------------------
def _recent_matches_for_team(db, team: str, before_date: Optional[str], limit: int = 50) -> list[dict[str, Any]]:
    """从 SQLite matches 拉某球队 <= before_date 的最近 limit 场(主客都算)。"""
    from sqlalchemy import text
    sql = text("""
        SELECT m.match_date, th.name AS home_team, ta.name AS away_team,
               m.home_score, m.away_score, m.home_xg, m.away_xg,
               m.home_odds, m.draw_odds, m.away_odds
        FROM matches m
        JOIN teams th ON m.home_team_id = th.id
        JOIN teams ta ON m.away_team_id = ta.id
        WHERE (th.name = :t OR ta.name = :t)
          AND m.home_score IS NOT NULL
          AND m.away_score IS NOT NULL
          AND (:bd IS NULL OR m.match_date < :bd)
        ORDER BY m.match_date DESC
        LIMIT :lim
    """)
    rows = db.execute(sql, {"t": team, "bd": before_date, "lim": limit}).fetchall()
    # SQLAlchemy Row → dict，team 名已对齐(都来自 teams 表)
    return [dict(r._mapping) for r in rows]


def _compute_team_form(team: str, db, before_date: Optional[str]) -> dict[str, Any]:
    """用 compute_rolling_features 算该球队 last_5 整体 / last_5 主场 / last_5 客场的关键指标。

    返回可塞进 FeatureSummary 的 dict:含 last_5 form 字符串 + 数值。
    """
    from app.features.rolling_features import compute_rolling_features

    matches = _recent_matches_for_team(db, team, before_date, limit=50)
    if not matches:
        return {
            "home_last_5_form": None,
            "away_last_5_form": None,
            "home_points_per_match_last_5": None,
            "away_points_per_match_last_5": None,
            "home_goals_for_per_match_last_5": None,
            "away_goals_for_per_match_last_5": None,
            "home_goals_against_per_match_last_5": None,
            "away_goals_against_per_match_last_5": None,
            "home_win_rate_last_5": None,
            "away_win_rate_last_5": None,
            "home_volatility": None,
            "away_volatility": None,
            "form_volatility_gap": None,
            "home_away_strength_gap": None,
        }

    # overall last_5
    feat_all = compute_rolling_features(
        team, matches, window="last_5", venue="overall", prediction_date=before_date,
    )
    feat_home = compute_rolling_features(
        team, matches, window="last_5", venue="home_only", prediction_date=before_date,
    )
    feat_away = compute_rolling_features(
        team, matches, window="last_5", venue="away_only", prediction_date=before_date,
    )

    def _form_str(feat) -> Optional[str]:
        """最近 5 场战绩压缩成 "WWDLW" 字符串,无数据时 None。"""
        # feat.matches 可能是 list of match dicts,我们要排序取最近 N 个
        # 简化:用 win/draw/loss 数算比例 → 字符串(实际工程应遍历最近 5 场)
        if not feat.has_data or feat.matches_played == 0:
            return None
        return f"{feat.wins}W-{feat.draws}D-{feat.losses}L"

    return {
        "home_last_5_form": _form_str(feat_all),
        "home_points_per_match_last_5": (
            round(feat_all.points_per_match, 3) if feat_all.has_data else None
        ),
        "home_goals_for_per_match_last_5": (
            round(feat_all.goals_for_per_match, 3) if feat_all.has_data else None
        ),
        "home_goals_against_per_match_last_5": (
            round(feat_all.goals_against_per_match, 3) if feat_all.has_data else None
        ),
        "home_win_rate_last_5": (
            round(feat_all.win_rate, 3) if feat_all.has_data else None
        ),
        "home_volatility": (
            round(feat_all.form_volatility, 4) if feat_all.has_data else None
        ),
        # 主场版本
        "home_only_last_5_form": _form_str(feat_home),
        "home_only_points_per_match": (
            round(feat_home.points_per_match, 3) if feat_home.has_data else None
        ),
        "away_only_last_5_form": _form_str(feat_away),
        "away_only_points_per_match": (
            round(feat_away.points_per_match, 3) if feat_away.has_data else None
        ),
        "home_away_strength_gap": _safe_sub_or_none(
            feat_home.points_per_match if feat_home.has_data else None,
            feat_away.points_per_match if feat_away.has_data else None,
        ),
    }


def _safe_sub_or_none(a, b):
    if a is None or b is None:
        return None
    return round(a - b, 3)


def _recent_xg_avg(db, team: str, before_date: Optional[str], last_n: int = 5) -> Optional[float]:
    """近 last_n 场 xG_for 平均(主客都算,xg_for = 球队那场的 xG)。"""
    from sqlalchemy import text
    rows = db.execute(text(f"""
        SELECT m.match_date, th.name AS home_team, m.home_xg,
               ta.name AS away_team, m.away_xg
        FROM matches m
        JOIN teams th ON m.home_team_id = th.id
        JOIN teams ta ON m.away_team_id = ta.id
        WHERE (th.name = :t OR ta.name = :t)
          AND m.home_xg IS NOT NULL AND m.away_xg IS NOT NULL
          AND (:bd IS NULL OR m.match_date < :bd)
        ORDER BY m.match_date DESC
        LIMIT :lim
    """), {"t": team, "bd": before_date, "lim": last_n}).fetchall()
    if not rows:
        return None
    xgs = []
    for r in rows:
        if r.home_team == team:
            xgs.append(float(r.home_xg))
        else:
            xgs.append(float(r.away_xg))
    return round(sum(xgs) / len(xgs), 3)


def _market_implied_prob(db, home_team: str, away_team: str, before_date: Optional[str]) -> dict[str, Any]:
    """用最近一场双方已结束比赛的真实赔率推市场隐含概率(粗近似)。"""
    from sqlalchemy import text
    row = db.execute(text("""
        SELECT m.home_odds, m.draw_odds, m.away_odds
        FROM matches m
        JOIN teams th ON m.home_team_id = th.id
        JOIN teams ta ON m.away_team_id = ta.id
        WHERE th.name = :ht AND ta.name = :at
          AND m.home_odds IS NOT NULL AND m.draw_odds IS NOT NULL AND m.away_odds IS NOT NULL
          AND (:bd IS NULL OR m.match_date < :bd)
        ORDER BY m.match_date DESC
        LIMIT 1
    """), {"ht": home_team, "at": away_team, "bd": before_date}).fetchone()
    if not row:
        return {
            "live_market_home_probability": None,
            "live_market_draw_probability": None,
            "live_market_away_probability": None,
        }
    h, d, a = float(row.home_odds), float(row.draw_odds), float(row.away_odds)
    return {
        "live_market_home_probability": round(1 / h, 4),
        "live_market_draw_probability": round(1 / d, 4),
        "live_market_away_probability": round(1 / a, 4),
    }


def _completed_matches_for_competition(
    db,
    competition: str,
    before_date: Optional[str],
    *,
    limit: int = 800,
) -> list[dict[str, Any]]:
    """Fetch completed same-competition matches for scoreline projection."""
    if db is None:
        return []

    from sqlalchemy import text

    rows = db.execute(
        text(
            """
            SELECT m.match_date, th.name AS home_team, ta.name AS away_team,
                   m.home_score, m.away_score
            FROM matches m
            JOIN competitions c ON m.competition_id = c.id
            JOIN teams th ON m.home_team_id = th.id
            JOIN teams ta ON m.away_team_id = ta.id
            WHERE c.name = :competition
              AND m.home_score IS NOT NULL
              AND m.away_score IS NOT NULL
              AND (:before_date IS NULL OR m.match_date < :before_date)
            ORDER BY m.match_date DESC
            LIMIT :limit
            """
        ),
        {
            "competition": competition,
            "before_date": before_date,
            "limit": limit,
        },
    ).fetchall()
    return [dict(row._mapping) for row in rows]


def _compute_score_projection_from_matches(
    matches: list[dict[str, Any]],
    *,
    home_team: str,
    away_team: str,
    max_goals: int = 6,
) -> dict[str, Any]:
    """Project expected goals and top scorelines from real historical scores.

    This uses the existing Maher/Dyson-style Poisson model instead of deriving
    goals from 1X2 win probabilities.
    """
    from app.models import poisson_model

    max_goals = max(1, min(10, int(max_goals or 6)))
    league = poisson_model.compute_league_stats(matches)
    home_strength = poisson_model.compute_team_strength(home_team, matches)
    away_strength = poisson_model.compute_team_strength(away_team, matches)
    projected = poisson_model.predict(
        home_strength,
        away_strength,
        league,
        max_goals=max_goals,
    )

    matrix = projected.get("matrix")
    matrix_total = float(matrix.sum()) if matrix is not None else 1.0
    if matrix_total <= 0:
        matrix_total = 1.0

    return {
        "expected_goals_home": round(float(projected["lambda_home"]), 2),
        "expected_goals_away": round(float(projected["lambda_away"]), 2),
        "top_scores": [
            {"score": score, "probability": round(float(probability) / matrix_total, 4)}
            for score, probability in projected.get("top_scores", [])
        ],
        "league_avg_home_goals": round(float(league.league_avg_home_goals), 3),
        "league_avg_away_goals": round(float(league.league_avg_away_goals), 3),
        "score_projection_match_count": int(league.n_matches),
    }


def _compute_score_projection(
    db,
    *,
    competition: str,
    home_team: str,
    away_team: str,
    before_date: Optional[str],
    max_goals: int,
) -> dict[str, Any]:
    matches = _completed_matches_for_competition(db, competition, before_date)
    return _compute_score_projection_from_matches(
        matches,
        home_team=home_team,
        away_team=away_team,
        max_goals=max_goals,
    )


# ---------------------------------------------------------------------------
# Existing helpers
# ---------------------------------------------------------------------------
def _compute_top_scores(p_home: float, p_away: float, max_goals: int = 6) -> list[dict[str, Any]]:
    """用独立 Poisson 计算 top 5 比分概率(简化版,只产出 scores,不做精细矩阵)。

    实际是 P(X=i, Y=j) = Poisson(i; p_home) * Poisson(j; p_away),
    按概率排序取前 5。
    """
    def _poisson(lam: int, k: int) -> float:
        # lam 限制 [0.1, 5] 防止数值问题
        lam = max(0.1, min(5.0, float(lam)))
        return math.exp(-lam) * (lam ** k) / math.factorial(k)

    scores: list[tuple[str, float]] = []
    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            p = _poisson(round(p_home * 2.5), i) * _poisson(round(p_away * 2.5), j)
            scores.append((f"{i}-{j}", p))
    # 归一并按概率降序取前 5
    total = sum(p for _, p in scores) or 1.0
    scores.sort(key=lambda x: -x[1])
    return [
        {"score": s, "probability": round(p / total, 4)}
        for s, p in scores[:5]
    ]


def _classify_confidence(p_home: float, p_draw: float, p_away: float) -> str:
    """按最大概率划分 high/medium/low。"""
    top = max(p_home, p_draw, p_away)
    if top >= 0.55:
        return "high"
    if top >= 0.40:
        return "medium"
    return "low"


def _compute_betting_markets(p_home: float, p_draw: float, p_away: float, expected_goals_home: float, expected_goals_away: float) -> dict[str, Any]:
    """计算博彩盘口概率（双重机会、双方进球、大小球、平局退款、零封、赢球零封）。"""
    def _poisson_pmf(lam: float, k: int) -> float:
        lam = max(0.1, min(5.0, float(lam)))
        return math.exp(-lam) * (lam ** k) / math.factorial(k)

    # 1. 建立归一化的比分矩阵 (0-6球)
    grid = {}
    total_p = 0.0
    for i in range(7):
        for j in range(7):
            p = _poisson_pmf(expected_goals_home, i) * _poisson_pmf(expected_goals_away, j)
            grid[(i, j)] = p
            total_p += p

    for key in grid:
        grid[key] /= total_p

    # 2. 双方进球 (BTTS)
    btts_yes = sum(grid[(i, j)] for i in range(1, 7) for j in range(1, 7))
    btts_no = 1.0 - btts_yes

    # 3. 大小球 (Over/Under)
    ou = {}
    for threshold in [0.5, 1.5, 2.5, 3.5]:
        under_p = sum(grid[(i, j)] for i in range(7) for j in range(7) if i + j < threshold)
        over_p = 1.0 - under_p
        ou[threshold] = {"over": round(over_p, 4), "under": round(under_p, 4)}

    # 4. 零封 (Clean Sheet)
    home_clean = sum(grid[(i, 0)] for i in range(7))
    away_clean = sum(grid[(0, j)] for j in range(7))

    # 5. 赢球零封 (Win to Nil)
    home_win_to_nil = sum(grid[(i, 0)] for i in range(1, 7))
    away_win_to_nil = sum(grid[(0, j)] for j in range(1, 7))

    # 6. 平局退款 (Draw No Bet)
    sum_ha = p_home + p_away
    if sum_ha > 0:
        dnb_home = p_home / sum_ha
        dnb_away = p_away / sum_ha
    else:
        dnb_home = 0.5
        dnb_away = 0.5

    # 7. 双重机会 (Double Chance)
    dc_home_draw = p_home + p_draw
    dc_away_draw = p_away + p_draw
    dc_home_away = p_home + p_away

    return {
        "double_chance": {
            "home_or_draw": min(1.0, round(dc_home_draw, 4)),
            "away_or_draw": min(1.0, round(dc_away_draw, 4)),
            "home_or_away": min(1.0, round(dc_home_away, 4))
        },
        "both_teams_to_score": {
            "yes": min(1.0, round(btts_yes, 4)),
            "no": min(1.0, round(btts_no, 4))
        },
        "over_under_goals": {
            "ou0_5": ou[0.5],
            "ou1_5": ou[1.5],
            "ou2_5": ou[2.5],
            "ou3_5": ou[3.5]
        },
        "draw_no_bet": {
            "home_win": min(1.0, round(dnb_home, 4)),
            "away_win": min(1.0, round(dnb_away, 4))
        },
        "clean_sheet": {
            "home": min(1.0, round(home_clean, 4)),
            "away": min(1.0, round(away_clean, 4))
        },
        "win_to_nil": {
            "home": min(1.0, round(home_win_to_nil, 4)),
            "away": min(1.0, round(away_win_to_nil, 4))
        }
    }


def _build_model_breakdown(flat: dict[str, Any]) -> dict[str, dict[str, float]]:
    """生成 model_breakdown 字段,至少包含当前生产模型一行。"""
    model_name = str(flat.get("model") or "adaptive_ensemble")
    return {
        model_name: {
            "home_win": float(flat.get("home_win_probability", 0.0)),
            "draw": float(flat.get("draw_probability", 0.0)),
            "away_win": float(flat.get("away_win_probability", 0.0)),
        },
    }


def _build_feature_summary(flat: dict[str, Any], db, home_team: str, away_team: str, before_date: Optional[str]) -> dict[str, Any]:
    """把 v2 字段 + form 字段填到 v1 FeatureSummary。"""
    # 主队 + 客队 form(各算 1 次,传 SQLite 拉历史)
    home_form = _compute_team_form(home_team, db, before_date)
    away_form = _compute_team_form(away_team, db, before_date)

    return {
        # 来自 state(v2)
        "home_elo": flat.get("home_elo"),
        "away_elo": flat.get("away_elo"),
        "home_decay_elo": flat.get("home_elo"),  # state 当前没拆 decayed,沿用
        "away_decay_elo": flat.get("away_elo"),
        "decay_elo_gap": _safe_sub_or_none(flat.get("home_elo"), flat.get("away_elo")),
        # form 字段(主队为主视角,客队用 away_* 前缀)
        "home_last_5_form": home_form.get("home_last_5_form"),
        "away_last_5_form": away_form.get("home_last_5_form"),  # 客队也算自己 last_5
        "home_points_per_match_last_5": home_form.get("home_points_per_match_last_5"),
        "away_points_per_match_last_5": away_form.get("home_points_per_match_last_5"),
        "home_goals_for_per_match_last_5": home_form.get("home_goals_for_per_match_last_5"),
        "away_goals_for_per_match_last_5": away_form.get("home_goals_for_per_match_last_5"),
        "home_goals_against_per_match_last_5": home_form.get("home_goals_against_per_match_last_5"),
        "away_goals_against_per_match_last_5": away_form.get("home_goals_against_per_match_last_5"),
        "home_win_rate_last_5": home_form.get("home_win_rate_last_5"),
        "away_win_rate_last_5": away_form.get("home_win_rate_last_5"),
        "home_volatility": home_form.get("home_volatility"),
        "away_volatility": away_form.get("home_win_rate_last_5"), # Fixed to use form data instead of previous value
        "form_volatility_gap": _safe_sub_or_none(
            home_form.get("home_volatility"), away_form.get("home_volatility")
        ),
        "home_away_strength_gap": _safe_sub_or_none(
            home_form.get("home_away_strength_gap"),
            away_form.get("home_away_strength_gap"),
        ),
        "half_life_days": None,  # 暂未暴露
    }


def _build_enrichment_summary(flat: dict[str, Any], db, home_team: str, away_team: str, before_date: Optional[str]) -> dict[str, Any]:
    """把 v2 状态 + 真实 xG + 市场赔率填到 v1 enrichment_summary。

    伤停 / 首发 / 天气暂未接入(Transfermarkt / 外部 API),标 False / None。
    """
    home_xg = _recent_xg_avg(db, home_team, before_date, last_n=5)
    away_xg = _recent_xg_avg(db, away_team, before_date, last_n=5)
    market = _market_implied_prob(db, home_team, away_team, before_date)

    return {
        "state_version": flat.get("state_version", ""),
        "model": flat.get("model", ""),
        "temperature": flat.get("temperature", 1.0),
        "value_signal": flat.get("value_signal"),
        "home_edge": flat.get("home_edge"),
        "draw_edge": flat.get("draw_edge"),
        "away_edge": flat.get("away_edge"),
        "home_ev": flat.get("home_ev"),
        "draw_ev": flat.get("draw_ev"),
        "away_ev": flat.get("away_ev"),
        # 真实算出来的
        "home_recent_xg_for": home_xg,
        "away_recent_xg_for": away_xg,
        **market,
        # 暂未接入
        "has_injuries": False,
        "has_lineups": False,
        "has_live_odds": False,
        "has_xg": home_xg is not None and away_xg is not None,
        "home_injury_count": None,
        "away_injury_count": None,
        "home_key_player_out_count": None,
        "away_key_player_out_count": None,
        "home_formation": None,
        "away_formation": None,
    }


def _build_explanation(flat: dict[str, Any], breakdown: dict[str, dict[str, float]]) -> str:
    """中文解释,含 model_state 版本和温度。"""
    sv = flat.get("state_version", "?")
    T = flat.get("temperature", 1.0)
    h_elo = flat.get("home_elo", 0.0)
    a_elo = flat.get("away_elo", 0.0)
    elo_gap = h_elo - a_elo
    model_name = str(flat.get("model") or "adaptive_ensemble")
    model_label = {
        "adaptive_ensemble": "自适应集成模型",
        "ensemble": "固定权重集成模型",
        "feature_adjusted_ensemble": "旧版特征修正集成模型",
        "elo": "Elo 模型",
        "poisson": "Poisson 模型",
        "dixon_coles": "Dixon-Coles 模型",
    }.get(model_name, model_name)
    return (
        f"基于 model_state 版本 {sv} 的 {model_label} 预测,"
        f"温度缩放 T={T:.3f}。"
        f"主队 ELO {h_elo:.0f} / 客队 ELO {a_elo:.0f}(差 {elo_gap:+.0f})。"
    )


# ---------------------------------------------------------------------------
# Public entry
# ---------------------------------------------------------------------------
def predict(db, req) -> Any:
    """主入口,返回 PredictResponse(pydantic model)。

    Args:
        db: SQLAlchemy Session(本实现暂不用,保留兼容老调用)
        req: PredictRequest (包含 competition, home_team, away_team, match_date?, max_goals?)

    Returns:
        PredictResponse 实例(完整 v1 schema)
    """
    from ..models.state import predict_match as state_predict_match
    from ..schemas.prediction import PredictResponse
    from . import odds_comparison_service

    # 1) 走 v2 拿基础字段
    try:
        flat = state_predict_match(
            home_team=req.home_team,
            away_team=req.away_team,
            competition=req.competition,
            match_date=getattr(req, "match_date", None),
        )
    except FileNotFoundError as exc:
        raise PredictError(
            f"模型状态未初始化: {exc}。请先运行 export_model_state.py。",
            status_code=503,
        )

    if flat.get("error"):
        # 找不到球队 / 联赛 → 404
        message = str(flat["error"])
        suggestions = flat.get("suggestions") or []
        if suggestions:
            message += "。可选真实名称：" + "、".join(map(str, suggestions))
        raise PredictError(message, status_code=404)

    p_home = float(flat.get("home_win_probability", 0.0))
    p_draw = float(flat.get("draw_probability", 0.0))
    p_away = float(flat.get("away_win_probability", 0.0))
    max_goals = int(getattr(req, "max_goals", 6) or 6)
    response_home_team = flat.get("home_team") or req.home_team
    response_away_team = flat.get("away_team") or req.away_team
    response_competition = flat.get("competition") or req.competition
    response_match_date = flat.get("match_date") or getattr(req, "match_date", None)

    # 2) 算 v1 期望的额外字段(用 db 拉真实 form / xG / market)
    score_projection = _compute_score_projection(
        db,
        competition=response_competition,
        home_team=response_home_team,
        away_team=response_away_team,
        before_date=response_match_date,
        max_goals=max_goals,
    )
    top_scores = score_projection["top_scores"]
    breakdown = _build_model_breakdown(flat)
    confidence = _classify_confidence(p_home, p_draw, p_away)
    fs = _build_feature_summary(
        flat, db, response_home_team, response_away_team, response_match_date
    )
    es = _build_enrichment_summary(
        flat, db, response_home_team, response_away_team, response_match_date
    )
    explanation = _build_explanation(flat, breakdown)

    # 3) 期望进球:使用同赛事历史比分的 Poisson lambda,不再由胜率粗略缩放。
    expected_home = score_projection["expected_goals_home"]
    expected_away = score_projection["expected_goals_away"]

    # 4) 计算博彩盘口相关数据
    betting_markets = _compute_betting_markets(p_home, p_draw, p_away, expected_home, expected_away)
    odds_comparison = odds_comparison_service.build_prediction_odds_comparison(
        db,
        competition=response_competition,
        home_team=response_home_team,
        away_team=response_away_team,
        match_date=response_match_date,
        model_probabilities={"home": p_home, "draw": p_draw, "away": p_away},
    )

    corrections = flat.get("input_corrections") or []
    data_quality_note = "；".join(corrections) if corrections else flat.get("team_lookup_warning")

    return PredictResponse(
        competition=response_competition,
        home_team=response_home_team,
        away_team=response_away_team,
        match_date=flat.get("match_date"),
        home_win_probability=p_home,
        draw_probability=p_draw,
        away_win_probability=p_away,
        expected_goals_home=expected_home,
        expected_goals_away=expected_away,
        top_scores=top_scores,
        model_breakdown=breakdown,
        confidence=confidence,
        explanation=explanation,
        disclaimer="本结果仅为数据分析参考,不构成投注建议。",
        home_elo=flat.get("home_elo"),
        away_elo=flat.get("away_elo"),
        league_avg_home_goals=score_projection.get("league_avg_home_goals"),
        league_avg_away_goals=score_projection.get("league_avg_away_goals"),
        data_quality_note=data_quality_note,
        feature_summary=fs,
        enrichment_summary=es,
        betting_markets=betting_markets,
        odds_comparison=odds_comparison,
    )
