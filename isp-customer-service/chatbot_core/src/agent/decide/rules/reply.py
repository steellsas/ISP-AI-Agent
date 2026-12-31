"""The scripted reply layer — the engine-composed words of a turn, in their precedence
order: the callback goodbye, the holder-name clarify, the address info, the
address-change confirm, the contact dialogue, the side-topic
frame, the evidence conflict clarify, the end-confirm, the escalate clarify, the bare
"ne" clarify, the identification ladder, the inform wrap-up, the caller-name question
and the inform news (§5 rows 5-15, the words of the families whose state the turn
head and the procedure set).

The narrator's turn calls it after the procedure has moved (the node calls the rule);
a phrase plan is spoken as it is, a directive plan leaves the words to the LLM.
"""

from __future__ import annotations

from typing import Any

from ...contract import limits
from ...contract.locale import phrase_or
from ...faults import verdict_flag
from ...understanding import guard
from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import Question
from ..plan import Action, Say, TurnPlan

_K = AnswerKind


def reply_plan(state: Any, rt: Any, user_input: str | None) -> TurnPlan | None:
    """Deterministic identification-ladder replies (2026-07-31, IDENTIFICATION
    ONLY): the mechanical turns are COMPOSED by the engine from the phrases in
    identification.yaml — the LLM repeatedly reordered or skipped them (promised
    a check without the result, relapsed into confirm rounds, skipped the caller
    question, captured 'Taip.' as a name). An off-script caller turn (a question)
    returns None so the LLM answers it; the ladder resumes next turn. Solving and
    free dialogue never come here."""
    from ...dialog_utils import anchor_text
    from .identification import _problem_gate_reply
    from .ticket import ticket_question_turn

    s = state
    # P-C (2026-09-08): the walker's 'callback' terminal just closed the case
    # (homework agreed) — the goodbye is scripted, warm and deterministic.
    if state.closing.callback_goodbye_due:
        state.closing.callback_goodbye_due = False
        from ...contract.locale import phrase as _cb_phrase

        return _words("dialog.callback_goodbye", _cb_phrase("identification.callback_goodbye"))
    if state.closing.declined_goodbye_due:
        # The confirmed end of an unfinished call is scripted: what is left, how to come back.
        from ...contract.locale import phrase as _end_phrase

        key, state.closing.declined_goodbye_due = state.closing.declined_goodbye_due, None
        return _words("dialog.declined_goodbye", _end_phrase(key))
    if s.closing.case_closed:
        if s.closing.is_complete:
            # The call ends this turn: the goodbye is said — always, by the engine (Andrius
            # 2026-10-20: live, the caller's „viso gero" cut „Ar dar kuo galiu padėti?", the
            # narrator re-asked it as told, and the line went down without a goodbye). A
            # question the caller did not hear is not asked any more.
            from ...contract.locale import phrase as _bye

            state.voice.unheard_question = None
            state.voice.undelivered_tail = None
            return _words("closing.closed_this_turn", _bye("identification.goodbye"))
        return _plan("closing.closed_this_turn", None, directive=True)
    from ...contract.locale import phrase
    from ...identification import caller_question

    # Address CHANGE confirmation (reference dialogue №3, Andrius 2026-09-03): a
    # caller's mention of another address after identification NO longer switches
    # at once — first one confirmation question; „taip" (or a clear new address)
    # reopens identification, any other answer — we stay with the current one.
    # №4 (reference dialogue 2026-09-03): the caller claims to be the holder under
    # another name — a SCRIPTED clarification (live, the narrator overrode the note
    # and confirmed „Jūs, Petrai, esate savininkas"; the privacy rule is too
    # important to improvise). The DB name is NOT in the phrase; the answer next
    # turn updates the relation (prefill).
    # … but NOT on a turn where the caller just contradicted us or asked something. Live
    # 2026-09-29 (debt): „Bet aš sumokėjau" was answered with „Sutartis registruota kitu vardu
    # — gal šeimos nario?" The dispute is what the caller is waiting for; the clarification
    # keeps until a turn that is not about something else.
    # Before the result (D-23, T28) the clarification is part of the identification: only a
    # question waits for it, and only `holder_clarify_defer_max` turns.
    _turn_type = str((getattr(state.turn, "understanding", None) or {}).get("type") or "")
    if state.identity.name_confirm_open and not state.identity.name_confirm_asked:
        return _name_confirm_plan(state, rt)
    holder_waits = False
    if state.identity.holder_clarify_open and not state.identity.holder_clarify_asked:
        before_result = state.identity.result_pending
        waits_for = ("question",) if before_result else ("contradiction", "question")
        holder_waits = _turn_type in waits_for and (
            not before_result
            or state.identity.holder_clarify_deferred < limits.get("holder_clarify_defer_max")
        )
        if holder_waits:
            state.identity.holder_clarify_deferred += 1
            rt.tracer.emit("decision", intent="holder_name", action="clarify_deferred")
    if (
        state.identity.holder_clarify_open
        and not state.identity.holder_clarify_asked
        and not holder_waits
    ):
        state.identity.holder_clarify_asked = True
        from ..question import register as _q_register

        _q_register(state, rt, "ident", "holder_clarify")
        rt.tracer.emit("decision", intent="holder_name", action="clarify_ask")
        return _words(
            "identification.holder_clarify", phrase("identification.holder_mismatch_clarify")
        )
    # A-2b (Andrius 2026-09-07, live: "negaliu pasakyti, dėl kokio adreso"):
    # the caller ASKS which address the call is about — the CONFIRMED address
    # is not a secret; on the contrary, this is how the caller catches our
    # mistake. Deterministic scripted answer, never the LLM's whim; the
    # phrase itself invites a correction.
    if _asks_which_address(state, rt, user_input):
        if (
            s.identity.customer_id
            and state.identity.just_identified
            and state.identity.result_pending
            and not s.identity.caller_name
        ):
            # #85 (live 2026-11-23): „Taip, dėl šio adreso, iš kur žinot?" confirmed the address
            # AND asked how we knew. The answer took the turn, the name question was never
            # asked, and the next sentence („Taip, dėl V. 29 Šiauliai") became the name.
            # The answer and the name question go out together.
            state.identity.just_identified = False
            from ..question import register as _q_register

            _q_register(state, rt, "ident", "caller_name")
            rt.tracer.emit("decision", intent="address_info", action="from_number")
            parts = [phrase("identification.address_from_number"), caller_question()]
            return _words("identification.caller_name", " ".join(p for p in parts if p))
        if s.identity.customer_id and s.identity.customer_address:
            state.identity.reopen_reask_due = False  # the info answer replaces the re-ask
            rt.tracer.emit("decision", intent="address_info", action="disclose")
            return _words(
                "identification.address_info",
                phrase("identification.current_address_info", address=s.identity.customer_address),
            )
        if not s.identity.customer_id:
            # Before the identify phase takes the call no address part is known yet (a part
            # heard starts the phase, which answers such a question itself).
            rt.tracer.emit("decision", intent="address_info", action="none_yet")
            return _words(
                "identification.address_none", phrase("identification.ident_address_none")
            )
    # This layer ASKS the address-change question; the ANSWER is read by
    # pre_turn_guards (the deterministic turn head) so the solver/walker
    # cannot consume it (live A-2 defect). Only the ask/re-ask side is here.
    pending_reopen = state.identity.reopen_confirm_utterance
    if pending_reopen is not None:
        from ..question import register as _q_register

        adresas = s.identity.customer_address or phrase("identification.current_address_unknown")
        if not state.identity.reopen_confirm_asked:
            state.identity.reopen_confirm_asked = True
            state.identity.reopen_confirm_asks = 1
            _q_register(state, rt, "safety", "reopen_confirm", address=adresas)
            rt.tracer.emit("decision", intent="reopen_confirm", action="ask")
            return _words(
                "identification.reopen_confirm_ask",
                phrase("identification.reopen_confirm", address=adresas),
            )
        if state.identity.reopen_reask_due:
            state.identity.reopen_reask_due = False
            state.identity.reopen_confirm_asks = state.identity.reopen_confirm_asks + 1
            _q_register(state, rt, "safety", "reopen_confirm", address=adresas)
            return _words(
                "identification.reopen_confirm_reask",
                phrase("identification.repeat_ack")
                + phrase("identification.reopen_confirm", address=adresas),
            )
        return _plan(
            "identification.reopen_confirm_pending", None, directive=True
        )  # the guards already read the answer; the narrator continues

    # Ticket-confirmation dialogue: contacts before every registration. An
    # off-script question falls to the ticket node's LLM (facts carry the
    # pending stage question to re-ask); the mechanical turns stay scripted.
    from .ticket import caller_owed

    if state.ticket.stage in ("phone", "hours") and not caller_owed(state):
        # The ticket intro is this call's result: nothing is left pending.
        state.identity.result_pending = False
        return _words(*ticket_question_turn(state, rt))
    if state.ticket.stage == "done":
        return _plan("ticket.register", None, action=Action(type="register_ticket"))
    if state.ticket.stage == "cancelled":
        state.ticket.stage = None
        state.ticket.context = None
        return _plan(
            "ticket.cancelled",
            phrase("ticket.declined") + phrase("identification.goodbye"),
            action=Action(type="close", name="declined", args={"complete": True}),
        )
    # Side-topic FRAME (3rd consecutive deviation): the LLM answered twice
    # and the caller keeps drifting — the return is scripted now. With a
    # CONFIRMED hypothesis the frame is the solve-together-or-technician
    # choice (Andrius 2026-08-07: maximise solving by phone).
    if state.turn.side_topic_active and state.dialog.side_topic_streak >= limits.get(
        "side_topic_streak_max"
    ):
        state.dialog.side_topic_streak = 0
        # A settled fault means the frame is the solve-together-or-technician choice; before
        # that, bring them back to the question (wave 3: "settled" is the Case's fault).
        if state.case.fault is not None:
            return _words(
                "side_topic.frame_solve_or_ticket", phrase("identification.solve_or_ticket")
            )
        return _words(
            "side_topic.frame_back_to_issue",
            phrase("identification.back_to_issue", anchor=anchor_text(state, rt)),
        )
    # Contradiction question (ONE, engine-composed): "sakėte X, dabar Y — kaip yra iš
    # tiesų?" or the check of a volunteered story-flipping fact — the next answer settles it.
    # A telemetry recheck that names another cause is no longer a "belief change": the
    # facts changed, and the Case re-judges its candidates over them (wave 3). What stays is
    # the CALLER contradicting what they said before — that is still one question.
    contradiction = _contradiction_question(state, rt)
    if contradiction:
        return _words(*contradiction)
    if state.turn.goodbye_unsure:
        return _not_heard(state)
    # Farewell-mid-process clarify (any stage): ONE deterministic confirm question.
    if state.dialog.end_confirm_pending:
        return _end_confirm_plan(state)
    # Uncorroborated bare "ne" tried to route the walker into ESCALATE — ask
    # the solve-or-register choice instead of crossing the one-way door
    # (2026-08-11). The next turn routes normally: a repeated no escalates.
    if state.resolution.escalate_clarify_due:
        state.resolution.escalate_clarify_due = False
        return _words("diagnosis.escalate_clarify", phrase("identification.escalate_clarify"))
    # A bare "ne" to the question the Case has out: say what the "ne" could mean instead of
    # acting on it (wave 3 — the wording is the card's `needs.<fact>.clarify`).
    from ...case import clarify_for

    open_fact = state.case.awaiting
    if open_fact and _bare_negation(state, rt, user_input):
        clarify = clarify_for(state.case.fault, open_fact)
        if clarify:
            return _words("diagnosis.negation_clarify", clarify)
    # After the debt news the engine explains what it sees and offers the responsible person
    # for what it cannot answer; a disputed payment is registered with its details (D-11,
    # Andrius 2026-10-30).
    if s.identity.customer_id and not state.ticket.request_type and not s.closing.case_closed:
        from .requests import debt_offer_turn

        offer = debt_offer_turn(state, rt, user_input)
        if offer:
            return _debt_words(state, rt, offer)
    if (
        user_input
        and (s.intake.problem_type or s.identity.customer_id)
        # "V KAIP Vilnius" is a spelling answer, not a question: a spelling turn
        # (`spell_mode`, which nothing sets today: ROADMAP E5a) is not passed through.
        and not state.identity.spell_mode
        # After the news the wrap-up reads the question itself: its turns are counted there.
        and not wrap_open(state)
        # „Mano vardas koks? Kęstutis." gave the name: the result it unlocked goes out.
        and not _name_just_taken(state)
        and _question_to_pass(state, rt, user_input)
    ):
        return _plan(
            "dialog.question_passthrough", None, directive=True
        )  # off-script — the LLM answers; guards kept the ladder state
        # (pre-problem questions fall through to the problem GATE below)
    # INTAKE (not yet identified): before the identify phase holds the call (no problem and
    # no address part yet) the problem gate asks; once a problem is known the phase plans
    # every turn (policy row 3.5).
    if not s.identity.customer_id:
        # Small talk BEFORE any problem is stated gets a scripted greeting-back
        # — never the LLM (which jumped to the address offer on "Labadiena!",
        # live 2026-08-06).
        if not s.intake.problem_type and user_input:
            from ...perceive.detectors import is_greeting

            gate_max = limits.get("problem_gate_max_turns")
            if is_greeting(user_input) and s.intake.ask_problem_count + 1 < gate_max:
                # Only the first greeting is free: „Alio" said again and again counts toward
                # the gate's limit, so it ends with the gate's goodbye instead of looping.
                if s.intake.greeted:
                    s.intake.ask_problem_count += 1
                s.intake.greeted = True
                return _words("identification.ask_problem", phrase("identification.ask_problem"))
            # A garbled opener („Atsikai, daro") goes to the gate, never to the LLM. Reaching a
            # problem never ends the call, only never reaching one does.
            reply = _problem_gate_reply(state, rt, s, user_input)
            if s.intake.problem_type is None and state.dialog.end_confirm_pending:
                return _end_confirm_plan(state)  # a goodbye to the gate's question
            if s.intake.problem_type is None:
                return _words("identification.problem_gate", reply)
            # The gate committed the problem: the identify phase asks its first step in this
            # very turn (the phone-address offer or the address).
            from .identify_phase import plan as identify_plan

            return identify_plan(state, rt)
        return None
    # WRAP-UP after the news (inform mode): the business is DONE — any further
    # turn that is not a question/wants-more wraps up DETERMINISTICALLY. Garbled
    # goodbyes ("Nusigaro" = "viso gero") had the model loop "nesupratau,
    # pakartokite" after a delivered debt notice (observed live: the caller could
    # not end the call).
    from ...inform import is_news as _is_news

    if (
        # Only a NEWS call wraps up like this. A fault is worked on: the Case decides those
        # turns, and this guard used to be the walker's pointer (`resolution.procedure`) —
        # when it went away, every fault call wrapped up after the first reaction and closed
        # with the caller's internet still down (full eval: nine scenarios).
        _is_news((s.diagnosis.verdicts.get("network") or {}).get("reason"))
        and (state.diagnosis.news_delivered or s.diagnosis.outage_reported)
        and not state.identity.result_pending
    ):
        if state.turn.ident_answer:
            # The name or the holder settled after the news: the answer was to that question.
            asked_anything_else(state, rt)
            more = phrase("identification.anything_else")
            return _words("inform.name_settled", f"{_thanks(state)} {more}")
        return _inform_wrap(state, rt, user_input)
    if not state.identity.result_pending:
        return None
    if not s.identity.caller_name and _name_given_unasked(state, rt):
        # The caller said it before we asked (A3). It is said back first, like an answered
        # name question (#84, live 2026-11-23: „čia Aldonas…" skipped „Išgirdau — Aldona. Ar
        # teisingai?", no result was ready, and the model asked about router lights of its own).
        if state.identity.name_confirm_open and not state.identity.name_confirm_asked:
            state.identity.just_identified = False
            return _name_confirm_plan(state, rt)
    if not s.identity.caller_name:
        # The caller-intro question turn. The address is not said again: it is committed only on
        # the caller's yes to it (`identify_mech._commit`). The line is checked silently; nothing about the check is said before the name (D-23, T28): the
        # result opens with „Patikrinau…" once the identification is complete.
        state.identity.just_identified = False
        from ..question import register as _q_register

        _q_register(state, rt, "ident", "caller_name")
        if s.identity.caller_name_reasked:
            return _words(
                "identification.caller_name", phrase("identification.questions.caller_again")
            )
        return _words("identification.caller_name", caller_question())
    if state.identity.name_confirm_open or state.identity.holder_clarify_open:
        # D-23 (T28): the identification is the address, the name and — when the name is not the
        # holder's — whose the contract is. The result waits until all of them are closed.
        rt.tracer.emit("decision", intent="identification", action="result_waits")
        return None
    # The caller introduced themselves — deliver the deferred result. INFORM
    # verdicts are fully mechanical; a strategy result (finding + step question)
    # stays with the LLM (returns None; the REZULTATO facts directive drives it).
    d = s.diagnosis.verdicts.get("network") or {}
    reason = d.get("reason")
    # A fault is the CASE's to work on; only news is delivered here. This used to be decided
    # by the walker's pointer (`resolution.procedure`), and when that went away every fault
    # was announced as news and the call wrapped up (full eval: nine scenarios closed as
    # "open" with the caller's internet still down).
    from ...inform import is_news

    if reason and not is_news(reason):
        from .case_rule import finding_words

        if finding_words(state):
            # The engine says the finding in its own words (T40, S1): the Case plans the
            # step, so its question is written and asked, not left to the speaker.
            rt.tracer.emit("decision", intent="identification", action="result_to_case")
            return None
        return _plan("identification.result_to_procedure", None, directive=True)
    # Closing wave (2026-09-08): the inform SPEECH lives in
    # knowledge/inform.yaml — the template carries the details (debt
    # amount, months, last payment; outage place and ETA) and its own
    # "Patikrinau…" opening, so check_result/billing_extra are not repeated.
    from ...inform import inform_text

    inf = inform_text(state, rt, reason)
    if inf:
        # B3 inform verdicts (node/switch fault, Andrius 2026-09-11): the
        # template PROMISES "meistrai jau užregistruoti" — the engine makes it
        # true by registering the ticket itself before the words go out.
        inform_action = (
            Action(type="register_ticket", name="auto")
            if verdict_flag(reason, "auto_ticket") and not s.ticket.ticket_id
            else Action(type="none")
        )
        state.identity.result_pending = False
        state.diagnosis.news_delivered = True
        rt.tracer.emit("decision", intent="inform", action="template", reason=reason)
        asked_anything_else(state, rt)
        return _plan(
            "inform.template",
            " ".join([_thanks(state), inf, phrase("identification.anything_else")]),
            action=inform_action,
            required=inf,
        )
    zinia = phrase_or(f"verdict.{reason}.gloss", reason or "")
    if not zinia:
        return None
    zinia = zinia[0].upper() + zinia[1:]  # sentence-cased after "…iki jūsų buto."
    bits = [
        _thanks(state),
        phrase("identification.check_result", news=zinia + "."),
    ]
    if verdict_flag(reason, "inform") == "debt":
        bits.append(phrase("identification.billing_extra"))
    # Outage news carries the ETA the held check found (released for this customer only).
    if verdict_flag(reason, "inform") == "outage" and (s.identity.held_outage or {}).get("eta"):
        bits.append(phrase("identification.outage_eta", eta=s.identity.held_outage["eta"]))
    bits.append(phrase("identification.anything_else"))
    state.identity.result_pending = False
    state.diagnosis.news_delivered = True
    asked_anything_else(state, rt)
    return _words("inform.verdict_gloss", " ".join(b for b in bits if b))


