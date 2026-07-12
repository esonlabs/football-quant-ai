import sys
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services import odds_comparison_service


class OddsComparisonServiceTest(unittest.TestCase):
    def test_live_provider_refresh_is_opt_in(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertFalse(odds_comparison_service._refresh_enabled())

    def test_normalizes_valid_bookmaker_rows(self):
        rows = [
            {
                "bookmaker": "MacauSlot",
                "provider": "macauslot",
                "home_odds": 2.1,
                "draw_odds": 3.4,
                "away_odds": 3.6,
                "odds_timestamp": "2026-06-17T00:00:00Z",
            },
            {
                "bookmaker": "BrokenBook",
                "provider": "manual",
                "home_odds": 1.0,
                "draw_odds": 3.2,
                "away_odds": 2.4,
            },
        ]

        out = odds_comparison_service.normalise_bookmaker_rows(
            rows,
            model_probabilities={"home": 0.5, "draw": 0.27, "away": 0.23},
        )

        self.assertEqual(len(out), 1)
        row = out[0]
        self.assertEqual(row["bookmaker"], "MacauSlot")
        self.assertEqual(row["provider"], "macauslot")
        self.assertAlmostEqual(row["home_odds"], 2.1)
        self.assertAlmostEqual(row["overround"], (1 / 2.1 + 1 / 3.4 + 1 / 3.6) - 1, places=6)
        self.assertAlmostEqual(
            row["edges"]["home"],
            0.5 - row["implied_probabilities"]["home"],
            places=6,
        )
        self.assertEqual(row["odds_timestamp"], "2026-06-17T00:00:00Z")

    def test_market_average_uses_valid_rows_only(self):
        rows = odds_comparison_service.normalise_bookmaker_rows(
            [
                {"bookmaker": "A", "home_odds": 2.0, "draw_odds": 3.0, "away_odds": 4.0},
                {"bookmaker": "B", "home_odds": 2.2, "draw_odds": 3.2, "away_odds": 3.8},
            ],
            model_probabilities={"home": 0.45, "draw": 0.3, "away": 0.25},
        )

        avg = odds_comparison_service.build_market_average(rows)

        self.assertIsNotNone(avg)
        self.assertEqual(avg["bookmaker"], "Market Average")
        self.assertAlmostEqual(avg["home_odds"], 2.1)
        self.assertAlmostEqual(avg["draw_odds"], 3.1)
        self.assertAlmostEqual(avg["away_odds"], 3.9)


if __name__ == "__main__":
    unittest.main()
