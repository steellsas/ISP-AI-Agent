"""D-32 through whole turns: „it works", the registration and the end of a call are taken only on
words that stand; anything else is asked once, and a second unclear answer changes nothing.
Every way out of the question, and the turn after it. Both readers: the words alone here, the
model's parts where a test says so."""

import pytest

FUNCTION = "Saugiklis prieš vienakryptį žingsnį"
PART_OF_AREA = ("solution",)

CONFIRM = "Noriu įsitikinti: internetas dabar veikia — ar teisingai?"
WAIT = "Gerai, palauksiu."
STILL = "Gerai, neskubėkite."


def _case(c):
    return c.session._state.case


def _open(c):
    s = c.session._state
    return s.closing.closed_reason is None and s.ticket.stage is None and not s.case.summarised


def _parts(monkeypatch, *parts):
    """The model reads the next turns as these parts."""
    from agent.perceive import parts as P

    def fake(utterance, **kw):
        return P.project(
            P.grounded([P.Part(**p) for p in parts], utterance),
            step_options=kw.get("step_options"),
            step_answers=kw.get("step_answers"),
            problem_open=bool(kw.get("problem_options")),
        )

    monkeypatch.setattr("agent.perceive.understand.enabled", lambda: True)
    monkeypatch.setattr("agent.perceive.parts.read", fake)


def _model_off(monkeypatch):
    monkeypatch.setattr("agent.perceive.understand.enabled", lambda: False)


@pytest.fixture
def at_wifi(diagnosing):
    """The phone's Wi-Fi ladder: „Ar matote mygtukus?" — a check only the caller answers ahead."""
    c = diagnosing("healthy_to_router")
    for text in ["Tik telefone", "Kitur veikia", "Samsung"]:
        c.say(text)
    assert c.rule == "case.wifi_open"
    return c


@pytest.fixture
def at_check(at_wifi):
    """„Ar internetas veikia?" after the Wi-Fi was switched on."""
    for text in ["Taip", "Išjungtas", "Įjungiau"]:
        at_wifi.say(text)
    assert at_wifi.rule == "case.verify" and _case(at_wifi).awaiting == "restored"
    return at_wifi


# --- the check's question ------------------------------------------------------------------------


@pytest.mark.parametrize("said", ["Taip", "Taip, dabar veikia", "Taip, palauk. Ha, jis veikia"])
def test_a_clear_yes_is_solved_at_once(at_check, said):
    at_check.say(said)
    assert at_check.rule == "case.resolved"


@pytest.mark.parametrize(
    "said", ["Veikia televizorius.", "Veikia pas mane.", "Taip, veikia, bet lėtai"]
)
def test_an_unclear_works_is_asked_once(at_check, said):
    assert at_check.say(said) == CONFIRM
    assert _open(at_check)
    assert "restored" not in _case(at_check).facts


def test_what_is_held_is_not_shown_to_the_model(at_check):
    at_check.say("Veikia televizorius.")
    turn = at_check.session._state.turn
    assert "restored" not in (turn.perception or {}).get("facts", {})
    assert "restored" not in (turn.understanding or {}).get("facts", {})
    assert "restored" not in at_check.session._state.diagnosis.evidence


@pytest.mark.parametrize("said", ["Taip", "Taip, teisingai", "Dabar veikia internetas"])
def test_the_confirmed_result_is_solved(at_check, said):
    at_check.say("Veikia televizorius.")
    at_check.say(said)
    assert at_check.rule == "case.resolved"


@pytest.mark.parametrize("said", ["Ne", "Ne, neveikia", "Neveikia"])
def test_the_denied_result_is_the_checks_no(at_check, said):
    at_check.say("Veikia televizorius.")
    at_check.say(said)
    assert at_check.rule != "case.confirm" and at_check.session._state.closing.closed_reason is None
    assert _case(at_check).confirming is None


