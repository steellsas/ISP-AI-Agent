"""T31 stage two: the answer kinds the T27 calls found unread (contract 2.1, 2.3.9, 2.4.2).

A refusal of the technician (#123), a question to an offer is no consent (B), „I can now" heard
after „not now" or only by the model (#126). Each through the real graph, with the turn after.
The closing question's mixed turns (#124, #130) are in `closing/test_closing_question.py`.
"""

import pytest

FUNCTION = "Vienas klausimas, vienas savininkas: atsakymų rūšys"

F = "Taip, galiu."
TO_THE_TICKET = ["Gerai", F, F, "Dega žalia", "Perkišau laidą", "Neveikia"]


# --- #123: „Nebenoriu meistro" to the registration -----------------------------------------------


@pytest.mark.parametrize(
    "said", ["Nebenoriu meistro. Nieko nereikia.", "Nebenoriu.", "Nenoriu meistro"]
)
def test_a_refusal_of_the_technician_is_asked_once_then_nothing_is_registered(diagnosing, said):
    c = diagnosing("link_down_local")
    for text in TO_THE_TICKET:
        c.say(text)
    assert c.rule == "ticket.phone_intro"
    reply = c.say(said)
    assert c.rule == "ticket.cancel_confirm" and "ar tikrai nereikia" in reply
    c.say("Ne, nereikia.")
    assert c.rule == "ticket.cancelled"
    assert c.state.closing.closed_reason == "declined" and c.state.ticket.ticket_id is None


def test_a_yes_after_the_refusal_round_goes_on_registering(diagnosing):
    c = diagnosing("link_down_local")
    for text in TO_THE_TICKET:
        c.say(text)
    c.say("Nebenoriu meistro")
    c.say("Taip, registruokit")
    assert c.state.ticket.stage in ("phone", "hours") and not c.state.closing.case_closed


# --- B: a question to the offer is no consent ------------------------------------------------------


def _at_the_handover_offer(diagnosing):
    c = diagnosing("active_outage")
    for text in ["Gerai", "Rasam anavardas.", "Tai koks gedimas?", "Kodas nevyk internetas."]:
        c.say(text)
    c.say("Kažkas")
    assert c.rule == "inform.handover_offer"
    return c


@pytest.mark.parametrize("said", ["O kodėl taip yra?", "Ar taip visada būna?"])
def test_a_question_holding_a_yes_is_answered_and_the_offer_stands(diagnosing, said):
    c = _at_the_handover_offer(diagnosing)
    c.say(said)
    assert c.rule == "inform.handover_explain"
    assert c.state.ticket.stage is None and c.state.ticket.ticket_id is None
    c.say("Ne")
    assert c.state.closing.case_closed and c.state.ticket.ticket_id is None


def test_a_yes_that_opens_the_question_still_registers(diagnosing):
    c = _at_the_handover_offer(diagnosing)
    c.say("Taip, o kada paskambins?")
    assert c.state.ticket.stage == "phone"


@pytest.mark.parametrize(
    ("said", "answer"),
    [
        ("O kodėl taip yra?", None),
        ("Ar taip visada būna?", None),
        ("O kodėl ne?", None),
        ("Taip, ir kada paskambinsit?", "yes"),
        ("Gal registruokit, kada atvažiuos?", "yes"),
        ("Nereikia, kam man to?", "no"),
        ("Taip", "yes"),
        ("Ne", "no"),
        ("Ne. Taip, registruokit.", "yes"),
    ],
)
def test_the_consent_reader_takes_no_action_from_a_question(said, answer):
    from agent.perceive.detectors import detect_ticket_consent

    assert detect_ticket_consent(said) == answer


# --- #126: „Negaliu dabar. Ai, galiu." ----------------------------------------------------------


def _model_heard(monkeypatch, fact, value, quote):
    data = {
        "type": "answer",
        "facts": {fact: value},
        "quotes": {fact: quote},
        "step": {"label": value, "is_answer": True, "confidence": 0.9},
        "status": None,
        "understood": "",
        "confusion": "",
        "confidence": 0.9,
        "hedged": [],
    }
    monkeypatch.setattr("agent.perceive.understand.enabled", lambda: True)
    monkeypatch.setattr("agent.perceive.parts.read", lambda *a, **k: data)


def _model_off(monkeypatch):
    monkeypatch.setattr("agent.perceive.understand.enabled", lambda: False)


def _asked_when(diagnosing):
    c = diagnosing("no_mac_observed")
    c.say("Gerai")
    c.say("Negaliu dabar.")
    assert c.rule == "case.ask_when"
    return c


@pytest.mark.parametrize(
    "said",
    ["Negaliu dabar. Ai, galiu.", "Negaliu dabar. Ai, galiu. Einu prie routerio, palaukite."],
)
def test_i_can_after_all_starts_the_step(diagnosing, said):
    c = _asked_when(diagnosing)
    c.say(said)
    assert c.rule == "case.check_lights" and c.state.case.facts.get("reachable") == "yes"
    c.say("Nedega nė viena")
    assert c.rule == "case.check_power"


def test_a_can_only_the_model_heard_is_asked_back(diagnosing, monkeypatch):
    c = _asked_when(diagnosing)
    _model_heard(monkeypatch, "reachable", "yes", "dabar tai jau")
    reply = c.say("Negaliu dabar. Nu ai, dabar tai jau.")
    assert c.rule == "case.confirm" and reply.endswith("Tai dabar galite prie jo prieiti?")
    assert c.state.case.facts.get("reachable") == "no"
    _model_off(monkeypatch)
    c.say("Taip")
    assert c.rule == "case.check_lights" and c.state.case.facts.get("reachable") == "yes"


