"""The turn-parts measurement (T44): does the reading catch everything the caller said?

Every call goes straight to the measured model: no fallback, no silent swap. A call that fails is
reported apart and never counted as an answer.
"""

from __future__ import annotations

import contextlib
import json
import statistics
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

from agent.eval.perception import parts as P

_DIR = Path(__file__).resolve().parent
MODELS = {"gemma": "scaleway/gemma-4-26b-a4b-it", "luna": "gpt-6-luna"}
# USD per 1M tokens (input, output), without the cached-input discount.
PRICES = {MODELS["gemma"]: (0.25, 0.50), MODELS["luna"]: (0.10, 0.50)}
MAX_TOKENS = 400


@dataclass
class Call:
    data: Any = None  # the parsed JSON; None when the answer was not JSON
    text: str = ""
    error: str | None = None  # the provider failed: there is no answer to score
    ms: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    tokens_cached: int = 0
    truncated: bool = False


Transport = Callable[[list[dict], str], Call]

_no_temperature: set[str] = set()


def _request(messages: list[dict], model: str) -> dict:
    from services.llm import endpoints

    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "timeout": 30.0,
        "response_format": {"type": "json_object"},
    }
    if model not in _no_temperature:
        kwargs["temperature"] = 0.0
    if endpoints.endpoint_of(model):
        kwargs["max_tokens"] = MAX_TOKENS
        kwargs.update(endpoints.litellm_kwargs(model))
    else:
        kwargs["max_completion_tokens"] = MAX_TOKENS
        kwargs["extra_body"] = {"reasoning_effort": "none"}
    return kwargs


def call_model(messages: list[dict], model: str) -> Call:
    """One request, repeated once if the provider fails; the time is the answered request's."""
    import litellm
    from services.llm.client import extract_json_from_response

    error = ""
    for attempt in range(3):
        start = time.perf_counter()
        try:
            response = litellm.completion(**_request(messages, model))
        except Exception as e:
            error = f"{type(e).__name__}: {e}"[:300]
            if "temperature" in error and model not in _no_temperature:
                _no_temperature.add(model)
                continue
            if attempt:
                break
            time.sleep(2)
            continue
        ms = (time.perf_counter() - start) * 1000
        choice, usage = response.choices[0], response.usage
        text = choice.message.content or ""
        details = getattr(usage, "prompt_tokens_details", None)
        call = Call(
            text=text,
            ms=ms,
            tokens_in=usage.prompt_tokens or 0,
            tokens_out=usage.completion_tokens or 0,
            tokens_cached=getattr(details, "cached_tokens", 0) or 0,
            truncated=choice.finish_reason == "length",
        )
        with contextlib.suppress(ValueError):
            call.data = extract_json_from_response(text)
        return call
    return Call(error=error)


# --- One reading ---------------------------------------------------------------


def _context(case: dict) -> dict:
    ctx = case["context"]
    return {"step": ctx.get("step") or {}, **{k: ctx.get(k) for k in ("anchor", "needs", "ledger")}}


def _catalogue() -> dict[str, set[str]]:
    from agent.perceive.shared import merged_allowed

    return merged_allowed(None)


def _problems() -> dict[str, str]:
    from agent.intents import problem_catalog_options

    return problem_catalog_options()


def _agent_read(reader: Callable, case: dict, model: str, transport: Transport) -> tuple:
    """One of the agent's own readers, prompt and parsing included, over the measured transport."""
    calls: list[Call] = []

    def swapped(messages, **_):
        calls.append(transport(messages, model))
        if calls[-1].data is None:
            raise ValueError("no JSON answer")
        return calls[-1].data

    with patch("src.services.llm.client.llm_json_completion", swapped):
        read = reader(case["utterance"], **reader_inputs(case))
    return (calls[0] if calls else Call(error="the reader made no call")), read


def reader_inputs(case: dict) -> dict[str, Any]:
    """What the agent gives its reader, from the labelled turn's context."""
    ctx = _context(case)
    return {
        "anchor": ctx["anchor"] or "",
        "needs": ctx["needs"] or "",
        "ledger_summary": ctx["ledger"] or "",
        "history_tail": case["context"].get("history"),
        "step_options": ctx["step"].get("options"),
        "step_answers": ctx["step"].get("answers"),
        "problem_options": _problems() if case["context"].get("problem_open") else None,
    }


def read_new(case: dict, model: str, transport: Transport) -> tuple[Call, list[P.Part], dict]:
    from agent.perceive.parts import read

    call, _ = _agent_read(read, case, model, transport)
    parts = P.parse_parts(call.data, P.answers_of(case), _catalogue(), set(_problems()))
    invented = sum(P.quote_span(case["utterance"], p.quote) is None for p in parts)
    return call, parts, {"invented": invented}


# --- The run ----------------------------------------------------------------------------------


