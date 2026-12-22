"""The debt after the news (T41): the news is short, the sum and the last payment are said when the
caller asks (K11), a claimed payment is asked for one detail at a time and read back in the offer.

The live call `…143035…` is replayed: „15" (the day) had become „mokėjote 15 €?" (#133) and „Ne, 49
mokėjau. Taip, registruoti" had registered without the sum (#134). Every answer kind of the three
questions and of the offer is tested with the turn after it.
"""

import pytest
from agent.contract.locale import phrase
from agent.perceive.payment_claim import asked_amount, asked_day, corrected, read_payment_claim
from agent.understanding.contracts import Expectation

FUNCTION = "Skola: trumpa žinia ir ginčas po vieną klausimą (T41)"

FACTS = {"amount": 49.98, "months": ["2026-07", "2026-08"], "last_payment": "2026-06-05"}
WHEN = phrase("identification.debt_claim_q_when")
AMOUNT = phrase("identification.debt_claim_q_amount")
HOW = phrase("identification.debt_claim_q_how")
AGAIN = "Atsiprašau, neišgirdau. "


def _read(question_id, text, **context):
    from agent.understanding.rules import readers

    exp = Expectation(question_id=question_id, expects="open", use_llm=False, context=context)
    reading, final = readers()[question_id](exp, text)
    assert final
    return reading


@pytest.fixture
def debt(diagnosing):
    c = diagnosing("billing_suspended")
    c.state.diagnosis.verdicts["network"]["signals"] = {"billing_debt": FACTS}
    c.news = c.say("Gerai")
    assert c.rule == "inform.template"
    return c


@pytest.fixture
def claimed(debt):
    """„Kada mokėjote?" is out."""
    reply = debt.say("Kaip tai skola, aš sumokėjau")
    assert WHEN in reply and AMOUNT not in reply and HOW not in reply
    return debt


@pytest.fixture
def offered(claimed):
    """All three details in, the offer out."""
    claimed.say("lapkričio 15")
    claimed.say("49 eurai")
    claimed.say("per Swedbank")
    assert claimed.state.closing.debt_offer == "asked"
    return claimed


# --- K11: the news ---------------------------------------------------------------------------------


def test_the_news_names_the_months_and_no_figures(debt):
    assert "liepą ir rugpjūtį" in debt.news and "apribota" in debt.news
    assert "49" not in debt.news and "birželio" not in debt.news


@pytest.mark.parametrize("said", ["O kiek aš skolingas?", "Kokia suma?", "Kiek nemokėjau?"])
def test_the_sum_is_said_when_asked(debt, said):
    reply = debt.say(said)
    assert "49 eurai 98 centai" in reply and "birželio" not in reply


def test_the_last_payment_is_said_when_asked(debt):
    reply = debt.say("O kada paskutinį kartą mokėjau?")
    assert "birželio 5 d." in reply and "49" not in reply
    assert debt.state.closing.debt_offer is None


def test_the_figures_stay_off_the_card_until_they_are_said(debt):
    from agent.speak.context_card import context_card

    card = context_card(debt.state, debt.session._runtime) or ""
    assert "DEBT FACTS" in card and "49 eurai" not in card and "birželio 5" not in card
    debt.say("Kiek aš skolingas?")
    card = context_card(debt.state, debt.session._runtime) or ""
    assert "49 eurai 98 centai" in card and "birželio 5" not in card


def test_the_figures_then_a_dispute_do_not_reach_the_cap(debt):
    debt.say("Kiek aš skolingas?")
    debt.say("O kada paskutinį kartą mokėjau?")
    assert debt.state.closing.wrap_turns == 0
    assert WHEN in debt.say("Aš jau sumokėjau")
    debt.say("vakar")
    assert debt.state.closing.debt_offer == "facts"


def test_the_same_figure_asked_again_counts_to_the_cap(debt):
    debt.say("Kiek aš skolingas?")
    debt.say("Kiek aš skolingas?")
    assert debt.state.closing.wrap_turns == 1


