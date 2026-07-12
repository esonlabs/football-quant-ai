"""Schemas: column lists and SQLAlchemy ORM models.

Single source of truth for the standardised field set. Used by:
- fetchers (for column ordering when writing CSVs)
- build_database.py (for ORM models)
- generate_coverage_report.py (for the field coverage matrix)
"""
from __future__ import annotations

from datetime import datetime
from typing import List

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


# ---------------------------------------------------------------------------
# Standard column lists (order matters for CSV output)
# ---------------------------------------------------------------------------
WORLDCUP_SCHEMA: List[str] = [
    "competition",
    "season",
    "tournament_year",
    "round",
    "date",
    "home_team",
    "away_team",
    "home_score",
    "away_score",
    "full_time_result",
    "home_xg",
    "away_xg",
    "home_odds",
    "draw_odds",
    "away_odds",
    "stadium",
    "city",
    "country",
    "source",
    "data_quality",
    "created_at",
]

LEAGUE_SCHEMA: List[str] = [
    "competition",
    "country",
    "league_code",
    "season",
    "match_date",
    "home_team",
    "away_team",
    "home_score",
    "away_score",
    "full_time_result",
    "half_time_home_score",
    "half_time_away_score",
    "half_time_result",
    "home_shots",
    "away_shots",
    "home_shots_on_target",
    "away_shots_on_target",
    "home_corners",
    "away_corners",
    "home_fouls",
    "away_fouls",
    "home_yellow_cards",
    "away_yellow_cards",
    "home_red_cards",
    "away_red_cards",
    "home_xg",
    "away_xg",
    "home_elo",
    "away_elo",
    "home_odds",
    "draw_odds",
    "away_odds",
    "source",
    "data_quality",
    "created_at",
]

# The unified schema is the union of both; union preserves order.
STANDARD_MATCH_SCHEMA: List[str] = list(dict.fromkeys(WORLDCUP_SCHEMA + LEAGUE_SCHEMA))


# ---------------------------------------------------------------------------
# SQLAlchemy ORM
# ---------------------------------------------------------------------------
class Base(DeclarativeBase):
    pass


class Competition(Base):
    __tablename__ = "competitions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, unique=True, nullable=False)
    country = Column(String, nullable=True)
    league_code = Column(String, nullable=True)

    teams = relationship("Team", back_populates="competition", viewonly=True)


class Team(Base):
    __tablename__ = "teams"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, unique=True, nullable=False)
    # Optional: pin a team to a competition (e.g. to disambiguate two teams
    # called "United" in different leagues). Nullable so historic teams
    # from before coverage are still insertable.
    competition_id = Column(Integer, ForeignKey("competitions.id"), nullable=True)
    country = Column(String, nullable=True)

    competition = relationship("Competition", back_populates="teams")


class Match(Base):
    __tablename__ = "matches"

    id = Column(Integer, primary_key=True, autoincrement=True)
    competition_id = Column(Integer, ForeignKey("competitions.id"), nullable=True)
    season = Column(String, nullable=True)
    tournament_year = Column(Integer, nullable=True)
    round = Column(String, nullable=True)
    match_date = Column(Date, nullable=True)
    home_team_id = Column(Integer, ForeignKey("teams.id"), nullable=True)
    away_team_id = Column(Integer, ForeignKey("teams.id"), nullable=True)
    home_score = Column(Integer, nullable=True)
    away_score = Column(Integer, nullable=True)
    full_time_result = Column(String, nullable=True)
    half_time_home_score = Column(Integer, nullable=True)
    half_time_away_score = Column(Integer, nullable=True)
    half_time_result = Column(String, nullable=True)
    home_shots = Column(Integer, nullable=True)
    away_shots = Column(Integer, nullable=True)
    home_shots_on_target = Column(Integer, nullable=True)
    away_shots_on_target = Column(Integer, nullable=True)
    home_corners = Column(Integer, nullable=True)
    away_corners = Column(Integer, nullable=True)
    home_fouls = Column(Integer, nullable=True)
    away_fouls = Column(Integer, nullable=True)
    home_yellow_cards = Column(Integer, nullable=True)
    away_yellow_cards = Column(Integer, nullable=True)
    home_red_cards = Column(Integer, nullable=True)
    away_red_cards = Column(Integer, nullable=True)
    home_xg = Column(Float, nullable=True)
    away_xg = Column(Float, nullable=True)
    home_elo = Column(Float, nullable=True)
    away_elo = Column(Float, nullable=True)
    home_odds = Column(Float, nullable=True)
    draw_odds = Column(Float, nullable=True)
    away_odds = Column(Float, nullable=True)
    stadium = Column(String, nullable=True)
    city = Column(String, nullable=True)
    country = Column(String, nullable=True)
    source = Column(String, nullable=True)
    data_quality = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index("ix_match_date", "match_date"),
        Index("ix_competition_season", "competition_id", "season"),
    )


# Idempotent column migrations — applied to legacy DBs that pre-date a column.
ORM_COLUMN_MIGRATIONS: list[tuple[str, str, str]] = [
    # (table, column, ddl_type)
    ("matches", "home_elo", "FLOAT"),
    ("matches", "away_elo", "FLOAT"),
]


class CoverageLog(Base):
    __tablename__ = "coverage_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String, nullable=False)
    competition = Column(String, nullable=True)
    season = Column(String, nullable=True)
    status = Column(String, nullable=False)  # "ok" | "missing" | "failed" | "scheduled"
    fields_present = Column(Text, nullable=True)  # JSON-encoded list
    message = Column(Text, nullable=True)
    row_count = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


ALL_ORM_TABLES = [Competition, Team, Match, CoverageLog]
