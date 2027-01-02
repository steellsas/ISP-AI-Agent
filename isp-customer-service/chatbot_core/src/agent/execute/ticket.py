"""Ticket execution — the contact ladder before every registration: the dialogue begins
on an escalate step, the ticket is registered from STATE when it finishes, a registered
ticket's note can be amended, and the narrator never claims a registration that did not
happen."""

from __future__ import annotations

import re
from typing import Any

from ..contract.locale import vocab


def _begin_ticket_dialogue(state: Any, rt: Any) -> None:
    """Start the ticket-confirmation dialogue: before ANY registration the agent
    collects the contact number (ALWAYS asked — the caller may be on a
    company/other phone, or the DB number stale) and when it is convenient to
    call. The scripted ladder asks; once complete, finish_ticket_dialogue
    registers with the contacts on the ticket."""
    if state.ticket.ticket_id or state.ticket.stage:
        return  # already registered / already collecting
    from ..graph_v2.state import TicketContext

    state.ticket.context = TicketContext()
    state.ticket.stage = "phone"
    state.ticket.contacts_from = len(state.intake.heard_utterances or [])
    from ..decide.rules import contact_note

    contact_note.begin(state)
    from ..decide import hypothesis

    hypothesis.over(state, rt, "registration")
    rt.tracer.emit("decision", intent="ticket_dialogue", action="start")


def request_ticket(state: Any, rt: Any, why: str, *, request_type: str | None = None) -> None:
    """THE one way a registration starts (STRUKTURA_V3 stage 3b — eleven places used to start
    the contact dialogue each in its own way).

    `why` is one of the reasons in `knowledge/registracija.yaml` — the engine registers for
    nothing else (an unknown reason raises). It goes to the trace and onto the ticket. A request
    for the responsible person carries its `request_type`; a fault gets its card's note for the
    technician. Nothing happens when a registration is already running or done.
    """
    from ..contract.registration import check

    check(why)
    if state.ticket.ticket_id or state.ticket.stage:
        return
    state.ticket.reason = why
    if request_type:
        state.ticket.request_type = request_type
    elif state.case.fault:
        from ..contract import cards

        card = cards.card(state.case.fault)
        untrue = state.case.facts.get("_phone_work_declined")
        if card is not None and card.escalate and card.escalate.note and not untrue:
            # The card's note describes the state AFTER its phone work (a rebooted router); when
            # the caller declined that work, it would tell the technician something untrue
            # (eval D8d, 2026-10-14: „Perkrauta, neatsistatė" for a router nobody rebooted). A
            # review ticket never carries it (`register_ticket_from_state`).
            state.case.facts.setdefault("_ticket_note", card.escalate.note)
    rt.tracer.emit(
        "decision",
        intent="ticket_requested",
        action=why,
        value=request_type or state.case.fault,
    )
    _begin_ticket_dialogue(state, rt)


# #80: the ticket's contact when the caller ID is hidden and no number was said.
NO_NUMBER = "nenurodytas"


def caller_id(state: Any) -> str | None:
    """The number the caller rings from — None when the line hides it ("unknown", empty)."""
    phone = (state.identity.caller_phone or "").strip()
    return phone if len(re.sub(r"\D", "", phone)) >= 6 else None


def fmt_phone(nr: str | None) -> str:
    """Group a dialable number for TTS ("+370 600 12353"); free text passes through."""
    raw = (nr or "").strip()
    digits = re.sub(r"[^\d+]", "", raw)
    if len(re.sub(r"\D", "", digits)) < 6 or digits != raw:
        return raw
    if digits.startswith("+370") and len(digits) == 12:
        return f"{digits[:4]} {digits[4:7]} {digits[7:]}"
    return digits


def append_ticket_note(state: Any, rt: Any, note: str, kind: str = "correction") -> bool:
    """Post-registration correction (live 2026-08-25: the caller gave a NEW
    call-back number after 'Užregistravau' and it vanished into the goodbye).
    Appends the note to the registered ticket's details so the worker sees it.
    Best-effort: False on any hiccup — the spoken acknowledgement then still
    happens, but the trace records note_failed."""
    tid = state.ticket.ticket_id
    if not tid or not note:
        return False
    try:
        result = rt.tools.run(
            state,
            rt,
            "append_ticket_note",
            {"ticket_id": tid, "note": note, "kind": kind},
            reason="ticket_amend",
            apply=False,
        )
        return bool(result.data.get("success"))
    except Exception:  # a failed note must never break the goodbye
        import logging

        logging.getLogger(__name__).warning("ticket note amend failed", exc_info=True)
        return False