@pytest.mark.parametrize("said", ["Aš jau sumokėjau", "Ne, aš jau sumokėjau"])
def test_a_payment_claimed_to_the_cap_offer_opens_the_dispute_once(debt, said):
    for turn in ["Vilma", "Petraitė", "Vilma Petraitė", "Nu nežinau"]:
        debt.say(turn)
    assert debt.rule == "inform.cap_offer"
    assert WHEN in debt.say(said)
    assert debt.state.closing.debt_offer == "facts"
    debt.say("Registruokit")
    assert debt.state.closing.debt_offer == "asked"
    debt.say(said)
    assert debt.state.closing.debt_offer != "facts"


@pytest.mark.parametrize("said", ["Aš jau sumokėjau lapkritį", "Per Swedbank."])
def test_a_detail_said_to_the_offer_is_noted_not_asked(debt, said):
    debt.say("Nesutinku su ta skola")
    assert "Pataisiau" in debt.say(said)
    debt.say("Taip")
    assert debt.state.ticket.request_type == "billing_request"


# --- the live call --------------------------------------------------------------------------------


def test_the_live_dispute_registers_the_date_the_sum_and_the_way(debt):
    from agent.executor_flow import _debt_dispute_details

    assert WHEN in debt.say("Aš sumokėjau")
    assert HOW in debt.say(
        "49.18. sumokėjau Ketrašimt devynius dėšimt aštuonius mokėjau lapkačio mėnesį. 15."
    )
    reply = debt.say("15 per Svetbanką")
    assert "lapkričio 15 d., per Swedbank, 49,18 €" in reply and "Ar registruoti" in reply
    reply = debt.say("Ne, 49 mokėjų. Taip, registruoti.")
    assert reply.startswith("Pataisiau: lapkričio 15 d., per Swedbank, 49 €.")
    assert debt.state.ticket.request_type == "billing_request"
    text = _debt_dispute_details(debt.state, debt.session._runtime, "")
    assert all(x in text for x in ("lapkričio 15 d.", "49 €", "per Swedbank"))


def test_one_question_at_a_time(claimed):
    assert claimed.say("lapkačio 15") == AMOUNT
    assert claimed.say("49.18") == HOW
    reply = claimed.say("per Svetbanką")
    assert "Užsirašiau: lapkričio 15 d., per Swedbank, 49,18 €." in reply


def test_a_month_alone_answers_when(claimed):
    assert claimed.say("Lapkritį") == AMOUNT


def test_details_said_in_advance_are_not_asked(debt):
    assert "Ar registruoti" in debt.say("Aš mokėjau lapkričio 15, 49 eurus per Swedbank")


# --- the answer kinds of the three questions, each with the turn after -----------------------------


@pytest.mark.parametrize("said", ["Taip", "Ne", "Žalias dangus", "eur."])
def test_no_detail_is_asked_again_then_left_out(claimed, said):
    assert claimed.say(said) == AGAIN + WHEN
    assert AMOUNT in claimed.say(said)
    assert claimed.say("49") == HOW


def test_another_detail_is_taken_and_the_same_one_asked(claimed):
    assert claimed.say("per Swedbank") == WHEN
    assert claimed.state.closing.debt_claim == {"how": "per Swedbank"}
    assert claimed.say("vakar") == AMOUNT


@pytest.mark.parametrize("said", ["Nepamenu", "Nežinau"])
def test_a_forgotten_detail_is_left_out(claimed, said):
    assert claimed.say(said) == AMOUNT
    assert claimed.say("49") == HOW
    assert "Užsirašiau: per banką, 49 €." in claimed.say("banke")


def test_a_question_is_answered_kept_and_the_detail_asked_again(claimed):
    reply = claimed.say("Jūs to nematot?")
    assert "sistemoje nematau" in reply and reply.endswith(WHEN)
    assert claimed.state.closing.debt_questions[-1] == "Jūs to nematot?"
    assert claimed.say("lapkritį") == AMOUNT


def test_the_sum_owed_is_said_and_is_no_detail(claimed):
    claimed.say("lapkritį")
    reply = claimed.say("O kiek aš skolingas?")
    assert "49 eurai 98 centai" in reply and reply.endswith(AMOUNT)
    assert "O kiek aš skolingas?" not in claimed.state.closing.debt_questions
    assert "amount" not in claimed.state.closing.debt_claim
    assert claimed.say("49") == HOW


