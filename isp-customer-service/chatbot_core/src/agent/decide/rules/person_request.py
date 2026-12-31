"""A request for a person or a technician while the call goes on (contract 6.8).

The agent cannot put the caller through. It asks once why, says a colleague can call the next
working day, and the caller chooses: go on together, or register. A second request registers: the
caller is never asked the same thing twice. After the news the wrap-up makes its own offer
(`wrap_handover.py`).

A technician with phone work still left goes back to the Case after the reason: it makes its one
offer to do that work together (`case_rule.technician_asked`).

Open states, their closers and caps (`state.dialog.person`):
- `stage == "why"` — asked by `_open`, once per call; closed by any answer, a goodbye, „it works",
  another address, or a second unclear turn of questions (`person_explain_max`);
- `stage == "choice"` — asked by `_choose`; closed by a choice, a goodbye, „it works", another
  address, or `person_unclear_max` unclear answers: then the fix goes on, nothing is registered;
- another rule's turn over either: asked again once (`person_reask_max`), then dropped;
- `due` — asked before the caller was identified: opened once they are; cleared when opened.
"""

from __future__ import annotations

from typing import Any

from ...contract import limits
from ...contract.locale import phrase
from ...understanding import aside
from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import BY_KIND, Question
from ...understanding.rules import person as reader
from ..plan import Action, Say, TurnPlan

_K = AnswerKind
_OWNER = "person"
_KEYS = ("person_why", "person_choice")


# --- which requests this rule takes ---------------------------------------------------------------


def takes(state: Any, text: str) -> tuple[str, ...]:
    """The requests that leave this turn as asides, read before anything else (`take_asides`).
    Everything not named here stays in the turn for the rules that already read it."""
    s = state
    if s.dialog.person.stage or s.identity.customer_id and _news(state):
        return ()
    if s.closing.case_closed:
        solved = s.closing.closed_reason == "resolved" and not s.ticket.ticket_id
        return (aside.PERSON,) if solved and s.identity.customer_id else ()
    if s.ticket.ticket_id:
        return ()
    if s.ticket.stage and aside.says_when_to_call(text):
        return ()
    if s.ticket.stage or identification_going(state):
        return (aside.PERSON,)
    if _other_question_out(state):
        return ()
    return (aside.PERSON, aside.TECHNICIAN) if _technician_may_ask(state, text) else (aside.PERSON,)


def identification_going(state: Any) -> bool:
    from ...identification import identification_open

    return not state.identity.customer_id or identification_open(state)


def _news(state: Any) -> bool:
    from ...inform import is_news

    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    return bool(is_news(reason) and not state.identity.result_pending)


def _other_question_out(state: Any) -> bool:
    from ..asked import layer_out

    return layer_out(state) is not None


def _technician_may_ask(state: Any, text: str) -> bool:
    """„Užregistruokit meistrą" is asked about only when the answer can change something: no fault
    settled yet, or phone work left and no offer of it made. Otherwise the Case registers."""
    from .case_rule import technician_question_open
    from .head import case_owes_ticket

    if case_owes_ticket(state):
        return False
    if not state.case.fault:
        return True
    return technician_question_open(state) and not aside.says_why(text)


# --- the turn -------------------------------------------------------------------------------------


def _said(state: Any) -> dict[str, Any] | None:
    """This turn's request, until it is acted on."""
    return next(
        (a for a in state.turn.asides if a["kind"] in (aside.PERSON, aside.TECHNICIAN)), None
    )


def plan(state: Any, rt: Any) -> TurnPlan | None:
    """The answer to our question, or a turn that was only the request."""
    person = state.dialog.person
    if person.stage:
        return _answer(state, rt)
    if not opens(state) or state.turn.user_input:
        return None  # with an answer in the turn the Case reads it first (`after_the_case`)
    return _open(state, rt, _said(state))


def opens(state: Any) -> bool:
    """This turn's request opens our question (not only a reaction beside the question out)."""
    return _said(state) is not None and not (
        state.closing.case_closed or state.ticket.stage or identification_going(state)
    )