# Questions the caller is answering that a fact contradiction must not cut into: the
# identification, the debt dialogue, the contact dialogue, the safety confirms.
_CONFLICT_YIELDS_TO = ("safety", "ident", "inform", "ticket")

# Contradiction kind -> the reply rule that asks it.
CONTRADICTION_RULES = {
    "conflict": "diagnosis.evidence_conflict_clarify",
    "flip": "diagnosis.fact_confirm",
}


def _end_confirm_plan(state: Any) -> TurnPlan:
    """„Ar tikrai norite baigti?“ (or the technician offer after it): the one end question."""
    from ...contract.locale import phrase
    from ..asked import ask

    ask(state, "end_ticket_offer" if state.dialog.end_ticket_offer else "end_confirm")
    if state.dialog.end_ticket_offer:
        key = (
            "identification.end_offer_ticket_again"
            if state.dialog.end_ticket_offer_repeated
            else "identification.end_offer_ticket"
        )
        return _words("dialog.end_offer_ticket", phrase(key))
    from .head import confirm_end_key

    return _words("dialog.confirm_end", phrase(confirm_end_key(state)))


def _not_heard(state: Any) -> TurnPlan:
    """Words nobody could read, maybe a goodbye: our own question once more."""
    from ...contract.locale import phrase
    from ...dialog_utils import question_out
    from ..asked import keep_asking

    keep_asking(state)
    question = question_out(state)
    if question is None:
        return _words("dialog.not_heard", phrase("identification.asr_lost_no_question"))
    return _words("dialog.not_heard", phrase("identification.asr_lost", question=question))


