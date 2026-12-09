"""Identification and ticket leftovers after T21–T22 (T24), through the real graph.

- G1: a problem read from context, one answer to another question, then „Taip" takes the
  phone-number offer (the scenario without its stale anamnesis turn). Layer.
- „Dainų gatvė 5 5": the registry finds house 5, flat 5 in the other reading of the digits; the
  read-back names the house and the flat, every answer kind to it. Both paths.
- Spelling the caller starts unasked („Taip kaip Tomas ir kaip Ieva…") narrows the street. Layer.
- The stuck backstop never offers the account code in the problem gate; a greeting said again
  and again counts toward the gate's limit and ends with the gate's goodbye (no loop).
- A new cancel round may ask once more again; „mhm nu" to „Ar tiks numeris…?" takes no number.
"""

from types import SimpleNamespace

import pytest
from agent.perceive import nlu
from agent.understanding.rules.identify import spelled_unasked

from tests.understanding_layer.conftest import reading

FUNCTION = "Identifikacijos ir bilieto likučiai (T24)"

DEBTOR = "+37060020101"  # CUST101, Tilžės g. 60-3, suspended for a debt
LEGACY_NE = "legacy: „nenutiko“ atitinka `ne\\w*` → „ne“, pasiūlymas atmetamas (N4, kaip I13)"


