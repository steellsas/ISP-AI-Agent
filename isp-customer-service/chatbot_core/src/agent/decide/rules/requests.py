"""Request rules (D-11, owner 2026-09-16) — what the agent registers or answers, not solves.

A `register` intent (a bill, a contract, moving, a wish) is outside the agent's knowledge:
it is never answered or explained. After identification the caller's own words become a
ticket of the intent's type for the responsible person, through the same contact dialogue
a fault ticket uses. An `answer` intent (the status of a registration) is answered from
the customer's open tickets.

The debt dialogue reads the caller through the understanding layer (D-29,
`understanding/rules/debt.py`): three questions, a handler per answer kind.

Open states, each with its asker, its closer and its cap:
- `debt_offer == "facts"` — asked by `_facts`; closed by `_offer` (details in, or
  `debt_claim_asks_max` asks);
- `debt_amount_check` — „Ar teisingai — 39 €?", asked by `_amount_to_check`; answered only on the
  caller's next turn (`debt_check_asked_turn`), else dropped; at most `AMOUNT_CHECKS_MAX` (+1 for a
  correction);
- the dispute opens again after a no only while offers after the news are left
  (`news_handover_offers_max`, shared with the outage offer in `wrap_handover.py`);
- `debt_offer == "asked"` — asked by `_offer`; closed by a yes, a no or `debt_offer_clarify_max`
  unclear answers („unanswered"); a question or more details are answered up to
  `debt_offer_explain_max` times, then taken as unclear; an answer after a turn another rule took is
  not read — the offer
  is asked again (not counted toward the cap: the caller was not unclear).
"""

from __future__ import annotations

from typing import Any

from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import BY_KIND, Question
from ...understanding.rules.debt import disputes_debt as disputes_debt

_K = AnswerKind

AMOUNT_CHECKS_MAX = 2  # „Ar teisingai — 39 €?" asked at most twice; then the sum stays unsaid


def start_request(state: Any, rt: Any, ticket_type: str | None = None) -> None:
    """Register the caller's question for the responsible person (contacts first)."""
    from ...execute.ticket import request_ticket
    from ...intents import problem_entry

    ticket_type = ticket_type or problem_entry(state.intake.problem_type).get("ticket_type")
    rt.tracer.emit("decision", intent="request", action="register", value=ticket_type)
    request_ticket(state, rt, "ne_musu_klausimas", request_type=ticket_type)


def answer_ticket_status(state: Any, rt: Any) -> None:
    """The status of the caller's registration — or that there is none open."""
    from . import open_ticket

    if state.identity.open_tickets:
        open_ticket.repeat_call(state, rt, state.identity.open_tickets[0])
        return
    state.diagnosis.verdicts["network"] = {"reason": "no_open_ticket", "skipped": True}
    rt.tracer.emit("verdict", reason="no_open_ticket", source="open_tickets")


def _debt_news_open(state: Any) -> bool:
    """The debt news was told and nothing is registered for it yet."""
    from ...faults import verdict_flag

    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    return bool(
        state.diagnosis.news_delivered
        and verdict_flag(reason, "inform") == "debt"
        and not state.ticket.request_type
        and not state.ticket.ticket_id
    )


def dispute_may_open(state: Any) -> bool:
    """The debt news is out and no dispute runs: a dispute or a request for a person opens one —
    while offers after the news are left (`news_handover_offers_max`)."""
    from .wrap_handover import offers_left

    return (
        state.closing.debt_offer in (None, "declined", "unanswered")
        and _debt_news_open(state)
        and offers_left(state)
    )


def debt_dialogue_running(state: Any) -> bool:
    """The engine collects the payment details or waits for the answer to its offer."""
    return state.closing.debt_offer in ("facts", "asked") and _debt_news_open(state)


def debt_claim_text(state: Any) -> str:
    """„liepos mėn., banko pavedimu, 40 €" — the details as the caller gave them."""
    from ...perceive.payment_claim import PARTS

    claim = state.closing.debt_claim
    return ", ".join(claim[p] for p in PARTS if claim.get(p))


def _caller_turn(state: Any) -> int:
    return len(state.intake.heard_utterances or [])


def _answer_due(state: Any, asked_turn: int) -> bool:
    """The caller's turn right after the question (or the same one, read again)."""
    return _caller_turn(state) <= asked_turn + 1


# --- the debt dialogue --------------------------------------------------------------------------


