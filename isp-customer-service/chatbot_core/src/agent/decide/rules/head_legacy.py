"""The turn head's guard families read from the text — the legacy path (`UNDERSTANDING=legacy`),
unchanged in reading until N4. The layer path is `head.py`."""

from __future__ import annotations

from typing import Any

from ...contract import limits
from ...contract.locale import vocab, vocab_set
from ...execute.ticket import request_ticket
from ...perceive.detectors import detect_farewell, detect_ticket_consent, refuses_to_continue
from ...perceive.slots import (
    mentions_other_street,
    prefill_slots_from_text,
)
from .head import _case_can_escalate, _end_declined, case_owes_ticket
from .identification import reopen_identification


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
    """The answer to the address-change confirm question (§5 row 3.4). True when it owns the
    rest of the turn head; a yes reopens identification and leaves the turn to the phase."""
    s = state
    # A-2 (live 2026-09-07: "Taip taip dėl KITO adreso" was consumed by the
    # walker, and a later side-topic turn burned the question): the SAFETY
    # question's answer is read HERE — in the deterministic turn head, BEFORE
    # the solver/walker. One-owner principle: the last question asked owns
    # the turn. An unclear answer does NOT burn the question — one re-ask,
    # only then written off as "stay with the current address".
    if state.identity.reopen_confirm_utterance is not None and state.identity.reopen_confirm_asked:
        from ...perceive.detectors import DETECTORS
        from ...understanding.rules.free import looks_like_address as _looks_like_address
        from ..question import clear as _q_clear

        pending = state.identity.reopen_confirm_utterance
        verdict = DETECTORS["yes_no"](user_input)
        if verdict == "yes" or _looks_like_address(user_input):
            state.identity.reopen_confirm_utterance = None
            state.identity.reopen_confirm_asked = False
            _q_clear(state, rt, "reopen_confirm")
            rt.tracer.emit("decision", intent="reopen_confirm", action="confirmed")
            reopen_identification(state, rt, pending)
            # The pending phrase often already yielded a good address — the answer's STT
            # garble ("Tildziai 660-3") must not stomp it; the answer is read only when
            # the address is still missing.
            p = s.identity.profile
            if _looks_like_address(user_input) and not (p.street.value and p.house.value):
                prefill_slots_from_text(state, rt, user_input)  # the answer names it
            # The identify phase (next policy row) takes this very turn: it checks the new
            # address with the registry and asks its one confirmation or the missing part.
            return False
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


def name_in_answer(heard: str) -> tuple[str | None, bool]:
    """The name in the answer to the holder clarification, and whether the caller gives it as
    their own (`intake._apply_caller_relation`)."""
    from ...contract.locale import vocab
    from ...perceive.caller import extract_caller_name

    own = any(m in heard.lower() for m in vocab("caller_own_name_markers"))
    return extract_caller_name(heard), own
