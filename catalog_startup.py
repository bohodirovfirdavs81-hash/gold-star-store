# -*- coding: utf-8 -*-
"""Идемпотентное заполнение каталога при старте бота."""
import logging
from seed_catalog import seed_catalog

logger = logging.getLogger("goldstar.catalog")

try:
    categories_added, products_added, products_updated = seed_catalog()
    logger.info(
        "Каталог проверен: добавлено категорий=%s, добавлено товаров=%s, обновлено товаров=%s",
        categories_added, products_added, products_updated,
    )
except Exception:
    # Не очищаем базу и не мешаем запуску бота; ошибка остаётся в Render logs.
    logger.exception("Не удалось синхронизировать каталог Gold Star")