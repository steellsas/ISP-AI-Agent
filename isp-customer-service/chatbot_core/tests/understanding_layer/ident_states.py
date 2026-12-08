"""The identification questions' states, reached through the real graph, and a way to hand the
engine a given identification reading (with its parts)."""

from contextlib import contextmanager
from unittest.mock import patch

from agent.understanding.contracts import AnswerKind, Part, Reading

UNKNOWN = "+37000000000"  # no customer has it: no phone candidate, a callback is possible
CODE = "AB-10104"  # CUST104

# question → (step the engine asks, turns from the call's start to that question)
STATES = {
    "ident_confirm": ("address_confirm", ["Neveikia internetas", "Dainų gatvė 5 butas 5"]),
    "ident_choice": ("ask_village", ["Neveikia internetas", "Šiaulių rajonas"]),
    "ident_part": ("ask_house", ["Neveikia internetas", "Dainų gatvė"]),
    "ident_code": (
        "ask_code",
        [
            "Neveikia internetas",
            "Nežinau adreso, aš ne namie",
            "Negaliu dabar pasakyti",
            "Na tikrai neprisimenu",
        ],
    ),
    "ident_again": ("address_again", ["Neveikia internetas", "Dainų gatvė 99", "99"]),
    "ident_city_unserved": ("city_not_served", ["Neveikia internetas", "Vilnius"]),
    "name_confirm": (
        "name_confirm",
        ["Neveikia internetas", "Dainų gatvė 5 butas 5", "Taip", "Vilma"],
    ),
}


def at(call, question: str):
    """A call standing at `question`."""
    step, turns = STATES[question]
    c = call(UNKNOWN)
    for text in turns:
        c.say(text)
    want = "identification.name_confirm" if question == "name_confirm" else f"identify.{step}"
    assert c.rule == want, f"{question}: at {c.rule}, not {want}"
    return c


@contextmanager
def ident_reading(question, kind, value=None, parts=None, source="llm", confidence=0.9):
    """The next read of `question` is `kind` with `parts` ({key: (value, quote)}), validated as
    usual; every other read is the real reader's with the model off."""
    from agent.understanding import reader as reader_mod
    from agent.understanding.validate import validate

    real = reader_mod.read
    used = []

    def _read(exp, text, *, model=None):
        if used or exp.question_id != question:
            return real(exp, text, model=model)
        used.append(exp.question_id)
        r = Reading(
            question_id=exp.question_id,
            kind=AnswerKind(kind),
            value=value,
            quote=text,
            source=source,
            confidence=confidence,
            parts=[
                Part(key=k, value=v, quote=q, confidence=confidence)
                for k, (v, q) in (parts or {}).items()
            ],
        )
        return validate(exp, text, r).model_copy(update={"utterance": text.strip()})

    with patch.object(reader_mod, "read", side_effect=_read):
        yield used
