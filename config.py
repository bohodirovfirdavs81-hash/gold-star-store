import os
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()


def _parse_admin_ids(raw: str) -> set[int]:
    ids: set[int] = set()

    for part in (raw or "").replace(";", ",").split(","):
        part = part.strip()

        if part.isdigit():
            value = int(part)
            if value > 0:
                ids.add(value)

    return ids


def _parse_allowed_updates(raw: str) -> list[str]:
    # Business updates are mandatory for the CardXabar receiver.
    # Keep user-configured update types, but never let an ALLOWED_UPDATES
    # override accidentally disable Telegram Business delivery.
    required_updates = [
        "business_connection",
        "business_message",
        "edited_business_message",
        "deleted_business_messages",
    ]
    default_updates = [
        "message",
        "callback_query",
        "pre_checkout_query",
        *required_updates,
    ]

    configured = [item.strip() for item in (raw or "").split(",") if item.strip()]
    result = configured or default_updates
    for update_type in required_updates:
        if update_type not in result:
            result.append(update_type)
    return result


def _safe_int(env_name: str, default: int, min_val: int) -> int:
    raw = (os.getenv(env_name, "") or "").strip()

    if not raw:
        return max(min_val, default)

    try:
        value = int(raw)
    except ValueError:
        return max(min_val, default)

    return max(min_val, value)


BOT_TOKEN = (os.getenv("BOT_TOKEN", "") or "").strip()

BOT_USERNAME = (
    os.getenv("BOT_USERNAME", "GoldStar_uz_bot") or ""
).strip().lstrip("@")

WEBHOOK_URL = (
    os.getenv("WEBHOOK_URL", "") or ""
).strip().rstrip("/")

WEBHOOK_SECRET = (
    os.getenv("WEBHOOK_SECRET", "") or ""
).strip()

FLASK_SECRET_KEY = (
    os.getenv("FLASK_SECRET_KEY", "") or ""
).strip()

WEBAPP_URL = (
    os.getenv("WEBAPP_URL", "") or ""
).strip().rstrip("/")

DATABASE_URL = (os.getenv("DATABASE_URL", "") or "").strip()

# PayStars: ключ хранится только на сервере (Render Environment).
PAYSTARS_API_KEY = (os.getenv("PAYSTARS_API_KEY", "") or "").strip()
PAYSTARS_API_BASE = (
    os.getenv("PAYSTARS_API_BASE", "https://paystars.uz/api/v1") or ""
).strip().rstrip("/")
PAYSTARS_MARKUP_PERCENT = min(100, _safe_int("PAYSTARS_MARKUP_PERCENT", 15, 0))
# Безопасный режим по умолчанию: реальные покупки выключены до проверки
# и отдельного разрешения совершеннолетнего владельца аккаунта.
PAYSTARS_PURCHASES_ENABLED = (
    os.getenv("PAYSTARS_PURCHASES_ENABLED", "false") or ""
).strip().lower() in ("1", "true", "yes", "on")

# SQLite is retained only for local development.
# Render production must use DATABASE_URL.
DATABASE_PATH = (
    os.getenv("DATABASE_PATH", "gold_star.db") or ""
).strip() or "gold_star.db"

BRAND = (
    os.getenv("BRAND_NAME", "Gold Star") or ""
).strip() or "Gold Star"

ADMIN_IDS = _parse_admin_ids(
    os.getenv("ADMIN_IDS", "")
)

# Legacy requisites setting.
# Kept for compatibility with the existing payment system.
TOPUP_REQUISITES = (
    os.getenv("TOPUP_REQUISITES", "") or ""
).strip()

# Top-up card details.
TOPUP_CARD_TYPE = (
    os.getenv("TOPUP_CARD_TYPE", "UZCARD") or "UZCARD"
).strip().upper() or "UZCARD"

TOPUP_CARD_NUMBER = (
    os.getenv("TOPUP_CARD_NUMBER", "") or ""
).strip()

TOPUP_RECIPIENT_NAME = (
    os.getenv("TOPUP_RECIPIENT_NAME", "") or ""
).strip()

# Telegram Business notification source. The sender username is checked
# exactly; an optional chat ID adds a second restriction when configured.
CARDXABAR_BOT_USERNAME = (
    os.getenv("CARDXABAR_BOT_USERNAME", "cardxabarbot") or "cardxabarbot"
).strip().lstrip("@").lower()
CARDXABAR_CHAT_ID = (
    os.getenv("CARDXABAR_CHAT_ID", "") or ""
).strip()

TOPUP_MIN_UZS = _safe_int(
    "TOPUP_MIN_UZS", 5000, 1
)

TOPUP_MAX_UZS = max(
    TOPUP_MIN_UZS,
    _safe_int("TOPUP_MAX_UZS", 10000000, TOPUP_MIN_UZS),
)

INIT_DATA_MAX_AGE_SEC = _safe_int(
    "INIT_DATA_MAX_AGE_SEC", 86400, 60
)

WORKER_THREADS = _safe_int(
    "WORKER_THREADS", 8, 2
)

AUTO_SET_WEBHOOK = (
    os.getenv("AUTO_SET_WEBHOOK", "true") or ""
).strip().lower() in ("1", "true", "yes", "on")

ALLOWED_UPDATES = _parse_allowed_updates(
    os.getenv("ALLOWED_UPDATES", "")
)


def _valid_https_url(value: str) -> bool:
    try:
        parsed = urlparse(value)
        return (
            parsed.scheme == "https"
            and bool(parsed.netloc)
            and not parsed.username
            and not parsed.password
        )
    except Exception:
        return False


def problems() -> list[str]:
    errors: list[str] = []

    if not BOT_TOKEN:
        errors.append("Не задан BOT_TOKEN")

    if AUTO_SET_WEBHOOK:
        if not _valid_https_url(WEBHOOK_URL):
            errors.append("WEBHOOK_URL должен быть корректным HTTPS URL")

        if len(WEBHOOK_SECRET) < 16:
            errors.append("WEBHOOK_SECRET должен содержать минимум 16 символов")

    if not _valid_https_url(WEBAPP_URL):
        errors.append("WEBAPP_URL должен быть корректным HTTPS URL")

    if len(FLASK_SECRET_KEY) < 32:
        errors.append("Задайте отдельный FLASK_SECRET_KEY длиной минимум 32 символа")

    if not ADMIN_IDS:
        errors.append("Не задан ADMIN_IDS")

    # Accept either the legacy requisites setting or a separate card number.
    if not TOPUP_REQUISITES and not TOPUP_CARD_NUMBER:
        errors.append(
            "Задайте TOPUP_CARD_NUMBER или TOPUP_REQUISITES"
        )

    if TOPUP_MIN_UZS <= 0:
        errors.append("TOPUP_MIN_UZS должен быть больше нуля")

    if TOPUP_MAX_UZS < TOPUP_MIN_UZS:
        errors.append("TOPUP_MAX_UZS меньше TOPUP_MIN_UZS")

    return errors