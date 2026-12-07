# -*- coding: utf-8 -*-
"""
Gold Star Store — база данных.

PostgreSQL (Neon) в production, SQLite только локально; вложенные транзакции и безопасные миграции.
Существующие данные и балансы не удаляются и не обнуляются.
Демонстрационные товары не создаются.
"""

import json
import os
import re
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

import psycopg2
from psycopg2.extras import DictCursor

import config


_LOCAL = threading.local()
SCHEMA_VERSION = "7"


_SERIAL_TABLES = {
    "categories", "products", "cart_items", "wallet_transactions",
    "topups", "wallet_orders", "legacy_orders", "legacy_order_items",
    "payments", "admin_audit_log", "xtr_orders",
}


class _Cursor:
    """Небольшой SQLite-совместимый адаптер поверх psycopg2."""

    def __init__(self, cursor):
        self._cursor = cursor
        self._lastrowid = None
        self._returned_row = None

    @property
    def lastrowid(self):
        return self._lastrowid

    @property
    def rowcount(self):
        return self._cursor.rowcount

    def execute(self, sql, params=()):
        statement, values, wants_id = _prepare_sql(sql, params)
        self._cursor.execute(statement, values)
        self._lastrowid = None
        self._returned_row = None
        if wants_id and self._cursor.description:
            row = self._cursor.fetchone()
            if row is not None:
                self._lastrowid = row["id"]
                self._returned_row = row
        return self

    def executemany(self, sql, params):
        statement, _, _ = _prepare_sql(sql, ())
        self._cursor.executemany(statement, params)
        self._lastrowid = None
        self._returned_row = None
        return self

    def fetchone(self):
        if self._returned_row is not None:
            row = self._returned_row
            self._returned_row = None
            return row
        return self._cursor.fetchone()

    def fetchall(self):
        rows = self._cursor.fetchall()
        if self._returned_row is not None:
            rows.insert(0, self._returned_row)
            self._returned_row = None
        return rows

    def fetchmany(self, size=None):
        if self._returned_row is not None:
            first = self._returned_row
            self._returned_row = None
            rest = self._cursor.fetchmany(max(0, (size or 1) - 1))
            return [first, *rest]
        return self._cursor.fetchmany(size) if size else self._cursor.fetchmany()

    def close(self):
        self._cursor.close()

    def __getattr__(self, name):
        return getattr(self._cursor, name)


