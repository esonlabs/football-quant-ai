import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services.prediction_service import _compute_score_projection_from_matches


class ScoreProjectionTests(unittest.TestCase):
    def test_uses_historical_goal_strengths_not_win_probability_shortcut(self):
        matches = []
        for idx in range(24):
            matches.append(
                {
                    "match_date": f"2025-01-{idx + 1:02d}",
                    "home_team": "Alpha FC",
                    "away_team": f"Visitor {idx}",
                    "home_score": 3,
                    "away_score": 0,
                }
            )
            matches.append(
                {
                    "match_date": f"2025-02-{idx + 1:02d}",
                    "home_team": f"Host {idx}",
                    "away_team": "Beta FC",
                    "home_score": 2,
                    "away_score": 0,
                }
            )

        projection = _compute_score_projection_from_matches(
            matches,
            home_team="Alpha FC",
            away_team="Beta FC",
            max_goals=6,
        )

        self.assertGreater(projection["expected_goals_home"], 2.0)
        self.assertLess(projection["expected_goals_away"], 0.8)
        self.assertIn(projection["top_scores"][0]["score"], {"2-0", "3-0"})
        probabilities = [item["probability"] for item in projection["top_scores"]]
        self.assertEqual(probabilities, sorted(probabilities, reverse=True))
        self.assertTrue(all(probability > 0 for probability in probabilities))


if __name__ == "__main__":
    unittest.main()