def askable_contradiction(state: Any, rt: Any) -> tuple[str, str] | None:
    """(kind, words) of the contradiction question that is due and can be asked, or None.
    Nothing is marked as asked here.

    The question is asked only when its readings have the fact's own prepared words and the
    caller is not answering another engine question; otherwise the contradiction is written
    off, so no internal name is spoken and no awaited answer is taken over.
    """
    from ...contract.locale import phrase
    from .. import hypothesis
    from .case_rule import fact_words

    c = state.diagnosis.contradiction
    if c is None or c.kind not in CONTRADICTION_RULES or hypothesis.due(state, c.kind) is None:
        return None
    q = state.dialog.active_question
    if (q is not None and q.owner in _CONFLICT_YIELDS_TO) or state.closing.debt_offer in (
        "facts",
        "asked",
    ):
        hypothesis.drop(state, rt, c.kind, "other_question_open")
        return None
    now = fact_words(c.fact_key, c.now_value or "")
    if c.kind == "flip":
        entry = state.diagnosis.evidence.get(c.fact_key)
        if entry is not None and entry.get("value") != "unknown":
            hypothesis.drop(state, rt, c.kind, "answered")
            return None
        if not now:
            hypothesis.drop(state, rt, c.kind, "no_words")
            return None
        return c.kind, phrase("identification.fact_confirm", a=now)
    before = fact_words(c.fact_key, c.before_value or "")
    if not before or not now or before == now:
        hypothesis.drop(state, rt, c.kind, "no_words")
        return None
    return c.kind, phrase("identification.evidence_conflict", a=before, b=now)


