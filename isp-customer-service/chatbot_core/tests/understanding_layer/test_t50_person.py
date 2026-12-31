"""T50: a request for a person or a technician (contract 6.8).

The agent asks once why, says a colleague can call the next working day, and the caller chooses.
Every answer kind is tested for both questions, with the turn after it.
"""

import pytest
from agent.understanding import aside

FUNCTION = "Žmogaus ir meistro prašymas (T50)"

WHY = "Kodėl norėtumėte kalbėti su žmogumi?"
WHY_TECHNICIAN = "Kad žinotume, ką jam perduoti – kam jo reikia?"
CHOICE = "Tęsiame kartu dabar, ar registruoti, kad paskambintų kolega?"
CHOICE_KNOWN = "Tęsiame kartu dabar, ar registruoti skambutį?"
CHOICE_UNCLEAR = "Kad tiksliai suprasčiau – tęsiame kartu, ar registruoti kolegos skambutį?"
REGISTERING = "Gerai, užregistruosiu, kad kolega jums paskambintų artimiausią darbo dieną."
NEED_ADDRESS = "Kad kolega galėtų paskambinti, turiu rasti jūsų sutartį."


# --- the reader --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "wants"),
    [
        ("Sujunkit su žmogumi", True),
        ("Ar galite sujungti su operatoriumi?", True),
        ("Noriu pakalbėti su žmogumi", True),
        ("Man reikia gyvo žmogaus", True),
        ("Noriu, kad man kas nors paskambintų", True),
        ("Su robotu nekalbėsiu", True),
        ("Sujunkit", True),
        ("Ne su žmogumi", False),
        ("Nereikia žmogaus", False),
        ("Kalbėjau su žmogumi", False),
        ("Ar žmogus atvažiuos?", False),
        ("Sujungiau laidą", False),
        ("Perjunkit laidą", False),
        ("Nesujunkite su žmogumi", False),
        ("Žmogus sakė, kad veiks", False),
        ("Robotas siurblys neveikia", False),
        ("Ištraukiau laidą", False),
    ],
    ids=str,
)
def test_who_asks_for_a_person(said, wants):
    assert aside.wants_person(said) is wants


@pytest.mark.parametrize(
    ("said", "rest", "kinds", "why"),
    [
        ("Taip. Sujunkit su žmogumi", "Taip.", ["person"], False),
        ("Aš noriu, kad paskambintų žmogus", "", ["person"], False),
        ("Sujunkit su žmogumi, nes nesuprantu", "", ["person"], True),
        ("Nedega. Su robotu nekalbėsiu, noriu žmogaus", "Nedega.", ["person"], True),
        ("Užregistruokit meistrą", "", ["technician"], False),
        ("Registruokit gedimą", "Registruokit gedimą", [], False),
        ("Meistro nereikia", "Meistro nereikia", [], False),
    ],
    ids=str,
)
def test_the_request_leaves_the_answer(said, rest, kinds, why):
    left, asides = aside.split(said, ("person", "technician"))
    assert (left, [a.kind for a in asides]) == (rest, kinds)
    assert any(a.value for a in asides) is why


def test_a_request_the_engine_does_not_take_stays_in_the_turn():
    assert aside.split("Taip. Sujunkit su žmogumi") == ("Taip. Sujunkit su žmogumi", [])


# --- „Kodėl norėtumėte kalbėti su žmogumi?" ------------------------------------------------------


@pytest.fixture
def asked_why(diagnosing):
    """At the unplug step; the caller asked for a person and the agent asked why."""
    c = diagnosing("router_hung")
    for said in ("Gerai", "Taip"):
        c.say(said)
    assert c.say("Sujunkit su žmogumi").endswith(WHY)
    assert c.rule == "person.why"
    return c


def _registered(c, reason="zmogaus_prasymas"):
    assert c.rule == "person.register"
    assert c.state.ticket.stage == "phone" and c.state.ticket.reason == reason


def _fix_goes_on(c):
    assert not c.state.dialog.person.stage and c.state.ticket.stage is None
    c.say("Ištraukiau")
    assert c.rule == "case.reboot"


def test_the_answer_in_the_same_sentence_counts(diagnosing):
    c = diagnosing("no_mac_observed")
    c.say("Gerai")
    reply = c.say("Taip. Sujunkit su žmogumi")
    assert reply.endswith(WHY) and c.state.case.facts["reachable"] == "yes"
    c.say("Tęsiam")
    assert c.rule == "case.check_lights"


def test_a_reason_goes_to_the_choice_and_onto_the_ticket(asked_why):
    c = asked_why
    assert c.say("Nesuprantu, ką jūs sakot").endswith(CHOICE)
    assert c.say("Registruokit").startswith(REGISTERING)
    _registered(c)
    c.say("Taip")
    assert c.state.ticket.ticket_id and c.state.ticket.ticket_type == "call_unfinished"
    details = c.of("tool_call")[-1]
    assert "Nesuprantu, ką jūs sakot" in str(details)


