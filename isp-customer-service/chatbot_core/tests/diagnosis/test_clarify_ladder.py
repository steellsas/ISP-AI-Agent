"""The clarifying ladder (contract 2.1 UNCLEAR): remind, a simple choice, the question another
way, then what stayed unclear is said and written down. Every fault question, every way out of
the ladder and the turn after it, through whole turns."""

import sqlite3
from types import SimpleNamespace

import pytest
from agent.contract import cards as catalog
from agent.contract.locale import phrase
from agent.decide.rules import case_questions, case_rule, clarify
from agent.evidence import CLIENT, set_fact
from agent.perceive import clarify_answer
from agent.understanding.contracts import AnswerKind

FUNCTION = "Tikslinimo laiptai"
PART_OF_AREA = ("solution",)

UNCLEAR = "Nu tai va žinokit"
LIGHTS = "Ant routerio dega bent viena lemputė ar nė viena?"
LIGHTS_3 = (
    "Dar nesuprantu, ar routeris įsijungęs. Pažiūrėkite į dėžutės priekį ir pasakykite, ką matote."
)
LIGHTS_4 = (
    "Nepavyko išsiaiškinti, ar routerio lemputės dega. Perduosiu kolegai, jis jums paskambins."
)
WORKS = "Puslapiai atsidaro greitai, lėtai ar visai neatsidaro?"
WORKS_3 = (
    "Dar nesuprantu, ar internetas veikia. Atidarykite bet kurį puslapį ir pasakykite, ką matote."
)
WAIT = "Gerai, palauksiu."


def _case(c):
    return c.session._state.case


def _open(c):
    s = c.session._state
    return s.closing.closed_reason is None and s.ticket.stage is None and not s.case.summarised


def _ticket(c):
    from agent.db_path import database_path

    conn = sqlite3.connect(database_path())
    try:
        row = conn.execute(
            "SELECT summary || ' ' || coalesce(details, '') FROM tickets WHERE ticket_id = ?",
            (c.state.ticket.ticket_id,),
        ).fetchone()
        return row[0]
    finally:
        conn.close()


@pytest.fixture
def at_lights(diagnosing):
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu."]:
        c.say(text)
    assert c.rule == "case.check_lights"
    return c


@pytest.fixture
def at_check(diagnosing):
    """„Ar internetas veikia?" after the phone's Wi-Fi was switched on."""
    c = diagnosing("healthy_to_router")
    for text in ["Tik telefone", "Kitur veikia", "Samsung", "Taip", "Išjungtas", "Įjungiau"]:
        c.say(text)
    assert c.rule == "case.verify" and _case(c).awaiting == "restored"
    return c


# --- every fault question -----------------------------------------------------------------------


def _steps_with_a_ladder():
    seen = {}
    for card in catalog.cards().values():
        for at, solution in enumerate(card.solution):
            for i, call in enumerate(solution.steps):
                q = case_questions._of_step(call)
                if q is not None and q.ladder and q.module not in clarify.config()["own_way"]:
                    seen.setdefault((q.id, q.where), (card.fault, at, i))
    return [pytest.param(*k, *v, id=f"{k[1]}:{k[0]}") for k, v in seen.items()]


@pytest.mark.parametrize(
    ("question", "module", "fault", "solution", "step"), _steps_with_a_ladder()
)
def test_every_step_climbs_to_the_end(
    make_state, make_runtime, monkeypatch, question, module, fault, solution, step
):
    monkeypatch.setattr(case_rule, "_branch_changed", lambda *a: False)
    monkeypatch.setattr(case_rule, "_ruled_out_now", lambda *a: False)
    monkeypatch.setattr(case_rule, "_skip_now", lambda *a, **k: False)
    monkeypatch.setattr(case_rule, "_line_shows_it_done", lambda *a: None)
    state, rt = make_state("+37060020112"), make_runtime()
    state.identity.customer_id = "CUST112"
    case = state.case
    case.fault, case.solution, case.step = fault, solution, step
    case.step_said, case.guide_said = step, case.guide_step
    if not question.startswith("_"):
        case.awaiting = question
    call = case_rule._current(state)
    assert call.module == module
    said = []
    for _ in range(3):
        state.dialog.turn_count += 1
        state.dialog.last_heard = UNCLEAR
        status = case_rule._answer_was_unclear(state, rt, call)
        if status == "clarify_out":
            break
        said.append(case_rule._clarify_plan(state))
    assert status == "clarify_out" and len(said) == 2
    assert [p.rule for p in said] == ["case.clarify"] * 2 and all(p.say.written for p in said)
    assert said[0].say.text != said[1].say.text
    what = clarify.what(state, question)
    assert what or clarify.why(question) == "conclude"


@pytest.mark.parametrize(
    "fact", sorted({f for card in catalog.cards().values() for f, n in card.needs.items() if n.ask})
)
def test_every_card_question_has_its_rungs(fact):
    for name in ("choose", "other", "what"):
        assert phrase(f"case.clarify.question.{fact}.{name}")


# --- the startup check --------------------------------------------------------------------------


def test_the_startup_check_passes_and_covers_every_kind():
    questions = case_questions.case_questions()
    assert case_questions.problems() == [] and len(questions) > 30
    assert all(set(q.reactions) == set(AnswerKind) for q in questions)


def test_a_question_without_a_text_or_a_reaction_stops_the_start(monkeypatch):
    q = case_questions.CaseQuestion("new_fact", "a_card.needs.new_fact", {})
    errors = case_questions.problems([q])
    assert any("no reaction for yes, no" in e for e in errors)
    assert any("case.clarify.question.new_fact.choose" in e for e in errors)
    assert any("clarify_answers.new_fact" in e for e in errors)
    from agent.contract import loader
    from agent.contract.loader import KnowledgeError

    monkeypatch.setattr(case_questions, "case_questions", lambda: [q])
    with pytest.raises(KnowledgeError):
        loader._check_questions()


# --- the rungs ----------------------------------------------------------------------------------


def test_nothing_to_remind_starts_at_the_choice_and_ends_in_a_review(at_lights):
    assert at_lights.say(UNCLEAR) == LIGHTS
    assert at_lights.say(UNCLEAR) == LIGHTS_3
    assert at_lights.say(UNCLEAR).startswith(LIGHTS_4)
    assert at_lights.state.ticket.reason == "nesusikalbame"
    for text in ["Taip", "Po pietų", "Taip"]:
        if at_lights.state.ticket.ticket_id:
            break
        at_lights.say(text)
    assert "ar routerio lemputės dega" in _ticket(at_lights)
    assert sum(r.count("Nepavyko išsiaiškinti") for r in at_lights.replies) == 1


def test_a_bare_yes_to_the_choice_is_no_answer(at_lights):
    at_lights.say(UNCLEAR)
    assert at_lights.say("Taip") == LIGHTS_3
    assert "lights" not in _case(at_lights).facts


def test_the_reminder_is_said_once_for_a_value(at_check):
    first = at_check.say("Veikia pas mane.")
    assert first == "Sakėte, kad internetas veikia. Kalbate apie internetą telefone?"
    assert [at_check.say("Veikia pas mane.") for _ in range(2)] == [WORKS, WORKS_3]
    assert at_check.say("Veikia pas mane.").startswith(
        "Nepavyko išsiaiškinti, ar internetas jums dabar veikia."
    )
    assert len(set(at_check.replies[-4:])) == 4


def test_a_no_to_the_reminder_asks_the_choice(at_check):
    at_check.say("Veikia pas mane.")
    assert at_check.say("Ne") == WORKS
    assert at_check.say("Greitai") and at_check.rule == "case.resolved"


# --- the answers to the choice ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "value"),
    [("Nė viena", "off"), ("Bent viena dega", "on"), ("Viena", "on"), ("Visos tamsios", None)],
)
def test_the_choice_reads_its_options(at_lights, said, value):
    at_lights.say(UNCLEAR)
    at_lights.say(said)
    if value:
        assert _case(at_lights).facts.get("lights") == value
        assert _case(at_lights).clarify is None


def test_slowly_is_an_answer_not_solved(at_check):
    at_check.say("Veikia televizorius.")
    reply = at_check.say("Lėtai")
    assert at_check.state.ticket.reason == "neaiskus_rezultatas"
    assert "case.resolved" not in at_check.rules and "internetas veikia, bet lėtai" in reply


@pytest.mark.parametrize("said", ["Palaukit, lėtai kraunasi", "Lėtai darau, palaukit"])
def test_slowly_while_they_look_is_a_wait(at_check, said):
    at_check.say("Veikia televizorius.")
    at_check.say(said)
    assert _open(at_check) and _case(at_check).clarify["rung"] == 2


@pytest.mark.parametrize("said", ["Greitai, bet lėtai kraunasi", "Lyg ir greitai", "Greitai?"])
def test_fast_with_a_doubt_solves_nothing(at_check, said):
    at_check.say("Veikia televizorius.")
    at_check.say(said)
    assert at_check.rule != "case.resolved"


def test_it_does_not_open_is_the_checks_no(at_check):
    at_check.say("Veikia televizorius.")
    at_check.say("Visai neatsidaro")
    assert _open(at_check) and at_check.rule != "case.clarify"


# --- the ways out, each with the turn after it --------------------------------------------------


def test_a_clear_answer_closes_it(at_lights):
    at_lights.say(UNCLEAR)
    at_lights.say("Nedega nė viena")
    assert at_lights.rule == "case.check_power" and _case(at_lights).clarify is None
    assert at_lights.say(UNCLEAR) == "Maitinimo laidas įkištas tvirtai ar atsilaisvinęs?"


def test_a_wait_does_not_climb(at_lights):
    at_lights.say(UNCLEAR)
    assert at_lights.say("Palaukit") == WAIT
    assert _case(at_lights).clarify["rung"] == 2
    assert at_lights.say(UNCLEAR) == LIGHTS_3


def test_a_question_does_not_climb_and_is_answered(at_lights):
    at_lights.say(UNCLEAR)
    at_lights.say("O kam to reikia?")
    assert at_lights.rule != "case.clarify" and _case(at_lights).clarify["rung"] == 2
    at_lights.say("Nedega nė viena")
    assert at_lights.rule == "case.check_power"


def test_asked_to_repeat_the_same_words_come_back(at_lights):
    at_lights.say(UNCLEAR)
    at_lights.say("Pakartokit, prašau")
    assert _case(at_lights).clarify["rung"] == 2


def test_a_correction_forgets_the_value(at_lights):
    at_lights.say(UNCLEAR)
    at_lights.say("Dega… ai ne, čia televizorius")
    assert "lights" not in _case(at_lights).facts and _case(at_lights).clarify["value"] is None
    assert at_lights.replies[-1] == LIGHTS_3
    at_lights.say("Nedega nė viena")
    assert _case(at_lights).facts.get("lights") == "off"


def test_new_facts_start_it_over_a_limited_number_of_times(at_lights):
    state = at_lights.session._state
    rt = at_lights.session._runtime
    case = state.case
    rungs = []
    for i, (fact, value) in enumerate(
        [("a", "1"), ("b", "2"), ("c", "3"), ("d", "4"), ("e", "5"), ("f", "6")]
    ):
        state.dialog.turn_count += 1
        state.dialog.last_heard = UNCLEAR
        case.said.append(fact)
        set_fact(state.diagnosis.evidence, fact, value, CLIENT, state.dialog.turn_count)
        rungs.append(clarify.climb(state, rt, "lights"))
        if rungs[-1] == "clarify_out":
            break
        assert i < 5
    assert rungs[-1] == "clarify_out" and case.clarify["rounds"] == 3


def test_a_second_decision_in_one_turn_does_not_climb(at_lights):
    state, rt = at_lights.session._state, at_lights.session._runtime
    state.dialog.turn_count += 1
    state.dialog.last_heard = UNCLEAR
    assert clarify.climb(state, rt, "lights") == clarify.climb(state, rt, "lights") == "clarify"
    assert state.case.clarify["rung"] == 2


def test_a_refusal_leaves_the_ladder(at_lights):
    at_lights.say(UNCLEAR)
    at_lights.say("Nežiūrėsiu")
    assert at_lights.rule == "case.refusal_explained" and _case(at_lights).clarify["rung"] == 2
    at_lights.say("Nedega nė viena")
    assert _case(at_lights).facts.get("lights") == "off"


def test_a_demand_for_a_technician_is_taken(at_lights):
    at_lights.say(UNCLEAR)
    at_lights.say("Registruokit meistrą")
    assert at_lights.rule == "person.why"
    at_lights.say("Tiesiog registruokit")
    assert any(e.get("move") == "technician_demanded" for e in at_lights.of("case"))
    assert at_lights.rule != "case.clarify"


def test_silence_does_not_climb(at_lights):
    at_lights.say(UNCLEAR)
    at_lights.say("")
    assert _case(at_lights).clarify["rung"] == 2
    at_lights.say("Nedega nė viena")
    assert at_lights.rule == "case.check_power"


def test_a_goodbye_taken_back_returns_to_the_question(at_lights):
    at_lights.say(UNCLEAR)
    at_lights.say("Viso gero")
    assert at_lights.rule == "dialog.confirm_end"
    at_lights.say("Ne")
    assert _open(at_lights) and _case(at_lights).awaiting == "lights"
    at_lights.say("Nedega nė viena")
    assert at_lights.rule == "case.check_power"


def test_a_goodbye_on_the_last_rung_does_not_end_the_ladder(at_lights):
    at_lights.say(UNCLEAR)
    assert at_lights.say(UNCLEAR) == LIGHTS_3
    at_lights.say("Viso gero")
    assert at_lights.rule == "dialog.confirm_end" and _case(at_lights).clarify["rung"] == 3
    at_lights.say("Ne")
    assert at_lights.rule == "case.clarify" and _open(at_lights)
    at_lights.say("Nedega nė viena")
    assert at_lights.rule == "case.check_power"


def test_a_hang_up_writes_the_open_question(at_lights):
    at_lights.say(UNCLEAR)
    at_lights.session.end_session("hangup")
    assert at_lights.state.ticket.ticket_id and "lemput" in _ticket(at_lights)


def test_the_ladder_belongs_to_one_step(at_lights):
    at_lights.say(UNCLEAR)
    state = at_lights.session._state
    assert clarify.open_ladder(state) is not None
    state.case.step += 1
    assert clarify.open_ladder(state) is None and clarify.current(state, "lights") is None


@pytest.mark.parametrize("leave", ["advance", "drop", "begin", "reopen"])
def test_leaving_the_step_clears_it(at_lights, leave):
    at_lights.say(UNCLEAR)
    state, rt = at_lights.session._state, at_lights.session._runtime
    state.case.confirming = {"step": state.case.step, "fact": "lights", "value": "on"}
    if leave == "advance":
        case_rule._advance(state, rt)
    elif leave == "drop":
        case_rule._drop_card(state, rt, "ruled_out")
    elif leave == "begin":
        case_rule._begin(state, rt, "no_mac_observed", case_rule.ledger.facts_of(state))
    else:
        case_rule._reopen_at(state, rt, 0, "lights", "off")
    assert state.case.clarify is None and state.case.confirming is None


def test_another_address_clears_it(at_lights):
    from agent.decide.rules.identification import reopen_identification

    at_lights.say(UNCLEAR)
    state, rt = at_lights.session._state, at_lights.session._runtime
    reopen_identification(state, rt, "Kitas adresas")
    assert state.case.clarify is None and state.case.confirming is None


def test_reopened_after_solved_starts_clean(at_check):
    at_check.say("Veikia pas mane.")
    at_check.say("Taip")
    assert at_check.rule == "case.resolved"
    at_check.say("Palaukit, vėl neveikia")
    assert not (_case(at_check).clarify or {}).get("rung")
    assert _case(at_check).confirming is None


# --- a card's question the call can go on without -----------------------------------------------


def test_the_card_goes_on_without_a_diagnosis_answer(diagnosing):
    c = diagnosing("healthy_to_router")
    c.say("Gerai")
    assert _case(c).awaiting == "fail_device"
    said = [c.say(UNCLEAR) for _ in range(3)]
    assert said[0] == "Neveikia telefone, kompiuteryje ar kitame įrenginyje?"
    assert said[1].startswith("Dar nesuprantu, kur neveikia.")
    assert _case(c).assumed.get("fail_device") == "other" and _open(c)
    assert _case(c).not_clear == {"fail_device": "kuriame įrenginyje neveikia internetas"}
    c.say("Aa, telefone neveikia")
    assert clarify.still_unclear(c.session._state) == {}


# --- the call T3 of the evaluation --------------------------------------------------------------


def test_the_same_sentence_is_never_said_twice_in_a_row(diagnosing):
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu.", "Nedega nė viena", "Laidas tvirtai įkištas"]:
        c.say(text)
    assert _case(c).awaiting == "other_socket_lit"
    said = []
    for _ in range(4):
        said.append(c.say(UNCLEAR))
        if not _open(c):
            break
    assert len(set(said)) == len(said)
    assert said[-1].startswith("Nepavyko išsiaiškinti, ar routeris įsijungia kitoje rozetėje.")


def test_a_no_to_what_is_reminded_is_not_the_steps_no(at_lights, monkeypatch):
    """„Ne" to „Sakėte, kad lemputės dega. Kalbate apie routerio lemputes?" is not „nedega"."""
    monkeypatch.setattr(case_rule, "_model_read", lambda *a: ("lights", "on"))
    assert at_lights.say("Ant lempučių kažkas matosi").startswith("Sakėte, kad")
    monkeypatch.undo()
    assert at_lights.say("Ne") == LIGHTS
    assert "lights" not in _case(at_lights).facts


def test_a_yes_to_what_is_reminded_takes_that_value(at_lights, monkeypatch):
    monkeypatch.setattr(case_rule, "_model_read", lambda *a: ("lights", "off"))
    at_lights.say("Ant lempučių kažkas matosi")
    monkeypatch.undo()
    at_lights.say("Taip")
    assert _case(at_lights).facts.get("lights") == "off"


@pytest.mark.parametrize("said", ["Dar nebandžiau", "Dar ne"])
def test_not_tried_yet_is_waited_for(diagnosing, said):
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu.", "Nedega nė viena", "Laidas tvirtai įkištas", UNCLEAR]:
        c.say(text)
    assert c.replies[-1].startswith("Kitoje rozetėje lemputės")
    assert c.say(said) == WAIT
    assert _open(c) and _case(c).clarify["rung"] == 2
    assert "other_socket_lit" not in _case(c).facts


def test_an_instruction_climbs_too(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    c.say("Taip, galiu")
    assert c.rule == "case.unplug"
    assert c.say(UNCLEAR) == "Ar jau ištraukėte maitinimo laidą, ar dar darote?"
    assert c.say(UNCLEAR) == "Dar nesuprantu, ar pavyko. Ar routerio lemputės užgeso?"
    c.say("Taip, užgeso")
    assert c.rule != "case.clarify" and _open(c)


# --- the words of the choice that must not be taken for the other thing --------------------------


@pytest.mark.parametrize(
    "said", ["Kartais atsidaro", "Atsidaro tik Google", "Vieni atsidaro, kiti ne", "Ne greitai"]
)
def test_working_in_part_does_not_solve(at_check, said):
    at_check.say(UNCLEAR)
    at_check.say(said)
    assert _open(at_check) and _case(at_check).facts.get("restored") != "yes"


@pytest.mark.parametrize("said", ["Greitai", "Tikrai greitai atsidaro"])
def test_working_well_still_solves(at_check, said):
    at_check.say(UNCLEAR)
    at_check.say(said)
    assert at_check.rule == "case.resolved"


@pytest.mark.parametrize(
    ("question", "said", "value"),
    [
        ("reachable", "Ne dabar", "no"),
        ("reachable", "Dabar ne, vėliau", "no"),
        ("reachable", "Dabar, ne vėliau", "yes"),
        ("reachable", "Ne, dabar", "yes"),
        ("fail_device", "Ne telefone, o kompiuteryje", "computer"),
        ("fail_device", "Ne telefone", None),  # two others are left
        ("power_cable", "Ne tvirtai", "unplugged"),
        ("connection_type", "Ne per Wi-Fi", "wired"),
        ("connection_type", "Ne laidu", "wifi"),
        ("guide_agreed", "Ne dabar", None),  # later, or not at all
        ("_step_unplug", "Laidas dar įkištas", clarify.NOT_YET),
        ("_step_unplug", "Ištraukiau", "yes"),
        ("_step_reboot", "Ištraukiau ir įkišau", "yes"),
        ("_step_reboot", "Dar neįkišau", clarify.NOT_YET),
        ("_step_reboot", "Tik ištraukiau", clarify.NOT_YET),
        ("_step_cable", "Perkišau", "yes"),
    ],
)
def test_which_option_the_words_name(question, said, value):
    assert clarify_answer.read(question, said, clarify.CHOOSE) == value


def test_not_now_to_the_choice_asks_when(diagnosing):
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", UNCLEAR, "Ne dabar"]:
        c.say(text)
    assert c.rule == "case.ask_when" and _case(c).facts["reachable"] == "no"


def test_the_lead_still_in_does_not_finish_the_unplugging(diagnosing):
    c = diagnosing("router_hung")
    for text in ["Gerai", "Taip, galiu", UNCLEAR]:
        c.say(text)
    step = _case(c).step
    assert c.say("Laidas dar įkištas") == WAIT and _case(c).step == step
    c.say("Ištraukiau")
    assert c.rule == "case.reboot"


def test_no_light_after_the_lead_went_in_goes_to_the_check(diagnosing):
    c = diagnosing("router_hung")
    for text in ["Gerai", "Taip, galiu", "Ištraukiau", UNCLEAR, UNCLEAR]:
        c.say(text)
    c.say("Ne")
    assert c.rule == "case.verify"


# --- an offer the card can do without --------------------------------------------------------------


@pytest.mark.parametrize("answers", [[], ["Turiu kompiuterį"]])
def test_an_unclear_offer_leaves_the_card_its_own_end(diagnosing, answers):
    c = diagnosing("no_mac_observed")
    for text in [
        "Gerai",
        "Taip, galiu",
        "Nedega nė viena",
        "Tvirtai įkištas",
        "Niekas neužsidegė",
        *answers,
        UNCLEAR,
        UNCLEAR,
        UNCLEAR,
    ]:
        c.say(text)
    assert c.rule == "case.summary" and _case(c).not_clear
    for text in ["Gerai", "Taip, tiks", "Bet kada"]:
        c.say(text)
    assert c.state.ticket.reason == "telefonu_nepataisoma"
    assert "kompiuter" in _ticket(c)


def test_an_unclear_settings_offer_too(diagnosing):
    c = diagnosing("dhcp_silent")
    for text in ["Gerai", "Taip, telefoną", UNCLEAR, UNCLEAR, UNCLEAR]:
        c.say(text)
    assert c.rule == "case.summary"
    c.say("Gerai")
    assert c.state.ticket.reason != "nesusikalbame"


# --- a sentence of the ladder the caller did not hear ----------------------------------------------


def _cut(c, heard):
    from agent.execute.step import unsay_unheard_step

    c.session._write_between_turns(lambda state, rt: unsay_unheard_step(state, rt, heard))


def test_an_unheard_choice_was_not_asked(at_lights):
    at_lights.say(UNCLEAR)
    _cut(at_lights, "")
    assert _case(at_lights).clarify is None
    at_lights.say("Taip")
    assert _case(at_lights).facts.get("lights") == "on"


def test_an_unheard_third_question_leaves_the_choice(at_lights):
    at_lights.say(UNCLEAR)
    at_lights.say(UNCLEAR)
    _cut(at_lights, "")
    assert _case(at_lights).clarify["rung"] == clarify.CHOOSE
    assert at_lights.say(UNCLEAR) == LIGHTS_3


def test_an_unheard_reminder_waits_for_no_answer(at_check):
    at_check.say("Lyg ir veikia")
    assert _case(at_check).confirming
    _cut(at_check, "")
    assert _case(at_check).confirming is None and _case(at_check).clarify is None


def test_a_choice_that_was_heard_stays(at_lights):
    heard = at_lights.say(UNCLEAR)
    _cut(at_lights, heard)
    assert _case(at_lights).clarify["rung"] == clarify.CHOOSE


# --- the third question of the card's questions --------------------------------------------------


@pytest.mark.parametrize(
    ("fact", "said"),
    [
        ("recent_events", "Vakar vakare"),
        ("recent_events", "Prieš dvi valandas"),
        ("changed_device", "Į routerį"),
    ],
)
def test_an_answer_to_the_third_question_is_not_unclear(fact, said):
    assert clarify_answer.read(fact, said, clarify.OTHER) == clarify.TOLD
    assert clarify_answer.read(fact, said, clarify.CHOOSE) is None


def test_what_they_told_ends_the_question_without_a_failure(make_state, make_runtime, monkeypatch):
    state, rt = make_state("+37060020112"), make_runtime()
    state.identity.customer_id = "CUST112"
    move = SimpleNamespace(
        kind="learn", fact="recent_events", source=SimpleNamespace(kind="ask"), fault=None, why=""
    )
    state.case.asks["recent_events"], state.case.awaiting = [1], "recent_events"
    monkeypatch.setattr(case_rule, "_looking_now", lambda *a: False)
    for turn in (2, 3):
        state.dialog.turn_count, state.dialog.last_heard = turn, UNCLEAR
        assert case_rule._unclear_need(state, rt, move) == "clarify"
    state.dialog.turn_count, state.dialog.last_heard = 4, "Vakar vakare"
    assert case_rule._unclear_need(state, rt, move) == "told"
    assert state.case.not_clear == {}
