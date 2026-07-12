import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services.match_service import _teams_from_worldcup_2026_json


class WorldCup2026TeamsTest(unittest.TestCase):
    def test_loads_only_real_2026_teams_from_structured_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "football.teams.json").write_text(
                json.dumps(
                    [
                        {"name_en": "Mexico", "groups": "A", "id": "1"},
                        {"name_en": "South Africa", "groups": "A", "id": "2"},
                        {"name_en": "(TBD-73)", "groups": "", "id": "999"},
                        {"name_en": "", "groups": "A", "id": "3"},
                    ]
                ),
                encoding="utf-8",
            )

            teams = _teams_from_worldcup_2026_json(root, limit=10)

        self.assertEqual([t["team"] for t in teams], ["Mexico", "South Africa"])
        self.assertEqual(teams[0]["competition"], "World Cup")
        self.assertEqual(teams[0]["season"], "2026")


if __name__ == "__main__":
    unittest.main()
