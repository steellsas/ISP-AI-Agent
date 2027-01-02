"""The turn head — the guard families that read the caller's answer to a pending
dialogue question before anything else acts (§5 rows 4-10).

They only change state: the end-confirm pending, the reopened identity, the committed
identity from an address offer, the captured caller name. The words for the turn come
from the families below them (the scripted ladder, the procedure, the narrator). The
first family that owns the head stops the others for this turn.

The caller's words are read through the understanding layer (D-29, `understanding/rules/free.py`)
and acted on through a handler per answer kind.
"""

from __future__ import annotations

from typing import Any

from ...closing import close_call
from ...contract import limits
from ...execute.ticket import request_ticket
from ...ledger import fixing_words
from ...perceive.detectors import refuses_to_continue as refuses_to_continue
from ...understanding import guard
from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import BY_KIND, Question
from .identification import reopen_identification
from .ticket import caller_owed

_K = AnswerKind


def case_owes_ticket(s: Any) -> bool:
    """The v2 Case has summed the fix up for a technician and nothing is registered yet —
    the call may not end before the registration."""
    return bool(
        s.case.fault
        and s.case.summarised
        and not s.ticket.ticket_id
        and not s.ticket.failed
        and not s.ticket.stage
    )


def _case_can_escalate(s: Any) -> bool:
    """A goodbye in the middle of a v2 Case fix: registering a technician is still open.

    Without this the confirmed goodbye closed a Case call as „declined" and never offered
    the technician."""
    return s.case.in_progress and not s.ticket.ticket_id


def _end_declined(state: Any, rt: Any) -> None:
    """The caller confirmed the end of an unfinished call: close, hang up after a goodbye that
    says what is left undone and how to come back (U10, Andrius 2026-10-09). The model used to
    word this turn from a bare „CASE CLOSED" line."""
    s = state
    if not s.identity.customer_id:
        key = "identification.declined_goodbye_unidentified"
    elif s.case.fault:
        key = "identification.declined_goodbye_fault"
    else:
        key = "identification.declined_goodbye"
    s.closing.declined_goodbye_due = key
    close_call(state, rt, "declined", complete=True)


def confirm_end_key(state: Any) -> str:
    """The end-confirm question that says what would be left undone (U3)."""
    s = state
    if not s.identity.customer_id:
        return "identification.confirm_end_unidentified"
    if s.case.fault:
        return "identification.confirm_end_fault"
    if s.diagnosis.verdicts and not (s.diagnosis.news_delivered or s.diagnosis.outage_reported):
        return "identification.confirm_end_news"
    return "identification.confirm_end"


def _read(state: Any, rt: Any, question_id: str, user_input: str | None) -> Reading:
    from ..dispatch import read_free

    return read_free(state, rt, question_id, user_input)


def _may_read(state: Any, question_id: str) -> bool:
    from ..dispatch import may_read

    return may_read(state, question_id)


def _dispatch(state: Any, rt: Any, question_id: str, reading: Reading) -> Any:
    from ..dispatch import dispatch

    return dispatch(question_id, reading, state, rt)


# --- end_confirm / end_ticket_offer: „Ar tikrai norite baigti?" and „Ar užregistruoti gedimą?" --


def end_confirm_answer(state: Any, rt: Any, user_input: str) -> bool:
    """The answer to the end-confirm question (§5 row 4). True when it owns the rest of the turn head.

    A farewell mid-process is a signal to CLARIFY, never to close: the goodbye
    gets ONE confirm question; only the confirmation ends the call — through the outcome
    (registration when a strategy is active)."""
    s = state
    if not (state.dialog.end_confirm_pending and not s.closing.case_closed):
        return False
    question = "end_ticket_offer" if state.dialog.end_ticket_offer else "end_confirm"
    if not _may_read(state, question):
        return False
    reading = _read(state, rt, question, user_input)
    state.dialog.end_confirm_pending = False
    if s.case.in_progress and reading.has("works"):
        # „Gedimo nebėra, viskas susitvarkė, ačiū" answering „Ar tikrai baigti?" / „Ar
        # užregistruoti?": the result comes first, as on the farewell itself — the Case reads
        # it and closes as solved instead of offering a ticket.
        state.dialog.end_ticket_offer = False
        # This question owns the turn (D-31): it hands the answer to the Case, which would
        # otherwise only overhear the result.
        state.turn.case_owns = True
        from ...perceive.evidence import adopt_overheard

        adopt_overheard(state, rt)
        rt.tracer.emit("decision", intent="end_confirm", action="result_first")
        return False
    return bool(_dispatch(state, rt, question, reading))


def _end_confirmed(state: Any, rt: Any, reading: Reading) -> bool:
    if _case_can_escalate(state):
        # The end is confirmed; registering is its own question (F-27).
        state.dialog.end_confirm_pending = True
        state.dialog.end_ticket_offer = True
        state.dialog.end_ticket_offers += 1
        if state.dialog.end_ticket_offers <= limits.get("end_offer_rounds_max"):
            state.dialog.end_ticket_offer_repeated = False  # a new round asks once more again
        rt.tracer.emit("decision", intent="end_confirmed", action="offer_ticket")
        return True
    _end_declined(state, rt)
    rt.tracer.emit("decision", intent="end_confirmed", action="close")
    return True


def _end_resumed(state: Any, rt: Any, reading: Reading) -> bool:
    """Changed their mind — hold the walker THIS turn so a „ne, tęskime" is not misrouted as a
    step answer; resume next turn."""
    state.dialog.resume_hold_due = True
    state.dialog.resync_note = True  # re-anchor from the ledger, no improvising
    rt.tracer.emit("decision", intent="end_declined", action="resume")
    return True


def _offer_register(state: Any, rt: Any, reading: Reading) -> bool:
    """F-27: only a yes registers."""
    state.dialog.end_ticket_offer = False
    if _case_can_escalate(state):
        # A conclusion already said keeps its own reason: agreeing to it is not choosing a
        # technician.
        concluded = state.case.facts.get("_escalate_why") if case_owes_ticket(state) else None
        request_ticket(state, rt, concluded or "klientas_nenori")
        rt.tracer.emit("decision", intent="end_ticket_offer", action="register")
    else:
        _end_declined(state, rt)
        rt.tracer.emit("decision", intent="end_ticket_offer", action="close")
    return True


def _offer_declined(state: Any, rt: Any, reading: Reading) -> bool:
    state.dialog.end_ticket_offer = False
    _end_declined(state, rt)
    rt.tracer.emit("decision", intent="end_ticket_offer", action="close")
    return True


def _offer_refused(state: Any, rt: Any, reading: Reading) -> bool:
    """„Nebenoriu" to „Ar užregistruoti gedimą?" ends the call — but when the Case has found a fault
    that needs a technician, it is asked once more first."""
    if case_owes_ticket(state) and not state.dialog.end_ticket_offer_repeated:
        return _offer_unclear(state, rt, reading)
    return _offer_declined(state, rt, reading)


def _offer_unclear(state: Any, rt: Any, reading: Reading) -> bool:
    """An unclear answer is not a no: asked once more before the call ends. „Palaukit" ends
    nothing: past the second time the call goes on."""
    if state.dialog.end_ticket_offer_repeated and guard.WAITING in reading.notes:
        state.dialog.end_ticket_offer = False
        return _end_resumed(state, rt, reading)
    if state.dialog.end_ticket_offer_repeated:
        return _offer_declined(state, rt, reading)
    state.dialog.end_ticket_offer_repeated = True
    state.dialog.end_confirm_pending = True
    rt.tracer.emit("decision", intent="end_ticket_offer", action="clarify")
    return True


# --- reopen_confirm: „Ar tikrai skambinate dėl kito adreso?" -------------------------------------


def reopen_confirm_answer(state: Any, rt: Any, user_input: str) -> bool:
    """The answer to the address-change confirm question (§5 row 3.4). True when it owns the
    rest of the turn head; a yes reopens identification and leaves the turn to the phase.

    The SAFETY question's answer is read HERE — in the deterministic turn head, BEFORE the
    solver/walker. An unclear answer does NOT burn the question — one
    re-ask, only then written off as "stay with the current address"."""
    if not _reopen_open(state) or not _may_read(state, "reopen_confirm"):
        return False
    reading = _read(state, rt, "reopen_confirm", user_input)
    return bool(_dispatch(state, rt, "reopen_confirm", reading))


def _reopen_open(s: Any) -> bool:
    return s.identity.reopen_confirm_utterance is not None and bool(s.identity.reopen_confirm_asked)


