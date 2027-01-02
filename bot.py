import logging
import secrets
import threading
import time
import urllib.parse
import json
import urllib.request
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, request
from telebot import types

import config
import database as db
import shop
import payments
import admin
import autopay
import tolovapi_service
import api
import paystars

from utils import (
    bot,
    h,
    uzs,
    btn,
    kb,
    notify,
    safe_answer,
    show,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

logger = logging.getLogger("goldstar.bot")


bot.threaded = False


_original_send_message = bot.send_message
_original_send_photo = bot.send_photo
_original_send_document = bot.send_document
_original_edit_message_text = bot.edit_message_text
_original_edit_message_caption = bot.edit_message_caption


def _with_main_menu_button(reply_markup):
    if getattr(reply_markup, "_goldstar_no_home", False):
        return reply_markup

    if isinstance(reply_markup, types.InlineKeyboardMarkup):
        rows = [list(row) for row in (reply_markup.keyboard or [])]
        if any(
            getattr(button, "callback_data", None) == "menu:home"
            or getattr(button, "text", None) == "🏠 Главное меню"
            for row in rows for button in row
        ):
            return reply_markup
        markup = types.InlineKeyboardMarkup(row_width=1)
        for row in rows:
            if row:
                markup.row(*row)
        markup.row(btn("🏠 Главное меню", "menu:home"))
        return markup

    if isinstance(reply_markup, types.ReplyKeyboardMarkup):
        rows = [list(row) for row in (reply_markup.keyboard or [])]
        if any(
            getattr(button, "text", None) == "🏠 Главное меню"
            for row in rows for button in row
        ):
            return reply_markup
        markup = types.ReplyKeyboardMarkup(
            resize_keyboard=getattr(reply_markup, "resize_keyboard", None),
            one_time_keyboard=getattr(reply_markup, "one_time_keyboard", None),
            selective=getattr(reply_markup, "selective", None),
            row_width=getattr(reply_markup, "row_width", 3),
        )
        for row in rows:
            if row:
                markup.row(*row)
        markup.row(types.KeyboardButton("🏠 Главное меню"))
        return markup

    if isinstance(reply_markup, types.ReplyKeyboardRemove):
        return reply_markup

    return home_keyboard() if reply_markup is None else reply_markup


def _wrap_outgoing_method(original):
    def wrapped(*args, **kwargs):
        kwargs["reply_markup"] = _with_main_menu_button(
            kwargs.get("reply_markup")
        )
        return original(*args, **kwargs)
    return wrapped


bot.send_message = _wrap_outgoing_method(_original_send_message)
bot.send_photo = _wrap_outgoing_method(_original_send_photo)
bot.send_document = _wrap_outgoing_method(_original_send_document)
bot.edit_message_text = _wrap_outgoing_method(_original_edit_message_text)
bot.edit_message_caption = _wrap_outgoing_method(_original_edit_message_caption)


app = Flask(
    __name__,
    static_folder="static",
    static_url_path="/static",
)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024

app.config["SECRET_KEY"] = (
    config.FLASK_SECRET_KEY or secrets.token_hex(32)
)

app.register_blueprint(api.api)


# Database initialization runs after the WSGI app has finished importing.
# This lets the platform's liveness check respond while Neon initializes.
_database_ready = threading.Event()


def _initialize_database() -> None:
    db.init_db()

    db.execute("""
    CREATE TABLE IF NOT EXISTS user_preferences (
        user_id BIGINT PRIMARY KEY,
        language_code TEXT NOT NULL DEFAULT 'ru',
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """)

    db.execute("""
    CREATE TABLE IF NOT EXISTS admin_stars_transfer_sessions (
        admin_id BIGINT PRIMARY KEY,
        created_at TEXT NOT NULL
    )
    """)


    def _ensure_table_column(table: str, column: str, definition: str) -> None:
        rows = db.fetchall(f"PRAGMA table_info({table})")
        existing = {str(row["name"]) for row in rows}
        if column not in existing:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


    db.execute("""
    CREATE TABLE IF NOT EXISTS inbox_updates (
        update_id BIGINT PRIMARY KEY,
        status TEXT NOT NULL DEFAULT 'received',
        received_at TEXT NOT NULL,
        processed_at TEXT,
        error TEXT,
        attempts INTEGER NOT NULL DEFAULT 0,
        processing_started_at TEXT
    )
    """)
    _ensure_table_column("inbox_updates", "attempts", "INTEGER NOT NULL DEFAULT 0")
    _ensure_table_column("inbox_updates", "processing_started_at", "TEXT")


    db.execute("""
    CREATE TABLE IF NOT EXISTS referrals (
        invitee_id BIGINT PRIMARY KEY,
        inviter_id BIGINT NOT NULL,
        subscription_rewarded INTEGER NOT NULL DEFAULT 0,
        first_topup_rewarded INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)

    # Отдельные обращения поддержки. Таблица не затрагивает платежи и балансы.
    db.execute("""
    CREATE TABLE IF NOT EXISTS support_requests (
        request_key TEXT PRIMARY KEY,
        user_id BIGINT NOT NULL,
        issue_type TEXT NOT NULL,
        claimed_amount_uzs BIGINT,
        reference_type TEXT,
        reference_id TEXT,
        status TEXT NOT NULL DEFAULT 'waiting_receipt',
        receipt_file_id TEXT,
        receipt_kind TEXT,
        receipt_note TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)
    _ensure_table_column("support_requests", "reference_type", "TEXT")
    _ensure_table_column("support_requests", "reference_id", "TEXT")

    if isinstance(db.get_connection(), db._Connection):
        db.execute("""
        ALTER TABLE inbox_updates
        ALTER COLUMN update_id TYPE BIGINT
        USING update_id::BIGINT
        """)
        db.execute("""
        ALTER TABLE referrals
        ALTER COLUMN invitee_id TYPE BIGINT
        USING invitee_id::BIGINT
        """)
        db.execute("""
        ALTER TABLE referrals
        ALTER COLUMN inviter_id TYPE BIGINT
        USING inviter_id::BIGINT
        """)

    autopay.init()
    tolovapi_service.init_tables()

    logger.info("База данных и безопасные миграции проверены")


    import catalog_startup  # noqa: E402,F401


@app.before_request
def _require_database_ready():
    if request.path == "/health" or request.path.startswith("/static/"):
        return None

    # Gunicorn workers have separate in-process readiness Events. A worker
    # that did not run the startup thread can still verify the shared schema.
    if not _database_ready.is_set():
        try:
            db.fetchone("SELECT COUNT(*) AS total FROM support_requests")
            db.fetchone("SELECT COUNT(*) AS total FROM user_preferences")
            _database_ready.set()
            logger.info("Database readiness restored for this Gunicorn worker")
        except Exception as exc:
            logger.warning("Database is not ready for this worker: %s", exc)
            return jsonify({
                "ok": False,
                "error": "Service is starting; database is not ready yet",
            }), 503

    return None


CHANNEL_USERNAME = "@GoldStarUz_News"
CHANNEL_URL = "https://t.me/GoldStarUz_News"


def user_name(user):
    name = " ".join(
        value
        for value in (
            getattr(user, "first_name", ""),
            getattr(user, "last_name", ""),
        )
        if value
    )
    return name or "Пользователь"


def get_user_info(user):
    return {
        "id": user.id,
        "username": getattr(user, "username", None),
        "first_name": getattr(user, "first_name", ""),
        "last_name": getattr(user, "last_name", ""),
        "language_code": getattr(user, "language_code", None),
        "is_premium": bool(
            getattr(user, "is_premium", False)
        ),
    }


def is_admin(user_id):
    return admin.is_admin(user_id)

def get_telegram_star_balance():
    """Return the bot's live Telegram Stars balance using the official Bot API."""
    token = str(getattr(config, "BOT_TOKEN", "") or "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN не настроен")

    url = f"https://api.telegram.org/bot{token}/getMyStarBalance"
    request = urllib.request.Request(
        url,
        data=b"",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if not isinstance(payload, dict) or not payload.get("ok"):
        description = payload.get("description", "Telegram API error") if isinstance(payload, dict) else "Invalid Telegram API response"
        raise RuntimeError(str(description))

    result = payload.get("result")
    if not isinstance(result, dict):
        raise RuntimeError("Telegram не вернул баланс Stars")

    return int(result.get("amount", 0))

def _set_telegram_stars_transfer_waiting(admin_id):
    db.execute(
        """
        INSERT INTO admin_stars_transfer_sessions (admin_id, created_at)
        VALUES (?, CURRENT_TIMESTAMP)
        ON CONFLICT(admin_id) DO UPDATE SET created_at = CURRENT_TIMESTAMP
        """,
        (int(admin_id),),
    )


def _is_telegram_stars_transfer_waiting(admin_id):
    return db.fetchone(
        "SELECT admin_id FROM admin_stars_transfer_sessions WHERE admin_id = ?",
        (int(admin_id),),
    ) is not None


def _clear_telegram_stars_transfer_waiting(admin_id):
    db.execute(
        "DELETE FROM admin_stars_transfer_sessions WHERE admin_id = ?",
        (int(admin_id),),
    )


def transfer_business_stars_from_admin(admin_id, amount):
    """Transfer Stars from this admin's connected Telegram Business account to the bot."""
    admin_id = int(admin_id)
    amount = int(amount)
    if not 1 <= amount <= 10000:
        raise ValueError("Можно перевести от 1 до 10 000 Stars за один раз.")

    connections = db.fetchall(
        """
        SELECT connection_id
        FROM business_connections
        WHERE owner_id = ? AND enabled = 1
        ORDER BY updated_at DESC
        """,
        (admin_id,),
    )
    if not connections:
        raise RuntimeError(
            "Telegram Business ещё не подключён. Сначала подключите Gold Star "
            "в настройках Telegram Business."
        )

    has_connection = False
    has_permission = False
    last_error = None

    for row in connections:
        connection_id = str(row["connection_id"])
        try:
            connection = bot.get_business_connection(connection_id)
            if not getattr(connection, "is_enabled", False):
                continue
            if int(connection.user.id) != admin_id:
                continue
            has_connection = True

            rights = getattr(connection, "rights", None)
            can_transfer = (
                rights.get("can_transfer_stars", False)
                if isinstance(rights, dict)
                else getattr(rights, "can_transfer_stars", False)
            )
            if not can_transfer:
                continue
            has_permission = True

            transfer_method = getattr(bot, "transfer_business_account_stars", None)
            if not callable(transfer_method):
                raise RuntimeError(
                    "Установленная версия pyTelegramBotAPI не поддерживает перевод Stars. "
                    "Нужно обновить библиотеку."
                )
            if not transfer_method(connection_id, amount):
                raise RuntimeError("Telegram не подтвердил перевод Stars.")
            return True
        except Exception as exc:
            last_error = exc
            logger.exception(
                "Ошибка перевода Business Stars: admin=%s connection=%s",
                admin_id,
                connection_id,
            )

    if not has_connection:
        raise RuntimeError("Активное Telegram Business-подключение не найдено.")
    if not has_permission:
        raise RuntimeError(
            "У бота нет права can_transfer_stars. В настройках подключения "
            "Telegram Business разрешите боту перевод Stars."
        )
    if last_error:
        raise RuntimeError(str(last_error))
    raise RuntimeError("Не удалось выполнить перевод Stars.")




def safe_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


LANGUAGE_TEXT = {
    "ru": {
        "shop": "🛍 Открыть магазин", "topup": "💳 Пополнить кошелёк",
        "bonuses": "🎁 Бонусы и приглашения", "profile": "👤 Мой профиль",
        "language": "🌐 Язык", "support": "🎧 Поддержка", "help": "❓ Помощь",
        "hello": "Здравствуйте! 👋", "intro": "⭐ Telegram Stars, 💎 Premium и 🎁 Gifts за сумы — всё в приложении, в пару касаний.",
        "balance": "💳 Ваш баланс:", "open_shop": "👇 Нажмите «🛍 Открыть магазин»",
        "language_title": "🌐 Изменение языка", "current": "Текущий выбор:", "choose": "Выберите язык:",
        "saved_title": "🌐 Язык сохранён", "selected": "Выбранный язык:",
        "saved_note": "Настройка сохранена для вашего аккаунта.",
        "home_title": "Добро пожаловать в магазин!", "home_choose": "Выберите нужный раздел:",
        "profile_title": "👤 Мой профиль", "name": "Имя:", "main_balance": "Основной баланс:", "bonus_balance": "Бонусы:",
        "topup_title": "💳 Пополнение кошелька", "minimum": "Минимальная сумма:", "maximum": "Максимальная сумма:", "enter_amount": "Отправьте сумму пополнения числом.",
        "bonuses_title": "🎁 Бонусы и приглашения", "invite_intro": "Приглашайте друзей в Gold Star и получайте бонусы:",
        "invite_250": "• +250 сум — когда друг запустит бота и подтвердит подписку на @GoldStarUz_News.",
        "invite_500": "• +500 сум — после первого успешного пополнения кошелька приглашённым другом.",
        "invite_once": "Каждый бонус начисляется один раз за каждого приглашённого друга.",
        "invite_button": "📨 Пригласить друга",
        "back": "⬅️ Назад", "profile_error": "Не удалось загрузить профиль.",
        "profile_id": "ID:",
    },
    "uz": {
        "shop": "🛍 Do‘konni ochish", "topup": "💳 Hamyonni to‘ldirish",
        "bonuses": "🎁 Bonuslar va takliflar", "profile": "👤 Profilim",
        "language": "🌐 Til", "support": "🎧 Yordam", "help": "❓ Yordam",
        "hello": "Assalomu alaykum! 👋", "intro": "⭐ Telegram Stars, 💎 Premium va 🎁 Gifts — barchasi ilovada, bir necha bosishda.",
        "balance": "💳 Balansingiz:", "open_shop": "👇 «🛍 Do‘konni ochish» tugmasini bosing",
        "language_title": "🌐 Tilni o‘zgartirish", "current": "Joriy tanlov:", "choose": "Tilni tanlang:",
        "saved_title": "🌐 Til saqlandi", "selected": "Tanlangan til:",
        "saved_note": "Sozlama hisobingiz uchun saqlandi.",
        "home_title": "Do‘konga xush kelibsiz!", "home_choose": "Kerakli bo‘limni tanlang:",
        "profile_title": "👤 Profilim", "name": "Ism:", "main_balance": "Asosiy balans:", "bonus_balance": "Bonuslar:",
        "topup_title": "💳 Hamyonni to‘ldirish", "minimum": "Minimal summa:", "maximum": "Maksimal summa:", "enter_amount": "To‘ldirish summasini raqam bilan yuboring.",
        "bonuses_title": "🎁 Bonuslar va takliflar", "invite_intro": "Do‘stlaringizni Gold Star’ga taklif qiling va bonus oling:",
        "invite_250": "• +250 so‘m — do‘st botni ishga tushirib, @GoldStarUz_News kanaliga obunani tasdiqlaganda.",
        "invite_500": "• +500 so‘m — taklif qilingan do‘st birinchi marta hamyonini muvaffaqiyatli to‘ldirganda.",
        "invite_once": "Har bir bonus har bir taklif qilingan do‘st uchun bir marta beriladi.",
        "invite_button": "📨 Do‘stni taklif qilish",
        "back": "⬅️ Orqaga", "profile_error": "Profilni yuklab bo‘lmadi.",
        "profile_id": "ID:",
    },
    "en": {
        "shop": "🛍 Open store", "topup": "💳 Top up wallet",
        "bonuses": "🎁 Bonuses and invites", "profile": "👤 My profile",
        "language": "🌐 Language", "support": "🎧 Support", "help": "❓ Help",
        "hello": "Hello! 👋", "intro": "⭐ Telegram Stars, 💎 Premium and 🎁 Gifts for UZS — all in the app, in just a few taps.",
        "balance": "💳 Your balance:", "open_shop": "👇 Tap «🛍 Open store»",
        "language_title": "🌐 Language settings", "current": "Current selection:", "choose": "Choose a language:",
        "saved_title": "🌐 Language saved", "selected": "Selected language:",
        "saved_note": "Your setting has been saved to your account.",
        "home_title": "Welcome to the store!", "home_choose": "Choose a section:",
        "profile_title": "👤 My profile", "name": "Name:", "main_balance": "Main balance:", "bonus_balance": "Bonuses:",
        "topup_title": "💳 Wallet top-up", "minimum": "Minimum amount:", "maximum": "Maximum amount:", "enter_amount": "Send the top-up amount as a number.",
        "bonuses_title": "🎁 Bonuses and invites", "invite_intro": "Invite friends to Gold Star and earn bonuses:",
        "invite_250": "• +250 UZS — when your friend starts the bot and confirms subscription to @GoldStarUz_News.",
        "invite_500": "• +500 UZS — after your invited friend completes their first successful wallet top-up.",
        "invite_once": "Each bonus is credited once per invited friend.",
        "invite_button": "📨 Invite a friend",
        "back": "⬅️ Back", "profile_error": "Could not load your profile.",
        "profile_id": "ID:",
    },
}


def tr(user_id, key):
    language = get_preferred_language(user_id)
    return LANGUAGE_TEXT.get(language, LANGUAGE_TEXT["ru"]).get(key, LANGUAGE_TEXT["ru"].get(key, key))


def main_keyboard(user_id=None):
    language = get_preferred_language(user_id) if user_id else "ru"
    labels = LANGUAGE_TEXT.get(language, LANGUAGE_TEXT["ru"])
    markup = types.InlineKeyboardMarkup(row_width=2)
    if config.WEBAPP_URL:
        markup.row(types.InlineKeyboardButton(text=labels["shop"], web_app=types.WebAppInfo(url=config.WEBAPP_URL)))
    markup.row(types.InlineKeyboardButton(text=labels["topup"], callback_data="menu:topup"))
    markup.row(types.InlineKeyboardButton(text=labels["bonuses"], callback_data="menu:bonuses"))
    markup.row(types.InlineKeyboardButton(text=labels["profile"], callback_data="menu:profile"))
    markup.row(
        types.InlineKeyboardButton(text=labels["language"], callback_data="menu:language"),
        types.InlineKeyboardButton(text=labels["support"], callback_data="support:open"),
    )
    markup.row(types.InlineKeyboardButton(text=labels["help"], callback_data="menu:help"))
    markup._goldstar_no_home = True
    return markup


def language_keyboard(user_id=None):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(btn("🇷🇺 Русский", "lang:ru"), btn("🇺🇿 O‘zbekcha", "lang:uz"))
    markup.row(btn("🇬🇧 English", "lang:en"))
    markup.row(btn(tr(user_id, "back") if user_id else "⬅️ Назад", "menu:home"))
    return markup


def get_preferred_language(user_id):
    if not user_id:
        return "ru"
    row = db.fetchone(
        "SELECT language_code FROM user_preferences WHERE user_id = ?",
        (int(user_id),),
    )
    return str(row["language_code"]) if row and row["language_code"] else "ru"


def save_preferred_language(user_id, language_code):
    db.execute(
        """
        INSERT INTO user_preferences (user_id, language_code, updated_at)
        VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(user_id) DO UPDATE SET
            language_code = excluded.language_code,
            updated_at = CURRENT_TIMESTAMP
        """,
        (int(user_id), str(language_code)),
    )


def home_keyboard():
    return kb([
        [btn("🏠 Главное меню", "menu:home")]
    ])


def subscription_keyboard():
    return types.InlineKeyboardMarkup(row_width=1).add(
        types.InlineKeyboardButton(
            text="📢 Подписаться на канал",
            url=CHANNEL_URL,
        ),
        types.InlineKeyboardButton(
            text="✅ Проверить подписку",
            callback_data="sub:verify",
        ),
    )


def send_subscription_required(chat_id):
    bot.send_message(
        chat_id,
        (
            "🔒 <b>Для использования Gold Star нужна подписка.</b>\n\n"
            "Подпишитесь на канал @GoldStarUz_News, затем нажмите "
            "«Проверить подписку»."
        ),
        reply_markup=subscription_keyboard(),
        disable_web_page_preview=True,
    )


def user_has_required_subscription(user_id):
    if is_admin(user_id):
        return True
    return check_referral_subscription(user_id)


def verify_subscription_for_callback(call):
    user_id = call.from_user.id
    try:
        if not check_referral_subscription(user_id):
            safe_answer(
                call.id,
                "Подписка не найдена. Подпишитесь на канал и повторите проверку.",
                True,
            )
            return

        credited = award_referral_bonus(
            user_id,
            "subscription",
            250,
            "Бонус за подписку приглашённого пользователя",
        )
        if credited:
            bot.send_message(
                user_id,
                "✅ Подписка подтверждена! Пригласившему начислено 250 сум.",
            )

        show(
            call,
            (
                f"⭐ <b>{h(config.BRAND)}</b>\n\n"
                "✅ Подписка подтверждена.\n\n"
                "Выберите нужный раздел:"
            ),
            main_keyboard(user_id),
        )
        safe_answer(call.id, "Подписка подтверждена")
    except Exception:
        logger.exception("Ошибка общей проверки подписки")
        safe_answer(call.id, "Не удалось проверить подписку. Попробуйте позже.", True)


@bot.callback_query_handler(
    func=lambda c: bool(c.data) and c.data == "sub:verify"
)
def subscription_verify_callback(call):
    verify_subscription_for_callback(call)


def notify_admins(text, reply_markup=None):
    sent = 0

    for admin_id in config.ADMIN_IDS:
        try:
            bot.send_message(
                int(admin_id),
                text,
                reply_markup=reply_markup,
                disable_web_page_preview=True,
            )
            sent += 1

        except Exception:
            logger.exception(
                "Не удалось уведомить администратора %s",
                admin_id,
            )

    return sent


@bot.message_handler(commands=["giftcatalog"])
def gift_catalog_command(message):
    """Показывает администратору актуальные Telegram Gifts без отправки подарков."""
    user_id = int(getattr(message.from_user, "id", 0) or 0)
    if user_id not in config.ADMIN_IDS:
        bot.reply_to(message, "⛔ Команда доступна только администратору.")
        return

    token = str(getattr(config, "BOT_TOKEN", "") or "").strip()
    if not token:
        bot.reply_to(message, "BOT_TOKEN не настроен.")
        return

    bot.send_chat_action(message.chat.id, "typing")
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/getAvailableGifts",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, dict) or not payload.get("ok"):
            description = payload.get("description", "Ошибка Telegram API") if isinstance(payload, dict) else "Некорректный ответ Telegram"
            bot.reply_to(message, f"Не удалось получить каталог Telegram Gifts: {h(description)}")
            return

        gifts = (payload.get("result") or {}).get("gifts") or []
        products = shop.get_products(category_slug="gifts", active_only=True, limit=100)

        lines = [
            "🎁 <b>Сверка каталога Gold Star</b>",
            "",
            "<b>Товары Gold Star:</b>",
        ]
        if products:
            for product in products:
                lines.append(
                    f"• <code>{h(product.get('sku') or '—')}</code> — "
                    f"{h(product.get('title') or '—')}; "
                    f"{uzs(product.get('price_uzs') or 0)}; "
                    f"режим: <code>{h(product.get('fulfillment_mode') or 'manual')}</code>"
                )
        else:
            lines.append("• Активные товары Gifts не найдены.")

        lines.extend(["", f"<b>Доступные подарки Telegram ({len(gifts)}):</b>"])
        if gifts:
            for gift in gifts:
                sticker = gift.get("sticker") or {}
                emoji = str(sticker.get("emoji") or "🎁")
                lines.append(
                    f"• {h(emoji)} ID: <code>{h(gift.get('id') or '')}</code>; "
                    f"цена: {int(gift.get('star_count') or 0)} Stars"
                )
        else:
            lines.append("• Telegram не вернул доступных подарков.")

        lines.extend([
            "",
            "ℹ️ Это только проверка каталога. Подарки не отправлялись, Stars не списывались, автовыдача не включена.",
        ])

        chunk = ""
        for line in lines:
            candidate = f"{chunk}\n{line}" if chunk else line
            if len(candidate) > 3800:
                bot.send_message(message.chat.id, chunk, disable_web_page_preview=True)
                chunk = line
            else:
                chunk = candidate
        if chunk:
            bot.send_message(message.chat.id, chunk, disable_web_page_preview=True)

    except Exception:
        logger.exception("Ошибка проверки каталога Telegram Gifts")
        bot.reply_to(
            message,
            "Не удалось проверить каталог Telegram Gifts. Автовыдача не запускалась.",
        )


def topup_cancel_keyboard():
    markup = types.ReplyKeyboardMarkup(
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    markup.add(types.KeyboardButton("❌ Отменить"))
    markup.add(types.KeyboardButton("🏠 Главное меню"))
    return markup


def ask_for_topup_receipt(message, topup_id):
    prompt = bot.send_message(
        message.chat.id,
        (
            f"Заявка №{topup_id} ожидает чек.\n\n"
            "Отправьте сюда скриншот чека об оплате.\n"
            "Можно отправить фотографию или файл."
        ),
        reply_markup=topup_cancel_keyboard(),
    )

    bot.register_next_step_handler(
        prompt,
        process_topup_receipt,
        topup_id,
    )


def utc_now():
    return datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )


def topup_payment_keyboard(topup_id):
    return kb([
        [btn("✅ Я оплатил", f"topup:paid:{int(topup_id)}")],
        [types.InlineKeyboardButton("🎧 Поддержка", url="https://t.me/GoldStar_Community")],
        [btn("🏠 Главное меню", "menu:home")],
    ])


def topup_receipt_keyboard():
    return kb([
        [types.InlineKeyboardButton("🎧 Поддержка", url="https://t.me/GoldStar_Community")],
        [btn("🏠 Главное меню", "menu:home")],
    ])


def auto_topup_expired_keyboard(order_id):
    return kb([
        [types.InlineKeyboardButton("✅ Я оплатил", url=f"https://t.me/GoldStar_uz_bot?start=autotopup_{order_id}")],
        [types.InlineKeyboardButton("🎧 Поддержка", url="https://t.me/GoldStar_Community")],
        [btn("🏠 Главное меню", "menu:home")],
    ])


def _tolovapi_expiry_worker():
    while True:
        try:
            for row in tolovapi_service.expire_orders():
                user_id = int(row["user_id"])
                order_id = str(row["order_id"])
                amount = uzs(row.get("requested_amount_uzs", 0))
                transfer = uzs(row.get("transfer_amount_uzs", 0))
                try:
                    bot.send_message(
                        user_id,
                        (
                            "⏰ <b>Время на оплату истекло</b>\n\n"
                            f"Заявка <code>#{order_id}</code> на <b>{amount} сум</b> ожидает ручной проверки, если вы уже перевели деньги.\n"
                            "Окно автоматического подтверждения — 5 минут — завершено.\n\n"
                            f"💳 Сумма перевода: <b>{transfer} сум</b>.\n\n"
                            "⚠️ Если вы уже отправили деньги, нажмите «Я оплатил» и приложите чек. Администратор проверит поступление; не переводите деньги повторно."
                        ),
                        parse_mode="HTML",
                        reply_markup=auto_topup_expired_keyboard(order_id),
                        disable_web_page_preview=True,
                    )
                    logger.info("TolovAPI expiry notification sent: order=%s user_id=%s status=%s",
                                order_id, user_id, row.get("status"))
                except Exception:
                    logger.exception("Не удалось уведомить пользователя об истечении автопополнения #%s (user_id=%s)",
                                     order_id, user_id)
        except Exception:
            logger.exception("Ошибка фоновой проверки срока автопополнений TolovAPI")
        time.sleep(5)


def start_tolovapi_expiry_worker():
    global _tolovapi_expiry_thread
    try:
        if _tolovapi_expiry_thread and _tolovapi_expiry_thread.is_alive():
            return
    except NameError:
        pass
    _tolovapi_expiry_thread = threading.Thread(
        target=_tolovapi_expiry_worker, name="tolovapi-expiry-worker", daemon=True
    )
    _tolovapi_expiry_thread.start()


def _topup_expiry_worker():
    while True:
        try:
            expired = payments.expire_topups_without_receipt()
            for row in expired:
                user_id = int(row["user_id"])
                topup_id = int(row["id"])
                try:
                    bot.send_message(
                        user_id,
                        (
                            f"⏰ <b>Пополнение отменено</b>\n\n"
                            f"Заявка №{topup_id} отменена: прошло 15 минут после нажатия «Я оплатил», "
                            "но чек не был отправлен.\n\n"
                            "Если перевод действительно выполнен, обратитесь в поддержку и приложите подтверждение."
                        ),
                        reply_markup=topup_receipt_keyboard(),
                    )
                except Exception:
                    logger.exception("Не удалось отправить уведомление об истечении заявки #%s", topup_id)
        except Exception:
            logger.exception("Ошибка фоновой проверки срока отправки чеков")
        time.sleep(20)


def start_topup_expiry_worker():
    global _topup_expiry_thread
    try:
        if _topup_expiry_thread and _topup_expiry_thread.is_alive():
            return
    except NameError:
        pass
    _topup_expiry_thread = threading.Thread(
        target=_topup_expiry_worker, name="topup-expiry-worker", daemon=True
    )
    _topup_expiry_thread.start()


def register_referral(invitee_id, inviter_id):
    invitee_id = safe_int(invitee_id)
    inviter_id = safe_int(inviter_id)

    if not invitee_id or not inviter_id:
        return False

    if invitee_id == inviter_id:
        return False

    timestamp = utc_now()

    with db.transaction():
        db.execute(
            """
            INSERT OR IGNORE INTO referrals(
                invitee_id,
                inviter_id,
                subscription_rewarded,
                first_topup_rewarded,
                created_at,
                updated_at
            )
            VALUES (?, ?, 0, 0, ?, ?)
            """,
            (
                invitee_id,
                inviter_id,
                timestamp,
                timestamp,
            ),
        )

        row = db.fetchone(
            """
            SELECT inviter_id
            FROM referrals
            WHERE invitee_id = ?
            """,
            (invitee_id,),
        )

    return bool(
        row and int(row["inviter_id"]) == inviter_id
    )


def award_referral_bonus(
    invitee_id,
    reward_type,
    amount,
    description,
):
    columns = {
        "subscription": "subscription_rewarded",
        "first_topup": "first_topup_rewarded",
    }

    column = columns.get(reward_type)

    if not column:
        raise ValueError("Неизвестный тип реферального бонуса")

    invitee_id = int(invitee_id)
    amount = int(amount)
    timestamp = utc_now()

    with db.transaction():
        referral = db.fetchone(
            f"""
            SELECT inviter_id, {column} AS rewarded
            FROM referrals
            WHERE invitee_id = ?
            """,
            (invitee_id,),
        )

        if not referral:
            return False

        if int(referral["rewarded"] or 0):
            return False

        inviter_id = int(referral["inviter_id"])

        cursor = db.execute(
            f"""
            UPDATE referrals
            SET {column} = 1,
                updated_at = ?
            WHERE invitee_id = ?
              AND {column} = 0
            """,
            (timestamp, invitee_id),
        )

        if cursor.rowcount != 1:
            return False

        wallet = db.fetchone(
            """
            SELECT balance_uzs, bonus_uzs
            FROM wallets
            WHERE user_id = ?
            """,
            (inviter_id,),
        )

        if not wallet:
            raise RuntimeError(
                f"Кошелёк пригласившего {inviter_id} не найден"
            )

        balance = int(wallet["balance_uzs"] or 0)
        old_bonus = int(wallet["bonus_uzs"] or 0)
        new_bonus = old_bonus + amount

        db.execute(
            """
            UPDATE wallets
            SET bonus_uzs = ?,
                updated_at = ?
            WHERE user_id = ?
            """,
            (
                new_bonus,
                timestamp,
                inviter_id,
            ),
        )

        db.execute(
            """
            INSERT INTO wallet_transactions(
                user_id,
                transaction_type,
                amount_uzs,
                balance_delta,
                bonus_delta,
                balance_after,
                bonus_after,
                reference_type,
                reference_id,
                description,
                created_at
            )
            VALUES (
                ?,
                'referral_bonus',
                ?,
                0,
                ?,
                ?,
                ?,
                'referral',
                ?,
                ?,
                ?
            )
            """,
            (
                inviter_id,
                amount,
                amount,
                balance,
                new_bonus,
                str(invitee_id),
                description,
                timestamp,
            ),
        )

    try:
        notify(
            inviter_id,
            (
                "🎁 Вам начислен реферальный бонус!\n\n"
                f"Сумма: <b>{uzs(amount)}</b>\n"
                f"Причина: {h(description)}"
            ),
        )
    except Exception:
        logger.exception(
            "Не удалось отправить уведомление о реферальном бонусе"
        )

    logger.info(
        "Реферальный бонус начислен: inviter=%s invitee=%s amount=%s type=%s",
        inviter_id,
        invitee_id,
        amount,
        reward_type,
    )

    return True


def check_referral_subscription(user_id):
    try:
        member = bot.get_chat_member(
            chat_id=CHANNEL_USERNAME,
            user_id=int(user_id),
        )

        status = getattr(member, "status", "")

        if status in ("member", "administrator", "creator"):
            return True

        if (
            status == "restricted"
            and bool(getattr(member, "is_member", False))
        ):
            return True

        return False

    except Exception as exc:
        logger.exception(
            "Не удалось проверить подписку пользователя %s",
            user_id,
        )
        raise RuntimeError(
            "Не удалось проверить подписку через Telegram API"
        ) from exc


def referral_link(user_id):
    me = bot.get_me()
    username = getattr(me, "username", None)

    if not username:
        raise RuntimeError(
            "Не удалось определить username бота"
        )

    return (
        f"https://t.me/{username}"
        f"?start=ref_{int(user_id)}"
    )


def referral_welcome_keyboard():
    return types.InlineKeyboardMarkup(row_width=1).add(
        types.InlineKeyboardButton(
            text="📢 Подписаться на канал",
            url=CHANNEL_URL,
        ),
        types.InlineKeyboardButton(
            text="✅ Проверить подписку",
            callback_data="ref:verify",
        ),
        types.InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data="menu:home",
        ),
    )


HELP_TOPICS = {
    "buy": {
        "title": "Как купить товар?",
        "text": (
            "<b>🛍 Как купить товар?</b>\n\n"
            "1. Нажмите «Открыть магазин».\n"
            "2. Выберите нужную категорию.\n"
            "3. Откройте карточку товара и проверьте описание и цену.\n"
            "4. Если товар требует данные для выполнения заказа, "
            "введите их внимательно.\n"
            "5. Проверьте состав заказа и подтвердите покупку.\n\n"
            "После оформления дождитесь обработки заказа. "
            "Если возникла проблема, обратитесь к администратору "
            "через доступные контакты магазина."
        ),
    },
    "topup": {
        "title": "Как пополнить баланс?",
        "text": (
            "<b>💳 Как пополнить баланс?</b>\n\n"
            "1. Нажмите «Пополнить кошелёк».\n"
            "2. Введите сумму в пределах указанных ограничений.\n"
            "3. Получите реквизиты для перевода.\n"
            "4. Выполните перевод и отправьте фотографию или файл чека.\n"
            "5. Дождитесь проверки администратором.\n\n"
            "<b>Важно:</b> отправка чека сама по себе не пополняет баланс. "
            "Средства начисляются только после проверки фактического "
            "поступления платежа администратором. Не отправляйте "
            "повторный платёж, пока предыдущая заявка проверяется."
        ),
    },
    "orders": {
        "title": "Где посмотреть свой заказ?",
        "text": (
            "<b>📦 Где посмотреть свой заказ?</b>\n\n"
            "Откройте магазин через кнопку «Открыть магазин». "
            "Если в текущей версии Mini App доступен раздел заказов "
            "или история покупок, откройте его, чтобы посмотреть "
            "свои заказы и их статусы.\n\n"
            "Если нужный заказ не отображается или статус долго "
            "не меняется, обратитесь к администратору и укажите "
            "номер заказа."
        ),
    },
    "bonuses": {
        "title": "Как получить бонусы?",
        "text": (
            "<b>🎁 Как получить бонусы?</b>\n\n"
            "Приглашайте друзей в Gold Star:\n\n"
            "• <b>+250 сум</b> — когда приглашённый друг "
            "запустит бота и подтвердит подписку на @GoldStarUz_News.\n"
            "• <b>+500 сум</b> — после первого успешного пополнения "
            "кошелька приглашённым другом.\n\n"
            "Каждый бонус начисляется один раз за каждого приглашённого друга.\n\n"
            "Бонусный баланс можно посмотреть в профиле."
        ),
    },
    "stars": {
        "title": "Как работает Telegram Stars?",
        "text": (
            "<b>⭐ Как работает Telegram Stars?</b>\n\n"
            "Оплата Telegram Stars доступна только для товаров, "
            "которые администратор специально настроил для оплаты "
            "в категории «Другие товары».\n\n"
            "1. Отправьте команду /stars.\n"
            "2. Выберите доступный товар.\n"
            "3. Проверьте счёт Telegram.\n"
            "4. Подтвердите оплату средствами Telegram Stars.\n\n"
            "Не оплачивайте счёт, если товар или сумма указаны неверно. "
            "Telegram Premium и Gifts оформляются отдельно через заявки."
        ),
    },
    "language": {
        "title": "Как изменить язык?",
        "text": (
            "<b>🌐 Как изменить язык?</b>\n\n"
            "Выберите язык интерфейса в разделе «🌐 Язык» в главном меню — "
            "настройка сохраняется для вашего аккаунта."
        ),
    },
}


def help_keyboard():
    return kb([
        [btn("🛍 Как купить товар?", "help:buy")],
        [btn("💳 Как пополнить баланс?", "help:topup")],
        [btn("📦 Где посмотреть свой заказ?", "help:orders")],
        [btn("🎁 Как получить бонусы?", "help:bonuses")],
        [btn("⭐ Как работает Telegram Stars?", "help:stars")],
        [btn("🌐 Как изменить язык?", "help:language")],
        [btn("❓ Другой вопрос", "help:other")],
        [btn("🏠 Главное меню", "help:menu")],
    ])


def help_topic_keyboard(action=None):
    markup = types.InlineKeyboardMarkup(row_width=1)

    if action in ("buy", "topup", "orders") and config.WEBAPP_URL:
        markup.add(
            types.InlineKeyboardButton(
                text="🛍 Открыть магазин",
                web_app=types.WebAppInfo(url=config.WEBAPP_URL),
            )
        )

    markup.add(
        types.InlineKeyboardButton(
            text="⬅️ Назад к вопросам",
            callback_data="help:questions",
        ),
        types.InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data="help:menu",
        ),
    )
    return markup


def other_help_keyboard():
    return types.InlineKeyboardMarkup(row_width=1).add(
        types.InlineKeyboardButton(
            text="💬 Написать в поддержку",
            url="https://t.me/GoldStar_Community",
        ),
        types.InlineKeyboardButton(
            text="🔙 Назад к вопросам",
            callback_data="help:questions",
        ),
        types.InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data="menu:home",
        ),
    )


