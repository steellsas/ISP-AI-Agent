"""T39: the step cycle — the agent waits, sees and checks (contract 6.4, K9, 2.1, 2.3.9).

Replays of the T37 demo calls: Giedrius (`20261221-095905…`, dead router, the bridge) and Aldona
(`20261221-100957…`, Wi-Fi off on the phone). Each answer kind through the real graph, with the
turn after it.
"""

import pytest

from tests.diagnosis.test_clarify_ladder import _ticket

FUNCTION = "Žingsnio ciklas: laukia, mato, tikrina"
PART_OF_AREA = ("solution",)

WAIT = "Gerai, palauksiu."


def _facts(c):
    return c.session._state.case.facts


def _case(c):
    return c.session._state.case


def _model_reads(monkeypatch, *, status, facts=None, quotes=None, label="unclear", answer=False):
    data = {
        "type": "answer",
        "facts": dict(facts or {}),
        "quotes": dict(quotes or {}),
        "step": {"label": label, "is_answer": answer, "confidence": 0.9},
        "status": status,
        "understood": "",
        "confusion": "",
        "confidence": 0.9,
        "hedged": [],
    }
    monkeypatch.setattr("agent.perceive.shared.enabled", lambda: True)
    monkeypatch.setattr("agent.perceive.parts.read", lambda *a, **k: data)


def _model_off(monkeypatch):
    monkeypatch.setattr("agent.perceive.shared.enabled", lambda: False)


# --- #139, #151: „dar darau" — the fact is not written, the instruction not said again -----------


def _at_check_power(diagnosing):
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu.", "Nedega nė viena"]:
        c.say(text)
    assert c.rule == "case.check_power"
    return c


def test_giedrius_still_checking_is_waited_for_not_read_as_plugged(diagnosing, monkeypatch):
    """10:01:07 „Mhm, taip, ir laukit. Tai tikrina." — the model read `status: doing` with
    `cable_seated=yes`; the agent declared the router dead while the caller was still looking."""
    c = _at_check_power(diagnosing)
    _model_reads(
        monkeypatch,
        status="doing",
        facts={"cable_seated": "yes"},
        quotes={"cable_seated": "taip"},
    )
    reply = c.say("Mhm, taip, ir laukit. Tai tikrina.")
    assert c.rule == "case.wait_doing" and reply == WAIT
    assert "power_cable" not in _facts(c) and "cable_seated" not in _facts(c)
    assert any(e.get("action") == "step_doing_held" for e in c.of("evidence"))
    _model_off(monkeypatch)
    c.say("Taip, tvirtai įkištas.")
    assert _facts(c).get("power_cable") == "plugged"
    assert c.rule == "case.power_other_socket"


@pytest.mark.parametrize("said", ["Palaukit, tikrinu", "Taip, palaukit", "Dar darau", "Tuoj"])
def test_still_doing_gets_only_the_wait(diagnosing, said):
    c = _at_check_power(diagnosing)
    reply = c.say(said)
    assert c.rule == "case.wait_doing" and reply == WAIT
    assert "power_cable" not in _facts(c)


@pytest.mark.parametrize(
    ("said", "rule", "value"),
    [
        ("Taip, tvirtai įkištas.", "case.power_other_socket", "plugged"),
        ("Palaukit... taip, įkišta", "case.power_other_socket", "plugged"),
        ("Taip", "case.power_other_socket", "plugged"),
        ("Tikrai įkištas", "case.power_other_socket", "plugged"),
    ],
)
def test_an_answer_is_not_held(diagnosing, said, rule, value):
    c = _at_check_power(diagnosing)
    reply = c.say(said)
    assert c.rule == rule and reply != WAIT
    assert _facts(c).get("power_cable") == value


def test_a_question_while_doing_is_answered_and_the_step_stands(diagnosing):
    c = _at_check_power(diagnosing)
    c.say("Palaukit, o kuris laidas?")
    assert c.rule == "dialog.question_passthrough"
    assert "power_cable" not in _facts(c)
    c.say("Įkištas.")
    assert _facts(c).get("power_cable") == "plugged"


@pytest.mark.parametrize(
    "said", ["Palaukite, nesupratau.", "Palaukit, pakartokit", "Tuoj, o kurią rozetę"]
)
def test_the_mark_with_a_request_gets_an_answer_not_the_wait(diagnosing, said):
    """Review: confusion, a repeat request or a question without „?" after „palaukit / tuoj"
    asks us something — the reply is not „Gerai, palauksiu.", and nothing is written."""
    c = _at_check_power(diagnosing)
    reply = c.say(said)
    assert c.rule != "case.wait_doing" and reply != WAIT
    assert "power_cable" not in _facts(c) and _case(c).doing_turns == 0
    c.say("Įkištas.")
    assert _facts(c).get("power_cable") == "plugged"


