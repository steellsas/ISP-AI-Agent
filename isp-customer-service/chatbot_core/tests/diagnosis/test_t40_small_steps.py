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


# --- K10 (#149): „O kitame įrenginyje internetas veikia?" right after the device -----------------

K10 = "O kitame įrenginyje internetas veikia?"
PHONE_ONE = "Vadinasi, routeris veikia, bėda telefone."
PHONE_SAID = "Supratau — internetas neveikia telefone."
NOWHERE = "Vadinasi, bėda greičiausiai routeryje."
AGAIN = "Pažiūrėkite, prašau, kompiuteryje ar kitame telefone — ar ten internetas veikia?"


def _at_k10(call):
    c = _walk(call(ALDONA), [*ALDONA_START, "Telefone"])
    assert c.replies[-1] == f"{PHONE_SAID} {K10}", c.replies[-1]
    assert c.state.case.awaiting == "fail_scope"
    return c


@pytest.mark.parametrize("said", ["Kompiuteryje veikia.", "Veikia.", "Taip.", "Veikia, bet lėtai."])
def test_k10_works_elsewhere_goes_to_the_phone(call, said):
    c = _at_k10(call)
    reply = c.say(said)
    assert c.state.case.facts.get("fail_scope") == "one"
    assert reply.startswith(PHONE_ONE), reply


@pytest.mark.parametrize(
    "said",
    [
        "Neveikia.",
        "Kompiuteryje irgi neveikia.",
        "Niekur neveikia.",
        "Telefone neveikia, kompiuteryje irgi.",
    ],
)
def test_k10_nowhere_goes_to_the_router(call, said):
    c = _at_k10(call)
    reply = c.say(said)
    assert c.state.case.facts.get("fail_scope") == "all"
    assert reply.startswith(NOWHERE), reply
    assert c.state.case.awaiting == "rebooted"


@pytest.mark.parametrize("said", ["Neturiu kito.", "Nežinau.", "Nežinau, gal veikia."])
def test_k10_no_other_or_cannot_tell_says_nothing_about_the_router(call, said):
    c = _at_k10(call)
    reply = c.say(said)
    assert c.state.case.facts.get("fail_scope") in ("single", "unsure")
    assert reply.startswith(PHONE_SAID), reply
    assert "router" not in reply


def test_k10_works_on_someone_elses_phone_beats_no_computer(call):
    c = _at_k10(call)
    c.say("Neturiu kompiuterio, bet vyro telefone veikia.")
    assert c.state.case.facts.get("fail_scope") == "one"


def test_k10_not_looked_yet_is_offered_once_then_goes_on(call):
    c = _at_k10(call)
    assert c.say("Nebandžiau.") == AGAIN
    assert "fail_scope" not in c.state.case.facts
    reply = c.say("Negaliu.")
    assert c.state.case.facts.get("fail_scope") == "unsure"
    assert K10 not in reply and AGAIN not in reply


@pytest.mark.parametrize("after", ["Taip.", "Kompiuteryje veikia."])
def test_k10_a_yes_to_the_look_offer_is_the_result(call, after):
    """„Pažiūrėkite… — ar ten internetas veikia?" — „Taip" says it works there."""
    c = _at_k10(call)
    c.say("Nebandžiau.")
    reply = c.say(after)
    assert c.state.case.facts.get("fail_scope") == "one"
    assert reply.startswith(PHONE_ONE), reply


def test_k10_going_to_look_waits_for_the_result(call):
    """„Taip, pažiūrėsiu" is not the result: the agent waits, then hears it."""
    c = _at_k10(call)
    c.say("Nebandžiau.")
    assert c.say("Taip, pažiūrėsiu.") == "Gerai, palauksiu."
    assert "fail_scope" not in c.state.case.facts
    reply = c.say("Kompiuteryje veikia.")
    assert c.state.case.facts.get("fail_scope") == "one"
    assert reply.startswith(PHONE_ONE), reply


def test_k10_going_to_look_right_away_waits_too(call):
    c = _at_k10(call)
    assert c.say("Palaukite, pažiūrėsiu.") == "Gerai, palauksiu."
    c.say("Neveikia ir ten.")
    assert c.state.case.facts.get("fail_scope") == "all"


@pytest.mark.parametrize("said", ["Ne.", "O kaip patikrinti?", "Samsung."])
def test_k10_no_answer_keeps_the_question(call, said):
    c = _at_k10(call)
    c.say(said)
    assert "fail_scope" not in c.state.case.facts
    assert c.state.case.awaiting == "fail_scope"


