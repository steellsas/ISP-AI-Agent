"""Perception eval — is the READING right? (wave 2a, review finding AR)

The conversation eval scores whole calls; this one scores the one thing every call
depends on: what the agent understood from a single utterance. It replays cases through
`perceive.perception.read_turn` with the REAL model and compares the reading with the
case's expectation — the turn type and the canonical facts.

This is the measurement that makes the model, the prompt and the prompt LANGUAGE
comparable (P-5): run it, change one thing, run it again.

Two case files:
  cases.json           BASELINE — what the system read on recorded calls. Unreviewed:
                       it locks today's behaviour, gaps included, so a DROP here is a
                       regression, while a difference may be an improvement.
  cases_reviewed.json  CURATED — expectations a human confirmed. These must pass.

A third file, `cases_reading.json`, scores the understanding layer (D-29): one utterance
against one engine question, the expected `AnswerKind` and value. `--reading` reads every case
through the layer and reports the result per kind.

`--parts t37|t43` measures whole-turn reading (T44): did it catch every part of the turn
(`parts.py`, `parts_run.py`; README, "Turn parts").

Usage (needs LLM keys in .env):
    cd chatbot_core
    uv run python src/agent/eval/perception/run.py                  # both files
    uv run python src/agent/eval/perception/run.py --only reviewed  # curated only
    uv run python src/agent/eval/perception/run.py --limit 20 --json report.json
    uv run python src/agent/eval/perception/run.py --reading        # the layer
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
_SRC = _DIR.parents[2]  # chatbot_core/src
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

FILES = {"baseline": _DIR / "cases.json", "reviewed": _DIR / "cases_reviewed.json"}
READING = _DIR / "cases_reading.json"


def _load(which: str) -> list[dict]:
    path = FILES[which]
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [dict(case, _set=which) for case in data.get("cases", [])]


def _state_for(case: dict):
    """A call in the position the case describes: a verdict (so the fault's evidence
    spec is live) and an identified caller."""
    from agent.contract import cards
    from agent.runtime import new_call

    state, rt = new_call(case.get("phone", "+37060012353"), "lt")
    state.identity.customer_id = case.get("customer_id", "CUST009")
    state.intake.problem_type = (case.get("context") or {}).get("problem") or "internet_down"
    verdict = (case.get("context") or {}).get("verdict")
    if verdict:
        if cards.card(verdict) is not None:
            state.case.fault, state.case.solution = verdict, 0
        state.diagnosis.verdicts["network"] = {"reason": verdict}
    pending = (case.get("context") or {}).get("pending")
    if pending:
        state.diagnosis.pending_evidence_key = pending
    state.dialog.last_question = (case.get("context") or {}).get("question") or ""
    state.dialog.last_heard = case["utterance"]
    return state, rt


def _score(case: dict, read) -> dict:
    """What the reading got right: the turn type and the facts (exact values)."""
    want = case.get("expect") or {}
    want_facts = {k: str(v) for k, v in (want.get("facts") or {}).items()}
    got_facts = read.values() if read is not None else {}
    missing = {k: v for k, v in want_facts.items() if got_facts.get(k) != v}
    extra = {k: v for k, v in got_facts.items() if k not in want_facts}
    # The turn TYPE is scored only where a human declared it. A baseline case was read
    # in a live call with its whole history in view; this harness reconstructs the
    # position (verdict, pending question), not the conversation, so comparing types
    # would measure the missing context, not the reading.
    check_type = case["_set"] == "reviewed" or case.get("check_type")
    type_ok = (not check_type) or (
        bool(want.get("turn_type")) and read is not None and read.turn_type == want["turn_type"]
    )
    return {
        "utterance": case["utterance"],
        "set": case["_set"],
        "source": getattr(read, "source", None),
        "type_ok": type_ok,
        "facts_ok": not missing,
        "missing": missing,
        "extra": extra,
        "ok": type_ok and not missing,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Perception eval — the reading, scored")
    ap.add_argument("--only", choices=sorted(FILES), help="one case file")
    ap.add_argument("--limit", type=int, help="first N cases")
    ap.add_argument("--json", help="write the raw report here")
    ap.add_argument(
        "--reading", action="store_true", help="cases_reading.json: the understanding layer"
    )
    ap.add_argument("--parts", choices=("t37", "t43"), help="turn parts: whole-turn reading")
    ap.add_argument("--model", default="gemma", help="--parts: gemma, luna, all or a model id")
    ap.add_argument("--runs", type=int, default=1, help="--parts: how many times each turn")
    ap.add_argument("--details", action="store_true", help="--parts t43: print each wrong turn")
    ap.add_argument("--replay", nargs="+", metavar="JSON", help="recorded --parts reports: engine")
    ap.add_argument("--checkpoints", default="logs/graph_checkpoints.sqlite", help="--replay")
    args = ap.parse_args()
    with contextlib.suppress(AttributeError, ValueError):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.replay:  # no model and no keys: before the environment file is read
        from agent.eval.perception.replay import isolate, replay_main

        isolate()
        return replay_main(args.replay, args.checkpoints)

    from agent.eval.run_eval import _bump_rate_limits, _load_env

    _load_env()
    from agent.contract import loader

    loader.startup()
    if args.reading:
        return reading_main(args.limit, args.json)
    if args.parts:
        from agent.eval.perception.parts_run import parts_main

        return parts_main(args)
    from agent.perceive.perception import read_turn

    cases = _load(args.only) if args.only else _load("reviewed") + _load("baseline")
    if args.limit:
        cases = cases[: args.limit]
    if not cases:
        print("No cases.")
        return 2

    results = []
    for case in cases:
        _bump_rate_limits()
        state, rt = _state_for(case)
        try:
            read = read_turn(state, rt, case["utterance"])
        except Exception as e:  # a crash IS a finding
            results.append({"utterance": case["utterance"], "set": case["_set"], "error": str(e)})
            continue
        results.append(_score(case, read))

    return _report(results, args.json)


def _report(results: list[dict], json_path: str | None) -> int:
    by_set: dict[str, list[dict]] = {}
    for r in results:
        by_set.setdefault(r["set"], []).append(r)
    print(f"\n{'=' * 78}\nPERCEPTION EVAL — the reading, scored\n{'=' * 78}")
    reviewed_failed = 0
    for name, rows in by_set.items():
        ok = sum(1 for r in rows if r.get("ok"))
        fast = sum(1 for r in rows if r.get("source") == "fast_path")
        print(f"\n[{name}] {ok}/{len(rows)} readings match · fast path: {fast}")
        for r in rows:
            if r.get("ok"):
                continue
            if name == "reviewed":
                reviewed_failed += 1
            detail = r.get("error") or f"missing={r.get('missing')} extra={r.get('extra')}"
            print(f"    XXX {r['utterance'][:60]!r}: {detail}")
    print(f"\n{'-' * 78}\n  curated failures: {reviewed_failed}\n{'-' * 78}\n")
    if json_path:
        Path(json_path).write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Report written to {json_path}")
    return 1 if reviewed_failed else 0


# --- The understanding layer (D-29) ---------------------------------------------------------

NEW_NUMBER = "868321007"


def reading_state(case: dict):
    """A call at the case's question, built the way the engine leaves it when the question is
    out: its state opens the question and the book records it as asked (D-31)."""
    from agent.decide.asked import ask_now
    from agent.decide.dispatch import get

    state, rt = _built_state(case)
    if not get(case["question_id"]).standing:
        ask_now(state, case["question_id"])
    return state, rt


def _built_state(case: dict):
    from agent.graph_v2.state import ClosingState, TicketContext
    from agent.runtime import new_call

    q = case["question_id"]
    ctx = case.get("context") or {}
    state, rt = new_call(case.get("phone", "+37060012353"), "lt")
    if q.startswith("ident_"):
        return _ident_state(state, rt, case, ctx)
    if q in ("problem", "problem_confirm", "problem_service"):
        return _problem_state(state, rt, case, ctx)
    state.identity.customer_id = case.get("customer_id", "CUST009")
    if q in FREE_QUESTIONS:
        return _free_state(state, rt, case, ctx)
    if q in NEWS_QUESTIONS:
        return _news_state(state, rt, case, ctx)
    state.identity.caller_name = ctx.get("name", "Tomas")
    if q == "name_confirm":
        state.identity.name_confirm_open = state.identity.name_confirm_asked = True
        state.dialog.last_question = ctx.get("anchor") or ""
        state.turn.user_input = state.dialog.last_heard = case["utterance"]
        return state, rt
    t = state.ticket
    t.reason = "sprendimas_baigtas"
    tc = TicketContext(intro_done=True, phone_asked=True, hours_asked=True)
    if q.startswith("post_registration"):
        t.ticket_id, t.contact_phone = "TCK-EVAL", state.identity.caller_phone
        # A registered call as the engine leaves it (built, not closed here: closing.py owns it).
        state.closing = ClosingState(case_closed=True, closed_reason="registered")
        tc = TicketContext()
        if q == "post_registration_readback":
            tc.phone_pending, tc.phone_confirm_out = ctx.get("pending", NEW_NUMBER), True
    else:
        t.stage = "hours" if q == "ticket_hours" else "phone"
        if q == "phone_readback":
            tc.phone_pending, tc.phone_confirm_out = ctx.get("pending", NEW_NUMBER), True
        if q == "ticket_cancel_confirm":
            tc.cancel_confirm_out = tc.cancel_confirm_asked = True
    t.context = tc
    state.dialog.last_question = ctx.get("anchor") or ""
    state.turn.user_input = state.dialog.last_heard = case["utterance"]
    return state, rt


FREE_QUESTIONS = (
    "end_confirm",
    "end_ticket_offer",
    "reopen_confirm",
    "caller_name",
    "free_turn",
    "closing_turn",
    "person_why",
    "person_choice",
)


def _free_state(state, rt, case: dict, ctx: dict):
    """An identified call at a free-turn question (`understanding/rules/free.py`): the end-confirm
    or its registration offer out, the address-change confirm out, the name asked, a fault still
    open (`free_turn`), or the case closed as solved (`closing_turn`)."""
    from agent.graph_v2.state import ClosingState

    q = case["question_id"]
    state.identity.caller_name = None if q == "caller_name" else ctx.get("name", "Tomas")
    if q in ("end_confirm", "end_ticket_offer"):
        state.dialog.end_confirm_pending = True
        state.dialog.end_ticket_offer = q == "end_ticket_offer"
    elif q == "reopen_confirm":
        state.identity.reopen_confirm_utterance = ctx.get("pending", "Skambinu dėl kito adreso")
        state.identity.reopen_confirm_asked = True
    elif q == "caller_name":
        state.identity.result_pending = True
    elif q.startswith("person_"):
        state.dialog.person.stage = q.removeprefix("person_")
    elif q == "free_turn":
        state.diagnosis.verdicts = {"network": {"reason": ctx.get("verdict", "no_mac_observed")}}
    else:
        state.closing = ClosingState(case_closed=True, closed_reason="resolved")
    state.dialog.last_question = ctx.get("anchor") or ""
    state.turn.user_input = state.dialog.last_heard = case["utterance"]
    return state, rt


NEWS_QUESTIONS = ("debt_news", "debt_facts", "debt_offer", "inform_wrap", "wrap_handover")


def _news_state(state, rt, case: dict, ctx: dict):
    """An identified caller after the news: the debt told (`debt_news`), its payment details asked
    (`debt_facts`, the detail named by `context.asked`), its registration offered
    (`debt_offer`), or the outage told and the wrap-up running (`inform_wrap`) or the offer to
    register a request for a person out (`wrap_handover`)."""
    q = case["question_id"]
    state.identity.caller_name = ctx.get("name", "Tomas")
    reason = "active_outage" if q in ("inform_wrap", "wrap_handover") else "billing_suspended"
    state.diagnosis.verdicts = {"network": {"reason": reason}}
    state.diagnosis.news_delivered = True
    state.intake.heard_utterances = [case["utterance"]]
    c = state.closing
    if q == "debt_facts":
        c.debt_offer, c.debt_part_asked = "facts", ctx.get("asked") or "when"
        c.debt_part_asks = {c.debt_part_asked: 1}
    elif q == "debt_offer":
        c.debt_offer = "asked"
    elif q == "wrap_handover":
        c.handover_offer = "asked"
    state.dialog.last_question = ctx.get("anchor") or ""
    state.turn.user_input = state.dialog.last_heard = case["utterance"]
    return state, rt


def _problem_state(state, rt, case: dict, ctx: dict):
    """A caller at the problem gate: no problem yet, the guess out for confirmation
    (`context.guess`) at `problem_confirm`, the service asked at `problem_service`, the recent
    utterances (`context.heard`)."""
    state.identity.customer_id = None
    if case["question_id"] == "problem_confirm":
        state.intake.problem_guess = ctx.get("guess", "internet_down")
        state.intake.problem_confirm_asks = 1
    state.intake.heard_utterances = [*(ctx.get("heard") or []), case["utterance"]]
    state.intake.problem_confirm_turn = len(state.intake.heard_utterances) - 1
    if case["question_id"] == "problem_service":
        state.intake.service_asks = 1
        state.intake.service_asked_turn = len(state.intake.heard_utterances) - 1
    state.dialog.last_question = ctx.get("anchor") or ""
    state.turn.user_input = state.dialog.last_heard = case["utterance"]
    return state, rt


def _ident_state(state, rt, case: dict, ctx: dict):
    """A caller not yet identified, the identify phase's step out (`context.step`), the parts
    held before it (`context.held`), the turn's address read as perceive reads it."""
    from agent.perceive.slots import prefill_slots_from_text
    from agent.slots import SlotStatus

    state.identity.customer_id = None
    state.intake.problem_type = "internet_down"
    idf = state.identify
    idf.active = True
    idf.asked = {
        "step": ctx.get("step"),
        "choices": list(ctx.get("choices") or []),
        "value": ctx.get("value"),
        "spell": bool(ctx.get("spell")),
        "parts": [],
    }
    for part, value in (ctx.get("held") or {}).items():
        getattr(state.identity.profile, part).propose(str(value), 0.95, SlotStatus.RESOLVED)
    state.identity.apartment_needed = bool(ctx.get("apartment_needed"))
    state.dialog.last_question = ctx.get("anchor") or ""
    state.turn.user_input = state.dialog.last_heard = case["utterance"]
    prefill_slots_from_text(state, rt, case["utterance"])
    return state, rt


