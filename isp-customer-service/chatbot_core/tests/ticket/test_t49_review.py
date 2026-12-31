"""Who gets the ticket: a technician only for a clear fault, what stayed unclear — a colleague who
reviews the call and phones back. Every review reason with its type, its words, its card and its
ticket text; every way out of the contact question; a problem that already has an open ticket."""

import sqlite3

import pytest

FUNCTION = "Peržiūros tiketas"

REVIEW = {
    "nesusikalbame": ("call_unfinished", "Telefonu nepavyko išsiaiškinti visko, ko reikia."),
    "sistemos_neatsako": ("call_unfinished", "Mūsų sistema šiuo metu neatsako"),
    "klientas_negali": ("call_unfinished", "Šių veiksmų dabar atlikti negalite"),
    "vel_neveikia": ("call_unfinished", "Supratau — vis tiek neveikia."),
    "linija_veikia": ("call_unfinished", "Linija rodo, kad internetas iki routerio veikia"),
    "neaiskus_rezultatas": ("call_unfinished", "ar internetas jums dabar veikia normaliai"),
    "neaiskus_gedimas": ("fault_unclear", "Gedimo priežasties telefonu nustatyti nepavyko."),
}
BY_FAULT = [
    "sprendimas_baigtas",
    "telefonu_nepataisoma",
    "klientas_nenori",
    "klientas_praso",
    "padejo_rageli",
]
HEALTHY = ["Gerai", "Visuose įrenginiuose", "Taip, perkroviau"]


def _rows(sql, *args):
    from agent.db_path import database_path

    conn = sqlite3.connect(database_path())
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()


def _ticket(c):
    (row,) = _rows(
        "SELECT ticket_type, summary || ' ' || coalesce(details, '') AS text FROM tickets"
        " WHERE ticket_id = ?",
        c.state.ticket.ticket_id,
    )
    return row


@pytest.fixture
def at_review(diagnosing):
    """The contact question of a review: the line works, the caller says it does not."""

    def _make():
        c = diagnosing("healthy_to_router")
        for text in HEALTHY:
            c.say(text)
        assert c.rule == "ticket.phone_intro", c.rules
        return c

    return _make


@pytest.fixture
def registering(make_state):
    """`registering(reason)` → (state, runtime, created): a registration about to be written."""
    from tests.calls import make_runtime

    def _make(reason, fault="router_hung", heard=(), **ticket):
        created = []

        def tools(name, args):
            created.append((name, args))
            return {"success": True, "ticket_id": "T"}

        state = make_state("+37060012353")
        state.identity.customer_id = "CUST009"
        state.identity.caller_name = "Tomas"
        state.intake.problem_type = "internet_down"
        state.intake.heard_utterances = list(heard)
        state.case.fault = fault
        state.ticket.reason = reason
        for key, value in ticket.items():
            setattr(state.ticket, key, value)
        return state, make_runtime(fake_tools=tools), created

    return _make


# --- the reason and the fault decide the type ----------------------------------------------------


@pytest.mark.parametrize("reason", REVIEW)
def test_what_stayed_unclear_is_never_a_technician(reason):
    """Peržiūros priežastis → peržiūros tipas, nors gedimas aiškus"""
    from agent.ticket_types import for_call, group

    assert for_call("router_hung", reason) == REVIEW[reason][0]
    assert group(for_call("router_hung", reason)) == "perziura"


@pytest.mark.parametrize("reason", BY_FAULT)
@pytest.mark.parametrize(
    ("fault", "kind"),
    [("router_hung", "fault_technician"), ("no_mac_observed", "equipment_replacement")],
)
def test_a_clear_fault_stays_a_technicians(reason, fault, kind):
    """Aiškus gedimas → meistras, kaip ir buvo"""
    from agent.ticket_types import for_call

    assert for_call(fault, reason) == kind


def test_our_network_fault_is_the_networks_whatever_the_reason():
    """Gedimas mūsų tinkle → tinklo komandai su bet kuria priežastimi"""
    from agent.contract.registration import reasons
    from agent.ticket_types import for_call

    for fault in ("switch_unreachable", "node_fault_unregistered"):
        assert {for_call(fault, why) for why in reasons()} == {"network_fault"}


def test_a_technician_asked_for_on_a_working_line_is_sent():
    """Linija veikia, bet klientas pats prašo meistro → meistras"""
    from agent.ticket_types import for_call

    assert for_call("healthy_to_router", "klientas_praso") == "fault_technician"
    assert for_call("healthy_to_router", "linija_veikia") == "call_unfinished"


# --- what the caller hears and what the model is told --------------------------------------------


