"""A state built by hand for a rule test has no spoken reply behind it: these put in the question
book (D-31) what the asker would have spoken."""

from __future__ import annotations

from typing import Any


def ask_open(state: Any) -> Any:
    """The question the state's flags hold open is the one asked (the asker just spoke it).
    Standing questions need no asker. Returns the state, so a call can wrap it."""
    from agent.decide.asked import ask_now
    from agent.decide.dispatch import questions

    question = next((q for q in questions() if not q.standing and q.is_open(state)), None)
    if question is not None:
        ask_now(state, question.id)
    return state


def next_turn(state: Any) -> Any:
    """The rule's reply of the last turn was spoken: what it asked is out (else what the state
    holds open), as the next turn begins. For tests that call a rule turn after turn."""
    from agent.decide.asked import ask_now

    asking = state.turn.asking
    if asking is not None:
        ask_now(state, asking.id)
        return state
    return ask_open(state)


def new_turn(state: Any, text: str) -> Any:
    """The caller speaks again on a state a rule just planned on: what it asked is out, and the
    turn starts fresh with `text`, as perceive starts it."""
    from agent.decide.asked import start_turn
    from agent.graph_v2.state import TurnScratch

    next_turn(state)
    state.turn = TurnScratch(user_input=text)
    start_turn(state)
    return state