def send_help_menu(chat_id):
    bot.send_message(
        chat_id,
        (
            "<b>❓ Помощь Gold Star</b>\n\n"
            "Выберите вопрос, чтобы открыть подробную инструкцию.\n\n"
            "Если не нашли нужный ответ, нажмите "
            "«❓ Другой вопрос»."
        ),
        reply_markup=help_keyboard(),
        disable_web_page_preview=True,
    )


@bot.callback_query_handler(
    func=lambda c: bool(c.data)
    and c.data.startswith("menu:")
)
def main_menu_callback(call):
    try:
        if not call.message:
            safe_answer(call.id, "Сообщение недоступно", True)
            return

        action = call.data.split(":", 1)[1]
        user_id = call.from_user.id
        chat_id = call.message.chat.id

        if not user_has_required_subscription(user_id):
            safe_answer(call.id, "Сначала подпишитесь на обязательный канал", True)
            send_subscription_required(chat_id)
            return

        if action == "home":
            show(
                call,
                (
                    f"⭐ <b>{h(config.BRAND)}</b>\n\n"
                    f"{tr(user_id, 'home_title')}\n\n"
                    f"{tr(user_id, 'home_choose')}"
                ),
                main_keyboard(user_id),
            )
            safe_answer(call.id)
            return

        if action == "language":
            current_language = get_preferred_language(user_id)
            language_names = {"ru": "Русский", "uz": "O‘zbekcha", "en": "English"}
            labels = LANGUAGE_TEXT.get(current_language, LANGUAGE_TEXT["ru"])
            show(
                call,
                (
                    f"<b>{labels['language_title']}</b>\n\n"
                    f"{labels['current']} <b>{language_names.get(current_language, 'Русский')}</b>\n"
                    f"{labels['choose']}"
                ),
                language_keyboard(user_id),
            )
            safe_answer(call.id)
            return

        if action == "help":
            show(
                call,
                (
                    "<b>❓ Помощь Gold Star</b>\n\n"
                    "Выберите вопрос, чтобы открыть подробную инструкцию."
                ),
                help_keyboard(),
            )
            safe_answer(call.id)
            return

        if action == "profile":
            db.upsert_user(get_user_info(call.from_user))

            user = db.get_user(user_id)
            wallet = db.get_wallet(user_id)

            if not user:
                safe_answer(call.id, "Профиль не найден", True)
                return

            balance = wallet["balance_uzs"] if wallet else 0
            bonus = wallet["bonus_uzs"] if wallet else 0

            show(
                call,
                (
                    f"<b>{tr(user_id, 'profile_title')}</b>\n\n"
                    f"ID: <code>{user_id}</code>\n"
                    f"{tr(user_id, 'name')} {h(user_name(call.from_user))}\n\n"
                    f"{tr(user_id, 'main_balance')} <b>{uzs(balance)}</b>\n"
                    f"{tr(user_id, 'bonus_balance')} <b>{uzs(bonus)}</b>"
                ),
                home_keyboard(),
            )
            safe_answer(call.id)
            return

        if action == "topup":
            db.upsert_user(get_user_info(call.from_user))
            send_topup_choice(chat_id, user_id)
            safe_answer(call.id)
            return

        if action == "bonuses":
            show(
                call,
                (
                    f"<b>{tr(user_id, 'bonuses_title')}</b>\n\n"
                    f"{tr(user_id, 'invite_intro')}\n\n"
                    f"{tr(user_id, 'invite_250')}\n"
                    f"{tr(user_id, 'invite_500')}\n\n"
                    f"{tr(user_id, 'invite_once')}"
                ),
                kb([
                    [btn(tr(user_id, "invite_button"), "menu:invite")],
                    [btn("🏠 Главное меню", "menu:home")],
                ]),
            )
            safe_answer(call.id)
            return

        if action == "invite":
            link = referral_link(user_id)
            share_text = "Присоединяйся к Gold Star! Переходи по моей ссылке:"
            share_url = (
                "https://t.me/share/url?url="
                + urllib.parse.quote(link, safe="")
                + "&text="
                + urllib.parse.quote(share_text, safe="")
            )
            markup = types.InlineKeyboardMarkup(row_width=1)
            markup.add(
                types.InlineKeyboardButton(text="📨 Выбрать друга", url=share_url),
                types.InlineKeyboardButton(text="🔗 Моя реферальная ссылка", url=link),
                types.InlineKeyboardButton(text="⬅️ Назад к бонусам", callback_data="menu:bonuses"),
            )
            show(
                call,
                (
                    "<b>🎁 Бонусы и приглашения</b>\n\n"
                    "Ваша персональная ссылка:\n"
                    f"<code>{h(link)}</code>\n\n"
                    "• <b>+250 сум</b> — после подтверждения подписки другом.\n"
                    "• <b>+500 сум</b> — после первого успешного пополнения приглашённым другом."
                ),
                markup,
            )
            safe_answer(call.id)
            return

        safe_answer(call.id, "Раздел не найден", True)

    except Exception:
        logger.exception("Ошибка главного меню")
        safe_answer(call.id, "Не удалось открыть раздел", True)


