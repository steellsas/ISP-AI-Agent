"""Replay of a recorded call: the caller's words as speech recognition wrote them, and what the
model read in each of them then. The engine runs for real; no provider is called."""

from __future__ import annotations

from contextlib import contextmanager
from unittest.mock import patch


def part(kind: str, about: str, value: str, quote: str) -> dict[str, str]:
    return {"kind": kind, "about": about, "value": value, "quote": quote}


@contextmanager
def model_heard(readings: dict[str, list[dict[str, str]]]):
    """The perception model answers with the recorded parts of the caller's words. A turn with no
    record (the engine read it alone in the call) and every other model role get no answer."""

    def _answer(*_args, messages=None, role=None, **_kwargs):
        words = messages[-1]["content"] if messages else ""
        if role == "perception" and words in readings:
            return {"parts": [dict(p) for p in readings[words]]}
        raise RuntimeError("json_validate_failed: no recorded reading")

    with patch("src.services.llm.client.llm_json_completion", side_effect=_answer):
        yield


def reopened_at(c, words: str):
    """The caller names another address and says yes until it is the one the call is about."""
    before = c.identity.customer_id
    c.say(words)
    for _ in range(4):
        if c.identity.customer_id not in (None, before):
            return c
        c.say("Taip")
    raise AssertionError(f"still {c.identity.customer_id}: {c.rules[-6:]} {c.replies[-3:]}")
