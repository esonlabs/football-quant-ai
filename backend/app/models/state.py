"""从 data/processed/model_state.json 载入训练后的模型状态,供生产 API 使用。

设计:
- load_model_state() 读 JSON,返回 ModelState dataclass(单例,后续读内存缓存)
- predict_match() 接收 (home_team, away_team, competition, match_date):
  1. 查 ELO 字典,拿主客队当前 ELO
  2. 复用 app.backtesting.backtest_runner._predict_for_match 走历史重算(我们
     没有"训练后的参数化模型",所以这一步仍然要 feed 历史 matches)
  3. 应用 temperature 校准(从 state 取)
  4. 算 EV / Kelly(如提供 home_odds/draw_odds/away_odds)

不传 odds 也可以纯预测。生产 API 直接 import 这个模块。

用法:
    from app.models.state import load_model_state, predict_match
    state = load_model_state()
    out = predict_match("Arsenal", "Chelsea", "Premier League", "2026-08-15")
"""
from __future__ import annotations

import json
import logging
import sqlite3
import sys
from difflib import SequenceMatcher, get_close_matches
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent
for _p in (_SCRIPT_DIR, _PARENT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from app.core.config import PROCESSED_DIR  # noqa: E402

log = logging.getLogger(__name__)

STATE_FILE: Path = PROCESSED_DIR / "model_state.json"
SUPPORTED_PREDICTION_MODELS = {
    "elo",
    "poisson",
    "dixon_coles",
    "ensemble",
    "feature_adjusted_ensemble",
    "adaptive_ensemble",
}

COMPETITION_ALIASES = {
    "epl": "Premier League",
    "english premier league": "Premier League",
    "英超": "Premier League",
    "laliga": "La Liga",
    "西甲": "La Liga",
    "意甲": "Serie A",
    "德甲": "Bundesliga",
    "法甲": "Ligue 1",
    "worldcup": "World Cup",
    "fifa world cup": "World Cup",
    "世界杯": "World Cup",
}


@dataclass
class TeamELO:
    elo: float
    decay_elo: float
    as_of: str


@dataclass
class TemperatureEntry:
    temperature: float
    n_samples: int
    log_loss_before: Optional[float] = None
    log_loss_after: Optional[float] = None
    improvement: Optional[float] = None
    note: str = ""


@dataclass
class ModelState:
    """训练后持久化的模型状态。"""
    schema_version: str
    generated_at: str
    ensemble_weights: dict[str, float]
    feature_adjust_max_shift: float
    supported_models: list[str]
    temperatures: dict[str, dict[str, TemperatureEntry]]  # model → competition → entry
    elos: dict[str, dict[str, TeamELO]]  # competition → team → entry
    raw: dict[str, Any] = field(default_factory=dict)  # 原 JSON 备份


@lru_cache(maxsize=1)
def load_model_state(path: Optional[Path] = None) -> ModelState:
    """从 JSON 载入(用 lru_cache 避免重复读盘)。失败时抛 RuntimeError。"""
    p = path or STATE_FILE
    if not p.exists():
        raise RuntimeError(f"model_state.json not found: {p}. Run export_model_state.py first.")
    raw = json.loads(p.read_text(encoding="utf-8"))
    temps: dict[str, dict[str, TemperatureEntry]] = {}
    for model, by_comp in raw.get("temperatures", {}).items():
        temps[model] = {}
        for comp, entry in by_comp.items():
            temps[model][comp] = TemperatureEntry(
                temperature=entry.get("temperature", 1.0),
                n_samples=entry.get("n_samples", 0),
                log_loss_before=entry.get("log_loss_before"),
                log_loss_after=entry.get("log_loss_after"),
                improvement=entry.get("improvement"),
                note=entry.get("note", ""),
            )
    elos: dict[str, dict[str, TeamELO]] = {}
    for comp, by_team in raw.get("elos", {}).items():
        elos[comp] = {}
        for team, entry in by_team.items():
            elos[comp][team] = TeamELO(
                elo=entry.get("elo", 1500.0),
                decay_elo=entry.get("decay_elo", 1500.0),
                as_of=entry.get("as_of", ""),
            )
    state = ModelState(
        schema_version=raw.get("schema_version", "?"),
        generated_at=raw.get("generated_at", ""),
        ensemble_weights=raw.get("ensemble_weights", {}),
        feature_adjust_max_shift=raw.get("feature_adjust_max_shift", 0.06),
        supported_models=raw.get("supported_models", []),
        temperatures=temps,
        elos=elos,
        raw=raw,
    )
    log.info("Loaded ModelState v%s (generated %s): %d models, %d competitions, %d teams",
             state.schema_version, state.generated_at,
             len(state.supported_models), len(state.elos),
             sum(len(v) for v in state.elos.values()))
    return state


def get_temperature(state: ModelState, model: str, competition: str) -> float:
    """查 (model, competition) 校准温度;无则 fallback 1.0。"""
    entry = state.temperatures.get(model, {}).get(competition)
    if entry is None and model == "adaptive_ensemble":
        entry = state.temperatures.get("ensemble", {}).get(competition)
    if entry is None:
        return 1.0
    return entry.temperature


def get_adaptive_component_weights(state: ModelState, competition: str) -> dict[str, float]:
    """按当前赛事的历史 log loss 生成自适应集成权重。"""
    from app.models import ensemble

    metrics: dict[str, dict[str, Any]] = {}
    for model_name in ensemble.COMPONENT_MODELS:
        entry = state.temperatures.get(model_name, {}).get(competition)
        if entry is None:
            continue
        metrics[model_name] = {
            "log_loss_after": entry.log_loss_after,
            "n_samples": entry.n_samples,
        }
    return ensemble.adaptive_weights_from_log_loss(
        metrics,
        fallback=state.ensemble_weights or ensemble.DEFAULT_WEIGHTS,
    )


def get_team_elo(state: ModelState, competition: str, team: str) -> Optional[TeamELO]:
    """查 (competition, team) 当前 ELO;无则 None。"""
    return state.elos.get(competition, {}).get(team)


def _resolve_name(value: str, choices: list[str], *, cutoff: float = 0.68) -> tuple[Optional[str], list[str]]:
    """Resolve a user-entered label against real model-state labels."""
    cleaned = " ".join(value.strip().split())
    by_fold = {choice.casefold(): choice for choice in choices}
    if cleaned.casefold() in by_fold:
        return by_fold[cleaned.casefold()], []

    # A unique containment match handles common suffix omissions such as
    # "Manchester" while avoiding arbitrary selection when ambiguous.
    contained = [
        choice for choice in choices
        if cleaned.casefold() in choice.casefold() or choice.casefold() in cleaned.casefold()
    ]
    if len(contained) == 1:
        return contained[0], contained

    # Keep a wider suggestion set than the automatic-match threshold. Weak
    # candidates are shown to the user but are never silently selected.
    folded_matches = get_close_matches(cleaned.casefold(), list(by_fold), n=5, cutoff=0.15)
    suggestions = [by_fold[item] for item in folded_matches]
    if suggestions:
        best = suggestions[0]
        score = SequenceMatcher(None, cleaned.casefold(), best.casefold()).ratio()
        if score >= cutoff:
            return best, suggestions
    return None, suggestions


def _resolve_competition(state: ModelState, value: str) -> tuple[Optional[str], list[str]]:
    cleaned = " ".join(value.strip().split())
    alias = COMPETITION_ALIASES.get(cleaned.casefold())
    if alias in state.elos:
        return alias, [alias]
    return _resolve_name(cleaned, list(state.elos), cutoff=0.6)


def _resolve_team(state: ModelState, competition: str, value: str) -> tuple[Optional[str], list[str]]:
    from app.utils.team_normalizer import normalize_team_name

    normalized = normalize_team_name(value) or value.strip()
    return _resolve_name(normalized, list(state.elos.get(competition, {})), cutoff=0.64)


def apply_temperature(probs: tuple[float, float, float], T: float) -> tuple[float, float, float]:
    """把 (home, draw, away) 用温度 T 校准后归一化。T>1 降温(更保守)。"""
    import math
    if abs(T - 1.0) < 1e-6:
        return probs
    eps = 1e-12
    raw = [max(eps, min(1 - eps, p)) for p in probs]
    # 温度缩放:log(p_new) = log(p_old) / T
    log_scaled = [math.log(p) / T for p in raw]
    # 归一化
    m = max(log_scaled)
    exps = [math.exp(l - m) for l in log_scaled]
    s = sum(exps)
    return tuple(e / s for e in exps)


# ---------------------------------------------------------------------------
# SQLite 缓存层(给 predict_match 加 LRU + TTL)
# ---------------------------------------------------------------------------
CACHE_TTL_DAYS = 7
CACHE_MAX_ROWS = 10000
PREDICTION_LOGIC_VERSION = "real-data-v2"


def _ensure_cache_table() -> None:
    """建 prediction_cache 表(若不存在)。用 cache_key UNIQUE 防止重复。"""
    from app.db.database import get_engine
    from sqlalchemy import text
    engine = get_engine()
    if engine is None:
        return
    with engine.begin() as conn:
        conn.exec_driver_sql("""
        CREATE TABLE IF NOT EXISTS prediction_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cache_key TEXT NOT NULL UNIQUE,
            home_team TEXT NOT NULL,
            away_team TEXT NOT NULL,
            competition TEXT NOT NULL,
            match_date TEXT NOT NULL,
            model TEXT NOT NULL,
            odds_signature TEXT NOT NULL,
            state_version TEXT NOT NULL DEFAULT '',
            result_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            last_accessed_at TEXT NOT NULL,
            hit_count INTEGER NOT NULL DEFAULT 0
        )
        """)
        # 兼容老 cache 表(若没 state_version 列,加上)
        cols = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(prediction_cache)").fetchall()]
        if "state_version" not in cols:
            conn.exec_driver_sql("ALTER TABLE prediction_cache ADD COLUMN state_version TEXT NOT NULL DEFAULT ''")
        conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_prediction_cache_accessed "
            "ON prediction_cache(last_accessed_at)"
        )


