"""把 data/raw/worldcup/<YEAR>.json 全部载入,补齐漏掉的届到
data/processed/worldcup_matches.csv。

设计:
- 复用 fetch_worldcup_data.py 的 JSON 解析逻辑(但从本地读)
- 解析老 openfootball schema(1930-1950):team1/team2/score.ft/date
- 解析新 schema(1954+):team1/team2/score.ft/group/round/date
- 解析 round 为 stage 阶段标签(Group A / Round of 16 / Quarter-finals / ...)
- 跟现有 worldcup_matches.csv merge:保留已存在行,补缺

用法:
    python backend/scripts/fix_worldcup_gaps.py
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any, Optional

import pandas as pd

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
log = logging.getLogger("fix_worldcup_gaps")

# ---------------------------------------------------------------------------
# Stage 解析:把 round / group / matchday 字段映射成统一 stage 标签
# ---------------------------------------------------------------------------
_KNOWN_STAGES: list[str] = [
    "Group A", "Group B", "Group C", "Group D", "Group E", "Group F",
    "Group G", "Group H", "Group I", "Group J", "Group K", "Group L",
    "Round of 16", "Quarter-finals", "Semi-finals", "Third-place",
    "Final", "Play-off", "Play-off for third place",
]


def _parse_stage(m: dict[str, Any]) -> str:
    """从 openfootball JSON 解析成 stage 标签。"""
    # 优先 group(1954+ 有)
    grp = m.get("group") or m.get("group_letter")
    if grp and isinstance(grp, str):
        # 已经是 "Group A" 形式
        if grp.startswith("Group"):
            return grp
        # 否则当成字母
        return f"Group {grp}"
    # 否则解析 round
    rnd = (m.get("round") or "").strip()
    low = rnd.lower()
    if "group" in low:
        # "Group 1" / "Group A" — 字母缺失
        # 取 round 末字符
        return rnd
    if "16" in rnd or "round of 16" in low or "round-of-16" in low:
        return "Round of 16"
    if "quarter" in low:
        return "Quarter-finals"
    if "semi" in low:
        return "Semi-finals"
    if "third" in low or "play-off for third" in low or "third place" in low:
        return "Third-place"
    if "final" in low:
        return "Final"
    if "play-off" in low or "playoff" in low:
        return "Play-off"
    return rnd or "Unknown"


# ---------------------------------------------------------------------------
# JSON → 标准化 row dict
# ---------------------------------------------------------------------------
def _parse_match(m: dict[str, Any], year: int) -> Optional[dict[str, Any]]:
    """把 openfootball 单场比赛 dict 转标准 row。None = 跳过(缺关键字段)。"""
    # 球队名(老 schema 用 team1/team2,新 schema 同样)
    h = m.get("team1") or m.get("home_team")
    a = m.get("team2") or m.get("away_team")
    if not h or not a:
        return None
    # 比分
    score = m.get("score") or {}
    ft = score.get("ft") if isinstance(score, dict) else None
    if ft and len(ft) >= 2 and ft[0] is not None and ft[1] is not None:
        try:
            hs = int(ft[0]); as_ = int(ft[1])
            if hs > as_:
                result = "H"
            elif hs < as_:
                result = "A"
            else:
                result = "D"
        except (TypeError, ValueError):
            hs = as_ = None
            result = None
    else:
        hs = as_ = None
        result = None  # 未踢
    # 日期
    date = m.get("date") or m.get("date1") or m.get("date_utc")
    # 时间 / 地点
    time = m.get("time") or m.get("time_utc")
    stadium = m.get("ground") or m.get("stadium")
    city = m.get("city")
    country = m.get("country")
    # round / group → stage
    stage = _parse_stage(m)
    # round 字符串(原样保留)
    round_str = m.get("round") or stage
    return {
        "competition": "World Cup",
        "season": str(year),
        "tournament_year": year,
        "round": round_str,
        "stage": stage,
        "date": date,
        "match_date": date,  # 跟 league 一致
        "home_team": h,
        "away_team": a,
        "home_score": hs,
        "away_score": as_,
        "full_time_result": result,
        "stadium": stadium,
        "city": city,
        "country": country,
        "source": "openfootball_worldcup_repo",
    }


def _load_local_year(year: int) -> list[dict[str, Any]]:
    """从 data/raw/worldcup/<year>.json 读 + 解析,返回 row dicts。"""
    p = config.RAW_WORLDCUP_DIR / f"{year}.json"
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        log.warning("parse %s failed: %s", p.name, exc)
        return []
    matches = data.get("matches", []) if isinstance(data, dict) else []
    rows: list[dict[str, Any]] = []
    for m in matches:
        r = _parse_match(m, year)
        if r is not None:
            rows.append(r)
    return rows


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    log.info("=== fix_worldcup_gaps starting ===")
    raw_dir = config.RAW_WORLDCUP_DIR
    if not raw_dir.exists():
        log.error("raw worldcup dir not found: %s", raw_dir)
        return 1

    # 1) 扫所有 <year>.json
    year_files = sorted(raw_dir.glob("[0-9][0-9][0-9][0-9].json"))
    log.info("found %d year JSONs in %s", len(year_files), raw_dir)
    if not year_files:
        return 0

    all_rows: list[dict[str, Any]] = []
    for p in year_files:
        year = int(p.stem)
        rows = _load_local_year(year)
        log.info("  %d: %d matches", year, len(rows))
        all_rows.extend(rows)

    if not all_rows:
        log.warning("no rows parsed from any JSON")
        return 0

    new_df = pd.DataFrame(all_rows)
    # 标准化 date:openfootball 老 schema 1930-1950 经常没 date,留空
    new_df["date"] = new_df["date"].astype(str).str[:10]
    new_df.loc[new_df["date"].isin(["nan", "NaT", "None", ""]), "date"] = pd.NA
    new_df["match_date"] = new_df["date"]
    log.info("parsed %d total rows from %d years", len(new_df), len(year_files))

    # 2) 跟现有 worldcup_matches.csv merge
    out_csv = config.WORLDCUP_CSV
    if out_csv.exists():
        old = io_utils.read_csv_robust(out_csv)
        if old is None or old.empty:
            old = pd.DataFrame()
    else:
        old = pd.DataFrame()
    log.info("existing worldcup_matches.csv: %d rows", len(old))

    # 列对齐(以 new_df 为主,补齐旧表里 new_df 没有的列)
    for c in new_df.columns:
        if c not in old.columns:
            old[c] = pd.NA
    for c in old.columns:
        if c not in new_df.columns:
            new_df[c] = pd.NA
    # 同 (date, home_team, away_team) 视为同一场,新版覆盖
    key = ["date", "home_team", "away_team"]
    if all(c in new_df.columns for c in key):
        # 把没有 date 的 new_df 单独保留(避免覆盖)
        new_with_date = new_df.dropna(subset=["date"])
        new_no_date = new_df[new_df["date"].isna()]
        if not old.empty and not new_with_date.empty:
            # 合并键列类型
            for c in key:
                if c in old.columns:
                    old[c] = old[c].astype(str)
                new_with_date[c] = new_with_date[c].astype(str)
            old_idx = old.set_index(key).index
            new_keys = new_with_date.set_index(key).index
            overlap = old_idx.intersection(new_keys)
            if len(overlap) > 0:
                log.info("  dropping %d old rows that have new equivalents", len(overlap))
                old = old[~old.set_index(key).index.isin(overlap)].reset_index(drop=True)
        combined = pd.concat([old, new_with_date, new_no_date], ignore_index=True)
    else:
        combined = pd.concat([old, new_df], ignore_index=True)
    # 去重
    before_dedup = len(combined)
    combined = combined.drop_duplicates(subset=["date", "home_team", "away_team"], keep="last")
    log.info("after dedup: %d (dropped %d)", len(combined), before_dedup - len(combined))

    # 写出
    io_utils.ensure_dir(out_csv.parent)
    combined.to_csv(out_csv, index=False, encoding="utf-8-sig")
    log.info("Wrote %s (%d rows, %d cols)", out_csv, len(combined), len(combined.columns))

    # 3) 也同步把 1954-2002 的 11 届提交到 SQLite matches 表
    from sqlalchemy import create_engine, text
    from datetime import datetime
    engine = create_engine(f"sqlite:///{config.DB_PATH}", future=True)
    wc_id = _get_or_create_worldcup_competition(engine)
    now = datetime.utcnow().isoformat(timespec="seconds")
    # 只补 1954-1990 + 1998 + 2002 共 12 届(其他届本来就齐了)
    target_years = (1954, 1958, 1962, 1966, 1970, 1974, 1978, 1982, 1986, 1990, 1998, 2002)
    inserted = 0
    # 单连接,先清后插,避免嵌套事务
    with engine.connect() as conn:
        trans = conn.begin()
        try:
            for year in target_years:
                conn.execute(text("""
                    DELETE FROM matches
                    WHERE competition_id = :cid
                      AND season = :yr
                      AND source = 'openfootball_worldcup_repo'
                """), {"cid": wc_id, "yr": str(year)})
            for _, r in combined.iterrows():
                if r.get("competition") != "World Cup":
                    continue
                yr = str(r.get("season", "")).strip()
                try:
                    yr_int = int(yr)
                except (TypeError, ValueError):
                    continue
                if yr_int not in target_years:
                    continue
                date_v = r.get("date")
                if pd.isna(date_v) or not date_v:
                    continue
                conn.execute(text("""
                    INSERT INTO matches (
                        competition_id, season, tournament_year, match_date,
                        home_team, away_team, home_score, away_score, full_time_result,
                        source, created_at
                    ) VALUES (
                        :cid, :season, :ty, :md, :ht, :at, :hs, :as, :res,
                        'openfootball_worldcup_repo', :now
                    )
                """), {
                    "cid": wc_id, "season": yr, "ty": yr_int,
                    "md": str(date_v)[:10],
                    "ht": r.get("home_team"), "at": r.get("away_team"),
                    "hs": r.get("home_score"), "as": r.get("away_score"),
                    "res": r.get("full_time_result"),
                    "now": now,
                })
                inserted += 1
            trans.commit()
        except Exception:
            trans.rollback()
            raise
    log.info("inserted %d new worldcup rows into SQLite matches", inserted)

    # 4) UPDATE 2006+ 老 NULL home_team / away_team / stage 字段
    # 早期入库的 openfootball 行 home_team 列是 NULL,只填了 home_team_id 整数
    # 用 combined 的新解析数据反向 join 回填
    updated_team = 0
    updated_stage = 0
    with engine.connect() as conn:
        for _, r in combined.iterrows():
            if r.get("competition") != "World Cup":
                continue
            yr = str(r.get("season", "")).strip()
            try:
                yr_int = int(yr)
            except (TypeError, ValueError):
                continue
            date_v = r.get("date")
            if pd.isna(date_v) or not date_v:
                continue
            # 用 (date, season) 找行,因为 home_team 是 NULL 无法 join
            res = conn.execute(text("""
                UPDATE matches
                SET home_team = COALESCE(NULLIF(:ht, ''), home_team),
                    away_team = COALESCE(NULLIF(:at, ''), away_team),
                    stage = COALESCE(NULLIF(:stage, ''), stage)
                WHERE competition_id = :cid
                  AND season = :yr
                  AND match_date = :md
                  AND (home_team IS NULL OR away_team IS NULL OR stage = '')
            """), {
                "cid": wc_id, "yr": yr, "md": str(date_v)[:10],
                "ht": str(r.get("home_team") or ""),
                "at": str(r.get("away_team") or ""),
                "stage": str(r.get("stage") or ""),
            })
            if res.rowcount and res.rowcount > 0:
                updated_team += res.rowcount
        # 也补下 stage 单独(老 openfootball round="Matchday 1",不在前面 round 行的 stage 解析)
        # 已经在循环里 UPDATE 进去了,不需要再单独跑
    log.info("backfilled home_team/away_team/stage for %d SQLite rows", updated_team)
    log.info("=== fix_worldcup_gaps done ===")
    return 0


def _get_or_create_worldcup_competition(engine) -> int:
    """找 competitions 表里 World Cup 的 id,没有则创建。"""
    from sqlalchemy import text
    with engine.begin() as conn:
        row = conn.execute(text("SELECT id FROM competitions WHERE name = 'World Cup'")).fetchone()
        if row:
            return int(row[0])
        cur_id = conn.execute(text("""
            INSERT INTO competitions (name, country, league_code) VALUES ('World Cup', '', NULL)
        """)).lastrowid
        return int(cur_id)


if __name__ == "__main__":
    sys.exit(main())
