"""The rule readers for the debt dialogue (D-11, D-29): after the debt news, the caller disputes it
or asks for a person; the engine asks for the payment one detail at a time (when, how much, how)
and offers to register it, reading back what it heard.

These questions read with the rules only (no model call, D2).

Parts (each with the caller's words): `when`, `how`, `amount` — the payment as said; `day` — a day
with no month, for the detail that was asked or corrected („15."); `said` — the caller's words for
the ticket note, fillers dropped (a quote moved without matching). A lone number is a day or a sum
only by the question that is out (`exp.context["asked"]`) or as a correction („Ne, 49 mokėjau").

Signals:
- `dispute` — the caller disagrees with the debt or does not understand it;
- `handover` — the caller asks for a person („užregistruokit", „sujunkite su buhalterija");
- `paid` — the caller says they paid (a payment detail or a payment word);
- `asks` — a question by its form („Jūs to nematot?"), kept for the responsible person;
- `asks_amount`, `asks_last_payment` — how much is owed, when the last payment came: the engine
  answers these from its facts;
- `dont_know` — „nepamenu": the asked detail is left out;
- `denies` — a denial word („nereikia"): a no to the offer whatever else the turn holds.
"""

from __future__ import annotations

import re

from ...contract.locale import vocab
from ..contracts import AnswerKind, Expectation, Part, Reading, SideFact

SIGNALS = (
    "dispute",
    "handover",
    "paid",
    "asks",
    "asks_amount",
    "asks_last_payment",
    "dont_know",
    "denies",
)
REFUSALS = ["stop"]

_K = AnswerKind


# --- the language helpers (the legacy path and the barge-in read them too) ---------------------


def asks_last_payment(text: str | None) -> bool:
    """„Kada paskutinį kartą mokėjau?" — not „paskutinį kartą mokėjau vakar", a claim."""
    low = (text or "").lower()
    return bool(
        re.search(r"\b(kada|kiek|koks|kokia|kelint\w*)\b[^.!?]*paskutin[^.!?]*mok", low)
        or re.search(r"paskutin[^.!?]*mok[^.!?]*\b(kada|koks)\b", low)
    )


def asks_amount(text: str | None) -> bool:
    """„Kiek aš skolingas?", „Kokia suma?" — the sum of the debt, no dispute with it in the same
    sentence („Kaip tai skola? Kiek aš skolingas? Aš sumokėjau" asks it beside the dispute)."""
    sentences = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return any(_asks_amount_in(s) for s in sentences)


def _asks_amount_in(text: str) -> bool:
    low = text.lower()
    if asks_last_payment(text) or any(m in low for m in vocab("debt_not_amount")):
        return False
    if any(m in low for m in vocab("debt_dispute_strong")):
        return False
    # „Kiek ne mokėjau?": speech recognition splits the word. Only right after „kiek".
    low = re.sub(r"\bkiek ne (?=mok)", "kiek ne", low)
    words = re.findall(r"\w+", low)

    def pair(measure: tuple[str, ...], nouns: tuple[str, ...]) -> bool:
        return any(w in measure for w in words) and any(w.startswith(tuple(nouns)) for w in words)

    return pair(vocab("debt_measure_words"), vocab("debt_amount_nouns")) or pair(
        vocab("debt_which_words"), vocab("debt_which_nouns")
    )


def _without_figure_questions(text: str) -> str:
    """The reply without its questions about the sum owed or the last payment: „Lapkričio 15. O
    kiek aš skolingas?" still says the day. A clause opened by „o" or „bet" is a sentence of its
    own; a question about the debt alone („Kiek skolingas už liepą?") leaves nothing."""
    parts = re.split(r"(?<=[.!?])\s+|,\s*(?=(?:o|bet)\b)", text)
    return " ".join(p for p in parts if not (asks_amount(p) or asks_last_payment(p))).strip()


def _without_last_payment_question(text: str) -> str:
    return " ".join(x for x in re.split(r"(?<=[.!?])\s+", text) if not asks_last_payment(x))


def disputes_debt(text: str | None) -> bool:
    """The caller disagrees with the debt or does not understand it."""
    from ...perceive.payment_claim import read_payment_claim

    text = _without_last_payment_question(text or "")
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


def _bits(exp: Expectation, text: str) -> tuple[list[Part], list[str]]:
    """What every debt reply carries besides its kind: the payment parts and the signals."""
    from ...perceive.detectors import denies_consent
    from ...perceive.payment_claim import PARTS

    quote = text.strip()
    said_parts = _payment_parts(exp, text)
    parts = [
        Part(key=p, value=said_parts[p], quote=quote) for p in (*PARTS, "day") if said_parts.get(p)
    ]
    said = clean_said(text)
    if said:
        parts.append(Part(key="said", value=said, quote=quote))
    checks = {
        "dispute": disputes_debt(text),
        "handover": wants_handover(text),
        "paid": says_paid(text),
        "asks": asks_a_question(text),
        "asks_amount": asks_amount(text),
        "asks_last_payment": asks_last_payment(text),
        "dont_know": any(m in text.lower() for m in vocab("debt_dont_know")),
        "denies": denies_consent(text),
    }
    return parts, [name for name, on in checks.items() if on]


def _payment_parts(exp: Expectation, text: str) -> dict[str, str]:
    """The payment as said, a lone number read by the question that is out. A question about the
    debt („Kiek skolingas už liepą?") carries no detail of a payment."""
    from ...perceive.payment_claim import asked_amount, asked_day, corrected, read_payment_claim

    text = _without_figure_questions(text)
    if not text:
        return {}
    found = read_payment_claim(text)
    asked = exp.context.get("asked")
    if asked == "when" and not found.get("when"):
        day = asked_day(text)
        if day:
            found["day"] = day
    if asked == "amount" and not found.get("amount"):
        amount = asked_amount(text)
        # The day said again („15 per Svetbanką" after „lapkričio 15") is no sum.
        if amount and amount != f"{exp.context.get('day')} €":
            found["amount"] = amount
    if exp.context.get("corrects"):
        for part, value in corrected(text).items():
            found.setdefault(part, value)
        if found.get("when"):
            found.pop("day", None)
    return found


def _reading(
    exp: Expectation, text: str, kind: AnswerKind, value: str | None = None
) -> tuple[Reading, bool]:
    parts, signals = _bits(exp, text)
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
    from .inform import asks_technician

    # „Atsiųskit meistrą" is the wrap-up's to answer: a technician does not lift a debt.
    if disputes_debt(text) or (wants_handover(text) and not asks_technician(text)):
        return _reading(exp, text, _K.VALUE, "dispute")
    consent = detect_ticket_consent(text)
    reading = _rest(exp, text)
    if reading[0].kind == _K.UNCLEAR and consent in ("yes", "no"):
        return _reading(exp, text, _K.YES if consent == "yes" else _K.NO)
    if reading[0].kind == _K.UNCLEAR:
        return _reading(exp, text, _K.OTHER_ANSWER)
    return reading


def read_debt_facts(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """„Kada mokėjote?", „Kokią sumą sumokėjote?", „Kaip mokėjote…?" (`exp.context["asked"]`) — a
    payment detail is the VALUE, whichever it is; a bare yes or no answers none of them."""
    if _payment_parts(exp, text):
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
    if _payment_parts(exp, text):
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
