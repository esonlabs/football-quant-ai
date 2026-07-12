"""Backtest service (Phase 5).

Glues together the runner, metrics, calibration, comparison, and
storage modules into a single entry point that the API and CLI use.

The service is *synchronous* by design — for the dataset sizes we
target (Premier League from 2018 to 2024 ≈ 2.5k matches) a single
CPU pass takes 30-90 s. Async/queue support can be added later
without changing the function signatures.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core.config import PROCESSED_DIR
from ..db import repositories as repo
from ..db.database import get_engine
from ..schemas.backtest import (
    SUPPORTED_CALIBRATION_METHODS,
    SUPPORTED_MODELS,
    BacktestRunRequest,
    BacktestRunResponse,
)
from ..backtesting import (
    backtest_metrics as bm,
    backtest_report,
    backtest_runner,
    backtest_storage,
    calibration,
    model_comparison,
)

log = logging.getLogger(__name__)


DISCLAIMER = (
    "历史回测结果不代表未来比赛一定准确。"
    "本结果仅为数据分析参考，不构成投注建议。"
)


class BacktestError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------
def list_competitions(db: Session) -> list[dict[str, Any]]:
    """Return competition summary rows (re-exported for the UI)."""
    return repo.list_competitions(db)


def list_runs(db: Session, *, limit: int = 50) -> list[dict[str, Any]]:
    return backtest_storage.list_runs(db, limit=limit)


def get_run(db: Session, run_id: str) -> Optional[dict[str, Any]]:
    return backtest_storage.get_run(db, run_id)


def get_metrics(db: Session, run_id: str) -> list[dict[str, Any]]:
    return backtest_storage.list_metrics(db, run_id)


def get_comparisons(db: Session, run_id: str) -> list[dict[str, Any]]:
    return backtest_storage.list_comparisons(db, run_id)


def get_calibrations(db: Session, run_id: str) -> list[dict[str, Any]]:
    return backtest_storage.list_calibrations(db, run_id)


def get_predictions(
    db: Session,
    run_id: str,
    *,
    model_name: Optional[str] = None,
    season: Optional[str] = None,
    team: Optional[str] = None,
    only_wrong: bool = False,
    limit: int = 200,
    offset: int = 0,
) -> dict[str, Any]:
    return backtest_storage.list_predictions(
        db,
        run_id,
        model_name=model_name,
        season=season,
        team=team,
        only_wrong=only_wrong,
        limit=limit,
        offset=offset,
    )


def get_report(db: Session, run_id: str) -> Optional[str]:
    """Return the report markdown for a run.

    Tries the persisted path first; if missing, regenerates it from
    stored predictions / metrics so older runs still have a usable
    report. The regeneration path uses the data we already wrote to
    SQLite, so it's deterministic and fast.
    """
    run = backtest_storage.get_run(db, run_id)
    if not run:
        return None
    if run.get("report_path"):
        path = Path(run["report_path"])
        if path.exists():
            try:
                return path.read_text(encoding="utf-8")
            except OSError:
                log.warning("Cannot read report at %s, regenerating", path)
    # Regenerate from storage
    metrics = backtest_storage.list_metrics(db, run_id)
    predictions_raw = backtest_storage.list_predictions(
        db, run_id, limit=1_000_000, offset=0,
    )["items"]
    calibrations = backtest_storage.list_calibrations(db, run_id)
    if not predictions_raw:
        return _empty_report(run)
    # Group predictions by model
    by_model: dict[str, list[dict[str, Any]]] = {}
    for p in predictions_raw:
        by_model.setdefault(p["model_name"], []).append(p)
    metrics_per_model: dict[str, dict[str, Any]] = {
        m["model_name"]: {
            "tested_matches": m.get("tested_matches", 0),
            "accuracy": m.get("accuracy"),
            "log_loss": m.get("log_loss"),
            "brier_score": m.get("brier_score"),
            "expected_calibration_error": m.get("expected_calibration_error"),
            "home_win_hit_rate": m.get("home_win_hit_rate"),
            "draw_hit_rate": m.get("draw_hit_rate"),
            "away_win_hit_rate": m.get("away_win_hit_rate"),
            "home_win_count": m.get("home_win_count", 0),
            "draw_count": m.get("draw_count", 0),
            "away_win_count": m.get("away_win_count", 0),
            "home_win_average_probability": m.get("home_win_average_probability"),
            "draw_average_probability": m.get("draw_average_probability"),
            "away_win_average_probability": m.get("away_win_average_probability"),
            "average_confidence": m.get("average_confidence"),
            "overconfidence_gap": m.get("overconfidence_gap"),
            "buckets": _buckets_for_model(by_model.get(m["model_name"], [])),
        }
        for m in metrics
    }
    # If buckets were not stored, fall back to on-the-fly computation
    for name, vals in by_model.items():
        if name in metrics_per_model and not metrics_per_model[name].get("buckets"):
            metrics_per_model[name]["buckets"] = bm.calibration_buckets(vals)
    comparisons = model_comparison.build_comparison(
        run_id=run_id,
        metrics_per_model=metrics_per_model,
        competition=run.get("competition"),
        season_start=run.get("season_start"),
        season_end=run.get("season_end"),
    )
    result = backtest_runner.BacktestRunResult(
        run_id=run_id,
        competition=run["competition"],
        season_start=run["season_start"],
        season_end=run["season_end"],
        models=run.get("models") or [],
        min_training_matches=run.get("min_training_matches", 0),
        calibration_method=run.get("calibration_method", "none"),
        started_at=run.get("started_at") or "",
        finished_at=run.get("finished_at") or "",
        total_candidate_matches=run.get("total_candidate_matches", 0),
        tested_matches=run.get("tested_matches", 0),
        skipped_matches=run.get("skipped_matches", 0),
        metrics_per_model=metrics_per_model,
        comparisons=comparisons,
        calibrations=calibrations,
    )
    return backtest_report.render_report(result)


def run_backtest(
    db: Session,
    req: BacktestRunRequest,
    *,
    progress_callback=None,
) -> BacktestRunResponse:
    """Run a full backtest synchronously and persist results to SQLite.

    This is the single entry point used by both the API and the CLI.
    """
    _validate_request(db, req)
    # Ensure tables exist
    backtest_storage.ensure_tables(get_engine())
    # Load matches from the DB. We pull all matches for the
    # competition and let the runner filter by season.
    matches = repo.league_recent_matches(db, req.competition, limit=200000)
    if not matches:
        raise BacktestError(
            f"数据库中未找到赛事 '{req.competition}' 的比赛数据，无法回测。",
            status_code=404,
        )
    # Need richer match info (season, full_time_result) for the
    # runner. Pull from list_matches.
    match_meta = repo.list_matches(db, competition=req.competition, limit=200000, offset=0)
    season_lookup: dict[tuple[str, str, str], dict[str, Any]] = {}
    for it in match_meta["items"]:
        key = (str(it.get("home_team") or ""), str(it.get("away_team") or ""), str(it.get("match_date") or ""))
        season_lookup[key] = it
    # merge season into the runner's input list
    merged: list[dict[str, Any]] = []
    for m in matches:
        key = (str(m.get("home_team") or ""), str(m.get("away_team") or ""), str(m.get("match_date") or ""))
        meta = season_lookup.get(key, {})
        merged.append({
            **m,
            "season": meta.get("season"),
            "full_time_result": meta.get("full_time_result"),
            "id": meta.get("id"),
            "data_quality": meta.get("data_quality"),
        })
    run_id = backtest_storage.generate_run_id()
    started_at = datetime.utcnow().isoformat(timespec="seconds")
    backtest_storage.insert_run(
        db,
        run_id=run_id,
        competition=req.competition,
        season_start=req.season_start,
        season_end=req.season_end,
        models=req.normalized_models(),
        min_training_matches=req.min_training_matches,
        calibration_method=req.calibration_method,
        started_at=started_at,
        notes=req.notes,
    )
    # Run the time-series backtest
    # Phase 6：从 matches 里抽取真实赔率作为 odds_lookup
    odds_lookup = _build_odds_lookup_from_matches(merged)
    result = backtest_runner.run_backtest(
        run_id=run_id,
        competition=req.competition,
        season_start=req.season_start,
        season_end=req.season_end,
        min_training_matches=req.min_training_matches,
        models=req.normalized_models(),
        matches=merged,
        progress_callback=progress_callback,
        odds_lookup=odds_lookup,
    )
    result.calibration_method = req.calibration_method
    # Persist predictions
    rows = [_prediction_to_storage_row(p) for p in result.predictions]
    backtest_storage.insert_predictions(db, rows)
    # Compute per-model metrics
    metrics_per_model = _build_metrics_per_model(result)
    result.metrics_per_model = metrics_per_model
    metric_rows = []
    for name, m in metrics_per_model.items():
        metric_rows.append({
            "run_id": run_id,
            "model_name": name,
            "total_matches": result.total_candidate_matches,
            "tested_matches": m.get("tested_matches", 0),
            "skipped_matches": result.skipped_matches // max(len(result.models), 1),
            "accuracy": m.get("accuracy"),
            "home_win_accuracy": m.get("home_win_hit_rate"),
            "draw_accuracy": m.get("draw_hit_rate"),
            "away_win_accuracy": m.get("away_win_hit_rate"),
            "log_loss": m.get("log_loss"),
            "brier_score": m.get("brier_score"),
            "ranked_probability_score": m.get("ranked_probability_score"),
            "expected_calibration_error": m.get("expected_calibration_error"),
            "maximum_calibration_error": m.get("maximum_calibration_error"),
            "home_win_count": m.get("home_win_count", 0),
            "draw_count": m.get("draw_count", 0),
            "away_win_count": m.get("away_win_count", 0),
            "home_win_hit_rate": m.get("home_win_hit_rate"),
            "draw_hit_rate": m.get("draw_hit_rate"),
            "away_win_hit_rate": m.get("away_win_hit_rate"),
            "home_win_average_probability": m.get("home_win_average_probability"),
            "draw_average_probability": m.get("draw_average_probability"),
            "away_win_average_probability": m.get("away_win_average_probability"),
            "average_confidence": m.get("average_confidence"),
            "overconfidence_gap": m.get("overconfidence_gap"),
        })
    backtest_storage.insert_metrics(db, metric_rows)
    # Optional calibration
    calibrations_out: list[dict[str, Any]] = []
    if req.calibration_method in ("temperature_scaling", "platt_scaling", "isotonic_regression"):
        for model_name in req.normalized_models():
            model_rows = [p for p in result.predictions if p.model_name == model_name]
            dict_rows = [_prediction_to_dict(p) for p in model_rows if not p.skipped]
            dict_rows.sort(key=lambda r: r.get("match_date") or "")
            if not dict_rows:
                continue
            cal = calibration.fit_calibrator(dict_rows, req.calibration_method,
                                              train_fraction=req.calibration_train_fraction)
            cal = calibration.evaluate_calibration(dict_rows, cal)
            cal_dict = {
                "run_id": run_id,
                "model_name": model_name,
                "calibration_method": req.calibration_method,
                "enabled": cal.enabled,
                "note": cal.note,
                "before": cal.before,
                "after": cal.after,
                "buckets": {
                    "before": cal.buckets_before,
                    "after": cal.buckets_after,
                },
            }
            backtest_storage.insert_calibration(db, cal_dict)
            calibrations_out.append(cal_dict)
    result.calibrations = calibrations_out
    # Model comparison
    comparisons = model_comparison.build_comparison(
        run_id=run_id,
        metrics_per_model=metrics_per_model,
        competition=req.competition,
        season_start=req.season_start,
        season_end=req.season_end,
    )
    result.comparisons = comparisons
    comparison_rows = [
        {**c, "run_id": run_id}
        for c in comparisons
    ]
    backtest_storage.insert_comparisons(db, comparison_rows)
    # Find best models
    best_logloss = next((c["model_name"] for c in comparisons if c.get("best_model_by_log_loss")), None)
    best_acc = next((c["model_name"] for c in comparisons if c.get("best_model_by_accuracy")), None)
    best_brier = next((c["model_name"] for c in comparisons if c.get("best_model_by_brier")), None)
    # Render report
    report_path = backtest_report.write_report(result)
    # Update run
    backtest_storage.finalize_run(
        db,
        run_id=run_id,
        status="completed",
        finished_at=datetime.utcnow().isoformat(timespec="seconds"),
        total_candidate_matches=result.total_candidate_matches,
        tested_matches=result.tested_matches,
        skipped_matches=result.skipped_matches,
        best_model_by_log_loss=best_logloss,
        best_model_by_accuracy=best_acc,
        best_model_by_brier=best_brier,
        report_path=str(report_path),
    )
    return BacktestRunResponse(
        run_id=run_id,
        status="completed",
        total_candidate_matches=result.total_candidate_matches,
        tested_matches=result.tested_matches,
        skipped_matches=result.skipped_matches,
        best_model_by_log_loss=best_logloss,
        best_model_by_accuracy=best_acc,
        best_model_by_brier=best_brier,
        report_path=str(report_path),
        disclaimer=DISCLAIMER,
        note=None,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _validate_request(db: Session, req: BacktestRunRequest) -> None:
    if not req.competition:
        raise BacktestError("competition 不能为空", status_code=400)
    if not req.season_start or not req.season_end:
        raise BacktestError("season_start 和 season_end 不能为空", status_code=400)
    if int(req.season_start[:4]) > int(req.season_end[:4]):
        raise BacktestError("season_start 必须早于 season_end", status_code=400)
    if repo.competition_id_by_name(db, req.competition) is None:
        raise BacktestError(
            f"未找到赛事 '{req.competition}'，请先通过 /api/competitions 确认赛事名称",
            status_code=404,
        )
    if not req.models:
        raise BacktestError("models 列表不能为空", status_code=400)
    bad = [m for m in req.models if m not in SUPPORTED_MODELS]
    if bad:
        raise BacktestError(
            f"不支持的模型: {', '.join(bad)}。可选: {', '.join(SUPPORTED_MODELS)}",
            status_code=400,
        )
    if req.calibration_method not in SUPPORTED_CALIBRATION_METHODS:
        raise BacktestError(
            f"不支持的校准方法: '{req.calibration_method}'。"
            f"可选: {', '.join(SUPPORTED_CALIBRATION_METHODS)}",
            status_code=400,
        )
    if req.min_training_matches < 10:
        raise BacktestError("min_training_matches 至少为 10", status_code=400)


def _prediction_to_storage_row(p: backtest_runner.BacktestSingleResult) -> dict[str, Any]:
    return {
        "run_id": p.run_id,
        "model_name": p.model_name,
        "competition": p.competition,
        "season": p.season,
        "match_date": p.match_date,
        "home_team": p.home_team,
        "away_team": p.away_team,
        "actual_result": p.actual_result,
        "predicted_result": p.predicted_result,
        "home_win_probability": p.home_win_probability,
        "draw_probability": p.draw_probability,
        "away_win_probability": p.away_win_probability,
        "is_correct": p.is_correct,
        "log_loss": p.log_loss,
        "brier_score": p.brier_score,
        "training_matches_used": p.training_matches_used,
        "data_quality": p.data_quality,
        "skipped": p.skipped,
        "skipped_reason": p.skipped_reason,
        # Phase 6
        "home_odds": p.home_odds,
        "draw_odds": p.draw_odds,
        "away_odds": p.away_odds,
        "overround": p.overround,
        "raw_implied_home": p.raw_implied_home,
        "raw_implied_draw": p.raw_implied_draw,
        "raw_implied_away": p.raw_implied_away,
        "normalized_implied_home": p.normalized_implied_home,
        "normalized_implied_draw": p.normalized_implied_draw,
        "normalized_implied_away": p.normalized_implied_away,
        "home_edge": p.home_edge,
        "draw_edge": p.draw_edge,
        "away_edge": p.away_edge,
        "home_ev": p.home_ev,
        "draw_ev": p.draw_ev,
        "away_ev": p.away_ev,
        "home_kelly_fraction": p.home_kelly_fraction,
        "draw_kelly_fraction": p.draw_kelly_fraction,
        "away_kelly_fraction": p.away_kelly_fraction,
        "best_value_outcome": p.best_value_outcome,
        "signal_level": p.signal_level,
        "risk_level": p.risk_level,
    }


def _build_odds_lookup_from_matches(matches: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Build an `odds_lookup` dict from the merged match list.

    Key format mirrors `backtest_runner._odds_key`. We only copy
    real numeric odds; missing fields stay None. We do **not**
    invent odds for any match.
    """
    out: dict[str, dict[str, Any]] = {}
    for m in matches:
        ht = m.get("home_team")
        at = m.get("away_team")
        md = m.get("match_date")
        if not ht or not at or not md:
            continue
        h = m.get("home_odds")
        d = m.get("draw_odds")
        a = m.get("away_odds")
        if h is None or d is None or a is None:
            continue
        try:
            h_f = float(h)
            d_f = float(d)
            a_f = float(a)
        except (TypeError, ValueError):
            continue
        if h_f < 1.01 or d_f < 1.01 or a_f < 1.01:
            continue
        key = f"{ht}|{at}|{md}"
        out[key] = {
            "home_odds": h_f,
            "draw_odds": d_f,
            "away_odds": a_f,
        }
    return out