@pytest.mark.parametrize("said", ["Sujunkit su žmogumi", "Registruokit", "Noriu su žmogumi"])
def test_asking_again_registers(asked_why, said):
    asked_why.say(said)
    _registered(asked_why)


@pytest.mark.parametrize("said", ["Tęskim", "Gerai, tęsiam kartu", "Pabandom"])
def test_going_on_returns_to_the_step(asked_why, said):
    asked_why.say(said)
    assert asked_why.rule == "case.unplug"
    _fix_goes_on(asked_why)


@pytest.mark.parametrize("said", ["Ne", "Nesakysiu", "Taip", "Nesvarbu", "Mhm"])
def test_no_reason_is_not_asked_for_again(asked_why, said):
    assert asked_why.say(said) == CHOICE_UNCLEAR
    asked_why.say("Tęsiam")
    _fix_goes_on(asked_why)


def test_a_question_keeps_ours_out(asked_why):
    c = asked_why
    c.say("O kas per įmonė jūs?")
    assert c.rule == "dialog.question_passthrough" and c.state.dialog.person.stage == "why"
    c.say("Registruokit")
    _registered(c)


def test_when_the_colleague_calls_is_answered_by_the_engine(asked_why):
    assert "artimiausią darbo dieną" in asked_why.say("O kada paskambinsit?")
    asked_why.say("Tęsiam")
    _fix_goes_on(asked_why)


def test_questions_have_a_cap(asked_why):
    c = asked_why
    for _ in range(2):
        c.say("O kas per įmonė jūs?")
    assert c.say("O kas per įmonė jūs?") == CHOICE_UNCLEAR


def test_wait_keeps_the_question(asked_why):
    c = asked_why
    assert c.say("Palaukit") == "Gerai, palauksiu."
    assert c.state.dialog.person.stage == "why"
    assert c.say("Nesuprantu, ką jūs sakot").endswith(CHOICE)


def test_the_robot_question_keeps_ours(asked_why):
    c = asked_why
    assert c.say("Tu robotas?") == f"Taip, esu dirbtinis intelektas. {WHY}"
    c.say("Registruokit")
    _registered(c)


def test_a_done_step_goes_on(asked_why):
    asked_why.say("Ištraukiau laidą")
    assert asked_why.rule == "case.reboot" and not asked_why.state.dialog.person.stage


def test_a_goodbye_closes_it(asked_why):
    c = asked_why
    c.say("Viso gero")
    assert c.rule == "dialog.confirm_end" and not c.state.dialog.person.stage
    c.say("Ne, tęskim")
    _fix_goes_on(c)


def test_it_works_closes_it(asked_why):
    c = asked_why
    c.say("Jau veikia internetas")
    assert not c.state.dialog.person.stage and c.state.ticket.stage is None
    assert c.rule.startswith("case.")


def test_a_hang_up_registers_the_unfinished_call(asked_why):
    asked_why.session.end_session("hangup")
    assert asked_why.state.ticket.reason == "nebaigtas"


# --- „Tęsiame kartu, ar registruoti?" ------------------------------------------------------------


@pytest.fixture
def asked_choice(diagnosing):
    c = diagnosing("router_hung")
    for said in ("Gerai", "Taip"):
        c.say(said)
    assert c.say("Su robotu nekalbėsiu").endswith(CHOICE_KNOWN)
    assert c.rule == "person.choice"
    return c


@pytest.mark.parametrize(
    "said", ["Registruokit", "Tegul paskambina", "Sujunkit su žmogumi", "Ne, registruokit"]
)
def test_the_registration_is_chosen(asked_choice, said):
    asked_choice.say(said)
    _registered(asked_choice)


@pytest.mark.parametrize("said", ["Tęsiam", "Neregistruokit", "Pabandom kartu"])
def test_the_fix_is_chosen(asked_choice, said):
    asked_choice.say(said)
    assert asked_choice.rule == "case.unplug"
    _fix_goes_on(asked_choice)


@pytest.mark.parametrize(
    "said", ["Taip", "Ne", "Gerai", "Nežinau", "Tęsiam, o paskui registruokit"]
)
def test_an_unclear_choice_registers_nothing(asked_choice, said):
    c = asked_choice
    assert c.say(said) == CHOICE_UNCLEAR
    c.say(said)
    assert c.rule == "case.unplug"
    _fix_goes_on(c)


def test_wait_a_question_and_a_goodbye_at_the_choice(asked_choice):
    c = asked_choice
    assert c.say("Registruokit… palaukit") != REGISTERING
    assert c.state.ticket.stage is None
    c.say("O kas per įmonė jūs?")
    assert c.state.dialog.person.stage == "choice"
    c.say("Viso gero")
    assert c.rule == "dialog.confirm_end" and not c.state.dialog.person.stage


def test_the_second_request_of_the_call_registers(asked_choice):
    c = asked_choice
    c.say("Tęsiam")
    c.say("Ištraukiau")
    c.say("Sujunkit su žmogumi")
    _registered(c)


