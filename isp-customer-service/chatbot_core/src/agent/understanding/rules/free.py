"""The rule readers for the turns that answer no engine question of their own or cut across any
of them (D-29): the end-confirm and its registration offer, the address-change confirm, the
caller's introduction, a free turn mid-process, and a turn after the case is closed.

These questions read with the rules only (no model call, D2): the turn's own perception call, when
it ran, may add a QUESTION where the rules found no kind (`understanding/free.py`). A reading the
rules could not place carries the note `rules_nothing`.

Signals (what the rules noticed that is no answer kind):
- `works` — the caller says, in a statement, that the service works again;
- `other_address` — an identified caller names another address;
- `ticket_demand` — the caller asks for the registration;
- `still_down` — at the goodbye, the caller says it still does not work;
- `goodbye` — a goodbye said along with a question (the kind is QUESTION);
- `names_self` — the caller says „mano vardas …";
- `address` — the reply names an address (a street word or a number);
- `not_a_name` — a reply of waiting / consent words only („Taip", „Laukiu");
- `asks_address` — the caller asks which address the call is about („dėl kokio adreso?"), read
  apart from the kind („Negaliu pasakyti, dėl kokio adreso?" is also a „not now");
- `help_request` — „kaip galit padėt?": before identification, the problem said, not a question;
- `spelled` — two „ kaip " pairs: a spelling answer („V kaip Vilnius, A kaip Antanas");
- `bare_negation` — a bare „ne";
- `asks_news` — after the news was told (`context["news_out"]`), a question about it;
- `question` — a question by its form, read apart from the kind (a goodbye or a „not now" may
  carry one);
- `content` — after the case is closed, words the rules could not place that say something (no
  courtesy words only, no goodbye): the caller has more.

Parts of `caller_name`: `relation`, `holder`, `name`, and `introduced` — a name the caller gives
of their own („čia Aldona"), read even where no name was asked.
"""

from __future__ import annotations

from ...contract.locale import vocab, vocab_set
from ..contracts import AnswerKind, Expectation, Part, Reading, SideFact

SIGNALS = (
    "works",
    "other_address",
    "ticket_demand",
    "still_down",
    "goodbye",
    "names_self",
    "address",
    "not_a_name",
    "asks_address",
    "help_request",
    "spelled",
    "bare_negation",
    "asks_news",
    "question",
    "content",
)
REFUSALS = ["stop", "cannot_now", "no_name"]
NOTHING = "rules_nothing"

_K = AnswerKind


def _reading(
    exp: Expectation,
    text: str,
    kind: AnswerKind,
    value: str | None = None,
    *,
    signals: list[str] | None = None,
    parts: list[Part] | None = None,
    notes: list[str] | None = None,
) -> Reading:
    return Reading(
        question_id=exp.question_id,
        kind=kind,
        value=value,
        quote=text.strip(),
        source="rule",
        confidence=1.0,
        signals=signals or [],
        parts=parts or [],
        notes=notes or [],
        utterance=text,
    )


def _nothing(exp: Expectation, text: str, signals: list[str]) -> tuple[Reading, bool]:
    """No kind the rules can stand behind: the perception call may still hear a question
    (`understanding/free.py`). Final for the reader — these questions call no model."""
    return _reading(exp, text, _K.OTHER_ANSWER, signals=signals, notes=[NOTHING]), True


# --- the language helpers (the legacy path reads them too) -------------------------------------


def says_it_works(text: str | None) -> bool:
    from ...perceive.detectors import says_it_works as works

    return works(text)


def asks_anything_else(agent_question: str | None) -> bool:
    """Our last question was „anything else?" (the agent's words, not the caller's)."""
    asked = (agent_question or "").lower()
    return any(m in asked for m in vocab("offer_more_markers"))


def still_down(text: str | None, asked_anything_else: bool = False) -> bool:
    """The caller says it still does not work. An explicit report („neveikia") always counts; a
    bare „ne" counts only when it is not a goodbye — „Ne, ačiū, viso gero" is a no to „anything
    else?", not a broken line (F-20)."""
    from ...perceive.detectors import detect_farewell, detect_restored
    from ...resolution import Outcome

    low = (text or "").lower()
    if any(m in low for m in vocab("restored_no")):
        return True
    if asked_anything_else:
        # „Ar dar kuo galiu padėti?" — a „ne" answers THAT („Ne, viskas susitvarkė").
        return False
    return detect_restored(text) is Outcome.NO and not detect_farewell(text)


def _other_street(exp: Expectation, text: str) -> bool:
    """Another registry street and a number in the reply (`exp.context`: the registry streets,
    folded, and the identified address)."""
    from ...evidence import _fold

    if not exp.context.get("identified") or not any(ch.isdigit() for ch in text):
        return False
    low = _fold(text)
    current = _fold(exp.context.get("current_address") or "")
    return any(
        len(st) >= 4 and st in low and st not in current for st in exp.context.get("streets") or []
    )