def _prediction_to_dict(p: backtest_runner.BacktestSingleResult) -> dict[str, Any]:
    return {
        "run_id": p.run_id,
        "model_name": p.model_name,
        "competition": p.competition,
        "season": p.season,
        "match_date": p.match_date,
        "home_team": p.home_team,
        "away_team": p.away_team,
        "actual_result": p.actual_result,
        "predicted_result": p.predicted_result,
        "home_win_probability": p.home_win_probability,
        "draw_probability": p.draw_probability,
        "away_win_probability": p.away_win_probability,
        "is_correct": p.is_correct,
        "log_loss": p.log_loss,
        "brier_score": p.brier_score,
        "training_matches_used": p.training_matches_used,
        "data_quality": p.data_quality,
        "skipped": p.skipped,
        "skipped_reason": p.skipped_reason,
    }


def _build_metrics_per_model(result: backtest_runner.BacktestRunResult) -> dict[str, dict[str, Any]]:
    by_model: dict[str, list[dict[str, Any]]] = {}
    for p in result.predictions:
        by_model.setdefault(p.model_name, []).append(_prediction_to_dict(p))
    metrics: dict[str, dict[str, Any]] = {}
    for name, rows in by_model.items():
        s = bm.summarise(rows)
        d = {
            "tested_matches": s.tested_matches,
            "skipped_matches": s.skipped_matches,
            "accuracy": s.accuracy,
            "log_loss": s.log_loss,
            "brier_score": s.brier_score,
            "ranked_probability_score": s.ranked_probability_score,
            "expected_calibration_error": s.expected_calibration_error,
            "maximum_calibration_error": s.maximum_calibration_error,
            "home_win_hit_rate": s.home_win_accuracy,
            "draw_hit_rate": s.draw_accuracy,
            "away_win_hit_rate": s.away_win_accuracy,
            "home_win_count": s.outcome_breakdown.get("home_win_count", 0),
            "draw_count": s.outcome_breakdown.get("draw_count", 0),
            "away_win_count": s.outcome_breakdown.get("away_win_count", 0),
            "home_win_average_probability": s.outcome_breakdown.get("home_win_average_probability"),
            "draw_average_probability": s.outcome_breakdown.get("draw_average_probability"),
            "away_win_average_probability": s.outcome_breakdown.get("away_win_average_probability"),
            "average_confidence": s.average_confidence,
            "overconfidence_gap": s.overconfidence_gap,
            "buckets": s.buckets,
        }
        metrics[name] = d
    return metrics


def _buckets_for_model(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return bm.calibration_buckets(rows)


def _empty_report(run: dict[str, Any]) -> str:
    return (
        "# Football Quant AI 回测报告\n\n"
        f"## 1. 回测范围\n\n"
        f"- 联赛：{run.get('competition')}\n"
        f"- 赛季范围：{run.get('season_start')} – {run.get('season_end')}\n"
        f"- 测试比赛：{run.get('tested_matches', 0)}\n"
        f"- 跳过比赛：{run.get('skipped_matches', 0)}\n"
        f"- 状态：{run.get('status')}\n\n"
        f"## 7. 风险与限制\n\n"
        "- 本次回测没有可用数据，请检查赛事名或赛季范围。\n"
        "- 历史回测结果不代表未来比赛一定准确；本系统只做数据分析参考，**不构成投注建议**。\n"
    )
