"""Probability utilities.

Lightweight functions for working with three-way probabilities and
score matrices. No external dependencies.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

import numpy as np


def poisson_pmf(k: int, lam: float) -> float:
    """Poisson(k; lam). Returns 0 if lam <= 0 (defensive)."""
    if lam <= 0:
        return 0.0
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


def score_matrix(lambda_home: float, lambda_away: float, max_goals: int = 6) -> np.ndarray:
    """Return the (max_goals+1) x (max_goals+1) matrix of P(home=i, away=j)."""
    matrix = np.zeros((max_goals + 1, max_goals + 1), dtype=float)
    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            matrix[i, j] = poisson_pmf(i, lambda_home) * poisson_pmf(j, lambda_away)
    return matrix


def three_way_from_matrix(matrix: np.ndarray) -> tuple[float, float, float]:
    """Return (P(home win), P(draw), P(away win)) from a score probability matrix."""
    home_win = 0.0
    draw = 0.0
    away_win = 0.0
    n = matrix.shape[0]
    for i in range(n):
        for j in range(n):
            p = matrix[i, j]
            if i > j:
                home_win += p
            elif i == j:
                draw += p
            else:
                away_win += p
    return home_win, draw, away_win


def top_scores(matrix: np.ndarray, k: int = 5) -> list[tuple[str, float]]:
    """Return the top-k (score, prob) pairs from a score matrix, sorted
    descending by probability. Scores are formatted as "i-j".
    """
    n = matrix.shape[0]
    flat: list[tuple[int, int, float]] = []
    for i in range(n):
        for j in range(n):
            flat.append((i, j, float(matrix[i, j])))
    flat.sort(key=lambda x: x[2], reverse=True)
    return [(f"{i}-{j}", p) for i, j, p in flat[:k] if p > 0]


def normalize(p: Sequence[float]) -> list[float]:
    """Normalize a sequence of probabilities so they sum to 1."""
    total = sum(p)
    if total <= 0:
        return [1.0 / max(len(p), 1)] * len(p)
    return [x / total for x in p]


def normalize_three(p_home: float, p_draw: float, p_away: float) -> tuple[float, float, float]:
    """Normalize three-way probabilities and return (H, D, A)."""
    arr = np.array([p_home, p_draw, p_away], dtype=float)
    arr = np.clip(arr, 0.0, None)
    s = arr.sum()
    if s <= 0:
        return 1 / 3, 1 / 3, 1 / 3
    arr = arr / s
    return float(arr[0]), float(arr[1]), float(arr[2])


def weighted_mean(*pairs: tuple[float, float]) -> float:
    """Weighted mean. `pairs` is a sequence of (value, weight)."""
    total_w = sum(w for _, w in pairs)
    if total_w <= 0:
        return 0.0
    return sum(v * w for v, w in pairs) / total_w
