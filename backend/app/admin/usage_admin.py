"""管理后台 - 使用量统计。"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from ..user import user_storage

log = logging.getLogger(__name__)


def _last_n_days(n: int) -> list[str]:
    today = datetime.utcnow().date()
    return [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(n - 1, -1, -1)]


def usage_today() -> dict[str, int]:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    return user_storage.count_usage_today_by_type(today)


def usage_series(days: int = 14) -> dict[str, list[dict[str, Any]]]:
    """按天统计 usage_type, 返回 series。"""
    from ..db.database import get_session_local
    from sqlalchemy import text
    factory = get_session_local()
    if factory is None:
        return {}
    s = factory()
    try:
        rows = s.execute(
            text("""
            SELECT date, usage_type, COALESCE(SUM(count), 0) AS c
              FROM usage_logs
             WHERE date >= :start
             GROUP BY date, usage_type
             ORDER BY date ASC
            """),
            {"start": (datetime.utcnow() - timedelta(days=days - 1)).strftime("%Y-%m-%d")},
        ).fetchall()
        out: dict[str, dict[str, int]] = {}
        for r in rows:
            d = r.date
            ut = r.usage_type
            c = int(r.c or 0)
            out.setdefault(ut, {})[d] = c
        # 补齐缺失日期
        series: dict[str, list[dict[str, Any]]] = {}
        for ut, by_date in out.items():
            series[ut] = [
                {"date": d, "count": by_date.get(d, 0)} for d in _last_n_days(days)
            ]
        return series
    finally:
        s.close()
