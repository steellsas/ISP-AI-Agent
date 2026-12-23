"""T40: the finding in the engine's words, then one action and one question per turn.

Aldona's call (`20261221-100957-433562-0002`, D5 „neveikia tik telefone"): the finding was left
to the model on a card that also said „Nothing else in this reply" and „DID NOT UNDERSTAND"
(#148, #138), the other device was never asked (#149), and one turn held four actions (#147).
"""

from __future__ import annotations

import pytest

from tests.phases import CARD_CUSTOMER, LLM_REPLY

FUNCTION = "Vedimas mažais žingsneliais"
PART_OF_AREA = ("analysis", "solution")

ALDONA = "+37060020109"
ALDONA_START = ["Laba diena, neveikia internetas", "Taip", "Aldona"]

FAULT_CARDS = [
    "healthy_to_router",
    "router_hung",
    "no_mac_observed",
    "link_down_local",
    "dhcp_silent",
    "crc_errors",
    "foreign_mac",
]


def _told(fault: str) -> str:
    from agent.contract.locale import phrase

    return phrase(f"verdict.{fault}.told")


def _walk(c, turns):
    for turn in turns:
        c.say(turn)
    return c


# --- S1: the finding is the engine's phrase ---------------------------------------------------


def test_the_name_turn_says_the_finding_and_the_question_without_the_model(call):
    c = _walk(call(ALDONA), ALDONA_START[:2])
    cards_before = len(c.llm_cards)
    reply = c.say("Aldona")
    assert reply.startswith("Malonu, Aldona! " + _told("healthy_to_router"))
    assert reply.endswith("Kuriame įrenginyje neveikia — telefone, planšetėje ar kompiuteryje?")
    assert LLM_REPLY not in reply
    assert len(c.llm_cards) == cards_before  # the model was not asked to word it
    assert "Ar teisingai supratau" not in reply


@pytest.mark.parametrize("fault", FAULT_CARDS)
def test_every_fault_opens_with_its_finding_once(diagnosing, fault):
    c = diagnosing(fault)
    first = c.say("Gerai")
    assert first.startswith(_told(fault)), first
    assert not any("FINDINGS MOMENT" in card for card in c.llm_cards)
    second = c.say("Gerai")
    assert _told(fault) not in second


def test_the_finding_is_owed_after_a_barge_in(diagnosing):
    c = diagnosing("healthy_to_router")
    c.say("Gerai")
    assert _told("healthy_to_router") in " ".join(c.state.voice.required_said)


def test_a_finding_without_engine_words_still_goes_to_the_speaker(diagnosing, monkeypatch):
    """An assumption to say out loud has no written form: the speaker words the finding."""
    from agent.decide.rules import case_rule

    monkeypatch.setattr(case_rule, "_unchecked_words", lambda state: "įrenginio nepatikslinome")
    c = diagnosing("router_hung")
    reply = c.say("Gerai")
    assert _told("router_hung") not in reply
    assert any("FINDINGS MOMENT" in card for card in c.llm_cards)


def test_every_fault_card_has_engine_words_for_its_finding():
    from agent.contract import cards as catalog
    from agent.contract.locale import maybe_phrase

    for card in catalog.cards().values():
        if card.news or card.fallback or not card.explain.get("conclusion"):
            continue
        if card.fault not in CARD_CUSTOMER:
            continue  # a card no demo line shows (no_port_data): nothing to say yet
        told = maybe_phrase(card.explain.get("told"))
        assert told, f"{card.fault}: explain.told is missing"
        assert told.startswith("Patikrinau"), card.fault
        assert told.count("?") == 0, card.fault


def test_the_dead_router_finding_does_not_say_broken_before_the_lights():
    """What the engine holds back stays off the words: „sugedęs" only after the lights."""
    assert "sugedęs" not in _told("no_mac_observed")


# --- #138: a turn that moved the call on does not „not understand" ----------------------------


def test_a_turn_that_made_progress_has_no_did_not_understand(call):
    from agent import dialogue

    c = _walk(call(ALDONA), ALDONA_START)
    state = c.state
    state.dialog.stuck_count = 1
    state.dialog.last_heard = "Telefone"
    state.turn.progress_key_at_start = ["something", "else"]
    assert dialogue.choose(state).move != dialogue.CLARIFY


