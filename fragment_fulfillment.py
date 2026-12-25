import asyncio
import os
from dataclasses import dataclass
from typing import Literal, Protocol

import httpx


@dataclass
class FulfillmentResult:
    ok: bool
    status: Literal["completed", "failed", "retry_later"]
    tx_ref: str | None = None
    error: str | None = None


class OrderStore(Protocol):
    """Адаптер под вашу БД (PostgreSQL / SQLite)."""

    def claim_order_for_fulfillment(self, order_id: str) -> bool:
        """Атомарно переводит заказ из 'paid' в 'processing'. False = уже взят."""
        ...

    def mark_completed(self, order_id: str, tx_ref: str) -> None: ...
    def mark_failed(self, order_id: str, error: str) -> None: ...
    def mark_retry(self, order_id: str, error: str) -> None: ...


def build_fragment_cookies() -> dict[str, str]:
    cookies = {
        "stel_ssid": os.environ.get("STEL_SSID", "").strip(),
        "stel_ton_token": os.environ.get("STEL_TON_TOKEN", "").strip(),
        "stel_dt": os.environ.get("STEL_DT", "-300").strip(),
        "stel_token": os.environ.get("STEL_TOKEN", "").strip(),
    }
    missing = [k for k, v in cookies.items() if not v]
    if missing:
        raise RuntimeError(f"Отсутствуют cookie Fragment в env: {', '.join(missing)}")
    return cookies


async def execute_fragment_fulfillment(
    store: OrderStore,
    order_id: str,
    username: str,
    product_type: Literal["stars", "premium"],
    quantity: int,
    admin_notify,
) -> FulfillmentResult:
    # 1. Защита от двойной выдачи при ретраях webhook/оплаты
    if not store.claim_order_for_fulfillment(order_id):
        return FulfillmentResult(ok=False, status="retry_later", error="already_claimed")

    clean_username = username.lstrip("@").strip()
    if not clean_username:
        err = "invalid_username"
        store.mark_failed(order_id, err)
        await admin_notify(f"Gd Star | Заказ {order_id}: некорректный username")
        return FulfillmentResult(ok=False, status="failed", error=err)

    try:
        cookies = build_fragment_cookies()
        headers = {
            "User-Agent": os.environ.get("FRAGMENT_USER_AGENT", "Mozilla/5.0"),
            "X-Requested-With": "XMLHttpRequest",
            "Origin": "https://fragment.com",
        }

        # Здесь подключается ваш фактический клиент подписи TON-транзакции / SDK-обёртка,
        # которая возвращает tx_hash после подтверждения в сети.
        async with httpx.AsyncClient(
            base_url="https://fragment.com",
            headers=headers,
            cookies=cookies,
            timeout=25.0,
        ) as _client:
            if product_type == "stars" and quantity < 50:
                raise ValueError("Минимум для Stars — 50")
            if product_type == "premium" and quantity not in (3, 6, 12):
                raise ValueError("Premium доступен только на 3, 6 или 12 мес.")

            # TODO: вызов метода подписи и отправки транзакции с рабочего TON-кошелька
            raise NotImplementedError("Подключите подписанный вызов TON-транзакции")

    except (httpx.TimeoutException, httpx.TransportError) as exc:
        err = f"network_error: {exc}"
        store.mark_retry(order_id, err)
        await admin_notify(f"Gd Star | Заказ {order_id}: временный сбой сети, ушёл в ретрай")
        return FulfillmentResult(ok=False, status="retry_later", error=err)

    except Exception as exc:
        err = str(exc)
        store.mark_failed(order_id, err)
        await admin_notify(f"Gd Star | Заказ {order_id}: ошибка выдачи -> {err}")
        return FulfillmentResult(ok=False, status="failed", error=err)


def spawn_fulfillment_task(coro) -> None:
    asyncio.create_task(coro)