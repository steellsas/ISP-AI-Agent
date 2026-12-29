"""The offline guard estimate (T44): what each guard stops and what it must let through."""

from __future__ import annotations

import json

import pytest
from agent.eval.perception import parts as P
from agent.eval.perception import parts_guards as G


def _part(kind, value, quote, about="", answers=None, hedged=False):
    return P.Part(frozenset({kind}), P._resolve(value, answers or {}), about, quote, hedged)


def _case(utterance="", question="Ar internetas jau veikia?", answers=None, needs="", options=None):
    return {
        "id": "x",
        "utterance": utterance,
        "agent": question,
        "context": {
            "anchor": question,
            "needs": needs,
            "problem_open": False,
            "step": {"options": options or {}, "answers": answers or {}},
        },
        "expect": {"parts": [], "optional": [], "never": []},
    }


RESTORED = {"yes": "restored=yes", "no": "restored=no"}
WAIT = _part("waiting", "laukia", "palauk")


def test_waiting_after_a_yes_cancels_it_and_before_it_does_not():
    yes = _part("answer", "restored=yes", "Taip", "internetas", RESTORED)
    case = _case(answers=RESTORED)
    assert G.stopped_by(case, [yes, WAIT], 0) == {"cancel"}
    assert G.stopped_by(case, [WAIT, yes], 1) == set()


def test_a_correction_cancels_the_value_before_it_and_keeps_its_own():
    case = _case(needs="lights: ")
    lit = _part("answer", "lights=on", "dega", "lemputės")
    fixed = _part("correction", "lights=off", "ne, nedega", "lemputės")
    assert G.stopped_by(case, [lit, fixed], 0) == {"cancel"}
    assert G.stopped_by(case, [lit, fixed], 1) == set()


@pytest.mark.parametrize(
    ("question", "value", "quote", "clear"),
    [
        ("Ar registruoti gedimą?", "yes", "Taip, registruokit", True),
        ("Ar registruoti gedimą?", "yes", "Dauko", False),
        ("Ar internetas jau veikia?", "restored=yes", "Jau veikia", True),
        ("Ar internetas jau veikia?", "restored=yes", "Teikia", False),
        ("Ar dar kuo galiu padėti?", "no", "Ne, ačiū", True),
        ("Ar dar kuo galiu padėti?", "no", "visi dar", False),
    ],
)
def test_a_one_way_step_needs_clearly_heard_words(question, value, quote, clear):
    case = _case(question=question, answers=RESTORED)
    assert ("confirm" not in G.stopped_by(case, [_part("answer", value, quote)], 0)) == clear


def test_a_hedged_step_is_asked_again_and_a_plain_fact_is_not_a_step():
    case = _case(question="Ar registruoti gedimą?", needs="lights: ")
    assert "confirm" in G.stopped_by(case, [_part("answer", "yes", "Taip", hedged=True)], 0)
    assert G.stopped_by(case, [_part("answer", "lights=on", "degą")], 0) == set()


def test_a_fact_about_another_thing_is_held():
    case = _case(answers=RESTORED)
    tv = _part("answer", "restored=yes", "Veikia televizorius", "televizorius", RESTORED)
    net = _part("answer", "restored=yes", "Veikia internetas", "internetas", RESTORED)
    assert G.stopped_by(case, [tv], 0) == {"topic", "topic_step"}
    assert G.stopped_by(case, [net], 0) == set()


def test_a_key_the_question_does_not_wait_for_is_held():
    case = _case(question="Ar matote „Wi-Fi“?", needs="lights: ")
    seen = _part("answer", "device_ready=yes", "Mhm, matau", "Wi-Fi")
    assert G.stopped_by(case, [seen], 0) == {"topic"}
    assert G.stopped_by(case, [_part("answer", "lights=on", "dega", "lemputės")], 0) == set()
    assert G.stopped_by(case, [_part("answer", "yes", "Taip")], 0) == set()


def test_done_at_an_open_instruction_is_not_held():
    case = _case(question="Perkraukite routerį.", options={"done": "", "waiting": ""})
    assert G.stopped_by(case, [_part("done", "rebooted=yes", "perkroviau", "routeris")], 0) == set()


def test_the_tally_counts_a_step_once_and_drops_invented_quotes():
    case = _case("Veikia. Jau veikia.", answers=RESTORED)
    case["expect"]["parts"] = [
        {"kinds": ["answer"], "about": "", "value": ["restored=yes"], "words": "Jau veikia"}
    ]
    parts = [
        _part("answer", "restored=yes", "Jau veikia", "", RESTORED),
        _part("answer", "restored=yes", "Teikia", "", RESTORED),
    ]
    values = G.values_of(case, parts)
    assert [v["verdict"] for v in values] == ["right"]
    totals = G.tally(values, G.GUARDS)
    assert (totals["right_steps"], totals["right_steps_stopped"], totals["wrong_steps"]) == (
        1,
        0,
        0,
    )


def test_the_report_reads_a_recorded_file(tmp_path, capsys):
    from agent.eval.perception import parts_run as R

    row = {"id": R.load_cases("t37", None)[0]["id"], "model": R.MODELS["gemma"], "run": 1}
    rows = [{**row, "format": "new", "bad_json": False, "output": '{"parts": []}'}]
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"set": "t37", "rows": rows}), encoding="utf-8")
    assert G.guards_main([str(path)]) == 0
    assert "cancel + confirm + topic_step" in capsys.readouterr().out


def test_a_file_without_parts_answers_does_not_stop_the_next_one(tmp_path, capsys):
    from agent.eval.perception import parts_run as R

    row = {"id": R.load_cases("t37", None)[0]["id"], "model": R.MODELS["gemma"], "run": 1}
    good = {**row, "format": "new", "bad_json": False, "output": '{"parts": []}'}
    paths = []
    for name, rows in (("current", [{**row, "format": "current"}]), ("new", [good])):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps({"set": "t37", "rows": rows}), encoding="utf-8")
        paths.append(str(path))
    assert G.guards_main(paths) == 0
    out = capsys.readouterr().out
    assert "current.json: no parts answers" in out and "new.json" in out
