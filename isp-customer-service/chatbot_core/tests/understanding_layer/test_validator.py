"""The validator: a reading stands only on the caller's own words."""

import pytest
from agent.understanding.contracts import AnswerKind, Expectation, Reading, SideFact
from agent.understanding.validate import validate

FUNCTION = "Validatorius"


def _exp(**kw):
    return Expectation(**{"question_id": "q", "expects": "yes_no_or_value", **kw})


def _llm(kind, value=None, quote="", confidence=0.9, **kw):
    return Reading(
        question_id="q",
        kind=kind,
        value=value,
        quote=quote,
        source="llm",
        confidence=confidence,
        **kw,
    )


@pytest.mark.parametrize(
    "kind", [AnswerKind.YES, AnswerKind.NO, AnswerKind.REFUSAL, AnswerKind.FAREWELL]
)
def test_an_acting_kind_without_the_callers_words_is_unclear(kind):
    out = validate(_exp(), "gal", _llm(kind, quote="taip, tinka"))
    assert out.kind == AnswerKind.UNCLEAR and "quote_not_in_text" in out.notes


def test_a_quote_in_the_text_stands():
    assert validate(_exp(), "Taip, tinka", _llm(AnswerKind.YES, quote="taip")).kind == "yes"


def test_a_quote_is_whole_words_not_a_piece_of_one():
    """„ne" is not in „Nežinau": the model's quote must be the caller's own word."""
    out = validate(_exp(), "Nežinau", _llm(AnswerKind.NO, quote="ne"))
    assert out.kind == AnswerKind.UNCLEAR and "quote_not_in_text" in out.notes
    assert validate(_exp(), "Ne, nežinau", _llm(AnswerKind.NO, quote="Ne")).kind == "no"


def test_a_quote_stands_over_punctuation_and_diacritics():
    out = validate(_exp(), "Taip, tiks šis.", _llm(AnswerKind.YES, quote="taip tiks sis"))
    assert out.kind == "yes"


def test_a_question_needs_no_quote():
    out = validate(_exp(), "O kiek tai kainuos?", _llm(AnswerKind.QUESTION))
    assert out.kind == AnswerKind.QUESTION


def test_a_value_outside_the_choices_is_unclear():
    exp = _exp(expects="choice", choices=["register", "cancel"])
    out = validate(exp, "registruokit", _llm(AnswerKind.VALUE, "maybe", "registruokit"))
    assert out.kind == AnswerKind.UNCLEAR and "value_not_a_choice" in out.notes


def test_a_phone_the_caller_did_not_say_is_unclear():
    exp = _exp(value_type="phone")
    out = validate(exp, "skambinkit man", _llm(AnswerKind.VALUE, "860012345", "skambinkit man"))
    assert out.kind == AnswerKind.UNCLEAR and "phone_not_grounded" in out.notes


def test_a_phone_the_caller_said_stands():
    text = "mano numeris 860012345"
    out = validate(_exp(value_type="phone"), text, _llm(AnswerKind.VALUE, "860012345", text))
    assert out.kind == AnswerKind.VALUE and out.value


def test_hours_the_caller_did_not_say_are_unclear():
    out = validate(
        _exp(value_type="hours"), "nežinau", _llm(AnswerKind.VALUE, "po pietų", "nežinau")
    )
    assert out.kind == AnswerKind.UNCLEAR


def test_an_irreversible_kind_read_by_the_model_alone_is_unclear():
    exp = _exp(irreversible=[AnswerKind.FAREWELL])
    out = validate(exp, "Viso gero", _llm(AnswerKind.FAREWELL, quote="Viso gero"))
    assert out.kind == AnswerKind.UNCLEAR and "llm_irreversible" in out.notes


def test_the_same_kind_read_by_a_rule_stands():
    exp = _exp(irreversible=[AnswerKind.FAREWELL])
    r = Reading(question_id="q", kind=AnswerKind.FAREWELL, quote="Viso gero")
    assert validate(exp, "Viso gero", r).kind == AnswerKind.FAREWELL


def test_a_low_confidence_model_reading_is_unclear():
    out = validate(_exp(), "taip", _llm(AnswerKind.YES, quote="taip", confidence=0.1))
    assert out.kind == AnswerKind.UNCLEAR and "low_confidence" in out.notes


def test_a_refusal_reason_the_question_does_not_tell_apart_is_dropped():
    exp = _exp(refusals=["no_ticket"])
    out = validate(exp, "nereikia", _llm(AnswerKind.REFUSAL, "call_back", "nereikia"))
    assert out.kind == AnswerKind.REFUSAL and out.value is None


def test_a_side_fact_needs_an_allowed_value_and_its_own_quote():
    facts = [
        SideFact(key="lights", value="on", quote="lemputės dega"),
        SideFact(key="lights", value="purple", quote="lemputės dega"),
        SideFact(key="power_cable", value="plugged", quote="laidas įjungtas"),
        SideFact(key="nonsense", value="yes", quote="taip"),
    ]
    r = _llm(AnswerKind.YES, quote="Taip", side_facts=facts)
    assert validate(_exp(), "Taip, lemputės dega", r).facts() == {"lights": "on"}
