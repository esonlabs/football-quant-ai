"""Offline feature pre-computation (Phase 4).

遍历数据库里所有 (competition, season, team) 组合，
为每支球队在每个赛季结束后预计算：

- team_features:    滚动窗口特征
- elo_history:      每场比赛的 ELO 演变（含时间衰减）

执行方式：
    cd football-quant-ai/backend
    python -m scripts.build_features

注意：脚本只读取已建好的 SQLite 数据库，依赖 build_database.py 的输出。
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent
for _p in (_SCRIPT_DIR, _PARENT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

if __package__ in (None, ""):
    from scripts import config  # type: ignore  # noqa: E402
else:
    from . import config  # noqa: E402

from app.features.elo_decay import build_decay_elo_state  # noqa: E402
from app.features.rolling_features import (  # noqa: E402
    compute_rolling_features,
    RollingWindow,
    VenueType,
)
from app.features.team_form import compute_team_form  # noqa: E402
from app.utils.team_normalizer import normalize_team_name  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("build_features")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
WINDOWS: list[RollingWindow] = ["last_3", "last_5", "last_10", "season_to_date"]
VENUES: list[VenueType] = ["overall", "home_only", "away_only"]


def _ensure_tables(engine) -> None:
    """确保 team_features / elo_history 两张表存在。"""
    ddl = [
        """
        CREATE TABLE IF NOT EXISTS team_features (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            competition TEXT,
            season TEXT,
            team TEXT,
            as_of_date TEXT,
            feature_window TEXT,
            venue_type TEXT,
            matches_played INTEGER,
            wins INTEGER,
            draws INTEGER,
            losses INTEGER,
            points_per_match REAL,
            goals_for_per_match REAL,
            goals_against_per_match REAL,
            goal_difference_per_match REAL,
            win_rate REAL,
            clean_sheet_rate REAL,
            failed_to_score_rate REAL,
            form_volatility REAL,
            goals_for_std_last_5 REAL,
            goals_against_std_last_5 REAL,
            points_std_last_5 REAL,
            created_at TEXT
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS elo_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            competition TEXT,
            team TEXT,
            match_date TEXT,
            opponent TEXT,
            is_home INTEGER,
            elo_before REAL,
            elo_after REAL,
            decay_elo_before REAL,
            decay_elo_after REAL,
            decay_weight REAL,
            result TEXT,
            created_at TEXT
        )
        """,
        "CREATE INDEX IF NOT EXISTS ix_team_features_team ON team_features(competition, season, team)",
        "CREATE INDEX IF NOT EXISTS ix_elo_history_team ON elo_history(competition, team, match_date)",
    ]
    with engine.begin() as conn:
        for d in ddl:
            conn.execute(text(d))


def _iter_competitions_seasons(session) -> Iterable[tuple[str, str]]:
    rows = session.execute(text("""
        SELECT DISTINCT c.name AS competition, m.season AS season
        FROM matches m
        JOIN competitions c ON m.competition_id = c.id
        WHERE m.season IS NOT NULL AND m.season != ''
    """)).fetchall()
    for r in rows:
        yield (r.competition, r.season)


def _fetch_matches(session, competition: str, season: str) -> list[dict[str, Any]]:
    rows = session.execute(text("""
        SELECT m.match_date AS match_date,
               th.name AS home_team,
               ta.name AS away_team,
               m.home_score AS home_score,
               m.away_score AS away_score
        FROM matches m
        JOIN competitions c ON m.competition_id = c.id
        JOIN teams th ON m.home_team_id = th.id
        JOIN teams ta ON m.away_team_id = ta.id
        WHERE c.name = :competition AND m.season = :season
          AND m.home_score IS NOT NULL AND m.away_score IS NOT NULL
        ORDER BY m.match_date ASC
    """), {"competition": competition, "season": season}).fetchall()
    out = []
    for r in rows:
        out.append({
            "match_date": str(r.match_date) if r.match_date else None,
            "home_team": r.home_team,
            "away_team": r.away_team,
            "home_score": r.home_score,
            "away_score": r.away_score,
        })
    return out


def _teams_in(matches: list[dict[str, Any]]) -> set[str]:
    s: set[str] = set()
    for m in matches:
        if m.get("home_team"):
            s.add(m["home_team"])
        if m.get("away_team"):
            s.add(m["away_team"])
    return s


def _store_team_features(session, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    for r in rows:
        session.execute(text("""
            INSERT INTO team_features (
                competition, season, team, as_of_date, feature_window, venue_type,
                matches_played, wins, draws, losses,
                points_per_match, goals_for_per_match, goals_against_per_match,
                goal_difference_per_match, win_rate, clean_sheet_rate,
                failed_to_score_rate, form_volatility,
                goals_for_std_last_5, goals_against_std_last_5, points_std_last_5,
                created_at
            ) VALUES (
                :competition, :season, :team, :as_of_date, :feature_window, :venue_type,
                :matches_played, :wins, :draws, :losses,
                :points_per_match, :goals_for_per_match, :goals_against_per_match,
                :goal_difference_per_match, :win_rate, :clean_sheet_rate,
                :failed_to_score_rate, :form_volatility,
                :goals_for_std_last_5, :goals_against_std_last_5, :points_std_last_5,
                :created_at
            )
        """), r)


def _store_elo_history(session, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    for r in rows:
        session.execute(text("""
            INSERT INTO elo_history (
                competition, team, match_date, opponent, is_home,
                elo_before, elo_after, decay_elo_before, decay_elo_after,
                decay_weight, result, created_at
            ) VALUES (
                :competition, :team, :match_date, :opponent, :is_home,
                :elo_before, :elo_after, :decay_elo_before, :decay_elo_after,
                :decay_weight, :result, :created_at
            )
        """), r)


def _build_team_features_for_season(
    competition: str,
    season: str,
    matches: list[dict[str, Any]],
    as_of: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    now = datetime.utcnow().isoformat(timespec="seconds")
    for team in _teams_in(matches):
        norm = normalize_team_name(team) or team
        for window in WINDOWS:
            for venue in VENUES:
                feat = compute_rolling_features(
                    norm, matches, window=window, venue=venue, prediction_date=as_of,
                )
                if not feat.has_data:
                    continue
                rows.append({
                    "competition": competition,
                    "season": season,
                    "team": norm,
                    "as_of_date": as_of,
                    "feature_window": window,
                    "venue_type": venue,
                    "matches_played": feat.matches_played,
                    "wins": feat.wins,
                    "draws": feat.draws,
                    "losses": feat.losses,
                    "points_per_match": feat.points_per_match,
                    "goals_for_per_match": feat.goals_for_per_match,
                    "goals_against_per_match": feat.goals_against_per_match,
                    "goal_difference_per_match": feat.goal_difference_per_match,
                    "win_rate": feat.win_rate,
                    "clean_sheet_rate": feat.clean_sheet_rate,
                    "failed_to_score_rate": feat.failed_to_score_rate,
                    "form_volatility": feat.form_volatility,
                    "goals_for_std_last_5": feat.goals_for_std_last_5,
                    "goals_against_std_last_5": feat.goals_against_std_last_5,
                    "points_std_last_5": feat.points_std_last_5,
                    "created_at": now,
                })
    return rows


def _build_elo_history(
    competition: str,
    matches: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """重放比赛，生成每支球队每场比赛的 ELO 演变。"""
    state = build_decay_elo_state(matches)
    rows: list[dict[str, Any]] = []
    now = datetime.utcnow().isoformat(timespec="seconds")
    for m in matches:
        ht = m.get("home_team")
        at = m.get("away_team")
        hs = m.get("home_score")
        as_ = m.get("away_score")
        md = m.get("match_date")
        if ht is None or at is None or hs is None or as_ is None:
            continue
        if hs > as_:
            res_h, res_a = "W", "L"
        elif hs < as_:
            res_h, res_a = "L", "W"
        else:
            res_h = res_a = "D"
        # 当前 ELO 即 before
        rows.append({
            "competition": competition,
            "team": ht,
            "match_date": md,
            "opponent": at,
            "is_home": 1,
            "elo_before": state.get(ht),
            "elo_after": state.ratings.get(ht, state.get(ht)),
            "decay_elo_before": state.get_decay(ht),
            "decay_elo_after": state.decay_ratings.get(ht, state.get_decay(ht)),
            "decay_weight": 1.0,
            "result": res_h,
            "created_at": now,
        })
        rows.append({
            "competition": competition,
            "team": at,
            "match_date": md,
            "opponent": ht,
            "is_home": 0,
            "elo_before": state.get(at),
            "elo_after": state.ratings.get(at, state.get(at)),
            "decay_elo_before": state.get_decay(at),
            "decay_elo_after": state.decay_ratings.get(at, state.get_decay(at)),
            "decay_weight": 1.0,
            "result": res_a,
            "created_at": now,
        })
    return rows


def main() -> dict[str, Any]:
    log.info("=== build_features starting ===")
    engine = create_engine(f"sqlite:///{config.DB_PATH}", future=True)
    _ensure_tables(engine)
    SessionLocal = sessionmaker(bind=engine, future=True)
    stats: dict[str, Any] = {
        "team_features_rows": 0,
        "elo_history_rows": 0,
        "competitions_processed": 0,
    }
    with SessionLocal() as session:
        # 清理过期数据
        session.execute(text("DELETE FROM team_features"))
        session.execute(text("DELETE FROM elo_history"))
        session.commit()

        for competition, season in _iter_competitions_seasons(session):
            matches = _fetch_matches(session, competition, season)
            if not matches:
                continue
            # 取赛季最后一场比赛日期作为 as_of
            as_of = max((m.get("match_date") for m in matches if m.get("match_date")), default=None)
            if as_of is None:
                continue
            try:
                tf_rows = _build_team_features_for_season(competition, season, matches, as_of)
                _store_team_features(session, tf_rows)
                stats["team_features_rows"] += len(tf_rows)

                eh_rows = _build_elo_history(competition, matches)
                _store_elo_history(session, eh_rows)
                stats["elo_history_rows"] += len(eh_rows)
                stats["competitions_processed"] += 1
            except Exception as exc:  # noqa: BLE001
                log.exception("Failed for %s / %s: %s", competition, season, exc)
                continue
            log.info(
                "Processed %s / %s: %d matches, %d feature rows",
                competition, season, len(matches), len(tf_rows),
            )
        # 外层 with SessionLocal() 不会自动 commit，显式提交一次
        session.commit()
    log.info("build_features done: %s", json.dumps(stats, ensure_ascii=False))
    return stats


if __name__ == "__main__":
    main()
