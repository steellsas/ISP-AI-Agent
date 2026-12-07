"""The contracts between the engine and the layer (D-29)."""

from agent.understanding.contracts import AnswerKind, Reading, SideFact

FUNCTION = "Kontraktai"


def test_every_answer_kind_is_listed():
    assert [k.value for k in AnswerKind] == [
        "yes",
        "no",
        "value",
        "question",
        "refusal",
        "farewell",
        "other_answer",
        "unclear",
    ]


def test_reading_facts_are_a_plain_map():
    r = Reading(
        question_id="q",
        kind=AnswerKind.YES,
        side_facts=[SideFact(key="lights", value="on", quote="dega")],
    )
    assert r.facts() == {"lights": "on"}


def test_reading_round_trips_through_json():
    r = Reading(question_id="q", kind=AnswerKind.VALUE, value="868", source="llm", notes=["x"])
    assert Reading.model_validate(r.model_dump(mode="json")) == r
