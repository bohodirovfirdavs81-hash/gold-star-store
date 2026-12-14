import hashlib
import hmac
import logging
import os
from datetime import datetime, timezone

import requests

import config
import database as db


logger = logging.getLogger("goldstar.tolovapi")

TOLOV_API_URL = (
    os.getenv("TOLOV_API_URL")
    or getattr(config, "TOLOV_API_URL", "https://tolovapi.uz/api/")
).rstrip("/") + "/"

SHOP_ID = str(
    os.getenv("TOLOV_SHOP_ID")
    or getattr(config, "TOLOV_SHOP_ID", "")
).strip()

SHOP_KEY = str(
    os.getenv("TOLOV_SHOP_KEY")
    or getattr(config, "TOLOV_SHOP_KEY", "")
).strip()

WEBHOOK_SECRET = str(
    os.getenv("TOLOV_WEBHOOK_SECRET")
    or getattr(config, "TOLOV_WEBHOOK_SECRET", "")
).strip()


class TolovApiError(Exception):
    def __init__(self, message: str, error_code: str | None = None, suggested_amount: int | None = None):
        super().__init__(message)
        self.error_code = error_code
        self.suggested_amount = suggested_amount


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _request(path: str, payload: dict | None = None, method: str = "POST") -> dict:
    if not SHOP_ID or not SHOP_KEY:
        raise TolovApiError("Не заданы TOLOV_SHOP_ID или TOLOV_SHOP_KEY", error_code="config_error")

    params = {"shop_id": SHOP_ID, **(payload or {})}
    headers = {"X-Shop-Key": SHOP_KEY}

    try:
        if method.upper() == "GET":
            resp = requests.get(
                TOLOV_API_URL + path.lstrip("/"),
                params=params,
                headers=headers,
                timeout=15,
            )
        else:
            resp = requests.post(
                TOLOV_API_URL + path.lstrip("/"),
                json=params,
                headers=headers,
                timeout=15,
            )
        data = resp.json()
    except Exception as exc:
        logger.exception("Ошибка запроса к TolovAPI (%s)", path)
        raise TolovApiError(f"Ошибка сети при обращении к TolovAPI: {exc}", error_code="network_error") from exc

    if not isinstance(data, dict) or not data.get("ok"):
        code = data.get("error_code") if isinstance(data, dict) else None
        suggested = data.get("suggested_amount") if isinstance(data, dict) else None
        err = (data.get("error") if isinstance(data, dict) else None) or f"HTTP {resp.status_code}"
        raise TolovApiError(
            err,
            error_code=code,
            suggested_amount=int(suggested) if suggested is not None else None,
        )

    return data


def create_payment(order_id: str, amount: int) -> dict:
    return _request("payment/create", {"order_id": str(order_id), "amount": int(amount)}, method="POST")


def get_payment_status(payment_id: str) -> dict:
    return _request("payment/status", {"payment_id": str(payment_id)}, method="GET")


def cancel_payment(payment_id: str) -> dict:
    return _request("payment/cancel", {"payment_id": str(payment_id)}, method="POST")