def test_k10_after_a_farewell_taken_back_is_asked_again(call):
    c = _at_k10(call)
    c.say("Ačiū, viso gero.")
    c.say("Ne, dar nebaigėme.")
    assert c.state.case.awaiting == "fail_scope"
    assert not c.state.closing.case_closed


def test_k10_an_unsure_scope_asks_other_devices_again_in_isolate():
    from agent.decide.rules import case_rule

    class _S:
        class case:
            fault = "healthy_to_router"
            said = ["fail_scope"]
            facts = {"fail_scope": "unsure"}

    assert not case_rule._client_said(_S, "fail_scope")
    _S.case.facts = {"fail_scope": "single"}
    assert case_rule._client_said(_S, "fail_scope")


@pytest.mark.parametrize(
    ("said", "label"),
    [
        ("Kompiuteryje veikia.", "one"),
        ("Taip", "one"),
        ("Neveikia", "all"),
        ("Kompiuteryje irgi neveikia", "all"),
        ("Ne", None),
        ("Neturiu kito", "single"),
        ("Neturiu kompiuterio, bet vyro telefone veikia", "one"),
        ("Nebandžiau", "untried"),
        ("Nežinau", "unsure"),
        ("O kaip patikrinti?", None),
        ("Samsung", None),
    ],
)
def test_the_k10_reader(said, label):
    from agent.perceive.detectors import detect_others

    assert detect_others(said) == label


def test_a_bare_yes_heard_in_passing_is_not_the_scope(call):
    """„Taip" answers K10 only when K10 was asked: heard out of turn, only words count."""
    c = _walk(call(ALDONA), ALDONA_START)
    assert "fail_scope" not in c.state.case.facts


@pytest.mark.parametrize(
    ("said", "label"),
    [
        ("Telefone neveikia", None),
        ("Aa, čia telefone neveikia", None),
        ("Telefone neveikia, kompiuteryje irgi.", "all"),
        ("Ir kompiuteryje neveikia, visur neveikia", "all"),
        ("Ne, neveikia", "all"),
    ],
)
def test_the_k10_reader_does_not_take_the_failing_device_again_for_all(said, label):
    from agent.perceive.detectors import detect_others

    assert detect_others(said) == label


def test_k10_unsure_is_replaced_by_a_later_word(call):
    c = _at_k10(call)
    c.say("Nežinau.")
    assert c.state.case.facts.get("fail_scope") == "unsure"
    c.say("Aa, kompiuteryje irgi neveikia, visur neveikia.")
    assert c.state.case.facts.get("fail_scope") == "all"


def test_a_fact_any_condition_holds_once_the_fact_is_known():
    from agent.contract.schema import Condition

    known = Condition.parse("fail_scope=any")
    assert known.holds({}) is None
    assert known.holds({"fail_scope": "unsure"}) is True


def test_works_at_a_check_is_not_heard_as_the_other_devices_working(diagnosing):
    """„Taip, veikia" after a reboot answers the check; it must not close `router_hung` as
    „only one device" (`fail_scope=one` rules the card out)."""
    c = diagnosing("router_hung")
    for said in ["Gerai", "Taip, galiu prieiti", "Perkroviau", "Taip, veikia"]:
        c.say(said)
    assert c.rule == "case.resolved"
    assert "fail_scope" not in c.state.case.facts


# --- K12: one action and at most one question per turn ------------------------------------

_LADDERS = ("wifi", "cable", "device")
_CLIENT_LEVELS = ("phone", "android", "iphone", "device", "computer", "windows", "mac")
# „Palaukite", „pasakykite" and „neskubėkite" ask for no action of their own.
_NOT_AN_ACTION = {"palaukite", "pasakykite", "neskubėkite"}


def _guiding_phrases() -> dict[str, str]:
    """Every sentence the agent leads a caller's own device with: the ladders' step words,
    „kur spausti?" words and the „again" wordings, at every level of the catalogue."""
    from agent.contract import equipment, ladders
    from agent.contract.locale import maybe_phrase, phrase_or

    modules = {step.module for name in _LADDERS for step in ladders.get()[name].steps} - {"verify"}
    out: dict[str, str] = {}
    for level in _CLIENT_LEVELS:
        spec = equipment.get()[level]
        for action, key in spec.actions.items():
            if action.removeprefix("how.") in modules:
                out[key] = maybe_phrase(key)
        for module in modules:
            again = phrase_or(f"equipment.{level}.again.{module}", None)
            if again:
                out[f"equipment.{level}.again.{module}"] = again
    # The router's restart, in two turns (S5).
    for key in ("unplug.power", "unplug.power.no_flap", "reboot.power"):
        out[f"equipment.router.{key}"] = phrase_or(f"equipment.router.{key}", None)
    for module in modules:
        again = phrase_or(f"modules.{module}.again", None)
        if again:
            out[f"modules.{module}.again"] = again
    return out