def _current_state_version() -> str:
    """读 model_state.json 里的 generated_at 作为版本号。失败返回 'unknown'。"""
    try:
        if STATE_FILE.exists():
            raw = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            return raw.get("generated_at", "unknown")
    except Exception:  # noqa: BLE001
        pass
    return "unknown"


def _cache_key(home_team: str, away_team: str, competition: str, match_date: str,
               model: str, home_odds: Optional[float], draw_odds: Optional[float],
               away_odds: Optional[float], state_version: Optional[str] = None) -> str:
    """计算 cache key。odds 缺失用 'none',否则用 3 个赔率拼 4 位小数。

    state_version 拼进 key 末段 —— 重新导出 model_state 后旧 cache 自动失效
    (因为查不到对应 version 的 key)。
    """
    if home_odds is None or draw_odds is None or away_odds is None:
        odds_sig = "none"
    else:
        odds_sig = f"{home_odds:.4f}|{draw_odds:.4f}|{away_odds:.4f}"
    sv = state_version or _current_state_version()
    # 用 | 分隔,内部用 "::" 避开球队名 / 联赛名含 | 的边界
    return (
        f"{home_team}::{away_team}::{competition}::{match_date}::{model}::"
        f"{odds_sig}::{sv}::{PREDICTION_LOGIC_VERSION}"
    )


