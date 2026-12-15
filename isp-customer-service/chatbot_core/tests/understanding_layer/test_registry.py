"""Every question has a handler per answer kind; a gap stops the start."""

import pytest
from agent.understanding.contracts import AnswerKind, Expectation
from agent.understanding.questions import Question, missing_handlers

FUNCTION = "Klausimų registras"


def _q(qid, kinds, owner="test"):
    return Question(
        id=qid,
        owner=owner,
        is_open=lambda s: False,
        expectation=lambda s, rt: Expectation(question_id=qid, expects="open"),
        handlers={k: (lambda s, rt, r: None) for k in kinds},
    )


def test_a_complete_question_passes():
    assert missing_handlers([_q("a", list(AnswerKind))]) == []


def test_a_missing_handler_is_named():
    errors = missing_handlers([_q("a", [AnswerKind.YES])])
    assert errors and "no handler for" in errors[0] and "unclear" in errors[0]


def test_a_question_without_an_owner_is_named():
    """D-31: every question belongs to a phase."""
    assert missing_handlers([_q("a", list(AnswerKind), owner="")]) == ["question a: no owner"]


def test_the_standing_questions_are_the_phase_states():
    """D-31: only these read a turn no asked question owns; every other one is asked."""
    from agent.decide.dispatch import questions

    assert {q.id for q in questions() if q.standing} == {
        "problem",
        "ident_part",
        "free_turn",
        "closing_turn",
        "debt_news",
        "inform_wrap",
        "post_registration_phone",
    }


def test_a_question_registered_twice_is_named():
    q = _q("a", list(AnswerKind))
    assert any("twice" in e for e in missing_handlers([q, q]))


def test_the_engines_questions_are_complete():
    from agent.decide.dispatch import check, questions

    assert check() == []
    assert {q.id for q in questions()} == {
        "ticket_phone",
        "ticket_hours",
        "problem",
        "problem_confirm",
        "problem_service",
        "phone_readback",
        "ticket_cancel_confirm",
        "post_registration_readback",
        "post_registration_phone",
        "ident_confirm",
        "ident_choice",
        "ident_part",
        "ident_code",
        "ident_again",
        "ident_city_unserved",
        "name_confirm",
        "end_confirm",
        "end_ticket_offer",
        "reopen_confirm",
        "caller_name",
        "free_turn",
        "closing_turn",
        "debt_facts",
        "debt_offer",
        "debt_news",
        "inform_wrap",
        "wrap_handover",
    }


def test_a_missing_handler_stops_the_service_at_start(monkeypatch):
    from agent.contract import loader
    from agent.contract.loader import KnowledgeError
    from agent.decide import dispatch

    monkeypatch.setattr(dispatch, "questions", lambda: [_q("broken", [AnswerKind.YES])])
    with pytest.raises(KnowledgeError, match="broken"):
        loader._check_questions()
