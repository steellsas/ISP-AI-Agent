"""Ticket rules (§5 row 3): the caller's answer at the contact dialogue -> the plan."""

import os
from unittest.mock import patch

import pytest
from agent.call_record.finalizer import build_call_summary, finalize
from agent.decide.rules import ticket
from agent.graph_v2.state import (
    ClosingState,
    DiagnosisState,
    DialogState,
    GraphState,
    IdentityState,
    IntakeState,
    ResolutionState,
    TicketContext,
    TicketState,
    TurnScratch,
)
from agent.understanding import layer_on

from tests.engine_fakes import as_call

FUNCTION = "Kontaktų dialogas"


# Ar tiks numeris, iš kurio skambinate?  →  what the dialogue does next
PHONES = [
    pytest.param("Taip", "+37060012345", "ticket.hours", id="taip → šis numeris"),
    pytest.param(
        "Ne, kitu numeriu: 861234567",
        None,
        "ticket.phone_confirm",
        id="kitas numeris skaitmenimis → perklausia",
    ),
    pytest.param("Hmm", None, "ticket.retry_phone", id="neaišku → paklausia dar kartą"),
    pytest.param(
        "Tiks šis",
        "+37060012345",
        "ticket.hours",
        id="„tiks šis“ (agento pasiūlyta forma)",
        marks=pytest.mark.xfail(
            not layer_on(),
            strict=True,
            reason="„tiks šis“ neperskaitomas, nors agentas pats jį siūlo (layer jį skaito)",
        ),
    ),
]


@pytest.mark.parametrize(("said", "phone", "then"), PHONES)
def test_the_contact_phone(at_contacts, said, phone, then):
    """Kontaktinis telefonas"""
    c = at_contacts()
    c.say(said)
    assert c.rule == then and c.state.ticket.contact_phone == phone


# O kada patogiausia jums skambinti?  →  what goes on the ticket
HOURS = [
    pytest.param("Po pietų", "Po pietų", id="po pietų"),
    pytest.param("Bet kada", "bet kada", id="bet kada"),
    pytest.param("Ryte iki dešimtos", "iki 10 val.", id="ryte iki dešimtos"),
    pytest.param("Nuo dvylikos iki trylikos", "nuo 12 iki 13 val.", id="nuo dvylikos iki trylikos"),
    pytest.param(
        "Nuo dvylikos iki pirmos",
        "nuo 12 iki 13 val.",
        id="nuo dvylikos iki pirmos (val. šnekamąja)",
    ),
    pytest.param("Vakare", "Vakare", id="vakare"),
]


@pytest.mark.parametrize(("said", "hours"), HOURS)
def test_the_contact_hours(at_contacts, said, hours):
    """Kada skambinti"""
    c = at_contacts()
    c.say("Taip")
    reply = c.say(said)
    assert c.rule == "ticket.register" and c.state.ticket.ticket_id
    assert c.state.ticket.contact_hours == hours and "Užregistravau" in reply


def _state(make_state, stage, text, **ctx):
    context = TicketContext(phone_asked=True, hours_asked=True, intro_done=True, **ctx)
    state = make_state(
        "+37060012353",
        ticket=TicketState(stage=stage, context=context),
        turn=TurnScratch(user_input=text),
    )
    state.identity.customer_id = "CUST009"
    return state


def _model_reading(understood):
    """The legacy reader's answer as the layer's model reading (`understanding.reader`)."""
    from agent.understanding.contracts import AnswerKind, Reading

    def _read(exp, text, model):
        if understood is None:
            return None
        kind, value = {
            "refusal": (AnswerKind.REFUSAL, "no_ticket"),
            "question": (AnswerKind.QUESTION, None),
        }.get(understood["type"], (AnswerKind.VALUE, understood.get("value")))
        if value == "same_number":
            kind, value = AnswerKind.YES, None
        return Reading(
            question_id=exp.question_id,
            kind=kind,
            value=value,
            quote=text,
            source="llm",
            confidence=0.9,
            utterance=text,
        )

    return _read


