"""Ticket rules — the contact dialogue before a registration (§5 row 3).

The caller's answer to the number / hours question is taken first (capture, one retry
each, the cancel-confirm, the callback wish); then the dialogue asks its next
question, registers once both contacts are known, or ends on a confirmed refusal.

The answer arrives as a `Reading` (D-29) and each question's handlers below act on it — this
module reads no caller text.
"""

from __future__ import annotations

from typing import Any

from ...closing import close_call
from ...contract import limits
from ...contract.locale import phrase_or
from ...execute.ticket import NO_NUMBER, caller_id
from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import BY_KIND, Question
from ...understanding.rules.ticket import clear_hours, said_hours, same_phone
from ..plan import Action, Say, TurnPlan
from . import contact_note

STAGE = "ticket"


def caller_owed(state: Any) -> bool:
    """A ticket started right at identification (a request, a no-path fault) still owes
    the caller-name question, its read-back and whose the contract is included: they come before
    the contact dialogue."""
    s = state
    if not s.identity.customer_id:
        return False
    if (
        s.identity.name_confirm_open or s.identity.holder_clarify_open
    ) and not s.closing.case_closed:
        return True
    return bool(s.identity.result_pending and not s.identity.caller_name)


def plan(state: Any, rt: Any) -> TurnPlan | None:
    if state.identity.name_exact_turn is not None and state.turn.user_input:
        # The turn after the holder's exact name may object to it („Ne, mano vardas Jonas"),
        # though the contact question is out: the name is read back first (`caller_owed`).
        from .name_confirm import objected

        objected(state, rt, state.turn.user_input)
    if not contacts_turn(state) or not state.turn.user_input:
        return None
    from ..asked import foreign_open

    if foreign_open(state, "ticket"):
        # Another phase asked (the caller's name): the answer is its own, the contact dialogue
        # waits for a turn no other question owns (D-31, #122).
        rt.tracer.emit("decision", intent="ticket_dialogue", action="wait_for_owner")
        return None
    from ..dispatch import dispatch, read_turn, reading_for

    state.turn.ticket_offscript_question = False
    question = open_question_id(state)
    if question in ("ticket_phone", "ticket_hours") and not _asked(state):
        # The dialogue opened on this very turn: the utterance answered something else, so it
        # is neither read (no model call) nor acted on — the asker sends the question out.
        return route_after_capture(state, rt)
    if state.turn.reading is None:  # perceive did not read this turn
        read_turn(state, rt, state.turn.user_input)
    ctx = _ctx(state)
    # A question is answered once: the asker sends it out again when it is still needed.
    ctx.cancel_confirm_out = False
    ctx.phone_confirm_out = False
    if question == "phone_readback":
        ctx.phone_confirm_after_question = False
    reading = reading_for(state, question)
    if question in ("ticket_phone", "phone_readback"):
        contact_note.note_hours(state, rt, clear_hours(state.turn.user_input))
    # A finding the fix can act on („Aš dabar patikrinau, Wi-Fi išjungtas") reopens it whatever
    # else the answer was — back to the fix, not „nesupratau numerio".
    if reading is not None and not _reopened(state, rt, reading):
        dispatch(question, reading, state, rt)
    return route_after_capture(state, rt)


def route_after_capture(state: Any, rt: Any) -> TurnPlan | None:
    """The turn after the answer was taken: the Case again, the callback goodbye, the next
    contact question, the registration, the cancelled close, or back to solving."""
    s = state
    if s.ticket.stage is None and s.case.facts.pop("_reopened", None):
        return None  # the Case takes the turn again: the step the finding opens
    # A first-person "I will call back" closed the dialogue — the warm goodbye.
    if s.closing.callback_goodbye_due:
        s.closing.callback_goodbye_due = False
        return _scripted("ticket.callback_close", key="identification.callback_goodbye")
    if s.ticket.stage in ("phone", "hours"):
        rule, words = ticket_question_turn(state, rt)
        if words is None:
            return TurnPlan(owner="ticket", rule=rule, say=Say(kind="directive", stage=STAGE))
        return _scripted(rule, text=words)
    if s.ticket.stage == "done":
        return TurnPlan(
            owner="ticket",
            rule="ticket.register",
            action=Action(type="register_ticket"),
            say=Say(kind="phrase", stage=STAGE),
        )
    if s.ticket.stage == "cancelled":
        from ...contract.locale import phrase

        s.ticket.stage = None
        s.ticket.context = None
        return _scripted(
            "ticket.cancelled",
            text=phrase("ticket.declined") + phrase("identification.goodbye"),
            action=Action(type="close", name="declined", args={"complete": True}),
        )
    # The caller refused the registration but wants to keep solving — the narrator
    # says so and re-anchors the last instruction.
    return TurnPlan(
        owner="ticket", rule="ticket.back_to_solving", say=Say(kind="directive", stage=STAGE)
    )