@bot.callback_query_handler(
    func=lambda c: bool(c.data) and c.data.startswith("lang:")
)
def language_callback(call):
    try:
        if not user_has_required_subscription(call.from_user.id):
            safe_answer(call.id, "Сначала подпишитесь на обязательный канал", True)
            send_subscription_required(call.message.chat.id)
            return
        language_code = call.data.split(":", 1)[1]
        language_names = {"ru": "Русский", "uz": "O‘zbekcha", "en": "English"}
        if language_code not in language_names:
            safe_answer(call.id, "Неизвестный язык", True)
            return
        save_preferred_language(call.from_user.id, language_code)
        labels = LANGUAGE_TEXT[language_code]
        show(
            call,
            (
                f"<b>{labels['saved_title']}</b>\n\n"
                f"{labels['selected']} <b>{language_names[language_code]}</b>.\n"
                f"{labels['saved_note']}"
            ),
            main_keyboard(call.from_user.id),
        )
        safe_answer(call.id, "Язык сохранён")
    except Exception:
        logger.exception("Ошибка изменения языка")
        safe_answer(call.id, "Не удалось сохранить язык", True)


@bot.callback_query_handler(
    func=lambda c: bool(c.data)
    and c.data == "ref:verify"
)
def referral_verify_callback(call):
    verify_subscription_for_callback(call)


def ask_for_auto_topup_receipt(message, order_id):
    prompt = bot.send_message(
        message.chat.id,
        f"Заявка на автопополнение #{order_id} пока не найдена в автоматической оплате.\n\n"
        "Отправьте сюда фотографию или файл чека об оплате. "
        "Укажите, если нужно, дополнительные сведения одним сообщением.\n\n"
        "Важно: поддельные чеки запрещены. Такие действия могут привести к блокировке аккаунта.",
        reply_markup=topup_receipt_keyboard(),
    )
    bot.register_next_step_handler(prompt, process_auto_topup_receipt, str(order_id))


def process_auto_topup_receipt(message, order_id):
    try:
        order = tolovapi_service.get_order(str(order_id), message.from_user.id, refresh=False)
        if not order:
            bot.send_message(message.chat.id, "Заявка не найдена или принадлежит другому пользователю.", reply_markup=topup_receipt_keyboard())
            return
        if order.get("status") == "paid":
            bot.send_message(message.chat.id, "Оплата уже найдена. Баланс пополнен автоматически.", reply_markup=topup_receipt_keyboard())
            return
        if message.photo:
            file_id, kind = message.photo[-1].file_id, "photo"
        elif message.document:
            file_id, kind = message.document.file_id, "document"
        else:
            prompt = bot.send_message(message.chat.id, "Пришлите чек фотографией или файлом, пожалуйста.", reply_markup=topup_receipt_keyboard())
            bot.register_next_step_handler(prompt, process_auto_topup_receipt, str(order_id))
            return

        tolovapi_service.init_tables()
        db.execute(
            "UPDATE tolovapi_orders SET receipt_file_id=?, receipt_kind=?, receipt_at=? WHERE order_id=? AND user_id=?",
            (file_id, kind, tolovapi_service._now(), str(order_id), int(message.from_user.id)),
        )
        bot.send_message(
            message.chat.id,
            f"Чек по заявке #{order_id} получен и передан администраторам. "
            "После проверки фактического поступления денег баланс будет зачислен один раз. "
            "Не отправляйте повторный перевод.",
            reply_markup=topup_receipt_keyboard(),
        )
        caption = (
            "🧾 <b>Заявка на проверку автопополнения</b>\n\n"
            f"Заявка: <code>#{order_id}</code>\n"
            f"Пользователь: <code>{message.from_user.id}</code>\n"
            f"Сумма к зачислению: <b>{uzs(order.get('amount_uzs', 0))}</b> сум\n"
            f"Сумма перевода: <b>{uzs(order.get('transfer_amount_uzs', 0))}</b> сум\n"
            f"Статус провайдера: <b>{h(order.get('status', 'неизвестен'))}</b>\n\n"
            "Сверьте поступление денег. Одобрение начисляет средства один раз."
        )
        markup = kb([[
            btn("✅ Одобрить и зачислить", f"tolovreview:approve:{order_id}"),
            btn("❌ Отклонить", f"tolovreview:reject:{order_id}"),
        ]])
        sent = 0
        for admin_id in config.ADMIN_IDS:
            try:
                if kind == "photo":
                    bot.send_photo(int(admin_id), file_id, caption=caption, parse_mode="HTML", reply_markup=markup)
                else:
                    bot.send_document(int(admin_id), file_id, caption=caption, parse_mode="HTML", reply_markup=markup)
                sent += 1
            except Exception:
                logger.exception("Не удалось отправить чек автопополнения администратору %s", admin_id)
        if sent == 0:
            logger.error("Receipt saved but no admin notification was delivered for TolovAPI order %s", order_id)
    except Exception:
        logger.exception("Ошибка получения чека автопополнения #%s", order_id)
        bot.send_message(message.chat.id, "Не удалось принять чек. Попробуйте ещё раз или обратитесь в поддержку.", reply_markup=topup_receipt_keyboard())


@bot.message_handler(commands=["start"])
def start_handler(message):
    start_notice = None
    started_at = time.perf_counter()
    try:
        user_id = message.from_user.id

        logger.info(
            "START_HANDLER вызван: user_id=%s, text=%r",
            user_id,
            message.text,
        )

        parts = (message.text or "").split(maxsplit=1)
        payload = parts[1].strip() if len(parts) == 2 else ""

        # Send one complete welcome/menu message immediately. The balance and
        # language are refreshed in-place after the database checks below.
        if not payload:
            try:
                start_notice = bot.send_message(
                    message.chat.id,
                    (
                        "Здравствуйте! 👋\n\n"
                        "⭐ Telegram Stars, 💎 Premium и 🎁 Gifts за сумы — "
                        "всё в приложении, в пару касаний.\n\n"
                        "💳 Ваш баланс: обновляется…\n\n"
                        "👇 Выберите нужный раздел:"
                    ),
                    parse_mode="HTML",
                    reply_markup=main_keyboard(),
                    disable_web_page_preview=True,
                )
            except Exception:
                logger.exception("Не удалось сразу показать полное меню /start")

        existing_user = db.get_user(user_id)

        db.upsert_user(
            get_user_info(message.from_user)
        )
        logger.info(
            "START timing user upsert: user_id=%s elapsed=%.3fs",
            user_id,
            time.perf_counter() - started_at,
        )

        if payload.startswith("autotopup_"):
            if not user_has_required_subscription(user_id):
                send_subscription_required(message.chat.id)
                return
            auto_order_id = payload[len("autotopup_"):].strip()
            if not auto_order_id or not auto_order_id.isdigit():
                bot.send_message(message.chat.id, "Некорректная ссылка на заявку.", reply_markup=home_keyboard())
                return
            auto_order = tolovapi_service.get_order(auto_order_id, user_id, refresh=False)
            if not auto_order:
                bot.send_message(message.chat.id, "Заявка не найдена.", reply_markup=home_keyboard())
                return
            if auto_order.get("status") == "paid":
                bot.send_message(message.chat.id, "Оплата уже найдена. Баланс пополнен автоматически.", reply_markup=home_keyboard())
                return
            ask_for_auto_topup_receipt(message, auto_order_id)
            return

        if payload.startswith("topup_"):
            if not user_has_required_subscription(user_id):
                send_subscription_required(message.chat.id)
                return

            topup_id = safe_int(payload[6:])

            if not topup_id or topup_id <= 0:
                bot.send_message(
                    message.chat.id,
                    "Некорректная ссылка на заявку.",
                    reply_markup=home_keyboard(),
                )
                return

            topup = payments.get_topup(topup_id)

            if not topup or int(topup["user_id"]) != user_id:
                bot.send_message(
                    message.chat.id,
                    "Заявка не найдена.",
                    reply_markup=home_keyboard(),
                )
                return

            if str(topup["status"]).lower() != "pending":
                bot.send_message(
                    message.chat.id,
                    "Эта заявка уже обработана или отменена.",
                    reply_markup=home_keyboard(),
                )
                return

            ask_for_topup_receipt(message, topup_id)
            return

        if payload.startswith("supportamt_"):
            if not user_has_required_subscription(user_id):
                send_subscription_required(message.chat.id)
                return
            try:
                raw_support = payload[len("supportamt_"):]
                reference_type = None
                reference_id = None
                if raw_support.startswith("t_"):
                    reference_type = "tolovapi"
                    reference_id, raw_amount = raw_support[2:].rsplit("_", 1)
                    if not reference_id or len(reference_id) > 80:
                        raise ValueError
                    claimed_amount = int(raw_amount)
                    linked_order = tolovapi_service.get_order(reference_id, user_id, refresh=False)
                    if not linked_order:
                        raise ValueError
                else:
                    claimed_amount = int(raw_support)
                if claimed_amount <= 0 or claimed_amount > 100_000_000:
                    raise ValueError
            except (TypeError, ValueError, tolovapi_service.TolovApiError):
                bot.send_message(message.chat.id, "Не удалось распознать сумму или заявку. Откройте поддержку ещё раз.")
                return
            request_key = _support_request_create(
                user_id, "wrong_transfer_amount", claimed_amount,
                reference_type, reference_id,
            )
            bot.send_message(
                message.chat.id,
                (
                    f"Сумма <b>{uzs(claimed_amount)}</b> сум передана на проверку.\n\n"
                    "Чтобы администратор мог проверить перевод, нажмите «Продолжить» и отправьте чек."
                ),
                parse_mode="HTML",
                reply_markup=_support_continue_keyboard(request_key),
            )
            return

        if payload == "support":
            if not user_has_required_subscription(user_id):
                send_subscription_required(message.chat.id)
                return
            send_support_menu(message.chat.id)
            return

        referral_registered = False

        if not existing_user and payload.startswith("ref_"):
            inviter_id = safe_int(payload[4:])

            referral_registered = register_referral(
                user_id,
                inviter_id,
            )

            if referral_registered:
                logger.info(
                    "Реферал зарегистрирован: inviter=%s invitee=%s",
                    inviter_id,
                    user_id,
                )

        wallet = db.get_wallet(user_id)
        balance = wallet["balance_uzs"] if wallet else 0
        language = get_preferred_language(user_id)
        labels = LANGUAGE_TEXT.get(language, LANGUAGE_TEXT["ru"])
        logger.info(
            "START timing wallet/language: user_id=%s elapsed=%.3fs",
            user_id,
            time.perf_counter() - started_at,
        )
        welcome_text = (
            f"{labels['hello']}\n\n"
            f"{labels['intro']}\n\n"
            f"{labels['balance']} <b>{uzs(balance)}</b>\n\n"
            f"{labels['open_shop']}"
        )

        has_subscription = user_has_required_subscription(user_id)
        logger.info(
            "START timing subscription check: user_id=%s elapsed=%.3fs",
            user_id,
            time.perf_counter() - started_at,
        )

        if has_subscription:
            if start_notice:
                try:
                    bot.edit_message_text(
                        welcome_text,
                        chat_id=message.chat.id,
                        message_id=start_notice.message_id,
                        parse_mode="HTML",
                        reply_markup=main_keyboard(user_id),
                        disable_web_page_preview=True,
                    )
                except Exception:
                    # Do not send a second menu: keep the already displayed complete
                    # welcome message and log the edit failure for diagnosis.
                    logger.exception("Не удалось обновить текст единственного меню /start")
            else:
                bot.send_message(
                    message.chat.id,
                    welcome_text,
                    reply_markup=main_keyboard(user_id),
                    disable_web_page_preview=True,
                )

            # Начисление реферального бонуса не должно задерживать приветствие.
            try:
                award_referral_bonus(
                    user_id,
                    "subscription",
                    250,
                    "Бонус за подписку приглашённого пользователя",
                )
            except Exception:
                logger.exception("Не удалось начислить бонус за подписку при /start")
        else:
            if start_notice:
                try:
                    bot.edit_message_text(
                        (
                            "🔒 <b>Для использования Gold Star нужна подписка.</b>\n\n"
                            "Подпишитесь на канал @GoldStarUz_News, затем нажмите "
                            "«Проверить подписку»."
                        ),
                        chat_id=message.chat.id,
                        message_id=start_notice.message_id,
                        parse_mode="HTML",
                        reply_markup=subscription_keyboard(),
                        disable_web_page_preview=True,
                    )
                except Exception:
                    # Avoid a duplicate subscription/menu message if Telegram rejects
                    # editing the initial message.
                    logger.exception("Не удалось обновить единственное сообщение /start для подписки")
            else:
                send_subscription_required(message.chat.id)

            if referral_registered:
                bot.send_message(
                    message.chat.id,
                    (
                        "🎁 <b>Вас пригласили в Gold Star!</b>\n\n"
                        "Когда вы запустите бота и подтвердите подписку "
                        "на @GoldStarUz_News, пригласившему начислится 250 сум. "
                        "После вашего первого "
                        "успешного пополнения — ещё 500 сум."
                    ),
                    disable_web_page_preview=True,
                )

        logger.info(
            "Ответ /start отправлен: user_id=%s",
            user_id,
        )

    except Exception:
        logger.exception("Ошибка команды start")

        try:
            error_text = "Не удалось открыть магазин. Попробуйте позже."
            if start_notice:
                bot.edit_message_text(
                    error_text,
                    chat_id=message.chat.id,
                    message_id=start_notice.message_id,
                )
            else:
                bot.send_message(message.chat.id, error_text)
        except Exception:
            logger.exception(
                "Не удалось отправить сообщение об ошибке /start"
            )


