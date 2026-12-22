"""Fewer needless turns (T41): the holder's exact name is not read back (K8, #136), a confirmed
address is not repeated (#137), „25, 45" is a house and a flat (#158), a technician and the time are
answered after the news (#140, #141), „Bet kada?" is an answer (#142) and a garbled „ne" ends the
call (#143). Each widened reading lists what it must still reject.
"""

import pytest
from agent.contract.locale import phrase
from agent.perceive.caller import holder_name_exact
from agent.understanding.contracts import AnswerKind, Expectation

FUNCTION = "Mažiau nereikalingų ėjimų (T41)"

TOMAS = "+37060020101"  # CUST101 — the holder is Tomas
MORE = phrase("identification.anything_else")


def _read(question_id, text, **context):
    from agent.understanding.rules import readers

    exp = Expectation(question_id=question_id, expects="open", use_llm=False, context=context)
    return readers()[question_id](exp, text)[0]


def _wrap(text, asked_more=True):
    return _read("inform_wrap", text, news_out=True, asked_more=asked_more)


def _named(call, name, phone=TOMAS):
    c = call(phone)
    c.say("Neveikia internetas")
    asked = c.say("Taip")
    return c, asked, c.say(name)


# --- B1: the holder's exact name -------------------------------------------------------------------


@pytest.mark.parametrize("said", ["Tomas", "Tomas Tomas", "Mano vardas Tomas", "Tomai"])
def test_the_holders_exact_name_brings_the_result_at_once(call, said):
    c, asked, told = _named(call, said)
    assert "Tilžės" not in asked  # B2: the address was confirmed with a yes
    assert told.startswith("Malonu, Tomai! Patikrinau") and c.rule == "inform.template"
    assert c.identity.caller_name == "Tomas"
    c.say("Ne, ačiū")
    assert c.session.is_complete


@pytest.mark.parametrize(
    ("holder", "heard", "exact"),
    [
        ("Kęstutis Jonaitis", "Kestutis", True),
        ("Kęstutis Jonaitis", "Kęstučio", True),
        ("Paulius Žukas", "Pauliau", True),
        ("Agnė Žukaitė", "Agne", True),
        ("Romas Žukas", "Romą", True),
        ("Romas Žukas", "Roma", False),
        ("Tomas Petraitis", "Roma", False),
        ("Rasa Žukaitė", "Darasa", False),
        ("Giedrius Žukas", "Gedrus", False),
        ("Paulius Žukas", "Paulus", False),
        ("Paulius Žukas", "Pau", False),
        ("Aldona Žukaitė", "Aldonas", False),
        ("Tomas Petraitis", "Petraitis", False),
        (None, "Tomas", False),
    ],
)
def test_what_is_the_holders_exact_name(make_state, holder, heard, exact):
    state = make_state(TOMAS)
    state.identity.customer_name = holder
    assert holder_name_exact(state, heard) is exact


@pytest.mark.parametrize("said", ["Tomo vardu sutartis", "Tomas, nuomininkas", "Tomus", "Roma"])
def test_any_other_answer_is_still_read_back(call, said):
    c, _, reply = _named(call, said)
    assert c.rule == "identification.name_confirm" and "Patikrinau" not in reply


def test_a_question_word_beside_the_name_does_not_hold_the_result(call):
    _, _, told = _named(call, "Mano vardas koks? Tomas.")
    assert told.startswith("Malonu, Tomai! Patikrinau")


def test_a_name_said_before_the_question_is_read_back(call):
    """It was noted turns ago, next to other words: no answer to „koks jūsų vardas?"."""
    c = call(TOMAS)
    c.say("Laba diena, Tomas, mano vardas, neveikia internetas")
    c.say("Taip")
    assert c.rule == "identification.name_confirm"
    assert "Patikrinau" in c.say("Taip")


def test_the_name_objected_to_on_the_next_turn(call):
    c, _, _ = _named(call, "Tomas")
    reply = c.say("Ne, mano vardas Jonas")
    assert reply == "Išgirdau — Jonas. Ar teisingai?"
    assert c.say("Taip") == phrase("identification.holder_mismatch_clarify")
    assert c.say("Taip, žmonos vardu") == f"Malonu, Jonai! {MORE}"
    assert c.identity.caller_name == "Jonas"
    c.say("Ne, ačiū")
    assert c.session.is_complete


