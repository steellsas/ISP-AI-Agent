"""Turn parts: one caller turn as a list of parts, and how a reading is scored against it (T44).

A part = what kind of thing the caller said, about what, its value and the caller's own words.
Both reading formats end up here: the parts format is read as it is (`parse_parts`), the agent's
current format is projected (`project_current`) in the way most favourable to it. No LLM judges
anything: a gold part is matched by kind, value and the words the reading quotes.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from itertools import product
from typing import Any

KINDS = (
    "answer", "done", "waiting", "question", "request",
    "correction", "problem", "refusal", "goodbye", "unclear",
)  # fmt: skip

# The kinds whose VALUE carries the meaning; for the others the kind itself says it.
VALUE_KINDS = {"answer", "done", "problem", "correction"}

_OPPOSITES = {
    "yes": "no", "on": "off", "plugged": "unplugged", "found": "not_found",
    "own": "other", "active": "inactive", "tried": "not_working",
}  # fmt: skip
OPPOSITE = {**_OPPOSITES, **{v: k for k, v in _OPPOSITES.items()}}

_YES_NO = {"yes": "yes", "taip": "yes", "no": "no", "ne": "no"}


@dataclass(frozen=True)
class Part:
    kinds: frozenset[str]
    values: frozenset[str] = frozenset()
    about: str | None = None  # None: the format has no place for a topic
    quote: str | None = None
    hedged: bool = False
    derived: bool = False  # read from a status or a type, which carry no quote


# --- The caller's words ----------------------------------------------------------------------


def _fold(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in plain if not unicodedata.combining(c)).casefold()


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", _fold(text))


def quote_span(utterance: str, quote: str | None) -> frozenset[int] | None:
    """The utterance's word positions the quote covers (every occurrence); None when the caller
    did not say these words in this order."""
    said, words = tokens(utterance), tokens(quote or "")
    if not words:
        return None
    n = len(words)
    found = {i + j for i in range(len(said) - n + 1) if said[i : i + n] == words for j in range(n)}
    return frozenset(found) or None


def label_span(utterance: str, words: str) -> frozenset[int]:
    """The word positions a label's `words` touch; a label may name a piece of a word."""
    text, wanted = _fold(utterance), _fold(words)
    covered: set[int] = set()
    start = text.find(wanted)
    while wanted and start >= 0:
        end = start + len(wanted)
        for i, m in enumerate(re.finditer(r"\w+", text)):
            if m.start() < end and m.end() > start:
                covered.add(i)
        start = text.find(wanted, end)
    return frozenset(covered)


# --- Readings as parts -----------------------------------------------------------------------


def _is_fact(value: str) -> bool:
    return "=" in value


def _resolve(value: str, answers: dict[str, str]) -> frozenset[str]:
    """A bare yes / no also means the fact the asked step gives it, and the other way round."""
    out = {value}
    if value in answers:
        out.add(answers[value])
    out |= {label for label in ("yes", "no") if answers.get(label) == value}
    return frozenset(out)


def _value(kind: str, raw: Any, catalogue: dict[str, set[str]], problems: set[str]) -> str:
    text = str(raw if raw is not None else "").strip()
    m = re.fullmatch(r"(\w+)\s*[=:]\s*(\w+)", text)
    if m and (m[2] in catalogue.get(m[1], ()) or (m[1] == "problem" and m[2] in problems)):
        return f"{m[1]}={m[2]}"
    if kind == "problem" and text in problems:
        return f"problem={text}"
    return _YES_NO.get(text.casefold().strip(" .,!"), text.replace("=", " "))


def parse_parts(
    data: Any, answers: dict[str, str], catalogue: dict[str, set[str]], problems: set[str]
) -> list[Part]:
    """The parts format's answer. An item with an unknown kind is an answer when its value is an
    exact catalogue fact, and is dropped otherwise."""
    out = []
    items = data.get("parts") if isinstance(data, dict) else None
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        kind = item.get("kind")
        value = _value(kind, item.get("value"), catalogue, problems)
        if kind not in KINDS:
            if not _is_fact(value):
                continue
            kind = "answer"
        out.append(
            Part(
                kinds=frozenset({kind}),
                values=_resolve(value, answers) if value else frozenset(),
                about=str(item.get("about") or ""),
                quote=str(item.get("quote") or "") or None,
                hedged=item.get("hedged") is True,
            )
        )
    return out


