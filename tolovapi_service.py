"""TolovAPI integration. Credentials are read only from environment variables."""
import logging
import os
import secrets
import time
from datetime import datetime, timezone, timedelta

import requests
import config
import database as db
import cashback

logger = logging.getLogger("goldstar.tolovapi")
API_URL = (os.getenv("TOLOV_API_URL") or "https://tolovapi.uz/api/").rstrip("/") + "/"
SHOP_ID = (os.getenv("TOLOV_SHOP_ID") or "").strip()
SHOP_KEY = (os.getenv("TOLOV_SHOP_KEY") or "").strip()
WINDOW_SEC = 300

class TolovApiError(Exception):
    def __init__(self, message, error_code=None, suggested_amount=None):
        super().__init__(message)
        self.error_code = error_code
        self.suggested_amount = suggested_amount

def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_expiry(value):
    """Parse provider expiry values into an aware UTC datetime."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        timestamp = float(value)
        if abs(timestamp) >= 1_000_000_000_000:
            timestamp /= 1000.0
        try:
            parsed = datetime.fromtimestamp(timestamp, timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    else:
        raw = str(value).strip()
        if not raw:
            return None
        # Some API responses encode Unix time as a string.
        try:
            timestamp = float(raw)
            if abs(timestamp) >= 1_000_000_000_000:
                timestamp /= 1000.0
            parsed = datetime.fromtimestamp(timestamp, timezone.utc)
        except (TypeError, ValueError, OverflowError, OSError):
            parsed = None
        if parsed is None:
            normalized = raw.replace("Z", "+00:00")
            try:
                parsed = datetime.fromisoformat(normalized)
            except ValueError:
                parsed = None
        if parsed is None:
            for fmt in (
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M:%S.%f",
                "%d.%m.%Y %H:%M:%S",
                "%d-%m-%Y %H:%M:%S",
                "%Y-%m-%d",
                "%d.%m.%Y",
            ):
                try:
                    parsed = datetime.strptime(raw, fmt)
                    break
                except ValueError:
                    continue
        if parsed is None:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)

def _request(path, payload=None, method="POST"):
    if not SHOP_ID or not SHOP_KEY:
        raise TolovApiError("TolovAPI не настроен: проверьте переменные EthioDeploy.", "config_error")
    params = {"shop_id": SHOP_ID, **(payload or {})}
    try:
        if method == "GET":
            response = requests.get(API_URL + path, params=params, headers={"X-Shop-Key": SHOP_KEY}, timeout=15)
        else:
            response = requests.post(API_URL + path, json=params, headers={"X-Shop-Key": SHOP_KEY}, timeout=15)
        data = response.json()
    except Exception as exc:
        logger.exception("TolovAPI request failed: %s", path)
        raise TolovApiError("Не удалось получить ответ TolovAPI. Проверьте заявку перед повторной оплатой.", "network_error") from exc
    if not isinstance(data, dict) or not data.get("ok"):
        code = data.get("error_code") if isinstance(data, dict) else None
        suggested = data.get("suggested_amount") if isinstance(data, dict) else None
        message = (data.get("error") if isinstance(data, dict) else None) or f"Ошибка TolovAPI (HTTP {response.status_code})"
        try: suggested = int(suggested) if suggested is not None else None
        except (TypeError, ValueError): suggested = None
        raise TolovApiError(str(message), code, suggested)
    return data

def init_tables():
    db.execute("""CREATE TABLE IF NOT EXISTS tolovapi_orders (
        order_id TEXT PRIMARY KEY, user_id BIGINT NOT NULL,
        requested_amount_uzs INTEGER NOT NULL, transfer_amount_uzs INTEGER NOT NULL,
        payment_id TEXT, card_number TEXT, card_last4 TEXT, expires_at TEXT,
        status TEXT NOT NULL DEFAULT 'creating', credited INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL, paid_at TEXT)""")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_tolovapi_payment_id ON tolovapi_orders(payment_id) WHERE payment_id IS NOT NULL")
    db.execute("CREATE INDEX IF NOT EXISTS idx_tolovapi_user_status ON tolovapi_orders(user_id, status)")
    db.execute("CREATE TABLE IF NOT EXISTS tolovapi_order_counter (id INTEGER PRIMARY KEY, last_value BIGINT NOT NULL)")
    # Receipt metadata is optional and added in-place for existing deployments.
    for column, definition in (("receipt_file_id", "TEXT"), ("receipt_kind", "TEXT"), ("receipt_at", "TEXT"), ("card_type", "TEXT"), ("card_holder", "TEXT")):
        try:
            db.execute(f"ALTER TABLE tolovapi_orders ADD COLUMN {column} {definition}")
        except Exception:
            pass

def _public(row):
    expires = row.get("expires_at")
    try:
        expiry = datetime.fromisoformat(str(expires).replace("Z", "+00:00"))
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        left = max(0, int((expiry - datetime.now(timezone.utc)).total_seconds()))
    except (TypeError, ValueError, OverflowError):
        left = 0
    return {"id": str(row["order_id"]),
            "amount_uzs": int(row["requested_amount_uzs"]),
            "transfer_amount_uzs": int(row["transfer_amount_uzs"]),
            "card_type": str(row.get("card_type") or _detect_card_type(row.get("card_number")) or "BANK"),
            "card_number": str(row.get("card_number") or ""),
            "card_holder": str(row.get("card_holder") or getattr(config, "AUTO_CARD_HOLDER", "") or ""),
            "unique_amount_valid": int(row["transfer_amount_uzs"]) < int(row["requested_amount_uzs"]),
            "status": row["status"], "created_at": row["created_at"],
            "expires_at": expires, "paid_at": row.get("paid_at"), "seconds_left": left,
            "window_sec": WINDOW_SEC}

def _detect_card_type(number):
    digits = "".join(ch for ch in str(number or "") if ch.isdigit())
    if digits.startswith("9860"):
        return "HUMO"
    if digits.startswith(("8600", "5614", "6262")):
        return "UZCARD"
    return ""


def _choose_transfer_amount(requested_amount):
    """Choose a unique active transfer amount strictly below the wallet credit."""
    requested_amount = int(requested_amount)
    if requested_amount < 2:
        raise TolovApiError("Сумма слишком мала для уникального перевода.", "invalid_amount")
    candidates = list(range(max(1, requested_amount - 5), requested_amount))
    secrets.SystemRandom().shuffle(candidates)
    for candidate in candidates:
        taken = db.fetchone(
            "SELECT order_id FROM tolovapi_orders WHERE transfer_amount_uzs=? "
            "AND status IN ('creating','pending') LIMIT 1",
            (candidate,),
        )
        if not taken:
            return candidate
    raise TolovApiError("Не удалось подобрать свободную уникальную сумму. Попробуйте ещё раз.", "amount_busy")

def _next_order_id():
    """Return a persistent sequential numeric reference beginning with 98."""
    with db.transaction():
        db.execute(
            "INSERT INTO tolovapi_order_counter (id, last_value) VALUES (1, 0) "
            "ON CONFLICT(id) DO NOTHING"
        )
        db.execute(
            "UPDATE tolovapi_order_counter SET last_value = last_value + 1 WHERE id = 1"
        )
        row = db.fetchone(
            "SELECT last_value FROM tolovapi_order_counter WHERE id = 1"
        )
        sequence = int(row["last_value"] or 0)
        order_id = str(98 + sequence)
        # Protect against any legacy/reference collision without touching old orders.
        while db.fetchone(
            "SELECT order_id FROM tolovapi_orders WHERE order_id = ?",
            (order_id,),
        ):
            db.execute(
                "UPDATE tolovapi_order_counter SET last_value = last_value + 1 WHERE id = 1"
            )
            row = db.fetchone(
                "SELECT last_value FROM tolovapi_order_counter WHERE id = 1"
            )
            sequence = int(row["last_value"] or 0)
            order_id = str(98 + sequence)
        return order_id


def create_order(user_id, requested_amount):
    init_tables()
    active = db.fetchone("SELECT * FROM tolovapi_orders WHERE user_id = ? AND status IN ('creating','pending') ORDER BY created_at DESC LIMIT 1", (int(user_id),))
    if active:
        active = dict(active)
        if active.get("status") == "creating":
            raise TolovApiError("Предыдущий запрос ещё проверяется. Не создавайте повторный платёж; обратитесь в поддержку, если заявка долго не появляется.", "creation_uncertain")
        return _public(active), True
    oid = _next_order_id()
    now = _now()
    transfer_amount = _choose_transfer_amount(requested_amount)
    db.execute(
        "INSERT INTO tolovapi_orders (order_id,user_id,requested_amount_uzs,transfer_amount_uzs,status,created_at) "
        "VALUES (?,?,?,?, 'creating', ?)",
        (oid, int(user_id), int(requested_amount), transfer_amount, now),
    )
    # Retry only explicit provider amount collisions; never retry uncertain network failures.
    data = None
    last_busy = None
    for _attempt in range(12):
        try:
            result = _request("payment/create", {"order_id": oid, "amount": transfer_amount})
            data = result.get("data") if isinstance(result.get("data"), dict) else result
            break
        except TolovApiError as exc:
            if exc.error_code != "amount_busy":
                if exc.error_code != "network_error":
                    db.execute("UPDATE tolovapi_orders SET status='failed' WHERE order_id=?", (oid,))
                # Network timeout remains creating to prevent duplicate provider payments.
                raise
            last_busy = exc
            try:
                transfer_amount = _choose_transfer_amount(requested_amount)
            except TolovApiError:
                db.execute("UPDATE tolovapi_orders SET status='amount_busy' WHERE order_id=?", (oid,))
                raise
            db.execute("UPDATE tolovapi_orders SET transfer_amount_uzs=? WHERE order_id=? AND status='creating'", (transfer_amount, oid))
    if data is None:
        db.execute("UPDATE tolovapi_orders SET status='amount_busy' WHERE order_id=?", (oid,))
        raise last_busy or TolovApiError("Не удалось подобрать уникальную сумму перевода.", "amount_busy")
    payment_id = data.get("payment_id")
    amount = data.get("amount")
    card = data.get("card_number")
    if not payment_id or not amount or not card:
        db.execute("UPDATE tolovapi_orders SET status='failed' WHERE order_id=?", (oid,))
        raise TolovApiError("Ответ TolovAPI неполный. Обратитесь в поддержку.", "invalid_response")
    amount = int(amount)
    if amount != transfer_amount:
        db.execute("UPDATE tolovapi_orders SET status='failed' WHERE order_id=?", (oid,))
        raise TolovApiError("TolovAPI вернул другую сумму перевода. Заявка не создана; обратитесь в поддержку.", "invalid_amount")
    provider_expiry = data.get("expires_at")
    expiry_dt = _parse_expiry(provider_expiry)
    if expiry_dt is None:
        expiry_dt = datetime.now(timezone.utc) + timedelta(seconds=WINDOW_SEC)
        if provider_expiry not in (None, ""):
            logger.warning("Unrecognized TolovAPI expires_at for new order %s: %r; using %s-second local deadline",
                           oid, provider_expiry, WINDOW_SEC)
    expiry = expiry_dt.isoformat(timespec="seconds")
    card_type = str(data.get("card_type") or data.get("card_brand") or _detect_card_type(card) or "").upper()
    card_holder = str(data.get("card_holder") or data.get("holder") or getattr(config, "AUTO_CARD_HOLDER", "") or "").strip()[:64]
    db.execute("UPDATE tolovapi_orders SET transfer_amount_uzs=?,payment_id=?,card_number=?,card_last4=?,card_type=?,card_holder=?,expires_at=?,status='pending' WHERE order_id=? AND status='creating'",
        (amount,str(payment_id),str(card),str(card)[-4:],card_type,card_holder,str(expiry),oid))
    row = db.fetchone("SELECT * FROM tolovapi_orders WHERE order_id=?", (oid,))
    return _public(dict(row)), False

def get_order(order_id, user_id, refresh=True):
    init_tables()
    row = db.fetchone("SELECT * FROM tolovapi_orders WHERE order_id=? AND user_id=?", (str(order_id),int(user_id)))
    if not row: return None
    row = dict(row)
    if refresh and row.get("status") == "pending" and row.get("payment_id"):
        result = _request("payment/status", {"payment_id": row["payment_id"]}, "GET")
        data = result.get("data") if isinstance(result.get("data"),dict) else result
        status = str(data.get("status") or "pending").lower()
        if status == "paid":
            if data.get("test") is True:
                db.execute("UPDATE tolovapi_orders SET status='test_paid' WHERE order_id=? AND status='pending'", (str(order_id),))
            else:
                if str(data.get("order_id")) != str(order_id):
                    raise TolovApiError("Номер заказа не совпал. Начисление остановлено.", "payment_mismatch")
                if data.get("payment_id") is not None and str(data.get("payment_id")) != str(row["payment_id"]):
                    raise TolovApiError("Номер платежа не совпал. Начисление остановлено.", "payment_mismatch")
                try: paid_amount = int(data.get("amount"))
                except (TypeError,ValueError): paid_amount = 0
                if paid_amount != int(row["transfer_amount_uzs"]):
                    raise TolovApiError("Сумма платежа не совпала. Начисление остановлено.", "amount_mismatch")
                _credit_once(str(order_id), row, paid_amount)
        elif status in ("cancel", "cancelled", "expired"):
            db.execute("UPDATE tolovapi_orders SET status='cancelled' WHERE order_id=? AND status='pending'", (str(order_id),))
        row = dict(db.fetchone("SELECT * FROM tolovapi_orders WHERE order_id=?", (str(order_id),)))
    return _public(row)

def _award_first_topup_referral_in_transaction(invitee_id, now):
    referral = db.fetchone(
        "SELECT inviter_id, first_topup_rewarded FROM referrals WHERE invitee_id=?",
        (int(invitee_id),),
    )
    if not referral or int(referral["first_topup_rewarded"] or 0):
        return False
    claimed = db.execute(
        """
        UPDATE referrals
        SET first_topup_rewarded=1, updated_at=?
        WHERE invitee_id=? AND first_topup_rewarded=0
        """,
        (now, int(invitee_id)),
    )
    if claimed.rowcount != 1:
        return False
    inviter_id = int(referral["inviter_id"])
    db.execute(
        "INSERT OR IGNORE INTO wallets (user_id,balance_uzs,bonus_uzs,updated_at) VALUES (?,0,0,?)",
        (inviter_id, now),
    )
    wallet = db.fetchone(
        "SELECT balance_uzs,bonus_uzs FROM wallets WHERE user_id=?",
        (inviter_id,),
    )
    if not wallet:
        raise TolovApiError("Не найден кошелёк пригласившего пользователя.", "referral_wallet_missing")
    balance = int(wallet["balance_uzs"] or 0)
    bonus_after = int(wallet["bonus_uzs"] or 0) + 500
    db.execute(
        "UPDATE wallets SET bonus_uzs=?,updated_at=? WHERE user_id=?",
        (bonus_after, now, inviter_id),
    )
    db.execute(
        """
        INSERT INTO wallet_transactions
            (user_id,transaction_type,amount_uzs,balance_delta,bonus_delta,
             balance_after,bonus_after,reference_type,reference_id,description,created_at)
        VALUES (?,'referral_bonus',?,0,?, ?,?,'referral',?,?,?)
        """,
        (inviter_id, 500, 500, balance, bonus_after, str(invitee_id),
         "Бонус за первое пополнение приглашённого пользователя", now),
    )
    return True


def award_first_topup_referral(invitee_id):
    now = _now()
    with db.transaction():
        return _award_first_topup_referral_in_transaction(int(invitee_id), now)


def _credit_once(order_id, row, amount):
    now = _now(); uid = int(row["user_id"])
    with db.transaction():
        current = db.fetchone("SELECT * FROM tolovapi_orders WHERE order_id=?", (order_id,))
        if not current or current["status"] != "pending" or int(current["credited"] or 0): return
        if int(amount) != int(current["transfer_amount_uzs"]): raise TolovApiError("Сумма платежа не совпала.", "amount_mismatch")
        claimed = db.execute("UPDATE tolovapi_orders SET status='paid',credited=1,paid_at=? WHERE order_id=? AND status='pending' AND credited=0", (now,order_id))
        if claimed.rowcount != 1: return
        db.execute("INSERT OR IGNORE INTO wallets (user_id,balance_uzs,bonus_uzs,updated_at) VALUES (?,0,0,?)", (uid,now))
        wallet = db.fetchone("SELECT balance_uzs,bonus_uzs FROM wallets WHERE user_id=?", (uid,))
        credit_amount = int(current["requested_amount_uzs"])
        balance = int(wallet["balance_uzs"] or 0) + credit_amount; bonus = int(wallet["bonus_uzs"] or 0)
        db.execute("UPDATE wallets SET balance_uzs=?,updated_at=? WHERE user_id=?", (balance,now,uid))
        db.execute("INSERT INTO wallet_transactions (user_id,transaction_type,amount_uzs,balance_delta,bonus_delta,balance_after,bonus_after,reference_type,reference_id,description,created_at) VALUES (?,'topup',?,?,0,?,?,'tolovapi',?,?,?)", (uid,credit_amount,credit_amount,balance,bonus,order_id,"TolovAPI #"+order_id,now))
        cashback.award_topup_cashback(
            user_id=uid,
            topup_amount_uzs=credit_amount,
            reference_source="tolovapi",
            reference_id=order_id,
            now=now,
        )
        _award_first_topup_referral_in_transaction(uid, now)


def decide_receipt(order_id, admin_id, approve):
    """Admin receipt decision with a transactional exactly-once wallet credit."""
    row = db.fetchone("SELECT * FROM tolovapi_orders WHERE order_id=?", (str(order_id),))
    if not row:
        raise TolovApiError("Заявка не найдена.", "not_found")
    row = dict(row)
    if row.get("status") == "pending":
        try:
            refreshed = get_order(str(order_id), int(row["user_id"]), refresh=True)
            if refreshed and refreshed.get("status") == "paid":
                return {"status": "paid", "credited": True, "already_processed": True}
        except TolovApiError:
            logger.exception("Provider status check failed before manual receipt decision for %s", order_id)
            raise TolovApiError("Не удалось проверить статус у провайдера. Решение не сохранено; повторите позже.", "provider_check_failed")
    now = _now()
    with db.transaction():
        current = db.fetchone("SELECT * FROM tolovapi_orders WHERE order_id=?", (str(order_id),))
        if not current:
            raise TolovApiError("Заявка не найдена.", "not_found")
        current = dict(current)
        if int(current["credited"] or 0) or current["status"] == "paid":
            return {"status": "paid", "credited": True, "already_processed": True}
        if not current.get("receipt_file_id"):
            raise TolovApiError("К заявке не прикреплён чек.", "receipt_missing")
        if current["status"] == "rejected":
            raise TolovApiError("Заявка уже отклонена.", "already_processed")
        if approve:
            claimed = db.execute(
                "UPDATE tolovapi_orders SET status='paid',credited=1,paid_at=? "
                "WHERE order_id=? AND credited=0 AND status IN ('pending','expired','cancelled','manual_review')",
                (now, str(order_id)),
            )
            if claimed.rowcount != 1:
                raise TolovApiError("Заявка уже обработана. Обновите статус.", "already_processed")
            uid = int(current["user_id"])
            db.execute("INSERT OR IGNORE INTO wallets (user_id,balance_uzs,bonus_uzs,updated_at) VALUES (?,0,0,?)", (uid, now))
            wallet = db.fetchone("SELECT balance_uzs,bonus_uzs FROM wallets WHERE user_id=?", (uid,))
            credit = int(current["requested_amount_uzs"])
            balance = int(wallet["balance_uzs"] or 0) + credit
            bonus = int(wallet["bonus_uzs"] or 0)
            db.execute("UPDATE wallets SET balance_uzs=?,updated_at=? WHERE user_id=?", (balance, now, uid))
            db.execute(
                "INSERT INTO wallet_transactions (user_id,transaction_type,amount_uzs,balance_delta,bonus_delta,balance_after,bonus_after,reference_type,reference_id,description,created_at) "
                "VALUES (?,'topup',?,?,0,?,?,'tolovapi',?,?,?)",
                (uid, credit, credit, balance, bonus, str(order_id), "Ручное подтверждение TolovAPI #" + str(order_id), now),
            )
            cashback_amount = cashback.award_topup_cashback(
                user_id=uid,
                topup_amount_uzs=credit,
                reference_source="tolovapi_receipt",
                reference_id=str(order_id),
                now=now,
            )
            _award_first_topup_referral_in_transaction(uid, now)
            return {
                "status": "paid",
                "credited": True,
                "amount_uzs": credit,
                "cashback_uzs": cashback_amount,
                "already_processed": False,
            }
        changed = db.execute(
            "UPDATE tolovapi_orders SET status='rejected' WHERE order_id=? AND credited=0 "
            "AND status IN ('pending','expired','cancelled','manual_review')",
            (str(order_id),),
        )
        if changed.rowcount != 1:
            raise TolovApiError("Заявка уже обработана. Обновите статус.", "already_processed")
        return {"status": "rejected", "credited": False, "already_processed": False}

def cancel_order(order_id, user_id):
    row = db.fetchone("SELECT * FROM tolovapi_orders WHERE order_id=? AND user_id=?", (str(order_id),int(user_id)))
    if not row: raise TolovApiError("Заявка не найдена.", "not_found")
    row = dict(row)
    if row["status"] == "paid": return _public(row)
    if row["status"] == "pending" and row.get("payment_id"):
        _request("payment/cancel", {"payment_id":row["payment_id"]})
    db.execute("UPDATE tolovapi_orders SET status='cancelled' WHERE order_id=? AND user_id=? AND status IN ('pending','creating')", (str(order_id),int(user_id)))
    return _public(dict(db.fetchone("SELECT * FROM tolovapi_orders WHERE order_id=?",(str(order_id),))))


def expire_orders():
    """Expire overdue pending TolovAPI orders once and return rows for user notifications."""
    init_tables()
    now = datetime.now(timezone.utc)
    rows = db.fetchall(
        "SELECT * FROM tolovapi_orders WHERE status='pending' AND expires_at IS NOT NULL ORDER BY created_at LIMIT 500"
    )
    expired = []
    for raw in rows:
        row = dict(raw)
        expiry = _parse_expiry(row.get("expires_at"))
        if expiry is None:
            # Recover legacy rows with an unsupported provider date format using
            # the documented local five-minute window from their creation time.
            created = _parse_expiry(row.get("created_at"))
            if created is None:
                logger.error("Cannot determine expiry for TolovAPI order %s: expires_at=%r created_at=%r",
                             row.get("order_id"), row.get("expires_at"), row.get("created_at"))
                continue
            expiry = created + timedelta(seconds=WINDOW_SEC)
            logger.warning("Recovered invalid expires_at for TolovAPI order %s from created_at; raw expires_at=%r",
                           row.get("order_id"), row.get("expires_at"))
        if expiry > now:
            continue
        order_id = str(row["order_id"])
        # Recheck with provider first: a transfer made just before the deadline must still be credited.
        try:
            refreshed = get_order(order_id, int(row["user_id"]), refresh=True)
        except TolovApiError:
            logger.exception("Could not verify expired TolovAPI order %s", order_id)
            continue
        if not refreshed or refreshed.get("status") != "pending":
            if refreshed and refreshed.get("status") in ("paid", "cancelled", "expired"):
                if refreshed.get("status") in ("cancelled", "expired"):
                    expired.append({**row, "status": refreshed["status"]})
            continue
        try:
            if row.get("payment_id"):
                _request("payment/cancel", {"payment_id": row["payment_id"]})
        except TolovApiError:
            # The local deadline still closes the order; the provider may already have expired it.
            logger.info("Provider cancellation did not confirm for expired order %s", order_id)
        changed = db.execute(
            "UPDATE tolovapi_orders SET status='expired' WHERE order_id=? AND status='pending'",
            (order_id,),
        )
        if changed.rowcount == 1:
            final_row = db.fetchone("SELECT * FROM tolovapi_orders WHERE order_id=?", (order_id,))
            expired.append(dict(final_row))
    return expired