def _common_signals(exp: Expectation, text: str) -> list[str]:
    from ...perceive.detectors import detect_address_correction
    from ..guard import demands_ticket, says_the_result

    signals = []
    if says_the_result(text, fixing=exp.context.get("fixing") or ()):
        signals.append("works")
    if exp.context.get("identified") and (
        detect_address_correction(text) or _other_street(exp, text)
    ):
        signals.append("other_address")
    if demands_ticket(text):
        signals.append("ticket_demand")
    return signals


# --- the readers -------------------------------------------------------------------------------


def asks_which_address(text: str) -> bool:
    """„Dėl kokio adreso skambinate?" — the caller asks which address the call is about."""
    from ...perceive.detectors import is_real_question

    low = text.lower()
    return (
        any(w in low for w in vocab("address_topic_words"))
        and any(k in low for k in vocab("which_words"))
        and is_real_question(text)
    )


def _turn_signals(exp: Expectation, text: str) -> list[str]:
    """What the reply layer needs from a free turn besides its kind."""
    from ...perceive.detectors import asks_about_news_text, is_bare_negation, is_real_question

    low = text.lower()
    signals = ["question"] if is_real_question(text) else []
    if asks_which_address(text):
        signals.append("asks_address")
    if any(m in low for m in vocab("help_request")):
        signals.append("help_request")
    if low.count(" kaip ") >= 2:
        signals.append("spelled")
    if is_bare_negation(text):
        signals.append("bare_negation")
    if exp.context.get("news_out") and asks_about_news_text(text):
        signals.append("asks_news")
    return signals


