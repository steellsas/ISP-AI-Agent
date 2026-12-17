"""The reader's model at identification gives signals, never decisions (D-23): a yes, a no, a
goodbye, a refusal or a part only the model heard commits, closes and confirms nothing; the
caller's own word on the turn after still does. Through the real graph."""

from agent.contract.locale import phrase
from agent.slots import SlotStatus

from tests.understanding_layer.ident_states import UNKNOWN, at

FUNCTION = "Identifikacija: LLM signalai"

OFFERED = "+37060020112"  # this number is registered at an address: it is offered first
VAGUE = "Kažkas tokio būtų"  # nothing the rules read


def _model(monkeypatch, kind, quote=None, value=None, parts=None):
    """The reader's model is on and answers `kind` with `parts` ({key: (value, quote)}); the
    quote is the caller's whole turn unless one is given."""
    monkeypatch.setenv("IDENT_READER", "on")
    calls = []

    def fake(messages, **kw):
        calls.append(kw.get("role"))
        said = messages[-1]["content"]
        return {
            "kind": kind,
            "value": value,
            "quote": said if quote is None else quote,
            "confidence": 0.9,
            "side_facts": [],
            "parts": [
                {"key": k, "value": v, "quote": q, "confidence": 0.8}
                for k, (v, q) in (parts or {}).items()
            ],
        }

    monkeypatch.setattr("src.services.llm.client.llm_json_completion", fake)
    monkeypatch.setattr("agent.understanding.reader.llm_enabled", lambda: True)
    return calls


def _model_off(monkeypatch):
    monkeypatch.setattr("agent.understanding.reader.llm_enabled", lambda: False)


# --- the model's yes ----------------------------------------------------------------------------


def test_a_model_yes_does_not_take_the_phone_offer(call, monkeypatch):
    c = call(OFFERED)
    c.say("Laba diena, neveikia internetas")
    assert c.rule == "identify.offer"
    _model(monkeypatch, "yes")
    c.say(VAGUE)
    assert c.identity.customer_id is None
    assert c.rule == "identify.offer"
    _model_off(monkeypatch)
    c.say("Taip")
    assert c.identity.customer_id == "CUST112"


def test_a_model_yes_does_not_confirm_a_noted_part(call, monkeypatch):
    c = call(UNKNOWN)
    c.say("Ne iki internetos Dainų gatvė.")
    assert c.rule == "identify.note_confirm"
    _model(monkeypatch, "yes")
    c.say(VAGUE)
    assert c.identity.profile.street.status != SlotStatus.CONFIRMED
    assert c.rule == "identify.note_confirm"
    _model_off(monkeypatch)
    c.say("Taip.")
    assert c.rule == "identify.ask_house"


def test_a_model_yes_does_not_pick_the_offered_street(call, monkeypatch):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Šiaulių rajonas")
    c.say("Ginkūnai")
    c.say("Žėmo gatvė")
    assert c.rule == "identify.choose_street_one"
    _model(monkeypatch, "yes")
    c.say(VAGUE)
    assert c.identity.profile.street.status != SlotStatus.RESOLVED
    assert c.rule != "identify.ask_house"
    _model_off(monkeypatch)
    c.say("Taip")
    assert c.identity.profile.street.value == "Žeimių g."
    assert c.rule == "identify.ask_house"


def test_a_model_yes_after_the_last_offer_asks_the_offer_again(call, monkeypatch):
    c = call(OFFERED)
    c.say("Laba diena, neveikia internetas")
    _model_off(monkeypatch)
    c.say(VAGUE)  # about something else: the offer is asked again (its second ask)
    assert c.rule == "identify.offer"
    _model(monkeypatch, "yes")
    c.say(VAGUE)  # past the asks limit, yet a yes to check: not the address question
    assert c.identity.customer_id is None
    assert c.rule == "identify.offer"
    _model_off(monkeypatch)
    c.say("Taip")
    assert c.identity.customer_id == "CUST112"


# --- the model's other answers to the read-back, and the turn after -----------------------------