def test_the_name_denied_with_no_new_one_is_asked(call):
    c, _, _ = _named(call, "Tomas")
    reply = c.say("Ne, aš ne Tomas")
    assert reply == phrase("identification.questions.caller_again")
    c.say("Jonas")
    assert c.identity.caller_name == "Jonas" and c.identity.holder_clarify_open


@pytest.mark.parametrize("said", ["Ne", "Ne, Tomas", "Ne, viskas veikia"])
def test_an_answer_to_the_news_is_no_objection(call, said):
    c, _, _ = _named(call, "Tomas")
    c.say(said)
    assert c.identity.caller_name == "Tomas" and not c.identity.name_confirm_open


@pytest.mark.parametrize(
    ("said", "name"),
    [
        ("Ne, mano vardas Jonas, o kiek skolingas?", "Jonas"),
        ("Ne, mano vardas Jonas, kada sutvarkysit?", "Jonas"),
        ("Ne, aš ne Tomas, o kiek skolingas?", None),
    ],
)
def test_an_objection_with_a_question_is_heard(call, said, name):
    c, _, _ = _named(call, "Tomas")
    reply = c.say(said)
    assert "49 eurai" not in reply and c.rule == "identification.name_confirm"
    if name:
        assert reply == f"Išgirdau — {name}. Ar teisingai?"
        assert c.say("Taip") == phrase("identification.holder_mismatch_clarify")
    else:
        assert reply == phrase("identification.questions.caller_again")
        c.say("Jonas")
        assert c.identity.caller_name == "Jonas" and c.identity.holder_clarify_open


def test_a_question_about_the_holder_is_no_objection(call):
    c, _, _ = _named(call, "Tomas")
    c.say("Ar ne Tomas sutartis?")
    assert c.identity.caller_name == "Tomas" and not c.identity.name_confirm_open


@pytest.fixture
def billing_question(call):
    """A billing question: the exact name opens the contact dialogue at once."""
    c = call(TOMAS)
    c.say("Skambinu dėl sąskaitos")
    c.say("Taip")
    c.say("Tomas")
    assert c.state.ticket.stage == "phone" and c.identity.name_exact_turn is not None
    return c


def test_the_objection_comes_before_the_contact_question(billing_question):
    c = billing_question
    assert c.say("Ne, mano vardas Jonas") == "Išgirdau — Jonas. Ar teisingai?"
    assert c.state.ticket.contact_phone is None
    assert c.say("Taip") == phrase("identification.holder_mismatch_clarify")
    c.say("Taip, žmonos vardu")
    c.say("Taip")
    c.say("Bet kada")
    assert c.state.ticket.ticket_id and c.identity.caller_name == "Jonas"


def test_an_answer_to_the_contact_question_is_no_objection(billing_question):
    c = billing_question
    c.say("Taip, tinka")
    assert c.state.ticket.stage == "hours" and c.identity.caller_name == "Tomas"


def test_the_objection_is_heard_on_the_next_turn_only(call):
    c, _, _ = _named(call, "Tomas")
    c.say("Kiek aš skolingas?")
    c.say("Ne, mano vardas Jonas")
    assert c.identity.caller_name == "Tomas"


# --- B3: „25, 45" -----------------------------------------------------------------------------------


@pytest.mark.parametrize("said", ["Dariaus ir Girėno 2545", "Dariaus ir Girėno 25, 45"])
def test_a_house_and_a_flat_heard_as_one_number(call, said):
    c = call("unknown")
    c.say("Neveikia internetas")
    assert c.say(said) == "Ar Šiauliai, S. Dariaus ir S. Girėno g., 25 namas, 45 butas?"
    c.say("Taip")
    assert c.identity.customer_id == "CUST104"


def test_a_refused_split_is_not_offered_again(call):
    c = call("unknown")
    c.say("Neveikia internetas")
    assert c.say("Tilžės 125") == "Ar Šiauliai, Tilžės g., 12 namas, 5 butas?"
    c.say("Ne")
    reply = c.say("Tilžės 125")
    assert "12 namas" not in reply and "125" in reply and "neradau" in reply
    assert c.state.identify.refused_readings == [["12", "5"]]
    assert "12 namas" not in c.say("Tilžės 125")


