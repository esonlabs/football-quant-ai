"""CLI: sync_injuries (Phase 7)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.logging_config import configure_logging, get_logger  # noqa: E402
from app.enrichment import enrichment_storage  # noqa: E402
from app.providers import provider_registry  # noqa: E402

configure_logging()
log = get_logger("sync_injuries")


def main() -> int:
    p = argparse.ArgumentParser(prog="sync_injuries")
    p.add_argument("--provider", required=True)
    p.add_argument("--competition", required=True)
    p.add_argument("--season", default=None)
    p.add_argument("--team", default=None)
    args = p.parse_args()
    enrichment_storage.ensure_tables()
    prov = provider_registry.get_provider(args.provider)
    if prov is None or not prov.is_enabled():
        log.error("Provider %s unavailable", args.provider)
        return 2
    res = prov.get_injuries(
        competition=args.competition, season=args.season, team=args.team,
    )
    if not res.success or not isinstance(res.data, list):
        log.error("Provider returned error: %s", res.error)
        return 3
    n = enrichment_storage.upsert_injuries(res.data)
    print(f"Synced {n} injuries from {args.provider} (cached={res.cached}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