def _prepare_sql(sql: str, params=()):
    statement = str(sql).strip()
    values = tuple(params or ())

    # SQLite introspection -> PostgreSQL information_schema.
    pragma = re.fullmatch(
        r"PRAGMA\s+table_info\s*\(\s*[\"']?([A-Za-z_][A-Za-z0-9_]*)[\"']?\s*\)",
        statement,
        flags=re.IGNORECASE,
    )
    if pragma:
        statement = (
            "SELECT ordinal_position - 1 AS cid, column_name AS name "
            "FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = %s "
            "ORDER BY ordinal_position"
        )
        values = (pragma.group(1),)
        return statement, values, False

    ignored_insert = bool(re.search(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", statement, re.I))
    statement = re.sub(
        r"\bINSERT\s+OR\s+IGNORE\s+INTO\b",
        "INSERT INTO",
        statement,
        flags=re.IGNORECASE,
    )
    if ignored_insert and not re.search(r"\bON\s+CONFLICT\b", statement, re.I):
        statement = statement.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"

    statement = re.sub(r"\bBEGIN\s+IMMEDIATE\b", "BEGIN", statement, flags=re.I)
    statement = re.sub(
        r"julianday\(\s*processing_started_at\s*\)\s*<=\s*julianday\(\s*\?\s*\)",
        "processing_started_at::timestamptz <= %s::timestamptz",
        statement,
        flags=re.I,
    )
    statement = re.sub(r"\bAUTOINCREMENT\b", "", statement, flags=re.I)
    statement = re.sub(
        r"\bid\s+INTEGER\s+PRIMARY\s+KEY\s*,?",
        "id SERIAL PRIMARY KEY,",
        statement,
        flags=re.I,
    ) if re.search(r"\bid\s+INTEGER\s+PRIMARY\s+KEY\s*,?", statement, re.I) else statement

    # Add RETURNING id where application code expects SQLite lastrowid.
    insert_match = re.match(
        r'\s*INSERT\s+INTO\s+["`]?([A-Za-z_][A-Za-z0-9_]*)',
        statement,
        flags=re.I,
    )
    wants_id = bool(
        insert_match
        and insert_match.group(1).lower() in _SERIAL_TABLES
        and not re.search(r"\bRETURNING\b", statement, re.I)
    )
    if wants_id:
        statement = statement.rstrip().rstrip(";") + " RETURNING id"

    # Project SQL uses positional SQLite placeholders exclusively.
    statement = statement.replace("?", "%s")
    return statement, values, wants_id


class _Connection:
    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql, params=()):
        cursor = self.raw.cursor(cursor_factory=DictCursor)
        return _Cursor(cursor).execute(sql, params)

    def executemany(self, sql, params):
        cursor = self.raw.cursor(cursor_factory=DictCursor)
        return _Cursor(cursor).executemany(sql, params)

    def executescript(self, script):
        # Schema script contains ordinary DDL statements separated by semicolons.
        for statement in script.split(";"):
            if statement.strip():
                self.execute(statement)

    def cursor(self):
        return self.raw.cursor(cursor_factory=DictCursor)

    def commit(self):
        # При autocommit=True явный BEGIN нужно завершать SQL-командой COMMIT.
        if self.raw.autocommit:
            cursor = self.raw.cursor()
            try:
                cursor.execute("COMMIT")
            finally:
                cursor.close()
        else:
            self.raw.commit()

    def rollback(self):
        # Аналогично, для явной транзакции используем SQL ROLLBACK.
        if self.raw.autocommit:
            cursor = self.raw.cursor()
            try:
                cursor.execute("ROLLBACK")
            finally:
                cursor.close()
        else:
            self.raw.rollback()

    def close(self):
        self.raw.close()

    @property
    def closed(self):
        return self.raw.closed


def _connect():
    database_url = (os.getenv("DATABASE_URL", "") or "").strip()

    if database_url:
        raw = psycopg2.connect(
            database_url,
            connect_timeout=15,
            sslmode="require",
            keepalives=1,
            keepalives_idle=30,
            keepalives_interval=10,
            keepalives_count=3,
        )
        raw.autocommit = True
        return _Connection(raw)

    # На Render запрещён незаметный переход на временную SQLite-базу.
    require_database = (
        (os.getenv("GSS_REQUIRE_DATABASE_URL", "") or "").strip().lower()
        in {"true", "1", "yes"}
        or
        (os.getenv("RENDER", "") or "").strip().lower()
        in {"true", "1", "yes"}
    )

    if require_database:
        raise RuntimeError(
            "DATABASE_URL не задан. Подключите постоянную PostgreSQL-базу; "
            "запуск с временной SQLite-базой на Render заблокирован."
        )

    path = (os.getenv("DATABASE_PATH", "gold_star.db") or "gold_star.db").strip()
    path = os.path.abspath(path)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)

    # SQLite оставлена только для локальной разработки.
    raw = sqlite3.connect(
        path,
        timeout=30.0,
        isolation_level=None,
        check_same_thread=False,
    )
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    raw.execute("PRAGMA busy_timeout = 30000")
    raw.execute("PRAGMA journal_mode = WAL")
    raw.execute("PRAGMA synchronous = NORMAL")
    return raw


def get_connection():
    conn = getattr(_LOCAL, "connection", None)

    if conn is None or getattr(conn, "closed", False):
        conn = _connect()
        _LOCAL.connection = conn
        _LOCAL.transaction_depth = 0

    elif isinstance(conn, _Connection) and getattr(_LOCAL, "transaction_depth", 0) == 0:
        try:
            conn.execute("SELECT 1")
        except psycopg2.Error:
            try:
                conn.close()
            except Exception:
                pass
            conn = _connect()
            _LOCAL.connection = conn
            _LOCAL.transaction_depth = 0

    return conn


def close_connection() -> None:
    conn = getattr(_LOCAL, "connection", None)
    if conn is not None:
        try:
            conn.close()
        finally:
            _LOCAL.connection = None
            _LOCAL.transaction_depth = 0