def read_free_turn(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """A turn mid-process that no engine question owns: a goodbye, a wish to stop, „not now", a
    question — and what it says in passing (it works, another address, register it)."""
    from ...perceive.detectors import (
        detect_cannot_now,
        detect_farewell,
        is_real_question,
        refuses_to_continue,
    )

    signals = [*_common_signals(exp, text), *_turn_signals(exp, text)]
    if detect_farewell(text):
        return _reading(exp, text, _K.FAREWELL, signals=signals), True
    if refuses_to_continue(text):
        return _reading(exp, text, _K.REFUSAL, "stop", signals=signals), True
    if detect_cannot_now(text):
        return _reading(exp, text, _K.REFUSAL, "cannot_now", signals=signals), True
    if is_real_question(text):
        return _reading(exp, text, _K.QUESTION, signals=signals), True
    return _nothing(exp, text, signals)


def read_end_confirm(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """„Ar tikrai norite baigti pokalbį?" — a goodbye or a yes ends it; „it works now" comes
    first (the fix reads it)."""
    from ...perceive.detectors import (
        detect_farewell,
        detect_ticket_consent,
        is_real_question,
        refuses_to_continue,
    )
    from ..guard import says_the_result

    signals = ["works"] if says_the_result(text, fixing=exp.context.get("fixing") or ()) else []
    consent = detect_ticket_consent(text)
    if detect_farewell(text):
        return _reading(exp, text, _K.FAREWELL, signals=signals), True
    if consent == "yes":
        return _reading(exp, text, _K.YES, signals=signals), True
    if refuses_to_continue(text):
        return _reading(exp, text, _K.REFUSAL, "stop", signals=signals), True
    if consent == "no":
        return _reading(exp, text, _K.NO, signals=signals), True
    if is_real_question(text):
        return _reading(exp, text, _K.QUESTION, signals=signals), True
    return _nothing(exp, text, signals)


def read_end_ticket_offer(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """„Ar užregistruoti gedimą?" after the confirmed end — only a yes registers (F-27)."""
    from ...perceive.detectors import (
        detect_farewell,
        detect_ticket_consent,
        is_real_question,
        refuses_to_continue,
    )
    from ..guard import says_the_result

    signals = ["works"] if says_the_result(text, fixing=exp.context.get("fixing") or ()) else []
    consent = detect_ticket_consent(text)
    if consent == "yes":
        return _reading(exp, text, _K.YES, signals=signals), True
    if consent == "no":
        return _reading(exp, text, _K.NO, signals=signals), True
    if detect_farewell(text):
        return _reading(exp, text, _K.FAREWELL, signals=signals), True
    if refuses_to_continue(text):
        return _reading(exp, text, _K.REFUSAL, "stop", signals=signals), True
    if is_real_question(text):
        return _reading(exp, text, _K.QUESTION, signals=signals), True
    return _nothing(exp, text, signals)


def looks_like_address(text: str | None) -> bool:
    """A reply that itself NAMES an address (a street word or a digit)."""
    low = (text or "").lower()
    return any(ch.isdigit() for ch in low) or any(w in low for w in vocab("address_named_words"))


def read_reopen_confirm(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """„Ar tikrai skambinate dėl kito adreso?" — a yes or the address itself confirms."""
    from ...perceive.detectors import DETECTORS

    verdict = DETECTORS["yes_no"](text)
    signals = ["address"] if looks_like_address(text) else []
    if verdict == "yes":
        return _reading(exp, text, _K.YES, signals=signals), True
    if signals:
        return _reading(exp, text, _K.VALUE, text.strip(), signals=signals), True
    if verdict == "no":
        return _reading(exp, text, _K.NO), True
    return _nothing(exp, text, signals)


def read_caller_name(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """„Su kuo kalbu — koks jūsų vardas?" — the name (with whose the contract is, when said), a
    refusal to say it, another address, a question, „not now", a goodbye, or no name at all."""
    from ...perceive.caller import detect_caller_relation, extract_caller_name, introduced_name

    reading, final = _read_caller_name(exp, text)
    parts = list(reading.parts)
    if reading.part("name") is None and reading.has("names_self"):
        # „Ne, mano vardas Giedrius, ačiū, viso gero": the goodbye is the kind, the name is still
        # the caller's own (the holder clarification reads it as a correction).
        name = extract_caller_name(text)
        if name:
            parts.append(Part(key="name", value=name, quote=name))
    if reading.part("relation") is None:
        parts.append(Part(key="relation", value=detect_caller_relation(text), quote=text.strip()))
    introduced = introduced_name(text)
    if introduced:
        parts.append(Part(key="introduced", value=introduced, quote=introduced))
    return reading.model_copy(update={"parts": parts}), final


def _read_caller_name(exp: Expectation, text: str) -> tuple[Reading, bool]:
    from ...perceive.caller import detect_caller_relation, extract_caller_name, holder_said
    from ...perceive.detectors import detect_cannot_now, detect_farewell, is_real_question

    low = text.lower()
    if any(m in low for m in vocab("caller_name_refused")):
        # „Nesvarbu, koks mano vardas" — the caller will not say it.
        return _reading(exp, text, _K.REFUSAL, "no_name"), True
    names_self = any(m in low for m in vocab("caller_own_name_markers"))
    signals = ["names_self"] if names_self else []
    if not names_self and "other_address" in _common_signals(exp, text):
        # „Ne, aš skambinu dėl Žeimių 12-6" answers the ADDRESS, not the name question.
        return _reading(exp, text, _K.OTHER_ANSWER, signals=["other_address"]), True
    if not names_self and is_real_question(text):
        # By words only — STT sticks „?" onto rising intonation („Tomas? Ne, mano vardas Tomas").
        return _reading(exp, text, _K.QUESTION), True
    if not names_self and detect_cannot_now(text):
        return _reading(exp, text, _K.REFUSAL, "cannot_now"), True
    if detect_farewell(text):
        return _reading(exp, text, _K.FAREWELL, signals=signals), True
    relation = detect_caller_relation(text)
    tokens = [t.strip(".,!?") for t in low.split()]
    if tokens and all(t in vocab_set("not_a_name") for t in tokens if t):
        # Wait / consent words only („Taip.", „Laukiu, laukiu") are not a name.
        return _reading(exp, text, _K.OTHER_ANSWER, signals=[*signals, "not_a_name"]), True
    parts = [Part(key="relation", value=relation, quote=text.strip())]
    name = extract_caller_name(text)
    said_holder = holder_said(text) if not names_self else None
    if said_holder:
        # „Tomo vardu ten sutartis": whose the contract is, not who is calling.
        parts.append(Part(key="holder", value=said_holder, quote=said_holder))
    if name:
        parts.append(Part(key="name", value=name, quote=name))
    if name or said_holder:
        return _reading(
            exp, text, _K.VALUE, name or said_holder, signals=signals, parts=parts
        ), True
    # Nothing readable as a name.
    return _reading(exp, text, _K.UNCLEAR, signals=signals, parts=parts), True


def read_closing_turn(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """A turn after the case is closed: a goodbye, a question, a no / yes to „anything else?", and
    in passing a demand to register or „it still does not work"."""
    from ...perceive.detectors import (
        carries_more,
        detect_farewell,
        detect_ticket_consent,
        is_bare_negation,
        is_real_question,
    )
    from ..guard import demands_ticket

    signals = []
    if demands_ticket(text):
        signals.append("ticket_demand")
    if still_down(text, asks_anything_else(exp.anchor)):
        signals.append("still_down")
    farewell = detect_farewell(text)
    if is_real_question(text):
        if farewell:
            signals.append("goodbye")
        return _reading(exp, text, _K.QUESTION, signals=signals), True
    if farewell:
        return _reading(exp, text, _K.FAREWELL, signals=signals), True
    consent = detect_ticket_consent(text)
    if consent == "no" or is_bare_negation(text):
        return _reading(exp, text, _K.NO, signals=signals), True
    if consent == "yes":
        return _reading(exp, text, _K.YES, signals=signals), True
    if carries_more(text):
        signals.append("content")
    return _nothing(exp, text, signals)


READERS = {
    "free_turn": read_free_turn,
    "end_confirm": read_end_confirm,
    "end_ticket_offer": read_end_ticket_offer,
    "reopen_confirm": read_reopen_confirm,
    "caller_name": read_caller_name,
    "closing_turn": read_closing_turn,
}


# --- after any reading -------------------------------------------------------------------------


def side_facts(exp: Expectation, text: str) -> list[SideFact]:
    return []


def adjust(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading


def check_value(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading
