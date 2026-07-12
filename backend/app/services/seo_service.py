"""SEO service: read-only public aggregations for the Phase 9 SEO layer.

All queries run against the existing SQLite database and never fabricate
data. When a field is unknown, the response keeps it as null / empty and
the frontend renders an explicit "no data" state.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..schemas.seo import (
    SeoCompareResult,
    SeoCompareSummary,
    SeoCompareTeam,
    SeoGlossaryEntry,
    SeoGlossaryList,
    SeoGuideEntry,
    SeoGuideList,
    SeoH2HMatch,
    SeoLeague,
    SeoLeagueList,
    SeoMatch,
    SeoMatchList,
    SeoMatchPreview,
    SeoRecentMatch,
    SeoTeam,
    SeoTeamCommonOpponent,
    SeoTeamDetail,
    SeoTeamList,
    SeoTeamStats,
    SeoWorldcup,
    SeoWorldcupList,
)

log = logging.getLogger(__name__)

# Stable slug set so the static sitemap stays consistent.
LEAGUE_SLUG_MAP = {
    "premier league": "premier-league",
    "english premier league": "premier-league",
    "epl": "premier-league",
    "la liga": "la-liga",
    "laliga": "la-liga",
    "primera division": "la-liga",
    "serie a": "serie-a",
    "bundesliga": "bundesliga",
    "ligue 1": "ligue-1",
    "ligue1": "ligue-1",
}


def slugify_name(name: str) -> str:
    if not name:
        return ""
    out = name.lower()
    out = re.sub(r"&", " and ", out)
    out = re.sub(r"['‘’]", "", out)
    out = re.sub(r"[^a-z0-9]+", "-", out)
    out = re.sub(r"^-+|-+$", "", out)
    return out


def league_slug_from_name(name: str) -> str:
    if not name:
        return ""
    k = name.strip().lower()
    if k in LEAGUE_SLUG_MAP:
        return LEAGUE_SLUG_MAP[k]
    return slugify_name(name)


# ---------------------------------------------------------------------------
# Leagues
# ---------------------------------------------------------------------------
def list_leagues(db: Session) -> SeoLeagueList:
    if db is None:
        return SeoLeagueList(items=[], total=0)
    rows = db.execute(
        text(
            """
            SELECT c.name AS competition,
                   c.country AS country,
                   COUNT(m.id) AS match_count,
                   COUNT(DISTINCT m.season) AS season_count,
                   COUNT(DISTINCT t.id) AS team_count,
                   COALESCE(SUM(m.home_score + m.away_score), 0) AS goal_count
            FROM competitions c
            LEFT JOIN matches m ON m.competition_id = c.id
            LEFT JOIN teams th ON m.home_team_id = th.id
            LEFT JOIN teams ta ON m.away_team_id = ta.id
            LEFT JOIN teams t ON t.id = th.id OR t.id = ta.id
            GROUP BY c.id
            ORDER BY match_count DESC
            """
        )
    ).fetchall()

    # 1X2 distribution per competition
    dist_rows = db.execute(
        text(
            """
            SELECT c.name AS competition,
                   SUM(CASE WHEN m.home_score > m.away_score THEN 1 ELSE 0 END) AS hw,
                   SUM(CASE WHEN m.home_score = m.away_score THEN 1 ELSE 0 END) AS dr,
                   SUM(CASE WHEN m.home_score < m.away_score THEN 1 ELSE 0 END) AS aw,
                   COUNT(m.id) AS total
            FROM competitions c
            LEFT JOIN matches m ON m.competition_id = c.id
            WHERE m.home_score IS NOT NULL AND m.away_score IS NOT NULL
            GROUP BY c.id
            """
        )
    ).fetchall()
    dist_map = {r.competition: r for r in dist_rows}

    seasons_rows = db.execute(
        text(
            """
            SELECT c.name AS competition,
                   GROUP_CONCAT(DISTINCT m.season) AS seasons
            FROM competitions c
            LEFT JOIN matches m ON m.competition_id = c.id
            WHERE m.season IS NOT NULL
            GROUP BY c.id
            """
        )
    ).fetchall()
    season_map = {r.competition: r.seasons for r in seasons_rows}

    items: list[SeoLeague] = []
    for r in rows:
        d = dist_map.get(r.competition)
        items.append(
            SeoLeague(
                slug=league_slug_from_name(r.competition),
                name=r.competition,
                country=r.country,
                match_count=int(r.match_count or 0),
                team_count=int(r.team_count or 0),
                season_count=int(r.season_count or 0),
                goal_count=int(r.goal_count or 0),
                home_win_pct=(int(d.hw) / int(d.total)) if d and d.total else None,
                draw_pct=(int(d.dr) / int(d.total)) if d and d.total else None,
                away_win_pct=(int(d.aw) / int(d.total)) if d and d.total else None,
                seasons=(season_map.get(r.competition) or "").split(",") if season_map.get(r.competition) else [],
                updated_at=None,
            )
        )
    return SeoLeagueList(items=items, total=len(items))


# ---------------------------------------------------------------------------
# Teams
# ---------------------------------------------------------------------------
def list_teams(
    db: Session,
    *,
    competition: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 200,
) -> SeoTeamList:
    if db is None:
        return SeoTeamList(items=[], total=0)
    where = ["1=1"]
    params: dict[str, Any] = {"limit": int(limit)}
    if competition:
        where.append("c.name = :competition")
        params["competition"] = competition
    if search:
        where.append("LOWER(t.name) LIKE :search")
        params["search"] = f"%{search.lower()}%"

    sql = text(
        f"""
        WITH team_matches AS (
            SELECT home_team_id AS team_id, id AS match_id, competition_id
            FROM matches
            UNION ALL
            SELECT away_team_id AS team_id, id AS match_id, competition_id
            FROM matches
        )
        SELECT t.name AS team,
               c.name AS competition,
               COUNT(tm.match_id) AS match_count
        FROM team_matches tm
        JOIN teams t ON tm.team_id = t.id
        JOIN competitions c ON tm.competition_id = c.id
        WHERE {' AND '.join(where)}
        GROUP BY t.id
        HAVING match_count > 0
        ORDER BY match_count DESC
        LIMIT :limit
        """
    )
    rows = db.execute(sql, params).fetchall()
    items = [
        SeoTeam(
            slug=slugify_name(r.team),
            name=r.team,
            competition=r.competition,
            competition_slug=league_slug_from_name(r.competition) if r.competition else None,
            match_count=int(r.match_count or 0),
        )
        for r in rows
    ]
    return SeoTeamList(items=items, total=len(items))


def _resolve_team(db: Session, slug: str) -> Optional[dict[str, Any]]:
    if db is None or not slug:
        return None
    # We can't reverse slugify perfectly, so we look up teams whose
    # slugified form equals the requested slug.
    rows = db.execute(text("SELECT id, name FROM teams")).fetchall()
    for r in rows:
        if slugify_name(r.name) == slug:
            return {"id": int(r.id), "name": r.name}
    return None


def get_team_detail(db: Session, team_slug: str) -> Optional[SeoTeamDetail]:
    if db is None or not team_slug:
        return None
    team = _resolve_team(db, team_slug)
    if not team:
        return None
    tid = team["id"]
    name = team["name"]

    # Base counts
    agg = db.execute(
        text(
            """
            SELECT
              COUNT(m.id) AS matches,
              SUM(CASE WHEN (m.home_team_id = :tid AND m.home_score > m.away_score)
                        OR (m.away_team_id = :tid AND m.away_score > m.home_score) THEN 1 ELSE 0 END) AS wins,
              SUM(CASE WHEN m.home_score = m.away_score THEN 1 ELSE 0 END) AS draws,
              SUM(CASE WHEN (m.home_team_id = :tid AND m.home_score < m.away_score)
                        OR (m.away_team_id = :tid AND m.away_score < m.home_score) THEN 1 ELSE 0 END) AS losses,
              SUM(CASE WHEN m.home_team_id = :tid THEN m.home_score
                       WHEN m.away_team_id = :tid THEN m.away_score END) AS gf,
              SUM(CASE WHEN m.home_team_id = :tid THEN m.away_score
                       WHEN m.away_team_id = :tid THEN m.home_score END) AS ga
            FROM matches m
            WHERE (m.home_team_id = :tid OR m.away_team_id = :tid)
              AND m.home_score IS NOT NULL
            """
        ),
        {"tid": tid},
    ).fetchone()

    home = db.execute(
        text(
            """
            SELECT
              COUNT(*) AS matches,
              SUM(CASE WHEN m.home_score > m.away_score THEN 1 ELSE 0 END) AS wins,
              COALESCE(SUM(m.home_score), 0) AS gf,
              COALESCE(SUM(m.away_score), 0) AS ga
            FROM matches m
            WHERE m.home_team_id = :tid
              AND m.home_score IS NOT NULL
            """
        ),
        {"tid": tid},
    ).fetchone()

    away = db.execute(
        text(
            """
            SELECT
              COUNT(*) AS matches,
              SUM(CASE WHEN m.away_score > m.home_score THEN 1 ELSE 0 END) AS wins,
              COALESCE(SUM(m.away_score), 0) AS gf,
              COALESCE(SUM(m.home_score), 0) AS ga
            FROM matches m
            WHERE m.away_team_id = :tid
              AND m.home_score IS NOT NULL
            """
        ),
        {"tid": tid},
    ).fetchone()

    # Recent matches (latest first)
    recent_rows = db.execute(
        text(
            """
            SELECT m.id AS id,
                   m.match_date AS match_date,
                   c.name AS competition,
                   th.name AS home,
                   ta.name AS away,
                   m.home_score AS home_score,
                   m.away_score AS away_score
            FROM matches m
            JOIN teams th ON m.home_team_id = th.id
            JOIN teams ta ON m.away_team_id = ta.id
            LEFT JOIN competitions c ON m.competition_id = c.id
            WHERE (m.home_team_id = :tid OR m.away_team_id = :tid)
              AND m.match_date IS NOT NULL
            ORDER BY m.match_date DESC
            LIMIT 30
            """
        ),
        {"tid": tid},
    ).fetchall()

    def to_letter(row: dict[str, Any]) -> str:
        if row["home_score"] is None or row["away_score"] is None:
            return "?"
        is_home = row["home"] == name
        h, a = int(row["home_score"]), int(row["away_score"])
        if h == a:
            return "D"
        if (h > a and is_home) or (a > h and not is_home):
            return "W"
        return "L"

    form_rows = [
        {
            "home": r.home,
            "away": r.away,
            "home_score": r.home_score,
            "away_score": r.away_score,
        }
        for r in reversed(recent_rows)
    ]
    form_letters = [to_letter(r) for r in form_rows]
    form_last10 = "".join(form_letters[-10:]) if form_letters else None
    form_last5 = "".join(form_letters[-5:]) if form_letters else None

    stats: Optional[SeoTeamStats] = None
    if agg and agg.matches:
        stats = SeoTeamStats(
            matches=int(agg.matches or 0),
            wins=int(agg.wins or 0),
            draws=int(agg.draws or 0),
            losses=int(agg.losses or 0),
            goals_for=int(agg.gf or 0),
            goals_against=int(agg.ga or 0),
            home_matches=int(home.matches or 0),
            home_wins=int(home.wins or 0),
            home_goals_for=int(home.gf or 0),
            home_goals_against=int(home.ga or 0),
            away_matches=int(away.matches or 0),
            away_wins=int(away.wins or 0),
            away_goals_for=int(away.gf or 0),
            away_goals_against=int(away.ga or 0),
            elo=None,
            form_last5=form_last5,
            form_last10=form_last10,
        )

    recent: list[SeoRecentMatch] = [
        SeoRecentMatch(
            id=int(r.id) if r.id is not None else None,
            date=str(r.match_date) if r.match_date is not None else "",
            competition=r.competition,
            home=r.home,
            away=r.away,
            home_goals=int(r.home_score) if r.home_score is not None else None,
            away_goals=int(r.away_score) if r.away_score is not None else None,
        )
        for r in recent_rows
    ]

    # Common opponents
    opp_rows = db.execute(
        text(
            """
            SELECT opp.name AS name, COUNT(*) AS matches
            FROM matches m
            JOIN teams me ON me.id = :tid
            JOIN teams opp ON (opp.id = CASE WHEN m.home_team_id = :tid THEN m.away_team_id ELSE m.home_team_id END)
            WHERE m.home_team_id = :tid OR m.away_team_id = :tid
            GROUP BY opp.id
            ORDER BY matches DESC
            LIMIT 6
            """
        ),
        {"tid": tid},
    ).fetchall()
    common: list[SeoTeamCommonOpponent] = [
        SeoTeamCommonOpponent(name=r.name, slug=slugify_name(r.name), matches=int(r.matches))
        for r in opp_rows
    ]

    # Determine most common competition for the team
    comp_row = db.execute(
        text(
            """
            SELECT c.name AS name
            FROM matches m
            LEFT JOIN competitions c ON m.competition_id = c.id
            WHERE (m.home_team_id = :tid OR m.away_team_id = :tid)
            GROUP BY c.id
            ORDER BY COUNT(m.id) DESC
            LIMIT 1
            """
        ),
        {"tid": tid},
    ).fetchone()
    competition_name = comp_row.name if comp_row else None
    competition_slug = league_slug_from_name(competition_name) if competition_name else None

    seo_team = SeoTeam(
        slug=slugify_name(name),
        name=name,
        competition=competition_name,
        competition_slug=competition_slug,
        match_count=int(agg.matches) if agg and agg.matches else 0,
    )
    return SeoTeamDetail(
        team=seo_team, stats=stats, recent_matches=recent, common_opponents=common
    )


# ---------------------------------------------------------------------------
# Compare
# ---------------------------------------------------------------------------
def compare_teams(db: Session, home_slug: str, away_slug: str) -> Optional[SeoCompareResult]:
    if db is None:
        return None
    home = _resolve_team(db, home_slug)
    away = _resolve_team(db, away_slug)
    if not home or not away:
        return None
    h2h_rows = db.execute(
        text(
            """
            SELECT m.match_date AS match_date,
                   c.name AS competition,
                   th.name AS home,
                   ta.name AS away,
                   m.home_score AS home_score,
                   m.away_score AS away_score
            FROM matches m
            JOIN teams th ON m.home_team_id = th.id
            JOIN teams ta ON m.away_team_id = ta.id
            LEFT JOIN competitions c ON m.competition_id = c.id
            WHERE ((m.home_team_id = :hid AND m.away_team_id = :aid)
                OR (m.home_team_id = :aid AND m.away_team_id = :hid))
              AND m.home_score IS NOT NULL
              AND m.away_score IS NOT NULL
            ORDER BY m.match_date DESC
            LIMIT 50
            """
        ),
        {"hid": home["id"], "aid": away["id"]},
    ).fetchall()
    h2h: list[SeoH2HMatch] = [
        SeoH2HMatch(
            date=str(r.match_date) if r.match_date is not None else "",
            competition=r.competition,
            home=r.home,
            away=r.away,
            home_goals=int(r.home_score) if r.home_score is not None else None,
            away_goals=int(r.away_score) if r.away_score is not None else None,
        )
        for r in h2h_rows
    ]
    home_wins = draws = away_wins = 0
    for r in h2h_rows:
        h, a = int(r.home_score), int(r.away_score)
        if r.home == home["name"]:
            if h > a: home_wins += 1
            elif h == a: draws += 1
            else: away_wins += 1
        else:
            if h > a: away_wins += 1
            elif h == a: draws += 1
            else: home_wins += 1

    # Counts of matches each team has played in total
    def total_matches(tid: int) -> int:
        row = db.execute(
            text("SELECT COUNT(*) AS n FROM matches m WHERE m.home_team_id = :tid OR m.away_team_id = :tid"),
            {"tid": tid},
        ).fetchone()
        return int(row.n or 0)

    return SeoCompareResult(
        home=SeoCompareTeam(slug=home_slug, name=home["name"], matches=total_matches(home["id"])),
        away=SeoCompareTeam(slug=away_slug, name=away["name"], matches=total_matches(away["id"])),
        head_to_head=h2h,
        summary=SeoCompareSummary(
            home_wins=home_wins, draws=draws, away_wins=away_wins, total=len(h2h)
        ),
        available=len(h2h) > 0,
    )


# ---------------------------------------------------------------------------
# Matches
# ---------------------------------------------------------------------------
def list_recent_matches(
    db: Session, *, competition: Optional[str] = None, limit: int = 50
) -> SeoMatchList:
    if db is None:
        return SeoMatchList(items=[], total=0)
    where = ["m.match_date IS NOT NULL"]
    params: dict[str, Any] = {"limit": int(limit)}
    if competition:
        where.append("c.name = :competition")
        params["competition"] = competition
    rows = db.execute(
        text(
            f"""
            SELECT m.id AS id,
                   c.name AS competition,
                   m.match_date AS match_date,
                   th.name AS home,
                   ta.name AS away,
                   m.home_score AS home_score,
                   m.away_score AS away_score,
                   m.tournament_year AS year
            FROM matches m
            JOIN teams th ON m.home_team_id = th.id
            JOIN teams ta ON m.away_team_id = ta.id
            LEFT JOIN competitions c ON m.competition_id = c.id
            WHERE {' AND '.join(where)}
            ORDER BY m.match_date DESC
            LIMIT :limit
            """
        ),
        params,
    ).fetchall()
    items: list[SeoMatch] = []
    for r in rows:
        ds = str(r.match_date)[:10] if r.match_date else ""
        items.append(
            SeoMatch(
                id=int(r.id) if r.id is not None else None,
                date=str(r.match_date) if r.match_date is not None else "",
                competition=r.competition,
                home=r.home,
                home_slug=slugify_name(r.home),
                away=r.away,
                away_slug=slugify_name(r.away),
                home_goals=int(r.home_score) if r.home_score is not None else None,
                away_goals=int(r.away_score) if r.away_score is not None else None,
                status=None,
            )
        )
    return SeoMatchList(items=items, total=len(items))


def match_preview(db: Session, match_slug: str) -> Optional[SeoMatchPreview]:
    if db is None or not match_slug:
        return None
    parts = match_slug.split("-vs-")
    if len(parts) != 2:
        return None
    home_slug = parts[0]
    tail = parts[1]
    last_dash = tail.rfind("-")
    if last_dash > 0 and re.match(r"^\d{4}-\d{2}-\d{2}$", tail[last_dash + 1 :]):
        away_slug = tail[:last_dash]
        date_str = tail[last_dash + 1 :]
    else:
        away_slug = tail
        date_str = None

    home = _resolve_team(db, home_slug)
    away = _resolve_team(db, away_slug)
    if not home or not away:
        return None

    where = ["((m.home_team_id = :hid AND m.away_team_id = :aid) OR (m.home_team_id = :aid AND m.away_team_id = :hid))"]
    params: dict[str, Any] = {"hid": home["id"], "aid": away["id"]}
    if date_str:
        where.append("SUBSTR(m.match_date, 1, 10) = :ds")
        params["ds"] = date_str

    row = db.execute(
        text(
            f"""
            SELECT m.id AS id,
                   c.name AS competition,
                   m.match_date AS match_date,
                   th.name AS home,
                   ta.name AS away,
                   m.home_score AS home_score,
                   m.away_score AS away_score
            FROM matches m
            JOIN teams th ON m.home_team_id = th.id
            JOIN teams ta ON m.away_team_id = ta.id
            LEFT JOIN competitions c ON m.competition_id = c.id
            WHERE {' AND '.join(where)}
            ORDER BY m.match_date DESC
            LIMIT 1
            """
        ),
        params,
    ).fetchone()
    if not row:
        # No exact match. Build a minimal preview using the most recent
        # match between the two clubs (if any), otherwise null.
        all_row = db.execute(
            text(
                """
                SELECT m.id AS id,
                       c.name AS competition,
                       m.match_date AS match_date,
                       th.name AS home,
                       ta.name AS away,
                       m.home_score AS home_score,
                       m.away_score AS away_score
                FROM matches m
                JOIN teams th ON m.home_team_id = th.id
                JOIN teams ta ON m.away_team_id = ta.id
                LEFT JOIN competitions c ON m.competition_id = c.id
                WHERE (m.home_team_id = :hid AND m.away_team_id = :aid)
                   OR (m.home_team_id = :aid AND m.away_team_id = :hid)
                ORDER BY m.match_date DESC
                LIMIT 1
                """
            ),
            {"hid": home["id"], "aid": away["id"]},
        ).fetchone()
        if not all_row:
            return None
        row = all_row

    # Head-to-head (latest 20)
    h2h_rows = db.execute(
        text(
            """
            SELECT m.match_date AS match_date,
                   th.name AS home,
                   ta.name AS away,
                   m.home_score AS home_score,
                   m.away_score AS away_score
            FROM matches m
            JOIN teams th ON m.home_team_id = th.id
            JOIN teams ta ON m.away_team_id = ta.id
            WHERE (m.home_team_id = :hid AND m.away_team_id = :aid)
               OR (m.home_team_id = :aid AND m.away_team_id = :hid)
              AND m.home_score IS NOT NULL
            ORDER BY m.match_date DESC
            LIMIT 20
            """
        ),
        {"hid": home["id"], "aid": away["id"]},
    ).fetchall()
    h2h = [
        SeoH2HMatch(
            date=str(r.match_date) if r.match_date is not None else "",
            competition=row.competition,
            home=r.home,
            away=r.away,
            home_goals=int(r.home_score) if r.home_score is not None else None,
            away_goals=int(r.away_score) if r.away_score is not None else None,
        )
        for r in h2h_rows
    ]

    def recent(tid: int) -> list[SeoH2HMatch]:
        rs = db.execute(
            text(
                """
                SELECT m.match_date AS match_date,
                       th.name AS home,
                       ta.name AS away,
                       m.home_score AS home_score,
                       m.away_score AS away_score
                FROM matches m
                JOIN teams th ON m.home_team_id = th.id
                JOIN teams ta ON m.away_team_id = ta.id
                WHERE (m.home_team_id = :tid OR m.away_team_id = :tid)
                  AND m.home_score IS NOT NULL
                ORDER BY m.match_date DESC
                LIMIT 10
                """
            ),
            {"tid": tid},
        ).fetchall()
        return [
            SeoH2HMatch(
                date=str(r.match_date) if r.match_date is not None else "",
                competition=None,
                home=r.home,
                away=r.away,
                home_goals=int(r.home_score) if r.home_score is not None else None,
                away_goals=int(r.away_score) if r.away_score is not None else None,
            )
            for r in rs
        ]

    return SeoMatchPreview(
        match=SeoMatch(
            id=int(row.id) if row.id is not None else None,
            date=str(row.match_date) if row.match_date is not None else "",
            competition=row.competition,
            home=row.home,
            home_slug=home_slug,
            away=row.away,
            away_slug=away_slug,
            home_goals=int(row.home_score) if row.home_score is not None else None,
            away_goals=int(row.away_score) if row.away_score is not None else None,
            status=None,
        ),
        head_to_head=h2h,
        home_recent=recent(home["id"]),
        away_recent=recent(away["id"]),
        data_quality="ok" if row.home_score is not None else "scheduled",
    )


# ---------------------------------------------------------------------------
# World Cup
# ---------------------------------------------------------------------------
def list_worldcup(db: Session) -> SeoWorldcupList:
    if db is None:
        return SeoWorldcupList(items=[], total=0)
    rows = db.execute(
        text(
            """
            SELECT m.tournament_year AS year,
                   COUNT(m.id) AS match_count,
                   COALESCE(SUM(m.home_score + m.away_score), 0) AS goal_count
            FROM matches m
            WHERE m.tournament_year IS NOT NULL
            GROUP BY m.tournament_year
            ORDER BY m.tournament_year
            """
        )
    ).fetchall()

    # Champion heuristic: winner of the final (round = 'final' or 'Final').
    champ_rows = db.execute(
        text(
            """
            SELECT m.tournament_year AS year,
                   CASE WHEN m.home_score > m.away_score THEN th.name ELSE ta.name END AS champion
            FROM matches m
            JOIN teams th ON m.home_team_id = th.id
            JOIN teams ta ON m.away_team_id = ta.id
            WHERE m.tournament_year IS NOT NULL
              AND LOWER(IFNULL(m.round, '')) IN ('final', 'finals', 'final.')
              AND m.home_score IS NOT NULL
            """
        )
    ).fetchall()
    champ_map: dict[int, str] = {}
    for r in champ_rows:
        # pick first encountered champion per year
        champ_map.setdefault(int(r.year), r.champion)

    items: list[SeoWorldcup] = []
    for r in rows:
        year = int(r.year)
        has_results = int(r.goal_count or 0) > 0
        items.append(
            SeoWorldcup(
                year=year,
                match_count=int(r.match_count or 0),
                goal_count=int(r.goal_count or 0),
                has_knockout=False,
                champion=champ_map.get(year),
                has_results=has_results,
                host=None,
                note=None if has_results else "Schedule only",
            )
        )
    return SeoWorldcupList(items=items, total=len(items))


# ---------------------------------------------------------------------------
# Glossary / Guides (static mirror; the source of truth lives in
# frontend/lib/seo/{glossary,content}.ts so the SEO layer can render
# even when the API is offline. This endpoint exposes the titles
# only, so internal-link generation works without exposing the full
# article body via API.)
# ---------------------------------------------------------------------------
GLOSSARY_INDEX = [
    ("expected-goals-xg", "Expected Goals (xG)", "metric", "A statistical estimate of shot quality."),
    ("expected-threat-xt", "Expected Threat (xT)", "metric", "Pitch-control based action value."),
    ("elo-rating", "Elo Rating", "model", "A relative team skill rating updated after each match."),
    ("poisson-model", "Poisson Model", "model", "Each team's goals are modelled as Poisson draws."),
    ("dixon-coles-model", "Dixon-Coles Model", "model", "An adjustment to Poisson for low-scoring outcomes."),
    ("implied-probability", "Implied Probability", "market", "Probability implied by bookmaker odds."),
    ("overround", "Overround (Market Margin)", "market", "Sum of raw implied probabilities minus 1."),
    ("expected-value-ev", "Expected Value (EV)", "strategy", "Theoretical average return per unit staked."),
    ("kelly-criterion", "Kelly Criterion", "strategy", "Formula for theoretically optimal bet size."),
    ("brier-score", "Brier Score", "evaluation", "Mean squared error of probability predictions."),
    ("log-loss", "Log Loss", "evaluation", "Negative log probability of the actual outcome."),
    ("calibration", "Calibration", "evaluation", "Agreement between predicted and observed frequencies."),
    ("backtesting", "Backtesting", "strategy", "Walking through historical matches chronologically."),
    ("home-advantage", "Home Advantage", "football", "Empirical edge home teams enjoy."),
    ("clean-sheet", "Clean Sheet", "football", "A match in which a team concedes zero goals."),
    ("shot-conversion-rate", "Shot Conversion Rate", "metric", "Share of shots that result in a goal."),
]


def list_glossary() -> SeoGlossaryList:
    items = [
        SeoGlossaryEntry(slug=s, title=t, category=c, summary=sm)
        for (s, t, c, sm) in GLOSSARY_INDEX
    ]
    return SeoGlossaryList(items=items, total=len(items))


GUIDE_INDEX = [
    ("how-to-read-football-probabilities", "How to Read Football Match Probability Numbers", "fundamentals", "2026-04-01"),
    ("what-is-expected-goals-xg", "What is Expected Goals (xG) in Football?", "fundamentals", "2026-04-01"),
    ("how-poisson-model-works-in-football", "How the Poisson Model Works in Football", "models", "2026-04-01"),
    ("how-elo-ratings-work-in-football", "How Elo Ratings Work in Football", "models", "2026-04-01"),
    ("how-to-understand-implied-probability", "How to Understand Implied Probability", "fundamentals", "2026-04-01"),
    ("why-football-predictions-need-backtesting", "Why Football Predictions Need Backtesting", "evaluation", "2026-04-01"),
    ("how-to-avoid-data-leakage-in-sports-modeling", "How to Avoid Data Leakage in Sports Modelling", "process", "2026-04-01"),
    ("football-model-calibration-explained", "Football Model Calibration Explained", "evaluation", "2026-04-01"),
]


def list_guides() -> SeoGuideList:
    items = [
        SeoGuideEntry(slug=s, title=t, category=c, updated=u)
        for (s, t, c, u) in GUIDE_INDEX
    ]
    return SeoGuideList(items=items, total=len(items))
