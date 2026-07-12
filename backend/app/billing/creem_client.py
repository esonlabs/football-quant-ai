"""Creem 客户端。

仅在 CREEM_API_KEY 配置后才允许调用。未配置时上层应返回
billing_not_configured，绝不伪造订阅状态。
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
from typing import Any, Optional

import httpx

log = logging.getLogger(__name__)


CREEM_API_BASE: str = os.environ.get("CREEM_API_BASE", "https://api.creem.io/v1")


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def is_configured() -> bool:
    """Creem 是否就绪。"""
    return bool(_env("CREEM_API_KEY") and _env("CREEM_WEBHOOK_SECRET"))


def get_product_id(plan_code: str) -> Optional[str]:
    mapping = {
        "pro_monthly": _env("CREEM_PRO_MONTHLY_PRODUCT_ID"),
        "pro_yearly": _env("CREEM_PRO_YEARLY_PRODUCT_ID"),
    }
    return mapping.get(plan_code) or None


def get_success_url() -> str:
    return _env("CREEM_CHECKOUT_SUCCESS_URL", "http://localhost:3000/billing/success")


def get_cancel_url() -> str:
    return _env("CREEM_CHECKOUT_CANCEL_URL", "http://localhost:3000/billing/cancel")


async def create_checkout_session(
    *,
    plan_code: str,
    user_id: str,
    success_url: Optional[str] = None,
    cancel_url: Optional[str] = None,
) -> dict[str, Any]:
    """调用 Creem 创建 checkout session。

    Returns:
        dict with checkout_url, session_id, raw
    """
    if not is_configured():
        raise RuntimeError("Creem 未配置")
    product_id = get_product_id(plan_code)
    if not product_id:
        raise RuntimeError(f"未配置 product_id for plan={plan_code}")
    api_key = _env("CREEM_API_KEY")
    url = f"{CREEM_API_BASE}/checkouts"
    payload = {
        "product_id": product_id,
        "success_url": success_url or get_success_url(),
        "cancel_url": cancel_url or get_cancel_url(),
        "metadata": {
            "user_id": user_id,
            "plan_code": plan_code,
        },
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(url, json=payload, headers=headers)
    if r.status_code >= 400:
        log.warning("Creem checkout failed: %s %s", r.status_code, r.text)
        raise RuntimeError(f"Creem checkout 失败: HTTP {r.status_code}")
    body = r.json()
    return {
        "checkout_url": body.get("checkout_url") or body.get("url"),
        "session_id": body.get("id") or body.get("checkout_id"),
        "raw": body,
    }


async def fetch_subscription(subscription_id: str) -> dict[str, Any]:
    if not is_configured():
        raise RuntimeError("Creem 未配置")
    api_key = _env("CREEM_API_KEY")
    url = f"{CREEM_API_BASE}/subscriptions/{subscription_id}"
    headers = {"Authorization": f"Bearer {api_key}"}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(url, headers=headers)
    if r.status_code >= 400:
        log.warning("Creem fetch_subscription failed: %s %s", r.status_code, r.text)
        raise RuntimeError(f"Creem fetch_subscription 失败: HTTP {r.status_code}")
    return r.json()


async def cancel_subscription(subscription_id: str) -> dict[str, Any]:
    if not is_configured():
        raise RuntimeError("Creem 未配置")
    api_key = _env("CREEM_API_KEY")
    url = f"{CREEM_API_BASE}/subscriptions/{subscription_id}/cancel"
    headers = {"Authorization": f"Bearer {api_key}"}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(url, headers=headers)
    if r.status_code >= 400:
        log.warning("Creem cancel failed: %s %s", r.status_code, r.text)
        raise RuntimeError(f"Creem cancel 失败: HTTP {r.status_code}")
    return r.json()


# ---------------------------------------------------------------------------
# Webhook 签名验证
# ---------------------------------------------------------------------------
def verify_webhook_signature(*, raw_body: bytes, signature: Optional[str]) -> bool:
    """验证 webhook 签名（HMAC-SHA256）。

    Creem 在 header 中携带签名（具体 header 名可在 CREEM_WEBHOOK_HEADER
    覆盖）。secret 取自 CREEM_WEBHOOK_SECRET。
    """
    if not is_configured():
        return False
    secret = _env("CREEM_WEBHOOK_SECRET")
    if not secret:
        return False
    if not signature:
        return False
    expected = hmac.new(
        secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    # 允许加 'sha256=' 前缀
    sig = signature
    if sig.startswith("sha256="):
        sig = sig.split("=", 1)[1]
    try:
        return hmac.compare_digest(expected, sig)
    except Exception:  # noqa: BLE001
        return False