def _scripted(
    rule: str, key: str | None = None, text: str | None = None, action: Any = None
) -> TurnPlan:
    return TurnPlan(
        owner="ticket",
        rule=rule,
        action=action or Action(type="none"),
        say=Say(kind="phrase", key=key, text=text, stage=STAGE),
    )


def _take_phone(state: Any, rt: Any, ctx: Any, number: str) -> None:
    """A number the caller said. The caller ID is taken as it is; any other number is read
    back („Užrašiau … — ar teisingai?") and lands on the ticket only on a yes."""
    own = caller_id(state)
    state.ticket.context = ctx
    ctx.phone_confirm_unclear = False
    if own and same_phone(number, own):
        ctx.phone_pending = None
        state.ticket.contact_phone = own
        _after_phone(state)
        rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_captured")
        return
    ctx.phone_pending = number
    ctx.phone_offer = False
    ctx.ask_phone_confirm = True
    rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_confirm")


def _after_phone(state: Any) -> None:
    """The number is known: when to call is asked next — unless it was said already — or, a
    review, it is registered."""
    from ...ticket_types import asks_hours

    hours = state.ticket.noted.hours
    if hours:  # a review does not ask for them, but keeps what was said
        state.ticket.contact_hours = hours
    state.ticket.stage = "hours" if asks_hours(state) and not hours else "done"


def _refuse_registration(state: Any, rt: Any, ctx: Any, *, by_model: bool = False) -> None:
    """„Neregistruokit": one confirm round before the one-way door, then cancelled.

    A refusal read by the reader (LLM) only asks; the door opens on the caller's own words."""
    if ctx.cancel_confirm_asked and not by_model:
        state.ticket.stage = "cancelled"
        from ...decide.question import clear_owner as _q_clear_owner

        _q_clear_owner(state, rt, "ticket")
        rt.tracer.emit("decision", intent="ticket_dialogue", action="cancelled")
        return
    if by_model and ctx.cancel_confirm_rounds >= limits.get("ticket_cancel_rounds_max"):
        # Only the model keeps hearing a refusal: no new round, the registration goes on.
        rt.tracer.emit("decision", intent="ticket_dialogue", action="cancel_confirm_spent")
        return
    ctx.cancel_confirm_rounds += 1
    ctx.cancel_confirm_asked = True
    ctx.ask_cancel_confirm = True
    ctx.cancel_confirm_reasked = False  # a new round: its unclear answer may be asked once more
    rt.tracer.emit("decision", intent="ticket_dialogue", action="cancel_confirm")


def _take_pending(state: Any, rt: Any, ctx: Any, action: str) -> None:
    state.ticket.contact_phone = ctx.phone_pending
    ctx.phone_pending = None
    ctx.phone_confirm_unclear = False
    rt.tracer.emit("decision", intent="ticket_dialogue", action=action)


# --- the questions (D-29): what each answer kind does ------------------------------------------


def contacts_turn(state: Any) -> bool:
    """The contact dialogue owns this turn: a contact stage, the call open, the name not owed."""
    s = state
    return s.ticket.stage in ("phone", "hours") and not s.closing.case_closed and not caller_owed(s)


def open_question_id(state: Any) -> str:
    """Which contact question the caller is answering now."""
    ctx = state.ticket.context
    if ctx is not None and ctx.cancel_confirm_out:
        return "ticket_cancel_confirm"
    if _readback_out(state):
        return "phone_readback"
    return "ticket_phone" if state.ticket.stage == "phone" else "ticket_hours"


def _readback_out(state: Any) -> bool:
    ctx = state.ticket.context
    return bool(
        ctx is not None
        and ctx.phone_confirm_out
        and ctx.phone_pending
        and state.ticket.stage == "phone"
    )


def _ctx(state: Any) -> Any:
    from ...graph_v2.state import TicketContext

    if state.ticket.context is None:
        state.ticket.context = TicketContext()
    return state.ticket.context


