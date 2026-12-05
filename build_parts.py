# -*- coding: utf-8 -*-
"""
Gold Star — проверка готовых объединённых файлов перед запуском Render.
Отдельные файлы .part1 и .part2 больше не используются.
"""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent

REQUIRED_FILES = [
    "bot.py",
    "static/index.html",
    "static/script.js",
    "static/style.css",
]


def main():
    missing = []

    for relative_path in REQUIRED_FILES:
        file_path = ROOT / relative_path

        if not file_path.is_file():
            missing.append(relative_path)
            continue

        if file_path.stat().st_size == 0:
            missing.append(relative_path)
            continue

        print(f"[OK] Найден файл: {relative_path}")

    if missing:
        print("\n[ОШИБКА] Не найдены или пустые файлы:")

        for name in missing:
            print(f" - {name}")

        sys.exit(1)

    print("\nGold Star: все объединённые файлы найдены.")
    print("Сборка может продолжаться.")


if __name__ == "__main__":
    main()
