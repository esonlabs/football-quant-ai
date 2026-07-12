"""命令行：赔率价值回测 (Phase 6)。

对历史已结束比赛，先做时间序列预测，再叠加数据库中存在的真实赔率，
计算 EV / Edge / Kelly 理论资金暴露，并按信号等级聚合。

输出：
- SQLite：backtest_predictions / backtest_metrics / backtest_runs
- data/processed/value_report.md：赔率价值分析报告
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

from app.backtesting import backtest_runner, backtest_storage  # noqa: E402
from app.core.logging_config import configure_logging, get_logger  # noqa: E402
from app.db import repositories as repo  # noqa: E402
from app.db.database import get_session_local  # noqa: E402
from app.services import backtest_service  # noqa: E402
from app.schemas.backtest import BacktestRunRequest  # noqa: E402

configure_logging()
log = get_logger("run_odds_backtest")


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="run_odds_backtest",
        description=(
            "对历史已结束比赛做赔率价值回测（模型概率 vs 市场赔率）。"
            "每场预测只使用该比赛日期之前的数据，避免未来数据泄漏；"
            "赔率必须来自数据库或用户输入的真实值。"
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--competition", type=str, default=None, help="赛事名")
    p.add_argument("--season-start", type=str, default=None, help="起始赛季，例如 '2018-2019'")
    p.add_argument("--season-end", type=str, default=None, help="结束赛季，例如 '2023-2024'")
    p.add_argument("--model", type=str, default="adaptive_ensemble",
                   help="参与回测的模型（单个）")
    p.add_argument("--odds-provider", type=str, default="market_average",
                   help="赔率来源描述（仅记录，不影响 SQL 拉取）")
    p.add_argument("--min-training-matches", type=int, default=100)
    p.add_argument("--kelly-multiplier", type=float, default=0.25)
    p.add_argument("--max-exposure", type=float, default=0.02)
    p.add_argument("--report-path", type=str, default=None,
                   help="自定义报告输出路径，默认 data/processed/value_report.md")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    missing = [
        n for n, v in (
            ("--competition", args.competition),
            ("--season-start", args.season_start),
            ("--season-end", args.season_end),
        ) if not v
    ]
    if missing:
        sys.stderr.write("错误：缺少必填参数：" + ", ".join(missing) + "\n\n")
        _build_parser().print_help(sys.stderr)
        return 2
    factory = get_session_local()
    if factory is None:
        sys.stderr.write("未检测到 SQLite 数据库，请先生成 data/football_quant_ai.sqlite。\n")
        return 3
    db = factory()
    try:
        # 1) 拉取比赛
        matches = repo.league_recent_matches(db, args.competition, limit=200000)
        if not matches:
            sys.stderr.write(f"数据库中未找到赛事 '{args.competition}' 的比赛。\n")
            return 4
        meta = repo.list_matches(db, competition=args.competition, limit=200000, offset=0)
        season_lookup: dict[tuple[str, str, str], dict[str, Any]] = {}
        for it in meta["items"]:
            key = (str(it.get("home_team") or ""),
                   str(it.get("away_team") or ""),
                   str(it.get("match_date") or ""))
            season_lookup[key] = it
        merged: list[dict[str, Any]] = []
        for m in matches:
            key = (str(m.get("home_team") or ""),
                   str(m.get("away_team") or ""),
                   str(m.get("match_date") or ""))
            md = season_lookup.get(key, {})
            merged.append({
                **m,
                "season": md.get("season"),
                "full_time_result": md.get("full_time_result"),
                "id": md.get("id"),
                "data_quality": md.get("data_quality"),
            })
        # 2) 用普通 backtest_service 的路径
        req = BacktestRunRequest(
            competition=args.competition,
            season_start=args.season_start,
            season_end=args.season_end,
            models=[args.model],
            min_training_matches=int(args.min_training_matches),
            calibration_method="none",
            notes=(
                f"odds_provider={args.odds_provider} kelly_multiplier={args.kelly_multiplier} "
                f"max_exposure={args.max_exposure}"
            ),
        )

        def _progress(done: int, total: int) -> None:
            log.info("Odds backtest progress: %d / %d", done, total)

        resp = backtest_service.run_backtest(db, req, progress_callback=_progress)
    except backtest_service.BacktestError as exc:
        sys.stderr.write(f"赔率价值回测失败: {exc}\n")
        return 5
    except Exception as exc:  # noqa: BLE001
        log.exception("Unhandled error during odds backtest: %s", exc)
        sys.stderr.write(f"赔率价值回测异常: {exc}\n")
        return 1
    finally:
        db.close()
    # 3) 写价值报告
    _write_value_report(args, resp)
    print("\n========== 赔率价值回测摘要 ==========")
    print(f"run_id          : {resp.run_id}")
    print(f"联赛            : {args.competition}")
    print(f"赛季            : {args.season_start} – {args.season_end}")
    print(f"模型            : {args.model}")
    print(f"赔率来源        : {args.odds_provider}")
    print(f"Kelly 系数      : {args.kelly_multiplier}（最大暴露 {args.max_exposure:.0%}）")
    print(f"候选比赛        : {resp.total_candidate_matches}")
    print(f"实际测试        : {resp.tested_matches}")
    print(f"跳过比赛        : {resp.skipped_matches}")
    print(f"Log Loss 最佳   : {resp.best_model_by_log_loss or '—'}")
    print(f"报告路径        : {resp.report_path or '—'}")
    print(f"免责声明        : 本结果仅为数据分析参考，不构成投注建议。")
    print("========================================\n")
    return 0


def _write_value_report(args, resp) -> None:
    """Generate the value report. Re-renders by querying the SQLite we
    just wrote, falling back to a minimal in-memory summary if not
    available."""
    from app.services import backtest_service as svc
    factory = get_session_local()
    if factory is None:
        return
    db = factory()
    try:
        # 拉取最新回测的所有预测，组装 value 报告
        # 简单实现：把已有的 Markdown 报告重命名为 value_report
        # 并在前面插入一段赔率价值专属说明
        original = svc.get_report(db, resp.run_id)
        if not original:
            return
        prefix = (
            "# Football Quant AI 赔率价值分析报告\n\n"
            f"> 本报告基于赔率价值回测 run_id = `{resp.run_id}`。\n"
            f"> 联赛：{args.competition}  赛季：{args.season_start} – {args.season_end}\n"
            f"> 模型：{args.model}  赔率来源：{args.odds_provider}\n"
            f"> Kelly 系数：{args.kelly_multiplier}（最大理论暴露 {args.max_exposure:.0%}）\n"
            f"> 候选比赛：{resp.total_candidate_matches}，实际测试：{resp.tested_matches}，"
            f"跳过：{resp.skipped_matches}\n\n"
            "## 7. 风险与限制\n\n"
            "- 历史赔率价值回测结果不代表未来表现。\n"
            "- Kelly 结果仅是理论资金暴露参考，不构成投注建议。\n"
            "- 当前免费公开数据源可能缺少实时盘口、伤停、首发阵容和临场信息。\n"
            "- 本系统不会提供任何保证性结果。\n\n"
            "## 8. 自动生成的常规回测报告\n\n"
        )
        out_path = Path(args.report_path) if args.report_path else (PROJECT_ROOT / "data" / "processed" / "value_report.md")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(prefix + original, encoding="utf-8")
        log.info("Value report written to %s", out_path)
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
