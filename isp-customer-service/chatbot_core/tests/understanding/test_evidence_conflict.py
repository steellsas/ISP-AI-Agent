"""The fact-contradiction question (D-05): said in the caller's words or not at all, and never
over another question the caller is answering."""

import re

import pytest
from agent.analyst.node import apply
from agent.analyst.signals import Signal
from agent.decide import hypothesis
from agent.decide.rules.case_rule import fact_words
from agent.decide.rules.reply import plan_reply
from agent.fact_catalog import client_facts

from tests.asked_state import next_turn

FUNCTION = "Faktų konfliktas"

CONFLICT_RULE = "diagnosis.evidence_conflict_clarify"


def _signal(**kw):
    return Signal(**{"type": "contradiction", "confidence": 0.9, "turn_index": 0, **kw})


def _identified(make_state):
    state = make_state("+37060020101")
    state.identity.customer_id = "CUST101"
    state.identity.caller_name = "Tomas"
    return state


def _told_debt(make_state):
    state = _identified(make_state)
    state.diagnosis.verdicts["network"] = {"reason": "billing_suspended"}
    state.diagnosis.news_delivered = True
    return state


def _doubt(state, rt, key, before, now):
    from agent.evidence import CLIENT, set_fact

    set_fact(state.diagnosis.evidence, key, before, CLIENT, 1)
    assert hypothesis.doubt(state, rt, "conflict", key, before, now, source="analyst")


def _fact_pairs():
    for key, item in sorted(client_facts().items()):
        values = sorted(item.values)
        for a in values:
            for b in values:
                if a != b:
                    yield key, a, b


class TestWording:
    @pytest.mark.parametrize(("key", "before", "now"), list(_fact_pairs()))
    def test_no_fact_is_ever_asked_with_its_internal_name_or_value(
        self, key, before, now, make_state, make_runtime
    ):
        state, rt = _identified(make_state), make_runtime()
        _doubt(state, rt, key, before, now)

        a, b = fact_words(key, before), fact_words(key, now)

        plan = plan_reply(next_turn(state), rt, "Ne, jau kitaip")

        if not a or not b or a == b:
            assert plan is None or plan.rule != CONFLICT_RULE
            assert state.diagnosis.contradiction is None  # written off, not left hanging
            return
        assert plan is not None and plan.rule == CONFLICT_RULE, (key, before, now)
        text = plan.say.text or ""
        for raw in {key, before, now}:
            if re.fullmatch(r"[a-z_]+", raw):
                assert not re.search(rf"\b{re.escape(raw)}\b", text), (raw, text)
        assert "{" not in text

    def test_a_card_fact_is_asked_in_its_own_words(self, make_state, make_runtime):
        state, rt = _identified(make_state), make_runtime()
        _doubt(state, rt, "restored", "no", "yes")

        plan = plan_reply(next_turn(state), rt, "Dabar jau veikia")

        assert plan.rule == CONFLICT_RULE
        assert plan.say.text == (
            "Norėčiau patikslinti: pirmiau supratau, kad internetas vis dar neveikia, "
            "o dabar — kad internetas veikia. Kaip yra iš tiesų?"
        )
        assert state.diagnosis.contradiction.asked

    def test_a_value_without_words_is_not_asked(self, make_state, make_runtime):
        state, rt = _identified(make_state), make_runtime()
        _doubt(state, rt, "restored", "no", "paid")

        plan = plan_reply(next_turn(state), rt, "Mokėjau")

        assert plan is None or plan.rule != CONFLICT_RULE
        assert state.diagnosis.contradiction is None
        assert state.diagnosis.evidence["restored"]["value"] == "no"

    def test_a_flagged_ledger_entry_keeps_the_newest_reading_when_written_off(
        self, make_state, make_runtime
    ):
        state, rt = _identified(make_state), make_runtime()
        state.diagnosis.evidence["restored"] = {
            "value": "no",
            "pending": "paid",
            "conflict": True,
            "source": "client",
            "turn": 1,
        }
        hypothesis.doubt(state, rt, "conflict", "restored", "no", "paid")

        plan_reply(next_turn(state), rt, "Mokėjau")

        entry = state.diagnosis.evidence["restored"]
        assert entry["value"] == "paid" and not entry["conflict"] and "pending" not in entry


