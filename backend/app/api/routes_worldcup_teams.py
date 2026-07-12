"""World Cup 球队级汇总 API。

GET /api/worldcup/teams/{team_name} → 球队历届 World Cup 表现
GET /api/worldcup/teams                       → 列出所有打过 World Cup 的球队

返回字段:
- name
- appearances: 出场届数
- total_matches: 总场次
- wins / draws / losses
- goals_for / goals_against
- best_result: 最好成绩("Winner" / "Runner-up" / "Semi-finals" / ...)
- champion_years: 夺冠年份列表

数据源:SQLite matches 表(competition_id = World Cup)
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import NoSuchTableError

from ..db.database import get_engine
from ..utils.team_normalizer import normalize_team_name

log = logging.getLogger(__name__)
router = APIRouter(prefix="/worldcup/teams", tags=["worldcup-teams"])


def _parse_team_param(raw: str) -> str:
    """从 URL 路径拿 team 名(可能带 %20 等),并 normalize。"""
    return normalize_team_name(raw) or raw


@router.get(
    "",
    summary="列出所有打过 World Cup 的球队",
    description="按最好成绩 + 出场届数降序,每行: name, appearances, total_matches, best_result, champion_years",
)
def list_teams() -> list[dict[str, Any]]:
    engine = get_engine()
    if engine is None:
        raise HTTPException(status_code=503, detail="数据库未连接")
    with engine.connect() as conn:
        # 基础汇总 + best_rank
        rows = conn.execute(text("""
            WITH team_matches AS (
                SELECT home_team_id AS team_id, id AS match_id, competition_id, season, stage
                FROM matches
                UNION ALL
                SELECT away_team_id AS team_id, id AS match_id, competition_id, season, stage
                FROM matches
            ),
            team_seasons AS (
                SELECT t.name AS team, tm.season,
                       MAX(
                         CASE tm.stage
                           WHEN 'Final' THEN 4
                           WHEN 'Third-place' THEN 3
                           WHEN 'Semi-finals' THEN 2
                           WHEN 'Quarter-finals' THEN 1
                           ELSE 0
                         END
                       ) AS best_rank
                FROM team_matches tm
                JOIN teams t ON tm.team_id = t.id
                WHERE tm.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
                GROUP BY t.name, tm.season
            ),
            team_wdl AS (
                SELECT team, season,
                       SUM(CASE full_time_result WHEN 'H' THEN 1 ELSE 0 END) AS wins,
                       SUM(CASE full_time_result WHEN 'D' THEN 1 ELSE 0 END) AS draws,
                       SUM(CASE full_time_result WHEN 'A' THEN 1 ELSE 0 END) AS losses,
                       SUM(goals_for) AS goals_for,
                       SUM(goals_against) AS goals_against
                FROM (
                    SELECT th.name AS team, m.season, m.full_time_result,
                           m.home_score AS goals_for, m.away_score AS goals_against
                    FROM matches m
                    JOIN teams th ON m.home_team_id = th.id
                    WHERE m.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
                      AND th.name IS NOT NULL AND m.full_time_result IS NOT NULL
                    UNION ALL
                    SELECT ta.name AS team, m.season,
                           CASE m.full_time_result WHEN 'H' THEN 'A' WHEN 'A' THEN 'H' ELSE 'D' END,
                           m.away_score, m.home_score
                    FROM matches m
                    JOIN teams ta ON m.away_team_id = ta.id
                    WHERE m.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
                      AND ta.name IS NOT NULL AND m.full_time_result IS NOT NULL
                )
                GROUP BY team, season
            ),
            champions AS (
                -- 夺冠 = 球队进 Final + 该场进球 > 对方进球(覆盖点球决胜的 D)
                SELECT team, season
                FROM (
                    SELECT th.name AS team, m.season, m.home_score, m.away_score,
                           m.full_time_result
                    FROM matches m
                    JOIN teams th ON m.home_team_id = th.id
                    WHERE m.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
                      AND m.stage = 'Final'
                    UNION ALL
                    SELECT ta.name AS team, m.season, m.away_score, m.home_score,
                           CASE m.full_time_result WHEN 'H' THEN 'A' WHEN 'A' THEN 'H' ELSE 'D' END
                    FROM matches m
                    JOIN teams ta ON m.away_team_id = ta.id
                    WHERE m.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
                      AND m.stage = 'Final'
                )
                WHERE home_score > away_score
            ),
            team_summary AS (
                SELECT ts.team,
                       COUNT(DISTINCT ts.season) AS appearances,
                       COALESCE(SUM(tw.wins), 0) AS wins,
                       COALESCE(SUM(tw.draws), 0) AS draws,
                       COALESCE(SUM(tw.losses), 0) AS losses,
                       COALESCE(SUM(tw.goals_for), 0) AS goals_for,
                       COALESCE(SUM(tw.goals_against), 0) AS goals_against,
                       MAX(ts.best_rank) AS best_rank,
                       (SELECT GROUP_CONCAT(DISTINCT season) FROM champions c WHERE c.team = ts.team) AS champion_seasons_str
                FROM team_seasons ts
                LEFT JOIN team_wdl tw ON ts.team = tw.team AND ts.season = tw.season
                GROUP BY ts.team
            )
            SELECT * FROM team_summary
            ORDER BY best_rank DESC, appearances DESC, goals_for DESC
        """)).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        rank_map = {4: "Winner", 3: "Third-place", 2: "Semi-finals", 1: "Quarter-finals", 0: "Group stage"}
        champ_str = r[8] or ""  # GROUP_CONCAT 返回在第 8 列
        champion_years = sorted({int(s) for s in champ_str.split(",") if s.strip()}) if champ_str else []
        # 改 best_result 反映 "是否夺冠":
        # 如果 champion_years 非空,best_result = "Winner",否则 = 实际最远阶段
        if champion_years:
            best = "Winner"
        else:
            # 球队进过 Final 但没赢 → Runner-up
            if r[7] == 4:  # best_rank == 4 = Final 阶段
                best = "Runner-up"
            else:
                best = rank_map.get(int(r[7] or 0), "Unknown")
        out.append({
            "name": r[0],
            "appearances": int(r[1] or 0),
            "wins": int(r[2] or 0),
            "draws": int(r[3] or 0),
            "losses": int(r[4] or 0),
            "goals_for": int(r[5] or 0),
            "goals_against": int(r[6] or 0),
            "best_result": best,
            "champion_years": champion_years,
        })
    return out


@router.get(
    "/{team_name}",
    summary="单支球队的 World Cup 历届汇总",
    description="返回:总场次 / 胜平负 / 进球 / 最好成绩 / 夺冠年份",
)
def team_summary(team_name: str) -> dict[str, Any]:
    engine = get_engine()
    if engine is None:
        raise HTTPException(status_code=503, detail="数据库未连接")
    canonical = _parse_team_param(team_name)

    with engine.connect() as conn:
        # 基本汇总
        row = conn.execute(text("""
            WITH team_id_val AS (
                SELECT id FROM teams WHERE name = :t
            ),
            team_seasons AS (
                SELECT m.season, m.stage AS best_stage
                FROM matches m
                WHERE m.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
                  AND m.home_team_id = (SELECT id FROM team_id_val)
                UNION ALL
                SELECT m.season, m.stage AS best_stage
                FROM matches m
                WHERE m.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
                  AND m.away_team_id = (SELECT id FROM team_id_val)
            )
            SELECT COUNT(DISTINCT season) AS appearances,
                   MAX(
                     CASE best_stage
                       WHEN 'Final' THEN 4
                       WHEN 'Third-place' THEN 3
                       WHEN 'Semi-finals' THEN 2
                       WHEN 'Quarter-finals' THEN 1
                       ELSE 0
                     END
                   ) AS best_rank
            FROM team_seasons
        """), {"t": canonical}).fetchone()
        if not row or not row[0]:
            # 试着用 normalized 匹配
            row2 = conn.execute(text("""
                WITH matching_teams AS (
                    SELECT id, name FROM teams
                    WHERE name LIKE :like OR name LIKE :like2
                )
                SELECT DISTINCT mt.name FROM matching_teams mt
                JOIN matches m ON (m.home_team_id = mt.id OR m.away_team_id = mt.id)
                WHERE m.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
                LIMIT 5
            """), {"like": f"%{team_name}%", "like2": f"%{canonical}%"}).fetchall()
            similar = [r[0] for r in row2]
            raise HTTPException(
                status_code=404,
                detail=f"球队 '{team_name}' (规范化: '{canonical}') 未参加 World Cup。"
                       + (f"类似名: {similar}" if similar else ""),
            )

        # 胜平负 + 进球
        result = conn.execute(text("""
            WITH home_results AS (
                SELECT m.full_time_result, m.home_score, m.away_score
                FROM matches m
                JOIN teams th ON m.home_team_id = th.id
                WHERE m.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
                  AND th.name = :t
                  AND m.full_time_result IS NOT NULL
            ),
            away_results AS (
                SELECT
                  CASE m.full_time_result WHEN 'H' THEN 'A' WHEN 'A' THEN 'H' ELSE 'D' END AS full_time_result,
                  m.away_score AS home_score, m.home_score AS away_score
                FROM matches m
                JOIN teams ta ON m.away_team_id = ta.id
                WHERE m.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
                  AND ta.name = :t
                  AND m.full_time_result IS NOT NULL
            ),
            all_results AS (
                SELECT * FROM home_results UNION ALL SELECT * FROM away_results
            )
            SELECT
              COUNT(*) AS total_matches,
              SUM(CASE full_time_result WHEN 'H' THEN 1 ELSE 0 END) AS wins,
              SUM(CASE full_time_result WHEN 'D' THEN 1 ELSE 0 END) AS draws,
              SUM(CASE full_time_result WHEN 'A' THEN 1 ELSE 0 END) AS losses,
              SUM(home_score) AS goals_for,
              SUM(away_score) AS goals_against
            FROM all_results
        """), {"t": canonical}).fetchone()

        # 夺冠年份:Final + 该球队那场进球 > 对方(覆盖点球决胜的 D 情况)
        champ_rows = conn.execute(text("""
            SELECT m.season, m.match_date, th.name, ta.name, m.home_score, m.away_score
            FROM matches m
            JOIN teams th ON m.home_team_id = th.id
            JOIN teams ta ON m.away_team_id = ta.id
            WHERE m.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
              AND m.stage = 'Final'
              AND (
                (th.name = :t AND m.home_score > m.away_score)
                OR (ta.name = :t AND m.away_score > m.home_score)
              )
            ORDER BY season
        """), {"t": canonical}).fetchall()
        # 去重(可能有 source 重复)
        seen = set()
        champion_years = []
        for r in champ_rows:
            yr = int(r[0])
            if yr not in seen:
                seen.add(yr)
                champion_years.append(yr)
        champion_years.sort()

    rank_map = {4: "Winner", 3: "Third-place", 2: "Semi-finals", 1: "Quarter-finals", 0: "Group stage"}
    return {
        "name": canonical,
        "query_name": team_name,
        "appearances": int(row[0] or 0),
        "best_result": rank_map.get(int(row[1] or 0), "Unknown"),
        "total_matches": int(result[0] or 0),
        "wins": int(result[1] or 0),
        "draws": int(result[2] or 0),
        "losses": int(result[3] or 0),
        "goals_for": int(result[4] or 0),
        "goals_against": int(result[5] or 0),
        "goal_difference": int((result[4] or 0) - (result[5] or 0)),
        "champion_years": champion_years,
    }
