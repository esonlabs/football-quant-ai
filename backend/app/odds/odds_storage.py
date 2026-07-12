"""赔率 / 价值分析存储层 (Phase 6)。

在 SQLite 中维护两张新表：

- `odds_snapshots`    ：某场比赛的赔率快照。
- `odds_value_analysis`：某次赔率价值分析的结果快照。

所有写入都使用 `INSERT OR REPLACE` / `INSERT OR IGNORE` 的
等价 SQL（这里是显式 `IF NOT EXISTS` + 手工 upsert），避免
重复插入。
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

log = logging.getLogger(__name__)


_CREATE_ODDS_SNAPSHOTS = """
CREATE TABLE IF NOT EXISTS odds_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    competition TEXT NOT NULL,
    season TEXT,
    match_date TEXT,
    home_team TEXT,
    away_team TEXT,
    odds_provider TEXT,
    home_odds REAL,
    draw_odds REAL,
    away_odds REAL,
    raw_implied_home REAL,
    raw_implied_draw REAL,
    raw_implied_away REAL,
    normalized_implied_home REAL,
    normalized_implied_draw REAL,
    normalized_implied_away REAL,
    overround REAL,
    market_margin TEXT,
    source TEXT,
    created_at TEXT
)
"""

_CREATE_ODDS_VALUE_ANALYSIS = """
CREATE TABLE IF NOT EXISTS odds_value_analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id TEXT UNIQUE NOT NULL,
    competition TEXT,
    match_date TEXT,
    home_team TEXT,
    away_team TEXT,
    odds_provider TEXT,
    model_home_probability REAL,
    model_draw_probability REAL,
    model_away_probability REAL,
    home_odds REAL,
    draw_odds REAL,
    away_odds REAL,
    home_edge REAL,
    draw_edge REAL,
    away_edge REAL,
    home_ev REAL,
    draw_ev REAL,
    away_ev REAL,
    home_kelly_fraction REAL,
    draw_kelly_fraction REAL,
    away_kelly_fraction REAL,
    best_value_outcome TEXT,
    signal_level TEXT,
    risk_level TEXT,
    explanation TEXT,
    created_at TEXT
)
"""


def ensure_tables(engine: Optional[Engine]) -> None:
    """Create odds tables if they don't exist. Safe to call repeatedly."""
    if engine is None:
        log.warning("ensure_tables: no engine; skipping")
        return
    with engine.begin() as conn:
        conn.execute(text(_CREATE_ODDS_SNAPSHOTS))
        conn.execute(text(_CREATE_ODDS_VALUE_ANALYSIS))
    log.info("odds tables ensured")


# ---------------------------------------------------------------------------
# Snapshots
# ---------------------------------------------------------------------------
def insert_snapshot(db: Session, row: dict[str, Any]) -> int:
    """Insert one odds snapshot row. Returns the new id."""
    payload = {
        "competition": row.get("competition", ""),
        "season": row.get("season"),
        "match_date": row.get("match_date"),
        "home_team": row.get("home_team"),
        "away_team": row.get("away_team"),
        "odds_provider": row.get("odds_provider", "market_average"),
        "home_odds": row.get("home_odds"),
        "draw_odds": row.get("draw_odds"),
        "away_odds": row.get("away_odds"),
        "raw_implied_home": row.get("raw_implied_home"),
        "raw_implied_draw": row.get("raw_implied_draw"),
        "raw_implied_away": row.get("raw_implied_away"),
        "normalized_implied_home": row.get("normalized_implied_home"),
        "normalized_implied_draw": row.get("normalized_implied_draw"),
        "normalized_implied_away": row.get("normalized_implied_away"),
        "overround": row.get("overround"),
        "market_margin": row.get("market_margin"),
        "source": row.get("source", "unknown"),
        "created_at": row.get("created_at") or datetime.utcnow().isoformat(timespec="seconds"),
    }
    result = db.execute(
        text("""
            INSERT INTO odds_snapshots (
                competition, season, match_date, home_team, away_team, odds_provider,
                home_odds, draw_odds, away_odds,
                raw_implied_home, raw_implied_draw, raw_implied_away,
                normalized_implied_home, normalized_implied_draw, normalized_implied_away,
                overround, market_margin, source, created_at
            ) VALUES (
                :competition, :season, :match_date, :home_team, :away_team, :odds_provider,
                :home_odds, :draw_odds, :away_odds,
                :raw_implied_home, :raw_implied_draw, :raw_implied_away,
                :normalized_implied_home, :normalized_implied_draw, :normalized_implied_away,
                :overround, :market_margin, :source, :created_at
            )
        """),
        payload,
    )
    db.commit()
    return int(result.lastrowid or 0)


