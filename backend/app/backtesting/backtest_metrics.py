"""Backtest metrics: Accuracy, Log Loss, Brier, ECE/MCE, RPS, bucketing.

All inputs are plain dictionaries; this module has no dependencies on
SQL or FastAPI. It is used both by the time-series runner and the
post-hoc calibration/evaluation code.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

EPS = 1e-12  # 防 0/极端概率造成 log 溢出


def _safe_p(p: Optional[float]) -> Optional[float]:
    """Clip a probability into (0, 1). None passes through."""
    if p is None:
        return None
    if isinstance(p, float) and (math.isnan(p) or math.isinf(p)):
        return None
    return max(EPS, min(1.0 - EPS, float(p)))


def _outcome_to_idx(result: Optional[str]) -> Optional[int]:
    if result is None:
        return None
    r = str(result).upper().strip()
    if r in ("H", "HOME", "HOME_WIN", "1"):
        return 0
    if r in ("D", "DRAW", "X"):
        return 1
    if r in ("A", "AWAY", "AWAY_WIN", "2"):
        return 2
    return None


def _top_pick(probs: dict[str, Optional[float]]) -> Optional[str]:
    h = probs.get("home_win_probability") or 0.0
    d = probs.get("draw_probability") or 0.0
    a = probs.get("away_win_probability") or 0.0
    if h == 0 and d == 0 and a == 0:
        return None
    if h >= d and h >= a:
        return "H"
    if a >= d:
        return "A"
    return "D"


# ---------------------------------------------------------------------------
# Per-match loss helpers
# ---------------------------------------------------------------------------
def per_match_log_loss(home: float, draw: float, away: float, actual: Optional[str]) -> Optional[float]:
    """Standard multi-class log loss for one match.

    Uses epsilon clipping to avoid log(0). Returns None if actual is
    not one of H/D/A (skipped or unknown matches).
    """
    idx = _outcome_to_idx(actual)
    if idx is None:
        return None
    p = [home, draw, away][idx]
    p = _safe_p(p)
    if p is None:
        return None
    return float(-math.log(p))


def per_match_brier(home: float, draw: float, away: float, actual: Optional[str]) -> Optional[float]:
    """Three-class Brier score: sum of squared errors across H/D/A.

    For a one-hot target vector y, Brier = sum((p_i - y_i)^2). Note we
    use 3 classes; for binary H/NOT_H one would normalise, but in
    football we want to keep draw as its own class.
    """
    idx = _outcome_to_idx(actual)
    if idx is None:
        return None
    probs = [home, draw, away]
    total = 0.0
    for i, p in enumerate(probs):
        y = 1.0 if i == idx else 0.0
        total += (p - y) ** 2
    return float(total)


# ---------------------------------------------------------------------------
# Aggregate metrics
# ---------------------------------------------------------------------------
def _filter_tested(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return only rows that have a real actual_result and three probs."""
    out: list[dict[str, Any]] = []
    for r in rows:
        if r.get("skipped"):
            continue
        if r.get("actual_result") is None:
            continue
        if (r.get("home_win_probability") is None
                or r.get("draw_probability") is None
                or r.get("away_win_probability") is None):
            continue
        out.append(r)
    return out


def accuracy(rows: list[dict[str, Any]]) -> Optional[float]:
    tested = _filter_tested(rows)
    if not tested:
        return None
    correct = sum(1 for r in tested if r.get("is_correct"))
    return correct / len(tested)


def log_loss(rows: list[dict[str, Any]]) -> Optional[float]:
    tested = _filter_tested(rows)
    if not tested:
        return None
    losses = [
        per_match_log_loss(
            r["home_win_probability"], r["draw_probability"], r["away_win_probability"],
            r.get("actual_result"),
        )
        for r in tested
    ]
    losses = [x for x in losses if x is not None]
    if not losses:
        return None
    return sum(losses) / len(losses)


def brier_score(rows: list[dict[str, Any]]) -> Optional[float]:
    tested = _filter_tested(rows)
    if not tested:
        return None
    s = [
        per_match_brier(
            r["home_win_probability"], r["draw_probability"], r["away_win_probability"],
            r.get("actual_result"),
        )
        for r in tested
    ]
    s = [x for x in s if x is not None]
    if not s:
        return None
    return sum(s) / len(s)


