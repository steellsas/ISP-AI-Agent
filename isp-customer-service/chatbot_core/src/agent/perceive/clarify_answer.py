"""The caller's answer to the clarifying ladder's choice and to its third question.

The ladder asks in other words than the step („…greitai, lėtai ar visai neatsidaro?"), so the
step's own reader does not know every option. The words are data (`clarify_answers`,
`clarify_bare` in the locale); this module only matches them.
"""

from __future__ import annotations

from ..contract.locale import lang, vocab_map

SLOW = "_slow"  # „lėtai": the internet works, but not as it should
NOT_YET = "_not_yet"  # „dar nebandžiau": they are still to do it

CHOICE, OTHER_WAY = 2, 3


def read(question: str, text: str | None, rung: int) -> str | None:
    """The value (or SLOW / NOT_YET) the words name, or None. A bare „taip" or „ne" chooses
    nothing between options; to the third question it means what `clarify_bare` says."""
    from .detectors import bare_yes_no, detect_yes_no

    if not text:
        return None
    if bare_yes_no(text):
        if rung != OTHER_WAY:
            return None
        said = detect_yes_no(text)
        meant = vocab_map("clarify_bare").get(question) or {}
        return meant.get(said.value) if said is not None else None
    if question.startswith("_step_"):
        question = "_step"
    return _named(question, text)


def _named(question: str, text: str) -> str | None:
    fold = lang().fold
    words = [w.strip('.,!?…;:„“"') for w in fold(text).split()]
    said = f" {' '.join(w for w in words if w)}"
    for value, marks in vocab_map("clarify_answers").get(question) or ():
        if any(_heard(said, fold(mark)) for mark in marks):
            return str(value)
    return None


def _heard(said: str, mark: str) -> bool:
    """A mark starts a spoken word, so „veikia" is not heard in „neveikia"."""
    if mark.endswith("="):
        return f" {mark[:-1]} " in f"{said} "
    return f" {mark}" in said


def not_yet(question: str, text: str | None) -> bool:
    """„Nebandžiau": they have not looked — no value, and nothing unclear either."""
    return bool(text) and _named(question, text) == NOT_YET
