"""The rule and model readers of the problem gate (D-29): what the call is about before the
identification, and the answer to „Ar gerai suprantu – …?".

- `problem` — the catalog's triggers (`knowledge/intents.yaml`) read the type; a denied problem
  („problemų neturiu") is a weak NO the model may still read past („bėdų neturiu, tik dėl
  sąskaitos" is billing). The model's word is this turn's perception label when the merged call
  ran on this utterance (D2), else one classifier call over the recent utterances.
- `problem_confirm` — a yes or a no said as a word (`identify.yes_no`), another type named, a
  question, a goodbye; rules only (no model call).
- `problem_service` — the answer to „Kas neveikia — internetas ar televizija?": a service named
  (its type from the triggers; every service named — „abu" — is the value of the first, with the
  signal `both`), another type, an address or a name instead, a question, a goodbye; rules only.

`check_value` turns the model's confidence into a kind (D1): at or above
`problem_llm_commit_confidence` a value taken as said, at or above `problem_llm_confirm_confidence`
a value with the note `confirm` (the engine asks first), below it UNCLEAR; a type the catalog does
not know is OTHER_ANSWER.

Signals: `asked` — the turn also asks something (by its words, or a „?" after it);
`fault_no_object` — a fault said without the service („dėžutė neveikia"): the model's type for
such words is not taken, the service is asked (T28); `both` — every service named; `address`,
`name` — an address or the caller's name given instead of the service.
"""

from __future__ import annotations

import re
from typing import Any

from ...contract import limits
from ...contract.locale import vocab
from ..contracts import AnswerKind, Expectation, Reading, SideFact
from ..validate import unclear

SIGNALS = ("asked", "fault_no_object", "both", "address", "name")
REFUSALS = ["stop"]
# The model's value is a guess the caller confirms first.
CONFIRM = "confirm"
UNKNOWN_LABEL = "unknown_label"

_K = AnswerKind


def _reading(
    exp: Expectation,
    text: str,
    kind: AnswerKind,
    value: str | None = None,
    *,
    signals: list[str] | None = None,
) -> Reading:
    return Reading(
        question_id=exp.question_id,
        kind=kind,
        value=value,
        quote=text.strip(),
        source="rule",
        confidence=1.0,
        signals=signals or [],
        utterance=text,
    )


def _asked(text: str) -> list[str]:
    from ...perceive.detectors import is_real_question

    return ["asked"] if "?" in text or is_real_question(text) else []


def denies_problem(text: str) -> bool:
    """„Problemų neturiu", „internetas veikia, bėdų nėra" — the caller says there is none."""
    low = f" {text.lower()} "
    return any(m in low for m in vocab("no_problem_marks"))


def fault_without_service(text: str) -> bool:
    """A fault said with no service named („Neveikia tas jūsų daiktas", „dėžutė neveikia")."""
    from ...intents import services_named

    low = f" {text.lower()} "
    return any(v in low for v in vocab("problem_fault_verbs")) and not services_named(text)