def _asked(state: Any) -> bool:
    """An answer counts only after its question was ASKED: the dialogue can begin mid-turn,
    and the trigger phrase („Neturi kompiutera") was once swallowed as the number."""
    return bool(getattr(_ctx(state), f"{state.ticket.stage}_asked", False))


def _reopened(state: Any, rt: Any, reading: Reading) -> bool:
    from .case_rule import reopen_on_facts

    if reading.side_facts and reopen_on_facts(state, rt, reading.facts()):
        abort_ticket_to_solving(state, rt)
        return True
    return False


def _technician_chosen(state: Any) -> bool:
    """The caller chose the technician themself while a fix was under way (#79): their own
    change of mind takes them back to it."""
    s = state
    return bool(
        s.ticket.reason == "klientas_praso"
        and s.case.fault
        and s.case.in_progress
        and not s.ticket.ticket_id
    )


def _expectation(state: Any, question: str, **kw: Any) -> Expectation:
    from .case_rule import finding_listen

    context = {
        "caller_id": bool(caller_id(state)),
        "technician_choice": _technician_chosen(state),
        **kw.pop("context", {}),
    }
    return Expectation(
        question_id=question,
        anchor=kw.pop("anchor", None) or state.dialog.last_question or "",
        refusals=["no_ticket", "keep_solving", "call_back"],
        context=context,
        listen=finding_listen(state),
        **kw,
    )


def _last_reply(state: Any) -> str:
    return next(
        (m.get("content") or "" for m in reversed(state.messages) if m.get("role") == "assistant"),
        "",
    )


def _phone_expectation(state: Any, rt: Any) -> Expectation:
    return _expectation(
        state,
        "ticket_phone",
        expects="yes_no_or_value",
        value_type="phone",
        irreversible=[AnswerKind.FAREWELL],
    )


def _hours_expectation(state: Any, rt: Any) -> Expectation:
    return _expectation(
        state,
        "ticket_hours",
        expects="value",
        value_type="hours",
        irreversible=[AnswerKind.FAREWELL],
    )


def _readback_expectation(state: Any, rt: Any) -> Expectation:
    ctx = _ctx(state)
    return _expectation(
        state,
        "phone_readback",
        expects="yes_no_or_value",
        value_type="phone",
        irreversible=[AnswerKind.FAREWELL],
        anchor=_last_reply(state),
        context={"pending": ctx.phone_pending, "after_question": ctx.phone_confirm_after_question},
    )


def _cancel_expectation(state: Any, rt: Any) -> Expectation:
    return _expectation(
        state,
        "ticket_cancel_confirm",
        expects="choice",
        choices=["register", "cancel"],
        irreversible=[AnswerKind.NO, AnswerKind.REFUSAL],
    )


# The shared reactions.


def _offscript(state: Any, rt: Any, reading: Reading) -> None:
    """A question instead of the answer: the narrator answers it, the question stays. The sum owed
    or the last payment asked during a debt registration is the engine's to say (K11)."""
    state.turn.ticket_offscript_question = True
    rt.tracer.emit("decision", intent="ticket_dialogue", action="question")
    if reading.has("asks_amount") or reading.has("asks_last_payment"):
        from ...faults import verdict_flag
        from .requests import debt_figures

        reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
        if verdict_flag(reason, "inform") == "debt":
            state.turn.ticket_debt_figures = debt_figures(state, rt, reading) or None


def _callback_close(state: Any, rt: Any) -> None:
    """„Aš paskambinsiu vėliau" (first person): no registration now — the callback goodbye."""
    from ...decide.question import clear_owner as _q_clear_owner

    state.ticket.stage = None
    state.ticket.context = None
    _q_clear_owner(state, rt, "ticket")
    close_call(state, rt, "callback")
    state.closing.callback_goodbye_due = True
    rt.tracer.emit("decision", intent="ticket_dialogue", action="callback_close")


def _refusal(state: Any, rt: Any, reading: Reading) -> None:
    """The caller refuses: back to the fix with solving content, the callback goodbye, or one
    confirm round before the one-way door (a model's refusal only ever asks)."""
    if reading.value == "keep_solving":
        technician = _technician_chosen(state)
        abort_ticket_to_solving(state, rt)
        if technician:
            state.case.summarised = False
            for mark in ("_escalate_why", "_result_how", "_result_said"):
                state.case.facts.pop(mark, None)
        return
    if reading.value == "call_back":
        _callback_close(state, rt)
        return
    _refuse_registration(state, rt, _ctx(state), by_model=reading.source == "llm")


