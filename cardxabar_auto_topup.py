import hashlib
import logging
import re
from datetime import datetime, timezone
from typing import Any, Callable, Optional
import requests

logger = logging.getLogger(__name__)

EXPENSE_PATTERN = re.compile(
    r"(?:списание|оплата|покупка|снятие|комиссия|yechildi|to'lov|xarid)",
    re.IGNORECASE,
)
DEPOSIT_PATTERN = re.compile(
    r"(?:пополнение|зачислен|приход|поступил|перевод|kirim|tushum|o'tkazma)",
    re.IGNORECASE,
)
AMOUNT_PATTERN = re.compile(
    r"(?:\+|на\s+сумму\s*|сумма[:\s]*|kirim[:\s]*)?(\d[\d\s,]*)(?:[.,]\d{1,2})?\s*(?:uzs|сум|сўм|so'm)",
    re.IGNORECASE,
)
CARD_LAST4_PATTERN = re.compile(r"\*(\d{4})\b")


def parse_cardxabar_deposit(text: str) -> Optional[dict[str, Any]]:
    """
    Разбирает текст уведомления CardXabarBot.
    Возвращает словарь с суммой в UZS и опционально 4 цифрами карты,
    либо None, если это не входящее пополнение.
    """
    clean_text = (text or "").strip()
    if not clean_text:
        return None

    if EXPENSE_PATTERN.search(clean_text):
        return None

    if not DEPOSIT_PATTERN.search(clean_text):
        return None

    match = AMOUNT_PATTERN.search(clean_text)
    if not match:
        return None

    digits = re.sub(r"[^\d]", "", match.group(1))
    if not digits:
        return None

    amount_uzs = int(digits)
    if amount_uzs <= 0:
        return None

    card_match = CARD_LAST4_PATTERN.search(clean_text)
    card_last4 = card_match.group(1) if card_match else None

    return {
        "amount_uzs": amount_uzs,
        "card_last4": card_last4,
    }


def _send_tg_message(bot_token: str, chat_id: str | int, text: str) -> None:
    if not bot_token or not chat_id:
        return
    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
            },
            timeout=8,
        )
        if not resp.ok:
            logger.warning("Telegram sendMessage failed (%s): %s", resp.status_code, resp.text[:300])
    except Exception as exc:
        logger.warning("Telegram sendMessage error: %s", exc)