@contextmanager
def transaction(immediate: bool = True):
    """Транзакция с поддержкой вложенных SAVEPOINT."""

    conn = get_connection()
    depth = getattr(_LOCAL, "transaction_depth", 0)
    savepoint = f"gss_sp_{depth}"

    try:
        if depth == 0:
            conn.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
        else:
            conn.execute(f"SAVEPOINT {savepoint}")

        _LOCAL.transaction_depth = depth + 1
        yield conn

        if depth == 0:
            conn.commit()
        else:
            conn.execute(f"RELEASE SAVEPOINT {savepoint}")

    except BaseException:
        try:
            if depth == 0:
                conn.rollback()
            else:
                conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
                conn.execute(f"RELEASE SAVEPOINT {savepoint}")
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
        raise

    finally:
        _LOCAL.transaction_depth = depth


def execute(sql: str, params: tuple = ()):
    return get_connection().execute(sql, params)


def executemany(sql: str, params: list):
    return get_connection().executemany(sql, params)


def fetchone(sql: str, params: tuple = ()):
    return execute(sql, params).fetchone()


def fetchall(sql: str, params: tuple = ()):
    return execute(sql, params).fetchall()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _columns(table: str) -> set[str]:
    rows = fetchall(f"PRAGMA table_info({table})")
    return {row["name"] for row in rows}


def _add_column(
    table: str,
    name: str,
    definition: str,
) -> None:
    if name not in _columns(table):
        execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")


def _ensure_columns(
    migrations: dict[str, list[tuple[str, str]]],
) -> None:
    for table, columns in migrations.items():
        for name, definition in columns:
            _add_column(table, name, definition)


def _ensure_telegram_id_bigint() -> None:
    """
    Переводит Telegram ID на BIGINT в PostgreSQL.
    Перед изменением типов временно снимает внешние ключи затронутых таблиц
    и затем восстанавливает их с исходными определениями.
    SQLite для локальной разработки не требует этой миграции.
    """

    conn = get_connection()
    if not isinstance(conn, _Connection):
        return

    affected_tables = [
        "users",
        "cart_items",
        "wallets",
        "wallet_transactions",
        "topups",
        "wallet_orders",
        "legacy_orders",
        "payments",
    ]

    constraints = fetchall(
        """
        SELECT t.relname AS table_name,
               c.conname AS constraint_name,
               pg_get_constraintdef(c.oid) AS definition
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        WHERE c.contype = 'f'
          AND n.nspname = current_schema()
          AND t.relname = ANY(?)
        ORDER BY t.relname, c.conname
        """,
        (affected_tables,),
    )

    # Имена берутся из системного каталога PostgreSQL.
    from psycopg2.extensions import quote_ident

    for row in constraints:
        table = quote_ident(row["table_name"], conn.raw)
        constraint = quote_ident(row["constraint_name"], conn.raw)
        execute(f"ALTER TABLE {table} DROP CONSTRAINT {constraint}")

    columns_to_change = [
        ("users", "telegram_id"),
        ("cart_items", "user_id"),
        ("wallets", "user_id"),
        ("wallet_transactions", "user_id"),
        ("topups", "user_id"),
        ("topups", "admin_id"),
        ("wallet_orders", "user_id"),
        ("legacy_orders", "user_id"),
        ("payments", "user_id"),
        ("admin_audit_log", "admin_id"),
        ("fsm_states", "user_id"),
        ("used_init_nonces", "user_id"),
    ]

    for table_name, column_name in columns_to_change:
        execute(
            f"ALTER TABLE {table_name} "
            f"ALTER COLUMN {column_name} TYPE BIGINT "
            f"USING {column_name}::BIGINT"
        )

    for row in constraints:
        table = quote_ident(row["table_name"], conn.raw)
        constraint = quote_ident(row["constraint_name"], conn.raw)
        execute(
            f"ALTER TABLE {table} ADD CONSTRAINT {constraint} "
            f"{row['definition']}"
        )


