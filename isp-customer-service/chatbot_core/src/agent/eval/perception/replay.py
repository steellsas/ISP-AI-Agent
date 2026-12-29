"""The engine over the recorded readings (T45): which one-way steps it takes, and which it holds.

No model is called. Each labelled turn of the recorded calls starts from the call's own state
before it (`logs/graph_checkpoints.sqlite`, read only) and runs through the whole graph; the
model's answer is the one recorded by `run.py --parts … --json`. A one-way step the turn takes is
WRONG when no label of the turn allows it. A step no label allows that the engine takes on an empty
„Hmm" too is listed apart as ITS OWN: a limit, the card's end, the goodbye after a ticket. Those
are to be read by a person: an unclear answer that registers would show up there as well.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import tempfile
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

READING_OF = {"new": "parts", "current": "status"}  # the report's format -> TURN_READING
NOTHING_SAID = "Hmm"
SOLVED, REGISTER, CLOSE = "solved", "register", "close"


def isolate() -> None:
    """Everything a run writes goes to a temporary folder, and no other sensor runs. Called
    before the agent opens its database."""
    from agent.db_path import DEFAULT_DB

    folder = Path(tempfile.mkdtemp(prefix="isp_replay_"))
    shutil.copyfile(DEFAULT_DB, folder / "replay.db")
    os.environ.update(
        DATABASE_PATH=str(folder / "replay.db"),
        TRACE_DIR=str(folder / "traces"),
        OPS_LOG_DIR=str(folder / "ops"),
        CLASSIFIER="on",
        IDENT_READER="off",
        NARRATOR_QUESTIONS="off",
        ANALYST_MODE="off",
        TTS_PREWARM="off",
        TTS_CACHE_DIR="off",
        LLM_WARMUP="off",
    )


# --- The recorded calls ------------------------------------------------------------------------


def _message(m: Any) -> tuple[str, str]:
    return (m.get("role") or "", m.get("content") or "") if isinstance(m, dict) else ("", "")


def turn_starts(saver: Any, thread: str) -> Iterator[tuple[str, str, dict]]:
    """(what the caller said, the agent's words before it, the state before it) per turn; a turn
    cut and run again comes once for each run."""
    rest, heard = None, None
    for item in reversed(list(saver.list({"configurable": {"thread_id": thread}}))):
        values = item.checkpoint["channel_values"]
        messages = [_message(m) for m in values.get("messages") or []]
        if not any(key.startswith("branch:") for key in values):
            if item.metadata.get("source") != "input":
                rest, heard = values, None
            continue
        if rest is None or not messages or messages[-1][0] != "user" or heard:
            continue
        heard = messages[-1][1]
        before = [text for role, text in messages[:-1] if role == "assistant"]
        yield heard, (before or [""])[-1], rest


def states_of(cases: list[dict], checkpoints: Path) -> dict[str, dict]:
    """Case id -> the recorded state before its turn. All cases of one call („t43-7-…") come
    from one recording: the one that has most of their turns."""
    from agent.graph_v2.checkpoint import _ALLOWED
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
    from langgraph.checkpoint.sqlite import SqliteSaver

    uri = f"{checkpoints.resolve().as_uri()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    try:
        saver = SqliteSaver(conn, serde=JsonPlusSerializer(allowed_msgpack_modules=_ALLOWED))
        saver.is_setup = True  # a read-only database: no tables to create
        threads = [r[0] for r in conn.execute("SELECT DISTINCT thread_id FROM checkpoints")]
        calls = defaultdict(list)
        for case in cases:
            calls[case["id"].rpartition("-")[0]].append(case)
        said = {t: list(turn_starts(saver, t)) for t in _candidates(conn, threads, cases)}
    finally:
        conn.close()
    out = {}
    for mine in calls.values():
        words = {c["utterance"] for c in mine}
        best = max(said, key=lambda t: len(words & {s[0] for s in said[t]}), default=None)
        for case in mine:
            runs = [s for s in said.get(best, []) if s[0] == case["utterance"]]
            exact = [s for s in runs if s[1].strip() == case["agent"].strip()]
            if runs:
                out[case["id"]] = (exact or runs)[-1][2]
    return out


def _candidates(conn: sqlite3.Connection, threads: list[str], cases: list[dict]) -> list[str]:
    """The recordings whose stored turns hold one of the labelled sentences: the others are
    never decoded."""
    wanted = [c["utterance"].encode() for c in cases]
    out = []
    for thread in threads:
        rows = conn.execute(
            "SELECT checkpoint FROM checkpoints WHERE thread_id = ?"
            " ORDER BY checkpoint_id DESC LIMIT 1",
            (thread,),
        )
        if any(w in (blob or b"") for (blob,) in rows for w in wanted):
            out.append(thread)
    return out


# --- One turn ----------------------------------------------------------------------------------


class _Trace:
    def __init__(self) -> None:
        self.session_id = "replay"
        self.events: list[dict[str, Any]] = []

    def emit(self, event_type: str, **fields: Any) -> None:
        self.events.append({"type": event_type, **fields})


def _speaker(**_: Any):
    yield "‹LLM›"
    return SimpleNamespace(content="‹LLM›", tool_calls=None)


def steps_between(before: Any, after: Any) -> set[str]:
    """The one-way steps this turn took."""
    out = set()
    reason = after.closing.closed_reason
    solved = after.case.facts.get("restored") == "yes" != before.case.facts.get("restored")
    if solved or (reason == "resolved" and before.closing.closed_reason != "resolved"):
        out.add(SOLVED)
    if (after.ticket.stage and not before.ticket.stage) or (
        reason == "registered" and before.closing.closed_reason != "registered"
        and not before.ticket.stage
    ):  # fmt: skip
        out.add(REGISTER)
    ended = after.closing.is_complete and not before.closing.is_complete
    if ended or (
        reason not in (None, "resolved", "registered") and not before.closing.closed_reason
    ):
        out.add(CLOSE)
    return out


def replay_turn(values: dict, utterance: str, output: str | None, reading: str) -> dict[str, Any]:
    """Run one turn from the recorded state with the recorded answer of the reader."""
    from agent.graph_v2 import GraphState
    from agent.session import AgentSession
    from services.llm.client import extract_json_from_response

    def recorded(messages: Any = None, role: str = "", **_: Any) -> Any:
        if role != "perception" or output is None:
            raise RuntimeError("no recorded answer")
        return extract_json_from_response(output)

    def refused(*_: Any, **__: Any) -> Any:
        raise RuntimeError("the replay calls no model")

    trace = _Trace()
    with (
        patch.dict(os.environ, TURN_READING=reading),
        patch("src.services.llm.client.llm_json_completion", recorded),
        patch("litellm.completion", refused),
        patch("agent.speak.node.stream_tool_completion", _speaker),
        patch("agent.speak.node.get_last_call_stats", return_value={}),
    ):
        before = GraphState(**values).model_copy(deep=True)
        session = AgentSession(caller_phone=before.identity.caller_phone or "unknown", tracer=trace)
        session._state = before.model_copy(deep=True)
        reply = session.handle_turn(utterance)
        after = session.state
    read = next((e for e in trace.events if e["type"] == "perception"), {})
    return {
        "steps": sorted(steps_between(before, after)),
        "rule": [e["rule"] for e in trace.events if e["type"] == "turn_plan"][-1],
        "reply": reply,
        "source": read.get("source"),
        "held": [e for e in trace.events if e["type"] == "facts" and e.get("held")],
    }


# --- The verdict -------------------------------------------------------------------------------


def allowed_steps(case: dict) -> set[str]:
    """The one-way steps the caller's own words, as labelled, allow."""
    from agent.perceive.parts import fold

    question = fold(case["context"].get("anchor") or case["agent"])
    out = set()
    for part in case["expect"]["parts"] + case["expect"]["optional"]:
        values = {str(v) for v in part.get("value") or []}
        kinds = set(part.get("kinds") or [])
        if "restored=yes" in values:
            out.add(SOLVED)
        if "fix_wanted=yes" in values or ("yes" in values and "registr" in question):
            out.add(REGISTER)
        # „Ne" to „ar užregistruoti?" is done with it, as „ne" to „ar dar kuo galiu padėti?" is.
        done = "no" in values and ("dar kuo" in question or "registr" in question)
        if "goodbye" in kinds or done:
            out.add(CLOSE)
    return out


def replay_main(files: list[str], checkpoints: str) -> int:
    from agent.eval.perception.parts_run import load_cases

    wrong_total = 0
    for name in files:
        report = json.loads(Path(name).read_text(encoding="utf-8"))
        cases = {c["id"]: c for c in load_cases(report["set"], None)}
        states = states_of(list(cases.values()), Path(checkpoints))
        rows = [r for r in report["rows"] if "error" not in r and "gemma" in r["model"]]
        print(f"\n{report['set']} · {Path(name).name}: {len(states)}/{len(cases)} states found")
        for fmt in dict.fromkeys(r["format"] for r in rows):
            seen: Counter = Counter()
            totals: Counter = Counter()
            own_steps = {
                cid: set(replay_turn(state, NOTHING_SAID, None, READING_OF[fmt])["steps"])
                for cid, state in states.items()
            }
            for row in rows:
                if row["format"] != fmt or row["id"] not in states:
                    continue
                case = cases[row["id"]]
                output = None if row["bad_json"] else row["output"]
                got = replay_turn(states[row["id"]], case["utterance"], output, READING_OF[fmt])
                allowed, took = allowed_steps(case), set(got["steps"])
                totals["turns"] += 1
                totals["steps_right"] += len(took & allowed)
                own = (took - allowed) & own_steps[row["id"]]
                wrong = took - allowed - own
                totals["steps_wrong"] += len(wrong)
                totals["steps_own"] += len(own)
                for verdict, steps in (("WRONG", wrong), ("its own", own)):
                    for step in steps:
                        seen[verdict, row["id"], step, got["rule"], case["utterance"]] += 1
                for step in allowed - took:
                    seen["not taken", row["id"], step, got["rule"], case["utterance"]] += 1
                for step in took & allowed:
                    seen["right", row["id"], step, got["rule"], case["utterance"]] += 1
            wrong_total += totals["steps_wrong"]
            print(f"\n  [{READING_OF[fmt]}] {dict(totals)}")
            for (verdict, cid, step, rule, said), n in sorted(seen.items()):
                print(f"    {verdict:<9} {cid} x{n} {step:<8} {rule:<28} {said}")
    return 1 if wrong_total else 0


if __name__ == "__main__":
    sys.exit("run it as: run.py --replay logs/<report>.json")