class TestAnalystGate:
    def test_a_value_the_fact_cannot_take_is_dropped(self, make_state, make_runtime):
        state, rt = _identified(make_state), make_runtime()
        state.diagnosis.evidence["restored"] = {"value": "no", "source": "client", "turn": 1}

        apply(state, rt, [_signal(fact_key="restored", value="paid", quote="Mokėjau.")])

        assert state.diagnosis.contradiction is None

    def test_the_same_value_is_no_contradiction(self, make_state, make_runtime):
        state, rt = _identified(make_state), make_runtime()
        state.diagnosis.evidence["lights"] = {"value": "off", "source": "client", "turn": 1}

        apply(state, rt, [_signal(fact_key="lights", value="off")])

        assert state.diagnosis.contradiction is None

    def test_a_settled_fact_is_not_raised_again(self, make_state, make_runtime):
        state, rt = _identified(make_state), make_runtime()
        state.diagnosis.evidence["lights"] = {"value": "on", "source": "client", "turn": 1}
        state.diagnosis.conflicts_settled = {"lights": ["off", "on"]}

        apply(state, rt, [_signal(fact_key="lights", value="off")])

        assert state.diagnosis.contradiction is None

    def test_a_new_value_after_a_settled_one_is_a_new_contradiction(self, make_state, make_runtime):
        state, rt = _identified(make_state), make_runtime()
        state.diagnosis.evidence["lights"] = {"value": "on", "source": "client", "turn": 1}
        state.diagnosis.conflicts_settled = {"lights": ["off", "on"]}

        apply(state, rt, [_signal(fact_key="lights", value="blinking")])

        c = state.diagnosis.contradiction
        assert c is not None and (c.before_value, c.now_value) == ("on", "blinking")

    def test_an_address_correction_forgets_what_was_settled(self, make_state, make_runtime):
        from agent.decide.rules.identification import reopen_identification

        state, rt = _identified(make_state), make_runtime()
        state.diagnosis.conflicts_settled = {"lights": ["off", "on"]}

        reopen_identification(state, rt, "Ne, aš iš kito adreso")

        assert state.diagnosis.conflicts_settled == {}

    def test_a_real_contradiction_still_puts_the_fact_in_doubt(self, make_state, make_runtime):
        state, rt = _identified(make_state), make_runtime()
        state.diagnosis.evidence["lights"] = {"value": "on", "source": "client", "turn": 1}

        apply(state, rt, [_signal(fact_key="lights", value="off")])

        c = state.diagnosis.contradiction
        assert c is not None and (c.before_value, c.now_value) == ("on", "off")


class TestPrecedence:
    """The contradiction never takes the turn of an answer the engine is waiting for."""

    def test_registruokit_after_the_offer_starts_the_registration(self, make_state, make_runtime):
        state, rt = _told_debt(make_state), make_runtime()
        plan_reply(next_turn(state), rt, "Aš mokėjau")
        plan_reply(next_turn(state), rt, "Liepą, 40 eurų, pavedimu")
        assert state.closing.debt_offer == "asked"
        _doubt(state, rt, "restored", "no", "yes")

        plan = plan_reply(next_turn(state), rt, "Registruokit.")

        assert plan.rule != CONFLICT_RULE
        assert state.ticket.request_type == "billing_request"
        assert state.diagnosis.contradiction is None

    def test_payment_details_are_read_while_a_contradiction_is_open(self, make_state, make_runtime):
        state, rt = _told_debt(make_state), make_runtime()
        plan_reply(next_turn(state), rt, "Aš mokėjau")
        assert state.closing.debt_offer == "facts"
        _doubt(state, rt, "restored", "no", "yes")

        plan = plan_reply(next_turn(state), rt, "Mokėjau 50 eurų liepą per banką")

        assert plan.rule != CONFLICT_RULE
        assert state.closing.debt_claim.get("amount") == "50 €"
        assert state.diagnosis.contradiction is None

    @pytest.mark.parametrize("owner", ["safety", "ident", "inform", "ticket"])
    def test_any_other_open_engine_question_wins(self, owner, make_state, make_runtime):
        from agent.decide.question import register

        state, rt = _identified(make_state), make_runtime()
        register(state, rt, owner, "some_question")
        _doubt(state, rt, "restored", "no", "yes")

        plan = plan_reply(next_turn(state), rt, "Taip")

        assert plan is None or plan.rule != CONFLICT_RULE
        assert state.diagnosis.contradiction is None

    def test_an_answered_name_check_does_not_hold_back_a_card_contradiction(
        self, make_state, make_runtime
    ):
        from agent.decide.rules.head import name_confirm_answer
        from agent.decide.rules.reply import _name_confirm_plan

        state, rt = _identified(make_state), make_runtime()
        state.identity.name_confirm_open = True
        _name_confirm_plan(state, rt)
        assert state.dialog.active_question.key == "name_confirm"
        name_confirm_answer(next_turn(state), rt, "Taip")
        _doubt(state, rt, "lights", "on", "off")

        plan = plan_reply(next_turn(state), rt, "Nedega")

        assert plan.rule == CONFLICT_RULE

    def test_an_answered_holder_check_does_not_hold_back_a_card_contradiction(
        self, make_state, make_runtime
    ):
        from agent.decide.question import register
        from agent.decide.rules.intake import apply_readings

        state, rt = _identified(make_state), make_runtime()
        state.identity.holder_clarify_open = state.identity.holder_clarify_asked = True
        register(state, rt, "ident", "holder_clarify")
        state.turn.caller_relation_reading = "family"
        apply_readings(state, rt)
        _doubt(state, rt, "lights", "on", "off")

        plan = plan_reply(next_turn(state), rt, "Nedega")

        assert plan.rule == CONFLICT_RULE