def test_back_to_the_fix_from_the_contacts_leaves_no_request_behind(asked_choice):
    c = asked_choice
    c.say("Registruokit")
    c.say("Ne, neregistruokit, pabandom kartu")
    assert c.state.ticket.stage is None
    assert c.state.ticket.reason is None and c.state.ticket.request_type is None


# --- a technician ---------------------------------------------------------------------------------


def test_what_the_technician_is_for_then_the_one_offer(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    assert c.say("Užregistruokit meistrą").endswith(WHY_TECHNICIAN)
    c.say("Nes neturiu laiko")
    assert c.rule == "case.phone_work_offer"
    c.say("Registruokit")
    assert c.rule == "case.summary"


def test_the_technician_asked_for_again_is_registered(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    c.say("Užregistruokit meistrą")
    c.say("Ne, tiesiog registruokit")
    assert c.rule == "case.summary"
    c.say("Gerai")
    assert c.state.ticket.stage == "phone" and c.state.ticket.reason == "klientas_praso"


def test_a_reason_said_with_the_request_skips_the_question(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    c.say("Užregistruokit meistrą, nenoriu pats krapštytis")
    assert c.rule == "case.phone_work_offer"


def test_the_technician_before_a_fault_is_found(diagnosing):
    """#191: asked for twice, answered with the device question."""
    c = diagnosing("healthy_to_router")
    c.say("Gerai")
    assert c.say("Užregistruokit meistrą").endswith(WHY_TECHNICIAN)
    assert "ar registruoti meistrą?" in c.say("Neveikia nieko")
    c.say("Registruokit")
    _registered(c, "klientas_praso")
    c.say("Taip")
    c.say("Bet kada")
    assert c.state.ticket.ticket_id


# --- before the identification, at the contacts, at the goodbye ----------------------------------


def test_unidentified_hears_what_is_needed_and_is_asked_why_later(call):
    c = call("+37060012353")
    assert c.say("Neveikia internetas, sujunkit su žmogumi").startswith(
        f"Sujungti su žmogumi negaliu. {NEED_ADDRESS}"
    )
    assert c.rule == "identify.offer"
    for said in ("Taip", "Tomas", "Taip"):
        c.say(said)
        assert WHY not in c.replies[-1]
    reply = c.say("Taip, vyro vardu")
    assert reply.endswith(WHY) and c.state.dialog.person.due == ""


def test_unidentified_and_asking_again_ends_with_a_note(call):
    c = call("+37060012353")
    c.say("Neveikia internetas")
    assert NEED_ADDRESS in c.say("Sujunkit su žmogumi")
    assert "Užsirašiau jūsų numerį" in c.say("Sujunkit su žmogumi")
    assert c.state.closing.is_complete and c.state.ticket.ticket_id is None
    assert c.state.closing.unidentified_reason == "callback_requested"


def test_unidentified_with_a_hidden_number_is_promised_no_call(call):
    c = call("unknown")
    c.say("Neveikia internetas")
    c.say("Sujunkit su žmogumi")
    assert "paskambinti negalėsime" in c.say("Sujunkit su žmogumi")
    assert c.state.closing.is_complete and c.state.closing.unidentified_reason is None


def test_an_address_after_the_request_goes_on(call):
    c = call("+37060012353")
    c.say("Neveikia internetas")
    c.say("Sujunkit su žmogumi")
    c.say("Taip")
    assert c.state.identity.customer_id and not c.state.closing.is_complete


def test_a_person_while_the_name_is_asked(call):
    c = call("+37060012353")
    c.say("Neveikia internetas")
    c.say("Taip")
    for _ in range(2):
        reply = c.say("Sujunkit su žmogumi")
        assert reply.startswith("Sujungti su žmogumi negaliu. ") and reply.endswith("vardas?")
        assert not c.state.closing.is_complete


def test_a_person_while_the_contacts_are_asked(asked_choice):
    c = asked_choice
    c.say("Registruokit")
    reply = c.say("Sujunkit su žmogumi")
    assert reply == (
        "Sujungti negaliu – kolega jums paskambins, tam ir registruoju. "
        "Ar tiks numeris, iš kurio skambinate?"
    )
    c.say("Taip")
    assert c.state.ticket.ticket_id


def test_a_change_of_address_asks_why_about_the_new_one(asked_why):
    from agent.decide.rules.identification import reopen_identification

    state, rt = asked_why.state, asked_why.session._runtime
    reopen_identification(state, rt, "Ne, skambinu dėl kito adreso")
    assert state.dialog.person.stage == "" and state.dialog.person.due == "person"
    reopen_identification(state, rt, "Ne, vis dėlto dėl pirmo")
    assert state.dialog.person.stage == "" and state.dialog.person.due == "person"


def test_a_reopened_call_starts_without_the_question(asked_why):
    from agent.closing import close_call, reopen_call

    state, rt = asked_why.state, asked_why.session._runtime
    close_call(state, rt, "resolved")
    reopen_call(state, rt, "still_down")
    assert state.dialog.person.stage == ""