@pytest.mark.parametrize(
    "said",
    [
        "Taip, bet lėtai",
        "Taip, veikia televizorius",
        "Dauko klausimu",
        "Mano vardas Jonas",
        "Lyg ir veikia",
        "Nežinau",
    ],
)
def test_a_second_unclear_answer_solves_nothing(at_check, said):
    at_check.say("Veikia televizorius.")
    for _ in range(3):
        at_check.say(said)
        assert at_check.session._state.closing.closed_reason is None, at_check.rules
    assert "restored" not in _case(at_check).facts
    assert at_check.rules.count("case.confirm") <= 2


def test_a_wait_keeps_the_confirmation_open(at_check):
    at_check.say("Veikia televizorius.")
    assert at_check.say("Taip, palauk.") == WAIT and _open(at_check)
    at_check.say("Taip")
    assert at_check.rule == "case.resolved"


def test_a_question_to_the_confirmation_is_answered_and_it_stays(at_check):
    at_check.say("Veikia televizorius.")
    at_check.say("O kaip patikrinti?")
    assert _open(at_check) and _case(at_check).confirming
    at_check.say("Taip, dabar veikia")
    assert at_check.rule == "case.resolved"


def test_a_goodbye_to_the_confirmation_is_asked_about(at_check):
    at_check.say("Veikia televizorius.")
    at_check.say("Viso gero")
    assert at_check.rule == "dialog.confirm_end"
    at_check.say("Ne, dar tęskim")
    at_check.say("Taip, dabar veikia")
    assert at_check.rule == "case.resolved"


def test_silence_to_the_confirmation_solves_nothing(at_check):
    at_check.say("Veikia televizorius.")
    at_check.say("")
    assert _open(at_check)


def test_a_result_only_the_model_heard_is_asked_about(at_check, monkeypatch):
    """#170: „puslapis atsidaro" is no word of ours for „it works"."""
    _parts(
        monkeypatch,
        {"kind": "answer", "value": "restored=yes", "quote": "puslapis atsidaro"},
    )
    assert at_check.say("Nu puslapis atsidaro") == CONFIRM
    _model_off(monkeypatch)
    at_check.say("Taip")
    assert at_check.rule == "case.resolved"


def test_a_doubted_result_twice_stays_open(at_check):
    at_check.say("Lyg ir veikia")
    assert at_check.rule == "case.hedged"
    at_check.say("Lyg ir veikia")
    assert at_check.session._state.closing.closed_reason is None
    at_check.say("Taip, dabar veikia")
    assert at_check.rule == "case.resolved"


def test_a_clear_result_on_the_fast_path_is_not_asked_again(at_check):
    """The reader gave only the step's „yes": the caller's own words are clear."""
    at_check.say("Veikia. Veikia internetuose.")
    assert at_check.rule == "case.resolved"


# --- „it works" before the check -----------------------------------------------------------------


def test_a_named_result_out_of_turn_is_solved(at_wifi):
    at_wifi.say("Gedimo nebėra, viskas susitvarkė")
    assert at_wifi.rule == "case.resolved"


def test_a_bare_works_out_of_turn_is_asked_once(at_wifi):
    assert at_wifi.say("Veikia pas mane.") == CONFIRM
    at_wifi.say("Taip")
    assert at_wifi.rule == "case.resolved"


def test_a_bare_works_denied_goes_on_with_the_step(at_wifi):
    at_wifi.say("Veikia pas mane.")
    at_wifi.say("Ne")
    assert _open(at_wifi) and _case(at_wifi).confirming is None
    at_wifi.say("Veikia pas mane.")  # asked about once in this branch, not again
    assert at_wifi.rule != "case.confirm" and _open(at_wifi)


def test_the_tv_out_of_turn_says_nothing_about_the_internet(at_wifi):
    at_wifi.say("Veikia televizorius.")
    assert at_wifi.rule not in ("case.confirm", "case.resolved") and _open(at_wifi)


# --- waiting --------------------------------------------------------------------------------------


