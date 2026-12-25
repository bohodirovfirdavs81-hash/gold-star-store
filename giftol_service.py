# -*- coding: utf-8 -*-
"""Server-side Giftol API client.

The API key is read only from the server environment and must never be
returned to the Mini App or included in logs.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


DEFAULT_API_BASE = "https://giftol.uz/api/v1"

from decimal import Decimal, ROUND_CEILING

SUPPORTED_TYPES = {"stars", "premium", "gifts"}


def calculate_retail_price(cost: int | float | str, markup_percent: int | float | str = 15) -> int:
    """Calculate a UZS retail price with upward rounding to a whole sum."""
    try:
        cost_value = Decimal(str(cost))
        markup_value = Decimal(str(markup_percent))
    except Exception as exc:
        raise GiftolError("Giftol вернул некорректную цену.", 502, "bad_price") from exc

    if not cost_value.is_finite() or not markup_value.is_finite():
        raise GiftolError("Giftol вернул некорректную цену.", 502, "bad_price")
    if cost_value <= 0 or markup_value < 0 or markup_value > 100:
        raise GiftolError("Цена или наценка вне допустимых пределов.", 400, "bad_price")

    return int(
        (cost_value * (Decimal("1") + markup_value / Decimal("100"))).quantize(
            Decimal("1"), rounding=ROUND_CEILING
        )
    )


def supported_catalog(raw: dict[str, Any], markup_percent: int | float | str = 15) -> dict[str, Any]:
    """Return only Stars, Premium and Gifts, with computed retail prices.

    Provider price units are passed through as UZS as shown in Giftol's
    /services response. NFT, SMM, game credits and SMS are intentionally
    excluded from the customer-facing catalogue.
    """
    if not isinstance(raw, dict) or not isinstance(raw.get("ok"), bool) or not raw.get("ok"):
        raise GiftolError("Не удалось получить каталог Giftol.", 502, "bad_catalog")

    result: dict[str, Any] = {"stars": None, "premium": [], "gifts": []}
    stars = raw.get("stars")
    if isinstance(stars, dict):
        tiers = stars.get("tiers")
        safe_tiers = []
        if isinstance(tiers, list):
            for tier in tiers:
                if not isinstance(tier, dict):
                    continue
                try:
                    from_quantity = int(tier.get("from"))
                    cost = Decimal(str(tier.get("price")))
                    if from_quantity > 0 and cost > 0:
                        safe_tiers.append({
                            "from": from_quantity,
                            "cost": str(cost),
                            "price": calculate_retail_price(cost, markup_percent),
                        })
                except Exception:
                    continue
        result["stars"] = {
            "min": int(stars.get("min") or 0),
            "max": int(stars.get("max") or 0),
            "tiers": sorted(safe_tiers, key=lambda item: item["from"]),
        }

    for item in raw.get("premium") or []:
        if not isinstance(item, dict):
            continue
        try:
            months = int(item.get("months"))
            cost = Decimal(str(item.get("price")))
            if months in (3, 6, 12) and cost > 0:
                result["premium"].append({
                    "months": months,
                    "cost": str(cost),
                    "price": calculate_retail_price(cost, markup_percent),
                })
        except Exception:
            continue

    for item in raw.get("gifts") or []:
        if not isinstance(item, dict):
            continue
        try:
            gift_id = str(item.get("id") or "").strip()
            cost = Decimal(str(item.get("price")))
            if gift_id and len(gift_id) <= 100 and cost > 0:
                result["gifts"].append({
                    "id": gift_id,
                    "name": str(item.get("name") or "")[:120],
                    "stars": int(item.get("stars") or 0),
                    "cost": str(cost),
                    "price": calculate_retail_price(cost, markup_percent),
                })
        except Exception:
            continue

    return result
REQUEST_TIMEOUT = 20
MAX_RESPONSE_BYTES = 1024 * 1024


class GiftolError(Exception):
    """Safe, user-facing Giftol integration error."""

    def __init__(
        self,
        message: str,
        status: int = 502,
        code: str = "provider_error",
        uncertain: bool = False,
    ) -> None:
        super().__init__(message)
        self.status = int(status)
        self.code = str(code)
        self.uncertain = bool(uncertain)


_SAFE_MESSAGES = {
    "unauthorized": "Giftol не принял API-ключ. Проверьте GIFTOL_API_KEY на сервере.",
    "insufficient_balance": "На балансе Giftol недостаточно средств.",
    "unavailable": "Услуга Giftol временно недоступна.",
    "bad_username": "Giftol не принял Telegram username получателя.",
    "bad_quantity": "Giftol отклонил указанное количество.",
    "bad_link": "Giftol отклонил ссылку или данные получателя.",
    "not_found": "Заказ Giftol не найден.",
    "rate_limit": "Giftol ограничил частоту запросов. Повторите позже.",
    "bad_request": "Giftol отклонил параметры запроса.",
}


def _settings() -> tuple[str, str]:
    api_key = (os.getenv("GIFTOL_API_KEY", "") or "").strip()
    api_base = (
        os.getenv("GIFTOL_API_BASE", DEFAULT_API_BASE) or DEFAULT_API_BASE
    ).strip().rstrip("/")

    if not api_key:
        raise GiftolError(
            "Giftol ещё не настроен: добавьте GIFTOL_API_KEY в переменные сервера.",
            503,
            "not_configured",
        )
    if not api_base.startswith("https://"):
        raise GiftolError("Некорректный адрес Giftol API.", 503, "bad_api_base")
    return api_key, api_base


def _error_from_payload(payload: Any, http_status: int = 502) -> GiftolError:
    code = "provider_error"
    if isinstance(payload, dict):
        code = str(payload.get("code") or "provider_error")
        detail = payload.get("error")
        if isinstance(detail, dict):
            code = str(detail.get("code") or code)

    message = _SAFE_MESSAGES.get(code, "Giftol не смог обработать запрос.")
    uncertain = http_status >= 500 or http_status == 429
    return GiftolError(message, http_status, code, uncertain)


def request(
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    *,
    timeout: int = REQUEST_TIMEOUT,
) -> dict[str, Any]:
    api_key, api_base = _settings()

    clean_path = str(path or "").strip()
    if not clean_path.startswith("/") or clean_path.startswith("//"):
        raise GiftolError("Некорректный путь Giftol API.", 400, "bad_path")

    separator = "&" if "?" in clean_path else "?"
    url = api_base + clean_path + separator + urllib.parse.urlencode({"lang": "ru"})

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "User-Agent": "GoldStar/1.0",
    }
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(
            body, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method=str(method or "GET").upper(),
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise GiftolError(
                    "Giftol вернул слишком большой ответ.",
                    502,
                    "response_too_large",
                    True,
                )
            try:
                payload = json.loads(raw.decode("utf-8")) if raw else {}
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise GiftolError(
                    "Giftol вернул некорректный JSON.",
                    502,
                    "bad_response",
                    True,
                ) from exc

            if not isinstance(payload, dict):
                raise GiftolError(
                    "Giftol вернул неожиданный формат ответа.",
                    502,
                    "bad_response",
                    True,
                )
            if payload.get("ok") is False:
                raise _error_from_payload(payload)
            return payload

    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read(8192)
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            payload = {}
        raise _error_from_payload(payload, exc.code) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        # Do not include exception text: it may contain request details.
        raise GiftolError(
            "Нет ответа от Giftol. Перед повтором проверьте статус заказа.",
            503,
            "network_uncertain",
            True,
        ) from exc


def get_balance() -> dict[str, Any]:
    """Read the supplier balance; does not create or change any order."""
    return request("GET", "/balance")


def get_services() -> dict[str, Any]:
    """Read the available supplier catalogue; NFT endpoint is intentionally unused."""
    return request("GET", "/services")


def create_order(payload: dict[str, Any]) -> dict[str, Any]:
    """Submit a Stars/Premium/Gifts order with a mandatory unique reference.

    This method is not called by the application yet. Before enabling it,
    verify the exact Giftol payload fields for each product type and the
    corresponding order-status lookup contract.
    """
    if not isinstance(payload, dict):
        raise GiftolError("Некорректные параметры заказа.", 400, "bad_request")

    order_type = str(payload.get("type") or "").strip().lower()
    if order_type not in {"stars", "premium", "gift", "gifts"}:
        raise GiftolError("Этот тип товара пока не подключён.", 400, "unsupported_type")

    ref = str(payload.get("ref") or "").strip()
    if not ref or len(ref) > 120 or not re.fullmatch(r"[A-Za-z0-9_-]+", ref):
        raise GiftolError(
            "Для заказа требуется уникальный безопасный ref.",
            400,
            "bad_request",
        )

    return request("POST", "/order", payload, timeout=25)
