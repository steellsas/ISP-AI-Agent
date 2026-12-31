"""The name read-back answer („Ar teisingai išgirdau — jūsų vardas X?") through the
understanding layer (D-29): the reader tells whose the contract is, a refused name, a
correction, a no, a yes or something else; the handlers below act on it and read no text."""

from __future__ import annotations

from typing import Any

from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import BY_KIND, Question
from .head import _clarify_if_not_holder, mark_name_heard, take_stated_relation

_K = AnswerKind


def answer(state: Any, rt: Any, user_input: str) -> bool:
    """True when the answer owns the rest of the turn head (as the legacy reading)."""
    s = state
    if not (s.identity.name_confirm_open and s.identity.name_confirm_asked):
        return objected(state, rt, user_input)
    from ..dispatch import dispatch, may_read, read_now, reading_for

    if not may_read(state, "name_confirm"):
        return False

    reading = reading_for(state, "name_confirm")
    if reading is None or reading.utterance != (user_input or "").strip():
        reading = read_now(state, rt, "name_confirm", user_input)
    s.identity.name_confirm_open = False
    s.identity.name_confirm_asked = False
    from ..question import clear as _q_clear

    _q_clear(state, rt, "name_confirm")
    state.turn.ident_answer = True  # not an answer to the Case
    return bool(dispatch("name_confirm", reading, state, rt))


def objected(state: Any, rt: Any, user_input: str) -> bool:
    """The turn right after the holder's exact name was taken without a read-back: „Ne, mano
    vardas Jonas", „Ne, aš ne Tomas". The name goes to the read-back; the holder's is not
    repeated (#78). Any other turn leaves it standing."""
    s = state
    taken = s.identity.name_exact_turn
    if taken is None:
        return False
    heard = len(s.intake.heard_utterances or [])
    if heard == taken:
        return False  # still the turn the name came on
    s.identity.name_exact_turn = None
    if s.closing.case_closed or heard != taken + 1:
        return False
    from ..dispatch import read_quiet

    reading = read_quiet(state, rt, "name_confirm", user_input)
    name = reading.part("name") if reading.has("names_self") else None
    if not name and not reading.has("not_me"):
        return False
    s.identity.caller_name = name or "nenurodyta"
    s.identity.caller_relation = "unknown"
    s.identity.name_confirm_open = True
    s.identity.name_confirm_asked = False
    state.turn.ident_answer = True
    rt.tracer.emit("decision", intent="caller_name", action="objected", value=name)
    return True


def _relation(state: Any, rt: Any, reading: Reading) -> bool:
    relation = reading.part("relation")
    if not relation:
        return _passed(state, rt, reading)
    state.identity.caller_relation = relation
    mark_name_heard(state)
    rt.tracer.emit("decision", intent="caller_name", action="confirmed", relation=relation)
    return True


def _refused(state: Any, rt: Any, reading: Reading) -> bool:
    # The caller will not say it — taken as that, the call goes on.
    state.identity.caller_name = "nenurodyta"
    state.identity.caller_relation = "unknown"
    take_stated_relation(state, rt)
    rt.tracer.emit("decision", intent="caller_name", action="refused")
    return True


def _corrected(state: Any, rt: Any, reading: Reading) -> bool:
    from ...perceive.caller import holder_spelling

    name = reading.part("name") or reading.value
    if not name:
        return _passed(state, rt, reading)
    state.identity.caller_name = holder_spelling(state, name) or name
    mark_name_heard(state)
    rt.tracer.emit("decision", intent="caller_name", action="corrected", value=name)
    _clarify_if_not_holder(state, rt)
    return True


def _denied(state: Any, rt: Any, reading: Reading) -> bool:
    # „Ne" and no name in it — the name is asked again (the ladder does); once the result is told
    # there is no ladder left, and the name stays unknown.
    state.identity.caller_name = None if state.identity.result_pending else "nenurodyta"
    state.identity.caller_name_reasked = True
    rt.tracer.emit("decision", intent="caller_name", action="confirm_denied")
    return True


def _confirmed(state: Any, rt: Any, reading: Reading) -> bool:
    mark_name_heard(state)
    rt.tracer.emit(
        "decision", intent="caller_name", action="confirmed", value=state.identity.caller_name
    )
    _clarify_if_not_holder(state, rt)
    return True


def _goodbye(state: Any, rt: Any, reading: Reading) -> bool:
    """„Ačiū, viso gero" objects to nothing: the name stands, and the goodbye is the dialog's —
    the end is confirmed first, as on any free turn (T23)."""
    from .head import _wants_to_end

    rt.tracer.emit(
        "decision", intent="caller_name", action="confirmed", value=state.identity.caller_name
    )
    _wants_to_end(state, rt, reading)
    return True


def _question(state: Any, rt: Any, reading: Reading) -> bool:
    """A question with an objection in it („Ne, mano vardas Jonas, o kiek skolingas?") corrects the
    name first; a plain question objects to nothing."""
    if reading.has("names_self") and reading.part("name"):
        return _corrected(state, rt, reading)
    if reading.has("not_me"):
        return _denied(state, rt, reading)
    return _passed(state, rt, reading)


def _passed(state: Any, rt: Any, reading: Reading | None) -> bool:
    """Not an answer to it („O ar šitas skambutis kainuos?"): nobody objected to the name — it
    stands, and the turn goes on to what they did say."""
    state.turn.ident_answer = False
    rt.tracer.emit("decision", intent="caller_name", action="confirm_passed")
    _clarify_if_not_holder(state, rt)
    return False


def _expectation(state: Any, rt: Any) -> Expectation:
    from ...dialog_utils import last_agent_question

    return Expectation(
        question_id="name_confirm",
        expects="yes_no_or_value",
        value_type="name",
        anchor=last_agent_question(state) or "",
        refusals=["no_name"],
        use_llm=False,
        context={"name": state.identity.caller_name or ""},
    )


QUESTIONS = [
    Question(
        id="name_confirm",
        owner="identify",
        mixed=BY_KIND,
        is_open=lambda s: bool(
            s.identity.name_confirm_open
            and s.identity.name_confirm_asked
            and not s.closing.case_closed
        ),
        expectation=_expectation,
        handlers={
            _K.YES: _confirmed,
            _K.NO: _denied,
            _K.VALUE: _corrected,
            _K.QUESTION: _question,
            _K.REFUSAL: _refused,
            _K.FAREWELL: _goodbye,
            _K.OTHER_ANSWER: _relation,
            _K.UNCLEAR: _passed,
        },
        replaces_perception=False,
        lazy=True,
    )
]
