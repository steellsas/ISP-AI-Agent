"""The contradiction question (D-05) on a Case turn, through `stage.plan`: it is spoken or
stays due, and the turn after it reads the answer to it and to nothing else."""

import pytest
from agent.analyst.node import apply
from agent.analyst.signals import Signal
from agent.decide import hypothesis
from agent.decide.plan import Say, TurnPlan
from agent.decide.rules import stage
from agent.evidence import CLIENT, set_fact
from agent.perceive.evidence import ingest_client_evidence
from agent.perceive.node import read_turn_start

FUNCTION = "Faktų konfliktas"

CONFLICT_RULE = "diagnosis.evidence_conflict_clarify"
FLIP_RULE = "diagnosis.fact_confirm"
FLIP_WORDS = "Tik pasitikslinsiu — supratau, kad rozetė neveikia. Ar teisingai?"


@pytest.fixture
def call(make_state, make_runtime):
    state, rt = make_state("+37060012353"), make_runtime()
    state.identity.customer_id = "CUST009"
    state.identity.caller_name = "Tomas"
    state.diagnosis.verdicts["network"] = {"reason": "no_mac_observed"}
    state.case.fault, state.case.solution = "no_mac_observed", 0
    return state, rt


def _turn(state, rt, text, facts=None):
    """One caller turn: heard, ingested, decided."""
    state.turn = type(state.turn)(user_input=text)
    read_turn_start(state, rt, text)
    state.turn.perception = {
        "utterance": text,
        "facts": {k: {"value": v} for k, v in (facts or {}).items()},
    }
    ingest_client_evidence(state, rt, text)
    return stage.plan(state, rt)


def _spoken(state):
    """The reply to the planned step went out (what the speaker marks)."""
    state.case.step_said = state.case.step


def _conflict(state, rt):
    set_fact(state.diagnosis.evidence, "lights", "on", CLIENT, 1)
    assert hypothesis.doubt(state, rt, "conflict", "lights", "on", "off", source="analyst")


def _flip(state, rt):
    apply(state, rt, [_analyst("already_answered", "outlet_works", "not_working")])


def _analyst(kind, key, value):
    return Signal(type=kind, fact_key=key, value=value, confidence=0.9, turn_index=0)


class TestAsked:
    def test_a_conflict_on_a_case_turn_is_spoken_instead_of_the_step(self, call):
        state, rt = call
        _conflict(state, rt)

        plan = _turn(state, rt, "Gerai")

        assert plan.rule == CONFLICT_RULE and plan.say.kind == "phrase"
        assert state.diagnosis.contradiction.asked
        assert (state.case.step, state.case.step_said, state.case.awaiting) == (0, -1, None)
        assert state.diagnosis.pending_evidence_key is None

    def test_a_flip_is_asked(self, call):
        state, rt = call
        _flip(state, rt)

        plan = _turn(state, rt, "Gerai")

        assert plan.rule == FLIP_RULE and plan.say.text == FLIP_WORDS
        assert state.diagnosis.contradiction.asked
        assert "outlet_works" not in state.diagnosis.evidence

    def test_a_volunteered_story_flip_is_parked_and_asked_the_same_turn(self, call):
        state, rt = call

        plan = _turn(state, rt, "Rozetė neveikia", {"outlet_works": "not_working"})

        assert plan.rule == FLIP_RULE
        assert "outlet_works" not in state.diagnosis.evidence

    def test_a_standing_question_is_taken_back_while_the_doubt_is_asked(self, call):
        state, rt = call
        first = _turn(state, rt, "Neveikia internetas")
        assert first.rule.startswith("case.")
        _spoken(state)
        _conflict(state, rt)

        plan = _turn(state, rt, "Aha")

        assert plan.rule == CONFLICT_RULE
        assert state.case.step_said == -1

    @pytest.mark.parametrize("rule", ["case.confirm", "case.how_to"])
    def test_a_case_move_that_is_not_held_leaves_the_question_due(self, rule, call, monkeypatch):
        state, rt = call
        _conflict(state, rt)
        move = TurnPlan(owner="procedure", rule=rule, say=Say(kind="directive", stage="diagnosis"))
        monkeypatch.setattr(stage, "_stage_plan", lambda s, r: move)

        assert stage.plan(state, rt) is move
        assert state.diagnosis.contradiction is not None
        assert not state.diagnosis.contradiction.asked

    def test_a_technician_demand_is_not_held_back(self, call):
        state, rt = call
        _conflict(state, rt)

        plan = _turn(state, rt, "Registruokite meistrą, nieko netikrinsiu")

        assert plan.rule != CONFLICT_RULE
        c = state.diagnosis.contradiction
        assert c is None or not c.asked

    def test_another_open_question_writes_the_flip_off(self, call):
        from agent.decide.question import register

        state, rt = call
        register(state, rt, "ident", "caller_name")
        _flip(state, rt)

        plan = _turn(state, rt, "Gerai")

        assert plan.rule != FLIP_RULE
        assert state.diagnosis.contradiction is None

    def test_a_flip_the_ledger_has_meanwhile_answered_is_not_asked(self, call):
        state, rt = call
        _flip(state, rt)
        set_fact(state.diagnosis.evidence, "outlet_works", "tried", CLIENT, 1)

        plan = _turn(state, rt, "Gerai")

        assert plan.rule != FLIP_RULE
        assert state.diagnosis.contradiction is None


