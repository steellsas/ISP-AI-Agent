"""Kai adreso nėra — empty answers: a warning (address or account code), then a polite close
without a ticket (T-7, A-3).
"""

import pytest

from .helpers import _agent

FUNCTION = "Kai adreso nėra"


# --- from test_identification_rules.py ---


class TestCannotNowDetector:
    """A-banga P1 (gyva #6 2026-09-04: „Ne patogu" ignoruotas): the cannot-now signal.
    (The v1 ladder that acted on it was gated on `resolution.procedure` and is gone.)"""

    def test_in_flow_negaliu_is_not_a_signal(self, db_connection):
        from agent.perceive.detectors import detect_cannot_now

        assert detect_cannot_now("Negaliu prisijungti prie interneto") is False
        assert detect_cannot_now("Negaliu rasti tos dėžutės") is False
        assert detect_cannot_now("Aš negaliu jį ieškoti, dabar esu ne namuose") is True
