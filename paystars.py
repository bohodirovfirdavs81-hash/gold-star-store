# -*- coding: utf-8 -*-
"""Server-side PayStars API client. Never expose or log the API key."""
import json
import urllib.error
import urllib.request
import urllib.parse
from decimal import Decimal, InvalidOperation

import config


class PayStarsError(Exception):
    def __init__(self, message, status=502, code="provider_error", uncertain=False):
        super().__init__(message)
        self.status = int(status)
        self.code = str(code)
        self.uncertain = bool(uncertain)


def _unwrap(payload):
    if not isinstance(payload, dict):
        return {}
    if isinstance(payload.get("data"), dict):
        payload = payload["data"]
    if isinstance(payload.get("order"), dict):
        return payload["order"]
    return payload


def request(method, path, body=None, idempotency_key=None, timeout=18):
    api_key = str(getattr(config, "PAYSTARS_API_KEY", "") or "").strip()
    base = str(getattr(config, "PAYSTARS_API_BASE", "https://paystars.uz/api/v1") or "").strip().rstrip("/")
    if not api_key:
        raise PayStarsError("PayStars API не настроен на сервере", 503, "not_configured")
    if not base.startswith("https://"):
        raise PayStarsError("Некорректный адрес PayStars API", 503, "bad_api_base")

    headers = {"X-API-Key": api_key, "Accept": "application/json"}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if idempotency_key:
        headers["Idempotency-Key"] = str(idempotency_key)
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read(1024 * 1024)
            try:
                payload = json.loads(raw.decode("utf-8")) if raw else {}
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise PayStarsError("PayStars вернул некорректный ответ", 502, "bad_response", True)
            result = _unwrap(payload)
            if not isinstance(result, dict):
                raise PayStarsError("PayStars вернул неожиданный формат ответа", 502, "bad_response", True)
            if result.get("ok") is False:
                detail = result.get("detail") if isinstance(result.get("detail"), dict) else {}
                code = str(detail.get("code") or result.get("code") or "provider_error")
                safe_messages = {
                    "insufficient_balance": "На балансе PayStars недостаточно средств.",
                    "price_changed": "Цена изменилась. Проверьте получателя и получите новую цену.",
                }
                raise PayStarsError(safe_messages.get(code, "PayStars отклонил запрос."), 422, code)
            return result
    except urllib.error.HTTPError as exc:
        raw = b""
        try:
            raw = exc.read(8192)
        except Exception:
            pass
        code = "provider_error"
        try:
            payload = json.loads(raw.decode("utf-8")) if raw else {}
            detail = payload.get("detail", payload) if isinstance(payload, dict) else {}
            if isinstance(detail, dict):
                code = str(detail.get("code") or payload.get("code") or code)
        except Exception:
            pass
        messages = {
            400: "PayStars отклонил данные заказа. Проверьте товар и получателя.",
            401: "PayStars не принял API-ключ. Проверьте переменную Render.",
            402: "На балансе PayStars недостаточно средств.",
            409: "Цена или проверка получателя изменилась. Проверьте получателя заново.",
            422: "PayStars не может выполнить заказ для этого получателя.",
            429: "Слишком много запросов к PayStars. Повторите позже.",
            503: "PayStars временно недоступен. Статус заказа нужно проверить позже.",
        }
        raise PayStarsError(messages.get(exc.code, "PayStars не смог обработать запрос."), exc.code, code, exc.code >= 500 or exc.code == 429)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        # Не выводим текст исключения: он может содержать URL/сетевые подробности.
        raise PayStarsError("Не удалось получить ответ PayStars. Заказ сохранён для безопасной проверки.", 503, "network_uncertain", True) from exc


def check_username(username, kind):
    return request("POST", "/check-username", {"username": username, "kind": kind}, timeout=15)


def quote(kind, username, quantity=None, months=None):
    body = {"kind": kind, "username": username}
    if kind == "stars":
        body["quantity"] = int(quantity)
    else:
        body["months"] = int(months)
    result = request("POST", "/usd/quote", body, timeout=15)
    try:
        value = Decimal(str(result.get("usd")))
    except (InvalidOperation, TypeError):
        raise PayStarsError("PayStars вернул некорректную котировку", 502, "bad_quote")
    if not value.is_finite() or value <= 0:
        raise PayStarsError("PayStars вернул некорректную котировку", 502, "bad_quote")
    return value


def buy(kind, payload, idempotency_key):
    endpoint = "/stars/buy" if kind == "stars" else "/premium/buy"
    return request("POST", endpoint, payload, idempotency_key=idempotency_key, timeout=25)


def order_status(provider_order_id):
    safe_id = str(provider_order_id or "").strip()
    if not safe_id or len(safe_id) > 100 or "/" in safe_id:
        raise PayStarsError("Некорректный номер заказа PayStars", 400, "bad_order_id")
    return request("GET", "/order/" + safe_id, timeout=15)


def cbu_usd_rate():
    """Получает официальный USD/UZS курс ЦБ Узбекистана."""
    url = "https://cbu.uz/ru/arkhiv-kursov-valyut/json/USD/"
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "GoldStar/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            raw = response.read(256 * 1024)
        payload = json.loads(raw.decode("utf-8"))
        item = payload[0] if isinstance(payload, list) and payload else payload
        rate = Decimal(str(item.get("Rate")).replace(" ", "")) / Decimal(str(item.get("Nominal") or "1"))
        date = str(item.get("Date") or "")
        if not rate.is_finite() or rate <= 0 or not date:
            raise ValueError("invalid CBU payload")
        return rate, date
    except Exception as exc:
        raise PayStarsError("Не удалось получить актуальный курс ЦБ. Повторите позже.", 503, "cbu_unavailable") from exc


# Read-only account and gift-catalog endpoints. These helpers never create
# invoices, submit purchases, transfer assets, or expose deposit instructions.
def account():
    return request("GET", "/account", timeout=15)


def market_config():
    return request("GET", "/market/config", timeout=15)


def market_gifts(limit=12, sort="price_asc"):
    try:
        safe_limit = max(1, min(24, int(limit)))
    except (TypeError, ValueError):
        safe_limit = 12
    safe_sort = sort if sort in {"price_asc", "price_desc", "recent"} else "price_asc"
    query = urllib.parse.urlencode({"limit": safe_limit, "sort": safe_sort})
    return request("GET", "/market/gifts?" + query, timeout=18)