def test_the_wait_is_said_in_other_words_then_the_step_gets_help(at_check):
    assert [at_check.say("Taip, palauk.") for _ in range(3)] == [WAIT, STILL, STILL]
    assert at_check.session._state.dialog.stuck_count == 0
    at_check.say("Taip, palauk.")
    assert at_check.rule != "case.wait_doing" and _open(at_check)


def test_an_old_no_does_not_judge_the_step_while_they_check(at_check):
    """#172: „neveikia" from before the fix, then „Taip, palauk." to the check."""
    from agent.evidence import CLIENT, set_fact

    state = at_check.session._state
    assert "restored" not in state.diagnosis.evidence
    set_fact(state.diagnosis.evidence, "restored", "no", CLIENT, 1)
    step = state.case.step
    assert at_check.say("Taip, palauk.") == WAIT
    assert _case(at_check).step == step and _case(at_check).attempts == {}


def test_a_new_check_forgets_the_old_answer(at_wifi):
    from agent.evidence import CLIENT, set_fact

    set_fact(at_wifi.session._state.diagnosis.evidence, "restored", "no", CLIENT, 1)
    for text in ["Taip", "Išjungtas", "Įjungiau"]:
        at_wifi.say(text)
    assert at_wifi.rule == "case.verify"
    assert "restored" not in at_wifi.session._state.diagnosis.evidence


@pytest.fixture
def at_lights(diagnosing):
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu."]:
        c.say(text)
    assert c.rule == "case.check_lights"
    return c


def test_not_there_yet_is_a_wait_not_a_cannot(at_lights, monkeypatch):
    """#162."""
    _parts(
        monkeypatch,
        {"kind": "refusal", "value": "reachable=no", "quote": "dar neprie jų"},
    )
    assert at_lights.say("Aš dar neprie jų, prie routerą.") == WAIT
    assert _case(at_lights).facts.get("reachable") == "yes"
    _model_off(monkeypatch)
    at_lights.say("Nedega nė viena")
    assert _case(at_lights).facts.get("lights") == "off"


def test_the_wrong_box_is_taken_back(at_lights):
    at_lights.say("Dega, žalias, žalias lemputė. Ai ne, čia televizorius dėl rūtelio.")
    assert "lights" not in _case(at_lights).facts and _open(at_lights)
    assert "lights" not in at_lights.session._state.diagnosis.evidence
    at_lights.say("Nedega nė viena")
    assert _case(at_lights).facts.get("lights") == "off"


def test_the_wrong_box_only_the_model_heard(at_lights, monkeypatch):
    _parts(
        monkeypatch,
        {"kind": "answer", "value": "lights=on", "quote": "Dega žalia"},
        {"kind": "correction", "value": "čia televizorius", "quote": "čia televizorius"},
    )
    at_lights.say("Dega žalia, oi čia televizorius")
    assert "lights" not in _case(at_lights).facts


def test_a_correction_with_the_new_value_is_the_answer(at_lights):
    at_lights.say("Dega. Ai ne, nedega")
    assert _case(at_lights).facts.get("lights") == "off"


# --- the registration offers ----------------------------------------------------------------------


@pytest.fixture
def offered(call):
    """„Meistrą galiu užregistruoti… pabandome kartu dabar?" at the reach question."""
    c = call("+37060012353")
    for text in ["Neveikia internetas", "Taip", "Giedrius", "Atvažiuokit, sutvarkykit."]:
        c.say(text)
    assert c.rule == "case.phone_work_offer"
    return c


@pytest.mark.parametrize("said", ["Registruokit meistrą", "Ne", "Aš nenoriu nieko spręsti"])
def test_a_clear_answer_registers(offered, said):
    offered.say(said)
    assert not _open(offered)


@pytest.mark.parametrize(
    "said", ["Dauko klausimu", "Hmm", "Jonas", "Turbūt taip", "Nežinau", "Skambinu iš Šiaulių"]
)
def test_an_unclear_answer_never_registers(offered, said):
    offered.say(said)
    assert offered.rule == "case.phone_work_offer" and _open(offered)
    offered.say(said)
    assert _open(offered) and offered.rule != "case.phone_work_offer"
    offered.say("Atvažiuokit, registruokit meistrą.")  # a clear request is still taken
    assert any(e.get("move") == "technician_demanded" for e in offered.of("case"))


