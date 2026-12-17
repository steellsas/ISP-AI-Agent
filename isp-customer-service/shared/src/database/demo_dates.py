"""Demo invoices dated from today.

The invoice seed (`database/seeds/invoices.sql`) is written for a fixed month so that the tests
and the eval do not depend on the day they run. The demo DB, which live calls use, moves those
months so that the newest seeded month becomes last month: in December the debt is for October
and November, not for July and August.
"""

from __future__ import annotations

import calendar
import sqlite3
from datetime import date


def today() -> date:
    """The day the demo DB is built for (tests replace it)."""
    return date.today()


def _index(year: int, month: int) -> int:
    return year * 12 + month - 1


def _parts(value: str) -> tuple[int, int]:
    return int(value[:4]), int(value[5:7])


def months_to(newest: str, day: date) -> int:
    """How many months `newest` ('2026-08') moves to become the month before `day`."""
    return _index(day.year, day.month) - 1 - _index(*_parts(newest))


def _shifted(value: str, months: int) -> str:
    """'2026-06-05' or '2026-06' moved by `months`; a day past the new month's end is its last."""
    index = _index(*_parts(value)) + months
    year, month = index // 12, index % 12 + 1
    moved = f"{year:04d}-{month:02d}"
    if len(value) < 10:
        return moved
    day = min(int(value[8:10]), calendar.monthrange(year, month)[1])
    return f"{moved}-{day:02d}"


def shift_invoices_to(conn: sqlite3.Connection, day: date | None = None) -> int:
    """Move every invoice's `period` and `paid_date` so the newest one is the month before `day`.

    `day` defaults to `today()`. Returns the number of months moved. The caller commits.
    """
    newest = conn.execute("SELECT MAX(period) FROM invoices").fetchone()[0]
    if not newest:
        return 0
    months = months_to(newest, day or today())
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