@pytest.mark.parametrize("said", ["Palaukit, nebenoriu", "Palaukit, viso gero"])
def test_a_refusal_or_goodbye_after_the_mark_is_not_a_wait(diagnosing, said):
    c = _at_check_power(diagnosing)
    c.say(said)
    assert c.rule == "dialog.confirm_end"
    assert _case(c).doing_turns == 0


def test_a_name_with_the_wait_keeps_the_name_and_writes_no_fact(diagnosing):
    c = _at_check_power(diagnosing)
    c.say("Ne, palaukit, mano vardas Jonas")
    assert "power_cable" not in _facts(c)


def test_the_wait_is_capped_then_the_step_gets_its_help(diagnosing):
    from agent.contract import limits

    c = _at_check_power(diagnosing)
    assert c.say("Palaukit, tikrinu") == WAIT
    for _ in range(limits.get("step_doing_max") - 1):
        assert c.say("Palaukit, tikrinu") == "Gerai, neskubėkite."
    c.say("Palaukit, tikrinu")
    assert c.rule != "case.wait_doing"
    assert any(e.get("move") == "doing_cap" for e in c.of("case"))
    c.say("Įkištas.")
    assert _facts(c).get("power_cable") == "plugged" and _case(c).doing_turns == 0


def test_any_other_turn_ends_the_wait_run(diagnosing):
    c = _at_check_power(diagnosing)
    c.say("Palaukit, tikrinu")
    assert _case(c).doing_turns == 1
    c.say("Palaukit, o kuris laidas?")
    assert _case(c).doing_turns == 0
    assert c.say("Palaukit, tikrinu") == WAIT and _case(c).doing_turns == 1


def test_silence_after_the_wait_is_silence_not_a_wait(diagnosing):
    c = _at_check_power(diagnosing)
    c.say("Palaukit, tikrinu")
    c.say("")
    assert c.rule != "case.wait_doing" and _case(c).doing_turns == 0


def test_hanging_up_while_doing_leaves_the_fault_unfinished(diagnosing):
    c = _at_check_power(diagnosing)
    c.say("Palaukit, tikrinu")
    c.session.end_session("hangup")
    record = c.record()
    assert record is not None and record.get("outcome") != "resolved"


def test_the_doing_tail():
    from agent.perceive.detectors import doing_tail

    assert doing_tail("Taip, palaukit, tikrinu") == ""
    assert doing_tail("Palaukit... taip, įkišta") == "taip, įkišta"
    assert doing_tail("Mhm, taip, ir laukit. Tai tikrina.") == "Tai tikrina"
    assert doing_tail("Taip, įkištas") is None
    assert doing_tail("Patikrinau, įkištas") is None  # done, not doing
    assert doing_tail("Tikrai įkištas") is None
    assert doing_tail("Nedarau to") is None  # negated


# --- #150, #152: the line shows the computer; the bind goes on to the check in the same turn ---

BOUND = (
    "Matau linijoje jūsų kompiuterį — pririšau jį prie jūsų linijos. Srautas jau eina. "
    "Ar kompiuteryje internetas jau veikia?"
)


def _at_connect_direct(diagnosing, monkeypatch, *, simulate="off"):
    monkeypatch.setenv("SIMULATE_BRIDGE", simulate)
    c = _at_check_power(diagnosing)
    c.say("Taip, tvirtai įkištas.")
    c.say("Ne, ir kitoje rozetėje nedega.")
    c.say("Turiu kompiuterį.")
    assert c.rule == "case.bridge_consent"
    c.say("Taip, sutinku.")
    assert c.rule == "case.connect_direct"
    return c


@pytest.mark.parametrize("status", ["refuses", "not_now", "pushback"])
def test_the_models_not_doing_reading_is_kept_with_the_mark(diagnosing, monkeypatch, status):
    """Review: „Palaukit, aš bijau kaišioti tuos laidus" read as a refusal (or „not now", or a
    doubt) by the model is not turned into „still doing it"."""
    c = _at_connect_direct(diagnosing, monkeypatch)
    _model_reads(monkeypatch, status=status)
    reply = c.say("Palaukit, aš bijau kaišioti tuos laidus")
    assert c.session._state.turn.reply_status == status
    assert c.rule != "case.wait_doing" and reply != WAIT


def _plug_the_computer(c):
    """The caller plugs the wall cable into the computer; the line is read between turns."""
    from agent.tools import simulate_bridge_connect

    simulate_bridge_connect(c.session._state.identity.customer_id)
    c.session.refresh_telemetry_next()


