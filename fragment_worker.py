# -*- coding: utf-8 -*-
"""Фоновый воркер очереди автовыдачи Fragment для Gold Star."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import time
from typing import Any

import config
import database as db
from fragment_fulfillment import execute_fragment_fulfillment
from shop import set_fragment_enqueue_hook
from wallet_order_store import WalletOrderStore

logger = logging.getLogger("fragment_worker")


def _detect_postgres() -> bool:
    db_url = (getattr(config, "DATABASE_URL", "") or "").strip().lower()
    return db_url.startswith("postgres://") or db_url.startswith("postgresql://")


def _get_raw_connection():
    """
    Адаптер сырого соединения под WalletOrderStore.
    Если в database.py появится отдельный пул/фабрика — замени на неё.
    """
    is_pg = _detect_postgres()
    if is_pg:
        import psycopg2

        return psycopg2.connect(config.DATABASE_URL)

    import sqlite3

    conn = sqlite3.connect(config.DATABASE_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    return conn


def build_store() -> WalletOrderStore:
    store = WalletOrderStore(
        get_conn=_get_raw_connection,
        is_postgres=_detect_postgres(),
    )
    store.ensure_schema()
    return store


def install_enqueue_hook(store: WalletOrderStore) -> None:
    """Регистрирует постановку новых авто-заказов в fulfillment_jobs."""

    def _on_order_created(order: dict[str, Any]) -> None:
        order_id = order.get("id")
        if order_id is None:
            return
        store.enqueue_order(str(order_id))

    set_fragment_enqueue_hook(_on_order_created)


def _infer_product_type(order: dict[str, Any]) -> str:
    title = str(order.get("product_title") or "").lower()
    kind = str(order.get("paystars_kind") or "").lower()
    if "premium" in title or kind == "premium":
        return "premium"
    return "stars"


async def _noop_admin_notify(text: str) -> None:
    logger.warning("ADMIN_NOTIFY: %s", text)


async def _process_one_order(
    store: WalletOrderStore,
    order_id: str,
    admin_notify=None,
) -> None:
    notify = admin_notify or _noop_admin_notify

    try:
        oid = int(order_id)
    except (TypeError, ValueError):
        store.mark_failed(order_id, "invalid_order_id")
        return

    order = db.q_one("SELECT * FROM wallet_orders WHERE id = ?", (oid,))
    if not order:
        store.mark_failed(order_id, "order_not_found")
        return

    order_dict = dict(order)
    status = str(order_dict.get("status") or "").lower()

    # Не трогаем уже выданные или возвращённые заказы (защита от гонок с админкой).
    if status in ("delivered", "refunded"):
        store.mark_completed(order_id, str(order_dict.get("tx_ref") or f"already_{status}"))
        return

    recipient = str(order_dict.get("recipient") or "").strip()
    qty = int(order_dict.get("qty") or 1)
    product_type = _infer_product_type(order_dict)

    # WalletOrderStore.claim_next_due_jobs уже увеличил attempts и выдал lease.
    # Внутри execute_fragment_fulfillment повторный claim_job вернёт False, если аренда не совпадёт,
    # поэтому для воркера лучше вызывать отправку с проверкой статуса или передавать attempt из БД.
    result = await execute_fragment_fulfillment(
        store=store,
        order_id=str(order_id),
        username=recipient,
        product_type=product_type,  # type: ignore[arg-type]
        quantity=qty,
        admin_notify=notify,
        attempt=1,
        max_attempts=config.FRAGMENT_MAX_ATTEMPTS,
        lease_seconds=config.FRAGMENT_LEASE_SECONDS,
    )

    if result.ok and result.tx_ref:
        store.mark_completed(str(order_id), result.tx_ref)
        store.mark_order_delivered(str(order_id), result.tx_ref)


async def run_worker_loop(
    poll_interval: float = 3.0,
    batch_size: int = 5,
    admin_notify=None,
) -> None:
    store = build_store()
    install_enqueue_hook(store)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    logger.info(
        "Fragment worker started (enabled=%s, modes=%s)",
        config.FRAGMENT_FULFILLMENT_ENABLED,
        config.FRAGMENT_AUTO_MODES,
    )

    while not stop_event.is_set():
        if not config.FRAGMENT_FULFILLMENT_ENABLED:
            await asyncio.sleep(max(5.0, poll_interval))
            continue

        try:
            order_ids = store.claim_next_due_jobs(
                limit=batch_size,
                lease_seconds=config.FRAGMENT_LEASE_SECONDS,
            )
        except Exception as exc:
            logger.exception("Ошибка чтения очереди fulfillment_jobs: %s", exc)
            await asyncio.sleep(poll_interval)
            continue

        if not order_ids:
            await asyncio.sleep(poll_interval)
            continue

        for order_id in order_ids:
            await _process_one_order(store, str(order_id), admin_notify=admin_notify)

    logger.info("Fragment worker stopped")


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    asyncio.run(run_worker_loop())


if __name__ == "__main__":
    main()