@pytest.mark.parametrize("reason", REVIEW)
def test_the_caller_hears_why_and_no_technician(registering, reason):
    """Klientas girdi priežastį ir kad paskambins kolega, ne meistras"""
    from agent.decide.rules.ticket import ticket_stage_reply
    from agent.execute.ticket import request_ticket

    state, rt, _ = registering(None)
    request_ticket(state, rt, reason)
    words = ticket_stage_reply(state, rt)
    assert REVIEW[reason][1] in words and "kolega" in words
    assert "meistr" not in words.lower() and "patogiausia" not in words


@pytest.mark.parametrize("reason", REVIEW)
def test_the_card_holds_no_internal_fields(registering, reason):
    """Kalbėtojo kortelė: priežastis yra, meistro ir vidinių laukų nėra"""
    from agent.contract.registration import to_ask
    from agent.execute.ticket import request_ticket
    from agent.speak.context_card import context_card

    state, rt, _ = registering(None)
    request_ticket(state, rt, reason)
    state.turn.directives.ticket = {"kind": "phone_intro", "fallback": ""}
    card = context_card(state, rt)
    assert REVIEW[reason][1] in card and "do NOT promise a technician" in card
    for hidden in (to_ask(reason), "Kolegai paklausti", "Trūko iš kliento", "WHY A TECHNICIAN"):
        assert hidden not in card, hidden
    assert "registering a technician" not in card


def test_nothing_internal_is_heard_in_the_whole_call(at_review):
    """Visas skambutis: nei žodžiuose, nei kortelėse nėra kolegos klausimų ir meistro"""
    from agent.contract.registration import to_ask

    c = at_review()
    c.say("Taip")
    everything = c.heard_everything()
    assert to_ask("linija_veikia") not in everything and "WHY A TECHNICIAN" not in everything
    assert "registruoju meistrą" not in everything.lower()


# --- the ticket's text ---------------------------------------------------------------------------


@pytest.mark.parametrize("reason", [*REVIEW, "nebaigtas"])
def test_the_review_ticket_says_why_and_what_to_ask(registering, reason):
    """Tiketo tekstas: kodėl, skundas, vieta, žodžiai, ko paklausti"""
    from agent.contract.registration import for_the_ticket, to_ask
    from agent.executor_flow import register_ticket_from_state

    state, rt, created = registering(
        reason, heard=["Neveikia internetas", "Nežinau, kur žiūrėti"], contact_phone="+37060012353"
    )
    state.case.facts["_ticket_note"] = "perkrauta, neatsistatė"
    register_ticket_from_state(state, rt)
    ((name, args),) = created
    text = args["problem_description"]
    assert name == "create_ticket"
    assert text.startswith(f"PERŽIŪRA: {for_the_ticket(reason)}.")
    assert " Skundas: " in text and " Vieta: " in text
    assert "„Neveikia internetas“ / „Nežinau, kur žiūrėti“" in text
    assert f"Kolegai paklausti: {to_ask(reason).rstrip('.')}" in text
    assert "tel. +37060012353" in text
    assert "erkrauta, neatsistatė" not in text and "Meistrui" not in text
    assert "Registruota, nes" not in text


def test_a_technicians_ticket_keeps_its_text(registering):
    """Meistro tiketas – kaip buvo, be peržiūros dalių"""
    from agent.executor_flow import register_ticket_from_state

    state, rt, created = registering("sprendimas_baigtas")
    register_ticket_from_state(state, rt)
    text = created[0][1]["problem_description"]
    assert "Registruota, nes: " in text
    assert "PERŽIŪRA" not in text and "Kolegai paklausti" not in text


# --- the number is asked, when to call is not ----------------------------------------------------


@pytest.mark.parametrize("said", ["Taip", "Tiks šis"])
def test_the_number_alone_registers(at_review, said):
    """Numeris tinka → registruojama iškart, laiko neklausiama"""
    c = at_review()
    reply = c.say(said)
    assert c.state.ticket.ticket_id and "Kolega peržiūrės ir paskambins numeriu" in reply
    assert not c.state.ticket.contact_hours and "patogiausia" not in " ".join(c.replies)


def test_another_number_is_read_back_then_registers(at_review):
    """Kitas numeris → „Užrašiau…“ → taip → registruojama"""
    c = at_review()
    assert "Užrašiau" in c.say("Ne, kitu numeriu: 861234567")
    assert not c.state.ticket.ticket_id
    c.say("Taip")
    assert c.state.ticket.ticket_id and c.state.ticket.contact_phone == "861234567"


def test_a_wrong_read_back_is_asked_again(at_review):
    """„Užrašiau…“ → ne → klausiama iš naujo, neregistruojama"""
    c = at_review()
    c.say("Ne, kitu numeriu: 861234567")
    c.say("Ne, ne toks")
    assert not c.state.ticket.ticket_id and c.state.ticket.stage == "phone"


