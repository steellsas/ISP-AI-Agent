"""The rule readers for a request for a person or a technician (contract 6.8): „Kodėl norėtumėte
kalbėti su žmogumi?" and „Tęsiame kartu, ar registruoti?".

Rules only (no model call). VALUE is one of:
- `register` — the caller asks for the person again, or for the registration;
- `continue` — goes on with the fix („Tęskim", „Neregistruokit", „Ištraukiau laidą");
- `reason`   — why they want it, in their words (only to the first question).

Signals: `works` — the internet works now; `did` — a step of the fix was done;
`other_address` — the call is about another address; `asks_when` — when the colleague calls.
"""

from __future__ import annotations

import re

from ...contract.locale import vocab
from ..contracts import AnswerKind, Expectation, Reading, SideFact

SIGNALS = ("works", "did", "other_address", "asks_when")
REFUSALS = ["stop"]
REGISTER, CONTINUE, REASON = "register", "continue", "reason"

_K = AnswerKind


def _reading(
    exp: Expectation,
    text: str,
    kind: AnswerKind,
    value: str | None = None,
    signals: list[str] | None = None,
) -> tuple[Reading, bool]:
    return Reading(
        question_id=exp.question_id,
        kind=kind,
        value=value,
        quote=text.strip(),
        source="rule",
        confidence=1.0,
        signals=signals or [],
        utterance=text,
    ), True


def _elsewhere(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """What answers something else than our question: the result, another address, a goodbye."""
    from ...perceive.detectors import detect_farewell, says_done_action, statements_only
    from .free import _common_signals

    signals = _common_signals(exp, text)
    if "works" in signals:
        return _reading(exp, text, _K.OTHER_ANSWER, signals=["works"])
    if "other_address" in signals:
        return _reading(exp, text, _K.OTHER_ANSWER, signals=["other_address"])
    if detect_farewell(text):
        return _reading(exp, text, _K.FAREWELL)
    if says_done_action(statements_only(text)) and not wants_register(text):
        return _reading(exp, text, _K.VALUE, CONTINUE, ["did"])
    return None


def wants_register(text: str) -> bool:
    """The person, the call or the registration asked for, and not denied."""
    from ...perceive.detectors import denies_consent, starts_a_word
    from ..aside import wants_person
    from ..guard import demands_ticket

    if denies_consent(text):
        return False
    return (
        demands_ticket(text)
        or wants_person(text)
        or starts_a_word(text, vocab("person_register"), not_after=vocab("handover_negation"))
    )


def _without_refused_steps(text: str) -> str:
    """„Registruokit, nenoriu tęsti": what they refuse is going on, not the registration."""
    no = "|".join(rf"{w}\w*" for w in vocab("person_go_on_refused"))
    on = "|".join(rf"{w}\w*" for w in vocab("person_go_on_verbs"))
    return re.sub(
        rf"\b(?:(?:{no})\s+(?:toliau\s+)?(?:{on})|(?:{on})\s+(?:{no}))\b", " ", text, flags=re.I
    )


def tried_in_vain(text: str) -> bool:
    """„Jau tris kartus perkroviau ir niekas nepadeda": what they did before, told as the reason."""
    from ...perceive.detectors import starts_a_word

    return starts_a_word(text, vocab("tried_in_vain"))


def wants_to_go_on(text: str) -> bool:
    from ...perceive.detectors import starts_a_word

    return starts_a_word(text, vocab("person_continue"), not_after=vocab("handover_negation"))


def _asks(exp: Expectation, text: str) -> tuple[Reading, bool]:
    low = text.lower()
    when = bool(re.search(r"\bkada\b", low)) and any(
        re.search(rf"\b{m}", low) for m in vocab("hours_we_call")
    )
    return _reading(exp, text, _K.QUESTION, signals=["asks_when"] if when else [])


def _is_question(text: str) -> bool:
    """„O ką jūs galit padaryti?" too: nothing else is asked here that „ką…?" could answer."""
    from ...perceive.detectors import is_real_question

    return is_real_question(text) or (
        text.rstrip().endswith("?")
        and bool(set(re.findall(r"\w+", text.lower())) & set(vocab("what_next_asks")))
    )


def _says_no(text: str) -> bool:
    from ...perceive.detectors import (
        denies_consent,
        detect_step_refusal,
        detect_ticket_consent,
        is_bare_negation,
        refuses_to_continue,
    )

    return bool(
        is_bare_negation(text)
        or denies_consent(text)
        or detect_ticket_consent(text) == "no"
        or refuses_to_continue(text)
        or detect_step_refusal(text)
    )


def read_why(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    from ...perceive.detectors import detect_yes_no, is_backchannel, starts_a_word
    from ..aside import says_why

    found = _elsewhere(exp, text)
    told_why = says_why(text) or tried_in_vain(text)
    if found is not None and not (found[0].has("did") and told_why):
        return found
    chosen = _without_refused_steps(text)
    if chosen != text and wants_register(chosen):
        return _reading(exp, text, _K.VALUE, REGISTER)
    if told_why:
        return _reading(exp, text, _K.VALUE, REASON)
    if wants_register(text):
        return _reading(exp, text, _K.VALUE, REGISTER)
    if wants_to_go_on(text):
        return _reading(exp, text, _K.VALUE, CONTINUE)
    if _is_question(text):
        return _asks(exp, text)
    if starts_a_word(text, vocab("person_no_reason")):
        return _reading(exp, text, _K.REFUSAL, "stop")
    words = re.findall(r"\w+", text)
    if len(words) <= 2 and _says_no(text):
        return _reading(exp, text, _K.NO)
    if is_backchannel(text) or (len(words) <= 2 and detect_yes_no(text) is not None):
        return _reading(exp, text, _K.UNCLEAR)
    if len(words) < 2:
        return _reading(exp, text, _K.UNCLEAR)
    return _reading(exp, text, _K.VALUE, REASON)


def read_choice(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    from ...perceive.detectors import detect_ticket_consent

    found = _elsewhere(exp, text)
    if found is not None:
        return found
    chosen = _without_refused_steps(text)
    register, go_on = wants_register(chosen), wants_to_go_on(chosen)
    if register != go_on:
        return _reading(exp, text, _K.VALUE, REGISTER if register else CONTINUE)
    if register:  # both: „Tęsiam, o paskui registruokit"
        return _reading(exp, text, _K.UNCLEAR)
    if _is_question(text):
        return _asks(exp, text)
    if _says_no(text):
        return _reading(exp, text, _K.NO)
    if detect_ticket_consent(text) == "yes":
        return _reading(exp, text, _K.YES)  # „Taip" chooses neither
    return _reading(exp, text, _K.UNCLEAR)


READERS = {"person_why": read_why, "person_choice": read_choice}


def side_facts(exp: Expectation, text: str) -> list[SideFact]:
    return []


def adjust(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading


def check_value(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading
