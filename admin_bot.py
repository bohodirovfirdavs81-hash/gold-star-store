import html
import hmac
import logging
import time

import telebot
from telebot import types

import config
import database as db
import admin as admin_service
import payments
import paystars

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("goldstar.admin_bot")

# Login approvals are intentionally kept in process memory. A restart clears
# all sessions and pending requests, so users must authenticate again.
LOGIN_TTL_SECONDS = 300
MAX_PASSWORD_ATTEMPTS = 5
login_sessions = set()
pending_logins = {}
password_attempts = {}

if not config.ADMIN_BOT_TOKEN:
    raise RuntimeError("ADMIN_BOT_TOKEN не задан в настройках")

bot = telebot.TeleBot(
    config.ADMIN_BOT_TOKEN,
    parse_mode="HTML",
    threaded=True,
    num_threads=4,
)


def allowed(user_id):
    uid = int(user_id or 0)
    return (
        uid == config.ADMIN_OWNER_ID
        or (admin_service.is_admin(uid) and uid in login_sessions)
    )


def request_login(message):
    uid = int(message.from_user.id)
    if not admin_service.is_admin(uid):
        bot.send_message(message.chat.id, "⛔ Ваш Telegram ID не добавлен в список ADMIN_IDS.")
        return

    if not config.ADMIN_OWNER_ID or config.ADMIN_OWNER_ID not in config.ADMIN_IDS:
        bot.send_message(message.chat.id, "⚠️ Владелец не настроен правильно. Проверь ADMIN_OWNER_ID и ADMIN_IDS.")
        logger.error("ADMIN_OWNER_ID must be included in ADMIN_IDS")
        return

    if not config.ADMIN_BOT_PASSWORD:
        bot.send_message(message.chat.id, "⚠️ Не задан ADMIN_BOT_PASSWORD в EthioDeploy.")
        return

    bot.send_message(message.chat.id, "🔐 Введите пароль для запроса доступа к Gold Star Admin.")


def submit_password(message):
    uid = int(message.from_user.id)
    now = time.time()
    attempts, started = password_attempts.get(uid, (0, now))
    if now - started > 600:
        attempts, started = 0, now

    # Remove the password message from the chat where Telegram permits it.
    try:
        bot.delete_message(message.chat.id, message.message_id)
    except Exception:
        pass

    if not admin_service.is_admin(uid):
        bot.send_message(message.chat.id, "⛔ Ваш Telegram ID не имеет права запрашивать доступ.")
        return

    if attempts >= MAX_PASSWORD_ATTEMPTS:
        bot.send_message(message.chat.id, "⛔ Слишком много попыток. Попробуйте через 10 минут.")
        return

    if not hmac.compare_digest(str(message.text or "").strip(), config.ADMIN_BOT_PASSWORD):
        password_attempts[uid] = (attempts + 1, started)
        bot.send_message(message.chat.id, "❌ Неверный пароль. Попробуйте ещё раз командой /start.")
        return

    password_attempts.pop(uid, None)
    expires_at = now + LOGIN_TTL_SECONDS
    pending_logins[uid] = {
        "chat_id": int(message.chat.id),
        "expires_at": expires_at,
        "username": str(message.from_user.username or ""),
        "name": " ".join(x for x in [
            str(message.from_user.first_name or ""),
            str(message.from_user.last_name or ""),
        ] if x).strip(),
    }

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton("✅ Принять вход", callback_data=f"login:approve:{uid}"),
        types.InlineKeyboardButton("❌ Отказать", callback_data=f"login:deny:{uid}"),
    )
    owner_text = (
        "🔐 <b>Запрос на вход в Gold Star Admin</b>\n\n"
        f"Имя: {html.escape(pending_logins[uid]['name'] or '—')}\n"
        f"Username: @{html.escape(pending_logins[uid]['username']) if pending_logins[uid]['username'] else '—'}\n"
        f"Telegram ID: <code>{uid}</code>\n"
        "Пароль введён правильно. Запрос действует 5 минут."
    )
    try:
        bot.send_message(config.ADMIN_OWNER_ID, owner_text, reply_markup=markup)
    except Exception:
        logger.exception("Не удалось отправить запрос владельцу")
        pending_logins.pop(uid, None)
        bot.send_message(message.chat.id, "⚠️ Не удалось отправить запрос владельцу. Попробуйте позже.")
        return

    bot.send_message(message.chat.id, "⏳ Пароль верный. Запрос отправлен владельцу. Дождитесь решения.")


