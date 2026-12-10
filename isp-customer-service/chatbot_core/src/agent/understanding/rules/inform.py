"""The rule reader for the wrap-up after the news (D-29): an outage or a debt was told, and the
caller's next turns are read for a question about the news, a wish for more, a goodbye or a „no" to
„Ar dar kuo galiu padėti?", or content the agent should react to.

Rules only (no model call, D2). Context: `news_out` (the news was told) and `asked_more` (the
engine's last question was „Ar dar kuo galiu padėti?" — a registered question, not its words).

Signals:
- `asks_news` — a question about the news („Tai koks gedimas?", „pakartokite");
- `wants_more` — „noriu dar paklausti": a stem that starts a word, so „Nebenoriu kalbėti" and
  „niekada" are not one;
- `content` — the turn says something: not a goodbye, not a backchannel, not a „no", not a wish
  to stop;
- `question` — a question by its form.
"""

from __future__ import annotations

import re

from ...contract.locale import vocab
from ..contracts import AnswerKind, Expectation, Reading, SideFact

SIGNALS = ("asks_news", "wants_more", "content", "question")
REFUSALS = ["stop"]

_K = AnswerKind


def _signals(exp: Expectation, text: str) -> list[str]:
    from ...perceive.detectors import (
        asks_about_news_text,
        detect_farewell,
        detect_ticket_consent,
        is_backchannel,
        is_real_question,
        refuses_to_continue,
    )

    signals = []
    if exp.context.get("news_out") and asks_about_news_text(text):
        signals.append("asks_news")
    if _starts_a_word(text, vocab("inform_wants_more")):
        signals.append("wants_more")
    if is_real_question(text):
        signals.append("question")
    if (
        not detect_farewell(text)
        and not is_backchannel(text)
        and detect_ticket_consent(text) != "no"
        and not refuses_to_continue(text)
    ):
        signals.append("content")
    return signals


def _starts_a_word(text: str, stems: list[str]) -> bool:
    """A stem at the start of a word: „noriu" in „Noriu dar", not in „Nebenoriu" (a negation)."""
    words = re.findall(r"\w+", text.lower())
    joined = " " + " ".join(words) + " "
    return any(" " + stem.lower() in joined for stem in stems)


def read_inform_wrap(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    from ...perceive.detectors import (
        detect_farewell,
        detect_ticket_consent,
        detect_yes_no,
        refuses_to_continue,
    )
    from ...resolution import Outcome

    signals = _signals(exp, text)

    def reading(kind: AnswerKind, value: str | None = None) -> tuple[Reading, bool]:
        return Reading(
            question_id=exp.question_id,
            kind=kind,
            value=value,
            quote=text.strip(),
            source="rule",
            confidence=1.0,
            signals=signals,
            utterance=text,
        ), True

    if "asks_news" in signals or "question" in signals:
        return reading(_K.QUESTION)
    if detect_farewell(text):
        return reading(_K.FAREWELL)
    if detect_ticket_consent(text) == "no":
        return reading(_K.NO)
    if detect_yes_no(text) is Outcome.YES:
        return reading(_K.YES)
    if refuses_to_continue(text):
        return reading(_K.REFUSAL, "stop")
    if "content" in signals:
        return reading(_K.OTHER_ANSWER)
    return reading(_K.UNCLEAR)


READERS = {"inform_wrap": read_inform_wrap}


def side_facts(exp: Expectation, text: str) -> list[SideFact]:
    return []


def adjust(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading


def check_value(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading
