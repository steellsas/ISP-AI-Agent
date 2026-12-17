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
  or the ladder: three scripted asks, then the narrator;
- `problem_gate.service` — a fault said without its service („dėžutė neveikia"): „Kas neveikia —
  internetas ar televizija?" (the options are the catalog's services). A service named takes its
  type, „abu" takes the first and files the others as secondary problems; anything else asks
  once more (`problem_service_asks_max`), then the line is checked (`internet_down`, S1). The
  model's guess for such words is set aside (S2). The question is answered only on the turn
  right after it; a turn taken by another rule between asks it again.

A problem taken is said back with the identify phase's first step (D-26, `say_back`).
"""

from __future__ import annotations

import os
from typing import Any

from ...closing import close_call
from ...contract import limits
from ...contract.locale import phrase
from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import BY_KIND, Question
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
    from ..dispatch import may_read

    if state.intake.problem_guess is not None and may_read(state, "problem_confirm"):
        reading = _read(state, rt, "problem_confirm", user_input)
        got = _dispatch(state, rt, "problem_confirm", reading)
        if got != _READ_AGAIN:
            return got
    if _service_live(state) and may_read(state, "problem_service"):
        reading = _read(state, rt, "problem_service", user_input)
        got = _dispatch(state, rt, "problem_service", reading)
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
        expects="yes_no_or_value" if question_id == "problem_confirm" else "value",
        value_type="problem",
        anchor=last_agent_question(state) or state.dialog.last_question or "",
        refusals=list(problem_rules.REFUSALS),
        # The confirm and the service answers are read by the rules only: no model call (D2).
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
    if reading.source == "llm" and reading.has("fault_no_object") and policy == "solve":
        # S2: the words name no service; the model's service is a guess — the caller chooses.
        rt.tracer.emit("decision", intent="problem_gate", action="guess_set_aside", value=label)
        return _ask_service(state, rt, reading)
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
    _ask(state, "problem_confirm")
    return question


def _problem_none(state: Any, rt: Any, reading: Reading) -> str | None:
    """No type in the turn (a no, an unclear turn, a yes to nothing, a refusal to say): the
    ladder asks again."""
    if problem_rules.unknown_label(reading):
        # Not a type the catalog knows: never taken as the problem.
        rt.tracer.emit(
            "decision", intent="problem_gate", action="llm_label_unknown", value=reading.value
        )
    if reading.has("fault_no_object"):
        return _ask_service(state, rt, reading)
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
    state.intake.problem_said_back = True  # the guess said it already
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
        _ask(state, "problem_confirm")
        return question
    return _guess_denied(state, rt, reading)


# --- `problem_service`: „Kas neveikia — internetas ar televizija?" ------------------------------


def _service_live(state: Any) -> bool:
    """The choice is out and this is the turn right after it was asked."""
    s = state.intake
    return (
        s.service_asks > 0
        and not s.problem_type
        and not state.identity.customer_id
        and not state.closing.case_closed
        and _caller_turn(state) <= s.service_asked_turn + 1
    )


def _ask_service(state: Any, rt: Any, reading: Reading, key: str | None = None) -> str | None:
    """`problem_gate.service`: ask which service fails; after `problem_service_asks_max` asks
    the line is checked (S1)."""
    from ...intents import service_options

    s = state.intake
    if s.service_asks >= limits.get("problem_service_asks_max"):
        return _line_check(state, rt)
    if key is None:
        key = "identification.ask_service_2" if s.service_asks else "identification.ask_service"
    s.service_asks += 1
    s.service_asked_turn = _caller_turn(state)
    rt.tracer.emit("decision", intent="problem_gate", action="service_asked", value=s.service_asks)
    _ask(state, "problem_service")
    return phrase(key, options=service_options())


def _ask(state: Any, question_id: str) -> None:
    from ..asked import ask

    ask(state, question_id)


def _line_check(state: Any, rt: Any) -> None:
    """S1: the service stays unclear — the line is checked (it carries both services)."""
    from ...intents import service_problem, services

    first = services()[0] if services() else None
    state.intake.problem_type = service_problem(first)
    state.intake.problem_line_check = True
    rt.tracer.emit(
        "decision", intent="problem_gate", action="line_check", value=state.intake.problem_type
    )
    return None


def _service_value(state: Any, rt: Any, reading: Reading) -> str | None:
    """A service named: its type is taken; „abu" files the other services as secondary."""
    from ...intents import service_problem, services

    label = str(reading.value)
    if not _solvable(label):
        return _problem_value(state, rt, reading)
    state.intake.problem_type = label
    if reading.has("both"):
        for service in services()[1:]:
            other = service_problem(service)
            if other and other != label:
                state.intake.secondary_problems.append(
                    {"type": other, "text": reading.quote[:120], "turn": state.dialog.turn_count}
                )
    rt.tracer.emit(
        "decision",
        intent="problem_gate",
        action="service_taken",
        value=label,
        reason="both" if reading.has("both") else None,
    )
    return None


def _service_again(state: Any, rt: Any, reading: Reading) -> str | None:
    """No service in the answer („nežinau", a yes, an address, a name): asked once more in
    other words, then the line is checked."""
    key = "identification.ask_service_address" if reading.has("address") else None
    return _ask_service(state, rt, reading, key)


def _service_question(state: Any, rt: Any, reading: Reading) -> str | None:
    return _ask_service(state, rt, reading, "identification.ask_service_why")


def _service_end(state: Any, rt: Any, reading: Reading) -> str | None:
    """A goodbye or a refusal to the choice: the end is confirmed first (T23); else asked
    again."""
    from .head import _wants_to_end, confirm_end_key

    if _wants_to_end(state, rt, reading) and state.dialog.end_confirm_pending:
        return phrase(confirm_end_key(state))
    return _ask_service(state, rt, reading)


def _open(guess: bool):
    def is_open(s: Any) -> bool:
        return (
            not s.identity.customer_id
            and not s.intake.problem_type
            and not s.closing.case_closed
            and (s.intake.problem_guess is not None) == guess
            and not _service_live(s)
        )

    return is_open


QUESTIONS = [
    Question(
        id="problem_confirm",
        owner="intake",
        mixed=BY_KIND,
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
        owner="intake",
        mixed=BY_KIND,
        standing=True,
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
    Question(
        id="problem_service",
        owner="intake",
        mixed=BY_KIND,
        is_open=_service_live,
        expectation=_expectation_for("problem_service"),
        handlers={
            _K.YES: _service_again,
            _K.NO: _service_again,
            _K.VALUE: _service_value,
            _K.QUESTION: _service_question,
            _K.REFUSAL: _service_end,
            _K.FAREWELL: _service_end,
            _K.OTHER_ANSWER: _service_again,
            _K.UNCLEAR: _service_again,
        },
        replaces_perception=False,
        lazy=True,
    ),
]


# --- D-26: the problem said back -------------------------------------------------------------


def say_back(state: Any) -> str | None:
    """The problem taken, said back once with the next words (D-26): „Supratau — neveikia
    internetas."; „abu" names every service; a line check says so. None when it was said."""
    from ...intents import intent_service, problem_said_back, service_word

    s = state.intake
    if s.problem_said_back or not s.problem_type:
        return None
    s.problem_said_back = True
    if s.problem_line_check:
        return phrase("problem.line_check")
    main = intent_service(s.problem_type)
    others = [
        intent_service(x.get("type"))
        for x in s.secondary_problems
        if intent_service(x.get("type")) and intent_service(x.get("type")) != main
    ]
    if main and others:
        words = [service_word(main), *(service_word(o) for o in dict.fromkeys(others))]
        return phrase("problem.said_back_both", services=" ir ".join(words))
    return problem_said_back(s.problem_type)
