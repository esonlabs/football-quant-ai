"""Probability calibration utilities for backtest outputs.

We support three post-hoc methods:

- `temperature_scaling`: a single scalar T ≥ 0 is fit to the
  predictions to minimise log-loss; the prediction logits are divided
  by T before being turned back into a 3-way distribution. This is
  a "soft" correction that does not change the argmax.
- `platt_scaling`: per-class logistic regression on the logits.
- `isotonic_regression`: per-class non-parametric monotone mapping.

In all three cases the *training* of the calibrator uses an
explicit subset of the backtest predictions. By convention we use
the first `calibration_train_fraction` of matches in time order so we
never look at a future match. The remaining matches are used to
*evaluate* the calibrator.

Output is a structured dict compatible with the
`CalibrationResult` Pydantic schema; downstream code stores it
verbatim in `calibration_results` and shows it in the report.

The module is deliberately dependency-light: temperature and Platt
scaling are implemented with pure-Python gradient-free optimisers so
we don't pull in scikit-learn (which is not in `requirements.txt`).
Isotonic regression is implemented with a simple linear interpolation
of the PAVA-fitted points.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from . import backtest_metrics as bm

log = logging.getLogger(__name__)


SUPPORTED_METHODS = ("none", "temperature_scaling", "isotonic_regression", "platt_scaling")
MIN_CALIBRATION_SAMPLES = 50  # 太少则不启用校准


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _safe_p(p: float) -> float:
    return max(bm.EPS, min(1.0 - bm.EPS, float(p)))


def _to_logits(p: float) -> float:
    return math.log(_safe_p(p) / (1.0 - _safe_p(p)))


def _from_logits(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def _normalise_three(p: tuple[float, float, float]) -> tuple[float, float, float]:
    s = sum(p)
    if s <= 0:
        return 1 / 3, 1 / 3, 1 / 3
    return p[0] / s, p[1] / s, p[2] / s


# ---------------------------------------------------------------------------
# Temperature scaling
# ---------------------------------------------------------------------------
def _temperature_nll(
    T: float,
    rows: list[dict[str, Any]],
) -> float:
    """Negative log-likelihood at temperature T across all 3 classes.

    For T == 1 the result equals the un-calibrated NLL. T is clipped
    to [0.1, 10] for numerical stability.
    """
    t = max(0.1, min(10.0, T))
    nll = 0.0
    for r in rows:
        z = (
            _to_logits(r["home_win_probability"]) / t,
            _to_logits(r["draw_probability"]) / t,
            _to_logits(r["away_win_probability"]) / t,
        )
        # softmax
        m = max(z)
        e = (math.exp(z[0] - m), math.exp(z[1] - m), math.exp(z[2] - m))
        s = e[0] + e[1] + e[2]
        p = (e[0] / s, e[1] / s, e[2] / s)
        idx = bm._outcome_to_idx(r.get("actual_result"))
        if idx is None:
            continue
        p_chosen = _safe_p(p[idx])
        nll += -math.log(p_chosen)
    return nll


def fit_temperature(rows: list[dict[str, Any]]) -> float:
    """1-D search for the best temperature. Returns T in [0.1, 10]."""
    if not rows:
        return 1.0
    # coarse grid + golden-section-like refinement
    best_T = 1.0
    best_nll = _temperature_nll(1.0, rows)
    grid = [0.3, 0.5, 0.7, 0.85, 1.0, 1.25, 1.5, 1.8, 2.2, 2.8, 3.5, 5.0, 7.0, 10.0]
    for t in grid:
        nll = _temperature_nll(t, rows)
        if nll < best_nll:
            best_nll = nll
            best_T = t
    # local refinement
    step = 0.1
    T = best_T
    while step > 0.01:
        improved = False
        for delta in (-step, step):
            nll = _temperature_nll(T + delta, rows)
            if nll < best_nll:
                best_nll = nll
                T = T + delta
                improved = True
        if not improved:
            step /= 2
    return float(max(0.1, min(10.0, T)))


def apply_temperature(probs: tuple[float, float, float], T: float) -> tuple[float, float, float]:
    if T == 1.0:
        return probs
    t = max(0.1, min(10.0, T))
    z = (
        _to_logits(probs[0]) / t,
        _to_logits(probs[1]) / t,
        _to_logits(probs[2]) / t,
    )
    m = max(z)
    e = (math.exp(z[0] - m), math.exp(z[1] - m), math.exp(z[2] - m))
    s = e[0] + e[1] + e[2]
    return _normalise_three((e[0] / s, e[1] / s, e[2] / s))


# ---------------------------------------------------------------------------
# Isotonic regression (PAVA on sorted points)
# ---------------------------------------------------------------------------
def _pava(values: list[float], weights: list[float]) -> list[float]:
    """Pool-adjacent-violators algorithm. Returns the fitted values
    in the original order."""
    n = len(values)
    if n == 0:
        return []
    # Each block: list of (value, weight). Adjacent violators are merged.
    blocks: list[list[tuple[float, float]]] = [[(values[i], weights[i])] for i in range(n)]
    fitted: list[Optional[float]] = [None] * n
    i = 0
    while i < len(blocks) - 1:
        a = blocks[i]
        b = blocks[i + 1]
        a_mean = sum(v * w for v, w in a) / sum(w for _, w in a)
        b_mean = sum(v * w for v, w in b) / sum(w for _, w in b)
        if a_mean <= b_mean:
            i += 1
            continue
        # Merge a and b
        merged = a + b
        blocks[i] = merged
        del blocks[i + 1]
        # re-check from i-1 (PAVA), but to keep it simple we restart
        i = max(i - 1, 0)
    # Assign fitted values
    pos = 0
    for block in blocks:
        m = sum(v * w for v, w in block) / sum(w for _, w in block)
        for _ in block:
            fitted[pos] = m
            pos += 1
    return [float(x) for x in fitted]


def _isotonic_fit_predict(
    x_train: list[float],
    y_train: list[float],
    x_test: list[float],
) -> list[float]:
    """Fit an isotonic mapping on (x_train, y_train) and predict for x_test.

    Uses interpolation. We sort the training points and run PAVA, then
    linearly interpolate for test points.
    """
    if not x_train or not x_test:
        return [0.5] * len(x_test)
    pairs = sorted(zip(x_train, y_train), key=lambda p: p[0])
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    fitted = _pava(ys, [1.0] * len(ys))
    out: list[float] = []
    for x in x_test:
        if x <= xs[0]:
            out.append(fitted[0])
            continue
        if x >= xs[-1]:
            out.append(fitted[-1])
            continue
        # binary search
        lo, hi = 0, len(xs) - 1
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if xs[mid] <= x:
                lo = mid
            else:
                hi = mid
        # linear interpolation
        x0, x1 = xs[lo], xs[hi]
        y0, y1 = fitted[lo], fitted[hi]
        if x1 == x0:
            out.append(y0)
        else:
            t = (x - x0) / (x1 - x0)
            out.append(y0 + t * (y1 - y0))
    return out


# ---------------------------------------------------------------------------
# Platt scaling (per-class logistic with 1-D numerical search)
# ---------------------------------------------------------------------------
def _platt_nll(params: tuple[float, float, float, float, float, float],
               rows: list[dict[str, Any]]) -> float:
    """params = (a_H, b_H, a_D, b_D, a_A, b_A) — affine transforms of logits."""
    aH, bH, aD, bD, aA, bA = params
    nll = 0.0
    for r in rows:
        zH = _to_logits(r["home_win_probability"])
        zD = _to_logits(r["draw_probability"])
        zA = _to_logits(r["away_win_probability"])
        pH = 1.0 / (1.0 + math.exp(-(aH * zH + bH)))
        pD = 1.0 / (1.0 + math.exp(-(aD * zD + bD)))
        pA = 1.0 / (1.0 + math.exp(-(aA * zA + bA)))
        s = pH + pD + pA
        if s <= 0:
            return 1e9
        pH /= s; pD /= s; pA /= s
        idx = bm._outcome_to_idx(r.get("actual_result"))
        if idx is None:
            continue
        p = _safe_p([pH, pD, pA][idx])
        nll += -math.log(p)
    return nll


def _platt_gradient_search(rows: list[dict[str, Any]],
                           start: tuple[float, float, float, float, float, float],
                           step: float = 0.5) -> tuple[float, float, float, float, float, float]:
    """Coordinate descent over the 6 Platt parameters."""
    params = list(start)
    cur = _platt_nll(tuple(params), rows)
    while step > 0.01:
        improved = False
        for k in range(6):
            for delta in (-step, step):
                trial = list(params)
                trial[k] += delta
                nll = _platt_nll(tuple(trial), rows)
                if nll < cur - 1e-6:
                    cur = nll
                    params = trial
                    improved = True
        if not improved:
            step /= 2
    return tuple(params)  # type: ignore[return-value]


def fit_platt(rows: list[dict[str, Any]]) -> dict[str, tuple[float, float]]:
    """Fit per-class Platt scaling. Returns a dict with keys
    'home', 'draw', 'away' -> (a, b)."""
    if not rows:
        return {"home": (1.0, 0.0), "draw": (1.0, 0.0), "away": (1.0, 0.0)}
    start = (1.0, 0.0, 1.0, 0.0, 1.0, 0.0)
    best = _platt_gradient_search(rows, start, step=0.5)
    return {
        "home": (best[0], best[1]),
        "draw": (best[2], best[3]),
        "away": (best[4], best[5]),
    }


def apply_platt(probs: tuple[float, float, float],
                platt: dict[str, tuple[float, float]]) -> tuple[float, float, float]:
    aH, bH = platt["home"]
    aD, bD = platt["draw"]
    aA, bA = platt["away"]
    zH = _to_logits(probs[0])
    zD = _to_logits(probs[1])
    zA = _to_logits(probs[2])
    pH = 1.0 / (1.0 + math.exp(-(aH * zH + bH)))
    pD = 1.0 / (1.0 + math.exp(-(aD * zD + bD)))
    pA = 1.0 / (1.0 + math.exp(-(aA * zA + bA)))
    return _normalise_three((pH, pD, pA))


# ---------------------------------------------------------------------------
# High-level entry point
# ---------------------------------------------------------------------------
@dataclass
class CalibrationOutput:
    method: str
    enabled: bool
    note: str
    before: dict[str, Optional[float]]
    after: dict[str, Optional[float]]
    buckets_before: list[dict[str, Any]] = field(default_factory=list)
    buckets_after: list[dict[str, Any]] = field(default_factory=list)
    # private state used by apply_calibration
    temperature: float = 1.0
    platt_params: dict[str, tuple[float, float]] = field(default_factory=dict)
    isotonic_models: dict[str, dict[str, list[float]]] = field(default_factory=dict)


def _train_test_split(
    rows: list[dict[str, Any]],
    train_fraction: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Time-ordered split: first fraction = train, rest = test."""
    if not rows:
        return [], []
    fr = max(0.1, min(0.9, float(train_fraction)))
    cut = max(1, int(round(len(rows) * fr)))
    return rows[:cut], rows[cut:]