def after_the_case(state: Any, rt: Any, planned: TurnPlan) -> TurnPlan:
    """The Case read what else was said (or its first turn after the identification came): the
    request is the reply, unless the Case ended the fix — then its conclusion is."""
    from .head import case_owes_ticket
    from .stage import _OUTCOME_MOVES

    s, person = state, state.dialog.person
    said = _said(state)
    if person.stage or (said is None and not person.due):
        return planned
    if identification_going(state) or s.closing.case_closed or s.ticket.stage or s.ticket.ticket_id:
        return planned
    if _news(state):
        person.due = ""
        return planned
    if planned.rule in _OUTCOME_MOVES or case_owes_ticket(state):
        person.due = ""
        return planned
    if planned.action.type != "none" or planned.owner not in (
        "diagnosis",
        "procedure",
        "side_topic",
    ):
        return planned  # a tool runs first; the next pass comes back here
    return _open(state, rt, said or {"kind": person.due, "value": "", "quote": ""})


def _open(state: Any, rt: Any, said: dict[str, Any]) -> TurnPlan:
    person = state.dialog.person
    state.turn.asides_told = True
    state.dialog.end_confirm_pending = False
    state.dialog.end_ticket_offer = False
    person.kind = said["kind"]
    if _said(state) is not None and "again" not in said:
        person.count += 1  # one said before the identification was counted then (`note`)
    person.due = ""
    person.unclear = person.explained = person.reasked = 0
    if said["value"]:
        person.reason = said["value"][:200]
    # Asked here: the analyst's inference of the same wish is not asked again.
    state.case.technician_offer = "answered"
    rt.tracer.emit("decision", intent="person_request", action=person.kind, count=person.count)
    from .case_rule import end_the_conflict

    end_the_conflict(state, rt, "person_request")  # the next „taip" answers this question
    if person.asked and person.count > 1:
        return _register(state, rt)
    if person.kind == aside.TECHNICIAN and state.case.fault:
        from .case_rule import technician_asked, technician_question_open

        if not technician_question_open(state):
            # What else they said settled it („laidas įkištas, registruokit meistrą"): no phone
            # work is left to ask about.
            return technician_asked(state, rt, declined=False) or _register(state, rt)
    if person.reason:
        return _choose(state, rt, "known")
    person.asked = True
    key = "why_technician" if person.kind == aside.TECHNICIAN else "why"
    return _ask(state, rt, "why", f"react.person.{key}")


def _choose(state: Any, rt: Any, how: str) -> TurnPlan:
    """„Tęsiame kartu, ar registruoti?" — after the reason, or with it already said."""
    from .case_rule import technician_asked, technician_question_open

    person = state.dialog.person
    if person.kind == aside.TECHNICIAN and state.case.fault:
        if technician_question_open(state):
            _close(state, rt)
            planned = technician_asked(state, rt, declined=False)
            if planned is not None:
                return planned
        return _register(state, rt)
    person.asked = True
    if person.kind == aside.TECHNICIAN:
        return _ask(state, rt, "choice", "react.person.choice_technician")
    key = {"known": "choice_known", "reason": "choice"}.get(how, "choice_unclear")
    return _ask(state, rt, "choice", f"react.person.{key}")


def _ask(state: Any, rt: Any, stage: str, key: str) -> TurnPlan:
    from ..question import register

    state.dialog.person.stage = stage
    register(state, rt, _OWNER, f"person_{stage}")
    return _words(f"person.{stage}", phrase(key))


def _words(rule: str, text: str) -> TurnPlan:
    return TurnPlan(
        owner="diagnosis", rule=rule, say=Say(kind="phrase", text=text, stage="diagnosis")
    )


def _close(state: Any, rt: Any) -> None:
    from ..question import clear

    state.dialog.person.stage = ""
    for key in _KEYS:
        clear(state, rt, key)