@bot.message_handler(
    func=lambda m: bool(m.text)
    and m.text.strip() == "🏠 Главное меню"
)
def main_menu_text_handler(message):
    try:
        user_id = message.from_user.id
        bot.clear_step_handler_by_chat_id(message.chat.id)
        if not user_has_required_subscription(user_id):
            send_subscription_required(message.chat.id)
            return
        bot.send_message(
            message.chat.id,
            "Выберите нужный раздел:",
            reply_markup=main_keyboard(user_id),
        )
    except Exception:
        logger.exception("Ошибка возврата в главное меню")
        bot.send_message(
            message.chat.id,
            "Не удалось открыть главное меню. Попробуйте ещё раз.",
            reply_markup=home_keyboard(),
        )


@bot.message_handler(commands=["help"])
def help_handler(message):
    if not user_has_required_subscription(message.from_user.id):
        send_subscription_required(message.chat.id)
        return
    send_help_menu(message.chat.id)


def send_support_menu(chat_id):
    bot.send_message(
        chat_id,
        (
            "<b>🎧 Связь с поддержкой Gold Star</b>\n\n"
            "Хотите обратиться в поддержку по вопросу оплаты или работы магазина?"
        ),
        parse_mode="HTML",
        reply_markup=kb([
            [btn("Да, написать", "support:begin")],
            [btn("Нет, остаться", "menu:home")],
        ]),
        disable_web_page_preview=True,
    )


def send_support_issue_menu(chat_id):
    bot.send_message(
        chat_id,
        (
            "<b>Чем помочь?</b>\n\n"
            "Выберите ситуацию, чтобы мы передали обращение команде Gold Star."
        ),
        parse_mode="HTML",
        reply_markup=kb([
            [btn("Баланс не пополнился", "support:notcredited")],
            [btn("Перевёл не ту сумму", "support:amount")],
            [types.InlineKeyboardButton("💬 Другая проблема", url="https://t.me/GoldStar_Community")],
            [btn("⬅️ Назад", "support:open")],
            [btn("🏠 Главное меню", "menu:home")],
        ]),
    )


def _support_request_create(user_id, issue_type, amount=None, reference_type=None, reference_id=None):
    request_key = secrets.token_hex(8)
    timestamp = utc_now()
    db.execute(
        """
        INSERT INTO support_requests
            (request_key, user_id, issue_type, claimed_amount_uzs,
             reference_type, reference_id, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, 'waiting_receipt', ?, ?)
        """,
        (request_key, int(user_id), str(issue_type), amount,
         str(reference_type or "") or None, str(reference_id or "") or None,
         timestamp, timestamp),
    )
    return request_key


def _support_continue_keyboard(request_key):
    return kb([
        [btn("Продолжить", f"support:continue:{request_key}")],
        [btn("❌ Отменить", f"support:cancel:{request_key}")],
        [btn("🏠 Главное меню", "menu:home")],
    ])


def process_support_amount(message):
    raw = (message.text or "").strip()
    user_id = int(message.from_user.id)
    if raw in ("🏠 Главное меню", "❌ Отменить", "/cancel"):
        bot.clear_step_handler_by_chat_id(message.chat.id)
        bot.send_message(
            message.chat.id,
            "Обращение отменено.",
            reply_markup=main_keyboard(user_id),
        )
        return
    try:
        amount = int(raw.replace(" ", "").replace(",", "").replace(".", ""))
        if amount <= 0 or amount > 100_000_000:
            raise ValueError
    except (TypeError, ValueError):
        prompt = bot.send_message(
            message.chat.id,
            "Введите сумму перевода только цифрами, например: 25000.",
            reply_markup=topup_cancel_keyboard(),
        )
        bot.register_next_step_handler(prompt, process_support_amount)
        return

    request_key = _support_request_create(
        user_id, "wrong_transfer_amount", amount
    )
    bot.send_message(
        message.chat.id,
        (
            f"Сумма <b>{uzs(amount)}</b> сохранена.\n\n"
            "Нажмите «Продолжить», после этого бот попросит отправить подтверждение перевода."
        ),
        parse_mode="HTML",
        reply_markup=_support_continue_keyboard(request_key),
    )


@bot.callback_query_handler(func=lambda c: bool(c.data) and c.data == "support:open")
def support_open_callback(call):
    if not user_has_required_subscription(call.from_user.id):
        safe_answer(call.id, "Сначала подтвердите подписку", True)
        send_subscription_required(call.message.chat.id)
        return
    send_support_menu(call.message.chat.id)
    safe_answer(call.id)


@bot.callback_query_handler(func=lambda c: bool(c.data) and c.data == "support:begin")
def support_begin_callback(call):
    send_support_issue_menu(call.message.chat.id)
    safe_answer(call.id)


@bot.callback_query_handler(func=lambda c: bool(c.data) and c.data == "support:amount")
def support_amount_callback(call):
    prompt = bot.send_message(
        call.message.chat.id,
        (
            "<b>Сколько вы перевели?</b>\n\n"
            "Укажите фактическую сумму, которая была списана или отправлена."
        ),
        parse_mode="HTML",
        reply_markup=topup_cancel_keyboard(),
    )
    bot.register_next_step_handler(prompt, process_support_amount)
    safe_answer(call.id)


@bot.callback_query_handler(func=lambda c: bool(c.data) and c.data == "support:notcredited")
def support_notcredited_callback(call):
    request_key = _support_request_create(
        call.from_user.id, "balance_not_credited", None
    )
    bot.send_message(
        call.message.chat.id,
        (
            "Мы поможем проверить пополнение.\n\n"
            "Нажмите «Продолжить», затем отправьте скриншот или файл чека."
        ),
        reply_markup=_support_continue_keyboard(request_key),
    )
    safe_answer(call.id)


@bot.callback_query_handler(func=lambda c: bool(c.data) and c.data.startswith("support:cancel"))
def support_cancel_callback(call):
    request_key = call.data.split(":", 2)[2] if call.data.count(":") >= 2 else ""
    if request_key:
        db.execute(
            """
            UPDATE support_requests
            SET status='cancelled', updated_at=?
            WHERE request_key=? AND user_id=? AND status='waiting_receipt'
            """,
            (utc_now(), request_key, int(call.from_user.id)),
        )
    bot.send_message(
        call.message.chat.id,
        "Обращение отменено.",
        reply_markup=main_keyboard(call.from_user.id),
    )
    safe_answer(call.id, "Отменено")


@bot.callback_query_handler(func=lambda c: bool(c.data) and c.data.startswith("support:continue:"))
def support_continue_callback(call):
    request_key = call.data.rsplit(":", 1)[-1]
    row = db.fetchone(
        "SELECT request_key, user_id, status FROM support_requests WHERE request_key = ?",
        (request_key,),
    )
    if not row or int(row["user_id"]) != int(call.from_user.id):
        safe_answer(call.id, "Обращение не найдено", True)
        return
    if str(row["status"]) != "waiting_receipt":
        safe_answer(call.id, "Это обращение уже обработано", True)
        return

    prompt = bot.send_message(
        call.message.chat.id,
        (
            f"📎 <b>Обращение #{request_key}</b>\n\n"
            "Отправьте скриншот или фотографию чека в этот чат с ботом. "
            "Также можно отправить чек PDF-файлом.\n\n"
            "Пожалуйста, не отправляйте данные карты, PIN-код или SMS-коды."
        ),
        parse_mode="HTML",
        reply_markup=topup_receipt_keyboard(),
    )
    bot.register_next_step_handler(prompt, process_support_receipt, request_key)
    safe_answer(call.id)


def process_support_receipt(message, request_key):
    user_id = int(message.from_user.id)
    raw_text = (message.text or "").strip()
    if raw_text in ("🏠 Главное меню", "❌ Отменить", "/cancel"):
        db.execute(
            """
            UPDATE support_requests
            SET status='cancelled', updated_at=?
            WHERE request_key=? AND user_id=? AND status='waiting_receipt'
            """,
            (utc_now(), request_key, user_id),
        )
        bot.send_message(
            message.chat.id,
            "Отправку чека отменили. Обращение закрыто.",
            reply_markup=main_keyboard(user_id),
        )
        return

    file_id = None
    receipt_kind = None
    if message.photo:
        file_id = message.photo[-1].file_id
        receipt_kind = "photo"
    elif message.document:
        file_id = message.document.file_id
        receipt_kind = "document"

    if not file_id:
        prompt = bot.send_message(
            message.chat.id,
            "Пожалуйста, отправьте именно фотографию или файл чека.",
            reply_markup=topup_receipt_keyboard(),
        )
        bot.register_next_step_handler(prompt, process_support_receipt, request_key)
        return

    row = db.fetchone(
        "SELECT * FROM support_requests WHERE request_key = ? AND user_id = ?",
        (request_key, user_id),
    )
    if not row or str(row["status"]) != "waiting_receipt":
        bot.send_message(
            message.chat.id,
            "Обращение не найдено или уже закрыто.",
            reply_markup=main_keyboard(user_id),
        )
        return

    db.execute(
        """
        UPDATE support_requests
        SET receipt_file_id = ?, receipt_kind = ?, receipt_note = ?,
            status = 'received', updated_at = ?
        WHERE request_key = ? AND user_id = ? AND status = 'waiting_receipt'
        """,
        (file_id, receipt_kind, message.caption or "", utc_now(), request_key, user_id),
    )

    user = db.get_user(user_id) or {}
    username = str(user.get("username") or "").strip().lstrip("@")
    amount = row["claimed_amount_uzs"]
    amount_line = f"\n<b>Фактически перевёл:</b> {uzs(amount)} сум" if amount else ""
    reference_line = (
        f"\n<b>Заявка TolovAPI:</b> <code>#{h(row['reference_id'])}</code>"
        if row.get("reference_type") == "tolovapi" and row.get("reference_id")
        else ""
    )
    caption = (
        "<b>Новое обращение в поддержку Gold Star</b>\n"
        f"<b>Номер:</b> <code>#{request_key}</code>\n"
        f"<b>Проблема:</b> {h(row['issue_type'])}\n"
        f"<b>Пользователь:</b> @{h(username) if username else 'не указан'}\n"
        f"<b>Telegram ID:</b> <code>{user_id}</code>"
        f"{amount_line}{reference_line}\n"
        f"<b>Комментарий:</b> {h(message.caption or 'нет')}"
    )
    sent = 0
    for admin_id in config.ADMIN_IDS:
        try:
            if receipt_kind == "photo":
                bot.send_photo(int(admin_id), file_id, caption=caption, parse_mode="HTML")
            else:
                bot.send_document(int(admin_id), file_id, caption=caption, parse_mode="HTML")
            sent += 1
        except Exception:
            logger.exception("Не удалось отправить обращение поддержки администратору %s", admin_id)

    if sent:
        bot.send_message(
            message.chat.id,
            "✅ Чек получен и передан в поддержку. Мы проверим перевод и свяжемся с вами.",
            reply_markup=main_keyboard(user_id),
        )
    else:
        bot.send_message(
            message.chat.id,
            "Чек сохранён, но уведомить администраторов не удалось. Попробуйте позже или напишите в сообщество поддержки.",
            reply_markup=main_keyboard(user_id),
        )


@bot.message_handler(commands=["support"])
def support_handler(message):
    try:
        user_id = message.from_user.id
        if not user_has_required_subscription(user_id):
            send_subscription_required(message.chat.id)
            return
        send_support_menu(message.chat.id)
    except Exception:
        logger.exception("Ошибка команды support")
        bot.send_message(
            message.chat.id,
            "Не удалось открыть поддержку. Попробуйте ещё раз.",
            reply_markup=main_keyboard(message.from_user.id),
        )


@bot.message_handler(
    func=lambda m: bool(m.text)
    and m.text.strip() in ("🎧 Поддержка", "Поддержка")
)
def support_button_handler(message):
    support_handler(message)


@bot.message_handler(commands=["orders", "myorders"])
def user_orders_handler(message):
    try:
        user_id = message.from_user.id
        if not user_has_required_subscription(user_id):
            send_subscription_required(message.chat.id)
            return

        db.upsert_user(get_user_info(message.from_user))
        rows = db.fetchall(
            """
            SELECT id, product_title, qty, total_price_uzs, status, created_at
            FROM wallet_orders
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT 10
            """,
            (user_id,),
        )

        if not rows:
            bot.send_message(
                message.chat.id,
                "<b>📦 Мои заказы</b>\n\nУ вас пока нет заказов.",
                parse_mode="HTML",
                reply_markup=kb([
                    [types.InlineKeyboardButton("🎧 Поддержка", url="https://t.me/GoldStar_Community")],
                    [btn("🏠 Главное меню", "menu:home")],
                ]),
            )
            return

        status_labels = {
            "pending": "Ожидает обработки",
            "processing": "В обработке",
            "delivered": "Выполнен",
            "cancelled": "Отменён",
            "rejected": "Отклонён",
        }
        lines = ["<b>📦 Мои последние заказы</b>"]
        for row in rows:
            status = str(row["status"] or "").lower()
            status_text = status_labels.get(status, str(row["status"] or "Неизвестно"))
            created_at = str(row["created_at"] or "").strip()
            lines.append(
                f"\n<b>Заказ №{int(row['id'])}</b>\n"
                f"Товар: {h(row['product_title'] or '—')}\n"
                f"Количество: {int(row['qty'] or 1)}\n"
                f"Сумма: <b>{uzs(row['total_price_uzs'] or 0)}</b>\n"
                f"Статус: {h(status_text)}"
                + (f"\nДата: {h(created_at)}" if created_at else "")
            )

        bot.send_message(
            message.chat.id,
            "\n\n".join(lines),
            parse_mode="HTML",
            reply_markup=kb([
                [types.InlineKeyboardButton("🎧 Поддержка", url="https://t.me/GoldStar_Community")],
                [btn("🏠 Главное меню", "menu:home")],
            ]),
            disable_web_page_preview=True,
        )
    except Exception:
        logger.exception("Ошибка команды orders")
        bot.send_message(
            message.chat.id,
            "Не удалось загрузить ваши заказы. Попробуйте позже.",
            reply_markup=main_keyboard(message.from_user.id),
        )


@bot.message_handler(
    func=lambda m: bool(m.text)
    and m.text.strip() in ("❓ Помощь", "Помощь")
)
def help_button_handler(message):
    if not user_has_required_subscription(message.from_user.id):
        send_subscription_required(message.chat.id)
        return
    send_help_menu(message.chat.id)


@bot.callback_query_handler(
    func=lambda c: bool(c.data)
    and c.data.startswith("help:")
)
def help_callback(call):
    try:
        if not call.message:
            safe_answer(call.id, "Сообщение недоступно", True)
            return

        user_id = call.from_user.id
        action = call.data.split(":", 1)[1]

        if not user_has_required_subscription(user_id):
            safe_answer(call.id, "Сначала подпишитесь на обязательный канал", True)
            send_subscription_required(call.message.chat.id)
            return

        if action == "questions":
            show(
                call,
                (
                    "<b>❓ Помощь Gold Star</b>\n\n"
                    "Выберите вопрос, чтобы открыть подробную инструкцию.\n\n"
                    "Если не нашли нужный ответ, нажмите "
                    "«❓ Другой вопрос»."
                ),
                help_keyboard(),
            )
            safe_answer(call.id)
            return

        if action == "other":
            show(
                call,
                (
                    "<b>❓ Другой вопрос</b>\n\n"
                    "Если вы не нашли подходящий ответ в разделе помощи, "
                    "напишите нам в личные сообщения.\n\n"
                    "💬 Поддержка: @GoldStar_Community\n\n"
                    "Мы постараемся помочь вам."
                ),
                other_help_keyboard(),
            )
            safe_answer(call.id)
            return

        if action == "menu":
            show(
                call,
                (
                    f"⭐ <b>{h(config.BRAND)}</b>\n\n"
                    f"{tr(user_id, 'home_title')}\n\n"
                    f"{tr(user_id, 'home_choose')}"
                ),
                main_keyboard(user_id),
            )
            safe_answer(call.id)
            return

        topic = HELP_TOPICS.get(action)

        if not topic:
            safe_answer(call.id, "Раздел не найден", True)
            return

        show(
            call,
            topic["text"],
            help_topic_keyboard(action),
        )

        safe_answer(call.id)

    except Exception:
        logger.exception("Ошибка раздела помощи")
        safe_answer(call.id, "Не удалось открыть раздел", True)


@bot.message_handler(commands=["profile"])
def profile_handler(message):
    try:
        user_id = message.from_user.id
        if not user_has_required_subscription(user_id):
            send_subscription_required(message.chat.id)
            return

        db.upsert_user(
            get_user_info(message.from_user)
        )

        user = db.get_user(user_id)
        wallet = db.get_wallet(user_id)

        if not user:
            bot.send_message(
                message.chat.id,
                tr(user_id, "profile_error"),
                reply_markup=home_keyboard(),
            )
            return

        balance = wallet["balance_uzs"] if wallet else 0
        bonus = wallet["bonus_uzs"] if wallet else 0

        bot.send_message(
            message.chat.id,
            (
                f"<b>{tr(user_id, 'profile_title')}</b>\n\n"
                f"{tr(user_id, 'profile_id')} <code>{user_id}</code>\n"
                f"{tr(user_id, 'name')} {h(user_name(message.from_user))}\n\n"
                f"{tr(user_id, 'main_balance')} <b>{uzs(balance)}</b>\n"
                f"{tr(user_id, 'bonus_balance')} <b>{uzs(bonus)}</b>"
            ),
            reply_markup=home_keyboard(),
        )

    except Exception:
        logger.exception("Ошибка профиля")

        bot.send_message(
            message.chat.id,
            tr(message.from_user.id, "profile_error"),
            reply_markup=home_keyboard(),
        )


