"""The reply layer's text reading before the understanding layer (D-29): `UNDERSTANDING=legacy`
until N4. The reading is unchanged; the layer path reads the free-turn, caller-name and
inform-wrap readings (`reply.py`)."""

from __future__ import annotations

from typing import Any


def asks_which_address(user_input: str | None) -> bool:
    from ...contract.locale import vocab
    from ...perceive.detectors import is_real_question

    return bool(
        user_input
        and any(w in user_input.lower() for w in vocab("address_topic_words"))
        and any(k in user_input.lower() for k in vocab("which_words"))
        and is_real_question(user_input)
    )


def bare_negation(user_input: str | None) -> bool:
    from ...perceive.detectors import is_bare_negation

    return is_bare_negation(user_input)


def question_to_pass(state: Any, user_input: str | None) -> bool:
    """An off-script question the narrator answers (the spelling answer, a question about the news
    and „kaip galit padėt?" before identification are not)."""
    from ...contract.locale import vocab
    from ...perceive.detectors import asks_about_the_news, is_real_question

    return bool(
        user_input
        and is_real_question(user_input)
        and user_input.lower().count(" kaip ") < 2
        and not asks_about_the_news(state, user_input)
        and not (
            not state.identity.customer_id
            and any(m in user_input.lower() for m in vocab("help_request"))
        )
    )


def inform_wrap(state: Any, rt: Any, user_input: str | None):
    """The wrap-up after the news, read from the text."""
    from ...contract.locale import vocab
    from ...perceive.detectors import (
        asks_about_the_news,
        detect_farewell,
        detect_ticket_consent,
        is_backchannel,
        is_real_question,
    )
    from .reply import wrap_news_answer, wrap_rest, wrap_wants_more

    if asks_about_the_news(state, user_input):
        plan = wrap_news_answer(state, rt)
        if plan is not None:
            return plan
    low = (user_input or "").lower()
    wants_more = (
        is_real_question(user_input)
        or any(m in low for m in vocab("inform_wants_more"))
        or _yes_to_more(state, user_input)
    )
    if wants_more:
        return wrap_wants_more(state, rt)
    # „Ne." to „Ar dar kuo galiu padėti?" is the answer that ends the call.
    content = (
        bool(user_input)
        and not detect_farewell(user_input)
        and not is_backchannel(user_input)
        and detect_ticket_consent(user_input) != "no"
    )
    return wrap_rest(state, rt, content)


def _yes_to_more(state: Any, user_input: str | None) -> bool:
    """„Taip." answering OUR „Ar dar turite klausimų?" means they have one (a bare yes is not a
    backchannel to the wrap-up)."""
    from ...contract.locale import vocab
    from ...perceive.detectors import detect_farewell, detect_yes_no
    from ...resolution import Outcome

    asked = (state.dialog.last_question or "").lower()
    return (
        detect_yes_no(user_input) is Outcome.YES
        and not detect_farewell(user_input)  # „Taip, viso gero" is the goodbye
        and any(m in asked for m in vocab("offer_more_markers"))
    )


def introduced(said: str) -> tuple[str | None, str]:
    """(the name the caller gave of their own, the caller's relation) in an earlier sentence."""
    from ...perceive.caller import detect_caller_relation, introduced_name

    return introduced_name(said), detect_caller_relation(said)