def _cache_get(cache_key: str) -> Optional[dict[str, Any]]:
    """查 cache。命中:更新 last_accessed_at + hit_count,返回 result;否则 None。"""
    from app.db.database import get_engine
    from sqlalchemy import text
    from datetime import datetime, timedelta
    engine = get_engine()
    if engine is None:
        return None
    cutoff = (datetime.utcnow() - timedelta(days=CACHE_TTL_DAYS)).isoformat(timespec="seconds") + "Z"
    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    with engine.begin() as conn:
        row = conn.execute(text("""
            SELECT result_json, (last_accessed_at > :cutoff) AS fresh
            FROM prediction_cache
            WHERE cache_key = :k
        """), {"k": cache_key, "cutoff": cutoff}).fetchone()
        if row is None or not row.fresh:
            return None
        # 命中:更新 last_accessed_at + hit_count
        conn.execute(text("""
            UPDATE prediction_cache
            SET last_accessed_at = :now, hit_count = hit_count + 1
            WHERE cache_key = :k
        """), {"k": cache_key, "now": now})
        return json.loads(row.result_json)


def _cache_put(cache_key: str, home_team: str, away_team: str, competition: str,
               match_date: str, model: str, odds_sig_for_storage: str,
               result: dict[str, Any], state_version: str = "") -> None:
    """写 cache。超过 CACHE_MAX_ROWS 时 LRU 淘汰。"""
    from app.db.database import get_engine
    from sqlalchemy import text
    from datetime import datetime
    engine = get_engine()
    if engine is None:
        return
    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    with engine.begin() as conn:
        # LRU 清理:超过上限时,删最旧的 10% 给新数据腾位
        cnt = conn.execute(text("SELECT COUNT(*) FROM prediction_cache")).scalar() or 0
        if cnt >= CACHE_MAX_ROWS:
            excess = cnt - CACHE_MAX_ROWS + 1
            # 删 excess 个最旧 last_accessed_at 的行
            conn.execute(text("""
                DELETE FROM prediction_cache
                WHERE id IN (
                    SELECT id FROM prediction_cache
                    ORDER BY last_accessed_at ASC
                    LIMIT :n
                )
            """), {"n": excess})
        # UPSERT
        conn.execute(text("""
            INSERT INTO prediction_cache (
                cache_key, home_team, away_team, competition, match_date,
                model, odds_signature, state_version, result_json, created_at,
                last_accessed_at, hit_count
            ) VALUES (
                :k, :ht, :at, :c, :md, :m, :odds, :sv, :rj, :now, :now, 0
            )
            ON CONFLICT(cache_key) DO UPDATE SET
                result_json = excluded.result_json,
                state_version = excluded.state_version,
                last_accessed_at = excluded.last_accessed_at,
                hit_count = hit_count + 1
        """), {
            "k": cache_key, "ht": home_team, "at": away_team, "c": competition,
            "md": match_date, "m": model, "odds": odds_sig_for_storage,
            "sv": state_version,
            "rj": json.dumps(result, ensure_ascii=False), "now": now,
        })


