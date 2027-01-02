"""The clarifying ladder: one way to ask again after an unclear answer (contract 2.1 UNCLEAR).

    1 remind   „Sakėte, kad … Kalbate apie …?"   only when there is something to remind
    2 choose   a simple choice of the possible answers
    3 other    the question another way, or what to look at
    4 out      what stayed unclear is said and written down; the Case decides what follows

`state.case.clarify` is the only counter. It belongs to one question (`key`), so another step,
card, customer or question never inherits it. It climbs at most one rung per caller turn and
starts over only on something new, `clarify_rounds_max` times.
"""

from __future__ import annotations

import re
from copy import deepcopy
from typing import Any

from ...contract import limits
from ...contract.locale import phrase, phrase_or, vocab
from ...perceive import clarify_answer
from ...perceive.clarify_answer import (  # noqa: F401 - the readings the Case handles
    NOT_YET,
    SLOW,
    TOLD,
)

REMIND, CHOOSE, OTHER, OUT = 1, 2, 3, 4
# What `climb` tells the Case to do (`case_rule._absorb` statuses).
STATUS = {REMIND: "confirm", CHOOSE: "clarify", OTHER: "clarify", OUT: "clarify_out"}
DONE = "done"


def config() -> dict[str, Any]:
    from ...contract.loader import read_yaml
    from ...contract.schema import KNOWLEDGE_DIR

    return read_yaml(KNOWLEDGE_DIR / "clarify.yaml") or {}


HOW = "_how_"  # the one question about a limited „veikia" (`guard.how_it_works`)


def ask_how(state: Any, rt: Any, how: str) -> None:
    """„Internetas dabar veikia visą laiką ar kartais dingsta?": one question, no rung after it.
    It lives in the ladder's own place, so whatever ends the ladder ends it too."""
    _keep_as_heard(state)
    question = f"{HOW}{how}"
    # The either/or question takes no bare „taip"; the yes/no one does.
    shown = CHOOSE if how == "sometimes" else OTHER
    state.case.confirming = None
    state.case.clarify = {
        "key": key_of(state, question),
        "question": question,
        "rung": OTHER,
        "shown": shown,
        "value": None,
        "reminded": [],
        "seen": [],
        "rounds": limits.get("clarify_rounds_max"),
        "turn": mark(state),
    }
    rt.tracer.emit("case", move="ask_how", how=how)


def asked_how(state: Any) -> str | None:
    """Which question about a limited „veikia" the caller is answering, or None."""
    ladder = open_ladder(state)
    if ladder is None or not ladder["question"].startswith(HOW):
        return None
    return ladder["question"][len(HOW) :]


def question_id(fact: str | None, module: str | None) -> str:
    """The question as the texts and the readers name it: the fact, or the instruction."""
    return fact or f"_step_{module}"


def has_ladder(question: str) -> bool:
    if question.startswith("_step_"):
        return bool(phrase_or(f"case.clarify.step.{question[6:]}.done", None))
    return bool(phrase_or(f"case.clarify.question.{question}.choose", None))


def patient(module: str | None) -> bool:
    return bool(patient_groups(module))


def key_of(state: Any, question: str) -> str:
    case = state.case
    at = (state.identity.customer_id, case.fault, case.solution, case.step, case.guide_step)
    return "|".join(str(part) for part in (*at, question))


def current(state: Any, question: str) -> dict[str, Any] | None:
    """The ladder of this question, when it has begun."""
    ladder = state.case.clarify
    return ladder if ladder and ladder["key"] == key_of(state, question) else None


def open_ladder(state: Any) -> dict[str, Any] | None:
    """The ladder whose choice or third question the caller is answering."""
    ladder = state.case.clarify
    if not ladder or ladder["shown"] not in (CHOOSE, OTHER):
        return None
    return ladder if ladder["key"] == key_of(state, ladder["question"]) else None


def asks_to_confirm(state: Any) -> dict[str, Any] | None:
    """The ladder whose „Ar gerai supratau, kad …?" the caller is answering: a yes to it is the
    value itself (the other reminders ask what the caller talks about)."""
    ladder = state.case.clarify
    if not ladder or ladder["shown"] != REMIND:
        return None
    if ladder["key"] != key_of(state, ladder["question"]):
        return None
    return ladder if _confirm_words(ladder) else None


def _confirm_words(ladder: dict[str, Any]) -> str | None:
    return phrase_or(f"case.clarify.question.{ladder['question']}.confirm.{ladder['value']}", None)