def test_giedrius_the_line_sees_the_computer_and_the_agent_binds_and_checks(
    diagnosing, monkeypatch
):
    """10:02:17 „Kišau" while the line already saw the computer: the instruction was said twice
    more and the bind came 25 s later, then „sekundėlę" and 15 s of silence."""
    c = _at_connect_direct(diagnosing, monkeypatch)
    _plug_the_computer(c)
    reply = c.say("Kabelis, kuris išeina į sieną. Gerai. Kišau.")
    assert reply == BOUND
    assert c.tools[-2:] == ["update_mac", "reset_port"]
    assert any(e.get("move") == "line_shows_done" for e in c.of("case"))
    c.say("Taip, veikia.")
    assert c.rule == "case.summary"


def test_a_hop_budget_spent_at_a_silent_action_still_speaks(diagnosing, monkeypatch):
    """Review: with fewer hops than the chain needs, the turn ended at the silent port reset
    and said nothing; the bind's words are said instead."""
    from agent.contract import limits

    c = _at_connect_direct(diagnosing, monkeypatch)
    real = limits.get
    monkeypatch.setattr(
        limits, "get", lambda name, *a, **k: 1 if name == "plan_redecide_max" else real(name)
    )
    _plug_the_computer(c)
    reply = c.say("Kišau.")
    assert c.session._state.turn.plan["rule"] == "case.port_reset"  # the budget ended here
    assert reply and reply.strip()
    assert any(e.get("action") == "cap_says_earlier_words" for e in c.of("decision"))


def test_the_bind_is_told_when_the_line_shows_no_traffic_yet(diagnosing, monkeypatch):
    """Review: with no traffic yet at the check, the bind was never mentioned — the check was
    worded by the model and the bind's „sekundėlę" was no longer the turn's words."""
    from agent.decide.rules import case_rule

    c = _at_connect_direct(diagnosing, monkeypatch)
    # The check's own written words need traffic on the line; here it has none to say.
    monkeypatch.setattr(case_rule, "_after_action_words", lambda state: None)
    _plug_the_computer(c)
    reply = c.say("Kišau.")
    assert c.tools[-2:] == ["update_mac", "reset_port"]
    assert reply.startswith("Matau linijoje jūsų kompiuterį — pririšau jį prie jūsų linijos.")
    assert "Srautas jau eina" not in reply
    assert any(e.get("move") == "action_told_first" for e in c.of("case"))


def test_the_line_unchanged_keeps_the_instruction(diagnosing, monkeypatch):
    c = _at_connect_direct(diagnosing, monkeypatch)
    c.say("Kišau.")
    assert "update_mac" not in c.tools
    assert not any(e.get("move") == "line_shows_done" for e in c.of("case"))


def test_what_the_line_showed_before_the_instruction_proves_nothing(diagnosing, monkeypatch):
    monkeypatch.setenv("SIMULATE_BRIDGE", "off")
    c = _at_check_power(diagnosing)
    c.say("Taip, tvirtai įkištas.")
    c.say("Ne, ir kitoje rozetėje nedega.")
    _plug_the_computer(c)  # on the line before the instruction went out
    c.say("Turiu kompiuterį.")
    c.say("Taip, sutinku.")
    assert c.rule == "case.connect_direct"
    c.say("Hmm.")
    assert not any(e.get("move") == "line_shows_done" for e in c.of("case"))


def test_the_callers_done_binds_and_checks_in_one_turn(diagnosing, monkeypatch):
    c = _at_connect_direct(diagnosing, monkeypatch, simulate="on")
    reply = c.say("Taip, įkišau.")
    assert reply == BOUND and c.rule == "case.verify"


@pytest.mark.parametrize("broken", ["raises", "says_no"])
def test_a_failed_bind_does_not_say_bound(diagnosing, monkeypatch, broken):
    import json

    import agent.tools as tools

    c = _at_connect_direct(diagnosing, monkeypatch)
    _plug_the_computer(c)
    real = tools.execute_tool

    def failing(name, args, *a, **k):
        if name != "update_mac":
            return real(name, args, *a, **k)
        if broken == "raises":
            raise RuntimeError("CRM down")
        return json.dumps({"success": False, "error": "no_observed_mac"})

    monkeypatch.setattr(tools, "execute_tool", failing)
    reply = c.say("Kišau.")
    assert "update_mac" in c.tools
    assert reply != BOUND and "pririšau" not in (reply or "").lower()
    assert not any(e.get("move") == "check_after_action" for e in c.of("case"))


# --- the line snapshot (`case.line_at`) is an open state: every way out clears it -------------


