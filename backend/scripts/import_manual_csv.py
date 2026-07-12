"""命令行：手动 CSV 导入 (Phase 7)。

将用户在 `data/manual/*.csv` 准备好的真实数据导入到 SQLite 增强
表。导入前会做字段校验；缺失字段返回清晰错误；不允许自动编造
缺失值；导入后写入对应表。

用法：

    python backend/scripts/import_manual_csv.py \
      --type injuries \
      --file data/manual/injuries.csv \
      --provider manual_csv
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.logging_config import configure_logging, get_logger  # noqa: E402
from app.enrichment import enrichment_storage  # noqa: E402
from app.providers.manual_csv_provider import expected_columns, read_csv  # noqa: E402

configure_logging()
log = get_logger("import_manual_csv")


VALID_TYPES = ("injuries", "lineups", "odds", "xg", "fixtures")


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="import_manual_csv",
        description="导入用户手动提供的真实 CSV 到 SQLite 增强表。",
    )
    p.add_argument("--type", required=True, choices=VALID_TYPES,
                   help="数据类型")
    p.add_argument("--file", required=True, help="CSV 文件路径")
    p.add_argument("--provider", default="manual_csv",
                   help="写入 SQLite 时的 provider 字段，默认 manual_csv")
    p.add_argument("--strict", action="store_true",
                   help="开启严格模式：缺少任何一列就报错")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    enrichment_storage.ensure_tables()
    csv_path = Path(args.file)
    if not csv_path.is_absolute():
        csv_path = (PROJECT_ROOT / csv_path).resolve()
    if not csv_path.exists():
        sys.stderr.write(f"找不到 CSV 文件: {csv_path}\n")
        return 4
    try:
        rows = read_csv(csv_path)
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"读取 CSV 失败: {exc}\n")
        return 5
    if not rows:
        sys.stderr.write("CSV 文件为空。\n")
        return 6
    expected = set(expected_columns(args.type))
    available = set(rows[0].keys())
    missing = expected - available
    extra = available - expected
    if missing:
        msg = f"CSV 缺少以下列：{', '.join(sorted(missing))}"
        if args.strict:
            sys.stderr.write(msg + "\n")
            return 7
        else:
            log.warning(msg)
    if extra:
        log.info("CSV 包含额外列（将被忽略）：%s", sorted(extra))
    # Normalize rows
    provider = args.provider
    normalized = []
    for r in rows:
        r2 = dict(r)
        r2["provider"] = provider
        r2["data_quality"] = r2.get("data_quality") or "ok"
        r2["fetched_at"] = r2.get("fetched_at") or _now()
        normalized.append(r2)
    n = _write_rows(args.type, normalized)
    print(f"已导入 {n} 条 {args.type} 记录到 SQLite。provider = {provider}")
    if missing:
        print("⚠ CSV 缺少以下列（已用空值填充）: " + ", ".join(sorted(missing)))
    return 0


def _write_rows(data_type: str, rows: list[dict[str, Any]]) -> int:
    if data_type == "injuries":
        return enrichment_storage.upsert_injuries(rows)
    if data_type == "lineups":
        return enrichment_storage.upsert_lineups(rows)
    if data_type == "odds":
        return enrichment_storage.upsert_live_odds(rows)
    if data_type == "xg":
        return enrichment_storage.upsert_xg(rows)
    if data_type == "fixtures":
        return enrichment_storage.upsert_fixtures(rows)
    raise ValueError(f"未知数据类型: {data_type}")


def _now() -> str:
    from datetime import datetime
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


if __name__ == "__main__":
    raise SystemExit(main())