def load_cases(which: str, limit: int | None) -> list[dict]:
    """The labelled turns; a limit picks them evenly across the calls."""
    path = _DIR / f"cases_parts_{which}.json"
    cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    if limit and limit < len(cases):
        cases = [cases[i * len(cases) // limit] for i in range(limit)]
    return cases


def _row(case: dict, model: str, run: int, transport: Transport) -> dict:
    call, parts, info = read_new(case, model, transport)
    row = {"id": case["id"], "model": model, "format": "new", "run": run}
    if call.error:
        return {**row, "error": call.error}
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    return {
        **row,
        **P.score(case, parts),
        **info,
        "ms": round(call.ms),
        "tokens_in": call.tokens_in,
        "tokens_out": call.tokens_out,
        "tokens_cached": call.tokens_cached,
        "cost": (call.tokens_in * price_in + call.tokens_out * price_out) / 1e6,
        "truncated": call.truncated,
        "bad_json": call.data is None,
        "output": call.text,
    }


def measure(
    cases: list[dict],
    models: list[str],
    runs: int,
    transport: Transport = call_model,
    on_row: Callable[[list[dict]], None] = lambda rows: None,
) -> list[dict]:
    rows: list[dict] = []
    for run in range(1, runs + 1):
        for case in cases:
            for model in models:
                rows.append(_row(case, model, run, transport))
            on_row(rows)
    return rows


# --- The report -------------------------------------------------------------------------------


def _share(flags: list[bool]) -> float:
    return 100 * sum(flags) / len(flags) if flags else 0.0


def _per_run(rows: list[dict], count: Callable[[dict], int]) -> list[int]:
    totals: dict[int, int] = defaultdict(int)
    for r in rows:
        totals[r["run"]] += count(r)
    return [totals[k] for k in sorted(totals)]


def summary(rows: list[dict], cases: list[dict]) -> dict[str, Any]:
    """The numbers of one model."""
    ok = [r for r in rows if "error" not in r]
    read_today = {c["id"] for c in cases if c["logged"].get("source") in ("llm", "fast_path")}
    times = sorted(r["ms"] for r in ok)
    return {
        "calls": len(rows),
        "failed": len(rows) - len(ok),
        "all_parts": _share([r["ok"] for r in ok]),
        "all_parts_read_today": _share([r["ok"] for r in ok if r["id"] in read_today]),
        "kinds_only": _share([r["kind_ok"] for r in ok]),
        "parts_found": 100 * sum(r["found"] for r in ok) / max(1, sum(r["total"] for r in ok)),
        "reversed_per_run": _per_run(ok, lambda r: bool(r["reversed"])),
        "invented_per_run": _per_run(ok, lambda r: r["invented"]),
        "surplus_per_run": _per_run(ok, lambda r: r["surplus"]),
        "bad_json": sum(r["bad_json"] for r in ok),
        "truncated": sum(r["truncated"] for r in ok),
        "ms_median": statistics.median(times) if times else 0,
        "ms_p90": times[int(0.9 * (len(times) - 1))] if times else 0,
        "tokens_in": statistics.mean(r["tokens_in"] for r in ok) if ok else 0,
        "tokens_out": statistics.mean(r["tokens_out"] for r in ok) if ok else 0,
        "cost_per_turn": statistics.mean(r["cost"] for r in ok) if ok else 0,
        "cost_total": sum(r["cost"] for r in ok),
    }


def report(rows: list[dict], cases: list[dict], details: bool) -> dict[str, Any]:
    print(f"\n{'=' * 78}\nTURN PARTS — {len(cases)} turns\n{'=' * 78}")
    out: dict[str, Any] = {}
    for model in dict.fromkeys(r["model"] for r in rows):
        mine = [r for r in rows if r["model"] == model]
        s = out[model] = summary(mine, cases)
        print(f"\n[{model}]")
        print("".join(f"  {k:<21}{_shown(v)}\n" for k, v in s.items()), end="")
        for error in sorted({r["error"] for r in mine if "error" in r}):
            print(f"  FAILED {error}")
        if details:
            _print_wrong(mine, cases)
    print(f"\ntotal cost: {sum(r.get('cost', 0) for r in rows):.4f} USD")
    return out


def _shown(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.6f}" if 0 < abs(value) < 0.1 else f"{value:.1f}"
    return str(value)


def _print_wrong(rows: list[dict], cases: list[dict]) -> None:
    said = {c["id"]: c["utterance"] for c in cases}
    for r in rows:
        if "error" in r or (r["ok"] and not r["reversed"]):
            continue
        print(f"    XXX {r['id']} #{r['run']} {said[r['id']][:70]!r}")
        print(f"        missing={r['missing']} reversed={r['reversed']}")


def parts_main(args) -> int:
    from agent.eval.run_eval import _bump_rate_limits

    cases = load_cases(args.parts, args.limit)
    models = list(MODELS.values()) if args.model == "all" else [MODELS.get(args.model, args.model)]
    _bump_rate_limits()
    for model in models:
        warm = call_model([{"role": "user", "content": 'Grąžink JSON {"ok": true}'}], model)
        if warm.error:
            print(f"{model} does not answer, nothing was measured: {warm.error}")
            return 2

    def save(rows: list[dict], result: dict | None = None) -> None:
        if args.json:
            body = {"set": args.parts, "models": models, "summary": result, "rows": rows}
            Path(args.json).write_text(json.dumps(body, ensure_ascii=False, indent=1), "utf-8")

    def progress(rows: list[dict]) -> None:
        save(rows)
        print(f"\r{len(rows)}/{len(cases) * len(models) * args.runs}", end="")

    rows = measure(cases, models, args.runs, on_row=progress)
    # The final set stays unseen while the prompt is still being tuned: totals only.
    result = report(rows, cases, details=args.parts != "t43" or args.details)
    save(rows, result)
    if args.json:
        print(f"Report written to {args.json}")
    return 0