def _farewell(state: Any, rt: Any, reading: Reading) -> None:
    """The caller is done talking: register with what we have."""
    state.ticket.stage = "done"


def _captured(state: Any, rt: Any, phone: str) -> None:
    state.ticket.contact_phone = phone
    _after_phone(state)
    rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_captured")


# ticket_phone — „Ar tiks numeris, iš kurio skambinate?"


def _phone_yes(state: Any, rt: Any, reading: Reading) -> None:
    if not _asked(state):
        return
    own = caller_id(state)
    if own:
        _captured(state, rt, own)
        return
    _phone_unclear(state, rt, reading)


def _phone_value(state: Any, rt: Any, reading: Reading) -> None:
    if _asked(state) and reading.value:
        _take_phone(state, rt, _ctx(state), reading.value)


def _phone_unclear(state: Any, rt: Any, reading: Reading) -> None:
    """Not a number, not a yes: the agent says what it needs and asks again ONCE; then it says
    the number it will call and asks whether it fits, once; then the caller ID. A hidden number:
    „no number" after the asks run out (#80). „Kitu numeriu" and an answer of hours only are
    understood: each is said so once and spends no ask."""
    if not _asked(state):
        return
    ctx = _ctx(state)
    own = caller_id(state)
    if reading.has("other_number") and not ctx.other_phone_asked:
        ctx.ask_other_phone = True
    elif reading.has("hours") and not ctx.hours_noted_told:
        ctx.hours_noted_told = True
        ctx.ask_retry = "phone_hours"
        rt.tracer.emit("decision", intent="ticket_dialogue", action="hours_before_phone")
    elif own and ctx.phone_retry and not ctx.phone_offered:
        ctx.phone_pending, ctx.phone_offer, ctx.ask_phone_confirm = own, True, True
        ctx.phone_confirm_unclear = False
        rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_offer")
    elif own and ctx.phone_retry:
        _captured(state, rt, own)
    elif not own and ctx.phone_retries >= limits.get("hidden_number_asks_max"):
        _captured(state, rt, NO_NUMBER)
    else:
        ctx.phone_retry = True
        ctx.phone_retries += 1
        ctx.ask_retry = "phone"
        rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_retry")


# ticket_hours — „Kada patogiausia jums paskambinti?"


def _hours_value(state: Any, rt: Any, reading: Reading) -> None:
    if not _asked(state) or not reading.value:
        return
    state.ticket.contact_hours = reading.value[:80]
    state.ticket.stage = "done"
    rt.tracer.emit("decision", intent="ticket_dialogue", action="hours_captured")


def _hours_question(state: Any, rt: Any, reading: Reading) -> None:
    """„Kada skambinsit?" is our own question turned back: explained, up to
    `ticket_hours_explain_max` times, then read as unclear. Any other question is the narrator's."""
    ctx = _ctx(state)
    if not reading.has("asks_call_time"):
        _offscript(state, rt, reading)
    elif ctx.hours_explained < limits.get("ticket_hours_explain_max"):
        ctx.hours_explained += 1
        ctx.ask_retry = "hours_explain"
        rt.tracer.emit("decision", intent="ticket_dialogue", action="hours_explain")
    else:
        _hours_unclear(state, rt, reading)


def _hours_unclear(state: Any, rt: Any, reading: Reading) -> None:
    """One retry; the second unclear answer goes on the ticket in the caller's own words (the
    announce says „jūsų nurodytu laiku"), a bare yes or no as „bet kada"."""
    if not _asked(state):
        return
    ctx = _ctx(state)
    if not ctx.hours_retry:
        ctx.hours_retry = True
        ctx.ask_retry = "hours"
        rt.tracer.emit("decision", intent="ticket_dialogue", action="hours_retry")
        return
    said = "" if reading.kind in (_K.YES, _K.NO) else said_hours(reading.utterance or reading.quote)
    state.ticket.contact_hours = said or "bet kada"
    ctx.hours_as_said = bool(said)
    state.ticket.stage = "done"
    rt.tracer.emit(
        "decision", intent="ticket_dialogue", action="hours_captured", as_said=bool(said)
    )


# phone_readback — „Užrašiau {numeris} — ar teisingai?" (before the registration)


def _readback_yes(state: Any, rt: Any, reading: Reading) -> None:
    _take_pending(state, rt, _ctx(state), "phone_confirmed")
    _after_phone(state)


