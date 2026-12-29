import os
import re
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
    # Telegram Business updates are required for the payment-notification receiver.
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


def _env_bool(env_name: str, default: bool = False) -> bool:
    fallback = "true" if default else "false"
    return (os.getenv(env_name, fallback) or "").strip().lower() in (
        "1", "true", "yes", "on"
    )


BOT_TOKEN = (os.getenv("BOT_TOKEN", "") or "").strip()
ADMIN_BOT_TOKEN = (os.getenv("ADMIN_BOT_TOKEN", "") or "").strip()
ADMIN_BOT_PASSWORD = (os.getenv("ADMIN_BOT_PASSWORD", "") or "").strip()
try:
    ADMIN_OWNER_ID = int((os.getenv("ADMIN_OWNER_ID", "0") or "0").strip())
except (TypeError, ValueError):
    ADMIN_OWNER_ID = 0
# Preserve the username of the existing Gold Star bot unless explicitly changed.
BOT_USERNAME = (
    os.getenv("BOT_USERNAME", "GoldStar_uz_bot") or ""
).strip().lstrip("@")

WEBHOOK_URL = (os.getenv("WEBHOOK_URL", "") or "").strip().rstrip("/")
WEBHOOK_SECRET = (os.getenv("WEBHOOK_SECRET", "") or "").strip()
FLASK_SECRET_KEY = (os.getenv("FLASK_SECRET_KEY", "") or "").strip()
WEBAPP_URL = (os.getenv("WEBAPP_URL", "") or "").strip().rstrip("/")
DATABASE_URL = (os.getenv("DATABASE_URL", "") or "").strip()

# PayStars settings. Purchases stay disabled unless explicitly enabled.
PAYSTARS_API_KEY = (os.getenv("PAYSTARS_API_KEY", "") or "").strip()
PAYSTARS_API_BASE = (
    os.getenv("PAYSTARS_API_BASE", "https://paystars.uz/api/v1") or ""
).strip().rstrip("/")
PAYSTARS_MARKUP_PERCENT = min(100, _safe_int("PAYSTARS_MARKUP_PERCENT", 15, 0))
# PayStars is disabled in code; environment variables cannot re-enable purchases.
PAYSTARS_PURCHASES_ENABLED = False

# TgSuperstars catalogue access is read-only; no orders or supplier payments.
TGSUPERSTARS_API_KEY = (os.getenv("TGSUPERSTARS_API_KEY", "") or "").strip()
TGSUPERSTARS_CATALOG_ENABLED = _env_bool("TGSUPERSTARS_CATALOG_ENABLED", False)
TGSUPERSTARS_MARKUP_PERCENT = min(100, _safe_int("TGSUPERSTARS_MARKUP_PERCENT", 15, 0))

# SQLite is retained only for local development; production uses DATABASE_URL.
DATABASE_PATH = (
    os.getenv("DATABASE_PATH", "gold_star.db") or ""
).strip() or "gold_star.db"

BRAND = (os.getenv("BRAND_NAME", "Gold Star") or "").strip() or "Gold Star"
ADMIN_IDS = _parse_admin_ids(os.getenv("ADMIN_IDS", ""))

# Existing manual top-up settings — retained for compatibility.
TOPUP_REQUISITES = (os.getenv("TOPUP_REQUISITES", "") or "").strip()
TOPUP_CARD_TYPE = (
    os.getenv("TOPUP_CARD_TYPE", "UZCARD") or "UZCARD"
).strip().upper() or "UZCARD"
TOPUP_CARD_NUMBER = (os.getenv("TOPUP_CARD_NUMBER", "") or "").strip()
TOPUP_RECIPIENT_NAME = (os.getenv("TOPUP_RECIPIENT_NAME", "") or "").strip()

# Existing CardXabar settings — retained for compatibility.
CARDXABAR_BOT_USERNAME = (
    os.getenv("CARDXABAR_BOT_USERNAME", "cardxabarbot") or "cardxabarbot"
).strip().lstrip("@").lower()
CARDXABAR_CHAT_ID = (os.getenv("CARDXABAR_CHAT_ID", "") or "").strip()

# Automatic top-up remains disabled by default until its matching logic is verified.
AUTO_TOPUP_ENABLED = _env_bool("AUTO_TOPUP_ENABLED", False)
AUTO_CARD_TYPE = (os.getenv("AUTO_CARD_TYPE", "") or "").strip().upper()
AUTO_CARD_NUMBER = (os.getenv("AUTO_CARD_NUMBER", "") or "").strip()
AUTO_CARD_HOLDER = (os.getenv("AUTO_CARD_HOLDER", "Firdavs B.") or "Firdavs B.").strip()

