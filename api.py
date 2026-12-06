# -*- coding: utf-8 -*-
"""
Gold Star API для Telegram Mini App.
"""

import base64
import hashlib
import hmac
import json
import logging
import re
import time
import urllib.parse
import urllib.request

from functools import wraps
from urllib.parse import parse_qsl

from flask import Blueprint, jsonify, request, g

import config
import database as db
import shop
import payments
import admin


logger = logging.getLogger(__name__)

api = Blueprint("api", __name__, url_prefix="/api")


# --------------------------------------------------
# ОТВЕТЫ API
# --------------------------------------------------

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


# --------------------------------------------------
# TELEGRAM INIT DATA
# --------------------------------------------------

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


# --------------------------------------------------
# АВТОРИЗАЦИЯ
# --------------------------------------------------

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
    """
    Возвращает настоящую транзакцию списания по заказу.
    Никакие суммы и остатки здесь не рассчитываются.
    """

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
    """
    Добавляет к заказу данные реального списания.
    """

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


# --------------------------------------------------
# РЕКВИЗИТЫ ПОПОЛНЕНИЯ
# --------------------------------------------------

def _topup_card_data() -> dict:
    """
    Возвращает реквизиты из переменных окружения.

    Старый TOPUP_REQUISITES сохраняется для совместимости.
    """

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
            "GoldStar_uz_bot",
        ) or "GoldStar_uz_bot"
    ).strip().lstrip("@")

    return (
        f"https://t.me/{username}"
        f"?start=topup_{int(topup_id)}"
    )


def _notify_admins_about_topup(topup_id: int):
    """
    Использует существующую функцию admin.send_topup_to_admins.

    Ошибка уведомления не отменяет заявку и не меняет баланс.
    """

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


# --------------------------------------------------
# HEALTH
# --------------------------------------------------

@api.get("/health")
def health():
    return success({
        "service": "Gold Star API",
        "status": "online",
    })


# --------------------------------------------------
# ПУБЛИЧНАЯ КОНФИГУРАЦИЯ
# --------------------------------------------------

@api.get("/public-config")
def public_config():
    """
    Публичные настройки, которые нужны Mini App
    для формирования правильной ссылки приглашения.
    """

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
        "support_username": "GoldStar_help",
    })


# --------------------------------------------------
# ПРОФИЛЬ
# --------------------------------------------------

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
            ) AS completed_orders
        FROM wallet_orders
        WHERE user_id = ?
        """,
        (user_id,),
    )

    stats = {
        "total_orders": 0,
        "completed_orders": 0,
    }

    if order_stats:
        stats["total_orders"] = int(
            order_stats["total_orders"] or 0
        )

        stats["completed_orders"] = int(
            order_stats["completed_orders"] or 0
        )

    return success({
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


# --------------------------------------------------
# ПРОВЕРКА ПОЛУЧАТЕЛЯ
# --------------------------------------------------

@api.get("/recipients/<username>")
@require_telegram_user
def recipient_details(username):
    """
    Совместимый старый маршрут.

    Проверка получателя больше не должна блокировать
    оформление покупок в Mini App.
    """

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


# --------------------------------------------------
# КАТЕГОРИИ
# --------------------------------------------------

@api.get("/categories")
@require_telegram_user
def categories():
    rows = shop.get_categories()

    return success([
        dict(row) for row in rows
    ])


# --------------------------------------------------
# ТОВАРЫ
# --------------------------------------------------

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

        return success([
            dict(row) for row in rows
        ])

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


# --------------------------------------------------
# ИСТОРИЯ
# --------------------------------------------------

@api.get("/history")
@require_telegram_user
def history():
    user_id = _user_id()

    orders = shop.list_wallet_orders(
        user_id,
        limit=100,
    )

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

    return success({
        "orders": [
            dict(row) for row in orders
        ],
        "topups": [
            dict(row) for row in topups
        ],
        "transactions": [
            dict(row) for row in transactions
        ],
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


# --------------------------------------------------
# ОФОРМЛЕНИЕ ЗАКАЗА
# --------------------------------------------------

@api.post("/orders")
@require_telegram_user
def create_order():
    data = _body()

    try:
        product_id = _positive_int(
            data.get("product_id"),
            "product_id",
        )

        # В Mini App один выбранный товар = один заказ.
        # Количество из браузера не принимается.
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


# --------------------------------------------------
# ПОПОЛНЕНИЯ
# --------------------------------------------------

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

        # Уведомляем администраторов о заявке.
        # Ошибка отправки уведомления не отменяет заявку.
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


# --------------------------------------------------
# ДЕТАЛИ ПОПОЛНЕНИЯ
# --------------------------------------------------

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


# --------------------------------------------------
# ОТМЕНА СОБСТВЕННОЙ ЗАЯВКИ НА ПОПОЛНЕНИЕ
# --------------------------------------------------

@api.post("/topups/<int:topup_id>/cancel")
@require_telegram_user
def cancel_topup(topup_id):
    """
    Пользователь может отменить только собственную
    заявку со статусом pending.

    Запись не удаляется.
    Баланс и бонусный баланс не меняются.
    """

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



# --------------------------------------------------
# АДМИН-ПАНЕЛЬ MINI APP
# --------------------------------------------------

def _admin_api_guard(action: str):
    """Проверяет права на сервере; скрытие кнопки во frontend не считается защитой."""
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
    return success([dict(row) for row in rows])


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
        elif decision == "reject":
            result = payments.reject_topup_once(topup_id, uid, comment)
        else:
            return error("Неизвестное действие")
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


# --------------------------------------------------
# ОШИБКИ
# --------------------------------------------------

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