@bot.callback_query_handler(func=lambda c: str(c.data or "").startswith("login:"))
def login_decision(call):
    if int(call.from_user.id) != int(config.ADMIN_OWNER_ID or 0):
        bot.answer_callback_query(call.id, "Только владелец может решать запросы.", show_alert=True)
        return

    parts = str(call.data or "").split(":")
    if len(parts) != 3 or parts[1] not in {"approve", "deny"}:
        bot.answer_callback_query(call.id, "Некорректный запрос.", show_alert=True)
        return

    try:
        target_id = int(parts[2])
    except ValueError:
        bot.answer_callback_query(call.id, "Некорректный Telegram ID.", show_alert=True)
        return

    pending = pending_logins.get(target_id)
    if not pending or pending["expires_at"] < time.time():
        pending_logins.pop(target_id, None)
        bot.answer_callback_query(call.id, "Запрос истёк или уже обработан.", show_alert=True)
        try:
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
        except Exception:
            pass
        return

    pending_logins.pop(target_id, None)
    if parts[1] == "approve":
        login_sessions.add(target_id)
        decision = "✅ Вход принят. Доступ к админ-панели открыт."
        owner_result = f"✅ Запрос пользователя <code>{target_id}</code> принят."
    else:
        login_sessions.discard(target_id)
        decision = "❌ Владелец отказал во входе."
        owner_result = f"❌ Запрос пользователя <code>{target_id}</code> отклонён."

    bot.answer_callback_query(call.id, "Решение сохранено.")
    try:
        bot.edit_message_text(owner_result, call.message.chat.id, call.message.message_id)
    except Exception:
        pass
    try:
        bot.send_message(pending["chat_id"], decision)
        if parts[1] == "approve":
            send_home(pending["chat_id"])
    except Exception:
        logger.exception("Не удалось уведомить пользователя о решении")


def guard(message_or_call):
    user_id = message_or_call.from_user.id
    if not allowed(user_id):
        if hasattr(message_or_call, "message"):
            bot.answer_callback_query(
                message_or_call.id,
                "Доступ запрещён",
                show_alert=True,
            )
        else:
            bot.send_message(
                message_or_call.chat.id,
                "⛔ У вас нет доступа к панели администратора.",
            )
        return False
    return True


def menu_markup():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton("📊 Статистика", callback_data="adm_menu:stats"),
        types.InlineKeyboardButton("💳 Пополнения", callback_data="adm_menu:topups"),
    )
    markup.row(
        types.InlineKeyboardButton("📦 Заказы", callback_data="adm_menu:orders"),
        types.InlineKeyboardButton("👥 Пользователи", callback_data="adm_menu:users"),
    )
    markup.row(
        types.InlineKeyboardButton("⭐ PayStars — баланс и каталог", callback_data="adm_menu:paystars"),
    )
    return markup


def send_home(chat_id):
    bot.send_message(
        chat_id,
        "<b>⭐ Gold Star — панель администратора</b>\n\nВыберите раздел:",
        reply_markup=menu_markup(),
    )