def test_a_question_to_the_offer_is_answered_and_it_stays(offered):
    offered.say("O kiek tai kainuos?")
    assert _open(offered)
    offered.say("Gerai, pabandom, galiu prieiti.")
    assert _open(offered) and offered.rule == "case.check_lights"


def test_a_wait_keeps_the_offer(offered):
    assert offered.say("Palaukit") == WAIT and _open(offered)
    assert offered.say("Palaukit") == STILL and _open(offered)
    offered.say("Registruokit meistrą")
    assert not _open(offered)


def test_waits_at_the_offer_are_capped(offered):
    for _ in range(3):
        offered.say("Palaukit")
    offered.say("Palaukit")
    assert offered.rule == "case.phone_work_offer" and _open(offered)


def test_a_goodbye_to_the_offer_is_asked_about(offered):
    offered.say("Viso gero")
    assert offered.rule == "dialog.confirm_end" and _open(offered)


def test_silence_to_the_offer_registers_nothing(offered):
    offered.say("")
    assert _open(offered)


# --- the end of the call --------------------------------------------------------------------------


def test_the_end_put_off_keeps_the_call(at_wifi):
    at_wifi.say("Viso gero")
    assert at_wifi.rule == "dialog.confirm_end"
    at_wifi.say("Taip, palaukit")
    assert at_wifi.session._state.closing.closed_reason is None
    at_wifi.say("Viso gero")
    assert at_wifi.rule == "dialog.confirm_end"
    at_wifi.say("Taip")
    assert at_wifi.session._state.dialog.end_ticket_offer
    for _ in range(3):
        at_wifi.say("Palaukit")
    s = at_wifi.session._state
    assert s.closing.closed_reason is None and s.ticket.stage is None


def test_a_goodbye_only_the_model_hears_is_asked_then_taken(at_wifi, monkeypatch):
    _parts(monkeypatch, {"kind": "goodbye", "quote": "Sagaru"})
    at_wifi.say("Sagaru")
    assert at_wifi.rule == "dialog.confirm_end"
    at_wifi.say("Sagaru")
    s = at_wifi.session._state
    assert s.dialog.end_ticket_offer or s.closing.closed_reason


def test_a_goodbye_put_off_after_the_close_does_not_hang_up(at_check):
    at_check.say("Taip, dabar veikia")
    at_check.say("Viso gero, palaukit")
    assert not at_check.session._state.closing.is_complete


# --- a service only mentioned (#171) ---------------------------------------------------------------


def _others(c):
    return [p.get("type") for p in c.session._state.intake.secondary_problems]


@pytest.mark.parametrize("said", ["Taip, rodo televizorius.", "Kitur veikia, televizorius rodo"])
def test_a_working_tv_is_no_second_problem(diagnosing, said):
    c = diagnosing("healthy_to_router")
    c.say("Tik telefone")
    c.say(said)
    assert _others(c) == []


@pytest.mark.parametrize(
    "said",
    ["Dar ir televizorius nerodo", "Televizorius irgi neveikia pas mane", "Dingo ir kanalai"],
)
def test_a_broken_tv_still_is(diagnosing, said):
    c = diagnosing("healthy_to_router")
    c.say("Tik telefone")
    c.say(said)
    assert _others(c) == ["tv"]


def test_a_broken_tv_only_the_model_heard(diagnosing, monkeypatch):
    c = diagnosing("healthy_to_router")
    c.say("Tik telefone")
    said = "O va televizorius tai visai kvailioja"
    _parts(
        monkeypatch,
        {"kind": "problem", "value": "problem=tv", "quote": "televizorius tai visai kvailioja"},
    )
    c.say(said)
    assert _others(c) == ["tv"]


