"""The call's record wherever it stops: what was complained of, found, done, where it stopped,
what is missing and what the colleague asks."""

import json

import pytest

FUNCTION = "Skambučio istorija"

F = "Taip, galiu."
FIXED = ["Gerai", "Taip, galiu prieiti", "Taip, galiu prieiti", "Perkroviau", "Taip, veikia"]
DEAD = [
    "Gerai",
    F,
    F,
    "Nedega nė viena",
    "Maitinimo laidas įkištas tvirtai.",
    "Ne, ir kitoje rozetėje nedega.",
    "Neturiu kompiuterio.",
]


def _ended(c, turns=()):
    for text in turns:
        c.say(text)
    c.session.end_session("hangup")
    row = c.record()
    return row, json.loads(row["summary"])


@pytest.mark.parametrize(
    "turns",
    [
        pytest.param([], id="pasisveikinant"),
        pytest.param(["Neveikia internetas"], id="identifikacijoje"),
        pytest.param(["Neveikia internetas", "Tilžės gatvė 60"], id="adrese"),
    ],
)
def test_a_cut_before_identification_is_on_the_list(call, turns):
    """Nutrūko iki atpažinimo → peržiūrai"""
    row, _ = _ended(call(), turns)
    assert row["needs_review"] == 1 and row["review_reason"] and not row["ticket_id"]


@pytest.mark.parametrize(
    ("turns", "place"),
    [
        pytest.param(["Gerai"], "gedim", id="analizėje"),
        pytest.param(["Gerai", "Taip, galiu prieiti"], "gedim", id="vidury taisymo"),
    ],
)
def test_a_cut_mid_fix_says_where_and_what_to_ask(diagnosing, turns, place):
    """Nutrūko taisant → vieta, žodžiai, ko paklausti"""
    row, summary = _ended(diagnosing("router_hung"), turns)
    rec = summary["istorija"]
    assert row["review_reason"] == "nebaigtas" and row["ticket_id"]
    assert rec["priezastis"] == "nebaigtas" and place in rec["vieta"]
    assert rec["zodziai"][-1] == turns[-1] and rec["paklausti"]


def test_an_unanswered_offer_is_not_what_we_miss(diagnosing):
    """Nutrūko prie pasiūlymo → kolegai ne pasiūlymo tekstas, o ką tikrinti toliau"""
    c = diagnosing("dhcp_silent")
    _row, summary = _ended(c, ["Gerai", "Turiu telefoną."])
    rec = summary["istorija"]
    assert c.state.case.awaiting == "guide_agreed"
    assert rec["truko"] == [] and rec["paklausti"].startswith("Ar tebeneveikia?")


def test_an_unanswered_question_is_asked_by_the_colleague(diagnosing):
    """Nutrūko laukiant atsakymo → „ko trūko“ ir „ko paklausti“ pagal tą žingsnį, be nurodymo"""
    c = diagnosing("no_mac_observed")
    _row, summary = _ended(c, ["Gerai", F, F])
    rec = summary["istorija"]
    assert c.state.case.awaiting and rec["truko"]
    assert not rec["truko"][0].lower().startswith("patikrinkite")
    assert "maitinimo laidas" in rec["paklausti"]
    assert len(rec["aisku"]) == len(set(rec["aisku"]))


def test_a_cut_after_a_review_conclusion_keeps_its_reason(diagnosing):
    """Nutrūko po išvados → ta pati priežastis įraše"""
    row, summary = _ended(
        diagnosing("healthy_to_router"), ["Gerai", "Visuose įrenginiuose", "Taip, perkroviau"]
    )
    assert row["review_reason"] == summary["istorija"]["priezastis"] == "linija_veikia"


@pytest.mark.parametrize(
    "more",
    [
        pytest.param([], id="po išvados"),
        pytest.param(["Taip"], id="prie numerio"),
        pytest.param(["Taip", "Taip"], id="prie laiko"),
        pytest.param(["Taip", "Taip", "Bet kada"], id="uždaryme"),
    ],
)
def test_a_technicians_ticket_is_never_on_the_list(diagnosing, more):
    """Meistras jau nuspręstas → į peržiūrą nepatenka, kad ir kur nutrūko"""
    row, summary = _ended(diagnosing("no_mac_observed"), DEAD + more)
    assert row["outcome"] == "ticket" and not row["needs_review"]
    assert summary["istorija"]["priezastis"] == "telefonu_nepataisoma"
    assert summary["istorija"]["paklausti"] is None