def _contradiction_question(state: Any, rt: Any) -> tuple[str, str] | None:
    """(rule, words) of the contradiction question this reply asks, marked as out."""
    from .. import hypothesis

    due = askable_contradiction(state, rt)
    if due is None:
        return None
    kind, words = due
    hypothesis.ask(state, rt, kind)
    return CONTRADICTION_RULES[kind], words


def _thanks(state: Any) -> str:
    """The opening of the result the caller's name just unlocked: „Malonu, Tomai!" when they
    have just said it, „Ačiū!" otherwise. The welcome is said here, with the name, or not at
    all — left to a later reply, the model said „Malonu, Tomai!" after the news (#58, #30)."""
    from ...contract.locale import lang, phrase
    from .head import name_welcome_due

    name = state.identity.caller_name
    heard = name_welcome_due(state)
    state.identity.caller_name_heard = False
    if heard and name and name != "nenurodyta":
        return phrase("identification.welcome_name", name=lang().vocative(name))
    return phrase("identification.thanks")


def _debt_words(state: Any, rt: Any, offer: str) -> TurnPlan:
    """The engine's words for one step of the debt dialogue."""
    from ...contract.locale import phrase
    from .requests import debt_claim_text

    # The sum owed or the last payment asked in the same breath is said first, whatever the step
    # (K11): „Kaip tai skola? Kada paskutinį kartą mokėjau?", „Taip, registruokit. O kiek?".
    figures = _debt_figures(state, rt)
    if offer in ("start", "start_corrected"):
        from .ticket import ticket_question_turn

        rule, words = ticket_question_turn(state, rt)
        if offer == "start_corrected" or figures:
            # The correction and the figures are the engine's to say, so the question after them
            # is too: the narrator wording the question could drop them.
            asked = words or (state.turn.directives.ticket or {}).get("fallback") or ""
            state.turn.directives.ticket = None
            said = [figures] if figures else []
            if offer == "start_corrected":
                claim = debt_claim_text(state)
                said.append(phrase("identification.debt_claim_corrected", claim=claim))
            words = " ".join([*said, asked])
        return _words(rule, words)
    return _debt_words_after(state, rt, offer, figures)