def read_problem(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    from ...perceive.detectors import detect_farewell, is_real_question, refuses_to_continue
    from ...perceive.nlu import classify_problem

    signals = _asked(text)
    label = classify_problem(text)
    if label:
        return _reading(exp, text, _K.VALUE, label, signals=signals), True
    if detect_farewell(text):
        return _reading(exp, text, _K.FAREWELL, signals=signals), True
    if refuses_to_continue(text):
        return _reading(exp, text, _K.REFUSAL, "stop", signals=signals), True
    if denies_problem(text):
        return _reading(exp, text, _K.NO, signals=signals), False
    if is_real_question(text):
        return _reading(exp, text, _K.QUESTION, signals=signals), False
    if fault_without_service(text):
        # The model may still name a type the words do not carry (a boundary one, billing);
        # a service it guesses is set aside by the gate (S2).
        return _reading(exp, text, _K.UNCLEAR, signals=[*signals, "fault_no_object"]), False
    if signals:
        return _reading(exp, text, _K.UNCLEAR, signals=signals), False
    return None


def read_problem_service(exp: Expectation, text: str) -> tuple[Reading, bool]:
    """The answer to the choice „Kas neveikia — internetas ar televizija?"."""
    from ...intents import service_problem, services, services_named
    from ...perceive.caller import introduced_name
    from ...perceive.detectors import detect_farewell, is_real_question, refuses_to_continue
    from ...perceive.nlu import classify_problem
    from .free import looks_like_address

    named = services_named(text)
    signals = _asked(text)
    only = _only_service(text)
    if only:
        # „Tik televizija", „Ne abu, tik televizija": the one service after „tik".
        return _reading(exp, text, _K.VALUE, service_problem(only), signals=signals), True
    if named and _says_works_or_not(text):
        # „Internetas tai veikia", „Ne internetas", „Televizija, internetas veikia": which one
        # fails is not read from the order of the words — asked again. A type of its own
        # („Internetas lėtai veikia") is still taken.
        label = classify_problem(text)
        if len(named) > 1 or not label or label == service_problem(named[0]):
            return _reading(exp, text, _K.UNCLEAR, signals=signals), True
    both = len(named) > 1 or any(m in f" {text.lower()} " for m in vocab("service_choice_both"))
    if both:
        first = services()[0] if services() else None
        return _reading(
            exp, text, _K.VALUE, service_problem(first), signals=[*signals, "both"]
        ), True
    label = classify_problem(text)
    if label:
        return _reading(exp, text, _K.VALUE, label, signals=signals), True
    if detect_farewell(text):
        return _reading(exp, text, _K.FAREWELL, signals=signals), True
    if refuses_to_continue(text):
        return _reading(exp, text, _K.REFUSAL, "stop", signals=signals), True
    if is_real_question(text):
        return _reading(exp, text, _K.QUESTION, signals=signals), True
    if looks_like_address(text):
        return _reading(exp, text, _K.OTHER_ANSWER, signals=[*signals, "address"]), True
    if introduced_name(text):
        return _reading(exp, text, _K.OTHER_ANSWER, signals=[*signals, "name"]), True
    return _reading(exp, text, _K.UNCLEAR, signals=signals), True


def _words_in(text: str, words: tuple[str, ...]) -> bool:
    low = text.lower()
    return any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low) for w in words if w)


def _says_works_or_not(text: str) -> bool:
    return _words_in(text, vocab("service_choice_negations"))


def _only_service(text: str) -> str | None:
    """The one service named after „tik" („Ne abu, tik televizija"), else None."""
    from ...intents import services_named

    low = text.lower()
    for word in vocab("service_choice_only"):
        m = re.search(rf"(?<!\w){re.escape(word)}(?!\w)", low)
        if m:
            after = services_named(low[m.end() :])
            if len(after) == 1 and not _says_works_or_not(low[m.end() :]):
                return after[0]
    return None


