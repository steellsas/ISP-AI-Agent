"""The caller's answer to the clarifying ladder's choice and to its third question.

The ladder asks in other words than the step („…greitai, lėtai ar visai neatsidaro?"), so the
step's own reader does not know every option. The words are data (`clarify_answers`,
`clarify_bare` in the locale); this module only matches them.
"""

from __future__ import annotations

import re

from ..contract.locale import lang, vocab, vocab_map

SLOW = "_slow"  # „lėtai": the internet works, but not as it should
NOT_YET = "_not_yet"  # „dar nebandžiau": they are still to do it
TOLD = "_told"  # they answered the third question, and it is no value of the fact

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
    said = _named(question, text)
    return None if said == TOLD and rung != OTHER_WAY else said


def _named(question: str, text: str) -> str | None:
    """The option the words name. „Ne dabar" and „telefone ne" name it only to deny it: the
    other one is meant when the question has just two (`clarify_either_or`)."""
    fold = lang().fold
    answers = vocab_map("clarify_answers")
    if question.startswith("_step_") and question not in answers:
        question = "_step"
    options = answers.get(question) or ()
    clauses = []
    for clause in re.split(r"[.,!?…;]+", fold(text)):
        words = [w.strip(':„“"') for w in clause.split()]
        clauses.append(f" {' '.join(w for w in words if w)} ")
    denied = set()
    for value, marks in options:
        for mark in marks:
            heard = [_heard(clause, fold(mark)) for clause in clauses]
            if True in heard:
                return str(value)
            if False in heard:
                denied.add(str(value))
    left = {str(value) for value, _ in options} - denied
    if denied and len(left) == 1 and question in vocab("clarify_either_or"):
        return left.pop()
    return None


def _heard(clause: str, mark: str) -> bool | None:
    """Is the mark said in the clause: False when only to deny it, None when not at all. A mark
    starts a spoken word, so „veikia" is not heard in „neveikia"."""
    whole = mark.endswith("=")
    found = re.finditer(rf" {re.escape(mark.rstrip('='))}{'' if whole else r'[^ ]*'}(?= )", clause)
    said = None
    for match in found:
        before, after = clause[: match.start()], clause[match.end() :]
        if not re.search(r" ne( per| i| prie)?$", before) and after.strip() != "ne":
            return True
        said = False
    return said


def is_about(question: str, value: str | None, about: str, text: str | None) -> bool:
    """Do the caller's words name the thing or its value? `about`: the sentence that would tell
    them what they said. Only then may the agent say „Sakėte, kad …" of a reading that no word
    reader made."""
    if not text:
        return False
    if value is not None and _named(question, text) == value:
        return True
    fold = lang().fold

    def stems(words: str) -> set[str]:
        return {w[:5] for w in re.findall(r"\w+", fold(words)) if len(w) >= 5}

    return bool(stems(about) & stems(text))


def not_yet(question: str, text: str | None) -> bool:
    """„Nebandžiau": they have not looked — no value, and nothing unclear either."""
    return bool(text) and _named(question, text) == NOT_YET
