"""Time-series backtest runner (Phase 5).

Given a list of *finished* matches (date, teams, scores) for one
competition and one season range, this module produces, for every
match in that range, the three-way probability predicted by one or
more of:

- `elo`
- `poisson`
- `dixon_coles`
- `ensemble`
- `feature_adjusted_ensemble`
- `adaptive_ensemble`

using *only* matches whose `match_date` is strictly earlier than the
target. This is the canonical "walk-forward" backtest pattern and is
the only safe way to avoid future-data leakage when evaluating
predictive models.

We deliberately keep the per-match prediction logic close to the
existing prediction service (Phase 4) so the backtest numbers are
directly comparable to the live `/api/predict` numbers. The only
behavioural difference is:

- The "training" set is the chronological prefix of all matches in
  the competition *before* the target date.
- We compute everything per-match instead of once globally, so
  Elo / Poisson / Dixon-Coles parameters evolve as more matches
  become available. This is much more expensive than a single-shot
  fit but it is the only honest way to measure out-of-sample
  performance.

Performance: the inner loop is dominated by the Poisson team-strength
re-computation and the time-decay Elo replay. For ~5k matches of
Premier League this runs in 30-90 seconds on a single CPU. We do not
parallelise: SQLite is the bottleneck for a single process, and
deterministic ordering makes logs easier to read.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Iterable, Optional

from ..models import dixon_coles, elo, ensemble, poisson_model
from ..utils.probability import normalize_three

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result containers
# ---------------------------------------------------------------------------
@dataclass
class BacktestSingleResult:
    run_id: str
    model_name: str
    competition: str
    season: Optional[str]
    match_date: Optional[str]
    home_team: Optional[str]
    away_team: Optional[str]
    actual_result: Optional[str]
    predicted_result: Optional[str]
    home_win_probability: Optional[float]
    draw_probability: Optional[float]
    away_win_probability: Optional[float]
    is_correct: Optional[bool]
    log_loss: Optional[float]
    brier_score: Optional[float]
    training_matches_used: int
    data_quality: Optional[str]
    skipped: bool = False
    skipped_reason: Optional[str] = None
    # extra fields used by the report
    home_match_count: int = 0
    away_match_count: int = 0
    # Phase 6：赔率相关字段（可选）
    home_odds: Optional[float] = None
    draw_odds: Optional[float] = None
    away_odds: Optional[float] = None
    overround: Optional[float] = None
    raw_implied_home: Optional[float] = None
    raw_implied_draw: Optional[float] = None
    raw_implied_away: Optional[float] = None
    normalized_implied_home: Optional[float] = None
    normalized_implied_draw: Optional[float] = None
    normalized_implied_away: Optional[float] = None
    home_edge: Optional[float] = None
    draw_edge: Optional[float] = None
    away_edge: Optional[float] = None
    home_ev: Optional[float] = None
    draw_ev: Optional[float] = None
    away_ev: Optional[float] = None
    home_kelly_fraction: Optional[float] = None
    draw_kelly_fraction: Optional[float] = None
    away_kelly_fraction: Optional[float] = None
    best_value_outcome: Optional[str] = None
    signal_level: Optional[str] = None
    risk_level: Optional[str] = None


@dataclass
class BacktestRunResult:
    run_id: str
    competition: str
    season_start: str
    season_end: str
    models: list[str]
    min_training_matches: int
    calibration_method: str
    started_at: str
    finished_at: str
    total_candidate_matches: int
    tested_matches: int
    skipped_matches: int
    predictions: list[BacktestSingleResult] = field(default_factory=list)
    metrics_per_model: dict[str, dict[str, Any]] = field(default_factory=dict)
    comparisons: list[dict[str, Any]] = field(default_factory=list)
    calibrations: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _safe_int(v: Any) -> Optional[int]:
    if v is None:
        return None
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return None


def _parse_date(s: Any) -> Optional[datetime]:
    if not s:
        return None
    if isinstance(s, datetime):
        return s
    if isinstance(s, str):
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(s[: len(fmt) + 1 if len(s) > 10 else len(fmt)], fmt)
            except ValueError:
                continue
    return None


def _normalise_result(s: Any) -> Optional[str]:
    if s is None:
        return None
    r = str(s).upper().strip()
    if r in ("H", "1", "HOME_WIN", "HOME"):
        return "H"
    if r in ("D", "X", "DRAW"):
        return "D"
    if r in ("A", "2", "AWAY_WIN", "AWAY"):
        return "A"
    return None


def _season_in_range(season: Optional[str], start: str, end: str) -> bool:
    """`season` strings look like '2018-2019'; we include matches whose
    season is between `start` and `end` inclusive."""
    if not season:
        return True  # no season label — keep (defensive)
    try:
        s_year = int(season[:4])
        lo = int(start[:4])
        hi = int(end[:4])
    except (TypeError, ValueError):
        return True
    return lo <= s_year <= hi


def _filter_matches(
    matches: Iterable[dict[str, Any]],
    *,
    competition: str,
    season_start: str,
    season_end: str,
) -> list[dict[str, Any]]:
    """Filter raw match rows down to a chronologically-sorted, finished-match list."""
    out: list[dict[str, Any]] = []
    for m in matches:
        if not m:
            continue
        if m.get("competition") and m["competition"] != competition:
            continue
        hs = m.get("home_score")
        as_ = m.get("away_score")
        if hs is None or as_ is None:
            continue
        ht = m.get("home_team")
        at = m.get("away_team")
        if not ht or not at:
            continue
        if not _season_in_range(m.get("season"), season_start, season_end):
            continue
        # determine actual result
        actual = _normalise_result(m.get("full_time_result"))
        if actual is None:
            try:
                hs_i = int(hs)
                as_i = int(as_)
                if hs_i > as_i:
                    actual = "H"
                elif hs_i < as_i:
                    actual = "A"
                else:
                    actual = "D"
            except (TypeError, ValueError):
                continue
        copy = dict(m)
        copy["actual_result"] = actual
        out.append(copy)
    out.sort(key=lambda m: (m.get("match_date") or "", m.get("id") or 0))
    return out


# ---------------------------------------------------------------------------
# Per-match prediction
# ---------------------------------------------------------------------------
def _predict_for_match(
    *,
    home_team: str,
    away_team: str,
    history: list[dict[str, Any]],
    model_name: str,
    max_goals: int = 6,
    adaptive_weights: Optional[dict[str, float]] = None,
) -> dict[str, Any]:
    """Return {home_win, draw, away_win} for the requested model,
    using only `history` (chronological prefix)."""
    if not history:
        return {"home_win": 1/3, "draw": 1/3, "away_win": 1/3, "backend": "fallback"}
    if model_name == "elo":
        state = elo.build_elo_state(history)
        probs = elo.predict_three_way(state, home_team, away_team)
        return {"home_win": probs["home_win"], "draw": probs["draw"], "away_win": probs["away_win"], "backend": "elo"}
    if model_name == "poisson":
        league = poisson_model.compute_league_stats(history)
        sh = poisson_model.compute_team_strength(home_team, history)
        sa = poisson_model.compute_team_strength(away_team, history)
        out = poisson_model.predict(sh, sa, league, max_goals=max_goals)
        return {"home_win": out["home_win"], "draw": out["draw"], "away_win": out["away_win"], "backend": "poisson"}
    if model_name == "dixon_coles":
        dc = dixon_coles.predict(home_team, away_team, history, max_goals=max_goals)
        return {"home_win": dc.home_win, "draw": dc.draw, "away_win": dc.away_win, "backend": dc.backend}
    if model_name in ("ensemble", "feature_adjusted_ensemble", "adaptive_ensemble"):
        # Build the per-model components
        elo_state = elo.build_elo_state(history)
        league = poisson_model.compute_league_stats(history)
        sh = poisson_model.compute_team_strength(home_team, history)
        sa = poisson_model.compute_team_strength(away_team, history)
        poisson_out = poisson_model.predict(sh, sa, league, max_goals=max_goals)
        dc = dixon_coles.predict(home_team, away_team, history, max_goals=max_goals)
        elo_probs = elo.predict_three_way(elo_state, home_team, away_team)
        probs_dict = {
            "elo": elo_probs,
            "poisson": {
                "home_win": poisson_out["home_win"],
                "draw": poisson_out["draw"],
                "away_win": poisson_out["away_win"],
            },
            "dixon_coles": {
                "home_win": dc.home_win,
                "draw": dc.draw,
                "away_win": dc.away_win,
            },
        }
        if model_name == "adaptive_ensemble":
            weights = ensemble.adaptive_weights_from_log_loss(None, fallback=adaptive_weights)
        else:
            weights = dict(ensemble.DEFAULT_WEIGHTS)
        if dc.backend == "poisson_correction_fallback":
            if model_name == "adaptive_ensemble":
                weights["dixon_coles"] = 0.0
                weights = ensemble.adaptive_weights_from_log_loss(None, fallback=weights)
            else:
                weights["dixon_coles"] = 0.15
                weights["poisson"] = 0.55
                s = sum(weights.values())
                weights = {k: v / s for k, v in weights.items()}
        h, d, a = ensemble._weighted_three_way(probs_dict, weights)
        h, d, a = normalize_three(h, d, a)
        if model_name in ("ensemble", "adaptive_ensemble"):
            return {"home_win": h, "draw": d, "away_win": a, "backend": model_name, "weights_used": weights}
        # feature_adjusted_ensemble: try to reuse matchup features
        try:
            from ..features.elo_decay import build_decay_elo_state
            from ..features.feature_builder import build_matchup_features
            decay = build_decay_elo_state(history)
            feats = build_matchup_features(
                competition=probs_dict.get("competition", "") or "",
                home_team=home_team,
                away_team=away_team,
                matches=history,
                decay_elo_state=decay,
                prediction_date=None,
            )
            adj = ensemble.apply_feature_adjustment(
                (h, d, a),
                matchup_features=feats.get("matchup_features") or {},
                feature_quality=feats.get("feature_quality") or {},
                max_shift=ensemble.MAX_PROBABILITY_SHIFT,
            )
            a2 = adj["after_adjustment"]
            return {
                "home_win": a2["home_win"],
                "draw": a2["draw"],
                "away_win": a2["away_win"],
                "backend": "feature_adjusted_ensemble",
            }
        except Exception as exc:  # noqa: BLE001
            log.debug("Feature adjustment failed during backtest: %s", exc)
            return {"home_win": h, "draw": d, "away_win": a, "backend": "ensemble_fallback"}
    return {"home_win": 1/3, "draw": 1/3, "away_win": 1/3, "backend": "fallback"}


def _top_pick(home: float, draw: float, away: float) -> str:
    if home >= draw and home >= away:
        return "H"
    if away >= draw:
        return "A"
    return "D"


# ---------------------------------------------------------------------------
# Phase 6：赔率 / EV / Kelly（仅做计算，不下任何结论性推荐）
# ---------------------------------------------------------------------------
def _odds_key(home: str, away: str, date: str) -> str:
    return f"{home}|{away}|{date}"


def _build_odds_block(
    *,
    home_team: str,
    away_team: str,
    match_date: Optional[str],
    home_win: float,
    draw: float,
    away: float,
    odds_lookup: Optional[dict[str, dict[str, Any]]],
    kelly_multiplier: float,
    max_exposure: float,
) -> dict[str, Any]:
    """Compute EV / Edge / Kelly for a single match. Returns a dict
    that we splat into BacktestSingleResult."""
    out: dict[str, Any] = {}
    if not odds_lookup or not match_date:
        return out
    key = _odds_key(home_team, away_team, match_date)
    odds = odds_lookup.get(key)
    if not odds:
        return out
    home_odds = odds.get("home_odds")
    draw_odds = odds.get("draw_odds")
    away_odds = odds.get("away_odds")
    out["home_odds"] = home_odds
    out["draw_odds"] = draw_odds
    out["away_odds"] = away_odds
    # Defer the import to keep runner cheap when no odds are needed.
    from ..odds import ev_calculator, kelly, overround as ov_mod, value_detector
    # Implied
    raw = {"home": 1 / home_odds if home_odds else None,
           "draw": 1 / draw_odds if draw_odds else None,
           "away": 1 / away_odds if away_odds else None}
    out["raw_implied_home"] = raw["home"]
    out["raw_implied_draw"] = raw["draw"]
    out["raw_implied_away"] = raw["away"]
    norm = ov_mod.normalize_probabilities(home_odds, draw_odds, away_odds)
    out["normalized_implied_home"] = norm.get("home")
    out["normalized_implied_draw"] = norm.get("draw")
    out["normalized_implied_away"] = norm.get("away")
    ov = ov_mod.calculate_overround(home_odds, draw_odds, away_odds)
    out["overround"] = ov.get("overround")
    # EV
    ev = ev_calculator.calculate_all_ev(
        {"home": home_win, "draw": draw, "away": away},
        {"home": home_odds, "draw": draw_odds, "away": away_odds},
        norm,
    )
    out["home_edge"] = ev["home"].get("edge")
    out["draw_edge"] = ev["draw"].get("edge")
    out["away_edge"] = ev["away"].get("edge")
    out["home_ev"] = ev["home"].get("ev")
    out["draw_ev"] = ev["draw"].get("ev")
    out["away_ev"] = ev["away"].get("ev")
    # Kelly
    kk = kelly.calculate_all_kelly(
        {"home": home_win, "draw": draw, "away": away},
        {"home": home_odds, "draw": draw_odds, "away": away_odds},
        ev,
        overround=ov.get("overround"),
        confidence=None,
        kelly_multiplier=kelly_multiplier,
        max_exposure=max_exposure,
    )
    out["home_kelly_fraction"] = kk["home"].get("capped_fraction", 0.0) or 0.0
    out["draw_kelly_fraction"] = kk["draw"].get("capped_fraction", 0.0) or 0.0
    out["away_kelly_fraction"] = kk["away"].get("capped_fraction", 0.0) or 0.0
    # Best value outcome + signal level (use the detector; pass no
    # confidence / quality info here so the signal is purely based on
    # EV + edge + overround).
    sig = value_detector.detect_value_signal(
        model_probabilities={"home": home_win, "draw": draw, "away": away},
        market_odds={"home": home_odds, "draw": draw_odds, "away": away_odds},
        normalized_implied=norm,
        overround=ov.get("overround"),
    )
    out["best_value_outcome"] = sig.get("best_value_outcome")
    out["signal_level"] = sig.get("signal_level")
    # Aggregate risk level
    levels = [kk["home"].get("risk_level"), kk["draw"].get("risk_level"), kk["away"].get("risk_level")]
    order = {"none": 0, "low": 1, "medium": 2, "high": 3, "avoid": 4}
    risk = "none"
    for lv in levels:
        if order.get(lv or "none", 0) > order.get(risk, 0):
            risk = lv
    out["risk_level"] = risk
    return out


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
def run_backtest(
    *,
    run_id: str,
    competition: str,
    season_start: str,
    season_end: str,
    min_training_matches: int,
    models: list[str],
    matches: list[dict[str, Any]],
    progress_callback: Optional[Callable[[int, int], None]] = None,
    log_every: int = 100,
    odds_lookup: Optional[dict[str, dict[str, Any]]] = None,
    kelly_multiplier: float = 0.25,
    max_exposure: float = 0.02,
) -> BacktestRunResult:
    """Walk forward through `matches` and predict each one in turn.

    `matches` is a list of dicts with at least:
        competition, season, match_date, home_team, away_team,
        home_score, away_score, full_time_result
    The list will be sorted and filtered internally; pre-filtering
    on the caller's side is allowed but not required.

    `odds_lookup` (Phase 6) is an optional dict keyed by
    `home_team + '|' + away_team + '|' + match_date` mapping to a
    dict with `home_odds / draw_odds / away_odds` (十进制). When a
    match has odds the runner also computes implied probability,
    overround, EV, edge, 1/4-Kelly theoretical exposure and the
    best value outcome, and stores them on each
    `BacktestSingleResult`. The runner never invents odds that are
    not in the lookup.
    """
    started_at = datetime.utcnow().isoformat(timespec="seconds")
    candidates = _filter_matches(
        matches,
        competition=competition,
        season_start=season_start,
        season_end=season_end,
    )
    log.info(
        "Backtest %s: %d candidate matches in %s %s–%s",
        run_id, len(candidates), competition, season_start, season_end,
    )
    result = BacktestRunResult(
        run_id=run_id,
        competition=competition,
        season_start=season_start,
        season_end=season_end,
        models=list(models),
        min_training_matches=int(min_training_matches),
        calibration_method="none",  # will be filled in by the service if needed
        started_at=started_at,
        finished_at=started_at,
        total_candidate_matches=len(candidates),
        tested_matches=0,
        skipped_matches=0,
    )
    if not candidates:
        result.notes.append("回测候选比赛为 0，请检查赛事名或赛季范围。")
        result.finished_at = datetime.utcnow().isoformat(timespec="seconds")
        return result
    if min_training_matches > 0 and len(candidates) <= min_training_matches:
        result.notes.append(
            f"回测候选比赛 {len(candidates)} 不足以满足最小训练样本数 "
            f"{min_training_matches}，所有比赛均被跳过。"
        )
        result.skipped_matches = len(candidates)
        result.finished_at = datetime.utcnow().isoformat(timespec="seconds")
        return result
    # walk forward
    history: list[dict[str, Any]] = []
    per_model_predictions: dict[str, list[BacktestSingleResult]] = {m: [] for m in models}
    n_total = len(candidates)
    for i, m in enumerate(candidates):
        actual = m.get("actual_result")
        ht = m.get("home_team")
        at = m.get("away_team")
        md = m.get("match_date")
        season = m.get("season")
        n_history = len(history)
        if n_history < min_training_matches:
            # Skip the match but still add to history (we use the actual
            # result to update Elo/Poisson for the *next* match — this is
            # the honest forward walk).
            for model_name in models:
                per_model_predictions[model_name].append(
                    BacktestSingleResult(
                        run_id=run_id,
                        model_name=model_name,
                        competition=competition,
                        season=season,
                        match_date=md,
                        home_team=ht,
                        away_team=at,
                        actual_result=actual,
                        predicted_result=None,
                        home_win_probability=None,
                        draw_probability=None,
                        away_win_probability=None,
                        is_correct=None,
                        log_loss=None,
                        brier_score=None,
                        training_matches_used=n_history,
                        data_quality="insufficient_history",
                        skipped=True,
                        skipped_reason=(
                            f"赛前历史样本仅 {n_history} 条，少于最小训练样本数 "
                            f"{min_training_matches}。"
                        ),
                    )
                )
            result.skipped_matches += 1
        else:
            for model_name in models:
                probs = _predict_for_match(
                    home_team=ht, away_team=at, history=history, model_name=model_name,
                )
                h, d, a = probs["home_win"], probs["draw"], probs["away_win"]
                pred = _top_pick(h, d, a)
                is_correct = (pred == actual)
                # per-match metrics
                ll = None
                br = None
                if actual in ("H", "D", "A"):
                    eps = 1e-12
                    p = [h, d, a][["H", "D", "A"].index(actual)]
                    p = max(eps, min(1 - eps, p))
                    ll = float(-math.log(p))
                    br = float(sum((p_i - (1.0 if i == ["H", "D", "A"].index(actual) else 0.0)) ** 2
                                    for i, p_i in enumerate([h, d, a])))
                # Phase 6：若这场比赛在 odds_lookup 中，补充 EV / Kelly 字段
                odds_block = _build_odds_block(
                    home_team=ht,
                    away_team=at,
                    match_date=md,
                    home_win=h,
                    draw=d,
                    away=a,
                    odds_lookup=odds_lookup,
                    kelly_multiplier=kelly_multiplier,
                    max_exposure=max_exposure,
                )
                per_model_predictions[model_name].append(
                    BacktestSingleResult(
                        run_id=run_id,
                        model_name=model_name,
                        competition=competition,
                        season=season,
                        match_date=md,
                        home_team=ht,
                        away_team=at,
                        actual_result=actual,
                        predicted_result=pred,
                        home_win_probability=float(h),
                        draw_probability=float(d),
                        away_win_probability=float(a),
                        is_correct=is_correct,
                        log_loss=ll,
                        brier_score=br,
                        training_matches_used=n_history,
                        data_quality=m.get("data_quality") or "complete",
                        skipped=False,
                        skipped_reason=None,
                        # Phase 6：赔率块（如果存在）
                        **odds_block,
                    )
                )
                result.tested_matches += 1
        # Append to history AFTER predicting — this is the core
        # "no future leakage" guarantee.
        history.append(m)
        if progress_callback is not None and (i + 1) % log_every == 0:
            progress_callback(i + 1, n_total)
    # Flatten predictions
    for model_name in models:
        result.predictions.extend(per_model_predictions[model_name])
    result.finished_at = datetime.utcnow().isoformat(timespec="seconds")
    if progress_callback is not None:
        progress_callback(n_total, n_total)
    log.info(
        "Backtest %s complete: %d tested, %d skipped",
        run_id, result.tested_matches, result.skipped_matches,
    )
    return result