def bare_ack(heard: str | None) -> bool:
    """„Gerai" and nothing else."""
    words = " ".join(re.findall(r"\w+", (heard or "").lower()))
    return words in vocab("acknowledge")


def close(state: Any) -> None:
    """The question is over: neither its rung nor what we reminded them of waits any more."""
    state.case.clarify = state.case.confirming = None


def mark(state: Any) -> list[int]:
    """Which caller utterance this is: `turn_count` alone does not move on a scripted turn."""
    said = sum(1 for m in state.messages or [] if m.get("role") == "user")
    return [state.dialog.turn_count, said]


def _said_now(state: Any, question: str) -> set[str]:
    """What this turn told us besides the answer we wait for („fact=value")."""
    turn = state.dialog.turn_count
    return {
        f"{fact}={entry.get('value')}"
        for fact, entry in (state.diagnosis.evidence or {}).items()
        if fact != question and entry.get("turn") == turn and fact in (state.case.said or [])
    }


def _keep_as_heard(state: Any) -> None:
    """The ladder as the caller last heard it: a sentence cut before they heard it gives it back
    (`execute/step.unsay_unheard_step`)."""
    if state.turn.ladder_heard is None:
        case = state.case
        state.turn.ladder_heard = deepcopy({"clarify": case.clarify, "confirming": case.confirming})


def climb(state: Any, rt: Any, question: str, value: str | None = None) -> str:
    """The next rung after an unclear answer; `value`: what they seem to have said."""
    _keep_as_heard(state)
    ladder = current(state, question)
    now = mark(state)
    if ladder is None:
        ladder = state.case.clarify = {
            "key": key_of(state, question),
            "question": question,
            "rung": 0,
            "shown": 0,
            "value": None,
            "reminded": [],
            "seen": [],
            "rounds": 1,
            "turn": None,
        }
    elif ladder["turn"] == now:
        return STATUS[ladder["rung"]]  # this turn was decided already
    news = sorted(_said_now(state, question) - set(ladder["seen"]))
    if value is not None and value not in ladder["reminded"] and ladder["rung"]:
        news.append(f"{question}={value}")
    if news and ladder["rung"] and ladder["rounds"] < limits.get("clarify_rounds_max"):
        ladder["rung"], ladder["rounds"] = 0, ladder["rounds"] + 1
    ladder["seen"] += news
    can_remind = value is not None and value not in ladder["reminded"]
    if ladder["rung"] == 0 and can_remind:
        rung = REMIND
        ladder["reminded"].append(value)
        ladder["value"] = value
    else:
        rung = max(ladder["rung"] + 1, CHOOSE)
    ladder["rung"], ladder["turn"] = rung, now
    state.case.dead_end_step = -1  # the analyst's „no way on" was this unclear turn
    # A new round may come back to the sentence they just heard: the other one is said.
    ladder["shown"] = _other(rung) if rung == ladder["shown"] else rung
    rt.tracer.emit(
        "case", move="clarify", question=question, rung=rung, value=value, round=ladder["rounds"]
    )
    return STATUS[rung]


def _other(rung: int) -> int:
    return {CHOOSE: OTHER, OTHER: CHOOSE}.get(rung, rung)


def words(state: Any, ladder: dict[str, Any]) -> str:
    """The sentence of the rung that is shown."""
    question, shown = ladder["question"], ladder["shown"]
    if question.startswith(HOW):
        return phrase(f"case.clarify.how.{question[len(HOW) :]}.ask")
    if question.startswith("_step_"):
        step = f"case.clarify.step.{question[6:]}"
        done = phrase(f"{step}.done")
        if shown == REMIND:
            return phrase("case.clarify.remind_done", done=done)
        if shown == CHOOSE:
            return phrase("case.clarify.choose_done", done=done)
        return phrase("case.clarify.other_done", look=phrase(f"{step}.look"))
    base = f"case.clarify.question.{question}"
    if shown == REMIND:
        whole = _confirm_words(ladder)
        if whole:
            return whole
        return phrase(
            "case.clarify.remind",
            said=_said_words(question, ladder["value"]),
            question=_remind_question(state, base, ladder["value"]),
        )
    return phrase(f"{base}.{'choose' if shown == CHOOSE else 'other'}")


