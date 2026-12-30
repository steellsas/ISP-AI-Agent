"""Request rules (D-11, owner 2026-09-16) — what the agent registers or answers, not solves.

A `register` intent (a bill, a contract, moving, a wish) is outside the agent's knowledge:
it is never answered or explained. After identification the caller's own words become a
ticket of the intent's type for the responsible person, through the same contact dialogue
a fault ticket uses. An `answer` intent (the status of a registration) is answered from
the customer's open tickets.

The debt dialogue reads the caller through the understanding layer (D-29,
`understanding/rules/debt.py`): three questions, a handler per answer kind.

Open states, each with its asker, its closer and its cap:
- `debt_offer == "facts"` — one detail asked at a time by `_facts` (`debt_part_asked`), each at
  most `debt_part_asks_max` times and all together `debt_claim_asks_max`; closed by `_offer` (the
  details in, not remembered or past the caps, a wish to stop, a request for a person). A lone
  number is read as the asked detail only on the caller's next turn (`debt_part_asked_turn`);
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
      "ask_first" — the caller says they paid: ask for the first missing detail;
      "ask_facts" — a detail came in: ask for the next one;
      "ask_again" — the asked detail was not in the answer: the same question once more;
      "facts_question" — a question while the details are asked: answered, then asked again;
      "offer"     — the details are in (or it is not about a payment): offer to register;
      "explain"   — a question while the offer stands: what the agent sees, then the offer;
      "noted"     — more payment details after the offer: noted, the offer asked again;
      "clarify"   — an unclear answer to the offer: asked again, never taken as a no;
      "unanswered" — the offer was left unanswered too often: nothing registered, the wrap-up goes on;
      "start"     — yes: the contact dialogue starts;
      "start_corrected" — yes, and a detail changed in the same breath: said back first;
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


def _note(state: Any, reading: Reading) -> bool:
    """What the caller said in the dispute: the payment details and their questions. True when a
    detail was added or changed."""
    from ...perceive.payment_claim import PARTS, merge_claim, with_day

    c = state.closing
    before = c.debt_claim
    said_claim = {p: reading.part(p) for p in PARTS if reading.part(p)}
    if reading.part("day") and not said_claim.get("when"):
        said_claim["when"] = with_day(before, reading.part("day"))
    c.debt_claim = merge_claim(before, said_claim)
    said = reading.part("said")
    answered = reading.has("asks_amount") or reading.has("asks_last_payment")
    if said and reading.has("asks") and not answered and said not in c.debt_questions:
        c.debt_questions = [*c.debt_questions, said]
    return c.debt_claim != before


def _offer(state: Any, rt: Any) -> str:
    from ..question import register

    state.closing.debt_offer = "asked"
    state.closing.debt_part_asked = None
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
        return _open_facts(state, rt, reading)
    _note(state, reading)
    return _offer(state, rt)


def _not_a_dispute(state: Any, rt: Any, reading: Reading) -> None:
    """„Aišku, ačiū, sumokėsiu", „O kiek nemokėjau?" — the wrap-up answers it."""
    return None


# debt_facts: „Kada mokėjote?" → „Kokią sumą sumokėjote?" → „Kaip mokėjote…?"


def _open_facts(state: Any, rt: Any, reading: Reading) -> str:
    state.closing.debt_offer = "facts"
    return _facts(state, rt, reading)


def _next_part(state: Any) -> str | None:
    """The detail to ask for: the first one missing that may still be asked."""
    from ...contract import limits
    from ...perceive.payment_claim import missing_parts

    c = state.closing
    if sum(c.debt_part_asks.values()) >= limits.get("debt_claim_asks_max"):
        return None
    return next(
        (
            p
            for p in missing_parts(c.debt_claim)
            if p not in c.debt_parts_unknown
            and c.debt_part_asks.get(p, 0) < limits.get("debt_part_asks_max")
        ),
        None,
    )


def _facts(state: Any, rt: Any, reading: Reading) -> str:
    """Any answer while the details are asked: what it holds is noted, then the next missing
    detail — or the offer, once there is nothing left to ask."""
    from ..question import register

    c = state.closing
    asked, due = c.debt_part_asked, _answer_due(state, c.debt_part_asked_turn)
    changed = _note(state, reading)
    if asked and due and reading.has("dont_know") and not c.debt_claim.get(asked):
        c.debt_parts_unknown = [*c.debt_parts_unknown, asked]
    part = _next_part(state)
    if part is None or reading.has("handover") or reading.kind == _K.REFUSAL:
        return _offer(state, rt)
    # The opening „Kaip tai skola, aš sumokėjau" is the dispute itself and gets the plain ask;
    # after a turn another rule took the question is asked again with no „neišgirdau".
    if asked is None:
        action = "ask_first"
    elif _asks(reading):
        action = "facts_question"
    elif due and part == asked and not changed:
        action = "ask_again"
    else:
        action = "ask_facts"
    c.debt_part_asked = part
    c.debt_part_asked_turn = _caller_turn(state)
    c.debt_part_asks = {**c.debt_part_asks, part: c.debt_part_asks.get(part, 0) + 1}
    register(state, rt, "inform", "debt_claim")
    rt.tracer.emit("decision", intent="debt_offer", action=action, part=part)
    return action


def _asks(reading: Reading) -> bool:
    return any(reading.has(s) for s in ("asks", "asks_amount", "asks_last_payment"))


# debt_offer: „Ar užregistruoti atsakingam asmeniui?"


def _offer_yes(state: Any, rt: Any, reading: Reading) -> str:
    from ..question import clear

    had = bool(debt_claim_text(state))
    changed = _note(state, reading)
    state.closing.debt_offer = "answered"
    clear(state, rt, "debt_offer")
    start_request(state, rt, "billing_request")
    return "start_corrected" if had and changed else "start"


def _first_claim(state: Any, reading: Reading) -> bool:
    """„Aš jau sumokėjau" to an offer made before any payment was spoken of (the wrap-up's cap,
    „nesutinku su skola"): the details were never asked. A detail said right away is noted
    instead, and a question („Kodėl nematote mano mokėjimo?") claims nothing."""
    from ...perceive.payment_claim import PARTS

    c = state.closing
    if not reading.has("paid") or reading.has("denies") or reading.kind == _K.QUESTION:
        return False
    said = any(reading.part(p) for p in (*PARTS, "day"))
    return not (c.debt_part_asks or c.debt_claim or said)


def _offer_no(state: Any, rt: Any, reading: Reading) -> str:
    """A no — unless it corrects („Ne, 49 mokėjau": read back again) or claims the payment for the
    first time („Ne, aš jau sumokėjau")."""
    from ...perceive.payment_claim import PARTS
    from ..question import clear

    if not reading.has("denies"):
        if _first_claim(state, reading):
            return _open_facts(state, rt, reading)
        if any(reading.part(p) for p in (*PARTS, "day")):
            return _offer_noted(state, rt, reading)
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

    if _first_claim(state, reading):
        return _open_facts(state, rt, reading)
    if _explained_enough(state):
        return _offer_unclear(state, rt, reading)
    _note(state, reading)
    register(state, rt, "inform", "debt_offer")
    state.closing.debt_offer_asked_turn = _caller_turn(state)
    rt.tracer.emit("decision", intent="debt_offer", action="noted")
    return "noted"


def _offer_unclear(state: Any, rt: Any, reading: Reading) -> str:
    if _first_claim(state, reading):
        return _open_facts(state, rt, reading)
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


# --- the figures the caller asks for (K11) --------------------------------------------------------


def debt_figures(state: Any, rt: Any, reading: Reading) -> str:
    """The sum owed, the last payment — what the caller asked about, from the news' facts; empty
    when they asked for neither. What is said here the context card may then hold."""
    from ...contract.locale import phrase
    from ...inform import inform_text

    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    said = []
    if reading.has("asks_amount"):
        text = inform_text(state, rt, reason, key="amount_key", fallback=False)
        said.append(text or phrase("faq.debt_amount"))
        if text:
            mark_told(state, "amount")
    if reading.has("asks_last_payment"):
        text = inform_text(state, rt, reason, key="last_payment_key", fallback=False)
        said.append(text or phrase("inform.billing_suspended.last_payment_unknown"))
        if text:
            mark_told(state, "last_payment")
    return " ".join(said)


def mark_told(state: Any, figure: str) -> None:
    if figure not in state.closing.debt_told:
        state.closing.debt_told = [*state.closing.debt_told, figure]


def _said_day(claim: dict[str, str]) -> str | None:
    import re

    m = re.search(r"(\d{1,2}) d\.", claim.get("when") or "")
    return m.group(1) if m else None


# --- the questions -------------------------------------------------------------------------------


def _expectation(question_id: str, expects: str):
    def build(state: Any, rt: Any) -> Expectation:
        c = state.closing
        context: dict[str, Any] = {}
        if question_id == "debt_facts" and _answer_due(state, c.debt_part_asked_turn):
            context["asked"] = c.debt_part_asked
            context["corrects"] = c.debt_part_asked == "how"
            context["day"] = _said_day(c.debt_claim)
        elif question_id == "debt_offer":
            context["corrects"] = bool(c.debt_claim)
        return Expectation(
            question_id=question_id,
            expects=expects,
            anchor=state.dialog.last_question or "",
            refusals=["stop"],
            use_llm=False,
            irreversible=[_K.YES] if question_id == "debt_offer" else [],
            context=context,
        )

    return build


QUESTIONS = [
    Question(
        id="debt_facts",
        owner="inform",
        mixed=BY_KIND,
        is_open=lambda s: s.closing.debt_offer == "facts" and _debt_news_open(s),
        expectation=_expectation("debt_facts", "value"),
        handlers={
            _K.YES: _facts,
            _K.NO: _facts,
            _K.VALUE: _facts,
            _K.QUESTION: _facts,  # answered, the detail asked again
            _K.REFUSAL: _facts,  # no more details: the offer
            _K.FAREWELL: _facts,  # the head's end-confirm takes a goodbye first
            _K.OTHER_ANSWER: _facts,
            _K.UNCLEAR: _facts,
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
