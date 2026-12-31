"""T50: what the caller says beside the answer (contract 2.1).

The answer is written down, the aside gets one short reaction, then comes the question whose turn
it is. Each aside is tested alone, in one sentence with an answer, and on the turn after it.
"""

import pytest
from agent.understanding import aside

FUNCTION = "Agentas reaguoja į viską, ką klientas pasakė (T50)"

ROBOT = "Taip, esu dirbtinis intelektas."
REACH = "Ar galite dabar prieiti prie routerio?"
UNPLUG = "Ištraukite routerio maitinimo laidą. Pasakykite, kai ištrauksite."


def _kinds(text):
    rest, asides = aside.split(text)
    return rest, [a.kind for a in asides]


# --- the reader --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "rest"),
    [
        ("Matau. Ką daryt?", "Matau."),
        ("Kalaukit ir matau. Kadaryt.", "Kalaukit ir matau."),
        ("Taip, dabar mygtukas. Ką taliau daryti?", "Taip, dabar mygtukas."),
        ("Nedega, ką man daryti?", "Nedega"),
        ("Ištraukiau. Kas toliau?", "Ištraukiau."),
        ("Atėjau, tai ką man dabar daryti?", "Atėjau"),
        # Alone, or after „nesupratau", it asks for help with the step that is out.
        ("Ką man daryti?", None),
        ("Nesupratau, tai ką man daryti?", None),
        ("Kur jungti? Ką daryt?", None),
        # Another question.
        ("Ką daryt, jei neveiks?", None),
        ("Matau. Ką daryt, jei neveiks?", None),
        ("Matau. Ką darot?", None),
        ("Matau. Ką rodo dabar?", None),
        ("Kas dabar dega?", None),
    ],
    ids=str,
)
def test_what_next_leaves_the_answer(said, rest):
    assert _kinds(said) == ((rest, ["what_next"]) if rest else (said, []))


@pytest.mark.parametrize(
    ("said", "rest"),
    [
        ("Tu robotas?", ""),
        ("O tu robotas?", ""),
        ("Ar čia robotas", ""),
        ("Ar aš su robotu kalbu?", ""),
        ("Jūs dirbtinis intelektas?", ""),
        ("Taip. O tu robotas?", "Taip."),
        ("Nedega, ar čia robotas?", "Nedega"),
        # About a person, a vacuum cleaner, or a denial: nothing is asked about the agent.
        ("Su robotu nekalbėsiu", None),
        ("Čia robotas siurblys?", None),
        ("Robotas siurblys neveikia", None),
        ("Ne robotas", None),
        ("Automatinis paleidimas neveikia?", None),
        ("O gal čia automatas?", None),
        ("Gal automatas išmuštas?", None),
        ("Automatas?", None),
        ("Jūs automatas?", ""),
        ("Ar aš su automatu kalbu?", ""),
    ],
    ids=str,
)
def test_the_robot_question(said, rest):
    assert _kinds(said) == ((rest, ["robot"]) if rest is not None else (said, []))


# --- „Matau. Ką daryt?" (#169) -------------------------------------------------------------------


def test_the_answer_counts_and_the_next_step_answers_what_next(diagnosing):
    c = diagnosing("no_mac_observed")
    c.say("Gerai")
    c.say("Taip, galiu. Ką daryt?")
    assert c.rule == "case.check_lights"
    c.say("Nedega nė viena. Ką daryt?")
    assert c.state.case.facts["lights"] == "off"
    assert c.rule == "case.check_power"
    c.say("Įkištas. Kas toliau?")
    assert c.state.case.facts["power_cable"] == "plugged"
    assert "dialog.question_passthrough" not in c.rules


