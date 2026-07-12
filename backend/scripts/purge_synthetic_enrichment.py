"""Remove synthetic enrichment rows left by old development seed scripts."""
from __future__ import annotations

import sqlite3
import sys
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "football_quant_ai.sqlite"
TABLES = ("fixtures_enriched", "injuries", "lineups", "live_odds", "xg_stats")
PREFIXES = ("mock%", "fake%", "synthetic%", "demo%")


def purge(db_path: Path = DB_PATH) -> dict[str, int]:
    resolved = db_path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Database not found: {resolved}")
    removed: dict[str, int] = {}
    with closing(sqlite3.connect(resolved)) as conn:
        with conn:
            for table in TABLES:
                exists = conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
                ).fetchone()
                if not exists:
                    removed[table] = 0
                    continue
                clauses = " OR ".join(
                    ["LOWER(COALESCE(source, '')) LIKE ?", "LOWER(COALESCE(provider, '')) LIKE ?"]
                    * len(PREFIXES)
                )
                params = [prefix for prefix in PREFIXES for _ in range(2)]
                cursor = conn.execute(f"DELETE FROM {table} WHERE {clauses}", params)
                removed[table] = max(0, cursor.rowcount)
    return removed


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DB_PATH
    for table, count in purge(path).items():
        print(f"{table}: removed {count} synthetic rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