def _cache_stats() -> dict[str, Any]:
    """返回 cache 统计(给 admin/debug 用)。"""
    from app.db.database import get_engine
    from sqlalchemy import text
    engine = get_engine()
    if engine is None:
        return {"enabled": False}
    with engine.connect() as conn:
        total = conn.execute(text("SELECT COUNT(*) FROM prediction_cache")).scalar() or 0
        total_hits = conn.execute(text("SELECT COALESCE(SUM(hit_count), 0) FROM prediction_cache")).scalar() or 0
        # 各个 state_version 的行数(看是不是有"过期未失效"的旧版本残留)
        version_rows = conn.execute(text("""
            SELECT state_version, COUNT(*) AS n FROM prediction_cache
            GROUP BY state_version ORDER BY n DESC
        """)).fetchall()
    return {
        "enabled": True,
        "rows": total,
        "total_hits": total_hits,
        "ttl_days": CACHE_TTL_DAYS,
        "max_rows": CACHE_MAX_ROWS,
        "current_state_version": _current_state_version(),
        "by_state_version": {v or "(empty)": n for v, n in version_rows},
    }


def predict_match(
    home_team: str,
    away_team: str,
    competition: str,
    match_date: Optional[str] = None,
    *,
    home_odds: Optional[float] = None,
    draw_odds: Optional[float] = None,
    away_odds: Optional[float] = None,
    model: str = "adaptive_ensemble",
    use_cache: bool = True,
) -> dict[str, Any]:
    """单场预测:拿 (probs, ev, kelly) 全套,自动应用 state 里的 temperature。

    带可选 SQLite 缓存(use_cache=True):同一 (home, away, comp, date, model, odds_sig)
    在 TTL(默认 7 天)内直接返回缓存结果,不重跑模型。生产 API 性能从 1-2s 降到 <10ms。

    Args:
        home_team / away_team: 球队名(需要与 SQLite matches / state.elos 一致)
        competition: 联赛名(精确匹配,例如 "Premier League")
        match_date: 比赛日期(YYYY-MM-DD),默认今天
        home_odds/draw_odds/away_odds: 可选,提供则算 EV / Kelly
        model: ensemble 模型名,默认 adaptive_ensemble

    Returns:
        dict 含:model, competition, home_team, away_team, match_date,
                home_win_probability, draw_probability, away_win_probability,
                home_elo, away_elo,
                temperature,
                (optional) home_edge, draw_edge, away_edge,
                (optional) home_ev, draw_ev, away_ev,
                (optional) home_kelly_fraction, draw_kelly_fraction, away_kelly_fraction,
                (optional) value_signal
    """
    requested_home = home_team
    requested_away = away_team
    requested_competition = competition
    requested_model = model
    requested_date = match_date
    corrections: list[str] = []

    state = load_model_state()

    resolved_competition, competition_suggestions = _resolve_competition(state, competition)
    if resolved_competition is None:
        return {
            "model": "adaptive_ensemble",
            "competition": competition,
            "home_team": home_team,
            "away_team": away_team,
            "match_date": date.today().isoformat(),
            "error": f"无法匹配赛事 '{competition}'",
            "suggestions": competition_suggestions or list(state.elos)[:5],
        }
    competition = resolved_competition
    if competition.casefold() != requested_competition.strip().casefold():
        corrections.append(f"赛事已从“{requested_competition}”匹配为“{competition}”")

    resolved_home, home_suggestions = _resolve_team(state, competition, home_team)
    resolved_away, away_suggestions = _resolve_team(state, competition, away_team)
    if resolved_home is None or resolved_away is None:
        common_contexts: list[tuple[str, str, str]] = []
        for candidate_competition in state.elos:
            candidate_home, _ = _resolve_team(state, candidate_competition, home_team)
            candidate_away, _ = _resolve_team(state, candidate_competition, away_team)
            if candidate_home and candidate_away:
                common_contexts.append((candidate_competition, candidate_home, candidate_away))
        if len(common_contexts) == 1:
            inferred_competition, resolved_home, resolved_away = common_contexts[0]
            if inferred_competition != competition:
                corrections.append(
                    f"根据双方球队，赛事已从“{competition}”自动调整为“{inferred_competition}”"
                )
                competition = inferred_competition
    if resolved_home is None or resolved_away is None:
        missing = requested_home if resolved_home is None else requested_away
        suggestions = home_suggestions if resolved_home is None else away_suggestions
        return {
            "model": "adaptive_ensemble",
            "competition": competition,
            "home_team": resolved_home or requested_home,
            "away_team": resolved_away or requested_away,
            "match_date": date.today().isoformat(),
            "error": f"无法将球队 '{missing}' 匹配到 {competition} 的真实球队",
            "suggestions": suggestions or list(state.elos.get(competition, {}))[:8],
        }
    home_team, away_team = resolved_home, resolved_away
    if home_team.casefold() != requested_home.strip().casefold():
        corrections.append(f"主队已从“{requested_home}”匹配为“{home_team}”")
    if away_team.casefold() != requested_away.strip().casefold():
        corrections.append(f"客队已从“{requested_away}”匹配为“{away_team}”")

    if model not in SUPPORTED_PREDICTION_MODELS:
        model = "adaptive_ensemble"
        corrections.append(f"模型“{requested_model}”不可用，已采用自适应集成模型")

    if match_date:
        try:
            md = date.fromisoformat(match_date).isoformat()
        except (TypeError, ValueError):
            md = date.today().isoformat()
            corrections.append(f"日期“{requested_date}”无效，已采用今天 {md}")
    else:
        md = date.today().isoformat()

    # 1) 先查 cache
    if use_cache:
        try:
            _ensure_cache_table()
            ck = _cache_key(home_team, away_team, competition, md, model,
                            home_odds, draw_odds, away_odds)
            cached = _cache_get(ck)
            if cached is not None:
                log.debug("predict_match cache HIT: %s vs %s", home_team, away_team)
                cached["__cache_hit__"] = True
                cached["input_corrections"] = corrections
                cached["requested_input"] = {
                    "home_team": requested_home,
                    "away_team": requested_away,
                    "competition": requested_competition,
                    "match_date": requested_date,
                    "model": requested_model,
                }
                return cached
        except Exception as exc:  # noqa: BLE001
            log.warning("cache_get failed (will compute fresh): %s", exc)

    # 查 ELO
    home_elo_e = get_team_elo(state, competition, home_team)
    away_elo_e = get_team_elo(state, competition, away_team)
    home_elo_val = home_elo_e.elo if home_elo_e else 1500.0
    away_elo_val = away_elo_e.elo if away_elo_e else 1500.0
    unknown_teams: list[str] = []
    if home_elo_e is None:
        unknown_teams.append(home_team)
    if away_elo_e is None:
        unknown_teams.append(away_team)

    if unknown_teams:
        return {
            "model": model,
            "competition": competition,
            "home_team": home_team,
            "away_team": away_team,
            "match_date": md,
            "error": (
                f"以下球队未在 {competition} 模型状态中找到: "
                + ", ".join(unknown_teams)
            ),
            "home_elo": home_elo_val,
            "away_elo": away_elo_val,
        }

    # 走 backtest_runner 现场预测(我们的设计就是这样,model state 只是"校准参数缓存")
    # 注意:为了避开 fit_calibrator 等开销,这里走轻量路径
    adaptive_weights = get_adaptive_component_weights(state, competition) if model == "adaptive_ensemble" else None
    probs = _fast_predict(
        home_team=home_team,
        away_team=away_team,
        competition=competition,
        match_date=md,
        model=model,
        adaptive_weights=adaptive_weights,
    )
    if probs is None:
        return {
            "model": model,
            "competition": competition,
            "home_team": home_team,
            "away_team": away_team,
            "match_date": md,
            "error": f"无法预测:球队或联赛未在 SQLite / state.elos 中找到",
            "home_elo": home_elo_val,
            "away_elo": away_elo_val,
        }

    # 应用 state 里的 temperature
    T = get_temperature(state, model, competition)
    cal_probs = apply_temperature(probs, T)

    out: dict[str, Any] = {
        "model": model,
        "competition": competition,
        "home_team": home_team,
        "away_team": away_team,
        "match_date": md,
        "home_elo": home_elo_val,
        "away_elo": away_elo_val,
        "temperature": T,
        "state_version": state.generated_at,
        "home_win_probability": round(cal_probs[0], 4),
        "draw_probability": round(cal_probs[1], 4),
        "away_win_probability": round(cal_probs[2], 4),
        "__cache_hit__": False,
        "input_corrections": corrections,
        "requested_input": {
            "home_team": requested_home,
            "away_team": requested_away,
            "competition": requested_competition,
            "match_date": requested_date,
            "model": requested_model,
        },
    }
    if adaptive_weights is not None:
        out["adaptive_weights"] = {k: round(v, 4) for k, v in adaptive_weights.items()}
    # 如果有赔率,算 EV / Kelly(引用真实的 odds 模块)
    if home_odds and draw_odds and away_odds:
        try:
            from app.odds.ev_calculator import calculate_ev
            from app.odds.kelly import calculate_kelly
            for side, model_p, odds in (
                ("home", cal_probs[0], home_odds),
                ("draw", cal_probs[1], draw_odds),
                ("away", cal_probs[2], away_odds),
            ):
                market_p = 1.0 / odds
                ev_dict = calculate_ev(model_p, odds)
                kelly_dict = calculate_kelly(model_p, odds)
                out[f"{side}_edge"] = round(model_p - market_p, 4)
                out[f"{side}_ev"] = round((ev_dict or {}).get("ev") or 0.0, 4)
                out[f"{side}_kelly_fraction"] = round((kelly_dict or {}).get("kelly_fraction") or 0.0, 4)
            # 简单 value signal 分类
            max_edge = max(out["home_edge"], out["draw_edge"], out["away_edge"])
            if max_edge > 0.10:
                out["value_signal"] = "strong_value"
            elif max_edge > 0.05:
                out["value_signal"] = "value"
            elif max_edge > 0.02:
                out["value_signal"] = "weak_signal"
            else:
                out["value_signal"] = "no_signal"
        except Exception as exc:  # noqa: BLE001
            log.warning("odds computation failed: %s", exc)

    # 写 cache(如果 enable 且没出 error)
    if use_cache and not out.get("error"):
        try:
            _ensure_cache_table()
            sv = _current_state_version()
            ck = _cache_key(home_team, away_team, competition, md, model,
                            home_odds, draw_odds, away_odds, sv)
            odds_sig = ("none" if home_odds is None
                        else f"{home_odds:.4f}|{draw_odds:.4f}|{away_odds:.4f}")
            _cache_put(ck, home_team, away_team, competition, md, model, odds_sig, out, sv)
            out["state_version"] = sv
        except Exception as exc:  # noqa: BLE001
            log.warning("cache_put failed: %s", exc)

    return out


def _fast_predict(
    home_team: str,
    away_team: str,
    competition: str,
    match_date: str,
    model: str,
    adaptive_weights: Optional[dict[str, float]] = None,
) -> Optional[tuple[float, float, float]]:
    """轻量预测:复用 backtest_runner._predict_for_match 的现场计算。

    实现:从 SQLite matches 拉历史(只取 < match_date 的),喂给 _predict_for_match。
    返回 (home_win, draw, away_win) 概率 tuple。
    """
    from app.backtesting.backtest_runner import _predict_for_match
    from app.db.database import get_engine
    from sqlalchemy import text

    engine = get_engine()
    if engine is None:
        return None
    with engine.connect() as conn:
        # 拉该联赛所有 <= match_date 的已结束比赛,作为"历史窗口"
        # 上限 5000 场防 OOM
        # 注意:matches 表无 home_team/away_team 字符串列,需 JOIN teams 表
        rows = conn.execute(text("""
            SELECT m.match_date, m.home_score, m.away_score,
                   th.name AS home_team, ta.name AS away_team,
                   c.name AS competition
            FROM matches m
            JOIN competitions c ON m.competition_id = c.id
            JOIN teams th ON m.home_team_id = th.id
            JOIN teams ta ON m.away_team_id = ta.id
            WHERE c.name = :comp
              AND m.match_date < :md
              AND m.home_score IS NOT NULL
              AND m.away_score IS NOT NULL
            ORDER BY m.match_date
            LIMIT 5000
        """), {"comp": competition, "md": match_date}).fetchall()
    if not rows:
        return None
    history = [dict(row._mapping) for row in rows]
    try:
        probs = _predict_for_match(
            home_team=home_team,
            away_team=away_team,
            history=history,
            model_name=model,
            adaptive_weights=adaptive_weights,
        )
        return (probs["home_win"], probs["draw"], probs["away_win"])
    except Exception as exc:  # noqa: BLE001
        log.exception("predict failed for %s vs %s: %s", home_team, away_team, exc)
        return None


# ---------------------------------------------------------------------------
# 简易 CLI:python -m app.models.state "Arsenal" "Chelsea" "Premier League" 2026-08-15
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    logging.basicConfig(level="INFO", format="%(levelname)s %(name)s: %(message)s")
    if len(sys.argv) < 4:
        print("usage: python -m app.models.state <home> <away> <competition> [match_date] [home_odds draw_odds away_odds]")
        sys.exit(1)
    ht, at, comp = sys.argv[1], sys.argv[2], sys.argv[3]
    md = sys.argv[4] if len(sys.argv) > 4 else None
    odds = None
    if len(sys.argv) >= 8:
        odds = (float(sys.argv[5]), float(sys.argv[6]), float(sys.argv[7]))
    out = predict_match(ht, at, comp, md,
                        home_odds=odds[0] if odds else None,
                        draw_odds=odds[1] if odds else None,
                        away_odds=odds[2] if odds else None)
    print(json.dumps(out, ensure_ascii=False, indent=2))