def show_paystars(chat_id):
    """Display provider account balance and gift catalog using GET-only calls."""
    try:
        account_data = paystars.account()
        user_data = account_data.get("user") if isinstance(account_data.get("user"), dict) else {}
        balances = account_data.get("balances") if isinstance(account_data.get("balances"), dict) else {}
        usd_balance = balances.get("USD", "не указан")
        currency = html.escape(str(account_data.get("currency_pref") or "USD"))
        telegram_id = user_data.get("telegram_id")
        account_lines = [
            "<b>⭐ PayStars — состояние подключения</b>",
            "Подключение: <b>успешно</b>",
            f"Баланс USD: <b>{html.escape(str(usd_balance))} USD</b>",
            f"Валюта аккаунта: <b>{currency}</b>",
        ]
        if telegram_id is not None:
            account_lines.append(f"Telegram ID аккаунта: <code>{html.escape(str(telegram_id))}</code>")
    except paystars.PayStarsError as exc:
        bot.send_message(
            chat_id,
            "<b>⭐ PayStars</b>\nНе удалось проверить аккаунт: "
            + html.escape(str(exc)),
            reply_markup=menu_markup(),
        )
        return

    try:
        market = paystars.market_config()
        market_enabled = bool(market.get("enabled"))
        markup_pct = market.get("markup_pct")
        account_lines.extend([
            "",
            "<b>Каталог подарков</b>",
            "Статус рынка: " + ("<b>включён</b>" if market_enabled else "<b>выключен</b>"),
        ])
        if markup_pct is not None:
            account_lines.append(f"Наценка рынка поставщика: <b>{html.escape(str(markup_pct))}%</b>")
    except paystars.PayStarsError as exc:
        account_lines.extend(["", "Настройки каталога: " + html.escape(str(exc))])
        market_enabled = False

    try:
        catalog = paystars.market_gifts(limit=12, sort="price_asc")
        items = catalog.get("items") if isinstance(catalog.get("items"), list) else []
        if not items:
            account_lines.append("Подарки в каталоге не найдены.")
        else:
            for item in items[:12]:
                if not isinstance(item, dict):
                    continue
                name = html.escape(str(item.get("name") or "Подарок"))
                price = html.escape(str(item.get("price_usd") or "—"))
                number = item.get("num")
                suffix = f" №{html.escape(str(number))}" if number is not None else ""
                account_lines.append(f"• {name}{suffix} — <b>{price} USD</b>")
    except paystars.PayStarsError as exc:
        account_lines.append("Не удалось загрузить каталог: " + html.escape(str(exc)))

    account_lines.extend([
        "",
        "<i>Режим только для просмотра: покупки, переводы и пополнение через эту панель не выполняются.</i>",
    ])
    bot.send_message(chat_id, "\n".join(account_lines), reply_markup=menu_markup())


def format_topup(row):
    user = db.get_user(int(row["user_id"])) or {}
    username = str(user.get("username") or "").strip()
    name = " ".join(
        x for x in [str(user.get("first_name") or ""), str(user.get("last_name") or "")]
        if x
    ).strip()
    return (
        f"<b>Пополнение #{int(row['id'])}</b>\n"
        f"Пользователь: {name or '—'}"
        f"{' (@' + username + ')' if username else ''}\n"
        f"Telegram ID: <code>{int(row['user_id'])}</code>\n"
        f"Сумма: <b>{int(row['amount_uzs']):,} сум</b>\n"
        f"Статус: {row['status']}"
    ).replace(",", " ")


def show_topups(chat_id, admin_id):
    rows = admin_service.get_topups(admin_id, status="pending", limit=15)
    if not rows:
        bot.send_message(chat_id, "✅ Нет ожидающих пополнений.", reply_markup=menu_markup())
        return
    bot.send_message(chat_id, f"💳 <b>Ожидающие пополнения: {len(rows)}</b>")
    for row in rows:
        text = format_topup(row)
        markup = types.InlineKeyboardMarkup()
        if row.get("receipt_file_id"):
            markup.row(
                types.InlineKeyboardButton("✅ Подтвердить", callback_data=f"adm_action:topup:approve:{int(row['id'])}"),
                types.InlineKeyboardButton("❌ Отклонить", callback_data=f"adm_action:topup:reject:{int(row['id'])}"),
            )
            try:
                bot.send_photo(
                    chat_id,
                    row["receipt_file_id"],
                    caption=text,
                    reply_markup=markup,
                )
                continue
            except Exception:
                logger.exception("Не удалось показать чек пополнения")
        bot.send_message(chat_id, text + "\n\nЧек ещё не приложен.")


def show_orders(chat_id, admin_id):
    rows = admin_service.get_orders(admin_id, limit=15, status="pending")
    rows += admin_service.get_orders(admin_id, limit=15, status="processing")
    if not rows:
        bot.send_message(chat_id, "✅ Нет заказов, ожидающих обработки.", reply_markup=menu_markup())
        return
    bot.send_message(chat_id, f"📦 <b>Заказы в работе: {len(rows)}</b>")
    for row in rows:
        total = int(row.get("total_price_uzs") or 0)
        text = (
            f"<b>Заказ #{int(row['id'])}</b>\n"
            f"Пользователь: <code>{int(row['user_id'])}</code>\n"
            f"Товар: {html.escape(str(row.get('product_title') or '—'))}\n"
            f"Получатель: {html.escape(str(row.get('recipient') or '—'))}\n"
            f"Сумма: <b>{total:,} сум</b>\n"
            f"Статус: {row['status']}"
        ).replace(",", " ")
        markup = types.InlineKeyboardMarkup()
        markup.row(
            types.InlineKeyboardButton("✅ Выполнено", callback_data=f"adm_action:order:deliver:{int(row['id'])}"),
            types.InlineKeyboardButton("↩️ Возврат", callback_data=f"adm_action:order:reject:{int(row['id'])}"),
        )
        bot.send_message(chat_id, text, reply_markup=markup)


