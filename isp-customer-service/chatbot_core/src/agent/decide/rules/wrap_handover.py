"""The wrap-up after the news (D-29): a wish for a person, and the cap on the wrap-up's turns.

People are reached only through a ticket: when the caller asks for a person after the news, the
engine offers to register it — the speaker never promises a call. After the DEBT news the debt
dialogue makes that offer (`requests.py`); after the OUTAGE news it is made here. The wrap-up
also ends within `wrap_turns_max` turns, whichever path took them (a reaction, an answer, a
wish for more, „anything else?").

Open states, each with its asker, its closer and its cap:
- `handover_offer == "asked"` — asked by `offer` (a request for a person, or the cap); closed by a
  yes (the registration starts), a no or a wish to stop („declined"), a goodbye, or
  `handover_offer_clarify_max` unclear answers („unanswered"); a question is answered up to
  `handover_offer_explain_max` times (the news again only if the wrap-up has not repeated it), then
  taken as unclear; an answer after a turn another rule
  took is not read — the offer is asked again (not counted: the caller was not unclear).
- `handover_offers` — fresh offers after the news, debt and outage together, at most
  `news_handover_offers_max`; a later request is told it goes only through a registration.
- `wrap_turns` — every caller turn after the news that did not end the call, counted by
  `counted`; past `wrap_turns_max` the engine offers to register once (unless an offer was
  turned down or the offers are spent: then goodbye) — the call never ends on a goodbye with
  nothing offered (`wrap_capped`: a no or an unclear answer to that offer ends the call). The silence goodbye the caller spoke over leaves one
  turn (`after_silence_goodbye`).
"""

from __future__ import annotations

from typing import Any

from ...contract import limits
from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import BY_KIND, Question
from ..plan import TurnPlan

_K = AnswerKind
_OWNER = "wrap"
_KEY = "handover_offer"


# --- the turn count -------------------------------------------------------------------------------


def counted(state: Any, rt: Any, plan: TurnPlan) -> TurnPlan:
    """A wrap-up turn that did not end the call, start a registration or put an offer out counts;
    past the cap the engine's last word replaces it."""
    c = state.closing
    if plan.action.type == "close" or state.ticket.stage or state.ticket.ticket_id:
        return plan
    if c.handover_offer == "asked" or c.debt_offer == "asked":
        return plan
    c.wrap_turns += 1
    if c.wrap_turns <= limits.get("wrap_turns_max"):
        return plan
    return cap_plan(state, rt)


def cap_plan(state: Any, rt: Any) -> TurnPlan:
    """The wrap-up has run its turns: one offer to register the caller's question for a person —
    goodbye only when an offer was turned down or the offers are spent."""
    from .reply import _words, wrap_goodbye
    from .requests import _offer, dispute_may_open

    c = state.closing
    c.wrap_capped = True
    # „answered" with nothing registered: the caller took a registration and cancelled it.
    turned_down = ("declined", "unanswered", "answered")
    debt = _debt_news(state)
    may_offer = (
        offers_left(state)
        and c.handover_offer not in turned_down
        and c.debt_offer not in turned_down
        and not state.ticket.request_type
        # After the debt news the offer is the debt dialogue's: it registers for accounting.
        and (not debt or dispute_may_open(state))
    )
    rt.tracer.emit("decision", intent="wrap_up", action="cap", offer=bool(may_offer))
    if may_offer and debt:
        from ...contract.locale import phrase

        _offer(state, rt)
        return _words("inform.cap_offer", phrase("identification.cap_offer"))
    if may_offer:
        return offer(state, rt, "identification.cap_offer")
    return wrap_goodbye(state, rt)


def after_silence_goodbye(state: Any) -> None:
    """The caller spoke over the silence goodbye: the wrap-up gets one more turn, not a new round."""
    from .reply import wrap_open

    if wrap_open(state):
        c = state.closing
        c.wrap_turns = max(c.wrap_turns, limits.get("wrap_turns_max"))


def offers_left(state: Any) -> bool:
    return state.closing.handover_offers < limits.get("news_handover_offers_max")


def _debt_news(state: Any) -> bool:
    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    from ...faults import verdict_flag

    return verdict_flag(reason, "inform") == "debt"


# --- the request for a person ---------------------------------------------------------------------


def handover_request(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """„Sujunkite su žmogumi" in the wrap-up: the offer to register it, or — the offers spent — that
    a person is reached only through a registration."""
    from ...contract.locale import phrase
    from .reply import _words, asked_anything_else

    if offers_left(state) and not state.ticket.request_type:
        return offer(state, rt, "identification.handover_offer")
    rt.tracer.emit("decision", intent="handover_offer", action="spent")
    asked_anything_else(state, rt)
    return _words("inform.handover_spent", phrase("identification.handover_offered_before"))


def offer(state: Any, rt: Any, key: str) -> TurnPlan:
    from ...contract.locale import phrase
    from ..question import register
    from .reply import _words

    c = state.closing
    c.handover_offer = "asked"
    c.handover_offers += 1
    c.handover_offer_asked_turn = _caller_turn(state)
    register(state, rt, _OWNER, _KEY)
    rt.tracer.emit("decision", intent="handover_offer", action="ask")
    return _words("inform.handover_offer", phrase(key))


def offer_turn(state: Any, rt: Any, user_input: str | None) -> TurnPlan:
    """The caller's turn while the offer is out."""
    from ..dispatch import dispatch, may_read, read_free

    if not may_read(state, "wrap_handover") or (
        _caller_turn(state) > state.closing.handover_offer_asked_turn + 1
    ):
        # Another rule took the turn after the offer (an address question): a late answer may
        # answer that question — the offer is asked again.
        rt.tracer.emit("decision", intent="handover_offer", action="stale")
        return _ask_again(state, rt)
    return dispatch("wrap_handover", read_free(state, rt, "wrap_handover", user_input), state, rt)


def _caller_turn(state: Any) -> int:
    return len(state.intake.heard_utterances or [])


def _ask_again(state: Any, rt: Any) -> TurnPlan:
    from ...contract.locale import phrase
    from ..question import register
    from .reply import _words

    register(state, rt, _OWNER, _KEY)
    state.closing.handover_offer_asked_turn = _caller_turn(state)
    return _words("inform.handover_offer", phrase("identification.handover_clarify"))


def _yes(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    from ...execute.ticket import request_ticket
    from ..question import clear
    from .reply import _words
    from .ticket import ticket_question_turn

    state.closing.handover_offer = "answered"
    clear(state, rt, _KEY)
    request_ticket(state, rt, "zmogaus_prasymas", request_type="call_unfinished")
    return _words(*ticket_question_turn(state, rt))


def _no(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    from ...contract.locale import phrase
    from ..question import clear
    from .reply import _words, asked_anything_else, wrap_goodbye

    state.closing.handover_offer = "declined"
    clear(state, rt, _KEY)
    rt.tracer.emit("decision", intent="handover_offer", action="declined")
    if state.closing.wrap_capped:
        return wrap_goodbye(state, rt)
    asked_anything_else(state, rt)
    return _words("inform.handover_declined", phrase("identification.debt_declined"))


def _question(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """A question while the offer stands: what the news said, then the offer once more."""
    from ...contract.locale import phrase
    from ...inform import inform_text
    from ..question import register
    from .reply import _words

    c = state.closing
    if c.handover_offer_explained >= limits.get("handover_offer_explain_max"):
        return _unclear(state, rt, reading)
    c.handover_offer_explained += 1
    register(state, rt, _OWNER, _KEY)
    c.handover_offer_asked_turn = _caller_turn(state)
    rt.tracer.emit("decision", intent="handover_offer", action="explain")
    # The news is said again once in the wrap-up (`wrap_news_repeats`), never word for word again.
    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    seen = ""
    if c.wrap_news_repeats < 1:
        seen = inform_text(state, rt, reason, key="asked_again_key") or ""
    if not seen:
        return _words("inform.handover_explain", phrase("identification.debt_cannot_answer"))
    c.wrap_news_repeats += 1
    return _words("inform.handover_explain", f"{seen} {phrase('identification.handover_clarify')}")


def _farewell(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    from ..question import clear
    from .reply import wrap_goodbye

    state.closing.handover_offer = "unanswered"
    clear(state, rt, _KEY)
    return wrap_goodbye(state, rt)


def _unclear(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """An unclear answer is never a no: asked again up to the cap, then left unanswered —
    nothing registered; the wrap-up goes on (or ends, when the cap had made the offer)."""
    from ...contract.locale import phrase
    from ..question import clear, register
    from .reply import _words, asked_anything_else, wrap_goodbye

    c = state.closing
    if c.handover_offer_unclear >= limits.get("handover_offer_clarify_max"):
        c.handover_offer = "unanswered"
        clear(state, rt, _KEY)
        rt.tracer.emit("decision", intent="handover_offer", action="unanswered")
        if c.wrap_capped:
            return wrap_goodbye(state, rt)
        asked_anything_else(state, rt)
        return _words("inform.handover_unanswered", phrase("identification.debt_unanswered"))
    c.handover_offer_unclear += 1
    register(state, rt, _OWNER, _KEY)
    c.handover_offer_asked_turn = _caller_turn(state)
    rt.tracer.emit(
        "decision", intent="handover_offer", action="clarify", n=c.handover_offer_unclear
    )
    return _words("inform.handover_offer", phrase("identification.handover_clarify"))


def _expectation(state: Any, rt: Any) -> Expectation:
    return Expectation(
        question_id="wrap_handover",
        expects="yes_no",
        anchor=state.dialog.last_question or "",
        refusals=["stop"],
        use_llm=False,
        irreversible=[AnswerKind.YES, AnswerKind.FAREWELL],
    )


QUESTIONS = [
    Question(
        id="wrap_handover",
        owner="inform",
        mixed=BY_KIND,
        is_open=lambda s: s.closing.handover_offer == "asked" and not s.closing.case_closed,
        expectation=_expectation,
        handlers={
            _K.YES: _yes,
            _K.NO: _no,
            _K.VALUE: _unclear,
            _K.QUESTION: _question,
            _K.REFUSAL: _no,  # „Nebenoriu" to „Ar registruoti?"
            _K.FAREWELL: _farewell,  # the head closes a goodbye first; this is its backstop
            _K.OTHER_ANSWER: _unclear,
            _K.UNCLEAR: _unclear,
        },
        replaces_perception=False,
        lazy=True,
    )
]
