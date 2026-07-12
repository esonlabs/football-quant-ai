"""命令行：根据 SQLite 中已存储的赔率价值回测结果重新生成报告 (Phase 6)。

用法：

    cd football-quant-ai
    python backend/scripts/generate_value_report.py --run-id bt_20260607_001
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
log = get_logger("generate_value_report")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="generate_value_report")
    p.add_argument("--run-id", type=str, default=None)
    p.add_argument("--out", type=str, default=None)
    args = p.parse_args(argv)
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
            sys.stderr.write("未找到任何回测运行，请先运行 run_odds_backtest.py。\n")
            return 4
        md = backtest_service.get_report(db, run_id)
        if not md:
            sys.stderr.write(f"无法为 run_id = {run_id} 生成报告。\n")
            return 5
        out_path = Path(args.out) if args.out else (PROJECT_ROOT / "data" / "processed" / "value_report.md")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            "# Football Quant AI 赔率价值分析报告\n\n"
            f"> run_id = `{run_id}`\n\n"
            + md,
            encoding="utf-8",
        )
        print(f"报告已生成: {out_path}")
        print(f"对应 run_id: {run_id}")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
