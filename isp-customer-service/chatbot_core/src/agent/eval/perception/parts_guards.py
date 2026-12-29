"""An offline estimate (T44): what three engine guards would do with the recorded readings.

No model is called and the agent is not changed. Each value a recorded parts answer gives (a
catalogue fact, a yes or a no, a goodbye) is taken as the engine would take it, and each guard
says whether it would stop it. "Stopped" is never "lost": the value is asked again or kept as a
heard note (contract 2.4.4).

1. cancel  – a later correction or waiting part of the same turn cancels a value said before it.
             A later value stands: „palauk… veikia“ is an answer.
2. confirm – a value that would register, close or count as solved is asked again unless the
             engine's own word readers hear the same thing in the quoted words, or if it is hedged.
3. topic   – a catalogue fact is an answer only when the question waits for its key and the part
             is about that key's thing; anything else is a heard note. `topic_step` is its
             narrow form: only a value that would take a one-way step is held.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from agent.eval.perception import parts as P

GUARDS = ("cancel", "confirm", "topic")
NARROW = ("cancel", "confirm", "topic_step")

_THINGS = {
    "tv": r"televiz",
    "router": r"r[uo]u?ter|modem",
    "phone": r"telefon",
    "computer": r"kompiuter",
    "internet": r"internet|wi-?\s?fi|\brys|puslap",
}
_ROUTER, _SCREEN = {"router"}, {"phone", "computer", "internet"}
# What a key is about; a key not named here fits any thing.
_KEY_THINGS = {
    "restored": _SCREEN, "wifi_on": _SCREEN, "wifi_network": _SCREEN,
    "device_os": {"phone", "computer"}, "fail_device": {"phone", "computer"},
    "has_computer": {"computer"}, "lights": _ROUTER, "device_present": _ROUTER,
    "power_cable": _ROUTER, "outlet_works": _ROUTER, "rebooted": _ROUTER, "reachable": _ROUTER,
}  # fmt: skip


def _facts(part: P.Part) -> set[str]:
    return {v for v in part.values if "=" in v}


def is_value(part: P.Part) -> bool:
    return bool(_facts(part) or part.values & {"yes", "no"} or "goodbye" in part.kinds)


def action_of(case: dict, part: P.Part) -> str | None:
    """The one-way step the engine would take on this value."""
    question = P._fold(case["context"].get("anchor") or case["agent"])
    if "restored=yes" in part.values:
        return "solved"
    if "fix_wanted=yes" in part.values or ("yes" in part.values and "registr" in question):
        return "register"
    if "goodbye" in part.kinds or ("no" in part.values and "dar kuo" in question):
        return "close"
    return None


def heard_clearly(action: str, part: P.Part) -> bool:
    """The engine's own readers find the same meaning in the caller's words."""
    from agent.perceive import detectors as d
    from agent.resolution import Outcome

    if part.hedged:
        return False
    if action == "solved":
        return d.detect_restored(part.quote) == Outcome.YES
    if action == "register":
        return d.detect_yes_no(part.quote) == Outcome.YES
    return d.detect_farewell(part.quote) or d.detect_yes_no(part.quote) == Outcome.NO


def _expected_keys(case: dict) -> set[str]:
    keys = {v.partition("=")[0] for v in P.answers_of(case).values() if "=" in v}
    keys |= {n.partition(":")[0].strip() for n in (case["context"].get("needs") or "").split(";")}
    return (keys | ({"problem"} if case["context"].get("problem_open") else set())) - {""}


def _on_topic(case: dict, part: P.Part) -> bool:
    keys = {f.partition("=")[0] for f in _facts(part)}
    if not keys:
        return True  # a bare yes or no answers whatever was asked
    if not keys & _expected_keys(case) and not ("done" in part.kinds and P._step_open(case)):
        return False
    named = {t for t, pattern in _THINGS.items() if re.search(pattern, P._fold(part.about or ""))}
    fits = [_KEY_THINGS.get(k) for k in keys]
    return not named or any(f is None or f & named for f in fits)


def stopped_by(case: dict, parts: list[P.Part], index: int) -> set[str]:
    part, out = parts[index], set()
    if any(p.kinds & {"correction", "waiting"} for p in parts[index + 1 :]):
        out.add("cancel")
    action = action_of(case, part)
    if action and not heard_clearly(action, part):
        out.add("confirm")
    if not _on_topic(case, part):
        out |= {"topic", "topic_step"} if action else {"topic"}
    return out


def verdict(case: dict, parts: list[P.Part], part: P.Part) -> str:
    """right: a label has it; reversed: the caller meant the opposite; else unlabelled."""
    if part.values & set(P.reversed_values(case, parts)):
        return "reversed"
    known = case["expect"]["parts"] + case["expect"]["optional"]
    said, step_open = case["utterance"], P._step_open(case)
    return "right" if any(P.matches(g, part, said, step_open) for g in known) else "unlabelled"


def values_of(case: dict, parts: list[P.Part]) -> list[dict]:
    """Every value of one reading, with its verdict and the guards that stop it. A value whose
    quote the caller did not say is dropped before the engine sees it."""
    out = []
    for i, part in enumerate(parts):
        if not is_value(part) or P.quote_span(case["utterance"], part.quote) is None:
            continue
        out.append(
            {
                "id": case["id"],
                "value": "+".join(sorted(_facts(part) or part.values)),
                "quote": part.quote,
                "verdict": verdict(case, parts, part),
                "action": action_of(case, part),
                "stopped": stopped_by(case, parts, i),
            }
        )
    return out


def tally(values: list[dict], guards: tuple[str, ...]) -> dict[str, int]:
    """Values by verdict, stopped of all; and the one-way steps, one per turn and step."""
    out = {}
    for name in ("reversed", "unlabelled", "right"):
        mine = [v for v in values if v["verdict"] == name]
        out[name] = len(mine)
        out[f"{name}_stopped"] = sum(bool(v["stopped"] & set(guards)) for v in mine)
    steps: dict[tuple, list[dict]] = {}
    for v in values:
        if v["action"]:
            steps.setdefault((v["id"], v["action"]), []).append(v)
    right = [vs for vs in steps.values() if any(v["verdict"] == "right" for v in vs)]
    wrong = [vs for vs in steps.values() if all(v["verdict"] != "right" for v in vs)]
    for name, group in (("wrong_steps", wrong), ("right_steps", right)):
        out[name] = len(group)
        out[f"{name}_stopped"] = sum(all(v["stopped"] & set(guards) for v in vs) for vs in group)
    return out


def guards_main(files: list[str]) -> int:
    """Print the estimate for recorded reports of `--parts … --json`."""
    from agent.eval.perception import parts_run as R
    from services.llm.client import extract_json_from_response

    catalogue, problems = R._catalogue(), set(R._problems())
    for name in files:
        report = json.loads(Path(name).read_text(encoding="utf-8"))
        cases = {c["id"]: c for c in R.load_cases(report["set"], None)}
        rows = [
            r for r in report["rows"]
            if r["format"] == "new" and "error" not in r and "gemma" in r["model"]
        ]  # fmt: skip
        if not rows:
            print(f"\n{Path(name).name}: no parts answers of gemma in it")
            continue
        runs = sorted({r["run"] for r in rows})
        seen: Counter = Counter()
        by_run: dict[int, list[dict]] = {run: [] for run in runs}
        for r in rows:
            case = cases[r["id"]]
            data = None if r["bad_json"] else extract_json_from_response(r["output"])
            parts = P.parse_parts(data, P.answers_of(case), catalogue, problems)
            for v in values_of(case, parts):
                by_run[r["run"]].append(v)
                stops = ",".join(g for g in GUARDS if g in v["stopped"]) or "-"
                seen[v["id"], v["verdict"], v["action"] or "", stops, v["value"], v["quote"]] += 1
        print(f"\n{report['set']} · {len(runs)} run(s) · {Path(name).name}")
        for guards in ((), *((g,) for g in (*GUARDS, "topic_step")), GUARDS, NARROW):
            totals = [tally(by_run[run], guards) for run in runs]
            print(f"  [{' + '.join(guards) or 'no guard'}]")
            print("   ", {k: [t[k] for t in totals] for k in totals[0]})
        for (cid, said, action, stops, value, quote), n in sorted(seen.items()):
            if said != "right" or stops != "-":
                print(f"    {cid} x{n} {said:<10} {action:<8} {stops:<20} {value} | {quote}")
    return 0