def test_a_no_to_the_asked_back_can_keeps_the_later(diagnosing, monkeypatch):
    c = _asked_when(diagnosing)
    _model_heard(monkeypatch, "reachable", "yes", "dabar tai jau")
    c.say("Negaliu dabar. Nu ai, dabar tai jau.")
    _model_off(monkeypatch)
    c.say("Ne")
    assert c.state.case.facts.get("reachable") == "no"
    assert c.rule != "case.check_lights"


@pytest.mark.parametrize(
    ("said", "can"),
    [
        ("Negaliu dabar. Ai, galiu.", True),
        ("Negaliu dabar. Ai, galiu. Einu prie routerio, palaukite.", True),
        ("Ai, galiu. Ne, negaliu dabar.", False),
        ("Negaliu dabar.", False),
        ("Einu prie routerio, palaukite.", False),
        ("Šiandien galiu dabar", True),
    ],
)
def test_the_last_word_on_reaching_the_router_counts(said, can):
    from agent.perceive.detectors import can_now_after_all

    assert can_now_after_all(said) is can


# --- S9c: „gedimo nebėra" answering „Ar tikrai baigti?" at the fix check ---------------------


@pytest.mark.parametrize(
    "said",
    [
        "Man gedimo nebėra, aš išsprendžiau, viskas susitvarkė, ačiū, viso gero.",
        "Gedimo nebėra, viskas susitvarkė, ačiū",
    ],
)
def test_the_fix_said_to_the_end_confirm_closes_as_solved(diagnosing, said):
    """The end confirm owns the turn (D-31) and hands the result to the Case (eval S9c): solved,
    no ticket; the turn after it ends the call."""
    from tests.diagnosis.test_client_side import OTHERS_WORK_PHONE

    c = diagnosing("healthy_to_router")
    for text in [*OTHERS_WORK_PHONE, "Išjungtas", "Įjungiau"]:
        c.say(text)
    assert c.state.case.awaiting == "restored"
    c.say("Ačiū, viso gero")
    assert c.rule == "dialog.confirm_end"
    c.say(said)
    assert c.state.case.facts.get("restored") == "yes" and c.state.ticket.ticket_id is None
    c.say("Ne, ačiū")
    assert c.session.is_complete and c.state.closing.closed_reason == "resolved"
    assert c.state.ticket.ticket_id is None


RESULT = "Man gedimo nebėra, aš išsprendžiau, viskas susitvarkė, ačiū, viso gero."


def _model_reads_the_result(monkeypatch):
    """The model reads `restored=yes` from RESULT, as it did in eval S9c (the keyword readers
    have no words for it)."""
    from agent.perceive import perception

    real = perception.read_turn

    def read_turn(state, rt, utterance):
        out = real(state, rt, utterance)
        if utterance == RESULT:
            state.turn.perception = {
                **(state.turn.perception or {}),
                "utterance": utterance,
                "facts": {"restored": {"value": "yes", "quote": utterance}},
            }
        return out

    monkeypatch.setattr(perception, "read_turn", read_turn)


def test_the_fix_said_to_the_end_confirm_before_the_check_closes_as_solved(diagnosing, monkeypatch):
    """The eval S9c path: an earlier check said „neveikia", the next fix is done, and the result
    comes to „Ar tikrai baigti?" before the check is asked. What perceive overheard is handed to
    the Case with the turn: solved, no ticket."""
    from tests.diagnosis.test_client_side import OTHERS_WORK_PHONE

    _model_reads_the_result(monkeypatch)

    c = diagnosing("healthy_to_router")
    for text in [*OTHERS_WORK_PHONE, "Išjungtas", "Įjungiau"]:
        c.say(text)
    assert c.state.case.awaiting == "restored"
    for text in [
        "Ne, internetas nepradėjo veikti",
        "Atsidarė",
        "Neprisijungęs prie nieko",
        "Prisijungiau",
    ]:
        c.say(text)
    c.say("Ne, neveikia")
    assert c.rule == "case.wifi_forget" and c.state.case.facts.get("restored") == "no"
    c.say("Matau")
    c.say("Pristigiau")
    c.say("Jau padariau viską, ačiū, viso gero")
    assert c.rule == "dialog.confirm_end"
    c.say(RESULT)
    assert c.state.case.facts.get("restored") == "yes" and c.state.ticket.ticket_id is None
    assert c.rule != "case.verify"
    c.say("Ne, ačiū")
    assert c.session.is_complete and c.state.closing.closed_reason == "resolved"
    assert c.state.ticket.ticket_id is None


def test_a_no_to_the_end_confirm_is_not_handed_to_the_case(diagnosing):
    """Only the result is handed over: „Ne, dar ne" keeps the call on the check."""
    from tests.diagnosis.test_client_side import OTHERS_WORK_PHONE

    c = diagnosing("healthy_to_router")
    for text in [*OTHERS_WORK_PHONE, "Išjungtas", "Įjungiau", "Ačiū, viso gero"]:
        c.say(text)
    c.say("Ne, dar ne")
    assert not c.session.is_complete and "restored" not in c.state.case.facts