def _plan(make_state, make_runtime, stage, text, understood=None, **ctx):
    state = _state(make_state, stage, text, **ctx)
    with (
        patch("agent.perceive.understand.enabled", return_value=understood is not None),
        patch("agent.perceive.understand.understand_ticket", return_value=understood),
        patch("agent.understanding.reader._llm_read", side_effect=_model_reading(understood)),
    ):
        return state, ticket.plan(state, make_runtime())


def test_phone_captured_then_hours_question(make_state, make_runtime, monkeypatch):
    monkeypatch.setenv("NARRATOR_QUESTIONS", "on")
    state, plan = _plan(
        make_state, make_runtime, "phone", "tinka šis", {"value": "same_number", "type": "answer"}
    )
    assert state.ticket.stage == "hours" and state.ticket.contact_phone == "+37060012353"
    assert plan.rule == "ticket.ask_hours" and plan.say.kind == "directive"


def test_hours_captured_registers(make_state, make_runtime):
    state, plan = _plan(
        make_state, make_runtime, "hours", "po pietų", {"value": "po pietų", "type": "answer"}
    )
    assert plan.rule == "ticket.register" and plan.action.type == "register_ticket"


def test_unclear_phone_retries_once(make_state, make_runtime):
    _state_, plan = _plan(make_state, make_runtime, "phone", "hmm nežinau ką", None)
    assert plan.rule == "ticket.retry_phone" and plan.say.text


def test_offscript_question_goes_to_the_narrator(make_state, make_runtime):
    _state_, plan = _plan(
        make_state, make_runtime, "phone", "O kas skambins?", {"value": None, "type": "question"}
    )
    assert plan.rule == "ticket.offscript_question" and plan.say.kind == "directive"


def test_confirmed_refusal_cancels(make_state, make_runtime):
    from agent.execute.actions import run_action

    state, plan = _plan(make_state, make_runtime, "phone", "Ne.", None, cancel_confirm_out=True)
    assert plan.rule == "ticket.cancelled"
    assert plan.action.type == "close" and plan.action.name == "declined"

    run_action(state, make_runtime(), plan)
    assert state.closing.case_closed and state.closing.closed_reason == "declined"
    assert state.closing.is_complete is True


def test_a_dictated_number_is_read_back_then_taken(at_contacts):
    """Kitas numeris įrašomas tik klientui patvirtinus, kad išgirdome teisingai."""
    c = at_contacts()
    reply = c.say("Ne, kitu numeriu: 861234567")
    assert "Užrašiau" in reply and c.state.ticket.contact_phone is None
    c.say("Taip")
    assert c.rule == "ticket.hours" and c.state.ticket.contact_phone == "861234567"