def test_the_snapshot_is_taken_when_the_instruction_goes_out(diagnosing, monkeypatch):
    c = _at_connect_direct(diagnosing, monkeypatch)
    at = _case(c).line_at
    assert at and at["facts"] == {"device_seen": "no"}


def test_the_snapshot_is_cleared_when_the_line_settles_the_step(diagnosing, monkeypatch):
    c = _at_connect_direct(diagnosing, monkeypatch)
    _plug_the_computer(c)
    c.say("Kišau.")
    assert _case(c).line_at is None


def test_the_snapshot_is_cleared_when_the_words_settle_the_step(diagnosing, monkeypatch):
    c = _at_connect_direct(diagnosing, monkeypatch, simulate="on")
    c.say("Taip, įkišau.")
    assert _case(c).line_at is None


def test_the_snapshot_is_cleared_when_the_card_is_dropped(diagnosing, monkeypatch):
    from agent.decide.rules import case_rule

    c = _at_connect_direct(diagnosing, monkeypatch)
    case_rule._drop_card(c.session._state, c.session._runtime, "ruled_out")
    assert _case(c).line_at is None and _case(c).doing_turns == 0


def test_the_snapshot_is_cleared_when_the_caller_ends(diagnosing, monkeypatch):
    c = _at_connect_direct(diagnosing, monkeypatch)
    c.say("Ne, nebenoriu, viso gero.")
    assert c.rule == "dialog.confirm_end"
    c.say("Taip, viso gero.")
    assert not any(e.get("move") == "line_shows_done" for e in c.of("case"))


# --- #154: a fix that was said is checked, even when it changed what the check's run_when reads ---

PHONE_WIFI = ["Gerai", "Kompiuteryje veikia, telefone ne", "Samsung", "Matau"]
WIRED_PC = [
    "Gerai",
    "Neturiu kito, tik vienas kompiuteris",
    "Kompiuteryje",
    "Laidu",
    "Windows",
]


def _walk(c, turns):
    for text in turns:
        c.say(text)
    return c


def test_aldona_wifi_switched_on_is_checked_not_passed_over(diagnosing, monkeypatch):
    """10:11 „nusidažė" after the switch-on instruction: `wifi_on=yes`, the switch-on was booked
    as no longer applying and its check skipped — the agent went on to „forget the network"."""
    c = _walk(diagnosing("healthy_to_router"), [*PHONE_WIFI, "Išjungtas"])
    assert c.rule == "case.wifi_enable"
    _model_reads(
        monkeypatch, status="answered", facts={"wifi_on": "yes"}, quotes={"wifi_on": "nusidažė"}
    )
    c.say("Va, nusidažė.")
    assert c.rule == "case.verify"
    assert any(e.get("move") == "fix_took" for e in c.of("case"))
    assert "wifi_enable" in _case(c).worked
    _model_off(monkeypatch)
    c.say("Taip, veikia.")
    assert c.rule == "case.resolved"
    assert _case(c).cause == "pack.healthy_to_router.cause.wifi_off"


def test_aldona_not_working_after_the_switch_on_goes_on_with_the_ladder(diagnosing, monkeypatch):
    c = _walk(diagnosing("healthy_to_router"), [*PHONE_WIFI, "Išjungtas"])
    _model_reads(
        monkeypatch, status="answered", facts={"wifi_on": "yes"}, quotes={"wifi_on": "nusidažė"}
    )
    c.say("Va, nusidažė.")
    _model_off(monkeypatch)
    c.say("Ne, vis tiek neveikia.")
    assert c.rule == "case.wifi_list"


def test_wifi_on_from_the_start_needs_no_switch_on_and_no_check(diagnosing):
    c = _walk(diagnosing("healthy_to_router"), [*PHONE_WIFI, "Įjungtas"])
    assert c.rule == "case.wifi_list"
    assert "wifi_enable" not in _case(c).worked and "verify" not in _case(c).worked
    assert _case(c).fix_said is None


def test_the_fix_said_mark_is_only_for_the_check_right_after_it(diagnosing, monkeypatch):
    from agent.decide.rules import case_rule

    c = _walk(diagnosing("healthy_to_router"), [*PHONE_WIFI, "Išjungtas"])
    _model_reads(
        monkeypatch, status="answered", facts={"wifi_on": "yes"}, quotes={"wifi_on": "nusidažė"}
    )
    c.say("Va, nusidažė.")
    _model_off(monkeypatch)
    c.say("Ne, vis tiek neveikia.")
    state = c.session._state
    # On the next rung the earlier fix is behind us: a later check reads its own run_when.
    assert not case_rule._fix_just_said(state, case_rule._current(state))