def test_a_solved_call_says_what_helped(diagnosing):
    """Išspręsta → kas padėjo, be „ko trūko“"""
    row, summary = _ended(diagnosing("router_hung"), FIXED)
    rec = summary["istorija"]
    assert row["outcome"] == "resolved" and not row["needs_review"]
    assert rec["padejo"] and rec["padejo"] in rec["padaryta"]
    assert rec["skundas"] and rec["rasta"]
    assert not rec["neaisku"] and not rec["truko"] and rec["paklausti"] is None


def test_an_error_after_a_technicians_ticket_adds_no_review(make_state):
    """Techninė klaida, bet meistras užregistruotas → klaida, ne peržiūra"""
    from agent.call_record.outcome import derive

    def outcome(kind, reason):
        s = make_state("+37060012353")
        s.identity.customer_id = "CUST009"
        s.case.fault = "router_hung"
        s.ticket.ticket_id, s.ticket.ticket_type, s.ticket.reason = "T", kind, reason
        o = derive(s, technical_error=True)
        return o.outcome, o.needs_review

    assert outcome("fault_technician", "sprendimas_baigtas") == ("error", False)
    assert outcome("call_unfinished", "nesusikalbame") == ("error", True)


def test_a_person_asked_for_after_the_outage_is_on_the_list(make_state):
    """Avarija + prašo žmogaus → informuota ir peržiūrai"""
    from agent.call_record.outcome import derive

    s = make_state("+37060012353")
    s.identity.customer_id = "CUST009"
    s.diagnosis.outage_reported = True
    s.ticket.ticket_id, s.ticket.ticket_type = "T", "call_unfinished"
    s.ticket.request_type, s.ticket.reason = "call_unfinished", "zmogaus_prasymas"
    o = derive(s)
    assert (o.outcome, o.needs_review, o.review_reason) == (
        "informed_outage",
        True,
        "zmogaus_prasymas",
    )


def test_only_the_question_reaches_the_colleague():
    """Iš klausimo su įžanga lieka pats klausimas"""
    from agent.call_record.history import _only_question

    said = "Gali būti, kad dingo maitinimas. Pažiūrėkite į routerį. Ar dega bent viena lemputė?"
    assert _only_question(said) == "Ar dega bent viena lemputė?"
    assert _only_question("Patikrinkite laidą.") == "Patikrinkite laidą."


@pytest.mark.parametrize("answer", ["Taip, tinka", None], ids=["užregistruota", "padėjo ragelį"])
def test_still_down_after_solved_is_not_a_solved_record(diagnosing, answer):
    """„Išspręsta“ → „vis tiek neveikia“ → įraše priežastis ir klausimas, o ne „padėjo“"""
    c = diagnosing("router_hung")
    for text in FIXED:
        c.say(text)
    assert c.state.closing.closed_reason == "resolved"
    c.say("Palaukit, vis tiek neveikia")
    assert c.rule == "closing.still_down_reopen"
    row, summary = _ended(c, [answer] if answer else [])
    rec = summary["istorija"]
    assert row["review_reason"] == rec["priezastis"] == "vel_neveikia" and row["ticket_id"]
    assert rec["kodel"] and rec["paklausti"] and rec["padejo"] is None
    assert rec["padaryta"]


@pytest.mark.parametrize(
    ("said", "kept"),
    [
        ("Po penkių", True),
        ("Vakare", True),
        ("Po 17", True),
        ("Taip, tinka, bet po penkių", True),
        ("Taip", False),
        ("Tiks šis", False),
        ("Gerai, tinka", False),
        ("Nežinau", False),
        ("861234567", False),
    ],
)
def test_a_short_time_in_the_contacts_is_kept(make_state, said, kept):
    """Trumpai pasakytas laikas lieka tarp žodžių, plikas atsakymas ar numeris – ne"""
    from agent.call_record.history import last_words

    s = make_state("+37060012353")
    s.intake.heard_utterances = ["Neveikia internetas", said]
    s.ticket.contacts_from = 1
    assert (said in last_words(s)) is kept
