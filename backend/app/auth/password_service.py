"""密码哈希（邮箱登录预留）。

本阶段默认登录走 Google OAuth，邮箱密码仅在用户启用"邮箱注册"
时使用。哈希算法：bcrypt (passlib)。本模块即使未启用邮箱登录
也可被引用。
"""
from __future__ import annotations

import logging
from typing import Optional

try:
    from passlib.context import CryptContext

    _pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
except Exception as exc:  # noqa: BLE001
    _pwd_context = None
    logging.getLogger(__name__).warning("passlib 未安装：%s", exc)


def hash_password(plain: str) -> Optional[str]:
    if _pwd_context is None or not plain:
        return None
    return _pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    if _pwd_context is None or not plain or not hashed:
        return False
    try:
        return _pwd_context.verify(plain, hashed)
    except Exception:  # noqa: BLE001
        return False
