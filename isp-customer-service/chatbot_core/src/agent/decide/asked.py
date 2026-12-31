"""The question book (D-31): one question, one owner.

The engine records the question its last reply asked. Only that question reads the caller's next
answer; everything else overhears (a fact goes to the notes, no action follows).

    decide:   an asker calls ask(state, question_id) → turn.asking
    narrate:  the reply went out → commit(): dialog.asked = {id, owner, turn, asks}
    perceive / decide (next turn): dispatch.open_question() and may_read() read dialog.asked

A layer question's `is_open` stays as the validity check: an asked question whose state was
closed meanwhile is no longer out. A standing question (`Question.standing`) is open from its
phase's state and reads a turn no asked question owns.
"""

from __future__ import annotations

import re
from typing import Any

from ..graph_v2.state import AskedQuestion

CASE = "case"
# The reply to a turn that held only asides (`rules/react.py`).
ASIDE_ONLY = "dialog.react"


def ask(state: Any, question_id: str) -> None:
    """A question owner declares: this reply asks `question_id` (a layer question id)."""
    from .dispatch import get

    state.turn.asking = AskedQuestion(id=question_id, owner=get(question_id).owner)


def ask_case(state: Any, key: str | None) -> None:
    """The Case's reply asks for a fact or a step answer."""
    state.turn.asking = AskedQuestion(id=f"{CASE}.{key or 'step'}", owner=CASE)


def ask_now(state: Any, question_id: str) -> None:
    """The question is out now, as if the last reply had asked it (a state built for a test or
    the perception eval, where no reply was spoken)."""
    ask(state, question_id)
    state.dialog.asked = state.turn.asking.model_copy(update={"turn": caller_turn(state)})
    state.turn.asking = None
    state.turn.case_owns = None
    state.turn.asked_out = question_id


def keep_asking(state: Any) -> None:
    """This reply says the question that is out once more."""
    asked = out(state)
    if asked is not None:
        state.turn.asking = AskedQuestion(id=asked.id, owner=asked.owner)


def words_out(state: Any) -> str | None:
    """The question that is out, as the caller heard it."""
    asked = state.dialog.asked
    return _last_question(asked.text or "") if asked is not None else None


def caller_turn(state: Any) -> int:
    """The caller's turns so far: the question was asked after this one."""
    return len(state.intake.heard_utterances or [])


def commit(state: Any, rt: Any, plan: Any) -> None:
    """The reply was spoken: the question it asked is the one out. A reply that asks nothing
    new (it answered the caller's question) leaves the question before it out while that
    question's state still holds it open; otherwise nothing is out."""
    asking = state.turn.asking
    if (
        asking is None
        and plan is not None
        and str(plan.rule).startswith(f"{CASE}.")
        and not state.closing.case_closed  # „Ar dar kuo galiu padėti?" is the closing's
    ):
        asking = AskedQuestion(id=f"{CASE}.{plan.awaiting or 'step'}", owner=CASE)
    prev = state.dialog.asked
    if plan is not None and plan.rule == ASIDE_ONLY:
        # Nothing answered it: the same question is out, said once more, its asks unspent.
        if prev is not None:
            state.dialog.asked = prev.model_copy(update={"known": True, "unheard": None})
            rt.tracer.emit("asked", action="held", id=prev.id)
        _answer_due_next(state)
        return
    _trace_outcome(state, rt, prev, asking)
    if asking is None:
        state.dialog.asked = _held(state, layer_out(state))
        if prev is not None and state.dialog.asked is None:
            rt.tracer.emit("asked", action="closed", id=prev.id, owner=prev.owner)
    else:
        asks = prev.asks + 1 if prev is not None and prev.id == asking.id else 1
        unheard = state.turn.question_unsaid
        text = _said(state, plan)
        state.dialog.asked = asking.model_copy(
            update={
                "turn": caller_turn(state),
                "asks": asks,
                "unheard": unheard,
                "again": _last_question(text) if unheard else None,
                "text": text,
                "known": state.turn.unheard_answer or _heard_before(prev, asking, text),
            }
        )
        said = {"unheard": unheard} if unheard else {}
        rt.tracer.emit("asked", id=asking.id, owner=asking.owner, asks=asks, **said)
        _check_cap(rt, state.dialog.asked)
    state.turn.asking = None
    state.turn.question_unsaid = None
    _check_mismatch(state, rt)


# Where a question's own state keeps the caller's turn it was asked on: a later answer than the
# next turn's is stale there.
_ASKED_ON = (
    ("intake", "problem_confirm_turn"),
    ("intake", "service_asked_turn"),
    ("closing", "handover_offer_asked_turn"),
    ("closing", "debt_part_asked_turn"),
    ("closing", "debt_offer_asked_turn"),
    ("dialog", "goodbye_unsure_at"),
)


def _answer_due_next(state: Any) -> None:
    """This turn answered nothing and the question was said again: its answer is the next turn's."""
    now = caller_turn(state)
    if state.dialog.asked is not None:
        state.dialog.asked.turn = now
    for group, mark in _ASKED_ON:
        if getattr(getattr(state, group), mark) == now - 1:
            setattr(getattr(state, group), mark, now)


def _said(state: Any, plan: Any) -> str:
    """The reply that carries the question: as it was spoken, or — cut or shortened before the
    question — as it was planned."""
    from ..contract.locale import phrase

    said = next((m["content"] for m in reversed(state.messages) if m["role"] == "assistant"), "")
    if "?" in said or plan is None:
        return said
    say = plan.say
    return (say.text or (phrase(say.key, **say.vars) if say.key else "")) or said