def debt_offer_turn(state: Any, rt: Any, user_input: str | None) -> str | None:
    """After the debt news (Andrius, 2026-10-30): the agent explains what it sees; what it
    cannot answer, and a disputed debt, go to the responsible person — with the caller's own
    payment details (when, how, how much: the payment is searched by them).

    Returns what the engine says this turn:
      "ask_facts" — the caller says they paid: ask for the missing details (twice at most);
      "confirm_amount" — a bare number for the asked sum („39 sol."): „Ar teisingai — 39 €?";
      "facts_question" — a question while the details are asked: answered, then asked again;
      "offer"     — the details are in (or it is not about a payment): offer to register;
      "explain"   — a question while the offer stands: what the agent sees, then the offer;
      "noted"     — more payment details after the offer: noted, the offer asked again;
      "clarify"   — an unclear answer to the offer: asked again, never taken as a no;
      "unanswered" — the offer was left unanswered too often: nothing registered, the wrap-up goes on;
      "start"     — yes: the contact dialogue starts;
      "declined"  — a clear no;
      None        — not this rule's turn.
    """
    c = state.closing
    if not _debt_news_open(state):
        return None
    from ..dispatch import may_read

    if c.debt_offer == "facts":
        if not may_read(state, "debt_facts"):
            return None  # another question is out: its answer is not a payment detail
        return _dispatch(state, rt, "debt_facts", user_input)
    if c.debt_offer == "asked":
        if not may_read(state, "debt_offer") or not _answer_due(state, c.debt_offer_asked_turn):
            # Another rule took the turn after the offer (a goodbye, a greeting): a late answer
            # may answer that question — the offer is asked again.
            rt.tracer.emit("decision", intent="debt_offer", action="stale")
            return _reask(state, rt)
        return _dispatch(state, rt, "debt_offer", user_input)
    if dispute_may_open(state) and may_read(state, "debt_news"):
        return _dispatch(state, rt, "debt_news", user_input)
    return None


def _dispatch(state: Any, rt: Any, question_id: str, user_input: str | None) -> str | None:
    from ..dispatch import dispatch, read_free

    return dispatch(question_id, read_free(state, rt, question_id, user_input), state, rt)


def _note(state: Any, reading: Reading) -> None:
    """What the caller said in the dispute: the payment details and their questions."""
    from ...perceive.payment_claim import PARTS, merge_claim

    c = state.closing
    said_claim = {p: reading.part(p) for p in PARTS if reading.part(p)}
    c.debt_claim = merge_claim(c.debt_claim, said_claim)
    said = reading.part("said")
    if said and reading.has("asks") and said not in c.debt_questions:
        c.debt_questions = [*c.debt_questions, said]


def _offer(state: Any, rt: Any) -> str:
    from ..question import register

    state.closing.debt_offer = "asked"
    state.closing.debt_offer_asked_turn = _caller_turn(state)
    state.closing.handover_offers += 1
    register(state, rt, "inform", "debt_offer")
    rt.tracer.emit("decision", intent="debt_offer", action="ask")
    return "offer"


# debt_news: a turn after the news, before any dispute


def _news_dispute(state: Any, rt: Any, reading: Reading) -> str:
    if not state.ticket.request_note:
        state.ticket.request_note = (reading.part("said") or "")[:200]
    if state.closing.debt_claim or reading.has("paid"):
        state.closing.debt_offer = "facts"
        return _facts(state, rt, reading, corrected=False)
    _note(state, reading)
    return _offer(state, rt)


def _not_a_dispute(state: Any, rt: Any, reading: Reading) -> None:
    """„Aišku, ačiū, sumokėsiu", „O kiek nemokėjau?" — the wrap-up answers it."""
    return None


# debt_facts: „Kada, kaip ir kiek mokėjote?"


def _settle_amount(state: Any, reading: Reading) -> bool:
    """The answer to „Ar teisingai supratau — 39 €?": a yes makes it the caller's sum; anything
    else leaves the sum unsaid (a new number in the answer is read again). True when it was a no —
    the number in it is the caller's correction."""
    c = state.closing
    guessed, c.debt_amount_check = c.debt_amount_check, None
    if guessed and reading.kind == _K.YES:
        c.debt_claim = {**c.debt_claim, "amount": guessed}
    return bool(guessed) and reading.kind == _K.NO


