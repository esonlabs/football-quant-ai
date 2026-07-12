"""Small I/O utilities shared by all scripts.

The functions are deliberately tiny so that the more complex scripts can
import them without dragging in any heavy machinery.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import pandas as pd

log = logging.getLogger(__name__)


def ensure_dir(path: os.PathLike) -> Path:
    """Create the directory (and parents) if missing. Returns the Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def now_iso() -> str:
    """Return the current UTC time in ISO-8601 (seconds precision)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_csv_atomic(df: pd.DataFrame, path: os.PathLike) -> None:
    """Write a DataFrame to CSV atomically (write to .tmp, then rename)."""
    target = Path(path)
    ensure_dir(target.parent)
    tmp = target.with_suffix(target.suffix + ".tmp")
    df.to_csv(tmp, index=False, encoding="utf-8-sig")
    os.replace(tmp, target)
    log.info("Wrote %s rows=%s", target, len(df))


def read_csv_robust(
    path: os.PathLike,
    *,
    encodings: tuple[str, ...] = ("utf-8-sig", "utf-8", "latin-1"),
) -> Optional[pd.DataFrame]:
    """Read a CSV trying a sequence of encodings.

    Returns None if the file cannot be parsed at all (after logging).
    """
    target = Path(path)
    if not target.exists():
        log.warning("read_csv_robust: missing file %s", target)
        return None
    last_err: Optional[Exception] = None
    for enc in encodings:
        try:
            return pd.read_csv(target, encoding=enc, low_memory=False)
        except UnicodeDecodeError as exc:
            log.debug("encoding %s failed for %s: %s", enc, target, exc)
            last_err = exc
        except pd.errors.EmptyDataError:
            log.warning("read_csv_robust: empty file %s", target)
            return pd.DataFrame()
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            log.debug("parse error with %s on %s: %s", enc, target, exc)
    log.error("read_csv_robust: could not parse %s: %s", target, last_err)
    return None


def save_summary(path: os.PathLike, payload: dict[str, Any]) -> None:
    """Write a JSON summary sidecar."""
    target = Path(path)
    ensure_dir(target.parent)
    tmp = target.with_suffix(target.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, default=str)
    os.replace(tmp, target)
    log.info("Wrote summary %s", target)


def load_summary(path: os.PathLike) -> dict[str, Any]:
    """Read a JSON summary sidecar; return {} if missing."""
    target = Path(path)
    if not target.exists():
        return {}
    try:
        with open(target, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        log.warning("load_summary: could not read %s: %s", target, exc)
        return {}


def write_bytes_atomic(data: bytes, path: os.PathLike) -> None:
    """Write raw bytes atomically."""
    target = Path(path)
    ensure_dir(target.parent)
    tmp = target.with_suffix(target.suffix + ".tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, target)
