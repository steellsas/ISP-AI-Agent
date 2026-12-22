"""The rule reader for the wrap-up after the news (D-29): an outage or a debt was told, and the
caller's next turns are read for a question about the news, a wish for more, a goodbye or a „no" to
„Ar dar kuo galiu padėti?", or content the agent should react to.

Rules only (no model call, D2). Context: `news_out` (the news was told) and `asked_more` (the
engine's last question was „Ar dar kuo galiu padėti?" — a registered question, not its words).

Signals:
- `asks_news` — a question about the news („Tai koks gedimas?", „pakartokite");
- `asks_fault` — when the fault told is fixed („O kada sutvarkys?"): answered from the news, never
  from the knowledge base;
- `handover` — the caller asks for a person („sujunkite su žmogumi"): the turn's VALUE, the engine
  offers to register it (people are reached only through a ticket); it is no wish for more;
- `asks_when` — a question when it will work or who comes when („Kada sutvarkysit?");
- `technician` — a request to send a technician („Atsiųskit meistrą"): the turn's VALUE too; a
  question about one („Ar meistras jau dirba?") or a refusal („meistro nereikia") is none;
- `asks_amount`, `asks_last_payment` — how much is owed, when the last payment came: after the debt
  news the engine answers from its facts;
- `wants_more` — „noriu dar paklausti": a stem that starts a word, so „Nebenoriu kalbėti" and
  „niekada" are not one;
- `content` — the turn says something: not a goodbye, not a backchannel, not a „no", not a wish
  to stop;
- `question` — a question by its form.
"""

from __future__ import annotations

from ...contract.locale import vocab
from ..contracts import AnswerKind, Expectation, Reading, SideFact

SIGNALS = (
    "asks_news",
    "asks_fault",
    "asks_amount",
    "asks_last_payment",
    "asks_when",
    "technician",
    "handover",
    "wants_more",
    "content",
    "question",
)
REFUSALS = ["stop"]

_K = AnswerKind


def _signals(exp: Expectation, text: str) -> list[str]:
    from ...perceive.detectors import (
        asks_about_news_text,
        asks_when_fixed_text,
        detect_farewell,
        detect_ticket_consent,
        is_backchannel,
        is_real_question,
        refuses_to_continue,
        starts_a_word,
    )
    from .debt import asks_amount, asks_last_payment, wants_handover

    signals = []
    if exp.context.get("news_out") and asks_about_news_text(text):
        signals.append("asks_news")
    if exp.context.get("news_out") and asks_when_fixed_text(text):
        signals.append("asks_fault")
    if exp.context.get("news_out") and asks_when(text):
        signals.append("asks_when")
    if exp.context.get("news_out") and asks_technician(text):
        signals.append("technician")
    if exp.context.get("news_out") and asks_amount(text):
        signals.append("asks_amount")
    if exp.context.get("news_out") and asks_last_payment(text):
        signals.append("asks_last_payment")
    if wants_handover(text):
        signals.append("handover")
    elif starts_a_word(text, vocab("inform_wants_more")):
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


def _words_of(text: str) -> list[str]:
    return [t.strip('.,!?…;:"„“()') for t in text.lower().split()]


def asks_when(text: str) -> bool:
    """„Kada sutvarkysit?", „Kiek laiko užtruks?" — a word of time and a word of the repair."""
    from ...perceive.detectors import starts_a_word

    if not starts_a_word(text, vocab("news_when_ask")):
        return False
    if starts_a_word(text, vocab("news_when_about")):
        return True
    if not starts_a_word(text, vocab("news_when_weak")):
        return False
    # „Kada bus?": only words of time, of waiting and fillers — nothing else is asked about.
    ask = " ".join(vocab("news_when_ask")).split()
    plain = (*ask, *vocab("news_when_fillers"), "laiko", "ilgai")
    words = [w for w in _words_of(text) if w]
    return all(w in plain or w.startswith(tuple(vocab("news_when_weak"))) for w in words)