def _amount_to_check(state: Any, reading: Reading, corrected: bool) -> bool:
    """A bare number after the sum was asked („39 sol." — the phone line lost „eurų") is the sum
    the agent heard — asked back, never taken on a guess.
    A correction („Ne, 50.") is not a guess: asked back once more even at the limit, by the first
    number said („Ne, 50. 5 0.")."""
    from ...perceive.payment_claim import missing_parts

    c = state.closing
    limit = AMOUNT_CHECKS_MAX + (1 if corrected else 0)
    if (
        c.debt_claim_asks == 0
        or "amount" not in missing_parts(c.debt_claim)
        or c.debt_amount_checks >= limit
    ):
        return False
    guess = reading.part("bare_amount") or (reading.part("first_amount") if corrected else None)
    if guess:
        c.debt_amount_check = guess
        c.debt_amount_checks += 1
        c.debt_check_asked_turn = _caller_turn(state)
    return bool(guess)


def _facts(state: Any, rt: Any, reading: Reading, corrected: bool) -> str:
    from ...contract import limits
    from ...perceive.payment_claim import missing_parts
    from ..question import register

    c = state.closing
    _note(state, reading)
    if _amount_to_check(state, reading, corrected):
        register(state, rt, "inform", "debt_amount_check")
        rt.tracer.emit(
            "decision", intent="debt_offer", action="confirm_amount", amount=c.debt_amount_check
        )
        return "confirm_amount"
    if (
        missing_parts(c.debt_claim)
        and c.debt_claim_asks < limits.get("debt_claim_asks_max")
        and not reading.has("handover")
    ):
        # „Jūs to nematot?" is answered before the details are asked again; the opening
        # „Kaip tai skola, aš sumokėjau" is the dispute itself and gets the plain ask.
        asked = c.debt_claim_asks > 0 and reading.has("asks")
        c.debt_claim_asks += 1
        register(state, rt, "inform", "debt_claim")
        action = "facts_question" if asked else "ask_facts"
        rt.tracer.emit("decision", intent="debt_offer", action=action)
        return action
    return _offer(state, rt)


def _facts_yes(state: Any, rt: Any, reading: Reading) -> str:
    _settle_amount(state, reading)
    return _facts(state, rt, reading, corrected=False)


def _facts_no(state: Any, rt: Any, reading: Reading) -> str:
    return _facts(state, rt, reading, corrected=_settle_amount(state, reading))


def _facts_other(state: Any, rt: Any, reading: Reading) -> str:
    """A value, a question, a goodbye that reached the dialogue, unclear: the sum being checked is
    left unsaid; the details are asked again up to the cap, then the offer."""
    _settle_amount(state, reading)
    return _facts(state, rt, reading, corrected=False)


# debt_offer: „Ar užregistruoti atsakingam asmeniui?"


def _offer_yes(state: Any, rt: Any, reading: Reading) -> str:
    from ..question import clear

    state.closing.debt_offer = "answered"
    clear(state, rt, "debt_offer")
    start_request(state, rt, "billing_request")
    return "start"


def _offer_no(state: Any, rt: Any, reading: Reading) -> str:
    from ..question import clear

    state.closing.debt_offer = "declined"
    clear(state, rt, "debt_offer")
    rt.tracer.emit("decision", intent="debt_offer", action="declined")
    return "declined"


def _explained_enough(state: Any) -> bool:
    """The offer has stood through `debt_offer_explain_max` questions and details: the next one is
    taken as an unclear answer (asked again, then left unanswered), so the offer cannot loop."""
    from ...contract import limits

    c = state.closing
    if c.debt_offer_explained >= limits.get("debt_offer_explain_max"):
        return True
    c.debt_offer_explained += 1
    return False


def _offer_question(state: Any, rt: Any, reading: Reading) -> str:
    from ..question import register

    if _explained_enough(state):
        return _offer_unclear(state, rt, reading)
    _note(state, reading)
    register(state, rt, "inform", "debt_offer")
    state.closing.debt_offer_asked_turn = _caller_turn(state)
    rt.tracer.emit("decision", intent="debt_offer", action="explain")
    return "explain"


def _offer_noted(state: Any, rt: Any, reading: Reading) -> str:
    """„Per Swedbank." after the offer adds to the details: noted, the offer stands."""
    from ..question import register

    if _explained_enough(state):
        return _offer_unclear(state, rt, reading)
    _note(state, reading)
    register(state, rt, "inform", "debt_offer")
    state.closing.debt_offer_asked_turn = _caller_turn(state)
    rt.tracer.emit("decision", intent="debt_offer", action="noted")
    return "noted"