def _last_question(text: str) -> str | None:
    """The question the text ends with; „Tilžės g. 60" ends no sentence."""
    ends = [x for x in re.split(r"(?<=[.!?…])\s+(?=[^\W\d_a-ząčęėįšųūž])", text) if "?" in x]
    return ends[-1].strip() if ends else None


def _names(text: str) -> set[str]:
    """The numbers and the names in a reply: what a „taip" to its question would confirm."""
    inside = re.findall(r"(?<![.!?…])\s[„\"]?([A-ZĄČĘĖĮŠŲŪŽ]\w+)", text)
    return {w.lower() for w in [*inside, *re.findall(r"\d+", text)]}


def _heard_before(prev: AskedQuestion | None, asking: AskedQuestion, text: str) -> bool:
    """The caller heard this same question, about the same thing, in the reply before: they know
    what they answer, however early they do."""
    if prev is None or prev.id != asking.id or asking.owner == CASE:
        return False
    return (prev.known or prev.unheard is None) and _names(text) <= _names(prev.text)


def _held(state: Any, asked: AskedQuestion | None) -> AskedQuestion | None:
    """A question left out under an answer to the caller's own question: heard before it, or
    said again in that answer."""
    if asked is None:
        return None
    said = next((m["content"] for m in reversed(state.messages) if m["role"] == "assistant"), "")
    known = asked.known or asked.unheard is None or "?" in said
    return asked.model_copy(update={"known": known, "unheard": None if known else asked.unheard})


def _trace_outcome(
    state: Any, rt: Any, prev: AskedQuestion | None, asking: AskedQuestion | None
) -> None:
    """Known at the end of the turn (contract 2.4.3): the question out was asked again, is still
    out after the reply answered the caller's own question (`held`), or was answered."""
    if prev is None:
        return
    if asking is not None and asking.id == prev.id:
        action = "asked_again"
    elif asking is None and prev.owner != CASE and layer_out(state) is not None:
        action = "held"
    else:
        action = "answered"
    rt.tracer.emit("asked", action=action, id=prev.id)


def _check_cap(rt: Any, asked: AskedQuestion) -> None:
    """A question asked again past `question_asks_max` turns in a row: its own limit and the
    phase exit it leads to are missing (contract 2.4.3; tests fail on this trace). Every
    question's own limit (`limits.yaml`) ends its phase well before this one. The Case's steps
    share one id and count by their own limits (`silence_repeat_max`, `clarify_rounds_max`)."""
    from ..contract import limits

    if asked.owner != CASE and asked.asks > limits.get("question_asks_max"):
        rt.tracer.emit("asked_over_cap", id=asked.id, owner=asked.owner, asks=asked.asks)


def _check_mismatch(state: Any, rt: Any) -> None:
    """A question its own state says is out, which the reply did not ask: its asker did not call
    `ask` (tests fail on this trace). Another phase's question may wait while one is asked (an
    end-confirm over the service choice): it is not out, its phase waits for the turn."""
    from .dispatch import questions

    asked = state.dialog.asked
    for q in questions():
        if q.standing or (asked is not None and q.id == asked.id):
            continue
        if asked is not None and q.owner != asked.owner:
            continue
        if q.is_open(state):
            rt.tracer.emit(
                "asked_mismatch", open=q.id, asked=asked.id if asked is not None else None
            )


def out(state: Any) -> AskedQuestion | None:
    """The asked question while it is still out: a Case question, or a layer question whose
    state still says it is open."""
    from .dispatch import get

    asked = state.dialog.asked
    if asked is None:
        return None
    if asked.owner == CASE:
        return asked
    return asked if get(asked.id).is_open(state) else None


def layer_out(state: Any) -> AskedQuestion | None:
    """The asked layer question (not the Case's) while it is still out."""
    asked = out(state)
    return asked if asked is not None and asked.owner != CASE else None


def case_owns_turn(state: Any) -> bool:
    """The Case reads this turn's answer: it asked, or no other question was out when the caller
    spoke (the caller's own story, a free turn). Taken once, at the start of the turn: a
    handler that closes its question does not hand its answer to the Case."""
    owns = state.turn.case_owns
    return layer_out(state) is None if owns is None else owns


def start_turn(state: Any) -> None:
    """The caller spoke: who owns their answer is fixed for the turn. A handler may close its
    question before it reads the answer; the question still owns it."""
    state.turn.case_owns = None
    state.turn.case_owns = case_owns_turn(state)
    asked = layer_out(state)
    state.turn.asked_out = asked.id if asked is not None else None


def heard_no_question(state: Any, text: str | None) -> bool:
    """The question was out but the caller never heard it, and „Taip", „Turiu" is all they said:
    an answer to something else. The closing's „Ar dar kuo galiu padėti?" is not asked again."""
    from ..perceive.detectors import bare_answer

    asked = state.dialog.asked
    if asked is None or not asked.unheard or asked.owner == "closing" or state.closing.case_closed:
        return False
    return not asked.known and bare_answer(text)


def take_back_unheard(state: Any, rt: Any, text: str | None) -> None:
    """The caller never heard the question and said only „Taip": nothing reads these words as its
    answer. The Case's step was not asked, so the Case asks it again; any other question is said
    again as it was written (`dialog.unheard`), once: after that the caller knows it."""
    if not heard_no_question(state, text):
        return
    if state.dialog.asked.owner != CASE:
        state.turn.unheard_answer = bool(state.dialog.asked.again) and layer_out(state) is not None
        return
    from ..execute.step import unsay_unheard_step

    unsay_unheard_step(state, rt, "")


def foreign_open(state: Any, owner: str) -> bool:
    """Another phase's layer question is out: a phase working in the background does not take
    this turn."""
    asked = layer_out(state)
    return asked is not None and asked.owner != owner
