"""The contact dialogue as it read the caller before the understanding layer (D-29).

`UNDERSTANDING=legacy` runs this path: the answers to the number, hours, read-back and
cancel-confirm questions are read here from the caller's text, and so is the number said after
the registration (`closing.py`). Moved unchanged from `ticket.py` and `closing.py`; the
mechanics it calls (taking a number, the cancel-confirm, back to solving) stay there. With the
layer the same questions are read in `agent/understanding/` and this module goes (N4).
"""

from __future__ import annotations

import re
from typing import Any

from ...closing import close_call
from ...contract import limits
from ...contract.locale import vocab
from ...execute.ticket import NO_NUMBER, caller_id
from ...understanding.rules.ticket import (
    _clean_hours,
    _grounded_phone,
    _hours_grounded,
    _hours_only,
    _said_numbers,
    _same_phone,
    hours_words,
)
from ..plan import Action, Say, TurnPlan


def _t() -> Any:
    from . import ticket

    return ticket


def _amend() -> Any:
    from . import ticket_amend

    return ticket_amend


def _closing() -> Any:
    from . import closing

    return closing


def plan(state: Any, rt: Any) -> TurnPlan | None:
    """The contact dialogue on the legacy path: read the answer, then route the turn."""
    s = state
    user_input = s.turn.user_input
    if s.ticket.stage not in ("phone", "hours") or not user_input or s.closing.case_closed:
        return None
    if _t().caller_owed(state):
        return None  # the answer is the caller's name — the identification ladder reads it
    ticket_capture(state, rt, user_input)
    return _t().route_after_capture(state, rt)