def _register(state: Any, rt: Any) -> TurnPlan:
    from ...execute.ticket import request_ticket
    from .case_rule import technician_asked
    from .ticket import ticket_stage_reply

    person = state.dialog.person
    _close(state, rt)
    if person.kind == aside.TECHNICIAN:
        if state.case.fault:
            planned = technician_asked(state, rt, declined=True)
            if planned is not None:
                return planned
        request_ticket(state, rt, "klientas_praso")
        words = phrase("identification.ticket_intro_asked")
    else:
        request_ticket(state, rt, "zmogaus_prasymas")
        words = phrase("react.person.registering")
    if state.ticket.context is not None:
        state.ticket.context.intro_done = True  # said here, for this reason
    return TurnPlan(
        owner="ticket",
        rule="person.register",
        say=Say(kind="phrase", text=f"{words} {ticket_stage_reply(state, rt)}", stage="ticket"),
    )


# --- before the identification ends ---------------------------------------------------------------


def words_beside(state: Any) -> str | None:
    """The reaction said before the question that is out: while the caller is being identified, or
    the registration already runs."""
    said = _said(state)
    if said is None:
        return None
    if state.ticket.stage:
        return phrase("react.person.registering_now")
    if state.identity.customer_id:
        return phrase("react.person.cannot") if identification_going(state) else None
    return phrase("react.person.need_address")


def note(state: Any) -> None:
    """Asked before the caller is identified: kept until they are."""
    said = _said(state)
    if said is None or "again" in said or not identification_going(state):
        return
    person = state.dialog.person
    said["again"] = bool(person.due)
    person.count += 1
    person.due = said["kind"]
    person.reason = person.reason or said["value"][:200]


def not_found_again(state: Any, rt: Any) -> TurnPlan | None:
    """The same request again before we know who calls, and nothing else said: the call ends with
    a note for a colleague, no ticket (D-14)."""
    from ...execute.ticket import caller_id

    said = _said(state)
    if said is None or not said.get("again") or state.identity.customer_id:
        return None
    hidden = not (caller_id(state) or state.ticket.noted.phone)
    if not hidden:
        state.closing.unidentified_reason = "callback_requested"
        state.identify.gave_up = True
    state.identify.asked = {}
    state.turn.asides_told = True
    rt.tracer.emit("decision", intent="person_request", action="noted_unidentified")
    key = "react.person.not_found_hidden" if hidden else "react.person.not_found"
    return TurnPlan(
        owner="identification",
        rule="person.not_found",
        action=Action(type="close", name="declined", args={"complete": True}),
        say=Say(kind="phrase", key=key, stage="intake"),
    )


def after_solved(state: Any, rt: Any) -> TurnPlan | None:
    """„Sujunkit su žmogumi" at the goodbye of a solved call: registered, not waved off."""
    from ...closing import reopen_call

    said = _said(state)
    if said is None or not state.closing.case_closed:
        return None
    reopen_call(state, rt, "person_request")
    person = state.dialog.person
    person.kind, person.count = said["kind"], person.count + 1
    person.reason = said["value"][:200] or person.reason
    state.turn.asides_told = True
    return _register(state, rt)


# --- the answers ----------------------------------------------------------------------------------


def _answer(state: Any, rt: Any) -> TurnPlan | None:
    from ..asked import layer_out
    from ..dispatch import dispatch, may_read, read_free

    person = state.dialog.person
    question = f"person_{person.stage}"
    if not may_read(state, question) or layer_out(state) is None:
        if _other_question_out(state) and state.dialog.asked.owner != _OWNER:
            return None  # its answer is that question's
        # Another rule took the turn after ours was asked: asked once more, then let go.
        if person.reasked >= limits.get("person_reask_max"):
            _close(state, rt)
            return None
        person.reasked += 1
        return _again(state, rt)
    if not state.turn.user_input:
        return None
    return dispatch(question, read_free(state, rt, question, state.turn.user_input), state, rt)


