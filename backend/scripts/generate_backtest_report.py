"""命令行：仅根据已写入 SQLite 的回测结果重新生成 Markdown 报告 (Phase 5)。

用法：

    cd football-quant-ai
    python backend/scripts/generate_backtest_report.py --run-id bt_20260607_001
    # 不传 --run-id 时使用最近一次完成的回测
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.logging_config import configure_logging, get_logger  # noqa: E402
from app.db.database import get_session_local  # noqa: E402
from app.services import backtest_service  # noqa: E402

configure_logging()
log = get_logger("generate_backtest_report")


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="generate_backtest_report",
        description="根据 SQLite 中已存储的回测结果重新生成 Markdown 报告。",
    )
    p.add_argument("--run-id", type=str, default=None,
                   help="指定 run_id；不传时使用最近一次 completed 的回测。")
    p.add_argument("--out", type=str, default=None,
                   help="输出路径；不传时使用 data/processed/backtest_report.md。")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    factory = get_session_local()
    if factory is None:
        sys.stderr.write("未检测到 SQLite 数据库。\n")
        return 3
    db = factory()
    try:
        run_id = args.run_id
        if not run_id:
            runs = backtest_service.list_runs(db, limit=50)
            for r in runs:
                if r.get("status") == "completed":
                    run_id = r["run_id"]
                    break
            if not run_id and runs:
                run_id = runs[0]["run_id"]
        if not run_id:
            sys.stderr.write("未找到任何回测运行，请先运行 run_backtest.py。\n")
            return 4
        log.info("Generating report for run_id = %s", run_id)
        md = backtest_service.get_report(db, run_id)
        if not md:
            sys.stderr.write(f"无法为 run_id = {run_id} 生成报告。\n")
            return 5
        out_path = args.out or str(PROJECT_ROOT / "data" / "processed" / "backtest_report.md")
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_text(md, encoding="utf-8")
        print(f"报告已生成: {out_path}")
        print(f"对应 run_id: {run_id}")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