def ticket_capture(state, rt, user_input: str) -> None:
    """Ticket-dialogue capture: the previous reply asked for the contact number /
    hours — read the answer. A question falls through to the LLM (the stage stays
    and re-asks); a farewell fast-forwards with defaults (the caller is done
    talking — register with what we have)."""

    s = state
    from ...perceive.detectors import detect_farewell, detect_ticket_consent

    state.turn.ticket_offscript_question = False
    low_q = (user_input or "").lower()
    from ...graph_v2.state import TicketContext

    ctx = state.ticket.context or TicketContext()
    # Cancel-confirm answer (2026-08-11): the previous reply asked
    # "registruoti, ar tikrai nereikia?" — read THIS turn against that
    # question only. Live, a bare "Ne." (a barge-in crumb) cancelled the
    # ticket AND closed the call in one breath; cancelling is a one-way
    # door, so it now takes a confirmed refusal.
    cancel_confirm_out, ctx.cancel_confirm_out = ctx.cancel_confirm_out, False
    from .case_rule import reopen_on_finding

    if reopen_on_finding(state, rt, user_input):
        # „Aš dabar patikrinau, Wi-Fi išjungtas" while the contacts are taken: a finding the fix
        # can act on — back to it, not „nesupratau numerio" (live 2026-11-05).
        _t().abort_ticket_to_solving(state, rt)
        return
    if cancel_confirm_out:
        from ...perceive.detectors import is_bare_negation

        # "Ne, tai pajunkim tą kompiuterį" refuses the TICKET, not the
        # help — back to solving, never back to the phone question.
        if wants_to_keep_solving(state, rt, user_input):
            _t().abort_ticket_to_solving(state, rt)
            return
        if is_bare_negation(user_input) or any(
            m in low_q for m in vocab("ticket_cancel_confirmed")
        ):
            state.ticket.stage = "cancelled"
            from ...decide.question import clear_owner as _q_clear_owner

            _q_clear_owner(state, rt, "ticket")
            rt.tracer.emit("decision", intent="ticket_dialogue", action="cancelled")
            return
        # Anything else resumes the registration — the stage re-asks (a number the caller
        # dictated is read back again rather than forgotten).
        ctx.ask_phone_confirm = bool(state.ticket.stage == "phone" and ctx.phone_pending)
        rt.tracer.emit("decision", intent="ticket_dialogue", action="cancel_confirm_resumed")
        return
    # #79 (live 2026-11-20): the caller chose the technician, then — while we asked for the
    # number — „Aš prie routerio, darom". Their own choice, so their own change of mind: back
    # to the fix (the Case keeps its place).
    if (
        state.ticket.reason == "klientas_praso"
        and state.case.fault
        and state.case.in_progress
        and not state.ticket.ticket_id
    ):
        from .case_rule import technician_choice

        if technician_choice(user_input) == "try":
            _t().abort_ticket_to_solving(state, rt)
            state.case.summarised = False
            state.case.facts.pop("_escalate_why", None)
            return
    # Understanding pass first (2026-08-10, Andrius): caller phrasing
    # cannot be predicted — "Bet kada galima per pietus iš ryto" IS an
    # P5 (closing wave, live 2026-09-07: "Gerai, aš paskambinsiu vėliau"
    # mid-ticket-dialogue got "ar tiks numeris?"): a first-person "I will
    # call back" IS a callback wish, not a contact answer — the caller
    # does not want the registration now. Same warm close as the
    # cannot-now ladder: no ticket, callback goodbye.
    if any(m in low_q for m in vocab("will_call_back_first_person")):
        state.ticket.stage = None
        state.ticket.context = None
        from ...decide.question import clear_owner as _q_clear_owner

        _q_clear_owner(state, rt, "ticket")
        close_call(state, rt, "callback")
        state.closing.callback_goodbye_due = True
        rt.tracer.emit("decision", intent="ticket_dialogue", action="callback_close")
        return
    # hours answer, but "galima" sat on the keyword question list and
    # diverted it. The model reads the answer against THIS question;
    # keyword logic below stays as the fallback when it is unavailable.
    # „Užrašiau … — ar teisingai?" is answered before any reading of the contact answer: the
    # readers would take its „Taip" for „the number I call from".
    phone_confirm_out, ctx.phone_confirm_out = ctx.phone_confirm_out, False
    if phone_confirm_out and state.ticket.stage == "phone" and ctx.phone_pending:
        _read_phone_confirm(state, rt, ctx, user_input)
        return
    und_handled = False
    from ...perceive import understand as _und

    if _und.enabled():
        # Wave 2a: the contact answer rides on THIS turn's one reading; only a turn
        # that was never read (a direct caller in tests) asks for its own.
        read = state.turn.perception or {}
        ut = read.get("ticket") if read.get("utterance") == user_input else None
        if ut is None:
            ut = _und.understand_ticket(
                user_input,
                stage=state.ticket.stage,
                anchor=(s.dialog.last_question or ""),
                model=rt.config.model,
            )
        if ut is not None:
            und_handled = True
            rt.tracer.emit(
                "understand_ticket",
                stage=state.ticket.stage,
                type=ut["type"],
                value=ut.get("value"),
            )
            if ut["type"] == "question":
                # Echo of our own offer (D, live 2026-08-20): "Ar tiks tas,
                # iš kurio skambinu?" repeated back with rising intonation
                # is CONSENT — answering it and re-asking doubled the
                # question. Fuzzy overlap with what we just asked decides.
                if state.ticket.stage == "phone":
                    from ...barge_in import token_overlap

                    if caller_id(state) and token_overlap(
                        user_input, s.dialog.last_question or ""
                    ) >= limits.get("echo_overlap_threshold"):
                        s.ticket.contact_phone = caller_id(state)
                        state.ticket.stage = "hours"
                        rt.tracer.emit(
                            "decision", intent="ticket_dialogue", action="phone_echo_consent"
                        )
                        return
                state.turn.ticket_offscript_question = True
                rt.tracer.emit("decision", intent="ticket_dialogue", action="question")
                return
            if ut["type"] == "refusal":
                # Refusal WITH solving content skips the confirm — the
                # caller told us what they want: keep fixing.
                if wants_to_keep_solving(state, rt, user_input):
                    _t().abort_ticket_to_solving(state, rt)
                    return
                # One confirm round before the one-way door (2026-08-11):
                # "Ne." to "ar tiks šis numeris?" may mean "kitu numeriu",
                # not "neregistruokite" — clarify before dropping the
                # ticket the caller was just promised.
                _t()._refuse_registration(state, rt, ctx, by_model=True)
                return
            if not getattr(ctx, f"{state.ticket.stage}_asked", False):
                return  # trigger-swallow guard (question not asked yet)
            value = ut.get("value")
            if value:
                # The reading is a value only when the caller's own words carry it; otherwise
                # the keyword/retry path below reads the answer.
                if state.ticket.stage == "phone":
                    if value == "same_number" and caller_id(state):
                        from ...understanding.rules.ticket import says_same_number

                        # Only the caller's own words take the number they call from.
                        if says_same_number(user_input):
                            s.ticket.contact_phone = caller_id(state)
                            rt.tracer.emit(
                                "decision", intent="ticket_dialogue", action="phone_captured"
                            )
                            state.ticket.stage = "hours"
                            return
                        rt.tracer.emit(
                            "decision", intent="ticket_dialogue", action="phone_same_not_grounded"
                        )
                    number = _grounded_phone(value, user_input)
                    if number:
                        _t()._take_phone(state, rt, ctx, number)
                        return
                    if len(re.sub(r"\D", "", value)) >= 6:
                        rt.tracer.emit(
                            "decision", intent="ticket_dialogue", action="phone_not_grounded"
                        )
                else:
                    own = _clean_hours(user_input)
                    said = re.sub(r"[?!]", " ", value).strip(" .,")
                    when = hours_words(own)
                    # A clock time read from the caller's own words is final; „bet kada" or a
                    # part of the day may be narrowed by a reading made of their words — and
                    # only by one that is itself a time.
                    if not re.search(r"\d", when) and _hours_grounded(said, user_input):
                        when = hours_words(said) or when or _hours_only(said)
                    if when:
                        s.ticket.contact_hours = when[:80]
                        rt.tracer.emit(
                            "decision", intent="ticket_dialogue", action="hours_captured"
                        )
                        state.ticket.stage = "done"
                        return
                    rt.tracer.emit(
                        "decision", intent="ticket_dialogue", action="hours_not_grounded"
                    )
            # No value — fall through to the keyword/retry machinery.
    # W0-C (live 2026-08-25): STT turned "patogiausia" into "KODĖL
    # tokiausia skambinti nuo 17-18 val." — the question keyword diverted
    # a perfectly good answer to the LLM and the capture never saw it.
    # CONTENT BEATS FORM: an utterance carrying a plausible answer for the
    # CURRENT stage is read by the capture machinery, question-shaped or not.
    # Digits only — "Bet kada galima skambinti?" is the caller ASKING and
    # must still divert; a garbled question-word around "nuo 17-18" is not.
    if state.ticket.stage == "phone":
        _answer_content = len(re.sub(r"\D", "", user_input or "")) >= 6
    else:
        _answer_content = bool(re.search(r"\d", user_input or ""))
    if (
        not und_handled
        and not _answer_content
        and any(m in low_q for m in vocab("ticket_offscript_question"))
    ):
        # Keyword question-divert (fallback only): the pass, when it ran,
        # already said this is NOT a question.
        state.turn.ticket_offscript_question = True
        rt.tracer.emit("decision", intent="ticket_dialogue", action="question")
        return
    # Explicit "do not register" cancels the dialogue (their call, their
    # choice) — after ONE confirm round; the scripted reply closes with a
    # goodbye only on the confirmed refusal.
    if not und_handled and any(m in low_q for m in vocab("ticket_cancel")):
        if wants_to_keep_solving(state, rt, user_input):
            _t().abort_ticket_to_solving(state, rt)
            return
        _t()._refuse_registration(state, rt, ctx)
        return
    if detect_farewell(user_input):
        state.ticket.stage = "done"
        return
    # An answer counts ONLY after its question was actually ASKED. The
    # dialogue can begin mid-turn (escalate fires while processing the
    # caller's utterance) — live 2026-08-05 the TRIGGER phrase "Neturi
    # kompiutera" was swallowed as the phone number.
    if not getattr(ctx, f"{state.ticket.stage}_asked", False):
        return
    if state.ticket.stage == "phone":
        from ...perceive.detectors import is_backchannel

        digits = re.sub(r"[^\d+]", "", user_input)
        own = caller_id(state)
        if len(re.sub(r"\D", "", digits)) >= 6:
            _t()._take_phone(state, rt, ctx, digits[:20])
            return
        elif own and (detect_ticket_consent(user_input) == "yes" or is_backchannel(user_input)):
            # "tiks šis" / a garbled yes ("T." — STT of "Taip", observed
            # live as tel. on the ticket) — the number they call from.
            s.ticket.contact_phone = own
        elif own and ctx.phone_retry:
            # Second unclear answer — default to the caller-ID and move on.
            s.ticket.contact_phone = own
        elif not own and ctx.phone_retries >= limits.get("hidden_number_asks_max"):
            # #80: a hidden number and none said — registered all the same, and the ticket
            # says there is no number to call (never "unknown").
            s.ticket.contact_phone = NO_NUMBER
        else:
            # Not a number, not a yes — the agent SAYS what it needs and
            # re-asks ONCE ("understand the answer, re-ask when it is not
            # one" — 2026-08-05); garbage never lands on the ticket.
            ctx.phone_retry = True
            ctx.phone_retries += 1
            ctx.ask_retry = "phone"
            rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_retry")
            return
        rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_captured")
        state.ticket.stage = "hours"
    else:
        when = hours_words(_clean_hours(user_input))
        plausible = bool(when)
        if not plausible and not ctx.hours_retry:
            ctx.hours_retry = True
            ctx.ask_retry = "hours"
            rt.tracer.emit("decision", intent="ticket_dialogue", action="hours_retry")
            return
        # Strip trailing STT punctuation — "Bet kada?" landed on the ticket
        # (and in the announce) with the question mark. Second unclear
        # answer defaults to "bet kada" (spoken back in the announce).
        s.ticket.contact_hours = when[:80] if plausible else "bet kada"
        rt.tracer.emit("decision", intent="ticket_dialogue", action="hours_captured")
        state.ticket.stage = "done"
    return


def phone_confirm_answer(state: Any, rt: Any, pending: str, user_input: str) -> tuple[str, str]:
    """What the caller answered to „Užrašiau {numeris} — ar teisingai?": (kind, number).

    kind is "same" (the read-back number again), "new" (another number, given as `number`),
    "question", "keep_solving", "cancel", "no", "yes", "farewell" or "unclear". Read in this
    order: a number beats every word around it, a question beats a yes inside it."""
    from ...perceive.detectors import (
        detect_farewell,
        detect_ticket_consent,
        is_backchannel,
        is_bare_negation,
        is_real_question,
    )

    said = re.sub(r"[^\d+]", "", user_input or "")
    if len(re.sub(r"\D", "", said)) >= 6:
        return ("same", pending) if _same_phone(said, pending) else ("new", said[:20])
    if is_real_question(user_input):
        return "question", ""
    if wants_to_keep_solving(state, rt, user_input):
        return "keep_solving", ""
    if any(m in (user_input or "").lower() for m in vocab("ticket_cancel")):
        return "cancel", ""
    consent = detect_ticket_consent(user_input)
    if consent == "no" or is_bare_negation(user_input):
        return "no", ""
    if consent == "yes" or is_backchannel(user_input):
        return "yes", ""
    if detect_farewell(user_input):
        return "farewell", ""
    return "unclear", ""