def test_the_fix_said_mark_is_cleared_when_the_card_is_dropped(diagnosing, monkeypatch):
    from agent.decide.rules import case_rule

    c = _walk(diagnosing("healthy_to_router"), [*PHONE_WIFI, "Išjungtas"])
    _model_reads(
        monkeypatch, status="answered", facts={"wifi_on": "yes"}, quotes={"wifi_on": "nusidažė"}
    )
    c.say("Va, nusidažė.")
    case_rule._drop_card(c.session._state, c.session._runtime, "ruled_out")
    assert _case(c).fix_said is None


def test_a_reseated_cable_is_checked(diagnosing, monkeypatch):
    c = _walk(diagnosing("healthy_to_router"), WIRED_PC)
    assert c.rule == "case.cable_seated"
    c.say("Ne, iškritęs")
    assert c.rule == "case.cable_reseat"
    _model_reads(
        monkeypatch,
        status="answered",
        facts={"cable_seated": "yes"},
        quotes={"cable_seated": "tvirtai įkištas"},
    )
    c.say("Dabar tvirtai įkištas.")
    assert c.rule == "case.verify"


def test_a_said_fix_answered_with_done_still_checks(diagnosing):
    c = _walk(diagnosing("healthy_to_router"), [*PHONE_WIFI, "Išjungtas"])
    c.say("Gerai, įjungiau")
    assert c.rule == "case.verify"


# --- #144: having a computer is not consent; „galo?" is not „galiu" --------------------------

CONSENT = "Ar sutinkate laikinai prijungti jį tiesiai prie linijos?"


def _question(c):
    """The step's question as the engine planned it (the narrator words it in tests)."""
    return ((c.session._state.turn.plan or {}).get("say") or {}).get("text") or ""


def _at_the_offer(diagnosing):
    c = _at_check_power(diagnosing)
    c.say("Taip, tvirtai įkištas.")
    c.say("Ne, ir kitoje rozetėje nedega.")
    assert c.rule == "case.offer_bridge"
    return c


def test_giedrius_having_a_computer_is_a_fact_and_the_consent_is_asked(diagnosing):
    """10:01:45 „Turiu kompiuterį" was taken as consent: the plug instruction came unasked."""
    c = _at_the_offer(diagnosing)
    c.say("Turiu kompiuterį.")
    assert _facts(c).get("has_computer") == "yes" and "bridge_agreed" not in _facts(c)
    assert c.rule == "case.bridge_consent" and _question(c) == CONSENT


@pytest.mark.parametrize(
    ("said", "then", "agreed"),
    [
        ("Taip, sutinku.", "case.connect_direct", "yes"),
        ("Gerai, jungiam.", "case.connect_direct", "yes"),
        ("Ne, nenoriu.", "case.summary", "no"),
        ("Registruokit meistrą.", "case.summary", "no"),
    ],
)
def test_the_consent_answer_and_the_turn_after_it(diagnosing, said, then, agreed):
    c = _at_the_offer(diagnosing)
    c.say("Turiu kompiuterį.")
    c.say(said)
    assert c.rule == then and _facts(c).get("bridge_agreed") == agreed


def test_a_question_to_the_consent_is_no_consent(diagnosing):
    c = _at_the_offer(diagnosing)
    c.say("Turiu kompiuterį.")
    c.say("Kodėl taip?")
    assert "bridge_agreed" not in _facts(c)
    c.say("Gerai, sutinku.")
    assert c.rule == "case.connect_direct"


@pytest.mark.parametrize(
    ("said", "has", "agreed", "then"),
    [
        ("Neturiu.", "no", "no", "case.summary"),
        ("Tik telefoną turiu", "no", "no", "case.summary"),
        ("Turiu, bet nenoriu", "yes", "no", "case.summary"),
        ("Taip", "yes", None, "case.bridge_consent"),
        ("Turiu nešiojamą", "yes", None, "case.bridge_consent"),
    ],
)
def test_the_possession_answers(diagnosing, said, has, agreed, then):
    c = _at_the_offer(diagnosing)
    c.say(said)
    assert _facts(c).get("has_computer") == has and _facts(c).get("bridge_agreed") == agreed
    assert c.rule == then


def test_a_computer_known_before_gets_the_consent_with_the_conclusion(diagnosing):
    c = _at_check_power(diagnosing)
    c.say("Taip, tvirtai įkištas, o kompiuterį turiu.")
    c.say("Ne, ir kitoje rozetėje nedega.")
    assert _facts(c).get("has_computer") == "yes"
    assert c.rule == "case.bridge_consent"
    asked = _question(c)
    assert asked.startswith("Routeris greičiausiai sugedęs") and asked.endswith("Ar norite?")


# --- the offer is asked, and having a computer is no yes to it (Lukas, 2026-12-30) -------------