def _offer_unclear(state: Any, rt: Any, reading: Reading) -> str:
    _note(state, reading)
    return _clarify(state, rt)


def _reask(state: Any, rt: Any) -> str:
    """The offer asked again after a turn another rule took. The caller gave no unclear answer, so
    it does not count toward `debt_offer_clarify_max` and never leaves the offer unanswered: a yes
    the caller says now is taken on the next turn."""
    from ..question import register

    register(state, rt, "inform", "debt_offer")
    state.closing.debt_offer_asked_turn = _caller_turn(state)
    rt.tracer.emit("decision", intent="debt_offer", action="reask")
    return "clarify"


def _clarify(state: Any, rt: Any) -> str:
    """An unclear answer is never a no: the offer is asked again, up to the cap; then it is left
    unanswered — nothing registered, the call goes on to its wrap-up."""
    from ...contract import limits
    from ..question import clear, register

    c = state.closing
    if c.debt_offer_unclear >= limits.get("debt_offer_clarify_max"):
        c.debt_offer = "unanswered"
        clear(state, rt, "debt_offer")
        rt.tracer.emit("decision", intent="debt_offer", action="unanswered")
        return "unanswered"
    c.debt_offer_unclear += 1
    register(state, rt, "inform", "debt_offer")
    c.debt_offer_asked_turn = _caller_turn(state)
    rt.tracer.emit("decision", intent="debt_offer", action="clarify", n=c.debt_offer_unclear)
    return "clarify"


# --- the questions -------------------------------------------------------------------------------


def _expectation(question_id: str, expects: str):
    def build(state: Any, rt: Any) -> Expectation:
        c = state.closing
        context: dict[str, Any] = {}
        if question_id == "debt_facts":
            context["amount_check"] = bool(
                c.debt_amount_check and _answer_due(state, c.debt_check_asked_turn)
            )
        return Expectation(
            question_id=question_id,
            expects=expects,
            anchor=state.dialog.last_question or "",
            refusals=["stop"],
            use_llm=False,
            context=context,
        )

    return build


QUESTIONS = [
    Question(
        id="debt_facts",
        owner="inform",
        mixed=BY_KIND,
        is_open=lambda s: s.closing.debt_offer == "facts" and _debt_news_open(s),
        expectation=_expectation("debt_facts", "yes_no_or_value"),
        handlers={
            _K.YES: _facts_yes,  # „Taip" to „Ar teisingai — 39 €?"
            _K.NO: _facts_no,  # „Ne, 50." — a correction
            _K.VALUE: _facts_other,
            _K.QUESTION: _facts_other,  # answered, the details asked again
            _K.REFUSAL: _facts_other,
            _K.FAREWELL: _facts_other,  # the head's end-confirm takes a goodbye first
            _K.OTHER_ANSWER: _facts_other,
            _K.UNCLEAR: _facts_other,
        },
        replaces_perception=False,
        lazy=True,
    ),
    Question(
        id="debt_offer",
        owner="inform",
        mixed=BY_KIND,
        is_open=lambda s: s.closing.debt_offer == "asked" and _debt_news_open(s),
        expectation=_expectation("debt_offer", "yes_no"),
        handlers={
            _K.YES: _offer_yes,
            _K.NO: _offer_no,
            _K.VALUE: _offer_noted,
            _K.QUESTION: _offer_question,
            _K.REFUSAL: _offer_no,  # „Nebenoriu" to „Ar užregistruoti?"
            _K.FAREWELL: _offer_unclear,  # the head's end-confirm takes a goodbye first
            _K.OTHER_ANSWER: _offer_unclear,
            _K.UNCLEAR: _offer_unclear,
        },
        replaces_perception=False,
        lazy=True,
    ),
    Question(
        id="debt_news",
        owner="inform",
        mixed=BY_KIND,
        standing=True,
        is_open=dispute_may_open,
        expectation=_expectation("debt_news", "open"),
        handlers={
            _K.YES: _not_a_dispute,
            _K.NO: _not_a_dispute,
            _K.VALUE: _news_dispute,  # a dispute or a request for a person
            _K.QUESTION: _not_a_dispute,
            _K.REFUSAL: _not_a_dispute,
            _K.FAREWELL: _not_a_dispute,
            _K.OTHER_ANSWER: _not_a_dispute,
            _K.UNCLEAR: _not_a_dispute,
        },
        replaces_perception=False,
        lazy=True,
    ),
]
