"""ROADMAP E6 through the layer: a yes that carries a fact, a question after „pasakykite numerį
dar kartą", a number said as a question — and a finding during the registration."""

from tests.understanding_layer.conftest import NEW, reading

FUNCTION = "E6 atvejai"

OTHER = "868321009"


def _registered(c):
    c.say("Taip")
    c.say("Bet kada")
    assert c.state.ticket.ticket_id and c.rule == "ticket.register"


def test_e6_1_a_yes_with_a_fact_takes_the_number(layer, at_contacts):
    """„Taip, ir lemputės jau dega" to the read-back: the number is taken, the fact kept."""
    c = at_contacts()
    c.say(f"Skambinkite {NEW}")
    assert c.rule == "ticket.phone_confirm"
    with reading("yes", quote="Taip", facts={"lights": ("on", "lemputės jau dega")}):
        c.say("Taip, ir lemputės jau dega")
    assert c.state.ticket.contact_phone == NEW and c.state.ticket.stage == "hours"
    seen = c.of("understanding_reading")[-1]
    assert seen["kind"] == "yes" and seen["side_facts"] == {"lights": "on"}


def test_e6_1_after_the_registration_too(layer, at_contacts):
    c = at_contacts()
    _registered(c)
    c.say(f"Skambinkite {NEW}")
    assert c.rule == "closing.ticket_phone_confirm"
    with reading("yes", quote="Taip, teisingai", facts={"lights": ("on", "jau dega")}):
        c.say("Taip, teisingai, beje maršrutizatorius jau dega")
    assert c.rule == "closing.ticket_phone_amend" and c.state.ticket.contact_phone == NEW


def test_e6_2_a_question_after_the_reask_keeps_it(layer, at_contacts):
    """„Ne" → „pasakykite dar kartą" → a question → the next number still lands."""
    c = at_contacts()
    _registered(c)
    c.say(f"Skambinkite {NEW}")
    c.say("Ne")
    assert c.rule == "closing.ticket_phone_reask"
    c.say("O kada atvažiuos technikas?")
    assert c.rule == "closing.free_reply"
    assert c.state.ticket.context is not None, "the reask was dropped"
    c.say(OTHER)
    assert c.rule == "closing.ticket_phone_confirm"
    c.say("Taip")
    assert c.rule == "closing.ticket_phone_amend" and c.state.ticket.contact_phone == OTHER


def test_e6_4_a_number_said_as_a_question_is_read_back(layer, at_contacts):
    c = at_contacts()
    _registered(c)
    c.say(f"Ar galite skambinti {OTHER}?")
    assert c.rule == "closing.ticket_phone_confirm"
    assert c.state.ticket.context.phone_pending == OTHER


def test_a_finding_during_the_registration_goes_back_to_the_fix(layer, diagnosing):
    """„Aš dabar patikrinau, Wi-Fi išjungtas" to the contact question: the side fact reopens
    the fix, the number is not asked again."""
    from tests.diagnosis.test_client_side import LADDER_FAILS, OTHERS_WORK_PHONE, walk

    c = walk(diagnosing("healthy_to_router"), [*OTHERS_WORK_PHONE, *LADDER_FAILS])
    walk(c, ["Neturiu kito", "Taip, galiu", "Perkroviau routerį", "Ne, vis tiek ne", "Gerai"])
    assert c.state.ticket.stage == "phone"
    c.say("Aš dabar patikrinau, Wi-Fi išjungtas")
    assert c.rule == "case.wifi_enable" and not c.state.ticket.stage
    walk(c, ["Įjungiau", "Taip, veikia"])
    assert c.rule == "case.resolved" and not c.state.ticket.ticket_id


def test_the_turn_that_opens_the_dialogue_is_not_read(layer, make_state, make_runtime):
    """A dead tool opens the contact dialogue mid-turn and the ticket rule plans the same turn:
    the utterance answered something else — no reader call, no handler, the number goes out."""
    from unittest.mock import patch

    from agent.decide.rules import ticket, tools
    from agent.understanding import reader as reader_mod

    state, rt = make_state("+37060020112"), make_runtime()
    state.identity.customer_id = "CUST009"
    state.turn.user_input = "Ne, aš jau eisiu"
    state.turn.tool_failure = {
        "tool": "reset_port",
        "capability": "action",
        "fallback": "ticket",
        "say_key": None,
        "error": "tool_timeout",
    }
    assert tools.plan(state, rt) is None and state.ticket.stage == "phone"
    with patch.object(reader_mod, "read", side_effect=AssertionError("read")) as spy:
        plan = ticket.plan(state, rt)
    assert not spy.called and state.ticket.stage == "phone"
    assert plan is not None and plan.rule.startswith("ticket.phone")


def test_e6_3_the_eval_reads_the_number_from_the_ticket_row():
    from agent.eval.run_eval import phone_on_ticket

    assert phone_on_ticket("868321007", "… Skambinti kitu numeriu: 868321007")
    assert phone_on_ticket("+37060012353", "Kontaktas: Tomas, tel. +370 600 12353")
    assert not phone_on_ticket("868321007", "Kontaktas: Tomas, tel. +370 600 12353")
    assert not phone_on_ticket("868321007", None)


def test_e6_3_a_contact_without_a_number_is_found_too():
    from agent.eval.run_eval import phone_on_ticket
    from agent.execute.ticket import NO_NUMBER

    assert phone_on_ticket(NO_NUMBER, f"… Kontaktas: klientas, tel. {NO_NUMBER}, bet kada.")
    assert not phone_on_ticket(NO_NUMBER, "… Kontaktas: klientas, tel. 868321007.")
    assert not phone_on_ticket("", "… tel. 868321007.")