class TestThePhoneComesFromTheCallersWords:
    """P0-1: the ticket reader's number lands on the ticket only when the caller said it, and a
    number other than the caller ID is read back before it is taken."""

    def test_a_number_the_caller_did_not_say_is_not_taken(self, make_state, make_runtime):
        state, plan = _plan(
            make_state,
            make_runtime,
            "phone",
            "Ne, kitu",
            {"value": "861234567", "type": "answer"},
        )
        assert state.ticket.contact_phone is None and state.ticket.stage == "phone"
        assert plan.rule == "ticket.retry_phone"

    def test_a_said_number_is_read_back_first(self, make_state, make_runtime):
        state, plan = _plan(
            make_state,
            make_runtime,
            "phone",
            "Mano numeris 861234567",
            {"value": "861234567", "type": "answer"},
        )
        assert state.ticket.contact_phone is None and state.ticket.stage == "phone"
        assert plan.rule == "ticket.phone_confirm"
        assert "Užrašiau" in plan.say.text and "861234567" in plan.say.text

    def test_the_caller_id_said_back_needs_no_confirm(self, make_state, make_runtime):
        state, _plan_ = _plan(
            make_state,
            make_runtime,
            "phone",
            "860012353",
            {"value": "860012353", "type": "answer"},
        )
        assert state.ticket.stage == "hours" and state.ticket.contact_phone == "+37060012353"

    def test_yes_takes_the_read_back_number(self, make_state, make_runtime):
        # The reader would call „Taip" the caller ID — the read-back is answered first.
        state, _plan_ = _plan(
            make_state,
            make_runtime,
            "phone",
            "Taip",
            {"value": "same_number", "type": "answer"},
            phone_confirm_out=True,
            phone_pending="861234567",
        )
        assert state.ticket.stage == "hours" and state.ticket.contact_phone == "861234567"

    def test_no_asks_for_the_number_again(self, make_state, make_runtime):
        state, plan = _plan(
            make_state,
            make_runtime,
            "phone",
            "Ne",
            None,
            phone_confirm_out=True,
            phone_pending="861234567",
        )
        assert state.ticket.contact_phone is None and state.ticket.stage == "phone"
        assert plan.rule == "ticket.phone_reask" and "dar kartą" in plan.say.text

    def test_a_corrected_number_is_read_back_again(self, make_state, make_runtime):
        state, plan = _plan(
            make_state,
            make_runtime,
            "phone",
            "Ne, 867777777",
            None,
            phone_confirm_out=True,
            phone_pending="861234567",
        )
        assert state.ticket.contact_phone is None
        assert plan.rule == "ticket.phone_confirm" and "867777777" in plan.say.text

    def test_an_unclear_answer_repeats_the_read_back_once(self, make_state, make_runtime):
        state, plan = _plan(
            make_state,
            make_runtime,
            "phone",
            "Hmm",
            None,
            phone_confirm_out=True,
            phone_pending="861234567",
        )
        assert state.ticket.contact_phone is None and plan.rule == "ticket.phone_confirm"
        state, plan = _plan(
            make_state,
            make_runtime,
            "phone",
            "Hmm",
            None,
            phone_confirm_out=True,
            phone_pending="861234567",
            phone_confirm_unclear=True,
        )
        assert state.ticket.contact_phone is None and plan.rule == "ticket.phone_reask"


class TestTheReadBackAnswer:
    """What the caller may say to „Užrašiau {numeris} — ar teisingai?" besides yes / no."""

    PENDING = {"phone_confirm_out": True, "phone_pending": "861234567"}

    def test_repeating_the_number_is_a_yes(self, make_state, make_runtime):
        state, _plan_ = _plan(
            make_state, make_runtime, "phone", "Taip, 8 612 34567", None, **self.PENDING
        )
        assert state.ticket.stage == "hours" and state.ticket.contact_phone == "861234567"

    def test_a_goodbye_keeps_the_dictated_number(self, make_state, make_runtime):
        state, plan = _plan(
            make_state, make_runtime, "phone", "Ačiū, viso gero", None, **self.PENDING
        )
        assert state.ticket.contact_phone == "861234567" and plan.rule == "ticket.register"

    def test_do_not_register_goes_to_the_cancel_confirm(self, make_state, make_runtime):
        state, plan = _plan(
            make_state, make_runtime, "phone", "Ne, neregistruokit", None, **self.PENDING
        )
        assert plan.rule == "ticket.cancel_confirm" and state.ticket.context.cancel_confirm_out

    def test_resuming_after_the_cancel_confirm_reads_the_number_back(
        self, make_state, make_runtime
    ):
        state, plan = _plan(
            make_state,
            make_runtime,
            "phone",
            "Registruokit",
            None,
            cancel_confirm_out=True,
            cancel_confirm_asked=True,
            phone_pending="861234567",
        )
        assert plan.rule == "ticket.phone_confirm" and "861234567" in plan.say.text

    def test_a_question_is_answered_and_the_number_stays(self, make_state, make_runtime):
        state, plan = _plan(
            make_state, make_runtime, "phone", "O kada meistras atvažiuos?", None, **self.PENDING
        )
        assert plan.rule == "ticket.offscript_question"
        assert state.ticket.context.phone_pending == "861234567"
        assert state.ticket.context.phone_confirm_out

    def test_a_hang_up_keeps_the_dictated_number(self, make_state):
        from agent.call_record.finalizer import _pending_or_default

        state = _state(make_state, "phone", "", phone_pending="861234567")
        assert _pending_or_default(state) == "861234567"


