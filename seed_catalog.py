# -*- coding: utf-8 -*-
"""
Gold Star Store — безопасное добавление каталога.

Скрипт добавляет только отсутствующие категории и товары.
Существующие товары, цены, остатки, пользователи, заказы и балансы не изменяет.

Запуск:
    python seed_catalog.py

Важно: DATABASE_URL должен указывать на ту же Neon-базу, что использует бот.
Не публикуйте DATABASE_URL и другие секреты.
"""

from datetime import datetime, timezone

import database as db


CATEGORIES = [
    ("stars", "Telegram Stars", "Пополнение Telegram Stars", 1),
    ("gifts", "Telegram Gifts", "Подарки Telegram", 2),
    ("premium", "Telegram Premium", "Подписка Telegram Premium", 3),
]

# SKU постоянные. При повторном запуске дубликаты не создаются.
# Цены указаны в сумах.
PRODUCTS = {
    "stars": [
        ("stars_050", "50 Telegram Stars", 10490, 50, "Покупка Telegram Stars"),
        ("stars_075", "75 Telegram Stars", 15790, 75, "Покупка Telegram Stars"),
        ("stars_100", "100 Telegram Stars", 21090, 100, "Покупка Telegram Stars"),
        ("stars_150", "150 Telegram Stars", 31590, 150, "Покупка Telegram Stars"),
        ("stars_200", "200 Telegram Stars", 42190, 200, "Покупка Telegram Stars"),
        ("stars_250", "250 Telegram Stars", 52690, 250, "Покупка Telegram Stars"),
        ("stars_300", "300 Telegram Stars", 74790, 300, "Покупка Telegram Stars"),
        ("stars_350", "350 Telegram Stars", 73790, 350, "Покупка Telegram Stars"),
        ("stars_500", "500 Telegram Stars", 105490, 500, "Покупка Telegram Stars"),
    ],
    "gifts": [
        ("gift_heart", "Heart", 3690, 1, "Telegram Gift"),
        ("gift_teddy", "Teddy", 3690, 1, "Telegram Gift"),
        ("gift_gift", "Gift", 5890, 1, "Telegram Gift"),
        ("gift_rose", "Rose", 5890, 1, "Telegram Gift"),
        ("gift_cake", "Cake", 11390, 1, "Telegram Gift"),
        ("gift_bouquet", "Bouquet", 11390, 1, "Telegram Gift"),
        ("gift_rocket", "Rocket", 11390, 1, "Telegram Gift"),
        ("gift_champagne", "Champagne", 11390, 1, "Telegram Gift"),
        ("gift_trophy", "Trophy", 21990, 1, "Telegram Gift"),
        ("gift_ring", "Ring", 21990, 1, "Telegram Gift"),
        ("gift_diamond", "Diamond", 21990, 1, "Telegram Gift"),
    ],
    "premium": [
        ("premium_3m", "Telegram Premium — 3 месяца", 159990, 3, "Подписка Telegram Premium"),
        ("premium_6m", "Telegram Premium — 6 месяцев", 214990, 6, "Подписка Telegram Premium"),
        ("premium_12m", "Telegram Premium — 12 месяцев", 389990, 12, "Подписка Telegram Premium"),
    ],
}


def seed_catalog():
    added_categories = 0
    added_products = 0
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with db.transaction() as conn:
        # Категории: добавляем только отсутствующие slug.
        for slug, title, description, sort_order in CATEGORIES:
            cur = conn.execute(
                """
                INSERT INTO categories
                    (slug, title, description, sort_order, active, created_at)
                VALUES (?, ?, ?, ?, 1, ?)
                ON CONFLICT(slug) DO NOTHING
                """,
                (slug, title, description, sort_order, timestamp),
            )
            if cur.rowcount == 1:
                added_categories += 1

        category_rows = conn.execute(
            "SELECT id, slug FROM categories WHERE slug IN (?, ?, ?)",
            ("stars", "gifts", "premium"),
        ).fetchall()
        category_ids = {row["slug"]: int(row["id"]) for row in category_rows}

        # Товары: только новые SKU. Никакие существующие значения не обновляются.
        for slug, items in PRODUCTS.items():
            category_id = category_ids.get(slug)
            if not category_id:
                raise RuntimeError(f"Не удалось получить категорию: {slug}")

            for index, (sku, title, price, quantity, description) in enumerate(items, 1):
                cur = conn.execute(
                    """
                    INSERT INTO products (
                        category_id, sku, title, description,
                        price_uzs, price_xtr, fulfillment_mode,
                        active, bonus_eligible, stock, image_url,
                        sort_order, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, 0, 'manual', 1, 1, NULL, NULL, ?, ?, ?)
                    ON CONFLICT(sku) DO NOTHING
                    """,
                    (
                        category_id, sku, title, description,
                        price, index, timestamp, timestamp,
                    ),
                )
                if cur.rowcount == 1:
                    added_products += 1

    return added_categories, added_products


if __name__ == "__main__":
    db.init_db()
    categories_count, products_count = seed_catalog()
    print(
        "Каталог обработан безопасно. "
        f"Добавлено категорий: {categories_count}; "
        f"добавлено товаров: {products_count}. "
        "Существующие записи не изменялись."
    )