def _reopen_close(state: Any, rt: Any) -> str:
    from ..question import clear as _q_clear

    pending = state.identity.reopen_confirm_utterance
    state.identity.reopen_confirm_utterance = None
    state.identity.reopen_confirm_asked = False
    _q_clear(state, rt, "reopen_confirm")
    return pending


def _reopen_yes(state: Any, rt: Any, reading: Reading) -> bool:
    from ...perceive.slots import prefill_slots_from_text

    pending = _reopen_close(state, rt)
    rt.tracer.emit("decision", intent="reopen_confirm", action="confirmed")
    reopen_identification(state, rt, pending)
    # The pending phrase often already yielded a good address — the answer's STT garble must
    # not stomp it; the answer's address is taken only when the address is still missing.
    p = state.identity.profile
    if reading.has("address") and not (p.street.value and p.house.value):
        prefill_slots_from_text(state, rt, reading.utterance)  # the answer names it
    # The identify phase (next policy row) takes this very turn.
    return False


def _reopen_no(state: Any, rt: Any, reading: Reading) -> bool:
    state.dialog.resume_hold_due = True  # the answer belongs to THIS question, not the walker
    _reopen_close(state, rt)
    rt.tracer.emit("decision", intent="reopen_confirm", action="declined")
    return True


def _reopen_unclear(state: Any, rt: Any, reading: Reading) -> bool:
    state.dialog.resume_hold_due = True
    if state.identity.reopen_confirm_asks < limits.get("reopen_confirm_max_asks"):
        state.identity.reopen_reask_due = True  # the scripted layer re-asks the question
        rt.tracer.emit("decision", intent="reopen_confirm", action="reask")
    else:
        _reopen_close(state, rt)
        rt.tracer.emit("decision", intent="reopen_confirm", action="declined_unclear")
    return True


# --- free_turn: a turn mid-process no question owns ----------------------------------------------


def _mid_process(s: Any) -> bool:
    return not s.closing.case_closed and (
        not s.identity.customer_id
        or s.case.in_progress  # the v2 Case is the one that is mid-fix
        or bool(s.ticket.stage)  # a registration has been started and is not finished
        or s.identity.result_pending
        or (
            bool(s.diagnosis.verdicts)
            and not (s.diagnosis.news_delivered or s.diagnosis.outage_reported)
        )
    )


def free_reading(state: Any, rt: Any, user_input: str | None = None) -> Reading:
    """This turn's free-turn reading (cached: the head, the inform close and the stage read it)."""
    text = state.turn.user_input if user_input is None else user_input
    return _read(state, rt, "free_turn", text)


def farewell_mid_process(state: Any, rt: Any, user_input: str) -> bool:
    """A goodbye mid-process asks the end-confirm, never closes (§5 row 7). True when it owns the rest of the turn head."""
    s = state
    if not _mid_process(s) or not _may_read(state, "free_turn"):
        return False
    reading = free_reading(state, rt, user_input)
    if s.case.in_progress and reading.has("works"):
        # „Veikia, valio, ačiū, viso gero" — the fix's answer AND the goodbye. The Case reads the
        # answer first and closes with the goodbye.
        rt.tracer.emit("decision", intent="farewell_mid_process", action="result_first")
        return False
    away = s.case.facts.get("_away_offer")
    if away not in (None, "callback", "register", "unanswered"):
        # #86: „Ar vis tiek registruoti meistrą?" — „Gerai, paskambinsiu, viso gero" answers it
        # (the call back); the Case reads it.
        return False
    from .case_rule import _OFFER_SETTLED

    offered = s.case.facts.get("_phone_work_offer")
    if offered not in (None, *_OFFER_SETTLED) and reading.kind != _K.FAREWELL:
        # „Nenoriu nieko spręsti" answering the phone-work offer is the
        # answer to THAT offer (the Case registers), not a wish to end the call.
        return False
    return bool(_dispatch(state, rt, "free_turn", reading))