def read_back_repeated(state: Any, pending: str) -> bool:
    """The agent's last reply said the read-back number — a yes after it answers the read-back,
    not the answer to the caller's question."""
    last = next(
        (m.get("content") or "" for m in reversed(state.messages) if m.get("role") == "assistant"),
        "",
    )
    return any(len(n) >= 6 and _same_phone(n, pending) for n in _said_numbers(last))


def answers_read_back(state: Any, ctx: Any, kind: str) -> bool:
    """After a question, a yes / no / unclear word answers the read-back only when the reply
    repeated it; otherwise the read-back is asked again."""
    after_question, ctx.phone_confirm_after_question = ctx.phone_confirm_after_question, False
    if not after_question or kind not in ("yes", "no", "unclear"):
        return True
    return read_back_repeated(state, ctx.phone_pending)


def _read_phone_confirm(state: Any, rt: Any, ctx: Any, user_input: str) -> None:
    """The answer to „Užrašiau {numeris} — ar teisingai?": the same number again or a yes takes
    it, a new number is read back in turn, a no asks for it again; a question is answered and the
    read-back stays; „neregistruokit" goes to the cancel-confirm; a goodbye registers with the
    number they dictated; an unclear answer repeats the read-back once."""
    kind, number = phone_confirm_answer(state, rt, ctx.phone_pending, user_input)
    if not answers_read_back(state, ctx, kind):
        ctx.ask_phone_confirm = True
        rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_confirm_repeat")
        return
    if kind == "same":
        _t()._take_pending(state, rt, ctx, "phone_confirmed")
        state.ticket.stage = "hours"
        return
    if kind == "new":
        _t()._take_phone(state, rt, ctx, number)
        return
    if kind == "question":
        ctx.phone_confirm_out = True  # the next answer is still read against the read-back
        ctx.phone_confirm_after_question = True
        state.turn.ticket_offscript_question = True
        rt.tracer.emit("decision", intent="ticket_dialogue", action="question")
        return
    if kind == "keep_solving":
        _t().abort_ticket_to_solving(state, rt)
        return
    if kind == "cancel":
        _t()._refuse_registration(state, rt, ctx)
        return
    if kind == "no":
        ctx.phone_pending = None
        ctx.phone_confirm_unclear = False
        ctx.ask_phone_reask = True
        rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_reask")
        return
    if kind == "yes":
        _t()._take_pending(state, rt, ctx, "phone_confirmed")
        state.ticket.stage = "hours"
        return
    if kind == "farewell":
        # The caller is done talking: the number they dictated beats the caller ID or none.
        _t()._take_pending(state, rt, ctx, "phone_taken_on_farewell")
        state.ticket.stage = "done"
        return
    if not ctx.phone_confirm_unclear:
        ctx.phone_confirm_unclear = True
        ctx.ask_phone_confirm = True
        rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_confirm_repeat")
        return
    ctx.phone_pending = None
    ctx.phone_confirm_unclear = False
    ctx.ask_phone_reask = True
    rt.tracer.emit("decision", intent="ticket_dialogue", action="phone_reask")


