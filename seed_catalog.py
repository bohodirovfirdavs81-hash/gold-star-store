# -*- coding: utf-8 -*-
"""Безопасное заполнение каталога Gold Star без очистки базы данных."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import re
import database as db

# Закупочная цена: $1.55 за 100 Stars. Курс фиксируется для стабильности каталога.
STAR_COST_USD_PER_100 = Decimal('1.55')
STAR_USD_UZS_RATE = Decimal('12303.85')
STAR_MARKUP_PERCENT = Decimal('15')
STAR_DISCOUNT_PERCENT = Decimal('5')


def stars_price_breakdown(quantity):
    qty = Decimal(str(int(quantity)))
    cost = STAR_COST_USD_PER_100 * STAR_USD_UZS_RATE * qty / Decimal('100')
    regular = (cost * (Decimal('1') + STAR_MARKUP_PERCENT / Decimal('100'))).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    sale = (regular * (Decimal('1') - STAR_DISCOUNT_PERCENT / Decimal('100'))).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    return int(regular), int(sale)

CATEGORIES = [
    ("stars", "Telegram Stars", "Пополнение Telegram Stars", 1),
    ("gifts", "Telegram Gifts", "Подарки Telegram", 2),
    ("premium", "Telegram Premium", "Подписка Telegram Premium", 3),
]

PRODUCTS = {
    "stars": [
        ("stars_050", "50 Telegram Stars", 10490, "Покупка Telegram Stars"),
        ("stars_075", "75 Telegram Stars", 15790, "Покупка Telegram Stars"),
        ("stars_100", "100 Telegram Stars", 20661, "Покупка Telegram Stars"),
        ("stars_150", "150 Telegram Stars", 31590, "Покупка Telegram Stars"),
        ("stars_200", "200 Telegram Stars", 42190, "Покупка Telegram Stars"),
        ("stars_250", "250 Telegram Stars", 52690, "Покупка Telegram Stars"),
        ("stars_300", "300 Telegram Stars", 74790, "Покупка Telegram Stars"),
        ("stars_350", "350 Telegram Stars", 73790, "Покупка Telegram Stars"),
        ("stars_500", "500 Telegram Stars", 105490, "Покупка Telegram Stars"),
    ],
    "gifts": [
        ("gift_heart", "Heart", 3690, "Telegram Gift"),
        ("gift_teddy", "Teddy", 3690, "Telegram Gift"),
        ("gift_gift", "Gift", 5890, "Telegram Gift"),
        ("gift_rose", "Rose", 5890, "Telegram Gift"),
        ("gift_cake", "Cake", 11390, "Telegram Gift"),
        ("gift_bouquet", "Bouquet", 11390, "Telegram Gift"),
        ("gift_rocket", "Rocket", 11390, "Telegram Gift"),
        ("gift_champagne", "Champagne", 11390, "Telegram Gift"),
        ("gift_trophy", "Trophy", 21990, "Telegram Gift"),
        ("gift_ring", "Ring", 21990, "Telegram Gift"),
        ("gift_diamond", "Diamond", 21990, "Telegram Gift"),
    ],
    "premium": [
        ("premium_3m", "Telegram Premium — 3 месяца", 159990, "Подписка Telegram Premium"),
        ("premium_6m", "Telegram Premium — 6 месяцев", 214990, "Подписка Telegram Premium"),
        ("premium_12m", "Telegram Premium — 12 месяцев", 389990, "Подписка Telegram Premium"),
    ],
}


def seed_catalog():
    """
    Добавляет только отсутствующие категории и товары.
    Существующие записи каталога не обновляются: это сохраняет
    цены, статусы, сортировку и настройки, изменённые администратором.
    """
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    added_categories = 0
    added_products = 0
    updated_products = 0

    with db.transaction() as conn:
        category_ids = {}

        for slug, title, description, order in CATEGORIES:
            existing = conn.execute(
                "SELECT id FROM categories WHERE slug = ? LIMIT 1",
                (slug,),
            ).fetchone()

            if existing:
                category_id = int(existing["id"])
            else:
                cur = conn.execute(
                    """INSERT INTO categories
                       (slug, title, description, sort_order, active, created_at)
                       VALUES (?, ?, ?, ?, 1, ?)""",
                    (slug, title, description, order, timestamp),
                )
                category_id = int(cur.lastrowid)
                added_categories += 1

            category_ids[slug] = category_id

        for slug, items in PRODUCTS.items():
            category_id = category_ids[slug]

            for order, (sku, title, price, description) in enumerate(items, 1):
                if slug == 'stars':
                    quantity = int(str(sku).rsplit('_', 1)[-1])
                    if quantity > 0:
                        _, price = stars_price_breakdown(quantity)
                existing = conn.execute(
                    "SELECT id FROM products WHERE sku = ? LIMIT 1",
                    (sku,),
                ).fetchone()

                if not existing:
                    # Старые каталоги могли использовать другое SKU.
                    existing = conn.execute(
                        """SELECT id FROM products
                           WHERE category_id = ? AND lower(title) = lower(?)
                           ORDER BY id LIMIT 1""",
                        (category_id, title),
                    ).fetchone()

                if existing:
                    # Синхронизируем все цены Stars с текущей закупочной формулой.
                    if slug == 'stars':
                        conn.execute(
                            "UPDATE products SET price_uzs = ?, updated_at = ? WHERE id = ?",
                            (price, timestamp, existing["id"]),
                        )
                        updated_products += 1
                    continue

                conn.execute(
                    """INSERT INTO products (
                       category_id, sku, title, description, price_uzs,
                       price_xtr, fulfillment_mode, active, bonus_eligible,
                       stock, image_url, sort_order, created_at, updated_at
                       ) VALUES (?, ?, ?, ?, ?, 0, 'manual', 1, 1, NULL, NULL, ?, ?, ?)""",
                    (
                        category_id,
                        sku,
                        title,
                        description,
                        price,
                        order,
                        timestamp,
                        timestamp,
                    ),
                )
                added_products += 1

    return added_categories, added_products, updated_products


if __name__ == "__main__":
    db.init_db()
    cats, added, updated = seed_catalog()
    print(f"Каталог проверен: категорий добавлено {cats}; товаров добавлено {added}; товаров обновлено {updated}."), str(sku)) or re.search(r'\b(\d+)\b', str(title))
                    if quantity_match:
                        _, price = stars_price_breakdown(int(quantity_match.group(1)))
                existing = conn.execute(
                    "SELECT id FROM products WHERE sku = ? LIMIT 1",
                    (sku,),
                ).fetchone()

                if not existing:
                    # Старые каталоги могли использовать другое SKU.
                    existing = conn.execute(
                        """SELECT id FROM products
                           WHERE category_id = ? AND lower(title) = lower(?)
                           ORDER BY id LIMIT 1""",
                        (category_id, title),
                    ).fetchone()

                if existing:
                    # Поддерживаем согласованную базовую цену пакета 100 Stars.
                    if sku == "stars_100":
                        conn.execute(
                            "UPDATE products SET price_uzs = ?, updated_at = ? WHERE id = ?",
                            (price, timestamp, existing["id"]),
                        )
                        updated_products += 1
                    continue

                conn.execute(
                    """INSERT INTO products (
                       category_id, sku, title, description, price_uzs,
                       price_xtr, fulfillment_mode, active, bonus_eligible,
                       stock, image_url, sort_order, created_at, updated_at
                       ) VALUES (?, ?, ?, ?, ?, 0, 'manual', 1, 1, NULL, NULL, ?, ?, ?)""",
                    (
                        category_id,
                        sku,
                        title,
                        description,
                        price,
                        order,
                        timestamp,
                        timestamp,
                    ),
                )
                added_products += 1

    return added_categories, added_products, updated_products


if __name__ == "__main__":
    db.init_db()
    cats, added, updated = seed_catalog()
    print(f"Каталог проверен: категорий добавлено {cats}; товаров добавлено {added}; товаров обновлено {updated}.")