def _readback_value(state: Any, rt: Any, reading: Reading) -> None:
    ctx = _ctx(state)
    if same_phone(reading.value, ctx.phone_pending):
        _readback_yes(state, rt, reading)
        return
    _take_phone(state, rt, ctx, reading.value or "")


def _readback_reask(state: Any, rt: Any, reading: Reading | None = None) -> None:
    ctx = _ctx(state)
    ctx.phone_pending = None
    ctx.phone_confirm_unclear = False
    ctx.ask_phone_reask = True
    rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_reask")


def _readback_question(state: Any, rt: Any, reading: Reading) -> None:
    ctx = _ctx(state)
    ctx.phone_confirm_out = True  # the next answer is still read against the read-back
    ctx.phone_confirm_after_question = True
    _offscript(state, rt, reading)


def _readback_farewell(state: Any, rt: Any, reading: Reading) -> None:
    """The number they dictated beats the caller ID or none."""
    _take_pending(state, rt, _ctx(state), "phone_taken_on_farewell")
    state.ticket.stage = "done"


def _readback_unclear(state: Any, rt: Any, reading: Reading) -> None:
    """The read-back again: without counting when our last reply did not repeat the number
    (the caller's yes answered something else), once when the answer was unclear; then the
    number is asked for again."""
    ctx = _ctx(state)
    if "readback_not_repeated" in reading.notes or not ctx.phone_confirm_unclear:
        if "readback_not_repeated" not in reading.notes:
            ctx.phone_confirm_unclear = True
        ctx.ask_phone_confirm = True
        rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_confirm_repeat")
        return
    if ctx.phone_offer:
        _readback_yes(state, rt, reading)  # their own number, said to them twice
        return
    _readback_reask(state, rt, reading)


# ticket_cancel_confirm — „Registruoti, ar tikrai nereikia?"


def _cancelled(state: Any, rt: Any, reading: Reading) -> None:
    from ...decide.question import clear_owner as _q_clear_owner

    state.ticket.stage = "cancelled"
    _q_clear_owner(state, rt, "ticket")
    rt.tracer.emit("decision", intent="ticket_dialogue", action="cancelled")


def _cancel_refusal(state: Any, rt: Any, reading: Reading) -> None:
    if reading.value == "keep_solving":
        abort_ticket_to_solving(state, rt)
        return
    _cancelled(state, rt, reading)


def _cancel_value(state: Any, rt: Any, reading: Reading) -> None:
    if reading.value == "cancel":
        _cancelled(state, rt, reading)
        return
    _resume(state, rt, reading)


def _cancel_unclear(state: Any, rt: Any, reading: Reading) -> None:
    """The model alone heard a no or a cancel („llm_no", „llm_refusal", „llm_cancel"): the
    question is asked once more — the door opens only on the caller's own words. Anything else
    unclear resumes the registration."""
    ctx = _ctx(state)
    model_said = {"llm_no", "llm_refusal", "llm_cancel"} & set(reading.notes)
    if model_said and not ctx.cancel_confirm_reasked:
        ctx.cancel_confirm_reasked = True
        ctx.ask_cancel_confirm = True
        rt.tracer.emit("decision", intent="ticket_dialogue", action="cancel_confirm_repeat")
        return
    _resume(state, rt, reading)


def _resume(state: Any, rt: Any, reading: Reading) -> None:
    """Anything but a refusal resumes the registration — the stage re-asks (a number the caller
    dictated is read back again rather than forgotten)."""
    ctx = _ctx(state)
    ctx.ask_phone_confirm = bool(state.ticket.stage == "phone" and ctx.phone_pending)
    rt.tracer.emit("decision", intent="ticket_dialogue", action="cancel_confirm_resumed")


_K = AnswerKind