def _backfill_timestamps() -> None:
    timestamp = now()

    for table, columns in {
        "users": ("created_at", "updated_at"),
        "categories": ("created_at",),
        "products": ("created_at", "updated_at"),
        "cart_items": ("created_at", "updated_at"),
        "wallets": ("updated_at",),
        "topups": ("created_at", "updated_at"),
        "wallet_orders": ("created_at", "updated_at"),
        "legacy_orders": ("created_at", "updated_at"),
        "payments": ("created_at", "updated_at"),
    }.items():
        existing = _columns(table)

        for column in columns:
            if column in existing:
                execute(
                    f"""
                    UPDATE {table}
                    SET {column} = ?
                    WHERE {column} IS NULL OR {column} = ''
                    """,
                    (timestamp,),
                )


def init_db() -> None:
    """
    Создаёт отсутствующие таблицы и выполняет добавочные миграции.
    Существующие данные не удаляются.
    """

    schema = """
    CREATE TABLE IF NOT EXISTS schema_state (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS users (
        telegram_id BIGINT PRIMARY KEY,
        username TEXT,
        first_name TEXT,
        last_name TEXT,
        language_code TEXT,
        is_premium INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        slug TEXT NOT NULL UNIQUE,
        title TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        sort_order INTEGER NOT NULL DEFAULT 0,
        active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_id INTEGER,
        sku TEXT UNIQUE,
        title TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        price_uzs INTEGER NOT NULL DEFAULT 0,
        price_xtr INTEGER NOT NULL DEFAULT 0,
        fulfillment_mode TEXT NOT NULL DEFAULT 'manual',
        active INTEGER NOT NULL DEFAULT 1,
        bonus_eligible INTEGER NOT NULL DEFAULT 1,
        stock INTEGER,
        image_url TEXT,
        sort_order INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(category_id) REFERENCES categories(id) ON DELETE SET NULL
    );

    CREATE TABLE IF NOT EXISTS cart_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id BIGINT NOT NULL,
        product_id INTEGER NOT NULL,
        qty INTEGER NOT NULL DEFAULT 1,
        recipient TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE(user_id, product_id),
        FOREIGN KEY(user_id) REFERENCES users(telegram_id) ON DELETE CASCADE,
        FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE RESTRICT
    );

    CREATE TABLE IF NOT EXISTS wallets (
        user_id BIGINT PRIMARY KEY,
        balance_uzs INTEGER NOT NULL DEFAULT 0,
        bonus_uzs INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(telegram_id) ON DELETE CASCADE,
        CHECK(balance_uzs >= 0),
        CHECK(bonus_uzs >= 0)
    );

    CREATE TABLE IF NOT EXISTS wallet_transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id BIGINT NOT NULL,
        transaction_type TEXT NOT NULL,
        amount_uzs INTEGER NOT NULL,
        balance_delta INTEGER NOT NULL DEFAULT 0,
        bonus_delta INTEGER NOT NULL DEFAULT 0,
        balance_after INTEGER NOT NULL DEFAULT 0,
        bonus_after INTEGER NOT NULL DEFAULT 0,
        reference_type TEXT,
        reference_id TEXT,
        description TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(telegram_id) ON DELETE RESTRICT
    );

    CREATE TABLE IF NOT EXISTS topups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id BIGINT NOT NULL,
        amount_uzs INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        receipt_file_id TEXT,
        receipt_note TEXT NOT NULL DEFAULT '',
        admin_id BIGINT,
        admin_comment TEXT NOT NULL DEFAULT '',
        payment_reference TEXT,
        idempotency_key TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        confirmed_at TEXT,
        FOREIGN KEY(user_id) REFERENCES users(telegram_id) ON DELETE RESTRICT
    );

    CREATE TABLE IF NOT EXISTS wallet_orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id BIGINT NOT NULL,
        product_id INTEGER NOT NULL,
        product_title TEXT NOT NULL,
        qty INTEGER NOT NULL DEFAULT 1,
        recipient TEXT NOT NULL DEFAULT '',
        unit_price_uzs INTEGER NOT NULL,
        total_price_uzs INTEGER NOT NULL,
        bonus_used_uzs INTEGER NOT NULL DEFAULT 0,
        balance_used_uzs INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'pending',
        idempotency_key TEXT,
        admin_comment TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(telegram_id) ON DELETE RESTRICT,
        FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE RESTRICT
    );

    CREATE TABLE IF NOT EXISTS paystars_verifications (
        id TEXT PRIMARY KEY,
        user_id BIGINT NOT NULL,
        product_id INTEGER NOT NULL,
        username TEXT NOT NULL,
        kind TEXT NOT NULL,
        quantity INTEGER,
        months INTEGER,
        nickname TEXT NOT NULL DEFAULT '',
        photo_url TEXT NOT NULL DEFAULT '',
        premium_active INTEGER NOT NULL DEFAULT 0,
        verification_token TEXT NOT NULL,
        usd_quote TEXT NOT NULL,
        fx_rate TEXT NOT NULL,
        fx_date TEXT NOT NULL,
        price_uzs INTEGER NOT NULL,
        idempotency_key TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        expires_at REAL NOT NULL,
        order_id INTEGER,
        created_at TEXT NOT NULL,
        used_at TEXT,
        FOREIGN KEY(user_id) REFERENCES users(telegram_id) ON DELETE RESTRICT,
        FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE RESTRICT
    );

    CREATE TABLE IF NOT EXISTS legacy_orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id BIGINT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        total_uzs INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(telegram_id) ON DELETE RESTRICT
    );

    CREATE TABLE IF NOT EXISTS legacy_order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER,
        product_title TEXT NOT NULL,
        qty INTEGER NOT NULL DEFAULT 1,
        unit_price_uzs INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY(order_id) REFERENCES legacy_orders(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id BIGINT NOT NULL,
        order_id INTEGER,
        payment_type TEXT NOT NULL,
        provider TEXT NOT NULL,
        amount INTEGER NOT NULL,
        currency TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        provider_payment_id TEXT,
        telegram_charge_id TEXT UNIQUE,
        payload TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(telegram_id) ON DELETE RESTRICT
    );

    CREATE TABLE IF NOT EXISTS admin_audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        admin_id BIGINT NOT NULL,
        action TEXT NOT NULL,
        target_type TEXT,
        target_id TEXT,
        details TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS rate_limit_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_key TEXT NOT NULL,
        created_at REAL NOT NULL
    );

    CREATE TABLE IF NOT EXISTS used_init_nonces (
        nonce TEXT PRIMARY KEY,
        user_id BIGINT,
        created_at REAL NOT NULL
    );

    CREATE TABLE IF NOT EXISTS fsm_states (
        user_id BIGINT PRIMARY KEY,
        state TEXT NOT NULL,
        data TEXT NOT NULL DEFAULT '{}',
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS inbox_updates (
        update_id INTEGER PRIMARY KEY,
        status TEXT NOT NULL DEFAULT 'received',
        received_at TEXT NOT NULL,
        processed_at TEXT,
        error TEXT,
        attempts INTEGER NOT NULL DEFAULT 0,
        processing_started_at TEXT
    );
    """

    conn = get_connection()

    # Защита от случайного создания схемы в другой пустой PostgreSQL-базе.
    if isinstance(conn, _Connection):
        existing_tables = conn.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = current_schema() AND table_type = 'BASE TABLE'"
        ).fetchall()
        table_names = {row["table_name"] for row in existing_tables}

        if not table_names and (
            (os.getenv("DATABASE_INIT_ALLOWED", "") or "").strip().lower()
            not in {"1", "true", "yes"}
        ):
            raise RuntimeError(
                "PostgreSQL-база пуста. Для первоначального создания схемы "
                "временно задайте DATABASE_INIT_ALLOWED=true."
            )

        if table_names and not {
            "users", "wallets", "wallet_transactions"
        }.issubset(table_names):
            raise RuntimeError(
                "В подключённой PostgreSQL-базе отсутствуют основные таблицы Gold Star Store. "
                "Запуск остановлен, чтобы не создать новую пустую структуру поверх неверной базы."
            )

    conn.executescript(schema)
    _ensure_telegram_id_bigint()

    migrations = {
        "users": [
            ("username", "TEXT"),
            ("first_name", "TEXT"),
            ("last_name", "TEXT"),
            ("language_code", "TEXT"),
            ("is_premium", "INTEGER NOT NULL DEFAULT 0"),
            ("created_at", "TEXT"),
            ("updated_at", "TEXT"),
        ],
        "categories": [
            ("slug", "TEXT"),
            ("title", "TEXT"),
            ("description", "TEXT NOT NULL DEFAULT ''"),
            ("sort_order", "INTEGER NOT NULL DEFAULT 0"),
            ("active", "INTEGER NOT NULL DEFAULT 1"),
            ("created_at", "TEXT"),
        ],
        "products": [
            ("category_id", "INTEGER"),
            ("sku", "TEXT"),
            ("title", "TEXT"),
            ("description", "TEXT NOT NULL DEFAULT ''"),
            ("price_uzs", "INTEGER NOT NULL DEFAULT 0"),
            ("price_xtr", "INTEGER NOT NULL DEFAULT 0"),
            ("fulfillment_mode", "TEXT NOT NULL DEFAULT 'manual'"),
            ("active", "INTEGER NOT NULL DEFAULT 1"),
            ("bonus_eligible", "INTEGER NOT NULL DEFAULT 1"),
            ("stock", "INTEGER"),
            ("image_url", "TEXT"),
            ("sort_order", "INTEGER NOT NULL DEFAULT 0"),
            ("created_at", "TEXT"),
            ("updated_at", "TEXT"),
        ],
        "cart_items": [
            ("user_id", "INTEGER"),
            ("product_id", "INTEGER"),
            ("qty", "INTEGER NOT NULL DEFAULT 1"),
            ("recipient", "TEXT NOT NULL DEFAULT ''"),
            ("created_at", "TEXT NOT NULL DEFAULT ''"),
            ("updated_at", "TEXT NOT NULL DEFAULT ''"),
        ],
        "wallets": [
            ("balance_uzs", "INTEGER NOT NULL DEFAULT 0"),
            ("bonus_uzs", "INTEGER NOT NULL DEFAULT 0"),
            ("updated_at", "TEXT"),
        ],
        "wallet_transactions": [
            ("user_id", "INTEGER"),
            ("transaction_type", "TEXT NOT NULL DEFAULT 'adjustment'"),
            ("amount_uzs", "INTEGER NOT NULL DEFAULT 0"),
            ("balance_delta", "INTEGER NOT NULL DEFAULT 0"),
            ("bonus_delta", "INTEGER NOT NULL DEFAULT 0"),
            ("balance_after", "INTEGER NOT NULL DEFAULT 0"),
            ("bonus_after", "INTEGER NOT NULL DEFAULT 0"),
            ("reference_type", "TEXT"),
            ("reference_id", "TEXT"),
            ("description", "TEXT NOT NULL DEFAULT ''"),
            ("created_at", "TEXT"),
        ],
        "topups": [
            ("user_id", "INTEGER"),
            ("amount_uzs", "INTEGER NOT NULL DEFAULT 0"),
            ("status", "TEXT NOT NULL DEFAULT 'pending'"),
            ("receipt_file_id", "TEXT"),
            ("receipt_note", "TEXT NOT NULL DEFAULT ''"),
            ("admin_id", "INTEGER"),
            ("admin_comment", "TEXT NOT NULL DEFAULT ''"),
            ("payment_reference", "TEXT"),
            ("idempotency_key", "TEXT"),
            ("created_at", "TEXT"),
            ("updated_at", "TEXT"),
            ("confirmed_at", "TEXT"),
            ("receipt_deadline_at", "TEXT"),
        ],
        "wallet_orders": [
            ("user_id", "INTEGER"),
            ("product_id", "INTEGER"),
            ("product_title", "TEXT"),
            ("qty", "INTEGER NOT NULL DEFAULT 1"),
            ("recipient", "TEXT NOT NULL DEFAULT ''"),
            ("unit_price_uzs", "INTEGER NOT NULL DEFAULT 0"),
            ("total_price_uzs", "INTEGER NOT NULL DEFAULT 0"),
            ("bonus_used_uzs", "INTEGER NOT NULL DEFAULT 0"),
            ("balance_used_uzs", "INTEGER NOT NULL DEFAULT 0"),
            ("status", "TEXT NOT NULL DEFAULT 'pending'"),
            ("idempotency_key", "TEXT"),
            ("admin_comment", "TEXT NOT NULL DEFAULT ''"),
            ("created_at", "TEXT"),
            ("updated_at", "TEXT"),
            ("paystars_kind", "TEXT"),
            ("paystars_order_id", "TEXT"),
            ("paystars_status", "TEXT"),
            ("paystars_txid", "TEXT"),
            ("paystars_idempotency_key", "TEXT"),
            ("paystars_request_json", "TEXT"),
            ("paystars_verification_token", "TEXT"),
            ("paystars_usd_quote", "TEXT"),
            ("paystars_fx_rate", "TEXT"),
            ("paystars_fx_date", "TEXT"),
            ("paystars_verification_id", "TEXT"),
        ],
        "legacy_orders": [
            ("user_id", "INTEGER"),
            ("status", "TEXT NOT NULL DEFAULT 'pending'"),
            ("total_uzs", "INTEGER NOT NULL DEFAULT 0"),
            ("created_at", "TEXT"),
            ("updated_at", "TEXT"),
        ],
        "legacy_order_items": [
            ("order_id", "INTEGER"),
            ("product_id", "INTEGER"),
            ("product_title", "TEXT"),
            ("qty", "INTEGER NOT NULL DEFAULT 1"),
            ("unit_price_uzs", "INTEGER NOT NULL DEFAULT 0"),
        ],
        "payments": [
            ("user_id", "INTEGER"),
            ("order_id", "INTEGER"),
            ("payment_type", "TEXT"),
            ("provider", "TEXT"),
            ("amount", "INTEGER NOT NULL DEFAULT 0"),
            ("currency", "TEXT"),
            ("status", "TEXT NOT NULL DEFAULT 'pending'"),
            ("provider_payment_id", "TEXT"),
            ("telegram_charge_id", "TEXT"),
            ("payload", "TEXT"),
            ("created_at", "TEXT"),
            ("updated_at", "TEXT"),
        ],
        "admin_audit_log": [
            ("admin_id", "INTEGER"),
            ("action", "TEXT"),
            ("target_type", "TEXT"),
            ("target_id", "TEXT"),
            ("details", "TEXT NOT NULL DEFAULT ''"),
            ("created_at", "TEXT"),
        ],
        "rate_limit_events": [
            ("event_key", "TEXT"),
            ("created_at", "REAL"),
        ],
        "used_init_nonces": [
            ("user_id", "INTEGER"),
            ("created_at", "REAL"),
        ],
        "fsm_states": [
            ("state", "TEXT"),
            ("data", "TEXT NOT NULL DEFAULT '{}'"),
            ("updated_at", "TEXT"),
        ],
        "inbox_updates": [
            ("status", "TEXT NOT NULL DEFAULT 'received'"),
            ("received_at", "TEXT"),
            ("processed_at", "TEXT"),
            ("error", "TEXT"),
            ("attempts", "INTEGER NOT NULL DEFAULT 0"),
            ("processing_started_at", "TEXT"),
        ],
    }

    with transaction():
        _ensure_columns(migrations)
        _backfill_timestamps()

        indexes = [
            """
            CREATE INDEX IF NOT EXISTS idx_products_category
            ON products(category_id, active, sort_order)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_orders_user
            ON wallet_orders(user_id, created_at)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_orders_status
            ON wallet_orders(status, created_at)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_topups_user
            ON topups(user_id, created_at)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_topups_status
            ON topups(status, created_at)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_transactions_user
            ON wallet_transactions(user_id, created_at)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_rate_limit_key
            ON rate_limit_events(event_key, created_at)
            """,
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_topups_idempotency
            ON topups(user_id, idempotency_key)
            WHERE idempotency_key IS NOT NULL
            """,
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_wallet_orders_idempotency
            ON wallet_orders(user_id, idempotency_key)
            WHERE idempotency_key IS NOT NULL
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_paystars_verifications_user
            ON paystars_verifications(user_id, created_at)
            """,
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_paystars_verifications_idempotency
            ON paystars_verifications(user_id, idempotency_key)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_wallet_orders_paystars_provider
            ON wallet_orders(paystars_order_id)
            """,
        ]

        for sql in indexes:
            execute(sql)

        execute(
            """
            INSERT INTO schema_state(key, value, updated_at)
            VALUES('database_version', ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                updated_at = excluded.updated_at
            """,
            (SCHEMA_VERSION, now()),
        )


def upsert_user(tg_user: dict[str, Any]) -> None:
    """
    Сохраняет пользователя Telegram.
    Не изменяет баланс существующего пользователя.
    Для нового пользователя создаёт пустой кошелёк.
    """

    if not isinstance(tg_user, dict):
        raise ValueError("Некорректные данные пользователя")

    user_id = int(tg_user.get("id") or 0)
    if user_id <= 0:
        raise ValueError("Некорректный Telegram ID")

    timestamp = now()

    with transaction():
        execute(
            """
            INSERT INTO users(
                telegram_id,
                username,
                first_name,
                last_name,
                language_code,
                is_premium,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name,
                last_name = excluded.last_name,
                language_code = excluded.language_code,
                is_premium = excluded.is_premium,
                updated_at = excluded.updated_at
            """,
            (
                user_id,
                tg_user.get("username"),
                tg_user.get("first_name"),
                tg_user.get("last_name"),
                tg_user.get("language_code"),
                int(bool(tg_user.get("is_premium"))),
                timestamp,
                timestamp,
            ),
        )

        execute(
            """
            INSERT OR IGNORE INTO wallets(
                user_id,
                balance_uzs,
                bonus_uzs,
                updated_at
            )
            VALUES (?, 0, 0, ?)
            """,
            (user_id, timestamp),
        )


def get_user(user_id: int):
    return fetchone(
        "SELECT * FROM users WHERE telegram_id = ?",
        (int(user_id),),
    )


def get_wallet(user_id: int):
    return fetchone(
        "SELECT * FROM wallets WHERE user_id = ?",
        (int(user_id),),
    )


def check_and_record_rate_limit(
    key: str,
    limit: int,
    window_sec: int,
) -> bool:
    """True — запрос разрешён; False — превышен лимит."""

    if not key or limit <= 0 or window_sec <= 0:
        return False

    current = time.time()
    cutoff = current - int(window_sec)

    with transaction():
        execute(
            "DELETE FROM rate_limit_events WHERE created_at < ?",
            (current - 86400,),
        )

        row = fetchone(
            """
            SELECT COUNT(*) AS total
            FROM rate_limit_events
            WHERE event_key = ?
              AND created_at >= ?
            """,
            (key, cutoff),
        )

        if int(row["total"]) >= int(limit):
            return False

        execute(
            """
            INSERT INTO rate_limit_events(event_key, created_at)
            VALUES (?, ?)
            """,
            (key, current),
        )

    return True


def mark_init_nonce_used(
    nonce: str,
    user_id: int | None = None,
) -> bool:
    """True — nonce записан впервые; False — nonce уже использовался."""

    if not nonce:
        return False

    try:
        with transaction():
            execute(
                """
                INSERT INTO used_init_nonces(nonce, user_id, created_at)
                VALUES (?, ?, ?)
                """,
                (nonce, user_id, time.time()),
            )
        return True

    except (psycopg2.IntegrityError, sqlite3.IntegrityError):
        return False


def get_setting(
    key: str,
    default: str | None = None,
):
    row = fetchone(
        "SELECT value FROM settings WHERE key = ?",
        (key,),
    )
    return row["value"] if row else default


def set_setting(key: str, value: Any) -> None:
    with transaction():
        execute(
            """
            INSERT INTO settings(key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                updated_at = excluded.updated_at
            """,
            (key, str(value), now()),
        )


def record_admin_action(
    admin_id: int,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    details: Any = "",
) -> None:
    if not isinstance(details, str):
        details = json.dumps(details, ensure_ascii=False, default=str)

    with transaction():
        execute(
            """
            INSERT INTO admin_audit_log(
                admin_id,
                action,
                target_type,
                target_id,
                details,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                int(admin_id),
                str(action),
                target_type,
                target_id,
                details,
                now(),
            ),
        )


# Совместимость с другими модулями проекта.
db = get_connection
tx = transaction

query_one = fetchone
query_all = fetchall

q_one = fetchone
q_all = fetchall
q_exec = execute