import logging
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

import psycopg2

import config
import database as db
from utils import autolog, h


logger = logging.getLogger("goldstar.autopay")

WINDOW_SEC = config.AUTO_TOPUP_WINDOW_SEC
GRACE_SEC = config.AUTO_TOPUP_GRACE_SEC
CARD_TYPES = ("UZCARD", "HUMO")
SOURCE_BOTS = {
    config.AUTO_UZCARD_BOT: "UZCARD",
    config.AUTO_HUMO_BOT: "HUMO",
}
INTEGRITY_ERRORS = (sqlite3.IntegrityError, psycopg2.IntegrityError)
TASHKENT = timezone(timedelta(hours=5))

AMOUNT_PLUS = re.compile(r"➕\s*([0-9][0-9\s  .,']*)")
CREDIT_WORD = re.compile(
    r"пополнение|зачисление|поступление|to['‘’`ʻ]?ldirish|kirim|tushum|popolnenie",
    re.IGNORECASE,
)
MONEY = re.compile(
    r"(?<![\d*])([0-9][0-9\s\u00a0\u202f.,']*?)\s*(?:uzs|сум|so['‘’`ʻ]?m|sum)\b",
    re.IGNORECASE,
)
CARD_LINE = re.compile(r"💳[^\n]*")
CARD_MASK = re.compile(r"[*•xX]{1,}\s*(\d{4})\b")
DIGITS4 = re.compile(r"(\d{4})(?!\d)")


class AutoPayError(Exception):
    pass


class AmountBusy(AutoPayError):
    def __init__(self, amount, suggestions):
        super().__init__("Эта сумма сейчас занята другим пользователем. Введите другую сумму.")
        self.amount = amount
        self.suggestions = suggestions


class ActiveExists(AutoPayError):
    def __init__(self, topup):
        super().__init__("У вас уже есть активное автопополнение.")
        self.topup = topup


def _money(value):
    return f"{int(value or 0):,}".replace(",", " ") + " so‘m"


def _clock(value):
    try:
        return datetime.fromisoformat(str(value)).astimezone(TASHKENT).strftime("%H:%M:%S")
    except ValueError:
        return "—"


def _who(user_id):
    row = db.fetchone(
        "SELECT username, first_name FROM users WHERE telegram_id = ?",
        (int(user_id),),
    )
    name = h((row["first_name"] if row else "") or "—")
    tag = f" @{h(row['username'])}" if row and row["username"] else ""
    return f"{name}{tag} <code>{int(user_id)}</code>"


def _journal(title, topup=None, lines=()):
    try:
        body = [f"<b>{title}</b>"]
        if topup:
            body.append(f"Ariza: <b>#{int(topup['id'])}</b> · {h(topup.get('channel') or 'app')}")
            body.append(f"Foydalanuvchi: {_who(topup['user_id'])}")
            body.append(f"На баланс: <b>{_money(topup['amount_uzs'])}</b>")
            transfer_amount = topup.get("transfer_amount_uzs") or topup["amount_uzs"]
            body.append(f"К переводу: <b>{_money(transfer_amount)}</b>")
            body.append(f"Карта: {h(topup['card_type'])} *{h(topup['card_last4'])}")
        body.extend(lines)
        body.append(f"🕓 {datetime.now(TASHKENT).strftime('%d.%m.%Y %H:%M:%S')}")
        autolog("\n".join(body))
    except Exception:
        logger.exception("Не удалось сформировать запись лог-канала")


def _utc():
    return datetime.now(timezone.utc)


def _iso(moment):
    return moment.isoformat(timespec="seconds")


def _row(row):
    return dict(row) if row is not None else None


def _digits(value):
    return re.sub(r"\D", "", str(value or ""))


def group_card(number):
    digits = _digits(number)
    return " ".join(digits[i:i + 4] for i in range(0, len(digits), 4))


def detect_type(number):
    digits = _digits(number)
    if digits.startswith("9860"):
        return "HUMO"
    if digits.startswith(("8600", "5614", "6262")):
        return "UZCARD"
    return ""


