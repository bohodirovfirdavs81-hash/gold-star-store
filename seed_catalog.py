# -*- coding: utf-8 -*-
"""Безопасное заполнение каталога Gold Star без очистки базы данных."""
from datetime import datetime, timezone
import database as db

CATEGORIES = [
    ("stars", "Telegram Stars", "Пополнение Telegram Stars", 1),
    ("gifts", "Telegram Gifts", "Подарки Telegram", 2),
    ("premium", "Telegram Premium", "Подписка Telegram Premium", 3),
]

PRODUCTS = {
    "stars": [
        ("stars_050", "50 Telegram Stars", 10490, "Покупка Telegram Stars"),
        ("stars_075", "75 Telegram Stars", 15790, "Покупка Telegram Stars"),
        ("stars_100", "100 Telegram Stars", 21090, "Покупка Telegram Stars"),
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
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    added_categories = 0
    added_products = 0
    updated_products = 0

    with db.transaction() as conn:
        category_ids = {}
        for slug, title, description, order in CATEGORIES:
            existing = conn.execute(
                "SELECT id FROM categories WHERE slug = ? LIMIT 1", (slug,)
            ).fetchone()
            if existing:
                category_id = int(existing["id"])
                conn.execute(
                    """UPDATE categories SET title = ?, description = ?,
                       sort_order = ?, active = 1 WHERE id = ?""",
                    (title, description, order, category_id),
                )
            else:
                cur = conn.execute(
                    """INSERT INTO categories
                       (slug, title, description, sort_order, active, created_at)
                       VALUES (?, ?, ?, ?, 1, ?)""",
                    (slug, title, description, order, timestamp),
                )
                category_id = cur.lastrowid
                added_categories += 1
            category_ids[slug] = int(category_id)

        for slug, items in PRODUCTS.items():
            category_id = category_ids[slug]
            for order, (sku, title, price, description) in enumerate(items, 1):
                existing = conn.execute(
                    "SELECT id FROM products WHERE sku = ? LIMIT 1", (sku,)
                ).fetchone()
                if not existing:
                    # Avoid duplicates if an earlier catalog used a different SKU.
                    existing = conn.execute(
                        """SELECT id FROM products
                           WHERE category_id = ? AND lower(title) = lower(?)
                           ORDER BY id LIMIT 1""",
                        (category_id, title),
                    ).fetchone()

                if existing:
                    product_id = int(existing["id"])
                    conn.execute(
                        """UPDATE products SET category_id = ?, title = ?,
                           description = ?, price_uzs = ?, price_xtr = 0,
                           fulfillment_mode = 'manual', active = 1,
                           bonus_eligible = 1, sort_order = ?, updated_at = ?
                           WHERE id = ?""",
                        (category_id, title, description, price, order, timestamp, product_id),
                    )
                    updated_products += 1
                else:
                    conn.execute(
                        """INSERT INTO products (
                           category_id, sku, title, description, price_uzs,
                           price_xtr, fulfillment_mode, active, bonus_eligible,
                           stock, image_url, sort_order, created_at, updated_at
                           ) VALUES (?, ?, ?, ?, ?, 0, 'manual', 1, 1, NULL, NULL, ?, ?, ?)""",
                        (category_id, sku, title, description, price, order, timestamp, timestamp),
                    )
                    added_products += 1

    return added_categories, added_products, updated_products


if __name__ == "__main__":
    db.init_db()
    cats, added, updated = seed_catalog()
    print(f"Каталог проверен: категорий добавлено {cats}; товаров добавлено {added}; товаров обновлено {updated}.")