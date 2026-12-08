"""The engine side of the understanding layer (D-29): which question is out, its reading, and
the handler that acts on it. No caller text here — the reading is typed.

    perceive: open_question(state) → read_turn(...) → state.turn.reading
    decide:   reading_for(state, question) → dispatch(question, reading, state, rt)
"""

from __future__ import annotations

from typing import Any

from ..understanding.contracts import Reading
from ..understanding.questions import Question, missing_handlers


def questions() -> list[Question]:
    """Every question that reads its answer through the layer, in precedence order."""
    from .rules import ticket, ticket_amend

    return [*ticket.QUESTIONS, *ticket_amend.QUESTIONS]


def check() -> list[str]:
    """The startup check: a handler for every answer kind of every question."""
    return missing_handlers(questions())


def get(question_id: str) -> Question:
    for q in questions():
        if q.id == question_id:
            return q
    raise KeyError(question_id)


def open_question(state: Any) -> Question | None:
    """The question the caller is answering this turn, or None."""
    return next((q for q in questions() if q.is_open(state)), None)


def read_turn(state: Any, rt: Any, utterance: str) -> Question | None:
    """Read this turn against the open question; the reading goes on the turn scratch."""
    from ..understanding.reader import read

    question = open_question(state)
    if question is None:
        return None
    expectation = question.expectation(state, rt)
    reading = read(expectation, utterance, model=rt.config.model)
    state.turn.reading = reading.model_dump(mode="json")
    rt.tracer.emit(
        "understanding_reading",
        question=reading.question_id,
        kind=reading.kind.value,
        value=reading.value,
        quote=reading.quote,
        source=reading.source,
        confidence=reading.confidence,
        side_facts=reading.facts(),
        notes=reading.notes,
    )
    return question


def reading_for(state: Any, question_id: str) -> Reading | None:
    """This turn's reading of `question_id`, once: None when the turn was read against another
    question, belongs to another utterance, or was already acted on (a redecide pass)."""
    raw = state.turn.reading
    if not raw or raw.get("question_id") != question_id or raw.get("consumed"):
        return None
    if raw.get("utterance") != (state.turn.user_input or "").strip():
        return None
    return Reading.model_validate({k: v for k, v in raw.items() if k != "consumed"})


def dispatch(question_id: str, reading: Reading, state: Any, rt: Any) -> Any:
    """Run the question's handler for the reading's kind."""
    if state.turn.reading is not None:
        state.turn.reading["consumed"] = True
    rt.tracer.emit(
        "decision",
        intent="understanding",
        action="dispatch",
        question=question_id,
        kind=reading.kind.value,
    )
    return get(question_id).handlers[reading.kind](state, rt, reading)
