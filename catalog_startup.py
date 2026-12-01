# -*- coding: utf-8 -*-
"""
Gold Star — запуск безопасного заполнения каталога.

Подключите этот модуль в bot.py ПОСЛЕ db.init_db() и миграций:
    import catalog_startup

Модуль не очищает таблицы и не изменяет существующие товары.
"""

import logging

import database as db
from seed_catalog import seed_catalog

logger = logging.getLogger("goldstar.catalog")


def initialize_catalog():
    try:
        categories_added, products_added = seed_catalog()
        logger.info(
            "Каталог проверен: добавлено категорий=%s, товаров=%s",
            categories_added,
            products_added,
        )
        return True
    except Exception:
        logger.exception(
            "Не удалось заполнить каталог. "
            "Существующие данные не удалялись и не изменялись."
        )
        return False


# bot.py должен импортировать этот модуль только после db.init_db()
# и выполнения необходимых миграций.
initialize_catalog()