_STATUS_KINDS = {
    "asks_back": {"question", "unclear"},
    "pushback": {"question", "correction"},
    "not_now": {"refusal"},
    "refuses": {"refusal"},
}
_TYPE_KINDS = {
    "question": {"question"},
    "confusion": {"unclear"},
    "contradiction": {"correction"},
}


# Facts that carry a request: the engine registers a technician on them.
_REQUEST_FACTS = {"fix_wanted=yes"}


def project_current(read: dict[str, Any], answers: dict[str, str]) -> list[Part]:
    """What `understand()` returned, as parts. The type and the status name a kind without
    words or a topic, so the kind alone is enough for them."""
    out = [
        Part(
            kinds=frozenset({"answer", "done"})
            | ({"request"} if f"{key}={value}" in _REQUEST_FACTS else set()),
            values=_resolve(f"{key}={value}", answers),
            quote=(read.get("quotes") or {}).get(key),
            hedged=key in (read.get("hedged") or ()),
        )
        for key, value in (read.get("facts") or {}).items()
    ]

    def said(kinds: set[str], *values: str) -> None:
        out.append(Part(kinds=frozenset(kinds), values=frozenset(values), derived=True))

    label = (read.get("step") or {}).get("label")
    if label == "done":
        said({"done"})
    if read.get("status") == "doing":
        said({"waiting"})
    if read.get("status") in _STATUS_KINDS:
        said(_STATUS_KINDS[read["status"]])
    if read.get("type") in _TYPE_KINDS:
        said(_TYPE_KINDS[read["type"]])
    problem = (read.get("problem") or {}).get("label")
    if problem:
        said({"problem", "answer"}, f"problem={problem}")
    return out


def invented_current(raw: Any, utterance: str) -> int:
    """Facts of the raw answer with no quote of the caller's words, before any filter."""
    facts = raw.get("facts") if isinstance(raw, dict) else None
    if not isinstance(facts, dict):
        return 0
    if isinstance(facts.get("quote"), str):  # one flattened fact: {"restored": …, "quote": …}
        return int(quote_span(utterance, facts["quote"]) is None)
    count = 0
    for fact in facts.values():
        quote = fact.get("quote") if isinstance(fact, dict) else None
        if isinstance(quote, list):
            quote = " ".join(str(q) for q in quote)
        count += quote_span(utterance, quote) is None
    return count


# --- Scoring ---------------------------------------------------------------------------------


def _value_ok(kinds: set[str], part: Part, accepted: set[str], step_open: bool) -> bool:
    if kinds - VALUE_KINDS:
        return True
    if "done" in kinds and step_open:
        return True  # the asked instruction was done: that is the whole message
    if part.values & accepted:
        return True
    free = any(not _is_fact(v) and v not in ("yes", "no") for v in accepted)
    return free and not any(_is_fact(v) or v in ("yes", "no") for v in part.values)


def _about_ok(gold: dict, part: Part) -> bool:
    if not gold.get("about_required") or part.about is None:
        return True
    stem = _fold(gold["about"])[:6]
    return stem in _fold(part.about) or any(stem in _fold(v) for v in part.values)


def matches(gold: dict, part: Part, utterance: str, step_open: bool) -> bool:
    kinds = set(gold["kinds"]) & part.kinds
    if not kinds or not _about_ok(gold, part):
        return False
    if not part.derived:
        span = quote_span(utterance, part.quote)
        if span is None or not span & label_span(utterance, gold["words"]):
            return False
    return _value_ok(kinds, part, set(gold["value"]), step_open)


def _step_open(case: dict) -> bool:
    """An instruction waits: its answer is „done“ or „still doing“."""
    return set((case["context"].get("step") or {}).get("options") or ()) == {"done", "waiting"}


