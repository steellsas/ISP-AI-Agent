"""#120: caller numbers in one shape, so the lookup and the ticket see the same number."""

import pytest

FUNCTION = "CRM ir tinklo įrankiai"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("+37060020110", "+37060020110"),
        ("+ 37060020110", "+37060020110"),
        ("+370 600 20110", "+37060020110"),
        ("(8-600) 20110", "+37060020110"),
        ("860020110", "+37060020110"),
        ("37060020110", "+37060020110"),
        ("0037060020110", "+37060020110"),
        ("unknown", "unknown"),
        ("", ""),
        ("+ ***0110", "+ ***0110"),
    ],
)
def test_normalize_phone(raw, expected):
    from utils import normalize_phone

    assert normalize_phone(raw) == expected


def test_new_call_keeps_the_normalized_number():
    from agent.runtime import new_call

    state, _rt = new_call(caller_phone="+ 37060020110")
    assert state.identity.caller_phone == "+37060020110"