@bot.message_handler(commands=["start", "admin"])
def start(message):
    uid = int(message.from_user.id)
    if allowed(uid):
        send_home(message.chat.id)
        return
    request_login(message)


@bot.message_handler(commands=["logout"])
def logout(message):
    login_sessions.discard(int(message.from_user.id))
    bot.send_message(message.chat.id, "Вы вышли из админ-панели. Для нового входа отправьте /start.")


@bot.message_handler(
    func=lambda m: bool(m.text)
    and not str(m.text).startswith("/")
    and admin_service.is_admin(m.from_user.id)
    and int(m.from_user.id) not in login_sessions
)
def password_message(message):
    submit_password(message)


@bot.message_handler(commands=["stats"])
def stats_command(message):
    if not guard(message):
        return
    show_stats(message.chat.id, message.from_user.id)


def show_stats(chat_id, admin_id):
    s = admin_service.get_stats(admin_id)
    text = (
        "<b>📊 Статистика Gold Star</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"Пользователей: <b>{s['users']:,}</b>\n"
        f"Активных товаров: <b>{s['products']:,}</b>\n"
        f"Пополнений ожидает: <b>{s['pending_topups']:,}</b>\n"
        f"Заказов в работе: <b>{s['pending_orders']:,}</b>\n"
        f"Выполнено заказов: <b>{s['paid_orders']:,}</b>\n"
        f"Пополнено всего: <b>{s['approved_topups_uzs']:,} сум</b>\n"
        f"Баланс кошельков: <b>{s['wallet_balance_uzs']:,} сум</b>\n"
        f"Бонусные балансы: <b>{s['wallet_bonus_uzs']:,} сум</b>"
    ).replace(",", " ")
    bot.send_message(chat_id, text, reply_markup=menu_markup())


@bot.message_handler(func=lambda m: bool(m.text) and m.text.strip().isdigit())
def user_lookup(message):
    if not guard(message):
        return
    user_id = int(message.text.strip())
    user = db.get_user(user_id)
    wallet = db.get_wallet(user_id)
    if not user:
        bot.send_message(message.chat.id, "Пользователь не найден.")
        return
    username = str(user.get("username") or "")
    balance = int(wallet.get("balance_uzs") or 0) if wallet else 0
    bonus = int(wallet.get("bonus_uzs") or 0) if wallet else 0
    bot.send_message(
        message.chat.id,
        "<b>👤 Пользователь</b>\n"
        f"ID: <code>{user_id}</code>\n"
        f"Имя: {html.escape(str(user.get('first_name') or '—'))}\n"
        f"Username: @{html.escape(username) if username else '—'}\n"
        f"Баланс: <b>{balance:,} сум</b>\n"
        f"Бонусы: <b>{bonus:,} сум</b>".replace(",", " "),
    )


@bot.callback_query_handler(func=lambda c: str(c.data or "").startswith("adm_menu:"))
def menu_callback(call):
    if not guard(call):
        return
    section = call.data.split(":", 1)[1]
    bot.answer_callback_query(call.id)
    try:
        if section == "stats":
            show_stats(call.message.chat.id, call.from_user.id)
        elif section == "topups":
            show_topups(call.message.chat.id, call.from_user.id)
        elif section == "orders":
            show_orders(call.message.chat.id, call.from_user.id)
        elif section == "users":
            bot.send_message(
                call.message.chat.id,
                "👥 Отправьте Telegram ID пользователя, чтобы посмотреть его профиль и баланс.",
            )
        elif section == "paystars":
            show_paystars(call.message.chat.id)
    except Exception as exc:
        logger.exception("Admin menu error")
        bot.send_message(call.message.chat.id, f"Не удалось открыть раздел: {html.escape(str(exc))}")