def read_layer(case: dict):
    """The layer's reading of the case: (kind, value, source)."""
    from agent.decide.dispatch import open_question
    from agent.understanding.reader import read

    state, rt = reading_state(case)
    question = open_question(state)
    if question is None or question.id != case["question_id"]:
        raise RuntimeError(f"state opens {question and question.id}, not {case['question_id']}")
    r = read(question.expectation(state, rt), case["utterance"], model=rt.config.model)
    return r.kind.value, r.value, r.source, {p.key: p.value for p in r.parts}


def _same(case: dict, kind: str, value, parts: dict | None = None) -> bool:
    want = case["expect"]
    if kind != want["kind"]:
        return False
    for key, wanted in (want.get("parts") or {}).items():
        if str((parts or {}).get(key) or "").lower() != str(wanted).lower():
            return False
    if "value" not in want:
        return True
    from agent.understanding.rules.ticket import same_phone

    if want["value"] and want["value"][0].isdigit():
        return bool(value) and same_phone(str(value), want["value"])
    return (value or "").strip().lower() == str(want["value"]).lower()


def reading_main(limit: int | None, json_path: str | None) -> int:
    from agent.eval.run_eval import _bump_rate_limits

    cases = json.loads(READING.read_text(encoding="utf-8"))["cases"]
    if limit:
        cases = cases[:limit]
    rows = []
    for case in cases:
        _bump_rate_limits()
        row = {"id": case["id"], "question_id": case["question_id"], "expect": case["expect"]}
        for name, fn in (("layer", read_layer),):
            try:
                got = fn(case)
            except Exception as e:  # a crash IS a finding
                row[name] = {"error": str(e), "ok": False}
                continue
            if got is None:
                row[name] = None
                continue
            kind, value, source, *rest = got
            parts = rest[0] if rest else None
            row[name] = {
                "kind": kind,
                "value": value,
                "source": source,
                "parts": parts,
                "ok": _same(case, kind, value, parts),
            }
        rows.append(row)
    _reading_report(rows)
    if json_path:
        Path(json_path).write_text(json.dumps(rows, ensure_ascii=False, indent=2), "utf-8")
        print(f"Report written to {json_path}")
    return 0


def _reading_report(rows: list[dict]) -> None:
    print(f"\n{'=' * 78}\nREADING EVAL — the understanding layer, by AnswerKind\n{'=' * 78}")
    kinds = sorted({r["expect"]["kind"] for r in rows})
    for name in ("layer",):
        scored = [r for r in rows if r.get(name) is not None]
        ok = sum(1 for r in scored if r[name].get("ok"))
        per = ", ".join(
            f"{k} {sum(1 for r in scored if r['expect']['kind'] == k and r[name].get('ok'))}"
            f"/{sum(1 for r in scored if r['expect']['kind'] == k)}"
            for k in kinds
        )
        print(f"\n[{name}] {ok}/{len(scored)} · {per}")
        for r in scored:
            if not r[name].get("ok"):
                got = r[name].get("error") or f"{r[name]['kind']} {r[name]['value']!r}"
                print(f"    XXX {r['id']} {r['question_id']}: want {r['expect']} got {got}")


if __name__ == "__main__":
    raise SystemExit(main())
