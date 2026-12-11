"""Caller phone numbers in one shape (E.164 for Lithuanian numbers)."""

import re

_SEPARATORS = re.compile(r"[\s\-().–]")


def normalize_phone(raw: str | None) -> str | None:
    """Return a Lithuanian number as ``+370XXXXXXXX``; anything else unchanged.

    Spaces, dashes, dots and brackets are dropped („+ 370 600 20110“, „(8-600) 20110“).
    A national ``8XXXXXXXX`` or a bare ``370XXXXXXXX`` gets the ``+370`` prefix.
    A value that is not a number (``unknown``, a masked one) is returned as it was.
    """
    if raw is None:
        return None
    text = str(raw).strip()
    compact = _SEPARATORS.sub("", text)
    if compact.startswith("00"):
        compact = "+" + compact[2:]
    digits = compact.lstrip("+")
    if not digits.isdigit():
        return text
    if len(digits) == 11 and digits.startswith("370"):
        return "+" + digits
    if len(digits) == 9 and digits.startswith("8"):
        return "+370" + digits[1:]
    if compact.startswith("+"):
        return compact
    return text
