"""Abonento kodas — heard at any time, normalised from speech, echoed back (A-3R), and a code
that is not in the system is said as heard (T-10, A-3).
"""

import pytest

from .helpers import _agent

FUNCTION = "Abonento kodas"


CODES = [
    pytest.param("AB-10104", "AB-10104", id="pilnas kodas"),
    pytest.param("ab 10104", "AB-10104", id="mažosios, tarpas"),
    pytest.param("10104", "AB-10104", id="tik skaičiai"),
    pytest.param("AB 1 0 1 0 4", "AB-10104", id="skaitmenys po vieną"),
    pytest.param("Mano kodas AB10104", "AB-10104", id="sakinyje, be brūkšnio"),
    pytest.param("Vilniaus g. 29", None, id="adresas nėra kodas"),
    pytest.param("Tilžės 60 butas 7", None, id="adresas su butu nėra kodas"),
    pytest.param("nežinau", None, id="be kodo"),
]


@pytest.mark.parametrize(("said", "code"), CODES)
def test_the_code_is_heard(said, code):
    """Kodas išgirstamas"""
    from agent.decide.rules.identification import _read_account_code

    assert _read_account_code(said)[0] == code


# --- from test_identification_rules.py ---


class TestCodeHoles:
    """A-banga P3 (gyva #3): perspėjimas įjungia klausymą; įrankis normalizuoja
    STT kodą; „kodą mini be skaičių" gauna scripted pagalbą."""

    def test_tool_normalizes_stt_garbled_code(self, db_connection):
        import json as _json

        from agent.tools import execute_tool

        r = _json.loads(execute_tool("find_customer", {"account_code": "D10104"}))
        assert r["success"] and r["customer_id"] == "CUST104"
        r = _json.loads(execute_tool("find_customer", {"account_code": "ab 10101"}))
        assert r["success"] and r["customer_id"] == "CUST101"


# --- from test_address_resolver.py ---


def test_find_customer_by_account_code(db_connection):
    from agent.tools import find_customer

    r = find_customer(account_code="AB-10109")
    assert r["success"] is True
    assert r["customer_id"] == "CUST109"


def test_find_customer_unknown_account_code(db_connection):
    from agent.tools import find_customer

    r = find_customer(account_code="AB-99999")
    assert r["success"] is False