def test_no_guiding_instruction_has_two_actions():
    import re

    found = _guiding_phrases()
    assert len(found) > 40
    for key, text in found.items():
        sentences = [s for s in re.split(r"(?<=[.?!])\s+", text.strip()) if s]
        assert len(sentences) <= 2, (key, text)
        assert text.count("?") <= 1, (key, text)
        actions = [w for w in re.findall(r"\w+kite\b", text.lower()) if w not in _NOT_AN_ACTION]
        assert len(actions) <= 1, (key, actions, text)


def test_a_step_ending_in_its_own_question_gets_no_say_when_done(diagnosing):
    c = diagnosing("healthy_to_router")
    for said in ["Gerai", "Telefone", "Kompiuteryje veikia", "Samsung", "Matau", "Pilkas"]:
        c.say(said)
    assert c.rule == "case.wifi_enable"
    assert c.replies[-1].endswith("Paspauskite jį. Ar nusidažė?")


ANDROID_AT_OPEN = ["Gerai", "Kompiuteryje veikia, telefone ne", "Samsung"]


def test_not_seeing_it_is_not_done(diagnosing):
    c = diagnosing("healthy_to_router")
    for said in ANDROID_AT_OPEN:
        c.say(said)
    assert c.rule == "case.wifi_open"
    c.say("Ne, nematau")
    assert "wifi_open" not in c.state.case.worked
    assert c.state.case.awaiting != "wifi_on"


def test_a_shared_done_word_does_not_walk_ahead(diagnosing):
    """„Neprisijungęs prie nieko" answers the network question; „prisijung" is a later step's
    done-word and must not carry the call to the end of the ladder."""
    c = diagnosing("healthy_to_router")
    for said in [*ANDROID_AT_OPEN, "Matau", "Įjungtas", "Atsidarė"]:
        c.say(said)
    assert c.rule == "case.wifi_network"
    c.say("Neprisijungęs prie nieko")
    assert c.state.case.facts["wifi_network"] == "other"
    assert c.rule == "case.wifi_join_own"


@pytest.mark.parametrize(
    ("said", "label"),
    [
        ("Samsung", "android"),
        ("Ajfonas", "iphone"),
        ("Ne iPhone", None),
        ("Telefone", None),
        ("Taip", None),
        ("Nežinau", "unsure"),
        ("Negaliu dabar, esu darbe", "no"),
    ],
)
def test_the_phone_system_reader(said, label):
    from agent.perceive.detectors import detect_phone_os

    assert detect_phone_os(said) == label


def test_aldona_mixed_turn_names_the_system_too(diagnosing):
    c = diagnosing("healthy_to_router")
    for said in ["Gerai", "Telefone", "Kompiuteryje veikia, telefonas Samsung"]:
        c.say(said)
    assert c.state.case.facts.get("device_os") == "android"
    assert c.rule == "case.wifi_open"


@pytest.mark.parametrize(
    ("said", "label"),
    [
        ("Windows dešimt", "windows"),
        ("Makbukas", "mac"),
        ("Apple", "mac"),
        ("Ne Windows", None),
        ("Kompiuteris", None),
        ("Nežinau", "unsure"),
    ],
)
def test_the_computer_system_reader(said, label):
    from agent.perceive.detectors import detect_computer_os

    assert detect_computer_os(said) == label


# --- S5: the router's restart in two turns ------------------------------------------------


def test_the_restart_is_two_turns(diagnosing):
    c = diagnosing("router_hung")
    for said in ["Gerai", "Taip, galiu prieiti"]:
        c.say(said)
    assert c.rule == "case.unplug"
    c.say("Ištraukiau")
    assert c.rule == "case.reboot"
    c.say("Įkišau")
    assert c.rule == "case.verify"