def ranked_probability_score(rows: list[dict[str, Any]]) -> Optional[float]:
    """RPS for 3 outcomes, mean over matches.

    RPS is the squared error of the cumulative probability vectors.
    For a 3-class problem with outcomes 0/1/2 and prediction probs
    p_0, p_1, p_2 (sorted by outcome), RPS is
        (1/2) * sum_k (cum_pred_k - cum_actual_k)^2
    A constant 1/2 normalises the score into [0, 1] for 3 classes.
    """
    tested = _filter_tested(rows)
    if not tested:
        return None
    total = 0.0
    n = 0
    for r in tested:
        idx = _outcome_to_idx(r.get("actual_result"))
        if idx is None:
            continue
        probs = [r["home_win_probability"], r["draw_probability"], r["away_win_probability"]]
        cum_pred = 0.0
        cum_act = 0.0
        s = 0.0
        for k in range(2):  # only first two cumulants matter for 3 classes
            cum_pred += probs[k]
            cum_act += 1.0 if k == idx else 0.0
            s += (cum_pred - cum_act) ** 2
        total += 0.5 * s
        n += 1
    if n == 0:
        return None
    return total / n


# ---------------------------------------------------------------------------
# Calibration: bucket-based ECE / MCE
# ---------------------------------------------------------------------------
DEFAULT_BUCKETS: list[tuple[float, float]] = [
    (0.30, 0.40),
    (0.40, 0.50),
    (0.50, 0.60),
    (0.60, 0.70),
    (0.70, 0.80),
    (0.80, 0.90),
    (0.90, 1.01),  # 1.0 包含；右侧开
]


def _bucket_for(conf: float, buckets: list[tuple[float, float]]) -> Optional[int]:
    for i, (lo, hi) in enumerate(buckets):
        if lo <= conf < hi:
            return i
    return None


def calibration_buckets(
    rows: list[dict[str, Any]],
    *,
    buckets: Optional[list[tuple[float, float]]] = None,
) -> list[dict[str, Any]]:
    """Per-bucket confidence vs. accuracy.

    For each tested match we take the *maximum* of (H, D, A) as
    confidence, and 1 if the model's top pick matches the actual
    result, else 0 — i.e. we evaluate calibration of the model's
    *predicted* outcome confidence. This is a standard interpretation
    for backtests.
    """
    tested = _filter_tested(rows)
    if not tested:
        return []
    bk = buckets or DEFAULT_BUCKETS
    counts = [0] * len(bk)
    correct = [0] * len(bk)
    confs = [[] for _ in range(len(bk))]
    for r in tested:
        h = r["home_win_probability"]
        d = r["draw_probability"]
        a = r["away_win_probability"]
        conf = max(h, d, a)
        i = _bucket_for(conf, bk)
        if i is None:
            continue
        counts[i] += 1
        confs[i].append(conf)
        if r.get("is_correct"):
            correct[i] += 1
    out: list[dict[str, Any]] = []
    for i, (lo, hi) in enumerate(bk):
        n = counts[i]
        avg_conf = sum(confs[i]) / n if n > 0 else None
        acc = correct[i] / n if n > 0 else None
        gap = (avg_conf - acc) if (avg_conf is not None and acc is not None) else None
        out.append({
            "bucket": f"{lo:.2f}-{hi:.2f}",
            "lower": float(lo),
            "upper": float(hi),
            "match_count": n,
            "average_confidence": avg_conf,
            "actual_accuracy": acc,
            "calibration_gap": gap,
        })
    return out


def expected_calibration_error(rows: list[dict[str, Any]]) -> Optional[float]:
    """Expected Calibration Error (uniform-weight mean of |gap|)."""
    bks = calibration_buckets(rows)
    bks = [b for b in bks if b["match_count"] > 0]
    if not bks:
        return None
    n_total = sum(b["match_count"] for b in bks)
    if n_total == 0:
        return None
    s = 0.0
    for b in bks:
        weight = b["match_count"] / n_total
        s += weight * abs(b["calibration_gap"] or 0.0)
    return float(s)


def maximum_calibration_error(rows: list[dict[str, Any]]) -> Optional[float]:
    bks = calibration_buckets(rows)
    bks = [b for b in bks if b["match_count"] > 0]
    if not bks:
        return None
    return float(max(abs(b["calibration_gap"] or 0.0) for b in bks))