def _debt_words_after(state: Any, rt: Any, offer: str, figures: str) -> TurnPlan:
    """The words of a debt step, after any figures the caller asked for."""
    from ...contract.locale import phrase
    from .requests import debt_claim_text

    c = state.closing

    def say(rule: str, text: str) -> TurnPlan:
        return _words(rule, f"{figures} {text}" if figures else text)

    if offer in ("ask_first", "ask_facts", "ask_again", "facts_question"):
        question = phrase(f"identification.debt_claim_q_{c.debt_part_asked}")
        if figures or offer == "ask_facts":
            return say("inform.debt_claim", question)
        key = {
            "ask_first": "debt_claim_ask",
            "ask_again": "debt_claim_ask_again",
            "facts_question": "debt_claim_question",
        }[offer]
        return _words("inform.debt_claim", phrase(f"identification.{key}", question=question))
    if offer == "noted":
        claim = debt_claim_text(state)
        return say("inform.debt_offer", phrase("identification.debt_claim_noted", claim=claim))
    if offer in ("declined", "unanswered") and c.wrap_capped:
        # The cap made this offer: turning it down ends the call.
        return wrap_goodbye(state, rt)
    if offer == "declined":
        asked_anything_else(state, rt)
        return say("inform.debt_declined", phrase("identification.debt_declined"))
    if offer == "unanswered":
        asked_anything_else(state, rt)
        return say("inform.debt_unanswered", phrase("identification.debt_unanswered"))
    if offer == "clarify":
        key = "debt_dispute_clarify" if c.debt_offer_unclear == 1 else "debt_dispute_clarify_short"
        return say("inform.debt_offer", phrase(f"identification.{key}"))
    if offer == "offer":
        claim = debt_claim_text(state)
        if claim:
            return say("inform.debt_offer", phrase("identification.debt_offer_claim", claim=claim))
        return say("inform.debt_offer", phrase("identification.debt_dispute_offer"))
    # "explain": a question while the offer stands
    if figures:
        return say("inform.debt_explain", phrase("identification.debt_dispute_ask_again"))
    return _words("inform.debt_explain", phrase("identification.debt_cannot_answer"))


def _debt_figures(state: Any, rt: Any) -> str:
    from ..dispatch import read_quiet
    from .requests import debt_figures

    question = "debt_facts" if state.closing.debt_offer == "facts" else "debt_offer"
    return debt_figures(state, rt, read_quiet(state, rt, question, state.turn.user_input))


def _owner(state: Any, rule: str) -> str:
    family = rule.split(".", 1)[0]
    if family in ("identification", "inform", "side_topic", "diagnosis", "ticket", "closing"):
        return family
    if state.closing.case_closed:
        return "closing"
    return "diagnosis" if state.identity.customer_id else "identification"


_STATE: dict[str, Any] = {}


def _plan(
    rule: str,
    words: str | None,
    action: Action | None = None,
    directive: bool = False,
    required: str | None = None,
) -> TurnPlan:
    state = _STATE["state"]
    owner = _owner(state, rule)
    # The stage names the node the reply is traced under (and the narrator's snippet
    # for a directive): the engine's own words are an identification- or a
    # diagnosis-stage reply.
    stage = {"ticket": "ticket", "closing": "closing", "side_topic": "side_topic"}.get(
        owner, "diagnosis" if state.identity.customer_id else "intake"
    )
    if directive:
        say = Say(kind="directive", stage=stage)
    else:
        say = Say(kind="phrase", text=words, stage=stage, required=required)
    return TurnPlan(owner=owner, rule=rule, action=action or Action(type="none"), say=say)


