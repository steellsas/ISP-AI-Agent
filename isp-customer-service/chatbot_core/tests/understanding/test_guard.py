"""The guard before a one-way step (D-32): what stands, what is held and why."""

import pytest
from agent.understanding import guard
from agent.understanding.contracts import AnswerKind, Expectation
from agent.understanding.reader import read

FUNCTION = "Saugiklis prieš vienakryptį žingsnį"
PART_OF_AREA = ("solution",)

K = AnswerKind


@pytest.mark.parametrize(
    "said",
    [
        "Taip, dabar veikia",
        "Taip, palauk. Ha, jis jau veikia",
        "Palaukit. Taip, dabar veikia",
        "Gedimo nebėra, viskas susitvarkė",
        "Internetas veikia",
        "Telefone internetas veikia",
        "Jau veikia, ačiū",
        "Ne, jau veikia",
        "Internetas veikia, tik televizorius ne",
    ],
)
def test_it_works_is_taken_unasked(said):
    assert guard.not_the_result(said, asked=False) is None


@pytest.mark.parametrize("said", ["Taip", "Veikia", "Taip, veikia", "Aha, atsirado"])
def test_a_plain_yes_is_enough_when_asked(said):
    assert guard.not_the_result(said, asked=True) is None


@pytest.mark.parametrize(
    ("said", "why"),
    [
        ("Taip, palauk.", "taken_back"),
        ("Veikia, ai ne, palaukit", "taken_back"),
        ("Veikia. Ai ne, čia televizorius", "taken_back"),
        ("Veikia televizorius.", "other_thing"),
        ("Taip, rodo televizorius, veikia", "other_thing"),
        ("Veikia pas mane.", "no_thing_named"),
        ("Lyg ir veikia", "hedged"),
        ("Taip, veikia, bet lėtai", "complaint"),
        ("Puslapis atsidaro", "not_heard"),
        ("Dauko klausimu", "not_heard"),
        ("Neveikia", "says_no"),
        ("Internetas dabar veikia, ne", "says_no"),
    ],
)
def test_it_works_is_held(said, why):
    assert guard.not_the_result(said, asked=True) == why


def test_a_bare_works_nobody_asked_for_is_held():
    assert guard.not_the_result("Veikia", asked=False) == "not_asked"


@pytest.mark.parametrize(
    ("said", "answer"),
    [
        ("Registruokit meistrą", "demand"),
        ("Palaukit. Registruokit meistrą", "demand"),
        ("Taip", "yes"),
        ("Pabandom", "yes"),
        ("Ne", "no"),
        ("Nenoriu nieko spręsti", "no"),
        ("O kiek tai kainuos?", "question"),
        ("Palaukit, o kiek tai kainuos?", "question"),
        ("Palaukit", "waiting"),
        ("Taip, palaukit", "waiting"),
        ("Registruokit meistrą, palaukit", "waiting"),
        ("Dauko klausimu", "unclear"),
        ("Nežinau", "unclear"),
        ("Jonas", "unclear"),
        ("Turbūt taip", "unclear"),
        ("Taip, ai ne", "unclear"),
        ("Taip, ai ne, nenoriu", "no"),
    ],
)
def test_an_offer_in_the_fix(said, answer):
    assert guard.read_offer(said, yes=("pabandom",)) == answer


@pytest.mark.parametrize(
    ("said", "stands"),
    [
        ("Registruokit meistrą", True),
        ("Registruokit, aš palauksiu", True),
        ("Palaukit, geriau registruokit", True),
        ("Registruokit, palaukit", False),
        ("Registruokit. Ai ne", False),
    ],
)
def test_a_demand_stands_or_not(said, stands):
    assert guard.demands_ticket(said) is stands


@pytest.mark.parametrize(
    ("question", "said", "kind"),
    [
        ("end_confirm", "Taip", K.YES),
        ("end_confirm", "Taip, palaukit", K.UNCLEAR),
        ("end_confirm", "Viso gero", K.FAREWELL),
        ("end_confirm", "Palaukit, viso gero", K.FAREWELL),
        ("end_confirm", "Taip, ai ne, tęskim", K.NO),
        ("end_confirm", "Turbūt taip", K.UNCLEAR),
        ("end_confirm", "Ne, palaukit", K.NO),
        ("end_ticket_offer", "Taip", K.YES),
        ("end_ticket_offer", "Taip, palaukit", K.UNCLEAR),
        ("end_ticket_offer", "Ne, palaukit", K.UNCLEAR),
        ("end_ticket_offer", "Palaukit", K.UNCLEAR),
        ("end_ticket_offer", "Palaukit. Taip, registruokit", K.YES),
        ("end_ticket_offer", "Taip, palaukit, o kada atvažiuos?", K.QUESTION),
        ("end_ticket_offer", "Taip, ai ne, nereikia", K.NO),
        ("end_ticket_offer", "Gal galit registruoti", K.YES),
        ("closing_turn", "Viso gero", K.FAREWELL),
        ("closing_turn", "Viso gero, palaukit", K.UNCLEAR),
        ("inform_wrap", "Ne, nieko", K.NO),
        ("inform_wrap", "Ne, palaukit", K.UNCLEAR),
        ("wrap_handover", "Taip", K.YES),
        ("wrap_handover", "Taip, palauk", K.UNCLEAR),
        ("wrap_handover", "Dauko. Dauko klausimu.", K.UNCLEAR),
        ("debt_offer", "Taip, registruokit", K.YES),
        ("debt_offer", "Taip, palaukit", K.UNCLEAR),
        ("debt_offer", "Dauko. Dauko klausimu.", K.UNCLEAR),
    ],
)
def test_the_questions_that_take_a_one_way_step(question, said, kind):
    one_way = [K.YES, K.NO, K.FAREWELL, K.REFUSAL] if question != "end_confirm" else [
        K.YES, K.FAREWELL, K.REFUSAL,
    ]  # fmt: skip
    exp = Expectation(
        question_id=question, expects="yes_no", refusals=["stop"], use_llm=False,
        irreversible=one_way,
    )  # fmt: skip
    reading = read(exp, said)
    assert reading.kind == kind, reading
    assert reading.utterance == said


