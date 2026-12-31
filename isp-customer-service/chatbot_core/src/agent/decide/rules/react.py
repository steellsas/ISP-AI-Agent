"""The engine's short reaction to what the caller said beside the answer (contract 2.1).

One order for a mixed turn: the answer is written down (its own question reads it), the aside gets
one short reaction, then comes the question whose turn it is. The words are the engine's: said
before the reply, whoever words it (`execute/say.py`).

A turn that was nothing but asides answers no question: no rule reads it, no limit is spent, and
the question that is out is said once more after the reaction.
"""

from __future__ import annotations

from typing import Any

from ...understanding import aside
from ..plan import Say, TurnPlan
from . import contact_note, person_request
from .head import case_owes_ticket


def plan(state: Any, rt: Any) -> TurnPlan | None:
    """The turn that was only asides: the reaction, then the question that is out."""
    if state.turn.user_input != "" or not state.turn.asides or person_request.opens(state):
        return None
    ended = person_request.not_found_again(state, rt)
    if ended is not None:
        return ended
    words = _reactions(state)
    if not words or case_owes_ticket(state):
        return None  # the conclusion is said: the registration starts, after the reaction
    from ..asked import ASIDE_ONLY

    state.turn.asides_told = True
    rt.tracer.emit("decision", intent="aside", action="react", kinds=_kinds(state))
    return TurnPlan(
        owner="diagnosis" if state.identity.customer_id else "intake",
        rule=ASIDE_ONLY,
        say=Say(
            kind="phrase",
            text=" ".join([*words, _standing_words(state, rt)]),
            stage="diagnosis" if state.identity.customer_id else "intake",
        ),
    )


def _standing_words(state: Any, rt: Any) -> str:
    """What the caller goes on with: the instruction or the question that is out."""
    from ...dialog_utils import anchor_text, question_out
    from ..asked import words_out
    from .case_rule import instruction_out

    return (
        words_out(state) or instruction_out(state) or question_out(state) or anchor_text(state, rt)
    )


def words_before(state: Any, rt: Any) -> str | None:
    """The reaction said before this turn's reply, once."""
    if state.turn.asides_told or not (state.turn.asides or state.turn.came_back):
        return None
    state.turn.asides_told = True
    words = _reactions(state)
    if not words:
        return None
    rt.tracer.emit("decision", intent="aside", action="react_first", kinds=_kinds(state))
    return " ".join(words)


def _kinds(state: Any) -> list[str]:
    return [a["kind"] for a in state.turn.asides]


def _reactions(state: Any) -> list[str]:
    """One reaction per kind; „ką daryt?" is answered by the next step itself."""
    from ...contract.locale import phrase

    said = []
    if aside.ROBOT in _kinds(state):
        said.append(phrase("react.robot"))
    person = person_request.words_beside(state)
    if person:
        said.append(person)
    number = contact_note.words(state)
    if number:
        said.append(number)
    said += [phrase(f"react.{k}") for k in _kinds(state) if k in (aside.MOVED, aside.MOVING)]
    if state.turn.came_back:
        said.append(phrase("react.came_back"))
    return said