QUESTIONS = [
    Question(
        id="ticket_cancel_confirm",
        owner="ticket",
        mixed=BY_KIND,
        is_open=lambda s: contacts_turn(s) and open_question_id(s) == "ticket_cancel_confirm",
        expectation=_cancel_expectation,
        handlers={
            _K.YES: _resume,
            _K.NO: _cancelled,
            _K.VALUE: _cancel_value,
            _K.QUESTION: _resume,
            _K.REFUSAL: _cancel_refusal,
            _K.FAREWELL: _resume,
            _K.OTHER_ANSWER: _resume,
            _K.UNCLEAR: _cancel_unclear,
        },
    ),
    Question(
        id="phone_readback",
        owner="ticket",
        mixed=BY_KIND,
        is_open=lambda s: contacts_turn(s) and open_question_id(s) == "phone_readback",
        expectation=_readback_expectation,
        handlers={
            _K.YES: _readback_yes,
            _K.NO: _readback_reask,
            _K.VALUE: _readback_value,
            _K.QUESTION: _readback_question,
            _K.REFUSAL: _refusal,
            _K.FAREWELL: _readback_farewell,
            _K.OTHER_ANSWER: _readback_unclear,
            _K.UNCLEAR: _readback_unclear,
        },
    ),
    Question(
        id="ticket_phone",
        owner="ticket",
        mixed=BY_KIND,
        is_open=lambda s: contacts_turn(s) and open_question_id(s) == "ticket_phone",
        expectation=_phone_expectation,
        handlers={
            _K.YES: _phone_yes,
            _K.NO: _phone_unclear,
            _K.VALUE: _phone_value,
            _K.QUESTION: _offscript,
            _K.REFUSAL: _refusal,
            _K.FAREWELL: _farewell,
            _K.OTHER_ANSWER: _phone_unclear,
            _K.UNCLEAR: _phone_unclear,
        },
    ),
    Question(
        id="ticket_hours",
        owner="ticket",
        mixed=BY_KIND,
        is_open=lambda s: contacts_turn(s) and open_question_id(s) == "ticket_hours",
        expectation=_hours_expectation,
        handlers={
            _K.YES: _hours_unclear,
            _K.NO: _hours_unclear,
            _K.VALUE: _hours_value,
            _K.QUESTION: _hours_question,
            _K.REFUSAL: _refusal,
            _K.FAREWELL: _farewell,
            _K.OTHER_ANSWER: _hours_unclear,
            _K.UNCLEAR: _hours_unclear,
        },
    ),
]


def ticket_need(state: Any, rt: Any) -> str:
    """Human wording of WHY the ticket is needed ("reikalingas naujas
    maršrutizatorius"), for the intro announce and the ticket itself — never
    the raw verdict key."""
    from ...contract.locale import phrase
    from ...evidence import fault_need

    s = state
    if s.ticket.request_type:
        return phrase("ticket.need_request")
    # Wave 3: the fault is the Case's, and its reason is the card's (`escalate.need`). A
    # damaged cable used to announce itself as "gedimo tipas neaiškus" because this read the
    # walker's verdict, which no longer exists.
    cause = s.case.fault or (s.diagnosis.verdicts.get("network") or {}).get("reason") or ""
    from ...contract import cards as _cards
    from ...contract.locale import maybe_phrase as _maybe

    card = _cards.card(cause)
    if card is not None and card.escalate and card.escalate.need and _fix_was_tried(s, cause):
        card_need = _maybe(card.escalate.need)
        if card_need:
            return card_need
    if card is not None and not _fix_was_tried(s, cause):
        # P-E, again (live 2026-09-23): "routeris perkrautas, bet ryšys neatsistatė" went out
        # on a call where nobody was ever asked to reboot anything. A card's `escalate.need`
        # describes the state AFTER its fix ran; until it has, the honest wording is what we
        # SUSPECT and that we could not check it together.
        gloss = phrase_or(f"verdict.{cause}.gloss", None)
        prefix = phrase("ticket.need_suspected", gloss=gloss) if gloss else ""
        return prefix + phrase("ticket.need_not_checked")
    # The unclear fault names no cause to the caller (no telemetry jargon).
    if cause == "unclear_fault":
        return phrase("ticket.need_unclear")
    need = fault_need(cause) or phrase_or(
        f"verdict.{cause}.ticket_need", None
    )  # file first, code fallback
    if need:
        return need
    # No verdict at all — an in-scope fault the agent's knowledge cannot
    # resolve. HONEST ticket type (Andrius 2026-09-02): "neaiškus gedimas" —
    # feeds the analysis/improvement loop instead of an improvised cause.
    if not cause:
        return phrase("ticket.need_unclear")
    return phrase_or(f"verdict.{cause}.gloss", cause)


