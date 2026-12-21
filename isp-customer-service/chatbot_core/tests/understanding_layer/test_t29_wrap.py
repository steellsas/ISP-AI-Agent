"""After the news (T29, D-29): a wish for a person is the engine's — an offer to register it — and
the wrap-up ends within `wrap_turns_max` turns, whichever path took them. The speaker never
promises a call or a time nothing backs.

The live call `…131248…0004` (debt) is replayed: „Nežinau" twice, a question, a mumble, then
„Ne, aš noriu, kad įmeni sujungtumėt su žmogu" — once the agent promised a manager's call three
times with no ticket, and the wrap-up ran ten turns. Every answer kind of the new offer is tested
with the turn after it, and the turn another rule took before the answer.
"""

import pytest
from agent.understanding.contracts import Expectation

FUNCTION = "Po žinios: žmogaus prašymas ir uždarymo riba (T29)"

HANDOVER_0004 = "Ne, aš noriu, kad įmeni sujungtumėt su žmogu, nes su robotu."


@pytest.fixture
def case_call(make_state, make_runtime):
    """A Case call on a fault, the caller identified."""
    state, rt = make_state("+37060012353"), make_runtime()
    state.identity.customer_id = "CUST009"
    state.diagnosis.verdicts["network"] = {"reason": "no_mac_observed"}
    state.case.fault, state.case.solution = "no_mac_observed", 0
    return state, rt


def _read(question_id, text, **context):
    from agent.understanding.rules import readers

    exp = Expectation(question_id=question_id, expects="open", use_llm=False, context=context)
    reading, final = readers()[question_id](exp, text)
    assert final
    return reading


def _debt(diagnosing):
    c = diagnosing("billing_suspended")
    c.say("Gerai")
    assert c.rule == "inform.template"
    return c


def _outage(diagnosing):
    c = diagnosing("active_outage")
    c.say("Gerai")
    assert c.rule == "inform.template"
    return c


def _ask_person(diagnosing):
    c = _outage(diagnosing)
    c.say("Noriu, kad sujungtumėt su žmogumi")
    assert c.rule == "inform.handover_offer"
    assert c.state.closing.handover_offer == "asked"
    return c


# --- the readers -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "handover"),
    [
        (HANDOVER_0004, True),
        ("Sujunkite su operatoriumi", True),
        ("Noriu kalbėti su gyvu žmogumi", True),
        ("Gal galite sujungti su žmogumi?", True),
        ("Užregistruokit, tegul paskambina", True),
        # A denial of the request itself, or the stem inside a negated verb, is none.
        ("Nesujunkite, nereikia", False),
        ("Ne, nereikia registruoti", False),
        ("Nenoriu, kad mane sujungtumėt", False),
        ("Ne, ačiū, viskas aišku", False),
        ("Noriu dar paklausti", False),
        # A „ne" right before the request denies it; a comma after „ne" answers something else.
        ("Ne, ne su žmogumi — su jumis kalbu", False),
        ("Ne, sujunkite su žmogumi", True),
        # A person named in passing is no request.
        ("Čia mano žmogaus klaida", False),
        ("Noriu žmogaus", True),
    ],
    ids=str,
)
def test_a_request_for_a_person_is_read(said, handover):
    from agent.understanding.rules.debt import wants_handover

    assert wants_handover(said) is handover
    r = _read("inform_wrap", said, news_out=True)
    assert r.has("handover") is handover
    if handover:
        assert r.kind.value == "value" and not r.has("wants_more")


@pytest.mark.parametrize(
    ("said", "kind"),
    [
        ("Taip", "yes"),
        ("Taip, ir kada paskambinsit?", "yes"),  # the yes answers the offer; the question after it
        ("Sujunkite", "yes"),  # the request said again is the consent
        ("Ne, nereikia", "no"),
        ("Nebenoriu kalbėti", "refusal"),
        ("O kada sutvarkys?", "question"),
        ("Viso gero", "farewell"),
        ("Hmm, nežinau", "unclear"),
    ],
    ids=str,
)
def test_the_offer_reader(said, kind):
    assert _read("wrap_handover", said).kind.value == kind


def test_a_no_with_a_person_named_in_passing_is_no_yes_to_the_debt_offer():
    r = _read("debt_offer", "Ne, čia mano žmogaus klaida, sumokėsiu")
    assert r.kind.value != "yes" and not r.has("handover")


# --- #116: the request for a person after the news -----------------------------------------------


def test_the_live_request_after_the_debt_news_opens_the_debt_offer(diagnosing):
    """#116: the ASR'd request with a leading „Ne," reaches the debt dialogue's offer."""
    c = _debt(diagnosing)
    c.say(HANDOVER_0004)
    assert c.state.closing.debt_offer == "asked" and c.rule == "inform.debt_offer"
    c.say("Taip")
    assert c.state.ticket.request_type == "billing_request"


def test_a_request_after_the_outage_news_is_offered_and_a_yes_registers(diagnosing):
    c = _ask_person(diagnosing)
    c.say("Taip")
    assert c.state.closing.handover_offer == "answered"
    assert c.state.ticket.reason == "zmogaus_prasymas"
    assert c.state.ticket.request_type == "call_unfinished"
    assert c.state.ticket.stage  # the contact dialogue asks next
    assert c.rule.startswith("ticket.")


@pytest.mark.parametrize(
    ("said", "rule", "state", "ends"),
    [
        ("Taip, ir kada paskambinsit?", None, "answered", False),
        ("Ne, nereikia", "inform.handover_declined", "declined", False),
        ("Nebenoriu kalbėti", "inform.handover_declined", "declined", False),
        ("O kada sutvarkys?", "inform.handover_explain", "asked", False),
        ("Hmm, nežinau", "inform.handover_offer", "asked", False),
        # A goodbye is closed by the turn head before the offer reads it.
        ("Ne, nereikia, viso gero", "closing.closed_this_turn", None, True),
    ],
    ids=str,
)
def test_each_answer_to_the_offer_and_the_turn_after(diagnosing, said, rule, state, ends):
    c = _ask_person(diagnosing)
    c.say(said)
    if rule:
        assert c.rule == rule
    if state:
        assert c.state.closing.handover_offer == state
    assert c.session.is_complete is ends
    if ends:
        return
    if state == "answered":
        assert c.state.ticket.request_type == "call_unfinished"
        return
    if state == "asked":
        # A bare „Ne" to the offer still standing is its no: declined, not registered.
        c.say("Ne")
        assert c.state.closing.handover_offer == "declined"
        assert c.state.ticket.request_type is None
    else:
        c.say("Ne, ačiū")
        assert c.session.is_complete


def test_unclear_answers_past_the_cap_leave_the_offer_unanswered(diagnosing):
    from agent.contract import limits

    c = _ask_person(diagnosing)
    for _ in range(limits.get("handover_offer_clarify_max")):
        c.say("Hmm, nežinau")
        assert c.state.closing.handover_offer == "asked"
    c.say("Ėėė")
    assert c.state.closing.handover_offer == "unanswered"
    assert c.rule == "inform.handover_unanswered"
    assert c.state.ticket.request_type is None
    c.say("Ne")
    assert c.session.is_complete


def test_questions_to_the_offer_are_answered_up_to_the_cap(diagnosing):
    from agent.contract import limits

    c = _ask_person(diagnosing)
    for _ in range(limits.get("handover_offer_explain_max")):
        c.say("O kada sutvarkys?")
        assert c.rule == "inform.handover_explain"
    c.say("O kodėl tiek ilgai?")
    assert c.rule == "inform.handover_offer"  # counted as unclear now: asked again
    assert c.state.closing.handover_offer_unclear == 1


def test_the_offer_explains_with_the_news_once(diagnosing):
    """A question to the offer gets the news once; the next one is not the same paragraph again."""
    from agent.contract.locale import phrase

    c = _ask_person(diagnosing)
    first = c.say("O kada sutvarkys?")
    assert c.rule == "inform.handover_explain"
    assert phrase("identification.handover_clarify") in first
    second = c.say("O kodėl tiek ilgai?")
    assert c.rule == "inform.handover_explain"
    assert second.strip() == phrase("identification.debt_cannot_answer")


def test_the_offer_explain_does_not_repeat_a_reminder_already_said(diagnosing):
    from agent.contract.locale import phrase

    c = _outage(diagnosing)
    c.say("Tai koks gedimas?")
    assert c.rule == "inform.remind"
    c.say("Sujunkite su žmogumi")
    assert c.rule == "inform.handover_offer"
    said = c.say("O kada sutvarkys?")
    assert said.strip() == phrase("identification.debt_cannot_answer")


def test_an_answer_after_a_turn_another_rule_took_is_asked_again(diagnosing):
    """The offer is out; the caller asks which address the call is about (the reply layer answers
    that first). The „taip" after it answers that question, not the offer: asked again."""
    c = _ask_person(diagnosing)
    c.say("O dėl kokio adreso jūs kalbate?")
    assert c.rule == "identification.address_info"
    c.say("Taip")
    assert c.state.ticket.request_type is None
    assert c.rule == "inform.handover_offer" and c.state.closing.handover_offer == "asked"
    c.say("Taip, registruokite")
    assert c.state.ticket.request_type == "call_unfinished"


def test_offers_after_the_news_are_capped(diagnosing):
    from agent.contract import limits

    c = _outage(diagnosing)
    for _ in range(limits.get("news_handover_offers_max")):
        c.say("Sujunkite su žmogumi")
        assert c.rule == "inform.handover_offer"
        c.say("Ne, nereikia")
        assert c.state.closing.handover_offer == "declined"
    c.say("Sujunkite su žmogumi")
    assert c.rule == "inform.handover_spent"
    assert c.state.ticket.request_type is None


def test_a_debt_dispute_reopens_only_while_offers_are_left(diagnosing):
    from agent.contract import limits

    c = _debt(diagnosing)
    for _ in range(limits.get("news_handover_offers_max")):
        c.say("Sujunkite su buhalterija")
        assert c.state.closing.debt_offer == "asked"
        c.say("Ne, nereikia")
        assert c.state.closing.debt_offer == "declined"
    c.say("Sujunkite su buhalterija")
    assert c.rule == "inform.handover_spent"
    assert c.state.closing.debt_offer == "declined"


# --- #117: one cap on the wrap-up -----------------------------------------------------------------


def test_the_live_wrap_up_ends_at_the_cap_with_one_offer(diagnosing):
    """#117 replayed: the wrap-up's turns are counted whichever path took them; at the cap the
    caller is offered a registration once; a no ends the call."""
    from agent.contract import limits

    c = _debt(diagnosing)
    # The first answer about the sum costs no turn (K11 left it out of the news).
    turns = ["Nežinau.", "Nežinau. nesimenu.", "O kiek aš tiksliai skolingas? Kokia suma?"]
    for said in [*turns, "Nu nežinau."]:
        c.say(said)
        assert not c.session.is_complete
    assert c.state.closing.wrap_turns == limits.get("wrap_turns_max")
    c.say("mmhm Galit nariai man nesužmogom.")
    assert c.rule == "inform.cap_offer" and c.state.closing.debt_offer == "asked"
    c.say("Ne")
    assert c.rule == "inform.wrap_close" and c.session.is_complete
    assert c.state.ticket.request_type is None


@pytest.mark.parametrize("cancelled", ["debt_offer", "handover_offer"])
def test_the_cap_after_a_cancelled_registration_says_goodbye(make_state, make_runtime, cancelled):
    """The caller took the registration and cancelled it (the offer answered, nothing registered):
    that is a no, so the cap ends the call — and the trace says no offer was made."""
    import dataclasses

    from agent.decide.rules.wrap_handover import cap_plan

    from tests.phases import CaptureTracer

    state, rt = make_state("+37060012353"), make_runtime()
    rt = dataclasses.replace(rt, tracer=CaptureTracer())
    state.identity.customer_id = "CUST009"
    reason = "billing_suspended" if cancelled == "debt_offer" else "active_outage"
    state.diagnosis.verdicts["network"] = {"reason": reason}
    state.diagnosis.news_delivered = True
    setattr(state.closing, cancelled, "answered")
    plan = cap_plan(state, rt)
    assert plan.rule == "inform.wrap_close" and plan.action.type == "close"
    caps = [e for e in rt.tracer.events if e.get("action") == "cap"]
    assert caps and caps[-1].get("offer") is False


def test_the_call_never_ends_at_the_cap_without_an_offer(diagnosing):
    """Andrius: no goodbye with nothing offered — at the cap the offer comes even when the caller
    asked for nothing; only an offer turned down before leads straight to the goodbye."""
    from agent.contract import limits

    c = _outage(diagnosing)
    for said in ["Vilma", "Petraitė", "Vilma Petraitė"][: limits.get("wrap_turns_max")]:
        c.say(said)
    assert not c.session.is_complete
    c.say("Taip")
    assert c.rule == "inform.handover_offer" and not c.session.is_complete


