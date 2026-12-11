"""The call order (T28, D-23 refined): a clear reason → the identification to its end (the
address, the name, and whose the contract is when the name is not the holder's) → the result.

The T27 live calls: #113 (an answer to the house question taken as a name), #114 (the result said
before the holder question, which then swallowed the answer), #115 (a locality only the model
heard pushed out the phone's address offer).
"""

import pytest
from agent.contract.locale import phrase

from tests.understanding_layer.ident_states import ident_reading

FUNCTION = "Pokalbio eilė (T28)"

UNKNOWN = "+37000000000"
TOMAS = "+37060020101"  # CUST101, Tomas Vaitkus — the T27 call …0004


@pytest.fixture(autouse=True)
def layer(monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", "layer")
    monkeypatch.setenv("CLASSIFIER", "off")


def _at_the_name(call):
    """CUST009 (Giedrius Giedraitis) found by its address; the name is asked."""
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Šiauliai, Vilniaus gatvė 29")
    assert c.rule == "identify.address_confirm"
    reply = c.say("Taip")
    assert c.identity.customer_id == "CUST009"
    assert c.rule == "identification.caller_name"
    return c, reply


# --- „Tuoj patikrinsiu ryšį" only after the name ----------------------------------------------


def test_nothing_about_the_check_is_said_before_the_name(call):
    _, reply = _at_the_name(call)
    assert "patikrinsiu" not in reply.lower()
    assert reply.endswith(phrase("identification.questions.caller"))


def test_the_phone_offer_promises_no_check(call):
    c = call(TOMAS)
    reply = c.say("Neveikia internetas")
    assert c.rule == "identify.offer" and "patikrinsiu" not in reply.lower()
    assert "skambinate dėl" in reply


# --- #114: the holder question before the result ----------------------------------------------


def test_live_0003_the_holder_is_asked_before_the_result(call):
    c, _ = _at_the_name(call)
    c.say("Rasa")
    assert c.rule == "identification.name_confirm"
    c.say("Ne, mano vardas Ona")  # a corrected name: the holder check opens on it
    assert c.identity.caller_name == "Ona" and c.identity.holder_clarify_open
    assert c.rule == "identification.holder_clarify"
    assert c.identity.result_pending  # the result waits
    c.say("Kito vardu")
    assert not c.identity.holder_clarify_open
    assert c.rule != "identification.holder_clarify"
    assert not c.identity.result_pending or c.rule == "identification.result_to_procedure"


def test_a_yes_to_the_name_asks_the_holder_then_the_result(call):
    c, _ = _at_the_name(call)
    c.say("Tomas")
    c.say("Taip")
    assert c.rule == "identification.holder_clarify" and c.identity.result_pending
    c.say("Taip, žmonos vardu")
    assert c.rule != "identification.holder_clarify"
    assert "result_waits" not in [
        e.get("action") for e in c.of("decision")[-3:] if e.get("intent") == "identification"
    ]


def _mismatch_open(question_turn: bool):
    """The holder clarification open and not asked, the result pending; the turn's perception
    type a question or not."""
    from tests.identification.helpers import _agent

    agent = _agent()
    s = agent.state
    s.identity.customer_id = "CUST009"
    s.identity.customer_name = "Giedrius Giedraitis"
    s.identity.caller_name = "Tomas"
    s.identity.result_pending = True
    s.identity.holder_clarify_open = True
    s.diagnosis.verdicts = {"network": {"reason": "no_mac_observed"}}
    s.turn.understanding = {"type": "question"} if question_turn else {}
    return agent


def test_a_question_waits_once_and_the_result_waits_with_it(db_connection):
    from agent.decide.rules.reply import scripted_words

    agent = _mismatch_open(question_turn=True)
    said = scripted_words(agent.state, agent.runtime, "O kiek tai užtruks?")
    assert agent.state.identity.holder_clarify_deferred == 1
    assert not agent.state.identity.holder_clarify_asked
    assert agent.state.identity.result_pending
    assert not said or "kitu vardu" not in said
    agent.state.turn.understanding = {"type": "question"}
    said = scripted_words(agent.state, agent.runtime, "O kodėl klausiate?")
    assert agent.state.identity.holder_clarify_asked  # the cap: asked now
    assert said == phrase("identification.holder_mismatch_clarify")


def test_after_the_result_a_dispute_keeps_the_holder_question_waiting(db_connection):
    """The cap holds only before the result: after the news a dispute („Bet aš sumokėjau")
    goes on as long as it lasts, the holder question waits for a turn about nothing else."""
    from agent.decide.rules.reply import scripted_words

    agent = _mismatch_open(question_turn=False)
    agent.state.identity.result_pending = False
    for text in ("Bet aš sumokėjau", "Tikrai sumokėjau praeitą savaitę", "Aš turiu kvitą"):
        agent.state.turn.understanding = {"type": "contradiction"}
        said = scripted_words(agent.state, agent.runtime, text)
        assert not agent.state.identity.holder_clarify_asked
        assert not said or "kitu vardu" not in said


def test_the_result_is_not_released_while_the_holder_is_open(db_connection):
    from agent.decide.rules.reply import reply_plan

    agent = _mismatch_open(question_turn=False)
    agent.state.identity.holder_clarify_asked = True  # asked, its answer not read yet
    plan = reply_plan(agent.state, agent.runtime, "Hmm")
    assert plan is None or plan.rule != "identification.result_to_procedure"
    assert agent.state.identity.result_pending


# --- #113: a name in passing only with a name marker -------------------------------------------


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("D. Devinis.", None),
        ("Vyde, šimt devyn.", None),
        ("Mano vardas Rasa", "Rasa"),
        ("Čia Jonas, Dainų gatvė 5", "Jonas"),
        ("Aš esu Petras", "Petras"),
    ],
)
def test_the_models_name_needs_a_name_marker(text, name):
    from agent.understanding.contracts import Expectation, Part
    from agent.understanding.rules.identify import check_part

    exp = Expectation(question_id="ident_part", expects="value", value_type="address")
    raw = (name or text.split()[0]).strip(".,")
    part = check_part(exp, text, Part(key="name", value=raw, quote=text, confidence=0.9))
    assert (part.value if part else None) == name


