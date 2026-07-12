"""Manual CSV provider (Phase 7).

Reads user-provided CSV files under `data/manual/` (configurable).
Returns rows already in the standard internal format. The data
importer script `backend/scripts/import_manual_csv.py` writes these
rows to the corresponding SQLite tables; the provider here is
read-only and reads from the same tables.

The provider is **always considered configured** because it is
self-hosted: the user "configures" it by dropping a CSV.
"""
from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Any, Optional

from .base_provider import (
    BaseFootballProvider,
    ProviderResult,
    env_str,
)
from .provider_mapper import (
    map_fixture,
    map_injury,
    map_lineup_player,
    map_live_odds,
    map_xg,
)
from .provider_rate_limit import cached_call

log = logging.getLogger(__name__)


# Map (data_type) → (table_name, mapper)
_TABLE_MAP = {
    "injuries": ("injuries", map_injury),
    "lineups": ("lineups", map_lineup_player),
    "odds": ("live_odds", map_live_odds),
    "xg": ("xg_stats", map_xg),
    "fixtures": ("fixtures_enriched", map_fixture),
}


class ManualCsvProvider(BaseFootballProvider):
    provider_name = "manual_csv"
    is_paid = False
    capabilities = ("fixtures", "match_detail", "injuries", "lineups", "odds", "xg")

    def __init__(self) -> None:
        super().__init__()
        # We don't read files here; the API/services layer queries
        # the SQLite tables directly. This provider is a thin
        # "presence" marker that lets the registry know manual CSV
        # data is potentially available.

    def is_configured(self) -> bool:
        return True  # always "configured" — actual data is in SQLite

    # All get_* methods fall back to the SQLite-backed manual
    # data via the enrichment services. We return an explicit
    # `provider_not_supported` so callers go through the
    # `manual_csv` provider's `enrichment_service` instead of
    # trying to call live CSV files at request time.
    @cached_call(endpoint="manual_fixtures", cost_estimate=0.0)
    def get_fixtures(
        self,
        competition: str,
        season: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        return ProviderResult(
            success=True,
            data=[],
            provider=self.provider_name,
            data_quality="empty",
            meta={"note": "manual_csv_uses_sqlite_tables"},
        )

    def get_match_detail(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return self.get_fixtures()

    def get_injuries(
        self,
        competition: str,
        season: Optional[str] = None,
        team: Optional[str] = None,
    ) -> ProviderResult:
        return ProviderResult(
            success=True,
            data=[],
            provider=self.provider_name,
            data_quality="empty",
            meta={"note": "manual_csv_uses_sqlite_tables"},
        )

    def get_lineups(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return ProviderResult(
            success=True,
            data=[],
            provider=self.provider_name,
            data_quality="empty",
            meta={"note": "manual_csv_uses_sqlite_tables"},
        )

    def get_odds(
        self,
        provider_match_id: Optional[str] = None,
        competition: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        return ProviderResult(
            success=True,
            data=[],
            provider=self.provider_name,
            data_quality="empty",
            meta={"note": "manual_csv_uses_sqlite_tables"},
        )

    def get_xg(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return ProviderResult(
            success=True,
            data=[],
            provider=self.provider_name,
            data_quality="empty",
            meta={"note": "manual_csv_uses_sqlite_tables"},
        )


# ---------------------------------------------------------------------------
# CSV reading helpers (used by import_manual_csv.py)
# ---------------------------------------------------------------------------
def read_csv(path: Path) -> list[dict[str, Any]]:
    """Read a UTF-8 CSV into a list of dicts (header-driven)."""
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Strip empty / whitespace-only keys
            cleaned = {k: (v if v not in (None, "") else None) for k, v in row.items() if k}
            rows.append(cleaned)
    return rows


def expected_columns(data_type: str) -> list[str]:
    """Return the canonical columns the importer expects."""
    if data_type == "injuries":
        return [
            "team", "player_name", "injury_type", "injury_reason",
            "status", "severity", "expected_return_date", "is_key_player",
            "match_date", "competition", "season",
        ]
    if data_type == "lineups":
        return [
            "match_id", "team", "player_name", "position",
            "shirt_number", "is_starting", "is_substitute",
            "formation", "competition", "season", "match_date",
        ]
    if data_type == "odds":
        return [
            "match_id", "bookmaker", "market_type",
            "home_odds", "draw_odds", "away_odds",
            "odds_timestamp", "competition", "season", "match_date",
        ]
    if data_type == "xg":
        return [
            "match_id", "home_team", "away_team",
            "home_xg", "away_xg", "home_np_xg", "away_np_xg",
            "competition", "season", "match_date",
        ]
    if data_type == "fixtures":
        return [
            "match_id", "competition", "season", "match_date", "kickoff_time",
            "home_team", "away_team", "home_score", "away_score",
            "match_status", "venue", "city", "country",
        ]
    return []
