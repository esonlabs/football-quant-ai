"""清理 worldcup_matches.csv 里 openfootball 老 schema 留下的污染行:
- away_team / home_team 含 'a.e.t.' / 'aet' 标签
- date 是 NaN 的(老 schema 不带 date)
- 重复行

清理策略:
- 对每行 (season, date, home_team),如果有 a.e.t. 污染 → 删该行
- 如果没 date(NaN) → 删该行
- 删完后用 (season, date, home_team) 严格去重,保留非污染行
- 同时清理 SQLite matches 表的 home_team/away_team='a.e.t.' 行(用 NULL 替代)

用法:
    python backend/scripts/cleanup_worldcup_pollution.py
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent
for _p in (_SCRIPT_DIR, _PARENT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

if __package__ in (None, ""):
    from scripts import config, io_utils  # type: ignore  # noqa: E402
else:
    from . import config, io_utils  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("cleanup_worldcup_pollution")


POLLUTION_TOKENS = ["a.e.t.", "aet", "after extra time", "after et"]


def _is_polluted(val) -> bool:
    if pd.isna(val):
        return False
    s = str(val).lower()
    return any(tok in s for tok in POLLUTION_TOKENS)


def main() -> int:
    csv_path = config.WORLDCUP_CSV
    if not csv_path.exists():
        log.error("worldcup CSV not found: %s", csv_path)
        return 1
    df = pd.read_csv(csv_path, low_memory=False)
    log.info("loaded %d rows from %s", len(df), csv_path)

    # 1) 找出污染行
    polluted_mask = (
        df["away_team"].apply(_is_polluted) |
        df["home_team"].apply(_is_polluted)
    )
    polluted = df[polluted_mask]
    log.info("polluted rows (a.e.t. in team names): %d", len(polluted))
    if len(polluted) > 0:
        log.info("  examples:\n%s",
                 polluted[["season", "date", "home_team", "away_team"]].head(10).to_string())

    # 2) 找出 NaN date 行
    nan_date_mask = df["date"].isna() | (df["date"].astype(str).str.strip() == "") | (df["date"].astype(str).str[:10] == "NaT")
    nan_date = df[nan_date_mask]
    log.info("rows with NaN/empty date: %d", len(nan_date))

    # 3) 删除
    cleaned = df[~(polluted_mask | nan_date_mask)].copy()
    log.info("after cleaning: %d rows (dropped %d)",
             len(cleaned), len(df) - len(cleaned))

    # 4) 严格去重
    before_dedup = len(cleaned)
    cleaned = cleaned.drop_duplicates(
        subset=["season", "date", "home_team", "away_team"], keep="last"
    )
    log.info("after dedup: %d (dropped %d)",
             len(cleaned), before_dedup - len(cleaned))

    # 5) 写出
    cleaned.to_csv(csv_path, index=False, encoding="utf-8-sig")
    log.info("Wrote %s (%d rows, %d cols)",
             csv_path, len(cleaned), len(cleaned.columns))

    # 6) 同步清 SQLite matches 表的污染行(away_team='a.e.t.' 等)
    engine = create_engine(f"sqlite:///{config.DB_PATH}", future=True)
    with engine.begin() as conn:
        res = conn.execute(text("""
            UPDATE matches
            SET home_team = CASE WHEN home_team = 'a.e.t.' OR home_team LIKE 'aet%' THEN NULL ELSE home_team END,
                away_team = CASE WHEN away_team = 'a.e.t.' OR away_team LIKE 'aet%' THEN NULL ELSE away_team END
            WHERE competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
              AND (home_team = 'a.e.t.' OR home_team LIKE 'aet%'
                   OR away_team = 'a.e.t.' OR away_team LIKE 'aet%')
        """))
        log.info("SQLite cleaned %d polluted rows", res.rowcount or 0)
    log.info("=== cleanup done ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