def _wants_to_end(state: Any, rt: Any, reading: Reading) -> bool:
    """A goodbye or „I don't want to go on" mid-process."""
    s = state
    if reading.kind == _K.REFUSAL and reading.value != "stop":
        return False  # „dabar negaliu" is no wish to end: the Case's later / call-back path
    if s.case.awaiting == "later_agreed":
        # On the Case's homework question („ar tiks?") a farewell IS the
        # consent; the end-confirm must not intercept.
        return False
    if case_owes_ticket(s):
        # The Case has already said a technician is needed: the registration is what is left,
        # and it goes first. The Case escalates this turn.
        rt.tracer.emit("decision", intent="farewell_mid_process", action="ticket_first")
        return True
    if _goodbye_unsure(state, reading):
        from ..asked import caller_turn

        state.dialog.goodbye_unsure_at = caller_turn(state)
        state.turn.goodbye_unsure = True
        rt.tracer.emit("decision", intent="farewell_mid_process", action="not_heard")
        return True
    state.dialog.end_confirm_pending = True
    rt.tracer.emit("decision", intent="farewell_mid_process", action="confirm_end")
    return True


def _goodbye_unsure(state: Any, reading: Reading) -> bool:
    """„Likiu šau." in the middle of a fix: only the model hears a goodbye in it. Once, our
    question is said again; the same on the very next turn asks whether they want to end."""
    from ..asked import caller_turn

    return (
        reading.kind == _K.FAREWELL
        and reading.source == "llm"
        and state.case.in_progress
        and state.dialog.goodbye_unsure_at != caller_turn(state) - 1
    )


def _passes(state: Any, rt: Any, reading: Reading) -> bool:
    return False


def address_correction(state: Any, rt: Any, user_input: str) -> bool:
    """An identified caller names another address -> the confirm question (§5 row 10). True when it owns the rest of the turn head."""
    s = state
    if not s.identity.customer_id or s.closing.case_closed:
        return False
    reading = free_reading(state, rt, user_input)
    if reading.has("other_address") and not state.identity.reopen_confirm_utterance:
        # FIRST a confirmation question, only then
        # identification reopens — an STT garble no longer throws the call onto another address
        # without the caller's „taip".
        state.identity.reopen_confirm_utterance = reading.utterance
        state.identity.reopen_confirm_asked = False
        rt.tracer.emit("decision", intent="reopen_confirm", action="pending")
    return False


def _free_context(state: Any, rt: Any) -> dict[str, Any]:
    """What the free-turn readers need to tell another address (the registry streets, folded, and
    the identified address) and a question about the news told."""
    news = news_out(state)
    if not state.identity.customer_id:
        return {"identified": False, "news_out": news}
    from ...perceive.slots import _registry_streets_fold

    return {
        "identified": True,
        "current_address": str(state.identity.customer_address or ""),
        "streets": _registry_streets_fold(state, rt),
        "news_out": news,
    }


def free_turn_context(state: Any, rt: Any) -> dict[str, Any]:
    """The same, with the caller's own device the fix is about („telefonas jau veikia")."""
    from ...ledger import fixing_words

    return {**_free_context(state, rt), "fixing": fixing_words(state)}


def news_out(state: Any) -> bool:
    """News (an outage, a debt) has been told: a question about it is answered with the news."""
    from ...inform import is_news

    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    return bool(
        is_news(reason) and (state.diagnosis.news_delivered or state.diagnosis.outage_reported)
    )


# --- the name read-back and the caller's introduction ---------------------------------------------


def name_confirm_answer(state: Any, rt: Any, user_input: str) -> bool:
    """The answer to „Ar teisingai išgirdau — jūsų vardas X?" („išgirdau Giedris — Giedrius
    sakiau — malonu, Giedriau"). True when it owns the rest of
    the turn head. Read through the understanding layer (`name_confirm.py`)."""
    from .name_confirm import answer

    return answer(state, rt, user_input)


def mark_name_heard(state: Any) -> None:
    """The caller's name is settled THIS turn: this turn's reply opens with „Malonu, X!" — and
    only this one (#78: a welcome left unspoken came out turns later, at the ticket)."""
    state.identity.caller_name_heard = True
    state.identity.caller_name_heard_turn = state.dialog.turn_count


def name_welcome_due(state: Any) -> bool:
    """The welcome belongs to the turn the name was settled in."""
    return bool(
        state.identity.caller_name_heard
        and state.identity.caller_name_heard_turn == state.dialog.turn_count
    )


