# -*- coding: utf-8 -*-
"""Server-side, exactly-once cashback for confirmed wallet top-ups."""

import database as db

MAX_RATE_PERCENT = 15
CASHBACK_LEVEL_THRESHOLDS_UZS = (
    0,
    200_000,
    600_000,
    1_200_000,
    2_000_000,
    3_000_000,
    4_200_000,
    5_600_000,
    7_200_000,
    9_000_000,
    11_000_000,
    13_200_000,
    15_600_000,
    18_200_000,
    21_000_000,
)


def rate_for_total_topups(total_topups_uzs: int) -> int:
    """Return the highest cashback tier reached by confirmed top-ups."""
    total = max(0, int(total_topups_uzs or 0))
    rate = 1
    for level, threshold in enumerate(CASHBACK_LEVEL_THRESHOLDS_UZS, start=1):
        if total >= threshold:
            rate = level
        else:
            break
    return min(MAX_RATE_PERCENT, rate)


def award_topup_cashback(
    user_id: int,
    topup_amount_uzs: int,
    reference_source: str,
    reference_id: str,
    now: str,
) -> int:
    """
    Award cashback inside the caller's existing DB transaction.

    The current top-up must already be marked approved/credited before this
    function is called, so the rate is based on cumulative confirmed top-ups
    including the current one.
    """
    uid = int(user_id)
    amount = int(topup_amount_uzs)
    if uid <= 0 or amount <= 0:
        return 0

    totals = db.fetchone(
        """
        SELECT
            COALESCE((
                SELECT SUM(amount_uzs)
                FROM topups
                WHERE user_id = ? AND status = 'approved'
            ), 0)
            +
            COALESCE((
                SELECT SUM(requested_amount_uzs)
                FROM tolovapi_orders
                WHERE user_id = ? AND credited = 1
            ), 0) AS total_topups_uzs
        """,
        (uid, uid),
    )
    total = int((totals or {}).get("total_topups_uzs") or 0)
    rate = rate_for_total_topups(total)
    reward = amount * rate // 100
    if reward <= 0:
        return 0

    wallet = db.fetchone(
        "SELECT balance_uzs, bonus_uzs FROM wallets WHERE user_id = ?",
        (uid,),
    )
    if wallet is None:
        raise RuntimeError("Не найден кошелёк для начисления кешбэка")

    balance = int(wallet["balance_uzs"] or 0)
    bonus_before = int(wallet["bonus_uzs"] or 0)
    bonus_after = bonus_before + reward
    updated = db.execute(
        """
        UPDATE wallets
        SET bonus_uzs = ?, updated_at = ?
        WHERE user_id = ? AND bonus_uzs = ?
        """,
        (bonus_after, now, uid, bonus_before),
    )
    if updated.rowcount != 1:
        raise RuntimeError("Не удалось обновить бонусный баланс кешбэка")

    source = str(reference_source or "topup").strip()[:32]
    ref = f"{source}:{str(reference_id or '').strip()}"[:120]
    db.execute(
        """
        INSERT INTO wallet_transactions (
            user_id, transaction_type, amount_uzs,
            balance_delta, bonus_delta, balance_after, bonus_after,
            reference_type, reference_id, description, created_at
        )
        VALUES (?, 'cashback', ?, 0, ?, ?, ?, 'cashback', ?, ?, ?)
        """,
        (
            uid,
            reward,
            reward,
            balance,
            bonus_after,
            ref,
            f"Кешбэк {rate}% за пополнение",
            now,
        ),
    )
    return reward