@pytest.mark.parametrize(
    ("said", "figure", "claim", "next_question"),
    [
        (
            "Lapkričio 15. O kiek aš skolingas?",
            "49 eurai 98 centai",
            {"when": "lapkričio 15 d."},
            AMOUNT,
        ),
        (
            "Lapkričio 15, o kiek aš skolingas?",
            "49 eurai 98 centai",
            {"when": "lapkričio 15 d."},
            AMOUNT,
        ),
        (
            "Per Swedbank. O kada paskutinį kartą mokėjau?",
            "birželio 5 d.",
            {"how": "per Swedbank"},
            WHEN,
        ),
    ],
)
def test_a_detail_beside_a_figure_question_is_kept(claimed, said, figure, claim, next_question):
    reply = claimed.say(said)
    assert figure in reply and reply.endswith(next_question)
    assert claimed.state.closing.debt_claim == claim


def test_a_figure_question_opening_the_dispute_is_answered(debt):
    reply = debt.say("Kaip tai skola? Kada paskutinį kartą mokėjau?")
    assert "birželio 5 d." in reply and reply.endswith(WHEN)
    reply = debt.say("Taip, registruokit. O kiek aš skolingas?")
    assert reply.startswith("Skola — 49 eurai 98 centai") and debt.rule == "inform.debt_offer"


def test_a_figure_question_beside_the_dispute_is_answered(debt):
    reply = debt.say("Kaip tai skola? Kiek aš skolingas? Aš sumokėjau")
    assert "49 eurai 98 centai" in reply and reply.endswith(WHEN)


def test_a_figure_question_with_the_yes_is_answered(offered):
    reply = offered.say("Taip, registruokit. O kiek aš skolingas?")
    assert reply.startswith("Skola — 49 eurai 98 centai")
    assert offered.state.ticket.request_type == "billing_request"
    assert "amount" in offered.state.closing.debt_told


def test_the_engine_says_the_figures_during_the_registration(offered):
    offered.say("Taip")
    reply = offered.say("O kiek aš skolingas?")
    assert offered.rule == "ticket.debt_figures"
    assert reply.startswith("Skola — 49 eurai 98 centai") and reply.endswith("?")
    reply = offered.say("O kada paskutinį kartą mokėjau?")
    assert "birželio 5 d." in reply and offered.rule == "ticket.debt_figures"
    assert offered.state.ticket.stage == "phone"


def test_a_correction_while_the_way_is_asked(claimed):
    claimed.say("lapkritį")
    assert claimed.say("39 sol.") == HOW
    assert claimed.say("Ne, 49.") == HOW
    assert "49 €" in claimed.say("grynais")


def test_a_request_to_register_ends_the_questions(claimed):
    claimed.say("Tiesiog registruokit")
    assert claimed.state.closing.debt_offer == "asked"
    claimed.say("Taip")
    assert claimed.state.ticket.request_type == "billing_request"


def test_a_goodbye_ends_the_questions(claimed):
    claimed.say("Ačiū, viso gero")
    assert claimed.state.closing.case_closed or claimed.state.dialog.end_confirm_pending
    assert claimed.state.ticket.request_type is None


def test_the_questions_have_a_cap(claimed):
    from agent.contract import limits

    asked = 1
    while claimed.state.closing.debt_offer == "facts":
        claimed.say("Žalias dangus")
        asked += claimed.state.closing.debt_offer == "facts"
        assert asked <= limits.get("debt_claim_asks_max")
    assert claimed.state.closing.debt_offer == "asked"


def test_a_number_after_another_rules_turn_is_no_sum(claimed):
    claimed.say("lapkritį")
    claimed.say("O dėl kokio adreso jūs kalbate?")
    assert claimed.rule == "identification.address_info"
    assert claimed.say("60") == AMOUNT
    assert "amount" not in claimed.state.closing.debt_claim
    assert claimed.say("49") == HOW


# --- the answer kinds of the offer -----------------------------------------------------------------


