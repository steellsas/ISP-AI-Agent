"""
Conversation eval harness — scripted calls, hard-scored.

Drives AgentSession TEXT-TO-TEXT through scripted CLIENT turns and HARD-SCORES the
resulting conversation STATE + replies. The engine plans every turn deterministically
(decide/: the policy rules, the procedure runner, the plan gate), so the state trajectory
(verdict reached, disposition, the contact record) is stable enough to assert on — unlike
the free-form reply text, which we only check for required/forbidden substrings.

Run it before and after any behaviour change. A scenario flagged `known_bug` encodes a bug
found in voice testing and is EXPECTED to fail until the fix lands (none today — the last
one, X_dhcp_silent, was fixed in M4). The scenarios and every check are described in
eval/README.md.

Checks per scenario (only those present in `expect` are scored, except the always-on ones):
  - verdict_in    : the expected verdict reason appears at some point
                    (hypothesis cause / procedure verdict / network verdict across turns)
  - disposition   : resolved | ticket | outage | inform | declined | open | any
                    (ticket = create_ticket ran; inform also accepts open/outage)
  - identified    : true/false — whether the call ended with a committed customer_id
  - customer_id   : the customer the call ended committed to (e.g. CUST109)
  - reply_any     : at least ONE agent reply contains at least ONE listed substring
  - reply_none    : NO agent reply contains ANY listed substring (regression guard)
  - tool_used     : each listed tool_call actually ran (read from the session trace)
  - record_outcome: the contact record's outcome (+ record_reason: unidentified_reason)
  - contact_record: always on — exactly one conversations row for the call (D-14)
  - reply_len     : always on — longest reply <= MAX_REPLY_CHARS, average <= AVG_REPLY_CHARS

Usage (needs LLM API keys in .env):
    cd chatbot_core
    uv run python src/agent/eval/run_eval.py                 # all scenarios
    uv run python src/agent/eval/run_eval.py --only S1_foreign_mac_changed_router
    uv run python src/agent/eval/run_eval.py --no-db          # skip DB rebuild (faster reruns)
    uv run python src/agent/eval/run_eval.py --json report.json

Every run also appends one versioned line to logs/eval/history.jsonl; read it back with
eval/history.py (list / flaky / diff). The pre-refactor results:
docs/archive/refactoring/baseline/.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

# Make `agent` / `isp_shared` importable when run as a script from chatbot_core.
_EVAL_DIR = Path(__file__).resolve().parent
_SRC_DIR = _EVAL_DIR.parent.parent  # chatbot_core/src
_PROJECT_ROOT = _SRC_DIR.parents[1]  # isp-customer-service
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

# The eval REBUILDS the database between scenarios, so it must not touch the demo file the
# server and the dashboard hold open: on Windows that rebuild fails with WinError 32, and on
# any platform it would wipe the state a live test call is standing on. Set before the first
# `agent` import, because `agent.tools` resolves the path at import time.
os.environ.setdefault("DATABASE_PATH", "database/isp_database.eval.db")
# Same reasoning for the traces: an eval run writes one per scenario, and those used to
# land in `logs/sessions` among the REAL calls (the dashboard archive reads that folder).
# 2026-09-28: 133k trace files there, almost none of them from a human.
os.environ.setdefault("TRACE_DIR", str(_PROJECT_ROOT / "logs" / "eval"))

SCENARIOS_PATH = _EVAL_DIR / "scenarios.json"

# Voice-length caps (Phase 3.11 A): the single longest reply and the per-scenario
# average, in characters. ~200 chars ≈ the style rule's ~25 LT words; the max leaves
# slack for the one-time "explain the finding" turn. Tighten as the narrator improves.
MAX_REPLY_CHARS = 280
AVG_REPLY_CHARS = 160


# --- .env (LLM keys) — the harness drives the REAL model, like a live call --------
def _load_env() -> None:
    # The eval drives simulated calls end-to-end: enable the dead-router bridge device
    # simulation so the bridge can VERIFY + bind (like the update_mac/reset_port stubs).
    os.environ.setdefault("SIMULATE_BRIDGE", "on")
    os.environ.setdefault("SIMULATE_REBOOT", "on")
    # LangSmith ingest 429s (monthly quota) flooded the eval output and added
    # latency — the harness scores state, not cloud traces; hard-off here wins
    # over whatever .env says (load_dotenv below never overrides existing env).
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    os.environ["LANGSMITH_TRACING"] = "false"
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    for env in (_PROJECT_ROOT / ".env", _SRC_DIR.parent / ".env"):
        if env.exists():
            load_dotenv(env, override=False)


# --- DB rebuild — deterministic seed world, fresh per scenario --------------------
# The bind/reset stubs MUTATE the DB, so scenarios must not leak state into each
# other. Rebuilding per scenario is sub-second (pure sqlite3) and mirrors the manual
# "perkrauk DB prieš MAC/tiltą" rule in docs/archive/TESTAVIMO_SCENARIJUS.md.
def _rebuild_db(attempts: int = 3) -> None:
    for script in ("scripts/setup_db.py", "scripts/seed_data.py"):
        last = None
        for _ in range(attempts):
            last = subprocess.run(
                [sys.executable, script],
                cwd=_PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if last.returncode == 0:
                break
            # Windows can transiently fail to delete/recreate the SQLite file if a
            # handle (AV / indexer / a just-exited process) is still open — retry.
            time.sleep(0.5)
        else:
            raise RuntimeError(
                f"{script} failed after {attempts} attempts (exit {last.returncode}):\n"
                f"{(last.stderr or last.stdout or '').strip()}"
            )


def _close_db() -> None:
    """Release the process-held SQLite connection so the NEXT scenario's rebuild can
    delete the file. Without this, the AgentSession from scenario N keeps the DB open
    and scenario N+1's `db_path.unlink()` hits WinError 32 (file in use)."""
    try:
        from database import connection as dbconn

        if dbconn._db_connection is not None:
            dbconn._db_connection.close()
    except Exception:
        pass


