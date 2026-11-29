Gold Star Store
Telegram-бот и Telegram Mini App магазина Gold Star (Telegram Stars, Telegram Premium, Telegram Gifts) с серверным кошельком в UZS и ручным подтверждением пополнений администратором.
Запуск на Render + Neon PostgreSQL
Build Command: pip install -r requirements.txt
Start Command: gunicorn bot:app --workers 1 --threads 8
Health Check Path: /healthz
Создайте бесплатную PostgreSQL-базу Neon и добавьте её строку подключения в Render как секретную переменную DATABASE_URL.
Для первого запуска новой пустой базы временно добавьте DATABASE_INIT_ALLOWED=true. После успешного первого запуска удалите эту переменную.
На Render запуск без DATABASE_URL блокируется: временная SQLite-база больше не создаётся (GSS_REQUIRE_DATABASE_URL=true).
Важно: этот релиз не переносит данные из старого /tmp/gold_star.db. Если старый файл уже утрачен, восстановить прежние значения балансов из исходного кода невозможно. Новая база будет хранить новые данные постоянно; перенос старых данных возможен только при наличии старого файла БД.
Переменные окружения
Переменная
Обязательная
Описание
BOT_TOKEN
Да
Токен бота от @BotFather
WEBHOOK_URL
Да (для webhook)
Публичный HTTPS-адрес сервиса, например https://gold-star-store.onrender.com
WEBHOOK_SECRET
Да (для webhook)
Секретная строка для заголовка X-Telegram-Bot-Api-Secret-Token
ADMIN_IDS
Да
Telegram ID администраторов через запятую, например 123456789,987654321
TOPUP_REQUISITES
Да
Реквизиты карты/счёта для ручного пополнения баланса
WEBAPP_URL
Нет
URL Mini App (по умолчанию совпадает с WEBHOOK_URL)
DATABASE_URL
Да на Render
Строка подключения PostgreSQL Neon (хранить как секрет)
DATABASE_INIT_ALLOWED
Только первый запуск
Временно true для создания схемы в новой пустой базе; затем удалить
GSS_REQUIRE_DATABASE_URL
Render
Включает fail-closed режим без временной SQLite-базы; задаётся в render.yaml
DATABASE_PATH
Локально
Путь к SQLite для локальной разработки
TOPUP_MIN_UZS
Нет
Минимальная сумма заявки на пополнение в UZS (по умолчанию 5000)
TOPUP_MAX_UZS
Нет
Максимальная сумма заявки на пополнение в UZS (по умолчанию 10000000)
FLASK_SECRET_KEY
Нет
Секретный ключ сессий Flask
INIT_DATA_MAX_AGE_SEC
Нет
Максимальный возраст auth_date в Telegram initData в секундах (по умолчанию 86400)
WORKER_THREADS
Нет
Число потоков обработки апдейтов (по умолчанию 8)
AUTO_SET_WEBHOOK
Нет
Автоматически выставлять webhook при старте (true / false)
PORT
Нет
Порт при локальном запуске python bot.py (по умолчанию 8080)