def test_a_yes_registers_without_a_correction(offered):
    assert "Pataisiau" not in offered.say("Taip")
    assert offered.state.ticket.request_type == "billing_request"


def test_the_correction_is_said_when_the_narrator_words_the_questions(offered, monkeypatch):
    """`NARRATOR_QUESTIONS` on (the live default): the narrator would drop the correction."""
    monkeypatch.setenv("NARRATOR_QUESTIONS", "on")
    reply = offered.say("Ne, 59 mokėjau. Taip, registruoti.", llm="Kokiu numeriu skambinti?")
    assert reply.startswith("Pataisiau: lapkričio 15 d., per Swedbank, 59 €.")
    assert phrase("identification.ticket_phone") in reply


@pytest.mark.parametrize("said", ["Ne, skambinkit po 17", "Taip, aš mokėjau, skambinkit po 17"])
def test_a_calling_hour_keeps_the_sum(offered, said):
    offered.say(said)
    assert offered.state.closing.debt_claim["amount"] == "49 €"


def test_a_count_of_months_is_no_sum(claimed):
    claimed.say("lapkritį")
    assert claimed.say("Mokėjau už du mėnesius") == AGAIN + AMOUNT
    assert "amount" not in claimed.state.closing.debt_claim


def test_a_time_in_the_yes_is_no_sum(offered):
    offered.say("Taip, skambinkit po 17")
    assert offered.state.closing.debt_claim["amount"] == "49 €"
    assert offered.state.ticket.request_type == "billing_request"


@pytest.mark.parametrize(
    ("said", "claim"),
    [
        ("Ne, 59", "lapkričio 15 d., per Swedbank, 59 €"),
        ("Ne, 50. 5 0.", "lapkričio 15 d., per Swedbank, 50 €"),
        ("Ne, 16-ą", "lapkričio 16 d., per Swedbank, 49 €"),
        ("Bet spalio, ne lapkričio", "spalio mėn., per Swedbank, 49 €"),
    ],
)
def test_a_no_with_a_detail_is_read_back_again(offered, said, claim):
    assert offered.say(said) == f"Pataisiau: {claim}. Ar registruoti?"
    offered.say("Taip")
    assert offered.state.ticket.request_type == "billing_request"


@pytest.mark.parametrize("said", ["Ne", "Ne, nereikia", "Nereikia, aš 49 jau mokėjau"])
def test_a_no_registers_nothing(offered, said):
    offered.say(said)
    assert offered.state.closing.debt_offer == "declined"
    offered.say("Ne, ačiū")
    assert offered.session.is_complete and offered.state.ticket.request_type is None


def test_a_question_to_the_offer(offered):
    assert "atsakyti negaliu" in offered.say("O kodėl jūs nematote mokėjimo?")
    reply = offered.say("O kiek aš skolingas?")
    assert "49 eurai 98 centai" in reply and "Ar užregistruoti" in reply
    offered.say("Taip")
    assert offered.state.ticket.request_type == "billing_request"


def test_a_forgotten_answer_to_the_offer_is_unclear(offered):
    offered.say("Nežinau")
    assert offered.state.closing.debt_offer == "asked"
    assert offered.state.closing.debt_offer_unclear == 1


# --- the readers: what they take and what they must still reject ------------------------------------


@pytest.mark.parametrize(
    ("said", "when"),
    [
        ("lapkačio mėnesį", "lapkričio mėn."),
        ("Mokėjau lapkai čia 15-ą.", "lapkričio 15 d."),
        ("Lapkričio penkioliktą", "lapkričio 15 d."),
        ("Labko čia penkiuoliktą. Mokėjau lapkai čia 15-ą.", "lapkričio 15 d."),
        ("prieš 2 savaites", "prieš 2 savaites"),
        ("ne lapkričio, spalio", "spalio mėn."),
        ("lapkričio 49", "lapkričio mėn."),
        ("lapas", None),
        ("lapkas", None),
        # The bill paid is no date of the payment.
        ("Aš sumokėjau už liepą", None),
    ],
)
def test_when(said, when):
    assert read_payment_claim(said).get("when") == when


