"""What the caller says beside the answer (contract 2.1): the turn is split into its asides and
the words that answer.

An aside is a whole clause that asks or tells the agent something of its own („Tu robotas?", „Ką
daryt?"). It is taken out of the turn, so every reader reads the answer as if nothing else had
been said; the engine reacts to the aside first (`decide/rules/react.py`) and the question whose
turn it is comes after it.

It reads the caller's words only. A clause is an aside only when nothing in it answers: what the
rules are not sure of stays in the turn.
"""

from __future__ import annotations

import re

from pydantic import BaseModel

from ..contract.locale import vocab

WHAT_NEXT = "what_next"
ROBOT = "robot"

# Between the clauses of one turn: the end of a sentence, or a comma no digit follows („868, 321").
_CLAUSE_RE = re.compile(r"(?<=[.!?…])\s+|(?<=,)\s+(?!\d)")


class Aside(BaseModel):
    """One thing said beside the answer, with the caller's own words."""

    kind: str
    value: str = ""
    quote: str = ""


def split(text: str | None) -> tuple[str, list[Aside]]:
    """(the words that answer, the asides). The text comes back untouched when it has none."""
    said = (text or "").strip()
    clauses = [c for c in _CLAUSE_RE.split(said) if c.strip()]
    kinds = [_kind(clause, clauses[i + 1 :]) for i, clause in enumerate(clauses)]
    if WHAT_NEXT in kinds and not _answers(
        [c for c, k in zip(clauses, kinds, strict=True) if not k]
    ):
        # „Ką man daryti?" alone, or after „nesupratau", asks for help with the step that is out.
        kinds = [None if k == WHAT_NEXT else k for k in kinds]
    asides = [Aside(kind=k, quote=c.strip()) for c, k in zip(clauses, kinds, strict=True) if k]
    if not asides:
        return said, []
    kept = [c for c, k in zip(clauses, kinds, strict=True) if not k]
    if not _says_anything(kept):
        kept = []
    return " ".join(kept).strip().rstrip(",").strip(), asides


def _words(clause: str) -> list[str]:
    return re.findall(r"\w+", clause.lower())


def _kind(clause: str, after: list[str]) -> str | None:
    if _asks_what_next(clause, after):
        return WHAT_NEXT
    if asks_robot(clause):
        return ROBOT
    return None


def _says_anything(clauses: list[str]) -> bool:
    """More than „o", „tai", „klausykit" is left."""
    filler = set(vocab("aside_filler"))
    return any(w not in filler for c in clauses for w in _words(c))


def _answers(clauses: list[str]) -> bool:
    """What is left tells something: not a question of its own, nor „nesupratau"."""
    from ..perceive.detectors import detect_confusion, is_real_question

    rest = " ".join(clauses)
    return _says_anything(clauses) and not detect_confusion(rest) and not is_real_question(rest)


def _asks_what_next(clause: str, after: list[str]) -> bool:
    """„Ką daryt?", „Kas toliau?": nothing but asking for the next step. „Ką daryt, jei
    neveiks?" asks something else."""
    words = _words(clause)
    if not set(words) & set(vocab("what_next_asks")):
        return False
    if not set(words) & set(vocab("what_next_step")):
        return False
    known = {*vocab("what_next_asks"), *vocab("what_next_step"), *vocab("what_next_filler")}
    if not set(words) <= known:
        return False
    following = _words(after[0]) if after and clause.rstrip().endswith(",") else []
    return not following or following[0] not in vocab("condition_openers")


def asks_robot(clause: str) -> bool:
    """„Tu robotas?", „Ar aš su robotu kalbu?". „Su robotu nekalbėsiu", „robotas siurblys" and
    „ne robotas" ask nothing about the agent."""
    words = _words(clause)
    if not any(w.startswith(tuple(vocab("robot_words"))) for w in words):
        return False
    if any(
        w not in vocab("robot_question_words") and not w.startswith(tuple(vocab("robot_words")))
        for w in words
    ):
        return False
    return "?" in clause or bool(set(words) & set(vocab("robot_question_openers")))
