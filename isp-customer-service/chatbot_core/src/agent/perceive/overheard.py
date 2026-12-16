"""Overheard facts (D-31, contract 2.4.4): what the caller said about the fault while answering
another phase's question.

Such a fact goes to the call's notes, not to the Case's facts: it may move its question to the
front, but it rules out no card and starts no registration until the caller confirms it in a
turn the Case owns (#121: „Ne" to the name check became `lights=off` and a ticket).
"""

from __future__ import annotations

from typing import Any

from ..graph_v2.state import Note
from ..identify import notes

KIND = "fact"


def overhear(
    state: Any, rt: Any, facts: dict[str, Any], quotes: dict[str, str], utterance: str
) -> None:
    """Write the facts down as heard, with the caller's words."""
    asked = state.dialog.asked
    phase = asked.owner if asked is not None else None
    for key, value in facts.items():
        if value in (None, "", "unknown"):
            continue
        notes.add(
            state, KIND, str(value), quotes.get(key) or utterance or "", part=key, phase=phase
        )
        rt.tracer.emit(
            "evidence",
            action="overheard",
            key=key,
            value=str(value),
            asked=asked.id if asked is not None else None,
        )


def heard(state: Any, key: str) -> Note | None:
    """The newest overheard value of `key` still waiting for the caller's confirmation, when the
    Case does not hold that fact yet."""
    if key in state.case.facts:
        return None
    waiting = notes.heard(state, KIND, key)
    return waiting[-1] if waiting else None


def settle(state: Any, key: str) -> None:
    """The Case got its own answer for `key`: the overheard note has done its work."""
    value = state.case.facts.get(key)
    for note in notes.heard(state, KIND, key):
        note.status = "confirmed" if note.value == value else "rejected"