def test_unplugged_before_being_asked_goes_to_the_second_half(diagnosing):
    """„Išjungiau iš elektros" while we still ask whether they can reach it: the lead is out,
    so the next turn is „Palaukite… ir įkiškite" — not „Ištraukite" again, not the check."""
    c = diagnosing("router_hung")
    c.say("Gerai")
    assert c.rule == "case.reach"
    c.say("Jau prie routerio, išjungiau iš elektros")
    assert c.rule == "case.reboot"


# --- Aldona's call, end to end ---------------------------------------------------------------

ALDONA_PATH = [
    (
        "Aldona",
        "case.ask",
        "Malonu, Aldona! Patikrinau liniją — internetas iki jūsų routerio ateina. Panašu, kad "
        "bėda namuose. Kuriame įrenginyje neveikia — telefone, planšetėje ar kompiuteryje?",
    ),
    (
        "Telefone",
        "case.ask",
        "Supratau — internetas neveikia telefone. O kitame įrenginyje internetas veikia?",
    ),
    (
        "Kompiuteryje veikia",
        "case.phone_os",
        "Vadinasi, routeris veikia, bėda telefone. Koks jūsų telefonas — Samsung ar kitas "
        "Android, ar iPhone?",
    ),
    (
        "Samsung",
        "case.wifi_open",
        "Gerai, telefonas su Android. Nubraukite pirštu nuo ekrano viršaus žemyn. "
        "Ar matote mygtukus?",
    ),
    ("Matau", "case.wifi_state", "Ar Wi-Fi mygtukas su bangelėmis spalvotas, ar pilkas?"),
    ("Pilkas", "case.wifi_enable", "Aišku, Wi-Fi išjungtas. Paspauskite jį. Ar nusidažė?"),
    ("Paspaudžiau, nusidažė", "case.verify", None),
    ("Taip, veikia", "case.resolved", None),
]


def test_aldonas_call_goes_one_step_a_turn(call, monkeypatch):
    """The target dialogue of T40: the finding first, K10, the system, then one action and one
    question a turn until the check."""
    monkeypatch.setenv("SCRIPTED_STEP_WORDS", "1")
    c = _walk(call(ALDONA), ALDONA_START[:2])
    for said, rule, reply in ALDONA_PATH:
        got = c.say(said)
        assert c.rule == rule, (said, c.rule, got)
        if reply is not None:
            assert got == reply, (said, got)


PHONE_WIFI_OFF = ["Gerai", "Telefone", "Kompiuteryje veikia", "Samsung", "Matau", "Pilkas"]


@pytest.mark.parametrize("said", ["Paspaudžiau", "Paspaudžiau, nusidažė"])
def test_pressing_the_switch_goes_to_the_check(diagnosing, said):
    """„Paspauskite jį. Ar nusidažė?" — „Paspaudžiau" did the step: the check comes next, not
    the way to open the panel again."""
    c = _walk(diagnosing("healthy_to_router"), PHONE_WIFI_OFF)
    assert c.rule == "case.wifi_enable"
    c.say(said)
    assert c.rule == "case.verify"


def test_a_how_wording_that_asks_gets_no_how_to_tell():
    from agent.decide.rules.case_rule import _with_how_to_tell

    assert _with_how_to_tell("Ar matote mygtukus?") == "Ar matote mygtukus?"
    assert _with_how_to_tell("Atidarykite nustatymus.").endswith("Pasakykite, ką matote.")


def test_the_system_question_gives_up_after_two_asks(diagnosing):
    """No system in two answers („Telefone", „Taip, galiu"): the general words, the call goes on."""
    c = _walk(diagnosing("healthy_to_router"), ["Gerai", "Telefone", "Kompiuteryje veikia"])
    assert c.rule == "case.phone_os"
    c.say("Telefone")
    assert c.rule == "case.phone_os"
    c.say("Taip, galiu")
    assert c.state.case.facts.get("device_os") == "generic"
    assert c.rule == "case.wifi_open"


def test_checked_it_is_not_a_system(diagnosing):
    """„Patikrinau, WiFi įjungtas" to the system question: the switch is noted, no system is
    made up from „done", and the question stands."""
    c = _walk(diagnosing("healthy_to_router"), ["Gerai", "Telefone", "Kompiuteryje veikia"])
    c.say("Patikrinau, WiFi įjungtas")
    assert c.state.case.facts.get("wifi_on") == "yes"
    assert "device_os" not in c.state.case.facts
    assert c.rule == "case.phone_os"


