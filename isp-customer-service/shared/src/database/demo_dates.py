"""Demo invoices dated from today.

The invoice seed (`database/seeds/invoices.sql`) is written for a fixed month so that the tests
and the eval do not depend on the day they run. The demo DB, which live calls use, moves those
months so that the newest seeded month becomes last month: in December the debt is for October
and November, not for July and August.
"""

from __future__ import annotations

import sqlite3
from datetime import date

# The newest month in invoices.sql; it becomes the month before today.
SEED_LAST_MONTH = (2026, 8)


def _index(year: int, month: int) -> int:
    return year * 12 + month - 1


def _month(index: int) -> str:
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def months_to_today(today: date) -> int:
    """How many months the seeded invoices move so that the newest is the month before `today`."""
    return _index(today.year, today.month) - 1 - _index(*SEED_LAST_MONTH)


def _shifted(value: str, months: int) -> str:
    """'2026-06-05' or '2026-06' moved by `months`; the day (at most 28 in the seed) is kept."""
    index = _index(int(value[:4]), int(value[5:7])) + months
    return _month(index) + value[7:]


def shift_invoices_to(conn: sqlite3.Connection, today: date) -> int:
    """Move every invoice's `period` and `paid_date` so the newest seeded month is last month.

    Returns the number of months moved. The caller commits.
    """
    months = months_to_today(today)
    if not months:
        return 0
    rows = conn.execute("SELECT invoice_id, period, paid_date FROM invoices").fetchall()
    for invoice_id, period, paid_date in rows:
        conn.execute(
            "UPDATE invoices SET period = ?, paid_date = ? WHERE invoice_id = ?",
            (
                _shifted(period, months),
                _shifted(paid_date, months) if paid_date else None,
                invoice_id,
            ),
        )
    return months
