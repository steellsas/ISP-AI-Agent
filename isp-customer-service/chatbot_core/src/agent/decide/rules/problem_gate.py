"""The problem gate (intake, before identification) through the understanding layer (D-29).

No identification until an in-scope problem is reached. The caller's turn arrives as a `Reading`
(`understanding/rules/problem.py`); the rules below act on it and read no text:

- `problem_gate.guess`   — „Ar gerai suprantu – …?" is out: a yes takes the type, an unclear
  answer asks once more (`problem_confirm_max_asks`), anything else lets the guess go and the
  turn is read as the problem; a guess not answered on the turn right after it was asked (the
  turn went to the end-confirm, a greeting) is let go without a no;
- `problem_gate.boundary` — a type outside the agent's competence (not_ours / chat) named in the
  caller's words gets its boundary reply (no identification);
- `problem_gate.limit`   — after `problem_gate_max_turns` fruitless turns a polite close;
- `problem_gate.read`    — a type taken as said, a guess asked to confirm, a boundary reply,
  or the ladder: three scripted asks, then the narrator.

With `UNDERSTANDING=legacy` the gate reads the text (`problem_gate_legacy.py`).
"""

from __future__ import annotations

import os
from typing import Any

from ...closing import close_call
from ...contract import limits
from ...contract.locale import phrase
from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import Question
from ...understanding.rules import problem as problem_rules

_K = AnswerKind

# The problem gate's prompts in order: ask, say why, say what happens without an answer.
_GATE_ASKS = (
    "identification.ask_problem",
    "identification.ask_problem_why",
    "identification.ask_problem_last",
)
# A confirm handler's answer: the guess is let go and the turn is read as the problem.
_READ_AGAIN = "read_again"


def gate_reply(state: Any, rt: Any, user_input: str) -> str | None:
    """The gate's words for this turn, or None (the problem was taken, or the narrator words
    it)."""
    if state.intake.problem_guess is not None and not _guess_live(state):
        guess = _let_go(state)
        rt.tracer.emit("decision", intent="problem_gate", action="guess_stale", value=guess)
    if state.intake.problem_guess is not None:
        reading = _read(state, rt, "problem_confirm", user_input)
        got = _dispatch(state, rt, "problem_confirm", reading)
        if got != _READ_AGAIN:
            return got
    # The boundary type is read below from the same words (intake's one-shot is the legacy one).
    state.intake.boundary_problem = None
    ruled = _read(state, rt, "problem", user_input, rules_only=True, trace=False)
    if ruled.kind == _K.VALUE and ruled.source == "rule" and not _solvable(ruled.value):
        return _boundary_named(state, rt, ruled)
    state.intake.ask_problem_count += 1
    if state.intake.ask_problem_count >= limits.get("problem_gate_max_turns"):
        return _limit_reached(state, rt)
    reading = _read(state, rt, "problem", user_input)
    return _dispatch(state, rt, "problem", reading)


# --- reading -------------------------------------------------------------------------------------


def _expectation(state: Any, rt: Any, question_id: str, text: str | None) -> Expectation:
    from ...dialog_utils import last_agent_question

    return Expectation(
        question_id=question_id,
        expects="value" if question_id == "problem" else "yes_no_or_value",
        value_type="problem",
        anchor=last_agent_question(state) or state.dialog.last_question or "",
        refusals=list(problem_rules.REFUSALS),
        # The confirm answer is read by the rules only: no model call (D2).
        use_llm=question_id == "problem",
        context=problem_rules.context_for(state, text),
    )


def _expectation_for(question_id: str):
    def build(state: Any, rt: Any) -> Expectation:
        return _expectation(state, rt, question_id, state.turn.user_input)

    return build


def _read(
    state: Any,
    rt: Any,
    question_id: str,
    text: str | None,
    *,
    rules_only: bool = False,
    trace: bool = True,
) -> Reading:
    """Read the gate's utterance (passed in: the gate may run before the turn records it)."""
    from ...understanding.reader import read
    from ..dispatch import _trace

    exp = _expectation(state, rt, question_id, text)
    if rules_only:
        exp = exp.model_copy(update={"use_llm": False})
    reading = read(exp, text, model=rt.config.model)
    state.turn.reading = reading.model_dump(mode="json")
    if trace:
        _trace(rt, reading)
    return reading


def _dispatch(state: Any, rt: Any, question_id: str, reading: Reading) -> Any:
    from ..dispatch import dispatch

    return dispatch(question_id, reading, state, rt)


