"""Contract 2.1 OTHER_ANSWER through whole turns: a value the caller corrects, answers or saw
change is taken; one nobody explained is asked about once, and every way out of that question
leaves the call somewhere definite."""

import pytest

from tests.diagnosis.test_one_way_guard import _model_off, _parts

FUNCTION = "Pasikeitusi reikšmė"
PART_OF_AREA = ("solution",)

RULE = "diagnosis.evidence_conflict_clarify"
QUESTION = (
    "Norėčiau patikslinti: pirmiau supratau, kad lemputės dega, o dabar — kad lemputės nedega. "
    "Kaip yra iš tiesų?"
)
CHOICE = "Ant routerio dega bent viena lemputė ar nė viena?"
WAIT = "Gerai, palauksiu."


def _s(c):
    return c.session._state


def _facts(c):
    return _s(c).case.facts


@pytest.fixture
def read(monkeypatch):
    """`read(c, said, "lights=off")`: a turn the model reads as this fact."""

    def go(c, said, fact, kind="answer"):
        _parts(monkeypatch, {"kind": kind, "value": fact, "quote": said})
        try:
            return c.say(said)
        finally:
            _model_off(monkeypatch)

    return go


@pytest.fixture
def at_power(diagnosing):
    """The lights are on, „Patikrinkime maitinimą" is out."""
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu.", "Dega"]:
        c.say(text)
    assert c.rule == "case.check_power" and _facts(c)["lights"] == "on"
    return c


@pytest.fixture
def asked(at_power, read):
    assert read(at_power, "Nedega nė viena", "lights=off") == QUESTION
    assert at_power.rule == RULE
    return at_power


# --- explained: taken without a question ----------------------------------------------------------


@pytest.mark.parametrize(
    "said", ["Ai ne, nedega nė viena", "Apsirikau, nedega", "Oi, dabar užgeso, nedega"]
)
def test_an_explained_change_is_taken(at_power, read, said):
    read(at_power, said, "lights=off")
    assert at_power.rule != RULE
    assert _facts(at_power)["lights"] == "off"
    assert "power_cable" not in _facts(at_power)  # its „ne" answered no other question
    at_power.say("Laidas įkištas")
    assert at_power.rule == "case.power_other_socket"  # the branch of the new value


def test_our_own_step_explains_it(diagnosing, read):
    """„Įjungtas. Vafi įjungtas" after „Paspauskite Wi-Fi" (#182)."""
    c = diagnosing("healthy_to_router")
    for text in ["Tik telefone", "Kitur veikia", "Samsung", "Taip", "Išjungtas"]:
        c.say(text)
    read(c, "Įjungtas. Vafi įjungtas", "wifi_on=yes")
    assert c.rule == "case.verify" and _facts(c)["wifi_on"] == "yes"


# --- unexplained: asked once, each way out --------------------------------------------------------


@pytest.mark.parametrize(("said", "value"), [("Nedega", "off"), ("Dega", "on")])
def test_the_answer_decides(asked, said, value):
    asked.say(said)
    assert _facts(asked)["lights"] == value
    assert _s(asked).diagnosis.contradiction is None
    asked.say("Laidas įkištas")
    assert asked.rules.count(RULE) == 1


@pytest.mark.parametrize("said", ["Nu tai va žinokit", "Taip", "Ne", "Nežinau", "Laidas įkištas"])
def test_an_unclear_answer_leaves_no_value(asked, said):
    assert CHOICE in asked.say(said)
    assert "lights" not in _facts(asked)
    asked.say("Nedega")
    assert _facts(asked)["lights"] == "off"
    assert asked.rules.count(RULE) == 1


def test_unclear_to_the_end_goes_to_a_colleague(asked):
    for _ in range(3):
        reply = asked.say("Nu tai va žinokit")
    assert "Nepavyko išsiaiškinti, ar routerio lemputės dega." in reply
    assert "lights" not in _facts(asked)


def test_a_wait_keeps_the_question(asked):
    assert asked.say("Palaukit, pažiūrėsiu") == WAIT
    asked.say("Nedega")
    assert _facts(asked)["lights"] == "off" and asked.rules.count(RULE) == 1


def test_endless_waiting_ends(asked):
    for _ in range(12):
        asked.say("Palaukit")
        if _s(asked).diagnosis.contradiction is None:
            break
    assert _s(asked).diagnosis.contradiction is None
    assert asked.rules.count(RULE) <= 2


def test_their_question_is_answered_and_ours_stays(asked):
    asked.say("O kam jums to reikia?")
    assert asked.rule == "dialog.question_passthrough"
    asked.say("Nedega")
    assert _facts(asked)["lights"] == "off" and asked.rules.count(RULE) == 1


def test_ours_is_said_again_once(asked):
    asked.say("O kam jums to reikia?")
    assert asked.say("Hm") == QUESTION
    assert CHOICE in asked.say("Nu tai va žinokit")


@pytest.mark.parametrize("said", ["Viso gero", "Nebenoriu, registruokit meistrą"])
def test_leaving_writes_no_value(asked, said):
    asked.say(said)
    assert "lights" not in _facts(asked)
    assert _s(asked).diagnosis.contradiction is None
    asked.say("Ne")
    assert asked.rule != RULE


def test_a_hang_up_registers_the_unfinished_call(asked):
    asked.session.end_session("hangup")
    assert _s(asked).ticket.reason == "nebaigtas" and _s(asked).ticket.ticket_id


