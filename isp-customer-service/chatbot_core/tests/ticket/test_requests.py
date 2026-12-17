"""Requests (M6, D-11): a question outside the agent's knowledge is registered for the
responsible person — never answered, never diagnosed."""

import json

import pytest
from agent.decide.rules import requests
from agent.decide.rules.ticket import caller_owed

from tests.asked_state import next_turn

FUNCTION = "Prašymai"


def _caller(make_state, problem, said):
    state = make_state("+37060020109")
    state.identity.customer_id = "CUST109"
    state.intake.problem_type = problem
    state.intake.heard_utterances = [said, "Taip", "Aldona"]
    return state


class TestStartRequest:
    def test_a_billing_question_starts_a_billing_request(self, make_state, make_runtime):
        state = _caller(make_state, "billing", "kodėl tokia didelė sąskaita")

        requests.start_request(state, make_runtime())

        assert state.ticket.request_type == "billing_request"
        assert state.ticket.stage == "phone"

    def test_the_caller_name_comes_before_the_contacts(self, make_state, make_runtime):
        state = _caller(make_state, "billing", "kodėl tokia didelė sąskaita")
        state.identity.result_pending = True
        requests.start_request(state, make_runtime())

        assert caller_owed(state)
        state.identity.caller_name = "Aldona"
        assert not caller_owed(state)


class TestTicketStatus:
    def test_no_open_ticket_is_said_plainly(self, make_state, make_runtime):
        from agent.inform import inform_text

        state = _caller(make_state, "ticket_status", "kada atvažiuos meistras")
        rt = make_runtime()

        requests.answer_ticket_status(state, rt)

        assert state.diagnosis.verdicts["network"]["reason"] == "no_open_ticket"
        assert "nematau" in inform_text(state, rt, "no_open_ticket")

    def test_an_open_ticket_gets_the_note_and_its_status(self, make_state, make_runtime):
        calls = []
        state = _caller(make_state, "ticket_status", "kada atvažiuos meistras")
        state.identity.open_tickets = [
            {"ticket_id": "TKT9", "problem_type": "internet_down", "status": "open"}
        ]
        rt = make_runtime(fake_tools=lambda name, args: calls.append((name, args)) or {})

        requests.answer_ticket_status(state, rt)

        assert calls and calls[0][0] == "append_ticket_note" and calls[0][1]["ticket_id"] == "TKT9"
        assert state.closing.appended_ticket_id == "TKT9"