@pytest.mark.parametrize(
    ("said", "day"),
    [
        ("15.", "15"),
        ("penkioliktą", "15"),
        ("dvidešimt pirmą", "21"),
        ("pirmą kartą", None),
        ("49", None),
        ("32", None),
        ("15 eurų", None),
        ("prieš 2 savaites", None),
    ],
)
def test_a_day_for_the_asked_date(said, day):
    assert asked_day(said) == day


@pytest.mark.parametrize(
    ("said", "amount"),
    [
        ("49", "49 €"),
        ("39 sol.", "39 €"),
        ("49 98", "49,98 €"),
        ("49 eurai 98 centai", "49,98 €"),
        ("keturiasdešimt devynis", "49 €"),
        ("50. 5 0.", "50 €"),
        ("lapkričio 15", None),
        ("prieš 2 savaites", None),
        ("861234567", None),
        ("8 612 34567", None),
        ("Nuo 9 iki 13", None),
        ("Mokėjau už du mėnesius", None),
        ("du kartus", None),
        ("Skambinkit po 17", None),
        ("17 valandą", None),
        ("už 3 mėn. 49", "49 €"),
        ("vienuoliką eurų", "11 €"),
        ("šimtą dvidešimt penkis", "125 €"),
    ],
)
def test_a_sum_for_the_asked_amount(said, amount):
    assert asked_amount(said) == amount


_TENS = {20: "dvidešimt", 30: "trisdešimt", 40: "keturiasdešimt", 50: "penkiasdešimt"}
_DIGITS = ("vieną", "du", "tris", "keturis", "penkis", "šešis", "septynis", "aštuonis", "devynis")


@pytest.mark.parametrize("ten", sorted(_TENS))
@pytest.mark.parametrize("digit", range(1, 10))
def test_every_digit_after_a_ten_is_in_the_sum(ten, digit):
    said = f"{_TENS[ten]} {_DIGITS[digit - 1]} eurus"
    assert asked_amount(said) == f"{ten + digit} €"


def test_a_number_outside_the_correction_corrects_nothing():
    assert corrected("Taip, skambinkit po 17") == {}
    assert corrected("Ne, skambinkit po 17") == {}
    assert corrected("Taip, aš mokėjau, skambinkit po 17") == {}
    assert corrected("Ne, 49 mokėjau. Taip, registruoti.") == {"amount": "49 €"}


@pytest.mark.parametrize(
    ("said", "signal", "on"),
    [
        ("Kiek aš skolingas?", "asks_amount", True),
        ("Kokia skola?", "asks_amount", True),
        ("Kaip tai skola? Kiek aš skolingas? Aš sumokėjau", "asks_amount", True),
        ("Į kokią sąskaitą mokėti?", "asks_amount", False),
        ("Kokia jūsų sąskaita banke?", "asks_amount", False),
        ("Kiek kartų galiu mokėti dalimis skolą?", "asks_amount", False),
        ("Kiek pinigų grąžinsit už tas dienas?", "asks_amount", False),
        ("Kiek turiu mokėti?", "asks_amount", True),
        ("O ho, kiek ne mokėjau?", "asks_amount", True),
        ("Kiek aš jums mokėjau?", "asks_amount", False),
        ("Kiek laiko nemokėjau?", "asks_amount", False),
        ("Kodėl tokia skola?", "asks_amount", False),
        ("Kiek? Aš juk sumokėjau!", "asks_amount", False),
        ("Kada paskutinį kartą mokėjau?", "asks_last_payment", True),
        ("Kada sutvarkysit?", "asks_last_payment", False),
        ("Paskutinį kartą mokėjau vakar", "asks_last_payment", False),
    ],
)
def test_what_the_caller_asks_about_the_debt(said, signal, on):
    assert _read("debt_news", said).has(signal) is on


def test_the_last_payment_said_as_a_claim_opens_the_dispute():
    assert _read("debt_news", "Paskutinį kartą mokėjau vakar").kind.value == "value"
    assert _read("debt_news", "Kada paskutinį kartą mokėjau?").kind.value == "question"
    both = _read("debt_news", "Kada paskutinį kartą mokėjau? Aš juk sumokėjau!")
    assert both.kind.value == "value"