def test_a_turn_without_progress_still_clarifies(call):
    from agent import dialogue
    from agent.dialog_utils import progress_key

    c = _walk(call(ALDONA), ALDONA_START)
    state = c.state
    state.dialog.stuck_count = 1
    state.dialog.last_heard = "Kažkas"
    state.turn.progress_key_at_start = progress_key(state)
    assert dialogue.choose(state).why == "not_understood"


# --- #145: a dead router is asked about any light at all ---------------------------------------

ANY_LIGHT = "Ar ant routerio dega bent viena lemputė?"


def _question(c):
    return ((c.state.turn.plan or {}).get("say") or {}).get("text") or ""


def _at_the_lights(diagnosing):
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu."]:
        c.say(text)
    assert c.state.case.awaiting == "lights", c.rules[-3:]
    return c


def test_the_dead_router_is_asked_about_any_light(diagnosing):
    c = _at_the_lights(diagnosing)
    assert ANY_LIGHT in _question(c) or ANY_LIGHT in c.replies[-1]


@pytest.mark.parametrize(
    ("said", "lights"),
    [
        ("Dega viena.", "on"),
        ("Mirksi.", "on"),  # a blinking light is lit: the box has power
        ("Žalia dega.", "on"),
        ("Nedega nė viena.", "off"),
        ("Ne, nedega.", "off"),
    ],
)
def test_the_any_light_answers(diagnosing, said, lights):
    c = _at_the_lights(diagnosing)
    c.say(said)
    assert c.state.case.facts.get("lights") == lights
    if lights == "off":
        assert c.rule == "case.check_power"


@pytest.mark.parametrize("said", ["Kuri lemputė?", "Nematau, kur ji."])
def test_the_any_light_question_is_not_answered_by(diagnosing, said):
    c = _at_the_lights(diagnosing)
    c.say(said)
    assert "lights" not in c.state.case.facts
    assert c.state.case.awaiting == "lights"


def test_any_lit_light_means_power_for_every_router_family():
    from agent.equipment import for_device

    for model in (None, "TP-Link Archer C6"):
        device = for_device("router", model)
        assert device.light_question("any") == ANY_LIGHT
        assert device.fact_from_light("any", "orange") == ("power", "yes")
        assert device.fact_from_light("any", "no") == ("power", "no")


# --- #153: after the bridge the line facts are about the computer -------------------------------


def _bridged(diagnosing, monkeypatch):
    """Giedrius's bridge (T39): the computer is plugged in and the engine binds it."""
    from tests.diagnosis.test_t39_step_cycle import _at_connect_direct, _plug_the_computer

    c = _at_connect_direct(diagnosing, monkeypatch)
    _plug_the_computer(c)
    c.say("Kišau.")
    assert "update_mac" in c.tools, (c.rules[-6:], c.tools[-6:])
    return c


def test_the_bind_leaves_the_ledger_with_the_bound_computer(diagnosing, monkeypatch):
    c = _bridged(diagnosing, monkeypatch)
    facts = c.state.case.facts
    assert facts.get("device_registered") == "match"
    assert facts.get("line_device") == "computer"


def test_the_line_facts_are_said_about_the_computer(diagnosing, monkeypatch):
    from agent.facts import summary

    c = _bridged(diagnosing, monkeypatch)
    said = summary(c.state.case.facts, ["device_seen", "traffic"])
    assert "routeris" not in said and "kompiuteris linijoje matomas" in said


def test_a_reading_without_the_bound_device_is_about_the_router_again(diagnosing, monkeypatch):
    from agent import ledger
    from agent.tools import simulate_bridge_disconnect

    c = _bridged(diagnosing, monkeypatch)
    simulate_bridge_disconnect(c.state.identity.customer_id)
    ledger.record_telemetry(c.state, None, {"observed_mac": None, "registered_mac": "aa"})
    assert "line_device" not in c.state.case.facts


def test_a_router_bound_on_the_line_is_said_as_the_router():
    from agent.facts import summary

    facts = {"device_seen": "yes", "line_device": "router"}
    assert summary(facts, ["device_seen"]) == "routeris linijoje matomas"
