"""Robust HTTP client used by all fetchers.

`safe_get` retries with exponential backoff and distinguishes between
"not found" (404) and "real failure" (timeout, 5xx). Returns the raw bytes
so callers can decide how to decode (text vs. binary, encoding).
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Optional, Tuple

import requests

from . import config

log = logging.getLogger(__name__)


def safe_get(
    url: str,
    *,
    timeout: Optional[int] = None,
    retries: Optional[int] = None,
    backoff: Optional[float] = None,
) -> Tuple[bool, Optional[bytes], Optional[int], Optional[str]]:
    """GET a URL with retries.

    Returns (ok, content, status, error). On a clean 4xx (e.g. 404) the
    function returns (False, None, status, "http_404") WITHOUT retrying —
    the resource is missing and there's no point hammering it.
    On 5xx, timeouts, or connection errors we retry up to `retries` times.
    """
    timeout = timeout or config.REQUEST_TIMEOUT_SEC
    retries = retries if retries is not None else config.RETRY_MAX
    backoff = backoff or config.RETRY_BACKOFF_SEC

    headers = {"User-Agent": config.USER_AGENT}

    last_error: Optional[str] = None
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
            status = resp.status_code
            if 200 <= status < 300:
                return True, resp.content, status, None
            if 400 <= status < 500:
                # Client error: don't retry, just report.
                return False, None, status, f"http_{status}"
            last_error = f"http_{status}"
            log.warning("GET %s failed (status=%s), attempt %s/%s", url, status, attempt, retries)
        except requests.exceptions.Timeout as exc:
            last_error = f"timeout: {exc}"
            log.warning("GET %s timed out, attempt %s/%s", url, attempt, retries)
        except requests.exceptions.ConnectionError as exc:
            last_error = f"connection_error: {exc}"
            log.warning("GET %s connection error, attempt %s/%s", url, attempt, retries)
        except requests.exceptions.RequestException as exc:
            last_error = f"request_error: {exc}"
            log.warning("GET %s request error, attempt %s/%s", url, attempt, retries)

        if attempt < retries:
            sleep_for = backoff * (2 ** (attempt - 1))
            time.sleep(sleep_for)

    return False, None, None, last_error


def safe_get_json(url: str, **kwargs: Any) -> Tuple[bool, Optional[Any], Optional[str]]:
    """GET a URL and JSON-decode the body.

    Returns (ok, parsed_json, error). On 404 / 5xx / timeout returns
    (False, None, error_message).
    """
    ok, content, status, error = safe_get(url, **kwargs)
    if not ok or content is None:
        return False, None, error or "unknown_error"
    try:
        return True, json.loads(content.decode("utf-8")), None
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return False, None, f"json_decode_error: {exc}"