def is_about(state: Any, question: str, value: str | None) -> bool:
    """Do this turn's words name what the reminder would say they said?"""
    if question.startswith("_step_"):
        about = phrase_or(f"case.clarify.step.{question[6:]}.done", None)
        return clarify_answer.is_about(question, None, about or "", state.dialog.last_heard)
    if question in vocab("clarify_consents"):
        return True  # any „ne" to an offer is about the offer
    about = _said_words(question, value)
    return clarify_answer.is_about(question, value, about, state.dialog.last_heard)


def _said_words(question: str, value: str | None) -> str:
    from ...fact_catalog import said_back

    if question in ("_available_when", "_device_when"):
        return phrase("case.clarify.said_when", when=value)
    return said_back(question, value or "") or ""


def _remind_question(state: Any, base: str, value: str | None) -> str:
    whole = phrase_or(f"{base}.remind", None)
    if whole:
        return whole
    by_value = phrase_or(f"{base}.remind.{value}", None)
    if by_value:
        return by_value
    device = state.case.facts.get("fail_device")
    return phrase(f"{base}.remind.{device if device in ('phone', 'computer') else 'home'}")


def again(state: Any, ladder: dict[str, Any]) -> str:
    """Back to the same question after something else (their question, a „palaukit"): the other
    rung's sentence, and no rung is climbed."""
    _keep_as_heard(state)
    if ladder["question"].startswith(HOW):
        return words(state, ladder)
    if ladder["shown"] in (CHOOSE, OTHER):
        ladder["shown"] = _other(ladder["shown"])
    else:
        ladder["shown"] = CHOOSE
    return words(state, ladder)


def what(state: Any, question: str) -> str | None:
    """What stayed unclear, completing „Nepavyko išsiaiškinti, …"."""
    if question.startswith("_step_"):
        done = phrase_or(f"case.clarify.step.{question[6:]}.done", None)
        return f"ar {done}" if done else None
    return phrase_or(f"case.clarify.question.{question}.what", None)


def patient_groups(module: str | None) -> list[str]:
    return [g for g, steps in (config().get("patient") or {}).items() if module in steps]


def patient_what(state: Any, module: str | None) -> str | None:
    """What a patient step on the caller's own device leaves unclear."""
    groups = patient_groups(module)
    if not groups:
        return None
    wired = state.case.facts.get("connection_type") == "wired"
    group = "nic" if "nic" in groups and (wired or "wifi" not in groups) else groups[0]
    return phrase_or(f"case.clarify.patient.{group}", None)


def why(question: str) -> str:
    reasons = config().get("why") or {}
    return str(reasons.get(question) or reasons["default"])


def note_unclear(state: Any, question: str | None, text: str | None) -> None:
    """Kept for the last words the caller hears about it and for the ticket."""
    if question and text:
        state.case.not_clear.pop(question, None)
        state.case.not_clear[question] = text


def still_unclear(state: Any) -> dict[str, str]:
    """What the caller has not told us since either."""
    said = set(state.case.said or [])
    return {q: text for q, text in state.case.not_clear.items() if q not in said}


def read(state: Any) -> str | None:
    """This turn's answer to the choice or the third question that is out, or None."""
    ladder = open_ladder(state)
    if ladder is None:
        return None
    return clarify_answer.read(ladder["question"], state.dialog.last_heard, ladder["shown"])


def bare_answer(state: Any) -> bool:
    """„Taip" to „dabar ar vėliau?": a yes or a no that chooses nothing."""
    from ...perceive.detectors import bare_yes_no

    ladder = open_ladder(state)
    return ladder is not None and bare_yes_no(state.dialog.last_heard) and read(state) is None


def names_no_value(state: Any, fact: str, value: str) -> bool:
    """The words answer the ladder's sentence, not the step's question, so a reader's `value` for
    them is a mistake: a bare yes or no to the reminder or the choice, or „dar nebandžiau"."""
    from ...perceive.detectors import bare_yes_no, detect_yes_no

    heard = state.dialog.last_heard
    if fact == "restored" and asked_how(state):
        return True  # answers „visą laiką ar kartais?", which the Case reads itself
    reminded = state.case.confirming or {}
    if reminded.get("fact") == fact and reminded.get("step") == state.case.step:
        if not bare_yes_no(heard):
            return False
        said = detect_yes_no(heard)
        return not (said is not None and said.value == "yes" and value == reminded.get("value"))
    ladder = open_ladder(state)
    if ladder is None or ladder["question"] != fact:
        return False
    return bare_answer(state) or read(state) == NOT_YET


__all__ = ["CHOOSE", "NOT_YET", "OTHER", "OUT", "REMIND", "SLOW", "TOLD", "climb", "read", "words"]
