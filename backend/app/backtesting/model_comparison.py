"""Cross-model comparison helpers for backtest results.

Given the per-model prediction rows (and metrics) of a single
backtest run, this module:

- groups by model
- computes a uniform "comparison" row per model
- marks the "best" model on three criteria (log loss, accuracy, brier)
- produces a friendly Chinese-language note for each row

The output is stored in the `model_comparisons` table and rendered
both in the API and in the Markdown report.
"""
from __future__ import annotations

import logging
from typing import Any, Iterable, Optional

from . import backtest_metrics as bm

log = logging.getLogger(__name__)


def build_comparison(
    *,
    run_id: str,
    metrics_per_model: dict[str, dict[str, Any]],
    note_template: str = (
        "在 {competition} {season_start}–{season_end} 的历史回测中，"
        "{model_cn} 的 Log Loss = {log_loss:.3f}，Accuracy = {accuracy:.1%}，"
        "Brier Score = {brier_score:.3f}。该结论仅反映历史回测表现，"
        "不代表未来比赛一定命中。"
    ),
    competition: Optional[str] = None,
    season_start: Optional[str] = None,
    season_end: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Build the comparison rows for all models in a run.

    `metrics_per_model` is a dict keyed by model name. Each value is
    a flat dict with the same fields as `backtest_metrics.summarise`
    (accuracy, log_loss, brier_score, etc.).
    """
    if not metrics_per_model:
        return []
    # find best
    best_logloss = None
    best_accuracy = None
    best_brier = None
    for name, m in metrics_per_model.items():
        if m.get("tested_matches", 0) <= 0:
            continue
        if m.get("log_loss") is not None:
            if best_logloss is None or m["log_loss"] < metrics_per_model[best_logloss]["log_loss"]:
                best_logloss = name
        if m.get("accuracy") is not None:
            if best_accuracy is None or m["accuracy"] > metrics_per_model[best_accuracy]["accuracy"]:
                best_accuracy = name
        if m.get("brier_score") is not None:
            if best_brier is None or m["brier_score"] < metrics_per_model[best_brier]["brier_score"]:
                best_brier = name
    out: list[dict[str, Any]] = []
    for name, m in metrics_per_model.items():
        note = _format_note(
            note_template,
            model_name=name,
            model_cn=_model_name_cn(name),
            competition=competition or "未知联赛",
            season_start=season_start or "?",
            season_end=season_end or "?",
            accuracy=float(m.get("accuracy") or 0.0),
            log_loss=float(m.get("log_loss") or 0.0),
            brier_score=float(m.get("brier_score") or 0.0),
        )
        out.append({
            "run_id": run_id,
            "model_name": name,
            "tested_matches": int(m.get("tested_matches") or 0),
            "accuracy": m.get("accuracy"),
            "log_loss": m.get("log_loss"),
            "brier_score": m.get("brier_score"),
            "expected_calibration_error": m.get("expected_calibration_error"),
            "home_win_hit_rate": m.get("home_win_hit_rate"),
            "draw_hit_rate": m.get("draw_hit_rate"),
            "away_win_hit_rate": m.get("away_win_hit_rate"),
            "average_confidence": m.get("average_confidence"),
            "overconfidence_gap": m.get("overconfidence_gap"),
            "best_model_by_log_loss": (name == best_logloss),
            "best_model_by_accuracy": (name == best_accuracy),
            "best_model_by_brier": (name == best_brier),
            "note": note,
        })
    return out


def _model_name_cn(name: str) -> str:
    return {
        "elo": "Elo",
        "poisson": "Poisson",
        "dixon_coles": "Dixon-Coles",
        "ensemble": "Ensemble",
        "adaptive_ensemble": "Adaptive Ensemble",
        "feature_adjusted_ensemble": "Legacy FAE",
    }.get(name, name)


def _format_note(template: str, **kwargs: Any) -> str:
    try:
        return template.format(**kwargs)
    except Exception:  # noqa: BLE001
        # Fallback to a safe string if the template is wrong.
        return (
            f"模型 {kwargs.get('model_name', '?')} 的历史回测表现："
            f"Log Loss = {kwargs.get('log_loss', 0):.3f}，"
            f"Accuracy = {kwargs.get('accuracy', 0):.1%}，"
            f"Brier Score = {kwargs.get('brier_score', 0):.3f}。"
            "该结论仅反映历史回测表现，不代表未来比赛一定命中。"
        )


# ---------------------------------------------------------------------------
# Slice by league / season / outcome
# ---------------------------------------------------------------------------
def slice_by_key(
    rows: Iterable[dict[str, Any]],
    key: str,
) -> dict[str, list[dict[str, Any]]]:
    """Group rows by the given key (`season`, `competition`).

    Rows lacking the key are placed under the empty-string bucket.
    """
    out: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        k = str(r.get(key) or "")
        out.setdefault(k, []).append(r)
    return out


def best_models(
    metrics_per_model: dict[str, dict[str, Any]],
    *,
    criterion: str = "log_loss",
) -> Optional[str]:
    if not metrics_per_model:
        return None
    best: Optional[str] = None
    best_v: Optional[float] = None
    for name, m in metrics_per_model.items():
        v = m.get(criterion)
        if v is None:
            continue
        if best is None:
            best, best_v = name, v
            continue
        if criterion in ("accuracy",):
            if v > best_v:
                best, best_v = name, v
        else:
            if v < best_v:
                best, best_v = name, v
    return best