def _solvable(label: str | None) -> bool:
    from ...intents import problem_policy

    return problem_policy(label) in ("solve", "register")


# --- the gate's rules ----------------------------------------------------------------------------


def _boundary_named(state: Any, rt: Any, reading: Reading) -> str:
    """`problem_gate.boundary`: the caller named a type outside the agent's competence."""
    from ...intents import problem_boundary_reply

    s = state
    s.intake.ask_problem_count += 1
    if not s.identity.customer_id:
        s.closing.unidentified_reason = "not_a_customer"  # the contact record (D-14)
    rt.tracer.emit("decision", intent="problem_gate", action="boundary", value=reading.value)
    return problem_boundary_reply(reading.value) or phrase("identification.ask_problem")


def _limit_reached(state: Any, rt: Any) -> str:
    """`problem_gate.limit`: not a customer or an unclear situation — a polite close without a
    ticket (a ticket without customer_id is impossible). The goodbye states the reason and IS
    the end (U1/U8)."""
    close_call(state, rt, "declined", complete=True)
    if not state.identity.customer_id:
        state.closing.unidentified_reason = "not_a_customer"  # no problem of ours was named
    rt.tracer.emit("decision", intent="problem_gate", action="close")
    return phrase("identification.no_problem_goodbye")


def _ladder(state: Any, rt: Any, asking: bool) -> str | None:
    """No problem reached this turn: three prompts, each explaining more (U8), then the
    narrator words the question (a caller's question goes to it at once)."""
    p_asks = state.intake.ask_problem_count - 1
    if p_asks < limits.get("problem_gate_scripted_asks") and not asking:
        return phrase(_GATE_ASKS[min(p_asks, len(_GATE_ASKS) - 1)])
    if os.getenv("NARRATOR_QUESTIONS", "on").lower() == "on":
        state.turn.directives.ident = {
            "kind": "problem_gate",
            "adresas": None,
            "fallback": phrase("identification.ask_problem"),
        }
        return None  # the narrator words it (isolated directive turn)
    if asking:
        return None  # scripted mode: a question goes to the LLM
    return phrase("identification.ask_problem")


# --- `problem`: what the call is about --------------------------------------------------------------


def _problem_value(state: Any, rt: Any, reading: Reading) -> str | None:
    """`problem_gate.read`: a catalog type. Solved or registered types are taken (a model guess
    below the commit confidence is asked first); any other type gets its boundary reply."""
    from ...intents import problem_boundary_reply, problem_confirm_question, problem_policy

    label = str(reading.value)
    policy = problem_policy(label)
    if reading.source == "llm":
        rt.tracer.emit(
            "decision",
            intent="problem_gate",
            action="llm_guess",
            value=label,
            reason=f"{policy}:{reading.confidence:.2f}",
        )
    if not _solvable(label):
        return problem_boundary_reply(label) or phrase("identification.ask_problem")
    if not problem_rules.is_guess(reading):
        state.intake.problem_type = label  # implicit confirmation: the narrator acknowledges it
        rt.tracer.emit("decision", intent="problem_gate", action="taken", value=label)
        return None
    question = problem_confirm_question(label)
    if label == state.intake.problem_denied or not question:
        rt.tracer.emit("decision", intent="problem_gate", action="guess_not_asked", value=label)
        return _ladder(state, rt, reading.has("asked"))
    state.intake.problem_guess = label
    state.intake.problem_confirm_asks = 1
    state.intake.problem_confirm_turn = _caller_turn(state)
    rt.tracer.emit("decision", intent="problem_gate", action="guess_asked", value=label)
    return question


def _problem_none(state: Any, rt: Any, reading: Reading) -> str | None:
    """No type in the turn (a no, an unclear turn, a yes to nothing, a refusal to say): the
    ladder asks again."""
    if problem_rules.unknown_label(reading):
        # Not a type the catalog knows: never taken as the problem.
        rt.tracer.emit(
            "decision", intent="problem_gate", action="llm_label_unknown", value=reading.value
        )
    return _ladder(state, rt, reading.has("asked"))


def _problem_question(state: Any, rt: Any, reading: Reading) -> str | None:
    return _ladder(state, rt, True)


def _problem_end(state: Any, rt: Any, reading: Reading) -> str | None:
    """A goodbye or „I don't want to go on" before any problem: the end is confirmed first, as on
    any free turn (T23)."""
    from .head import _wants_to_end, confirm_end_key

    if _wants_to_end(state, rt, reading) and state.dialog.end_confirm_pending:
        return phrase(confirm_end_key(state))
    return _ladder(state, rt, reading.has("asked"))