def take_stated_relation(state: Any, rt: Any) -> None:
    """The name question is over: a relation the caller said on their own goes on the record. The
    note is used up either way, so a later address never inherits it. The holder's own name wins:
    „skambinu dėl vaiko" from the holder makes them no family member of theirs."""
    from ...perceive.caller import holder_name_matches

    said = state.identity.stated_relation
    state.identity.stated_relation = None
    name = state.identity.caller_name
    named = name not in (None, "nenurodyta") and state.identity.customer_name
    if named and holder_name_matches(state, rt, name):
        return
    if said and state.identity.caller_relation in (None, "holder", "unknown"):
        state.identity.caller_relation = said
        rt.tracer.emit("decision", intent="holder_name", action="relation_known", relation=said)


def _clarify_if_not_holder(state: Any, rt: Any) -> None:
    """The name stands and is not the contract's — whose name it is in, as its own turn."""
    from ...perceive.caller import holder_name_matches

    take_stated_relation(state, rt)
    if state.identity.caller_relation not in ("holder", "unknown"):
        return  # they already said whose the contract is (family, tenant, helper)
    if state.identity.caller_name in (None, "nenurodyta"):
        return
    if holder_name_matches(state, rt, state.identity.caller_name):
        return
    state.identity.holder_clarify_open = True
    state.identity.holder_clarify_asked = False
    state.identity.holder_clarify_soft = False
    state.identity.holder_clarify_deferred = 0
    rt.tracer.emit("decision", intent="holder_name", action="mismatch_clarify", soft=False)


def _intro_open(s: Any) -> bool:
    return bool(s.identity.customer_id and s.identity.result_pending and not s.identity.caller_name)


def caller_intro(state: Any, rt: Any, user_input: str, *, heard_before: bool = False) -> bool:
    """The caller's answer to who is calling; the holder-name check (§5 row 8). True when it owns the rest of the turn head.

    The previous reply asked WHO is calling (the identification ladder's last rung): the name is
    recorded (for the RECORD) with the caller's relation; the deferred check result goes out in
    THIS turn's reply."""
    if not _intro_open(state):
        return False
    if not heard_before and not _may_read(state, "caller_name"):
        return False  # the caller's words answered another question
    reading = _read(state, rt, "caller_name", user_input)
    return bool(_dispatch(state, rt, "caller_name", reading))


def _intro_done(state: Any, rt: Any) -> bool:
    """The caller-name question got its answer: traced, closed, and a heard name said back."""
    from ..question import clear as _q_clear

    s = state
    rt.tracer.emit("caller_intro", name=s.identity.caller_name, relation=s.identity.caller_relation)
    _q_clear(state, rt, "caller_name")
    if s.identity.caller_name not in (None, "nenurodyta"):
        if s.identity.caller_relation in ("holder", "unknown"):
            from ...perceive.caller import holder_name_exact, holder_spelling

            # Only as the answer to our question: a name said before it is still read back — on
            # that turn the line was only just checked and there is no result to tell (#84).
            asked = state.turn.asked_out == "caller_name"
            own = not s.identity.name_confirm_holder
            if asked and own and holder_name_exact(state, s.identity.caller_name):
                # K8: the holder's own name needs no read-back. The caller may still object on
                # the next turn (`name_confirm.objected`).
                s.identity.caller_name = str(s.identity.customer_name).split()[0].capitalize()
                s.identity.name_exact_turn = len(s.intake.heard_utterances or [])
                s.identity.stated_relation = None
                mark_name_heard(state)
                rt.tracer.emit("decision", intent="caller_name", action="exact")
                return True

            spelled = holder_spelling(state, s.identity.caller_name)
            if spelled and spelled != s.identity.caller_name:
                # „Gedrus" was „Giedrius" — the caller said it, speech garbled it.
                rt.tracer.emit("caller_intro", name=spelled, heard=s.identity.caller_name)
                s.identity.caller_name = spelled
        # Any other heard name is said back — „Išgirdau — Roma. Ar
        # teisingai?" — and the caller corrects it there. Whose name the contract is in comes after.
        state.identity.name_confirm_open = True
        state.identity.name_confirm_asked = False
        rt.tracer.emit("decision", intent="caller_name", action="confirm_ask")
    else:
        take_stated_relation(state, rt)
    return True


