"""The eval run history: the line `run_eval.py` appends and what `history.py` reads back.

A fake run (no LLM): two scenarios × two runs in `run_eval.py`'s in-memory shape."""

from __future__ import annotations

import json
import os

from agent.eval import history

FUNCTION = "Eval istorija"

VERSIONS = {"code": "abc1234", "knowledge": "k1", "prompts": "p1", "models": {"speak": "m1"}}
ARGS = {"only": None, "runs": 2, "voice": False, "no_db": False}


def _result(sid: str, run: int, checks: list[tuple[str, bool]], known_bug: bool = False) -> dict:
    return {
        "scn": {"id": sid, "desc": "-", "known_bug": known_bug},
        "ev": {},
        "checks": [(name, ok, "detail") for name, ok in checks],
        "run": run,
    }


def _fake_run() -> list[dict]:
    return [
        _result("A_stable", 1, [("verdict", True), ("reply_len", True)]),
        _result("B_flaky", 1, [("verdict", True), ("reply_any", True)]),
        _result("A_stable", 2, [("verdict", True), ("reply_len", True)]),
        _result("B_flaky", 2, [("verdict", True), ("reply_any", False)]),
    ]


def _record(results: list[dict], ts: str, code: str = "abc1234") -> dict:
    return history.record_from_results(
        results, args=ARGS, versions={**VERSIONS, "code": code}, exit_code=1, ts=ts
    )


def test_history_line_format(tmp_path):
    """One JSONL line per run: versions, args, per scenario × run result and totals."""
    path = tmp_path / "eval" / "history.jsonl"
    history.append(_record(_fake_run(), "2026-11-26T10:00:00+02:00"), path)

    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["schema"] == 1
    assert rec["source"] == "run"
    assert rec["versions"] == VERSIONS
    assert rec["args"] == ARGS
    assert rec["results"][3] == {
        "id": "B_flaky",
        "run": 2,
        "known_bug": False,
        "pass": False,
        "checks": {"verdict": True, "reply_any": False},
    }
    assert rec["summary"] == {
        "scenarios": 2,
        "runs": 2,
        "results": 4,
        "passed": 3,
        "checks_pass": 7,
        "checks_total": 8,
        "hard_fails": 1,
        "exit_code": 1,
    }


def test_known_bug_is_not_a_hard_fail():
    """A failing known_bug scenario does not count as a hard failure."""
    rec = _record([_result("X_bug", 1, [("verdict", False)], known_bug=True)], "2026-11-26")
    assert rec["summary"]["hard_fails"] == 0
    assert rec["results"][0]["known_bug"] is True


def test_list_and_flaky(tmp_path, capsys):
    """`list` shows the runs oldest first; `flaky` shows passed / ran per scenario."""
    path = tmp_path / "history.jsonl"
    history.append(_record(_fake_run(), "2026-11-26T10:00:00+02:00", code="new"), path)
    history.append(_record(_fake_run(), "2026-11-25T10:00:00+02:00", code="old"), path)

    assert history.main(["--file", str(path), "list"]) == 0
    out = capsys.readouterr().out
    assert out.index(" old ") < out.index(" new ")
    assert "3/4" in out

    assert history.main(["--file", str(path), "flaky"]) == 0
    out = capsys.readouterr().out
    assert "over 2 runs" in out
    assert "FLAKY" in out and "B_flaky" in out and "2/4" in out and "reply_any 2" in out
    assert "A_stable" not in out

    assert history.main(["--file", str(path), "flaky", "--all"]) == 0
    assert "A_stable" in capsys.readouterr().out


def test_diff_broke_and_fixed(tmp_path, capsys):
    """`diff` names what broke, what got fixed and which version tag changed."""
    path = tmp_path / "history.jsonl"
    before = [
        _result("A_breaks", 1, [("verdict", True)]),
        _result("B_fixed", 1, [("verdict", False)]),
    ]
    after = [
        _result("A_breaks", 1, [("verdict", False)]),
        _result("B_fixed", 1, [("verdict", True)]),
        _result("C_new", 1, [("verdict", True)]),
    ]
    history.append(_record(before, "2026-11-25T10:00:00+02:00", code="old"), path)
    history.append(_record(after, "2026-11-26T10:00:00+02:00", code="new"), path)

    assert history.main(["--file", str(path), "diff"]) == 0
    out = capsys.readouterr().out
    assert "code                 old -> new" in out
    broke, fixed = out.split("broke: 1")[1].split("fixed: 1")
    assert "A_breaks" in broke and "now failing: verdict" in broke
    assert "B_fixed" in fixed and "recovered: verdict" in fixed
    assert "new in B: C_new" in out


def test_import_old_reports(tmp_path, capsys):
    """An old `--json` report becomes one line with an unknown version, dated by mtime;
    importing it twice adds nothing."""
    report = tmp_path / "eval_old.json"
    report.write_text(
        json.dumps(
            [
                {
                    "id": "S1",
                    "run": r,
                    "voice": False,
                    "known_bug": False,
                    "checks": [{"name": "verdict", "pass": r == 1, "detail": "-"}],
                    "verdicts_seen": [],
                    "disposition": "open",
                    "trace": None,
                }
                for r in (1, 2, 3)
            ]
        ),
        encoding="utf-8",
    )
    os.utime(report, (1_760_000_000, 1_760_000_000))
    path = tmp_path / "history.jsonl"

    assert history.main(["--file", str(path), "import", str(report)]) == 0
    assert history.main(["--file", str(path), "import", str(report)]) == 0
    assert "skip eval_old.json" in capsys.readouterr().out

    records = history.load(path)
    assert len(records) == 1
    rec = records[0]
    assert rec["source"] == "import:eval_old.json"
    assert rec["versions"] == {"code": "unknown"}
    assert rec["args"]["runs"] == 3 and rec["args"]["only"] == "S1"
    assert rec["ts"].startswith("2025-10-09")
    assert rec["summary"]["passed"] == 1 and rec["summary"]["results"] == 3


