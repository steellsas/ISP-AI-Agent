"""T50: „persikrausčiau", „kraustysiuos" and „neturiu kito laido" (#178, contract 2.1)."""

import pytest
from agent.understanding import aside

FUNCTION = "Persikraustymas ir „neturiu kito“ (T50)"

REQUESTS = (aside.MOVED, aside.MOVING)
MOVED = "Užsirašiau, kad persikraustėte."
MOVING = "Užsirašiau, kad kraustysitės."


@pytest.mark.parametrize(
    ("said", "kind", "rest"),
    [
        ("Persikrausčiau", aside.MOVED, ""),
        ("Mes ką tik persikraustėme į naują butą", aside.MOVED, ""),
        ("Persikrausčiau prieš 2 savaites", aside.MOVED, ""),
        ("Persikrausčiau ir neveikia internetas", aside.MOVED, "neveikia internetas"),
        ("Taip, bet kraustysiuos", aside.MOVING, "Taip"),
        ("Kitą savaitę kraustomės", aside.MOVING, ""),
        (
            "bet latai veikia. Aš galvoju, krausitis kitą mėnesį į namą.",
            aside.MOVING,
            "bet latai veikia.",
        ),
        ("Aš galvoju kraustytis kitą mėnesį į namą.", aside.MOVING, ""),
        (
            "Taip taip, dar ar jūs žygistravojate, kad aš persikraustu žadu į namą?",
            aside.MOVING,
            "Taip taip",
        ),
    ],
)
def test_a_move(said, kind, rest):
    left, asides = aside.split(said, REQUESTS)
    assert [a.kind for a in asides] == [kind] and left == rest


@pytest.mark.parametrize(
    "said",
    [
        "Nesikraustau",
        "Kiek kainuoja persikraustyti?",
        "Ar reikia ką nors daryti, jei žadu kraustytis?",
        "Kaimynas persikraustė",
        "Persikrausčiau į Dainų 5",
        "Persikrausčiau į Dainų gatvę",
        "Dingo, kai persikrausčiau",
        "Nuo tada, kai persikraustėme",
        "O jei persikraustysiu?",
        "Jei kraustysiuos, ar veiks",
    ],
)
def test_no_move(said):
    assert aside.split(said, REQUESTS) == (said, [])


@pytest.fixture
def mid_fix(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    assert c.state.case.awaiting == "reachable"
    return c


def test_moved_is_what_it_came_after(mid_fix):
    c = mid_fix
    said = c.say("Persikrausčiau")
    assert said.startswith(MOVED) and said.endswith("Ar galite dabar prieiti prie routerio?")
    assert c.state.intake.anamnesis_trigger == "moving"
    assert c.state.case.awaiting == "reachable"
    c.say("Taip")
    assert c.rule == "case.unplug"


def test_moved_and_it_still_fails(mid_fix):
    assert mid_fix.say("Persikrausčiau, nuo tada neveikia").startswith(MOVED)
    assert mid_fix.state.intake.anamnesis_trigger == "moving"


def test_moving_goes_on_the_ticket_and_the_answer_is_read(mid_fix):
    c = mid_fix
    assert c.say("Taip, bet kraustysiuos").startswith(MOVING)
    assert c.rule == "case.unplug"
    c.say("Kitą savaitę kraustomės")
    moves = [x for x in c.state.intake.secondary_problems if x["type"] == "relocation"]
    assert len(moves) == 1 and moves[0]["text"] == "bet kraustysiuos"


def test_both_reach_the_ticket(diagnosing):
    c = diagnosing("healthy_to_router")
    for said in (
        "Gerai",
        "Persikrausčiau",
        "Kitą mėnesį vėl kraustysiuos",
        "Registruokit meistrą",
        "Neturiu laiko",
        "Registruokit",
        "Tiks",
        "Bet kada",
    ):
        c.say(said)
    from agent.tools import get_db

    with get_db().cursor() as cur:
        cur.execute("SELECT details FROM tickets WHERE ticket_id = ?", (c.state.ticket.ticket_id,))
        ticket = dict(cur.fetchone())["details"]
    assert "kraustymasis" in ticket and "vėl kraustysiuos" in ticket


def test_a_move_with_no_fault_named_stays_in_the_turn(call):
    from agent.decide.rules import moving_note

    state = call("").state
    state.intake.problem_type = None
    assert moving_note.takes(state, "Kraustysiuos, noriu perkelti sutartį") == ()
    assert moving_note.takes(state, "Persikrausčiau, neveikia internetas") == REQUESTS
    state.intake.problem_type = "relocation"
    assert moving_note.takes(state, "Kraustysiuos") == ()


# --- „neturiu kito" ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "said", ["Neturiu kito laido", "Daugiau neturiu laiko", "Tik vienas laidas"]
)
def test_something_else_they_have_none_of(mid_fix, said):
    mid_fix.say(said)
    assert "fail_scope" not in mid_fix.state.case.facts


@pytest.mark.parametrize("said", ["Neturiu kito laido", "Kompiuteryje, neturiu kito laido"])
def test_nor_at_the_question_which_device(diagnosing, said):
    c = diagnosing("healthy_to_router")
    c.say("Gerai")
    assert c.state.case.awaiting == "fail_device"
    c.say(said)
    assert c.state.case.facts.get("fail_scope") != "single"


@pytest.mark.parametrize("said", ["Neturiu kito telefono", "Kitų įrenginių neturiu"])
def test_a_device_named_tells_it_out_of_turn(diagnosing, said):
    c = diagnosing("healthy_to_router")
    c.say("Gerai")
    c.say(said)
    assert c.state.case.facts.get("fail_scope") == "single"


def test_asked_about_the_others_it_needs_no_device(diagnosing):
    c = diagnosing("healthy_to_router")
    for said in ("Gerai", "Telefone"):
        c.say(said)
    assert c.state.case.awaiting == "fail_scope"
    c.say("Neturiu kito")
    assert c.state.case.facts.get("fail_scope") == "single"