def _fix_was_tried(s: Any, cause: str) -> bool:
    """May the card's own `escalate.need` wording be used?

    Yes when its fix actually ran (`spent`, or a step was retried), and yes when the card has
    no phone fix at all — then its wording describes the situation, not an action ("routerį
    reikia sukonfigūruoti — telefonu to nepadarysime"). No when there IS something to try and
    nobody tried it: that wording would claim a reboot that never happened (live 2026-09-23).
    """
    if cause and cause in (s.case.spent or []):
        return True
    if bool(s.case.attempts) or bool(s.resolution.bridge_bound):
        return True
    if _work_done(s):
        # The Case walked real work this call — a reboot, a bridge, a bind, a written
        # procedure. Live 2026-09-30: the computer was plugged in and BOUND, the caller said
        # the internet was back, and the ticket still said „įtariama, kad linijoje nematoma
        # jokio įrenginio" — the wording for a call where nothing had been tried.
        return True
    return not _has_phone_fix(cause)


def _work_done(s: Any) -> bool:
    """Did the Case actually DO something this call (not just ask)?"""
    from ...contract import cards as _cards

    for name in s.case.did or []:
        spec = _cards.module(name)
        if spec is not None and spec.kind in ("instruct", "action"):
            return True
    return False


def _has_phone_fix(cause: str) -> bool:
    """Does this card ask the caller to DO anything, or is a technician its only answer?"""
    from ...contract import cards as _cards

    card = _cards.card(cause) if cause else None
    if card is None:
        return False
    for solution in card.solution:
        for call in solution.steps:
            spec = _cards.module(call.module)
            if spec is not None and spec.kind != "escalate":
                return True
    return False


def abort_ticket_to_solving(state: Any, rt: Any) -> None:
    """Drop the ticket dialogue WITHOUT closing the call and hand the turn
    back to solving — the narrator says so and re-anchors the last
    instruction (directive consumed in the facts block)."""
    contact_note.keep_pending(state)
    state.ticket.stage = None
    state.ticket.context = None
    state.ticket.contacts_from = None
    if not state.ticket.request_type:
        state.ticket.reason = None  # the fix goes on: a later registration has its own reason
    state.ticket.resume_fix_note = True
    state.dialog.resync_note = True  # C: re-anchor from the ledger, no improvising
    from ...decide.question import clear_owner as _q_clear_owner

    _q_clear_owner(state, rt, "ticket")
    rt.tracer.emit("decision", intent="ticket_dialogue", action="cancel_to_solving")


def ticket_stage_reply(state: Any, rt: Any) -> str:
    """The scripted reply for the CURRENT dialogue stage. The first phone ask
    carries the intro (phone solving is over -> registering, and WHY), so the
    caller hears the transition before the contact questions. Marks the stage
    question as ASKED — only then does the capture accept an answer — and
    speaks the retry phrasing after an unclear answer."""
    from ...contract.locale import phrase
    from ...decide.question import register as _q_register
    from ...graph_v2.state import TicketContext
    from ...ticket_types import is_review

    ctx = state.ticket.context or TicketContext()
    if ctx.ask_cancel_confirm:
        ctx.ask_cancel_confirm = False
        ctx.cancel_confirm_out = True
        ctx.last_kind = "cancel_confirm"
        _q_register(state, rt, "ticket", "ticket_cancel")
        if state.ticket.request_type:
            return phrase("identification.ticket_cancel_confirm_request")
        if is_review(state):
            return phrase("identification.ticket_cancel_confirm_review")
        return phrase("identification.ticket_cancel_confirm")
    if ctx.ask_phone_confirm:
        from ...execute.ticket import fmt_phone

        ctx.ask_phone_confirm = False
        ctx.phone_confirm_out = ctx.phone_asked = True
        ctx.last_kind = "phone_confirm"
        ctx.phone_offered = ctx.phone_offered or ctx.phone_offer
        _q_register(state, rt, "ticket", "ticket_phone_confirm")
        key = "ticket_phone_offer" if ctx.phone_offer else "ticket_phone_confirm"
        words = phrase(f"identification.{key}", phone=fmt_phone(ctx.phone_pending))
        return " ".join([*_intro(state, rt, ctx), words])
    if ctx.ask_other_phone:
        ctx.ask_other_phone = False
        ctx.other_phone_asked = ctx.phone_asked = True
        ctx.last_kind = "phone_other"
        _q_register(state, rt, "ticket", "ticket_phone")
        return " ".join([*_intro(state, rt, ctx), phrase("identification.ticket_phone_other")])
    if ctx.ask_phone_reask:
        ctx.ask_phone_reask = False
        ctx.last_kind = "phone_reask"
        _q_register(state, rt, "ticket", "ticket_phone")
        return phrase("identification.ticket_phone_reask")
    retry, ctx.ask_retry = ctx.ask_retry, None
    if retry == "phone":
        ctx.last_kind = "retry_phone"
        _q_register(state, rt, "ticket", "ticket_phone")
        if not caller_id(state):
            return phrase("identification.ticket_phone_hidden_retry")
        return phrase("identification.ticket_phone_retry")
    if retry == "phone_hours":
        ctx.last_kind = "phone_hours"
        _q_register(state, rt, "ticket", "ticket_phone")
        hidden = "" if caller_id(state) else "_hidden"
        return phrase(f"identification.ticket_phone_hours_noted{hidden}")
    if retry == "hours_explain":
        ctx.hours_asked = True
        ctx.last_kind = "hours_explain"
        _q_register(state, rt, "ticket", "ticket_hours")
        return phrase("identification.ticket_hours_explain")
    if retry == "hours":
        ctx.last_kind = "retry_hours"
        _q_register(state, rt, "ticket", "ticket_hours")
        return phrase("identification.ticket_hours_retry")
    if state.ticket.stage == "hours":
        ctx.hours_asked = True
        ctx.last_kind = "hours"
        _q_register(state, rt, "ticket", "ticket_hours")
        return phrase("identification.ticket_hours")
    ctx.last_kind = "phone" if ctx.intro_done else "phone_intro"
    parts = _intro(state, rt, ctx)
    ctx.phone_asked = True
    _q_register(state, rt, "ticket", "ticket_phone")
    # #80 (live 2026-11-20): a hidden number got „Ar tiks numeris, iš kurio skambinate?" and
    # „tiks" put "unknown" on the ticket — without a caller ID the number is asked for.
    parts.append(
        phrase("identification.ticket_phone")
        if caller_id(state)
        else phrase("identification.ticket_phone_hidden")
    )
    return " ".join(parts)


