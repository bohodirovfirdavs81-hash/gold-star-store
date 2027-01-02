import base64
import hashlib
import hmac
import json
import logging
import re
import time
from datetime import datetime, timedelta, timezone
import urllib.parse
import urllib.request

from functools import wraps
from urllib.parse import parse_qsl

from flask import Blueprint, jsonify, request, g, Response

import config
import database as db
import shop
import payments
import admin
import autopay
import tolovapi_service
import paystars
from seed_catalog import stars_price_breakdown
from utils import bot as telegram_bot, h, uzs


logger = logging.getLogger(__name__)

api = Blueprint("api", __name__, url_prefix="/api")


def success(data=None, message="OK", status=200):
    return jsonify({
        "ok": True,
        "message": message,
        "data": data,
    }), status


def error(message, status=400):
    return jsonify({
        "ok": False,
        "error": str(message),
    }), status


def validate_init_data(init_data: str) -> dict:
    if not init_data or not isinstance(init_data, str):
        raise ValueError("Отсутствуют данные Telegram")

    if len(init_data) > 16384:
        raise ValueError("Слишком большой initData")

    try:
        pairs = parse_qsl(
            init_data,
            keep_blank_values=True,
            strict_parsing=True,
        )
    except ValueError as exc:
        raise ValueError("Некорректный initData") from exc

    data = {}

    for key, value in pairs:
        if key in data:
            raise ValueError(
                "Повторяющиеся параметры initData"
            )

        data[key] = value

    received_hash = data.pop("hash", None)

    if not received_hash or not re.fullmatch(
        r"[0-9a-fA-F]{64}",
        received_hash,
    ):
        raise ValueError(
            "Отсутствует подпись Telegram"
        )

    bot_token = str(
        getattr(config, "BOT_TOKEN", "") or ""
    ).strip()

    if not bot_token:
        raise ValueError("BOT_TOKEN не настроен")

    data_check_string = "\n".join(
        f"{key}={value}"
        for key, value in sorted(data.items())
    )

    secret_key = hmac.new(
        b"WebAppData",
        bot_token.encode("utf-8"),
        hashlib.sha256,
    ).digest()

    calculated_hash = hmac.new(
        secret_key,
        data_check_string.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(
        calculated_hash,
        received_hash.lower(),
    ):
        raise ValueError(
            "Недействительная подпись Telegram"
        )

    try:
        auth_date = int(data.get("auth_date", "0"))
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Некорректная дата авторизации"
        ) from exc

    now = int(time.time())

    try:
        max_age = int(
            getattr(
                config,
                "INIT_DATA_MAX_AGE_SEC",
                86400,
            )
        )
    except (TypeError, ValueError):
        max_age = 86400

    if auth_date <= 0 or auth_date > now + 60:
        raise ValueError(
            "Некорректная дата авторизации"
        )

    if max_age <= 0 or now - auth_date > max_age:
        raise ValueError(
            "Срок действия авторизации истёк"
        )

    try:
        user = json.loads(data.get("user", "{}"))
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Некорректные данные пользователя"
        ) from exc

    if not isinstance(user, dict):
        raise ValueError(
            "Некорректные данные пользователя"
        )

    try:
        user_id = int(user.get("id", 0))
    except (TypeError, ValueError):
        user_id = 0

    if user_id <= 0:
        raise ValueError(
            "Не удалось определить пользователя"
        )

    user["id"] = user_id

    return {
        "user": user,
        "auth_date": auth_date,
        "query_id": data.get("query_id"),
    }


REQUIRED_CHANNEL = "@GoldStarUz_News"


def _telegram_user_is_subscribed(user_id: int) -> bool:
    token = str(
        getattr(config, "BOT_TOKEN", "") or ""
    ).strip()

    if not token:
        raise RuntimeError("BOT_TOKEN не настроен")

    query = urllib.parse.urlencode({
        "chat_id": REQUIRED_CHANNEL,
        "user_id": int(user_id),
    })

    url = (
        f"https://api.telegram.org/bot{token}"
        f"/getChatMember?{query}"
    )

    request_obj = urllib.request.Request(
        url,
        headers={"Accept": "application/json"},
        method="GET",
    )

    with urllib.request.urlopen(
        request_obj,
        timeout=8,
    ) as response:
        payload = json.loads(
            response.read().decode("utf-8")
        )

    if not payload.get("ok"):
        raise RuntimeError(
            "Telegram не подтвердил проверку подписки"
        )

    member = payload.get("result") or {}
    status = member.get("status")

    return (
        status in ("member", "administrator", "creator")
        or (
            status == "restricted"
            and bool(member.get("is_member"))
        )
    )


def require_telegram_user(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        init_data = request.headers.get(
            "X-Telegram-Init-Data",
            "",
        )

        if not init_data:
            authorization = request.headers.get(
                "Authorization",
                "",
            )

            if authorization.lower().startswith("tma "):
                init_data = authorization[4:]

        try:
            verified = validate_init_data(init_data)

            telegram_user = verified["user"]

            db.upsert_user(telegram_user)

            g.telegram_user = telegram_user
            g.telegram_user_id = telegram_user["id"]

            if int(telegram_user["id"]) not in config.ADMIN_IDS:
                try:
                    subscribed = _telegram_user_is_subscribed(
                        telegram_user["id"]
                    )
                except Exception:
                    logger.exception(
                        "Не удалось проверить подписку Mini App"
                    )

                    return error(
                        "Не удалось проверить подписку. Попробуйте позже.",
                        503,
                    )

                if not subscribed:
                    return error(
                        "Для использования магазина подпишитесь на @GoldStarUz_News",
                        403,
                    )

            return function(*args, **kwargs)

        except ValueError as exc:
            return error(str(exc), 401)

        except Exception:
            logger.exception(
                "Ошибка авторизации Mini App"
            )

            return error(
                "Ошибка авторизации",
                500,
            )

    return wrapper


def _user_id() -> int:
    return int(g.telegram_user_id)


def _body() -> dict:
    data = request.get_json(silent=True)

    return data if isinstance(data, dict) else {}


def _positive_int(
    value,
    name: str,
    maximum: int = 10**12,
) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Некорректное значение: {name}"
        ) from exc

    if number <= 0 or number > maximum:
        raise ValueError(
            f"Недопустимое значение: {name}"
        )

    return number


def _dict_or_empty(value):
    return dict(value) if value else {}


def _get_order_transaction(order_id: int, user_id: int):
    row = db.q_one(
        """
        SELECT *
        FROM wallet_transactions
        WHERE user_id = ?
          AND reference_type = 'wallet_order'
          AND reference_id = ?
          AND transaction_type = 'purchase'
        ORDER BY id DESC
        LIMIT 1
        """,
        (
            int(user_id),
            str(order_id),
        ),
    )

    return dict(row) if row else None


def _order_with_receipt(order):
    result = dict(order)

    transaction = _get_order_transaction(
        result["id"],
        result["user_id"],
    )

    result["receipt"] = {
        "transaction": transaction,
        "balance_after": (
            transaction.get("balance_after")
            if transaction else None
        ),
        "bonus_after": (
            transaction.get("bonus_after")
            if transaction else None
        ),
        "balance_used_uzs": (
            transaction.get("balance_delta") * -1
            if transaction else None
        ),
        "bonus_used_uzs": (
            transaction.get("bonus_delta") * -1
            if transaction else None
        ),
        "transaction_created_at": (
            transaction.get("created_at")
            if transaction else None
        ),
    }

    return result


def _topup_card_data() -> dict:
    card_type = str(
        getattr(config, "TOPUP_CARD_TYPE", "UZCARD") or "UZCARD"
    ).strip().upper()

    card_number = str(
        getattr(config, "TOPUP_CARD_NUMBER", "") or ""
    ).strip()

    recipient_name = str(
        getattr(config, "TOPUP_RECIPIENT_NAME", "") or ""
    ).strip()

    legacy_requisites = str(
        getattr(config, "TOPUP_REQUISITES", "") or ""
    ).strip()

    requisites = legacy_requisites or card_number

    return {
        "card_type": card_type,
        "card_number": card_number,
        "recipient_name": recipient_name,
        "requisites": requisites,
    }


def _topup_bot_url(topup_id: int) -> str:
    username = str(
        getattr(
            config,
            "BOT_USERNAME",
            "gold_star_shop_uz_bot",
        ) or "gold_star_shop_uz_bot"
    ).strip().lstrip("@")

    return (
        f"https://t.me/{username}"
        f"?start=topup_{int(topup_id)}"
    )


def _notify_admins_about_topup(topup_id: int):
    sender = getattr(
        admin,
        "send_topup_to_admins",
        None,
    )

    if not callable(sender):
        logger.error(
            "В admin.py отсутствует send_topup_to_admins"
        )
        return

    try:
        sender(int(topup_id))
    except Exception:
        logger.exception(
            "Не удалось уведомить администраторов о пополнении #%s",
            topup_id,
        )


@api.get("/health")
def health():
    return success({
        "service": "Gold Star API",
        "status": "online",
    })


@api.get("/public-config")
def public_config():
    return success({
        "brand": getattr(
            config,
            "BRAND",
            "Gold Star",
        ),
        "bot_username": str(
            getattr(
                config,
                "BOT_USERNAME",
                "GoldStar_uz_bot",
            ) or "GoldStar_uz_bot"
        ).strip().lstrip("@"),
        "support_username": "GoldStar_Community",
    })


@api.post("/paystars/verify")
@require_telegram_user
def paystars_verify():
    data = _body()
    user_id = _user_id()
    try:
        if not getattr(config, "PAYSTARS_PURCHASES_ENABLED", True):
            return error("PayStars отключён. Покупки временно недоступны.", 503)
        if not getattr(config, "PAYSTARS_API_KEY", ""):
            return error("PayStars пока не настроен на сервере", 503)
        if not db.check_and_record_rate_limit(f"paystars-verify:{user_id}", 12, 60):
            return error("Слишком много проверок. Подождите минуту.", 429)
        active_order = db.q_one(
            "SELECT id FROM wallet_orders WHERE user_id = ? AND paystars_kind IN ('stars','premium') AND status = 'processing' ORDER BY id DESC LIMIT 1",
            (user_id,),
        )
        if active_order:
            return error("У вас уже есть заказ PayStars в обработке. Сначала обновите его статус в истории.", 409)

        product_id = _positive_int(data.get("product_id"), "product_id", maximum=100000000)
        product = shop.get_product(product_id)
        if not product or not product.get("is_active", product.get("active", 1)):
            return error("Товар недоступен", 404)
        kind = str(product.get("category_slug") or "").lower()
        if kind not in ("stars", "premium"):
            return error("Этот товар не относится к PayStars", 400)

        recipient = str(data.get("recipient") or "").strip().lstrip("@")
        if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", recipient):
            return error("Укажите корректный Telegram username получателя", 400)
        username = recipient.lower()

        sku = str(product.get("sku") or "").lower()
        title = str(product.get("title") or "")
        if kind == "stars":
            custom_quantity = data.get("custom_quantity")
            if custom_quantity not in (None, ""):
                quantity = _positive_int(custom_quantity, "custom_quantity", maximum=10000)
                if quantity < 50:
                    return error("Минимальное количество — 50 Stars", 400)
            else:
                match = re.search(r"(?:^|_)(\d{1,5})$", sku) or re.search(r"\b(\d{1,5})\b", title)
                if not match:
                    return error("Не удалось определить количество Stars в товаре", 400)
                quantity = int(match.group(1))
                if quantity < 50 or quantity > 10000:
                    return error("Количество Stars должно быть от 50 до 10 000", 400)
            months = None
        else:
            match = re.search(r"(?:^|_)(3|6|12)m?$", sku) or re.search(r"\b(3|6|12)\s*(?:мес|month)", title, re.I)
            if not match:
                return error("Premium поддерживает периоды 3, 6 или 12 месяцев", 400)
            months = int(match.group(1))
            if months not in (3, 6, 12):
                return error("Недопустимый период Premium", 400)
            quantity = None

        checked = paystars.check_username(username, kind)
        if not bool(checked.get("valid")) or not checked.get("verification_token"):
            if kind == "premium" and checked.get("premium_active"):
                return error("У получателя уже активен Telegram Premium", 422)
            return error("PayStars не подтвердил этого получателя. Проверьте username.", 422)

        quote_usd = paystars.quote(kind, username, quantity=quantity, months=months)
        fx_rate, fx_date = paystars.cbu_usd_rate()
        from decimal import Decimal, ROUND_CEILING

        markup = Decimal(str(getattr(config, "PAYSTARS_MARKUP_PERCENT", 15)))
        price_uzs = int(
            (quote_usd * fx_rate * (Decimal("1") + markup / Decimal("100"))).quantize(
                Decimal("1"),
                rounding=ROUND_CEILING,
            )
        )

        if price_uzs <= 0 or price_uzs > 2_000_000_000:
            return error("Рассчитанная цена выходит за допустимые пределы", 422)

        verification_id = __import__("uuid").uuid4().hex
        idempotency_key = "gssps_" + __import__("uuid").uuid4().hex
        expires_in = min(180, max(30, int(checked.get("verification_expires_in") or 180)))
        expires_at = time.time() + expires_in
        db.execute(
            """INSERT INTO paystars_verifications
               (id, user_id, product_id, username, kind, quantity, months, nickname,
                photo_url, premium_active, verification_token, usd_quote, fx_rate,
                fx_date, price_uzs, idempotency_key, status, expires_at, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)""",
            (verification_id, user_id, product_id, username, kind, quantity, months,
             str(checked.get("nickname") or "")[:160], str(checked.get("photo_url") or "")[:1000],
             1 if checked.get("premium_active") else 0, str(checked["verification_token"]),
             str(quote_usd), str(fx_rate), fx_date, price_uzs, idempotency_key,
             expires_at, db.now()),
        )
        discount_percent = 0
        discounted_price_uzs = price_uzs

        return success({
            "verification_id": verification_id,
            "kind": kind,
            "username": username,
            "nickname": str(checked.get("nickname") or "Telegram пользователь"),
            "photo_url": str(checked.get("photo_url") or ""),
            "premium_active": bool(checked.get("premium_active")),
            "quantity": quantity,
            "months": months,
            "original_price_uzs": price_uzs,
            "price_uzs": discounted_price_uzs,
            "discount_percent": discount_percent,
            "fx_rate": str(fx_rate),
            "fx_date": fx_date,
            "usd_quote": str(quote_usd),
            "markup_percent": int(markup),
            "expires_in": expires_in,
        })
    except ValueError as exc:
        return error(str(exc), 400)
    except paystars.PayStarsError as exc:
        logger.warning("PayStars verify error: %s", exc.code)
        return error(str(exc), exc.status)
    except shop.ShopError as exc:
        return error(str(exc), 400)
    except Exception:
        logger.exception("PayStars verification failed")
        return error("Не удалось проверить получателя. Повторите позже.", 500)


@api.post("/paystars/confirm")
@require_telegram_user
def paystars_confirm():
    data = _body()
    user_id = _user_id()
    verification_id = str(data.get("verification_id") or "").strip()
    if not verification_id or len(verification_id) > 80:
        return error("Проверка получателя не найдена", 400)
    if not getattr(config, "PAYSTARS_PURCHASES_ENABLED", True):
        return error("Покупки временно недоступны. Попробуйте позже.", 503)

    verification = db.q_one(
        "SELECT * FROM paystars_verifications WHERE id = ? AND user_id = ?",
        (verification_id, user_id),
    )
    if not verification:
        return error("Проверка получателя не найдена", 404)
    verification = dict(verification)

    existing_order = db.q_one(
        "SELECT * FROM wallet_orders WHERE user_id = ? AND idempotency_key = ?",
        (user_id, verification["idempotency_key"]),
    )
    if existing_order:
        order = dict(existing_order)
        if order.get("status") in ("delivered", "refunded"):
            return success({
                "order_id": int(order["id"]), "status": order["status"],
                "balance_used_uzs": int(order.get("balance_used_uzs") or 0),
                "bonus_used_uzs": int(order.get("bonus_used_uzs") or 0),
                "txid": order.get("paystars_txid"),
            }, "Статус заказа уже окончательный")
    else:
        if verification["status"] != "pending" or float(verification["expires_at"] or 0) < time.time():
            return error("Проверка получателя истекла. Начните проверку заново.", 409)
        kind = str(verification["kind"])
        request_payload = {
            "username": verification["username"],
            "verification_token": verification["verification_token"],
            "currency": "USD",
            "max_usd": float(verification["usd_quote"]),
        }
        if kind == "stars":
            request_payload["quantity"] = int(verification["quantity"])
        else:
            request_payload["months"] = int(verification["months"])
        import json as _json
        try:
            order = shop.create_paystars_wallet_order(
                user_id=user_id,
                product_id=int(verification["product_id"]),
                recipient=str(verification["username"]),
                total_price_uzs=int(verification["price_uzs"]),
                verification_id=verification_id,
                idempotency_key=str(verification["idempotency_key"]),
                paystars_kind=kind,
                request_json=_json.dumps(request_payload, ensure_ascii=False, separators=(",", ":")),
                verification_token=str(verification["verification_token"]),
                usd_quote=str(verification["usd_quote"]),
                fx_rate=str(verification["fx_rate"]),
                fx_date=str(verification["fx_date"]),
            )
        except shop.ShopError as exc:
            return error(str(exc), 400)


    if order.get("paystars_order_id"):
        return success({
            "order_id": int(order["id"]), "status": order.get("status") or "processing",
            "balance_used_uzs": int(order.get("balance_used_uzs") or 0),
            "bonus_used_uzs": int(order.get("bonus_used_uzs") or 0),
            "retry_after_seconds": 2,
        }, "Заказ уже зарегистрирован")

    try:
        import json as _json
        payload = _json.loads(order.get("paystars_request_json") or "{}")
        result = paystars.buy(
            str(order.get("paystars_kind") or verification["kind"]),
            payload,
            str(order.get("paystars_idempotency_key") or verification["idempotency_key"]),
        )
        provider_order_id = result.get("order_id")
        provider_status = str(result.get("status") or "processing").lower()
        txid = str(result.get("txid") or result.get("transaction_id") or "")[:200]
        db.execute(
            """UPDATE wallet_orders SET paystars_order_id = ?, paystars_status = ?, paystars_txid = ?,
               status = 'processing', updated_at = ? WHERE id = ? AND user_id = ?""",
            (str(provider_order_id) if provider_order_id is not None else None, provider_status, txid, db.now(), int(order["id"]), user_id),
        )
        _sync_paystars_local_order(int(order["id"]), user_id, result)
        updated_order = shop.get_wallet_order(int(order["id"])) or order
        return success({
            "order_id": int(order["id"]),
            "status": str(updated_order.get("status") or "processing"),
            "balance_used_uzs": int(updated_order.get("balance_used_uzs") or 0),
            "bonus_used_uzs": int(updated_order.get("bonus_used_uzs") or 0),
            "retry_after_seconds": 2,
            "txid": updated_order.get("paystars_txid"),
        }, "Заказ отправлен в PayStars", 201)
    except paystars.PayStarsError as exc:
        logger.warning("PayStars purchase response: %s", exc.code)
        if not exc.uncertain:
            try:
                refunded = shop.refund_paystars_wallet_order_once(int(order["id"]), str(exc))
                db.execute(
                    "UPDATE wallet_orders SET paystars_status = ?, updated_at = ? WHERE id = ?",
                    ("failed", db.now(), int(order["id"])),
                )
                final_order = shop.get_wallet_order(int(order["id"])) or refunded
                return success({
                    "order_id": int(order["id"]),
                    "status": "refunded",
                    "balance_used_uzs": int(final_order.get("balance_used_uzs") or 0),
                    "bonus_used_uzs": int(final_order.get("bonus_used_uzs") or 0),
                    "txid": final_order.get("paystars_txid"),
                }, "Покупка не выполнена. Средства возвращены на баланс.")
            except Exception:
                logger.exception("PayStars order refund failed")
        return success({
            "order_id": int(order["id"]),
            "status": "processing",
            "balance_used_uzs": int(order.get("balance_used_uzs") or 0),
            "bonus_used_uzs": int(order.get("bonus_used_uzs") or 0),
            "retry_after_seconds": 5,
        }, "Ответ PayStars ожидается. Не создавайте новый заказ — обновите статус этого заказа.", 202)
    except Exception:
        logger.exception("PayStars confirm failed")
        return success({
            "order_id": int(order["id"]), "status": "processing",
            "balance_used_uzs": int(order.get("balance_used_uzs") or 0),
            "bonus_used_uzs": int(order.get("bonus_used_uzs") or 0),
            "retry_after_seconds": 5,
        }, "Заказ сохранён. Проверьте его статус позже.", 202)


