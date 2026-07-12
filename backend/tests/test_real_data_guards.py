import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.enrichment import enrichment_storage
from app.models.state import predict_match
from app.schemas.prediction import PredictRequest
from pydantic import ValidationError
from scripts.purge_synthetic_enrichment import purge


@pytest.mark.parametrize("label", ["mock_feed", "fake-provider", "synthetic_xg", "demo"])
def test_enrichment_storage_rejects_synthetic_sources(label):
    with pytest.raises(ValueError, match="Refusing to persist"):
        enrichment_storage._require_real_rows(
            [{"provider": label, "source": label}], "odds"
        )


def test_prediction_inputs_are_matched_to_real_data_instead_of_rejected():
    result = predict_match(
        "Argentin",
        "France",
        "Premier League",
        match_date="not-a-date",
        model="made_up_model",
        use_cache=False,
    )

    assert "error" not in result
    assert result["home_team"] == "Argentina"
    assert result["competition"] == "World Cup"
    assert result["model"] == "adaptive_ensemble"
    assert len(result["input_corrections"]) == 4
    assert "home_win_probability" in result


def test_unmatchable_team_returns_real_candidates_not_default_elo():
    result = predict_match(
        "Completely Imaginary Club XYZ", "France", "World Cup", use_cache=False
    )

    assert "error" in result
    assert result.get("suggestions")
    assert "home_win_probability" not in result


@pytest.mark.parametrize(
    "payload",
    [
        {"competition": "World Cup", "home_team": "Argentina", "away_team": "Argentina"},
        {"competition": "   ", "home_team": "Argentina", "away_team": "France"},
    ],
)
def test_prediction_request_rejects_nonsensical_inputs(payload):
    with pytest.raises(ValidationError):
        PredictRequest(**payload)


def test_real_enrichment_upsert_is_committed(monkeypatch, tmp_path):
    db_path = tmp_path / "enrichment.sqlite"
    db_path.touch()
    monkeypatch.setattr(enrichment_storage, "DB_PATH", db_path)

    count = enrichment_storage.upsert_live_odds(
        [{
            "provider": "verified_api",
            "provider_match_id": "match-1",
            "competition": "World Cup",
            "match_date": "2026-07-20",
            "bookmaker": "Verified Book",
            "market_type": "1x2",
            "home_odds": 2.1,
            "draw_odds": 3.2,
            "away_odds": 3.6,
            "odds_timestamp": "2026-07-11T12:00:00Z",
            "source": "verified_api",
        }]
    )

    assert count == 1
    with closing(sqlite3.connect(db_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM live_odds").fetchone()[0] == 1


def test_purge_removes_only_synthetic_enrichment_rows():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "test.sqlite"
        with closing(sqlite3.connect(path)) as conn:
            with conn:
                for table in ("fixtures_enriched", "injuries", "lineups", "live_odds", "xg_stats"):
                    conn.execute(
                        f"CREATE TABLE {table} (id INTEGER PRIMARY KEY, provider TEXT, source TEXT)"
                    )
                    conn.execute(
                        f"INSERT INTO {table} (provider, source) VALUES ('real_api', 'verified')"
                    )
                    conn.execute(
                        f"INSERT INTO {table} (provider, source) VALUES ('mock_feed', 'mock_feed')"
                    )

        removed = purge(path)

        assert all(count == 1 for count in removed.values())
        with closing(sqlite3.connect(path)) as conn:
            for table in removed:
                rows = conn.execute(f"SELECT provider, source FROM {table}").fetchall()
                assert rows == [("real_api", "verified")]