def test_a_taken_split_is_not_refused(call):
    c = call("unknown")
    c.say("Neveikia internetas")
    c.say("Tilžės 125")
    c.say("Taip")
    assert c.identity.customer_id and c.state.identify.refused_readings == []


def _split(make_state, house, status="not_found", flat=None, step=None, elsewhere=()):
    from agent.perceive.slots import _split_house
    from agent.slots import SlotStatus

    state = make_state("unknown")
    state.identity.profile.house.propose(house, 0.9, SlotStatus.HEARD)
    if flat:
        state.identity.profile.apartment.propose(flat, 0.9, SlotStatus.HEARD)
    state.identify.asked = {"step": step}
    res = {"resolution": {"house": {"status": status, "found_elsewhere": list(elsewhere)}}}
    return _split_house(state, res)


def test_the_cuts_of_a_long_number(make_state):
    assert _split(make_state, "2545") == [("2", "545"), ("25", "45"), ("254", "5")]
    assert _split(make_state, "603") == [("60", "3")]


@pytest.mark.parametrize(
    "kw",
    [
        {"house": "2545", "status": "ok"},  # the house exists
        {"house": "2545", "flat": "3"},
        {"house": "2545", "step": "ask_code"},
        {"house": "2545", "elsewhere": ["x"]},
        {"house": "4040"},  # „40 40" is one number said twice
        {"house": "25"},
        {"house": "12a"},
    ],
)
def test_a_number_that_is_not_cut(make_state, kw):
    assert _split(make_state, **kw) == []


def test_two_cuts_that_both_find_a_contract_are_no_guess(make_state, make_runtime):
    from types import SimpleNamespace

    from agent.perceive.slots import lookup_heard_address
    from agent.slots import SlotStatus

    state, rt = make_state("unknown"), make_runtime()
    p = state.identity.profile
    p.street.propose("Tilžės g.", 0.9, SlotStatus.HEARD)
    p.house.propose("125", 0.9, SlotStatus.HEARD)

    def run(_state, _rt, _name, args, **_kw):
        if args["house_number"] == "125":
            return SimpleNamespace(
                data={"success": False, "resolution": {"house": {"status": "not_found"}}}
            )
        return SimpleNamespace(data={"success": True})

    rt = SimpleNamespace(tools=SimpleNamespace(run=run), tracer=rt.tracer)
    _, res = lookup_heard_address(state, rt, "test")
    assert not res["success"] and p.house.value == "125"


# --- B4: a technician after the news ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("card", "words"),
    [
        ("active_outage", "atskiro vizito pas jus nereikia. Internetas turėtų veikti iki"),
        ("switch_unreachable", "Gedimas mūsų tinkle, ne jūsų bute"),
        ("node_fault_unregistered", "Gedimas mūsų tinkle, ne jūsų bute"),
        ("billing_suspended", "Meistras čia nepadėtų"),
    ],
)
def test_the_technician_is_explained_then_offered(diagnosing, card, words):
    c = diagnosing(card)
    c.say("Gerai")
    reply = c.say("O jūs galite atsiųsti meistrą, kad sutvarkytų?")
    assert words in reply and reply.endswith(MORE)
    again = c.say("Atsiųskit meistrą")
    assert words not in again
    assert "registruo" in again


def test_an_outage_with_no_deadline_names_none(diagnosing, monkeypatch):
    from agent import inform

    real = inform._values
    monkeypatch.setattr(
        inform,
        "_values",
        lambda *a, **kw: {k: v for k, v in real(*a, **kw).items() if k != "eta"},
    )
    c = diagnosing("active_outage")
    c.say("Gerai")
    explained = c.say("Atsiųskit meistrą")
    assert "atskiro vizito" in explained and "turėtų veikti iki" not in explained
    assert "Tikslaus laiko pasakyti negaliu" in c.say("Kada sutvarkysit?")


@pytest.mark.parametrize(
    "said",
    [
        "Kada atvažiuos meistras?",
        "Ar meistras jau dirba?",
        "Man meistro nereikia",
        "Nereikia siųsti meistro",
        "Tai meistrai ir taip dirba",
    ],
)
def test_talk_of_technicians_is_no_request(said):
    assert not _wrap(said).has("technician")


