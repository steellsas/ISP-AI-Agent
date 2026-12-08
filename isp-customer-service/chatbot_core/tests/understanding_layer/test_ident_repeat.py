"""The caller says the address back (T21, agreed with Andrius): a repeat of the read-back or the
offer, in the caller's own words, is a yes; a part of it without a yes asks the part left out; a
different part is checked and read back; a no with the same address is asked again. An address
only the model read never confirms and never turns an offer down (D-23). Both paths: the repeat
is mechanics, shared."""

import pytest
from agent.contract.locale import phrase

from tests.understanding_layer.ident_states import CODE, at, ident_reading

FUNCTION = "Identifikacija: adresas pakartotas"

MODES = ["legacy", "layer"]


@pytest.fixture(params=MODES)
def mode(request, monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", request.param)
    return request.param


@pytest.mark.parametrize(
    "said", ["Dainų gatvė 5 butas 5", "Taip, Dainų 5 butas 5", "Taip, Dainų 5"], ids=str
)
def test_the_read_back_said_back_is_a_yes(call, mode, said):
    c = at(call, "ident_confirm")
    c.say(said)
    assert c.identity.customer_id == "CUST102"


def test_a_part_said_back_without_a_yes_asks_the_part_left_out(call, mode):
    c = at(call, "ident_confirm")
    reply = c.say("Dainų gatvė 5")
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"
    assert reply == phrase(
        "identification.phase.confirm_missing", said="Dainų g. 5", missing="butas 5"
    )
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


@pytest.mark.parametrize("said", ["Ne, Dainų gatvė 5 butas 6", "Taip, Dainų 5 butas 6"], ids=str)
def test_a_different_part_is_never_a_yes(call, mode, said):
    c = at(call, "ident_confirm")
    c.say(said)
    assert c.identity.customer_id is None
    assert c.identity.profile.apartment.value == "6"


def test_a_no_with_the_same_address_is_asked_again(call, mode):
    c = at(call, "ident_confirm")
    c.say("Ne, Dainų 5 butas 5")
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_the_codes_address_said_back_takes_the_offer(call, mode):
    c = at(call, "ident_code")
    c.say(f"Mano abonento kodas {CODE}")
    assert c.rule == "identify.code_offer"
    c.say("Taip, S. Dariaus ir S. Girėno 25 butas 45")
    assert c.identity.customer_id == "CUST104"


# --- the model alone (layer) -------------------------------------------------------------------


@pytest.fixture
def layer(monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", "layer")


def test_a_model_only_address_never_turns_the_codes_offer_down(call, layer):
    c = at(call, "ident_code")
    c.say(f"Mano abonento kodas {CODE}")
    said = "Ai taip, tai singai dėl švadaras, nes skambina."
    with ident_reading("ident_confirm", "value", parts={"street": ("Švadaras", "švadaras")}):
        c.say(said)
    assert not c.state.identify.code_declined
    assert c.state.identity.phone_candidate, "the offer stands"
    assert c.identity.customer_id is None


def test_a_model_only_repeat_of_the_read_back_confirms_nothing(call, layer):
    c = at(call, "ident_confirm")
    parts = {"street": ("Dainų g.", "Dainų"), "house": ("5", "5"), "apartment": ("5", "5")}
    with ident_reading("ident_confirm", "value", parts=parts):
        c.say("Ten ta Dainų pas mus 5 ir 5 gal")
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"


def test_a_model_only_different_part_is_checked_and_read_back(call, layer):
    c = at(call, "ident_confirm")
    with ident_reading("ident_confirm", "value", parts={"apartment": ("6", "šeštas 6")}):
        c.say("Ten man rodos šeštas 6 butas buvo")
    assert c.identity.customer_id is None
    assert c.identity.profile.apartment.value == "6"


@pytest.mark.parametrize(
    ("said", "verdict"),
    [("Ten gyvena jos mama", None), ("Neturiu jokio", None), ("Taip, teisingai", "yes")],
    ids=str,
)
def test_yes_markers_are_words(said, verdict):
    from agent.understanding.rules.identify import yes_no

    assert yes_no(said) == verdict