def test_odd_times_still_sort(tmp_path):
    """A time without an offset, or no usable time at all, does not break the order."""
    path = tmp_path / "history.jsonl"
    history.append(_record(_fake_run(), "2026-11-26T10:00:00+02:00", code="aware"), path)
    history.append(_record(_fake_run(), "2026-11-25", code="naive"), path)
    history.append(_record(_fake_run(), "bad", code="bad"), path)
    assert [r["versions"]["code"] for r in history.load(path)] == ["bad", "naive", "aware"]


def test_import_expands_patterns(tmp_path, capsys):
    """`import logs/eval_*.json` works where the shell does not expand the pattern."""
    for name in ("eval_a.json", "eval_b.json"):
        (tmp_path / name).write_text(
            json.dumps([{"id": "S1", "run": 1, "checks": [{"name": "v", "pass": True}]}]),
            encoding="utf-8",
        )
    path = tmp_path / "history.jsonl"
    pattern = str(tmp_path / "eval_*.json")
    assert history.main(["--file", str(path), "import", pattern, str(tmp_path / "none_*")]) == 0
    assert "no report matches" in capsys.readouterr().err
    assert sorted(r["source"] for r in history.load(path)) == [
        "import:eval_a.json",
        "import:eval_b.json",
    ]


def test_bad_line_is_skipped(tmp_path, capsys):
    """A broken line does not stop the reader."""
    path = tmp_path / "history.jsonl"
    history.append(_record(_fake_run(), "2026-11-26T10:00:00+02:00"), path)
    with path.open("a", encoding="utf-8") as f:
        f.write("{not json\n")
    assert len(history.load(path)) == 1
    assert "not valid JSON" in capsys.readouterr().err


def _on_path(results: list[dict], ts: str, path: str) -> dict:
    return history.record_from_results(
        results,
        args={**ARGS, "phase_owned": path},
        versions={**VERSIONS, "flags": {"phase_owned": path}},
        exit_code=0,
        ts=ts,
    )


def test_list_and_diff_show_the_path(tmp_path, capsys):
    """D-23: the path a run took is on its line; `diff` warns when the two runs differ."""
    path = tmp_path / "history.jsonl"
    history.append(_record(_fake_run(), "2026-11-24T10:00:00+02:00"), path)  # before paths
    history.append(_on_path(_fake_run(), "2026-11-25T10:00:00+02:00", "off"), path)
    history.append(_on_path(_fake_run(), "2026-11-26T10:00:00+02:00", "identify"), path)

    assert history.main(["--file", str(path), "list"]) == 0
    rows = capsys.readouterr().out.splitlines()
    assert " path " in rows[0]
    assert " - " in rows[1] and " off " in rows[2] and " identify " in rows[3]

    assert history.main(["--file", str(path), "diff", "1", "2"]) == 0
    out = capsys.readouterr().out
    assert "WARNING" not in out and "the path of A is not recorded" in out

    assert history.main(["--file", str(path), "diff"]) == 0
    out = capsys.readouterr().out
    assert "path=off" in out and "path=identify" in out
    assert "WARNING: different paths (off -> identify)" in out
    assert "flags.phase_owned" in out

    assert history.main(["--file", str(path), "diff", "2", "2"]) == 0
    assert "WARNING" not in capsys.readouterr().out


def test_flaky_by_path(tmp_path, capsys):
    """A scenario green on one path and red on the other is not FLAKY on either."""
    path = tmp_path / "history.jsonl"
    green = [_result("I4", 1, [("identified", True)])]
    red = [_result("I4", 1, [("identified", False)])]
    history.append(_on_path(green, "2026-11-25T10:00:00+02:00", "off"), path)
    history.append(_on_path(red, "2026-11-26T10:00:00+02:00", "identify"), path)

    assert history.main(["--file", str(path), "flaky"]) == 0
    out = capsys.readouterr().out
    assert "WARNING: these runs took different paths (identify, off)" in out

    assert history.main(["--file", str(path), "flaky", "--path", "identify"]) == 0
    out = capsys.readouterr().out
    assert "over 1 runs on path identify" in out and "FAIL" in out and "WARNING" not in out

    assert history.main(["--file", str(path), "flaky", "--path", "off"]) == 0
    assert "every scenario passed" in capsys.readouterr().out


def test_the_understanding_layer_is_part_of_the_path(tmp_path, capsys):
    """D-29: a run with UNDERSTANDING=layer is another path; older lines read as legacy."""
    layered = history.record_from_results(
        _fake_run(),
        args={**ARGS, "phase_owned": "off", "understanding": "layer"},
        versions={**VERSIONS, "flags": {"phase_owned": "off", "understanding": "layer"}},
        exit_code=0,
        ts="2026-12-07T10:00:00+02:00",
    )
    assert history.path_of(layered) == "off+layer"
    plain = _on_path(_fake_run(), "2026-12-06T10:00:00+02:00", "off")
    assert history.path_of(plain) == "off"

    path = tmp_path / "history.jsonl"
    history.append(plain, path)
    history.append(layered, path)
    assert history.main(["--file", str(path), "diff"]) == 0
    assert "WARNING: different paths (off -> off+layer)" in capsys.readouterr().out
