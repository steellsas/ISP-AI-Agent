"""What the caller says about the step without answering it: they came back to the device, or they
say they did the thing before anyone asked.

The word lists live in `locales/<lang>/vocabulary.yaml`. Nothing here moves the call.
"""

from __future__ import annotations

import re

from ..contract.locale import vocab


def _clause_said(text: str | None, words: list[str]) -> str | None:
    """The clause that says one of `words` about now: „kai atėjau, nedegė" and „atėjau namo
    vakar" tell of another time."""
    from ..perceive.detectors import starts_a_word

    for clause in re.split(r"[.!?…,;]+", (text or "").lower()):
        if not starts_a_word(clause, words):
            continue
        first = clause.split()[0]
        if first not in vocab("time_clause_openers") and not starts_a_word(
            clause, vocab("another_time")
        ):
            return clause
    return None


def came_back(text: str | None) -> bool:
    """„Atėjau", „Jau esu prie routerio" — said by the caller about themselves, now."""
    from ..perceive.detectors import not_there_yet

    return not_there_yet((text or "").lower()) is None and bool(
        _clause_said(text, vocab("came_back"))
    )


def only_came_back(text: str | None) -> bool:
    """The turn says nothing else: „Atėjau, lempučių nedega" answers a step too."""
    if not came_back(text):
        return False
    from ..perceive.detectors import starts_a_word

    left = (text or "").lower()
    for words in sorted(vocab("came_back"), key=len, reverse=True):
        left = re.sub(rf"(?<!\w){re.escape(words)}(?!\w)", " ", left)
    return all(starts_a_word(w, vocab("came_back_fillers")) for w in re.findall(r"\w+", left))


def about_another_time(text: str | None, words: list[str]) -> bool:
    """„Vakar perkroviau": done, but not now — it finishes no step."""
    from ..perceive.detectors import starts_a_word

    return starts_a_word(text, words) and _clause_said(text, words) is None


def not_done(text: str | None, words: list[str]) -> bool:
    """„Neperkroviau" — and nothing of `words` done beside it („ištraukiau, bet neįkišau")."""
    from ..perceive.detectors import starts_a_word

    return starts_a_word(text, [f"ne{w}" for w in words]) and not starts_a_word(text, words)


def claims(text: str | None, words: list[str]) -> bool:
    """„Jau perkroviau", „perkroviau prieš skambindamas" — not „neperkroviau", not „vakar"."""
    return _clause_said(text, words) is not None


def said_as_before(text: str | None) -> bool:
    """„JAU perkroviau", „TIKRAI perkroviau": done before it was asked for."""
    from ..perceive.detectors import starts_a_word

    return starts_a_word(text, vocab("said_as_before"))
