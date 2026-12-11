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
    from .rules import (
        closing,
        head,
        identify_phase,
        name_confirm,
        problem_gate,
        reply,
        requests,
        ticket,
        ticket_amend,
        wrap_handover,
    )

    return [
        *ticket.QUESTIONS,
        *ticket_amend.QUESTIONS,
        *identify_phase.QUESTIONS,
        *name_confirm.QUESTIONS,
        *problem_gate.QUESTIONS,
        *head.QUESTIONS,
        *closing.QUESTIONS,
        *requests.QUESTIONS,
        *wrap_handover.QUESTIONS,
        *reply.QUESTIONS,
    ]


def check() -> list[str]:
    """The startup check: a handler for every answer kind of every question."""
    return missing_handlers(questions())


def get(question_id: str) -> Question:
    for q in questions():
        if q.id == question_id:
            return q
    raise KeyError(question_id)


def open_question(state: Any, *, perceive: bool = False) -> Question | None:
    """The question the caller is answering this turn, or None. In perceive, a lazy question
    (read by the engine when the turn reaches it) is not read."""
    return next((q for q in questions() if q.is_open(state) and not (perceive and q.lazy)), None)


def read_turn(state: Any, rt: Any, utterance: str, *, perceive: bool = False) -> Question | None:
    """Read this turn against the open question; the reading goes on the turn scratch."""
    from ..understanding.reader import read

    question = open_question(state, perceive=perceive)
    if question is None:
        return None
    expectation = question.expectation(state, rt)
    reading = read(expectation, utterance, model=rt.config.model)
    state.turn.reading = reading.model_dump(mode="json")
    _trace(rt, reading)
    return question


def _trace(rt: Any, reading: Reading) -> None:
    rt.tracer.emit(
        "understanding_reading",
        question=reading.question_id,
        kind=reading.kind.value,
        value=reading.value,
        quote=reading.quote,
        source=reading.source,
        confidence=reading.confidence,
        side_facts=reading.facts(),
        parts={p.key: p.value for p in reading.parts},
        signals=reading.signals,
        notes=reading.notes,
    )


def read_now(
    state: Any, rt: Any, question_id: str, utterance: str, *, rules_only: bool = False
) -> Reading:
    """Read `utterance` against the named question at once (an answer checked outside the turn's
    own reading, as the name read-back is); the reading goes on the turn scratch too.
    `rules_only`: no model call (a turn read only for what the rules see in passing)."""
    from ..understanding.reader import read

    expectation = get(question_id).expectation(state, rt)
    if rules_only:
        expectation = expectation.model_copy(update={"use_llm": False})
    reading = read(expectation, utterance, model=rt.config.model)
    state.turn.reading = reading.model_dump(mode="json")
    _trace(rt, reading)
    return reading


def read_free(state: Any, rt: Any, question_id: str, utterance: str | None) -> Reading:
    """Read `utterance` against a free-turn question (`understanding/rules/free.py`): rules only,
    plus the turn's perception call where the rules found no kind (D2). Kept once per turn and
    question in `turn.free_readings`, apart from the reading of the question that was out."""
    from ..understanding.free import from_perception
    from ..understanding.reader import read

    text = (utterance or "").strip()
    # The readers see the identified address and the news told: a redecide hop after either reads
    # again.
    from .rules.head import news_out

    key = (
        f"{state.identity.customer_id or ''}|{state.identity.customer_address or ''}|"
        f"{news_out(state)}|{text}"
    )
    cached = state.turn.free_readings.get(question_id)
    if cached and cached.get("key") == key:
        return Reading.model_validate(cached["reading"])
    expectation = get(question_id).expectation(state, rt).model_copy(update={"use_llm": False})
    reading = read(expectation, text, model=rt.config.model)
    reading = from_perception(expectation, reading, state.turn.perception)
    state.turn.free_readings[question_id] = {
        "key": key,
        "reading": reading.model_dump(mode="json"),
    }
    _trace(rt, reading)
    return reading


def read_quiet(state: Any, rt: Any, question_id: str, utterance: str | None) -> Reading:
    """Read an utterance heard earlier against a question, rules only: not traced, not kept (the
    reply layer looks back over the caller's earlier sentences for a name they gave)."""
    from ..understanding.reader import read

    expectation = get(question_id).expectation(state, rt).model_copy(update={"use_llm": False})
    return read(expectation, (utterance or "").strip(), model=rt.config.model)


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
    if state.turn.reading is not None and state.turn.reading.get("question_id") == question_id:
        state.turn.reading["consumed"] = True
    rt.tracer.emit(
        "decision",
        intent="understanding",
        action="dispatch",
        question=question_id,
        kind=reading.kind.value,
    )
    return get(question_id).handlers[reading.kind](state, rt, reading)