def init():
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS auto_topups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id BIGINT NOT NULL,
            amount_uzs INTEGER NOT NULL,
            card_type TEXT NOT NULL,
            card_number TEXT NOT NULL,
            card_last4 TEXT NOT NULL,
            card_holder TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pending',
            channel TEXT NOT NULL DEFAULT 'app',
            chat_id BIGINT,
            message_id BIGINT,
            event_key TEXT,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            closed_at TEXT,
            paid_at TEXT,
            notified INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    # Additive migration: preserve every existing request and backfill its
    # transfer amount with the original amount. Existing balances/history are
    # not touched.
    if "transfer_amount_uzs" not in db._columns("auto_topups"):
        db.execute("ALTER TABLE auto_topups ADD COLUMN transfer_amount_uzs INTEGER")
    db.execute(
        "UPDATE auto_topups SET transfer_amount_uzs = amount_uzs "
        "WHERE transfer_amount_uzs IS NULL"
    )

    db.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_auto_topups_pending_amount
        ON auto_topups(amount_uzs)
        WHERE status = 'pending'
        """
    )
    db.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_auto_topups_pending_transfer
        ON auto_topups(transfer_amount_uzs)
        WHERE status = 'pending'
        """
    )
    db.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_auto_topups_user_status
        ON auto_topups(user_id, status)
        """
    )
    db.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_auto_topups_match
        ON auto_topups(amount_uzs, card_type, status, expires_at)
        """
    )
    db.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_auto_topups_transfer_match
        ON auto_topups(transfer_amount_uzs, card_type, status, expires_at)
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS auto_payment_events (
            event_key TEXT PRIMARY KEY,
            source_type TEXT NOT NULL,
            amount_uzs INTEGER NOT NULL,
            card_last4 TEXT NOT NULL DEFAULT '',
            topup_id BIGINT,
            result TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS business_connections (
            connection_id TEXT PRIMARY KEY,
            owner_id BIGINT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL
        )
        """
    )


def card():
    card_type = (db.get_setting("auto_card_type") or config.AUTO_CARD_TYPE or "").strip().upper()
    number = _digits(db.get_setting("auto_card_number") or config.AUTO_CARD_NUMBER)
    holder = (db.get_setting("auto_card_holder") or config.AUTO_CARD_HOLDER or "").strip()
    enabled = (db.get_setting("auto_enabled") or ("1" if config.AUTO_TOPUP_ENABLED else "0")) == "1"
    if not enabled or card_type not in CARD_TYPES or len(number) < 16:
        return None
    return {
        "type": card_type,
        "number": number,
        "pretty": group_card(number),
        "last4": number[-4:],
        "holder": holder,
        "bot": next(name for name, kind in SOURCE_BOTS.items() if kind == card_type),
    }


def set_card(admin_id, card_type, number, holder):
    card_type = str(card_type or "").strip().upper()
    number = _digits(number)
    holder = re.sub(r"\s+", " ", str(holder or "")).strip()[:64]
    if card_type not in CARD_TYPES:
        raise AutoPayError("Неизвестный тип карты")
    if not 16 <= len(number) <= 19:
        raise AutoPayError("Номер карты должен содержать 16 цифр")
    detected = detect_type(number)
    if detected and detected != card_type:
        raise AutoPayError(f"Этот номер относится к {detected}, а выбран {card_type}")
    db.set_setting("auto_card_type", card_type)
    db.set_setting("auto_card_number", number)
    db.set_setting("auto_card_holder", holder)
    db.set_setting("auto_enabled", "1")
    db.record_admin_action(admin_id, "auto_card_set", "auto_card", number[-4:], {"type": card_type, "holder": holder})
    _journal("💳 Avto to‘ldirish kartasi ulandi", lines=(
        f"Karta: {card_type} *{number[-4:]}",
        f"Egasi: {h(holder or '—')}",
        f"Kutilayotgan bot: @{config.AUTO_UZCARD_BOT if card_type == 'UZCARD' else config.AUTO_HUMO_BOT}",
        f"Admin: <code>{int(admin_id)}</code>",
    ))
    return card()


def disable_card(admin_id):
    db.set_setting("auto_enabled", "0")
    db.record_admin_action(admin_id, "auto_card_disable", "auto_card", "", {})
    _journal("🔌 Avto to‘ldirish o‘chirildi", lines=(f"Admin: <code>{int(admin_id)}</code>",))


def _expire_due(now_iso):
    return db.execute(
        """
        UPDATE auto_topups
        SET status = 'expired', closed_at = ?
        WHERE status = 'pending' AND expires_at <= ?
        """,
        (now_iso, now_iso),
    )


def sweep():
    now_iso = _iso(_utc())
    with db.transaction():
        _expire_due(now_iso)
        rows = db.fetchall(
            """
            SELECT * FROM auto_topups
            WHERE status = 'expired' AND notified = 0
            ORDER BY id
            LIMIT 200
            """
        )
        if rows:
            db.executemany(
                "UPDATE auto_topups SET notified = 1 WHERE id = ?",
                [(int(row["id"]),) for row in rows],
            )
    expired = [_row(row) for row in rows]
    for topup in expired:
        _journal("⏰ Vaqti tugadi — summa bo‘shatildi", topup)
    return expired


def _amount_taken(amount):
    return db.fetchone(
        "SELECT id FROM auto_topups WHERE status = 'pending' AND amount_uzs = ? LIMIT 1",
        (int(amount),),
    ) is not None


def _transfer_amount_taken(amount, now):
    grace_iso = _iso(now - timedelta(seconds=GRACE_SEC))
    return db.fetchone(
        """
        SELECT id FROM auto_topups
        WHERE transfer_amount_uzs = ?
          AND (status = 'pending' OR (status = 'expired' AND expires_at > ?))
        LIMIT 1
        """,
        (int(amount), grace_iso),
    ) is not None


def _make_transfer_amount(amount, now):
    # A small random suffix distinguishes otherwise identical bank transfers.
    # Check the grace window too, so a late bank notification cannot match a
    # newly-created request with the same transfer amount.
    for _ in range(200):
        candidate = int(amount) + secrets.randbelow(99) + 1
        if not _transfer_amount_taken(candidate, now):
            return candidate
    raise AutoPayError("Не удалось подобрать уникальную сумму. Попробуйте ещё раз.")


def suggestions(amount, limit=3):
    result = []
    for step in (100, 200, 300, 500, 700, 1000, 1500, 2000, -100, -200, -300, -500):
        candidate = int(amount) + step
        if candidate < config.TOPUP_MIN_UZS or candidate > config.TOPUP_MAX_UZS:
            continue
        if not _amount_taken(candidate):
            result.append(candidate)
        if len(result) >= limit:
            break
    return result


def public(topup):
    if not topup:
        return None
    expires = datetime.fromisoformat(str(topup["expires_at"]))
    left = max(0, int((expires - _utc()).total_seconds())) if topup["status"] == "pending" else 0
    return {
        "id": int(topup["id"]),
        "amount_uzs": int(topup["amount_uzs"]),
        "transfer_amount_uzs": int(
            topup["transfer_amount_uzs"]
            if topup.get("transfer_amount_uzs") is not None
            else topup["amount_uzs"]
        ),
        "card_type": topup["card_type"],
        "card_number": group_card(topup["card_number"]),
        "card_holder": topup["card_holder"],
        "status": topup["status"],
        "created_at": topup["created_at"],
        "expires_at": topup["expires_at"],
        "paid_at": topup.get("paid_at"),
        "seconds_left": left,
        "window_sec": WINDOW_SEC,
        "server_time": _iso(_utc()),
    }


def active(user_id):
    now_iso = _iso(_utc())
    with db.transaction():
        _expire_due(now_iso)
        row = db.fetchone(
            "SELECT * FROM auto_topups WHERE user_id = ? AND status = 'pending' ORDER BY id DESC LIMIT 1",
            (int(user_id),),
        )
    return _row(row)


def get(topup_id, user_id):
    now_iso = _iso(_utc())
    with db.transaction():
        _expire_due(now_iso)
        row = db.fetchone(
            "SELECT * FROM auto_topups WHERE id = ? AND user_id = ?",
            (int(topup_id), int(user_id)),
        )
    return _row(row)


def create(user_id, amount, channel="app", chat_id=None):
    user_id = int(user_id)
    amount = int(amount)
    if amount < config.TOPUP_MIN_UZS or amount > config.TOPUP_MAX_UZS:
        raise AutoPayError(f"Сумма должна быть от {config.TOPUP_MIN_UZS} до {config.TOPUP_MAX_UZS} сум")
    target = card()
    if not target:
        raise AutoPayError("Автопополнение временно недоступно. Воспользуйтесь пополнением с чеком.")
    now = _utc()
    now_iso = _iso(now)
    try:
        with db.transaction():
            _expire_due(now_iso)
            mine = db.fetchone(
                "SELECT * FROM auto_topups WHERE user_id = ? AND status = 'pending' ORDER BY id DESC LIMIT 1",
                (user_id,),
            )
            if mine:
                raise ActiveExists(_row(mine))
            if _amount_taken(amount):
                raise AmountBusy(amount, [])
            transfer_amount = _make_transfer_amount(amount, now)
            cursor = db.execute(
                """
                INSERT INTO auto_topups (
                    user_id, amount_uzs, transfer_amount_uzs,
                    card_type, card_number, card_last4,
                    card_holder, status, channel, chat_id, created_at, expires_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?)
                """,
                (
                    user_id,
                    amount,
                    transfer_amount,
                    target["type"],
                    target["number"],
                    target["last4"],
                    target["holder"],
                    channel,
                    chat_id,
                    now_iso,
                    _iso(now + timedelta(seconds=WINDOW_SEC)),
                ),
            )
            topup_id = int(cursor.lastrowid)
            row = db.fetchone("SELECT * FROM auto_topups WHERE id = ?", (topup_id,))
    except AmountBusy as busy:
        busy.suggestions = suggestions(amount)
        _busy_journal(user_id, amount, channel, busy.suggestions)
        raise
    except INTEGRITY_ERRORS:
        busy = AmountBusy(amount, suggestions(amount))
        _busy_journal(user_id, amount, channel, busy.suggestions)
        raise busy
    logger.info("Автопополнение #%s создано: user=%s amount=%s", topup_id, user_id, amount)
    created = _row(row)
    _journal("🆕 Yangi avto to‘ldirish arizasi", created, (f"Muddat: {_clock(created['expires_at'])} gacha",))
    return created


def _busy_journal(user_id, amount, channel, offered):
    _journal("⛔ Summa band — boshqa summa so‘raldi", lines=(
        f"Foydalanuvchi: {_who(user_id)} · {h(channel)}",
        f"Summa: <b>{_money(amount)}</b>",
        f"Taklif: {', '.join(_money(value) for value in offered) or '—'}",
    ))


def bind_message(topup_id, chat_id, message_id):
    db.execute(
        "UPDATE auto_topups SET chat_id = ?, message_id = ? WHERE id = ?",
        (int(chat_id), int(message_id), int(topup_id)),
    )


def cancel(topup_id, user_id):
    now_iso = _iso(_utc())
    with db.transaction():
        _expire_due(now_iso)
        cursor = db.execute(
            """
            UPDATE auto_topups
            SET status = 'cancelled', closed_at = ?, notified = 1
            WHERE id = ? AND user_id = ? AND status = 'pending'
            """,
            (now_iso, int(topup_id), int(user_id)),
        )
        row = db.fetchone(
            "SELECT * FROM auto_topups WHERE id = ? AND user_id = ?",
            (int(topup_id), int(user_id)),
        )
    if row is None:
        raise AutoPayError("Заявка не найдена")
    closed = _row(row)
    if cursor.rowcount == 1:
        _journal("↩️ Foydalanuvchi bekor qildi — summa bo‘shatildi", closed)
    return closed


def source_type(username):
    return SOURCE_BOTS.get(str(username or "").strip().lstrip("@").lower(), "")


def _clean_amount(raw):
    text = re.sub(r"[\s  ']", "", str(raw or "")).rstrip(".,")
    text = re.sub(r"[.,]\d{1,2}$", "", text)
    digits = re.sub(r"\D", "", text)
    return int(digits) if digits else 0


def parse(text):
    body = str(text or "")
    amount = 0
    match = AMOUNT_PLUS.search(body)
    if match:
        amount = _clean_amount(match.group(1))
    elif "➖" not in body:
        word = CREDIT_WORD.search(body)
        money = MONEY.search(body, word.end()) if word else None
        if money:
            amount = _clean_amount(money.group(1))
    if amount <= 0:
        return None
    last4 = ""
    line = CARD_LINE.search(body)
    scope = line.group(0) if line else body
    masked = CARD_MASK.search(scope)
    if masked:
        last4 = masked.group(1)
    elif line:
        found = DIGITS4.findall(scope)
        last4 = found[-1] if found else ""
    return {"amount": amount, "last4": last4}


def remember_connection(connection_id, owner_id, enabled):
    db.execute(
        """
        INSERT INTO business_connections (connection_id, owner_id, enabled, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(connection_id) DO UPDATE SET
            owner_id = excluded.owner_id,
            enabled = excluded.enabled,
            updated_at = excluded.updated_at
        """,
        (str(connection_id), int(owner_id), int(bool(enabled)), _iso(_utc())),
    )


def connection_owner(connection_id):
    row = db.fetchone(
        "SELECT owner_id, enabled FROM business_connections WHERE connection_id = ?",
        (str(connection_id),),
    )
    if row is None:
        return None
    return {"owner_id": int(row["owner_id"]), "enabled": bool(int(row["enabled"]))}


def _find(amount, card_type, last4, now):
    now_iso = _iso(now)
    grace_iso = _iso(now - timedelta(seconds=GRACE_SEC))
    card_rule = " AND card_last4 = ?" if last4 else ""
    tail = (last4,) if last4 else ()
    row = db.fetchone(
        f"""
        SELECT * FROM auto_topups
        WHERE status = 'pending' AND transfer_amount_uzs = ? AND card_type = ?
          AND expires_at > ?{card_rule}
        ORDER BY id LIMIT 1
        """,
        (amount, card_type, now_iso, *tail),
    )
    if row is not None:
        return row
    return db.fetchone(
        f"""
        SELECT * FROM auto_topups
        WHERE status IN ('pending', 'expired') AND transfer_amount_uzs = ? AND card_type = ?
          AND expires_at <= ? AND expires_at > ?{card_rule}
        ORDER BY expires_at DESC LIMIT 1
        """,
        (amount, card_type, now_iso, grace_iso, *tail),
    )


def _credit(topup, event_key, now_iso):
    topup_id = int(topup["id"])
    user_id = int(topup["user_id"])
    amount = int(topup["amount_uzs"])
    claimed = db.execute(
        """
        UPDATE auto_topups
        SET status = 'paid', paid_at = ?, closed_at = ?, event_key = ?, notified = 1
        WHERE id = ? AND status IN ('pending', 'expired')
        """,
        (now_iso, now_iso, event_key, topup_id),
    )
    if claimed.rowcount != 1:
        return None
    db.execute(
        "INSERT OR IGNORE INTO wallets (user_id, balance_uzs, bonus_uzs, updated_at) VALUES (?, 0, 0, ?)",
        (user_id, now_iso),
    )
    wallet = db.fetchone("SELECT * FROM wallets WHERE user_id = ?", (user_id,))
    balance_after = int(wallet["balance_uzs"]) + amount
    bonus_after = int(wallet["bonus_uzs"])
    db.execute(
        "UPDATE wallets SET balance_uzs = ?, updated_at = ? WHERE user_id = ?",
        (balance_after, now_iso, user_id),
    )
    db.execute(
        """
        INSERT INTO wallet_transactions (
            user_id, transaction_type, amount_uzs, balance_delta, bonus_delta,
            balance_after, bonus_after, reference_type, reference_id, description, created_at
        )
        VALUES (?, 'topup', ?, ?, 0, ?, ?, 'auto_topup', ?, ?, ?)
        """,
        (
            user_id,
            amount,
            amount,
            balance_after,
            bonus_after,
            str(topup_id),
            f"Автопополнение #{topup_id}",
            now_iso,
        ),
    )
    paid = _row(db.fetchone("SELECT * FROM auto_topups WHERE id = ?", (topup_id,)))
    paid["balance_after"] = balance_after
    return paid


def _known_card(source, last4, target):
    if target and target["type"] == source and (not last4 or last4 == target["last4"]):
        return True
    if not last4:
        return False
    return db.fetchone(
        "SELECT id FROM auto_topups WHERE card_type = ? AND card_last4 = ? LIMIT 1",
        (source, last4),
    ) is not None


def settle(source, amount, last4, event_key):
    """
    Безопасный режим: уведомление банка регистрируется, но само по себе
    не является достаточным подтверждением конкретного платежа.

    До подключения проверенного банковского идентификатора транзакции
    автоматическое зачисление отключено. Баланс изменяется только через
    существующий процесс ручного подтверждения администратора.
    """
    now_iso = _iso(_utc())
    with db.transaction():
        fresh = db.execute(
            """
            INSERT OR IGNORE INTO auto_payment_events (
                event_key, source_type, amount_uzs, card_last4, result, created_at
            )
            VALUES (?, ?, ?, ?, 'manual_review', ?)
            """,
            (event_key, source, int(amount), last4 or "", now_iso),
        )
        if fresh.rowcount != 1:
            return {"result": "duplicate"}

    logger.warning(
        "Автоплатёж требует ручной проверки: source=%s amount=%s last4=%s",
        source, amount, last4 or "????",
    )
    _journal("⚠️ Поступление требует ручной проверки", lines=(
        f"Источник: @{config.AUTO_UZCARD_BOT if source == 'UZCARD' else config.AUTO_HUMO_BOT}",
        f"Сумма: <b>{_money(amount)}</b>",
        f"Карта: *{h(last4 or '????')}",
        "Баланс автоматически не изменён.",
    ))
    return {"result": "manual_review"}


def stats():
    row = db.fetchone(
        """
        SELECT
            SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN status = 'paid' THEN 1 ELSE 0 END) AS paid,
            SUM(CASE WHEN status = 'paid' THEN amount_uzs ELSE 0 END) AS paid_uzs
        FROM auto_topups
        """
    )
    return {
        "pending": int(row["pending"] or 0) if row else 0,
        "paid": int(row["paid"] or 0) if row else 0,
        "paid_uzs": int(row["paid_uzs"] or 0) if row else 0,
  }