# --- the end after „when can you get to it?" -------------------------------------------------------


@pytest.fixture
def at_homework(diagnosing):
    """The instruction for later has been given twice and nobody could read the answer."""
    c = diagnosing("router_hung")
    for text in ["Gerai", "Negaliu, nesu namuose", "Vakare"]:
        c.say(text)
    assert c.rule == "case.homework", c.rules
    c.say("Hmm")
    assert _case(c).homework_asks == 2
    return c


def test_a_question_to_the_homework_ends_nothing(at_homework):
    at_homework.say("Nesupratau, tai ką man daryti?")
    assert at_homework.session._state.closing.closed_reason is None
    for _ in range(3):  # and it does not circle: the question buys one more round
        at_homework.say("Nesupratau, tai ką man daryti?")
    assert at_homework.rules.count("case.homework") <= 3


def test_an_unreadable_answer_still_ends_it_kindly(at_homework):
    at_homework.say("Hmm")
    assert at_homework.session._state.closing.closed_reason == "callback"


def test_a_no_about_another_service_is_no_goodbye(at_homework):
    at_homework.say("Hmm")
    at_homework.session._write_between_turns(
        lambda s, rt: setattr(s.dialog, "last_question", "Ar televizija dabar veikia?")
    )
    at_homework.say("Ne.")
    assert at_homework.rule == "closing.free_reply"


def test_a_no_to_anything_else_is_the_goodbye(at_check):
    at_check.say("Taip, dabar veikia")
    at_check.session._write_between_turns(
        lambda s, rt: setattr(s.dialog, "last_question", "Ar dar kuo galiu padėti?")
    )
    at_check.say("Ne, ačiū")
    assert at_check.session._state.closing.is_complete


# --- limits, rounds and waiting on the other questions --------------------------------------------


@pytest.mark.parametrize("said", ["Taip, telefonas jau veikia", "Telefonas veikia"])
def test_the_fixed_phone_works_is_the_result(at_check, said):
    at_check.say(said)
    assert at_check.rule == "case.resolved"


def _until_the_offer(c, said):
    for _ in range(6):
        c.say(said)
        if c.rule == "case.technician_offer":
            return
    raise AssertionError(c.rules)


HELD = ["Lyg ir veikia", "Taip, veikia, bet lėtai", "Veikia pas mane"]


@pytest.mark.parametrize("said", HELD)
def test_held_results_bring_the_offer_then_a_registration(at_check, said):
    _until_the_offer(at_check, said)
    assert _open(at_check)
    for _ in range(4):  # the clarification, the check again, the limit
        at_check.say(said)
    assert at_check.rules.count("case.technician_offer") == 2
    assert "case.summary" in at_check.rules


@pytest.mark.parametrize(
    ("said", "rule"),
    [
        ("Dabar jau veikia internetas", "case.resolved"),
        ("Registruokit meistrą", "case.summary"),
        ("Pabandykim kartu", "case.verify"),
        ("Taip", "case.technician_offer"),
        ("Viso gero", "dialog.confirm_end"),
    ],
)
def test_each_answer_to_the_offer_after_held_results(at_check, said, rule):
    _until_the_offer(at_check, "Lyg ir veikia")
    at_check.say(said)
    assert at_check.rule == rule


def test_a_bare_yes_to_the_offer_is_never_the_result(at_check):
    _until_the_offer(at_check, "Lyg ir veikia")
    at_check.say("Taip")
    at_check.say("Taip")
    assert _open(at_check)


def test_after_the_offer_the_fix_ends_as_usual(at_check):
    _until_the_offer(at_check, "Lyg ir veikia")
    at_check.say("Pabandykim kartu")
    at_check.say("Taip, veikia")
    assert at_check.rule == "case.resolved"


