"""Replies and requests through the understanding layer (T26, D-29): the debt dialogue (the news
disputed, the payment details, the sum checked, the offer to register), the wrap-up after the news,
and what the reply layer reads from a free turn (which address, a bare „ne", a question to pass on,
a name given unasked).

Every question is tested with each kind and the turn after it, through the real graph where the
call can get there; every open state also with a turn another rule took before the answer. Where
the layer keeps the legacy behaviour, both paths are run.
"""

import pytest
from agent.understanding.contracts import AnswerKind, Expectation

FUNCTION = "Atsakymai ir prašymai (T26)"


@pytest.fixture(params=["legacy", "layer"])
def mode(request, monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", request.param)
    return request.param


@pytest.fixture
def layer(monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", "layer")


def _rules(question_id, text, **context):
    from agent.understanding.rules import readers

    exp = Expectation(question_id=question_id, expects="open", use_llm=False, context=context)
    reading, final = readers()[question_id](exp, text)
    assert final
    return reading


# --- the rule readers ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("question", "said", "context", "kind", "signals"),
    [
        ("debt_news", "Kaip tai skola, aš sumokėjau", {}, "value", ["dispute", "paid"]),
        ("debt_news", "Gerai, sujunkite su buhalterija", {}, "value", ["handover"]),
        # „O kiek nemokėjau?" asks for the sum just said: no dispute.
        ("debt_news", "O kiek nemokėjau?", {}, "question", []),
        ("debt_news", "Aišku, ačiū, sumokėsiu", {}, "other_answer", []),
        ("debt_news", "Viso gero", {}, "farewell", []),
        ("debt_news", "Nebenoriu kalbėti", {}, "refusal", []),
        ("debt_facts", "Taip, teisingai.", {"amount_check": True}, "yes", []),
        # A „taip" with no sum being checked answers nothing here.
        ("debt_facts", "Taip", {}, "unclear", []),
        ("debt_facts", "Ne, 50, aš mokėjau liepą", {"amount_check": True}, "no", ["paid"]),
        # The mixed turn: a question and the yes — the yes answers the check.
        ("debt_facts", "Ar gerai užrašėte? Taip, teisingai", {"amount_check": True}, "yes", []),
        ("debt_facts", "Jūs to nematot?", {}, "question", ["asks"]),
        ("debt_facts", "39 sol.", {}, "value", []),
        ("debt_offer", "Taip, bet kodėl tiek daug?", {}, "yes", ["asks"]),
        ("debt_offer", "Būtų ne. Būtinai, registruoju.", {}, "yes", []),
        ("debt_offer", "Pasižiūrėkit.", {}, "yes", []),
        ("debt_offer", "Ne, nereikia", {}, "no", []),
        ("debt_offer", "Per Svetbanką.", {}, "value", ["paid"]),
        ("debt_offer", "Hmm, nežinau, kaip čia", {}, "unclear", []),
        ("inform_wrap", "Tai koks gedimas?", {"news_out": True}, "question", ["asks_news"]),
        ("inform_wrap", "Taip, viso gero", {"news_out": True}, "farewell", []),
        ("inform_wrap", "Vilma", {"news_out": True}, "other_answer", ["content"]),
        ("inform_wrap", "Mhm", {"news_out": True}, "unclear", []),
    ],
    ids=lambda v: v if isinstance(v, str) else "",
)
def test_the_readers(question, said, context, kind, signals):
    r = _rules(question, said, **context)
    assert r.kind.value == kind
    assert all(r.has(s) for s in signals), r.signals


def test_the_payment_parts_are_read_with_the_callers_words():
    r = _rules("debt_facts", "Liepą, 40 eurų, pavedimu")
    assert (r.part("when"), r.part("how"), r.part("amount")) == (
        "liepos mėn.",
        "banko pavedimu",
        "40 €",
    )
    assert r.part("said") == "Liepą, 40 eurų, pavedimu"
    assert _rules("debt_facts", "39 sol.").part("bare_amount") == "39 €"
    assert _rules("debt_facts", "Ne, 50. 5 0.", amount_check=True).part("first_amount") == "50 €"


@pytest.mark.parametrize(
    ("said", "signals"),
    [
        # Live 2026-09-07: the address question carried a „not now" word.
        ("Negaliu pasakyti, dėl kokio adreso skambinate?", ["asks_address", "question"]),
        ("V kaip Vilnius, A kaip Antanas", ["spelled"]),
        ("Neveikia internetas, kaip galit padėt?", ["help_request"]),
        ("Ne", ["bare_negation"]),
        ("Ar dar ilgai?", ["question"]),
    ],
    ids=str,
)
def test_the_free_turn_tells_the_reply_layer(said, signals):
    r = _rules("free_turn", said)
    assert all(r.has(s) for s in signals), r.signals


def test_an_own_name_with_a_goodbye_keeps_the_name():
    """The holder clarification reads a correction from the caller_name reading: a goodbye in the
    same breath must not lose the name the caller gave as their own."""
    from agent.understanding.contracts import AnswerKind, Expectation
    from agent.understanding.rules.free import read_caller_name

    exp = Expectation(question_id="caller_name", expects="value", anchor="", use_llm=False)
    reading, _ = read_caller_name(exp, "Ne, mano vardas Giedrius, ačiū, viso gero")
    assert reading.kind == AnswerKind.FAREWELL
    assert reading.part("name") == "Giedrius" and reading.has("names_self")
    reading, _ = read_caller_name(exp, "Ačiū, viso gero")
    assert reading.part("name") is None


def test_a_name_given_unasked_is_a_part_of_the_name_reading():
    r = _rules("caller_name", "Čia Aldona, internetas neveikia")
    assert r.part("introduced") == "Aldona"
    assert r.part("relation")


# --- the debt dialogue through the real graph (both paths) ---------------------------------------


def _debt(diagnosing):
    c = diagnosing("billing_suspended")
    c.say("Gerai")
    assert c.rule == "inform.template" and c.state.diagnosis.news_delivered
    return c


def test_a_claimed_payment_is_asked_offered_and_registered(diagnosing, mode):
    c = _debt(diagnosing)
    c.say("Kaip tai skola, aš sumokėjau")
    assert c.state.closing.debt_offer == "facts" and c.rule == "inform.debt_claim"
    c.say("Liepą, 40 eurų, pavedimu")
    assert c.state.closing.debt_offer == "asked" and c.rule == "inform.debt_offer"
    c.say("Taip, bet greičiau")
    assert c.state.ticket.request_type == "billing_request"
    assert c.state.ticket.stage == "phone"


def test_a_bare_sum_is_asked_back_and_a_yes_takes_it(diagnosing, mode):
    c = _debt(diagnosing)
    c.say("Kaip tai skola, aš sumokėjau")
    c.say("Liepą, grynais")
    c.say("39 sol.")
    assert c.state.closing.debt_amount_check == "39 €"
    c.say("Taip, teisingai")
    assert c.state.closing.debt_claim["amount"] == "39 €"
    assert c.state.closing.debt_offer == "asked"


def test_a_no_with_a_number_is_a_correction_asked_back(diagnosing, mode):
    c = _debt(diagnosing)
    c.say("Kaip tai skola, aš sumokėjau")
    c.say("Liepą, grynais")
    c.say("39 sol.")
    c.say("Ne, 50.")
    assert c.state.closing.debt_amount_check == "50 €"
    c.say("Taip")
    assert c.state.closing.debt_claim["amount"] == "50 €"


def test_a_question_to_the_offer_is_explained_and_a_yes_after_it_registers(diagnosing, mode):
    c = _debt(diagnosing)
    c.say("Nesutinku su ta skola")
    assert c.state.closing.debt_offer == "asked"
    c.say("O kodėl jūs nematote mokėjimo?")
    assert c.rule == "inform.debt_explain"
    assert c.state.closing.debt_questions == ["O kodėl jūs nematote mokėjimo?"]
    c.say("Taip")
    assert c.state.ticket.request_type == "billing_request"


def test_a_no_declines_and_a_request_for_a_person_offers_again(diagnosing, mode):
    c = _debt(diagnosing)
    c.say("Nesutinku su ta skola")
    c.say("Ne, nereikia")
    assert c.state.closing.debt_offer == "declined" and c.rule == "inform.debt_declined"
    c.say("Gerai, sujunkite su buhalterija")
    assert c.state.closing.debt_offer == "asked"


def test_details_after_the_offer_are_noted_and_the_offer_stands(diagnosing, mode):
    c = _debt(diagnosing)
    c.say("Nesutinku su ta skola")
    c.say("Per Svetbanką.")
    assert c.state.closing.debt_claim["how"] == "per Swedbank"
    assert c.state.closing.debt_offer == "asked"
    c.say("Taip")
    assert c.state.ticket.request_type == "billing_request"


def test_a_goodbye_in_the_dialogue_ends_the_call(diagnosing, mode):
    """After the news the call is not mid-process: a goodbye ends it, the open offer with it."""
    c = _debt(diagnosing)
    c.say("Nesutinku su ta skola")
    c.say("Ačiū, viso gero")
    assert c.state.closing.case_closed
    assert c.state.ticket.request_type is None


def test_agreeing_with_the_debt_is_the_wrap_up(diagnosing, mode):
    c = _debt(diagnosing)
    c.say("Aišku, ačiū, sumokėsiu")
    assert c.state.closing.debt_offer is None
    assert c.rule.startswith("inform.")


# --- the offer's cap and the turn another rule took (layer) -----------------------------------------


def test_unclear_answers_past_the_cap_leave_the_offer_and_the_wrap_up_goes_on(diagnosing, layer):
    c = _debt(diagnosing)
    c.say("Nesutinku su ta skola")
    c.say("Hmm, nežinau, kaip čia")
    c.say("Nu, kažkaip keista")
    assert c.state.closing.debt_offer == "asked"
    c.say("Ėėė")
    assert c.state.closing.debt_offer == "unanswered"
    assert c.rule == "inform.debt_unanswered"
    assert c.state.ticket.request_type is None
    c.say("Taip")  # a yes now is to „Ar dar kuo galiu padėti?": the narrator takes it
    assert c.rule == "inform.wants_more"
    assert c.state.ticket.request_type is None


def test_questions_to_the_offer_are_explained_up_to_the_cap(diagnosing, layer):
    """Every question to the offer is explained and the offer asked again — up to
    `debt_offer_explain_max`; after that a question counts as unclear, so the open offer closes."""
    from agent.contract import limits

    c = _debt(diagnosing)
    c.say("Nesutinku su ta skola")
    asks = ["O kodėl jūs nematote mokėjimo?", "O kur jis dingo?", "Kada jūs tai patikrinsite?"]
    for said in asks[: limits.get("debt_offer_explain_max")]:
        c.say(said)
        assert c.rule == "inform.debt_explain"
    for _ in range(limits.get("debt_offer_clarify_max")):
        c.say("Kodėl jūs nematote mano mokėjimo?")
        assert c.rule == "inform.debt_offer" and c.state.closing.debt_offer == "asked"
    c.say("Kodėl tokia didelė suma?")
    assert c.state.closing.debt_offer == "unanswered"
    assert c.state.ticket.request_type is None


def test_an_answer_after_the_address_question_does_not_register(diagnosing, mode):
    """The offer is out; the caller asks which address the call is about (the reply layer answers
    it first, „…jei skambinate dėl kito adreso — pasakykite"). The „taip" after it answers that,
    not the offer: the layer asks the offer again; the legacy path took it as the consent."""
    c = _debt(diagnosing)
    c.say("Nesutinku su ta skola")
    c.say("O dėl kokio adreso jūs kalbate?")
    assert c.rule == "identification.address_info"
    c.say("Taip")
    if mode == "layer":
        assert c.state.ticket.request_type is None
        assert c.rule == "inform.debt_offer" and c.state.closing.debt_offer == "asked"
        c.say("Taip, registruokite")
        assert c.state.ticket.request_type == "billing_request"
    else:
        assert c.state.ticket.request_type == "billing_request"


def test_a_yes_after_another_turn_at_the_cap_is_asked_again_not_dropped(diagnosing, layer):
    """Two unclear answers used the cap; another rule then took a turn. The caller's yes after it
    is not read (it may answer that rule), but it does not leave the offer unanswered either: the
    offer is asked again and the next yes registers."""
    c = _debt(diagnosing)
    c.say("Nesutinku su ta skola")
    c.say("Hmm, nežinau, kaip čia")
    c.say("Nu, kažkaip keista")
    assert c.state.closing.debt_offer_unclear == 2
    c.say("O dėl kokio adreso jūs kalbate?")
    assert c.rule == "identification.address_info"
    c.say("Taip, registruokite")
    assert c.state.closing.debt_offer == "asked" and c.rule == "inform.debt_offer"
    assert c.state.closing.debt_offer_unclear == 2
    c.say("Taip")
    assert c.state.ticket.request_type == "billing_request"


def test_a_sum_check_answered_after_another_turn_is_dropped(diagnosing, layer):
    c = _debt(diagnosing)
    c.say("Kaip tai skola, aš sumokėjau")
    c.say("Liepą, grynais")
    c.say("39 sol.")
    c.say("O dėl kokio adreso jūs kalbate?")
    assert c.rule == "identification.address_info"
    c.say("Taip")
    assert "amount" not in c.state.closing.debt_claim
    assert c.state.closing.debt_amount_check is None


def test_an_empty_turn_to_the_offer_asks_again(make_state, make_runtime, layer):
    from agent.decide.rules import requests

    state, rt = make_state("+37060020101"), make_runtime()
    state.identity.customer_id = "CUST101"
    state.diagnosis.verdicts["network"] = {"reason": "billing_suspended"}
    state.diagnosis.news_delivered = True
    requests.debt_offer_turn(state, rt, "Nesutinku su ta skola")
    assert requests.debt_offer_turn(state, rt, "") == "clarify"
    assert requests.debt_offer_turn(state, rt, "Taip") == "start"


# --- the wrap-up after the news (both paths) ---------------------------------------------------------


def _outage(diagnosing):
    c = diagnosing("active_outage")
    c.say("Gerai")
    assert c.rule == "inform.template"
    return c


@pytest.mark.parametrize(
    ("said", "rule", "ends"),
    [
        ("Taip", "inform.wants_more", False),  # a yes to „Ar dar kuo galiu padėti?"
        ("Ne", "inform.wrap_close", True),
        # A goodbye is closed by the turn head before the wrap-up reads it.
        ("Ne, ačiū", "closing.closed_this_turn", True),
        ("Taip, viso gero", "closing.closed_this_turn", True),
        # A question by its form: the legacy path passes it to the narrator before the wrap-up;
        # the layer's wrap-up reads it (and counts it, T29).
        ("O kada sutvarkys?", "question", False),
        ("Noriu dar paklausti", "inform.wants_more", False),
        ("Tai koks gedimas?", "inform.remind", False),
        ("Vilma", "inform.wrap_react", False),
        ("Mhm", "inform.wrap_close", True),
    ],
    ids=str,
)
def test_the_wrap_up_and_the_turn_after(diagnosing, mode, said, rule, ends):
    c = _outage(diagnosing)
    c.say(said)
    if rule == "question":
        rule = "dialog.question_passthrough" if mode == "legacy" else "inform.wants_more"
    assert c.rule == rule
    assert c.session.is_complete is ends
    if not ends:
        c.say("Ne, ačiū")
        assert c.session.is_complete


def test_content_turns_get_reactions_then_the_question(diagnosing, mode):
    c = _outage(diagnosing)
    c.say("Vilma")
    c.say("Petraitė")
    assert c.rule == "inform.wrap_react"
    c.say("Vilma Petraitė")
    assert c.rule == "inform.anything_else"
    c.say("Taip")
    # The layer counts every wrap-up turn (T29): the fourth brings the offer to register.
    assert c.rule == ("inform.wants_more" if mode == "legacy" else "inform.handover_offer")


def test_the_anything_else_marker_does_not_silence_a_contradiction(diagnosing, mode):
    """„Ar dar kuo galiu padėti?" is a wrap-up question: the contradiction rule does not yield to it
    (only safety, identification, inform and ticket questions do). The legacy path registers
    nothing."""
    from agent.decide.rules.reply import _CONFLICT_YIELDS_TO

    c = _debt(diagnosing)
    q = c.state.dialog.active_question
    if mode == "layer":
        assert q is not None and q.key == "anything_else"
        assert q.owner not in _CONFLICT_YIELDS_TO
    else:
        assert q is None or q.key != "anything_else"


def test_a_yes_means_more_only_to_our_anything_else(make_state, make_runtime, layer):
    """The yes means „more" only while our „Ar dar kuo galiu padėti?" is the question out (a
    registered question, not its words); otherwise it is content the narrator reacts to."""
    from agent.decide.rules import reply

    state, rt = make_state("+37060020102"), make_runtime()
    state.identity.customer_id = "CUST102"
    state.diagnosis.verdicts["network"] = {"reason": "active_outage"}
    state.diagnosis.news_delivered = True
    state.identity.caller_name = "Rasa"
    state.identity.result_pending = False
    state.dialog.last_question = "Ar dar kuo galiu padėti?"  # the words alone do not count
    state.turn.user_input = state.dialog.last_heard = "Taip"
    assert reply.plan_reply(state, rt, "Taip").rule == "inform.wrap_react"
    reply.asked_anything_else(state, rt)
    state.turn.free_readings.clear()
    assert reply.plan_reply(state, rt, "Taip").rule == "inform.wants_more"


# --- what the reply layer reads from a free turn ------------------------------------------------------


@pytest.fixture
def identified(make_state, make_runtime):
    state, rt = make_state("+37060012353"), make_runtime()
    state.identity.customer_id = "CUST009"
    state.identity.customer_address = "Žeimių g. 12, Kaunas"
    state.identity.caller_name = "Tomas"
    state.intake.problem_type = "internet_down"
    return state, rt


@pytest.mark.parametrize(
    "said",
    ["Negaliu pasakyti, dėl kokio adreso skambinate?", "Dėl kokio adreso kalbame?"],
    ids=str,
)
def test_the_address_question_gets_the_address(identified, mode, said):
    from agent.decide.rules import reply

    state, rt = identified
    state.turn.user_input = state.dialog.last_heard = said
    plan = reply.plan_reply(state, rt, said)
    assert plan.rule == "identification.address_info"
    assert "Žeimių" in plan.say.text


@pytest.mark.parametrize(
    ("said", "passed"),
    [
        ("O kiek tai kainuos?", True),
        ("V kaip Vilnius, A kaip Antanas", False),
        ("Gerai", False),
    ],
    ids=str,
)
def test_a_question_is_passed_to_the_narrator(identified, mode, said, passed):
    from agent.decide.rules import reply

    state, rt = identified
    state.turn.user_input = state.dialog.last_heard = said
    plan = reply.plan_reply(state, rt, said)
    assert (plan is not None and plan.rule == "dialog.question_passthrough") is passed


def test_the_perception_question_alone_passes_nothing(identified, layer):
    """Andrius (T26): only a question the rules read passes the turn to the narrator."""
    from agent.decide.rules import reply

    state, rt = identified
    said = "Nu tai va taip ir sakau"
    state.turn.user_input = state.dialog.last_heard = said
    state.turn.perception = {"source": "llm", "utterance": said, "turn_type": "question"}
    plan = reply.plan_reply(state, rt, said)
    assert plan is None or plan.rule != "dialog.question_passthrough"


def test_help_before_identification_is_the_problem_not_a_question(make_state, make_runtime, mode):
    from agent.decide.rules import reply

    state, rt = make_state("+37060099999"), make_runtime()
    state.intake.problem_type = "internet_down"
    said = "Neveikia internetas, kaip galit padėt?"
    state.turn.user_input = state.dialog.last_heard = said
    plan = reply.plan_reply(state, rt, said)
    assert plan is None or plan.rule != "dialog.question_passthrough"


def test_a_bare_no_to_the_cases_question_is_clarified(identified, mode):
    from agent.decide.rules import reply

    state, rt = identified
    state.diagnosis.verdicts["network"] = {"reason": "no_mac_observed"}
    state.case.fault, state.case.solution = "no_mac_observed", 0
    state.case.awaiting = "recent_events"
    state.turn.user_input = state.dialog.last_heard = "Ne"
    plan = reply.plan_reply(state, rt, "Ne")
    assert plan.rule == "diagnosis.negation_clarify"
    state.turn.free_readings.clear()
    state.turn.user_input = state.dialog.last_heard = "Ne, nieko nebuvo"
    plan = reply.plan_reply(state, rt, "Ne, nieko nebuvo")
    assert plan is None or plan.rule != "diagnosis.negation_clarify"


def test_a_name_given_unasked_is_taken_with_the_relation(identified, mode):
    from agent.decide.rules import reply
    from agent.perceive.slots import remember_utterance

    state, rt = identified
    state.identity.caller_name = None
    state.identity.result_pending = True
    remember_utterance(state, "Čia Aldona, mano vyro vardu sutartis")
    remember_utterance(state, "Internetas neveikia")
    assert reply._name_given_unasked(state, rt)
    assert state.identity.caller_name == "Aldona"
    from agent.perceive.caller import detect_caller_relation

    assert state.identity.caller_relation == detect_caller_relation(
        "Čia Aldona, mano vyro vardu sutartis"
    )


def test_a_ticket_demand_beside_a_side_question(identified, mode):
    from agent.decide.rules import stage

    state, rt = identified
    state.case.fault = "no_mac_observed"
    state.dialog.last_heard = state.turn.user_input = (
        "Užregistruokit meistrą, o kada jis atvažiuos?"
    )
    assert stage._demands_a_ticket(state, rt)
    state.turn.free_readings.clear()
    state.dialog.last_heard = state.turn.user_input = "O kada jis atvažiuos?"
    assert not stage._demands_a_ticket(state, rt)


# --- „Nebenoriu" to the registration offer (D1, layer) ---------------------------------------------


@pytest.fixture
def offer_out(make_state, make_runtime):
    state, rt = make_state("+37060012353"), make_runtime()
    state.identity.customer_id = "CUST009"
    state.diagnosis.verdicts["network"] = {"reason": "router_hung"}
    state.case.fault, state.case.solution = "router_hung", 0
    state.dialog.end_confirm_pending = True
    state.dialog.end_ticket_offer = True
    return state, rt


def _answer_offer(state, rt, said):
    from agent.decide.rules.head import end_confirm_answer

    state.turn.free_readings.clear()
    state.turn.user_input = state.dialog.last_heard = said
    return end_confirm_answer(state, rt, said)


def test_a_refusal_with_a_fault_owed_is_asked_once_more(offer_out, layer):
    state, rt = offer_out
    state.case.summarised = True
    assert _answer_offer(state, rt, "Nebenoriu")
    assert state.dialog.end_confirm_pending and state.dialog.end_ticket_offer_repeated
    assert not state.closing.case_closed
    assert _answer_offer(state, rt, "Nebenoriu")
    assert state.closing.closed_reason == "declined"


def test_a_yes_after_the_second_ask_registers(offer_out, layer):
    state, rt = offer_out
    state.case.summarised = True
    _answer_offer(state, rt, "Nebenoriu")
    _answer_offer(state, rt, "Gerai, registruokit")
    assert state.ticket.stage == "phone"


def test_a_refusal_with_nothing_owed_ends_the_call(offer_out, layer):
    state, rt = offer_out
    assert _answer_offer(state, rt, "Nebenoriu")
    assert state.closing.closed_reason == "declined"


def test_the_kinds_of_the_new_questions_all_have_handlers():
    from agent.decide.dispatch import get

    for qid in ("debt_news", "debt_facts", "debt_offer", "inform_wrap"):
        assert set(get(qid).handlers) == set(AnswerKind)


def test_a_turn_is_kept_once_even_when_its_address_is_read_again(make_state, make_runtime):
    """Perceive keeps the caller's sentence; the decide rules that read its address again (a reopen)
    do not add it twice — the caller's turns are counted by this buffer."""
    from agent.perceive.slots import prefill_slots_from_text, remember_utterance

    state, rt = make_state("+37060020101"), make_runtime()
    remember_utterance(state, "Ne, skambinu dėl Dainų 5")
    prefill_slots_from_text(state, rt, "Ne, skambinu dėl Dainų 5")
    assert state.intake.heard_utterances == ["Ne, skambinu dėl Dainų 5"]


@pytest.mark.parametrize(
    ("said", "wants_more"),
    [
        ("Nebenoriu kalbėti", False),
        ("Nenoriu daugiau nieko", False),
        ("Noriu dar paklausti", True),
        ("Ne, bet noriu dar paklausti", True),
    ],
    ids=str,
)
def test_a_negated_want_is_not_a_wish_for_more(said, wants_more):
    from agent.understanding.contracts import Expectation
    from agent.understanding.rules.inform import read_inform_wrap

    exp = Expectation(
        question_id="inform_wrap",
        expects="open",
        anchor="",
        use_llm=False,
        context={"news_out": True},
    )
    reading, _ = read_inform_wrap(exp, said)
    assert reading.has("wants_more") is wants_more


def test_no_wish_to_talk_closes_the_wrap_up(diagnosing, layer):
    """„Nebenoriu kalbėti" after the news is a wish to stop: the wrap-up closes, the narrator is
    not asked to answer more (the legacy reading keeps its stem match until N4)."""
    c = _outage(diagnosing)
    c.say("Nebenoriu kalbėti")
    assert c.rule == "inform.wrap_close"
    assert c.session.is_complete


def test_a_no_with_a_wish_for_more_goes_on_and_the_turn_after(diagnosing, layer):
    c = _outage(diagnosing)
    c.say("Ne, bet noriu dar paklausti")
    assert c.rule == "inform.wants_more" and not c.session.is_complete
    c.say("Ne, ačiū")
    assert c.session.is_complete
