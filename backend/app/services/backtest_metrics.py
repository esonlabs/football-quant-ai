"""Backtest metrics — placeholder.

These functions are imported by backtest_service but the original
implementations were never migrated into this repository. We provide
minimal, dependency-free stubs so the import succeeds and the API can
start. Replace with the real implementations if/when they are recovered.

The contracts:
- calibration_buckets(rows) -> list[dict]
- summarise(rows) -> dict
"""
from __future__ import annotations

from typing import Any, Iterable


def calibration_buckets(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Bin (predicted_prob, actual_outcome) pairs into deciles and report
    the average predicted vs actual hit rate per bucket.

    `rows` is an iterable of dicts with keys 'p' (predicted prob in
    [0, 1]) and 'y' (actual 0/1 outcome). Returns a list of dicts, one
    per non-empty decile, with keys: bucket, n, mean_pred, mean_actual.
    """
    pairs: list[tuple[float, float]] = []
    for r in rows:
        try:
            p = float(r.get("p"))
            y = float(r.get("y"))
        except (TypeError, ValueError):
            continue
        if 0.0 <= p <= 1.0 and y in (0.0, 1.0):
            pairs.append((p, y))
    pairs.sort(key=lambda x: x[0])
    if not pairs:
        return []
    out: list[dict[str, Any]] = []
    # 10 deciles by predicted probability
    n_buckets = 10
    bucket_size = max(1, len(pairs) // n_buckets)
    for i in range(0, len(pairs), bucket_size):
        chunk = pairs[i:i + bucket_size]
        if not chunk:
            continue
        mean_p = sum(p for p, _ in chunk) / len(chunk)
        mean_y = sum(y for _, y in chunk) / len(chunk)
        out.append({
            "bucket": len(out),
            "n": len(chunk),
            "mean_pred": mean_p,
            "mean_actual": mean_y,
        })
    return out


def summarise(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate basic backtest statistics: count, mean predicted, mean actual,
    log-loss, Brier score.
    """
    n = 0
    sum_p = 0.0
    sum_y = 0.0
    sum_log_loss = 0.0
    sum_brier = 0.0
    for r in rows:
        try:
            p = float(r.get("p"))
            y = float(r.get("y"))
        except (TypeError, ValueError):
            continue
        eps = 1e-12
        p_clip = min(max(p, eps), 1.0 - eps)
        sum_log_loss += -(y * (p_clip and __import__("math").log(p_clip))
                          + (1 - y) * __import__("math").log(1 - p_clip))
        sum_brier += (p - y) ** 2
        sum_p += p
        sum_y += y
        n += 1
    if n == 0:
        return {"n": 0}
    return {
        "n": n,
        "mean_pred": sum_p / n,
        "mean_actual": sum_y / n,
        "log_loss": sum_log_loss / n,
        "brier": sum_brier / n,
    }
