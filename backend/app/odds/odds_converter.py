"""赔率格式换算 (Phase 6)。

支持的格式：

- 十进制（Decimal，欧洲标准）：2.10 表示 1 单位的本钱在赢时
  收回 2.10 单位的总回报（包含本金）。
- 分数（Fractional，英国传统）："5/2" 表示每押 2 单位的本钱，
  净赢 5 单位。
- 美式（American/Moneyline）：正数表示押 100 赢多少，负数
  表示赢 100 押多少。

注意：

- 我们**不**接受无效赔率。无效输入会返回 None，而不是抛异常
  —— 上层（service / API）会把 None 视为"赔率缺失"。
- 不会做任何"补齐"或"猜测"操作。所有换算基于用户显式提供
  的格式字符串（"decimal" / "fractional" / "american"）。
"""
from __future__ import annotations

import logging
import math
import re
from typing import Any, Optional

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MIN_DECIMAL_ODDS = 1.01  # 任何低于此值的十进制赔率视为无效


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------
def decimal_to_probability(decimal_odds: Optional[float]) -> Optional[float]:
    """十进制赔率 → 隐含概率（未做归一化）。

    返回 1/decimal_odds。失败 / 越界 → None。
    """
    if decimal_odds is None:
        return None
    try:
        v = float(decimal_odds)
    except (TypeError, ValueError):
        return None
    if math.isnan(v) or math.isinf(v):
        return None
    if v < MIN_DECIMAL_ODDS:
        return None
    return 1.0 / v


def fractional_to_decimal(fractional_odds: Any) -> Optional[float]:
    """分数赔率 → 十进制赔率。接受 "5/2" / "5-2" / 5/2。

    失败 / 越界 → None。
    """
    if fractional_odds is None:
        return None
    if isinstance(fractional_odds, (int, float)):
        # 直接当作十进制赔率
        return _validate_decimal(fractional_odds)
    s = str(fractional_odds).strip()
    if not s:
        return None
    # 支持 "5/2" / "5-2" / "5 : 2"
    s = s.replace(":", "/").replace("-", "/")
    m = re.fullmatch(r"\s*([0-9]*\.?[0-9]+)\s*/\s*([0-9]*\.?[0-9]+)\s*", s)
    if not m:
        return None
    try:
        num = float(m.group(1))
        den = float(m.group(2))
    except ValueError:
        return None
    if den <= 0 or num < 0:
        return None
    return _validate_decimal(1.0 + num / den)


def american_to_decimal(american_odds: Any) -> Optional[float]:
    """美式赔率 → 十进制赔率。

    - 正数 (+150) → 1 + odds/100
    - 负数 (-200) → 1 + 100/|odds|
    """
    if american_odds is None:
        return None
    try:
        v = float(american_odds)
    except (TypeError, ValueError):
        return None
    if math.isnan(v) or math.isinf(v) or v == 0:
        return None
    if v > 0:
        dec = 1.0 + v / 100.0
    else:
        dec = 1.0 + 100.0 / abs(v)
    return _validate_decimal(dec)


def normalize_odds(value: Any, odds_format: str = "decimal") -> Optional[float]:
    """统一入口：根据 `odds_format` 把任意输入转成十进制赔率。

    `odds_format` 不区分大小写，支持 "decimal" / "fractional" / "american"。
    其它格式或解析失败 → None。
    """
    if value is None:
        return None
    fmt = (odds_format or "decimal").strip().lower()
    if fmt in ("decimal", "dec", "eu", "european"):
        return _validate_decimal(value)
    if fmt in ("fractional", "frac", "uk", "british"):
        return fractional_to_decimal(value)
    if fmt in ("american", "us", "moneyline", "ml"):
        return american_to_decimal(value)
    log.warning("Unknown odds format: %s", odds_format)
    return None


# ---------------------------------------------------------------------------
# Internals
# ---------------------------------------------------------------------------
def _validate_decimal(v: Any) -> Optional[float]:
    """验证十进制赔率是否在合理范围内。"""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x):
        return None
    if x < MIN_DECIMAL_ODDS:
        return None
    return x