def _load_scenarios() -> list[dict]:
    data = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))
    return [s for s in data["scenarios"] if isinstance(s, dict) and "id" in s]


def _bump_rate_limits() -> None:
    """Raise the LLM rate limiter for eval runs — on EVERY loaded copy of the module.

    The limiter is a process-global singleton tuned for ONE live call (30/min,
    100/session); an eval drives many back-to-back sessions, so without a reset
    the session counter overflows mid-suite and the minute window throttles the
    understand/classifier passes — degrading the very flows being scored.

    The module can be loaded under TWO names in one process ('services.llm.…'
    via this script's sys.path root and 'src.services.llm.…' via the app's
    package prefix), each with its own singleton — bumping only one left the
    agent chain still checking a 30/min limiter (observed). Bump every copy.
    """
    import importlib

    for name in ("services.llm.rate_limiter", "src.services.llm.rate_limiter"):
        try:
            mod = sys.modules.get(name) or importlib.import_module(name)
        except ImportError:
            continue
        mod.reset_rate_limiter()
        mod.get_rate_limiter().update_limits(max_per_minute=300, max_per_conversation=1000)


# --- Run one scenario -------------------------------------------------------------
def _run_scenario(scn: dict, voice: bool = False) -> dict:
    """Drive the scripted turns; snapshot state each turn; return the raw evidence.

    `voice`: run the call the way the voice transport does (review findings AQ/C) —
    the analyst reads in the "background" between turns (async mode) and the
    telemetry refresh runs there too, so their results reach the NEXT turn only."""
    from agent.session import AgentSession

    _bump_rate_limits()

    # The scenario id ends the trace file name: logs/eval/<time>-<seq>-<id>.jsonl.
    session = AgentSession(caller_phone=scn["phone"], language="lt", session_tag=scn["id"])
    replies: list[str] = []
    verdicts_seen: set[str] = set()

    def _snapshot() -> None:
        st = session.state
        # Wave 3/4: the verdict of a call is the fault the CASE settled on, or the news the
        # cards named. There is no belief and no walker pointer to read any more.
        if st.case.fault:
            verdicts_seen.add(st.case.fault)
        network = st.diagnosis.verdicts.get("network") or {}
        if network.get("reason"):
            verdicts_seen.add(network["reason"])

    replies.append(session.greeting())
    if voice:
        session.use_background_analyst()
    _snapshot()
    for turn in scn["turns"]:
        try:
            replies.append(session.handle_turn(turn) or "")
        except Exception as e:  # a crash IS a finding — record, don't abort the suite
            replies.append(f"<<EXCEPTION: {e}>>")
        _snapshot()
        if voice and not session.is_complete:
            # The voice transport's background window, while the caller answers.
            session.refresh_telemetry_next()
            session.analyst_next()

    trace_path = session.tracer.path if hasattr(session.tracer, "path") else None
    session.end_session(transport_end="eval")
    st = session.state  # after end_session: the hang-up net may close the case
    records = _contact_records(session.session_id)
    ticket_details = _ticket_details(st.ticket.ticket_id)
    _close_db()  # free the file handle before the next scenario's DB rebuild

    tools = _tools_in_trace(trace_path)
    return {
        "replies": replies,
        "verdicts_seen": verdicts_seen,
        "case_closed": st.closing.case_closed,
        "closed_reason": st.closing.closed_reason,
        "customer_id": st.identity.customer_id,
        "ticket_phone": st.ticket.contact_phone,
        "ticket_details": ticket_details,
        "outage_reported": getattr(st.diagnosis, "outage_reported", False),
        "ticket_created": "create_ticket" in tools,
        "tools_used": tools,
        "trace": str(trace_path) if trace_path else None,
        "records": records,
    }