class TestDebtDispute:
    """After the debt news (Andrius, 2026-10-30): a claimed payment is asked for its details
    (when, how, how much), then offered to the responsible person; unclear is never a no."""

    def _told_debt(self, make_state):
        state = _caller(make_state, "internet_down", "neveikia internetas")
        state.diagnosis.verdicts["network"] = {"reason": "billing_suspended"}
        state.diagnosis.news_delivered = True
        return state

    def test_a_claimed_payment_is_asked_for_its_details_then_offered(
        self, make_state, make_runtime
    ):
        state = self._told_debt(make_state)
        rt = make_runtime()

        assert (
            requests.debt_offer_turn(next_turn(state), rt, "Kaip tai skola, aš sumokėjau")
            == "ask_facts"
        )
        assert requests.debt_offer_turn(next_turn(state), rt, "Liepą, 40 eurų, pavedimu") == "offer"
        assert state.closing.debt_claim == {
            "when": "liepos mėn.",
            "amount": "40 €",
            "how": "banko pavedimu",
        }
        assert requests.debt_offer_turn(next_turn(state), rt, "Taip, užregistruokite") == "start"
        assert state.ticket.request_type == "billing_request"
        assert state.ticket.request_note == "Kaip tai skola, aš sumokėjau"

    def test_the_details_are_asked_twice_at_most(self, make_state, make_runtime):
        state = self._told_debt(make_state)
        rt = make_runtime()
        assert (
            requests.debt_offer_turn(next_turn(state), rt, "Bet aš mokiau, žinokit,") == "ask_facts"
        )
        assert (
            requests.debt_offer_turn(next_turn(state), rt, "Liepos mėnesį 40 eur.") == "ask_facts"
        )
        assert requests.debt_offer_turn(next_turn(state), rt, "Nežinau") == "offer"

    def test_a_question_while_the_details_are_asked_is_answered_and_kept(
        self, make_state, make_runtime
    ):
        state = self._told_debt(make_state)
        rt = make_runtime()
        assert requests.debt_offer_turn(
            next_turn(state), rt, "Aš mokėjau. Liepos 12 diena? 40 eurų."
        ) == ("ask_facts")
        assert requests.debt_offer_turn(next_turn(state), rt, "Jūs to nematot?") == "facts_question"
        assert state.closing.debt_questions == ["Jūs to nematot?"]

    def test_details_after_the_offer_add_to_the_way_of_paying(self, make_state, make_runtime):
        state = self._told_debt(make_state)
        rt = make_runtime()
        requests.debt_offer_turn(next_turn(state), rt, "Aš mokėjau liepos 12 d. 40 eurų pavedimu")
        assert requests.debt_offer_turn(next_turn(state), rt, "Per Svetbanką.") == "noted"
        assert state.closing.debt_claim["how"] == "banko pavedimu, per Swedbank"
        assert state.closing.debt_offer_unclear == 0
        assert requests.debt_offer_turn(next_turn(state), rt, "Taip") == "start"

    def _sum_asked(self, make_state, make_runtime):
        """Live 2026-11-16: the month and the way were said, the sum was asked last."""
        state = self._told_debt(make_state)
        rt = make_runtime()
        assert requests.debt_offer_turn(next_turn(state), rt, "Aš mokėjau sąskaitą.") == "ask_facts"
        assert (
            requests.debt_offer_turn(next_turn(state), rt, "Liepos mėnesį, grynais.") == "ask_facts"
        )
        return state, rt

    def test_a_bare_number_for_the_asked_sum_is_asked_back(self, make_state, make_runtime):
        state, rt = self._sum_asked(make_state, make_runtime)
        # The phone line lost „eurų": the agent asks, it does not guess.
        assert requests.debt_offer_turn(next_turn(state), rt, "39 sol.") == "confirm_amount"
        assert state.closing.debt_amount_check == "39 €"
        assert "amount" not in state.closing.debt_claim
        assert requests.debt_offer_turn(next_turn(state), rt, "Taip, teisingai.") == "offer"
        assert state.closing.debt_claim["amount"] == "39 €"
        assert requests.debt_claim_text(state) == "liepos mėn., grynais, 39 €"

    def test_a_no_leaves_the_sum_unsaid_and_a_new_number_is_asked_back(
        self, make_state, make_runtime
    ):
        state, rt = self._sum_asked(make_state, make_runtime)
        requests.debt_offer_turn(next_turn(state), rt, "39 sol.")
        assert requests.debt_offer_turn(next_turn(state), rt, "Ne, 49.") == "confirm_amount"
        assert state.closing.debt_amount_check == "49 €"
        # Asked back twice for a guess; a „ne" with a new number is a correction — asked back
        # once more (#81, live: „Ne, 50." was dropped); then the offer goes on without it.
        assert requests.debt_offer_turn(next_turn(state), rt, "Ne, 59.") == "confirm_amount"
        assert state.closing.debt_amount_check == "59 €"
        assert requests.debt_offer_turn(next_turn(state), rt, "Ne, 69.") == "offer"
        assert "amount" not in state.closing.debt_claim

    def test_the_correction_said_twice_is_read_by_its_first_number(self, make_state, make_runtime):
        """Call 0005: „Ne, 50. 5 0." — the digits repeated after the number."""
        state, rt = self._sum_asked(make_state, make_runtime)
        requests.debt_offer_turn(next_turn(state), rt, "Sveikias 10!")
        requests.debt_offer_turn(next_turn(state), rt, "Ne, penkis 10.")
        assert requests.debt_offer_turn(next_turn(state), rt, "Ne, 50. 5 0.") == "confirm_amount"
        assert state.closing.debt_amount_check == "50 €"
        assert requests.debt_offer_turn(next_turn(state), rt, "Taip.") == "offer"
        assert state.closing.debt_claim["amount"] == "50 €"

    def test_a_sum_with_its_currency_needs_no_asking_back(self, make_state, make_runtime):
        state, rt = self._sum_asked(make_state, make_runtime)
        assert requests.debt_offer_turn(next_turn(state), rt, "39 eurus.") == "offer"
        assert state.closing.debt_claim["amount"] == "39 €"

    def test_a_number_before_the_sum_is_asked_is_no_sum(self, make_state, make_runtime):
        state = self._told_debt(make_state)
        # „Aš sumokėjau 30" opens the dispute: 30 may be a day — the details are asked.
        assert (
            requests.debt_offer_turn(next_turn(state), make_runtime(), "Aš sumokėjau 30")
            == "ask_facts"
        )

    def test_a_date_is_no_sum(self):
        from agent.perceive.payment_claim import bare_amount

        assert bare_amount("Liepos 30 d.") is None
        assert bare_amount("39 sol.") == "39 €"
        assert bare_amount("12,50") == "12,50 €"
        assert bare_amount("Nuo 9 iki 13") is None  # two numbers: not one sum

    def test_asr_variants_of_a_bank_are_the_bank(self):
        from agent.perceive.payment_claim import read_payment_claim

        assert read_payment_claim("Per banką, per satbanką mokiau.")["how"] == "per Swedbank"

    def test_a_sum_after_the_month_is_no_day(self, make_state, make_runtime):
        state = self._told_debt(make_state)
        requests.debt_offer_turn(
            next_turn(state), make_runtime(), "Aš mokėjau liepą 40 eur per banką"
        )
        assert state.closing.debt_claim["when"] == "liepos mėn."
        requests.debt_offer_turn(next_turn(state), make_runtime(), "Per Swedbank")
        assert state.closing.debt_claim["how"] == "per Swedbank"

    def test_an_amount_and_a_month_alone_are_a_claim(self, make_state, make_runtime):
        state = self._told_debt(make_state)
        assert requests.debt_offer_turn(
            next_turn(state), make_runtime(), "Liepos mėnesis 40 eur."
        ) == ("ask_facts")

    def test_agreeing_with_the_debt_is_no_dispute(self, make_state, make_runtime):
        state = self._told_debt(make_state)

        assert (
            requests.debt_offer_turn(next_turn(state), make_runtime(), "Aišku, ačiū, sumokėsiu")
            is None
        )

    def test_a_declined_offer_registers_nothing(self, make_state, make_runtime):
        state = self._told_debt(make_state)
        rt = make_runtime()
        assert requests.debt_offer_turn(next_turn(state), rt, "Nesutinku su ta skola") == "offer"

        assert requests.debt_offer_turn(next_turn(state), rt, "Ne, nereikia") == "declined"
        assert state.ticket.request_type is None and state.ticket.stage is None

    def test_unclear_answers_are_asked_again_never_declined(self, make_state, make_runtime):
        """Live 2026-10-30: the second unclear answer („Pasižiūrėkit.") was a silent decline."""
        state = self._told_debt(make_state)
        rt = make_runtime()
        requests.debt_offer_turn(next_turn(state), rt, "Nesutinku su ta skola")

        for unclear in ("Hmm, nežinau, kaip čia", "Nu, kažkaip keista"):
            assert requests.debt_offer_turn(next_turn(state), rt, unclear) == "clarify"
        assert requests.debt_offer_turn(next_turn(state), rt, "Pasižiūrėkit.") == "start"

    def test_unclear_answers_past_the_cap_leave_the_offer_unanswered(
        self, make_state, make_runtime
    ):
        """Andrius (T26): `debt_offer_clarify_max` re-asks; the next unclear answer is no „no" —
        nothing is registered and the wrap-up goes on."""
        state = self._told_debt(make_state)
        rt = make_runtime()
        requests.debt_offer_turn(next_turn(state), rt, "Nesutinku su ta skola")
        for unclear in ("Hmm, nežinau, kaip čia", "Nu, kažkaip keista"):
            assert requests.debt_offer_turn(next_turn(state), rt, unclear) == "clarify"
        third = requests.debt_offer_turn(next_turn(state), rt, "Ėėė")
        assert third == "unanswered"
        assert state.closing.debt_offer == "unanswered"
        assert state.ticket.request_type is None and state.ticket.stage is None
        # A request for a person later still opens the offer again.
        assert (
            requests.debt_offer_turn(next_turn(state), rt, "Gerai, sujunkite su buhalterija")
            == "offer"
        )

    def test_a_question_in_the_offer_is_explained_and_kept_for_the_ticket(
        self, make_state, make_runtime
    ):
        state = self._told_debt(make_state)
        rt = make_runtime()
        requests.debt_offer_turn(next_turn(state), rt, "Nesutinku su ta skola")

        assert (
            requests.debt_offer_turn(next_turn(state), rt, "O kodėl jūs nematote mokėjimo?")
            == "explain"
        )
        assert state.closing.debt_questions == ["O kodėl jūs nematote mokėjimo?"]

    def test_a_request_for_a_person_after_a_decline_offers_again(self, make_state, make_runtime):
        """Live 2026-10-30: „Taip, užregistruokit" after the decline got a spoken promise only."""
        state = self._told_debt(make_state)
        rt = make_runtime()
        requests.debt_offer_turn(next_turn(state), rt, "Nesutinku su ta skola")
        requests.debt_offer_turn(next_turn(state), rt, "Ne, nereikia")

        assert (
            requests.debt_offer_turn(next_turn(state), rt, "Gerai, sujunkite su buhalterija")
            == "offer"
        )
        assert requests.debt_offer_turn(next_turn(state), rt, "Taip, užregistruokit") == "start"