def _sync_paystars_local_order(order_id: int, user_id: int, provider_result=None):
    order = shop.get_wallet_order(order_id)
    if not order or int(order["user_id"]) != int(user_id):
        return None
    result = provider_result
    provider_id = order.get("paystars_order_id")
    if provider_id:
        try:
            result = paystars.order_status(provider_id)
        except paystars.PayStarsError as exc:
            logger.warning("PayStars status lookup deferred: %s", exc.code)
            return order
    if not isinstance(result, dict):
        return order
    status = str(result.get("status") or order.get("paystars_status") or "processing").lower()
    txid = str(result.get("txid") or result.get("transaction_id") or result.get("hash") or order.get("paystars_txid") or "")[:200]
    if status in ("completed", "complete", "success", "delivered"):
        local_status = "delivered"
        with db.tx() as conn:
            conn.execute(
                """UPDATE wallet_orders SET status = 'delivered', paystars_status = ?, paystars_txid = ?,
                   updated_at = ? WHERE id = ? AND user_id = ? AND status IN ('processing','paid')""",
                (status, txid, db.now(), order_id, user_id),
            )
    elif status in ("failed", "error", "cancelled", "canceled", "rejected", "refunded"):
        local_status = "refunded"
        shop.refund_paystars_wallet_order_once(order_id, "PayStars: заказ завершился статусом " + status)
        db.execute(
            "UPDATE wallet_orders SET paystars_status = ?, paystars_txid = ?, updated_at = ? WHERE id = ? AND user_id = ?",
            (status, txid, db.now(), order_id, user_id),
        )
    else:
        local_status = "processing"
        db.execute(
            "UPDATE wallet_orders SET paystars_status = ?, paystars_txid = ?, updated_at = ? WHERE id = ? AND user_id = ?",
            (status, txid, db.now(), order_id, user_id),
        )
    return shop.get_wallet_order(order_id)


@api.get("/paystars/orders/<int:order_id>/sync")
@require_telegram_user
def paystars_sync_order(order_id):
    user_id = _user_id()
    if not db.check_and_record_rate_limit(f"paystars-sync:{user_id}", 6, 60):
        return error("Слишком частое обновление статуса. Подождите немного.", 429)
    order = shop.get_wallet_order(order_id)
    if not order or int(order["user_id"]) != user_id or not order.get("paystars_kind"):
        return error("Заказ не найден", 404)
    if order.get("status") in ("delivered", "refunded"):
        return success({
            "order_id": int(order["id"]), "status": order["status"],
            "txid": order.get("paystars_txid"),
            "balance_used_uzs": int(order.get("balance_used_uzs") or 0),
            "bonus_used_uzs": int(order.get("bonus_used_uzs") or 0),
        })
    try:
        if not order.get("paystars_order_id"):
            if not getattr(config, "PAYSTARS_PURCHASES_ENABLED", True):
                return success({"order_id": order_id, "status": "processing", "retry_after_seconds": 5})
            import json as _json
            payload = _json.loads(order.get("paystars_request_json") or "{}")
            result = paystars.buy(
                str(order["paystars_kind"]), payload,
                str(order.get("paystars_idempotency_key") or ""),
            )
            provider_order_id = result.get("order_id")
            db.execute(
                """UPDATE wallet_orders SET paystars_order_id = ?, paystars_status = ?,
                   paystars_txid = ?, updated_at = ? WHERE id = ? AND user_id = ?""",
                (str(provider_order_id) if provider_order_id is not None else None,
                 str(result.get("status") or "processing"),
                 str(result.get("txid") or result.get("transaction_id") or "")[:200],
                 db.now(), order_id, user_id),
            )
            order = _sync_paystars_local_order(order_id, user_id, result)
        else:
            order = _sync_paystars_local_order(order_id, user_id)
        order = order or shop.get_wallet_order(order_id)
        return success({
            "order_id": int(order_id),
            "status": order.get("status") or "processing",
            "txid": order.get("paystars_txid"),
            "balance_used_uzs": int(order.get("balance_used_uzs") or 0),
            "bonus_used_uzs": int(order.get("bonus_used_uzs") or 0),
            "retry_after_seconds": 3,
        })
    except paystars.PayStarsError as exc:
        logger.warning("PayStars sync error: %s", exc.code)
        if not exc.uncertain:
            try:
                shop.refund_paystars_wallet_order_once(order_id, str(exc))
                db.execute("UPDATE wallet_orders SET paystars_status = 'failed', updated_at = ? WHERE id = ?", (db.now(), order_id))
                return success({"order_id": order_id, "status": "refunded"})
            except Exception:
                logger.exception("PayStars sync refund failed")
        return success({"order_id": order_id, "status": "processing", "retry_after_seconds": 5})
    except Exception:
        logger.exception("PayStars order sync failed")
        return success({"order_id": order_id, "status": "processing", "retry_after_seconds": 5})


@api.get("/me/avatar")
@require_telegram_user
def me_avatar():
    """Return the authenticated Telegram user's profile photo without exposing the bot token."""
    try:
        photos = telegram_bot.get_user_profile_photos(
            _user_id(),
            limit=1,
        )
        photo_sets = getattr(photos, "photos", None) or []
        if not photo_sets or not photo_sets[0]:
            return error("Фото профиля Telegram не найдено", 404)

        # Telegram returns photo sizes in ascending order; the last one is largest.
        photo = photo_sets[0][-1]
        file_info = telegram_bot.get_file(photo.file_id)
        image_bytes = telegram_bot.download_file(file_info.file_path)
        if not image_bytes:
            return error("Не удалось загрузить фото профиля", 502)

        import mimetypes
        mime_type = mimetypes.guess_type(str(file_info.file_path))[0]
        if mime_type not in ("image/jpeg", "image/png", "image/webp"):
            mime_type = "image/jpeg"

        return Response(
            image_bytes,
            mimetype=mime_type,
            headers={
                "Cache-Control": "private, no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Expires": "0",
                "X-Content-Type-Options": "nosniff",
            },
        )
    except Exception:
        logger.warning(
            "Не удалось получить фото Telegram для пользователя %s",
            _user_id(),
            exc_info=True,
        )
        return error("Фото профиля временно недоступно", 502)


@api.get("/me")
@require_telegram_user
def me():
    user_id = _user_id()

    user = db.get_user(user_id)
    wallet = db.get_wallet(user_id)

    if not user:
        return error(
            "Пользователь не найден",
            404,
        )

    wallet_data = _dict_or_empty(wallet)

    if not wallet_data:
        wallet_data = {
            "balance_uzs": 0,
            "bonus_uzs": 0,
        }

    order_stats = db.q_one(
        """
        SELECT
            COUNT(*) AS total_orders,
            SUM(
                CASE
                    WHEN status = 'delivered' THEN 1
                    ELSE 0
                END
            ) AS completed_orders,
            SUM(
                CASE
                    WHEN status IN ('paid', 'processing', 'delivered') THEN 1
                    ELSE 0
                END
            ) AS successful_purchases
        FROM wallet_orders
        WHERE user_id = ?
        """,
        (user_id,),
    )

    stats = {
        "total_orders": 0,
        "completed_orders": 0,
        "successful_purchases": 0,
    }

    if order_stats:
        stats["total_orders"] = int(
            order_stats["total_orders"] or 0
        )

        stats["completed_orders"] = int(
            order_stats["completed_orders"] or 0
        )
        stats["successful_purchases"] = int(
            order_stats["successful_purchases"] or 0
        )

    topup_stats = db.q_one(
        """
        SELECT
            COALESCE((
                SELECT SUM(amount_uzs)
                FROM topups
                WHERE user_id = ? AND status = 'approved'
            ), 0)
            +
            COALESCE((
                SELECT SUM(requested_amount_uzs)
                FROM tolovapi_orders
                WHERE user_id = ? AND credited = 1
            ), 0) AS total_topups_uzs
        """,
        (user_id, user_id),
    )
    stats["total_topups_uzs"] = int((topup_stats or {}).get("total_topups_uzs") or 0)

    preference = db.q_one(
        "SELECT language_code FROM user_preferences WHERE user_id = ?",
        (user_id,),
    )
    saved_language = str((preference or {}).get("language_code") or "")
    if saved_language not in ("ru", "uz", "en"):
        saved_language = ""

    return success({
        "language_code": saved_language,
        "brand": getattr(
            config,
            "BRAND",
            "Gold Star",
        ),
        "user": dict(user),
        "is_admin": user_id in config.ADMIN_IDS,
        "wallet": wallet_data,
        "stats": stats,
        "topup_config": {
            "minimum": int(
                getattr(
                    config,
                    "TOPUP_MIN_UZS",
                    1000,
                )
            ),
            "maximum": int(
                getattr(
                    config,
                    "TOPUP_MAX_UZS",
                    100000000,
                )
            ),
        },
    })


@api.post("/language")
@require_telegram_user
def save_language():
    language_code = str(_body().get("language_code") or "").strip().lower()
    if language_code not in ("ru", "uz", "en"):
        return error("Неизвестный язык", 400)
    db.execute(
        """
        INSERT INTO user_preferences (user_id, language_code, updated_at)
        VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(user_id) DO UPDATE SET
            language_code = excluded.language_code,
            updated_at = CURRENT_TIMESTAMP
        """,
        (_user_id(), language_code),
    )
    return success({"language_code": language_code})


@api.get("/recipients/<username>")
@require_telegram_user
def recipient_details(username):
    username = str(username or "").strip()
    username = username.lstrip("@")

    if not re.fullmatch(
r"[A-Za-z0-9_]{5,32}",
        username,
    ):
        return error(
            "Некорректный Telegram username"
        )

    row = db.q_one(
        """
        SELECT
            telegram_id,
            username,
            first_name,
            last_name
        FROM users
        WHERE LOWER(username) = LOWER(?)
        LIMIT 1
        """,
        (username,),
    )

    if not row:
        return success({
            "registered": False,
            "username": username,
            "profile": None,
            "message": (
                "Пользователь пока не найден среди клиентов Gold Star."
            ),
        })

    profile = dict(row)

    return success({
        "registered": True,
        "username": profile.get("username"),
        "profile": {
            "telegram_id": profile.get("telegram_id"),
            "username": profile.get("username"),
            "first_name": profile.get("first_name"),
            "last_name": profile.get("last_name"),
        },
        "message": "Профиль найден в Gold Star.",
    })


@api.get("/admin/telegram-gifts")
@require_telegram_user
def admin_telegram_gifts():
    """Read-only diagnostics: compare the live Telegram gift catalogue with Gold Star."""
    user_id = _user_id()
    if user_id not in config.ADMIN_IDS:
        return error("Недостаточно прав", 403)

    token = str(getattr(config, "BOT_TOKEN", "") or "").strip()
    if not token:
        return error("BOT_TOKEN не настроен", 503)

    url = f"https://api.telegram.org/bot{token}/getAvailableGifts"
    req = urllib.request.Request(
        url,
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))

        if not isinstance(payload, dict) or not payload.get("ok"):
            description = (
                payload.get("description", "Telegram API вернул ошибку")
                if isinstance(payload, dict) else "Некорректный ответ Telegram API"
            )
            return error(description, 502)

        result = payload.get("result") or {}
        raw_gifts = result.get("gifts") or []
        gifts = []
        for gift in raw_gifts:
            if not isinstance(gift, dict):
                continue
            sticker = gift.get("sticker") or {}
            gifts.append({
                "gift_id": str(gift.get("id") or ""),
                "star_count": int(gift.get("star_count") or 0),
                "upgrade_star_count": gift.get("upgrade_star_count"),
                "total_count": gift.get("total_count"),
                "remaining_count": gift.get("remaining_count"),
                "emoji": sticker.get("emoji"),
                "custom_emoji_id": sticker.get("custom_emoji_id"),
            })

        local_products = shop.get_products(
            category_slug="gifts",
            active_only=True,
            limit=100,
        )
        catalogue = [
            {
                "sku": str(item.get("sku") or ""),
                "title": str(item.get("title") or ""),
                "price_uzs": int(item.get("price_uzs") or 0),
                "fulfillment_mode": str(item.get("fulfillment_mode") or "manual"),
            }
            for item in local_products
        ]

        return success({
            "telegram_gifts_count": len(gifts),
            "telegram_gifts": gifts,
            "gold_star_gifts_count": len(catalogue),
            "gold_star_gifts": catalogue,
            "autodelivery_enabled": False,
        })
    except Exception:
        logger.exception("Не удалось получить список Telegram Gifts")
        return error(
            "Не удалось проверить подарки Telegram. Автовыдача не запускалась.",
            502,
        )


@api.get("/categories")
@require_telegram_user
def categories():
    rows = shop.get_categories()

    return success([
        dict(row) for row in rows
    ])


@api.get("/products")
@require_telegram_user
def products():
    category = request.args.get("category")

    try:
        limit = _positive_int(
            request.args.get("limit", 100),
            "limit",
            maximum=100,
        )

        offset = int(
            request.args.get("offset", 0)
        )

        if offset < 0:
            raise ValueError(
                "Некорректное значение: offset"
            )

        rows = shop.get_products(
            category_slug=category or None,
            active_only=True,
            limit=limit,
            offset=offset,
        )

        products_data = []
        for row in rows:
            product_data = dict(row)
            if str(product_data.get('category_slug') or '').lower() == 'stars':
                quantity = int(str(product_data.get('sku') or '').rsplit('_', 1)[-1])
                if quantity > 0:
                    regular_price, _ = stars_price_breakdown(quantity)
                    product_data['original_price_uzs'] = regular_price
            products_data.append(product_data)

    except ValueError as exc:
        return error(str(exc))


@api.get("/products/<int:product_id>")
@require_telegram_user
def product_details(product_id):
    product = shop.get_product(product_id)

    if not product:
        return error(
            "Товар не найден",
            404,
        )

    product_data = dict(product)

    if str(product_data.get('category_slug') or '').lower() == 'stars':
        quantity = int(str(product_data.get('sku') or '').rsplit('_', 1)[-1])
        if quantity > 0:
            regular_price, _ = stars_price_breakdown(quantity)
            product_data['original_price_uzs'] = regular_price

    if not product_data.get("active"):
        return error(
            "Товар недоступен",
            404,
        )

    return success(product_data)


@api.get("/history")
@require_telegram_user
def history():
    user_id = _user_id()

    orders = shop.list_wallet_orders(
        user_id,
        limit=100,
    )
    xtr_orders = payments.get_user_xtr_orders(user_id, limit=100)
    orders = [dict(row) for row in orders] + [
        {
            **dict(row),
            "currency": "XTR",
            "total_price_uzs": int(row.get("amount") or 0),
            "payment_method": "Telegram Stars",
        }
        for row in xtr_orders
    ]

    topups = payments.get_user_topups(
        user_id,
    )

    transactions = db.q_all(
        """
        SELECT *
        FROM wallet_transactions
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 100
        """,
        (user_id,),
    )

    # Uncredited TolovAPI requests are not represented in wallet_transactions.
    # Return only those rows here; credited requests already appear as wallet transactions.
    tolovapi_orders = db.q_all(
        """
        SELECT
            order_id AS id,
            requested_amount_uzs AS amount_uzs,
            transfer_amount_uzs,
            status,
            credited,
            created_at,
            paid_at,
            payment_id
        FROM tolovapi_orders
        WHERE user_id = ?
          AND credited = 0
        ORDER BY created_at DESC
        LIMIT 100
        """,
        (user_id,),
    )

    return success({
        "orders": orders,
        "tolovapi_orders": [dict(row) for row in tolovapi_orders],
        "topups": [
            dict(row) for row in topups
        ],
        "transactions": [
            dict(row) for row in transactions
        ],
    })


