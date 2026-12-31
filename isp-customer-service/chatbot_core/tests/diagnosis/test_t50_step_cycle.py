"""T50: „Jau perkroviau" is checked on the line, „Atėjau" goes back to the step (contract 6.4)."""

import pytest
from agent.contract.locale import vocab
from agent.understanding import step_words

FUNCTION = "Žingsnio ciklas: „jau perkroviau“ ir „atėjau“ (T50)"
PART_OF_AREA = ("solution",)

UNSEEN = (
    "Patikrinau liniją – perkrovimo nematau. "
    "Ar galite dabar perkrauti dar kartą, ištraukdami laidą iš rozetės?"
)
CLAIMED = list(vocab("claimed_reboot"))


@pytest.mark.parametrize(
    ("said", "claims"),
    [
        ("Jau perkroviau", True),
        ("Toj, nu. Aš jau dariau per kovimų.", True),
        ("Aš jau perkroviau prieš skambindamas", True),
        ("Perkroviau", True),
        ("Neperkroviau", False),
        ("Perkraunu", False),
        ("Ar perkrauti?", False),
        ("Ištraukiau", False),
        ("Vakar perkroviau", False),
        ("Kai perkroviau, užsidegė", False),
    ],
)
def test_what_claims_a_reboot(said, claims):
    assert step_words.claims(said, CLAIMED) is claims


@pytest.mark.parametrize(
    ("said", "came", "only"),
    [
        ("Atėjau", True, True),
        ("Gerai, jau atėjau prie routerio", True, True),
        ("Jau esu prie routerio", True, True),
        ("Atėjau, lemputės nedega", True, False),
        ("Kai ateisiu, paskambinsiu", False, False),
        ("Kai atėjau, nedegė", False, False),
        ("Neatėjau", False, False),
        ("Dar neatėjau", False, False),
        ("Nesu prie routerio", False, False),
        ("Meistras atėjo", False, False),
        ("Atėjau namo vakar", False, False),
        ("Grįžau namo", True, False),
        ("Atėjau prie jo", True, True),
        ("Negaliu, grįžau į darbą", False, False),
        ("Grįžau, bet negaliu prieiti", False, False),
        ("Esu prie jūros", False, False),
        ("Esu prie kompiuterio", False, False),
    ],
)
def test_who_came_back(said, came, only):
    assert (step_words.came_back(said), step_words.only_came_back(said)) == (came, only)


# --- „Jau perkroviau" ----------------------------------------------------------------------------