@bot.message_handler(
    func=lambda m: bool(m.text)
    and m.text == "Мой профиль"
)
def profile_button_handler(message):
    profile_handler(message)


@bot.message_handler(commands=["topup"])
@bot.message_handler(
    func=lambda m: bool(m.text)
    and m.text == "Пополнить кошелёк"
)
def topup_start_handler(message):
    try:
        if not user_has_required_subscription(message.from_user.id):
            send_subscription_required(message.chat.id)
            return
        db.upsert_user(
            get_user_info(message.from_user)
        )

        send_topup_choice(message.chat.id, message.from_user.id)

    except Exception:
        logger.exception("Ошибка начала пополнения")

        bot.send_message(
            message.chat.id,
            "Не удалось начать пополнение.",
            reply_markup=home_keyboard(),
        )


def process_topup_amount(message):
    text_value = (message.text or "").strip()
    user_id = message.from_user.id
    if text_value == "🏠 Главное меню":
        bot.clear_step_handler_by_chat_id(message.chat.id)
        bot.send_message(
            message.chat.id,
            "Выберите нужный раздел:",
            reply_markup=main_keyboard(user_id),
        )
        return
    if text_value in ("❌ Отменить", "/cancel"):
        cancel_handler(message)
        return

    if not message.text:
        bot.send_message(
            message.chat.id,
            "Отправьте сумму обычным текстом.",
            reply_markup=home_keyboard(),
        )
        return

    try:
        amount = int(
            message.text.strip()
            .replace(" ", "")
            .replace(",", "")
        )

        if not (
            config.TOPUP_MIN_UZS
            <= amount
            <= config.TOPUP_MAX_UZS
        ):
            raise ValueError(
                "Сумма вне допустимого диапазона"
            )

        db.upsert_user(
            get_user_info(message.from_user)
        )

        topup = payments.create_topup(
            user_id=user_id,
            amount_uzs=amount,
            idempotency_key=secrets.token_urlsafe(24),
        )

        topup_id = int(topup["id"])

        bot.send_message(
            message.chat.id,
            (
                f"<b>Заявка №{topup_id}</b>\n\n"
                f"Сумма перевода: <b>{uzs(topup.get('transfer_amount_uzs') or amount)}</b>\n"
                f"На баланс будет зачислено: <b>{uzs(topup.get('amount_uzs') or amount)}</b>\n\n"
                "<b>Реквизиты для оплаты:</b>\n"
                f"{h(config.TOPUP_REQUISITES)}\n\n"
                "После перевода нажмите «Я оплатил». Затем у вас будет 15 минут, чтобы отправить фотографию или файл чека.\n\n"
                "Если чек не поступит за 15 минут, заявка автоматически отменится. Баланс пополняется только после проверки платежа администратором."
            ),
            reply_markup=topup_payment_keyboard(topup_id),
        )

    except ValueError as exc:
        prompt = bot.send_message(
            message.chat.id,
            (
                f"Ошибка: {h(exc)}\n\n"
                "Введите корректную сумму."
            ),
            reply_markup=topup_cancel_keyboard(),
        )

        bot.register_next_step_handler(
            prompt,
            process_topup_amount,
        )

    except Exception:
        logger.exception("Ошибка создания пополнения")

        bot.send_message(
            message.chat.id,
            "Не удалось создать заявку. Попробуйте позже.",
            reply_markup=home_keyboard(),
        )


@bot.callback_query_handler(func=lambda c: bool(c.data) and c.data.startswith("tolovreview:"))
def tolovapi_receipt_decision_callback(call):
    if not is_admin(call.from_user.id):
        safe_answer(call.id, "Доступ запрещён", True)
        return
    try:
        _, decision, order_id = call.data.split(":", 2)
        if decision not in ("approve", "reject") or not order_id.isdigit():
            safe_answer(call.id, "Некорректное действие", True)
            return
        result = tolovapi_service.decide_receipt(order_id, call.from_user.id, decision == "approve")
        safe_answer(call.id, "Заявка уже обработана" if result.get("already_processed") else ("Одобрено и зачислено" if result.get("credited") else "Отклонено"))
        status_text = "✅ Одобрено, средства зачислены." if result.get("credited") else "❌ Отклонено, баланс не изменён."
        try:
            bot.edit_message_caption(status_text, call.message.chat.id, call.message.message_id, parse_mode="HTML", reply_markup=None)
        except Exception:
            bot.send_message(call.message.chat.id, status_text)
        row = db.fetchone("SELECT user_id FROM tolovapi_orders WHERE order_id=?", (order_id,))
        if row:
            uid = int(row["user_id"])
            if result.get("credited"):
                cashback_amount = int(result.get("cashback_uzs") or 0)
                cashback_note = (
                    f"\nКешбэк: +{uzs(cashback_amount)} сум в бонусный баланс."
                    if cashback_amount > 0 else ""
                )
                user_notice = (
                    f"Заявка на автопополнение #{order_id} одобрена. "
                    f"Баланс зачислен.{cashback_note}"
                )
            else:
                user_notice = (
                    f"Заявка на автопополнение #{order_id} отклонена. "
                    "Баланс не изменён."
                )
            bot.send_message(uid, user_notice, reply_markup=main_keyboard(uid))
    except tolovapi_service.TolovApiError as exc:
        safe_answer(call.id, "Не удалось обработать заявку. Попробуйте позже или обратитесь в поддержку.", True)
    except Exception:
        logger.exception("Ошибка решения по чеку автопополнения")
        safe_answer(call.id, "Не удалось обработать заявку", True)


@bot.callback_query_handler(func=lambda c: bool(c.data) and c.data.startswith("topup:paid:"))
def topup_paid_callback(call):
    try:
        topup_id = safe_int(call.data.rsplit(":", 1)[-1])
        user_id = int(call.from_user.id)
        if not topup_id:
            safe_answer(call.id, "Некорректная заявка", True)
            return
        payments.start_topup_receipt_window(topup_id, user_id, minutes=15)
        safe_answer(call.id, "У вас 15 минут для отправки чека")
        prompt = bot.send_message(
            call.message.chat.id,
            f"✅ Заявка №{topup_id}: отметка об оплате принята.\n\n"
            "Теперь отправьте фотографию или файл чека в течение <b>15 минут</b>. "
            "Если чек не поступит вовремя, заявка автоматически отменится.",
            reply_markup=topup_receipt_keyboard(),
        )
        bot.register_next_step_handler(prompt, process_topup_receipt, topup_id)
    except payments.PaymentError:
        safe_answer(call.id, "Не удалось начать отправку чека. Попробуйте позже или обратитесь в поддержку.", True)
    except Exception:
        logger.exception("Ошибка нажатия «Я оплатил»")
        safe_answer(call.id, "Не удалось начать отправку чека. Обратитесь в поддержку.", True)


def process_topup_receipt(message, topup_id):
    text_value = (message.text or "").strip()
    user_id = message.from_user.id
    if text_value == "🏠 Главное меню":
        bot.clear_step_handler_by_chat_id(message.chat.id)
        bot.send_message(
            message.chat.id,
            "Заявка остаётся ожидающей проверки. Выберите нужный раздел:",
            reply_markup=main_keyboard(user_id),
        )
        return
    if text_value in ("❌ Отменить", "/cancel"):
        try:
            payments.cancel_user_topup(
                topup_id=topup_id,
                user_id=user_id,
            )
            bot.send_message(
                message.chat.id,
                f"Заявка №{topup_id} отменена.\nНовая заявка больше не блокируется.",
                reply_markup=types.ReplyKeyboardRemove(),
)
        except payments.PaymentError:
            bot.send_message(
                message.chat.id,
                "Не удалось отменить заявку. Попробуйте ещё раз или обратитесь в поддержку.",
                reply_markup=types.ReplyKeyboardRemove(),
            )
        except Exception:
            logger.exception("Ошибка отмены заявки на пополнение #%s", topup_id)
            bot.send_message(
                message.chat.id,
                "Не удалось отменить заявку. Попробуйте ещё раз.",
                reply_markup=types.ReplyKeyboardRemove(),
            )
        cancel_handler(message)
        return

    try:
        file_id = None

        if message.photo:
            file_id = message.photo[-1].file_id

        elif message.document:
            file_id = message.document.file_id

        if not file_id:
            ask_for_topup_receipt(
                message,
                topup_id,
            )
            return

        topup = payments.attach_topup_receipt(
            topup_id=topup_id,
            user_id=user_id,
            file_id=file_id,
            note=message.caption or "",
        )

        text = (
            "<b>Получен чек пополнения</b>\n\n"
            f"Заявка: #{topup_id}\n"
            f"Пользователь: {user_id}\n"
            f"Сумма: {uzs(topup['amount_uzs'])}\n\n"
            "Проверьте фактическое поступление денег."
        )

        markup = kb([[
            btn("✅ Подтвердить", f"topup:approve:{topup_id}"),
            btn("❌ Отклонить", f"topup:reject:{topup_id}"),
        ]])

        sent = 0

        for admin_id in config.ADMIN_IDS:
            try:
                if message.photo:
                    bot.send_photo(
                        int(admin_id),
                        file_id,
                        caption=text,
                        reply_markup=markup,
                    )
                else:
                    bot.send_document(
                        int(admin_id),
                        file_id,
                        caption=text,
                        reply_markup=markup,
                    )

                sent += 1

            except Exception:
                logger.exception(
                    "Не удалось отправить чек администратору"
                )

        if sent == 0:
            bot.send_message(
                message.chat.id,
                (
                    "Чек сохранён, но не удалось уведомить "
                    "администраторов. Обратитесь в поддержку."
                ),
                reply_markup=home_keyboard(),
            )
            return

        bot.send_message(
            message.chat.id,
            (
                f"Чек по заявке №{topup_id} получен.\n"
                "Заявка ожидает проверки.\n\n"
                "Деньги пока не начислены."
            ),
            reply_markup=types.ReplyKeyboardRemove(),
        )
        bot.send_message(
            message.chat.id,
            "Главное меню:",
            reply_markup=main_keyboard(user_id),
        )

    except ValueError as exc:
        bot.send_message(
            message.chat.id,
            f"Ошибка: {h(exc)}",
            reply_markup=home_keyboard(),
        )

    except Exception:
        logger.exception("Ошибка обработки чека")

        bot.send_message(
            message.chat.id,
            (
                "Не удалось обработать чек. "
                "Обратитесь к администратору."
            ),
            reply_markup=home_keyboard(),
        )


@bot.message_handler(commands=["cancel"])
def cancel_handler(message):
    user_id = message.from_user.id if message.from_user else None
    try:
        bot.clear_step_handler_by_chat_id(
            message.chat.id
        )
    except Exception:
        logger.exception("Ошибка отмены шага")

    bot.send_message(
        message.chat.id,
        "Текущая операция отменена.",
        reply_markup=types.ReplyKeyboardRemove(),
    )
    bot.send_message(
        message.chat.id,
        "Главное меню:",
        reply_markup=main_keyboard(user_id),
    )


AUTO_TEXT = {
    "ru": {
        "choose": "<b>💳 Пополнение кошелька</b>\n\nВыберите способ пополнения:\n\n⚡ <b>По реквизитам</b> — заявка с уникальной суммой перевода; поступление проверяется отдельно.\n🧾 <b>С чеком</b> — отправляете чек, администратор проверяет вручную.",
        "auto_btn": "⚡ Автопополнение",
        "manual_btn": "🧾 Пополнение с чеком",
        "enter": "<b>⚡ Автопополнение</b>\n\nМинимум: {min}\nМаксимум: {max}\n\nОтправьте сумму числом. После создания заявки у вас будет <b>{minutes} мин</b> на перевод точной суммы.",
        "invoice": "<b>💳 Заявка на пополнение №{id}</b>\n\n💸 Перевести: <code>{transfer}</code> сум\n💰 На баланс поступит: <code>{plain}</code> сум\n💳 Карта {type}: <code>{card}</code>\n{holder}\n⏳ Переведите точную сумму до <b>{until}</b> ({minutes} мин).\n\nПосле перевода отправьте чек в поддержку. Баланс будет пополнен после проверки платежа.",
        "holder": "👤 Получатель: <b>{name}</b>\n",
        "busy": "⛔ Сумма <b>{amount}</b> сейчас занята другим пользователем.\n\nОтправьте другую сумму или выберите вариант ниже:",
        "active": "У вас уже есть активная заявка на автопополнение:",
        "paid": "✅ <b>Баланс пополнен автоматически!</b>\n\nЗаявка: №{id}\nЗачислено: <b>{amount}</b>\nТекущий баланс: <b>{balance}</b>",
        "paid_short": "<b>✅ Автопополнение №{id} оплачено</b>\n\nЗачислено: <b>{amount}</b>",
        "expired": "<b>⏰ Заявка №{id} закрыта</b>\n\nВремя на оплату истекло, сумма освобождена.\nЕсли вы уже перевели деньги — напишите в поддержку.",
        "cancelled": "<b>Заявка №{id} отменена</b>\n\nСумма освобождена.",
        "off": "Автопополнение временно недоступно. Используйте пополнение с чеком.",
        "cancel_btn": "❌ Отменить заявку",
        "created": "✅ Заявка создана",
        "bad_amount": "Отправьте сумму числом от {min} до {max}.",
    },
    "uz": {
        "choose": "<b>💳 Hamyonni to‘ldirish</b>\n\nTo‘ldirish usulini tanlang:\n\n⚡ <b>Rekvizitlar orqali</b> — noyob summa bilan ariza yaratiladi, to‘lov alohida tekshiriladi.\n🧾 <b>Chek bilan</b> — chek yuborasiz, administrator qo‘lda tekshiradi.",
        "auto_btn": "⚡ Avto to‘ldirish",
        "manual_btn": "🧾 Chek bilan to‘ldirish",
        "enter": "<b>⚡ Avto to‘ldirish</b>\n\nMinimal: {min}\nMaksimal: {max}\n\nSummani raqam bilan yuboring. Ariza yaratilgach aniq summani o‘tkazish uchun <b>{minutes} daqiqa</b> vaqtingiz bo‘ladi.",
        "invoice": "<b>💳 To‘ldirish arizasi №{id}</b>\n\n💸 O‘tkazish: <code>{transfer}</code> so‘m\n💰 Balansga tushadi: <code>{plain}</code> so‘m\n💳 {type} karta: <code>{card}</code>\n{holder}\n⏳ Aniq summani <b>{until}</b> gacha o‘tkazing ({minutes} daqiqa).\n\nTo‘lovdan keyin chekni yordam xizmatiga yuboring. Balans to‘lov tekshirilgandan so‘ng to‘ldiriladi.",
        "holder": "👤 Qabul qiluvchi: <b>{name}</b>\n",
        "busy": "⛔ <b>{amount}</b> summasi hozir boshqa foydalanuvchi tomonidan band.\n\nBoshqa summa yuboring yoki quyidagilardan birini tanlang:",
        "active": "Sizda faol avto to‘ldirish arizasi bor:",
        "paid": "✅ <b>Balans avtomatik to‘ldirildi!</b>\n\nAriza: №{id}\nTushdi: <b>{amount}</b>\nJoriy balans: <b>{balance}</b>",
        "paid_short": "<b>✅ Avto to‘ldirish №{id} to‘landi</b>\n\nTushdi: <b>{amount}</b>",
        "expired": "<b>⏰ №{id} ariza yopildi</b>\n\nTo‘lov vaqti tugadi, summa bo‘shatildi.\nAgar pulni o‘tkazgan bo‘lsangiz — yordamga yozing.",
        "cancelled": "<b>№{id} ariza bekor qilindi</b>\n\nSumma bo‘shatildi.",
        "off": "Avto to‘ldirish vaqtincha ishlamayapti. Chek bilan to‘ldirishdan foydalaning.",
        "cancel_btn": "❌ Arizani bekor qilish",
        "created": "✅ Ariza yaratildi",
        "bad_amount": "Summani {min} dan {max} gacha raqam bilan yuboring.",
    },
    "en": {
        "choose": "<b>💳 Wallet top-up</b>\n\nChoose a top-up method:\n\n⚡ <b>Bank transfer</b> — a request with a unique transfer amount; payment is checked separately.\n🧾 <b>With receipt</b> — send a receipt, an administrator checks it manually.",
        "auto_btn": "⚡ Auto top-up",
        "manual_btn": "🧾 Top up with receipt",
        "enter": "<b>⚡ Auto top-up</b>\n\nMinimum: {min}\nMaximum: {max}\n\nSend the amount as a number. Once the request is created you will have <b>{minutes} min</b> to transfer the exact amount.",
        "invoice": "<b>💳 Top-up request #{id}</b>\n\n💸 Transfer: <code>{transfer}</code> UZS\n💰 Amount credited: <code>{plain}</code> UZS\n💳 {type} card: <code>{card}</code>\n{holder}\n⏳ Transfer the exact amount before <b>{until}</b> ({minutes} min).\n\nAfter transferring, send the receipt to support. The balance is credited after payment verification.",
        "holder": "👤 Recipient: <b>{name}</b>\n",
        "busy": "⛔ The amount <b>{amount}</b> is currently reserved by another user.\n\nSend another amount or pick one below:",
        "active": "You already have an active auto top-up:",
        "paid": "✅ <b>Balance topped up automatically!</b>\n\nRequest: #{id}\nCredited: <b>{amount}</b>\nCurrent balance: <b>{balance}</b>",
        "paid_short": "<b>✅ Auto top-up #{id} paid</b>\n\nCredited: <b>{amount}</b>",
        "expired": "<b>⏰ Request #{id} closed</b>\n\nThe payment time is over and the amount was released.\nIf you already transferred money, contact support.",
        "cancelled": "<b>Request #{id} cancelled</b>\n\nThe amount was released.",
        "off": "Auto top-up is temporarily unavailable. Use the receipt top-up.",
        "cancel_btn": "❌ Cancel request",
        "created": "✅ Request created",
        "bad_amount": "Send an amount from {min} to {max} as a number.",
    },
}

TASHKENT = timezone(timedelta(hours=5))


def at(user_id, key, **values):
    language = get_preferred_language(user_id)
    table = AUTO_TEXT.get(language, AUTO_TEXT["ru"])
    return table.get(key, AUTO_TEXT["ru"][key]).format(**values)


