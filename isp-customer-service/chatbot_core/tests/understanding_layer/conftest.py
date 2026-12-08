"""Calls in layer mode, and a way to hand the engine a given reading."""

from contextlib import contextmanager
from unittest.mock import patch

import pytest
from agent.understanding.contracts import AnswerKind, Reading, SideFact

from tests.ticket.conftest import at_contacts  # noqa: F401 (the contact dialogue's start)

# The questions' states, reached through the real graph from the contact dialogue.
NEW = "868321007"
TO_REGISTERED = ["Taip", "Bet kada"]


@pytest.fixture
def layer(monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", "layer")


@contextmanager
def reading(kind, value=None, quote="", facts=None, source="llm", confidence=0.9):
    """The next turn is read as `kind` (validated as usual); the turns after it are read by the
    real reader with the model off."""
    from agent.understanding import reader as reader_mod
    from agent.understanding.validate import validate

    real = reader_mod.read
    used = []

    def _read(exp, text, *, model=None):
        if used:
            return real(exp, text, model=model)
        used.append(exp.question_id)
        r = Reading(
            question_id=exp.question_id,
            kind=AnswerKind(kind),
            value=value,
            quote=quote or text,
            source=source,
            confidence=confidence,
            side_facts=[SideFact(key=k, value=v, quote=q) for k, (v, q) in (facts or {}).items()],
        )
        from agent.understanding.rules import module_for

        # As the reader does: the validator, then the question's own checks.
        checked = module_for(exp.question_id).adjust(exp, text, validate(exp, text, r))
        return checked.model_copy(update={"utterance": text.strip()})

    with patch.object(reader_mod, "read", side_effect=_read):
        yield used