def read_problem_confirm(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    from ...perceive.detectors import detect_farewell, is_real_question, refuses_to_continue
    from ...perceive.nlu import classify_problem
    from .identify import yes_no

    guess = exp.context.get("guess")
    label = classify_problem(text)
    # Said as words, both ways alike (D-23): „Nežinau" is no „ne", „Mhm nu" no „taip".
    verdict = yes_no(text)
    if label and label != guess:
        return _reading(exp, text, _K.VALUE, label), True
    if verdict == "no" and label:
        # „Ne, internetas neveikia" to the same guess: a no and a yes at once, asked again.
        return _reading(exp, text, _K.UNCLEAR), True
    if verdict == "yes" or label == guess:
        return _reading(exp, text, _K.YES), True
    if detect_farewell(text):
        return _reading(exp, text, _K.FAREWELL), True
    if refuses_to_continue(text):
        return _reading(exp, text, _K.REFUSAL, "stop"), True
    if verdict == "no":
        return _reading(exp, text, _K.NO), True
    if is_real_question(text):
        return _reading(exp, text, _K.QUESTION), True
    if _says_the_guess_again(text, guess):
        return _reading(exp, text, _K.YES), True
    return _reading(exp, text, _K.UNCLEAR), True


def _says_the_guess_again(text: str, guess: str | None) -> bool:
    """„Nuo ryto neveikia" to „dingo internetas?": the fault itself said, of nothing else. Only
    for the guess that a service is down; a clause with any other word names another thing
    („Televizorius neveikia", „Neveikia pas kaimyną") or a doubt, and is asked again."""
    from ...intents import service_problem, services, services_named
    from ...perceive.detectors import says_it_works

    if guess not in {service_problem(s) for s in services()} or "?" in text:
        return False
    if services_named(text) or says_it_works(text):
        return False
    verbs, around = vocab("problem_again_verbs"), vocab("problem_again_around")
    clauses = [re.findall(r"\w+", c.lower()) for c in re.split(r"[.,!;…]", text)]
    if any(w in vocab("problem_again_but") for c in clauses for w in c):
        return False
    return any(
        any(w in verbs for w in c) and all(w in verbs or w in around for w in c) for c in clauses
    )


READERS = {
    "problem": read_problem,
    "problem_confirm": read_problem_confirm,
    "problem_service": read_problem_service,
}


def model_read(exp: Expectation, text: str, model: str | None) -> Reading | None:
    """The model's word on the problem: this turn's perception label (`context.perceived`, D2),
    else one classifier call over the recent utterances (`context.heard`). None when the model
    names no type: the rules' reading or UNCLEAR stands."""
    if exp.question_id != "problem":
        return None
    perceived = exp.context.get("perceived") or {}
    if perceived.get("label"):
        label, confidence = str(perceived["label"]), float(perceived.get("confidence") or 0.0)
    else:
        from ...perceive import nlu

        heard = " ".join(exp.context.get("heard") or [])[-400:] or text
        label, confidence = nlu.classify_problem_llm(heard, model=model)
    if not label:
        return None
    # A type is read from the words as a whole, never a span of them: the quote is the turn.
    return Reading(
        question_id=exp.question_id,
        kind=_K.VALUE,
        value=str(label),
        quote=text.strip(),
        source="llm",
        confidence=max(0.0, min(1.0, float(confidence))),
        utterance=text,
    )


def side_facts(exp: Expectation, text: str) -> list[SideFact]:
    return []


def adjust(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading


def check_value(exp: Expectation, text: str, reading: Reading) -> Reading:
    """D1: the catalog knows the type; the model's confidence decides how it is taken."""
    from ...intents import is_known_problem

    if not is_known_problem(reading.value):
        return reading.model_copy(
            update={"kind": _K.OTHER_ANSWER, "notes": [*reading.notes, UNKNOWN_LABEL]}
        )
    if reading.source != "llm":
        return reading
    if reading.confidence < limits.get("problem_llm_confirm_confidence"):
        return unclear(reading, "low_confidence")
    if reading.confidence < limits.get("problem_llm_commit_confidence"):
        return reading.model_copy(update={"notes": [*reading.notes, CONFIRM]})
    return reading


def is_guess(reading: Reading) -> bool:
    """A value the caller confirms before it is taken."""
    return CONFIRM in reading.notes


def unknown_label(reading: Reading) -> bool:
    return UNKNOWN_LABEL in reading.notes


def context_for(state: Any, text: str | None) -> dict[str, Any]:
    """The plain values the problem readers need: the recent utterances, this turn's perception
    label (when the merged call read this very utterance), the guess out for confirmation."""
    tail = limits.get("problem_classifier_heard_tail")
    heard = [u for u in (state.intake.heard_utterances or [])[-tail:] if u]
    read = state.turn.perception or {}
    said = (text or "").strip()
    perceived = read.get("problem") if (read.get("utterance") or "").strip() == said else None
    return {
        "heard": heard,
        "perceived": dict(perceived) if perceived else None,
        "guess": state.intake.problem_guess,
    }
