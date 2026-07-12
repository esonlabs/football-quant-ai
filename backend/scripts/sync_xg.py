"""CLI: sync_xg (Phase 7)."""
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
log = get_logger("sync_xg")


def main() -> int:
    p = argparse.ArgumentParser(prog="sync_xg")
    p.add_argument("--provider", default="statsbomb",
                   help="支持 xG 的 provider（默认 statsbomb）")
    p.add_argument("--competition", default=None)
    p.add_argument("--season", default=None)
    p.add_argument("--date", default=None)
    args = p.parse_args()
    enrichment_storage.ensure_tables()
    prov = provider_registry.get_provider(args.provider)
    if prov is None or not prov.is_enabled():
        log.error("Provider %s unavailable", args.provider)
        return 2
    if not hasattr(prov, "get_xg"):
        log.error("Provider %s does not implement get_xg", args.provider)
        return 3
    fixtures = enrichment_storage.fetch_fixtures(
        competition=args.competition, season=args.season,
        match_date=args.date, limit=50,
    )
    if not fixtures:
        log.error("No fixtures available; sync fixtures first")
        return 4
    total = 0
    for r in fixtures:
        pmid = r.get("provider_match_id")
        if not pmid:
            continue
        res = prov.get_xg(pmid)
        if res.success and isinstance(res.data, list) and res.data:
            total += enrichment_storage.upsert_xg(res.data)
    print(f"Synced {total} xG rows from {args.provider}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