@pytest.fixture
def unseen(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    assert c.say("Jau perkroviau") == UNSEEN
    assert c.rule == "case.claim_unseen" and "diagnose_connection" in c.tools
    return c


def test_nothing_of_it_is_called_done(unseen):
    case = unseen.state.case
    assert not {"unplug", "reboot"} & {*case.did, *case.worked}
    assert not [s for s in case.done_steps if s.startswith(("unplug", "reboot"))]


@pytest.mark.parametrize(
    "said", ["Taip", "Gerai", "Taip, galiu", "Gerai, einu… jau esu prie routerio"]
)
def test_a_yes_is_told_to_pull_the_lead(unseen, said):
    unseen.say(said)
    assert unseen.rule == "case.unplug"
    unseen.say("Ištraukiau")
    assert unseen.rule == "case.reboot"


@pytest.mark.parametrize("said", ["Ne, negaliu", "Negaliu dabar", "Nesu namie"])
def test_a_no_is_asked_when(unseen, said):
    unseen.say(said)
    assert unseen.rule == "case.ask_when"


@pytest.mark.parametrize("said", ["Tikrai perkroviau", "Bet aš jau perkroviau"])
def test_who_insists_is_asked_whether_it_works(unseen, said):
    c = unseen
    c.say(said)
    assert c.rule == "case.verify" and UNSEEN not in c.replies[-1]
    assert c.state.case.claimed["how"] == "insisted"
    c.say("Ne, neveikia")
    assert c.rule == "case.unplug"  # the card's own retry
    c.say("Bet aš jau perkroviau")
    assert UNSEEN not in c.replies[-1]


def test_the_ticket_says_the_line_saw_none_of_it(unseen):
    c = unseen
    for said in ("Tikrai perkroviau", "Ne, neveikia", "Registruokit meistrą", "Registruokit"):
        c.say(said)
    for _ in range(4):
        if c.state.ticket.ticket_id:
            break
        c.say("Taip")
    assert "linijoje perkrovimo nematyti" in str(c.of("tool_call"))


def test_the_ticket_does_not_deny_what_the_line_showed_later(unseen, monkeypatch):
    from agent.decide.rules import case_rule

    c = unseen
    c.say("Tikrai perkroviau")
    assert case_rule.claim_unproven(c.state)
    facts = case_rule.ledger.facts_of
    monkeypatch.setattr(
        case_rule.ledger, "facts_of", lambda state: {**facts(state), "port_flapped": "yes"}
    )
    assert not case_rule.claim_unproven(c.state)
    for said in ("Ne, neveikia", "Registruokit meistrą", "Registruokit"):
        c.say(said)
    for _ in range(4):
        if c.state.ticket.ticket_id:
            break
        c.say("Taip")
    assert c.state.ticket.ticket_id and "perkrovimo nematyti" not in str(c.of("tool_call"))


def test_the_step_given_again_ends_the_claim(unseen):
    c = unseen
    for said in ("Tikrai perkroviau", "Ne, neveikia", "Ištraukiau", "Įkišau"):
        c.say(said)
    assert (c.state.case.claimed or {}).get("how") != "insisted"


def test_wait_then_done_is_checked_again(unseen):
    c = unseen
    assert c.say("Palaukit") == "Gerai, palauksiu."
    c.say("Perkroviau")
    assert c.rule == "case.verify"


def test_a_question_an_unclear_word_and_a_goodbye(unseen):
    c = unseen
    c.say("O kiek tai užtruks?")
    assert c.state.case.awaiting == "reachable"
    c.say("Hmm")
    assert c.state.case.step == 0 and c.state.ticket.stage is None
    c.say("Viso gero")
    assert c.rule == "dialog.confirm_end"


def test_the_line_that_saw_it_goes_to_the_check(diagnosing, monkeypatch):
    from agent.decide.rules import case_rule

    c = diagnosing("router_hung")
    c.say("Gerai")
    facts = case_rule.ledger.facts_of
    monkeypatch.setattr(
        case_rule.ledger,
        "facts_of",
        lambda state: {**facts(state), "port_flapped": "yes", "traffic": "flowing"},
    )
    assert UNSEEN not in c.say("Jau perkroviau")
    assert c.rule == "case.verify" and c.state.case.claimed is None


def test_our_instruction_done_is_not_a_claim(diagnosing):
    c = diagnosing("router_hung")
    for said in ("Gerai", "Taip"):
        c.say(said)
    c.say("Perkroviau")
    assert c.rule == "case.verify" and c.state.case.claimed is None


def test_done_after_a_wait_is_not_a_claim(diagnosing):
    c = diagnosing("router_hung")
    for said in ("Gerai", "Taip", "Palaukit, darau"):
        c.say(said)
    c.say("Jau perkroviau")
    assert c.rule == "case.verify" and c.state.case.claimed is None


def test_already_done_to_our_instruction_is_a_claim(diagnosing):
    c = diagnosing("router_hung")
    for said in ("Gerai", "Taip"):
        c.say(said)
    assert c.say("Jau perkroviau") == UNSEEN


@pytest.mark.parametrize(
    ("said", "reach"),
    [
        ("Esu prie jūros", None),
        ("Priėjau prie kompiuterio", None),
        ("Esu prie routerio", "yes"),
        ("Esu prie rauterio", "yes"),
        ("Esu prie savo interneto dėžutės", "yes"),
        ("Priėjau", "yes"),
        ("Esu prie spintos, routeris čia", "yes"),
        ("Taip, stoviu prie jo", "yes"),
    ],
)
def test_the_reach_question_hears_the_place(said, reach):
    from agent.perceive.detectors import detect_reach

    assert detect_reach(said) == reach


def test_at_the_device_the_step_is_about():
    assert step_words.came_back("Esu prie kompiuterio", "computer")
    assert not step_words.came_back("Esu prie routerio", "computer")


@pytest.mark.parametrize(
    "said", ["Negaliu, grįžau į darbą", "Esu prie jūros", "Esu prie kompiuterio"]
)
def test_another_place_is_not_at_the_router(diagnosing, said):
    c = diagnosing("router_hung")
    c.say("Gerai")
    c.say(said)
    assert c.state.case.facts.get("reachable") != "yes" and c.state.case.step == 0
    c.say("Vakare")
    assert c.rule != "case.unplug"


@pytest.mark.parametrize("said", ["Kai įkišau, užsidegė lemputės", "Kai perkroviau, dega lemputės"])
def test_a_done_step_told_with_when(diagnosing, said):
    c = diagnosing("router_hung")
    for before in ("Gerai", "Taip", "Ištraukiau"):
        c.say(before)
    assert c.rule == "case.reboot"
    c.say(said)
    assert c.rule == "case.verify"


@pytest.mark.parametrize("said", ["Vakar perkroviau", "Neperkroviau"])
def test_another_time_finishes_no_step(diagnosing, said):
    c = diagnosing("router_hung")
    for before in ("Gerai", "Taip"):
        c.say(before)
    c.say(said)
    assert c.state.case.step == 1 and c.rule != "case.verify"


def test_a_card_without_the_reboot_has_nothing_to_check(diagnosing):
    c = diagnosing("no_mac_observed")
    c.say("Gerai")
    assert UNSEEN not in c.say("Jau perkroviau")


# --- „Atėjau" -------------------------------------------------------------------------------------


def _back(c):
    reply = c.say("Atėjau, ką man daryti?")
    assert reply.startswith("Puiku, tęsiame.") and not c.state.closing.is_complete
    return reply


@pytest.mark.parametrize("before", [["Negaliu dabar"], ["Negaliu dabar", "Vakare po 18"]])
def test_back_while_the_later_time_is_agreed(diagnosing, before):
    c = diagnosing("router_hung")
    for said in ("Gerai", *before):
        c.say(said)
    _back(c)
    assert c.rule == "case.unplug" and c.state.case.facts["reachable"] == "yes"
    c.say("Ištraukiau")
    assert c.rule == "case.reboot"


def test_back_after_a_wait_is_not_done(diagnosing):
    c = diagnosing("router_hung")
    for said in ("Gerai", "Taip", "Palaukit, nueisiu"):
        c.say(said)
    _back(c)
    assert c.rule == "case.unplug"


def test_back_with_the_answer(diagnosing):
    c = diagnosing("no_mac_observed")
    for said in ("Gerai", "Taip", "Palaukit"):
        c.say(said)
    c.say("Atėjau, lemputės nedega")
    assert c.state.case.facts["lights"] == "off" and "Puiku, tęsiame" not in c.replies[-1]


def test_not_back_yet_keeps_the_agreement(diagnosing):
    c = diagnosing("router_hung")
    for said in ("Gerai", "Negaliu dabar", "Kai ateisiu, paskambinsiu", "Meistras atėjo"):
        c.say(said)
        assert "Puiku, tęsiame" not in c.replies[-1]
    assert c.state.case.facts["reachable"] == "no"
