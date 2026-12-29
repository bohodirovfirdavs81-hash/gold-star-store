# -*- coding: utf-8 -*-
"""Read-only TgSuperstars partner API client.

This module only reads the provider product catalogue. It deliberately exposes
no order creation, balance funding, cancellation, or payment methods.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


API_BASE = "https://pay.tgsuperstars.com/api/partner/v1"
MAX_RESPONSE_BYTES = 1_000_000
TIMEOUT_SECONDS = 12


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward a Bearer token to a redirect target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class TgSuperstarsError(Exception):
    def __init__(self, message: str, status: int = 502, code: str = "provider_error"):
        super().__init__(message)
        self.status = int(status)
        self.code = str(code)


def _api_key() -> str:
    return (os.getenv("TGSUPERSTARS_API_KEY", "") or "").strip()


def list_products() -> dict:
    """Fetch the provider catalogue; does not create or charge an order."""
    key = _api_key()
    if not key:
        raise TgSuperstarsError(
            "Сервис временно недоступен. Попробуйте позже.",
            503,
            "not_configured",
        )

    request = urllib.request.Request(
        API_BASE + "/products",
        headers={
            "Authorization": "Bearer " + key,
            "Accept": "application/json",
            "User-Agent": "GoldStar/1.0",
        },
        method="GET",
    )
    opener = urllib.request.build_opener(_NoRedirect())

    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise TgSuperstarsError("Сервис вернул некорректный ответ. Попробуйте позже.", 502, "response_too_large")
    except urllib.error.HTTPError as exc:
        # Do not include response bodies or credentials in logs/messages.
        if exc.code in (301, 302, 303, 307, 308):
            raise TgSuperstarsError("Сервис временно недоступен. Попробуйте позже.", 502, "redirect_blocked")
        if exc.code == 401:
            raise TgSuperstarsError("Сервис временно недоступен. Попробуйте позже.", 401, "unauthorized")
        if exc.code == 429:
            raise TgSuperstarsError("Сервис временно недоступен. Попробуйте позже.", 429, "rate_limited")
        if exc.code >= 500:
            raise TgSuperstarsError("Сервис временно недоступен. Попробуйте позже.", 503, "provider_unavailable")
        raise TgSuperstarsError("Сервис временно недоступен. Попробуйте позже.", 502, "provider_rejected")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise TgSuperstarsError("Сервис временно недоступен. Попробуйте позже.", 503, "network_error")

    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise TgSuperstarsError("Сервис вернул некорректный ответ. Попробуйте позже.", 502, "bad_response")

    if not isinstance(payload, dict):
        raise TgSuperstarsError("Сервис вернул некорректный ответ. Попробуйте позже.", 502, "bad_response")
    return payload
