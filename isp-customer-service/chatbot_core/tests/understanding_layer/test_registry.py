"""Every question has a handler per answer kind; a gap stops the start."""

import pytest
from agent.understanding.contracts import AnswerKind, Expectation
from agent.understanding.questions import BY_KIND, MIXED, Question, missing_handlers

FUNCTION = "Klausimų registras"


def _q(qid, kinds, owner="test", mixed=BY_KIND):
    return Question(
        id=qid,
        owner=owner,
        mixed=mixed,
        is_open=lambda s: False,
        expectation=lambda s, rt: Expectation(question_id=qid, expects="open"),
        handlers={k: (lambda s, rt, r, k=k: k) for k in kinds},
    )


def test_a_complete_question_passes():
    assert missing_handlers([_q("a", list(AnswerKind))]) == []


def test_a_missing_handler_is_named():
    errors = missing_handlers([_q("a", [AnswerKind.YES])])
    assert errors and "no handler for" in errors[0] and "unclear" in errors[0]


@pytest.mark.parametrize("kind", [AnswerKind.FAREWELL, AnswerKind.QUESTION])
def test_a_question_without_a_farewell_or_a_question_handler_is_named(kind):
    """Contract 2.4.2: a goodbye and a question get an answer at every question."""
    errors = missing_handlers([_q("a", [k for k in AnswerKind if k != kind])])
    assert errors == [f"question a: no handler for {kind.value}"]


def test_a_question_without_a_mixed_turn_handler_is_named():
    """Contract 2.4.2: „Ne, Tomas" is declared at every question — its own handler or BY_KIND."""
    assert missing_handlers([_q("a", list(AnswerKind), mixed=None)]) == [
        "question a: no handler for a mixed turn"
    ]
    assert missing_handlers([_q("a", list(AnswerKind), mixed="kind")]) == [
        "question a: no handler for a mixed turn"
    ]


def test_a_mixed_reading_goes_to_the_mixed_handler():
    from agent.understanding.contracts import Reading

    q = _q("a", list(AnswerKind), mixed=lambda s, rt, r: "mixed")
    no = Reading(question_id="a", kind=AnswerKind.NO)
    assert q.handler_for(no)(None, None, no) == AnswerKind.NO
    mixed = no.model_copy(update={"signals": [MIXED]})
    assert q.handler_for(mixed)(None, None, mixed) == "mixed"
    by_kind = _q("a", list(AnswerKind))
    assert by_kind.handler_for(mixed)(None, None, mixed) == AnswerKind.NO


@pytest.mark.parametrize(
    ("said", "mixed"),
    [
        ("Ne, Tomas", True),
        ("Ne, Tomas, mano vardas.", True),
        ("Taip, turiu dar klausimą", True),
        ("Ne", False),
        ("Ne, ačiū", False),
        ("Ne, viskas gerai, ačiū", False),
        ("Taip, teisingai", False),
        ("Ne, nebenoriu kalbėti", False),  # the rest is a wish to stop, not more
        ("Ne, viso gero", False),
    ],
)
def test_the_reader_marks_a_yes_or_no_with_more(said, mixed):
    from agent.understanding.reader import read

    exp = Expectation(question_id="closing_turn", expects="open", use_llm=False)
    reading = read(exp, said)
    if reading.kind in (AnswerKind.YES, AnswerKind.NO):
        assert reading.has(MIXED) is mixed
    else:
        assert not mixed and not reading.has(MIXED)


def test_every_question_declares_its_mixed_turn():
    from agent.decide.dispatch import questions

    own = {q.id for q in questions() if callable(q.mixed)}
    assert own == {"closing_turn", "inform_wrap"}
    assert all(q.mixed == BY_KIND for q in questions() if q.id not in own)


def test_a_reply_that_leaves_a_question_open_unasked_is_caught(make_state, make_runtime):
    """D-31: an asker that did not call `ask` is found by the trace guard the suite fails on."""
    from agent.decide.asked import commit

    state, rt = make_state("+37060020112"), make_runtime()
    state.dialog.end_confirm_pending = True  # the end-confirm is out, but nobody asked it
    events = []
    rt.tracer.emit = lambda kind, **f: events.append({"type": kind, **f})
    commit(state, rt, None)
    assert {"type": "asked_mismatch", "open": "end_confirm", "asked": None} in events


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
        "person_why",
        "person_choice",
    }


def test_a_missing_handler_stops_the_service_at_start(monkeypatch):
    from agent.contract import loader
    from agent.contract.loader import KnowledgeError
    from agent.decide import dispatch

    monkeypatch.setattr(dispatch, "questions", lambda: [_q("broken", [AnswerKind.YES])])
    with pytest.raises(KnowledgeError, match="broken"):
        loader._check_questions()


# --- contract 2.4.3: known at the end of the turn, and a cap -----------------------------------


def _book(make_state, make_runtime):
    state, rt = make_state("+37060020112"), make_runtime()
    events = []
    rt.tracer.emit = lambda kind, **f: events.append({"type": kind, **f})
    return state, rt, events


def _reply_asks(state, rt, question_id):
    from agent.decide.asked import ask, commit

    ask(state, question_id)
    commit(state, rt, None)


def test_the_end_of_the_turn_knows_whether_the_question_was_answered(make_state, make_runtime):
    from agent.decide.asked import commit

    state, rt, events = _book(make_state, make_runtime)
    state.dialog.end_confirm_pending = True
    _reply_asks(state, rt, "end_confirm")
    _reply_asks(state, rt, "end_confirm")
    assert {"type": "asked", "action": "asked_again", "id": "end_confirm"} in events
    assert state.dialog.asked.asks == 2
    commit(state, rt, None)  # the reply answered the caller's own question: still out
    assert {"type": "asked", "action": "held", "id": "end_confirm"} in events
    assert {"type": "asked", "action": "answered", "id": "end_confirm"} not in events
    assert state.dialog.asked.id == "end_confirm"
    state.dialog.end_confirm_pending = False
    commit(state, rt, None)
    assert {"type": "asked", "action": "answered", "id": "end_confirm"} in events
    assert state.dialog.asked is None


def test_a_question_asked_past_the_cap_is_caught(make_state, make_runtime):
    """No question is asked more than `question_asks_max` times in a row: its own limit and
    phase exit come first. The suite fails on `asked_over_cap` (tests/conftest.py)."""
    from agent.contract import limits

    state, rt, events = _book(make_state, make_runtime)
    state.dialog.end_confirm_pending = True
    cap = limits.get("question_asks_max")
    for _ in range(cap):
        _reply_asks(state, rt, "end_confirm")
    assert not [e for e in events if e["type"] == "asked_over_cap"]
    _reply_asks(state, rt, "end_confirm")
    assert {
        "type": "asked_over_cap",
        "id": "end_confirm",
        "owner": "dialog",
        "asks": cap + 1,
    } in events


def test_the_cases_steps_count_by_their_own_limits(make_state, make_runtime):
    from agent.contract import limits
    from agent.decide.asked import ask_case, commit

    state, rt, events = _book(make_state, make_runtime)
    for _ in range(limits.get("question_asks_max") + 2):
        ask_case(state, None)
        commit(state, rt, None)
    assert not [e for e in events if e["type"] == "asked_over_cap"]


def test_the_cap_is_above_every_questions_own_limit():
    """The most asks in a row the suite reaches is 7 (`ident_part` to its safety cap)."""
    from agent.contract import limits

    assert limits.get("question_asks_max") > limits.get("ident_no_progress_max")
