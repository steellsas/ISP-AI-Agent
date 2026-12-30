"""A change of address after identification: nothing of the old address's fault reaches the new
one, through whole turns."""

import sqlite3

import pytest

FUNCTION = "Adreso keitimas"

OTHER = {
    "CUST101": "Skambinu dėl kito adreso, Tilžės gatvė 60 butas 3",
    "CUST112": "Skambinu dėl kito adreso, Vilniaus gatvė 33 butas 2",
}


def _case(c):
    return c.session._state.case


def _move_to(c, customer_id):
    c.say(OTHER[customer_id])
    assert c.rule == "identification.reopen_confirm_ask"
    c.say("Taip, dėl kito")
    assert c.identity.customer_id is None
    c.say("Taip")
    assert c.identity.customer_id == customer_id


def _line_like(source, target):
    """The target customer's line shows what the source's does (`diagnosing` resets the DB)."""
    from agent.db_path import database_path

    conn = sqlite3.connect(database_path())
    conn.row_factory = sqlite3.Row
    try:
        row = dict(conn.execute("SELECT * FROM ports WHERE customer_id = ?", (source,)).fetchone())
        for own in ("port_id", "switch_id", "port_number", "customer_id", "equipment_mac"):
            row.pop(own)
        columns = ", ".join(f"{name} = ?" for name in row)
        conn.execute(f"UPDATE ports SET {columns} WHERE customer_id = ?", (*row.values(), target))
        conn.commit()
    finally:
        conn.close()


@pytest.fixture
def lights_off(diagnosing):
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu", "Nedega nė viena"]:
        c.say(text)
    assert _case(c).fault == "no_mac_observed" and _case(c).facts["lights"] == "off"
    return c


def test_the_case_starts_over(lights_off):
    c = lights_off
    c.say(OTHER["CUST112"])
    c.say("Taip, dėl kito")
    assert _case(c) == type(_case(c))()


def test_the_new_line_gets_its_own_card_and_no_old_action(lights_off):
    c = lights_off
    _move_to(c, "CUST112")
    assert _case(c).fault == "router_hung"
    assert not _case(c).said
    for text in ["Taip, galiu", "Gerai"]:
        c.say(text)
    assert _case(c).fault == "router_hung"
    assert "simulate_router_power_on" not in c.tools


def test_old_answers_are_not_read_again_for_the_new_address(lights_off):
    c = lights_off
    _line_like("CUST001", "CUST112")
    _move_to(c, "CUST112")
    assert not c.state.diagnosis.evidence
    c.say("Taip, galiu")
    assert c.rule == "case.check_lights"
    assert _case(c).said == ["reachable"]


def test_the_speaker_is_not_given_the_old_symptoms(lights_off):
    c = lights_off
    _move_to(c, "CUST112")
    assert "lights=off" not in c.llm_cards[-1]


def test_the_new_customer_gets_their_own_bind(diagnosing):
    c = diagnosing("foreign_mac")
    _line_like("CUST105", "CUST112")
    for text in ["Gerai", "Taip, pakeičiau routerį"]:
        c.say(text)
    assert c.tools.count("update_mac") == 1
    _move_to(c, "CUST112")
    assert "changed_device" not in c.state.diagnosis.evidence
    c.say("Taip, pakeičiau routerį")
    binds = [e["ok"] for e in c.of("tool_result") if e["name"] == "update_mac"]
    assert binds == [True, True]


def test_debt_at_the_new_address_is_told(lights_off):
    c = lights_off
    _move_to(c, "CUST101")
    assert c.rule == "inform.template" and "neapmokėtos" in c.replies[-1]


def test_a_fault_at_the_new_address_is_worked_on_after_the_result(lights_off):
    """The name is known, so the result goes out with the address; the next turns are the Case's."""
    c = lights_off
    _move_to(c, "CUST112")
    assert c.rule == "case.reach" and "pakibęs" in c.replies[-1]
    assert not c.identity.result_pending
    c.say("Taip, galiu")
    assert c.rule == "case.unplug"
    assert not c.replies[-1].startswith("Patikrinau")


def test_the_story_before_the_identification_stays(call):
    c = call("unknown")
    for text in ["Neveikia internetas, nedega lemputės", "Tilžės gatvė 12 butas 5", "Taip"]:
        c.say(text)
    assert c.identity.customer_id == "CUST001"
    c.say("Tomas")
    c.say("Taip")
    _move_to(c, "CUST112")
    from agent.intake_story import about_this_address

    kept = about_this_address(c.state)
    assert "Neveikia internetas, nedega lemputės" in kept and "Tomas" not in kept
    assert c.state.intake.symptoms.get("lights")
    assert c.state.intake.problem_type == "internet_down"
    assert c.identity.caller_name == "Tomas"


