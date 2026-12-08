"""The reading golden set without a model: what the rules read must be what the case expects
(a rule reading is final, so a wrong one is never corrected by the model)."""

import json

import pytest
from agent.eval.perception import run

FUNCTION = "Skaitytuvas"

CASES = json.loads(run.READING.read_text(encoding="utf-8"))["cases"]


def test_the_golden_set_covers_every_question_and_kind():
    from agent.decide.dispatch import questions

    assert {c["question_id"] for c in CASES} == {q.id for q in questions()}
    assert {c["expect"]["kind"] for c in CASES} == {
        "yes",
        "no",
        "value",
        "question",
        "refusal",
        "farewell",
        "other_answer",
        "unclear",
    }
    assert len(CASES) >= 50


def _gap(case):
    if "known_gap" not in case:
        return case
    return pytest.param(
        case, id=case["id"], marks=pytest.mark.xfail(strict=True, reason=case["known_gap"])
    )


@pytest.mark.parametrize("case", [_gap(c) for c in CASES], ids=[c["id"] for c in CASES])
def test_a_final_rule_reading_is_right(case):
    """A STRONG rule reading is final (no model call); a weak one is the model's to correct."""
    from agent.decide.dispatch import open_question
    from agent.understanding.rules import readers

    state, rt = run.reading_state(case)
    exp = open_question(state).expectation(state, rt)
    ruled = readers()[case["question_id"]](exp, case["utterance"])
    if ruled is not None and ruled[1]:
        r = ruled[0]
        parts = {p.key: p.value for p in r.parts}
        assert run._same(case, r.kind.value, r.value, parts), (
            f"rules read {r.kind.value} {r.value!r} {parts}, want {case['expect']}"
        )


def test_the_layer_reads_every_case_without_a_model():
    for case in CASES:
        kind, *_ = run.read_layer(case)
        assert kind


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_the_legacy_adapter_reads_every_case(case):
    got = run.read_legacy(case)
    assert got is None or got[0] in {
        "yes",
        "no",
        "value",
        "question",
        "refusal",
        "farewell",
        "other_answer",
        "unclear",
    }