def send_topup_choice(chat_id, user_id):
    rows = []
    if autopay.card():
        rows.append([btn(at(user_id, "auto_btn"), "atop:auto")])
    rows.append([btn(at(user_id, "manual_btn"), "atop:manual")])
    rows.append([types.InlineKeyboardButton("🎧 Поддержка", url="https://t.me/GoldStar_Community")])
    bot.send_message(chat_id, at(user_id, "choose"), reply_markup=kb(rows))


def start_manual_topup(chat_id, user_id):
    prompt = bot.send_message(
        chat_id,
        (
            f"<b>{tr(user_id, 'topup_title')}</b>\n\n"
            f"{tr(user_id, 'minimum')} {uzs(config.TOPUP_MIN_UZS)}\n"
            f"{tr(user_id, 'maximum')} {uzs(config.TOPUP_MAX_UZS)}\n\n"
            f"{tr(user_id, 'enter_amount')}"
        ),
        reply_markup=topup_cancel_keyboard(),
    )
    bot.register_next_step_handler(prompt, process_topup_amount)


def start_auto_topup(chat_id, user_id):
    # Новые автопополнения создаются в Mini App через TolovAPI.
    # Старые auto_topups остаются в БД и доступны для истории/разбора.
    if not config.WEBAPP_URL:
        bot.send_message(chat_id, "Автопополнение временно недоступно. Откройте магазин Gold Star.", reply_markup=home_keyboard())
        return
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(
        "⚡ Открыть автопополнение",
        web_app=types.WebAppInfo(url=config.WEBAPP_URL),
    ))
    bot.send_message(chat_id, "Создайте заявку на автопополнение через защищённую форму Gold Star:", reply_markup=markup)


def auto_invoice_text(user_id, topup):
    expires = datetime.fromisoformat(str(topup["expires_at"])).astimezone(TASHKENT)
    holder = topup.get("card_holder") or ""
    return at(
        user_id,
        "invoice",
        id=topup["id"],
        plain=int(topup["amount_uzs"]),
        transfer=int(topup.get("transfer_amount_uzs") or topup["amount_uzs"]),
        type=topup["card_type"],
        card=autopay.group_card(topup["card_number"]),
        holder=at(user_id, "holder", name=h(holder)) if holder else "",
        until=expires.strftime("%H:%M:%S"),
        minutes=autopay.WINDOW_SEC // 60,
    )


def auto_invoice_keyboard(user_id, topup_id):
    return kb([
        [btn(at(user_id, "cancel_btn"), f"atop:cancel:{int(topup_id)}")],
        [types.InlineKeyboardButton("🎧 Поддержка", url="https://t.me/GoldStar_Community")],
    ])


def send_auto_invoice(chat_id, user_id, topup):
    sent = bot.send_message(
        chat_id,
        auto_invoice_text(user_id, topup),
        reply_markup=auto_invoice_keyboard(user_id, topup["id"]),
    )
    autopay.bind_message(topup["id"], chat_id, sent.message_id)


def issue_auto_topup(chat_id, user, amount):
    user_id = int(user.id)
    db.upsert_user(get_user_info(user))
    try:
        topup = autopay.create(user_id, amount, "bot", chat_id)
    except autopay.AmountBusy as busy:
        rows = [[btn(f"⚡ {uzs(value)}", f"atop:amt:{value}") for value in busy.suggestions]] if busy.suggestions else []
        prompt = bot.send_message(
            chat_id,
            at(user_id, "busy", amount=uzs(amount)),
            reply_markup=kb(rows) if rows else topup_cancel_keyboard(),
        )
        bot.register_next_step_handler(prompt, process_auto_amount)
        return
    except autopay.ActiveExists as exists:
        bot.send_message(chat_id, at(user_id, "active"), reply_markup=types.ReplyKeyboardRemove())
        send_auto_invoice(chat_id, user_id, exists.topup)
        return
    bot.send_message(chat_id, at(user_id, "created"), reply_markup=types.ReplyKeyboardRemove())
    send_auto_invoice(chat_id, user_id, topup)


def process_auto_amount(message):
    chat_id = message.chat.id
    user_id = message.from_user.id
    text_value = (message.text or "").strip()
    if text_value == "🏠 Главное меню":
        bot.clear_step_handler_by_chat_id(chat_id)
        bot.send_message(chat_id, "Выберите нужный раздел:", reply_markup=main_keyboard(user_id))
        return
    if text_value in ("❌ Отменить", "/cancel"):
        cancel_handler(message)
        return
    digits = text_value.replace(" ", "").replace(",", "").replace(".", "")
    amount = safe_int(digits) if digits.isdigit() else 0
    if not config.TOPUP_MIN_UZS <= amount <= config.TOPUP_MAX_UZS:
        prompt = bot.send_message(
            chat_id,
            at(user_id, "bad_amount", min=uzs(config.TOPUP_MIN_UZS), max=uzs(config.TOPUP_MAX_UZS)),
            reply_markup=topup_cancel_keyboard(),
        )
        bot.register_next_step_handler(prompt, process_auto_amount)
        return
    try:
        issue_auto_topup(chat_id, message.from_user, amount)
    except autopay.AutoPayError:
        logger.exception("Не удалось создать автопополнение")
        bot.send_message(chat_id, "Не удалось создать заявку. Попробуйте позже или обратитесь в поддержку.", reply_markup=types.ReplyKeyboardRemove())
    except Exception:
        logger.exception("Ошибка создания автопополнения в боте")
        bot.send_message(chat_id, "Не удалось создать заявку. Попробуйте позже.", reply_markup=types.ReplyKeyboardRemove())


@bot.callback_query_handler(func=lambda c: bool(c.data) and c.data.startswith("atop:"))
def auto_topup_callback(call):
    try:
        parts = call.data.split(":")
        action = parts[1]
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        if action == "auto":
            bot.clear_step_handler_by_chat_id(chat_id)
            safe_answer(call.id)
            start_auto_topup(chat_id, user_id)
        elif action == "manual":
            bot.clear_step_handler_by_chat_id(chat_id)
            safe_answer(call.id)
            start_manual_topup(chat_id, user_id)
        elif action == "amt":
            bot.clear_step_handler_by_chat_id(chat_id)
            safe_answer(call.id)
            start_auto_topup(chat_id, user_id)
        elif action == "cancel":
            topup = autopay.cancel(safe_int(parts[2]), user_id)
            key = {"paid": "paid_short", "expired": "expired"}.get(topup["status"], "cancelled")
            show(call, at(user_id, key, id=topup["id"], amount=uzs(topup["amount_uzs"])), home_keyboard())
            safe_answer(call.id)
        else:
            safe_answer(call.id, "Неизвестное действие", True)
    except autopay.AutoPayError:
        safe_answer(call.id, "Не удалось выполнить действие. Попробуйте позже или обратитесь в поддержку.", True)
    except Exception:
        logger.exception("Ошибка callback автопополнения")
        safe_answer(call.id, "Не удалось выполнить действие", True)


def _close_auto_message(topup, key):
    user_id = int(topup["user_id"])
    text = at(user_id, key, id=topup["id"], amount=uzs(topup["amount_uzs"]))
    if topup.get("chat_id") and topup.get("message_id"):
        try:
            bot.edit_message_text(
                text=text,
                chat_id=int(topup["chat_id"]),
                message_id=int(topup["message_id"]),
                reply_markup=home_keyboard(),
            )
            return True
        except Exception:
            logger.exception("Не удалось обновить сообщение автопополнения #%s", topup["id"])
    return False


def _autopay_worker():
    while True:
        try:
            for topup in autopay.sweep():
                if topup.get("channel") == "bot":
                    _close_auto_message(topup, "expired")
        except Exception:
            logger.exception("Ошибка фоновой проверки автопополнений")
        time.sleep(5)


def start_autopay_worker():
    global _autopay_thread
    try:
        if _autopay_thread and _autopay_thread.is_alive():
            return
    except NameError:
        pass
    _autopay_thread = threading.Thread(target=_autopay_worker, name="autopay-worker", daemon=True)
    _autopay_thread.start()


@bot.callback_query_handler(func=lambda c: bool(c.data) and c.data.startswith("tolov:"))
def tolovapi_order_callback(call):
    try:
        parts = call.data.split(":")
        action = parts[1] if len(parts) > 1 else ""
        order_id = parts[2] if len(parts) > 2 else ""
        if action == "cancel":
            order = tolovapi_service.get_order(order_id, call.from_user.id, refresh=False)
            if not order:
                safe_answer(call.id, "Заявка не найдена", True)
                return
            safe_answer(call.id, "Заявка уже закрыта", True)
        else:
            safe_answer(call.id)
    except Exception:
        logger.exception("Ошибка callback заявки TolovAPI")
        safe_answer(call.id, "Не удалось выполнить действие", True)


@bot.callback_query_handler(func=lambda c: bool(c.data) and c.data.startswith("autoadm:"))
def auto_admin_callback(call):
    if not is_admin(call.from_user.id):
        safe_answer(call.id, "Доступ запрещён", True)
        return
    try:
        parts = call.data.split(":")
        action = parts[1]
        if action == "home":
            show(call, auto_admin_text(), auto_admin_keyboard())
            safe_answer(call.id)
        elif action == "set":
            card_type = parts[2]
            bot.clear_step_handler_by_chat_id(call.message.chat.id)
            prompt = bot.send_message(
                call.message.chat.id,
                f"<b>Подключение {h(card_type)}</b>\n\nОтправьте номер карты (16 цифр).",
                reply_markup=topup_cancel_keyboard(),
            )
            bot.register_next_step_handler(prompt, auto_admin_card_number, card_type)
            safe_answer(call.id)
        elif action == "off":
            autopay.disable_card(call.from_user.id)
            show(call, auto_admin_text(), auto_admin_keyboard())
            safe_answer(call.id, "Автопополнение выключено")
        else:
            safe_answer(call.id, "Неизвестное действие", True)
    except Exception:
        logger.exception("Ошибка настройки автопополнения")
        safe_answer(call.id, "Не удалось выполнить действие", True)


def auto_admin_text():
    target = autopay.card()
    numbers = autopay.stats()
    if target:
        status = (
            f"Статус: <b>включено</b>\n"
            f"Карта: <b>{target['type']}</b> <code>{target['pretty']}</code>\n"
            f"Получатель: {h(target['holder'] or '—')}\n"
            f"Источник уведомлений: @{target['bot']}\n"
        )
    else:
        status = "Статус: <b>выключено</b>\nКарта не подключена.\n"
    return (
        "<b>⚡ Автопополнение</b>\n\n"
        f"{status}\n"
        f"Окно оплаты: {autopay.WINDOW_SEC // 60} мин\n"
        f"Ожидают оплаты: {numbers['pending']}\n"
        f"Оплачено заявок: {numbers['paid']}\n"
        f"Зачислено: {uzs(numbers['paid_uzs'])}\n\n"
        f"UZCARD → @{config.AUTO_UZCARD_BOT}\n"
        f"HUMO → @{config.AUTO_HUMO_BOT}\n\n"
        f"Подключите @{h(config.BOT_USERNAME)} в Telegram Business аккаунта владельца карты."
    )


def auto_admin_keyboard():
    return kb([
        [btn("Подключить UZCARD", "autoadm:set:UZCARD"), btn("Подключить HUMO", "autoadm:set:HUMO")],
        [btn("Выключить автопополнение", "autoadm:off")],
        [btn("Обновить", "autoadm:home")],
        [btn("Назад", "admin:home")],
    ])


def _admin_step_cancelled(message):
    text_value = (message.text or "").strip()
    if text_value in ("❌ Отменить", "/cancel", "🏠 Главное меню"):
        cancel_handler(message)
        return True
    return False


def auto_admin_card_number(message, card_type):
    if not is_admin(message.from_user.id) or _admin_step_cancelled(message):
        return
    number = "".join(ch for ch in (message.text or "") if ch.isdigit())
    if not 16 <= len(number) <= 19:
        prompt = bot.send_message(message.chat.id, "Номер карты должен содержать 16 цифр. Отправьте ещё раз.", reply_markup=topup_cancel_keyboard())
        bot.register_next_step_handler(prompt, auto_admin_card_number, card_type)
        return
    detected = autopay.detect_type(number)
    if detected and detected != card_type:
        prompt = bot.send_message(message.chat.id, f"Этот номер относится к {detected}. Отправьте номер карты {h(card_type)}.", reply_markup=topup_cancel_keyboard())
        bot.register_next_step_handler(prompt, auto_admin_card_number, card_type)
        return
    prompt = bot.send_message(message.chat.id, "Отправьте имя получателя так, как его увидит пользователь (например, M.Z).", reply_markup=topup_cancel_keyboard())
    bot.register_next_step_handler(prompt, auto_admin_card_holder, card_type, number)


def auto_admin_card_holder(message, card_type, number):
    if not is_admin(message.from_user.id) or _admin_step_cancelled(message):
        return
    try:
        autopay.set_card(message.from_user.id, card_type, number, message.text or "")
        bot.send_message(message.chat.id, "✅ Карта подключена.", reply_markup=types.ReplyKeyboardRemove())
        bot.send_message(message.chat.id, auto_admin_text(), reply_markup=auto_admin_keyboard())
    except autopay.AutoPayError as exc:
        bot.send_message(message.chat.id, h(exc), reply_markup=types.ReplyKeyboardRemove())


@bot.message_handler(
    func=lambda message: bool(message.from_user)
    and _is_telegram_stars_transfer_waiting(message.from_user.id),
    content_types=["text"],
)
def admin_telegram_stars_transfer_amount(message):
    admin_id = int(message.from_user.id)
    if not is_admin(admin_id):
        _clear_telegram_stars_transfer_waiting(admin_id)
        return

    raw_amount = (message.text or "").strip()
    if raw_amount.lower() in ("/cancel", "отмена", "cancel"):
        _clear_telegram_stars_transfer_waiting(admin_id)
        bot.send_message(
            message.chat.id,
            "Перевод отменён.",
            reply_markup=kb([[btn("⭐ Баланс Telegram Stars", "admin:telegramstars")]]),
        )
        return

    if not raw_amount.isdigit():
        bot.send_message(
            message.chat.id,
            "Введите только целое число от 1 до 10 000. Для отмены отправьте «Отмена».",
        )
        return

    amount = int(raw_amount)
    if not 1 <= amount <= 10000:
        bot.send_message(
            message.chat.id,
            "Допустимая сумма: от 1 до 10 000 Stars. Попробуйте ещё раз.",
        )
        return

    _clear_telegram_stars_transfer_waiting(admin_id)
    bot.send_message(
        message.chat.id,
        (
            "<b>Подтвердите перевод</b>\n\n"
            f"С личного Telegram Business-аккаунта на баланс Gold Star будет "
            f"переведено <b>{amount:,} ⭐</b>.\n"
            "После подтверждения отменить перевод через бота нельзя."
        ).replace(",", " "),
        reply_markup=kb([
            [btn(f"✅ Перевести {amount:,} ⭐".replace(",", " "), f"admin:telegramstars_confirm:{amount}")],
            [btn("❌ Отмена", "admin:telegramstars")],
        ]),
    )


@bot.message_handler(commands=["admin"])
def admin_handler(message):
    admin_id = message.from_user.id

    if not is_admin(admin_id):
        bot.send_message(
            message.chat.id,
            "Доступ запрещён.",
        )
        return

    try:
        stats = admin.get_stats(admin_id)

        completed_orders = stats.get(
            "paid_orders",
            stats.get("delivered_orders", 0),
        )

        text = (
            "<b>Панель администратора</b>\n\n"
            f"Пользователей: {stats['users']}\n"
            f"Активных товаров: {stats['products']}\n"
            f"Ожидающих пополнений: {stats['pending_topups']}\n"
            f"Ожидающих заказов: {stats['pending_orders']}\n"
            f"Завершённых заказов: {completed_orders}\n\n"
            f"Баланс пользователей: {uzs(stats['wallet_balance_uzs'])}\n"
            f"Бонусы пользователей: {uzs(stats['wallet_bonus_uzs'])}\n"
            f"Подтверждённые пополнения: {uzs(stats['approved_topups_uzs'])}"
        )

        markup = kb([
            [btn("⚡ Автопополнение", "autoadm:home")],
            [btn("Ожидающие пополнения", "admin:topups")],
            [btn("Последние заказы", "admin:orders")],
            [btn("Последние пользователи", "admin:users")],
            [btn("⭐ PayStars — баланс и каталог", "admin:paystars")],
            [btn("⭐ Telegram Stars бота", "admin:telegramstars")],
        ])

        bot.send_message(
            message.chat.id,
            text,
            reply_markup=markup,
        )

    except Exception:
        logger.exception("Ошибка панели администратора")

        bot.send_message(
            message.chat.id,
            "Не удалось загрузить панель.",
        )