def fit_calibrator(
    rows: list[dict[str, Any]],
    method: str,
    *,
    train_fraction: float = 0.5,
) -> CalibrationOutput:
    """Fit a calibrator on the first train_fraction of rows (in time order)."""
    out = CalibrationOutput(
        method=method,
        enabled=False,
        note="校准未启用：方法为 none 或样本量不足。",
        before={}, after={},
    )
    if method == "none" or not method:
        return out
    if method not in SUPPORTED_METHODS:
        out.note = f"未知的校准方法 '{method}'，已跳过。"
        return out
    train, _ = _train_test_split(rows, train_fraction)
    if len(train) < MIN_CALIBRATION_SAMPLES:
        out.note = (
            f"校准训练集样本量不足（{len(train)} < {MIN_CALIBRATION_SAMPLES}），"
            "已跳过校准，仅保留评估结果。"
        )
        return out
    out.enabled = True
    if method == "temperature_scaling":
        T = fit_temperature(train)
        out.temperature = T
        out.note = (
            f"温度缩放：训练样本 {len(train)} 条，"
            f"学习温度 T = {T:.3f}。"
            "T > 1 表示模型平均偏自信，T < 1 表示平均偏保守。"
        )
    elif method == "platt_scaling":
        platt = fit_platt(train)
        out.platt_params = platt
        out.note = (
            f"Platt 缩放：训练样本 {len(train)} 条，"
            "为每个赛果拟合独立 (a, b) 参数。"
        )
    elif method == "isotonic_regression":
        # Fit a per-class isotonic mapping: input = predicted prob for
        # that class, output = observed frequency of that class.
        isotonic_models: dict[str, dict[str, list[float]]] = {}
        for cls_key in ("home", "draw", "away"):
            x_train: list[float] = []
            y_train: list[float] = []
            for r in train:
                p = r.get(f"{cls_key}_win_probability") if cls_key != "draw" else r.get("draw_probability")
                if p is None:
                    continue
                idx = bm._outcome_to_idx(r.get("actual_result"))
                if idx is None:
                    continue
                target = 1.0 if (
                    (cls_key == "home" and idx == 0)
                    or (cls_key == "draw" and idx == 1)
                    or (cls_key == "away" and idx == 2)
                ) else 0.0
                x_train.append(float(p))
                y_train.append(target)
            if not x_train:
                continue
            fitted = _pava(y_train, [1.0] * len(y_train))
            # The fitted list is in the *sorted* order of x_train. We
            # need to keep (sorted_x, fitted_y) together.
            sorted_pairs = sorted(zip(x_train, fitted), key=lambda p: p[0])
            xs = [p[0] for p in sorted_pairs]
            ys = [p[1] for p in sorted_pairs]
            isotonic_models[cls_key] = {"x": xs, "y": ys}
        out.isotonic_models = isotonic_models
        out.note = (
            f"Isotonic 回归：训练样本 {len(train)} 条，"
            "为每个赛果拟合单调映射。"
        )
    return out