def test_a_model_question_asks_the_read_back_again(call, monkeypatch):
    c = at(call, "ident_confirm")
    _model(monkeypatch, "question")
    c.say(VAGUE)
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"
    _model_off(monkeypatch)
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_a_model_goodbye_does_not_end_the_call(call, monkeypatch):
    c = at(call, "ident_confirm")
    _model(monkeypatch, "farewell")
    c.say(VAGUE)
    assert not c.state.closing.case_closed
    assert c.rule == "identify.address_confirm"


def test_a_name_instead_of_a_yes_commits_nothing(call, monkeypatch):
    c = at(call, "ident_confirm")
    _model(monkeypatch, "value", quote="Jonas", value="Jonas")
    c.say("Čia skambina Jonas")
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"
    _model_off(monkeypatch)
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


# --- the model's refusal: explained, never the end of the call ---------------------------------


def test_a_model_refusal_is_explained_but_never_ends_the_call(call, monkeypatch):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    assert c.rule == "identify.ask_address"
    _model(monkeypatch, "refusal")
    for _ in range(2):
        said = c.say("Nu va dar ko norit")
        assert said.startswith(phrase("identification.phase.why_address", ask="").strip()[:20])
        assert not c.state.closing.case_closed
    assert c.state.identify.refusals == 0
    assert c.rule == "identify.ask_address"


def test_the_callers_own_refusal_twice_still_ends_the_call(call, monkeypatch):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    _model(monkeypatch, "refusal")
    c.say("Nu va dar ko norit")  # the model's: not counted
    _model_off(monkeypatch)
    c.say("Nesakysiu")
    assert not c.state.closing.case_closed
    c.say("Nesakysiu adreso")
    assert c.rule == "identify.give_up.refused"


# --- a part only the model heard -----------------------------------------------------------------


def test_a_model_part_is_heard_then_checked_in_the_registry(call, monkeypatch):
    calls = _model(monkeypatch, "value", parts={"street": ("Dainų", "dainos gat")})
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Ten pas mus dainos gat kažkur")
    assert "reader" in calls, "the reader runs when the rules read nothing"
    assert c.identity.profile.street.value == "Dainų g."  # the registry's name, not the model's
    assert c.identity.profile.street.status != SlotStatus.CONFIRMED
    assert c.identity.customer_id is None
    assert c.rule == "identify.ask_house"


def test_a_model_reading_without_the_callers_words_is_dropped(call, monkeypatch):
    _model(monkeypatch, "farewell", quote="Tilžės", parts={"street": ("Tilžės", "Tilžės")})
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Ten pas mus kažkur toli")
    assert c.identity.profile.street.value is None
    assert not c.state.closing.case_closed  # a goodbye is never taken from the model
    assert not [n for n in c.state.notes.items if n.kind == "name"]
    assert c.rule == "identify.ask_address"


def test_a_model_part_never_replaces_a_confirmed_part(call, monkeypatch):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Šiaulių rajonas")
    c.say("Ginkūnai")
    assert c.identity.profile.city.value == "Ginkūnai"
    _model(monkeypatch, "value", parts={"city": ("Šiauliai", "pas mus")})
    c.say("Ten pas mus gyvenu, kaime")
    assert c.identity.profile.city.value == "Ginkūnai"


def test_a_model_yes_with_a_part_hears_the_part(call, monkeypatch):
    """A model's yes to the address question is no answer, but the street it heard with it is not
    dropped (T31): heard, checked in the registry, confirmed only by the read-back."""
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    _model(monkeypatch, "yes", parts={"street": ("Dainų", "dainos gat")})
    c.say("Pas mus dainos gat kažkur")
    assert c.identity.profile.street.value == "Dainų g."
    assert c.identity.profile.street.status != SlotStatus.CONFIRMED
    assert c.identity.customer_id is None
    assert c.rule == "identify.ask_house"
    _model_off(monkeypatch)
    c.say("5-5")
    assert c.rule == "identify.address_confirm"
    assert c.identity.customer_id is None