ANSWERS = [
    # text, facts the reading gave, what the ledger holds afterwards
    ("Taip", None, "not_working"),
    ("Taip, teisingai", None, "not_working"),
    ("Taip. O kiek tai kainuos?", None, "not_working"),
    ("Neveikia, sakau", {"outlet_works": "not_working"}, "not_working"),
    ("Ne", None, None),
    ("Ne.", {"outlet_works": "not_working"}, None),
    ("Ne, išbandžiau, veikia", {"outlet_works": "tried"}, "tried"),
    ("Nežinau", None, None),
    ("O kam jums to reikia?", None, None),
    ("Nenoriu atsakinėti", None, None),
    ("Viso gero", None, None),
    ("Palaukite minutėlę", None, None),
    ("Aš Tomas, nuomininkas", None, None),
]


class TestFlipAnswers:
    @pytest.mark.parametrize(("text", "facts", "held"), ANSWERS)
    def test_the_answer_ends_the_question_and_the_next_turns_do_not_ask_it_again(
        self, text, facts, held, call
    ):
        state, rt = call
        _flip(state, rt)
        assert _turn(state, rt, "Gerai").rule == FLIP_RULE

        plan = _turn(state, rt, text, facts)

        assert state.diagnosis.contradiction is None
        assert (state.diagnosis.evidence.get("outlet_works") or {}).get("value") == held
        assert plan.rule not in (FLIP_RULE, CONFLICT_RULE)
        _flip(state, rt)  # the analyst reads the same words again
        assert state.diagnosis.contradiction is None
        assert _turn(state, rt, "Gerai").rule != FLIP_RULE

    def test_a_fact_given_out_of_turn_is_kept(self, call):
        state, rt = call
        _flip(state, rt)
        _turn(state, rt, "Gerai")

        _turn(state, rt, "Lemputės nedega", {"lights": "off"})

        assert state.diagnosis.evidence["lights"]["value"] == "off"
        assert "outlet_works" not in state.diagnosis.evidence

    def test_said_again_after_a_no_it_is_taken(self, call):
        state, rt = call
        _flip(state, rt)
        _turn(state, rt, "Gerai")
        _turn(state, rt, "Ne")

        plan = _turn(state, rt, "Vis dėlto rozetė neveikia", {"outlet_works": "not_working"})

        assert plan.rule != FLIP_RULE
        assert state.diagnosis.evidence["outlet_works"]["value"] == "not_working"

    def test_a_new_contradiction_is_accepted_afterwards(self, call):
        state, rt = call
        _flip(state, rt)
        _turn(state, rt, "Gerai")
        _turn(state, rt, "Ne")

        _conflict(state, rt)

        assert _turn(state, rt, "Gerai").rule == CONFLICT_RULE


class TestTheStepIsNotAnswered:
    """The words that answer the doubt do not move the Case's step."""

    @pytest.mark.parametrize("text", ["Taip", "Ne", "Gerai", "Padariau"])
    @pytest.mark.parametrize("step", [0, 1, 2])
    def test_the_step_stays(self, step, text, call):
        state, rt = call
        state.case.step = step
        if step:
            state.case.facts["reachable"] = "yes"
        _turn(state, rt, "Klausau")
        _spoken(state)
        asked = state.case.step
        assert hypothesis.doubt(state, rt, "flip", "outlet_works", None, "not_working")
        assert _turn(state, rt, "Mhm").rule == FLIP_RULE
        known = dict(state.case.facts)

        plan = _turn(state, rt, text)

        assert state.case.step == asked
        assert plan.rule.startswith("case.") and plan.rule != "case.wait"
        changed = {k for k, v in state.case.facts.items() if known.get(k) != v}
        assert changed <= {"outlet_works"}


class TestAnalystFilter:
    def test_a_value_the_fact_cannot_take_opens_nothing(self, call):
        state, rt = call

        apply(state, rt, [_analyst("already_answered", "outlet_works", "paid")])

        assert state.diagnosis.contradiction is None


@pytest.mark.parametrize("text", ["Taip", "Gerai", "Padariau"])
def test_an_instruction_out_before_the_doubt_is_neither_done_nor_waited_on(text, call):
    state, rt = call
    from agent.contract import cards as catalog

    steps = catalog.card("no_mac_observed").solution[0].steps
    connect = next(i for i, s in enumerate(steps) if s.module == "connect_direct")
    state.case.step = connect  # connect the computer to the line
    state.case.facts.update(reachable="yes", bridge_agreed="yes", has_computer="yes")
    first = _turn(state, rt, "Klausau")
    assert first.rule == "case.connect_direct"
    _spoken(state)
    assert hypothesis.doubt(state, rt, "flip", "outlet_works", None, "not_working")
    assert _turn(state, rt, "Mhm").rule == FLIP_RULE

    plan = _turn(state, rt, text)

    assert (plan.rule, state.case.step) == ("case.connect_direct", connect)
