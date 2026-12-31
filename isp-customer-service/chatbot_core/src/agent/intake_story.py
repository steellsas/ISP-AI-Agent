"""What the caller told us, by the address it was about.

An identified caller answers questions about ONE address. When they turn out to be calling about
another, those answers describe the wrong place: they stay in `heard_utterances` (the rules count
the caller's turns by its length) and are read for no fact, symptom or ticket. What was said
before the first identification is the caller's own story and stays.
"""

from __future__ import annotations

from typing import Any


def about_this_address(state: Any, end: int | None = None) -> list[str]:
    """The caller's sentences without those about an address they left (`end`: up to there)."""
    left = set(getattr(state.intake, "other_address_at", None) or [])
    heard = list(state.intake.heard_utterances or [])[:end]
    return [said for i, said in enumerate(heard) if i not in left]


def leave_address(state: Any, change: str) -> int:
    """The caller is calling about another address: what they said since the identification was
    about the one they leave. `change` (the sentence that named the other address) and what
    follows it are already about the new one. Returns how many sentences came before it."""
    from .perceive.nlu import extract_symptoms

    intake = state.intake
    heard = intake.heard_utterances
    start, notes_start = intake.address_from or [len(heard), len(state.notes.items)]
    end = len(heard)
    for i in range(end - 1, start - 1, -1):
        # The history keeps the whole sentence; `change` may be only the part that answers.
        this_turn = i == end - 1 and change == state.turn.user_input
        if this_turn or heard[i] == (change or "").strip():
            end = i
            break
    intake.other_address_at = [*intake.other_address_at, *range(start, end)]
    intake.address_from = None
    # Overheard facts were read against the old address's open question. They are removed, not
    # rejected: the same value heard again about the new address must be written down.
    state.notes.items[notes_start:] = [
        note for note in state.notes.items[notes_start:] if note.kind != "fact"
    ]
    state.turn.overheard = None
    intake.symptoms = {}
    for said in about_this_address(state):
        intake.symptoms.update(extract_symptoms(said))
    return min(end, max(len(heard) - 1, 0))
