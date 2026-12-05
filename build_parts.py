# -*- coding: utf-8 -*-
"""Сборка больших исходников Gold Star из частей перед запуском на Render."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARTS = {
    'bot.py': ['bot.part1.py', 'bot.part2.py'],
    'static/script.js': ['static/script.part1.js', 'static/script.part2.js'],
    'static/style.css': ['static/style.part1.css', 'static/style.part2.css'],
}

def main():
    for destination, sources in PARTS.items():
        target = ROOT / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        content = []
        for source in sources:
            part = ROOT / source
            if not part.is_file():
                raise FileNotFoundError(f"Не найдена часть исходника: {source}")
            content.append(part.read_text(encoding="utf-8"))
        target.write_text("".join(content), encoding="utf-8")
        print(f"Собран {destination}")

if __name__ == "__main__":
    main()