@pytest.mark.parametrize(
    "said, answer",
    [
        ("Registruoti, bet jinai…", "yes"),
        ("Gerai, ačiū.", "yes"),
        ("Ne, neregistruoti", "no"),
        ("Neregistruokite", "no"),
    ],
)
def test_consent_reads_the_infinitive(said, answer):
    from agent.perceive.detectors import detect_ticket_consent

    assert detect_ticket_consent(said) == answer


@pytest.mark.parametrize(
    "said, answer",
    [
        ("Būtų ne. Būtinai, registruoju.", "yes"),  # live 2026-11-18: a garbled start, then yes
        ("Neregistruoju. Registruokit, registruokit.", "yes"),  # the same call, two turns on
        ("Taip. Ne, nereikia.", "no"),  # a yes taken back
        ("Neregistruoju.", "no"),
        ("Ne, nereikia. Ačiū.", "no"),  # a sentence with no answer does not undo one
        ("Būtinai.", "yes"),
    ],
)
def test_the_last_answer_in_a_turn_counts(said, answer):
    """Across sentences the caller's LAST answer counts; inside one, a denial still wins."""
    from agent.perceive.detectors import detect_ticket_consent

    assert detect_ticket_consent(said) == answer


def test_a_garbled_start_does_not_decline_the_debt_offer(make_state, make_runtime):
    """Live 2026-11-18 (`…123816…0001`): „Būtų ne. Būtinai, registruoju." → „Gerai,
    neregistruoju"; the caller needed two more turns to get the ticket."""
    state = TestDebtDispute()._told_debt(make_state)
    rt = make_runtime()
    requests.debt_offer_turn(next_turn(state), rt, "Nesutinku su ta skola")
    assert (
        requests.debt_offer_turn(next_turn(state), rt, "Būtų ne. Būtinai, registruoju.") == "start"
    )


def test_a_request_ticket_is_about_its_own_intent():
    from agent.intents import intent_for_ticket_type

    assert intent_for_ticket_type("billing_request") == "billing"
    assert intent_for_ticket_type("fault_technician") is None


def _identified(make_state, phone="+37060030307", customer="CUST307"):
    state = make_state(phone)
    state.identity.customer_id = customer
    return state


# --- from test_live_calls_m6.py ---


class TestStartedRequestIsNotDiagnosed:
    """C — a billing request became an unclear fault and the cancel-confirm spoke of a
    technician."""

    def test_no_second_diagnosis(self, make_state, make_runtime):
        from agent.decide.rules import requests
        from agent.execute.diagnosis import ensure_diagnosed

        state = _identified(make_state, "+37060020109", "CUST109")
        state.intake.problem_type = "billing"
        rt = make_runtime()
        requests.start_request(state, rt)

        ensure_diagnosed(state, rt)

        assert state.ticket.request_type == "billing_request"

    def test_the_cancel_confirm_speaks_of_the_request(self, make_state, make_runtime):
        from agent.contract.locale import phrase

        text = phrase("identification.ticket_cancel_confirm_request")
        assert "meistr" not in text and "atsakingam" in text