def test_at_the_cap_after_a_declined_offer_the_call_ends(diagnosing):
    c = _outage(diagnosing)
    c.say("Sujunkite su žmogumi")
    c.say("Ne")
    assert c.state.closing.handover_offer == "declined"
    for said in ["Vilma", "Petraitė", "Vilma Petraitė"]:
        c.say(said)
        assert not c.session.is_complete
    c.say("Taip")
    assert c.rule == "inform.wrap_close" and c.session.is_complete


def test_a_yes_to_the_cap_offer_registers(diagnosing):
    c = _outage(diagnosing)
    for said in ["O kada sutvarkys?", "Noriu dar paklausti", "O kodėl?"]:
        c.say(said)
    c.say("Nu nežinau")
    assert c.rule == "inform.handover_offer" and c.state.closing.wrap_capped
    c.say("Taip")
    assert c.state.ticket.request_type == "call_unfinished"


def test_an_unclear_answer_to_the_cap_offer_ends_after_its_cap(diagnosing):
    from agent.contract import limits

    c = _outage(diagnosing)
    for said in ["O kada sutvarkys?", "Noriu dar paklausti", "O kodėl?", "Nu nežinau"]:
        c.say(said)
    for _ in range(limits.get("handover_offer_clarify_max")):
        c.say("Ėėė")
        assert not c.session.is_complete
    c.say("Ėėė")
    assert c.rule == "inform.wrap_close" and c.session.is_complete


def test_a_question_after_the_news_is_read_by_the_wrap_up_and_counted(diagnosing):
    c = _outage(diagnosing)
    c.say("O kada sutvarkys?")
    assert c.rule == "inform.when"
    c.say("O kada sutvarkys?")
    assert c.rule == "inform.wants_more"
    assert c.state.closing.wrap_turns == 2


def test_a_how_to_question_after_the_news_keeps_its_knowledge_answer(diagnosing):
    """„Kaip…?" after the news is passed through with its knowledge-base card, and still counted."""
    c = _outage(diagnosing)
    c.say("Kaip pakeisti wifi slaptažodį?")
    assert c.rule == "dialog.question_passthrough"
    assert c.state.closing.wrap_turns == 1
    assert not c.session.is_complete


def test_the_news_is_said_again_once(diagnosing):
    c = _outage(diagnosing)
    c.say("Tai koks gedimas?")
    assert c.rule == "inform.remind"
    c.say("Tai koks gedimas?")
    assert c.rule == "inform.wants_more"


def test_a_goodbye_inside_the_cap_still_ends_the_call(diagnosing):
    c = _outage(diagnosing)
    c.say("O kada sutvarkys?")
    c.say("Ačiū, viso gero")
    assert c.session.is_complete


def test_the_silence_goodbye_spoken_over_leaves_one_turn(diagnosing):
    """The goodbye was said; the caller spoke over it and the call reopened (#82). The wrap-up does
    not start a new round: the next turn is the cap's (an offer, the caller had asked)."""
    c = _outage(diagnosing)
    c.say("O kada sutvarkys?")
    c.session.close_on_silence()
    c.session.reopen_after_silence_goodbye()
    assert not c.session.is_complete
    c.say("Tai gerai, laukiu skambučio.")
    assert c.state.closing.wrap_capped
    assert c.rule == "inform.handover_offer"
    c.say("Ne")
    assert c.session.is_complete


# --- the reply guard --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "said",
    [
        "Aptarnavimo vadybininkas jums paskambins.",
        "Kolegos su jumis susisieks artimiausiu metu.",
    ],
    ids=str,
)
def test_a_call_promised_without_a_ticket_is_not_spoken(diagnosing, said):
    from agent.contract.locale import phrase

    c = _outage(diagnosing)
    c.say("O kada sutvarkys?")  # the engine answers the first one
    reply = c.say("O kada sutvarkys?", llm=said)
    assert reply.strip() == phrase("system.no_promise")
    assert any(e.get("reason") == "unbacked_contact" for e in c.of("reply_guard"))