def ensure_cardxabar_tables(get_conn: Callable[[], Any]) -> None:
    """
    Создаёт только таблицу входящих событий для идемпотентности.
    Не трогает существующие таблицы пользователей, заявок и балансов.
    """
    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS cardxabar_incoming_events (
                        id BIGSERIAL PRIMARY KEY,
                        external_event_id VARCHAR(128) NOT NULL UNIQUE,
                        amount_uzs BIGINT NOT NULL,
                        card_last4 VARCHAR(4),
                        raw_text TEXT NOT NULL,
                        matched_request_id BIGINT,
                        status VARCHAR(24) NOT NULL DEFAULT 'unmatched',
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
    finally:
        conn.close()


def process_business_update(
    update: dict[str, Any],
    get_conn: Callable[[], Any],
    bot_token: str,
    log_channel_id: str | int,
    pending_table: str = "topup_requests",
    user_balance_column: str = "balance_uzs",
) -> dict[str, Any]:
    """
    Обрабатывает обновления Telegram Business (`business_connection` и `business_message`).
    Подстрой имена колонок/таблицы в SQL ниже под точную схему твоей БД.
    """
    if "business_connection" in update:
        return {"ok": True, "event": "business_connection"}

    biz_msg = update.get("business_message")
    if not isinstance(biz_msg, dict):
        return {"ok": True, "ignored": "not_business_message"}

    text = str(biz_msg.get("text") or "").strip()
    if not text:
        return {"ok": True, "ignored": "empty_text"}

    sender = biz_msg.get("from") or {}
    sender_username = str(sender.get("username") or "").strip().lower()
    if sender_username != "cardxabarbot":
        return {"ok": True, "ignored": "not_cardxabarbot"}

    parsed = parse_cardxabar_deposit(text)
    if not parsed:
        return {"ok": True, "ignored": "not_deposit_or_no_amount"}

    amount_uzs = parsed["amount_uzs"]
    card_last4 = parsed["card_last4"]
    business_connection_id = str(biz_msg.get("business_connection_id") or "")
    message_id = int(biz_msg.get("message_id") or 0)
    msg_date = int(biz_msg.get("date") or 0)

    external_event_id = hashlib.sha256(
        f"{business_connection_id}:{message_id}:{msg_date}:{amount_uzs}:{text}".encode("utf-8")
    ).hexdigest()

    now_utc = datetime.now(timezone.utc)
    notify_user_id: Optional[int] = None
    notify_credited_amount: Optional[int] = None
    notify_new_balance: Optional[int] = None
    notify_request_id: Optional[int] = None
    unmatched_alert = False
    result_status = "unmatched"

    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                # 1. Идемпотентная регистрация события
                cur.execute(
                    """
                    INSERT INTO cardxabar_incoming_events
                        (external_event_id, amount_uzs, card_last4, raw_text, status)
                    VALUES (%s, %s, %s, %s, 'unmatched')
                    ON CONFLICT (external_event_id) DO NOTHING
                    RETURNING id
                    """,
                    (external_event_id, amount_uzs, card_last4, text),
                )
                inserted = cur.fetchone()
                if not inserted:
                    return {"ok": True, "status": "duplicate"}

                event_id = inserted[0] if not isinstance(inserted, dict) else inserted["id"]

                # 2. Поиск самой ранней активной заявки pending на точную сумму
                # При необходимости добавь в WHERE проверку метода/статуса под свою таблицу topup_requests
                cur.execute(
                    f"""
                    SELECT id, user_id, amount_uzs
                    FROM {pending_table}
                    WHERE amount_uzs = %s
                      AND status = 'pending'
                      AND expires_at > %s
                    ORDER BY created_at ASC, id ASC
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1
                    """,
                    (amount_uzs, now_utc),
                )
                req_row = cur.fetchone()

                if not req_row:
                    unmatched_alert = True
                    result_status = "unmatched"
                else:
                    request_id = req_row[0] if not isinstance(req_row, dict) else req_row["id"]
                    user_id = req_row[1] if not isinstance(req_row, dict) else req_row["user_id"]
                    req_amount = req_row[2] if not isinstance(req_row, dict) else req_row["amount_uzs"]

                    # 3. Переводим заявку в оплаченную
                    cur.execute(
                        f"""
                        UPDATE {pending_table}
                        SET status = 'paid', paid_at = %s
                        WHERE id = %s AND status = 'pending'
                        RETURNING id
                        """,
                        (now_utc, request_id),
                    )
                    updated_req = cur.fetchone()
                    if updated_req:
                        # 4. Атомарно увеличиваем баланс пользователя
                        cur.execute(
                            f"""
                            UPDATE users
                            SET {user_balance_column} = {user_balance_column} + %s
                            WHERE id = %s
                            RETURNING {user_balance_column}
                            """,
                            (req_amount, user_id),
                        )
                        bal_row = cur.fetchone()
                        if bal_row:
                            new_balance = (
                                bal_row[0]
                                if not isinstance(bal_row, dict)
                                else bal_row[user_balance_column]
                            )
                            cur.execute(
                                """
                                UPDATE cardxabar_incoming_events
                                SET status = 'credited', matched_request_id = %s
                                WHERE id = %s
                                """,
                                (request_id, event_id),
                            )
                            result_status = "credited"
                            notify_user_id = int(user_id)
                            notify_credited_amount = int(req_amount)
                            notify_new_balance = int(new_balance)
                            notify_request_id = int(request_id)
    finally:
        conn.close()

    # Уведомления отправляем уже после фиксации транзакции в БД
    safe_preview = text[:350].replace("<", "&lt;").replace(">", "&gt;")
    card_info = f"\nКарта: <code>*{card_last4}</code>" if card_last4 else ""

    if result_status == "credited" and notify_user_id is not None:
        _send_tg_message(
            bot_token,
            notify_user_id,
            f"✅ Баланс пополнен на <b>{notify_credited_amount:,} сум</b>!\n"
            f"Текущий баланс: <b>{notify_new_balance:,} сум</b>",
        )
        _send_tg_message(
            bot_token,
            log_channel_id,
            f"💳 <b>Автооплата зачислена (CardXabar)</b>\n"
            f"Заявка: <code>#{notify_request_id}</code>\n"
            f"Пользователь: <code>{notify_user_id}</code>\n"
            f"Сумма: <b>{notify_credited_amount:,} сум</b>{card_info}\n"
            f"Новый баланс: <b>{notify_new_balance:,} сум</b>",
        )
    elif unmatched_alert:
        _send_tg_message(
            bot_token,
            log_channel_id,
            f"⚠️ <b>Перевод без активной заявки (CardXabar)</b>\n"
            f"Сумма: <b>{amount_uzs:,} сум</b>{card_info}\n"
            f"Текст: <code>{safe_preview}</code>",
        )

    return {"ok": True, "status": result_status, "amount_uzs": amount_uzs}