@bot.callback_query_handler(
    func=lambda c: bool(c.data)
    and c.data.startswith("admin:")
)
def admin_callback(call):
    admin_id = call.from_user.id

    if not is_admin(admin_id):
        safe_answer(call.id, "Доступ запрещён", True)
        return

    try:
        parts = call.data.split(":")
        action = parts[1]
        if action != "telegramstars_transfer":
            _clear_telegram_stars_transfer_waiting(admin_id)

        if action == "topups":
            rows = admin.get_topups(
                admin_id,
                status="pending",
                limit=20,
            )

            if not rows:
                show(
                    call,
                    "Ожидающих пополнений нет.",
                    kb([[btn("Назад", "admin:home")]]),
                )
                safe_answer(call.id)
                return

            text = "<b>Ожидающие пополнения</b>\n\n"
            buttons = []

            for row in rows:
                topup_id = row["id"]

                text += (
                    f"#{topup_id} — {uzs(row['amount_uzs'])}\n"
                    f"Пользователь: {row['user_id']}\n"
                    f"Чек: {'есть' if row['receipt_file_id'] else 'нет'}\n\n"
                )

                buttons.append([
                    btn(
                        f"Заявка #{topup_id}",
                        f"admin:topup:{topup_id}",
                    )
                ])

            buttons.append([btn("Назад", "admin:home")])

            show(call, text, kb(buttons))

        elif action == "topup":
            topup_id = int(parts[2])
            row = payments.get_topup(topup_id)

            if not row:
                safe_answer(call.id, "Заявка не найдена", True)
                return

            text = (
                f"<b>Заявка №{topup_id}</b>\n\n"
                f"Пользователь: {row['user_id']}\n"
                f"Сумма: {uzs(row['amount_uzs'])}\n"
                f"Статус: {h(row['status'])}\n"
                f"Чек: {'есть' if row['receipt_file_id'] else 'нет'}"
            )

            buttons = []

            if row["receipt_file_id"] and row["status"] == "pending":
                buttons.append([
                    btn("Подтвердить", f"topup:approve:{topup_id}"),
                    btn("Отклонить", f"topup:reject:{topup_id}"),
                ])

            buttons.append([btn("Назад", "admin:topups")])

            show(call, text, kb(buttons))

        elif action == "orders":
            rows = admin.get_orders(
                admin_id,
                limit=15,
            )

            if not rows:
                show(
                    call,
                    "Заказов пока нет.",
                    kb([[btn("Назад", "admin:home")]]),
                )
                safe_answer(call.id)
                return

            text = "<b>Последние заказы</b>\n\n"
            buttons = []

            for row in rows:
                text += (
                    f"Заказ #{row['id']}\n"
                    f"Пользователь: {row['user_id']}\n"
                    f"Товар: {h(row['product_title'])}\n"
                    f"Сумма: {uzs(row['total_price_uzs'])}\n"
                    f"Статус: {h(row['status'])}\n\n"
                )

                buttons.append([
                    btn(
                        f"Заказ #{row['id']}",
                        f"admin:order:{row['id']}",
                    )
                ])

            buttons.append([btn("Назад", "admin:home")])
            show(call, text, kb(buttons))

        elif action == "order":
            order_id = int(parts[2])

            row = admin.get_order_details(
                admin_id,
                order_id,
            )

            if not row:
                safe_answer(call.id, "Заказ не найден", True)
                return

            text = (
                f"<b>Заказ №{order_id}</b>\n\n"
                f"Пользователь: {row['user_id']}\n"
                f"Товар: {h(row['product_title'])}\n"
                f"Количество: {row['qty']}\n"
                f"Сумма: {uzs(row['total_price_uzs'])}\n"
                f"Баланс использован: {uzs(row['balance_used_uzs'])}\n"
                f"Бонусы использованы: {uzs(row['bonus_used_uzs'])}\n"
                f"Статус: {h(row['status'])}"
            )

            buttons = []

            if row["status"] in ("paid", "processing"):
                buttons.extend([
                    [btn("В обработку", f"admin:orderstatus:{order_id}:processing")],
                    [btn("Выдан", f"admin:orderstatus:{order_id}:delivered")],
                    [btn("Отклонить и вернуть средства", f"admin:orderstatus:{order_id}:rejected")],
                ])

            buttons.append([btn("Назад", "admin:orders")])
            show(call, text, kb(buttons))

        elif action == "orderstatus":
            order_id = int(parts[2])
            status = parts[3]

            if status not in ("processing", "delivered", "rejected"):
                safe_answer(call.id, "Недопустимый статус", True)
                return

            admin.change_order_status(
                admin_id,
                order_id,
                status,
                "Изменено через Telegram",
            )

            row = admin.get_order_details(admin_id, order_id)

            if row:
                actual_status = row["status"]

                status_labels = {
                    "processing": "В обработке",
                    "delivered": "Выдан",
                    "refunded": "Средства возвращены",
                    "rejected": "Отклонён",
                }

                notify(
                    row["user_id"],
                    (
                        f"Статус заказа №{order_id} изменён: "
                        f"<b>{h(status_labels.get(actual_status, actual_status))}</b>"
                    ),
                )

                show(
                    call,
                    (
                        f"Заказ №{order_id}.\n"
                        f"Текущий статус: "
                        f"{h(status_labels.get(actual_status, actual_status))}"
                    ),
                    kb([
                        [btn("К заказам", "admin:orders")],
                        [btn("В панель", "admin:home")],
                    ]),
                )
            else:
                show(
                    call,
                    "Заказ обновлён, но не удалось загрузить его данные.",
                    kb([[btn("Назад", "admin:orders")]]),
                )

        elif action == "users":
            offset = max(0, int(parts[2])) if len(parts) > 2 else 0
            rows = admin.get_users(admin_id, limit=10, offset=offset)
            total = admin.get_stats(admin_id)["users"]
            text = (
                "<b>👥 Пользователи Gold Star</b>\n"
                f"Всего пользователей: <b>{total}</b>\n"
                f"Показаны: {offset + 1}–{min(offset + len(rows), total)}\n"
                "━━━━━━━━━━━━━━━━━━\n\n"
            )

            for row in rows:
                full_name = " ".join(
                    value for value in (
                        str(row["first_name"] or "").strip(),
                        str(row["last_name"] or "").strip(),
                    ) if value
                ) or "Не указано"
                username = str(row["username"] or "").strip()
                username_text = f"@{h(username)}" if username else "не указан"
                joined = h(str(row["created_at"] or "Неизвестно"))
                last_seen = h(str(row["last_seen_at"] or "Нет данных"))
                text += (
                    f"<b>{h(full_name)}</b>\n"
                    f"Username: {username_text}\n"
                    f"Telegram ID: <code>{int(row['telegram_id'])}</code>\n"
                    f"Последний заход: {last_seen}\n"
                    f"Присоединился: {joined}\n\n"
                )

            if not rows:
                text += "Пользователей пока нет.\n"

            buttons = []
            navigation = []
            if offset > 0:
                navigation.append(btn("⬅️ Назад", f"admin:users:{max(0, offset - 10)}"))
            if offset + len(rows) < total:
                navigation.append(btn("Далее ➡️", f"admin:users:{offset + 10}"))
            if navigation:
                buttons.append(navigation)
            buttons.append([btn("↻ Обновить", f"admin:users:{offset}")])
            buttons.append([btn("🏠 В админ-панель", "admin:home")])
            show(call, text, kb(buttons))

        elif action == "telegramstars":
            lines = ["<b>⭐ Баланс Telegram Stars бота</b>"]
            try:
                balance = get_telegram_star_balance()
                lines.extend([
                    "",
                    f"Текущий баланс: <b>{balance:,} ⭐</b>".replace(",", " "),
                    "",
                    "Баланс получен напрямую из Telegram.",
                ])
            except Exception as exc:
                logger.exception("Не удалось получить баланс Telegram Stars")
                lines.extend([
                    "",
                    "Не удалось получить баланс из Telegram.",
                    f"Причина: {h(str(exc))}",
                ])

            show(
                call,
                "\n".join(lines),
                kb([
                    [btn("➕ Перевести Stars со своего аккаунта", "admin:telegramstars_transfer")],
                    [btn("↻ Обновить баланс", "admin:telegramstars")],
                    [btn("⬅️ Назад", "admin:home")],
                ]),
            )

        elif action == "telegramstars_transfer":
            _set_telegram_stars_transfer_waiting(admin_id)
            show(
                call,
                (
                    "<b>➕ Перевод Stars на баланс бота</b>\n\n"
                    "Отправьте количество Stars числом от <b>1 до 10 000</b>.\n"
                    "Деньги будут переведены с подключённого Telegram Business-аккаунта "
                    "на баланс Gold Star. Перед переводом бот попросит подтверждение."
                ),
                kb([[btn("Отмена", "admin:telegramstars")]]),
            )

        elif action == "telegramstars_confirm":
            _clear_telegram_stars_transfer_waiting(admin_id)
            amount = int(parts[2]) if len(parts) > 2 else 0
            if not 1 <= amount <= 10000:
                safe_answer(call.id, "Некорректная сумма", True)
                return
            try:
                transfer_business_stars_from_admin(admin_id, amount)
                try:
                    new_balance = get_telegram_star_balance()
                    balance_line = f"\nБаланс бота: <b>{new_balance:,} ⭐</b>".replace(",", " ")
                except Exception:
                    balance_line = ""
                show(
                    call,
                    f"✅ Перевод выполнен: <b>{amount:,} ⭐</b>{balance_line}".replace(",", " "),
                    kb([
                        [btn("↻ Обновить баланс", "admin:telegramstars")],
                        [btn("⬅️ В админ-панель", "admin:home")],
                    ]),
                )
                safe_answer(call.id, "Stars переведены")
            except Exception as exc:
                logger.exception("Не удалось перевести Business Stars для admin=%s", admin_id)
                show(
                    call,
                    (
                        "<b>❌ Перевод не выполнен</b>\n\n"
                        f"{h(str(exc))}"
                    ),
                    kb([
                        [btn("Попробовать снова", "admin:telegramstars_transfer")],
                        [btn("Назад", "admin:telegramstars")],
                    ]),
                )
                safe_answer(call.id, "Не удалось перевести Stars", True)

        elif action == "paystars":
            # Read-only provider status and gift catalogue. No purchase,
            # transfer, deposit, or order-creation endpoint is called.
            lines = ["<b>⭐ PayStars — состояние подключения</b>"]
            try:
                account_data = paystars.account()
                user_data = account_data.get("user") if isinstance(account_data.get("user"), dict) else {}
                balances = account_data.get("balances") if isinstance(account_data.get("balances"), dict) else {}
                usd_balance = balances.get("USD", "не указан")
                currency = h(str(account_data.get("currency_pref") or "USD"))
                lines.extend([
                    "Подключение: <b>успешно</b>",
                    f"Баланс USD: <b>{h(str(usd_balance))} USD</b>",
                    f"Валюта аккаунта: <b>{currency}</b>",
                ])
                if user_data.get("telegram_id") is not None:
                    lines.append(f"Telegram ID аккаунта: <code>{h(str(user_data['telegram_id']))}</code>")
            except paystars.PayStarsError as exc:
                lines.append("Не удалось проверить аккаунт: " + h(str(exc)))
                show(call, "\n".join(lines), kb([[btn("Назад", "admin:home")]]))
                safe_answer(call.id)
                return

            try:
                market = paystars.market_config()
                lines.extend([
                    "",
                    "<b>Каталог подарков</b>",
                    "Статус рынка: " + ("<b>включён</b>" if market.get("enabled") else "<b>выключен</b>"),
                ])
                if market.get("markup_pct") is not None:
                    lines.append(f"Наценка рынка: <b>{h(str(market['markup_pct']))}%</b>")
            except paystars.PayStarsError as exc:
                lines.append("Настройки каталога: " + h(str(exc)))

            try:
                catalog = paystars.market_gifts(limit=12, sort="price_asc")
                items = catalog.get("items") if isinstance(catalog.get("items"), list) else []
                if not items:
                    lines.append("Подарки в каталоге не найдены.")
                else:
                    for item in items[:12]:
                        if not isinstance(item, dict):
                            continue
                        name = h(str(item.get("name") or "Подарок"))
                        price = h(str(item.get("price_usd") or "—"))
                        number = item.get("num")
                        suffix = f" №{h(str(number))}" if number is not None else ""
                        lines.append(f"• {name}{suffix} — <b>{price} USD</b>")
            except paystars.PayStarsError as exc:
                lines.append("Не удалось загрузить каталог: " + h(str(exc)))

            lines.extend([
                "",
                "<i>Только просмотр. Покупки, переводы и пополнение через панель не выполняются.</i>",
            ])
            show(call, "\n".join(lines), kb([[btn("Обновить", "admin:paystars")], [btn("Назад", "admin:home")]]))

        elif action == "home":
            stats = admin.get_stats(admin_id)

            text = (
                "<b>Панель администратора</b>\n\n"
                f"Пользователей: {stats['users']}\n"
                f"Товаров: {stats['products']}\n"
                f"Ожидающих пополнений: {stats['pending_topups']}\n"
                f"Ожидающих заказов: {stats['pending_orders']}"
            )

            show(
                call,
                text,
                kb([
                    [btn("⚡ Автопополнение", "autoadm:home")],
                    [btn("Пополнения", "admin:topups")],
                    [btn("Заказы", "admin:orders")],
                    [btn("Пользователи", "admin:users")],
                    [btn("⭐ PayStars — баланс и каталог", "admin:paystars")],
                    [btn("⭐ Telegram Stars бота", "admin:telegramstars")],
                ]),
            )

        else:
            safe_answer(call.id, "Неизвестное действие", True)
            return

        safe_answer(call.id)

    except Exception:
        logger.exception("Ошибка callback администратора")
        safe_answer(call.id, "Не удалось выполнить действие", True)


@bot.callback_query_handler(
    func=lambda c: bool(c.data)
    and c.data.startswith("topup:")
)
def topup_admin_callback(call):
    if not is_admin(call.from_user.id):
        safe_answer(call.id, "Доступ запрещён", True)
        return

    try:
        _, action, raw_id = call.data.split(":")
        topup_id = int(raw_id)

        if action == "approve":
            result = admin.approve_topup(
                call.from_user.id,
                topup_id,
                "Подтверждено администратором",
            )

            try:
                award_referral_bonus(
                    result["user_id"],
                    "first_topup",
                    500,
                    "Бонус за первое пополнение приглашённого пользователя",
                )
            except Exception:
                logger.exception(
                    "Не удалось начислить реферальный бонус за пополнение"
                )

            wallet = db.get_wallet(result["user_id"])
            current_balance = int(wallet["balance_uzs"] or 0) if wallet else 0
            notify(
                result["user_id"],
                (
                    "✅ <b>Пополнение успешно зачислено!</b>\n\n"
                    f"Заявка: №{topup_id}\n"
                    f"Начислено: <b>{uzs(result['amount_uzs'])}</b>\n"
                    f"Кешбэк: <b>+{uzs(result.get('cashback_uzs', 0))}</b> в бонусный баланс\n"
                    f"Текущий баланс: <b>{uzs(current_balance)}</b>"
                ),
            )

            show(
                call,
                f"Пополнение №{topup_id} подтверждено.",
                home_keyboard(),
            )
            safe_answer(call.id, "Баланс пополнен")

        elif action == "reject":
            result = admin.reject_topup(
                call.from_user.id,
                topup_id,
                "Отклонено администратором",
            )

            notify(
                result["user_id"],
                (
                    f"Пополнение №{topup_id} отклонено.\n"
                    "Баланс не изменён."
                ),
            )

            show(
                call,
                f"Пополнение №{topup_id} отклонено.",
                home_keyboard(),
            )
            safe_answer(call.id, "Заявка отклонена")

        else:
            safe_answer(call.id, "Неизвестное действие", True)

    except ValueError as exc:
        safe_answer(call.id, str(exc), True)

    except Exception:
        logger.exception("Ошибка обработки пополнения")
        safe_answer(call.id, "Не удалось обработать заявку", True)


def request_admin(message, request_type):
    try:
        db.upsert_user(
            get_user_info(message.from_user)
        )

        text = (
            f"<b>Новая заявка: {h(request_type)}</b>\n\n"
            f"Пользователь: {h(user_name(message.from_user))}\n"
            f"Telegram ID: <code>{message.from_user.id}</code>\n"
            f"Username: @{h(message.from_user.username or 'нет')}\n\n"
            "Пользователь хочет связаться по поводу заказа."
        )

        if notify_admins(text):
            bot.send_message(
                message.chat.id,
                "Заявка отправлена администраторам. Ожидайте ответа.",
                reply_markup=home_keyboard(),
            )
        else:
            bot.send_message(
                message.chat.id,
                "Не удалось отправить заявку. Попробуйте позже.",
                reply_markup=home_keyboard(),
            )

    except Exception:
        logger.exception("Ошибка создания заявки %s", request_type)
        bot.send_message(
            message.chat.id,
            "Не удалось отправить заявку.",
            reply_markup=home_keyboard(),
        )


@bot.message_handler(commands=["premium"])
def premium_handler(message):
    request_admin(message, "Telegram Premium")


@bot.message_handler(commands=["gift"])
def gift_handler(message):
    request_admin(message, "Telegram Gifts")


@bot.message_handler(commands=["stars"])
def stars_handler(message):
    try:
        db.upsert_user(
            get_user_info(message.from_user)
        )

        products = shop.get_products(
            category_slug="other",
            active_only=True,
        )

        buttons = []

        for product in products:
            if product.get("fulfillment_mode") != "xtr":
                continue

            price = safe_int(product.get("price_xtr"))

            if price <= 0:
                continue

            buttons.append([
                btn(
                    f"{product['title']} — {price} ⭐",
                    f"stars:buy:{product['id']}",
                )
            ])

        if not buttons:
            bot.send_message(
                message.chat.id,
                "Сейчас нет товаров для оплаты Telegram Stars.",
                reply_markup=home_keyboard(),
            )
            return

        buttons.append([
            btn("🏠 Главное меню", "menu:home")
        ])

        bot.send_message(
            message.chat.id,
            (
                "<b>Товары за Telegram Stars</b>\n\n"
                "Выберите товар для оплаты."
            ),
            reply_markup=kb(buttons),
        )

    except Exception:
        logger.exception("Ошибка списка Stars")
        bot.send_message(
            message.chat.id,
            "Не удалось загрузить товары.",
            reply_markup=home_keyboard(),
        )


@bot.callback_query_handler(
    func=lambda c: bool(c.data)
    and c.data.startswith("stars:buy:")
)
def stars_buy_callback(call):
    try:
        product_id = int(call.data.split(":")[2])

        if not call.message:
            safe_answer(call.id, "Сообщение недоступно", True)
            return

        db.upsert_user(
            get_user_info(call.from_user)
        )

        payments.create_xtr_invoice(
            bot=bot,
            chat_id=call.message.chat.id,
            user_id=call.from_user.id,
            product_id=product_id,
        )

        safe_answer(call.id, "Счёт создан")

    except ValueError as exc:
        safe_answer(call.id, str(exc), True)

    except Exception:
        logger.exception("Ошибка создания Stars invoice")
        safe_answer(call.id, "Не удалось создать счёт", True)


@bot.pre_checkout_query_handler(
    func=lambda query: True
)
def pre_checkout_handler(query):
    try:
        valid, message = payments.validate_xtr_pre_checkout(query)

        bot.answer_pre_checkout_query(
            query.id,
            ok=valid,
            error_message=None if valid else message,
        )

    except Exception:
        logger.exception("Ошибка pre-checkout")

        try:
            bot.answer_pre_checkout_query(
                query.id,
                ok=False,
                error_message="Не удалось проверить платёж",
            )
        except Exception:
            logger.exception("Не удалось ответить на pre-checkout")