def finish_ticket_dialogue(state: Any, rt: Any) -> str:
    """All contacts collected (or defaulted) — register, close, announce. The
    announce repeats the number and hours back, so "kokiu numeriu?" never needs
    asking (observed live: the caller asked twice and got a goodbye)."""
    from ..contract.locale import phrase
    from ..executor_flow import register_ticket_from_state
    from ..ticket_types import asks_hours

    s = state
    if not s.ticket.contact_phone:
        # default: the number they call from — and when it is hidden, said so (#80)
        s.ticket.contact_phone = caller_id(state) or NO_NUMBER
    hours_matter = asks_hours(state)
    s.ticket.contact_hours = s.ticket.contact_hours or s.ticket.noted.hours
    if hours_matter and not s.ticket.contact_hours:
        s.ticket.contact_hours = phrase("ticket.default_hours")
    s.ticket.noted = type(s.ticket.noted)()
    ctx = state.ticket.context
    note = (ctx.note if ctx else None) or ""
    state.ticket.stage = None
    state.ticket.context = None
    from ..decide.question import clear_owner as _q_clear_owner

    _q_clear_owner(state, rt, "ticket")  # contacts collected — the dialogue is over
    register_ticket_from_state(state, rt)
    from ..closing import close_call

    close_call(state, rt, "registered" if s.ticket.ticket_id else "declined")
    if s.ticket.failed:
        return f"{failed_words(state)} {phrase('identification.wrap_question')}{note}"
    no_number = s.ticket.contact_phone == NO_NUMBER
    if s.closing.appended_ticket_id:
        key = "ticket_appended_no_number" if no_number else "ticket_appended"
        return phrase(f"identification.{key}", phone=fmt_phone(s.ticket.contact_phone)) + note
    if not hours_matter and not no_number:
        return (
            phrase("identification.ticket_done_review", phone=fmt_phone(s.ticket.contact_phone))
            + note
        )
    val = (s.ticket.contact_hours or "").rstrip(".")  # the template ends the sentence itself
    val = val[:1].lower() + val[1:]  # mid-sentence: "skambinti galima bet kada"
    if ctx is not None and ctx.hours_as_said:
        val = phrase("ticket.hours_as_said")  # the ticket keeps the words, unread
    done = (
        "identification.ticket_done_no_number"
        if no_number
        else "identification.ticket_done_request"
        if s.ticket.request_type
        else "identification.ticket_done"
    )
    return phrase(done, phone=fmt_phone(s.ticket.contact_phone), hours=val) + note


def failed_words(state: Any) -> str:
    """What the caller hears when the ticket could not be made: the truth, and who calls them."""
    from ..contract.locale import phrase

    phone = state.ticket.contact_phone or caller_id(state) or NO_NUMBER
    if phone == NO_NUMBER:
        return phrase("identification.ticket_failed_no_number")
    return phrase("identification.ticket_failed", phone=fmt_phone(phone))


def unbacked_promise(state: Any, sentence: str) -> bool:
    """A registration promise the ENGINE has not decided — the sentence is not spoken.

    Andrius (2026-10-13): the engine decides, the speaking model only says what it decided.
    Until then a model's „užregistruosiu" was turned INTO a registration (the claim guard,
    wave 9) — a word became a decision: mid-identification („…kad viską teisingai
    užregistruosiu?") a ticket was opened for nothing (eval S1). Now a promise is spoken only
    when the engine has decided to register: a registration is running or done, or the Case has
    summed up for a technician (the registration starts on its next turn).
    """
    low = (sentence or "").lower()
    if not any(m in low for m in vocab("registration_claim")):
        return False
    if not any(m in low for m in vocab("registration_claim_subject")):
        return False
    from ..decide.rules.head import case_owes_ticket

    s = state
    decided = bool(s.ticket.ticket_id or s.ticket.stage) or case_owes_ticket(s)
    return not decided


def unbacked_contact(state: Any, sentence: str) -> bool:
    """A promise that someone will call or get in touch, with nothing registered behind it —
    the sentence is not spoken. People are reached only through a ticket: the promise stands
    when a registration is running or done, the Case has summed up for one, this call was
    noted on an open ticket, or the caller's callback was taken down. An open ticket for another
    matter backs nothing said about this one."""
    low = (sentence or "").lower()
    if not any(m in low for m in vocab("contact_claim")):
        return False
    return not _contact_backed(state)


def _contact_backed(state: Any) -> bool:
    from ..decide.rules.head import case_owes_ticket

    s = state
    return bool(
        s.ticket.ticket_id
        or s.ticket.stage
        or s.closing.appended_ticket_id
        or s.closing.unidentified_reason == "callback_requested"
        or case_owes_ticket(s)
        # The ticket could not be made: the review list holds the call, a colleague phones back.
        or (s.ticket.failed and (s.ticket.contact_phone or caller_id(s)) not in (None, NO_NUMBER))
    )


def unbacked_time(state: Any, rt: Any, sentence: str) -> bool:
    """A time something will be fixed or done („atsistatys per valandą", „paskambins rytoj")
    that the engine's facts do not hold — the sentence is not spoken. A time alone is no claim
    („palaukite 2 minutes" is a step); a time with a restore or contact word is, and it stands
    only when the same time is in the news told or the business facts the speaker was given.
    A clock time is the claim itself: the words around it („šiandien iki 18:00") only say it."""
    low = (sentence or "").lower()
    if not any(m in low for m in vocab("time_claim_subject")):
        return False
    said_clock, said_words = _clock_times(low), _time_words(low)
    if not (said_clock or said_words):
        return False
    facts = _time_facts(state, rt).lower()
    fact_clock = _clock_times(facts)
    if said_clock:
        return not said_clock <= fact_clock
    same_day = set(vocab("time_claim_same_day")) if fact_clock else set()
    return not said_words <= _time_words(facts) | same_day


def _clock_times(low: str) -> set[str]:
    return {t.replace(".", ":") for t in re.findall(r"\b\d{1,2}[:.]\d{2}\b", low)}


def _time_words(low: str) -> set[str]:
    return {m for m in vocab("time_claim") if m in low}


def _time_facts(state: Any, rt: Any) -> str:
    """The times the engine itself gave the speaker: the news told (an outage's restore time)
    and, after the debt news, what a payment means for the service."""
    from ..contract.locale import phrase_or
    from ..faults import verdict_flag
    from ..speak.context_card import _news_facts

    facts = [_news_facts(state, rt)]
    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    if verdict_flag(reason, "inform") == "debt":
        facts.append(phrase_or("inform.billing_suspended.paid_just_now", ""))
    return " ".join(f for f in facts if f)