def wants_to_keep_solving(state: Any, rt: Any, user_input: str | None) -> bool:
    """A ticket refusal that CARRIES solving content ("Ne, tai mes pajunkim
    tą kompiuterį…") — the caller is refusing the REGISTRATION, not the
    help. Live 2026-08-11: this was read as plain refusal, the dialogue
    resumed the phone question and the call closed registered while the
    caller was still asking for the bridge."""
    from ...evidence import extract_client_facts
    from ...perceive.detectors import detect_refuse_or_ticket

    # An explicit registration DEMAND is never a keep-solving signal, no matter
    # what other words ride along ("nenoriu tikrinti toliau, UŽREGISTRUOKIT" —
    # live 2026-08-13: 'tikrin'/'toliau' marks cancelled the demanded dialogue).
    if detect_refuse_or_ticket(user_input) == "demand":
        return False

    low = (user_input or "").lower()
    if bool(extract_client_facts(user_input)):
        return True
    # Polarity guard (live 2026-08-13): "nebeSPRENDžiam" matched the 'sprend'
    # mark and cancelled the ticket dialogue the caller had just DEMANDED. A
    # mark only counts when the word carrying it is not itself negated.
    for token in low.split():
        word = token.strip(".,!?…")
        if any(m in word for m in vocab("continue_solving_marks")) and not word.startswith(
            vocab("negation_prefixes")
        ):
            return True
    return False


def post_registration_phone(state: Any, rt: Any, user_input: str | None) -> TurnPlan | None:
    """A number said after the registration goes on the ticket only once it is read back
    („Užrašiau … — ar teisingai?") and confirmed — the contact dialogue's read-back, kept in
    a `TicketContext` while `ticket.stage` stays None. None = not this rule's turn."""
    from ...perceive.detectors import is_real_question

    s = state
    if not s.ticket.ticket_id or s.closing.is_complete:
        return None
    ctx = s.ticket.context
    if ctx is not None and ctx.phone_confirm_out and ctx.phone_pending:
        ctx.phone_confirm_out = False
        return _read_back_answer(state, rt, ctx, user_input or "")
    reask = ctx is not None and ctx.last_kind == "phone_reask"
    number = _said_number(user_input)
    if number and (reask or not is_real_question(user_input)):
        return _amend()._offer_number(state, rt, number)
    if reask:
        s.ticket.context = None  # no number after „pasakykite dar kartą" — the ticket stays
        rt.tracer.emit("decision", intent="ticket_amend", action="phone_dropped")
    return None


def _said_number(user_input: str | None) -> str | None:
    said = re.sub(r"[^\d+]", "", user_input or "")
    return said[:20] if len(re.sub(r"\D", "", said)) >= 6 else None


def _read_back_answer(state: Any, rt: Any, ctx: Any, user_input: str) -> TurnPlan | None:
    """The answer to the read-back, read as in the contact dialogue: a yes or the same number
    writes it on the ticket, a new number is read back, a no asks for it again, a question is
    answered and the read-back stays, a goodbye ends the call with the number left
    unconfirmed (the finalizer notes it), an unclear answer repeats the read-back once."""
    from ...contract.locale import phrase

    s = state
    kind, number = phone_confirm_answer(state, rt, ctx.phone_pending, user_input)
    if not answers_read_back(state, ctx, kind):
        rt.tracer.emit("decision", intent="ticket_amend", action="phone_confirm_repeat")
        return _amend()._read_back(ctx)
    if kind in ("same", "yes"):
        confirmed = ctx.phone_pending
        s.ticket.contact_phone = confirmed
        s.ticket.context = None
        plan = _amend()._phone_fixed("closing.ticket_phone_amend", confirmed)
        plan.action = Action(
            type="append_ticket",
            args={"note": phrase("ticket.details.phone_amend", phone=confirmed)},
        )
        return plan
    if kind == "new":
        return _amend()._offer_number(state, rt, number)
    if kind == "question":
        ctx.phone_confirm_out = True  # the next answer is still read against the read-back
        ctx.phone_confirm_after_question = True
        return TurnPlan(
            owner="closing",
            rule="closing.free_reply",
            say=Say(kind="directive", stage=_closing().STAGE),
        )
    if kind == "farewell":
        rt.tracer.emit("decision", intent="ticket_amend", action="phone_unconfirmed")
        return _closing()._goodbye("closing.goodbye_after_ticket")
    if kind == "cancel":
        s.ticket.context = None
        rt.tracer.emit("decision", intent="ticket_amend", action="phone_dropped")
        return None
    if kind != "no" and not ctx.phone_confirm_unclear:
        ctx.phone_confirm_unclear = True
        rt.tracer.emit("decision", intent="ticket_amend", action="phone_confirm_repeat")
        return _amend()._read_back(ctx)
    ctx.phone_pending = None
    ctx.phone_confirm_unclear = False
    ctx.last_kind = "phone_reask"
    rt.tracer.emit("decision", intent="ticket_amend", action="phone_reask")
    return TurnPlan(
        owner="closing",
        rule="closing.ticket_phone_reask",
        say=Say(kind="phrase", key="identification.ticket_phone_reask", stage=_closing().STAGE),
    )