def test_a_promise_beside_a_plain_sentence_loses_only_the_promise(diagnosing):
    c = _outage(diagnosing)
    c.say("O kada sutvarkys?")  # the engine answers the first one
    reply = c.say("O kada sutvarkys?", llm="Meistrai jau dirba. Vadybininkas jums paskambins.")
    assert reply.strip() == "Meistrai jau dirba."


def test_a_restore_time_not_in_the_facts_is_not_spoken(diagnosing):
    c = _outage(diagnosing)
    c.say("O kada sutvarkys?")  # the engine answers the first one
    reply = c.say("O kada sutvarkys?", llm="Meistrai dirba. Ryšys atsistatys per valandą.")
    assert reply.strip() == "Meistrai dirba."
    assert any(e.get("reason") == "unbacked_time" for e in c.of("reply_guard"))


def test_the_restore_time_from_the_news_is_spoken(diagnosing):
    c = _outage(diagnosing)
    eta = c.state.identity.held_outage.get("eta") if c.state.identity.held_outage else None
    news = " ".join(c.replies)
    assert eta and eta in news
    said = f"Ryšys turėtų atsistatyti iki {eta}."
    c.say("O kada sutvarkys?")  # the engine answers the first one
    assert c.say("O kada sutvarkys?", llm=said).strip() == said


@pytest.mark.parametrize(
    "said",
    ["Šiandien iki {eta} ryšys atsistatys.", "Ryšys atsistatys šiandien iki {eta} valandos."],
    ids=str,
)
def test_the_news_time_said_with_a_day_word_is_spoken(diagnosing, said):
    c = _outage(diagnosing)
    eta = c.state.identity.held_outage["eta"]
    said = said.format(eta=eta)
    c.say("O kada sutvarkys?")  # the engine answers the first one
    assert c.say("O kada sutvarkys?", llm=said).strip() == said


def test_another_clock_time_than_the_news_is_not_spoken(diagnosing):
    c = _outage(diagnosing)
    eta = c.state.identity.held_outage["eta"]
    other = "23:59" if eta != "23:59" else "22:58"
    c.say("O kada sutvarkys?")  # the engine answers the first one
    reply = c.say("O kada sutvarkys?", llm=f"Meistrai dirba. Šiandien iki {other} atsistatys.")
    assert reply.strip() == "Meistrai dirba."


@pytest.mark.parametrize(
    ("why", "safe"),
    [
        (["unbacked_contact"], True),
        (["unbacked_time"], True),
        (["unbacked_diagnosis"], False),
        (["unbacked_promise"], False),
    ],
    ids=str,
)
def test_the_safe_sentence_stands_only_for_a_withheld_call_or_time(why, safe):
    """A withheld finding or registration is not answered with the callback sentence: the reply
    takes the empty-reply path as before."""
    from types import SimpleNamespace

    from agent.contract.locale import phrase
    from agent.speak.node import _instead_of_withheld

    guard = SimpleNamespace(text="", dropped=["x"] * len(why), dropped_why=why)
    expected = phrase("system.no_promise") if safe else None
    assert _instead_of_withheld(guard) == expected


def test_an_open_ticket_for_another_matter_backs_no_call_promise(case_call):
    from agent.execute.ticket import unbacked_contact

    state, _ = case_call
    state.case.fault, state.case.solution = None, None
    state.identity.open_tickets = [{"ticket_id": "T-1", "problem_type": "tv"}]
    assert unbacked_contact(state, "Buhalterija jums paskambins.")


def test_a_device_wait_is_no_time_claim(case_call):
    from agent.execute.ticket import unbacked_time

    state, rt = case_call
    assert not unbacked_time(state, rt, "Palaukite apie 2 minutes, kol routeris įsijungs.")


@pytest.mark.parametrize("backing", ["ticket_running", "noted_on_ticket"])
def test_a_call_promise_with_a_ticket_behind_it_is_spoken(case_call, backing):
    from agent.execute.ticket import unbacked_contact

    state, _ = case_call
    state.case.fault, state.case.solution = None, None
    assert unbacked_contact(state, "Kolega jums paskambins.")
    if backing == "ticket_running":
        state.ticket.stage = "phone"
    else:
        state.closing.appended_ticket_id = "T-1"
    assert not unbacked_contact(state, "Kolega jums paskambins.")


def test_every_question_has_a_handler_for_every_kind():
    from agent.decide import dispatch

    assert dispatch.check() == []