def _ticket_details(ticket_id: str | None) -> str | None:
    """The registered ticket's details as the CRM row holds them — what the technician reads."""
    if not ticket_id:
        return None
    try:
        from agent.tools import get_db

        with get_db().cursor() as cur:
            cur.execute("SELECT details FROM tickets WHERE ticket_id = ?", (ticket_id,))
            row = cur.fetchone()
        return (row[0] if row else None) or ""
    except Exception as e:  # the check then fails with the reason, the run goes on
        return f"<<DB: {e}>>"


def phone_on_ticket(phone: str, details: str | None) -> bool:
    """The number is written in the ticket row (its last 8 digits, however it is grouped); a
    contact without digits („nenurodytas") is written as it is."""
    import re

    want = re.sub(r"\D", "", phone or "")[-8:]
    if not want:
        return bool(phone) and phone.lower() in (details or "").lower()
    return want in re.sub(r"\D", "", details or "")


def _contact_records(session_id: str) -> list[dict]:
    """The call's contact records in the conversations table (D-14: exactly one)."""
    try:
        from agent.tools import get_db

        with get_db().cursor() as cur:
            cur.execute(
                "SELECT outcome, unidentified_reason, needs_review FROM conversations "
                "WHERE session_id = ?",
                (session_id,),
            )
            return [dict(r) for r in cur.fetchall()]
    except Exception as e:  # a missing record is scored, not a crash
        return [{"error": str(e)}]


