"""T50: the number and the hours said before they are asked for (#185, contract 6.7)."""

import pytest
from agent.understanding import aside
from agent.understanding.rules.ticket import clear_hours

FUNCTION = "Įsimintas numeris ir laikas (T50)"

OTHER = "868321007"
READ_BACK = f"Užrašiau {OTHER} — ar teisingai?"
WHICH = "Minėjote kitą numerį – kokiu numeriu jums skambinti?"
HOURS_NOTED = "Laiką užsirašiau. O ar tiks numeris, iš kurio skambinate?"


# --- what is and what is not a number to call ----------------------------------------------------


@pytest.mark.parametrize(
    ("said", "number", "rest"),
    [
        ("Skambinkite kitu numeriu 868321007", OTHER, ""),
        ("Taip, skambinkite kitu numeriu 868321007", OTHER, "Taip"),
        ("Skambinkite kitu numeriu. 868321007", OTHER, ""),
        ("Registruokit kitu numeriu 868321007", OTHER, "Registruokit"),
        ("Skambinkit po 17 valandos numeriu +370 683 21007", "+37068321007", ""),
        ("Paskambinkit kitu numeriu", "", ""),
        ("Skambinkite kitu numeriu 868, 321, 007", OTHER, ""),
        ("Skambinkite numeriu 868, 321, 007. Ištraukiau", OTHER, "Ištraukiau"),
        (
            "Skambinkite kitu numeriu, aštuoni, šeši, aštuoni, trys, du, vienas, nulis, nulis, "
            "septyni",
            OTHER,
            "",
        ),
        ("Dainų 5 skambinkit numeriu 868321007", OTHER, "Dainų 5"),
        ("Dainų 60-7 skambinkit numeriu 868321007", OTHER, "Dainų 60-7"),
        ("Skambinkite numeriu 868321007, 5 butas", OTHER, "5 butas"),
    ],
)
def test_a_number_to_call(said, number, rest):
    left, asides = aside.split(said, (aside.NUMBER,))
    assert [(a.kind, a.value) for a in asides] == [(aside.NUMBER, number)] and left == rest


@pytest.mark.parametrize(
    "said",
    [
        "Butas 5",
        "Dainų 60-7",
        "AB-10104",
        "po 17 valandos",
        "18:30",
        "2026 12 31",
        "Skambinkit 2026 12 31",
        "Skola 123456 eurai",
        "Neskambinkite numeriu 868321007",
        "Kokiu numeriu skambinsit?",
        "Sutarties numeris 868321007",
        "Skambinau kitu numeriu 868321007",
    ],
)
def test_no_number_to_call(said):
    assert aside.split(said, (aside.NUMBER,)) == (said, [])


@pytest.mark.parametrize(
    ("said", "hours"),
    [
        ("Bet kada", "bet kada"),
        ("Bet kada?", "bet kada"),
        ("Po 17 valandos", "po 17 val."),
        ("Taip, po penkių", "po 5 val."),
        ("Nuo 9 iki 12", "nuo 9 iki 12 val."),
        ("18:30", "apie 18 val."),
        ("868321007 po 17", "po 17 val."),
        ("Butas 5", ""),
        ("Penktas butas", ""),
        ("Dainų 60-7", ""),
        ("60-7", ""),
        ("5", ""),
        ("Vakar nuo 18:30", ""),
        ("Kada skambinsit?", ""),
        ("Neveikia nuo ryto", ""),
        ("Taip", ""),
    ],
)
def test_the_time_said_where_it_was_not_asked(said, hours):
    assert clear_hours(said) == hours


# --- noted in the middle of the fix --------------------------------------------------------------


@pytest.fixture
def noted(diagnosing):
    c = diagnosing("healthy_to_router")
    c.say("Gerai")
    assert c.say(f"Skambinkite kitu numeriu {OTHER}").startswith("Užsirašiau numerį. ")
    assert c.state.ticket.noted.phone == OTHER and c.state.ticket.stage is None
    return c


def _register(c):
    for said in ("Registruokit meistrą", "Neturiu laiko", "Registruokit"):
        c.say(said)
    assert c.state.ticket.stage == "phone"
    return c.replies[-1]


def _done(c, phone, hours):
    assert c.state.ticket.ticket_id
    assert (c.state.ticket.contact_phone, c.state.ticket.contact_hours) == (phone, hours)
    noted = c.state.ticket.noted
    assert not (noted.phone or noted.other or noted.hours)


def test_the_noted_number_is_read_back_not_asked(noted):
    c = noted
    assert _register(c).endswith(READ_BACK)
    c.say("Taip")
    c.say("Bet kada")
    _done(c, OTHER, "bet kada")