def _name_given_unasked(state: Any, rt: Any) -> bool:
    """The caller introduced themselves before the name question („esu Paulius, neveikia
    internetas") — take it through the same intro path (holder check included)."""
    from ...identify import notes
    from .head import caller_intro

    noted = notes.latest(state, "name")
    if noted is not None and noted.status == "heard":
        # D-23: the name written down in passing („Tomas, manau, vardas") is said back now.
        rt.tracer.emit("caller_intro", name=noted.value, volunteered=True, noted=True)
        caller_intro(state, rt, f"Mano vardas {noted.value}", heard_before=True)
        notes.settle(state, "name", "confirmed")
        return bool(state.identity.caller_name)
    for said in state.intake.heard_utterances or []:
        name, relation = _introduced(state, rt, said)
        if name:
            rt.tracer.emit("caller_intro", name=name, volunteered=True)
            caller_intro(state, rt, f"Mano vardas {name}", heard_before=True)
            if state.identity.caller_name == name:
                state.identity.caller_relation = relation
            return bool(state.identity.caller_name)
    return False


def _introduced(state: Any, rt: Any, said: str) -> tuple[str | None, str]:
    """(the name the caller gave of their own, their relation) in an earlier sentence."""
    from ..dispatch import read_quiet

    reading = read_quiet(state, rt, "caller_name", said)
    return reading.part("introduced"), reading.part("relation") or "unknown"


def _name_confirm_plan(state: Any, rt: Any) -> TurnPlan:
    """„Išgirdau — Aldona. Ar teisingai?" — the heard name said back (#78)."""
    from ...contract.locale import phrase
    from ..question import register as _q_register

    state.identity.name_confirm_asked = True
    _q_register(state, rt, "ident", "name_confirm")
    holder = state.identity.name_confirm_holder
    if holder:
        state.identity.name_confirm_holder = None
        return _words(
            "identification.name_confirm",
            phrase(
                "identification.name_confirm_holder",
                holder=holder,
                name=state.identity.caller_name or "",
            ),
        )
    name = state.identity.caller_name
    if not name or name == "nenurodyta":
        # „Ne, aš ne Tomas": no name to say back — it is asked.
        return _words(
            "identification.name_confirm", phrase("identification.questions.caller_again")
        )
    return _words("identification.name_confirm", phrase("identification.name_confirm", name=name))


def _words(rule: str, words: str | None) -> TurnPlan:
    """Engine words — or, when the rule composed none, the narrator speaks."""
    return _plan(rule, words, directive=not words)


def scripted_words(state: Any, rt: Any, user_input: str | None) -> str | None:
    """The scripted reply's words for this turn (running its action), or None when the
    narrator speaks — the reply layer as one call."""
    plan = plan_reply(state, rt, user_input)
    if plan is None or plan.say.kind != "phrase":
        return None
    from ...execute.actions import run_action

    action_text = run_action(state, rt, plan)
    return plan.say.text or action_text


def plan_reply(state: Any, rt: Any, user_input: str | None) -> TurnPlan | None:
    _STATE["state"] = state
    return reply_plan(state, rt, user_input)


def scripted_layer(state: Any, rt: Any) -> TurnPlan | None:
    """The engine-composed words of a stage turn, in their precedence order (§5 rows
    18, 5-15): the stuck backstop, the scripted reply families. None = the narrator
    words the stage.

    Wave 1: this ran inside the NARRATOR (execute/say.scripted_exit), which meant the
    narrator planned, closed calls and registered tickets. It is a decide step now —
    after the procedure moved, so the words match the new position."""
    from .dialog import stuck_backstop

    _STATE["state"] = state
    backstop = stuck_backstop(state)
    if backstop is not None:
        return _backstop_plan(state, rt, backstop)
    plan = plan_reply(state, rt, state.dialog.last_heard)
    if plan is not None:
        return plan
    return None


def _backstop_plan(state: Any, rt: Any, backstop: tuple[str, bool]) -> TurnPlan:
    """The stuck ladder (3 -> offer the account code, 4 -> close). Its close keeps the
    registration an identified caller was promised and hangs up on the goodbye (F-5)."""
    text, should_close = backstop
    action = Action(type="none")
    if should_close:
        action = Action(type="close", name="stuck", args={"complete": True})
    else:
        state.dialog.stuck_count += 1  # advance the ladder for the next turn
    rt.tracer.emit("stuck", count=state.dialog.stuck_count, repeated=False)
    return _plan("dialog.stuck_backstop", text, action=action)


# --- what the reply layer reads (D-29): the free-turn and inform-wrap readings ------------------


def _free(state: Any, rt: Any, user_input: str | None) -> Reading:
    from .head import free_reading

    return free_reading(state, rt, user_input)


def _asks_which_address(state: Any, rt: Any, user_input: str | None) -> bool:
    if not user_input:
        return False
    return _free(state, rt, user_input).has("asks_address")


def _bare_negation(state: Any, rt: Any, user_input: str | None) -> bool:
    if not user_input:
        return False
    return _free(state, rt, user_input).has("bare_negation")


def _name_just_taken(state: Any) -> bool:
    """The holder's exact name was taken on this very turn, with no read-back (K8)."""
    return state.identity.name_exact_turn == len(state.intake.heard_utterances or [])


def _question_to_pass(state: Any, rt: Any, user_input: str | None) -> bool:
    """An off-script question the narrator answers. Read by the rules only: the
    perception call's question does not pass a turn here. Not one: a spelling answer („V kaip
    Vilnius, A kaip Antanas"), a question about the news (the wrap-up repeats it) and, before
    identification, „Neveikia internetas, kaip galit padėt?" — the problem, not a question."""
    reading = _free(state, rt, user_input)
    return (
        reading.has("question")
        and not reading.has("spelled")
        and not reading.has("asks_news")
        and not (not state.identity.customer_id and reading.has("help_request"))
    )


# --- the wrap-up after the news -------------------------------------------------------------------