def _intro_name(state: Any, rt: Any, reading: Reading) -> bool:
    """The name (or nothing readable as one): the bare NAME goes on the record, not the sentence."""
    from ...perceive.caller import holder_spelling

    s = state
    name = reading.part("name")
    said_holder = reading.part("holder")
    holder_name = holder_spelling(state, said_holder) if said_holder else None
    if holder_name:
        # „Tomo vardu ten sutartis": whose the contract is, not who is calling —
        # „O jūs pats — Tomas?" asks it.
        name = holder_name
        s.identity.name_confirm_holder = said_holder
    if name is None and not s.identity.caller_name_reasked:
        # Nothing readable as a name — ask once more instead of guessing.
        s.identity.caller_name_reasked = True
        rt.tracer.emit("caller_intro", name=None, reask=True)
        return True
    s.identity.caller_name = name or "nenurodyta"
    s.identity.caller_relation = (
        "unknown" if holder_name else (reading.part("relation") or "unknown")
    )
    return _intro_done(state, rt)


def _intro_no_name(state: Any, rt: Any, reading: Reading) -> bool:
    """Wait / consent-only replies are NOT a name („Taip.", „Laukiu, laukiu" were captured as
    names live): recorded as „nenurodyta", the call moves on."""
    state.identity.caller_name = "nenurodyta"
    state.identity.caller_relation = "unknown"
    return _intro_done(state, rt)


def _intro_other(state: Any, rt: Any, reading: Reading) -> bool:
    if reading.has("other_address"):
        # „Ne, aš skambinu dėl Žeimių 12-6" answers the ADDRESS, not the name question. The
        # address correction owns it.
        rt.tracer.emit("caller_intro", name=None, why="address")
        return False
    if reading.has("not_a_name"):
        return _intro_no_name(state, rt, reading)
    return _intro_name(state, rt, reading)


def _intro_refused(state: Any, rt: Any, reading: Reading) -> bool:
    if reading.value != "no_name":
        return False  # „nesu namuose" answers something else — never a name (N4)
    from ..question import clear as _q_clear

    # „Nesvarbu, koks mano vardas" — taken as that, not re-asked.
    state.identity.caller_name = "nenurodyta"
    state.identity.caller_relation = "unknown"
    take_stated_relation(state, rt)
    rt.tracer.emit("caller_intro", name="nenurodyta", relation="unknown", refused=True)
    _q_clear(state, rt, "caller_name")
    return True


def _intro_farewell(state: Any, rt: Any, reading: Reading) -> bool:
    """A goodbye names nobody: the question is closed, nothing is recorded as a name."""
    return _intro_done(state, rt)


def _intro_question(state: Any, rt: Any, reading: Reading) -> bool:
    """Off-script — the LLM answers; the ladder asks the name again next turn."""
    return False


# --- the expectations ----------------------------------------------------------------------------


def _anchor(state: Any) -> str:
    from ...dialog_utils import last_agent_question

    return last_agent_question(state) or state.dialog.last_question or ""


def _expectation(question_id: str, expects: str, refusals: list[str]):
    def build(state: Any, rt: Any) -> Expectation:
        context = _free_context(state, rt) if question_id in ("free_turn", "caller_name") else {}
        context["fixing"] = fixing_words(state)
        return Expectation(
            question_id=question_id,
            expects=expects,
            anchor=_anchor(state),
            refusals=refusals,
            use_llm=False,
            irreversible=_one_way(state, question_id),
            context=context,
        )

    return build


def _one_way(state: Any, question_id: str) -> list[AnswerKind]:
    """The answers that end the call or register: taken only on words that stand."""
    if question_id == "end_confirm":
        return [_K.YES, _K.FAREWELL, _K.REFUSAL]
    if question_id == "end_ticket_offer":
        return [_K.YES, _K.NO, _K.FAREWELL, _K.REFUSAL]
    if question_id == "free_turn" and not _mid_process(state):
        return [_K.FAREWELL]  # it closes an inform call; mid-process it is asked about first
    return []