class TestAnswers:
    """Every answer to the asked question settles it, and the next turn does not ask again."""

    def _asked(self, make_state, make_runtime):
        state, rt = _identified(make_state), make_runtime()
        _doubt(state, rt, "lights", "on", "off")
        assert plan_reply(next_turn(state), rt, "Nedega").rule == CONFLICT_RULE
        return state, rt

    def _answer(self, state, rt, text, facts=None):
        from agent.perceive.evidence import ingest_client_evidence

        state.turn.perception = {
            "utterance": text,
            "facts": {k: {"value": v} for k, v in (facts or {}).items()},
        }
        ingest_client_evidence(state, rt, text)

    @pytest.mark.parametrize(
        ("text", "facts", "settled"),
        [
            ("Nedega", {"lights": "off"}, "off"),
            ("Dega", {"lights": "on"}, "on"),
            ("Mirksi", {"lights": "blinking"}, "blinking"),
            ("Nedega", None, "off"),
            ("Nežinau", None, None),
            ("Nenoriu atsakinėti", None, None),
            ("Viso gero", None, None),
        ],
    )
    def test_the_answer_settles_the_fact_and_ends_the_question(
        self, text, facts, settled, make_state, make_runtime
    ):
        state, rt = self._asked(make_state, make_runtime)
        state.diagnosis.evidence["lights"].update(conflict=True, pending="off")

        self._answer(state, rt, text, facts)

        assert state.diagnosis.contradiction is None
        assert (state.diagnosis.evidence.get("lights") or {}).get("value") == settled
        assert {"on", "off", settled} - {None} <= set(state.diagnosis.conflicts_settled["lights"])
        plan = plan_reply(next_turn(state), rt, text)
        assert plan is None or plan.rule != CONFLICT_RULE

    def test_a_question_back_keeps_ours_for_the_next_answer(self, make_state, make_runtime):
        state, rt = self._asked(make_state, make_runtime)
        self._answer(state, rt, "O kam jums to reikia?")
        assert state.diagnosis.contradiction.asked and state.diagnosis.evidence["lights"]
        self._answer(state, rt, "Nedega")
        assert state.diagnosis.contradiction is None
        assert state.diagnosis.evidence["lights"]["value"] == "off"

    def test_a_hang_up_while_it_is_out_still_leaves_the_call_record(self, db_connection, tmp_path):
        from adapters.tracing.jsonl_tracer import JsonlFileTracer
        from agent.call_record.finalizer import finalize

        from tests.calls import make_agent

        agent = make_agent(
            "+37000000000", tracer=JsonlFileTracer("conflict-hangup", trace_dir=tmp_path)
        )
        state, rt = agent.state, agent.runtime
        state.intake.problem_type = "internet_down"
        _doubt(state, rt, "lights", "on", "off")
        hypothesis.ask(state, rt, "conflict")

        finalize(state, rt, transport_end="client_closed")

        with db_connection.cursor() as cur:
            cur.execute(
                "SELECT outcome FROM conversations WHERE session_id = ?", ("conflict-hangup",)
            )
            rows = [dict(r) for r in cur.fetchall()]
        assert [r["outcome"] for r in rows] == ["abandoned"]