def test_an_unclear_answer_twice_takes_the_callers_number(at_review):
    """Neaišku du kartus → pasakomas skambinančiojo numeris; vis dar neaišku → registruojama juo"""
    c = at_review()
    c.say("Hmm")
    assert c.say("Hmm").endswith("ar tinka?") and not c.state.ticket.ticket_id
    for _ in range(2):
        if c.state.ticket.ticket_id:
            break
        c.say("Hmm")
    assert c.state.ticket.ticket_id and c.state.ticket.contact_phone == "+37060020109"


def test_a_refusal_is_confirmed_without_a_technician(at_review):
    """„Neregistruokit“ → patikslinimas be meistro → ne → atšaukta"""
    c = at_review()
    reply = c.say("Neregistruokite")
    assert "kolega peržiūrėtų" in reply and "meistr" not in reply.lower()
    c.say("Ne, nereikia")
    assert not c.state.ticket.ticket_id


def test_calling_back_themselves_registers_nothing(at_review):
    """„Pats paskambinsiu“ → be tiketo"""
    c = at_review()
    c.say("Gerai, aš paskambinsiu vėliau pats")
    assert c.state.closing.closed_reason == "callback" and not c.state.ticket.ticket_id


def test_a_hang_up_at_the_number_keeps_the_reason(at_review):
    """Padėjo ragelį prie numerio → ta pati priežastis, ne meistras"""
    c = at_review()
    c.session.end_session("hangup")
    assert c.state.ticket.reason == "linija_veikia"
    assert _ticket(c)["ticket_type"] == "call_unfinished"
    row = c.record()
    assert (row["outcome"], row["needs_review"], row["review_reason"]) == (
        "unfinished",
        1,
        "linija_veikia",
    )


def test_a_time_said_with_the_number_stays_in_their_words(at_review):
    """„Taip, tinka, bet po penkių“ → numeris priimtas, laikas matomas tikete"""
    c = at_review()
    c.say("Taip, tinka, bet po penkių")
    assert c.state.ticket.ticket_id and c.state.ticket.contact_phone == "+37060020109"
    assert "bet po penkių" in _ticket(c)["text"]


def test_solving_again_forgets_the_reason(registering):
    """„Pabandom kartu“ kontaktų metu → sena priežastis nelieka"""
    from agent.decide.rules.ticket import abort_ticket_to_solving
    from agent.execute.ticket import request_ticket

    state, rt, _ = registering(None)
    request_ticket(state, rt, "klientas_negali")
    abort_ticket_to_solving(state, rt)
    assert state.ticket.reason is None and state.ticket.contacts_from is None


# --- away from home, the network's fault ---------------------------------------------------------


def test_an_away_caller_who_asked_for_a_technician_gets_one(diagnosing):
    """Ne namie + prašo meistro + „taip“ → meistras"""
    c = diagnosing("router_hung")
    c.say("Gerai")
    c.say("Negaliu, nenamos. Atvažiuokit, sutvarkykit man tą gedimą.")
    assert c.rule == "case.away_offer", c.rules
    c.say("Taip, registruokit.")
    c.session.end_session("hangup")
    assert c.state.ticket.reason == "klientas_praso"
    assert _ticket(c)["ticket_type"] == "fault_technician"
    assert not c.record()["needs_review"]


def test_an_away_caller_who_did_not_ask_is_reviewed(diagnosing):
    """Ne namie ir nežino kada → kolega"""
    c = diagnosing("router_hung")
    for text in ["Gerai", "Taip, galiu.", "Ne, nesu namie", "Nežinau, gal negalėsiu"]:
        c.say(text)
    assert c.state.ticket.reason == "klientas_negali"
    assert "meistr" not in c.replies[-1].lower()
    c.session.end_session("hangup")
    assert _ticket(c)["ticket_type"] == "call_unfinished"


# --- the call the engine ends itself -------------------------------------------------------------


@pytest.mark.parametrize(
    ("trouble", "reason"),
    [(None, "nesusikalbame"), ({"fallback": "end_call"}, "sistemos_neatsako")],
)
def test_a_stuck_call_says_why_it_ended(registering, trouble, reason):
    """Užstrigo: nesusikalbėjome arba mūsų sistemos neatsakė"""
    from agent.closing import _close_stuck

    state, rt, created = registering(None, fault=None)
    state.turn.tool_trouble = trouble
    _close_stuck(state, rt)
    assert state.ticket.reason == reason
    assert created[-1][1]["ticket_type"] == "call_unfinished"


def test_a_stuck_call_keeps_what_was_decided(registering):
    """Užstrigo registruojant meistrą → lieka meistras"""
    from agent.closing import stuck_reason

    state, _rt, _ = registering("telefonu_nepataisoma", stage="phone")
    assert stuck_reason(state) == "telefonu_nepataisoma"