OFFER_TAIL = "Ar norite?"
# What the model said in the call: the reaction pushed the question past `reply_stop_chars`.
LONG_REACTION = (
    "Supratau, kitoje rozetėje taip pat nešviečia. Panašu, kad routeris sugedo ir jį reikės "
    "pakeisti, todėl gedimą būtinai perduosime meistrui. Kol jis atvyks, galiu laikinai paleisti "
    "internetą tiesiai į jūsų kompiuterį. Ar norite?"
)


def _offered_with(diagnosing, llm):
    c = _at_check_power(diagnosing)
    c.say("Taip, tvirtai įkištas, o kompiuterį turiu.")
    reply = c.say("Ne, ir kitoje rozetėje nedega.", llm=llm)
    assert c.rule == "case.bridge_consent"
    return c, reply


def test_a_question_cut_off_by_the_length_limit_is_still_asked(diagnosing):
    c, reply = _offered_with(diagnosing, LONG_REACTION)
    assert reply.endswith("kompiuterį. " + OFFER_TAIL) and reply.count("?") == 1
    assert c.session._state.messages[-1]["content"] == reply
    assert any(e.get("reason") == "question_left_out" for e in c.of("reply_guard"))


def test_a_question_the_speaker_left_out_is_asked(diagnosing):
    _c, reply = _offered_with(diagnosing, "Supratau, ir ten nedega.")
    assert reply == "Supratau, ir ten nedega. " + OFFER_TAIL


@pytest.mark.parametrize(
    "said", ["Galiu laikinai paleisti internetą per kompiuterį. Ar norėtumėte?", "Ar tinka?"]
)
def test_the_speakers_own_question_is_enough(diagnosing, said):
    _c, reply = _offered_with(diagnosing, said)
    assert reply == said


def test_nothing_is_asked_while_they_do_the_step(diagnosing):
    """„Palaukit": the step waits, and its question is not said over them."""
    c = _at_check_power(diagnosing)
    reply = c.say("Palaukit, tuoj pažiūrėsiu.", llm="Gerai, palauksiu.")
    assert "?" not in reply


@pytest.mark.parametrize(
    "said", ["Turiu.", "Turiu, nešiojamą.", "Neturiu kito routerio, tik kompiuterį."]
)
@pytest.mark.parametrize(
    ("then", "rule", "agreed"),
    [
        ("Taip, jungiam.", "case.connect_direct", "yes"),
        ("Ne, laukiu meistro.", "case.summary", "no"),
    ],
)
def test_having_a_computer_is_asked_back_and_then_answered(diagnosing, said, then, rule, agreed):
    c, _reply = _offered_with(diagnosing, LONG_REACTION)
    reply = c.say(said)
    assert "bridge_agreed" not in _facts(c)
    assert reply == "Prijungiame kompiuterį laikinai ar laukiate meistro?"
    c.say(then)
    assert _facts(c).get("bridge_agreed") == agreed and c.rule == rule


@pytest.mark.parametrize("before", [[], ["Turiu."]])
@pytest.mark.parametrize(
    "said", ["Gerai, lauksiu meistro.", "Galim palaukti meistro.", "Tinka, palauksiu meistro."]
)
def test_waiting_for_the_technician_plugs_nothing_in(diagnosing, before, said):
    c, _reply = _offered_with(diagnosing, LONG_REACTION)
    for text in [*before, said]:
        c.say(text)
    assert _facts(c).get("bridge_agreed") == "no" and c.rule == "case.summary"


BRIDGE_WORKS = "prijungtas tiesiai prie linijos, veikia"


def _plugged_in_unasked(diagnosing):
    """They plug the computer in while its question is still out; the line sees it."""
    c, _reply = _offered_with(diagnosing, LONG_REACTION)
    c.say("Įkišau į kompiuterį")
    assert c.rule == "case.verify" and _facts(c).get("bridge_agreed") == "yes"
    return c


def test_a_computer_plugged_in_unasked_is_not_offered_again(diagnosing):
    c = _plugged_in_unasked(diagnosing)
    c.say("Gerai, ačiū, veikia. Alio, kada dėl routerio paskambinsit?")
    assert c.rule == "case.summary"
    assert "laikinai veikia" in c.session._state.case.summary["dabar"]
    c.say("Sutariam, viskas ačiū.")
    for text in ["Taip, tinka šis numeris", "Bet kada"]:
        c.say(text)
    assert BRIDGE_WORKS in _ticket(c)