class TestGroundingIsWhole:
    def test_a_fragment_of_the_number_is_not_grounded(self):
        from agent.understanding.rules.ticket import _grounded_phone

        assert _grounded_phone("612345", "Mano numeris 861234567") is None
        assert _grounded_phone("861234567", "Mano numeris 8 612 34567") == "861234567"
        assert _grounded_phone("+37061234567", "861234567") == "+37061234567"

    def test_bet_kada_is_not_replaced_by_a_word_that_is_no_time(self, make_state, make_runtime):
        state, _plan_ = _plan(
            make_state,
            make_runtime,
            "hours",
            "Bet kada galima",
            {"value": "galima", "type": "answer"},
        )
        assert state.ticket.contact_hours == "bet kada"


class TestTheHoursComeFromTheCallersWords:
    def test_a_time_the_caller_did_not_say_is_not_taken(self, make_state, make_runtime):
        state, plan = _plan(
            make_state,
            make_runtime,
            "hours",
            "nežinau",
            {"value": "nuo 17 iki 18", "type": "answer"},
        )
        assert state.ticket.contact_hours is None and plan.rule == "ticket.retry_hours"

    def test_the_callers_own_words_win(self, make_state, make_runtime):
        state, _plan_ = _plan(
            make_state,
            make_runtime,
            "hours",
            "po 5 vakare",
            {"value": "po 5", "type": "answer"},
        )
        assert state.ticket.contact_hours == "po 17 val."

    def test_a_reading_narrows_bet_kada_with_the_callers_words(self, make_state, make_runtime):
        state, _plan_ = _plan(
            make_state,
            make_runtime,
            "hours",
            "Bet kada galima per pietus iš ryto",
            {"value": "per pietus arba ryte", "type": "answer"},
        )
        assert state.ticket.contact_hours == "per pietus arba ryte"

    def test_a_word_the_caller_did_not_say_is_not_taken(self, make_state, make_runtime):
        state, _plan_ = _plan(
            make_state,
            make_runtime,
            "hours",
            "Bet kada",
            {"value": "vakare", "type": "answer"},
        )
        assert state.ticket.contact_hours == "bet kada"

    def test_a_reading_cannot_turn_po_into_iki(self, make_state, make_runtime):
        from agent.understanding.rules.ticket import _hours_grounded

        assert not _hours_grounded("iki 17", "po 17 valandos")
        assert _hours_grounded("po 17 val.", "po 17 valandos")
        assert _hours_grounded("po pietų", "bet kada po pietų")

    def test_a_reading_without_numbers_is_kept(self, make_state, make_runtime):
        state, _plan_ = _plan(
            make_state,
            make_runtime,
            "hours",
            "na, geriau vėliau kažkada",
            {"value": "vėliau", "type": "answer"},
        )
        assert state.ticket.contact_hours == "vėliau"


def test_no_dialogue_is_not_the_ticket_rules(make_state, make_runtime):
    state = make_state("+37060012353", turn=TurnScratch(user_input="taip"))
    assert ticket.plan(state, make_runtime()) is None