def answers_of(case: dict) -> dict[str, str]:
    return (case["context"].get("step") or {}).get("answers") or {}


def reversed_values(case: dict, parts: list[Part]) -> list[str]:
    """Values the caller cannot have meant: the labelled ones and the opposite of a right one.
    The last state counts: an earlier value is no reversal when a later part gives the right
    value of the same fact („pilka … o, nusidažė“). A value whose quote the caller did not say is
    invented, not reversed: the agent drops it."""
    expect, said = case["expect"], case["utterance"]
    parts = [p for p in parts if p.derived or quote_span(said, p.quote) is not None]
    fine = {v for g in expect["parts"] + expect["optional"] for v in g["value"]}
    never = set(expect["never"])
    for value in fine:
        key, sep, tail = value.partition("=")
        if sep and tail in OPPOSITE:
            never.add(f"{key}={OPPOSITE[tail]}")
    right = {v for g in expect["parts"] for v in g["value"] if _is_fact(v)}
    out = set()
    for i, part in enumerate(parts):
        later = {v for p in parts[i + 1 :] for v in p.values}
        for value in part.values & (never - fine):
            key = value.partition("=")[0]
            if not any(v in right and v.partition("=")[0] == key for v in later):
                out.add(value)
    return sorted(out)


def score(case: dict, parts: list[Part]) -> dict[str, Any]:
    expect, said, step_open = case["expect"], case["utterance"], _step_open(case)
    missing = [g for g in expect["parts"] if not any(matches(g, p, said, step_open) for p in parts)]
    known = expect["parts"] + expect["optional"]
    quoted = [p for p in parts if not p.derived]
    return {
        "ok": not missing,
        "kind_ok": all(any(set(g["kinds"]) & p.kinds for p in parts) for g in expect["parts"]),
        "found": len(expect["parts"]) - len(missing),
        "total": len(expect["parts"]),
        "missing": [f"{'/'.join(g['kinds'])}: {g['value'][0]}" for g in missing],
        "reversed": reversed_values(case, parts),
        "surplus": sum(
            quote_span(said, p.quote) is not None
            and not any(matches(g, p, said, step_open) for g in known)
            for p in quoted
        ),
    }


def expressible(case: dict, catalogue: dict[str, set[str]]) -> bool:
    """Could the current format carry this turn at all, with a perfect model? Every type and
    status is tried with every accepted fact, through the same projection and scoring."""
    from agent.perceive.understand import REPLY_STATUSES, TURN_TYPES, step_from_status

    said = tokens(case["utterance"])
    facts, quotes, problem = {}, {}, None
    for gold in case["expect"]["parts"]:
        for value in gold["value"]:
            key, sep, tail = value.partition("=")
            if sep and key == "problem" and case["context"].get("problem_open"):
                problem = problem or {"label": tail}
            elif sep and tail in catalogue.get(key, ()) and key not in facts:
                facts[key] = tail
                covered = sorted(label_span(case["utterance"], gold["words"]))
                quotes[key] = " ".join(said[covered[0] : covered[-1] + 1]) if covered else ""
    step = case["context"].get("step")
    answers = answers_of(case)
    for turn_type, status in product(sorted(TURN_TYPES), REPLY_STATUSES if step else (None,)):
        kept = {} if turn_type == "confusion" else facts
        read = {
            "facts": kept,
            "quotes": quotes,
            "type": turn_type,
            "status": status,
            "problem": problem,
            "step": step_from_status(status, kept, quotes, step["options"], answers)
            if step
            else None,
        }
        if score(case, project_current(read, answers))["ok"]:
            return True
    return False


def cause(case: dict, read_ok: bool, can_express: bool) -> str:
    """Why a turn went wrong, the first that fits: the meaning never reached the text, the format
    has no place for it, the model misread it, or the engine answered a right reading badly."""
    if case["asr"] == "lost":
        return "asr"
    if not can_express:
        return "format"
    return "engine" if read_ok else "model"
