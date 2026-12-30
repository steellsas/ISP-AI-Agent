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

from typing import Any

from ..graph_v2.state import AskedQuestion

CASE = "case"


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
    _trace_outcome(state, rt, prev, asking)
    if asking is None:
        state.dialog.asked = layer_out(state)
        if prev is not None and state.dialog.asked is None:
            rt.tracer.emit("asked", action="closed", id=prev.id, owner=prev.owner)
    else:
        asks = prev.asks + 1 if prev is not None and prev.id == asking.id else 1
        unheard = state.turn.question_unsaid
        state.dialog.asked = asking.model_copy(
            update={"turn": caller_turn(state), "asks": asks, "unheard": unheard}
        )
        said = {"unheard": unheard} if unheard else {}
        rt.tracer.emit("asked", id=asking.id, owner=asking.owner, asks=asks, **said)
        _check_cap(rt, state.dialog.asked)
    state.turn.asking = None
    state.turn.question_unsaid = None
    _check_mismatch(state, rt)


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


def heard_no_question(state: Any, question_id: str | None, text: str | None) -> bool:
    """The question was out but the caller never heard it, and „Taip", „Turiu" is all they said:
    an answer to something else. The closing's „Ar dar kuo galiu padėti?" is not asked again."""
    from ..perceive.detectors import bare_answer

    asked = state.dialog.asked
    if asked is None or not asked.unheard or asked.owner == "closing" or state.closing.case_closed:
        return False
    return (question_id is None or asked.id == question_id) and bare_answer(text)


def take_back_unheard(state: Any, rt: Any, text: str | None) -> None:
    """The Case's question did not fit in the reply and the caller said only „Taip": the step
    was not asked, so nothing reads these words as its answer and it is asked again."""
    asked = state.dialog.asked
    if asked is None or asked.owner != CASE or not heard_no_question(state, asked.id, text):
        return
    from ..execute.step import unsay_unheard_step

    unsay_unheard_step(state, rt, "")


def foreign_open(state: Any, owner: str) -> bool:
    """Another phase's layer question is out: a phase working in the background does not take
    this turn."""
    asked = layer_out(state)
    return asked is not None and asked.owner != owner