# ---------------------------------------------------------------------------
# Outcome-specific metrics (主胜 / 平局 / 客胜)
# ---------------------------------------------------------------------------
def outcome_breakdown(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute per-outcome hit rates and average probabilities."""
    tested = _filter_tested(rows)
    out: dict[str, Any] = {
        "home_win_count": 0,
        "draw_count": 0,
        "away_win_count": 0,
        "home_win_hit_rate": None,
        "draw_hit_rate": None,
        "away_win_hit_rate": None,
        "home_win_average_probability": None,
        "draw_average_probability": None,
        "away_win_average_probability": None,
    }
    if not tested:
        return out
    h_correct = d_correct = a_correct = 0
    h_probs: list[float] = []
    d_probs: list[float] = []
    a_probs: list[float] = []
    for r in tested:
        idx = _outcome_to_idx(r.get("actual_result"))
        if idx is None:
            continue
        probs = [r["home_win_probability"], r["draw_probability"], r["away_win_probability"]]
        h_probs.append(probs[0])
        d_probs.append(probs[1])
        a_probs.append(probs[2])
        if idx == 0:
            out["home_win_count"] += 1
            if r.get("is_correct"):
                h_correct += 1
        elif idx == 1:
            out["draw_count"] += 1
            if r.get("is_correct"):
                d_correct += 1
        else:
            out["away_win_count"] += 1
            if r.get("is_correct"):
                a_correct += 1
    if out["home_win_count"] > 0:
        out["home_win_hit_rate"] = h_correct / out["home_win_count"]
    if out["draw_count"] > 0:
        out["draw_hit_rate"] = d_correct / out["draw_count"]
    if out["away_win_count"] > 0:
        out["away_win_hit_rate"] = a_correct / out["away_win_count"]
    if h_probs:
        out["home_win_average_probability"] = sum(h_probs) / len(h_probs)
    if d_probs:
        out["draw_average_probability"] = sum(d_probs) / len(d_probs)
    if a_probs:
        out["away_win_average_probability"] = sum(a_probs) / len(a_probs)
    return out


# ---------------------------------------------------------------------------
# Top-level summary
# ---------------------------------------------------------------------------
@dataclass
class MetricSummary:
    total_matches: int
    tested_matches: int
    skipped_matches: int
    correct_predictions: int
    accuracy: Optional[float] = None
    home_win_accuracy: Optional[float] = None
    draw_accuracy: Optional[float] = None
    away_win_accuracy: Optional[float] = None
    log_loss: Optional[float] = None
    brier_score: Optional[float] = None
    ranked_probability_score: Optional[float] = None
    expected_calibration_error: Optional[float] = None
    maximum_calibration_error: Optional[float] = None
    buckets: list[dict[str, Any]] = field(default_factory=list)
    average_confidence: Optional[float] = None
    overconfidence_gap: Optional[float] = None
    outcome_breakdown: dict[str, Any] = field(default_factory=dict)


def summarise(rows: list[dict[str, Any]]) -> MetricSummary:
    tested = _filter_tested(rows)
    skipped = sum(1 for r in rows if r.get("skipped"))
    correct = sum(1 for r in tested if r.get("is_correct"))
    avg_conf: Optional[float] = None
    if tested:
        confs = [
            max(r["home_win_probability"], r["draw_probability"], r["away_win_probability"])
            for r in tested
        ]
        avg_conf = sum(confs) / len(confs)
    bk = calibration_buckets(rows)
    active = [b for b in bk if b["match_count"] > 0]
    over_gap: Optional[float] = None
    if avg_conf is not None and active:
        # weighted by bucket size
        n = sum(b["match_count"] for b in active)
        if n > 0:
            over_gap = sum(
                (b["match_count"] / n) * (b["calibration_gap"] or 0.0) for b in active
            )
    return MetricSummary(
        total_matches=len(rows),
        tested_matches=len(tested),
        skipped_matches=skipped,
        correct_predictions=correct,
        accuracy=accuracy(rows),
        home_win_accuracy=outcome_breakdown(rows)["home_win_hit_rate"],
        draw_accuracy=outcome_breakdown(rows)["draw_hit_rate"],
        away_win_accuracy=outcome_breakdown(rows)["away_win_hit_rate"],
        log_loss=log_loss(rows),
        brier_score=brier_score(rows),
        ranked_probability_score=ranked_probability_score(rows),
        expected_calibration_error=expected_calibration_error(rows),
        maximum_calibration_error=maximum_calibration_error(rows),
        buckets=bk,
        average_confidence=avg_conf,
        overconfidence_gap=over_gap,
        outcome_breakdown=outcome_breakdown(rows),
    )


# ---------------------------------------------------------------------------
# Pretty-printing helpers
# ---------------------------------------------------------------------------
def top_pick(home: float, draw: float, away: float) -> str:
    if home >= draw and home >= away:
        return "H"
    if away >= draw:
        return "A"
    return "D"