@bot.message_handler(
    content_types=["successful_payment"]
)
def successful_payment_handler(message):
    payment = message.successful_payment
    charge_id = payment.telegram_payment_charge_id

    try:
        result = payments.process_xtr_success(
            user_id=message.from_user.id,
            invoice_payload=payment.invoice_payload,
            currency=payment.currency,
            total_amount=payment.total_amount,
            telegram_charge_id=charge_id,
            provider_charge_id=getattr(payment, "provider_payment_charge_id", "") or "",
        )
        order = result.get("order") or {}
        order_id = order.get("id", "—")
        product_title = order.get("product_title") or "Товар"
        amount_xtr = order.get("amount") or payment.total_amount
        order_status = str(order.get("status") or "")
        needs_review = order_status == "paid_unfulfilled"

        user_text = (
            "<b>Оплата Stars получена!</b>\n\n"
            f"Товар: {h(product_title)}\n"
            f"Сумма: {int(amount_xtr)} ⭐\n"
            f"Заказ: #{h(order_id)}\n"
        )
        if needs_review:
            user_text += "\nЗаказ передан на дополнительную проверку. Не оплачивайте его повторно."
        elif result.get("duplicate"):
            user_text += "\nПлатёж уже был зарегистрирован ранее."
        else:
            user_text += "\nСпасибо за покупку в Gold Star!"
        bot.send_message(message.chat.id, user_text, reply_markup=home_keyboard())

        admin_text = (
            "<b>Оплата Telegram Stars</b>\n\n"
            f"Пользователь: <code>{message.from_user.id}</code>\n"
            f"Товар: {h(product_title)}\n"
            f"Сумма: {int(amount_xtr)} ⭐\n"
            f"Заказ: #{h(order_id)}\n"
            f"Статус: <b>{h(order_status or 'не указан')}</b>"
        )
        if needs_review:
            admin_text += f"\nПричина: {h(order.get('problem') or 'Требуется проверка')}"
        notify_admins(admin_text)

    except Exception:
        logger.exception("Ошибка обработки успешной оплаты Stars")

        try:
            bot.send_message(
                message.chat.id,
                (
                    "Telegram сообщил об успешной оплате, "
                    "но магазин не смог завершить обработку заказа.\n\n"
                    "Не оплачивайте повторно. Обратитесь к администратору "
                    "и укажите ID платежа."
                ),
                reply_markup=home_keyboard(),
            )
        except Exception:
            logger.exception(
                "Не удалось уведомить пользователя о проблеме Stars"
            )

        notify_admins(
            (
                "<b>Требуется сверка платежа Stars</b>\n\n"
                f"Пользователь: {message.from_user.id}\n"
                f"Telegram charge ID:\n<code>{h(charge_id)}</code>\n"
                f"Payload:\n<code>{h(payment.invoice_payload)}</code>\n"
                f"Сумма: {payment.total_amount} {h(payment.currency)}\n\n"
                "Проверьте платёж и состояние заказа в базе данных. "
                "Не начисляйте средства повторно без проверки."
            )
        )


def _ensure_user_blocked_column():
    try:
        cols = {str(r["name"]) for r in db.fetchall("PRAGMA table_info(users)")}
        if cols and "is_blocked" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN is_blocked INTEGER NOT NULL DEFAULT 0")
    except Exception:
        logger.exception("Не удалось проверить колонку is_blocked в users")


try:
    _ensure_user_blocked_column()
except Exception:
    pass


def _block_user_by_admin(admin_id, target_user_id):
    target_user_id = int(target_user_id)
    with db.transaction():
        db.execute(
            "INSERT OR IGNORE INTO users (telegram_id, first_name) VALUES (?, '')",
            (target_user_id,),
        )
        db.execute(
            "UPDATE users SET is_blocked = 1 WHERE telegram_id = ?",
            (target_user_id,),
        )
    try:
        db.record_admin_action(
            admin_id,
            "user_block",
            "user",
            str(target_user_id),
            {"reason": "autopay_alert"},
        )
    except Exception:
        logger.exception("Не удалось записать действие админа при блокировке %s", target_user_id)


def _block_button_keyboard(target_user_id):
    return kb([[
        btn("🚫 Заблокировать", f"apblock:ask:{int(target_user_id)}"),
    ]])


def _confirm_block_keyboard(target_user_id):
    return kb([[
        btn("✅ Да, заблокировать", f"apblock:yes:{int(target_user_id)}"),
        btn("❌ Отмена", f"apblock:no:{int(target_user_id)}"),
    ]])


@bot.callback_query_handler(
    func=lambda c: bool(c.data) and c.data.startswith("apblock:")
)
def autopay_block_callback(call):
    if not is_admin(call.from_user.id):
        safe_answer(call.id, "Доступ запрещён", True)
        return

    try:
        _, step, raw_uid = call.data.split(":", 2)
        target_user_id = int(raw_uid)

        if target_user_id in config.ADMIN_IDS:
            safe_answer(call.id, "Администратора заблокировать нельзя", True)
            return

        if step == "ask":
            base_text = ((call.message.html_text or call.message.text or "") if call.message else "")
            prompt_text = (
                f"{base_text}\n\n"
                f"⚠️ <b>Вы уверены, что хотите заблокировать данного пользователя "
                f"(<code>{target_user_id}</code>)?</b>"
            ).strip()
            if call.message:
                bot.edit_message_text(
                    text=prompt_text,
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                    reply_markup=_confirm_block_keyboard(target_user_id),
                )
            safe_answer(call.id, "Подтвердите блокировку")
            return

        if step == "no":
            raw_text = ((call.message.html_text or call.message.text or "") if call.message else "")
            cleaned_text = raw_text.split("\n\n⚠️ <b>Вы уверены")[0]
            if call.message:
                bot.edit_message_text(
                    text=cleaned_text,
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                    reply_markup=_block_button_keyboard(target_user_id),
                )
            safe_answer(call.id, "Блокировка отменена")
            return

        if step == "yes":
            _block_user_by_admin(call.from_user.id, target_user_id)
            raw_text = ((call.message.html_text or call.message.text or "") if call.message else "")
            cleaned_text = raw_text.split("\n\n⚠️ <b>Вы уверены")[0]
            final_text = (
                f"{cleaned_text}\n\n"
                f"🚫 <b>Пользователь <code>{target_user_id}</code> заблокирован.</b>"
            ).strip()
            if call.message:
                bot.edit_message_text(
                    text=final_text,
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                )
            safe_answer(call.id, "Пользователь заблокирован")
            return

        safe_answer(call.id, "Неизвестное действие", True)

    except Exception:
        logger.exception("Ошибка обработки кнопки блокировки")
        safe_answer(call.id, "Не удалось выполнить действие", True)


def _business_owner_allowed(connection_id):
    info = autopay.connection_owner(connection_id)
    if info is None:
        try:
            connection = bot.get_business_connection(connection_id)
            autopay.remember_connection(connection_id, connection.user.id, connection.is_enabled)
            info = {"owner_id": int(connection.user.id), "enabled": bool(connection.is_enabled)}
        except Exception:
            logger.exception("Не удалось получить данные Telegram Business подключения")
            return False
    return info["enabled"] and info["owner_id"] in config.BUSINESS_OWNER_IDS


def _is_autopay_source(message):
    sender = getattr(message, "from_user", None)
    if not sender or not getattr(message, "business_connection_id", None):
        return False
    return bool(autopay.source_type(getattr(sender, "username", "")))


@bot.business_connection_handler(func=lambda connection: True)
def business_connection_status_handler(connection):
    owner_id = int(connection.user.id)
    enabled = bool(getattr(connection, "is_enabled", False))
    autopay.remember_connection(connection.id, owner_id, enabled)
    allowed = owner_id in config.BUSINESS_OWNER_IDS
    notify_admins(
        "<b>⚡ Gold Star — Telegram Business</b>\n\n"
        f"Аккаунт: <code>{owner_id}</code>\n"
        f"Подключение: <b>{'активно' if enabled else 'отключено'}</b>\n"
        f"Доступ к автопополнению: <b>{'разрешён' if allowed else 'запрещён — аккаунт не в BUSINESS_OWNER_IDS/ADMIN_IDS'}</b>"
    )


@bot.business_message_handler(func=_is_autopay_source, content_types=["text"])
def autopay_business_handler(message):
    sender_username = getattr(getattr(message, "from_user", None), "username", None)
    conn_id = getattr(message, "business_connection_id", None)

    logger.info(
        "[DIAG] business_message: conn_id=%s chat_id=%s msg_id=%s from=@%s text=%r",
        conn_id,
        getattr(getattr(message, "chat", None), "id", None),
        getattr(message, "message_id", None),
        sender_username,
        (message.text or "")[:200],
    )

    allowed = _business_owner_allowed(conn_id)
    logger.info("[DIAG] _business_owner_allowed(%s) -> %s", conn_id, allowed)
    if not allowed:
        logger.warning("[DIAG] Отсечено по проверке владельца Business")
        return

    source = autopay.source_type(sender_username)
    logger.info("[DIAG] source_type(@%s) -> %r", sender_username, source)

    parsed = autopay.parse(message.text)
    logger.info("[DIAG] autopay.parse(...) -> %r", parsed)
    if not parsed:
        return

    event_key = f"{conn_id}:{message.chat.id}:{message.message_id}"
    outcome = autopay.settle(
        source,
        parsed["amount"],
        parsed.get("last4") or "",
        event_key,
        parsed=parsed,
    )
    if outcome.get("result") == "duplicate":
        return

    matched_topup = outcome.get("topup")
    candidate_user_id = (
        int(matched_topup["user_id"])
        if matched_topup and matched_topup.get("user_id")
        else None
    )

    details_lines = [
        "<b>⚡ Поступление по автопополнению</b>",
        f"Сумма: <b>{uzs(parsed['amount'])}</b>",
        f"Карта: {h(source)} *{h(parsed.get('last4') or '????')}",
    ]
    if parsed.get("operation"):
        details_lines.append(f"Операция: {h(parsed['operation'])}")
    if parsed.get("reason"):
        details_lines.append(f"Причина / источник: {h(parsed['reason'])}")
    if parsed.get("tx_time"):
        ok_label = "в окне заявки" if outcome.get("time_ok", True) else "вне окна заявки"
        details_lines.append(f"Время уведомления: <code>{h(parsed['tx_time'])}</code> ({ok_label})")
    if parsed.get("balance_after") is not None:
        details_lines.append(f"Остаток на карте: <b>{uzs(parsed['balance_after'])}</b>")
    if matched_topup and matched_topup.get("id"):
        details_lines.append(f"Заявка-кандидат: <b>#{int(matched_topup['id'])}</b>")
    if candidate_user_id:
        details_lines.append(f"Пользователь: <code>{candidate_user_id}</code>")
    details_lines.append("Баланс изменяется только после проверки по правилам сервиса.")

    markup = _block_button_keyboard(candidate_user_id) if candidate_user_id else None
    notify_admins("\n".join(details_lines), reply_markup=markup)


def _subscription_guard_update(update):
    message = getattr(update, "message", None)
    callback = getattr(update, "callback_query", None)
    payment_message = message and getattr(message, "successful_payment", None)
    pre_checkout = getattr(update, "pre_checkout_query", None)

    if pre_checkout or payment_message:
        return False

    user = None
    chat_id = None
    if message:
        user = message.from_user
        chat_id = message.chat.id
        text_value = (message.text or "").strip()
        if text_value.startswith("/start") or text_value.startswith("/cancel"):
            return False
    elif callback:
        user = callback.from_user
        chat_id = callback.message.chat.id if callback.message else None
        if callback.data in ("sub:verify", "ref:verify"):
            return False
    else:
        return False

    if not user or is_admin(user.id):
        return False

    try:
        if check_referral_subscription(user.id):
            return False
    except Exception:
        logger.exception("Не удалось проверить подписку перед обработкой update")
        if chat_id:
            bot.send_message(
                chat_id,
                "Не удалось проверить подписку через Telegram. Попробуйте позже.",
            )
        if callback:
            safe_answer(callback.id, "Не удалось проверить подписку", True)
        return True

    if chat_id:
        send_subscription_required(chat_id)
    if callback:
        safe_answer(callback.id, "Сначала подпишитесь на обязательный канал", True)
    return True


@app.post("/telegram/webhook")
def telegram_webhook():
    expected_secret = config.WEBHOOK_SECRET

    if not expected_secret:
        logger.error("WEBHOOK_SECRET не задан")
        return jsonify({
            "ok": False,
            "error": "Webhook secret is not configured",
        }), 503

    received_secret = request.headers.get(
        "X-Telegram-Bot-Api-Secret-Token",
        "",
    )

    if not secrets.compare_digest(
        received_secret,
        expected_secret,
    ):
        logger.warning("Webhook: неверный secret token")
        return jsonify({"ok": False}), 403

    try:
        update_data = request.get_json(silent=True)

        if not isinstance(update_data, dict):
            return jsonify({
                "ok": False,
                "error": "Invalid JSON",
            }), 400

        update = types.Update.de_json(update_data)

        if update is None or update.update_id is None:
            return jsonify({
                "ok": False,
                "error": "Invalid Telegram update",
            }), 400

        update_id = int(update.update_id)

        update_type = next(
            (
                name
                for name in (
                    "message",
                    "edited_message",
                    "channel_post",
                    "edited_channel_post",
                    "callback_query",
                    "inline_query",
                    "chosen_inline_result",
                    "shipping_query",
                    "pre_checkout_query",
                    "business_connection",
                    "business_message",
                    "edited_business_message",
                    "deleted_business_messages",
                    "poll",
                    "poll_answer",
                    "my_chat_member",
                    "chat_member",
                    "chat_join_request",
                )
                if getattr(update, name, None) is not None
            ),
            "unknown",
        )

        logger.info(
            "Получено обновление: id=%s, type=%s",
            update_id,
            update_type,
        )

        now_ts = utc_now()
        stale_before = (
            datetime.now(timezone.utc) - timedelta(minutes=5)
        ).isoformat(timespec="seconds")

        with db.transaction():
            db.execute(
                """
                INSERT OR IGNORE INTO inbox_updates(
                    update_id,
                    status,
                    received_at,
                    attempts
                )
                VALUES (?, 'received', ?, 0)
                """,
                (update_id, now_ts),
            )

            claim = db.execute(
                """
                UPDATE inbox_updates
                SET status = 'processing',
                    processing_started_at = ?,
                    attempts = COALESCE(attempts, 0) + 1,
                    error = NULL
                WHERE update_id = ?
                  AND status != 'processed'
                  AND (
                      status != 'processing'
                      OR processing_started_at IS NULL
                      OR julianday(processing_started_at) <= julianday(?)
                  )
                """,
                (now_ts, update_id, stale_before),
            )

            claimed = claim.rowcount == 1

            if not claimed:
                existing = db.fetchone(
                    """
                    SELECT status
                    FROM inbox_updates
                    WHERE update_id = ?
                    """,
                    (update_id,),
                )
                existing_status = (
                    existing["status"]
                    if existing and hasattr(existing, "keys")
                    else existing[0] if existing else None
                )

        if not claimed:
            if existing_status == "processed":
                logger.info(
                    "Повторное обработанное обновление пропущено: %s",
                    update_id,
                )
                return jsonify({
                    "ok": True,
                    "duplicate": True,
                }), 200

            logger.warning(
                "Обновление уже обрабатывается: id=%s, status=%s",
                update_id,
                existing_status,
            )
            return jsonify({
                "ok": False,
                "error": "Update is currently processing",
            }), 503

        try:
            if not _subscription_guard_update(update):
                bot.process_new_updates([update])

            db.execute(
                """
                UPDATE inbox_updates
                SET status = 'processed',
                    processed_at = ?,
                    processing_started_at = NULL,
                    error = NULL
                WHERE update_id = ?
                """,
                (utc_now(), update_id),
            )

            logger.info(
                "Обновление успешно обработано: id=%s",
                update_id,
            )

        except Exception as exc:
            logger.exception(
                "Ошибка обработки update_id=%s",
                update_id,
            )

            db.execute(
                """
                UPDATE inbox_updates
                SET status = 'failed',
                    processing_started_at = NULL,
                    error = ?
                WHERE update_id = ?
                """,
                (str(exc)[:1000], update_id),
            )

            return jsonify({
                "ok": False,
                "error": "Update processing failed",
            }), 500

        return jsonify({"ok": True}), 200

    except Exception:
        logger.exception("Ошибка обработки webhook")
        return jsonify({"ok": False}), 500


@app.get("/")
def index():
    try:
        return app.send_static_file("index.html")

    except Exception:
        logger.exception("Не удалось открыть static/index.html")

        return jsonify({
            "ok": False,
            "error": "Mini App frontend not found: static/index.html",
        }), 404


@app.get("/health")
def health():
    # Keep this endpoint useful as a liveness check, but verify readiness
    # against the shared database as well. The threading.Event is process-local
    # and can be unset in a worker even after another startup worker completed.
    ready = _database_ready.is_set()

    if not ready:
        try:
            # These tables are created by _initialize_database() after db.init_db().
            # A successful query confirms that the application schema is available.
            db.fetchone("SELECT COUNT(*) AS total FROM support_requests")
            db.fetchone("SELECT COUNT(*) AS total FROM user_preferences")
            _database_ready.set()
            ready = True
            logger.info(
                "Database readiness restored from verified application schema"
            )
        except Exception:
            logger.exception(
                "Health check: application database schema is not ready"
            )

    return jsonify({
        "ok": True,
        "service": "Gold Star",
        "database_ready": ready,
    }), 200


@app.errorhandler(404)
def not_found(_error):
    return jsonify({
        "ok": False,
        "error": "Not found",
    }), 404


@app.errorhandler(500)
def internal_error(error):
    logger.error("Ошибка Flask: %s", error)

    return jsonify({
        "ok": False,
        "error": "Internal server error",
    }), 500


def configure_webhook():
    if not config.AUTO_SET_WEBHOOK:
        logger.info("Автоматическая установка webhook отключена")
        return

    if not config.WEBHOOK_URL:
        logger.error("WEBHOOK_URL не задан")
        return

    if not config.WEBHOOK_SECRET:
        logger.error("WEBHOOK_SECRET не задан")
        return

    base_url = (
        config.WEBHOOK_URL
        .strip()
        .rstrip("/")
    )

    suffix = "/telegram/webhook"

    while base_url.endswith(suffix):
        base_url = base_url[:-len(suffix)].rstrip("/")

    webhook_url = base_url + suffix

    if not webhook_url.startswith("https://"):
        logger.error("WEBHOOK_URL должен начинаться с https://")
        return

    try:
        result = bot.set_webhook(
            url=webhook_url,
            secret_token=config.WEBHOOK_SECRET,
            allowed_updates=config.ALLOWED_UPDATES,
        )

        if result:
            logger.info("Webhook установлен: %s", webhook_url)
        else:
            logger.error("Telegram не подтвердил установку webhook")

    except Exception:
        logger.exception("Не удалось установить webhook")


def _database_startup_worker() -> None:
    try:
        logger.info("Database startup: beginning schema initialization")
        _initialize_database()
        _database_ready.set()
        logger.info("Database startup: schema initialization completed")
    except Exception:
        logger.exception("Database startup failed; application routes will remain unavailable")
        return

    if config.AUTO_SET_WEBHOOK:
        configure_webhook()

    start_topup_expiry_worker()
    start_autopay_worker()
    start_tolovapi_expiry_worker()
    logger.info("Database startup: background workers started")


_database_startup_thread = threading.Thread(
    target=_database_startup_worker,
    name="database-startup",
    daemon=True,
)
_database_startup_thread.start()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=8080,
        debug=False,
        threaded=True,
    )