def _tools_in_trace(trace_path: Path | None) -> set[str]:
    """The set of tool_call names in the session's JSONL trace (create_ticket, update_mac,
    …) — lets a scenario assert an action actually ran, not just that the reply sounded right."""
    tools: set[str] = set()
    if not trace_path or not Path(trace_path).exists():
        return tools
    for line in Path(trace_path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "tool_call" and e.get("name"):
            tools.add(e["name"])
    return tools


def _disposition(ev: dict) -> str:
    if ev["ticket_created"]:
        return "ticket"
    if ev["closed_reason"] == "resolved":
        return "resolved"
    if ev["closed_reason"] == "outage" or ev["outage_reported"]:
        return "outage"
    if ev["closed_reason"] == "declined":
        return "declined"
    return "open"


# --- Score one scenario against its expectations ----------------------------------
def _score(scn: dict, ev: dict) -> list[tuple[str, bool, str]]:
    """Return [(check_name, passed, detail)]. Only checks present in expect are run."""
    exp = scn.get("expect", {})
    checks: list[tuple[str, bool, str]] = []
    blob = "\n".join(ev["replies"]).casefold()

    if "verdict_in" in exp:
        want = exp["verdict_in"]
        ok = want in ev["verdicts_seen"]
        checks.append(("verdict", ok, f"want={want} seen={sorted(ev['verdicts_seen']) or '-'}"))

    if "disposition" in exp and exp["disposition"] != "any":
        want = exp["disposition"]
        got = _disposition(ev)
        # 'inform' has no crisp close signal (no ticket, no resolve) — accept open/outage
        ok = got == want or (want == "inform" and got in ("open", "outage"))
        checks.append(("disposition", ok, f"want={want} got={got}"))

    # identified = whether the call ended with a committed customer_id (F6:
    # the identification golden set asserts BOTH directions).
    if "identified" in exp:
        want = bool(exp["identified"])
        got = bool(ev.get("customer_id"))
        checks.append(
            ("identified", got == want, f"want={want} customer={ev.get('customer_id') or '-'}")
        )
    if "customer_id" in exp:
        got = ev.get("customer_id")
        checks.append(
            ("customer_id", got == exp["customer_id"], f"want={exp['customer_id']} got={got}")
        )

    # ticket_phone = the ticket's contact at the end of the call: the number the caller
    # confirmed at its read-back, never one they only said — in the state AND in the ticket
    # row the technician reads (E6 (3)).
    if "ticket_phone" in exp:
        want, got = exp["ticket_phone"], ev.get("ticket_phone")
        in_row = phone_on_ticket(want, ev.get("ticket_details"))
        checks.append(
            (
                "ticket_phone",
                got == want and in_row,
                f"want={want} got={got or '-'} in_ticket_row={in_row}",
            )
        )

    # reply_any = at least ONE of the listed substrings appears (an OR-group / synonyms).
    any_list = exp.get("reply_any", [])
    if any_list:
        hits = [s for s in any_list if s.casefold() in blob]
        ok = bool(hits)
        detail = f"found={hits}" if ok else f"NONE of {any_list}"
        checks.append(("reply_any", ok, detail))

    # reply_none = NONE of the listed substrings may appear (regression guard for a bug).
    none_list = exp.get("reply_none", [])
    if none_list:
        leaked = [s for s in none_list if s.casefold() in blob]
        ok = not leaked
        detail = "clean" if ok else f"LEAKED (bug): {leaked}"
        checks.append(("reply_none", ok, detail))

    # tool_used = each listed tool_call must have actually run (an ACTION, not just words —
    # e.g. the bridge must really bind the MAC, not merely say it will).
    for tool in exp.get("tool_used", []):
        ok = tool in ev["tools_used"]
        checks.append((f"tool_used:{tool}", ok, "ran" if ok else "NOT CALLED"))

    # Contact record (D-14) — EVERY scenario: exactly one row, and the expected outcome.
    records = ev.get("records") or []
    checks.append(("contact_record", len(records) == 1, f"rows={len(records)}"))
    if records and "record_outcome" in exp:
        got = (records[0].get("outcome"), records[0].get("unidentified_reason"))
        want = (exp["record_outcome"], exp.get("record_reason"))
        checks.append(("record_outcome", got == want, f"want={want} got={got}"))

    # Voice-length guard (Phase 3.11 A) — runs on EVERY scenario automatically. Voice is
    # not chat: a paragraph is unlistenable and is also the main TTS latency cost. Caps
    # the single longest reply and the scenario average (chars ≈ the style rule's ~25
    # words with slack for the one-time "explain the finding" turn).
    lens = [len(r) for r in ev["replies"] if r]
    if lens:
        mx, avg = max(lens), sum(lens) // len(lens)
        ok = mx <= MAX_REPLY_CHARS and avg <= AVG_REPLY_CHARS
        checks.append(
            (
                "reply_len",
                ok,
                f"max={mx} avg={avg} (cap max<={MAX_REPLY_CHARS} avg<={AVG_REPLY_CHARS})",
            )
        )

    return checks


def _print_report(results: list[dict]) -> int:
    print(f"\n{'=' * 78}\nCONVERSATION EVAL — Golden Dataset\n{'=' * 78}")
    total_pass = total = 0
    hard_fails = 0  # failures NOT expected (i.e. excluding known_bug scenarios)

    for r in results:
        scn, checks, ev = r["scn"], r["checks"], r["ev"]
        n_ok = sum(1 for _, ok, _ in checks if ok)
        n = len(checks)
        total_pass += n_ok
        total += n
        known = scn.get("known_bug", False)
        scn_pass = n_ok == n
        if not scn_pass and not known:
            hard_fails += 1
        tag = " [KNOWN BUG]" if known else ""
        head = "PASS" if scn_pass else ("xfail" if known else "FAIL")
        print(f"\n[{head}] {scn['id']}  ({n_ok}/{n}){tag}")
        print(f"       {scn['desc']}")
        for name, ok, detail in checks:
            print(f"         {'ok ' if ok else 'XXX'} {name:<28} {detail}")
        if ev.get("trace"):
            print(f"       trace: {ev['trace']}")

    print(f"\n{'-' * 78}")
    print(f"  checks: {total_pass}/{total} passed · unexpected scenario failures: {hard_fails}")
    print(f"{'-' * 78}\n")
    # Exit non-zero only on UNEXPECTED failures — known_bug scenarios may fail.
    return 1 if hard_fails else 0


def _print_stability(results: list[dict], runs: int) -> int:
    """Every scenario ran `runs` times (review finding AS): a scenario is stable only
    when every run passes; one that passes sometimes is FLAKY and fails the gate."""
    by_id: dict[str, list[dict]] = {}
    for r in results:
        by_id.setdefault(r["scn"]["id"], []).append(r)
    print(f"\n{'=' * 78}\nCONVERSATION EVAL — stability over {runs} runs\n{'=' * 78}")
    hard_fails = 0
    for scn_id, rs in by_id.items():
        passed = sum(1 for r in rs if all(ok for _, ok, _ in r["checks"]))
        known = rs[0]["scn"].get("known_bug", False)
        if passed == runs:
            head = "STABLE"
        elif passed == 0:
            head = "xfail" if known else "FAIL"
        else:
            head = "FLAKY"
        if head in ("FAIL", "FLAKY") and not known:
            hard_fails += 1
        print(f"[{head:<6}] {scn_id:<40} {passed}/{runs}{' [KNOWN BUG]' if known else ''}")
        failed: dict[str, int] = {}
        for r in rs:
            for name, ok, _ in r["checks"]:
                if not ok:
                    failed[name] = failed.get(name, 0) + 1
        for name, n in sorted(failed.items()):
            print(f"           XXX {name:<28} failed {n}/{runs}")
    print(f"\n{'-' * 78}\n  unstable or failing scenarios: {hard_fails}\n{'-' * 78}\n")
    return 1 if hard_fails else 0


def _run_versions() -> dict:
    """What this run ran on (agent/versions.py); a missing tag never stops the eval."""
    from agent.versions import call_versions, code_version

    try:
        from agent.config import get_config

        return call_versions(get_config())
    except Exception:
        return {"code": code_version()}


def _write_history(
    results: list[dict], args: argparse.Namespace, code: int, versions: dict
) -> None:
    from agent.eval import history

    record = history.record_from_results(
        results,
        args={
            "only": args.only,
            "runs": max(1, args.runs),
            "voice": args.voice,
            "no_db": args.no_db,
            "phase_owned": args.phase_owned,
            "understanding": args.understanding,
        },
        versions=versions,
        exit_code=code,
    )
    path = Path(args.history)
    try:
        history.append(record, path)
    except OSError as e:  # the report and --json must still come out
        print(f"History NOT written ({path}): {e}")
        return
    print(f"History line appended to {path}")


def _path_matches(scn: dict) -> bool:
    """A scenario for a behaviour behind the flag (`"phase_owned": "identify"`) runs only on
    that path — on the other one it is skipped, not counted, so the two paths' totals stay
    comparable (D-23)."""
    from agent.identify import phase_owned, phase_owned_value

    want = scn.get("phase_owned")
    if want and not phase_owned(want):
        print(f"skip {scn['id']}: needs PHASE_OWNED={want} (this run: {phase_owned_value()})")
        return False
    return True


def main() -> int:
    from agent.eval.history import HISTORY_PATH

    ap = argparse.ArgumentParser(description="Conversation eval — Golden Dataset")
    ap.add_argument("--only", help="run a single scenario by id")
    ap.add_argument("--no-db", action="store_true", help="skip DB rebuild between scenarios")
    ap.add_argument("--json", help="write the raw report to this path")
    ap.add_argument(
        "--history",
        default=str(HISTORY_PATH),
        help="append this run's versioned summary to this JSONL file",
    )
    ap.add_argument(
        "--voice",
        action="store_true",
        help="run calls like the voice transport (background analyst between turns)",
    )
    ap.add_argument(
        "--runs", type=int, default=1, help="run every scenario N times (stability report)"
    )
    ap.add_argument(
        "--phase-owned",
        choices=["off", "identify"],
        default=None,
        help="the path this run takes (D-23); default: PHASE_OWNED from the environment",
    )
    ap.add_argument(
        "--understanding",
        choices=["legacy", "layer"],
        default=None,
        help="how the ticket contacts are read (D-29); default: UNDERSTANDING from the environment",
    )
    args = ap.parse_args()
    # Lithuanian scenario text must print on a Windows console / pipe (cp1252).
    with contextlib.suppress(AttributeError, ValueError):
        sys.stdout.reconfigure(encoding="utf-8")

    if args.voice:
        os.environ["ANALYST_MODE"] = "async"
    _load_env()
    if args.phase_owned:
        os.environ["PHASE_OWNED"] = args.phase_owned
    from agent.identify import phase_owned_value

    args.phase_owned = phase_owned_value()
    if args.understanding:
        os.environ["UNDERSTANDING"] = args.understanding
    from agent.understanding import mode as understanding_mode

    args.understanding = understanding_mode()
    print(f"path: PHASE_OWNED={args.phase_owned} UNDERSTANDING={args.understanding}")
    from agent.contract import loader

    loader.startup()
    every = _load_scenarios()
    scenarios = [s for s in every if _path_matches(s)]
    if args.only:
        scenarios = [s for s in scenarios if s["id"] == args.only]
        if not scenarios:
            other = next((s for s in every if s["id"] == args.only), None)
            if other:
                print(
                    f"'{args.only}' runs only with PHASE_OWNED={other['phase_owned']} "
                    f"(this run: {args.phase_owned}); nothing ran, no history line"
                )
            else:
                print(f"No scenario with id '{args.only}'")
            return 2

    runs = max(1, args.runs)
    versions = _run_versions()  # what the scenarios start on, before any can be edited
    results = []
    for run in range(1, runs + 1):
        for scn in scenarios:
            if not args.no_db:
                _rebuild_db()
            label = f" run {run}/{runs}" if runs > 1 else ""
            print(f"... running {scn['id']} (phone={scn['phone']}){label}", flush=True)
            ev = _run_scenario(scn, voice=args.voice)
            checks = _score(scn, ev)
            results.append({"scn": scn, "ev": ev, "checks": checks, "run": run})

    code = _print_report(results) if runs == 1 else _print_stability(results, runs)
    _write_history(results, args, code, versions)

    if args.json:
        Path(args.json).write_text(
            json.dumps(
                [
                    {
                        "id": r["scn"]["id"],
                        "run": r["run"],
                        "voice": args.voice,
                        "known_bug": r["scn"].get("known_bug", False),
                        "checks": [
                            {"name": n, "pass": ok, "detail": d} for n, ok, d in r["checks"]
                        ],
                        "verdicts_seen": sorted(r["ev"]["verdicts_seen"]),
                        "disposition": _disposition(r["ev"]),
                        "trace": r["ev"]["trace"],
                    }
                    for r in results
                ],
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"Report written to {args.json}")

    return code


if __name__ == "__main__":
    raise SystemExit(main())