@bot.callback_query_handler(func=lambda c: str(c.data or "").startswith("adm:"))
def legacy_admin_callback(call):
    if not guard(call):
        return
    parts = str(call.data or "").split(":")
    if len(parts) != 4:
        bot.answer_callback_query(call.id, "Некорректная команда", show_alert=True)
        return
    _, kind, action, raw_id = parts
    try:
        item_id = int(raw_id)
        admin_id = int(call.from_user.id)
        if kind == "topup" and action == "approve":
            admin_service.approve_topup(admin_id, item_id)
            bot.answer_callback_query(call.id, "Пополнение подтверждено")
            bot.edit_message_caption("✅ Пополнение подтверждено.", call.message.chat.id, call.message.message_id)
        elif kind == "topup" and action == "reject":
            admin_service.reject_topup(admin_id, item_id)
            bot.answer_callback_query(call.id, "Заявка отклонена")
            bot.edit_message_caption("❌ Пополнение отклонено.", call.message.chat.id, call.message.message_id)
        elif kind == "order" and action == "deliver":
            admin_service.change_order_status(admin_id, item_id, "delivered", "Выдано через Gold Star Admin")
            bot.answer_callback_query(call.id, "Заказ выполнен")
            bot.edit_message_text("✅ Заказ выполнен.", call.message.chat.id, call.message.message_id)
        elif kind == "order" and action == "cancel":
            admin_service.change_order_status(admin_id, item_id, "rejected", "Возврат через Gold Star Admin")
            bot.answer_callback_query(call.id, "Возврат выполнен")
            bot.edit_message_text("↩️ Заказ отменён, возврат выполнен.", call.message.chat.id, call.message.message_id)
        else:
            bot.answer_callback_query(call.id, "Неизвестное действие", show_alert=True)
    except Exception as exc:
        logger.exception("Legacy admin action failed")
        bot.answer_callback_query(call.id, str(exc)[:180], show_alert=True)


@bot.callback_query_handler(func=lambda c: str(c.data or "").startswith("adm_action:"))
def action_callback(call):
    if not guard(call):
        return
    parts = call.data.split(":")
    if len(parts) != 4:
        bot.answer_callback_query(call.id, "Некорректная команда", show_alert=True)
        return
    _, kind, action, raw_id = parts
    try:
        item_id = int(raw_id)
        admin_id = int(call.from_user.id)
        if kind == "topup" and action == "approve":
            result = admin_service.approve_topup(admin_id, item_id)
            bot.answer_callback_query(call.id, "Пополнение подтверждено")
            bot.edit_message_caption(
                "✅ Пополнение подтверждено.",
                call.message.chat.id,
                call.message.message_id,
            ) if call.message.content_type == "photo" else bot.edit_message_text(
                "✅ Пополнение подтверждено.",
                call.message.chat.id,
                call.message.message_id,
            )
        elif kind == "topup" and action == "reject":
            admin_service.reject_topup(admin_id, item_id)
            bot.answer_callback_query(call.id, "Заявка отклонена")
            bot.edit_message_caption(
                "❌ Пополнение отклонено.",
                call.message.chat.id,
                call.message.message_id,
            ) if call.message.content_type == "photo" else bot.edit_message_text(
                "❌ Пополнение отклонено.",
                call.message.chat.id,
                call.message.message_id,
            )
        elif kind == "order" and action == "deliver":
            admin_service.change_order_status(admin_id, item_id, "delivered", "Выдано через Gold Star Admin")
            bot.answer_callback_query(call.id, "Заказ выполнен")
            bot.edit_message_text("✅ Заказ отмечен как выполненный.", call.message.chat.id, call.message.message_id)
        elif kind == "order" and action == "reject":
            admin_service.change_order_status(admin_id, item_id, "rejected", "Возврат через Gold Star Admin")
            bot.answer_callback_query(call.id, "Заказ отменён, возврат выполнен")
            bot.edit_message_text("↩️ Заказ отменён, возврат выполнен.", call.message.chat.id, call.message.message_id)
        else:
            bot.answer_callback_query(call.id, "Неизвестное действие", show_alert=True)
    except Exception as exc:
        logger.exception("Admin action failed")
        bot.answer_callback_query(call.id, str(exc)[:180], show_alert=True)


def main():
    # The customer bot initializes and migrates the shared database.
    # This process only verifies that the existing schema is reachable.
    deadline = time.time() + 90
    last_error = None
    while time.time() < deadline:
        try:
            db.fetchone("SELECT 1 AS ready")
            last_error = None
            break
        except Exception as exc:
            last_error = exc
            time.sleep(3)
    if last_error is not None:
        raise RuntimeError(f"Не удалось подключиться к общей базе Neon: {last_error}")
    logger.info("Gold Star Admin bot started")
    bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=25)


if __name__ == "__main__":
    main()
