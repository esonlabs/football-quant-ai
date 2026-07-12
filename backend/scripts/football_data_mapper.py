"""football-data.co.uk column mapping.

The CSV column names have evolved over the years (new bookmakers added,
xG added recently, etc.). Rather than hard-coding one set of column names
per season, we look up each standard field through a *fallback chain*.

The priority chain is defined in `config.ODDS_COLUMNS`; this module
exposes helpers that read it.
"""
from __future__ import annotations

from typing import Iterable, Optional

import numpy as np
import pandas as pd

from . import config


def pick_column(df: pd.DataFrame, candidates: Iterable[str]) -> Optional[pd.Series]:
    """Return the first column in `candidates` that exists in df and is not
    entirely NaN. Returns None if no candidate is usable.
    """
    for col in candidates:
        if col in df.columns:
            series = df[col]
            # Even if the column exists, if every value is NaN treat as missing.
            if series.notna().any():
                return series
    return None


def pick_odds(df: pd.DataFrame, side: str) -> pd.Series:
    """Return the best-available odds column for `side` (home/draw/away).

    If no column from the priority chain is present, returns a series of
    NaN values with the same length as df.
    """
    candidates = config.ODDS_COLUMNS.get(side, [])
    series = pick_column(df, candidates)
    if series is None:
        return pd.Series([np.nan] * len(df), index=df.index, dtype=float)
    return pd.to_numeric(series, errors="coerce")


def pick_numeric(df: pd.DataFrame, candidates: Iterable[str]) -> pd.Series:
    """Return the first existing column from `candidates` coerced to numeric."""
    series = pick_column(df, candidates)
    if series is None:
        return pd.Series([np.nan] * len(df), index=df.index)
    return pd.to_numeric(series, errors="coerce")


def pick_string(df: pd.DataFrame, candidates: Iterable[str]) -> pd.Series:
    """Return the first existing column from `candidates` as a string series."""
    series = pick_column(df, candidates)
    if series is None:
        return pd.Series([None] * len(df), index=df.index, dtype=object)
    return series.astype("object").where(series.notna(), None)