# --- the problem already has an open ticket ------------------------------------------------------


def _with_open(state, problem="internet_down"):
    state.identity.open_tickets = [
        {
            "ticket_id": "TKT1",
            "ticket_type": "call_unfinished",
            "problem_type": problem,
            "status": "open",
            "created_at": "2026-12-01T10:00:00",
        }
    ]


def test_a_review_goes_onto_the_open_ticket(registering):
    """Ta pati problema → pastaba atvirame tikete, ne naujas"""
    from agent.call_record.outcome import derive
    from agent.executor_flow import register_ticket_from_state

    state, rt, created = registering("nesusikalbame")
    _with_open(state)
    register_ticket_from_state(state, rt)
    ((name, args),) = created
    assert name == "append_ticket_note" and args["ticket_id"] == "TKT1"
    assert args["note"].startswith("PERŽIŪRA: ")
    out = derive(state)
    assert (out.outcome, out.needs_review, out.review_reason) == (
        "ticket_appended",
        True,
        "nesusikalbame",
    )


def test_another_problem_gets_its_own_ticket(registering):
    """Kita problema → naujas tiketas"""
    from agent.executor_flow import register_ticket_from_state

    state, rt, created = registering("nesusikalbame")
    _with_open(state, problem="tv")
    register_ticket_from_state(state, rt)
    assert [name for name, _ in created] == ["create_ticket"]


def test_a_repeat_call_about_a_review_waits_for_a_colleague(registering):
    """Skambina dėl peržiūros tiketo → „laukia kolegos“, ne „laukia meistro“"""
    from agent.inform import inform_text

    state, rt, _ = registering(None)
    _with_open(state)
    text = inform_text(state, rt, "open_ticket_exists")
    assert "laukia kolegos peržiūros" in text and "meistr" not in text


def test_a_technician_is_not_sunk_into_an_open_review(registering):
    """Reikia meistro, o atviras tik peržiūros tiketas → naujas meistro tiketas, peržiūroje jo numeris"""
    from agent.call_record.outcome import derive
    from agent.executor_flow import register_ticket_from_state

    state, rt, created = registering("klientas_praso")
    _with_open(state)
    register_ticket_from_state(state, rt)
    (new, args), (noted, note) = created
    assert new == "create_ticket" and args["ticket_type"] == "fault_technician"
    assert noted == "append_ticket_note" and note["ticket_id"] == "TKT1"
    assert state.ticket.ticket_id in note["note"]
    assert state.closing.appended_ticket_id is None
    assert derive(state).outcome == "ticket"


def test_a_technician_goes_onto_the_open_technicians_ticket(registering):
    """Atviri abu → papildomas meistro tiketas, trečio nekuriama"""
    from agent.executor_flow import register_ticket_from_state

    state, rt, created = registering("klientas_praso")
    _with_open(state)
    review = state.identity.open_tickets[0]
    state.identity.open_tickets.append(
        {**review, "ticket_id": "TKT2", "ticket_type": "fault_technician"}
    )
    register_ticket_from_state(state, rt)
    assert [(name, args["ticket_id"]) for name, args in created] == [("append_ticket_note", "TKT2")]


def test_a_ticket_that_was_not_made_is_not_noted(registering):
    """Meistro tiketas nesukurtas → peržiūros tikete apie jį nerašoma"""
    from agent.executor_flow import register_ticket_from_state

    from tests.calls import make_runtime

    state, _rt, _ = registering("klientas_praso")
    _with_open(state)
    called = []

    def down(name, args):
        called.append(name)
        return {"success": False, "error": "down"}

    register_ticket_from_state(state, make_runtime(fake_tools=down))
    assert not state.ticket.ticket_id and "append_ticket_note" not in called


# --- a second address in the same call -----------------------------------------------------------


def test_another_address_starts_with_no_ticket_state(registering):
    """Pastaba dėl pirmo adreso, tada kitas adresas → „Užregistravau“ su laiku, ne „Papildžiau“"""
    from agent.decide.rules.identification import reopen_identification
    from agent.execute.ticket import finish_ticket_dialogue, request_ticket

    state, rt, created = registering("nesusikalbame", contacts_from=1)
    state.closing.appended_ticket_id = "TKT1"
    reopen_identification(state, rt, "Skambinu dėl kito adreso")
    assert state.ticket.reason is None and state.ticket.contacts_from is None

    state.identity.customer_id = "CUST010"
    state.case.fault = "router_hung"
    request_ticket(state, rt, "klientas_praso")
    state.ticket.contact_phone, state.ticket.contact_hours = "+37060012353", "po 17 val."
    words = finish_ticket_dialogue(state, rt)
    assert [name for name, _ in created] == ["create_ticket"]
    assert words.startswith("Užregistravau.") and "po 17 val" in words