def test_what_the_change_sentence_says_is_about_the_new_address(lights_off):
    from agent.intake_story import about_this_address

    c = lights_off
    _move_to(c, "CUST112")
    assert about_this_address(c.state) == [OTHER["CUST112"], "Taip, dėl kito", "Taip"]
    assert len(c.state.intake.heard_utterances) == 6  # the rules count the caller's turns by it


def test_a_fact_overheard_again_is_written_down(lights_off):
    from agent.perceive import overheard

    c = lights_off
    _move_to(c, "CUST112")
    assert not [n for n in c.state.notes.items if n.kind == "fact"]

    def hear(state, rt):
        overheard.overhear(state, rt, {"power_cable": "plugged"}, {}, "laidas įkištas")

    c.session._write_between_turns(hear)
    assert overheard.heard(c.state, "power_cable").value == "plugged"


def test_the_second_change_starts_over_too(lights_off):
    c = lights_off
    _move_to(c, "CUST112")
    c.say("Taip, galiu")
    assert _case(c).facts.get("reachable") == "yes"
    _move_to(c, "CUST101")
    assert "neapmokėtos" in c.replies[-1]
    assert not _case(c).said and _case(c).fault is None
    assert not c.state.diagnosis.evidence


def test_a_no_to_the_change_keeps_the_case(lights_off):
    c = lights_off
    c.say(OTHER["CUST112"])
    c.say("Ne, dėl to paties")
    assert c.identity.customer_id == "CUST001"
    assert _case(c).fault == "no_mac_observed" and _case(c).facts["lights"] == "off"
    assert not c.state.intake.other_address_at


def test_the_ticket_tells_only_the_new_address(lights_off):
    from agent.call_record import history

    c = lights_off
    _move_to(c, "CUST112")
    record = history.record(c.session._state)
    text = history.ticket_text(record)
    assert "Nedega nė viena" not in str(record) and "Nedega nė viena" not in text
    assert "lemput" not in text.lower()


# --- the news dialogue of the old address ---------------------------------------------------------


@pytest.fixture
def disputing(diagnosing):
    c = diagnosing("billing_suspended")
    for text in ["Gerai", "Bet aš sumokėjau", "Vakar"]:
        c.say(text)
    assert c.state.closing.debt_offer == "facts" and c.state.closing.debt_claim
    return c


def test_a_debt_dispute_stays_with_the_old_address(disputing):
    c = disputing
    _move_to(c, "CUST112")
    assert c.state.closing == type(c.state.closing)()
    assert c.state.ticket.request_note is None
    assert _case(c).fault == "router_hung"
    c.say("Taip, galiu")
    assert c.rule == "case.unplug"


def test_a_dispute_at_the_new_address_starts_from_the_first_question(disputing):
    """The way there and back: the second debt news opens its own dispute, with no old details."""
    c = disputing
    _move_to(c, "CUST112")
    _move_to(c, "CUST101")
    assert c.rule == "inform.template"
    c.say("Bet aš sumokėjau")
    assert c.rule == "inform.debt_claim"
    assert c.state.closing.debt_claim == {} and c.state.closing.debt_part_asked == "when"


def test_an_accepted_dispute_does_not_stop_the_new_check(disputing):
    from agent.decide.rules.identification import reopen_identification

    c = disputing

    def accept_then_leave(state, rt):
        from agent.execute.ticket import request_ticket

        request_ticket(state, rt, "ne_musu_klausimas", request_type="billing_request")
        reopen_identification(state, rt, OTHER["CUST112"])

    c.session._write_between_turns(accept_then_leave)
    assert c.state.ticket.request_type is None
    c.say(OTHER["CUST112"])
    c.say("Taip")
    assert c.identity.customer_id == "CUST112"
    assert _case(c).fault == "router_hung"


def test_what_the_call_already_asked_at_its_end_is_not_asked_again(disputing):
    c = disputing
    c.session._write_between_turns(
        lambda state, rt: setattr(state.closing, "secondary_problems_asked", True)
    )
    _move_to(c, "CUST112")
    assert c.state.closing.secondary_problems_asked