def _intro(state: Any, rt: Any, ctx: Any) -> list[str]:
    """Why we register, before the first contact question — once."""
    from ...contract.locale import phrase
    from ...ticket_types import is_review, review_words

    if ctx.intro_done:
        return []
    ctx.intro_done = True
    # After a WORKING bridge "telefonu išspręsti nepavyks" is jarring —
    # the internet just came back (live 2026-08-12). The intro then
    # states the success and registers the ROUTER replacement.
    if state.ticket.request_type:
        return [phrase("identification.ticket_intro_request")]
    elif is_review(state):
        return [review_words(state)]
    elif state.ticket.reason == "visi_veiksmai":
        return [phrase("identification.ticket_intro_all_done")]
    elif state.ticket.reason == "klientas_praso":
        # They asked for a technician: no „neišspręsime" — it was their choice (#79: said
        # on a dead-router call before a single check).
        return [phrase("identification.ticket_intro_asked")]
    elif state.ticket.reason == "kliento_pagalba":
        # The caller agreed to PAID help with their own device: no „neišspręsime", no fault.
        return [phrase("identification.ticket_intro_paid_help")]
    elif state.resolution.bridge_bound:
        return [phrase("identification.ticket_intro_bridge")]
    else:
        return [phrase("identification.ticket_intro", reason=ticket_need(state, rt))]


def ticket_question_turn(state: Any, rt: Any) -> tuple[str, str | None]:
    """The contact question of this turn (stage phone/hours): (rule id, words). No
    words = the narrator speaks: an off-script question, or — Zone 1 (scripts ->
    directives, Andrius 2026-08-20) — a QUESTION moment worded into the flow of the
    conversation (the directive carries the scripted fallback); retries and the
    cancel-confirm stay scripted (precision beats style on a repeat)."""
    import os

    if state.turn.ticket_debt_figures:
        return (
            "ticket.debt_figures",
            f"{state.turn.ticket_debt_figures} {ticket_stage_reply(state, rt)}",
        )
    if state.turn.ticket_offscript_question:
        return "ticket.offscript_question", None
    scripted = ticket_stage_reply(state, rt)
    ctx = state.ticket.context
    kind = ctx.last_kind if ctx else None
    if os.getenv("NARRATOR_QUESTIONS", "on").lower() == "on" and kind in (
        "phone_intro",
        "phone",
        "hours",
    ):
        state.turn.directives.ticket = {"kind": kind, "fallback": scripted}
        return f"ticket.ask_{kind}", None
    return f"ticket.{kind}", scripted