def verify_signature(raw_body: bytes, signature_header: str | None) -> bool:
    if not WEBHOOK_SECRET or not signature_header:
        return False
    expected = hmac.new(WEBHOOK_SECRET.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


def init_tables() -> None:
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS tolovapi_orders (
            order_id TEXT PRIMARY KEY,
            user_id BIGINT NOT NULL,
            requested_amount_uzs INTEGER NOT NULL,
            transfer_amount_uzs INTEGER NOT NULL,
            payment_id TEXT,
            card_number TEXT,
            card_last4 TEXT,
            expires_at TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            credited INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            paid_at TEXT
        )
        """
    )


def save_order(
    order_id: str,
    user_id: int,
    requested_amount_uzs: int,
    transfer_amount_uzs: int,
    payment_id: str | None,
    card_number: str | None,
    card_last4: str | None,
    expires_at: str | None,
) -> None:
    now = _utc_iso()
    db.execute(
        """
        INSERT INTO tolovapi_orders (
            order_id, user_id, requested_amount_uzs, transfer_amount_uzs,
            payment_id, card_number, card_last4, expires_at,
            status, credited, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', 0, ?)
        ON CONFLICT(order_id) DO UPDATE SET
            transfer_amount_uzs = excluded.transfer_amount_uzs,
            payment_id = COALESCE(excluded.payment_id, tolovapi_orders.payment_id),
            card_number = COALESCE(excluded.card_number, tolovapi_orders.card_number),
            card_last4 = COALESCE(excluded.card_last4, tolovapi_orders.card_last4),
            expires_at = COALESCE(excluded.expires_at, tolovapi_orders.expires_at),
            status = 'pending'
        """,
        (
            str(order_id),
            int(user_id),
            int(requested_amount_uzs),
            int(transfer_amount_uzs),
            str(payment_id) if payment_id else None,
            str(card_number) if card_number else None,
            str(card_last4) if card_last4 else None,
            str(expires_at) if expires_at else None,
            now,
        ),
    )


def credit_order_once(order_id: str, paid_amount_uzs: int | None = None, payment_id: str | None = None) -> dict:
    """Начисляет средства на баланс пользователя ровно один раз.

    Возвращает словарь с полями:
      - credited: bool (True — начислено сейчас, False — уже было начислено/не найдено)
      - already_credited: bool
      - user_id: int | None
      - amount_uzs: int
      - balance_after: int | None
    """
    oid = str(order_id)
    now = _utc_iso()

    with db.transaction():
        order = db.fetchone("SELECT * FROM tolovapi_orders WHERE order_id = ?", (oid,))
        if not order:
            logger.warning("TolovAPI: получен платёж для неизвестного order_id=%s", oid)
            return {
                "credited": False,
                "already_credited": False,
                "user_id": None,
                "amount_uzs": int(paid_amount_uzs or 0),
                "balance_after": None,
            }

        user_id = int(order["user_id"])
        amount = int(order["requested_amount_uzs"] or paid_amount_uzs or 0)

        if int(order["credited"] or 0) == 1:
            wallet = db.fetchone("SELECT balance_uzs FROM wallets WHERE user_id = ?", (user_id,))
            return {
                "credited": False,
                "already_credited": True,
                "user_id": user_id,
                "amount_uzs": amount,
                "balance_after": int(wallet["balance_uzs"]) if wallet else None,
            }

        claimed = db.execute(
            """
            UPDATE tolovapi_orders
            SET status = 'paid',
                credited = 1,
                payment_id = COALESCE(?, payment_id),
                paid_at = ?
            WHERE order_id = ? AND credited = 0
            """,
            (str(payment_id) if payment_id else None, now, oid),
        )
        if claimed.rowcount != 1:
            return {
                "credited": False,
                "already_credited": True,
                "user_id": user_id,
                "amount_uzs": amount,
                "balance_after": None,
            }

        db.execute(
            "INSERT OR IGNORE INTO wallets (user_id, balance_uzs, bonus_uzs, updated_at) VALUES (?, 0, 0, ?)",
            (user_id, now),
        )
        wallet = db.fetchone("SELECT balance_uzs, bonus_uzs FROM wallets WHERE user_id = ?", (user_id,))
        balance_before = int(wallet["balance_uzs"] or 0) if wallet else 0
        bonus_after = int(wallet["bonus_uzs"] or 0) if wallet else 0
        balance_after = balance_before + amount

        db.execute(
            "UPDATE wallets SET balance_uzs = ?, updated_at = ? WHERE user_id = ?",
            (balance_after, now, user_id),
        )
        db.execute(
            """
            INSERT INTO wallet_transactions (
                user_id, transaction_type, amount_uzs, balance_delta, bonus_delta,
                balance_after, bonus_after, reference_type, reference_id, description, created_at
            )
            VALUES (?, 'topup', ?, ?, 0, ?, ?, 'tolovapi', ?, ?, ?)
            """,
            (
                user_id,
                amount,
                amount,
                balance_after,
                bonus_after,
                oid,
                f"TolovAPI #{oid}",
                now,
            ),
        )

    return {
        "credited": True,
        "already_credited": False,
        "user_id": user_id,
        "amount_uzs": amount,
        "balance_after": balance_after,
    }