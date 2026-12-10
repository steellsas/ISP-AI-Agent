"""Free turns through the understanding layer (T23, D-29): the turns that answer no engine
question of their own or cut across any of them — a goodbye or a refusal mid-process, „not now",
a question, another address, the caller's introduction, the end-confirm and its registration
offer, and the turns after the case is closed.

Every kind is tested with the turn after it, and the mixed turns (an answer with other content in
one breath). Where the layer keeps the legacy behaviour, both paths are run.
"""

import pytest
from agent.understanding.contracts import AnswerKind, Expectation

FUNCTION = "Laisvi ėjimai (T23)"

CLOSING_Q = "Puiku, internetas vėl veikia. Ar dar kuo galiu padėti?"


@pytest.fixture(params=["legacy", "layer"])
def mode(request, monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", request.param)
    return request.param


@pytest.fixture
def layer(monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", "layer")


def _rules(question_id, text, **context):
    from agent.understanding.rules import readers

    exp = Expectation(
        question_id=question_id,
        expects="open",
        anchor=context.pop("anchor", ""),
        use_llm=False,
        context=context,
    )
    reading, _final = readers()[question_id](exp, text)
    return reading


# --- the rule readers: words, hidden words and mixed turns ----------------------------------------


@pytest.mark.parametrize(
    ("question", "said", "kind", "value", "signals"),
    [
        ("free_turn", "Ačiū, viso gero", "farewell", None, []),
        ("free_turn", "Nebenoriu daugiau nieko daryti", "refusal", "stop", []),
        ("free_turn", "Dabar negaliu, esu darbe", "refusal", "cannot_now", []),
        ("free_turn", "O kiek tai kainuos?", "question", None, []),
        (
            "free_turn",
            "Gerai, ačiū, veikia. Alio, kada dėl routerio paskambinsit?",
            "question",
            None,
            ["works"],
        ),
        ("free_turn", "Veikia, valio, ačiū, viso gero", "farewell", None, ["works"]),
        (
            "free_turn",
            "Ar veikia? Viso gero",
            "farewell",
            None,
            [],
        ),  # a question says nothing worked
        ("free_turn", "Ne, dar pats pabandysiu", "other_answer", None, []),  # „ar" hides in „dar"
        ("free_turn", "Nežinau", "other_answer", None, []),
        ("free_turn", "Registruokite gedimą", "other_answer", None, ["ticket_demand"]),
        ("free_turn", "Neregistruokite, pabandysim", "other_answer", None, []),
        ("end_confirm", "Taip", "yes", None, []),
        ("end_confirm", "Ne, tęskime", "no", None, []),
        ("end_confirm", "Ne, viso gero", "farewell", None, []),
        ("end_confirm", "Nebenoriu kalbėti", "refusal", "stop", []),
        ("end_confirm", "Gedimo nebėra, viskas susitvarkė, ačiū", "other_answer", None, ["works"]),
        ("end_ticket_offer", "Taip, bet ar galite paskambinti?", "yes", None, []),
        ("end_ticket_offer", "Ne. Taip, registruokit.", "yes", None, []),
        ("end_ticket_offer", "Ne, nereikia", "no", None, []),
        ("end_ticket_offer", "Ačiū, viso gero", "farewell", None, []),
        ("end_ticket_offer", "Kada atvažiuos meistras?", "question", None, []),
        ("reopen_confirm", "Taip", "yes", None, []),
        ("reopen_confirm", "Ne", "no", None, []),
        ("reopen_confirm", "Ne, Tilžės gatvė 60", "value", "Ne, Tilžės gatvė 60", ["address"]),
        ("closing_turn", "Ne, ačiū, viso gero", "farewell", None, []),
        ("closing_turn", "Ačiū, bet vis tiek neveikia", "other_answer", None, ["still_down"]),
        (
            "closing_turn",
            "Ačiū, viso gero. Ar galiu dar paskambinti?",
            "question",
            None,
            ["goodbye"],
        ),
        ("closing_turn", "Ne", "no", None, ["still_down"]),  # no „anything else?" asked
        (
            "closing_turn",
            "Dar prašau, registruokit gedimą",
            "yes",
            None,
            ["ticket_demand"],
        ),
    ],
    ids=lambda v: v if isinstance(v, str) else "",
)
def test_the_free_readers(question, said, kind, value, signals):
    r = _rules(question, said)
    assert (r.kind.value, r.value) == (kind, value)
    # The reply layer's signals (T26) are tested with it (`test_t26_replies.py`).
    reply = {"names_self", "question", "bare_negation", "asks_address", "help_request", "spelled"}
    assert [s for s in r.signals if s not in reply] == signals


def test_a_no_to_anything_else_is_not_still_down():
    r = _rules("closing_turn", "Ne", anchor=CLOSING_Q)
    assert r.kind == AnswerKind.NO and not r.has("still_down")
    assert _rules("closing_turn", "Ne, vis tiek neveikia", anchor=CLOSING_Q).has("still_down")


@pytest.mark.parametrize(
    ("said", "kind", "name", "signals"),
    [
        ("Mano vardas Andrius", "value", "Andrius", ["names_self"]),
        # The mixed turn: a „ne", the name and the fault — the name is read.
        ("Ne, mano vardas Jonas, internetas neveikia", "value", "Jonas", ["names_self"]),
        ("Laukiu, laukiu", "other_answer", None, ["not_a_name"]),
        ("Nesvarbu, koks mano vardas", "refusal", None, []),
        ("Ar ilgai dar truks?", "question", None, []),
        ("Nesu namuose", "refusal", None, []),
        ("Viso gero", "farewell", None, []),
        ("Hmm", "unclear", None, []),
    ],
    ids=str,
)
def test_the_caller_name_reader(said, kind, name, signals):
    r = _rules("caller_name", said)
    assert r.kind.value == kind
    assert r.part("name") == name
    assert r.signals == signals


def test_another_address_needs_an_identified_caller():
    said = "Ne, aš skambinu dėl kito adreso"
    assert _rules("free_turn", said, identified=True).has("other_address")
    assert not _rules("free_turn", said).has("other_address")
    r = _rules("caller_name", said, identified=True)
    assert r.kind == AnswerKind.OTHER_ANSWER and r.has("other_address")


def test_a_reading_kept_for_the_turn_is_read_again_once_the_caller_is_identified(
    make_state, make_runtime, layer
):
    """The redecide loop plans one turn more than once: a free reading taken before the
    identification is not reused after it — the readers see the identified address."""
    from agent.decide.dispatch import read_free

    state, rt = make_state("+37060012353"), make_runtime()
    said = "Ne, aš skambinu dėl kito adreso"
    assert not read_free(state, rt, "free_turn", said).has("other_address")
    state.identity.customer_id = "CUST009"
    assert read_free(state, rt, "free_turn", said).has("other_address")


# --- D2: the perception call's word, no call of its own ---------------------------------------


def _free_exp():
    return Expectation(question_id="free_turn", expects="open", use_llm=False)


def _perception(said, **kw):
    return {"source": "llm", "turn_type": "question", "utterance": said, "confidence": 0.9, **kw}


def test_the_perception_call_may_hear_a_question_the_rules_did_not():
    from agent.understanding.free import from_perception

    said = "Norėčiau daugiau sužinoti apie planus"
    r = from_perception(_free_exp(), _rules("free_turn", said), _perception(said))
    assert r.kind == AnswerKind.QUESTION and r.source == "llm" and "from_perception" in r.notes


@pytest.mark.parametrize(
    "perception",
    [
        None,
        {"source": "fast_path", "turn_type": "question"},  # the rules again, not the model
        {"turn_type": "answer"},  # the model heard no question
        {"confidence": 0.1},  # too unsure: the rules' reading stands
        {"utterance": "kitas sakinys"},  # another utterance
    ],
    ids=["none", "engine", "answer", "low_confidence", "other_utterance"],
)
def test_the_perception_call_changes_nothing_else(perception):
    from agent.understanding.free import from_perception

    said = "Norėčiau daugiau sužinoti apie planus"
    ruled = _rules("free_turn", said)
    p = None if perception is None else {**_perception(said), **perception}
    assert from_perception(_free_exp(), ruled, p) == ruled


def test_a_kind_the_rules_read_is_never_replaced():
    from agent.understanding.free import from_perception

    said = "Ačiū, viso gero"
    ruled = _rules("free_turn", said)
    assert from_perception(_free_exp(), ruled, _perception(said)).kind == AnswerKind.FAREWELL


# --- mid-fix through the real graph (both paths) -------------------------------------------------


def _mid_fix(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    assert c.state.case.in_progress
    return c


def test_a_goodbye_mid_fix_asks_and_a_no_resumes(diagnosing, mode):
    c = _mid_fix(diagnosing)
    c.say("Ačiū, viso gero")
    assert c.rule == "dialog.confirm_end"
    c.say("Ne, tęskime")
    assert not c.state.closing.case_closed
    assert c.rule != "dialog.confirm_end"
    c.say("Gerai")  # the turn after: the call goes on, nothing asks to end it
    assert not c.state.closing.case_closed
    assert c.rule != "dialog.confirm_end"


def test_a_goodbye_confirmed_offers_the_registration_and_a_mixed_yes_registers(diagnosing, mode):
    c = _mid_fix(diagnosing)
    c.say("Viso gero")
    c.say("Taip")
    assert c.rule == "dialog.end_offer_ticket"
    c.say("Taip, bet ar galite paskambinti?")
    assert c.state.ticket.stage == "phone"


def test_an_unclear_answer_to_the_offer_is_asked_once_more(diagnosing, mode):
    c = _mid_fix(diagnosing)
    c.say("Viso gero")
    c.say("Taip")
    c.say("Hmm")
    assert c.rule == "dialog.end_offer_ticket" and not c.state.closing.case_closed
    c.say("Ačiū, viso gero")
    assert c.state.closing.closed_reason == "declined"


def test_refusing_to_go_on_asks_whether_to_end(diagnosing, mode):
    c = _mid_fix(diagnosing)
    c.say("Nebenoriu daugiau nieko daryti")
    assert c.rule == "dialog.confirm_end"


@pytest.mark.parametrize("said", ["Dabar negaliu, esu darbe", "O kiek tai kainuos?"], ids=str)
def test_not_now_or_a_question_is_no_wish_to_end(diagnosing, mode, said):
    c = _mid_fix(diagnosing)
    c.say(said)
    assert c.rule != "dialog.confirm_end"
    assert not c.state.dialog.end_confirm_pending


def test_works_with_a_goodbye_goes_to_the_fix_first(diagnosing, mode):
    c = _mid_fix(diagnosing)
    c.say("Veikia, valio, ačiū, viso gero")
    assert c.rule != "dialog.confirm_end"


def test_a_refusal_to_the_end_confirm_ends_the_call_on_the_layer(diagnosing, mode):
    """„Nebenoriu kalbėti" to „Ar tikrai norite baigti?" ends it (layer: a refusal to go on); the
    legacy path heard no yes and resumed."""
    c = _mid_fix(diagnosing)
    c.say("Viso gero")
    c.say("Nebenoriu kalbėti")
    if mode == "layer":
        assert c.rule == "dialog.end_offer_ticket"
    else:
        assert c.rule != "dialog.end_offer_ticket"


# --- the caller's introduction (both paths) ---------------------------------------------------


@pytest.fixture
def intro(make_state, make_runtime):
    state, rt = make_state("+37060012353"), make_runtime()
    state.identity.customer_id = "CUST009"
    state.identity.result_pending = True
    state.identity.caller_name = None
    return state, rt


@pytest.mark.parametrize(
    ("said", "owns", "name"),
    [
        ("Ne, mano vardas Jonas, internetas neveikia", True, "Jonas"),
        ("Laukiu, laukiu", True, "nenurodyta"),
        ("Nesvarbu, koks mano vardas", True, "nenurodyta"),
        ("Ar ilgai dar truks?", False, None),
        ("Nesu namuose", False, None),
        ("Hmm", True, None),  # asked once more
    ],
    ids=str,
)
def test_the_introduction_and_the_turn_after(intro, mode, said, owns, name):
    from agent.decide.rules.head import caller_intro

    state, rt = intro
    assert bool(caller_intro(state, rt, said)) is owns
    assert state.identity.caller_name == name
    if name is None:
        state.turn.free_readings.clear()
        assert caller_intro(state, rt, "Mano vardas Tomas")
        assert state.identity.caller_name == "Tomas"
        assert state.identity.name_confirm_open  # the heard name is said back


# --- after the case is closed (both paths) --------------------------------------------------


def _after_the_fix(diagnosing):
    c = diagnosing("router_hung")
    for text in ["Gerai", "Taip, galiu prieiti", "Taip, galiu prieiti", "Perkroviau"]:
        c.say(text)
    c.say("Taip, veikia", llm=CLOSING_Q)
    assert c.state.closing.case_closed
    return c


@pytest.mark.parametrize(
    ("said", "ends"),
    [
        ("Ne, ačiū, viso gero", True),
        ("Ne", True),
        ("O kiek kainuoja greitesnis planas?", False),
    ],
    ids=str,
)
def test_the_closing_turn(diagnosing, mode, said, ends):
    c = _after_the_fix(diagnosing)
    c.say(said)
    assert c.session.is_complete is ends
    assert c.state.closing.closed_reason == "resolved"


def test_still_down_at_the_goodbye_reopens_for_the_registration(diagnosing, mode):
    c = _after_the_fix(diagnosing)
    c.say("Ačiū, bet vis tiek neveikia")
    assert c.rule == "closing.still_down_reopen"
    assert c.state.ticket.stage == "phone"


# --- S4b: the fix's result and a question in one breath (layer) ---------------------------------


def test_the_result_with_a_question_keeps_the_case(make_state, make_runtime, monkeypatch, mode):
    """Eval S4b: „Gerai, ačiū, veikia. Alio, kada dėl routerio paskambinsit?" when the perception
    call heard no side topic — the question took the turn and the Case's conclusion was lost. On
    the layer the Case keeps it and the question is answered alongside."""
    from agent.decide.plan import Say, TurnPlan
    from agent.decide.rules import case_rule, reply, stage

    state, rt = make_state("+37060012353"), make_runtime()
    state.identity.customer_id = "CUST009"
    state.diagnosis.verdicts["network"] = {"reason": "no_mac_observed"}
    state.case.fault, state.case.solution = "no_mac_observed", 0
    state.turn.user_input = state.dialog.last_heard = (
        "Gerai, ačiū, veikia. Alio, kada dėl routerio paskambinsit?"
    )
    assert state.case.in_progress and not state.turn.side_topic_active
    case_plan = TurnPlan(owner="procedure", rule="case.verify", say=Say(kind="directive"))
    passthrough = TurnPlan(
        owner="diagnosis", rule="dialog.question_passthrough", say=Say(kind="directive")
    )
    monkeypatch.setattr(stage, "ensure_diagnosed", lambda s, r: None, raising=False)
    monkeypatch.setattr("agent.execute.diagnosis.ensure_diagnosed", lambda s, r: None)
    monkeypatch.setattr(case_rule, "plan", lambda s, r: case_plan)
    monkeypatch.setattr(reply, "scripted_layer", lambda s, r: passthrough)

    planned = stage.plan(state, rt)
    if mode == "layer":
        assert planned is case_plan and state.turn.also_asked
    else:
        assert planned is passthrough  # the legacy path keeps the gap