def test_with_its_hours_nothing_is_asked_again(diagnosing):
    c = diagnosing("healthy_to_router")
    c.say("Gerai")
    c.say(f"Skambinkite numeriu {OTHER} po 17 valandos")
    _register(c)
    c.say("Taip")
    _done(c, OTHER, "po 17 val.")


def test_the_step_answer_in_the_same_sentence(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    assert c.say(f"Taip, skambinkite kitu numeriu {OTHER}").startswith("Užsirašiau numerį. ")
    assert c.rule == "case.unplug"


def test_the_latest_number_stands(noted):
    c = noted
    c.say("Ne, skambinkite numeriu 868321008")
    assert "868321008" in _register(c)


def test_a_denied_number_is_dropped(noted):
    c = noted
    _register(c)
    c.say("Ne")
    assert c.rule == "ticket.phone_reask"
    c.say("Tiks šis")
    c.say("Bet kada")
    _done(c, c.state.identity.caller_phone, "bet kada")


def test_the_registration_given_up_keeps_the_number(noted):
    c = noted
    _register(c)
    c.say("Ne, neregistruokit, pabandom kartu")
    assert c.state.ticket.stage is None and c.state.ticket.noted.phone == OTHER


@pytest.mark.parametrize("said", ["Palaukit", "O kiek tai kainuos?", "Hmm"])
def test_other_answers_keep_the_read_back(noted, said):
    c = noted
    _register(c)
    c.say(said)
    assert c.state.ticket.context.phone_pending == OTHER


def test_a_goodbye_takes_the_noted_number(noted):
    c = noted
    _register(c)
    c.say("Viso gero")
    assert c.state.ticket.ticket_id and c.state.ticket.contact_phone == OTHER


def test_a_hang_up_at_the_read_back_registers_with_it(noted):
    _register(noted)
    noted.session.end_session("hangup")
    assert noted.state.ticket.contact_phone == OTHER


def test_a_hang_up_mid_fix_registers_with_the_noted_contacts(diagnosing):
    c = diagnosing("router_hung")
    for said in ("Gerai", f"Taip, skambinkite numeriu {OTHER} po 17 valandos"):
        c.say(said)
    c.session.end_session("hangup")
    assert c.state.ticket.reason == "nebaigtas" and c.state.ticket.contact_phone == OTHER


def _reopened_at(c, *sentences):
    from agent.decide.rules import contact_note
    from agent.decide.rules.identification import reopen_identification

    for said in sentences:
        c.state.intake.heard_utterances.append(said)
        c.state.turn.asides = [a.model_dump() for a in aside.split(said, (aside.NUMBER,))[1]]
        contact_note.note(c.state, c.session._runtime)
        reopen_identification(c.state, c.session._runtime, said)
    return c.state.ticket.noted


@pytest.mark.parametrize(
    "sentences",
    [
        ["Ne, skambinu dėl Dainų 5"],
        ["Ne, skambinu dėl Dainų 5", "Ne, dėl Vilniaus 7"],
        ["Ne, skambinu dėl Dainų 5", "Ne, vis dėlto dėl pirmo adreso"],
    ],
)
def test_another_address_drops_the_number(noted, sentences):
    assert _reopened_at(noted, *sentences).phone is None


def test_another_address_in_the_dialogue_drops_the_number(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    c.say(f"Skambinkite numeriu {OTHER} po 17 valandos")
    assert c.state.ticket.noted.phone == OTHER
    c.say("Ne, skambinu dėl Dainų 5")
    c.say("Taip")
    noted = c.state.ticket.noted
    assert c.state.identity.customer_id is None and not (noted.phone or noted.hours)


def test_the_number_beside_the_new_address_stays(noted):
    said = "Ne, skambinu dėl Dainų 5, skambinkite numeriu 868321008"
    assert _reopened_at(noted, said).phone == "868321008"


def test_a_call_reopened_after_solved_starts_without_it(noted):
    from agent.closing import close_call, reopen_call

    state, rt = noted.state, noted.session._runtime
    close_call(state, rt, "resolved")
    state.intake.heard_utterances.append("Vis tiek neveikia")
    reopen_call(state, rt, "still_down")
    assert state.ticket.noted.phone is None


def test_another_number_without_the_digits(diagnosing):
    c = diagnosing("healthy_to_router")
    c.say("Gerai")
    c.say("Paskambinkit kitu numeriu")
    assert _register(c).endswith(WHICH)
    c.say(OTHER)
    assert c.replies[-1] == READ_BACK


# --- at the number question -----------------------------------------------------------------------


@pytest.fixture
def at_phone(diagnosing):
    c = diagnosing("healthy_to_router")
    c.say("Gerai")
    assert _register(c).endswith("Ar tiks numeris, iš kurio skambinate?")
    return c


def test_the_hours_said_to_the_number_question(at_phone):
    c = at_phone
    assert c.say("Bet kada") == HOURS_NOTED
    c.say("Tiks")
    _done(c, c.state.identity.caller_phone, "bet kada")


def test_the_hours_with_a_yes(at_phone):
    at_phone.say("Taip, po 17 valandos")
    _done(at_phone, at_phone.state.identity.caller_phone, "po 17 val.")


def test_the_hours_changed_at_the_read_back(at_phone):
    c = at_phone
    assert c.say(f"{OTHER} po 17") == READ_BACK
    c.say("Taip, bet geriau po 18")
    _done(c, OTHER, "po 18 val.")


def test_only_hours_again_is_an_unclear_number(at_phone):
    c = at_phone
    c.say("Bet kada")
    c.say("Po 17")
    assert c.rule == "ticket.retry_phone"
    c.say("Tiks")
    _done(c, c.state.identity.caller_phone, "po 17 val.")


def test_another_number_asked_which(at_phone):
    c = at_phone
    assert c.say("Ne, kitu numeriu") == WHICH
    c.say(OTHER)
    assert c.replies[-1] == READ_BACK


@pytest.fixture
def offered(at_phone):
    c = at_phone
    for said in ("Obuolys", "Kriaušė"):
        c.say(said)
    own = c.state.identity.caller_phone
    assert c.replies[-1].startswith("Skambinsime numeriu") and c.replies[-1].endswith("ar tinka?")
    assert c.state.ticket.contact_phone is None and own
    return c


def test_the_number_we_will_call_is_agreed(offered):
    offered.say("Tinka")
    assert offered.state.ticket.contact_phone == offered.state.identity.caller_phone
    assert offered.rule == "ticket.ask_hours" or offered.state.ticket.stage == "hours"


def test_the_number_we_will_call_is_refused(offered):
    offered.say("Ne")
    assert offered.rule == "ticket.phone_reask"
    offered.say(OTHER)
    assert offered.replies[-1] == READ_BACK


def test_another_number_instead_of_ours(offered):
    offered.say(OTHER)
    assert offered.replies[-1] == READ_BACK


@pytest.mark.parametrize("said", ["Palaukit", "O kiek tai kainuos?"])
def test_a_wait_or_a_question_keeps_ours_out(offered, said):
    offered.say(said)
    assert offered.state.ticket.stage == "phone" and not offered.state.ticket.contact_phone


def test_two_more_unclear_answers_take_ours(offered):
    c = offered
    c.say("Obuolys")
    assert c.replies[-1].startswith("Skambinsime numeriu")
    c.say("Kriaušė")
    assert c.state.ticket.contact_phone == c.state.identity.caller_phone


def test_a_goodbye_takes_ours(offered):
    offered.say("Viso gero")
    assert offered.state.ticket.ticket_id


@pytest.mark.parametrize(
    ("said", "other", "turned_down"),
    [
        ("Kitu numeriu nereikia", False, True),
        ("Ne kitu numeriu, šituo", False, True),
        ("Nenoriu kitu numeriu", False, True),
        ("Ne, kitu numeriu", True, False),
        ("Ne šiuo, kitu telefonu", True, False),
        ("Nenoriu šituo, kitu numeriu", True, False),
        ("Nereikia, kitu numeriu", True, False),
        ("Kokiu kitu numeriu?", False, False),
    ],
)
def test_who_wants_another_number(said, other, turned_down):
    from agent.understanding.rules.ticket import other_number, turns_down_other

    assert (other_number(said), turns_down_other(said)) == (other, turned_down)


@pytest.mark.parametrize("said", ["Kitu numeriu nereikia", "Ne kitu numeriu, šituo"])
def test_no_other_number_takes_ours(at_phone, said):
    at_phone.say(said)
    assert at_phone.state.ticket.contact_phone == at_phone.state.identity.caller_phone
    at_phone.say("Bet kada")
    _done(at_phone, at_phone.state.identity.caller_phone, "bet kada")


def test_a_yes_with_any_time(at_phone):
    at_phone.say("Taip, bet kada")
    _done(at_phone, at_phone.state.identity.caller_phone, "bet kada")


def test_a_yes_with_a_time_that_does_not_suit(at_phone):
    at_phone.say("Tiks, tik ne vakare")
    assert at_phone.state.ticket.contact_phone == at_phone.state.identity.caller_phone