@pytest.fixture(params=["legacy", "layer"])
def mode(request, monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", request.param)
    return request.param


@pytest.fixture
def layer(monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", "layer")


def _classifier(monkeypatch, confidence):
    monkeypatch.setenv("CLASSIFIER", "on")
    monkeypatch.setattr(
        nlu, "classify_problem_llm", lambda t, model=None: ("internet_down", confidence)
    )


# --- G1 ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "understanding",
    ["layer", pytest.param("legacy", marks=pytest.mark.xfail(strict=True, reason=LEGACY_NE))],
)
@pytest.mark.parametrize("confidence", [0.9, 0.6], ids=["commit", "guess"])
def test_g1_the_offer_survives_one_answer_to_another_question(
    call, monkeypatch, understanding, confidence
):
    monkeypatch.setenv("UNDERSTANDING", understanding)
    _classifier(monkeypatch, confidence)
    c = call(DEBTOR)
    c.say("Laba diena, niekas man nekrauna nuo pat ryto, nei telefone, nei kompiuteryje")
    c.say("Nuo ryto neveikia, niekas nenutiko")
    assert c.rule == "identify.offer"
    c.say("Taip")
    assert c.identity.customer_id == "CUST101"
    assert c.rule == "identification.caller_name"
    c.say("Petras, nuomininkas")
    c.say("Taip")
    assert c.rule == "inform.template"


# --- „Dainų gatvė 5 5" (both paths) ------------------------------------------------------------


def _at_other_reading(call):
    c = call("unknown")
    c.say("Neveikia internetas")
    reply = c.say("Dainų gatvė 5 5")
    assert c.rule == "identify.address_confirm"
    assert "namas 5, butas 5" in reply
    assert c.identity.customer_id is None
    return c


def test_5_5_the_read_back_names_the_house_and_the_flat(call, mode):
    c = _at_other_reading(call)
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"
    assert c.rule == "identification.caller_name"


def test_5_5_a_yes_with_more_content_confirms(call, mode):
    c = _at_other_reading(call)
    c.say("Taip, teisingai, internetas neveikia")
    assert c.identity.customer_id == "CUST102"


def test_5_5_a_no_asks_the_address_again(call, mode):
    c = _at_other_reading(call)
    c.say("Ne")
    assert c.identity.customer_id is None
    assert c.rule.startswith("identify.") and c.rule != "identify.address_confirm"
    c.say("Dainų gatvė 5 butas 5")
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_5_5_a_corrected_flat_is_read_back_as_said(call, mode):
    c = _at_other_reading(call)
    reply = c.say("Ne, butas 7")
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"
    assert "namas 5, butas 5" not in reply  # the other reading is no longer what is held
    c.say("Taip")
    assert c.identity.customer_id == "CUST002"  # Dainų g. 5-7


def test_5_5_a_question_reads_the_address_back_again(call, mode):
    c = _at_other_reading(call)
    c.say("Kurį adresą turite omeny?")
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_5_5_a_hesitant_yes_confirms_nothing(call, mode):
    c = _at_other_reading(call)
    c.say("mhm nu")
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_5_5_a_farewell_confirms_nothing(call, mode):
    c = _at_other_reading(call)
    c.say("Viso gero")
    assert c.identity.customer_id is None


def test_5_5_a_refusal_confirms_nothing(call, mode):
    c = _at_other_reading(call)
    c.say("Nesakysiu jums adreso")
    assert c.identity.customer_id is None


def _lookup(readings, found):
    """`lookup_heard_address` with a registry that knows the (house, flat) pairs in `found`."""
    from agent.graph_v2.state import GraphState
    from agent.perceive.slots import lookup_heard_address
    from agent.slots import SlotStatus

    state = GraphState()
    p = state.identity.profile
    p.street.propose("Dainų g.", 0.9, SlotStatus.HEARD)
    p.house.propose("55", 0.9, SlotStatus.HEARD)
    state.identity.address_readings = readings
    state.turn.address_reading = {"street": "Dainų g.", "house": "55", "apartment": None}
    events = []

    def run(_state, _rt, _tool, args, **_kw):
        pair = (args.get("house_number"), args.get("apartment_number"))
        return SimpleNamespace(data={"success": pair in found, "customer_id": "C"})

    rt = SimpleNamespace(
        tools=SimpleNamespace(run=run),
        tracer=SimpleNamespace(emit=lambda *a, **kw: events.append(kw)),
    )
    lookup_heard_address(state, rt, "identify")
    return state, events


def test_5_5_after_a_rejected_read_back_still_names_the_house_and_the_flat(call, mode):
    c = call("unknown")
    c.say("Neveikia internetas")
    c.say("Dainų gatvė 9")
    assert c.rule == "identify.address_confirm"
    c.say("Ne")
    assert c.identity.customer_id is None
    reply = c.say("Dainų gatvė 5 5")
    assert c.rule == "identify.address_confirm"
    assert "namas 5, butas 5" in reply
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_one_other_reading_found_is_taken_with_this_turns_words():
    state, _ = _lookup([("5", "5")], {("5", "5")})
    p = state.identity.profile
    assert (p.house.value, p.apartment.value) == ("5", "5")
    assert state.turn.address_reading["house"] == "5"
    assert state.turn.address_reading["apartment"] == "5"
    assert state.identify.other_reading == {"house": "5", "apartment": "5"}


def test_several_other_readings_found_none_is_picked():
    state, events = _lookup([("5", "5"), ("5", "7")], {("5", "5"), ("5", "7")})
    p = state.identity.profile
    assert (p.house.value, p.apartment.value) == ("55", None)
    assert state.identify.other_reading == {}
    assert any(e.get("action") == "ambiguous" for e in events)


# --- spelling the caller starts (layer) --------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "spells"),
    [
        ("Taip kaip Tomas ir kaip Ieva, taip kaip Lina", True),
        ("T kaip Tomas, I kaip Ieva", True),
        ("V kaip Vilnius", False),  # one pair: not enough on its own
        ("Kaip ir sakiau, kaip visada", False),
        ("Ne taip kaip anksčiau, kaip visada neveikia", False),
        ("Tilžės gatvė, kaip ir sakiau", False),
        ("Taip", False),
    ],
    ids=str,
)
def test_spelling_unasked_words(said, spells):
    assert spelled_unasked(said) == spells


def _at_street(call):
    c = call("unknown")
    c.say("Neveikia internetas")
    c.say("Šiauliai, Tilžiuko gatvė")
    assert c.rule == "identify.ask_street" and not c.state.identify.asked.get("spell")
    return c


@pytest.mark.parametrize(
    "said",
    [
        "Taip kaip Tomas ir kaip Ieva, taip kaip Lina",
        "Taip, T kaip Tomas, I kaip Ieva, L kaip Lina",
    ],
    ids=str,
)
def test_spelling_the_caller_starts_narrows_the_street(call, layer, said):
    c = _at_street(call)
    c.say(said)
    assert c.rule != "identify.city_not_served"
    assert (c.identity.profile.street.value or "").lower().startswith("til")
    spelled = [e for e in c.of("identify") if e.get("action") == "spelled"]
    assert spelled and spelled[-1]["prefix"] == "til"


def test_a_house_said_with_unasked_spelling_is_kept(call, layer):
    c = _at_street(call)
    c.say("T kaip Tomas, I kaip Ieva, L kaip Lina, namas 60")
    assert (c.identity.profile.street.value or "").lower().startswith("til")
    assert c.identity.profile.house.value == "60"