def _again(state: Any, rt: Any) -> TurnPlan:
    person = state.dialog.person
    technician = person.kind == aside.TECHNICIAN
    if person.stage == "why":
        key = "why_technician" if technician else "why"
    else:
        key = "choice_technician" if technician else "choice_unclear"
    return _ask(state, rt, person.stage, f"react.person.{key}")


def _on_value(state: Any, rt: Any, reading: Reading) -> TurnPlan | None:
    person = state.dialog.person
    if reading.value == reader.REGISTER:
        return _register(state, rt)
    if reading.value == reader.CONTINUE:
        return _go_on(state, rt, hand_over=reading.has("did"))
    person.reason = reading.quote[:200]
    return _choose(state, rt, "reason")


def _go_on(state: Any, rt: Any, *, hand_over: bool = False) -> None:
    """Back to the fix: the Case plans the turn. `hand_over`: it also reads what was said."""
    _close(state, rt)
    rt.tracer.emit("decision", intent="person_request", action="go_on")
    if hand_over:
        _to_the_case(state, rt)
    else:
        # Our question came between: the step is said again.
        state.case.step_said, state.case.delivered = -1, None
    return None


def _to_the_case(state: Any, rt: Any) -> None:
    from ...perceive.evidence import adopt_overheard

    state.turn.case_owns = True
    adopt_overheard(state, rt)


def _on_other(state: Any, rt: Any, reading: Reading) -> TurnPlan | None:
    if reading.has("works") or reading.has("other_address"):
        return _go_on(state, rt, hand_over=reading.has("works"))
    return _on_unclear(state, rt, reading)


def _on_unclear(state: Any, rt: Any, reading: Reading) -> TurnPlan | None:
    """Never a yes to registering: the choice is asked once more, then the fix goes on."""
    person = state.dialog.person
    if person.stage == "why":
        return _choose(state, rt, "unclear")  # asked why once, never again
    if person.unclear >= limits.get("person_unclear_max"):
        return _go_on(state, rt)
    person.unclear += 1
    return _again(state, rt)


def _on_question(state: Any, rt: Any, reading: Reading) -> TurnPlan | None:
    from ..asked import keep_asking

    person = state.dialog.person
    if person.explained >= limits.get("person_explain_max"):
        return _on_unclear(state, rt, reading)
    person.explained += 1
    if reading.has("asks_when") and person.kind == aside.PERSON:
        person.asked = True
        return _ask(state, rt, "choice", "react.person.choice_known")
    keep_asking(state)
    return TurnPlan(
        owner="diagnosis",
        rule="dialog.question_passthrough",
        say=Say(kind="directive", stage="diagnosis"),
    )


def _on_farewell(state: Any, rt: Any, reading: Reading) -> None:
    """The goodbye has its own rule (`dialog.farewell_mid_process`)."""
    _close(state, rt)
    return None


def _expectation(question_id: str) -> Any:
    def build(state: Any, rt: Any) -> Expectation:
        from .head import free_turn_context

        return Expectation(
            question_id=question_id,
            expects="open",
            anchor=state.dialog.last_question or "",
            refusals=reader.REFUSALS,
            use_llm=False,
            irreversible=[_K.VALUE, _K.FAREWELL],
            context=free_turn_context(state, rt),
        )

    return build


def _question(stage: str) -> Question:
    return Question(
        id=f"person_{stage}",
        owner=_OWNER,
        mixed=BY_KIND,
        is_open=lambda s: s.dialog.person.stage == stage and not s.closing.case_closed,
        expectation=_expectation(f"person_{stage}"),
        handlers={
            _K.YES: _on_unclear,
            _K.NO: _on_unclear,
            _K.VALUE: _on_value,
            _K.QUESTION: _on_question,
            _K.REFUSAL: _on_unclear,
            _K.FAREWELL: _on_farewell,
            _K.OTHER_ANSWER: _on_other,
            _K.UNCLEAR: _on_unclear,
        },
        replaces_perception=False,
        lazy=True,
    )


QUESTIONS = [_question("why"), _question("choice")]
