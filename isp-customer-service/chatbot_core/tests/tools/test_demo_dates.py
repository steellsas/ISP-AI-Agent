"""The demo DB's invoices are dated from today; the test and eval DBs keep the seed's months.

In December the debt news names October and November, not the seed's July and August.
"""

import importlib.util
import sqlite3
from datetime import date
from pathlib import Path

import pytest
from database.demo_dates import shift_invoices_to

from database import DatabaseConnection

FUNCTION = "Duomenų bazė"

_ROOT = Path(__file__).resolve().parents[3]
_SCHEMAS = ("crm_schema", "network_schema")


def _schema(path: Path) -> None:
    conn = sqlite3.connect(path)
    try:
        for name in _SCHEMAS:
            sql = (_ROOT / "database" / "schema" / f"{name}.sql").read_text(encoding="utf-8")
            conn.executescript(sql)
        conn.commit()
    finally:
        conn.close()


def _seeded(path: Path) -> Path:
    from tests.conftest import _SEED_FILES

    _schema(path)
    conn = sqlite3.connect(path)
    try:
        for name in _SEED_FILES:
            sql = (_ROOT / "database" / "seeds" / f"{name}.sql").read_text(encoding="utf-8")
            conn.executescript(sql)
        conn.commit()
    finally:
        conn.close()
    return path


def _invoices(path: Path, customer: str) -> list[tuple]:
    conn = sqlite3.connect(path)
    try:
        return conn.execute(
            "SELECT period, status, paid_date FROM invoices WHERE customer_id = ? ORDER BY period",
            (customer,),
        ).fetchall()
    finally:
        conn.close()


def _shift(path: Path, today: date) -> int:
    conn = sqlite3.connect(path)
    try:
        moved = shift_invoices_to(conn, today)
        conn.commit()
        return moved
    finally:
        conn.close()


@pytest.mark.parametrize(
    "today, expected",
    [
        pytest.param(
            date(2026, 12, 17),
            [
                ("2026-09", "paid", "2026-09-05"),
                ("2026-10", "unpaid", None),
                ("2026-11", "unpaid", None),
            ],
            id="gruodį: rugsėjis apmokėtas, spalis ir lapkritis ne",
        ),
        pytest.param(
            date(2027, 1, 10),
            [
                ("2026-10", "paid", "2026-10-05"),
                ("2026-11", "unpaid", None),
                ("2026-12", "unpaid", None),
            ],
            id="per metų ribą",
        ),
        pytest.param(
            date(2026, 9, 1),
            [
                ("2026-06", "paid", "2026-06-05"),
                ("2026-07", "unpaid", None),
                ("2026-08", "unpaid", None),
            ],
            id="seed'o mėnesį nieko nestumia",
        ),
    ],
)
def test_the_newest_seeded_month_becomes_last_month(tmp_path, today, expected):
    db = _seeded(tmp_path / "demo.db")
    _shift(db, today)
    assert _invoices(db, "CUST101") == expected


def test_december_debt_news_names_october_and_november(tmp_path):
    from agent.inform import inform_text
    from crm_mcp.tools.customer_lookup import get_billing_status

    from tests.calls import make_agent

    db = _seeded(tmp_path / "demo.db")
    _shift(db, date(2026, 12, 17))
    billing = get_billing_status(DatabaseConnection(db), "CUST101")
    assert billing["debt"] == {
        "amount": 49.98,
        "months": ["2026-10", "2026-11"],
        "last_payment": "2026-09-05",
    }

    agent = make_agent("+37060020101")
    agent.state.identity.customer_id = "CUST101"
    agent.state.diagnosis.verdicts["network"] = {
        "reason": "billing_suspended",
        "signals": {"billing_debt": billing["debt"]},
    }
    text = inform_text(agent.state, agent.runtime, "billing_suspended")
    assert "spalį ir lapkritį" in text
    assert "liep" not in text and "rugpjū" not in text


def _seed_script():
    spec = importlib.util.spec_from_file_location("seed_data", _ROOT / "scripts" / "seed_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_seed_script_moves_the_demo_db_only(tmp_path, monkeypatch):
    seed_data = _seed_script()
    demo, other = tmp_path / "demo.db", tmp_path / "eval.db"
    _schema(demo)
    _schema(other)
    monkeypatch.setattr(seed_data, "demo_db_path", lambda: demo)

    monkeypatch.delenv("DATABASE_PATH", raising=False)
    assert seed_data.seed_database()
    monkeypatch.setenv("DATABASE_PATH", str(other))
    assert seed_data.seed_database()

    assert _invoices(other, "CUST101")[-1][0] == "2026-08"
    assert _invoices(demo, "CUST101")[-1][0] == _expected_last_month(date.today())


def _expected_last_month(today: date) -> str:
    year, month = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    return f"{year:04d}-{month:02d}"


def test_dashboard_reset_moves_the_demo_db_only(db_connection, monkeypatch):
    """The test DB is reset with the seed's months; the same reset on the demo DB moves them."""
    from agent.db_path import database_path
    from app import admin

    test_db = database_path()
    try:
        admin.reset_db()
        assert _invoices(test_db, "CUST101")[-1][0] == "2026-08"

        monkeypatch.setattr(admin, "DEFAULT_DB", test_db)
        admin.reset_db()
        assert _invoices(test_db, "CUST101")[-1][0] == _expected_last_month(date.today())
    finally:
        monkeypatch.undo()
        admin.reset_db()
    assert _invoices(test_db, "CUST101")[-1][0] == "2026-08"