@pytest.mark.parametrize(
    ("said", "kind"),
    [
        ("Aš pats paskambinsiu vėliau", K.REFUSAL),
        ("Aš pats paskambinsiu vėliau, ai ne", K.UNCLEAR),
        ("Aš pats paskambinsiu vėliau. Palaukit", K.UNCLEAR),
    ],
)
def test_the_call_back_ends_the_call_only_when_it_stands(said, kind):
    exp = Expectation(
        question_id="ticket_phone",
        expects="yes_no_or_value",
        value_type="phone",
        refusals=["no_ticket", "keep_solving", "call_back"],
        use_llm=False,
    )
    assert read(exp, said).kind == kind


def test_a_question_that_takes_no_one_way_step_is_not_guarded():
    exp = Expectation(question_id="end_confirm", expects="yes_no", use_llm=False)
    assert read(exp, "Taip, palaukit").kind == K.YES


@pytest.mark.parametrize(
    ("said", "waits"),
    [
        ("Palaukit", ""),
        ("Einu žiūrėt", None),
        ("Galiu palaukti", None),
        ("Gerai, palauksiu", None),
        ("Laukiu meistro", None),
        ("Nelaukit", None),
        ("Palauk… veikia", "veikia"),
        ("Taip, minutėlę", ""),
        ("Taip, tuoj", ""),
        ("Ar galit truputį palaukti?", ""),
        ("Registruokit, negaliu palaukti", None),
        ("Registruokit, reikės palaukti, supratau", None),
        ("Taip, registruokit, tuoj išeinu", None),
        ("Registruokit, tai užtruks minutėlę", None),
    ],
)
def test_who_waits_for_whom(said, waits):
    from agent.perceive.detectors import asks_us_to_wait

    assert asks_us_to_wait(said) == waits


@pytest.mark.parametrize(
    ("said", "found"),
    [
        ("Dega. Ai ne, čia televizorius", ("Dega", "čia televizorius")),
        ("Įkištas, apsirikau", ("Įkištas", "")),
        ("Ne, viskas gerai", None),
        ("Ai ne, nedega", None),
        ("Lai neveikia", None),
        ("Taip", None),
    ],
)
def test_a_correction_needs_something_to_correct(said, found):
    from agent.perceive.detectors import correction

    assert correction(said) == found


@pytest.mark.parametrize(
    ("said", "rest"),
    [
        ("Aš dar neprie jų, prie routerą.", ""),
        ("Dar ne prie jo. Jau priėjau, dega", "Jau priėjau, dega"),
        ("Aš prie jo", None),
        ("Ne prie routerio problema", None),
    ],
)
def test_not_there_yet(said, rest):
    from agent.perceive.detectors import not_there_yet

    assert not_there_yet(said) == rest


@pytest.mark.parametrize(
    "said",
    [
        "Taip, registruokit, tuoj išeinu",
        "Registruokit, negaliu palaukti",
        "Registruokit, aš tuoj išvažiuoju",
    ],
)
def test_hurry_is_no_request_to_wait(said):
    assert guard.demands_ticket(said) and guard.read_offer(said) == "demand"


def test_a_goodbye_with_soon_in_it_is_the_goodbye():
    exp = Expectation(
        question_id="closing_turn", expects="open", use_llm=False, irreversible=[K.FAREWELL]
    )
    assert read(exp, "Viso gero, tuoj pabandysiu").kind == K.FAREWELL


@pytest.mark.parametrize(
    ("said", "waits"),
    [
        ("Palaukit", True),
        ("Palaukit, paieškosiu numerio", True),
        ("Palaukit, nežinau numerio", False),
        ("Palaukit, o kur žiūrėti?", False),
        ("Palaukit, 861234567", False),
        ("Negaliu palaukti", False),
    ],
)
def test_only_a_wait_that_answers_nothing_is_waited_on(said, waits):
    assert guard.waits(said) == waits


PHONE = ("telefon", "planšet")


@pytest.mark.parametrize(
    ("said", "why"),
    [
        ("Taip, telefonas jau veikia", None),
        ("Telefonas veikia", None),
        ("Kompiuteris veikia", "other_thing"),
        ("Veikia televizorius", "other_thing"),
        ("Telefonas veikia, bet lėtai", "complaint"),
    ],
)
def test_the_device_being_fixed_is_the_result(said, why):
    assert guard.not_the_result(said, asked=True, fixing=PHONE) == why


def test_the_device_being_fixed_unasked_still_needs_a_change():
    assert guard.not_the_result("Telefonas veikia", asked=False, fixing=PHONE) == "not_asked"
    assert guard.not_the_result("Telefonas veikia", asked=True) == "other_thing"
