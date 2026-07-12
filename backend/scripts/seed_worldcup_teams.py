"""给 SQLite teams 表补 23 届 World Cup 出场过的所有球队。

现状:
- teams 表 381 队,competition_id 全是 NULL(1930 那 24 队)
- matches 表 2006+ 球队不在 teams 里(老 rows 用了 home_team_id 整数,2010+ 完全没 teams)

策略:
- 扫 matches WHERE competition_id=1 取所有 distinct (home_team, away_team)
- normalize_team_name 规范化
- 已有则跳过,没有则 INSERT(不填 competition_id,跟现有 1930 队保持一致)
- 然后把 2006+ matches 的 home_team_id 指向新插入的 teams

用法:
    python backend/scripts/seed_worldcup_teams.py
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent
for _p in (_SCRIPT_DIR, _PARENT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

if __package__ in (None, ""):
    from scripts import config  # type: ignore  # noqa: E402
    from app.utils.team_normalizer import normalize_team_name
else:
    from . import config  # noqa: E402
    from app.utils.team_normalizer import normalize_team_name

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("seed_worldcup_teams")


def main() -> int:
    engine = create_engine(f"sqlite:///{config.DB_PATH}", future=True)
    inserted = 0
    with engine.begin() as conn:
        # 1) 扫 World Cup 所有 distinct 球队名
        rows = conn.execute(text("""
            SELECT DISTINCT home_team AS t FROM matches
            WHERE competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
              AND home_team IS NOT NULL
            UNION
            SELECT DISTINCT away_team AS t FROM matches
            WHERE competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
              AND away_team IS NOT NULL
        """)).fetchall()
        all_teams = {r[0] for r in rows if r[0]}
        log.info("found %d distinct WC team names in matches", len(all_teams))

        # 2) 扫 teams 表里 normalized 已有的名字
        existing = conn.execute(text("SELECT id, name FROM teams")).fetchall()
        norm_to_id: dict[str, int] = {}
        for r in existing:
            norm = normalize_team_name(r[1]) or r[1]
            norm_to_id.setdefault(norm, r[0])

        # 3) 插入缺失的
        for name in sorted(all_teams):
            norm = normalize_team_name(name) or name
            if norm in norm_to_id:
                continue
            cur_id = conn.execute(text("""
                INSERT INTO teams (name, competition_id, country) VALUES (:n, NULL, '')
            """), {"n": name}).lastrowid
            norm_to_id[norm] = cur_id
            inserted += 1
        log.info("inserted %d new teams into teams table", inserted)

        # 4) 修 matches 的 home_team_id / away_team_id(World Cup 行的)
        # 用 name → id 映射反向 UPDATE
        updated = 0
        for r in conn.execute(text("""
            SELECT id, home_team, away_team FROM matches
            WHERE competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
              AND (home_team_id IS NULL OR away_team_id IS NULL)
        """)).fetchall():
            mid, ht, at = r[0], r[1], r[2]
            if not ht or not at:
                continue
            ht_id = norm_to_id.get(normalize_team_name(ht) or ht)
            at_id = norm_to_id.get(normalize_team_name(at) or at)
            if ht_id and at_id:
                conn.execute(text("""
                    UPDATE matches SET home_team_id = :ht, away_team_id = :at
                    WHERE id = :mid
                """), {"ht": ht_id, "at": at_id, "mid": mid})
                updated += 1
        log.info("updated %d World Cup matches with home_team_id / away_team_id", updated)

    log.info("=== seed_worldcup_teams done: %d teams inserted ===", inserted)
    return 0


if __name__ == "__main__":
    sys.exit(main())