@api.get("/rating")
@require_telegram_user
def rating():
    """All-time leaderboard based on successfully credited wallet top-ups."""
    user_id = _user_id()
    rows = db.q_all(
        """
        SELECT
            transactions.user_id,
            COALESCE(NULLIF(TRIM(users.first_name), ''), NULLIF(TRIM(users.username), ''), 'Пользователь') AS display_name,
            SUM(transactions.balance_delta) AS total_uzs,
            COUNT(*) AS completed_topups
        FROM wallet_transactions AS transactions
        LEFT JOIN users ON users.telegram_id = transactions.user_id
        WHERE transactions.transaction_type = 'topup'
          AND transactions.balance_delta > 0
          AND transactions.user_id <> 8592565194
        GROUP BY transactions.user_id, users.first_name, users.username
        ORDER BY total_uzs DESC, completed_topups DESC, transactions.user_id ASC
        """,
    )

    leaderboard = []
    my_rank = None
    my_total = 0
    for rank, row in enumerate(rows, start=1):
        row_data = dict(row)
        item = {
            "rank": rank,
            "name": str(row_data.get("display_name") or "Пользователь")[:48],
            "total_uzs": int(row_data.get("total_uzs") or 0),
            "completed_topups": int(row_data.get("completed_topups") or 0),
            "is_me": int(row_data.get("user_id") or 0) == user_id,
        }
        if item["is_me"]:
            my_rank = rank
            my_total = item["total_uzs"]
        if rank <= 50:
            leaderboard.append(item)

    return success({
        "items": leaderboard,
        "my_rank": my_rank,
        "my_total_uzs": my_total,
        "period": "all_time",
    })


@api.get("/orders")
@require_telegram_user
def orders():
    rows = shop.list_wallet_orders(
        _user_id(),
        limit=100,
    )

    return success([
        dict(row) for row in rows
    ])


@api.get("/orders/<int:order_id>")
@require_telegram_user
def order_details(order_id):
    order = shop.get_wallet_order(order_id)

    if not order:
        return error(
            "Заказ не найден",
            404,
        )

    if int(order["user_id"]) != _user_id():
        return error(
            "Заказ не найден",
            404,
        )

    return success(
        _order_with_receipt(order)
    )


@api.post("/orders")
@require_telegram_user
def create_order():
    data = _body()

    try:
        product_id = _positive_int(
            data.get("product_id"),
            "product_id",
        )


        quantity = 1

        recipient = str(
            data.get("recipient", "")
        ).strip()

        idempotency_key = str(
            data.get("idempotency_key", "")
        ).strip()

        if not idempotency_key:
            return error(
                "Отсутствует ключ заказа"
            )

        if len(idempotency_key) > 128:
            return error(
                "Некорректный ключ заказа"
            )

        result = shop.create_wallet_order(
            user_id=_user_id(),
            product_id=product_id,
            qty=quantity,
            recipient=recipient,
            idempotency_key=idempotency_key,
        )

        result = _order_with_receipt(result)

        return success(
            result,
            "Заказ оформлен",
            201,
        )

    except ValueError as exc:
        return error(str(exc))

    except shop.ShopError as exc:
        return error(str(exc))

    except Exception:
        logger.exception(
            "Ошибка создания заказа"
        )

        return error(
            "Не удалось оформить заказ",
            500,
        )


@api.get("/topups")
@require_telegram_user
def topups():
    rows = payments.get_user_topups(
        _user_id(),
    )

    return success([
        dict(row) for row in rows
    ])


@api.post("/topups")
@require_telegram_user
def create_topup():
    data = _body()

    try:
        amount = _positive_int(
            data.get(
                "amount_uzs",
                data.get("amount"),
            ),
            "amount",
        )

        minimum = int(
            getattr(
                config,
                "TOPUP_MIN_UZS",
                1000,
            )
        )

        maximum = int(
            getattr(
                config,
                "TOPUP_MAX_UZS",
                100000000,
            )
        )

        if amount < minimum or amount > maximum:
            return error(
                f"Сумма должна быть от "
                f"{minimum} до {maximum} сум"
            )

        idempotency_key = str(
            data.get("idempotency_key", "")
        ).strip()

        if not idempotency_key:
            return error(
                "Отсутствует ключ заявки"
            )

        if len(idempotency_key) > 128:
            return error(
                "Некорректный ключ заявки"
            )

        result = payments.create_topup(
            user_id=_user_id(),
            amount_uzs=amount,
            idempotency_key=idempotency_key,
        )

        topup_data = dict(result)

        topup_id = int(topup_data["id"])

        card_data = _topup_card_data()

        response_data = dict(topup_data)
        response_data.update(card_data)

        response_data["bot_url"] = _topup_bot_url(
            topup_id
        )

        response_data["receipt_instruction"] = (
            "После перевода откройте бота Gold Star "
            "по кнопке отправки чека и отправьте скриншот "
            "или фотографию подтверждения оплаты. "
            "Заявка будет проверена администратором."
        )


        _notify_admins_about_topup(topup_id)

        return success(
            response_data,
            "Заявка на пополнение создана",
            201,
        )

    except payments.PaymentError as exc:
        logger.warning(
            "Не удалось создать заявку на пополнение: %s",
            exc,
        )

        return error(str(exc), 400)

    except ValueError as exc:
        return error(str(exc), 400)

    except Exception:
        logger.exception(
            "Ошибка создания пополнения"
        )

        return error(
            "Внутренняя ошибка при создании заявки. "
            "Попробуйте позже или обратитесь в поддержку.",
            500,
        )


@api.get("/topups/<int:topup_id>")
@require_telegram_user
def topup_details(topup_id):
    topup = payments.get_topup(topup_id)

    if not topup:
        return error(
            "Заявка не найдена",
            404,
        )

    if int(topup["user_id"]) != _user_id():
        return error(
            "Заявка не найдена",
            404,
        )

    result = dict(topup)
    result.update(_topup_card_data())
    result["bot_url"] = _topup_bot_url(topup_id)

    return success(result)


@api.post("/topups/<int:topup_id>/cancel")
@require_telegram_user
def cancel_topup(topup_id):
    try:
        result = payments.cancel_user_topup(
            topup_id=topup_id,
            user_id=_user_id(),
        )

        return success(
            dict(result),
            "Заявка отменена",
        )

    except payments.PaymentError as exc:
        return error(str(exc), 400)

    except Exception:
        logger.exception(
            "Ошибка отмены заявки на пополнение #%s",
            topup_id,
        )

        return error(
            "Не удалось отменить заявку. Попробуйте позже.",
            500,
        )


@api.get("/auto-topups/config")
@require_telegram_user
def auto_topup_config():
    enabled = bool(tolovapi_service.SHOP_ID and tolovapi_service.SHOP_KEY)
    active = None
    if enabled:
        row = db.fetchone("SELECT order_id FROM tolovapi_orders WHERE user_id = ? AND status IN ('creating','pending') ORDER BY created_at DESC LIMIT 1", (_user_id(),))
        if row:
            try:
                active = tolovapi_service.get_order(row["order_id"], _user_id())
            except tolovapi_service.TolovApiError:
                logger.exception("Не удалось обновить активный платёж TolovAPI")
                active = tolovapi_service.get_order(row["order_id"], _user_id(), refresh=False)
    return success({
        "enabled": enabled,
        "card_type": "BANK",
        "window_sec": tolovapi_service.WINDOW_SEC,
        "minimum": int(config.TOPUP_MIN_UZS),
        "maximum": int(config.TOPUP_MAX_UZS),
        "active": active,
    })


@api.post("/auto-topups")
@require_telegram_user
def auto_topup_create():
    user_id = _user_id()
    if not db.check_and_record_rate_limit(f"auto-topup:{user_id}", 8, 60):
        return error("Слишком много попыток. Подождите минуту.", 429)
    try:
        amount = _positive_int(_body().get("amount_uzs"), "amount")
        if not config.TOPUP_MIN_UZS <= amount <= config.TOPUP_MAX_UZS:
            return error("Сумма пополнения вне допустимого диапазона.", 400)
        data, existing = tolovapi_service.create_order(user_id, amount)
        return success(data, "Активная заявка" if existing else "Заявка TolovAPI создана", 200 if existing else 201)
    except tolovapi_service.TolovApiError as exc:
        if exc.error_code == "amount_busy":
            return jsonify({"ok": False, "code": "amount_busy", "error": str(exc),
                            "suggestions": []}), 409
        if exc.error_code == "network_error":
            return error(str(exc), 503)
        return error(str(exc), 400)
    except (ValueError, TypeError) as exc:
        return error(str(exc), 400)
    except Exception:
        logger.exception("Ошибка создания платежа TolovAPI")
        return error("Не удалось создать автопополнение. Проверьте активную заявку или обратитесь в поддержку.", 500)


@api.get("/auto-topups/<string:topup_id>")
@require_telegram_user
def auto_topup_details(topup_id):
    user_id = _user_id()
    status_check_pending = False
    try:
        data = tolovapi_service.get_order(topup_id, user_id)
    except tolovapi_service.TolovApiError:
        # The invoice is already stored locally. A temporary TolovAPI outage
        # must not prevent the user from reopening and viewing that invoice.
        logger.exception(
            "Не удалось обновить статус TolovAPI #%s; показываем сохранённую заявку",
            topup_id,
        )
        data = tolovapi_service.get_order(
            topup_id,
            user_id,
            refresh=False,
        )
        status_check_pending = True

    if not data:
        return error("Заявка не найдена", 404)

    if data["status"] == "paid":
        wallet = db.get_wallet(user_id)
        data["balance_uzs"] = int(wallet["balance_uzs"]) if wallet else 0

    if status_check_pending:
        data["status_check_pending"] = True
        data["status_message"] = (
            "Заявка загружена. Не удалось обновить статус оплаты; "
            "проверка повторится при следующем обновлении."
        )

    return success(data)


@api.post("/auto-topups/<string:topup_id>/cancel")
@require_telegram_user
def auto_topup_cancel(topup_id):
    try:
        return success(tolovapi_service.cancel_order(topup_id, _user_id()), "Заявка отменена")
    except tolovapi_service.TolovApiError as exc:
        return error(str(exc), 400)
    except Exception:
        logger.exception("Ошибка отмены платежа TolovAPI #%s", topup_id)
        return error("Не удалось отменить заявку. Проверьте её статус позже.", 500)


def _admin_api_guard(action: str):
    uid = _user_id()
    if uid not in config.ADMIN_IDS:
        try:
            db.record_admin_action(
                uid, "access_denied", "admin_api", action,
                {"path": request.path, "method": request.method},
            )
        except Exception:
            logger.exception("Не удалось записать отказ в доступе к админ API")
        return False
    return True


def _admin_log(uid: int, action: str, target_type: str = "", target_id: str = "", details=None):
    db.record_admin_action(
        int(uid), action, target_type or None,
        str(target_id) if target_id != "" else None,
        details if details is not None else "",
    )


@api.get("/admin/dashboard")
@require_telegram_user
def admin_dashboard():
    uid = _user_id()
    if not _admin_api_guard("dashboard"):
        return error("Доступ запрещён", 403)
    stats = admin.get_stats(uid)
    totals = db.fetchone("""
        SELECT
          (SELECT COUNT(*) FROM topups WHERE status='approved') AS approved_topups_count,
          (SELECT COUNT(*) FROM wallet_orders WHERE status='refunded') AS refunded_orders_count,
          (SELECT COALESCE(SUM(total_price_uzs),0) FROM wallet_orders WHERE status='delivered') AS delivered_volume_uzs,
          (SELECT COUNT(*) FROM admin_audit_log) AS audit_events
    """)
    data = dict(stats)
    data.update(dict(totals) if totals else {})
    return success(data)


@api.get("/admin/products")
@require_telegram_user
def admin_products():
    if not _admin_api_guard("products"):
        return error("Доступ запрещён", 403)
    rows = db.fetchall("""
        SELECT p.id, p.sku, p.title, p.description, p.price_uzs, p.price_xtr,
               p.active, p.stock, p.fulfillment_mode, p.sort_order,
               c.slug AS category_slug, c.title AS category_title
        FROM products p
        LEFT JOIN categories c ON c.id=p.category_id
        ORDER BY c.sort_order, p.sort_order, p.id
    """)
    return success([dict(row) for row in rows])


@api.patch("/admin/products/<int:product_id>")
@require_telegram_user
def admin_update_product(product_id: int):
    uid = _user_id()
    if not _admin_api_guard("update_product"):
        return error("Доступ запрещён", 403)
    body = _body()
    allowed = {"price_uzs", "price_xtr", "active", "stock"}
    if not body or not set(body).issubset(allowed):
        return error("Переданы недопустимые поля")
    product = db.fetchone("SELECT * FROM products WHERE id=?", (product_id,))
    if not product:
        return error("Товар не найден", 404)
    before = {key: product[key] for key in allowed}
    changes = {}
    try:
        if "price_uzs" in body:
            value = int(body["price_uzs"])
            if value < 0 or value > 1_000_000_000:
                raise ValueError("Цена в сумах должна быть от 0 до 1 000 000 000")
            changes["price_uzs"] = value
        if "price_xtr" in body:
            value = int(body["price_xtr"])
            if value < 0 or value > 10_000_000:
                raise ValueError("Цена XTR вне допустимого диапазона")
            changes["price_xtr"] = value
        if "active" in body:
            if not isinstance(body["active"], bool):
                raise ValueError("Поле active должно быть true или false")
            changes["active"] = 1 if body["active"] else 0
        if "stock" in body:
            value = body["stock"]
            if value is not None:
                value = int(value)
                if value < 0 or value > 1_000_000_000:
                    raise ValueError("Некорректный остаток товара")
            changes["stock"] = value
    except (TypeError, ValueError) as exc:
        try:
            _admin_log(uid, "update_product_failed", "product", product_id,
                       {"error": str(exc), "input": body})
        except Exception:
            logger.exception("Не удалось записать ошибку изменения товара")
        return error(str(exc))

    if not changes:
        return error("Нет изменений для сохранения")
    changes["updated_at"] = db.now()
    assignments = ", ".join(f"{key}=?" for key in changes)
    try:
        with db.transaction():
            db.execute(
                f"UPDATE products SET {assignments} WHERE id=?",
                (*changes.values(), product_id),
            )
            after = db.fetchone("SELECT * FROM products WHERE id=?", (product_id,))
            changed_fields = {
                key: {"old": before[key], "new": after[key]}
                for key in changes if key != "updated_at" and before[key] != after[key]
            }
            _admin_log(uid, "update_product", "product", product_id,
                       {"title": product["title"], "changes": changed_fields})
    except Exception:
        logger.exception("Ошибка изменения товара из админ-панели")
        try:
            _admin_log(uid, "update_product_failed", "product", product_id,
                       {"input": body, "error": "database_error"})
        except Exception:
            logger.exception("Не удалось записать ошибку изменения товара")
        return error("Не удалось сохранить изменения", 500)
    return success(dict(after), "Изменения сохранены")