def asked_anything_else(state: Any, rt: Any) -> None:
    """The engine asks „Ar dar kuo galiu padėti?" (or tells the narrator to): a yes to it is a wish
    for more, not a backchannel.

    Its owner is `wrap`, not `inform`: a question of the wrap-up does not make the contradiction
    rule yield (`_CONFLICT_YIELDS_TO`)."""
    from ..question import register

    register(state, rt, _WRAP_OWNER, "anything_else")


_WRAP_OWNER = "wrap"


def _anything_else_out(state: Any) -> bool:
    q = state.dialog.active_question
    return q is not None and q.owner == _WRAP_OWNER and q.key == "anything_else"


def _inform_wrap(state: Any, rt: Any, user_input: str | None) -> TurnPlan:
    """A NEWS call's turn after the news: the business is done — a question or a wish for more
    goes to the narrator, any other turn wraps up deterministically."""
    from ..dispatch import dispatch, read_free
    from . import wrap_handover

    if state.closing.handover_offer == "asked":
        return wrap_handover.offer_turn(state, rt, user_input)
    reading = read_free(state, rt, "inform_wrap", user_input)
    told = len(state.closing.debt_told)
    plan = dispatch("inform_wrap", reading, state, rt)
    if len(state.closing.debt_told) > told:
        # The sum or the last payment asked for the first time: K11 left it out of the news, so
        # the caller's question costs them no wrap-up turn.
        return plan
    return wrap_handover.counted(state, rt, plan)


def wrap_news_answer(state: Any, rt: Any) -> TurnPlan | None:
    """„Tai koks gedimas?" after the news: the news again (or its cut end), then „anything else?"."""
    from ...contract.locale import phrase

    anything_else = phrase("identification.anything_else")
    if state.voice.owed:
        # The news was cut: the reply finishes it (the owed words go first) — that is the answer,
        # not a repeat.
        rt.tracer.emit("decision", intent="inform", action="finish")
        asked_anything_else(state, rt)
        return _plan("inform.finish", anything_else)
    from ...inform import inform_text

    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    reminder = inform_text(state, rt, reason, key="asked_again_key") or inform_text(
        state, rt, reason
    )
    if reminder:
        rt.tracer.emit("decision", intent="inform", action="remind")
        asked_anything_else(state, rt)
        return _plan("inform.remind", f"{reminder} {anything_else}", required=reminder)
    return None


def wrap_wants_more(state: Any, rt: Any) -> TurnPlan:
    """A question / a wish for more — the narrator answers it and offers more."""
    asked_anything_else(state, rt)
    return _plan("inform.wants_more", None, directive=True)


def wrap_rest(state: Any, rt: Any, content: bool) -> TurnPlan:
    """Any other turn of the wrap-up. A content-bearing turn is NOT a goodbye: up to
    `wrap_content_turns_max` get the narrator's reaction (it reacts and re-offers the close); then
    the engine asks „anything else?" — the call never ends because the reactions ran out; the
    caller's no or goodbye ends it. A goodbye, a „no", a backchannel close the call."""
    from ...contract.locale import phrase

    s = state
    n = state.closing.wrap_content_turns
    if content and n < limits.get("wrap_content_turns_max"):
        state.closing.wrap_content_turns = n + 1
        state.closing.wrap_react_note = True
        rt.tracer.emit("decision", intent="wrap_up", action="react", turns=n + 1)
        asked_anything_else(state, rt)
        return _plan("inform.wrap_react", None, directive=True)
    if content:
        rt.tracer.emit("decision", intent="wrap_up", action="ask_more")
        asked_anything_else(state, rt)
        return _plan("inform.anything_else", phrase("identification.anything_else"))
    return wrap_goodbye(state, rt)


def wrap_goodbye(state: Any, rt: Any) -> TurnPlan:
    """The goodbye that ends a news call."""
    from ...contract.locale import phrase

    s = state
    close_reason = "outage" if s.diagnosis.outage_reported else "inform"
    # clarity requirements (declared in inform.yaml): the inform template spoke all its elements
    # before this close — trace it for the audits.
    from ...inform import clarity_declaration

    _reason = (s.diagnosis.verdicts.get("network") or {}).get("reason")
    _required = clarity_declaration(_reason)
    if _required:
        rt.tracer.emit(
            "clarity",
            reason=_reason,
            required=_required,
            told=state.diagnosis.news_delivered,
        )
    rt.tracer.emit("decision", intent="wrap_up", action="close", to=close_reason)
    return _plan(
        "inform.wrap_close",
        phrase("identification.goodbye"),
        action=Action(type="close", name=close_reason, args={"complete": True}),
    )


