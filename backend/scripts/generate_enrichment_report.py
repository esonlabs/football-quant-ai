"""CLI: generate_enrichment_report (Phase 7).

根据 SQLite 中已有的 provider / enrichment 数据，生成 Markdown
报告。无需重新调用第三方 API。
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.logging_config import configure_logging, get_logger  # noqa: E402
from app.enrichment import data_quality_service  # noqa: E402
from app.providers import provider_registry  # noqa: E402

configure_logging()
log = get_logger("generate_enrichment_report")


def main() -> int:
    p = argparse.ArgumentParser(prog="generate_enrichment_report")
    p.add_argument("--competition", default=None)
    p.add_argument("--season", default=None)
    p.add_argument("--provider", default=None)
    p.add_argument("--out", default=None)
    args = p.parse_args()
    cov = data_quality_service.build_quality_report(
        competition=args.competition, season=args.season, provider=args.provider,
    )
    out_path = Path(args.out) if args.out else (PROJECT_ROOT / "data" / "processed" / "enrichment_report.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append("# Football Quant AI 增强数据报告")
    lines.append("")
    lines.append(f"> 生成时间：{datetime.utcnow().isoformat(timespec='seconds')}Z")
    lines.append("")
    lines.append("## 1. Provider 配置状态")
    lines.append("")
    lines.append("| Provider | 是否配置 | 是否启用 | 支持能力 | 今日调用次数 | 备注 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for info in provider_registry.provider_info():
        lines.append(
            f"| `{info['provider']}` | "
            f"{'是' if info['configured'] else '否'} | "
            f"{'是' if info['enabled'] else '否'} | "
            f"{', '.join(info['capabilities'])} | "
            f"{info['rate_limit'].get('used_today', 0)} | "
            f"{info['note'] or '—'} |"
        )
    lines.append("")
    lines.append("## 2. 数据覆盖率")
    lines.append("")
    lines.append("| 数据类型 | 总记录数 | 完整记录 | 部分记录 | 覆盖率 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for key in ("fixtures", "injuries", "lineups", "live_odds", "xg_stats"):
        d = cov.get(key) or {}
        total = d.get("total", 0)
        complete = d.get("complete", 0)
        partial = d.get("partial", 0)
        rate = (complete / total) if total else 0.0
        lines.append(f"| {key} | {total} | {complete} | {partial} | {rate:.1%} |")
    lines.append("")
    if cov.get("missing_groups"):
        lines.append("## 3. 缺失字段说明")
        lines.append("")
        lines.append("- " + "、".join(cov["missing_groups"]))
        lines.append("- 缺失原因：provider 未配置 / 套餐未覆盖 / API 静默无数据。")
        lines.append("- 系统不会伪造这些字段，仅作为数据缺失记录。")
        lines.append("")
    lines.append("## 4. API 调用成本估算")
    lines.append("")
    lines.append("| Provider | 今日调用 | 估算成本 (USD) |")
    lines.append("| --- | --- | --- |")
    for info in provider_registry.provider_info():
        used = info["rate_limit"].get("used_today", 0)
        cost = round(0.001 * used, 4)
        lines.append(f"| `{info['provider']}` | {used} | {cost} |")
    lines.append("")
    lines.append("## 5. 风险与限制")
    lines.append("")
    lines.append("- 第三方 API 数据覆盖取决于套餐、授权范围和供应商返回结果。")
    lines.append("- 如果 API 未返回伤停、阵容、xG 或赔率，系统不会伪造。")
    lines.append("- 增强数据只用于概率分析参考，不构成投注建议。")
    lines.append("- 历史回测结果不代表未来表现。")
    lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"报告已生成: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
