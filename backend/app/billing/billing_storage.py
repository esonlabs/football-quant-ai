"""计费存储：billing 相关的复合查询（重导出 user_storage 的接口）。"""
from __future__ import annotations

from ..user import user_storage

# 让上层代码引用更清晰
__all__ = ["user_storage"]
