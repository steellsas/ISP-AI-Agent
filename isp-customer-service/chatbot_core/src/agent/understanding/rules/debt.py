"""The rule readers for the debt dialogue (D-11, D-29): after the debt news, the caller disputes it
or asks for a person; the engine asks for the payment details (when, how, how much), checks a bare
sum („39 sol." — „Ar teisingai — 39 €?") and offers to register it for the responsible person.

These questions read with the rules only (no model call, D2).

Parts (each with the caller's words): `when`, `how`, `amount` — the payment as said; `bare_amount`
— a lone number for the asked sum; `first_amount` — the first sum said („Ne, 50. 5 0."); `said` —
the caller's words for the ticket note, fillers dropped (a quote moved without matching).

Signals:
- `dispute` — the caller disagrees with the debt or does not understand it;
- `handover` — the caller asks for a person („užregistruokit", „sujunkite su buhalterija");
- `paid` — the caller says they paid (a payment detail or a payment word);
- `asks` — a question by its form („Jūs to nematot?"), kept for the responsible person.
"""

from __future__ import annotations

import re

from ...contract.locale import vocab
from ..contracts import AnswerKind, Expectation, Part, Reading, SideFact

SIGNALS = ("dispute", "handover", "paid", "asks")
REFUSALS = ["stop"]

_K = AnswerKind


# --- the language helpers (the legacy path and the barge-in read them too) ---------------------


def disputes_debt(text: str | None) -> bool:
    """The caller disagrees with the debt or does not understand it."""
    from ...perceive.payment_claim import read_payment_claim

    low = (text or "").lower()
    if not any(m in low for m in vocab("debt_dispute")):
        # „Liepos mėnesį 40 eur" after the debt news is a payment claim without the verb.
        claim = read_payment_claim(text)
        return bool(claim.get("amount") and claim.get("when"))
    # „O kiek nemokėjau?" asks for the amount we have just said — it is answered from the news,
    # not offered to the responsible person. The bare „mokėjau" inside „ne mokėjau" is no
    # „aš mokėjau". A real objection still wins.
    if any(m in low for m in vocab("debt_amount_question")):
        return any(m in low for m in vocab("debt_dispute_strong"))
    return True


def wants_handover(text: str | None) -> bool:
    """„Užregistruokit", „sujunkite su buhalterija" — the caller asks for a person.

    The request is a stem at the start of a word, so „nesujunkite" is none; a denial word
    („nereikia", „nenoriu") cancels it, and so does a „ne" right before it („ne su žmogumi"),
    while a bare „ne" answering our last question does not („Ne, aš noriu, kad sujungtumėt su
    žmogumi")."""
    from ...perceive.detectors import denies_consent, starts_a_word

    if denies_consent(text):
        return False
    return starts_a_word(text, vocab("debt_handover_request"), not_after=vocab("handover_negation"))


def says_paid(text: str | None) -> bool:
    """A payment detail or a payment word in the reply."""
    from ...perceive.payment_claim import read_payment_claim

    low = (text or "").lower()
    return bool(read_payment_claim(text)) or any(m in low for m in vocab("payment_claim_words"))


def debt_consent(text: str | None) -> str | None:
    """The answer to „Ar registruoti?" in a dispute — „pasižiūrėkit" asks us to check: a yes."""
    from ...perceive.detectors import detect_ticket_consent

    answer = detect_ticket_consent(text)
    if answer is None and any(m in (text or "").lower() for m in vocab("debt_consent_extra")):
        return "yes"
    return answer


def asks_a_question(text: str | None) -> bool:
    """A question by its form — „nežinau, kaip čia" is not one, „kodėl nematot?" is."""
    from ...perceive.detectors import is_real_question

    t = (text or "").strip()
    low = t.lower()
    opens = low.split()[:2]
    if "?" in t and any(m in low for m in vocab("debt_objection_asked")):
        # „Jūs to nematot?" — an objection asked, though no question word is in it.
        return True
    return is_real_question(t) and (
        "?" in t or any(w in vocab("debt_question_openers") for w in opens)
    )


def clean_said(text: str | None) -> str:
    """The caller's words for a ticket: no fillers, no dots of a cut sentence."""
    out = re.sub(r"\b(m{2,}|e{2,}|hmm+|aaa+)\b[.,]*", "", text or "", flags=re.IGNORECASE)
    out = re.sub(r"\.{2,}|…", "", out)
    return re.sub(r"\s+", " ", out).strip(" ,")


# --- the readers -------------------------------------------------------------------------------