def asks_technician(text: str) -> bool:
    """„Atsiųskit meistrą", „O jūs galite atsiųsti meistrą, kad…" — a technician and a verb of
    wanting one, neither denied nor asked about in time."""
    from ...perceive.detectors import denies_consent, starts_a_word

    words = _words_of(text)
    if denies_consent(text) or any(w.startswith(tuple(vocab("technician_denied"))) for w in words):
        return False
    if starts_a_word(text, vocab("news_when_ask")):
        return False
    if any(w.startswith(tuple(vocab("technician_send_alone"))) for w in words):
        return True  # „Atvažiuokit" needs no „meistras"
    return any(w.startswith(tuple(vocab("technician_nouns"))) for w in words) and any(
        w.startswith(tuple(vocab("technician_wanted"))) for w in words
    )


def garbled_done(text: str) -> bool:
    """The answer to our „Ar dar kuo galiu padėti?" that ends the call though speech recognition
    garbled the rest: a „ne" with at most `wrap_garbled_words_max` unknown words („Mhm. Ne, čia
    visai gado."), or a thank-you with unknown words („Vanžykiu…, už kas ačiū, sagar."). Never
    with a question mark, a number, a name („Ne, Tomas"), „dar" / „bet" or a word that says what
    is wrong or wanted (`wrap_not_done`)."""
    from ...contract import limits
    from ...contract.locale import vocab_set

    if "?" in text or any(ch.isdigit() for ch in text):
        return False
    known = vocab_set("answer_filler") | vocab_set("answer_settled") | vocab_set("wrap_thanks")
    raw = text.split()
    names = any(_names_someone(raw, i, known) for i in range(1, len(raw)))
    words = [w for w in _words_of(text) if w]
    if names or any(w.startswith(tuple(vocab("wrap_not_done"))) for w in words):
        return False
    low = " ".join(words)
    if set(words) & vocab_set("wrap_not_done_words") or any(
        " " in m and m in low for m in vocab("wrap_not_done_words")
    ):
        return False
    unknown = [w for w in words if len(w) > 1 and w not in known]
    if "ne" in words and len(unknown) <= limits.get("wrap_garbled_words_max"):
        return True
    return bool(set(words) & vocab_set("wrap_thanks"))


def _names_someone(raw: list[str], i: int, known: set[str]) -> bool:
    """A capitalised word inside the reply is a name („Ne, Tomas"); after a full stop only when it
    is the last word after a lone „Ne." and no word the answer otherwise knows („Ne. Tomas.")."""
    word = raw[i].strip('.,!…„"')
    if not word[:1].isupper():
        return False
    if not raw[i - 1].endswith((".", "!", "…")):
        return True
    return (
        i == len(raw) - 1 and raw[i - 1].strip(".!…").lower() == "ne" and word.lower() not in known
    )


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

    if "technician" in signals:
        return reading(_K.VALUE, "technician")
    if "handover" in signals:
        return reading(_K.VALUE, "handover")
    if {"asks_when", "asks_news", "asks_amount", "asks_last_payment", "question"} & set(signals):
        return reading(_K.QUESTION)
    if detect_farewell(text):
        return reading(_K.FAREWELL)
    if exp.context.get("asked_more") and "wants_more" not in signals and garbled_done(text):
        signals = [s for s in signals if s != "content"]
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


def read_handover_offer(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """„Su žmogumi sujungti negaliu … Ar registruoti?" after the outage news — a yes (a request
    for a person included), a no, a question (answered, the offer stands), a goodbye, a wish to
    stop, or unclear."""
    from ...perceive.detectors import (
        detect_farewell,
        detect_ticket_consent,
        is_real_question,
        refuses_to_continue,
    )
    from .debt import wants_handover

    def reading(kind: AnswerKind, value: str | None = None) -> tuple[Reading, bool]:
        return Reading(
            question_id=exp.question_id,
            kind=kind,
            value=value,
            quote=text.strip(),
            source="rule",
            confidence=1.0,
            signals=["handover"] if wants_handover(text) else [],
            utterance=text,
        ), True

    answer = detect_ticket_consent(text)
    if answer == "yes" or (answer is None and wants_handover(text)):
        return reading(_K.YES)
    if answer == "no":
        return reading(_K.NO)
    if is_real_question(text):
        return reading(_K.QUESTION)
    if detect_farewell(text):
        return reading(_K.FAREWELL)
    if refuses_to_continue(text):
        return reading(_K.REFUSAL, "stop")
    return reading(_K.UNCLEAR)


READERS = {"inform_wrap": read_inform_wrap, "wrap_handover": read_handover_offer}


def side_facts(exp: Expectation, text: str) -> list[SideFact]:
    return []


def adjust(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading


def check_value(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading
