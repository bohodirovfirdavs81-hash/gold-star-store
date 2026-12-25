import asyncio
import os
from dataclasses import dataclass
from typing import Literal

import httpx

from wallet_order_store import WalletOrderStore


@dataclass
class FulfillmentResult:
    ok: bool
    status: Literal["completed", "failed", "retry_later"]
    tx_ref: str | None = None
    error: str | None = None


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
    store: WalletOrderStore,
    order_id: str,
    username: str,
    product_type: Literal["stars", "premium"],
    quantity: int,
    admin_notify,
    *,
    attempt: int = 1,
    max_attempts: int = 5,
    lease_seconds: int = 120,
) -> FulfillmentResult:
    # 1. Атомарная аренда задачи в очереди fulfillment_jobs (без конфликта с ручным paid/processing)
    if not store.claim_job(order_id, lease_seconds=lease_seconds):
        return FulfillmentResult(ok=False, status="retry_later", error="already_claimed")

    clean_username = (username or "").lstrip("@").strip()
    if not clean_username:
        err = "invalid_username"
        store.mark_failed(order_id, err)
        await admin_notify(f"Gold Star | Заказ {order_id}: некорректный username")
        return FulfillmentResult(ok=False, status="failed", error=err)

    try:
        cookies = build_fragment_cookies()
        headers = {
            "User-Agent": os.environ.get("FRAGMENT_USER_AGENT", "Mozilla/5.0"),
            "X-Requested-With": "XMLHttpRequest",
            "Origin": "https://fragment.com",
        }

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

            # TODO: подключить подписанный вызов TON-транзакции и получить tx_hash
            raise NotImplementedError("Подключите подписанный вызов TON-транзакции")

    except (httpx.TimeoutException, httpx.TransportError) as exc:
        err = f"network_error: {exc}"
        if attempt < max_attempts:
            delay = min(1800, 30 * (2 ** (attempt - 1)))
            store.schedule_retry(order_id, err, delay_seconds=delay)
            await admin_notify(
                f"Gold Star | Заказ {order_id}: сбой сети, ретрай через {delay}с"
            )
            return FulfillmentResult(ok=False, status="retry_later", error=err)
        store.mark_failed(order_id, err)
        await admin_notify(f"Gold Star | Заказ {order_id}: исчерпаны ретраи -> {err}")
        return FulfillmentResult(ok=False, status="failed", error=err)

    except Exception as exc:
        err = str(exc)
        store.mark_failed(order_id, err)
        await admin_notify(f"Gold Star | Заказ {order_id}: ошибка выдачи -> {err}")
        return FulfillmentResult(ok=False, status="failed", error=err)


def spawn_fulfillment_task(coro) -> None:
    asyncio.create_task(coro)