def test_each_end_offer_round_asks_once_more(at_wifi):
    for text in ["Viso gero", "Taip", "Palaukit", "Palaukit"]:
        at_wifi.say(text)
    assert _open(at_wifi)
    at_wifi.say("Viso gero")
    assert at_wifi.say("Taip").startswith("Gerai. Ar užregistruoti")
    at_wifi.say("Hmm")
    assert _open(at_wifi)
    at_wifi.say("Hmm")
    assert at_wifi.session._state.closing.closed_reason == "declined"


def test_end_offer_rounds_are_limited(at_wifi):
    from agent.contract import limits

    for _ in range(limits.get("end_offer_rounds_max")):
        for text in ["Viso gero", "Taip", "Palaukit", "Palaukit"]:
            at_wifi.say(text)
        assert _open(at_wifi)
    for text in ["Viso gero", "Taip", "Hmm"]:
        at_wifi.say(text)
    assert at_wifi.session._state.closing.closed_reason == "declined"


def test_a_new_offer_counts_its_own_unclear_answers(offered):
    offered.say("Hmm")
    offered.say("Gerai, pabandom")
    offered.say("Negaliu, nesu namuose")
    offered.say("Registruokit meistrą")
    assert offered.rule == "case.away_offer", offered.rules
    offered.say("Hmm")
    assert offered.rule == "case.away_offer"


@pytest.fixture
def at_phone(offered):
    offered.say("Ne")
    offered.say("Gerai")
    assert offered.session._state.ticket.stage == "phone"
    return offered


def test_a_wait_keeps_the_contact_questions(at_phone):
    assert at_phone.say("Palaukit") == WAIT
    assert at_phone.say("Palaukit, paieškosiu numerio") == STILL
    assert at_phone.session._state.ticket.contact_phone is None
    at_phone.say("861234567")
    assert at_phone.rule == "ticket.phone_confirm"
    assert at_phone.say("Sekundėlę") == WAIT
    at_phone.say("Taip")
    assert at_phone.session._state.ticket.contact_phone == "861234567"
    assert at_phone.say("Palaukit, pažiūrėsiu kalendorių") == WAIT
    at_phone.say("Bet kada")
    assert at_phone.session._state.ticket.ticket_id


def test_waits_at_a_contact_question_are_capped(at_phone):
    from agent.contract import limits

    for _ in range(limits.get("step_doing_max")):
        at_phone.say("Palaukit")
        assert at_phone.rule == "dialog.wait"
    at_phone.say("Palaukit")
    assert at_phone.rule == "ticket.retry_phone"


@pytest.mark.parametrize("said", ["Taip", "Neregistruokit", "Viso gero", "O kam to reikia?"])
def test_after_the_wait_the_contact_question_reads_as_before(at_phone, said):
    at_phone.say("Palaukit")
    at_phone.say(said)
    assert at_phone.rule != "dialog.wait"


def test_a_wait_keeps_the_identification_questions(call):
    c = call("+37060012353")
    c.say("Neveikia internetas")
    for _ in range(2):
        c.say("Palaukit")
        assert c.rule == "dialog.wait"
    c.say("Taip")
    assert c.rule == "identification.caller_name"
    c.say("Palaukit")
    assert c.rule == "dialog.wait" and c.session._state.identity.caller_name is None
    c.say("Giedrius")
    assert c.session._state.identity.caller_name == "Giedrius"


def test_yes_with_a_wait_is_waited_on_at_the_address(call):
    c = call("+37060012353")
    c.say("Neveikia internetas")
    c.say("Taip, palaukit")
    assert c.rule == "dialog.wait"
    c.say("Taip")
    assert c.rule == "identification.caller_name"


@pytest.mark.parametrize(
    "said",
    [
        "Dar televizija neina visai",
        "Televizija nekrauna kanalų",
        "Dar ir televizija atsijungia nuolat",
        "Televizorius kapoja vaizdą irgi",
        "Televizijos irgi neturiu dabar",
    ],
)
def test_a_tv_fault_in_other_words_is_noted(diagnosing, said):
    c = diagnosing("router_hung")
    c.say(said)
    assert [x["type"] for x in c.session._state.intake.secondary_problems] == ["tv"]
