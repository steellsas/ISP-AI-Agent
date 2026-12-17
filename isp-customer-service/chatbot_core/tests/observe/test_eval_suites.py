"""Eval suites: a named list of scenarios picked by `run_eval.py --suite`."""

import pytest
from agent.eval import run_eval

FUNCTION = "Eval rinkiniai"


def test_every_suite_names_real_scenarios_once():
    known = {s["id"] for s in run_eval._load_scenarios()}
    for name, ids in run_eval._load_suites().items():
        assert set(ids) <= known, name
        assert len(ids) == len(set(ids)), name


def test_pick_keeps_the_order_and_skips_what_the_flags_exclude():
    scenarios = [{"id": "a"}, {"id": "b"}]
    assert [s["id"] for s in run_eval._pick(scenarios, ["b", "x", "a"])] == ["b", "a"]


def test_a_suite_naming_a_missing_scenario_exits_2_before_any_call(monkeypatch, capsys):
    monkeypatch.setattr(run_eval, "_load_env", lambda: None)
    monkeypatch.setattr(run_eval, "_load_suites", lambda: {"smoke": ["D8_router_hung", "nera"]})
    monkeypatch.setattr(run_eval, "_run_versions", lambda: pytest.fail("a call started"))
    monkeypatch.setattr("sys.argv", ["run_eval.py", "--suite", "smoke"])
    assert run_eval.main() == 2
    assert "nera" in capsys.readouterr().out


def test_unknown_suite_exits_2_before_any_call(monkeypatch, capsys):
    monkeypatch.setattr(run_eval, "_load_env", lambda: None)
    monkeypatch.setattr("sys.argv", ["run_eval.py", "--suite", "nera"])
    assert run_eval.main() == 2
    assert "smoke" in capsys.readouterr().out