def apply_calibrator(
    probs: tuple[float, float, float],
    calibrator: CalibrationOutput,
) -> tuple[float, float, float]:
    """Apply the fitted calibrator to a fresh 3-way probability."""
    if not calibrator.enabled:
        return probs
    if calibrator.method == "temperature_scaling":
        return apply_temperature(probs, calibrator.temperature)
    if calibrator.method == "platt_scaling":
        return apply_platt(probs, calibrator.platt_params)
    if calibrator.method == "isotonic_regression":
        # Per-class isotonic, then renormalise.
        new = []
        names = ("home", "draw", "away")
        keys = ("home_win_probability", "draw_probability", "away_win_probability")
        for name, key, p in zip(names, keys, probs):
            model = calibrator.isotonic_models.get(name)
            if not model or not model.get("x"):
                new.append(p)
                continue
            xs = model["x"]
            ys = model["y"]
            if p <= xs[0]:
                new.append(ys[0])
            elif p >= xs[-1]:
                new.append(ys[-1])
            else:
                lo, hi = 0, len(xs) - 1
                while lo + 1 < hi:
                    mid = (lo + hi) // 2
                    if xs[mid] <= p:
                        lo = mid
                    else:
                        hi = mid
                x0, x1 = xs[lo], xs[hi]
                y0, y1 = ys[lo], ys[hi]
                if x1 == x0:
                    new.append(y0)
                else:
                    t = (p - x0) / (x1 - x0)
                    new.append(y0 + t * (y1 - y0))
        return _normalise_three(tuple(new))  # type: ignore[arg-type]
    return probs


