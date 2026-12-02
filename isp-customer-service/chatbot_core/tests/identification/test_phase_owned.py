"""Identifikacijos fazė su tikslu (D-23, `PHASE_OWNED=identify`) — the real graph.

The live call of 2026-11-30 (findings #105–#110), the Ginkūnai narrowing, every answer kind to
the engine's address confirmation and the turn after it, the safety cap and the callback
request (variant A), the speaker's off-goal question replaced, and the old path with the flag
off. The speaking LLM answers `‹LLM›` unless a test gives its words.
"""

import json

import pytest
from agent.contract.locale import phrase

FUNCTION = "Identifikacijos fazė"

UNKNOWN = "+37000000000"  # a number no customer has: no phone candidate, a callback is possible


@pytest.fixture(autouse=True)
def _phase_owned(monkeypatch):
    monkeypatch.setenv("PHASE_OWNED", "identify")


def _before_identified(c) -> str:
    """Everything said and shown to the model until the customer was committed."""
    upto = next(
        (i for i, e in enumerate(c.tracer.events) if e.get("action") == "committed"),
        len(c.tracer.events),
    )
    cards = [e.get("card") or "" for e in c.tracer.events[:upto] if e["type"] == "llm_input"]
    said = [e.get("text") or "" for e in c.tracer.events[:upto] if e["type"] == "agent_reply"]
    return "\n".join(cards + said).lower()


# --- the live call of 2026-11-30 ------------------------------------------------------------


def test_live_call_1130_address_first_then_name(call):
    c = call(UNKNOWN)
    assert c.say("Ne iki internetos Dainų gatvė.") == phrase(
        "identification.phase.note_confirm", heard="Dainų g., Šiauliai"
    )
    assert c.rule == "identify.note_confirm"
    c.say("Taip.")
    assert c.rule == "identify.ask_house"
    c.say("Pink.")  # ASR's „penki"
    assert c.identity.profile.house.value == "5"
    assert c.rule == "identify.ask_apartment"
    c.say("Tenki.")
    assert c.identity.profile.apartment.value == "5"
    assert c.rule == "identify.address_confirm"
    c.say("Mhm")  # a yes to the engine's own confirmation
    assert c.identity.customer_id == "CUST102"
    assert c.identity.address_confirmed
    assert c.rule == "identification.caller_name"
    c.say("Tomas, manau, varnas.")
    assert c.identity.caller_name == "Tomas"
    assert c.rule == "identification.name_confirm"
    heard = _before_identified(c)
    for word in ("lemput", "kabel", "žingsnis", "ar mane girdite"):
        assert word not in heard


def test_name_said_before_identification_is_noted_and_said_back(call):
    c = call(UNKNOWN)
    c.say("Laba diena, Rasa, manau vardas, neveikia internetas")
    assert [n.value for n in c.state.notes.items if n.kind == "name"] == ["Rasa"]
    c.say("Dainų gatvė 5 butas 5")
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"
    assert c.rule == "identification.name_confirm"
    assert c.identity.caller_name == "Rasa"


# --- the Ginkūnai narrowing (Šiaulių r. → kaimas → gatvė iš kelių) --------------------------