# --- B5: the time ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("card", "words"),
    [
        ("active_outage", "Meistrai jau dirba, internetas turėtų veikti iki"),
        ("switch_unreachable", "Tikslaus laiko pasakyti negaliu"),
    ],
)
def test_the_time_is_said_by_the_engine_once(diagnosing, card, words):
    c = diagnosing(card)
    c.say("Gerai")
    reply = c.say("O kada sutvarkysit?")
    assert words in reply and reply.endswith(MORE)
    c.say("Kada sutvarkysit?")
    assert c.rule == "inform.wants_more"


@pytest.mark.parametrize(
    ("said", "on"),
    [
        ("Kada bus internetas?", True),
        ("Kiek laiko užtruks?", True),
        ("Kada atvažiuos meistras?", True),
        ("Kada paskutinį kartą mokėjau?", False),
        ("Kada man skambinsit?", False),
        ("Niekada neveikia", False),
        ("Kada bus?", True),
        ("Kiek laiko reikės laukti?", True),
        ("Kada bus kompensacija?", False),
        ("Kada bus sąskaita už šį mėnesį?", False),
        ("Kada man lauktis sąskaitos?", False),
    ],
)
def test_what_asks_the_time_of_the_repair(said, on):
    assert _wrap(said).has("asks_when") is on


# --- B5, B6: the hours -----------------------------------------------------------------------------


@pytest.fixture
def hours(diagnosing):
    c = diagnosing("billing_suspended")
    for said in ("Gerai", "Nesutinku su ta skola", "Taip", "Taip"):
        c.say(said)
    assert c.state.ticket.stage == "hours"
    return c


def test_when_will_you_call_is_explained_twice(hours):
    explained = phrase("identification.ticket_hours_explain")
    assert hours.say("Kada skambinsit?") == explained
    assert hours.say("O kada paskambinsite?") == explained
    assert hours.say("Kada skambinsit?") == phrase("identification.ticket_hours_retry")
    hours.say("Po 17 valandos")
    assert hours.state.ticket.ticket_id and "17" in hours.state.ticket.contact_hours


@pytest.mark.parametrize(
    "said", ["Bet kada?", "Nuo... Bet kada galit skambint?", "Tinka bet kada?"]
)
def test_any_time_with_a_question_mark_is_the_answer(hours, said):
    hours.say(said)
    assert hours.state.ticket.ticket_id and hours.state.ticket.contact_hours == "bet kada"


@pytest.mark.parametrize(
    "said",
    ["Kada skambinsit?", "O kada jums patogu?", "Bet kada jūs atvažiuosit?", "Kiek kainuoja?"],
)
def test_a_question_to_the_hours_stays_a_question(said):
    assert _read("ticket_hours", said).kind == AnswerKind.QUESTION


# --- B7: the end -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "said", ["Mhm. Ne, čia visai gado.", "Vanžykiu internetas, už kas ačiū, sagar.", "Ne. Ačiū."]
)
def test_a_garbled_no_ends_the_call(diagnosing, said):
    c = diagnosing("active_outage")
    c.say("Gerai")
    c.say(said)
    assert c.rule == "inform.wrap_close" and c.session.is_complete


@pytest.mark.parametrize(
    "said",
    [
        "Ne, Tomas",
        "Kadėl tai buvo?",
        "Ne, bet televizija neveikia",
        "Ačiū, bet vis tiek neveikia",
        "Ne, mano vardas jonas",
        "Ne, noriu paklausti",
        "Ne, 45 butas",
        "Ne, kaimynas sako kitaip visą laiką",
        "Ne, stringa vaizdas",
        "Ačiū, telefonas irgi išjungtas",
        "Ne, dingęs ryšys",
        "Ne. Tomas.",
    ],
)
def test_a_no_with_something_to_say_keeps_the_call(diagnosing, said):
    c = diagnosing("active_outage")
    c.say("Gerai")
    c.say(said)
    assert not c.session.is_complete


def test_a_bill_question_after_the_outage_is_no_repair_time(diagnosing):
    c = diagnosing("active_outage")
    c.say("Gerai")
    c.say("Kada bus kompensacija?")
    assert c.rule != "inform.when"


def test_the_same_words_to_no_question_are_content():
    assert _wrap("Mhm. Ne, čia visai gado.", asked_more=False).kind != AnswerKind.FAREWELL
