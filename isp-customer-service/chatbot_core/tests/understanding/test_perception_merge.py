"""The asked step's answer made from a reading's status and facts, and the facts a caller can
state."""

from types import SimpleNamespace
from unittest.mock import patch

from agent.graph_v2.state import GraphState, TurnScratch
from agent.perceive import shared

from tests.engine_fakes import as_call

FUNCTION = "Suvokimo sujungimas"


class TestStepFromStatus:
    def test_answered_without_the_fact_is_not_an_answer(self):
        # „Aha, supratau" — answered, but nothing the step waits for: asked again (phantom).
        step = shared.step_from_status(
            "answered", {}, {}, {"yes": "a", "no": "b"}, {"yes": "x=yes", "no": "x=no"}
        )
        # No value comes from it; but it is not „still doing" — the engine's own readers
        # („ištraukiau ir įkišau atgal" = done) still read the sentence (eval S6).
        assert step["label"] == "unclear" and step["is_answer"] is True

    def test_unquoted_fact_is_a_guess(self):
        step = shared.step_from_status(
            "answered", {"x": "yes"}, {}, {"yes": "a", "no": "b"}, {"yes": "x=yes", "no": "x=no"}
        )
        assert step["label"] == "yes" and step["confidence"] < 1.0

    def test_instruction_status(self):
        opts = {"done": "padarė", "waiting": "dar daro"}
        assert shared.step_from_status("answered", {}, {}, opts, None)["label"] == "done"
        doing = shared.step_from_status("doing", {}, {}, opts, None)
        assert doing["label"] == "waiting" and doing["is_answer"] is False


class TestFactCatalog:
    """2026-11-06: every fact a caller can state, built from the knowledge files."""

    def test_ladder_facts_are_allowed(self):
        allowed = shared.merged_allowed(None)
        assert allowed["wifi_on"] == {"yes", "no"}
        assert "restored" in allowed and "wifi_network" in allowed

    def test_telemetry_facts_are_not(self):
        from agent.contract import signals

        allowed = shared.merged_allowed(None)
        assert not set(signals.get()) & set(allowed)

    def test_every_catalog_fact_can_be_said_back(self):
        from agent.fact_catalog import client_facts, said_back

        missing = [
            f"{key}={value}"
            for key, item in client_facts().items()
            for value in item.values
            if not said_back(key, value)
        ]
        assert missing == []

    def test_hedge_words(self):
        from agent.fact_catalog import hedged

        assert hedged("Taip, lyg ir veikia")
        assert hedged("Turbūt, dega.")
        assert not hedged("Galiu, palaukit")
        assert not hedged("Wi-Fi įjungtas")


def test_does_not_know_is_not_no():
    from agent import modules

    assert modules._does_not_know("Nežinau")
    assert not modules._does_not_know("Ne")