def test_speech_with_kaip_is_no_spelling(call, layer):
    c = _at_street(call)
    c.say("Kaip ir sakiau, Tilžės gatvė")
    assert not [e for e in c.of("identify") if e.get("action") == "spelled"]
    assert (c.identity.profile.street.value or "").lower().startswith("tilž")


# --- the stuck backstop in the problem gate (both paths) ---------------------------------------


def test_a_greeting_said_again_and_again_ends_without_the_code_offer(call, mode):
    from agent.contract.locale import phrase

    c = call("unknown")
    for _ in range(8):
        c.say("Alio")
        if c.state.closing.is_complete:
            break
    assert c.state.closing.is_complete  # no loop: the call ends
    replies = " ".join(c.replies)
    assert phrase("system.stuck_offer_code") not in replies
    assert phrase("system.stuck_unidentified_close") not in replies
    assert phrase("identification.no_problem_goodbye") in replies
    assert c.state.closing.unidentified_reason == "not_a_customer"


def test_the_gate_ends_with_its_own_goodbye(call, mode):
    from agent.contract.locale import phrase

    c = call("unknown")
    for said in ["Ką?", "Nežinau", "Nu taip va", "Hm", "Nežinau ką sakyt", "Ką?"]:
        c.say(said)
    replies = " ".join(c.replies)
    assert phrase("system.stuck_offer_code") not in replies
    assert phrase("identification.no_problem_goodbye") in replies
    assert c.state.closing.unidentified_reason == "not_a_customer"


def test_a_problem_after_the_gate_turns_is_taken_by_the_phase(call, mode):
    c = call("unknown")
    for said in ["Alio", "Alio", "Alio"]:
        c.say(said)
    c.say("Neveikia internetas")
    assert c.rule == "identify.ask_address"


# --- the ticket (T22 review #4, #5) ------------------------------------------------------------


def test_a_second_cancel_round_may_ask_once_more_again(layer, at_contacts):
    c = at_contacts()
    c.say("Nereikia registruoti")
    assert c.rule == "ticket.cancel_confirm"
    with reading("no"):
        c.say("Na kažkaip tai gal ir ne")
    assert c.rule == "ticket.cancel_confirm"  # round 1: asked once more
    with reading("value", "register"):
        c.say("Na gerai jau, tegul atvažiuoja")
    assert c.rule == "ticket.phone"
    with reading("refusal", "no_ticket"):
        c.say("Žinot, gal visgi jau nebereikia")
    assert c.rule == "ticket.cancel_confirm"  # round 2, only the model heard it
    with reading("no"):
        c.say("Na kažkaip tai gal ir ne")
    assert c.rule == "ticket.cancel_confirm"  # round 2: asked once more too
    c.say("Nereikia")
    assert c.rule == "ticket.cancelled"


def test_model_only_refusals_open_no_more_rounds_past_the_limit(layer, at_contacts):
    c = at_contacts()
    for n in (1, 2):
        with reading("refusal", "no_ticket"):
            c.say("Žinot, gal visgi jau nebereikia")
        assert c.rule == "ticket.cancel_confirm", n
        with reading("value", "register"):
            c.say("Na gerai jau, tegul atvažiuoja")
        assert c.state.ticket.stage == "phone"
    with reading("refusal", "no_ticket"):
        c.say("Žinot, gal visgi jau nebereikia")
    assert c.rule != "ticket.cancel_confirm"  # round 3: the registration goes on
    assert c.state.ticket.stage == "phone"
    c.say("Nereikia registruoti")  # the caller's own words still open the door
    assert c.rule == "ticket.cancelled"


def test_mhm_nu_to_the_callers_number_takes_no_number(at_contacts, mode):
    c = at_contacts()
    assert c.state.ticket.stage == "phone"
    c.say("mhm nu")
    assert c.state.ticket.contact_phone is None
    assert c.rule == "ticket.retry_phone"  # asked again
    c.say("Taip")
    assert c.state.ticket.contact_phone


@pytest.mark.parametrize("said", ["Mhm", "Nu taip"], ids=str)
def test_a_bare_sound_or_a_yes_after_nu_takes_the_callers_number(at_contacts, mode, said):
    c = at_contacts()
    c.say(said)
    assert c.state.ticket.contact_phone
