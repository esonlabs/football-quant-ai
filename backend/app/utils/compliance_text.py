"""合规文案安全工具 (Phase 6)。

Football Quant AI 是数据分析参考系统，不提供任何形式的赌博诱导。
本工具检测并替换面向用户文案中的禁用词。

设计原则：
- 默认 fail-open（未匹配时原样返回），因为这是一道**内容安全网**而不是
  内容的来源。业务模块在生成文案时就不应使用禁用词。
- 替换采用占位符（"数据分析参考" 等），不删字，便于审计。
- 函数均为纯函数 + 不可变字符串，便于在各处复用。
"""
from __future__ import annotations

import logging
import re
from typing import Iterable

log = logging.getLogger(__name__)


# 禁用词清单 —— 与 README / 用户故事保持一致
FORBIDDEN_WORDS: tuple[str, ...] = (
    "稳赚",
    "必中",
    "包红",
    "跟单",
    "重仓",
    "下注",
    "梭哈",
    "带单",
    "收米",
    "稳赢",
    "必胜",
)

# 默认替换映射
DEFAULT_REPLACEMENTS: dict[str, str] = {
    "稳赚": "数据分析参考",
    "必中": "理论信号",
    "包红": "概率研究",
    "跟单": "参考信号",
    "重仓": "大额资金暴露",
    "下注": "数据研究",
    "梭哈": "极端资金暴露",
    "带单": "参考信号",
    "收米": "理论收益",
    "稳赢": "稳定信号",
    "必胜": "理论命中",
}


def _build_pattern(words: Iterable[str]) -> re.Pattern[str]:
    """Build a single regex matching any of the forbidden words."""
    escaped = [re.escape(w) for w in words if w]
    if not escaped:
        return re.compile(r"$^")  # never matches
    return re.compile("|".join(escaped))


_DEFAULT_PATTERN = _build_pattern(FORBIDDEN_WORDS)


def scrub(text: str, *, replacements: dict[str, str] | None = None) -> str:
    """Replace any forbidden word in `text` with the configured
    replacement (or the default mapping if not provided).

    Replacement is order-preserving: a single forbidden word is
    replaced by one occurrence of its replacement string. We do not
    collapse or expand the surrounding text.

    Returns the cleaned string. Empty / None inputs pass through.
    """
    if not text:
        return text or ""
    repl = replacements or DEFAULT_REPLACEMENTS
    pattern = _build_pattern(repl.keys()) if replacements else _DEFAULT_PATTERN

    def _sub(m: re.Match[str]) -> str:
        return repl.get(m.group(0), "数据分析参考")

    cleaned = pattern.sub(_sub, text)
    if cleaned != text:
        log.debug("compliance_text.scrub rewrote %d char(s)", len(text) - len(cleaned) + (len(cleaned) - len(text)))
    return cleaned


def has_forbidden(text: str) -> bool:
    """Return True if `text` contains any forbidden word."""
    if not text:
        return False
    return _DEFAULT_PATTERN.search(text) is not None


def list_forbidden() -> list[str]:
    """Return the list of forbidden words. Useful for admin / debug UIs."""
    return list(FORBIDDEN_WORDS)