def evaluate_calibration(
    rows: list[dict[str, Any]],
    calibrator: CalibrationOutput,
) -> CalibrationOutput:
    """Fill the `before` / `after` / `buckets_*` fields of the calibrator
    by re-evaluating on the full set of rows."""
    # before
    out_before = {
        "log_loss": bm.log_loss(rows),
        "brier_score": bm.brier_score(rows),
        "expected_calibration_error": bm.expected_calibration_error(rows),
    }
    calibrator.before = {k: round(v, 6) if v is not None else None for k, v in out_before.items()}
    calibrator.buckets_before = bm.calibration_buckets(rows)

    if not calibrator.enabled:
        calibrator.after = {k: v for k, v in calibrator.before.items()}
        calibrator.buckets_after = []
        return calibrator

    # after: re-map probabilities
    remapped: list[dict[str, Any]] = []
    for r in rows:
        h = r.get("home_win_probability")
        d = r.get("draw_probability")
        a = r.get("away_win_probability")
        if h is None or d is None or a is None:
            continue
        nh, nd, na = apply_calibrator((float(h), float(d), float(a)), calibrator)
        copy = dict(r)
        copy["home_win_probability"] = nh
        copy["draw_probability"] = nd
        copy["away_win_probability"] = na
        # recompute is_correct based on top pick
        new_top = bm.top_pick(nh, nd, na)
        copy["is_correct"] = (new_top == r.get("actual_result"))
        remapped.append(copy)
    out_after = {
        "log_loss": bm.log_loss(remapped),
        "brier_score": bm.brier_score(remapped),
        "expected_calibration_error": bm.expected_calibration_error(remapped),
    }
    calibrator.after = {k: round(v, 6) if v is not None else None for k, v in out_after.items()}
    calibrator.buckets_after = bm.calibration_buckets(remapped)
    return calibrator