def _wrap_question(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """A question about the news gets the news again once (or its cut end); a later one, and one
    about when the fault is fixed, goes to the narrator with the news; any other question is
    passed through with its knowledge-base answer."""
    if reading.has("asks_amount") or reading.has("asks_last_payment"):
        plan = _wrap_figures(state, rt, reading)
        if plan is not None:
            return plan
    if reading.has("asks_when"):
        plan = _wrap_when(state, rt)
        if plan is not None:
            return plan
    if reading.has("asks_news") and state.closing.wrap_news_repeats < 1:
        plan = wrap_news_answer(state, rt)
        if plan is not None:
            if plan.rule == "inform.remind":
                state.closing.wrap_news_repeats += 1
            return plan
    if reading.has("question") and not (reading.has("asks_news") or reading.has("asks_fault")):
        return wrap_asked(state, rt)
    if reading.has("question") or reading.has("wants_more"):
        return wrap_wants_more(state, rt)
    return wrap_rest(state, rt, reading.has("content"))


def _wrap_figures(state: Any, rt: Any, reading: Reading) -> TurnPlan | None:
    """„Kiek aš skolingas?", „Kada paskutinį kartą mokėjau?" after the debt news."""
    from ...faults import verdict_flag
    from .requests import debt_figures

    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    if verdict_flag(reason, "inform") != "debt":
        return None
    figures = debt_figures(state, rt, reading)
    rt.tracer.emit("decision", intent="inform", action="debt_figures")
    return _with_more(state, rt, "inform.debt_figures", figures)


def wrap_asked(state: Any, rt: Any) -> TurnPlan:
    """A question that is not about the news („Kaip pakeisti wifi slaptažodį?"): the narrator
    answers it from the knowledge base, like any passed-through question, and offers more."""
    asked_anything_else(state, rt)
    return _plan("dialog.question_passthrough", None, directive=True)


def _wrap_when(state: Any, rt: Any) -> TurnPlan | None:
    """„Kada sutvarkysit?" after the news, once: the outage's deadline from its facts, or that no
    exact time is known."""
    if state.closing.wrap_when_told:
        return None
    text = _news_answer(state, rt, "when")
    if text is None:
        return None
    state.closing.wrap_when_told = True
    rt.tracer.emit("decision", intent="inform", action="when")
    return _with_more(state, rt, "inform.when", text)


def _wrap_technician(state: Any, rt: Any, reading: Reading) -> TurnPlan | None:
    """„Atsiųskit meistrą" after the news: first why none is needed, then — asked again — the
    offer to register the request (after the debt news the debt dialogue's)."""
    from ...faults import verdict_flag
    from . import requests
    from .wrap_handover import handover_request

    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    if not state.closing.wrap_technician_told:
        text = _news_answer(state, rt, "technician")
        if text is None:
            return None
        state.closing.wrap_technician_told = True
        rt.tracer.emit("decision", intent="inform", action="technician")
        return _with_more(state, rt, "inform.technician", text)
    if verdict_flag(reason, "inform") == "debt" and requests.dispute_may_open(state):
        return _debt_words(state, rt, requests._offer(state, rt))
    return handover_request(state, rt, reading)


def _news_answer(state: Any, rt: Any, key: str) -> str | None:
    """The news entry's own answer (`<key>_key`), or the one for a missing fact
    (`<key>_unknown_key`)."""
    from ...inform import inform_text

    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    return inform_text(state, rt, reason, key=f"{key}_key", fallback=False) or inform_text(
        state, rt, reason, key=f"{key}_unknown_key"
    )


def _with_more(state: Any, rt: Any, rule: str, text: str) -> TurnPlan:
    from ...contract.locale import phrase

    asked_anything_else(state, rt)
    return _plan(rule, f"{text} {phrase('identification.anything_else')}", required=text)


def _wrap_yes(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """„Taip." answering OUR „Ar dar kuo galiu padėti?" means they have something more; a bare yes
    otherwise is a backchannel to the wrap-up."""
    if _anything_else_out(state) or reading.has("wants_more"):
        return wrap_wants_more(state, rt)
    return wrap_rest(state, rt, reading.has("content"))


def _wrap_other(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """A goodbye, a „no", a refusal, content or nothing: „noriu dar paklausti" still wants more."""
    if reading.has("wants_more"):
        return wrap_wants_more(state, rt)
    return wrap_rest(state, rt, reading.has("content"))


def _wrap_unclear(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """„Ne, palaukit" to „Ar dar kuo galiu padėti?": they are not done, the call stays."""
    if guard.held(reading):
        return wrap_wants_more(state, rt)
    return _wrap_other(state, rt, reading)


def _wrap_mixed(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """A yes or a no with more in it: „Ne, Tomas, mano vardas" to „Ar dar kuo galiu padėti?" is
    no goodbye (#124) — the narrator reacts; a yes is a yes."""
    if reading.kind == _K.YES:
        return _wrap_yes(state, rt, reading)
    if reading.has("wants_more"):
        return wrap_wants_more(state, rt)
    return wrap_rest(state, rt, True)


def _wrap_handover(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """„Sujunkite su žmogumi" after the news: the engine offers to register it. A value read by
    the perception call alone is no request: the wrap-up treats it as content."""
    if reading.has("technician"):
        plan = _wrap_technician(state, rt, reading)
        if plan is not None:
            return plan
    if not reading.has("handover"):
        return _wrap_other(state, rt, reading)
    from .wrap_handover import handover_request

    return handover_request(state, rt, reading)


def wrap_open(state: Any) -> bool:
    from ...inform import is_news

    s = state
    return bool(
        s.identity.customer_id
        and not s.closing.case_closed
        and is_news((s.diagnosis.verdicts.get("network") or {}).get("reason"))
        and (s.diagnosis.news_delivered or s.diagnosis.outage_reported)
        and not s.identity.result_pending
    )


def _wrap_expectation(state: Any, rt: Any) -> Expectation:
    from .head import news_out

    return Expectation(
        question_id="inform_wrap",
        expects="open",
        anchor=state.dialog.last_question or "",
        refusals=["stop"],
        use_llm=False,
        irreversible=[_K.NO, _K.FAREWELL, _K.REFUSAL],
        context={"news_out": news_out(state), "asked_more": _anything_else_out(state)},
    )


QUESTIONS = [
    Question(
        id="inform_wrap",
        owner="inform",
        mixed=_wrap_mixed,
        standing=True,
        is_open=wrap_open,
        expectation=_wrap_expectation,
        handlers={
            _K.YES: _wrap_yes,
            _K.NO: _wrap_other,  # „Ne." to „anything else?" ends the call
            _K.VALUE: _wrap_handover,  # a request for a person
            _K.QUESTION: _wrap_question,
            _K.REFUSAL: _wrap_other,
            _K.FAREWELL: _wrap_other,
            _K.OTHER_ANSWER: _wrap_other,  # content: the narrator reacts, then „anything else?"
            _K.UNCLEAR: _wrap_unclear,  # a backchannel or nothing: the wrap-up closes
        },
        replaces_perception=False,
        lazy=True,
    )
]