# --- `problem_confirm`: „Ar gerai suprantu – …?" ------------------------------------------------


def _caller_turn(state: Any) -> int:
    return len(state.intake.heard_utterances or [])


def _guess_live(state: Any) -> bool:
    """The caller answers the guess on the turn right after it was asked; a turn between (the
    end-confirm after a goodbye, a greeting answered) means the agent asked something else."""
    return _caller_turn(state) <= state.intake.problem_confirm_turn + 1


def _let_go(state: Any) -> str | None:
    guess = state.intake.problem_guess
    state.intake.problem_guess = None
    state.intake.problem_confirm_asks = 0
    return guess


def _guess_confirmed(state: Any, rt: Any, reading: Reading) -> str | None:
    """`problem_gate.guess`: a yes takes the type; the intake goes on this very turn."""
    guess = _let_go(state)
    state.intake.problem_type = guess
    rt.tracer.emit("decision", intent="problem_gate", action="guess_confirmed", value=guess)
    return None


def _guess_replaced(state: Any, rt: Any, reading: Reading) -> str | None:
    """Another type named in the answer: that one is the problem (a boundary type is read as
    the problem)."""
    guess = _let_go(state)
    rt.tracer.emit(
        "decision",
        intent="problem_gate",
        action="guess_replaced",
        value=reading.value,
        reason=str(guess),
    )
    if not _solvable(reading.value):
        return _READ_AGAIN
    state.intake.problem_type = str(reading.value)
    return None


def _guess_denied(state: Any, rt: Any, reading: Reading) -> str:
    """A no: the guess is not asked again in this call; the turn is read as the problem."""
    guess = _let_go(state)
    state.intake.problem_denied = guess
    rt.tracer.emit("decision", intent="problem_gate", action="guess_denied", value=guess)
    return _READ_AGAIN


def _guess_passed(state: Any, rt: Any, reading: Reading) -> str:
    """Not an answer to the guess (a question, a goodbye): the guess is let go, the turn is read
    as the problem — its own rules answer the question or the goodbye."""
    guess = _let_go(state)
    rt.tracer.emit("decision", intent="problem_gate", action="guess_passed", value=guess)
    return _READ_AGAIN


def _guess_refused(state: Any, rt: Any, reading: Reading) -> str:
    if reading.value == "stop":
        return _guess_passed(state, rt, reading)
    return _guess_denied(state, rt, reading)


def _guess_unclear(state: Any, rt: Any, reading: Reading) -> str | None:
    """„Mhm nu": the guess is asked once more (`problem_confirm_max_asks`), then let go as a no."""
    from ...intents import problem_confirm_question

    guess = state.intake.problem_guess
    question = problem_confirm_question(guess)
    if question and state.intake.problem_confirm_asks < limits.get("problem_confirm_max_asks"):
        state.intake.problem_confirm_asks += 1
        state.intake.problem_confirm_turn = _caller_turn(state)
        rt.tracer.emit("decision", intent="problem_gate", action="guess_reasked", value=guess)
        return question
    return _guess_denied(state, rt, reading)


def _open(guess: bool):
    def is_open(s: Any) -> bool:
        return (
            not s.identity.customer_id
            and not s.intake.problem_type
            and not s.closing.case_closed
            and (s.intake.problem_guess is not None) == guess
        )

    return is_open


QUESTIONS = [
    Question(
        id="problem_confirm",
        is_open=_open(guess=True),
        expectation=_expectation_for("problem_confirm"),
        handlers={
            _K.YES: _guess_confirmed,
            _K.NO: _guess_denied,
            _K.VALUE: _guess_replaced,
            _K.QUESTION: _guess_passed,
            _K.REFUSAL: _guess_refused,
            _K.FAREWELL: _guess_passed,
            _K.OTHER_ANSWER: _guess_passed,
            _K.UNCLEAR: _guess_unclear,
        },
        replaces_perception=False,
        lazy=True,
    ),
    Question(
        id="problem",
        is_open=_open(guess=False),
        expectation=_expectation_for("problem"),
        handlers={
            _K.YES: _problem_none,
            _K.NO: _problem_none,
            _K.VALUE: _problem_value,
            _K.QUESTION: _problem_question,
            _K.REFUSAL: _problem_end,
            _K.FAREWELL: _problem_end,
            _K.OTHER_ANSWER: _problem_none,
            _K.UNCLEAR: _problem_none,
        },
        replaces_perception=False,
        lazy=True,
    ),
]