def _bits(text: str) -> tuple[list[Part], list[str]]:
    """What every debt reply carries besides its kind: the payment parts and the signals."""
    from ...perceive.payment_claim import PARTS, bare_amount, first_amount, read_payment_claim

    quote = text.strip()
    claim = read_payment_claim(text)
    parts = [Part(key=p, value=claim[p], quote=quote) for p in PARTS if claim.get(p)]
    bare = bare_amount(text)
    if bare:
        parts.append(Part(key="bare_amount", value=bare, quote=quote))
    first = first_amount(text)
    if first:
        parts.append(Part(key="first_amount", value=first, quote=quote))
    said = clean_said(text)
    if said:
        parts.append(Part(key="said", value=said, quote=quote))
    signals = []
    if disputes_debt(text):
        signals.append("dispute")
    if wants_handover(text):
        signals.append("handover")
    if says_paid(text):
        signals.append("paid")
    if asks_a_question(text):
        signals.append("asks")
    return parts, signals


def _reading(
    exp: Expectation, text: str, kind: AnswerKind, value: str | None = None
) -> tuple[Reading, bool]:
    parts, signals = _bits(text)
    return Reading(
        question_id=exp.question_id,
        kind=kind,
        value=value,
        quote=text.strip(),
        source="rule",
        confidence=1.0,
        parts=parts,
        signals=signals,
        utterance=text,
    ), True


def _payment_said(text: str) -> bool:
    from ...perceive.payment_claim import bare_amount, read_payment_claim

    return bool(read_payment_claim(text) or bare_amount(text))


def _rest(exp: Expectation, text: str) -> tuple[Reading, bool]:
    """A reply that is no answer of its own: a question, a goodbye, a wish to stop, or nothing."""
    from ...perceive.detectors import detect_farewell, is_real_question, refuses_to_continue

    if asks_a_question(text) or is_real_question(text):
        return _reading(exp, text, _K.QUESTION)
    if detect_farewell(text):
        return _reading(exp, text, _K.FAREWELL)
    if refuses_to_continue(text):
        return _reading(exp, text, _K.REFUSAL, "stop")
    return _reading(exp, text, _K.UNCLEAR)


def read_debt_news(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """A turn after the debt news: a dispute or a request for a person is the VALUE; anything else
    („Aišku, ačiū, sumokėsiu", „O kiek nemokėjau?") is not this dialogue's."""
    from ...perceive.detectors import detect_ticket_consent

    if disputes_debt(text) or wants_handover(text):
        return _reading(exp, text, _K.VALUE, "dispute")
    consent = detect_ticket_consent(text)
    reading = _rest(exp, text)
    if reading[0].kind == _K.UNCLEAR and consent in ("yes", "no"):
        return _reading(exp, text, _K.YES if consent == "yes" else _K.NO)
    if reading[0].kind == _K.UNCLEAR:
        return _reading(exp, text, _K.OTHER_ANSWER)
    return reading


def read_debt_facts(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """„Kada, kaip ir kiek mokėjote?" — the details; with a sum being checked („Ar teisingai —
    39 €?", `exp.context["amount_check"]`) a yes or a no answers the check first."""
    from ...perceive.detectors import detect_yes_no
    from ...resolution import Outcome

    if exp.context.get("amount_check"):
        answer = detect_yes_no(text)
        if answer == Outcome.YES:
            return _reading(exp, text, _K.YES)
        if answer == Outcome.NO:
            return _reading(exp, text, _K.NO)
    if _payment_said(text):
        return _reading(exp, text, _K.VALUE)
    return _rest(exp, text)


def read_debt_offer(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """„Ar užregistruoti atsakingam asmeniui?" — a yes („pasižiūrėkit", a request for a person
    included), a no, a question (explained), more payment details (noted), or unclear."""
    answer = debt_consent(text)
    if answer == "yes" or (answer is None and wants_handover(text)):
        return _reading(exp, text, _K.YES)
    if answer == "no":
        return _reading(exp, text, _K.NO)
    if asks_a_question(text):
        return _reading(exp, text, _K.QUESTION)
    from ...perceive.payment_claim import read_payment_claim

    if read_payment_claim(text):
        return _reading(exp, text, _K.VALUE)
    from ...perceive.detectors import detect_farewell, refuses_to_continue

    if detect_farewell(text):
        return _reading(exp, text, _K.FAREWELL)
    if refuses_to_continue(text):
        return _reading(exp, text, _K.REFUSAL, "stop")
    return _reading(exp, text, _K.UNCLEAR)


READERS = {
    "debt_news": read_debt_news,
    "debt_facts": read_debt_facts,
    "debt_offer": read_debt_offer,
}


# --- after any reading -------------------------------------------------------------------------


def side_facts(exp: Expectation, text: str) -> list[SideFact]:
    return []


def adjust(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading


def check_value(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading
