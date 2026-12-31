"""The registration system does not take the ticket: the caller hears the truth, the call goes to
the review list, and nothing more is registered in it."""

import json

import pytest

FUNCTION = "Tiketo sukurti nepavyko"
PART_OF_AREA = ("ticket",)

FAILED = (
    "Užregistruoti nepavyko — registracijos sistema neatsako. Skambutį perduodu peržiūrėti, "
    "kolega paskambins numeriu"
)
NO_NUMBER = (
    "Užregistruoti nepavyko — registracijos sistema neatsako. Jūsų numerio neturime, todėl "
    "paskambinkite mums vėliau. Ar dar kuo padėti?"
)


@pytest.fixture
def down(monkeypatch):
    """The ticket system is down; the names of the calls that reached it."""
    from agent.tooling import LocalToolProvider

    tried, real = [], LocalToolProvider.execute

    def execute(self, name, arguments):
        if name != "create_ticket":
            return real(self, name, arguments)
        tried.append(arguments)
        return json.dumps({"success": False, "error": "down"})

    monkeypatch.setattr(LocalToolProvider, "execute", execute)
    return tried


@pytest.fixture
def failed(diagnosing, down):
    c = diagnosing("healthy_to_router")
    for text in ["Tik telefone", "Kitur veikia", "Samsung", "Taip", "Išjungtas", "Įjungiau"]:
        c.say(text)
    c.say("Veikia, bet lėtai")
    c.say("Gerai")  # the number they call from
    assert c.state.ticket.failed, c.rules
    return c


def _outcome(c):
    from agent.call_record.outcome import derive

    return derive(c.state)


def test_the_caller_hears_the_truth(failed):
    reply = failed.replies[-1]
    assert FAILED in reply and reply.endswith("Ar dar kuo padėti?")
    assert "Užregistravau" not in reply and not failed.state.ticket.ticket_id


def test_a_person_reviews_the_call(failed):
    from app.monitoring import FLAG_LT

    out = _outcome(failed)
    assert out.needs_review and out.review_reason == "ticket_failed"
    assert "ticket_failed" in FLAG_LT


@pytest.mark.parametrize("said", ["Registruokit gedimą", "Vis tiek neveikia", "Ne, ačiū", "Taip"])
def test_it_is_not_registered_again(failed, down, said):
    before = len(down)
    failed.say(said)
    failed.say("Viso gero")
    failed.session.end_session("hangup")
    assert len(down) == before
    assert _outcome(failed).review_reason == "ticket_failed"


def test_the_call_back_may_be_promised_and_the_ticket_may_not(failed):
    from agent.execute.ticket import unbacked_contact, unbacked_promise

    assert not unbacked_contact(failed.state, "Kolega jums paskambins.")
    assert unbacked_promise(failed.state, "Gedimą užregistravau.")


def test_without_a_number_no_call_is_promised(make_state, make_runtime):
    from agent.execute.ticket import finish_ticket_dialogue, request_ticket, unbacked_contact

    state = make_state("unknown")
    rt = make_runtime(fake_tools=lambda name, args: {"success": False, "error": "down"})
    state.identity.customer_id, state.case.fault = "CUST010", "router_hung"
    request_ticket(state, rt, "klientas_praso")
    assert finish_ticket_dialogue(state, rt).startswith(NO_NUMBER)
    assert unbacked_contact(state, "Kolega jums paskambins.")


def test_a_hang_up_whose_ticket_failed_is_reviewed(diagnosing, down):
    c = diagnosing("no_mac_observed")
    c.say("Gerai")
    c.session.end_session("hangup")
    assert len(down) == 1 and _outcome(c).review_reason == "ticket_failed"


def test_the_stuck_close_does_not_promise_a_ticket(make_state, make_runtime):
    from agent.decide.plan import Action, Say, TurnPlan
    from agent.execute.actions import run_action
    from agent.execute.say import speak

    state = make_state("+37060012345")
    rt = make_runtime(fake_tools=lambda name, args: {"success": False, "error": "down"})
    state.identity.customer_id = "CUST010"
    plan = TurnPlan(
        owner="closing",
        rule="dialog.stuck_backstop",
        action=Action(type="close", name="stuck", args={"complete": True}),
        say=Say(kind="phrase", text="…užregistruosiu jūsų problemą…", stage="closing"),
    )
    said = speak(state, rt, plan, run_action(state, rt, plan))
    assert FAILED in said and "užregistruosiu" not in said and "Geros dienos" in said


def test_a_request_that_failed_is_reviewed_too(make_state, make_runtime):
    from agent.call_record.outcome import derive
    from agent.executor_flow import register_ticket_from_state

    state = make_state("+37060012345")
    rt = make_runtime(fake_tools=lambda name, args: {"success": False, "error": "down"})
    state.identity.customer_id = "CUST010"
    state.ticket.reason, state.ticket.request_type = "klientas_praso", "billing_request"
    register_ticket_from_state(state, rt)
    assert state.ticket.failed and derive(state).review_reason == "ticket_failed"
    assert derive(state, technical_error=True).review_reason == "ticket_failed"


def test_a_note_on_the_open_ticket_is_no_failure(make_state, make_runtime):
    from agent.executor_flow import _note_a_failure

    state = make_state("+37060012345")
    state.ticket.ticket_id = state.closing.appended_ticket_id = "TKT1"
    _note_a_failure(state, make_runtime())
    assert not state.ticket.failed


# --- the number the colleague will call -----------------------------------------------------------


def test_another_number_is_read_back_and_kept(failed, down):
    from agent.call_record.finalizer import build_call_summary

    before = len(down)
    assert "ar teisingai?" in failed.say("Geriau skambinkit numeriu 860012345")
    assert "Užsirašiau — skambinsime numeriu" in failed.say("Taip")
    summary = build_call_summary(failed.state, failed.session._runtime)
    assert summary["contact_phone"].endswith("60012345")
    assert len(down) == before and _outcome(failed).review_reason == "ticket_failed"


def test_a_number_taken_back_changes_nothing(failed):
    said = failed.state.ticket.contact_phone
    failed.say("Geriau skambinkit numeriu 860012345")
    failed.say("Ne")
    failed.say("Viso gero")
    assert failed.state.ticket.contact_phone == said


def test_the_card_says_it_failed(failed):
    from agent.speak.context_card import _case_closing

    card = " ".join(_case_closing(failed.state, failed.session._runtime))
    assert "registration failed" in card and "declined" not in card
    assert "a colleague will call +370" in card
    failed.state.ticket.contact_phone = "nenurodytas"
    card = " ".join(_case_closing(failed.state, failed.session._runtime))
    assert "will call" not in card and "phone us later" in card


def test_the_record_keeps_the_reason(failed):
    from agent.call_record import history

    assert history.record(failed.state)["priezastis"] == "neaiskus_rezultatas"
