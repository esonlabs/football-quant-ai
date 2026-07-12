from backend.scripts.update_worldcup_2026_results import _canonical_name, _score


def test_final_score_parser_ignores_penalty_shootout_detail() -> None:
    assert _score("1-1 (Egypt 4-2 on pens)") == (1, 1)


def test_world_cup_team_aliases_match_runtime_names() -> None:
    assert _canonical_name("USA") == "United States"
    assert _canonical_name("Turkiye") == "Turkey"
    assert _canonical_name("Curacao") == "Curaçao"