@pytest.mark.parametrize(
    "answers",
    [
        ["Ryšys yra, bet interneto nėra", "Visai neatsidaro", "Kito neturiu", "Laidu"],
        ["Nu tai va žinokit"],
    ],
    ids=["denied", "unclear"],
)
def test_a_bridge_the_caller_did_not_confirm_is_not_said_to_work(diagnosing, answers):
    c = _plugged_in_unasked(diagnosing)
    for text in [*answers, "Užregistruokit meistrą"]:
        c.say(text)
    told = c.session._state.case.summary
    assert told["dabar"] == "" and "nematome" not in told["isvada"]
    for text in ["Ne, tiesiog registruokit", "Taip, tinka šis numeris", "Bet kada"]:
        c.say(text)
    assert not c.session._state.resolution.bridge_bound
    assert c.state.ticket.ticket_id and BRIDGE_WORKS not in _ticket(c)


@pytest.mark.parametrize("said", ["Viso gero.", "Registruokit meistrą.", "O kam to reikia?"])
def test_the_other_answers_to_the_offer_agree_to_nothing(diagnosing, said):
    c, _reply = _offered_with(diagnosing, LONG_REACTION)
    c.say(said)
    assert _facts(c).get("bridge_agreed") != "yes" and c.rule != "case.connect_direct"


@pytest.mark.parametrize(
    ("said", "label"),
    [
        ("galo?", None),
        ("Galo?", None),
        ("galo", "yes"),
        ("Galiu?", "yes"),
        ("Galiu", "yes"),
    ],
)
def test_galo_asked_back_is_not_galiu(said, label):
    from agent.perceive.detectors import detect_reach

    assert detect_reach(said) == label


def test_galo_asked_back_at_the_reach_step_is_asked_again(diagnosing):
    c = diagnosing("no_mac_observed")
    c.say("Gerai")
    assert c.rule == "case.reach"
    c.say("galo?")
    assert "reachable" not in _facts(c)
    c.say("Taip, galiu.")
    assert _facts(c).get("reachable") == "yes"


@pytest.mark.parametrize(
    ("said", "label"),
    [
        ("Turiu kompiuterį.", "yes"),
        ("Taip, turiu, galim jungti", "yes"),
        ("Turiu, bet nenoriu", "refused"),
        ("Neturiu", "no"),
        ("Kodėl taip?", None),
        ("Registruokit meistrą.", "refused"),
        ("Mhm", None),
        ("Turiu kompiuterį, o kur jį jungti?", "yes"),
    ],
)
def test_the_possession_reader(said, label):
    from agent.perceive.detectors import detect_bridge_have

    assert detect_bridge_have(said) == label


@pytest.mark.parametrize(
    ("said", "label"),
    [
        ("Turiu, bet nenoriu", "no"),
        ("Kodėl taip?", None),
        ("Taip, o kada?", "yes"),
        ("Turiu, nešiojamą.", None),
        ("Turiu, bet dabar negaliu", None),
        ("Neturiu", "no"),
        ("Noriu", "yes"),
        ("Norėčiau, jei galima.", "yes"),
        ("Noriu paklausti", None),
        ("Noriu, kad atvažiuotų meistras", "no"),
        ("Nenorėčiau", "no"),
        ("Turiu, galim jungti", "yes"),
        ("Negalim", None),
        ("Galim ir nejungti", None),
        ("Ar galim vėliau?", None),
        ("Galim", "yes"),
        ("Galim pabandyti", "yes"),
        ("Galim palaukti meistro", "no"),
        ("Gerai, lauksiu meistro", "no"),
        ("Tinka, palauksiu meistro", "no"),
        ("Taip, geriau meistras", "no"),
        ("Norime, kad atvažiuotų", "no"),
        ("Noriu to meistro", "no"),
        ("Gerai, prijungsiu ir lauksiu meistro", "yes"),
        ("Gerai, kol lauksiu meistro", "yes"),
        ("Taip, kol atvyks meistras", "yes"),
        ("Negaliu laukti meistro", None),
        ("Palaukit, meistras skambina", None),
        ("Palaukit", None),
        ("Gerai, palauksiu", None),
    ],
)
def test_the_consent_reader_rejects(said, label):
    from agent.perceive.detectors import detect_bridge_consent

    assert detect_bridge_consent(said) == label


# --- #155: the other socket is its own step; a question is the last thing in a phrase ---------

SOCKET = "Pabandykite įkišti routerio maitinimo laidą į kitą rozetę. Ar tada užsidega bent viena lemputė?"


def test_giedrius_the_other_socket_is_its_own_step(diagnosing):
    """10:00:58 „…ir į rozetę? Jei taip — pabandykite kitą rozetę." — the guard cut everything
    after „?", and the other socket was never heard."""
    c = _at_check_power(diagnosing)
    assert _question(c).endswith("į rozetę?")
    c.say("Taip, tvirtai įkištas.")
    assert c.rule == "case.power_other_socket" and _question(c) == SOCKET