def test_a_second_fact_is_kept_and_the_question_still_comes(diagnosing, read):
    """A mixed turn: the cable is an answer, the lights are the contradiction."""
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu.", "Nedega"]:
        c.say(text)
    read(c, "Laidas įkištas, o lemputės dega", "lights=on")
    assert c.rule == RULE and _facts(c)["power_cable"] == "plugged"
    c.say("Dega")
    assert _facts(c)["lights"] == "on" and c.rule == "case.offer_bridge"


# --- the call moves on ----------------------------------------------------------------------------


def _back_to(c, how):
    from agent.closing import reopen_call
    from agent.decide.rules.identification import reopen_identification
    from agent.execute.ticket import request_ticket

    state, rt = _s(c), c.session._runtime
    if how == "reopened":
        reopen_call(state, rt, "still_down")
    elif how == "registration":
        request_ticket(state, rt, "klientas_praso")
    else:
        for _ in range({"address": 1, "second_address": 2}[how]):
            reopen_identification(state, rt, "Ne, aš iš kito adreso")
    return state


@pytest.mark.parametrize("how", ["reopened", "registration", "address", "second_address"])
def test_the_question_does_not_outlive_its_call(asked, how):
    assert _back_to(asked, how).diagnosis.contradiction is None


@pytest.mark.parametrize("how", ["address", "second_address"])
def test_another_address_forgets_a_failed_registration(asked, how):
    _s(asked).ticket.failed = True
    assert not _back_to(asked, how).ticket.failed


# --- the answer nobody could read -----------------------------------------------------------------


@pytest.mark.parametrize(("then", "value"), [("Nedega", "off"), ("Dega", "on")])
def test_a_lost_denial_is_asked_about(diagnosing, read, then, value):
    """„Net net dega" — the model heard „dega"; nothing is written until they say it plainly."""
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu."]:
        c.say(text)
    assert CHOICE in read(c, "Net net dega", "lights=on")
    assert "lights" not in _facts(c)
    c.say(then)
    assert _facts(c)["lights"] == value


def test_not_joined_is_no_word_about_the_switch(diagnosing):
    c = diagnosing("healthy_to_router")
    for text in ["Tik telefone", "Kitur veikia", "Samsung", "Taip", "Neprisijungęs prie tinklo"]:
        c.say(text)
    assert _facts(c)["wifi_network"] == "other" and "wifi_on" not in _facts(c)
    c.say("Įjungtas")
    assert _facts(c)["wifi_on"] == "yes" and c.rule == "case.wifi_join_own"


def test_their_own_network_says_the_wifi_is_on(diagnosing):
    c = diagnosing("healthy_to_router")
    for text in ["Tik telefone", "Kitur veikia", "Samsung", "Taip", "Prisijungęs prie savo tinklo"]:
        c.say(text)
    assert _facts(c)["wifi_on"] == "yes" and _facts(c)["wifi_network"] == "own"


def test_the_system_is_asked_twice_at_most(diagnosing):
    c = diagnosing("healthy_to_router")
    for text in ["Tik telefone", "Kitur veikia", "Nu tai va", "Mygtukinis", "Kažkoks", "Senas"]:
        c.say(text)
    assert c.rules.count("case.phone_os") + c.rules.count("case.clarify") <= 2
    assert _facts(c)["device_os"] == "generic"


# --- the question ends with the caller's own request ----------------------------------------------


@pytest.mark.parametrize(
    "said", ["Aš jau sakiau, kad nedega nė viena", "Ne, aš jau sakiau, nedega"]
)
def test_already_said_explains_nothing(at_power, read, said):
    assert read(at_power, said, "lights=off") == QUESTION


def test_already_said_and_now_it_changed(at_power, read):
    read(at_power, "Aš jau sakiau, dabar nedega", "lights=off")
    assert at_power.rule != RULE and _facts(at_power)["lights"] == "off"


@pytest.mark.parametrize("said", ["Registruokit meistrą", "Sujunkit su žmogumi"])
def test_a_request_ends_the_question(asked, said):
    """The „taip" after it answers what was asked after it, not „Kaip yra iš tiesų?"."""
    asked.say(said)
    assert _s(asked).diagnosis.contradiction is None
    assert "lights" not in _facts(asked)
    for text in ["Gerai", "Taip"]:
        asked.say(text)
        assert asked.rule != RULE


def test_the_fix_goes_on_from_the_open_fact(asked):
    for text in ["Registruokit meistrą", "Gerai", "Taip", "Nedega"]:
        asked.say(text)
    assert _facts(asked)["lights"] == "off"


@pytest.mark.parametrize("by_model", [True, False])
@pytest.mark.parametrize(("how", "left"), [("over", None), ("drop", "off")])
def test_the_same_value_stands_whichever_reader_heard_it(at_power, by_model, how, left):
    from agent import ledger
    from agent.decide import hypothesis

    state, rt = _s(at_power), at_power.session._runtime
    state.dialog.last_heard = "Nedega"
    state.dialog.turn_count += 1
    if by_model:
        entry = state.diagnosis.evidence["lights"]
        entry.update(pending="off", conflict=True)
        assert hypothesis.doubt(state, rt, "conflict", "lights", "on", "off")
    else:
        state.diagnosis.evidence.pop("lights", None)
        assert not ledger.record_client(state, rt, "lights", "off")
    if how == "over":
        hypothesis.over(state, rt, "registration")
    else:
        hypothesis.drop(state, rt, "conflict", "other_question_open")
    ledger.mirror_evidence(state, rt)
    assert state.case.facts.get("lights") == left


def test_a_hang_up_writes_neither_value(asked):
    asked.session.end_session("hangup")
    assert "lights" not in _facts(asked)