# ---------------------------------------------------------------------------
# Value analysis
# ---------------------------------------------------------------------------
def insert_value_analysis(db: Session, row: dict[str, Any]) -> None:
    """Insert one odds_value_analysis row. `analysis_id` 必须唯一。"""
    db.execute(
        text("""
            INSERT OR IGNORE INTO odds_value_analysis (
                analysis_id, competition, match_date, home_team, away_team, odds_provider,
                model_home_probability, model_draw_probability, model_away_probability,
                home_odds, draw_odds, away_odds,
                home_edge, draw_edge, away_edge,
                home_ev, draw_ev, away_ev,
                home_kelly_fraction, draw_kelly_fraction, away_kelly_fraction,
                best_value_outcome, signal_level, risk_level, explanation, created_at
            ) VALUES (
                :analysis_id, :competition, :match_date, :home_team, :away_team, :odds_provider,
                :model_home_probability, :model_draw_probability, :model_away_probability,
                :home_odds, :draw_odds, :away_odds,
                :home_edge, :draw_edge, :away_edge,
                :home_ev, :draw_ev, :away_ev,
                :home_kelly_fraction, :draw_kelly_fraction, :away_kelly_fraction,
                :best_value_outcome, :signal_level, :risk_level, :explanation, :created_at
            )
        """),
        {
            "analysis_id": row["analysis_id"],
            "competition": row.get("competition", ""),
            "match_date": row.get("match_date"),
            "home_team": row.get("home_team"),
            "away_team": row.get("away_team"),
            "odds_provider": row.get("odds_provider", "market_average"),
            "model_home_probability": row.get("model_home_probability"),
            "model_draw_probability": row.get("model_draw_probability"),
            "model_away_probability": row.get("model_away_probability"),
            "home_odds": row.get("home_odds"),
            "draw_odds": row.get("draw_odds"),
            "away_odds": row.get("away_odds"),
            "home_edge": row.get("home_edge"),
            "draw_edge": row.get("draw_edge"),
            "away_edge": row.get("away_edge"),
            "home_ev": row.get("home_ev"),
            "draw_ev": row.get("draw_ev"),
            "away_ev": row.get("away_ev"),
            "home_kelly_fraction": row.get("home_kelly_fraction"),
            "draw_kelly_fraction": row.get("draw_kelly_fraction"),
            "away_kelly_fraction": row.get("away_kelly_fraction"),
            "best_value_outcome": row.get("best_value_outcome"),
            "signal_level": row.get("signal_level"),
            "risk_level": row.get("risk_level"),
            "explanation": row.get("explanation", ""),
            "created_at": row.get("created_at") or datetime.utcnow().isoformat(timespec="seconds"),
        },
    )
    db.commit()


def list_value_analyses(
    db: Session,
    *,
    limit: int = 50,
) -> list[dict[str, Any]]:
    if db is None:
        return []
    rows = db.execute(
        text("""
            SELECT analysis_id, competition, match_date, home_team, away_team, odds_provider,
                   model_home_probability, model_draw_probability, model_away_probability,
                   home_odds, draw_odds, away_odds,
                   home_edge, draw_edge, away_edge,
                   home_ev, draw_ev, away_ev,
                   home_kelly_fraction, draw_kelly_fraction, away_kelly_fraction,
                   best_value_outcome, signal_level, risk_level, explanation, created_at
              FROM odds_value_analysis
             ORDER BY id DESC
             LIMIT :limit
        """),
        {"limit": int(limit)},
    ).fetchall()
    return [dict(r._mapping) for r in rows]
