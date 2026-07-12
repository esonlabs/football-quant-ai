"""命令行：运行一次回测并生成报告 (Phase 5)。

用法：

    cd football-quant-ai
    python backend/scripts/run_backtest.py \
        --competition "Premier League" \
        --season-start "2018-2019" \
        --season-end "2023-2024" \
        --models ensemble adaptive_ensemble \
        --min-training-matches 100 \
        --calibration none

回测结果会写入 SQLite 的 backtest_* 表，Markdown 报告输出到
data/processed/backtest_report.md。
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# Make `app.*` importable when this script is run directly.
BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.logging_config import configure_logging, get_logger  # noqa: E402
from app.db.database import get_session_local  # noqa: E402
from app.schemas.backtest import SUPPORTED_CALIBRATION_METHODS, SUPPORTED_MODELS, BacktestRunRequest  # noqa: E402
from app.services import backtest_service  # noqa: E402


configure_logging()
log = get_logger("run_backtest")


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="run_backtest",
        description=(
            "运行 Football Quant AI 的时间序列回测。每场预测只使用该比赛日期之前的数据，"
            "不存在未来数据泄漏。回测结果写入 SQLite，报告输出到 data/processed/backtest_report.md。"
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--competition", type=str, default=None,
                   help="赛事名，例如 'Premier League'")
    p.add_argument("--season-start", type=str, default=None,
                   help="起始赛季，例如 '2018-2019'")
    p.add_argument("--season-end", type=str, default=None,
                   help="结束赛季，例如 '2023-2024'")
    p.add_argument("--models", nargs="+", default=["ensemble", "adaptive_ensemble"],
                   help=f"参与回测的模型，支持：{', '.join(SUPPORTED_MODELS)}")
    p.add_argument("--min-training-matches", type=int, default=100,
                   help="最小训练样本数（每场预测时，赛前历史比赛至少需要多少场）")
    p.add_argument("--calibration", type=str, default="none",
                   choices=SUPPORTED_CALIBRATION_METHODS,
                   help="可选概率校准方法")
    p.add_argument("--calibration-train-fraction", type=float, default=0.5,
                   help="校准器训练集所占比例（按时间先后）")
    p.add_argument("--notes", type=str, default=None, help="可选备注")
    p.add_argument("--report-path", type=str, default=None,
                   help="自定义报告输出路径，默认 data/processed/backtest_report.md")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    # 必填项：competition / season-start / season-end
    missing = [
        name for name, val in (
            ("--competition", args.competition),
            ("--season-start", args.season_start),
            ("--season-end", args.season_end),
        ) if not val
    ]
    if missing:
        sys.stderr.write(
            "错误：缺少必填参数：" + ", ".join(missing) + "\n\n"
        )
        _build_arg_parser().print_help(sys.stderr)
        return 2
    factory = get_session_local()
    if factory is None:
        sys.stderr.write(
            "未检测到 SQLite 数据库。请先运行第一阶段的数据入库脚本生成 "
            "data/football_quant_ai.sqlite。\n"
        )
        return 3
    bad = [m for m in args.models if m not in SUPPORTED_MODELS]
    if bad:
        sys.stderr.write(f"不支持的模型: {bad}。可选：{SUPPORTED_MODELS}\n")
        return 2
    req = BacktestRunRequest(
        competition=args.competition,
        season_start=args.season_start,
        season_end=args.season_end,
        models=list(args.models),
        min_training_matches=int(args.min_training_matches),
        calibration_method=args.calibration,
        calibration_train_fraction=float(args.calibration_train_fraction),
        notes=args.notes,
    )
    db = factory()
    try:
        log.info(
            "Starting backtest: comp=%s seasons=%s..%s models=%s min_train=%d calibration=%s",
            req.competition, req.season_start, req.season_end,
            req.models, req.min_training_matches, req.calibration_method,
        )

        def _progress(done: int, total: int) -> None:
            log.info("Backtest progress: %d / %d", done, total)

        resp = backtest_service.run_backtest(db, req, progress_callback=_progress)
    except backtest_service.BacktestError as exc:
        sys.stderr.write(f"回测错误: {exc}\n")
        return 4
    except Exception as exc:  # noqa: BLE001
        log.exception("Unhandled error during backtest: %s", exc)
        sys.stderr.write(f"回测失败: {exc}\n")
        return 1
    finally:
        db.close()
    # 摘要输出
    print("\n========== 回测摘要 ==========")
    print(f"run_id          : {resp.run_id}")
    print(f"status          : {resp.status}")
    print(f"联赛            : {req.competition}")
    print(f"赛季范围        : {req.season_start} – {req.season_end}")
    print(f"模型            : {', '.join(req.models)}")
    print(f"校准            : {req.calibration_method}")
    print(f"候选比赛        : {resp.total_candidate_matches}")
    print(f"实际测试        : {resp.tested_matches}")
    print(f"跳过比赛        : {resp.skipped_matches}")
    print(f"Log Loss 最佳   : {resp.best_model_by_log_loss or '—'}")
    print(f"Accuracy 最佳   : {resp.best_model_by_accuracy or '—'}")
    print(f"Brier 最佳      : {resp.best_model_by_brier or '—'}")
    print(f"报告路径        : {resp.report_path or '—'}")
    print(f"免责声明        : {resp.disclaimer}")
    print("================================\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
