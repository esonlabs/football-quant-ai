"""订阅服务：把 Creem 事件翻译成内部状态。"""
from __future__ import annotations

import json
import logging
import secrets
from typing import Any, Optional

from ..user import user_storage
from . import plan_service

log = logging.getLogger(__name__)


def _new_subscription_id() -> str:
    return f"sub_{secrets.token_hex(8)}"


def _resolve_plan_code_from_payload(payload: dict[str, Any]) -> str:
    """从 payload 的 metadata / product_id 反推 plan_code。"""
    md = payload.get("metadata") or {}
    pc = str(md.get("plan_code") or "").strip()
    if pc:
        return pc
    pid = str(payload.get("product_id") or payload.get("product") or "").strip()
    # 通过 env 中的 product_id 映射
    import os
    mapping = {
        os.environ.get("CREEM_PRO_MONTHLY_PRODUCT_ID", ""): "pro_monthly",
        os.environ.get("CREEM_PRO_YEARLY_PRODUCT_ID", ""): "pro_yearly",
    }
    return mapping.get(pid, "free")


def _resolve_user_id(payload: dict[str, Any]) -> Optional[str]:
    md = payload.get("metadata") or {}
    return str(md.get("user_id") or "").strip() or None


def _resolve_subscription_external_id(payload: dict[str, Any]) -> str:
    return str(
        payload.get("subscription_id")
        or payload.get("id")
        or payload.get("data", {}).get("id")
        or ""
    ).strip()


def _resolve_customer_id(payload: dict[str, Any]) -> Optional[str]:
    return (
        payload.get("customer_id")
        or payload.get("customer")
        or (payload.get("data") or {}).get("customer_id")
    )


def _resolve_status(payload: dict[str, Any], fallback: str = "active") -> str:
    s = str(payload.get("status") or fallback).lower()
    mapping = {
        "active": "active",
        "trialing": "trialing",
        "past_due": "past_due",
        "canceled": "cancelled",
        "cancelled": "cancelled",
        "expired": "expired",
        "incomplete": "trialing",
    }
    return mapping.get(s, s)


def apply_event(*, event_id: str, event_type: str, raw_payload: dict[str, Any]) -> dict[str, Any]:
    """根据 webhook event 落地内部状态。

    Returns:
        dict: {ok, user_id, plan_code, status, subscription_id}
    """
    inserted = user_storage.insert_billing_event(
        event_id=event_id,
        provider="creem",
        event_type=event_type,
        user_id=_resolve_user_id(raw_payload),
        subscription_id=_resolve_subscription_external_id(raw_payload),
        raw_payload=raw_payload,
        processed=False,
    )
    if not inserted:
        return {"ok": True, "note": "duplicate event ignored"}

    user_id = _resolve_user_id(raw_payload)
    plan_code = _resolve_plan_code_from_payload(raw_payload)
    status = _resolve_status(raw_payload)
    provider_sub_id = _resolve_subscription_external_id(raw_payload)
    customer_id = _resolve_customer_id(raw_payload)
    period_start = (
        raw_payload.get("current_period_start")
        or raw_payload.get("period_start")
        or (raw_payload.get("data") or {}).get("current_period_start")
    )
    period_end = (
        raw_payload.get("current_period_end")
        or raw_payload.get("period_end")
        or (raw_payload.get("data") or {}).get("current_period_end")
    )
    cancel_at = bool(
        raw_payload.get("cancel_at_period_end")
        or (raw_payload.get("data") or {}).get("cancel_at_period_end")
    )

    if not user_id:
        log.warning("Creem event %s has no user_id; cannot link", event_id)
        user_storage.mark_billing_event(event_id, processed=False, error="missing user_id")
        return {"ok": False, "error": "missing user_id", "event_id": event_id}

    # upsert subscription
    sub_internal_id = f"sub_internal_{provider_sub_id}" if provider_sub_id else _new_subscription_id()
    user_storage.upsert_subscription(
        subscription_id=sub_internal_id,
        user_id=user_id,
        plan_code=plan_code,
        provider="creem",
        provider_customer_id=customer_id,
        provider_subscription_id=provider_sub_id or None,
        status=status,
        current_period_start=str(period_start) if period_start else None,
        current_period_end=str(period_end) if period_end else None,
        cancel_at_period_end=cancel_at,
    )

    # sync users.plan_code / role / subscription_status
    role = "pro" if plan_code in {"pro_monthly", "pro_yearly"} else "free"
    user_storage.update_user_plan(
        user_id=user_id,
        plan_code=plan_code,
        role=role,
        subscription_status=status,
    )

    user_storage.mark_billing_event(event_id, processed=True)
    return {
        "ok": True,
        "user_id": user_id,
        "plan_code": plan_code,
        "status": status,
        "subscription_id": sub_internal_id,
    }