@pytest.mark.parametrize(
    ("said", "lit", "then"),
    [
        ("Ne, ir kitoje nedega.", "no", "case.offer_bridge"),
        ("Nedega", "no", "case.offer_bridge"),
        ("Užsidegė!", "yes", "case.verify"),
        ("Taip, dega žalia", "yes", "case.verify"),
    ],
)
def test_the_other_socket_answers(diagnosing, said, lit, then):
    c = _at_check_power(diagnosing)
    c.say("Taip, tvirtai įkištas.")
    c.say(said)
    assert _facts(c).get("other_socket_lit") == lit and c.rule == then


@pytest.mark.parametrize("said", ["Taip, tuoj pažiūrėsiu ar dega", "Gerai, tikrinu, ar dega"])
def test_what_the_caller_will_look_at_is_no_result(diagnosing, said):
    """Review: „ar dega" after „pažiūrėsiu" is what they will look at — not „lit"."""
    c = _at_check_power(diagnosing)
    c.say("Taip, tvirtai įkištas.")
    assert c.rule == "case.power_other_socket"
    assert c.say(said) == WAIT
    assert "other_socket_lit" not in _facts(c)
    c.say("Ne, ir kitoje nedega.")
    assert _facts(c).get("other_socket_lit") == "no"


def test_the_other_socket_already_tried_is_not_asked(diagnosing):
    c = _at_check_power(diagnosing)
    c.say("Įkištas tvirtai, ir kitą rozetę jau bandžiau.")
    assert _facts(c).get("outlet_works") == "tried"
    assert c.rule == "case.offer_bridge"


def test_an_unplugged_lead_that_fixes_it_needs_no_other_socket(diagnosing):
    c = _at_check_power(diagnosing)
    c.say("Ne, buvo ištrauktas.")
    assert c.rule == "case.plug_power"
    assert "power_other_socket" not in _case(c).worked


def _phrases():
    from pathlib import Path

    import agent
    import yaml

    path = Path(agent.__file__).parent / "locales" / "lt" / "phrases.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _walk_phrases(node, key=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _walk_phrases(v, f"{key}.{k}" if key else str(k))
    elif isinstance(node, str):
        yield key, node


# Words that may go through the narrator: the step words of modules, cards, equipment and the
# solver. The identification ladder is scripted: its words go out as written, past the guard.
NARRATED = ("modules.", "pack.", "equipment.", "solver.")


def test_a_step_phrase_ends_with_its_question():
    """The speak guard keeps a narrated reply up to its first „?" (`speak/guard.one_question`):
    a step's words after it are lost (#155: „…ir į rozetę? Jei taip — pabandykite kitą
    rozetę.")."""
    after = [
        key
        for key, text in _walk_phrases(_phrases())
        if key.startswith(NARRATED) and "?" in text and text.split("?", 1)[1].strip()
    ]
    assert after == []


# --- a fix took only on the fact it changes (review of #154) --------------------------------


def _call(module, run_when=(), skip_when=()):
    from types import SimpleNamespace

    return SimpleNamespace(module=module, run_when=list(run_when), skip_when=list(skip_when))


@pytest.mark.parametrize(
    ("module", "run_when", "facts", "took"),
    [
        ("wifi_enable", ["wifi_on=no"], {"wifi_on": "yes"}, True),
        ("cable_reseat", ["cable_seated=no"], {"cable_seated": "yes"}, True),
        # „Tik telefone neveikia" while the reboot is out: the scope changed, not the reboot.
        ("reboot", ["fail_scope!=one"], {"fail_scope": "one"}, False),
        # The join changes the network, not whether one device fails.
        ("wifi_join_same", ["fail_scope=one", "same_network=no"], {"fail_scope": "all"}, False),
        ("wifi_join_same", ["fail_scope=one", "same_network=no"], {"fail_scope": "one"}, True),
    ],
)
def test_a_fix_took_only_on_what_it_changes(module, run_when, facts, took):
    from agent.decide.rules.case_rule import _fix_took

    assert _fix_took(_call(module, run_when), facts) is took


def test_the_check_after_a_fix_still_reads_its_other_conditions():
    from agent.decide.rules.case_rule import _skip_now

    check = _call("verify", ["fail_scope=one", "same_network=no"])
    fixed = frozenset({"same_network"})
    assert _skip_now(check, {"fail_scope": "one", "same_network": "yes"}, fixed=fixed) is False
    assert _skip_now(check, {"fail_scope": "all", "same_network": "yes"}, fixed=fixed) is True
    reboot_check = _call("verify", ["fail_scope!=one"])
    assert _skip_now(reboot_check, {"fail_scope": "one"}, fixed=frozenset()) is True