def test_live_0003_a_house_answer_is_no_name(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Šiauliai, Vilniaus gatvė")
    assert c.rule == "identify.ask_house"
    with ident_reading("ident_part", "value", parts={"name": ("D. Devinis", "D. Devinis.")}):
        c.say("D. Devinis.")
    assert not [n for n in c.state.notes.items if n.kind == "name"]
    c.say("29")
    c.say("Taip")
    assert c.identity.customer_id == "CUST009"
    assert c.replies[-1].endswith(phrase("identification.questions.caller"))


# --- #115: a locality only the model heard, not in the registry --------------------------------


def test_live_0004_an_unknown_locality_does_not_push_out_the_offer(call):
    c = call(TOMAS)
    with ident_reading("ident_part", "value", parts={"city": ("Lėviki", "Lėviki")}) as used:
        reply = c.say("Labas dienas, Lėviki, internetas.")
    assert used == ["ident_part"]
    assert c.rule == "identify.offer"
    assert not [n for n in c.state.notes.items if n.kind == "address"]
    assert reply.startswith(phrase("problem.internet_down.said_back"))
    assert "note_dropped" in [e.get("action") for e in c.of("identify")]


def test_a_known_locality_the_model_heard_is_still_a_note(call):
    c = call(UNKNOWN)
    with ident_reading("ident_part", "value", parts={"city": ("Šiauliai", "Šiauliuose")}):
        c.say("Šiauliuose neveikia internetas")
    assert [n.value for n in c.state.notes.items if n.kind == "address"] == ["Šiauliai"]


@pytest.mark.parametrize(
    ("status", "kept"),
    [
        ("ok", True),
        ("derived", True),
        ("ambiguous", True),
        ("not_in_city", True),
        ("unclear", True),
        ("not_found", False),
    ],
)
def test_only_a_street_the_registry_does_not_know_is_dropped(db_connection, status, kept):
    """A street in several localities, or in another one, is the phase's to clarify; the
    street is looked up with the locality heard with it."""
    from unittest.mock import patch

    from agent.decide.rules.identify_phase import _in_registry

    from tests.identification.helpers import _agent

    agent = _agent()
    asked = []

    def run(state, rt, args, reason):
        asked.append(args)
        return {"resolution": {"street": {"status": status}}}

    with patch("agent.decide.rules.identify_mech._run", run):
        got = _in_registry(agent.state, agent.runtime, "street", "Vilniaus", "Šiauliai")
    assert got is kept
    assert asked == [{"street": "Vilniaus", "city": "Šiauliai"}]


def test_live_0003_a_correction_turn_asks_the_holder_at_once(db_connection):
    """„Ne, … Rasa … mano vardas" read as a contradiction: before the result the holder is asked
    in that turn (it used to wait, and the result went out first)."""
    from agent.decide.rules.reply import scripted_words

    agent = _mismatch_open(question_turn=False)
    agent.state.turn.understanding = {"type": "contradiction"}
    said = scripted_words(agent.state, agent.runtime, "Ne, Rasa mano vardas")
    assert said == phrase("identification.holder_mismatch_clarify")
    assert agent.state.identity.result_pending


# --- D-26: the problem said back before the step's own words ------------------------------------


@pytest.mark.parametrize(
    ("kind", "wrapper"),
    [("refusal", "why_address"), ("question", "answer_question")],
)
def test_the_said_back_problem_comes_before_the_explanation(db_connection, kind, wrapper):
    """„Supratau — neveikia televizija. Be adreso negaliu… Kokiu adresu…?" — the problem said back
    first, then the explanation and the question (not inside the explanation)."""
    from agent.decide.rules.identify_mech import _ask
    from agent.identify.card import Step

    from tests.identification.helpers import _agent

    agent = _agent()
    agent.state.intake.problem_type = "tv"
    step = Step(kind="ask_address", part="street", goal="Ask the address.")
    plan = _ask(agent.state, agent.runtime, step, {"kind": kind}, "Kam jums?", False)
    said_back = phrase("problem.tv.said_back")
    explanation = phrase(f"identification.phase.{wrapper}", ask="").strip()
    assert plan.say.text.startswith(f"{said_back} {explanation}")
    assert plan.say.text.count(said_back) == 1
