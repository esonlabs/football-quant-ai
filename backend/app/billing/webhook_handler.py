"""Creem Webhook 处理器。"""
from __future__ import annotations

import json
import logging
import os
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request, status

from ..schemas.billing import WebhookAck
from . import creem_client, subscription_service

log = logging.getLogger(__name__)
router = APIRouter(prefix="/billing", tags=["billing"])

WEBHOOK_HEADER_NAME: str = os.environ.get("CREEM_WEBHOOK_HEADER", "creem-signature")


@router.post(
    "/webhook/creem",
    response_model=WebhookAck,
    summary="Creem Webhook",
)
async def creem_webhook(
    request: Request,
    signature: str | None = Header(default=None, alias="creem-signature"),
) -> WebhookAck:
    raw = await request.body()
    sig = signature
    if not sig:
        sig = request.headers.get(WEBHOOK_HEADER_NAME) or request.headers.get("X-Creem-Signature")
    if not creem_client.verify_webhook_signature(raw_body=raw, signature=sig):
        # 拒绝未签名 / 错签名的请求；开发模式可在 env 中放行
        allow_unsigned = os.environ.get("CREEM_ALLOW_UNSIGNED", "false").lower() == "true"
        if not allow_unsigned:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Creem webhook signature",
            )
    try:
        payload = json.loads(raw.decode("utf-8")) if raw else {}
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=400, detail="Invalid JSON body")
    event_id = str(payload.get("id") or payload.get("event_id") or "")
    event_type = str(payload.get("type") or payload.get("event_type") or "unknown")
    if not event_id:
        raise HTTPException(status_code=400, detail="Missing event id")
    try:
        result = subscription_service.apply_event(
            event_id=event_id, event_type=event_type, raw_payload=payload
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("Creem webhook handler failed: %s", exc)
        raise HTTPException(status_code=500, detail="Webhook 处理失败")
    return WebhookAck(ok=result.get("ok", True), event_id=event_id)