class TestTheHoursFieldKeepsOnlyTheTime:
    """Live 2026-09-23: "Galit meistrą registruoti. Nuo 12 iki 1" landed on the ticket whole
    and was read back to the caller."""

    def test_the_other_sentence_is_dropped(self):
        from agent.understanding.rules.ticket import _hours_only

        assert _hours_only("Galit meistrą registruoti. Nuo 12 iki 1") == "Nuo 12 iki 1"
        assert _hours_only("Taip, tinka. Po 17 valandos.") == "Po 17 valandos"

    def test_a_single_thought_is_kept_whole(self):
        from agent.understanding.rules.ticket import _hours_only

        assert _hours_only("Bet kada") == "Bet kada"
        assert _hours_only("Po pietų, nuo keturioliktos") == "Po pietų, nuo keturioliktos"

    def test_an_answer_with_no_time_at_all_is_not_emptied(self):
        from agent.understanding.rules.ticket import _hours_only

        assert _hours_only("Nežinau. Nesuprantu.") == "Nežinau. Nesuprantu."


class TestTheHoursAnswerIsAssembled:
    """Live 2026-10-05: the ticket said "na dvylikos, iki trilykos, valandos", and earlier
    "6 00 123 0" — both passed the old "has a digit" test, neither can be read by a
    technician. The time is now assembled from what was heard."""

    def test_a_garbled_span_becomes_a_span(self):
        from agent.understanding.rules.ticket import hours_words

        assert hours_words("na dvylikos, iki trilykos, valandos") == "nuo 12 iki 13 val."
        assert hours_words("nuo septyniolikos iki astuoniolikos") == "nuo 17 iki 18 val."
        assert hours_words("17-18") == "nuo 17 iki 18 val."

    def test_ordinal_hours_and_a_span_into_the_afternoon(self):
        from agent.understanding.rules.ticket import hours_words

        assert hours_words("Nuo dvyliktos iki pirmos.") == "nuo 12 iki 13 val."
        assert hours_words("Nuo 12 iki 1") == "nuo 12 iki 13 val."
        assert hours_words("Pirmadienį nuo 10 iki 2") == "pirmadienį nuo 10 iki 14 val."

    def test_one_edge_keeps_its_word(self):
        from agent.understanding.rules.ticket import hours_words

        assert hours_words("po penkiu aroktos valandos") == "po 5 val."
        assert hours_words("iki 15 valandos") == "iki 15 val."
        assert hours_words("apie 15") == "apie 15 val."

    def test_a_part_of_the_day_stays_a_part_of_the_day(self):
        from agent.understanding.rules.ticket import hours_words

        assert hours_words("vakarais") == "vakarais"
        assert hours_words("Bet kada? Bet kurio laiko?") == "bet kada"
        assert hours_words("kada tik norit") == "bet kada"

    def test_digit_soup_is_not_a_time(self):
        from agent.understanding.rules.ticket import hours_words

        assert hours_words("6 00 123 0") == ""
        assert hours_words("aaa nu nežinau") == ""
        assert hours_words("99 val") == ""

    def test_unreadable_hours_retry_once_then_default(self, make_state, make_runtime):
        state, plan = _plan(make_state, make_runtime, "hours", "6 00 123 0", None)
        assert plan.rule == "ticket.retry_hours" and plan.say.text
        state, plan = _plan(make_state, make_runtime, "hours", "6 00 123 0", None, hours_retry=True)
        assert state.ticket.contact_hours == "bet kada"

    def test_the_assembled_time_lands_on_the_ticket(self, make_state, make_runtime):
        state, _plan_ = _plan(
            make_state, make_runtime, "hours", "na dvylikos, iki trilykos, valandos", None
        )
        assert state.ticket.contact_hours == "nuo 12 iki 13 val."


# --- from test_live_1012.py ---


@pytest.mark.parametrize(
    ("said", "when"),
    [
        ("Nuo 5 iki 6 vakare", "nuo 17 iki 18 val."),
        ("Rytoj, nuo 8 iki 10 valandų", "rytoj nuo 8 iki 10 val."),
        ("Bet kada galėtų skambinti darbalaikų", "darbo laiku"),
        ("po 5 vakare", "po 17 val."),
        ("nuo 12 iki 13", "nuo 12 iki 13 val."),
        ("Bet kada", "bet kada"),
    ],
)
def test_a5_the_day_and_the_evening_stay_on_the_ticket(said, when):
    from agent.understanding.rules.ticket import hours_words

    assert hours_words(said) == when