@api.get("/admin/users")
@require_telegram_user
def admin_users():
    if not _admin_api_guard("users"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    offset = max(int(request.args.get("offset", 0)), 0)
    rows = db.fetchall("""
        SELECT u.telegram_id, u.username, u.first_name, u.last_name,
               u.created_at, u.updated_at,
               COALESCE(w.balance_uzs,0) AS balance_uzs,
               COALESCE(w.bonus_uzs,0) AS bonus_uzs,
               (SELECT COUNT(*) FROM wallet_orders o WHERE o.user_id=u.telegram_id) AS orders_count,
               (SELECT COUNT(*) FROM topups t WHERE t.user_id=u.telegram_id) AS topups_count
        FROM users u LEFT JOIN wallets w ON w.user_id=u.telegram_id
        ORDER BY u.created_at DESC LIMIT ? OFFSET ?
    """, (limit, offset))
    return success([dict(row) for row in rows])


@api.get("/admin/orders")
@require_telegram_user
def admin_orders():
    if not _admin_api_guard("orders"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    rows = db.fetchall("SELECT * FROM wallet_orders ORDER BY id DESC LIMIT ?", (limit,))
    xtr_rows = db.fetchall("SELECT * FROM xtr_orders ORDER BY id DESC LIMIT ?", (limit,))
    combined = [dict(row) for row in rows] + [
        {
            **dict(row),
            "currency": "XTR",
            "total_price_uzs": int(row["amount"] or 0),
            "payment_method": "Telegram Stars",
            "order_type": "telegram_stars",
        }
        for row in xtr_rows
    ]
    combined.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
    return success(combined[:limit])


@api.post("/admin/xtr-orders/<int:order_id>/fulfill")
@require_telegram_user
def admin_fulfill_xtr_order(order_id: int):
    uid = _user_id()
    if not _admin_api_guard("fulfill_xtr_order"):
        return error("Доступ запрещён", 403)
    body = _body() or {}
    comment = str(body.get("comment") or "").strip()[:500]
    try:
        result = payments.fulfill_xtr_order_once(order_id, uid, comment)
        order = result.get("order") or {}
        try:
            telegram_bot.send_message(
                int(order["user_id"]),
                (
                    f"✅ <b>Ваш Stars-заказ #{order_id} выдан!</b>\n\n"
                    f"Товар: {h(order.get('product_title') or 'Товар')}\n"
                    f"Сумма: {int(order.get('amount') or 0)} ⭐"
                ),
                parse_mode="HTML",
            )
        except Exception:
            logger.exception("Не удалось уведомить пользователя о выдаче Stars-заказа #%s", order_id)
        return success(result, "Stars-заказ отмечен как выданный")
    except payments.PaymentError as exc:
        return error(str(exc), 409)
    except Exception:
        logger.exception("Ошибка выдачи Stars-заказа #%s", order_id)
        return error("Не удалось обновить Stars-заказ", 500)


@api.get("/admin/topups")
@require_telegram_user
def admin_topups():
    if not _admin_api_guard("topups"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    rows = db.fetchall("""
        SELECT t.*, u.username, u.first_name, u.last_name
        FROM topups t LEFT JOIN users u ON u.telegram_id=t.user_id
        ORDER BY t.id DESC LIMIT ?
    """, (limit,))
    return success([dict(row) for row in rows])


@api.get("/admin/users/<int:user_id>")
@require_telegram_user
def admin_user_details(user_id: int):
    if not _admin_api_guard("user_details"):
        return error("Доступ запрещён", 403)
    user = db.fetchone("""
        SELECT u.telegram_id, u.username, u.first_name, u.last_name, u.created_at, u.updated_at,
               COALESCE(w.balance_uzs,0) AS balance_uzs, COALESCE(w.bonus_uzs,0) AS bonus_uzs
        FROM users u LEFT JOIN wallets w ON w.user_id=u.telegram_id
        WHERE u.telegram_id=?
    """, (user_id,))
    if not user:
        return error("Пользователь не найден", 404)
    topups = db.fetchall("SELECT id, amount_uzs, status, created_at, confirmed_at FROM topups WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    orders = db.fetchall("SELECT id, product_title, qty, total_price_uzs, status, created_at FROM wallet_orders WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    xtr_orders = db.fetchall("SELECT id, product_title, qty, amount AS total_price_uzs, status, created_at, 'XTR' AS currency FROM xtr_orders WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    orders = [dict(x) for x in orders] + [dict(x) for x in xtr_orders]
    orders.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
    transactions = db.fetchall("SELECT id, transaction_type, amount_uzs, balance_delta, bonus_delta, description, created_at FROM wallet_transactions WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    referral = db.fetchone("""
        SELECT COUNT(*) AS invited_count,
               COALESCE(SUM(CASE WHEN subscription_rewarded=1 THEN 1 ELSE 0 END),0) AS subscription_rewards,
               COALESCE(SUM(CASE WHEN first_topup_rewarded=1 THEN 1 ELSE 0 END),0) AS topup_rewards
        FROM referrals WHERE inviter_id=?
    """, (user_id,))
    invited_by = db.fetchone("SELECT inviter_id FROM referrals WHERE invitee_id=?", (user_id,))
    return success({"user":dict(user), "topups":[dict(x) for x in topups], "orders":[dict(x) for x in orders], "transactions":[dict(x) for x in transactions], "referrals":dict(referral) if referral else {"invited_count":0,"subscription_rewards":0,"topup_rewards":0}, "invited_by":dict(invited_by) if invited_by else None})


@api.get("/admin/topups/<int:topup_id>")
@require_telegram_user
def admin_topup_details(topup_id: int):
    if not _admin_api_guard("topup_details"):
        return error("Доступ запрещён", 403)
    row = db.fetchone("""
        SELECT t.*, u.username, u.first_name, u.last_name
        FROM topups t LEFT JOIN users u ON u.telegram_id=t.user_id WHERE t.id=?
    """, (topup_id,))
    if not row:
        return error("Заявка не найдена", 404)
    return success(dict(row))


@api.get("/admin/topups/<int:topup_id>/receipt")
@require_telegram_user
def admin_topup_receipt(topup_id: int):
    if not _admin_api_guard("topup_receipt"):
        return error("Доступ запрещён", 403)
    row = db.fetchone("SELECT receipt_file_id FROM topups WHERE id=?", (topup_id,))
    if not row or not row["receipt_file_id"]:
        return error("Чек не прикреплён", 404)
    token = str(getattr(config, "BOT_TOKEN", "") or "").strip()
    if not token:
        return error("BOT_TOKEN не настроен", 503)
    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/getFile?file_id=" + urllib.parse.quote(str(row["receipt_file_id"])),
            headers={"User-Agent":"GoldStar/1.0"})
        with urllib.request.urlopen(req, timeout=15) as response:
            file_info = json.loads(response.read().decode("utf-8"))
        if not file_info.get("ok"):
            return error("Telegram не вернул файл чека", 502)
        file_path = file_info.get("result", {}).get("file_path")
        if not file_path:
            return error("Файл чека недоступен", 404)
        file_url = f"https://api.telegram.org/file/bot{token}/{file_path}"
        with urllib.request.urlopen(urllib.request.Request(file_url, headers={"User-Agent":"GoldStar/1.0"}), timeout=20) as response:
            raw = response.read(12 * 1024 * 1024 + 1)
            content_type = response.headers.get("Content-Type", "image/jpeg")
        if len(raw) > 12 * 1024 * 1024:
            return error("Файл чека слишком большой для предпросмотра", 413)
        if not content_type.startswith("image/"):
            content_type = "image/jpeg"
        encoded = base64.b64encode(raw).decode("ascii")
        return success({"data_url":f"data:{content_type};base64,{encoded}"})
    except Exception:
        logger.exception("Не удалось получить чек пополнения #%s", topup_id)
        return error("Не удалось загрузить чек из Telegram", 502)


@api.post("/admin/topups/<int:topup_id>/decision")
@require_telegram_user
def admin_topup_decision(topup_id: int):
    uid = _user_id()
    if not _admin_api_guard("topup_decision"):
        return error("Доступ запрещён", 403)
    body = _body()
    decision = str((body or {}).get("decision", "")).lower().strip()
    comment = str((body or {}).get("comment", ""))[:1000]
    try:
        if decision == "approve":
            result = payments.approve_topup_once(topup_id, uid, comment)
            try:
                tolovapi_service.award_first_topup_referral(result["user_id"])
            except Exception:
                logger.exception("Не удалось начислить реферальный бонус за первое пополнение")
            notification = (
                "✅ <b>Пополнение успешно зачислено!</b>\n\n"
                f"Заявка: №{topup_id}\n"
                f"Начислено: <b>{uzs(result['amount_uzs'])}</b>\n"
                f"Кешбэк: <b>+{uzs(result.get('cashback_uzs', 0))}</b> в бонусный баланс"
            )
        elif decision == "reject":
            result = payments.reject_topup_once(topup_id, uid, comment)
            notification = (
                f"Пополнение №{topup_id} отклонено.\n"
                "Баланс не изменён. Если вы уже переводили деньги, обратитесь в поддержку."
            )
        else:
            return error("Неизвестное действие")
        try:
            telegram_bot.send_message(int(result["user_id"]), notification, parse_mode="HTML")
        except Exception:
            logger.exception("Не удалось уведомить пользователя о решении по пополнению #%s", topup_id)
        return success(result, "Заявка обработана")
    except payments.PaymentError as exc:
        return error(str(exc), 409)
    except Exception:
        logger.exception("Ошибка обработки заявки #%s из Mini App", topup_id)
        return error("Не удалось обработать заявку", 500)


@api.get("/admin/logs")
@require_telegram_user
def admin_logs():
    if not _admin_api_guard("logs"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 100)), 1), 200)
    offset = max(int(request.args.get("offset", 0)), 0)
    action = (request.args.get("action") or "").strip()[:80]
    params = []
    where = ""
    if action:
        where = "WHERE action = ?"
        params.append(action)
    params.extend([limit, offset])
    rows = db.fetchall(f"""
        SELECT l.id, l.admin_id, l.action, l.target_type, l.target_id,
               l.details, l.created_at,
               u.username AS admin_username, u.first_name AS admin_first_name
        FROM admin_audit_log l
        LEFT JOIN users u ON u.telegram_id=l.admin_id
        {where}
        ORDER BY l.id DESC LIMIT ? OFFSET ?
    """, tuple(params))
    return success([dict(row) for row in rows])


@api.post("/admin/opened")
@require_telegram_user
def admin_opened():
    uid = _user_id()
    if not _admin_api_guard("opened"):
        return error("Доступ запрещён", 403)
    _admin_log(uid, "open_admin_panel", "admin_panel", "", {"source": "mini_app"})
    return success({"opened": True})


@api.errorhandler(404)
def not_found(_exc):
    return error(
        "Маршрут не найден",
        404,
    )


@api.errorhandler(405)
def method_not_allowed(_exc):
    return error(
        "Метод не поддерживается",
        405,
    )


@api.errorhandler(Exception)
def internal_error(exc):
    logger.exception(
        "Необработанная ошибка API: %s",
        exc,
    )

    return error(
        "Внутренняя ошибка сервера",
        500,
            )
, str(product_data.get('sku') or '')) or re.search(r'\b(\d+)\b', str(product_data.get('title') or ''))
                if match:
                    regular_price, _ = stars_price_breakdown(int(match.group(1)))
                    product_data['original_price_uzs'] = regular_price
            products_data.append(product_data)

        return success(products_data)

    except ValueError as exc:
        return error(str(exc))


@api.get("/products/<int:product_id>")
@require_telegram_user
def product_details(product_id):
    product = shop.get_product(product_id)

    if not product:
        return error(
            "Товар не найден",
            404,
        )

    product_data = dict(product)

    if not product_data.get("active"):
        return error(
            "Товар недоступен",
            404,
        )

    return success(product_data)


@api.get("/history")
@require_telegram_user
def history():
    user_id = _user_id()

    orders = shop.list_wallet_orders(
        user_id,
        limit=100,
    )
    xtr_orders = payments.get_user_xtr_orders(user_id, limit=100)
    orders = [dict(row) for row in orders] + [
        {
            **dict(row),
            "currency": "XTR",
            "total_price_uzs": int(row.get("amount") or 0),
            "payment_method": "Telegram Stars",
        }
        for row in xtr_orders
    ]

    topups = payments.get_user_topups(
        user_id,
    )

    transactions = db.q_all(
        """
        SELECT *
        FROM wallet_transactions
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 100
        """,
        (user_id,),
    )

    # Uncredited TolovAPI requests are not represented in wallet_transactions.
    # Return only those rows here; credited requests already appear as wallet transactions.
    tolovapi_orders = db.q_all(
        """
        SELECT
            order_id AS id,
            requested_amount_uzs AS amount_uzs,
            transfer_amount_uzs,
            status,
            credited,
            created_at,
            paid_at,
            payment_id
        FROM tolovapi_orders
        WHERE user_id = ?
          AND credited = 0
        ORDER BY created_at DESC
        LIMIT 100
        """,
        (user_id,),
    )

    return success({
        "orders": orders,
        "tolovapi_orders": [dict(row) for row in tolovapi_orders],
        "topups": [
            dict(row) for row in topups
        ],
        "transactions": [
            dict(row) for row in transactions
        ],
    })


@api.get("/rating")
@require_telegram_user
def rating():
    """All-time leaderboard based on successfully credited wallet top-ups."""
    user_id = _user_id()
    rows = db.q_all(
        """
        SELECT
            transactions.user_id,
            COALESCE(NULLIF(TRIM(users.first_name), ''), NULLIF(TRIM(users.username), ''), 'Пользователь') AS display_name,
            SUM(transactions.balance_delta) AS total_uzs,
            COUNT(*) AS completed_topups
        FROM wallet_transactions AS transactions
        LEFT JOIN users ON users.telegram_id = transactions.user_id
        WHERE transactions.transaction_type = 'topup'
          AND transactions.balance_delta > 0
          AND transactions.user_id <> 8592565194
        GROUP BY transactions.user_id, users.first_name, users.username
        ORDER BY total_uzs DESC, completed_topups DESC, transactions.user_id ASC
        """,
    )

    leaderboard = []
    my_rank = None
    my_total = 0
    for rank, row in enumerate(rows, start=1):
        row_data = dict(row)
        item = {
            "rank": rank,
            "name": str(row_data.get("display_name") or "Пользователь")[:48],
            "total_uzs": int(row_data.get("total_uzs") or 0),
            "completed_topups": int(row_data.get("completed_topups") or 0),
            "is_me": int(row_data.get("user_id") or 0) == user_id,
        }
        if item["is_me"]:
            my_rank = rank
            my_total = item["total_uzs"]
        if rank <= 50:
            leaderboard.append(item)

    return success({
        "items": leaderboard,
        "my_rank": my_rank,
        "my_total_uzs": my_total,
        "period": "all_time",
    })


@api.get("/orders")
@require_telegram_user
def orders():
    rows = shop.list_wallet_orders(
        _user_id(),
        limit=100,
    )

    return success([
        dict(row) for row in rows
    ])


@api.get("/orders/<int:order_id>")
@require_telegram_user
def order_details(order_id):
    order = shop.get_wallet_order(order_id)

    if not order:
        return error(
            "Заказ не найден",
            404,
        )

    if int(order["user_id"]) != _user_id():
        return error(
            "Заказ не найден",
            404,
        )

    return success(
        _order_with_receipt(order)
    )


@api.post("/orders")
@require_telegram_user
def create_order():
    data = _body()

    try:
        product_id = _positive_int(
            data.get("product_id"),
            "product_id",
        )


        quantity = 1

        recipient = str(
            data.get("recipient", "")
        ).strip()

        idempotency_key = str(
            data.get("idempotency_key", "")
        ).strip()

        if not idempotency_key:
            return error(
                "Отсутствует ключ заказа"
            )

        if len(idempotency_key) > 128:
            return error(
                "Некорректный ключ заказа"
            )

        result = shop.create_wallet_order(
            user_id=_user_id(),
            product_id=product_id,
            qty=quantity,
            recipient=recipient,
            idempotency_key=idempotency_key,
        )

        result = _order_with_receipt(result)

        return success(
            result,
            "Заказ оформлен",
            201,
        )

    except ValueError as exc:
        return error(str(exc))

    except shop.ShopError as exc:
        return error(str(exc))

    except Exception:
        logger.exception(
            "Ошибка создания заказа"
        )

        return error(
            "Не удалось оформить заказ",
            500,
        )


@api.get("/topups")
@require_telegram_user
def topups():
    rows = payments.get_user_topups(
        _user_id(),
    )

    return success([
        dict(row) for row in rows
    ])


@api.post("/topups")
@require_telegram_user
def create_topup():
    data = _body()

    try:
        amount = _positive_int(
            data.get(
                "amount_uzs",
                data.get("amount"),
            ),
            "amount",
        )

        minimum = int(
            getattr(
                config,
                "TOPUP_MIN_UZS",
                1000,
            )
        )

        maximum = int(
            getattr(
                config,
                "TOPUP_MAX_UZS",
                100000000,
            )
        )

        if amount < minimum or amount > maximum:
            return error(
                f"Сумма должна быть от "
                f"{minimum} до {maximum} сум"
            )

        idempotency_key = str(
            data.get("idempotency_key", "")
        ).strip()

        if not idempotency_key:
            return error(
                "Отсутствует ключ заявки"
            )

        if len(idempotency_key) > 128:
            return error(
                "Некорректный ключ заявки"
            )

        result = payments.create_topup(
            user_id=_user_id(),
            amount_uzs=amount,
            idempotency_key=idempotency_key,
        )

        topup_data = dict(result)

        topup_id = int(topup_data["id"])

        card_data = _topup_card_data()

        response_data = dict(topup_data)
        response_data.update(card_data)

        response_data["bot_url"] = _topup_bot_url(
            topup_id
        )

        response_data["receipt_instruction"] = (
            "После перевода откройте бота Gold Star "
            "по кнопке отправки чека и отправьте скриншот "
            "или фотографию подтверждения оплаты. "
            "Заявка будет проверена администратором."
        )


        _notify_admins_about_topup(topup_id)

        return success(
            response_data,
            "Заявка на пополнение создана",
            201,
        )

    except payments.PaymentError as exc:
        logger.warning(
            "Не удалось создать заявку на пополнение: %s",
            exc,
        )

        return error(str(exc), 400)

    except ValueError as exc:
        return error(str(exc), 400)

    except Exception:
        logger.exception(
            "Ошибка создания пополнения"
        )

        return error(
            "Внутренняя ошибка при создании заявки. "
            "Попробуйте позже или обратитесь в поддержку.",
            500,
        )


@api.get("/topups/<int:topup_id>")
@require_telegram_user
def topup_details(topup_id):
    topup = payments.get_topup(topup_id)

    if not topup:
        return error(
            "Заявка не найдена",
            404,
        )

    if int(topup["user_id"]) != _user_id():
        return error(
            "Заявка не найдена",
            404,
        )

    result = dict(topup)
    result.update(_topup_card_data())
    result["bot_url"] = _topup_bot_url(topup_id)

    return success(result)


@api.post("/topups/<int:topup_id>/cancel")
@require_telegram_user
def cancel_topup(topup_id):
    try:
        result = payments.cancel_user_topup(
            topup_id=topup_id,
            user_id=_user_id(),
        )

        return success(
            dict(result),
            "Заявка отменена",
        )

    except payments.PaymentError as exc:
        return error(str(exc), 400)

    except Exception:
        logger.exception(
            "Ошибка отмены заявки на пополнение #%s",
            topup_id,
        )

        return error(
            "Не удалось отменить заявку. Попробуйте позже.",
            500,
        )


@api.get("/auto-topups/config")
@require_telegram_user
def auto_topup_config():
    enabled = bool(tolovapi_service.SHOP_ID and tolovapi_service.SHOP_KEY)
    active = None
    if enabled:
        row = db.fetchone("SELECT order_id FROM tolovapi_orders WHERE user_id = ? AND status IN ('creating','pending') ORDER BY created_at DESC LIMIT 1", (_user_id(),))
        if row:
            try:
                active = tolovapi_service.get_order(row["order_id"], _user_id())
            except tolovapi_service.TolovApiError:
                logger.exception("Не удалось обновить активный платёж TolovAPI")
                active = tolovapi_service.get_order(row["order_id"], _user_id(), refresh=False)
    return success({
        "enabled": enabled,
        "card_type": "BANK",
        "window_sec": tolovapi_service.WINDOW_SEC,
        "minimum": int(config.TOPUP_MIN_UZS),
        "maximum": int(config.TOPUP_MAX_UZS),
        "active": active,
    })


@api.post("/auto-topups")
@require_telegram_user
def auto_topup_create():
    user_id = _user_id()
    if not db.check_and_record_rate_limit(f"auto-topup:{user_id}", 8, 60):
        return error("Слишком много попыток. Подождите минуту.", 429)
    try:
        amount = _positive_int(_body().get("amount_uzs"), "amount")
        if not config.TOPUP_MIN_UZS <= amount <= config.TOPUP_MAX_UZS:
            return error("Сумма пополнения вне допустимого диапазона.", 400)
        data, existing = tolovapi_service.create_order(user_id, amount)
        return success(data, "Активная заявка" if existing else "Заявка TolovAPI создана", 200 if existing else 201)
    except tolovapi_service.TolovApiError as exc:
        if exc.error_code == "amount_busy":
            return jsonify({"ok": False, "code": "amount_busy", "error": str(exc),
                            "suggestions": []}), 409
        if exc.error_code == "network_error":
            return error(str(exc), 503)
        return error(str(exc), 400)
    except (ValueError, TypeError) as exc:
        return error(str(exc), 400)
    except Exception:
        logger.exception("Ошибка создания платежа TolovAPI")
        return error("Не удалось создать автопополнение. Проверьте активную заявку или обратитесь в поддержку.", 500)


@api.get("/auto-topups/<string:topup_id>")
@require_telegram_user
def auto_topup_details(topup_id):
    user_id = _user_id()
    status_check_pending = False
    try:
        data = tolovapi_service.get_order(topup_id, user_id)
    except tolovapi_service.TolovApiError:
        # The invoice is already stored locally. A temporary TolovAPI outage
        # must not prevent the user from reopening and viewing that invoice.
        logger.exception(
            "Не удалось обновить статус TolovAPI #%s; показываем сохранённую заявку",
            topup_id,
        )
        data = tolovapi_service.get_order(
            topup_id,
            user_id,
            refresh=False,
        )
        status_check_pending = True

    if not data:
        return error("Заявка не найдена", 404)

    if data["status"] == "paid":
        wallet = db.get_wallet(user_id)
        data["balance_uzs"] = int(wallet["balance_uzs"]) if wallet else 0

    if status_check_pending:
        data["status_check_pending"] = True
        data["status_message"] = (
            "Заявка загружена. Не удалось обновить статус оплаты; "
            "проверка повторится при следующем обновлении."
        )

    return success(data)


@api.post("/auto-topups/<string:topup_id>/cancel")
@require_telegram_user
def auto_topup_cancel(topup_id):
    try:
        return success(tolovapi_service.cancel_order(topup_id, _user_id()), "Заявка отменена")
    except tolovapi_service.TolovApiError as exc:
        return error(str(exc), 400)
    except Exception:
        logger.exception("Ошибка отмены платежа TolovAPI #%s", topup_id)
        return error("Не удалось отменить заявку. Проверьте её статус позже.", 500)


def _admin_api_guard(action: str):
    uid = _user_id()
    if uid not in config.ADMIN_IDS:
        try:
            db.record_admin_action(
                uid, "access_denied", "admin_api", action,
                {"path": request.path, "method": request.method},
            )
        except Exception:
            logger.exception("Не удалось записать отказ в доступе к админ API")
        return False
    return True


def _admin_log(uid: int, action: str, target_type: str = "", target_id: str = "", details=None):
    db.record_admin_action(
        int(uid), action, target_type or None,
        str(target_id) if target_id != "" else None,
        details if details is not None else "",
    )


@api.get("/admin/dashboard")
@require_telegram_user
def admin_dashboard():
    uid = _user_id()
    if not _admin_api_guard("dashboard"):
        return error("Доступ запрещён", 403)
    stats = admin.get_stats(uid)
    totals = db.fetchone("""
        SELECT
          (SELECT COUNT(*) FROM topups WHERE status='approved') AS approved_topups_count,
          (SELECT COUNT(*) FROM wallet_orders WHERE status='refunded') AS refunded_orders_count,
          (SELECT COALESCE(SUM(total_price_uzs),0) FROM wallet_orders WHERE status='delivered') AS delivered_volume_uzs,
          (SELECT COUNT(*) FROM admin_audit_log) AS audit_events
    """)
    data = dict(stats)
    data.update(dict(totals) if totals else {})
    return success(data)


@api.get("/admin/products")
@require_telegram_user
def admin_products():
    if not _admin_api_guard("products"):
        return error("Доступ запрещён", 403)
    rows = db.fetchall("""
        SELECT p.id, p.sku, p.title, p.description, p.price_uzs, p.price_xtr,
               p.active, p.stock, p.fulfillment_mode, p.sort_order,
               c.slug AS category_slug, c.title AS category_title
        FROM products p
        LEFT JOIN categories c ON c.id=p.category_id
        ORDER BY c.sort_order, p.sort_order, p.id
    """)
    return success([dict(row) for row in rows])


@api.patch("/admin/products/<int:product_id>")
@require_telegram_user
def admin_update_product(product_id: int):
    uid = _user_id()
    if not _admin_api_guard("update_product"):
        return error("Доступ запрещён", 403)
    body = _body()
    allowed = {"price_uzs", "price_xtr", "active", "stock"}
    if not body or not set(body).issubset(allowed):
        return error("Переданы недопустимые поля")
    product = db.fetchone("SELECT * FROM products WHERE id=?", (product_id,))
    if not product:
        return error("Товар не найден", 404)
    before = {key: product[key] for key in allowed}
    changes = {}
    try:
        if "price_uzs" in body:
            value = int(body["price_uzs"])
            if value < 0 or value > 1_000_000_000:
                raise ValueError("Цена в сумах должна быть от 0 до 1 000 000 000")
            changes["price_uzs"] = value
        if "price_xtr" in body:
            value = int(body["price_xtr"])
            if value < 0 or value > 10_000_000:
                raise ValueError("Цена XTR вне допустимого диапазона")
            changes["price_xtr"] = value
        if "active" in body:
            if not isinstance(body["active"], bool):
                raise ValueError("Поле active должно быть true или false")
            changes["active"] = 1 if body["active"] else 0
        if "stock" in body:
            value = body["stock"]
            if value is not None:
                value = int(value)
                if value < 0 or value > 1_000_000_000:
                    raise ValueError("Некорректный остаток товара")
            changes["stock"] = value
    except (TypeError, ValueError) as exc:
        try:
            _admin_log(uid, "update_product_failed", "product", product_id,
                       {"error": str(exc), "input": body})
        except Exception:
            logger.exception("Не удалось записать ошибку изменения товара")
        return error(str(exc))

    if not changes:
        return error("Нет изменений для сохранения")
    changes["updated_at"] = db.now()
    assignments = ", ".join(f"{key}=?" for key in changes)
    try:
        with db.transaction():
            db.execute(
                f"UPDATE products SET {assignments} WHERE id=?",
                (*changes.values(), product_id),
            )
            after = db.fetchone("SELECT * FROM products WHERE id=?", (product_id,))
            changed_fields = {
                key: {"old": before[key], "new": after[key]}
                for key in changes if key != "updated_at" and before[key] != after[key]
            }
            _admin_log(uid, "update_product", "product", product_id,
                       {"title": product["title"], "changes": changed_fields})
    except Exception:
        logger.exception("Ошибка изменения товара из админ-панели")
        try:
            _admin_log(uid, "update_product_failed", "product", product_id,
                       {"input": body, "error": "database_error"})
        except Exception:
            logger.exception("Не удалось записать ошибку изменения товара")
        return error("Не удалось сохранить изменения", 500)
    return success(dict(after), "Изменения сохранены")


@api.get("/admin/users")
@require_telegram_user
def admin_users():
    if not _admin_api_guard("users"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    offset = max(int(request.args.get("offset", 0)), 0)
    rows = db.fetchall("""
        SELECT u.telegram_id, u.username, u.first_name, u.last_name,
               u.created_at, u.updated_at,
               COALESCE(w.balance_uzs,0) AS balance_uzs,
               COALESCE(w.bonus_uzs,0) AS bonus_uzs,
               (SELECT COUNT(*) FROM wallet_orders o WHERE o.user_id=u.telegram_id) AS orders_count,
               (SELECT COUNT(*) FROM topups t WHERE t.user_id=u.telegram_id) AS topups_count
        FROM users u LEFT JOIN wallets w ON w.user_id=u.telegram_id
        ORDER BY u.created_at DESC LIMIT ? OFFSET ?
    """, (limit, offset))
    return success([dict(row) for row in rows])


@api.get("/admin/orders")
@require_telegram_user
def admin_orders():
    if not _admin_api_guard("orders"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    rows = db.fetchall("SELECT * FROM wallet_orders ORDER BY id DESC LIMIT ?", (limit,))
    xtr_rows = db.fetchall("SELECT * FROM xtr_orders ORDER BY id DESC LIMIT ?", (limit,))
    combined = [dict(row) for row in rows] + [
        {
            **dict(row),
            "currency": "XTR",
            "total_price_uzs": int(row["amount"] or 0),
            "payment_method": "Telegram Stars",
            "order_type": "telegram_stars",
        }
        for row in xtr_rows
    ]
    combined.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
    return success(combined[:limit])


@api.post("/admin/xtr-orders/<int:order_id>/fulfill")
@require_telegram_user
def admin_fulfill_xtr_order(order_id: int):
    uid = _user_id()
    if not _admin_api_guard("fulfill_xtr_order"):
        return error("Доступ запрещён", 403)
    body = _body() or {}
    comment = str(body.get("comment") or "").strip()[:500]
    try:
        result = payments.fulfill_xtr_order_once(order_id, uid, comment)
        order = result.get("order") or {}
        try:
            telegram_bot.send_message(
                int(order["user_id"]),
                (
                    f"✅ <b>Ваш Stars-заказ #{order_id} выдан!</b>\n\n"
                    f"Товар: {h(order.get('product_title') or 'Товар')}\n"
                    f"Сумма: {int(order.get('amount') or 0)} ⭐"
                ),
                parse_mode="HTML",
            )
        except Exception:
            logger.exception("Не удалось уведомить пользователя о выдаче Stars-заказа #%s", order_id)
        return success(result, "Stars-заказ отмечен как выданный")
    except payments.PaymentError as exc:
        return error(str(exc), 409)
    except Exception:
        logger.exception("Ошибка выдачи Stars-заказа #%s", order_id)
        return error("Не удалось обновить Stars-заказ", 500)


@api.get("/admin/topups")
@require_telegram_user
def admin_topups():
    if not _admin_api_guard("topups"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    rows = db.fetchall("""
        SELECT t.*, u.username, u.first_name, u.last_name
        FROM topups t LEFT JOIN users u ON u.telegram_id=t.user_id
        ORDER BY t.id DESC LIMIT ?
    """, (limit,))
    return success([dict(row) for row in rows])


@api.get("/admin/users/<int:user_id>")
@require_telegram_user
def admin_user_details(user_id: int):
    if not _admin_api_guard("user_details"):
        return error("Доступ запрещён", 403)
    user = db.fetchone("""
        SELECT u.telegram_id, u.username, u.first_name, u.last_name, u.created_at, u.updated_at,
               COALESCE(w.balance_uzs,0) AS balance_uzs, COALESCE(w.bonus_uzs,0) AS bonus_uzs
        FROM users u LEFT JOIN wallets w ON w.user_id=u.telegram_id
        WHERE u.telegram_id=?
    """, (user_id,))
    if not user:
        return error("Пользователь не найден", 404)
    topups = db.fetchall("SELECT id, amount_uzs, status, created_at, confirmed_at FROM topups WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    orders = db.fetchall("SELECT id, product_title, qty, total_price_uzs, status, created_at FROM wallet_orders WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    xtr_orders = db.fetchall("SELECT id, product_title, qty, amount AS total_price_uzs, status, created_at, 'XTR' AS currency FROM xtr_orders WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    orders = [dict(x) for x in orders] + [dict(x) for x in xtr_orders]
    orders.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
    transactions = db.fetchall("SELECT id, transaction_type, amount_uzs, balance_delta, bonus_delta, description, created_at FROM wallet_transactions WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    referral = db.fetchone("""
        SELECT COUNT(*) AS invited_count,
               COALESCE(SUM(CASE WHEN subscription_rewarded=1 THEN 1 ELSE 0 END),0) AS subscription_rewards,
               COALESCE(SUM(CASE WHEN first_topup_rewarded=1 THEN 1 ELSE 0 END),0) AS topup_rewards
        FROM referrals WHERE inviter_id=?
    """, (user_id,))
    invited_by = db.fetchone("SELECT inviter_id FROM referrals WHERE invitee_id=?", (user_id,))
    return success({"user":dict(user), "topups":[dict(x) for x in topups], "orders":[dict(x) for x in orders], "transactions":[dict(x) for x in transactions], "referrals":dict(referral) if referral else {"invited_count":0,"subscription_rewards":0,"topup_rewards":0}, "invited_by":dict(invited_by) if invited_by else None})


@api.get("/admin/topups/<int:topup_id>")
@require_telegram_user
def admin_topup_details(topup_id: int):
    if not _admin_api_guard("topup_details"):
        return error("Доступ запрещён", 403)
    row = db.fetchone("""
        SELECT t.*, u.username, u.first_name, u.last_name
        FROM topups t LEFT JOIN users u ON u.telegram_id=t.user_id WHERE t.id=?
    """, (topup_id,))
    if not row:
        return error("Заявка не найдена", 404)
    return success(dict(row))


@api.get("/admin/topups/<int:topup_id>/receipt")
@require_telegram_user
def admin_topup_receipt(topup_id: int):
    if not _admin_api_guard("topup_receipt"):
        return error("Доступ запрещён", 403)
    row = db.fetchone("SELECT receipt_file_id FROM topups WHERE id=?", (topup_id,))
    if not row or not row["receipt_file_id"]:
        return error("Чек не прикреплён", 404)
    token = str(getattr(config, "BOT_TOKEN", "") or "").strip()
    if not token:
        return error("BOT_TOKEN не настроен", 503)
    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/getFile?file_id=" + urllib.parse.quote(str(row["receipt_file_id"])),
            headers={"User-Agent":"GoldStar/1.0"})
        with urllib.request.urlopen(req, timeout=15) as response:
            file_info = json.loads(response.read().decode("utf-8"))
        if not file_info.get("ok"):
            return error("Telegram не вернул файл чека", 502)
        file_path = file_info.get("result", {}).get("file_path")
        if not file_path:
            return error("Файл чека недоступен", 404)
        file_url = f"https://api.telegram.org/file/bot{token}/{file_path}"
        with urllib.request.urlopen(urllib.request.Request(file_url, headers={"User-Agent":"GoldStar/1.0"}), timeout=20) as response:
            raw = response.read(12 * 1024 * 1024 + 1)
            content_type = response.headers.get("Content-Type", "image/jpeg")
        if len(raw) > 12 * 1024 * 1024:
            return error("Файл чека слишком большой для предпросмотра", 413)
        if not content_type.startswith("image/"):
            content_type = "image/jpeg"
        encoded = base64.b64encode(raw).decode("ascii")
        return success({"data_url":f"data:{content_type};base64,{encoded}"})
    except Exception:
        logger.exception("Не удалось получить чек пополнения #%s", topup_id)
        return error("Не удалось загрузить чек из Telegram", 502)


@api.post("/admin/topups/<int:topup_id>/decision")
@require_telegram_user
def admin_topup_decision(topup_id: int):
    uid = _user_id()
    if not _admin_api_guard("topup_decision"):
        return error("Доступ запрещён", 403)
    body = _body()
    decision = str((body or {}).get("decision", "")).lower().strip()
    comment = str((body or {}).get("comment", ""))[:1000]
    try:
        if decision == "approve":
            result = payments.approve_topup_once(topup_id, uid, comment)
            try:
                tolovapi_service.award_first_topup_referral(result["user_id"])
            except Exception:
                logger.exception("Не удалось начислить реферальный бонус за первое пополнение")
            notification = (
                "✅ <b>Пополнение успешно зачислено!</b>\n\n"
                f"Заявка: №{topup_id}\n"
                f"Начислено: <b>{uzs(result['amount_uzs'])}</b>\n"
                f"Кешбэк: <b>+{uzs(result.get('cashback_uzs', 0))}</b> в бонусный баланс"
            )
        elif decision == "reject":
            result = payments.reject_topup_once(topup_id, uid, comment)
            notification = (
                f"Пополнение №{topup_id} отклонено.\n"
                "Баланс не изменён. Если вы уже переводили деньги, обратитесь в поддержку."
            )
        else:
            return error("Неизвестное действие")
        try:
            telegram_bot.send_message(int(result["user_id"]), notification, parse_mode="HTML")
        except Exception:
            logger.exception("Не удалось уведомить пользователя о решении по пополнению #%s", topup_id)
        return success(result, "Заявка обработана")
    except payments.PaymentError as exc:
        return error(str(exc), 409)
    except Exception:
        logger.exception("Ошибка обработки заявки #%s из Mini App", topup_id)
        return error("Не удалось обработать заявку", 500)


@api.get("/admin/logs")
@require_telegram_user
def admin_logs():
    if not _admin_api_guard("logs"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 100)), 1), 200)
    offset = max(int(request.args.get("offset", 0)), 0)
    action = (request.args.get("action") or "").strip()[:80]
    params = []
    where = ""
    if action:
        where = "WHERE action = ?"
        params.append(action)
    params.extend([limit, offset])
    rows = db.fetchall(f"""
        SELECT l.id, l.admin_id, l.action, l.target_type, l.target_id,
               l.details, l.created_at,
               u.username AS admin_username, u.first_name AS admin_first_name
        FROM admin_audit_log l
        LEFT JOIN users u ON u.telegram_id=l.admin_id
        {where}
        ORDER BY l.id DESC LIMIT ? OFFSET ?
    """, tuple(params))
    return success([dict(row) for row in rows])


@api.post("/admin/opened")
@require_telegram_user
def admin_opened():
    uid = _user_id()
    if not _admin_api_guard("opened"):
        return error("Доступ запрещён", 403)
    _admin_log(uid, "open_admin_panel", "admin_panel", "", {"source": "mini_app"})
    return success({"opened": True})


@api.errorhandler(404)
def not_found(_exc):
    return error(
        "Маршрут не найден",
        404,
    )


@api.errorhandler(405)
def method_not_allowed(_exc):
    return error(
        "Метод не поддерживается",
        405,
    )


@api.errorhandler(Exception)
def internal_error(exc):
    logger.exception(
        "Необработанная ошибка API: %s",
        exc,
    )

    return error(
        "Внутренняя ошибка сервера",
        500,
            )
, str(product_data.get('sku') or '')) or re.search(r'\b(\d+)\b', str(product_data.get('title') or ''))
        if match:
            regular_price, _ = stars_price_breakdown(int(match.group(1)))
            product_data['original_price_uzs'] = regular_price

    if not product_data.get("active"):
        return error(
            "Товар недоступен",
            404,
        )

    return success(product_data)


@api.get("/history")
@require_telegram_user
def history():
    user_id = _user_id()

    orders = shop.list_wallet_orders(
        user_id,
        limit=100,
    )
    xtr_orders = payments.get_user_xtr_orders(user_id, limit=100)
    orders = [dict(row) for row in orders] + [
        {
            **dict(row),
            "currency": "XTR",
            "total_price_uzs": int(row.get("amount") or 0),
            "payment_method": "Telegram Stars",
        }
        for row in xtr_orders
    ]

    topups = payments.get_user_topups(
        user_id,
    )

    transactions = db.q_all(
        """
        SELECT *
        FROM wallet_transactions
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 100
        """,
        (user_id,),
    )

    # Uncredited TolovAPI requests are not represented in wallet_transactions.
    # Return only those rows here; credited requests already appear as wallet transactions.
    tolovapi_orders = db.q_all(
        """
        SELECT
            order_id AS id,
            requested_amount_uzs AS amount_uzs,
            transfer_amount_uzs,
            status,
            credited,
            created_at,
            paid_at,
            payment_id
        FROM tolovapi_orders
        WHERE user_id = ?
          AND credited = 0
        ORDER BY created_at DESC
        LIMIT 100
        """,
        (user_id,),
    )

    return success({
        "orders": orders,
        "tolovapi_orders": [dict(row) for row in tolovapi_orders],
        "topups": [
            dict(row) for row in topups
        ],
        "transactions": [
            dict(row) for row in transactions
        ],
    })


@api.get("/rating")
@require_telegram_user
def rating():
    """All-time leaderboard based on successfully credited wallet top-ups."""
    user_id = _user_id()
    rows = db.q_all(
        """
        SELECT
            transactions.user_id,
            COALESCE(NULLIF(TRIM(users.first_name), ''), NULLIF(TRIM(users.username), ''), 'Пользователь') AS display_name,
            SUM(transactions.balance_delta) AS total_uzs,
            COUNT(*) AS completed_topups
        FROM wallet_transactions AS transactions
        LEFT JOIN users ON users.telegram_id = transactions.user_id
        WHERE transactions.transaction_type = 'topup'
          AND transactions.balance_delta > 0
          AND transactions.user_id <> 8592565194
        GROUP BY transactions.user_id, users.first_name, users.username
        ORDER BY total_uzs DESC, completed_topups DESC, transactions.user_id ASC
        """,
    )

    leaderboard = []
    my_rank = None
    my_total = 0
    for rank, row in enumerate(rows, start=1):
        row_data = dict(row)
        item = {
            "rank": rank,
            "name": str(row_data.get("display_name") or "Пользователь")[:48],
            "total_uzs": int(row_data.get("total_uzs") or 0),
            "completed_topups": int(row_data.get("completed_topups") or 0),
            "is_me": int(row_data.get("user_id") or 0) == user_id,
        }
        if item["is_me"]:
            my_rank = rank
            my_total = item["total_uzs"]
        if rank <= 50:
            leaderboard.append(item)

    return success({
        "items": leaderboard,
        "my_rank": my_rank,
        "my_total_uzs": my_total,
        "period": "all_time",
    })


@api.get("/orders")
@require_telegram_user
def orders():
    rows = shop.list_wallet_orders(
        _user_id(),
        limit=100,
    )

    return success([
        dict(row) for row in rows
    ])


@api.get("/orders/<int:order_id>")
@require_telegram_user
def order_details(order_id):
    order = shop.get_wallet_order(order_id)

    if not order:
        return error(
            "Заказ не найден",
            404,
        )

    if int(order["user_id"]) != _user_id():
        return error(
            "Заказ не найден",
            404,
        )

    return success(
        _order_with_receipt(order)
    )


@api.post("/orders")
@require_telegram_user
def create_order():
    data = _body()

    try:
        product_id = _positive_int(
            data.get("product_id"),
            "product_id",
        )


        quantity = 1

        recipient = str(
            data.get("recipient", "")
        ).strip()

        idempotency_key = str(
            data.get("idempotency_key", "")
        ).strip()

        if not idempotency_key:
            return error(
                "Отсутствует ключ заказа"
            )

        if len(idempotency_key) > 128:
            return error(
                "Некорректный ключ заказа"
            )

        result = shop.create_wallet_order(
            user_id=_user_id(),
            product_id=product_id,
            qty=quantity,
            recipient=recipient,
            idempotency_key=idempotency_key,
        )

        result = _order_with_receipt(result)

        return success(
            result,
            "Заказ оформлен",
            201,
        )

    except ValueError as exc:
        return error(str(exc))

    except shop.ShopError as exc:
        return error(str(exc))

    except Exception:
        logger.exception(
            "Ошибка создания заказа"
        )

        return error(
            "Не удалось оформить заказ",
            500,
        )


@api.get("/topups")
@require_telegram_user
def topups():
    rows = payments.get_user_topups(
        _user_id(),
    )

    return success([
        dict(row) for row in rows
    ])


@api.post("/topups")
@require_telegram_user
def create_topup():
    data = _body()

    try:
        amount = _positive_int(
            data.get(
                "amount_uzs",
                data.get("amount"),
            ),
            "amount",
        )

        minimum = int(
            getattr(
                config,
                "TOPUP_MIN_UZS",
                1000,
            )
        )

        maximum = int(
            getattr(
                config,
                "TOPUP_MAX_UZS",
                100000000,
            )
        )

        if amount < minimum or amount > maximum:
            return error(
                f"Сумма должна быть от "
                f"{minimum} до {maximum} сум"
            )

        idempotency_key = str(
            data.get("idempotency_key", "")
        ).strip()

        if not idempotency_key:
            return error(
                "Отсутствует ключ заявки"
            )

        if len(idempotency_key) > 128:
            return error(
                "Некорректный ключ заявки"
            )

        result = payments.create_topup(
            user_id=_user_id(),
            amount_uzs=amount,
            idempotency_key=idempotency_key,
        )

        topup_data = dict(result)

        topup_id = int(topup_data["id"])

        card_data = _topup_card_data()

        response_data = dict(topup_data)
        response_data.update(card_data)

        response_data["bot_url"] = _topup_bot_url(
            topup_id
        )

        response_data["receipt_instruction"] = (
            "После перевода откройте бота Gold Star "
            "по кнопке отправки чека и отправьте скриншот "
            "или фотографию подтверждения оплаты. "
            "Заявка будет проверена администратором."
        )


        _notify_admins_about_topup(topup_id)

        return success(
            response_data,
            "Заявка на пополнение создана",
            201,
        )

    except payments.PaymentError as exc:
        logger.warning(
            "Не удалось создать заявку на пополнение: %s",
            exc,
        )

        return error(str(exc), 400)

    except ValueError as exc:
        return error(str(exc), 400)

    except Exception:
        logger.exception(
            "Ошибка создания пополнения"
        )

        return error(
            "Внутренняя ошибка при создании заявки. "
            "Попробуйте позже или обратитесь в поддержку.",
            500,
        )


@api.get("/topups/<int:topup_id>")
@require_telegram_user
def topup_details(topup_id):
    topup = payments.get_topup(topup_id)

    if not topup:
        return error(
            "Заявка не найдена",
            404,
        )

    if int(topup["user_id"]) != _user_id():
        return error(
            "Заявка не найдена",
            404,
        )

    result = dict(topup)
    result.update(_topup_card_data())
    result["bot_url"] = _topup_bot_url(topup_id)

    return success(result)


@api.post("/topups/<int:topup_id>/cancel")
@require_telegram_user
def cancel_topup(topup_id):
    try:
        result = payments.cancel_user_topup(
            topup_id=topup_id,
            user_id=_user_id(),
        )

        return success(
            dict(result),
            "Заявка отменена",
        )

    except payments.PaymentError as exc:
        return error(str(exc), 400)

    except Exception:
        logger.exception(
            "Ошибка отмены заявки на пополнение #%s",
            topup_id,
        )

        return error(
            "Не удалось отменить заявку. Попробуйте позже.",
            500,
        )


@api.get("/auto-topups/config")
@require_telegram_user
def auto_topup_config():
    enabled = bool(tolovapi_service.SHOP_ID and tolovapi_service.SHOP_KEY)
    active = None
    if enabled:
        row = db.fetchone("SELECT order_id FROM tolovapi_orders WHERE user_id = ? AND status IN ('creating','pending') ORDER BY created_at DESC LIMIT 1", (_user_id(),))
        if row:
            try:
                active = tolovapi_service.get_order(row["order_id"], _user_id())
            except tolovapi_service.TolovApiError:
                logger.exception("Не удалось обновить активный платёж TolovAPI")
                active = tolovapi_service.get_order(row["order_id"], _user_id(), refresh=False)
    return success({
        "enabled": enabled,
        "card_type": "BANK",
        "window_sec": tolovapi_service.WINDOW_SEC,
        "minimum": int(config.TOPUP_MIN_UZS),
        "maximum": int(config.TOPUP_MAX_UZS),
        "active": active,
    })


@api.post("/auto-topups")
@require_telegram_user
def auto_topup_create():
    user_id = _user_id()
    if not db.check_and_record_rate_limit(f"auto-topup:{user_id}", 8, 60):
        return error("Слишком много попыток. Подождите минуту.", 429)
    try:
        amount = _positive_int(_body().get("amount_uzs"), "amount")
        if not config.TOPUP_MIN_UZS <= amount <= config.TOPUP_MAX_UZS:
            return error("Сумма пополнения вне допустимого диапазона.", 400)
        data, existing = tolovapi_service.create_order(user_id, amount)
        return success(data, "Активная заявка" if existing else "Заявка TolovAPI создана", 200 if existing else 201)
    except tolovapi_service.TolovApiError as exc:
        if exc.error_code == "amount_busy":
            return jsonify({"ok": False, "code": "amount_busy", "error": str(exc),
                            "suggestions": []}), 409
        if exc.error_code == "network_error":
            return error(str(exc), 503)
        return error(str(exc), 400)
    except (ValueError, TypeError) as exc:
        return error(str(exc), 400)
    except Exception:
        logger.exception("Ошибка создания платежа TolovAPI")
        return error("Не удалось создать автопополнение. Проверьте активную заявку или обратитесь в поддержку.", 500)


@api.get("/auto-topups/<string:topup_id>")
@require_telegram_user
def auto_topup_details(topup_id):
    user_id = _user_id()
    status_check_pending = False
    try:
        data = tolovapi_service.get_order(topup_id, user_id)
    except tolovapi_service.TolovApiError:
        # The invoice is already stored locally. A temporary TolovAPI outage
        # must not prevent the user from reopening and viewing that invoice.
        logger.exception(
            "Не удалось обновить статус TolovAPI #%s; показываем сохранённую заявку",
            topup_id,
        )
        data = tolovapi_service.get_order(
            topup_id,
            user_id,
            refresh=False,
        )
        status_check_pending = True

    if not data:
        return error("Заявка не найдена", 404)

    if data["status"] == "paid":
        wallet = db.get_wallet(user_id)
        data["balance_uzs"] = int(wallet["balance_uzs"]) if wallet else 0

    if status_check_pending:
        data["status_check_pending"] = True
        data["status_message"] = (
            "Заявка загружена. Не удалось обновить статус оплаты; "
            "проверка повторится при следующем обновлении."
        )

    return success(data)


@api.post("/auto-topups/<string:topup_id>/cancel")
@require_telegram_user
def auto_topup_cancel(topup_id):
    try:
        return success(tolovapi_service.cancel_order(topup_id, _user_id()), "Заявка отменена")
    except tolovapi_service.TolovApiError as exc:
        return error(str(exc), 400)
    except Exception:
        logger.exception("Ошибка отмены платежа TolovAPI #%s", topup_id)
        return error("Не удалось отменить заявку. Проверьте её статус позже.", 500)


def _admin_api_guard(action: str):
    uid = _user_id()
    if uid not in config.ADMIN_IDS:
        try:
            db.record_admin_action(
                uid, "access_denied", "admin_api", action,
                {"path": request.path, "method": request.method},
            )
        except Exception:
            logger.exception("Не удалось записать отказ в доступе к админ API")
        return False
    return True


def _admin_log(uid: int, action: str, target_type: str = "", target_id: str = "", details=None):
    db.record_admin_action(
        int(uid), action, target_type or None,
        str(target_id) if target_id != "" else None,
        details if details is not None else "",
    )


@api.get("/admin/dashboard")
@require_telegram_user
def admin_dashboard():
    uid = _user_id()
    if not _admin_api_guard("dashboard"):
        return error("Доступ запрещён", 403)
    stats = admin.get_stats(uid)
    totals = db.fetchone("""
        SELECT
          (SELECT COUNT(*) FROM topups WHERE status='approved') AS approved_topups_count,
          (SELECT COUNT(*) FROM wallet_orders WHERE status='refunded') AS refunded_orders_count,
          (SELECT COALESCE(SUM(total_price_uzs),0) FROM wallet_orders WHERE status='delivered') AS delivered_volume_uzs,
          (SELECT COUNT(*) FROM admin_audit_log) AS audit_events
    """)
    data = dict(stats)
    data.update(dict(totals) if totals else {})
    return success(data)


@api.get("/admin/products")
@require_telegram_user
def admin_products():
    if not _admin_api_guard("products"):
        return error("Доступ запрещён", 403)
    rows = db.fetchall("""
        SELECT p.id, p.sku, p.title, p.description, p.price_uzs, p.price_xtr,
               p.active, p.stock, p.fulfillment_mode, p.sort_order,
               c.slug AS category_slug, c.title AS category_title
        FROM products p
        LEFT JOIN categories c ON c.id=p.category_id
        ORDER BY c.sort_order, p.sort_order, p.id
    """)
    return success([dict(row) for row in rows])


@api.patch("/admin/products/<int:product_id>")
@require_telegram_user
def admin_update_product(product_id: int):
    uid = _user_id()
    if not _admin_api_guard("update_product"):
        return error("Доступ запрещён", 403)
    body = _body()
    allowed = {"price_uzs", "price_xtr", "active", "stock"}
    if not body or not set(body).issubset(allowed):
        return error("Переданы недопустимые поля")
    product = db.fetchone("SELECT * FROM products WHERE id=?", (product_id,))
    if not product:
        return error("Товар не найден", 404)
    before = {key: product[key] for key in allowed}
    changes = {}
    try:
        if "price_uzs" in body:
            value = int(body["price_uzs"])
            if value < 0 or value > 1_000_000_000:
                raise ValueError("Цена в сумах должна быть от 0 до 1 000 000 000")
            changes["price_uzs"] = value
        if "price_xtr" in body:
            value = int(body["price_xtr"])
            if value < 0 or value > 10_000_000:
                raise ValueError("Цена XTR вне допустимого диапазона")
            changes["price_xtr"] = value
        if "active" in body:
            if not isinstance(body["active"], bool):
                raise ValueError("Поле active должно быть true или false")
            changes["active"] = 1 if body["active"] else 0
        if "stock" in body:
            value = body["stock"]
            if value is not None:
                value = int(value)
                if value < 0 or value > 1_000_000_000:
                    raise ValueError("Некорректный остаток товара")
            changes["stock"] = value
    except (TypeError, ValueError) as exc:
        try:
            _admin_log(uid, "update_product_failed", "product", product_id,
                       {"error": str(exc), "input": body})
        except Exception:
            logger.exception("Не удалось записать ошибку изменения товара")
        return error(str(exc))

    if not changes:
        return error("Нет изменений для сохранения")
    changes["updated_at"] = db.now()
    assignments = ", ".join(f"{key}=?" for key in changes)
    try:
        with db.transaction():
            db.execute(
                f"UPDATE products SET {assignments} WHERE id=?",
                (*changes.values(), product_id),
            )
            after = db.fetchone("SELECT * FROM products WHERE id=?", (product_id,))
            changed_fields = {
                key: {"old": before[key], "new": after[key]}
                for key in changes if key != "updated_at" and before[key] != after[key]
            }
            _admin_log(uid, "update_product", "product", product_id,
                       {"title": product["title"], "changes": changed_fields})
    except Exception:
        logger.exception("Ошибка изменения товара из админ-панели")
        try:
            _admin_log(uid, "update_product_failed", "product", product_id,
                       {"input": body, "error": "database_error"})
        except Exception:
            logger.exception("Не удалось записать ошибку изменения товара")
        return error("Не удалось сохранить изменения", 500)
    return success(dict(after), "Изменения сохранены")


@api.get("/admin/users")
@require_telegram_user
def admin_users():
    if not _admin_api_guard("users"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    offset = max(int(request.args.get("offset", 0)), 0)
    rows = db.fetchall("""
        SELECT u.telegram_id, u.username, u.first_name, u.last_name,
               u.created_at, u.updated_at,
               COALESCE(w.balance_uzs,0) AS balance_uzs,
               COALESCE(w.bonus_uzs,0) AS bonus_uzs,
               (SELECT COUNT(*) FROM wallet_orders o WHERE o.user_id=u.telegram_id) AS orders_count,
               (SELECT COUNT(*) FROM topups t WHERE t.user_id=u.telegram_id) AS topups_count
        FROM users u LEFT JOIN wallets w ON w.user_id=u.telegram_id
        ORDER BY u.created_at DESC LIMIT ? OFFSET ?
    """, (limit, offset))
    return success([dict(row) for row in rows])


@api.get("/admin/orders")
@require_telegram_user
def admin_orders():
    if not _admin_api_guard("orders"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    rows = db.fetchall("SELECT * FROM wallet_orders ORDER BY id DESC LIMIT ?", (limit,))
    xtr_rows = db.fetchall("SELECT * FROM xtr_orders ORDER BY id DESC LIMIT ?", (limit,))
    combined = [dict(row) for row in rows] + [
        {
            **dict(row),
            "currency": "XTR",
            "total_price_uzs": int(row["amount"] or 0),
            "payment_method": "Telegram Stars",
            "order_type": "telegram_stars",
        }
        for row in xtr_rows
    ]
    combined.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
    return success(combined[:limit])


@api.post("/admin/xtr-orders/<int:order_id>/fulfill")
@require_telegram_user
def admin_fulfill_xtr_order(order_id: int):
    uid = _user_id()
    if not _admin_api_guard("fulfill_xtr_order"):
        return error("Доступ запрещён", 403)
    body = _body() or {}
    comment = str(body.get("comment") or "").strip()[:500]
    try:
        result = payments.fulfill_xtr_order_once(order_id, uid, comment)
        order = result.get("order") or {}
        try:
            telegram_bot.send_message(
                int(order["user_id"]),
                (
                    f"✅ <b>Ваш Stars-заказ #{order_id} выдан!</b>\n\n"
                    f"Товар: {h(order.get('product_title') or 'Товар')}\n"
                    f"Сумма: {int(order.get('amount') or 0)} ⭐"
                ),
                parse_mode="HTML",
            )
        except Exception:
            logger.exception("Не удалось уведомить пользователя о выдаче Stars-заказа #%s", order_id)
        return success(result, "Stars-заказ отмечен как выданный")
    except payments.PaymentError as exc:
        return error(str(exc), 409)
    except Exception:
        logger.exception("Ошибка выдачи Stars-заказа #%s", order_id)
        return error("Не удалось обновить Stars-заказ", 500)


@api.get("/admin/topups")
@require_telegram_user
def admin_topups():
    if not _admin_api_guard("topups"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    rows = db.fetchall("""
        SELECT t.*, u.username, u.first_name, u.last_name
        FROM topups t LEFT JOIN users u ON u.telegram_id=t.user_id
        ORDER BY t.id DESC LIMIT ?
    """, (limit,))
    return success([dict(row) for row in rows])


@api.get("/admin/users/<int:user_id>")
@require_telegram_user
def admin_user_details(user_id: int):
    if not _admin_api_guard("user_details"):
        return error("Доступ запрещён", 403)
    user = db.fetchone("""
        SELECT u.telegram_id, u.username, u.first_name, u.last_name, u.created_at, u.updated_at,
               COALESCE(w.balance_uzs,0) AS balance_uzs, COALESCE(w.bonus_uzs,0) AS bonus_uzs
        FROM users u LEFT JOIN wallets w ON w.user_id=u.telegram_id
        WHERE u.telegram_id=?
    """, (user_id,))
    if not user:
        return error("Пользователь не найден", 404)
    topups = db.fetchall("SELECT id, amount_uzs, status, created_at, confirmed_at FROM topups WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    orders = db.fetchall("SELECT id, product_title, qty, total_price_uzs, status, created_at FROM wallet_orders WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    xtr_orders = db.fetchall("SELECT id, product_title, qty, amount AS total_price_uzs, status, created_at, 'XTR' AS currency FROM xtr_orders WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    orders = [dict(x) for x in orders] + [dict(x) for x in xtr_orders]
    orders.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
    transactions = db.fetchall("SELECT id, transaction_type, amount_uzs, balance_delta, bonus_delta, description, created_at FROM wallet_transactions WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    referral = db.fetchone("""
        SELECT COUNT(*) AS invited_count,
               COALESCE(SUM(CASE WHEN subscription_rewarded=1 THEN 1 ELSE 0 END),0) AS subscription_rewards,
               COALESCE(SUM(CASE WHEN first_topup_rewarded=1 THEN 1 ELSE 0 END),0) AS topup_rewards
        FROM referrals WHERE inviter_id=?
    """, (user_id,))
    invited_by = db.fetchone("SELECT inviter_id FROM referrals WHERE invitee_id=?", (user_id,))
    return success({"user":dict(user), "topups":[dict(x) for x in topups], "orders":[dict(x) for x in orders], "transactions":[dict(x) for x in transactions], "referrals":dict(referral) if referral else {"invited_count":0,"subscription_rewards":0,"topup_rewards":0}, "invited_by":dict(invited_by) if invited_by else None})


@api.get("/admin/topups/<int:topup_id>")
@require_telegram_user
def admin_topup_details(topup_id: int):
    if not _admin_api_guard("topup_details"):
        return error("Доступ запрещён", 403)
    row = db.fetchone("""
        SELECT t.*, u.username, u.first_name, u.last_name
        FROM topups t LEFT JOIN users u ON u.telegram_id=t.user_id WHERE t.id=?
    """, (topup_id,))
    if not row:
        return error("Заявка не найдена", 404)
    return success(dict(row))


@api.get("/admin/topups/<int:topup_id>/receipt")
@require_telegram_user
def admin_topup_receipt(topup_id: int):
    if not _admin_api_guard("topup_receipt"):
        return error("Доступ запрещён", 403)
    row = db.fetchone("SELECT receipt_file_id FROM topups WHERE id=?", (topup_id,))
    if not row or not row["receipt_file_id"]:
        return error("Чек не прикреплён", 404)
    token = str(getattr(config, "BOT_TOKEN", "") or "").strip()
    if not token:
        return error("BOT_TOKEN не настроен", 503)
    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/getFile?file_id=" + urllib.parse.quote(str(row["receipt_file_id"])),
            headers={"User-Agent":"GoldStar/1.0"})
        with urllib.request.urlopen(req, timeout=15) as response:
            file_info = json.loads(response.read().decode("utf-8"))
        if not file_info.get("ok"):
            return error("Telegram не вернул файл чека", 502)
        file_path = file_info.get("result", {}).get("file_path")
        if not file_path:
            return error("Файл чека недоступен", 404)
        file_url = f"https://api.telegram.org/file/bot{token}/{file_path}"
        with urllib.request.urlopen(urllib.request.Request(file_url, headers={"User-Agent":"GoldStar/1.0"}), timeout=20) as response:
            raw = response.read(12 * 1024 * 1024 + 1)
            content_type = response.headers.get("Content-Type", "image/jpeg")
        if len(raw) > 12 * 1024 * 1024:
            return error("Файл чека слишком большой для предпросмотра", 413)
        if not content_type.startswith("image/"):
            content_type = "image/jpeg"
        encoded = base64.b64encode(raw).decode("ascii")
        return success({"data_url":f"data:{content_type};base64,{encoded}"})
    except Exception:
        logger.exception("Не удалось получить чек пополнения #%s", topup_id)
        return error("Не удалось загрузить чек из Telegram", 502)


@api.post("/admin/topups/<int:topup_id>/decision")
@require_telegram_user
def admin_topup_decision(topup_id: int):
    uid = _user_id()
    if not _admin_api_guard("topup_decision"):
        return error("Доступ запрещён", 403)
    body = _body()
    decision = str((body or {}).get("decision", "")).lower().strip()
    comment = str((body or {}).get("comment", ""))[:1000]
    try:
        if decision == "approve":
            result = payments.approve_topup_once(topup_id, uid, comment)
            try:
                tolovapi_service.award_first_topup_referral(result["user_id"])
            except Exception:
                logger.exception("Не удалось начислить реферальный бонус за первое пополнение")
            notification = (
                "✅ <b>Пополнение успешно зачислено!</b>\n\n"
                f"Заявка: №{topup_id}\n"
                f"Начислено: <b>{uzs(result['amount_uzs'])}</b>\n"
                f"Кешбэк: <b>+{uzs(result.get('cashback_uzs', 0))}</b> в бонусный баланс"
            )
        elif decision == "reject":
            result = payments.reject_topup_once(topup_id, uid, comment)
            notification = (
                f"Пополнение №{topup_id} отклонено.\n"
                "Баланс не изменён. Если вы уже переводили деньги, обратитесь в поддержку."
            )
        else:
            return error("Неизвестное действие")
        try:
            telegram_bot.send_message(int(result["user_id"]), notification, parse_mode="HTML")
        except Exception:
            logger.exception("Не удалось уведомить пользователя о решении по пополнению #%s", topup_id)
        return success(result, "Заявка обработана")
    except payments.PaymentError as exc:
        return error(str(exc), 409)
    except Exception:
        logger.exception("Ошибка обработки заявки #%s из Mini App", topup_id)
        return error("Не удалось обработать заявку", 500)


@api.get("/admin/logs")
@require_telegram_user
def admin_logs():
    if not _admin_api_guard("logs"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 100)), 1), 200)
    offset = max(int(request.args.get("offset", 0)), 0)
    action = (request.args.get("action") or "").strip()[:80]
    params = []
    where = ""
    if action:
        where = "WHERE action = ?"
        params.append(action)
    params.extend([limit, offset])
    rows = db.fetchall(f"""
        SELECT l.id, l.admin_id, l.action, l.target_type, l.target_id,
               l.details, l.created_at,
               u.username AS admin_username, u.first_name AS admin_first_name
        FROM admin_audit_log l
        LEFT JOIN users u ON u.telegram_id=l.admin_id
        {where}
        ORDER BY l.id DESC LIMIT ? OFFSET ?
    """, tuple(params))
    return success([dict(row) for row in rows])


@api.post("/admin/opened")
@require_telegram_user
def admin_opened():
    uid = _user_id()
    if not _admin_api_guard("opened"):
        return error("Доступ запрещён", 403)
    _admin_log(uid, "open_admin_panel", "admin_panel", "", {"source": "mini_app"})
    return success({"opened": True})


@api.errorhandler(404)
def not_found(_exc):
    return error(
        "Маршрут не найден",
        404,
    )


@api.errorhandler(405)
def method_not_allowed(_exc):
    return error(
        "Метод не поддерживается",
        405,
    )


@api.errorhandler(Exception)
def internal_error(exc):
    logger.exception(
        "Необработанная ошибка API: %s",
        exc,
    )

    return error(
        "Внутренняя ошибка сервера",
        500,
            )
, str(product_data.get('sku') or '')) or re.search(r'\b(\d+)\b', str(product_data.get('title') or ''))
                if match:
                    regular_price, _ = stars_price_breakdown(int(match.group(1)))
                    product_data['original_price_uzs'] = regular_price
            products_data.append(product_data)

        return success(products_data)

    except ValueError as exc:
        return error(str(exc))


@api.get("/products/<int:product_id>")
@require_telegram_user
def product_details(product_id):
    product = shop.get_product(product_id)

    if not product:
        return error(
            "Товар не найден",
            404,
        )

    product_data = dict(product)

    if not product_data.get("active"):
        return error(
            "Товар недоступен",
            404,
        )

    return success(product_data)


@api.get("/history")
@require_telegram_user
def history():
    user_id = _user_id()

    orders = shop.list_wallet_orders(
        user_id,
        limit=100,
    )
    xtr_orders = payments.get_user_xtr_orders(user_id, limit=100)
    orders = [dict(row) for row in orders] + [
        {
            **dict(row),
            "currency": "XTR",
            "total_price_uzs": int(row.get("amount") or 0),
            "payment_method": "Telegram Stars",
        }
        for row in xtr_orders
    ]

    topups = payments.get_user_topups(
        user_id,
    )

    transactions = db.q_all(
        """
        SELECT *
        FROM wallet_transactions
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 100
        """,
        (user_id,),
    )

    # Uncredited TolovAPI requests are not represented in wallet_transactions.
    # Return only those rows here; credited requests already appear as wallet transactions.
    tolovapi_orders = db.q_all(
        """
        SELECT
            order_id AS id,
            requested_amount_uzs AS amount_uzs,
            transfer_amount_uzs,
            status,
            credited,
            created_at,
            paid_at,
            payment_id
        FROM tolovapi_orders
        WHERE user_id = ?
          AND credited = 0
        ORDER BY created_at DESC
        LIMIT 100
        """,
        (user_id,),
    )

    return success({
        "orders": orders,
        "tolovapi_orders": [dict(row) for row in tolovapi_orders],
        "topups": [
            dict(row) for row in topups
        ],
        "transactions": [
            dict(row) for row in transactions
        ],
    })


@api.get("/rating")
@require_telegram_user
def rating():
    """All-time leaderboard based on successfully credited wallet top-ups."""
    user_id = _user_id()
    rows = db.q_all(
        """
        SELECT
            transactions.user_id,
            COALESCE(NULLIF(TRIM(users.first_name), ''), NULLIF(TRIM(users.username), ''), 'Пользователь') AS display_name,
            SUM(transactions.balance_delta) AS total_uzs,
            COUNT(*) AS completed_topups
        FROM wallet_transactions AS transactions
        LEFT JOIN users ON users.telegram_id = transactions.user_id
        WHERE transactions.transaction_type = 'topup'
          AND transactions.balance_delta > 0
          AND transactions.user_id <> 8592565194
        GROUP BY transactions.user_id, users.first_name, users.username
        ORDER BY total_uzs DESC, completed_topups DESC, transactions.user_id ASC
        """,
    )

    leaderboard = []
    my_rank = None
    my_total = 0
    for rank, row in enumerate(rows, start=1):
        row_data = dict(row)
        item = {
            "rank": rank,
            "name": str(row_data.get("display_name") or "Пользователь")[:48],
            "total_uzs": int(row_data.get("total_uzs") or 0),
            "completed_topups": int(row_data.get("completed_topups") or 0),
            "is_me": int(row_data.get("user_id") or 0) == user_id,
        }
        if item["is_me"]:
            my_rank = rank
            my_total = item["total_uzs"]
        if rank <= 50:
            leaderboard.append(item)

    return success({
        "items": leaderboard,
        "my_rank": my_rank,
        "my_total_uzs": my_total,
        "period": "all_time",
    })


@api.get("/orders")
@require_telegram_user
def orders():
    rows = shop.list_wallet_orders(
        _user_id(),
        limit=100,
    )

    return success([
        dict(row) for row in rows
    ])


@api.get("/orders/<int:order_id>")
@require_telegram_user
def order_details(order_id):
    order = shop.get_wallet_order(order_id)

    if not order:
        return error(
            "Заказ не найден",
            404,
        )

    if int(order["user_id"]) != _user_id():
        return error(
            "Заказ не найден",
            404,
        )

    return success(
        _order_with_receipt(order)
    )


@api.post("/orders")
@require_telegram_user
def create_order():
    data = _body()

    try:
        product_id = _positive_int(
            data.get("product_id"),
            "product_id",
        )


        quantity = 1

        recipient = str(
            data.get("recipient", "")
        ).strip()

        idempotency_key = str(
            data.get("idempotency_key", "")
        ).strip()

        if not idempotency_key:
            return error(
                "Отсутствует ключ заказа"
            )

        if len(idempotency_key) > 128:
            return error(
                "Некорректный ключ заказа"
            )

        result = shop.create_wallet_order(
            user_id=_user_id(),
            product_id=product_id,
            qty=quantity,
            recipient=recipient,
            idempotency_key=idempotency_key,
        )

        result = _order_with_receipt(result)

        return success(
            result,
            "Заказ оформлен",
            201,
        )

    except ValueError as exc:
        return error(str(exc))

    except shop.ShopError as exc:
        return error(str(exc))

    except Exception:
        logger.exception(
            "Ошибка создания заказа"
        )

        return error(
            "Не удалось оформить заказ",
            500,
        )


@api.get("/topups")
@require_telegram_user
def topups():
    rows = payments.get_user_topups(
        _user_id(),
    )

    return success([
        dict(row) for row in rows
    ])


@api.post("/topups")
@require_telegram_user
def create_topup():
    data = _body()

    try:
        amount = _positive_int(
            data.get(
                "amount_uzs",
                data.get("amount"),
            ),
            "amount",
        )

        minimum = int(
            getattr(
                config,
                "TOPUP_MIN_UZS",
                1000,
            )
        )

        maximum = int(
            getattr(
                config,
                "TOPUP_MAX_UZS",
                100000000,
            )
        )

        if amount < minimum or amount > maximum:
            return error(
                f"Сумма должна быть от "
                f"{minimum} до {maximum} сум"
            )

        idempotency_key = str(
            data.get("idempotency_key", "")
        ).strip()

        if not idempotency_key:
            return error(
                "Отсутствует ключ заявки"
            )

        if len(idempotency_key) > 128:
            return error(
                "Некорректный ключ заявки"
            )

        result = payments.create_topup(
            user_id=_user_id(),
            amount_uzs=amount,
            idempotency_key=idempotency_key,
        )

        topup_data = dict(result)

        topup_id = int(topup_data["id"])

        card_data = _topup_card_data()

        response_data = dict(topup_data)
        response_data.update(card_data)

        response_data["bot_url"] = _topup_bot_url(
            topup_id
        )

        response_data["receipt_instruction"] = (
            "После перевода откройте бота Gold Star "
            "по кнопке отправки чека и отправьте скриншот "
            "или фотографию подтверждения оплаты. "
            "Заявка будет проверена администратором."
        )


        _notify_admins_about_topup(topup_id)

        return success(
            response_data,
            "Заявка на пополнение создана",
            201,
        )

    except payments.PaymentError as exc:
        logger.warning(
            "Не удалось создать заявку на пополнение: %s",
            exc,
        )

        return error(str(exc), 400)

    except ValueError as exc:
        return error(str(exc), 400)

    except Exception:
        logger.exception(
            "Ошибка создания пополнения"
        )

        return error(
            "Внутренняя ошибка при создании заявки. "
            "Попробуйте позже или обратитесь в поддержку.",
            500,
        )


@api.get("/topups/<int:topup_id>")
@require_telegram_user
def topup_details(topup_id):
    topup = payments.get_topup(topup_id)

    if not topup:
        return error(
            "Заявка не найдена",
            404,
        )

    if int(topup["user_id"]) != _user_id():
        return error(
            "Заявка не найдена",
            404,
        )

    result = dict(topup)
    result.update(_topup_card_data())
    result["bot_url"] = _topup_bot_url(topup_id)

    return success(result)


@api.post("/topups/<int:topup_id>/cancel")
@require_telegram_user
def cancel_topup(topup_id):
    try:
        result = payments.cancel_user_topup(
            topup_id=topup_id,
            user_id=_user_id(),
        )

        return success(
            dict(result),
            "Заявка отменена",
        )

    except payments.PaymentError as exc:
        return error(str(exc), 400)

    except Exception:
        logger.exception(
            "Ошибка отмены заявки на пополнение #%s",
            topup_id,
        )

        return error(
            "Не удалось отменить заявку. Попробуйте позже.",
            500,
        )


@api.get("/auto-topups/config")
@require_telegram_user
def auto_topup_config():
    enabled = bool(tolovapi_service.SHOP_ID and tolovapi_service.SHOP_KEY)
    active = None
    if enabled:
        row = db.fetchone("SELECT order_id FROM tolovapi_orders WHERE user_id = ? AND status IN ('creating','pending') ORDER BY created_at DESC LIMIT 1", (_user_id(),))
        if row:
            try:
                active = tolovapi_service.get_order(row["order_id"], _user_id())
            except tolovapi_service.TolovApiError:
                logger.exception("Не удалось обновить активный платёж TolovAPI")
                active = tolovapi_service.get_order(row["order_id"], _user_id(), refresh=False)
    return success({
        "enabled": enabled,
        "card_type": "BANK",
        "window_sec": tolovapi_service.WINDOW_SEC,
        "minimum": int(config.TOPUP_MIN_UZS),
        "maximum": int(config.TOPUP_MAX_UZS),
        "active": active,
    })


@api.post("/auto-topups")
@require_telegram_user
def auto_topup_create():
    user_id = _user_id()
    if not db.check_and_record_rate_limit(f"auto-topup:{user_id}", 8, 60):
        return error("Слишком много попыток. Подождите минуту.", 429)
    try:
        amount = _positive_int(_body().get("amount_uzs"), "amount")
        if not config.TOPUP_MIN_UZS <= amount <= config.TOPUP_MAX_UZS:
            return error("Сумма пополнения вне допустимого диапазона.", 400)
        data, existing = tolovapi_service.create_order(user_id, amount)
        return success(data, "Активная заявка" if existing else "Заявка TolovAPI создана", 200 if existing else 201)
    except tolovapi_service.TolovApiError as exc:
        if exc.error_code == "amount_busy":
            return jsonify({"ok": False, "code": "amount_busy", "error": str(exc),
                            "suggestions": []}), 409
        if exc.error_code == "network_error":
            return error(str(exc), 503)
        return error(str(exc), 400)
    except (ValueError, TypeError) as exc:
        return error(str(exc), 400)
    except Exception:
        logger.exception("Ошибка создания платежа TolovAPI")
        return error("Не удалось создать автопополнение. Проверьте активную заявку или обратитесь в поддержку.", 500)


@api.get("/auto-topups/<string:topup_id>")
@require_telegram_user
def auto_topup_details(topup_id):
    user_id = _user_id()
    status_check_pending = False
    try:
        data = tolovapi_service.get_order(topup_id, user_id)
    except tolovapi_service.TolovApiError:
        # The invoice is already stored locally. A temporary TolovAPI outage
        # must not prevent the user from reopening and viewing that invoice.
        logger.exception(
            "Не удалось обновить статус TolovAPI #%s; показываем сохранённую заявку",
            topup_id,
        )
        data = tolovapi_service.get_order(
            topup_id,
            user_id,
            refresh=False,
        )
        status_check_pending = True

    if not data:
        return error("Заявка не найдена", 404)

    if data["status"] == "paid":
        wallet = db.get_wallet(user_id)
        data["balance_uzs"] = int(wallet["balance_uzs"]) if wallet else 0

    if status_check_pending:
        data["status_check_pending"] = True
        data["status_message"] = (
            "Заявка загружена. Не удалось обновить статус оплаты; "
            "проверка повторится при следующем обновлении."
        )

    return success(data)


@api.post("/auto-topups/<string:topup_id>/cancel")
@require_telegram_user
def auto_topup_cancel(topup_id):
    try:
        return success(tolovapi_service.cancel_order(topup_id, _user_id()), "Заявка отменена")
    except tolovapi_service.TolovApiError as exc:
        return error(str(exc), 400)
    except Exception:
        logger.exception("Ошибка отмены платежа TolovAPI #%s", topup_id)
        return error("Не удалось отменить заявку. Проверьте её статус позже.", 500)


def _admin_api_guard(action: str):
    uid = _user_id()
    if uid not in config.ADMIN_IDS:
        try:
            db.record_admin_action(
                uid, "access_denied", "admin_api", action,
                {"path": request.path, "method": request.method},
            )
        except Exception:
            logger.exception("Не удалось записать отказ в доступе к админ API")
        return False
    return True


def _admin_log(uid: int, action: str, target_type: str = "", target_id: str = "", details=None):
    db.record_admin_action(
        int(uid), action, target_type or None,
        str(target_id) if target_id != "" else None,
        details if details is not None else "",
    )


@api.get("/admin/dashboard")
@require_telegram_user
def admin_dashboard():
    uid = _user_id()
    if not _admin_api_guard("dashboard"):
        return error("Доступ запрещён", 403)
    stats = admin.get_stats(uid)
    totals = db.fetchone("""
        SELECT
          (SELECT COUNT(*) FROM topups WHERE status='approved') AS approved_topups_count,
          (SELECT COUNT(*) FROM wallet_orders WHERE status='refunded') AS refunded_orders_count,
          (SELECT COALESCE(SUM(total_price_uzs),0) FROM wallet_orders WHERE status='delivered') AS delivered_volume_uzs,
          (SELECT COUNT(*) FROM admin_audit_log) AS audit_events
    """)
    data = dict(stats)
    data.update(dict(totals) if totals else {})
    return success(data)


@api.get("/admin/products")
@require_telegram_user
def admin_products():
    if not _admin_api_guard("products"):
        return error("Доступ запрещён", 403)
    rows = db.fetchall("""
        SELECT p.id, p.sku, p.title, p.description, p.price_uzs, p.price_xtr,
               p.active, p.stock, p.fulfillment_mode, p.sort_order,
               c.slug AS category_slug, c.title AS category_title
        FROM products p
        LEFT JOIN categories c ON c.id=p.category_id
        ORDER BY c.sort_order, p.sort_order, p.id
    """)
    return success([dict(row) for row in rows])


@api.patch("/admin/products/<int:product_id>")
@require_telegram_user
def admin_update_product(product_id: int):
    uid = _user_id()
    if not _admin_api_guard("update_product"):
        return error("Доступ запрещён", 403)
    body = _body()
    allowed = {"price_uzs", "price_xtr", "active", "stock"}
    if not body or not set(body).issubset(allowed):
        return error("Переданы недопустимые поля")
    product = db.fetchone("SELECT * FROM products WHERE id=?", (product_id,))
    if not product:
        return error("Товар не найден", 404)
    before = {key: product[key] for key in allowed}
    changes = {}
    try:
        if "price_uzs" in body:
            value = int(body["price_uzs"])
            if value < 0 or value > 1_000_000_000:
                raise ValueError("Цена в сумах должна быть от 0 до 1 000 000 000")
            changes["price_uzs"] = value
        if "price_xtr" in body:
            value = int(body["price_xtr"])
            if value < 0 or value > 10_000_000:
                raise ValueError("Цена XTR вне допустимого диапазона")
            changes["price_xtr"] = value
        if "active" in body:
            if not isinstance(body["active"], bool):
                raise ValueError("Поле active должно быть true или false")
            changes["active"] = 1 if body["active"] else 0
        if "stock" in body:
            value = body["stock"]
            if value is not None:
                value = int(value)
                if value < 0 or value > 1_000_000_000:
                    raise ValueError("Некорректный остаток товара")
            changes["stock"] = value
    except (TypeError, ValueError) as exc:
        try:
            _admin_log(uid, "update_product_failed", "product", product_id,
                       {"error": str(exc), "input": body})
        except Exception:
            logger.exception("Не удалось записать ошибку изменения товара")
        return error(str(exc))

    if not changes:
        return error("Нет изменений для сохранения")
    changes["updated_at"] = db.now()
    assignments = ", ".join(f"{key}=?" for key in changes)
    try:
        with db.transaction():
            db.execute(
                f"UPDATE products SET {assignments} WHERE id=?",
                (*changes.values(), product_id),
            )
            after = db.fetchone("SELECT * FROM products WHERE id=?", (product_id,))
            changed_fields = {
                key: {"old": before[key], "new": after[key]}
                for key in changes if key != "updated_at" and before[key] != after[key]
            }
            _admin_log(uid, "update_product", "product", product_id,
                       {"title": product["title"], "changes": changed_fields})
    except Exception:
        logger.exception("Ошибка изменения товара из админ-панели")
        try:
            _admin_log(uid, "update_product_failed", "product", product_id,
                       {"input": body, "error": "database_error"})
        except Exception:
            logger.exception("Не удалось записать ошибку изменения товара")
        return error("Не удалось сохранить изменения", 500)
    return success(dict(after), "Изменения сохранены")


@api.get("/admin/users")
@require_telegram_user
def admin_users():
    if not _admin_api_guard("users"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    offset = max(int(request.args.get("offset", 0)), 0)
    rows = db.fetchall("""
        SELECT u.telegram_id, u.username, u.first_name, u.last_name,
               u.created_at, u.updated_at,
               COALESCE(w.balance_uzs,0) AS balance_uzs,
               COALESCE(w.bonus_uzs,0) AS bonus_uzs,
               (SELECT COUNT(*) FROM wallet_orders o WHERE o.user_id=u.telegram_id) AS orders_count,
               (SELECT COUNT(*) FROM topups t WHERE t.user_id=u.telegram_id) AS topups_count
        FROM users u LEFT JOIN wallets w ON w.user_id=u.telegram_id
        ORDER BY u.created_at DESC LIMIT ? OFFSET ?
    """, (limit, offset))
    return success([dict(row) for row in rows])


@api.get("/admin/orders")
@require_telegram_user
def admin_orders():
    if not _admin_api_guard("orders"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    rows = db.fetchall("SELECT * FROM wallet_orders ORDER BY id DESC LIMIT ?", (limit,))
    xtr_rows = db.fetchall("SELECT * FROM xtr_orders ORDER BY id DESC LIMIT ?", (limit,))
    combined = [dict(row) for row in rows] + [
        {
            **dict(row),
            "currency": "XTR",
            "total_price_uzs": int(row["amount"] or 0),
            "payment_method": "Telegram Stars",
            "order_type": "telegram_stars",
        }
        for row in xtr_rows
    ]
    combined.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
    return success(combined[:limit])


@api.post("/admin/xtr-orders/<int:order_id>/fulfill")
@require_telegram_user
def admin_fulfill_xtr_order(order_id: int):
    uid = _user_id()
    if not _admin_api_guard("fulfill_xtr_order"):
        return error("Доступ запрещён", 403)
    body = _body() or {}
    comment = str(body.get("comment") or "").strip()[:500]
    try:
        result = payments.fulfill_xtr_order_once(order_id, uid, comment)
        order = result.get("order") or {}
        try:
            telegram_bot.send_message(
                int(order["user_id"]),
                (
                    f"✅ <b>Ваш Stars-заказ #{order_id} выдан!</b>\n\n"
                    f"Товар: {h(order.get('product_title') or 'Товар')}\n"
                    f"Сумма: {int(order.get('amount') or 0)} ⭐"
                ),
                parse_mode="HTML",
            )
        except Exception:
            logger.exception("Не удалось уведомить пользователя о выдаче Stars-заказа #%s", order_id)
        return success(result, "Stars-заказ отмечен как выданный")
    except payments.PaymentError as exc:
        return error(str(exc), 409)
    except Exception:
        logger.exception("Ошибка выдачи Stars-заказа #%s", order_id)
        return error("Не удалось обновить Stars-заказ", 500)


@api.get("/admin/topups")
@require_telegram_user
def admin_topups():
    if not _admin_api_guard("topups"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 50)), 1), 100)
    rows = db.fetchall("""
        SELECT t.*, u.username, u.first_name, u.last_name
        FROM topups t LEFT JOIN users u ON u.telegram_id=t.user_id
        ORDER BY t.id DESC LIMIT ?
    """, (limit,))
    return success([dict(row) for row in rows])


@api.get("/admin/users/<int:user_id>")
@require_telegram_user
def admin_user_details(user_id: int):
    if not _admin_api_guard("user_details"):
        return error("Доступ запрещён", 403)
    user = db.fetchone("""
        SELECT u.telegram_id, u.username, u.first_name, u.last_name, u.created_at, u.updated_at,
               COALESCE(w.balance_uzs,0) AS balance_uzs, COALESCE(w.bonus_uzs,0) AS bonus_uzs
        FROM users u LEFT JOIN wallets w ON w.user_id=u.telegram_id
        WHERE u.telegram_id=?
    """, (user_id,))
    if not user:
        return error("Пользователь не найден", 404)
    topups = db.fetchall("SELECT id, amount_uzs, status, created_at, confirmed_at FROM topups WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    orders = db.fetchall("SELECT id, product_title, qty, total_price_uzs, status, created_at FROM wallet_orders WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    xtr_orders = db.fetchall("SELECT id, product_title, qty, amount AS total_price_uzs, status, created_at, 'XTR' AS currency FROM xtr_orders WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    orders = [dict(x) for x in orders] + [dict(x) for x in xtr_orders]
    orders.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
    transactions = db.fetchall("SELECT id, transaction_type, amount_uzs, balance_delta, bonus_delta, description, created_at FROM wallet_transactions WHERE user_id=? ORDER BY id DESC LIMIT 30", (user_id,))
    referral = db.fetchone("""
        SELECT COUNT(*) AS invited_count,
               COALESCE(SUM(CASE WHEN subscription_rewarded=1 THEN 1 ELSE 0 END),0) AS subscription_rewards,
               COALESCE(SUM(CASE WHEN first_topup_rewarded=1 THEN 1 ELSE 0 END),0) AS topup_rewards
        FROM referrals WHERE inviter_id=?
    """, (user_id,))
    invited_by = db.fetchone("SELECT inviter_id FROM referrals WHERE invitee_id=?", (user_id,))
    return success({"user":dict(user), "topups":[dict(x) for x in topups], "orders":[dict(x) for x in orders], "transactions":[dict(x) for x in transactions], "referrals":dict(referral) if referral else {"invited_count":0,"subscription_rewards":0,"topup_rewards":0}, "invited_by":dict(invited_by) if invited_by else None})


@api.get("/admin/topups/<int:topup_id>")
@require_telegram_user
def admin_topup_details(topup_id: int):
    if not _admin_api_guard("topup_details"):
        return error("Доступ запрещён", 403)
    row = db.fetchone("""
        SELECT t.*, u.username, u.first_name, u.last_name
        FROM topups t LEFT JOIN users u ON u.telegram_id=t.user_id WHERE t.id=?
    """, (topup_id,))
    if not row:
        return error("Заявка не найдена", 404)
    return success(dict(row))


@api.get("/admin/topups/<int:topup_id>/receipt")
@require_telegram_user
def admin_topup_receipt(topup_id: int):
    if not _admin_api_guard("topup_receipt"):
        return error("Доступ запрещён", 403)
    row = db.fetchone("SELECT receipt_file_id FROM topups WHERE id=?", (topup_id,))
    if not row or not row["receipt_file_id"]:
        return error("Чек не прикреплён", 404)
    token = str(getattr(config, "BOT_TOKEN", "") or "").strip()
    if not token:
        return error("BOT_TOKEN не настроен", 503)
    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/getFile?file_id=" + urllib.parse.quote(str(row["receipt_file_id"])),
            headers={"User-Agent":"GoldStar/1.0"})
        with urllib.request.urlopen(req, timeout=15) as response:
            file_info = json.loads(response.read().decode("utf-8"))
        if not file_info.get("ok"):
            return error("Telegram не вернул файл чека", 502)
        file_path = file_info.get("result", {}).get("file_path")
        if not file_path:
            return error("Файл чека недоступен", 404)
        file_url = f"https://api.telegram.org/file/bot{token}/{file_path}"
        with urllib.request.urlopen(urllib.request.Request(file_url, headers={"User-Agent":"GoldStar/1.0"}), timeout=20) as response:
            raw = response.read(12 * 1024 * 1024 + 1)
            content_type = response.headers.get("Content-Type", "image/jpeg")
        if len(raw) > 12 * 1024 * 1024:
            return error("Файл чека слишком большой для предпросмотра", 413)
        if not content_type.startswith("image/"):
            content_type = "image/jpeg"
        encoded = base64.b64encode(raw).decode("ascii")
        return success({"data_url":f"data:{content_type};base64,{encoded}"})
    except Exception:
        logger.exception("Не удалось получить чек пополнения #%s", topup_id)
        return error("Не удалось загрузить чек из Telegram", 502)


@api.post("/admin/topups/<int:topup_id>/decision")
@require_telegram_user
def admin_topup_decision(topup_id: int):
    uid = _user_id()
    if not _admin_api_guard("topup_decision"):
        return error("Доступ запрещён", 403)
    body = _body()
    decision = str((body or {}).get("decision", "")).lower().strip()
    comment = str((body or {}).get("comment", ""))[:1000]
    try:
        if decision == "approve":
            result = payments.approve_topup_once(topup_id, uid, comment)
            try:
                tolovapi_service.award_first_topup_referral(result["user_id"])
            except Exception:
                logger.exception("Не удалось начислить реферальный бонус за первое пополнение")
            notification = (
                "✅ <b>Пополнение успешно зачислено!</b>\n\n"
                f"Заявка: №{topup_id}\n"
                f"Начислено: <b>{uzs(result['amount_uzs'])}</b>\n"
                f"Кешбэк: <b>+{uzs(result.get('cashback_uzs', 0))}</b> в бонусный баланс"
            )
        elif decision == "reject":
            result = payments.reject_topup_once(topup_id, uid, comment)
            notification = (
                f"Пополнение №{topup_id} отклонено.\n"
                "Баланс не изменён. Если вы уже переводили деньги, обратитесь в поддержку."
            )
        else:
            return error("Неизвестное действие")
        try:
            telegram_bot.send_message(int(result["user_id"]), notification, parse_mode="HTML")
        except Exception:
            logger.exception("Не удалось уведомить пользователя о решении по пополнению #%s", topup_id)
        return success(result, "Заявка обработана")
    except payments.PaymentError as exc:
        return error(str(exc), 409)
    except Exception:
        logger.exception("Ошибка обработки заявки #%s из Mini App", topup_id)
        return error("Не удалось обработать заявку", 500)


@api.get("/admin/logs")
@require_telegram_user
def admin_logs():
    if not _admin_api_guard("logs"):
        return error("Доступ запрещён", 403)
    limit = min(max(int(request.args.get("limit", 100)), 1), 200)
    offset = max(int(request.args.get("offset", 0)), 0)
    action = (request.args.get("action") or "").strip()[:80]
    params = []
    where = ""
    if action:
        where = "WHERE action = ?"
        params.append(action)
    params.extend([limit, offset])
    rows = db.fetchall(f"""
        SELECT l.id, l.admin_id, l.action, l.target_type, l.target_id,
               l.details, l.created_at,
               u.username AS admin_username, u.first_name AS admin_first_name
        FROM admin_audit_log l
        LEFT JOIN users u ON u.telegram_id=l.admin_id
        {where}
        ORDER BY l.id DESC LIMIT ? OFFSET ?
    """, tuple(params))
    return success([dict(row) for row in rows])


@api.post("/admin/opened")
@require_telegram_user
def admin_opened():
    uid = _user_id()
    if not _admin_api_guard("opened"):
        return error("Доступ запрещён", 403)
    _admin_log(uid, "open_admin_panel", "admin_panel", "", {"source": "mini_app"})
    return success({"opened": True})


@api.errorhandler(404)
def not_found(_exc):
    return error(
        "Маршрут не найден",
        404,
    )


@api.errorhandler(405)
def method_not_allowed(_exc):
    return error(
        "Метод не поддерживается",
        405,
    )


@api.errorhandler(Exception)
def internal_error(exc):
    logger.exception(
        "Необработанная ошибка API: %s",
        exc,
    )

    return error(
        "Внутренняя ошибка сервера",
        500,
            )