AUTO_UZCARD_BOT = (
    os.getenv("AUTO_UZCARD_BOT", CARDXABAR_BOT_USERNAME)
    or CARDXABAR_BOT_USERNAME
).strip().lstrip("@").lower()
AUTO_HUMO_BOT = (
    os.getenv("AUTO_HUMO_BOT", "humocardbot") or "humocardbot"
).strip().lstrip("@").lower()

_AUTO_LOG_RAW = (os.getenv("AUTO_LOG_CHANNEL_ID", "0") or "").strip()
AUTO_LOG_CHANNEL_ID = (
    int(_AUTO_LOG_RAW) if re.fullmatch(r"-?\d+", _AUTO_LOG_RAW) else 0
)

AUTO_TOPUP_WINDOW_SEC = _safe_int("AUTO_TOPUP_WINDOW_SEC", 300, 60)
AUTO_TOPUP_GRACE_SEC = _safe_int("AUTO_TOPUP_GRACE_SEC", 120, 0)

BUSINESS_OWNER_IDS = _parse_admin_ids(
    os.getenv("BUSINESS_OWNER_IDS", "")
) or ADMIN_IDS

TOPUP_MIN_UZS = _safe_int("TOPUP_MIN_UZS", 5000, 1)
TOPUP_MAX_UZS = max(
    TOPUP_MIN_UZS,
    _safe_int("TOPUP_MAX_UZS", 10000000, TOPUP_MIN_UZS),
)

INIT_DATA_MAX_AGE_SEC = _safe_int("INIT_DATA_MAX_AGE_SEC", 86400, 60)
WORKER_THREADS = _safe_int("WORKER_THREADS", 8, 2)
AUTO_SET_WEBHOOK = _env_bool("AUTO_SET_WEBHOOK", True)
ALLOWED_UPDATES = _parse_allowed_updates(os.getenv("ALLOWED_UPDATES", ""))

# Fragment auto-fulfillment settings (disabled until signing client is wired).
FRAGMENT_FULFILLMENT_ENABLED = _env_bool("FRAGMENT_FULFILLMENT_ENABLED", False)
# Demo mode never contacts Fragment or signs/sends TON transactions.
FRAGMENT_PURCHASE_MODE = (os.getenv("FRAGMENT_PURCHASE_MODE", "demo") or "demo").strip().lower()
if FRAGMENT_PURCHASE_MODE not in ("demo", "off"):
    FRAGMENT_PURCHASE_MODE = "off"
FRAGMENT_MARKUP_PERCENT = min(100, _safe_int("FRAGMENT_MARKUP_PERCENT", 15, 0))
try:
    TON_UZS_RATE = float(os.getenv("TON_UZS_RATE", "9705.88"))
except (TypeError, ValueError):
    TON_UZS_RATE = 9705.88
if TON_UZS_RATE <= 0:
    TON_UZS_RATE = 9705.88
FRAGMENT_AUTO_MODES = tuple(
    m.strip().lower()
    for m in (os.getenv("FRAGMENT_AUTO_MODES", "fragment") or "fragment").split(",")
    if m.strip()
)
FRAGMENT_USER_AGENT = (
    os.getenv("FRAGMENT_USER_AGENT", "Mozilla/5.0") or "Mozilla/5.0"
).strip()
FRAGMENT_LEASE_SECONDS = _safe_int("FRAGMENT_LEASE_SECONDS", 120, 30)
FRAGMENT_MAX_ATTEMPTS = _safe_int("FRAGMENT_MAX_ATTEMPTS", 5, 1)

STEL_SSID = (os.getenv("STEL_SSID", "") or "").strip()
STEL_TON_TOKEN = (os.getenv("STEL_TON_TOKEN", "") or "").strip()
STEL_DT = (os.getenv("STEL_DT", "-300") or "-300").strip()
STEL_TOKEN = (os.getenv("STEL_TOKEN", "") or "").strip()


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

    if not TOPUP_REQUISITES and not TOPUP_CARD_NUMBER:
        errors.append("Задайте TOPUP_CARD_NUMBER или TOPUP_REQUISITES")

    if TOPUP_MIN_UZS <= 0:
        errors.append("TOPUP_MIN_UZS должен быть больше нуля")

    if TOPUP_MAX_UZS < TOPUP_MIN_UZS:
        errors.append("TOPUP_MAX_UZS меньше TOPUP_MIN_UZS")

    return errors