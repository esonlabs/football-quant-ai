"""Deprecated synthetic-data script.

The previous implementation generated random injuries, lineups, xG and odds
and wrote them into production enrichment tables. That behavior is unsafe for
a real prediction system and has intentionally been disabled.

Use ``import_manual_csv.py`` with sourced data, or configure a real provider
and run ``run_enrichment_pipeline.py`` instead.
"""
from __future__ import annotations


def main() -> int:
    raise SystemExit(
        "Synthetic enrichment seeding is disabled. Import verified data with "
        "import_manual_csv.py or sync a configured provider."
    )


if __name__ == "__main__":
    main()

