"""The call's notes (D-23): what the caller said, kept with their words until confirmed."""

from __future__ import annotations

from typing import Any

from ..graph_v2.state import Note


def add(
    state: Any,
    kind: str,
    value: str,
    quote: str,
    *,
    part: str | None = None,
    phase: str | None = None,
) -> Note:
    """Write down what was heard; the same value heard again keeps its first note."""
    phase = phase or ("identify" if state.identify.active else "intake")
    for note in state.notes.items:
        if note.kind == kind and note.part == part and note.value == value:
            return note
    note = Note(
        phase=phase,
        kind=kind,
        part=part,
        value=value,
        quote=(quote or "")[:200],
        turn=state.dialog.turn_count,
    )
    state.notes.items.append(note)
    return note


def heard(state: Any, kind: str, part: str | None = None) -> list[Note]:
    """Notes of this kind still waiting for the caller's confirmation."""
    return [
        n
        for n in state.notes.items
        if n.kind == kind and n.status == "heard" and (part is None or n.part == part)
    ]


def latest(state: Any, kind: str) -> Note | None:
    """The newest note of this kind that was not rejected."""
    for note in reversed(state.notes.items):
        if note.kind == kind and note.status != "rejected":
            return note
    return None


def settle(state: Any, kind: str, status: str, part: str | None = None) -> None:
    """Mark the waiting notes of this kind confirmed or rejected."""
    for note in heard(state, kind, part):
        note.status = status
