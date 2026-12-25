from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import Callable, Literal, Optional

JobStatus = Literal["queued", "leasing", "completed", "retry_later", "failed"]


@dataclass
class FulfillmentJob:
    order_id: str
    status: JobStatus
    attempts: int
    tx_ref: Optional[str] = None
    error_msg: Optional[str] = None


class WalletOrderStore:
    """Очередь автовыдачи поверх psycopg2 / sqlite3 без изменения wallet_orders."""

    def __init__(self, get_conn: Callable, is_postgres: bool = True) -> None:
        self._get_conn = get_conn
        self._is_postgres = is_postgres

    @contextmanager
    def _connection(self):
        conn = self._get_conn()
        try:
            yield conn
        finally:
            conn.close()

    def ensure_schema(self) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                if self._is_postgres:
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS fulfillment_jobs (
                            id BIGSERIAL PRIMARY KEY,
                            order_id TEXT NOT NULL UNIQUE,
                            status TEXT NOT NULL DEFAULT 'queued',
                            attempts INTEGER NOT NULL DEFAULT 0,
                            next_retry_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                            lease_expires_at TIMESTAMPTZ,
                            tx_ref TEXT,
                            error_msg TEXT,
                            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                        );
                        CREATE INDEX IF NOT EXISTS idx_fulfillment_jobs_poll
                            ON fulfillment_jobs (status, next_retry_at, lease_expires_at);
                        """
                    )
                else:
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS fulfillment_jobs (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            order_id TEXT NOT NULL UNIQUE,
                            status TEXT NOT NULL DEFAULT 'queued',
                            attempts INTEGER NOT NULL DEFAULT 0,
                            next_retry_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                            lease_expires_at TEXT,
                            tx_ref TEXT,
                            error_msg TEXT,
                            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                        );
                        CREATE INDEX IF NOT EXISTS idx_fulfillment_jobs_poll
                            ON fulfillment_jobs (status, next_retry_at, lease_expires_at);
                        """
                    )
            conn.commit()

    def enqueue_order(self, order_id: str) -> bool:
        """Идемпотентно ставит оплаченный заказ в очередь. False — уже существует."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                if self._is_postgres:
                    cur.execute(
                        """
                        INSERT INTO fulfillment_jobs (order_id, status)
                        VALUES (%s, 'queued')
                        ON CONFLICT (order_id) DO NOTHING
                        RETURNING order_id
                        """,
                        (str(order_id),),
                    )
                    inserted = cur.fetchone() is not None
                else:
                    cur.execute(
                        """
                        INSERT OR IGNORE INTO fulfillment_jobs (order_id, status)
                        VALUES (?, 'queued')
                        """,
                        (str(order_id),),
                    )
                    inserted = cur.rowcount == 1
            conn.commit()
            return inserted

    def claim_job(self, order_id: str, lease_seconds: int = 120) -> bool:
        """Атомарно захватывает конкретный заказ под аренду (lease)."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                if self._is_postgres:
                    cur.execute(
                        """
                        UPDATE fulfillment_jobs
                        SET status = 'leasing',
                            attempts = attempts + 1,
                            lease_expires_at = NOW() + (%s * INTERVAL '1 second'),
                            error_msg = NULL,
                            updated_at = NOW()
                        WHERE order_id = %s
                          AND (
                                status IN ('queued', 'retry_later')
                                OR (status = 'leasing' AND lease_expires_at < NOW())
                              )
                          AND next_retry_at <= NOW()
                        RETURNING order_id
                        """,
                        (int(lease_seconds), str(order_id)),
                    )
                    claimed = cur.fetchone() is not None
                else:
                    cur.execute(
                        """
                        UPDATE fulfillment_jobs
                        SET status = 'leasing',
                            attempts = attempts + 1,
                            lease_expires_at = datetime('now', ?),
                            error_msg = NULL,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE order_id = ?
                          AND status IN ('queued', 'retry_later')
                        """,
                        (f"+{int(lease_seconds)} seconds", str(order_id)),
                    )
                    claimed = cur.rowcount == 1
            conn.commit()
            return claimed

    def mark_completed(self, order_id: str, tx_ref: str) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                if self._is_postgres:
                    cur.execute(
                        """
                        UPDATE fulfillment_jobs
                        SET status = 'completed',
                            tx_ref = %s,
                            lease_expires_at = NULL,
                            error_msg = NULL,
                            updated_at = NOW()
                        WHERE order_id = %s
                        """,
                        (tx_ref[:255], str(order_id)),
                    )
                else:
                    cur.execute(
                        """
                        UPDATE fulfillment_jobs
                        SET status = 'completed',
                            tx_ref = ?,
                            lease_expires_at = NULL,
                            error_msg = NULL,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE order_id = ?
                        """,
                        (tx_ref[:255], str(order_id)),
                    )
            conn.commit()

    def mark_order_delivered(self, order_id: str, tx_ref: str) -> None:
        """Синхронизирует статус связанного заказа в wallet_orders без затрагивания refunded."""
        short_tx = (tx_ref or "")[:255]
        with self._connection() as conn:
            with conn.cursor() as cur:
                if self._is_postgres:
                    cur.execute(
                        """
                        UPDATE wallet_orders
                        SET status = 'delivered',
                            tx_ref = COALESCE(%s, tx_ref),
                            error_msg = NULL,
                            updated_at = NOW()
                        WHERE id = %s
                          AND status IN ('paid', 'processing')
                        """,
                        (short_tx, order_id),
                    )
                else:
                    cur.execute(
                        """
                        UPDATE wallet_orders
                        SET status = 'delivered',
                            tx_ref = COALESCE(?, tx_ref),
                            error_msg = NULL,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                          AND status IN ('paid', 'processing')
                        """,
                        (short_tx, order_id),
                    )
            conn.commit()

    def schedule_retry(self, order_id: str, error: str, delay_seconds: int = 60) -> None:
        short_err = self._sanitize_error(error)
        with self._connection() as conn:
            with conn.cursor() as cur:
                if self._is_postgres:
                    cur.execute(
                        """
                        UPDATE fulfillment_jobs
                        SET status = 'retry_later',
                            next_retry_at = NOW() + (%s * INTERVAL '1 second'),
                            lease_expires_at = NULL,
                            error_msg = %s,
                            updated_at = NOW()
                        WHERE order_id = %s
                        """,
                        (int(delay_seconds), short_err, str(order_id)),
                    )
                else:
                    cur.execute(
                        """
                        UPDATE fulfillment_jobs
                        SET status = 'retry_later',
                            next_retry_at = datetime('now', ?),
                            lease_expires_at = NULL,
                            error_msg = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE order_id = ?
                        """,
                        (f"+{int(delay_seconds)} seconds", short_err, str(order_id)),
                    )
            conn.commit()

    def mark_failed(self, order_id: str, error: str) -> None:
        short_err = self._sanitize_error(error)
        with self._connection() as conn:
            with conn.cursor() as cur:
                if self._is_postgres:
                    cur.execute(
                        """
                        UPDATE fulfillment_jobs
                        SET status = 'failed',
                            lease_expires_at = NULL,
                            error_msg = %s,
                            updated_at = NOW()
                        WHERE order_id = %s
                        """,
                        (short_err, str(order_id)),
                    )
                else:
                    cur.execute(
                        """
                        UPDATE fulfillment_jobs
                        SET status = 'failed',
                            lease_expires_at = NULL,
                            error_msg = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE order_id = ?
                        """,
                        (short_err, str(order_id)),
                    )
            conn.commit()

    def claim_next_due_jobs(self, limit: int = 5, lease_seconds: int = 120) -> list[str]:
        """Пакетный захват готовых к отправке задач для фонового воркера."""
        if not self._is_postgres:
            return []
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    WITH due AS (
                        SELECT id
                        FROM fulfillment_jobs
                        WHERE next_retry_at <= NOW()
                          AND (
                                status IN ('queued', 'retry_later')
                                OR (status = 'leasing' AND lease_expires_at < NOW())
                              )
                        ORDER BY id ASC
                        LIMIT %s
                        FOR UPDATE SKIP LOCKED
                    )
                    UPDATE fulfillment_jobs AS j
                    SET status = 'leasing',
                        attempts = j.attempts + 1,
                        lease_expires_at = NOW() + (%s * INTERVAL '1 second'),
                        updated_at = NOW()
                    FROM due
                    WHERE j.id = due.id
                    RETURNING j.order_id
                    """,
                    (int(limit), int(lease_seconds)),
                )
                rows = cur.fetchall()
            conn.commit()
            return [r[0] if not isinstance(r, dict) else r["order_id"] for r in rows]

    @staticmethod
    def _sanitize_error(error: str) -> str:
        cleaned = " ".join((error or "").split())
        return cleaned[:500]