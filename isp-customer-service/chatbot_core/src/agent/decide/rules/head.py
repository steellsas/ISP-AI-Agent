"""The turn head — the guard families that read the caller's answer to a pending
dialogue question before anything else acts (§5 rows 4-10).

They only change state: the end-confirm pending, the reopened identity, the committed
identity from an address offer, the captured caller name. The words for the turn come
from the families below them (the scripted ladder, the procedure, the narrator). The
first family that owns the head stops the others for this turn.
"""

from __future__ import annotations

from typing import Any

from ...closing import close_call
from ...contract import limits
from ...contract.locale import vocab, vocab_set
from ...dialog_utils import last_agent_question
from ...execute.ticket import request_ticket
from ...perceive.detectors import detect_farewell, detect_ticket_consent
from ...perceive.slots import (
    mentions_other_street,
    prefill_slots_from_text,
    short_address_part,
)
from ...trace import trace_note
from .identification import engine_resolve_from_slots, reopen_identification
from .ticket import caller_owed
from .ticket_legacy import ticket_capture


def case_owes_ticket(s: Any) -> bool:
    """The v2 Case has summed the fix up for a technician and nothing is registered yet —
    the call may not end before the registration."""
    return bool(
        s.case.fault and s.case.summarised and not s.ticket.ticket_id and not s.ticket.stage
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


def refuses_to_continue(text: str | None) -> bool:
    """„Nebenoriu", „nutraukite" — the caller does not WANT to go on (U3/U6). Not being able to
    right now („nesu namuose") is not refusing (U9)."""
    low = (text or "").lower()
    return any(m in low for m in vocab("refuse_to_continue"))


def end_confirm_answer(state: Any, rt: Any, user_input: str) -> bool:
    """The answer to the end-confirm question (§5 row 4). True when it owns the rest of the turn head."""
    s = state
    # (-1) Farewell mid-process is a signal to CLARIFY, never to close (policy
    # 2026-08-03): "viso gero" heard during identification / troubleshooting /
    # before the news gets ONE confirm question; only the confirmation ends the
    # call — through the outcome (registration when a strategy is active).

    if state.dialog.end_confirm_pending and not s.closing.case_closed:
        state.dialog.end_confirm_pending = False
        if s.case.in_progress and _says_it_works(user_input):
            # „Gedimo nebėra, viskas susitvarkė, ačiū" answering „Ar tikrai baigti?" / „Ar
            # užregistruoti?": the result comes first, as on the farewell itself — the Case reads
            # it and closes as solved (eval S9c, live call 2026-11-10: offered a ticket instead).
            state.dialog.end_ticket_offer = False
            rt.tracer.emit("decision", intent="end_confirm", action="result_first")
            return False
        if state.dialog.end_ticket_offer:
            # F-27: the answer to "register the fault?" — only a yes registers.
            answer = detect_ticket_consent(user_input)
            if (
                answer is None
                and not detect_farewell(user_input)
                and not state.dialog.end_ticket_offer_repeated
            ):
                # An unclear answer is not a no: asked once more before the call ends.
                state.dialog.end_ticket_offer_repeated = True
                state.dialog.end_confirm_pending = True
                rt.tracer.emit("decision", intent="end_ticket_offer", action="clarify")
                return True
            state.dialog.end_ticket_offer = False
            consent = answer == "yes"
            if consent and _case_can_escalate(s):
                request_ticket(state, rt, "klientas_nenori")
                rt.tracer.emit("decision", intent="end_ticket_offer", action="register")
            else:
                _end_declined(state, rt)
                rt.tracer.emit("decision", intent="end_ticket_offer", action="close")
            return True
        if detect_farewell(user_input) or detect_ticket_consent(user_input) == "yes":
            if _case_can_escalate(s):
                # The end is confirmed; registering is its own question (F-27).
                state.dialog.end_confirm_pending = True
                state.dialog.end_ticket_offer = True
                rt.tracer.emit("decision", intent="end_confirmed", action="offer_ticket")
                return True
            _end_declined(state, rt)
            rt.tracer.emit("decision", intent="end_confirmed", action="close")
        else:
            # Changed their mind — hold the walker THIS turn so a "ne, tęskime"
            # is not misrouted as a step answer; resume next turn.
            state.dialog.resume_hold_due = True
            state.dialog.resync_note = True  # C: re-anchor from the ledger, no improvising
            rt.tracer.emit("decision", intent="end_declined", action="resume")
        return True
    return False


def reopen_confirm_answer(state: Any, rt: Any, user_input: str) -> bool:
    """The answer to the address-change confirm question (§5 row 5). True when it owns the rest of the turn head."""
    s = state
    # A-2 (live 2026-09-07: "Taip taip dėl KITO adreso" was consumed by the
    # walker, and a later side-topic turn burned the question): the SAFETY
    # question's answer is read HERE — in the deterministic turn head, BEFORE
    # the solver/walker. One-owner principle: the last question asked owns
    # the turn. An unclear answer does NOT burn the question — one re-ask,
    # only then written off as "stay with the current address".
    if state.identity.reopen_confirm_utterance is not None and state.identity.reopen_confirm_asked:
        from ...perceive.detectors import DETECTORS
        from ..question import clear as _q_clear
        from .identification import _looks_like_address

        pending = state.identity.reopen_confirm_utterance
        verdict = DETECTORS["yes_no"](user_input)
        if verdict == "yes" or _looks_like_address(user_input):
            state.identity.reopen_confirm_utterance = None
            state.identity.reopen_confirm_asked = False
            _q_clear(state, rt, "reopen_confirm")
            rt.tracer.emit("decision", intent="reopen_confirm", action="confirmed")
            reopen_identification(state, rt, pending)
            # P1 (live 2026-09-07): the pending phrase often already yielded a
            # good address (conf 1.0) — the answer's STT garble ("Tildziai
            # 660-3") must not stomp it; the answer is read only when the
            # address is still missing.
            p = s.identity.profile
            if _looks_like_address(user_input) and not (p.street.value and p.house.value):
                prefill_slots_from_text(state, rt, user_input)  # the answer names it
            # A-2R (live 2026-09-07): the new address was usually ALREADY
            # heard (in the pending phrase "mano adresas Tilžės 60") —
            # identification continues RIGHT NOW: the engine tries resolve;
            # success = new customer, failure leaves the diagnosis note
            # (e.g. "which apartment?"), and the next question belongs to
            # identification, not the old analysis.
            if p.street.value and p.house.value:
                # The new address was already heard: it is checked back before it
                # identifies anyone (F-6).
                from .identification import ask_heard_address

                ask_heard_address(state, rt)
            return True
        state.dialog.resume_hold_due = True  # the answer belongs to THIS question, not the walker
        if verdict == "no":
            state.identity.reopen_confirm_utterance = None
            state.identity.reopen_confirm_asked = False
            _q_clear(state, rt, "reopen_confirm")
            rt.tracer.emit("decision", intent="reopen_confirm", action="declined")
        elif state.identity.reopen_confirm_asks < limits.get("reopen_confirm_max_asks"):
            state.identity.reopen_reask_due = True  # the scripted layer re-asks the question
            rt.tracer.emit("decision", intent="reopen_confirm", action="reask")
        else:
            state.identity.reopen_confirm_utterance = None
            state.identity.reopen_confirm_asked = False
            _q_clear(state, rt, "reopen_confirm")
            rt.tracer.emit("decision", intent="reopen_confirm", action="declined_unclear")
        return True
    return False


def farewell_mid_process(state: Any, rt: Any, user_input: str) -> bool:
    """A goodbye mid-process asks the end-confirm, never closes (§5 row 7). True when it owns the rest of the turn head."""
    s = state
    mid_process = not s.closing.case_closed and (
        not s.identity.customer_id
        or s.case.in_progress  # wave 6: the v2 Case is the one that is mid-fix now
        or bool(s.ticket.stage)  # a registration has been started and is not finished
        or state.identity.result_pending
        or (
            bool(s.diagnosis.verdicts)
            and not (state.diagnosis.news_delivered or s.diagnosis.outage_reported)
        )
    )
    if mid_process and s.case.in_progress and _says_it_works(user_input):
        # „Veikia, valio, ačiū, viso gero" — the fix's answer AND the goodbye. The Case reads
        # the answer first and closes with the goodbye; asking „Ar tikrai baigti? Gedimo dar
        # neišsprendėme" told a caller whose internet had just come back that it had not
        # (live 2026-10-13).
        rt.tracer.emit("decision", intent="farewell_mid_process", action="result_first")
        return False
    away = s.case.facts.get("_away_offer")
    if mid_process and away not in (None, "callback", "register"):
        # #86: „Ar vis tiek registruoti meistrą?" — „Gerai, paskambinsiu, viso gero" answers it
        # (the call back); the Case reads it.
        return False
    offered = s.case.facts.get("_phone_work_offer")
    if (
        mid_process
        and offered not in (None, "accepted", "declined")
        and not detect_farewell(user_input)
    ):
        # #86 (live 2026-11-23): „Meistrą užregistruosiu — bet gal pirma patikrinkime lemputes?"
        # answered „Nenoriu nieko spręsti" is the answer to THAT offer (the Case registers),
        # not a wish to end the call („Ar tikrai norite baigti pokalbį?").
        return False
    if mid_process and (detect_farewell(user_input) or refuses_to_continue(user_input)):
        # F1 (live 2026-09-09: "Gerai, sutariam, viso gero" answering the
        # HOMEWORK consent got "Ar tikrai norite baigti?" twice): on the Case's
        # homework question („ar tiks?") a farewell IS the consent; the end-confirm
        # must not intercept (wave 10).
        if s.case.awaiting != "later_agreed":
            if case_owes_ticket(s):
                # The Case has already said a technician is needed: a goodbye now does not
                # need „Ar tikrai norite baigti?" — the registration is what is left, and it
                # goes first (live 2026-10-07: the router was summed up, „Sutariam, viskas
                # ačiū" ended the call, and nobody was sent). The Case escalates this turn.
                rt.tracer.emit("decision", intent="farewell_mid_process", action="ticket_first")
                return True
            state.dialog.end_confirm_pending = True
            rt.tracer.emit("decision", intent="farewell_mid_process", action="confirm_end")
            return True
    return False


def _names_another_address(state: Any, rt: Any, user_input: str) -> bool:
    from ...perceive.detectors import detect_address_correction
    from ...perceive.slots import mentions_other_street

    return detect_address_correction(user_input) or mentions_other_street(state, rt, user_input)


def _says_it_works(user_input: str | None) -> bool:
    """„Veikia" in a statement (not in a question)."""
    from ...perceive.detectors import says_it_works

    return says_it_works(user_input)


def name_confirm_answer(state: Any, rt: Any, user_input: str) -> bool:
    """The answer to „Ar teisingai išgirdau — jūsų vardas X?" (Andrius, 2026-10-14:
    „išgirdau Giedris — Giedrius sakiau — malonu, Giedriau")."""
    s = state
    if not (s.identity.name_confirm_open and s.identity.name_confirm_asked):
        return False
    from ...perceive.caller import extract_caller_name, holder_spelling
    from ...perceive.detectors import detect_yes_no
    from ...resolution import Outcome

    s.identity.name_confirm_open = False
    s.identity.name_confirm_asked = False
    from ..question import clear as _q_clear

    _q_clear(state, rt, "name_confirm")
    state.turn.ident_answer = True  # not an answer to the Case
    from ...perceive.caller import detect_caller_relation

    relation = detect_caller_relation(user_input)
    if relation in ("family", "tenant", "helper", "other"):
        # „Žmonos vardu sutartis" — the name stands, and the contract question is answered
        # before it was asked.
        s.identity.caller_relation = relation
        mark_name_heard(state)
        rt.tracer.emit("decision", intent="caller_name", action="confirmed", relation=relation)
        return True
    from ...perceive.detectors import is_real_question

    low = user_input.lower()
    if any(m in low for m in vocab("caller_name_refused")):
        # #78 (live 2026-11-20: „Ne, aš tiesiog nesakysiu" became the name „Nezakysiu"): the
        # caller will not say it — taken as that, the call goes on.
        s.identity.caller_name = "nenurodyta"
        s.identity.caller_relation = "unknown"
        rt.tracer.emit("decision", intent="caller_name", action="refused")
        return True
    asking = is_real_question(user_input)
    answer = detect_yes_no(user_input)
    names_self = any(m in low for m in vocab("caller_own_name_markers"))
    tokens = [t.strip(".,!?") for t in low.split() if t.strip(".,!?")]
    yes_like = tuple(vocab("name_check_yes_like"))
    if answer is None and tokens and len(tokens) <= 2 and not asking:
        # „Teiks." is speech's „tiks" — a yes, not a new name (#85). The first word is enough:
        # „Teikti sengą." („tinka, teisingai") became the name „Teikti" (live 2026-11-24).
        if tokens[0].startswith(yes_like):
            answer = Outcome.YES
    # A correction is a name given AS one: after „ne", with „mano vardas", or the reply is the
    # name alone. „Taip. Visingai žiūrėtum." confirms — its stray word is no new name (#78).
    correcting = not asking and (
        answer is Outcome.NO or names_self or (answer is not Outcome.YES and len(tokens) <= 2)
    )
    corrected = extract_caller_name(user_input) if correcting else None
    if corrected and corrected.lower().startswith(yes_like):
        corrected = None  # a misheard „tinka / teisingai" is never the name
    if corrected and corrected.lower() != (s.identity.caller_name or "").lower():
        s.identity.caller_name = holder_spelling(state, corrected) or corrected
        mark_name_heard(state)
        rt.tracer.emit("decision", intent="caller_name", action="corrected", value=corrected)
        _clarify_if_not_holder(state, rt)
        return True
    if answer is Outcome.NO and not asking:
        # „Ne" and no name in it — ask the name again (the ladder does).
        s.identity.caller_name = None
        s.identity.caller_name_reasked = True
        rt.tracer.emit("decision", intent="caller_name", action="confirm_denied")
        return True
    if answer is not Outcome.YES:
        # Not an answer to it („O ar šitas skambutis kainuos?", eval S1v): nobody objected to
        # the name — it stands, and the turn goes on to what they did say.
        state.turn.ident_answer = False
        rt.tracer.emit("decision", intent="caller_name", action="confirm_passed")
        _clarify_if_not_holder(state, rt)
        return False
    mark_name_heard(state)
    rt.tracer.emit(
        "decision", intent="caller_name", action="confirmed", value=s.identity.caller_name
    )
    _clarify_if_not_holder(state, rt)
    return True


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


def _clarify_if_not_holder(state: Any, rt: Any) -> None:
    """The name stands and is not the contract's — whose name it is in, as its own turn."""
    from ...perceive.caller import holder_name_matches

    if state.identity.caller_relation not in ("holder", "unknown"):
        return  # they already said whose the contract is (family, tenant, helper)
    if state.identity.caller_name in (None, "nenurodyta"):
        return
    if holder_name_matches(state, rt, state.identity.caller_name):
        return
    state.identity.holder_clarify_open = True
    state.identity.holder_clarify_asked = False
    state.identity.holder_clarify_soft = False
    rt.tracer.emit("decision", intent="holder_name", action="mismatch_clarify", soft=False)


def caller_intro(state: Any, rt: Any, user_input: str) -> bool:
    """The caller's answer to who is calling; the holder-name check (§5 row 8). True when it owns the rest of the turn head."""
    s = state
    # (0) Caller-intro capture: the previous reply asked WHO is calling (the
    # identification ladder's last rung) — record the answer verbatim (for the
    # RECORD, 5d rule) + a keyword relation read. The deferred check result goes
    # out in THIS turn's reply (see the RESULT facts directive).
    if s.identity.customer_id and state.identity.result_pending and not s.identity.caller_name:
        from ...perceive.caller import detect_caller_relation
        from ...perceive.detectors import detect_farewell, is_real_question

        # Live 2026-09-17: „Nesvarbu, koks mano vardas" — the caller will not say it.
        # Taken as that, not re-asked; the call goes on.
        low_intro = user_input.lower()
        if any(m in low_intro for m in vocab("caller_name_refused")):
            s.identity.caller_name = "nenurodyta"
            s.identity.caller_relation = "unknown"
            rt.tracer.emit("caller_intro", name="nenurodyta", relation="unknown", refused=True)
            from ..question import clear as _q_clear_refused

            _q_clear_refused(state, rt, "caller_name")
            return True
        # Question by WORDS only — STT sticks "?" onto rising intonation
        # ("Tomas? Ne, mano vardas Tomas…" is the ANSWER, not a question).
        names_self = any(m in low_intro for m in vocab("caller_own_name_markers"))
        if not names_self and _names_another_address(state, rt, user_input):
            # „Ne, aš skambinu dėl Žeimių 12-6" answers the ADDRESS, not the name question (live
            # 2026-11-10: „jūsų vardas Žeimių?"). The address correction owns it.
            rt.tracer.emit("caller_intro", name=None, why="address")
            return False
        if is_real_question(user_input) and not names_self:
            # off-script — the LLM answers; the ladder re-asks next turn. But „Mano vardas —
            # koks jūsų vardas? Mano vardas — Andrius" GIVES the name (live 2026-10-09: the
            # name was skipped, and the next sentence „Nesunamosiu" became the name; N4).
            return
        from ...perceive.detectors import detect_cannot_now

        if detect_cannot_now(user_input) and not names_self:
            return  # „nesu namuose" answers something else — never a name (N4)
        if not detect_farewell(user_input):
            # Wait/consent-only replies are NOT a name ("Taip.", "Laukiu, laukiu"
            # were captured as names live) — record "nenurodyta" and move on.
            tokens = [t.strip(".,!?") for t in user_input.lower().split()]
            if tokens and all(t in vocab_set("not_a_name") for t in tokens if t):
                s.identity.caller_name = "nenurodyta"
                s.identity.caller_relation = "unknown"
            else:
                # The bare NAME, not the sentence — "Taip. Mano vardas Andrius.
                # Taip, aš sutartį sudaręs asmuo." went on the ticket verbatim.
                from ...perceive.caller import extract_caller_name, holder_said, holder_spelling

                # Live 2026-09-17: „Po anas mano vardas." went on the record and into
                # „Malonu, Po anas mano vardas!" — no readable name is "nenurodyta".
                name = extract_caller_name(user_input)
                said_holder = holder_said(user_input) if not names_self else None
                holder_name = holder_spelling(state, said_holder) if said_holder else None
                if holder_name:
                    # „Tomo vardu ten sutartis" (live 2026-11-24 → „Išgirdau — Ten"): whose the
                    # contract is, not who is calling — „O jūs pats — Tomas?" asks it.
                    name = holder_name
                    s.identity.name_confirm_holder = said_holder
                if name is None and not s.identity.caller_name_reasked:
                    # Nothing readable as a name — ask once more instead of guessing
                    # (Andrius, 2026-10-12: patikslinti, ne spėti).
                    s.identity.caller_name_reasked = True
                    rt.tracer.emit("caller_intro", name=None, reask=True)
                    return True
                s.identity.caller_name = name or "nenurodyta"
                s.identity.caller_relation = detect_caller_relation(user_input)
                if holder_name:
                    s.identity.caller_relation = "unknown"  # „O jūs pats — Tomas?" settles it
                # Phrasebook (reference dialogue, 2026-09-03): the caller JUST introduced
                # themselves — the next reply opens with a warm acceptance
                # („Malonu, Tomai") instead of a dry „Supratau — X". One-shot — said once the
                # name is confirmed (#78: every heard name is said back first).
            rt.tracer.emit(
                "caller_intro", name=s.identity.caller_name, relation=s.identity.caller_relation
            )
            # B-wave registry: the caller-name question just got its answer.
            from ..question import clear as _q_clear

            _q_clear(state, rt, "caller_name")
            # №4 (reference dialogue 2026-09-03): the caller claims to be the HOLDER,
            # but the name does not match the DB contract name — one polite
            # clarification WITHOUT saying the DB name (privacy boundary). Fuzzy: for
            # STT garbling („Andrijus" ~ „Andrius") a 4-letter prefix match is enough.
            # Wave 6 (Andrius 2026-10-01): *„pasimetė vardo patikslinimas"* — ir tada, kai
            # klientas NESAKO, kad sutartis jo. Vardas nesutampa su sutarties vardu — to
            # užtenka vienam mandagiam patikslinimui; jo nereikia tik tada, kai klientas jau
            # pats pasakė, kas jis (šeimos narys, nuomininkas, pagalbininkas, „ne aš").
            if s.identity.caller_name not in (None, "nenurodyta"):
                if s.identity.caller_relation in ("holder", "unknown"):
                    from ...perceive.caller import holder_spelling

                    spelled = holder_spelling(state, s.identity.caller_name)
                    if spelled and spelled != s.identity.caller_name:
                        # „Gedrus" was „Giedrius" — the caller said it, speech garbled it.
                        rt.tracer.emit("caller_intro", name=spelled, heard=s.identity.caller_name)
                        s.identity.caller_name = spelled
                # #78 (Andrius, live 2026-11-20: „Roma" became the holder's „Tomas" unasked):
                # the heard name is ALWAYS said back — „Išgirdau — Roma. Ar teisingai?" — and the
                # caller corrects it there. Whose name the contract is in comes after (2026-10-14).
                state.identity.name_confirm_open = True
                state.identity.name_confirm_asked = False
                rt.tracer.emit("decision", intent="caller_name", action="confirm_ask")
        return True
    return False


def unidentified_address(state: Any, rt: Any, user_input: str) -> bool:
    """The reply to the address offer / a dictated address commits the identity (§5 row 9). True when it owns the rest of the turn head."""
    s = state
    if not s.identity.customer_id:
        from .identification import ask_heard_address, heard_confirm_open

        q = (last_agent_question(state) or "").lower()
        heard_open = heard_confirm_open(state)
        if heard_open or any(m in q for m in vocab("address_offer_question")):
            from ...perceive.detectors import detect_address_confirm

            verdict = detect_address_confirm(user_input)
            if heard_open and _heard_confirm_answer(state, rt, verdict):
                return True
            if (
                verdict == "yes"
                and s.identity.phone_candidate
                and s.identity.phone_candidate.get("street")
            ):
                # Clean YES to the phone-address OFFER: the ENGINE commits the
                # identity from the candidate parts right now (the model's own
                # resolve-then-narrate path kept relapsing into confirm rounds
                # and skipping the caller question — observed live). The scripted
                # ladder reply asks WHO is calling next.
                c = s.identity.phone_candidate
                p = s.identity.profile
                from ...slots import SlotStatus

                p.street.propose(c["street"], 1.0, SlotStatus.HEARD)
                p.house.propose(str(c.get("house") or ""), 1.0, SlotStatus.HEARD)
                if c.get("apartment"):
                    p.apartment.propose(str(c["apartment"]), 1.0, SlotStatus.HEARD)
                if c.get("city"):
                    p.city.propose(str(c["city"]), 1.0, SlotStatus.HEARD)
                if engine_resolve_from_slots(state, rt):
                    # An explicit yes to "Ar skambinate dėl…" — the address is confirmed.
                    state.identity.address_confirmed = True
                    rt.tracer.emit("decision", intent="address_confirm", action="offer_confirmed")
                    state.identity.just_identified = True
                    from ...identification import ask_caller

                    if ask_caller() and not s.identity.caller_name:
                        state.identity.result_pending = True
                return True
            if verdict == "yes":
                # A-2R-b (2026-09-07): a "taip" to an address confirm WITHOUT
                # a phone candidate (e.g. after reopen, address heard in the
                # slots) — the engine commits from the slots; a block of
                # flats leaves the apartment note.
                p_y = s.identity.profile
                if p_y.street.value and p_y.house.value:
                    rt.tracer.emit("decision", intent="address_confirm", action="heard_confirmed")
                    if engine_resolve_from_slots(state, rt):
                        state.identity.address_confirmed = True
                        state.identity.just_identified = True
                        from ...identification import ask_caller

                        if ask_caller() and not s.identity.caller_name:
                            state.identity.result_pending = True
                    return True
            if verdict != "yes":
                # Direct accept (arc v3.1): the caller DICTATED a full other address
                # in this very turn (NLU heard street+house clearly) — the ENGINE
                # resolves + diagnoses it RIGHT NOW (asking the model to call the
                # tool proved unreliable: it narrated "patikrinsiu" without acting,
                # then relapsed into a redundant confirm round). The reply then
                # echoes the address and continues per the identification ladder.
                p = state.identity.profile
                # Street/city inherit from the OFFERED address when the correction
                # names only the house/flat ("Ne, dėl 60 buto 3" — same street;
                # observed live: the engine path did not fire without this).
                if not p.street.value and p.house.value and s.identity.phone_candidate:
                    from ...slots import SlotStatus

                    if s.identity.phone_candidate.get("street"):
                        p.street.propose(
                            s.identity.phone_candidate["street"], 0.9, SlotStatus.HEARD
                        )
                    if not p.city.value and s.identity.phone_candidate.get("city"):
                        p.city.propose(
                            str(s.identity.phone_candidate["city"]), 0.9, SlotStatus.HEARD
                        )
                if p.street.value and p.house.value:
                    if not ask_heard_address(state, rt):
                        state.turn.address_confirm_note = (
                            "- KLIENTAS PASAKĖ KITĄ ADRESĄ, bet jo patikrinti "
                            "nepavyko (žr. HEARD ADDRESS) — patikslink trūkstamą "
                            "dalį arba paprašyk pakartoti."
                        )
                elif verdict is None and s.identity.phone_candidate and not heard_open:
                    # Neither yes nor no, and no other address heard („Tad svarbiausiai",
                    # „Šįryt dingo, po audros"): the question was yes/no, so it is asked AGAIN
                    # as yes/no. An open „dėl kokio adreso?" made the caller dictate an
                    # address we already had (live 2026-10-07; wave 10, V7).
                    asked = last_agent_question(state) or ""
                    state.turn.address_confirm_note = (
                        "- ATSAKYMAS NEAIŠKUS: klientas nei patvirtino, nei paneigė pasiūlyto "
                        "adreso. Trumpai atsiliepk į tai, ką pasakė, ir PAKARTOK TĄ PATĮ "
                        f"taip/ne klausimą su tuo pačiu adresu: „{asked}“. NEklausk "
                        "„dėl kokio adreso skambinate?“."
                    )
                    trace_note(
                        rt.tracer,
                        state,
                        "address_confirm",
                        "offer answer unclear; re-ask the same yes/no",
                        level="warn",
                    )
                elif verdict == "no" and s.identity.phone_candidate and not heard_open:
                    # „Ne." / „Ne dėl šio adreso" and no other address in it: the engine asks
                    # which one (live 2026-11-23: the same address was offered again).
                    state.turn.address_offer_declined = True
                    rt.tracer.emit("decision", intent="address_confirm", action="declined")
                else:
                    state.turn.address_confirm_note = (
                        "- ADRESAS NEPATVIRTINTAS: kliento atsakymas AIŠKIAI "
                        "nepatvirtino pasiūlyto adreso (girdisi neigimas ar "
                        "neaiškumas). NEpatvirtink pasiūlyto adreso. "
                        "Jei klientas įvardijo KITĄ adresą (žr. HEARD ADDRESS) — "
                        "naudok TĄ. Kitu atveju mandagiai perklausk: „Atsiprašau, "
                        "nesupratau — dėl kokio adreso skambinate?“"
                    )
                    trace_note(
                        rt.tracer,
                        state,
                        "address_confirm",
                        f"offer not confirmed (verdict={verdict}); veto commit",
                        level="warn",
                    )
        else:
            # arc v3.2 (eval I2 2026-08-27, after the prompt-prefix rework): the
            # caller dictated or CORRECTED the address ("Ai, atsiprašau — 29
            # namas") and the model either answered "Radau…" for a NONEXISTENT
            # house without calling the tool, or relapsed into a confirm round.
            # Same rule as the offer path: clearly heard street+house AND a
            # digit in THIS utterance (an address part was just said) -> the
            # ENGINE resolves right now; a failed resolve leaves the per-level
            # diagnosis note (namo 39 nerandu, yra 29/31) for the narrator.
            import re as _re

            p = s.identity.profile
            if (
                s.intake.anamnesis_asked  # the address ladder is live (not the opener)
                and p.street.value
                and p.house.value
                and (_re.search(r"\d", user_input or "") or state.turn.address_found)
                # Waiting for the account code: its digits are the code, not the address —
                # only a dictation with a street in it is an address again.
                and not (
                    state.identity.account_code_mode
                    and not (state.turn.address_reading or {}).get("street")
                    and not short_address_part(state, user_input)
                )
            ):
                if ask_heard_address(state, rt):
                    return True
        return True
    return False


def _heard_confirm_answer(state: Any, rt: Any, verdict: str | None) -> bool:
    """The answer to „Ar teisingai supratau — <adresas>?". True when it owns the turn; a
    clean yes is left to the commit below.

    A correction („ne, butas 25", „5-2") replaces only the numbers it names and the new
    address is checked again; an unclear answer keeps everything and asks again; after
    `address_confirm_max_asks` unclear answers the account code is offered."""
    from ..question import register as _q_register
    from .identification import (
        HEARD_CONFIRM,
        ask_heard_address,
        forget_heard_numbers,
        says_other_numbers,
    )

    s = state
    if verdict == "no" or says_other_numbers(state):
        forget_heard_numbers(state, rt)
        p = s.identity.profile
        if not (p.street.value and p.house.value and ask_heard_address(state, rt)):
            # The confirm is over: what follows is the address again, not a yes or no.
            _q_register(state, rt, "ident", "address_ask")
            if not (state.turn.address_reading or {}).get("anchored"):
                state.identity.heard_confirm_due = "again"  # nothing new was said: ask anew
        return True
    if verdict == "yes":
        state.identity.heard_confirm_due = None
        state.identity.heard_confirm_asks = 0
        return False
    asks = state.identity.heard_confirm_asks + 1
    state.identity.heard_confirm_asks = asks
    if asks >= limits.get("address_confirm_max_asks"):
        state.identity.heard_confirm_due = "give_up"
        state.identity.account_code_mode = True
        state.identity.account_code_grace_turns = 0
        _q_register(state, rt, "ident", "account_code")
        rt.tracer.emit("decision", intent="address_heard", action="give_up", asks=asks)
        return True
    state.identity.heard_confirm_due = "reask"
    _q_register(state, rt, "ident", HEARD_CONFIRM, address=state.identity.heard_address)
    rt.tracer.emit("decision", intent="address_heard", action="reask", asks=asks)
    return True


def address_correction(state: Any, rt: Any, user_input: str) -> bool:
    """An identified caller names another address -> the confirm question (§5 row 10). True when it owns the rest of the turn head."""
    s = state
    if s.identity.customer_id and not s.closing.case_closed:
        from ...perceive.detectors import detect_address_correction

        if (
            detect_address_correction(user_input) or mentions_other_street(state, rt, user_input)
        ) and not state.identity.reopen_confirm_utterance:
            # Reference dialogue №3 (2026-09-03): FIRST a confirmation question, only
            # then identification reopens — an STT garble no longer throws the call
            # onto another address without the caller's „taip".
            state.identity.reopen_confirm_utterance = user_input
            state.identity.reopen_confirm_asked = False
            rt.tracer.emit("decision", intent="reopen_confirm", action="pending")
    return False


# The head families in §5 order.
GROUPS = (
    end_confirm_answer,
    reopen_confirm_answer,
    farewell_mid_process,
    caller_intro,
    unidentified_address,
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
    """The whole head in one call: the contact-dialogue capture, or the head families
    in order until one owns the turn."""
    if not user_input:
        return
    if state.ticket.stage in ("phone", "hours") and not caller_owed(state):
        ticket_capture(state, rt, user_input)
        return
    for group in GROUPS:
        if group(state, rt, user_input):
            return