def test_what_next_alone_keeps_the_step(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    c.say("Taip")
    assert c.rule == "case.unplug"
    c.say("Ką man daryti?")
    assert c.state.case.step == 1 and c.rule in ("case.unplug", "case.how_to")
    c.say("Ištraukiau")
    assert c.rule == "case.reboot"


# --- „Tu robotas?" (#179) ------------------------------------------------------------------------


def test_the_robot_question_alone_gets_an_answer_and_our_question(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    for _ in range(2):
        reply = c.say("Tu robotas?")
        assert reply.startswith(ROBOT) and reply.endswith(REACH) and c.rule == "dialog.react"
    c.say("Taip")
    assert c.rule == "case.unplug"
    assert c.say("Tu robotas?") == f"{ROBOT} {UNPLUG}"
    c.say("Ištraukiau")
    assert c.rule == "case.reboot"


def test_the_robot_question_with_an_answer(diagnosing):
    c = diagnosing("no_mac_observed")
    c.say("Gerai")
    reply = c.say("Taip. O tu robotas?")
    assert reply.startswith(ROBOT) and reply.count(ROBOT) == 1
    assert c.rule == "case.check_lights"
    c.say("Nedega")
    assert c.state.case.facts["lights"] == "off"
    assert ROBOT not in c.replies[-1]


def test_the_robot_question_before_identification(call):
    c = call("+37060012353")
    assert c.say("Tu robotas?") == f"{ROBOT} Kuo galiu padėti?"
    assert c.state.intake.ask_problem_count == 0
    reply = c.say("Neveikia internetas. Tu robotas?")
    assert reply.startswith(ROBOT) and c.rule == "identify.offer"
    assert c.say("Tu robotas?") == f"{ROBOT} Ar skambinate dėl Vilniaus g. 29?"
    c.say("Taip")
    assert c.rule == "identification.caller_name"
    assert c.say("Tu robotas?").startswith(ROBOT)
    c.say("Tomas")
    assert c.state.identity.caller_name == "Tomas"


def test_the_robot_question_in_the_contact_dialogue(diagnosing):
    c = diagnosing("router_hung")
    for said in ("Gerai", "Registruokit meistrą", "Registruokit"):
        c.say(said)
    assert c.rule == "case.summary"
    # The conclusion was said: the registration starts, after the reaction.
    reply = c.say("Tu robotas?")
    assert reply.startswith(ROBOT) and c.state.ticket.stage == "phone"
    assert c.say("Tu robotas?") == f"{ROBOT} Ar tiks numeris, iš kurio skambinate?"
    assert c.state.ticket.stage == "phone" and not c.state.ticket.context.phone_retry
    c.say("Taip")
    assert c.state.ticket.stage == "hours"
    assert c.say("Bet kada. Tu robotas?").startswith(ROBOT)
    assert c.state.ticket.ticket_id and c.state.ticket.contact_hours == "bet kada"
    assert c.say("Tu robotas?").startswith(ROBOT)
    c.say("Ne, viso gero")
    assert c.state.closing.is_complete


def test_the_robot_question_with_wait_and_a_goodbye(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    c.say("Taip")
    reply = c.say("Palaukit, tuoj. Tu robotas?")
    assert reply.startswith(ROBOT) and c.state.case.step == 1
    reply = c.say("Tu robotas? Viso gero")
    assert reply.startswith(ROBOT) and c.state.dialog.end_confirm_pending


def test_the_robot_question_after_the_news_spends_no_wrap_up_turn(diagnosing):
    c = diagnosing("active_outage")
    c.say("Gerai")
    assert c.say("Tu robotas?") == f"{ROBOT} Ar dar kuo galiu padėti?"
    assert c.state.closing.wrap_turns == 0
    c.say("Ne, ačiū")
    assert c.state.closing.is_complete


def test_the_history_keeps_the_whole_sentence(diagnosing):
    c = diagnosing("no_mac_observed")
    c.say("Gerai")
    c.say("Taip. O tu robotas?")
    assert c.state.intake.heard_utterances[-1] == "Taip. O tu robotas?"
    assert {"role": "user", "content": "Taip. O tu robotas?"} in c.state.messages


def test_an_answer_after_the_aside_is_not_a_late_one(diagnosing):
    c = diagnosing("active_outage")
    c.say("Gerai")
    c.say("Sujunkit su žmogumi")
    assert c.state.closing.handover_offer == "asked"
    assert c.say("Tu robotas?").startswith(ROBOT)
    c.say("Taip, registruokit")
    assert c.state.ticket.reason == "zmogaus_prasymas"


def test_the_address_change_with_an_aside_leaves_the_old_address(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    c.say("Ne, skambinu dėl kito adreso. Tu robotas?")
    assert c.replies[-1].startswith(ROBOT)
    last = len(c.state.intake.heard_utterances) - 1
    assert last not in c.state.intake.other_address_at