def test_ginkunai_narrowing(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    assert c.rule == "identify.ask_address"
    assert c.say("Šiaulių rajonas") == phrase(
        "identification.phase.ask_village", choices="Bubiai, Ginkūnai ar Vinkšnėnai"
    )
    c.say("Ginkūnai")
    assert c.rule == "identify.ask_street"
    assert c.say("Žėmo gatvė") == phrase(
        "identification.phase.choose_street_one", place="Ginkūnai", street="Žeimių g."
    )
    c.say("Taip")
    assert c.rule == "identify.ask_house"
    c.say("12")
    assert c.rule == "identify.ask_apartment"
    c.say("6")
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST109"


def test_street_in_another_locality_is_offered_there(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Šiauliai")
    assert c.rule == "identify.ask_street"
    c.say("Žeimių gatvė")
    assert c.rule == "identify.locality_elsewhere"
    c.say("Taip")
    assert c.identity.profile.city.value == "Ginkūnai"
    assert c.rule == "identify.ask_house"


# --- every answer kind to the address confirmation, and the turn after ----------------------


def _at_confirm(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė 5 butas 5")
    assert c.rule == "identify.address_confirm"
    return c


def test_confirm_yes_commits_then_the_name(call):
    c = _at_confirm(call)
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"
    assert c.rule == "identification.caller_name"
    c.say("Mano vardas Rasa")
    assert c.rule == "identification.name_confirm"


def test_confirm_no_asks_again_then_a_new_dictation_is_confirmed(call):
    c = _at_confirm(call)
    c.say("Ne")
    assert c.identity.customer_id is None
    assert c.rule == "identify.ask_house"
    c.say("5 butas 5")
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_confirm_new_value_replaces_the_flat(call):
    c = _at_confirm(call)
    c.say("Ne, butas 7")
    assert c.identity.profile.apartment.value == "7"
    assert c.rule == "identify.address_confirm"
    assert "butas 7" in c.replies[-1]
    c.say("Taip")
    assert c.identity.customer_id == "CUST002"


def test_confirm_question_is_answered_and_the_confirm_stays(call):
    c = _at_confirm(call)
    reply = c.say("O kam jums reikia adreso?")
    assert c.rule == "identify.address_confirm"
    assert reply.startswith(phrase("identification.phase.answer_question", ask="")[:20])
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_confirm_refusal_says_why_once_then_a_yes_still_commits(call):
    c = _at_confirm(call)
    reply = c.say("Nesakysiu")
    assert c.rule == "identify.address_confirm"
    assert reply.startswith("Be adreso negaliu")
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_second_refusal_ends_with_the_reason(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Nesakysiu")
    assert c.rule == "identify.ask_address"
    c.say("Nesakysiu adreso")
    assert c.rule == "identify.give_up.refused"
    assert c.state.closing.is_complete
    c.session.end_session("hangup")
    rec = c.record()
    assert rec["unidentified_reason"] == "caller_refused"


def test_confirm_farewell_ends_with_a_callback_request(call):
    c = _at_confirm(call)
    reply = c.say("Viso gero")
    assert c.rule == "identify.give_up.farewell"
    assert reply == phrase("identification.phase.give_up")
    assert c.state.closing.is_complete
    c.session.end_session("hangup")
    rec = c.record()
    assert rec["unidentified_reason"] == "callback_requested"
    assert rec["needs_review"]


def test_confirm_hang_up_keeps_what_was_heard(call):
    c = _at_confirm(call)
    c.session.end_session("hangup")
    rec = c.record()
    assert rec["outcome"] in ("unidentified", "abandoned")
    summary = json.loads(rec["summary"])["identifikacija_nepavyko"]
    assert summary["gatve"] == "Dainų g." and summary["namas"] == "5" and summary["butas"] == "5"
    assert summary["telefonas"] == UNKNOWN


# --- the note confirmation -------------------------------------------------------------------


def test_note_denied_drops_the_street_and_asks_the_address(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas, Dainų gatvė")
    assert c.rule == "identify.note_confirm"
    c.say("Ne")
    assert c.identity.profile.street.value is None
    assert c.rule == "identify.ask_address"
    c.say("Tilžės gatvė 60 butas 7")
    assert c.rule == "identify.address_confirm"


def test_note_corrected_takes_the_new_street(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas, Dainų gatvė")
    c.say("Ne, Tilžės gatvė 60 butas 7")
    assert c.identity.profile.street.value == "Tilžės g."
    assert c.rule == "identify.address_confirm"


# --- progress, not counts ----------------------------------------------------------------------


def test_partial_address_is_never_a_reason_to_end(call, monkeypatch):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė 5")
    assert c.rule == "identify.ask_apartment"
    asks = [c.say(text) for text in ("Nežinau", "Palaukite", "Hmm", "Nežinau tiksliai")]
    assert not c.state.closing.case_closed
    assert all(r == "identify.ask_apartment" for r in c.rules[-4:])
    assert len(set(asks)) >= 3  # asked in other words, not the same sentence
    c.say("5")
    assert c.rule == "identify.address_confirm"
    assert c.state.identify.stale_turns == 0


def test_safety_cap_requests_a_callback(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė 5")
    for _ in range(6):
        c.say("Nežinau")
        if c.state.closing.is_complete:
            break
    assert c.rule == "identify.give_up.no_progress"
    c.session.end_session("hangup")
    rec = c.record()
    assert rec["unidentified_reason"] == "callback_requested"
    summary = json.loads(rec["summary"])["identifikacija_nepavyko"]
    assert summary["perskambinti"] is True
    assert summary["gatve"] == "Dainų g." and summary["telefonas"] == UNKNOWN


def test_hidden_number_gives_up_without_promising_a_callback(call):
    c = call("unknown")
    c.say("Neveikia internetas")
    c.say("Dainų gatvė 5")
    for _ in range(6):
        c.say("Nežinau")
        if c.state.closing.is_complete:
            break
    assert c.replies[-1] == phrase("identification.phase.give_up_no_number")
    assert c.state.closing.unidentified_reason != "callback_requested"


# --- the speaker words the step, never another question ----------------------------------------


def test_speaker_off_goal_question_is_replaced(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    reply = c.say("Dainų gatvė", llm="Supratau. Ar dega lemputės ant maršrutizatoriaus?")
    assert c.rule == "identify.ask_house"
    assert reply == phrase("identification.phase.ask_house", place="Dainų g., Šiauliai")
    assert any(e.get("move") == "step_phrased_rejected" for e in c.of("case"))


def test_speaker_on_goal_wording_is_kept(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    words = "Supratau, Dainų gatvė Šiauliuose. Koks jūsų namo numeris?"
    assert c.say("Dainų gatvė", llm=words) == words


def test_card_holds_only_the_address_before_identification(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė")
    card = c.llm_cards[-1]
    assert "ADDRESS" in card and "GOAL:" in card
    assert "street: Dainų g." in card
    assert "KNOWN" not in card and "THE CASE" not in card


# --- the flag off: the old ladder is unchanged ---------------------------------------------


def test_flag_off_keeps_the_old_path(call, monkeypatch):
    monkeypatch.delenv("PHASE_OWNED", raising=False)
    c = call("+37060020112")
    c.say("Laba diena, neveikia internetas")
    assert c.rule == "identification.address_move"
    assert not any(r.startswith("identify.") for r in c.rules)
    assert c.state.identify.active is False and not c.state.notes.items


def test_phone_candidate_is_offered_first(call):
    c = call("+37060020112")
    c.say("Laba diena, neveikia internetas")
    assert c.rule == "identify.offer"
    c.say("Taip")
    assert c.identity.customer_id == "CUST112"


# --- the identification reader (LLM signals, D-23 §„Kur LLM padeda") ------------------------


def _reader(monkeypatch, reply):
    from agent.perceive import understand

    monkeypatch.setenv("IDENT_READER", "on")
    calls = []

    def fake(messages, **kw):
        calls.append(messages)
        return reply

    monkeypatch.setattr("src.services.llm.client.llm_json_completion", fake)
    return understand, calls


def test_reader_part_is_heard_then_checked_in_the_registry(call, monkeypatch):
    _, calls = _reader(
        monkeypatch,
        {
            "parts": [
                {"part": "street", "value": "Dainų", "quote": "dainos gat", "confidence": 0.8}
            ],
            "answer": "value",
            "name": None,
        },
    )
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Ten pas mus dainos gat kažkur")
    assert calls, "the reader runs when the rules read nothing"
    assert c.identity.profile.street.value == "Dainų g."  # the registry's name, not the model's
    assert c.identity.customer_id is None
    assert c.rule == "identify.ask_house"


def test_reader_without_the_callers_words_is_dropped(call, monkeypatch):
    _reader(
        monkeypatch,
        {
            "parts": [{"part": "street", "value": "Tilžės", "quote": "Tilžės", "confidence": 0.9}],
            "answer": "farewell",
            "name": {"value": "Jonas", "quote": "Jonas"},
        },
    )
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Ten pas mus kažkur toli")
    assert c.identity.profile.street.value is None
    assert not c.state.closing.case_closed  # a goodbye is never taken from the model
    assert not [n for n in c.state.notes.items if n.kind == "name"]
    assert c.rule == "identify.ask_address"


def test_speaker_gets_the_identify_step_skill(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    assert [e.get("skill") or e.get("name") for e in c.of("skill")][-1] == "identify_step"


# --- review fixes: corrections, derived locality, the reader, a reopened identification -----


def test_street_corrected_at_the_house_question(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė")
    assert c.rule == "identify.ask_house"
    c.say("Ne, Tilžės gatvė 60")
    assert c.identity.profile.street.value == "Tilžės g."
    assert c.identity.profile.house.value == "60"
    assert c.rule == "identify.ask_apartment"


def test_derived_locality_goes_with_its_street(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė")
    assert c.identity.profile.city.value == "Šiauliai"  # derived from Dainų
    c.say("Ne, Žeimių gatvė 12")
    assert c.identity.profile.city.value == "Ginkūnai"
    assert c.rule == "identify.ask_apartment"  # no „radau kitur — ar ten?" round


def test_reader_never_replaces_a_confirmed_part(call, monkeypatch):
    _reader(
        monkeypatch,
        {
            "parts": [{"part": "city", "value": "Šiauliai", "quote": "pas mus", "confidence": 0.9}],
            "answer": "value",
            "name": None,
        },
    )
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Šiaulių rajonas")
    c.say("Ginkūnai")
    c.say("Ten pas mus gyvenu, kaime")
    assert c.identity.profile.city.value == "Ginkūnai"
    assert any(e.get("action") == "llm_part_ignored" for e in c.of("identify"))


def test_reopened_identification_starts_the_phase_over(call):
    c = _at_confirm(call)
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"
    c.state.identify.stale_turns = 4  # what the first address cost
    from agent.decide.rules.identification import reopen_identification

    def reopen(state, rt):
        reopen_identification(state, rt, "Ne, skambinu dėl Tilžės gatvė 60 butas 7")

    c.session._write_between_turns(reopen)
    assert c.state.identify.active and c.state.identify.stale_turns == 0
    c.say("Tilžės gatvė 60 butas 7")
    assert c.rule == "identify.address_confirm"  # said in the phase: no „Minėjote …?"


# --- the phone offer is patient (eval S1, I1, S8 with the flag on) --------------------------


def test_offer_survives_an_answer_to_another_question(call):
    c = call("+37060020105")
    c.say("Labas, neveikia internetas")
    assert c.rule == "identify.offer"
    c.say("Prieš valandą dingo, po nieko ypatingo")
    assert c.rule == "identify.offer"  # asked again, in other words
    assert c.state.intake.anamnesis_raw  # what was said is kept
    c.say("Taip")
    assert c.identity.customer_id == "CUST105"
    c.say("Jonas, taip, aš sutartį sudaręs")
    assert c.identity.caller_name == "Jonas"


def test_offer_taken_by_this_address(call):
    c = call("+37060020105")
    c.say("Labas, neveikia internetas")
    c.say("Vakar vakare, po audros")
    assert c.rule == "identify.offer"
    c.say("Taip, dėl šito adreso")
    assert c.identity.customer_id == "CUST105"


def test_offer_late_yes_is_checked_not_guessed(call):
    c = call("+37060020101")
    c.say("Labas, neveikia internetas")
    c.say("Vakar pastebėjau")
    c.say("Hmm, kaip čia pasakius")
    assert c.rule == "identify.ask_address"  # the offer was asked twice
    c.say("Taip")
    assert c.rule == "identify.offer"  # a bare yes to „pasakykite adresą" is confirmed
    c.say("Taip")
    assert c.identity.customer_id == "CUST101"


def test_name_or_role_is_no_street(call):
    c = call(UNKNOWN)
    c.say("Labas, neveikia internetas")
    assert c.rule == "identify.ask_address"
    c.say("Petras, nuomininkas")
    assert not c.identity.profile.street.value
    c.say("Andrius")
    assert not c.identity.profile.street.value
    assert c.rule == "identify.ask_address"