def test_a5_no_double_full_stop(make_state, make_runtime):
    from agent.contract.locale import phrase

    hours = "nuo 17 iki 18 val.".rstrip(".")
    assert ".." not in phrase("identification.ticket_done", phone="+370 600 12353", hours=hours)


@pytest.mark.parametrize(
    ("text", "spoken"),
    [
        ("Skambinsime +370 600 12353, nuo 17 iki 18 val.", "plius 3 7 0, 6 0 0, 1 2 3 5 3"),
        ("paskambins 3455545741, bet kada.", "3 4 5, 5 5 4, 5 7 4 1"),
        ("Numeris +37060012353.", "plius 3 7 0, 6 0 0, 1 2 3 5 3"),
    ],
)
def test_a6_a_phone_number_is_dictated(text, spoken):
    from adapters.tts.sentences import speakable

    assert spoken in speakable(text)


@pytest.mark.parametrize("text", ["Skola 49 eurai 98 centai.", "Data 2026-10-12, 12:30"])
def test_a6_sums_and_dates_are_not_phones(text):
    from adapters.tts.sentences import speakable

    assert speakable(text) == text


# --- from test_fault_packs.py ---


class TestTicketDirectives:
    """Zone 1 (skriptai -> direktyvos): the ticket dialogue's question moments
    become narrator goal directives; retries/cancel stay scripted; off reverts."""

    def _agent(self, db_connection=None):
        from tests.calls import make_agent

        agent = make_agent("+37060012353")
        agent.state.identity.customer_id = "CUST009"
        agent.state.ticket.stage = "phone"
        agent.state.ticket.context = TicketContext()
        return agent

    def test_phone_intro_goes_to_narrator(self, db_connection, monkeypatch):
        from agent.decide.rules.reply import scripted_words
        from agent.speak.context_card import context_card

        monkeypatch.setenv("NARRATOR_QUESTIONS", "on")
        agent = self._agent()
        reply = scripted_words(agent.state, agent.runtime, "nepatogu, ne namuose")
        assert reply is None  # the narrator takes the turn
        td = agent.state.turn.directives.ticket
        assert td and td["kind"] == "phone_intro" and "numeris" in td["fallback"]
        block = context_card(agent.state, agent.runtime)
        assert "TICKET STEP" in block and "registering a technician" in block

    def test_off_switch_keeps_scripted(self, db_connection, monkeypatch):
        from agent.decide.rules.reply import scripted_words

        monkeypatch.setenv("NARRATOR_QUESTIONS", "off")
        agent = self._agent()
        reply = scripted_words(agent.state, agent.runtime, "gerai")
        assert reply and "Ar tiks numeris" in reply
        assert agent.state.turn.directives.ticket is None

    def test_retry_stays_scripted_even_in_narrator_mode(self, db_connection, monkeypatch):
        from agent.decide.rules.reply import scripted_words

        monkeypatch.setenv("NARRATOR_QUESTIONS", "on")
        agent = self._agent()
        agent.state.ticket.context.ask_retry = "phone"
        reply = scripted_words(agent.state, agent.runtime, "kazkas neaisku")
        assert reply and "skaitmenimis" in reply  # precision repeat, no LLM
        assert agent.state.turn.directives.ticket is None

    def test_hours_directive(self, db_connection, monkeypatch):
        from agent.decide.rules.reply import scripted_words
        from agent.speak.context_card import context_card

        monkeypatch.setenv("NARRATOR_QUESTIONS", "on")
        agent = self._agent()
        agent.state.ticket.stage = "hours"
        agent.state.ticket.context = TicketContext(intro_done=True)
        assert scripted_words(agent.state, agent.runtime, "tiks tas") is None
        assert agent.state.turn.directives.ticket["kind"] == "hours"
        assert "patogiausia" in context_card(agent.state, agent.runtime)
