"""Безопасная симуляция заказов Fragment для тестирования Gold Star.

Этот модуль не подключается к Fragment, не использует cookies, не подписывает
TON-транзакции, не меняет баланс и не обновляет реальные заказы.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal
from uuid import uuid4

ProductType = Literal["stars", "premium"]


@dataclass(frozen=True)
class DemoPurchase:
    reference: str
    status: Literal["demo_completed"]
    product_type: ProductType
    username: str
    quantity: int
    real_purchase: bool = False
    balance_changed: bool = False
    transaction_sent: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def simulate_fragment_purchase(
    username: str,
    product_type: ProductType,
    quantity: int,
) -> DemoPurchase:
    """Возвращает фиктивный результат; никаких внешних действий не выполняет."""
    clean_username = (username or "").strip().lstrip("@")
    if not clean_username or any(ch.isspace() for ch in clean_username):
        raise ValueError("Укажите корректный Telegram username без пробелов")

    if product_type == "stars":
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 50:
            raise ValueError("Для демо Stars минимальное количество — 50")
    elif product_type == "premium":
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity not in (3, 6, 12):
            raise ValueError("Для демо Premium доступны 3, 6 или 12 месяцев")
    else:
        raise ValueError("Неподдерживаемый тип товара")

    return DemoPurchase(
        reference=f"DEMO-{uuid4().hex[:12].upper()}",
        status="demo_completed",
        product_type=product_type,
        username=clean_username,
        quantity=quantity,
    )
