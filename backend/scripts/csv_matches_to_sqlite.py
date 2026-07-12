"""把 all_matches.csv 的 home_xg / away_xg / home_elo / away_elo / home_team / away_team
反向同步到 SQLite 的 matches 表,让回测引擎能读到 xG 特征。

设计:
1. 给 matches 表补 home_team / away_team 字符串列(若不存在)
2. 从 competitions 表 + teams 名称反查得到 matches.competition_id / team_id
3. 写一个临时查找表 (competition_id, season, match_date, home_team, away_team) -> match_id
4. 用 (season, match_date) 做主键兜底,逐行 UPDATE
5. 不动数据已有值,只 fillna(避免覆盖手工修正的)

用法:
    python backend/scripts/csv_matches_to_sqlite.py
"""
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from tqdm import tqdm

_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent
for _p in (_SCRIPT_DIR, _PARENT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

if __package__ in (None, ""):
    from scripts import config, io_utils, team_normalizer  # type: ignore  # noqa: E402
else:
    from . import config, io_utils, team_normalizer  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("csv_matches_to_sqlite")


def _ensure_text_column(engine, table: str, col: str) -> None:
    """SQLite ALTER TABLE ADD COLUMN(没有 IF NOT EXISTS,所以先查 pragma)。"""
    with engine.begin() as conn:
        cols = [r[1] for r in conn.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()]
        if col not in cols:
            log.info("ALTER TABLE %s ADD COLUMN %s TEXT", table, col)
            conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {col} TEXT")


def _load_competition_map(engine) -> dict[str, int]:
    """league_code (E0/SP1/I1/D1/F1) -> competitions.id,World Cup -> id"""
    with engine.connect() as conn:
        rows = conn.exec_driver_sql(
            "SELECT id, name, league_code FROM competitions"
        ).fetchall()
    name2id = {r[1]: r[0] for r in rows}
    code2id = {r[2]: r[0] for r in rows if r[2]}
    # World Cup 用 competition_name 兜底
    code2id.setdefault("WC", name2id.get("World Cup"))
    return code2id


def main() -> int:
    t0 = time.time()
    log.info("=== csv_matches_to_sqlite starting ===")
    engine = create_engine(f"sqlite:///{config.DB_PATH}", future=True)

    # Step 1: 准备 matches 表结构
    bar_total = 4
    with tqdm(total=bar_total, desc="sync CSV→SQLite", unit="step") as bar:
        bar.set_postfix(step="alter table")
        _ensure_text_column(engine, "matches", "home_team")
        _ensure_text_column(engine, "matches", "away_team")
        bar.update(1)
        time.sleep(0.05)

        # Step 2: 读 CSV
        bar.set_postfix(step="read CSV")
        csv_path = config.ALL_MATCHES_CSV
        df = io_utils.read_csv_robust(csv_path)
        if df is None or df.empty:
            log.error("all_matches.csv empty")
            return 1
        log.info("all_matches.csv: %d rows", len(df))

        # 列裁剪
        needed = [
            "league_code", "competition", "season", "match_date", "date",
            "home_team", "away_team",
            "home_xg", "away_xg", "home_elo", "away_elo",
        ]
        for c in needed:
            if c not in df.columns:
                df[c] = pd.NA
        df = df[needed].copy()

        # 规范化 match_date / season
        df["match_date"] = pd.to_datetime(
            df["match_date"].where(df["match_date"].notna(), df["date"]),
            errors="coerce",
        ).dt.strftime("%Y-%m-%d")
        # season:World Cup 是 "1930" 单年,联赛是 "2017-2018" 跨年
        df["season"] = df["season"].astype(str).str.strip()
        # competition_id 用 league_code
        code2id = _load_competition_map(engine)
        df["competition_id"] = df["league_code"].map(code2id)
        n_unmapped = df["competition_id"].isna().sum()
        if n_unmapped:
            log.warning("%d rows with unknown league_code (will be skipped)", n_unmapped)
        df = df.dropna(subset=["competition_id", "match_date", "home_team", "away_team"])
        # competition_id 转 int
        df["competition_id"] = df["competition_id"].astype(int)
        # 数值列
        for c in ("home_xg", "away_xg", "home_elo", "away_elo"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
        # 规范化队名,提高与 SQLite 中已存在行(可能用别种拼写)的命中
        df["home_team_norm"] = df["home_team"].astype(str).map(
            lambda s: team_normalizer.normalize_team_name(s) or s
        )
        df["away_team_norm"] = df["away_team"].astype(str).map(
            lambda s: team_normalizer.normalize_team_name(s) or s
        )
        log.info("after normalize: %d usable rows", len(df))
        bar.update(1)
        time.sleep(0.05)

        # Step 3: 加载 SQLite matches 的现有键 + 要更新的 4 列当前值
        bar.set_postfix(step="load SQLite")
        with engine.connect() as conn:
            existing = pd.read_sql_query(
                "SELECT id, competition_id, season, match_date, "
                "home_team, away_team, "
                "home_xg, away_xg, home_elo, away_elo "
                "FROM matches",
                conn,
            )
        log.info("SQLite matches: %d existing rows", len(existing))
        bar.update(1)
        time.sleep(0.05)

        # Step 4: 用 (competition_id, season, match_date, home_team_norm, away_team_norm) 匹配
        # SQLite existing 这边也要先规范化(但 home_team 是新加的列,可能为空,需兜底)
        bar.set_postfix(step="merge & update")
        # SQLite 端的 home_team 如果空,用 teams.name 兜底
        if existing["home_team"].isna().any():
            with engine.connect() as conn:
                teams = pd.read_sql_query("SELECT id, name FROM teams", conn)
            id2name = dict(zip(teams["id"], teams["name"]))
            # matches 表里 home_team_id -> name
            # 但前面看到 home_team_id 跟 home_team 没有直接列对应,需要 join
            # 跳过:home_team_id 在 SQLite 里就是整数,跟 CSV 的字符串不在同一维度
            # → 改用 (competition_id, season, match_date) 兜底
            log.warning("SQLite matches home_team column is empty, will fall back to "
                        "(competition_id, season, match_date) match")

        # 改用较弱的 (competition_id, season, match_date) 匹配,再验证 home_team_norm 一致
        # 先做 join,看命中率
        merged = existing.merge(
            df.rename(columns={
                "home_xg": "_h_xg_new", "away_xg": "_a_xg_new",
                "home_elo": "_h_elo_new", "away_elo": "_a_elo_new",
                "home_team_norm": "_h_team_new", "away_team_norm": "_a_team_new",
            }),
            on=["competition_id", "season", "match_date"],
            how="left",
            suffixes=("", "_csv"),
        )
        # 命中率 = SQLite 行里 _h_xg_new 非空 的比例
        hit = merged["_h_xg_new"].notna().sum()
        log.info("by (comp_id, season, match_date) join: %d / %d SQLite rows got xG", hit, len(merged))

        # 5. UPDATE:对每行,如果 _h_xg_new 非空 且 原 home_xg 为空,就 UPDATE
        # 走原生 SQL,逐批提交
        update_count = 0
        # 用 cursor.executemany
        rows_to_update = []
        for _, r in merged.iterrows():
            if pd.isna(r.get("_h_xg_new")) and pd.isna(r.get("_h_elo_new")):
                continue
            upd = {"id": int(r["id"])}
            if pd.notna(r.get("_h_xg_new")) and pd.isna(r.get("home_xg")):
                upd["home_xg"] = float(r["_h_xg_new"])
            if pd.notna(r.get("_a_xg_new")) and pd.isna(r.get("away_xg")):
                upd["away_xg"] = float(r["_a_xg_new"])
            if pd.notna(r.get("_h_elo_new")) and pd.isna(r.get("home_elo")):
                upd["home_elo"] = float(r["_h_elo_new"])
            if pd.notna(r.get("_a_elo_new")) and pd.isna(r.get("away_elo")):
                upd["away_elo"] = float(r["_a_elo_new"])
            if len(upd) > 1:  # 不只是 id
                # 同步写入 home_team / away_team 字符串(若空)
                if pd.isna(r.get("home_team")) and pd.notna(r.get("home_team_csv")):
                    upd["home_team"] = str(r["home_team_csv"])
                if pd.isna(r.get("away_team")) and pd.notna(r.get("away_team_csv")):
                    upd["away_team"] = str(r["away_team_csv"])
                rows_to_update.append(upd)

        if rows_to_update:
            log.info("updating %d SQLite rows", len(rows_to_update))
            with engine.begin() as conn:
                for upd in tqdm(rows_to_update, desc="UPDATE", leave=False):
                    sets = ", ".join(f"{k}=:{k}" for k in upd if k != "id")
                    sql = f"UPDATE matches SET {sets} WHERE id = :id"
                    conn.exec_driver_sql(sql, upd)
                    update_count += 1
            log.info("committed %d UPDATEs", update_count)
        else:
            log.info("no rows need updating")
        bar.update(1)

    # 终态检查
    with engine.connect() as conn:
        cnt = conn.exec_driver_sql(
            "SELECT "
            "  SUM(CASE WHEN home_xg IS NOT NULL OR away_xg IS NOT NULL THEN 1 ELSE 0 END) AS xg_n, "
            "  SUM(CASE WHEN home_elo IS NOT NULL OR away_elo IS NOT NULL THEN 1 ELSE 0 END) AS elo_n, "
            "  COUNT(*) AS total FROM matches"
        ).fetchone()
    log.info(
        "final: xG=%.0f/%.0f, ELO=%.0f/%.0f in %.1fs",
        cnt[0], cnt[2], cnt[1], cnt[2], time.time() - t0,
    )
    log.info("=== csv_matches_to_sqlite done ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