def test_the_next_answer_at_a_question_step_finishes_it(diagnosing):
    """„Išjungtas" to „Ar matote „Wi-Fi“?": they are looking at it — the switch step is next."""
    c = _walk(
        diagnosing("healthy_to_router"),
        ["Gerai", "Telefone", "Kompiuteryje veikia", "Nežinau"],
    )
    assert c.rule == "case.wifi_open"
    c.say("Išjungtas")
    assert c.state.case.facts.get("wifi_on") == "no"
    assert c.rule == "case.wifi_enable"


def test_the_open_step_is_passed_over_once_the_switch_is_known(diagnosing):
    c = _walk(diagnosing("healthy_to_router"), ["Gerai", "Telefone", "Kompiuteryje veikia"])
    c.say("Samsung, Wi-Fi įjungtas")
    assert c.state.case.facts.get("wifi_on") == "yes"
    assert c.rule != "case.wifi_open"


def test_no_account_code_while_the_case_asks_an_identified_caller(call):
    """„Gal turite abonento kodą?" is an identification tactic: an identified caller who does
    not answer a Case question is asked it again or the card assumes — never the code."""
    from agent.decide.rules.dialog import stuck_backstop

    c = _at_k10(call)
    c.state.dialog.stuck_count = 3
    assert stuck_backstop(c.state) is None
    c.state.ticket.stage = "phone"
    assert stuck_backstop(c.state) is not None


@pytest.mark.parametrize(("said", "value"), [("OnePlus", None), ("Wi-Fi on", "yes")])
def test_on_is_a_whole_word_for_the_switch(said, value):
    """„OnePlus" names a phone; it does not say the Wi-Fi is on."""
    from agent.perceive.detectors import detect_switched

    assert detect_switched(said) == value


# --- review fixes ---------------------------------------------------------------------------


def test_works_said_at_a_step_closes_the_check(diagnosing):
    """„Taip, dabar veikia" to „Ar matote tinklų sąrašą?": the check's answer, not a nod that
    walks on to the network question."""
    c = _walk(diagnosing("healthy_to_router"), [*ANDROID_AT_OPEN, "Matau", "Įjungtas"])
    assert c.rule == "case.wifi_list"
    c.say("Taip, dabar veikia")
    assert c.state.case.facts.get("restored") == "yes"
    assert c.rule != "case.wifi_network"
    assert c.state.case.cause


def test_not_seeing_it_yet_is_not_the_result(diagnosing):
    c = _walk(diagnosing("healthy_to_router"), ANDROID_AT_OPEN)
    assert c.rule == "case.wifi_open"
    c.say("Dar nematau")
    assert "wifi_open" not in c.state.case.worked
    assert c.rule == "case.wifi_open"


@pytest.mark.parametrize("said", ["Dar nematau", "Dar ne", "Vis dar ne"])
def test_a_not_yet_names_no_result(said):
    from agent.perceive.detectors import names_the_result

    assert not names_the_result(said)


@pytest.mark.parametrize("said", ["Vis tiek neveikia", "Dabar veikia", "Nepadėjo"])
def test_the_result_in_so_many_words(said):
    from agent.perceive.detectors import names_the_result

    assert names_the_result(said)


def test_k10_an_answer_with_a_wait_word_is_the_answer(call):
    c = _at_k10(call)
    reply = c.say("Palaukite… taip, kompiuteryje veikia.")
    assert c.state.case.facts.get("fail_scope") == "one"
    assert reply.startswith(PHONE_ONE), reply


@pytest.mark.parametrize(
    ("said", "label"),
    [
        ("Palaukite, kompiuteryje veikia", "one"),
        ("Tuoj… ne, ir ten neveikia", "all"),
        ("Taip, pažiūrėsiu", None),
        ("Pažiūrėsiu, dar nežinau", None),
    ],
)
def test_the_k10_reader_with_a_wait_word(said, label):
    from agent.perceive.detectors import detect_others

    assert detect_others(said) == label


@pytest.mark.parametrize("said", ["A. A.", "Mhm"])
def test_k10_a_noise_is_not_waited_on(call, said):
    c = _at_k10(call)
    assert c.say(said) != "Gerai, palauksiu."
    assert c.state.case.awaiting == "fail_scope"


def test_cannot_now_at_the_system_question_is_not_assumed_away(diagnosing):
    c = _walk(diagnosing("healthy_to_router"), ["Gerai", "Telefone", "Kompiuteryje veikia"])
    assert c.rule == "case.phone_os"
    c.say("Telefone")
    c.say("Negaliu dabar, nesu namie")
    assert c.state.case.facts.get("reachable") == "no"
    assert "device_os" not in c.state.case.facts
    assert c.rule != "case.wifi_open"


