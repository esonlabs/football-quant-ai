"""从 data/raw/worldcup/<year>.json 合并成 data/raw/worldcup/worldcup.json
(主汇总,内嵌 years → matches 数组)。用于替代缺失的 master JSON。
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent
for _p in (_SCRIPT_DIR, _PARENT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

if __package__ in (None, ""):
    from scripts import config  # type: ignore  # noqa: E402
else:
    from . import config  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("merge_worldcup_master")


def main() -> int:
    raw = config.RAW_WORLDCUP_DIR
    if not raw.exists():
        log.error("raw dir not found: %s", raw)
        return 1

    out: dict[str, list[dict]] = {}
    total = 0
    for p in sorted(raw.glob("[0-9][0-9][0-9][0-9].json")):
        try:
            year = int(p.stem)
            data = json.loads(p.read_text(encoding="utf-8"))
            matches = data.get("matches", []) if isinstance(data, dict) else []
            # 每条加 year 字段
            for m in matches:
                m["_year"] = year
            out[str(year)] = matches
            total += len(matches)
        except Exception as exc:  # noqa: BLE001
            log.warning("parse %s failed: %s", p.name, exc)

    master = {
        "name": "World Cup (merged master)",
        "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "source": "merged from openfootball/worldcup.json per-year files",
        "total_matches": total,
        "years": out,  # 形如 {"1930": [...matches], "1954": [...], ...}
    }
    target = raw / "worldcup.json"
    target.write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Wrote %s (%.1f KB, %d matches across %d years)",
             target, target.stat().st_size / 1024, total, len(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
