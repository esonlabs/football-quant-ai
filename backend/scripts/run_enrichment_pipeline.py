"""命令行：完整的增强数据同步 pipeline (Phase 7)。

用法：

    python backend/scripts/run_enrichment_pipeline.py \
      --provider api_football \
      --competition "Premier League" \
      --season "2026-2027" \
      --sync fixtures injuries odds xg \
      --date "2026-08-15"

如果 provider 未配置 / 付费 provider 未启用，会清晰提示。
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
from app.enrichment import data_quality_service  # noqa: E402
from app.enrichment import enrichment_storage  # noqa: E402
from app.providers import provider_registry  # noqa: E402

configure_logging()
log = get_logger("run_enrichment_pipeline")


SYNC_TYPES = ("fixtures", "injuries", "lineups", "odds", "xg")


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="run_enrichment_pipeline",
        description=(
            "对历史 / 未来比赛运行增强数据同步（fixtures / injuries / "
            "lineups / odds / xg）。系统会先检查 provider 配置，"
            "若未配置或被禁用则清晰提示并跳过。"
        ),
    )
    p.add_argument("--provider", type=str, required=True,
                   help="provider 名称：api_football / sportmonks / "
                        "football_data_org / statsbomb / manual_csv")
    p.add_argument("--competition", type=str, default=None,
                   help="联赛名（free-text，会映射到 provider 内部 id）")
    p.add_argument("--season", type=str, default=None,
                   help="赛季字符串，例如 '2026-2027'")
    p.add_argument("--date", type=str, default=None,
                   help="比赛日期 YYYY-MM-DD")
    p.add_argument("--sync", nargs="+", default=["fixtures", "injuries", "odds"],
                   help="要同步的数据类型。默认 fixtures / injuries / odds")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    enrichment_storage.ensure_tables()
    p = provider_registry.get_provider(args.provider)
    if p is None:
        sys.stderr.write(f"未知 provider: {args.provider}\n")
        return 2
    if not p.is_configured():
        sys.stderr.write(
            f"Provider {args.provider} 未配置 API Key，"
            f"将使用免费公开数据模式。\n"
        )
    elif p.is_paid and not p.is_enabled():
        sys.stderr.write(
            f"Provider {args.provider} 是付费 provider，"
            f"且 ENABLE_PAID_PROVIDERS=false，已跳过同步。\n"
        )
        return 3
    # Make sure data dirs exist
    (PROJECT_ROOT / "data" / "processed").mkdir(parents=True, exist_ok=True)
    (PROJECT_ROOT / "data" / "manual").mkdir(parents=True, exist_ok=True)
    # Run each sync type
    summary: dict[str, Any] = {"provider": args.provider, "synced": {}, "failed": []}
    for t in args.sync:
        if t not in SYNC_TYPES:
            log.warning("Unknown sync type: %s (skipped)", t)
            summary["failed"].append(f"unknown_type:{t}")
            continue
        if t == "fixtures":
            res = _sync_fixtures(p, args)
            summary["synced"]["fixtures"] = res.get("synced", 0)
            summary["failed"].extend(res.get("failed", []))
        elif t == "injuries":
            res = _sync_injuries(p, args)
            summary["synced"]["injuries"] = res.get("synced", 0)
            summary["failed"].extend(res.get("failed", []))
        elif t == "lineups":
            res = _sync_lineups(p, args)
            summary["synced"]["lineups"] = res.get("synced", 0)
            summary["failed"].extend(res.get("failed", []))
        elif t == "odds":
            res = _sync_odds(p, args)
            summary["synced"]["odds"] = res.get("synced", 0)
            summary["failed"].extend(res.get("failed", []))
        elif t == "xg":
            res = _sync_xg(p, args)
            summary["synced"]["xg"] = res.get("synced", 0)
            summary["failed"].extend(res.get("failed", []))
    # Always write a quality report
    coverage = data_quality_service.build_quality_report(
        competition=args.competition, season=args.season, provider=args.provider,
    )
    summary["coverage"] = coverage
    # Print and write report
    _write_enrichment_report(args, summary)
    print("\n========== 增强数据同步摘要 ==========")
    print(f"provider     : {args.provider}")
    print(f"competition  : {args.competition}")
    print(f"season       : {args.season}")
    print(f"date         : {args.date}")
    print(f"synced       : {summary['synced']}")
    print(f"failed       : {summary['failed']}")
    print(f"coverage     : {coverage}")
    print(f"报告路径     : data/processed/enrichment_report.md")
    print(f"免责声明     : 本系统不会伪造伤停/阵容/xG/实时赔率；"
          f"增强数据仅作为数据分析参考，不构成投注建议。")
    print("========================================\n")
    return 0


# ---------------------------------------------------------------------------
# Per-type sync helpers
# ---------------------------------------------------------------------------
def _sync_fixtures(p, args) -> dict[str, Any]:
    if not p.is_enabled():
        return {"synced": 0, "failed": ["provider_disabled"]}
    res = p.get_fixtures(
        competition=args.competition or "Premier League",
        season=args.season, date=args.date,
    )
    if res.success and isinstance(res.data, list) and res.data:
        n = enrichment_storage.upsert_fixtures(res.data)
        return {"synced": n, "failed": [], "cached": res.cached}
    return {"synced": 0, "failed": [res.error or "no_data"]}


def _sync_injuries(p, args) -> dict[str, Any]:
    if not p.is_enabled():
        return {"synced": 0, "failed": ["provider_disabled"]}
    res = p.get_injuries(
        competition=args.competition or "Premier League",
        season=args.season,
    )
    if res.success and isinstance(res.data, list) and res.data:
        n = enrichment_storage.upsert_injuries(res.data)
        return {"synced": n, "failed": []}
    return {"synced": 0, "failed": [res.error or "no_data"]}


def _sync_lineups(p, args) -> dict[str, Any]:
    if not p.is_enabled():
        return {"synced": 0, "failed": ["provider_disabled"]}
    # Look up matches we already have.
    fixtures = enrichment_storage.fetch_fixtures(
        competition=args.competition, season=args.season,
        match_date=args.date, limit=50,
    )
    if not fixtures:
        return {"synced": 0, "failed": ["no_match_id"]}
    total = 0
    any_ok = False
    for r in fixtures:
        pmid = r.get("provider_match_id")
        if not pmid:
            continue
        res = p.get_lineups(pmid)
        if res.success and isinstance(res.data, list) and res.data:
            total += enrichment_storage.upsert_lineups(res.data)
            any_ok = True
    return {"synced": total, "failed": [] if any_ok else ["no_lineups"]}


def _sync_odds(p, args) -> dict[str, Any]:
    if not p.is_enabled():
        return {"synced": 0, "failed": ["provider_disabled"]}
    res = p.get_odds(
        competition=args.competition, date=args.date,
    )
    if res.success and isinstance(res.data, list) and res.data:
        n = enrichment_storage.upsert_live_odds(res.data)
        return {"synced": n, "failed": []}
    return {"synced": 0, "failed": [res.error or "no_data"]}


def _sync_xg(p, args) -> dict[str, Any]:
    if not p.is_enabled():
        return {"synced": 0, "failed": ["provider_disabled"]}
    if not hasattr(p, "get_xg"):
        return {"synced": 0, "failed": ["not_supported"]}
    # We need a per-match lookup. We use a best-effort date-based loop.
    fixtures = enrichment_storage.fetch_fixtures(
        competition=args.competition, season=args.season,
        match_date=args.date, limit=50,
    )
    total = 0
    for r in fixtures:
        pmid = r.get("provider_match_id")
        if not pmid:
            continue
        res = p.get_xg(pmid)
        if res.success and isinstance(res.data, list) and res.data:
            total += enrichment_storage.upsert_xg(res.data)
    return {"synced": total, "failed": [] if total else ["no_xg"]}


# ---------------------------------------------------------------------------
# Report writer
# ---------------------------------------------------------------------------
def _write_enrichment_report(args, summary: dict[str, Any]) -> None:
    out = PROJECT_ROOT / "data" / "processed" / "enrichment_report.md"
    lines: list[str] = []
    lines.append("# Football Quant AI 增强数据报告")
    lines.append("")
    lines.append(f"> 生成时间：{__import__('datetime').datetime.utcnow().isoformat(timespec='seconds')}Z")
    lines.append(f"> Provider：`{args.provider}`")
    lines.append(f"> 联赛：{args.competition or '—'}  赛季：{args.season or '—'}  日期：{args.date or '—'}")
    lines.append("")
    lines.append("## 1. Provider 配置状态")
    lines.append("")
    lines.append("| Provider | 是否配置 | 是否启用 | 支持能力 | 今日调用次数 | 备注 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for p in provider_registry.all_providers():
        info = next((i for i in provider_registry.provider_info() if i["provider"] == p.provider_name), None)
        if not info:
            continue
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
    cov = summary.get("coverage", {})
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
        lines.append("")
    lines.append("## 4. API 调用成本估算")
    lines.append("")
    lines.append("| Provider | 今日调用 | 估算成本 | 缓存命中率 |")
    lines.append("| --- | --- | --- | --- |")
    for p in provider_registry.all_providers():
        info = next((i for i in provider_registry.provider_info() if i["provider"] == p.provider_name), None)
        if not info:
            continue
        used = info["rate_limit"].get("used_today", 0)
        lines.append(
            f"| `{p.provider_name}` | {used} | 0.001 * {used} | "
            f"{info['rate_limit'].get('used_today', 0) / max(used, 1):.0%} |"
        )
    lines.append("")
    lines.append("## 5. 风险与限制")
    lines.append("")
    lines.append("- 第三方 API 数据覆盖取决于套餐、授权范围和供应商返回结果。")
    lines.append("- 如果 API 未返回伤停、阵容、xG 或赔率，系统不会伪造。")
    lines.append("- 增强数据只用于概率分析参考，不构成投注建议。")
    lines.append("- 历史回测结果不代表未来表现。")
    lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")


from typing import Any  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
