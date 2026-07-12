import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.auth import google_oauth
from app.auth.dependencies import (
    _guest_context,
    get_current_user,
    require_admin_user,
    require_pro_user,
)


def test_google_oauth_state_is_signed_and_tamper_evident(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-that-is-at-least-32-characters")

    state = google_oauth.generate_state()

    assert google_oauth.validate_state(state)
    assert not google_oauth.validate_state(state + "tampered")
    assert not google_oauth.validate_state(None)


def test_google_oauth_state_rejects_expired_value(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-that-is-at-least-32-characters")
    with patch("app.auth.google_oauth.time.time", return_value=1_000):
        state = google_oauth.generate_state()
    with patch("app.auth.google_oauth.time.time", return_value=1_601):
        assert not google_oauth.validate_state(state, max_age_seconds=600)


def test_fetch_userinfo_awaits_http_request():
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"id": "123", "email": "user@example.com"}
    client = AsyncMock()
    client.get.return_value = response
    context = AsyncMock()
    context.__aenter__.return_value = client

    with patch("app.auth.google_oauth.httpx.AsyncClient", return_value=context):
        result = asyncio.run(google_oauth.fetch_userinfo("token"))

    assert result["id"] == "123"
    client.get.assert_awaited_once()


def test_guest_context_has_no_authenticated_privileges():
    guest = _guest_context()

    assert guest.role == "guest"
    assert guest.plan_code == "free"
    assert not guest.is_authenticated()
    assert not guest.is_pro()
    assert not guest.is_admin()


@pytest.mark.parametrize("dependency", [get_current_user, require_pro_user, require_admin_user])
def test_guest_is_rejected_by_protected_dependencies(dependency):
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(dependency(_guest_context()))

    assert exc_info.value.status_code in {401, 403}