QUESTIONS = [
    Question(
        id="end_confirm",
        owner="dialog",
        mixed=BY_KIND,
        is_open=lambda s: bool(
            s.dialog.end_confirm_pending
            and not s.dialog.end_ticket_offer
            and not s.closing.case_closed
        ),
        expectation=_expectation("end_confirm", "yes_no", ["stop"]),
        handlers={
            _K.YES: _end_confirmed,
            _K.NO: _end_resumed,
            _K.VALUE: _end_resumed,
            _K.QUESTION: _end_resumed,
            _K.REFUSAL: _end_confirmed,  # „Nebenoriu kalbėti" to „Ar tikrai baigti?" ends it
            _K.FAREWELL: _end_confirmed,
            _K.OTHER_ANSWER: _end_resumed,
            _K.UNCLEAR: _end_resumed,
        },
        replaces_perception=False,
        lazy=True,
    ),
    Question(
        id="end_ticket_offer",
        owner="dialog",
        mixed=BY_KIND,
        is_open=lambda s: bool(
            s.dialog.end_confirm_pending and s.dialog.end_ticket_offer and not s.closing.case_closed
        ),
        expectation=_expectation("end_ticket_offer", "yes_no", ["stop"]),
        handlers={
            _K.YES: _offer_register,
            _K.NO: _offer_declined,
            _K.VALUE: _offer_unclear,
            _K.QUESTION: _offer_unclear,
            _K.REFUSAL: _offer_refused,
            _K.FAREWELL: _offer_declined,
            _K.OTHER_ANSWER: _offer_unclear,
            _K.UNCLEAR: _offer_unclear,
        },
        replaces_perception=False,
        lazy=True,
    ),
    Question(
        id="reopen_confirm",
        owner="identify",
        mixed=BY_KIND,
        is_open=_reopen_open,
        expectation=_expectation("reopen_confirm", "yes_no_or_value", []),
        handlers={
            _K.YES: _reopen_yes,
            _K.NO: _reopen_no,
            _K.VALUE: _reopen_yes,  # the reply names the address itself
            _K.QUESTION: _reopen_unclear,
            _K.REFUSAL: _reopen_unclear,
            _K.FAREWELL: _reopen_unclear,
            _K.OTHER_ANSWER: _reopen_unclear,
            _K.UNCLEAR: _reopen_unclear,
        },
        replaces_perception=False,
        lazy=True,
    ),
    Question(
        id="caller_name",
        owner="identify",
        mixed=BY_KIND,
        is_open=_intro_open,
        expectation=_expectation("caller_name", "value", ["no_name", "cannot_now"]),
        handlers={
            _K.YES: _intro_no_name,
            _K.NO: _intro_name,  # no name in it: asked once more
            _K.VALUE: _intro_name,
            _K.QUESTION: _intro_question,
            _K.REFUSAL: _intro_refused,
            _K.FAREWELL: _intro_farewell,
            _K.OTHER_ANSWER: _intro_other,
            _K.UNCLEAR: _intro_name,
        },
        replaces_perception=False,
        lazy=True,
    ),
    Question(
        id="free_turn",
        owner="dialog",
        mixed=BY_KIND,
        standing=True,
        is_open=_mid_process,
        expectation=_expectation("free_turn", "open", ["stop", "cannot_now"]),
        handlers={
            _K.YES: _passes,
            _K.NO: _passes,
            _K.VALUE: _passes,
            _K.QUESTION: _passes,
            _K.REFUSAL: _wants_to_end,
            _K.FAREWELL: _wants_to_end,
            _K.OTHER_ANSWER: _passes,
            _K.UNCLEAR: _passes,
        },
        replaces_perception=False,
        lazy=True,
    ),
]


# The head families in §5 order.
GROUPS = (
    end_confirm_answer,
    reopen_confirm_answer,
    farewell_mid_process,
    caller_intro,
    address_correction,
)


def head_rule(group):
    """A policy rule for one head family: it runs on a caller turn nobody owns yet and
    never plans the turn itself."""

    def rule(state: Any, rt: Any) -> None:
        user_input = state.turn.user_input
        if not user_input or state.turn.head_owner:
            return None
        if state.ticket.stage in ("phone", "hours") and not caller_owed(state):
            return None
        if group(state, rt, user_input):
            state.turn.head_owner = group.__name__
        return None

    rule.__name__ = group.__name__
    return rule


def turn_head(state: Any, rt: Any, user_input: str) -> None:
    """The whole head in one call: the head families in order until one owns the turn. The
    contact dialogue's answers are not the head's (`ticket.plan` reads them)."""
    if not user_input:
        return
    if state.ticket.stage in ("phone", "hours") and not caller_owed(state):
        return
    for group in GROUPS:
        if group(state, rt, user_input):
            return