@pytest.mark.parametrize(
    ("said", "device", "label"),
    [
        ("Neturiu informacijos", "computer", None),
        ("Nemaciau tokio lango", "computer", None),
        ("Maciau", "computer", None),
        ("Macbook", "computer", "mac"),
        ("Ne iPhone", "phone", None),
        ("Aš ne iš Apple", "phone", None),
        ("Ajfonas", "phone", "iphone"),
        ("HP nešiojamas", "computer", "windows"),
    ],
)
def test_the_system_is_named_by_whole_words(said, device, label):
    from agent.perceive.detectors import detect_device_os

    assert detect_device_os(said, device) == label


def test_a_denied_system_in_passing_is_not_recorded(diagnosing):
    c = _walk(diagnosing("healthy_to_router"), ["Gerai", "Telefone"])
    c.say("Ne iPhone, bet kompiuteryje veikia")
    assert "device_os" not in c.state.case.facts


def test_walking_ahead_does_not_answer_unheard_questions_with_a_bare_yes(diagnosing):
    c = _walk(diagnosing("healthy_to_router"), ANDROID_AT_OPEN)
    assert c.rule == "case.wifi_open"
    c.say("Taip, jau prisijungiau")
    assert c.state.case.facts.get("wifi_network") != "own"


COMPUTER_AGAIN = "Pažiūrėkite, prašau, telefone ar kitame kompiuteryje — ar ten internetas veikia?"


def test_k10_offer_never_names_the_failing_device(call):
    c = _walk(call(ALDONA), [*ALDONA_START, "Kompiuteryje"])
    assert c.state.case.awaiting == "fail_scope", c.replies[-1]
    assert c.say("Nebandžiau.") == COMPUTER_AGAIN


def _rebranch_to(c, **facts):
    from types import SimpleNamespace

    from agent.decide.rules.case_rule import _branch_changed

    state = c.state
    state.case.facts.update(facts)
    assert _branch_changed(state, SimpleNamespace(tracer=c.tracer), dict(state.case.facts))
    return state


def test_the_system_is_forgotten_when_the_failing_device_changes(diagnosing):
    """The phone's „Samsung" says nothing about the computer: the new branch asks its own."""
    c = _walk(diagnosing("healthy_to_router"), [*ANDROID_AT_OPEN])
    assert c.state.case.facts.get("device_os") == "android"
    state = _rebranch_to(c, fail_device="computer", connection_type="wifi")
    assert "device_os" not in state.case.facts
    assert "device_os" not in state.case.asks
    assert "device_os" not in state.case.said


def test_the_system_stays_when_the_branch_changes_on_the_same_device(diagnosing):
    c = _walk(diagnosing("healthy_to_router"), [*ANDROID_AT_OPEN])
    state = _rebranch_to(c, fail_scope="all")
    assert state.case.facts.get("device_os") == "android"


def test_after_a_dropped_card_the_finding_keeps_its_held_back_words():
    from agent.contract import cards as catalog
    from agent.decide.rules.case_rule import _told_words

    words = _told_words(catalog.card("no_mac_observed"), "Tai nepadėjo.", "")
    assert words.startswith("Tai nepadėjo. Ryšys iki jūsų buto ateina"), words
    assert "suged" not in words


def test_the_network_list_is_passed_over_once_the_network_is_known(diagnosing):
    c = _walk(diagnosing("healthy_to_router"), [*ANDROID_AT_OPEN, "Matau"])
    assert c.rule == "case.wifi_state"
    c.say("Įjungtas, prisijungęs prie savo tinklo")
    assert c.state.case.facts.get("wifi_network") == "own"
    assert c.rule not in ("case.wifi_list", "case.wifi_network")


@pytest.mark.parametrize(
    ("module", "known"), [("nic_open", "nic_enabled"), ("wifi_list", "wifi_network")]
)
def test_a_way_to_a_question_is_not_walked_once_its_answer_is_known(module, known):
    from agent.contract import cards as catalog
    from agent.decide.rules.case_rule import _already_done

    steps = [s for b in catalog.card("healthy_to_router").solution for s in b.steps]
    step = next(s for s in steps if s.module == module)
    assert _already_done(step, {known: "yes"})
