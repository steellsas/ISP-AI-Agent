"""The settings walk ends when the caller says its last action brought nothing: the check after
it reads the line, and the fault is registered. Before that, a „no" stays with its action."""

import pytest
from agent.contract import cards
from agent.modules import guide_length

PART_OF_AREA = ("solution",)

WALK = [
    "Labas",
    "Turiu kompiuterį, prijungtą prie routerio laidu",
    "Gerai, pabandykime kartu",
]


@pytest.fixture
def at_action(diagnosing):
    """A call whose walk has said this action (-1 = the document's last one)."""

    def _at(action: int):
        c = diagnosing("dhcp_silent")
        for turn in WALK:
            c.say(turn)
        assert c.rule == "case.guide"
        step = cards.card("dhcp_silent").solution[0].steps[c.state.case.step]
        at = guide_length(step) - 1 if action < 0 else action

        def write(state, _rt):
            state.case.guide_step = state.case.guide_said = at

        c.session._write_between_turns(write)
        return c

    return _at


@pytest.mark.parametrize(
    "words",
    ["Ne, vis tiek neveikia", "Vis tiek neveikia", "Persikrovė, bet internetas neveikia"],
)
def test_no_result_after_the_last_action_leads_to_the_ticket(at_action, words):
    c = at_action(-1)

    c.say(words)

    assert c.rule not in ("case.guide", "case.wait_doing", "case.wait")
    c.say("Gerai")
    assert c.state.ticket.stage == "phone"
    c.say("Taip, tinka šis numeris")
    c.say("Bet kada")
    assert c.state.ticket.ticket_id


@pytest.mark.parametrize("words", ["Dar ne", "Ne", "Dar nepersikrovė", "Tuoj, palaukit"])
def test_not_yet_at_the_last_action_stays_with_it(at_action, words):
    c = at_action(-1)
    step, action = c.state.case.step, c.state.case.guide_step

    c.say(words)

    assert (c.state.case.step, c.state.case.guide_step) == (step, action)


@pytest.mark.parametrize(
    "words", ["Neatsidaro langas", "Nerandu tokios skilties", "Ne, vis tiek neveikia"]
)
def test_a_failure_in_the_middle_stays_with_the_same_action(at_action, words):
    c = at_action(2)

    c.say(words)

    assert c.state.case.fault == "dhcp_silent" and c.state.case.guide_step == 2


@pytest.mark.parametrize("words", ["Padariau", "Persikrovė", "Taip, veikia"])
def test_the_last_action_done_still_leads_to_the_check(at_action, words):
    """The check reads the line, and this line still shows no address."""
    c = at_action(-1)

    c.say(words)

    assert "fix_failed" in [e.get("move") for e in c.of("case")]
