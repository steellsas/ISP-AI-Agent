"""The turn-parts reading (D-32): one caller turn as a list of parts.

One small-model JSON call per caller turn, like `understand.py`, but the model names EVERY thing
the caller said: what kind of thing it is, about what, its value and the caller's own words. The
code checks each part's words, keeps the values the caller did not take back, and gives the
engine the reading in the shape it already takes (`read` returns what `understand` returns, plus
the parts themselves).

It is a SENSOR: it never touches state, and None on any failure leaves the turn to the engine's
own word readers.
"""

from __future__ import annotations

import logging
import os
import re
import unicodedata
from typing import Any

from pydantic import BaseModel

from ..contract import limits

logger = logging.getLogger(__name__)

KINDS = (
    "answer", "done", "waiting", "question", "request",
    "correction", "problem", "refusal", "goodbye", "unclear",
)  # fmt: skip

_YES_NO = {"yes": "yes", "taip": "yes", "no": "no", "ne": "no"}
# The kinds that may state a catalogue fact; a question, a goodbye or a „palaukit" states none.
_STATES_FACTS = ("answer", "done", "correction", "problem", "refusal", "request")
# A later part of these kinds takes back a value said before it, unless a value follows.
_TAKES_BACK = ("correction", "waiting")
# How sure an unhedged problem is that the engine's own words do not confirm: the engine asks
# („Ar gerai suprantu – …?"); the parts format carries no confidence of the model's own.
_PROBLEM_TO_CONFIRM = 0.6
_PROBLEM_DOUBTED = 0.3


def enabled() -> bool:
    """`TURN_READING=parts` (default) or `status`: the reader `understand.py`."""
    return os.getenv("TURN_READING", "parts").strip().lower() != "status"


class Part(BaseModel):
    """One thing the caller said."""

    kind: str
    about: str = ""
    # „key=value" of the fact catalogue, „problem=<type>", „yes" / „no", or a few free words.
    value: str = ""
    quote: str = ""
    hedged: bool = False

    @property
    def fact(self) -> tuple[str, str] | None:
        key, sep, value = self.value.partition("=")
        return (key, value) if sep else None


# --- The caller's words ----------------------------------------------------------------------


def fold(text: str | None) -> str:
    plain = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in plain if not unicodedata.combining(c)).casefold()


def tokens(text: str | None) -> list[str]:
    return re.findall(r"\w+", fold(text))


def quote_span(utterance: str, quote: str | None) -> frozenset[int] | None:
    """The utterance's word positions the quote covers (every occurrence); None when the caller
    did not say these words in this order."""
    said, words = tokens(utterance), tokens(quote)
    if not words:
        return None
    n = len(words)
    found = {i + j for i in range(len(said) - n + 1) if said[i : i + n] == words for j in range(n)}
    return frozenset(found) or None


def own_words(utterance: str, quote: str) -> str | None:
    """The piece of the utterance the quote stands for, as the caller said it; None when they
    did not say it."""
    span = quote_span(utterance, quote)
    if span is None:
        return None
    words = list(re.finditer(r"\w+", utterance))
    first = min(span)
    if len(words) != len(tokens(utterance)):
        return quote.strip()
    return utterance[words[first].start() : words[first + len(tokens(quote)) - 1].end()]


# --- The model's answer as parts -------------------------------------------------------------


def _value(kind: Any, raw: Any, catalogue: dict[str, set[str]], problems: set[str]) -> str:
    text = str(raw if raw is not None else "").strip()
    m = re.fullmatch(r"(\w+)\s*[=:]\s*(\w+)", text)
    if m and (m[2] in catalogue.get(m[1], ()) or (m[1] == "problem" and m[2] in problems)):
        return f"{m[1]}={m[2]}"
    if kind == "problem" and text in problems:
        return f"problem={text}"
    return _YES_NO.get(text.casefold().strip(" .,!"), text.replace("=", " "))


def parse(data: Any, catalogue: dict[str, set[str]], problems: set[str]) -> list[Part]:
    """The answer's parts, before their words are checked. An item with an unknown kind is an
    answer when its value is an exact catalogue fact, and is dropped otherwise."""
    out = []
    items = data.get("parts") if isinstance(data, dict) else None
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        kind = item.get("kind")
        value = _value(kind, item.get("value"), catalogue, problems)
        if kind not in KINDS:
            if "=" not in value:
                continue
            kind = "answer"
        out.append(
            Part(
                kind=kind,
                about=str(item.get("about") or ""),
                value=value,
                quote=str(item.get("quote") or ""),
                hedged=item.get("hedged") is True,
            )
        )
    return out


def grounded(parts: list[Part], utterance: str) -> list[Part]:
    """The parts whose words the caller really said, each with those words as said."""
    out = []
    for part in parts:
        words = own_words(utterance, part.quote)
        if words is not None:
            out.append(part.model_copy(update={"quote": words}))
    return out


# --- What the engine reads -------------------------------------------------------------------


def _fact_of(part: Part, answers: dict[str, str]) -> tuple[str, str] | None:
    """The catalogue fact a part states; a bare yes / no states the fact the asked step gives."""
    if part.kind not in _STATES_FACTS:
        return None
    if part.value in ("yes", "no"):
        key, sep, value = answers.get(part.value, "").partition("=")
        return (key, value) if sep and part.kind != "problem" else None
    fact = part.fact
    return fact if fact is not None and fact[0] != "problem" else None


def _is_value(part: Part, answers: dict[str, str]) -> bool:
    """A bare „ne" that corrects („ai ne") only takes back: it is a value when the asked step
    has a fact for it."""
    if part.kind not in _STATES_FACTS:
        return False
    if part.value in ("yes", "no"):
        return part.kind != "correction" or part.value in answers
    return part.fact is not None


def _split(parts: list[Part], answers: dict[str, str]) -> tuple[list[Part], list[Part]]:
    """(the parts that stand, the values the caller took back): a value followed by a correction
    or a waiting part and by no later value is taken back."""
    stand, taken = [], []
    for i, part in enumerate(parts):
        later = parts[i + 1 :]
        last = max((j for j, p in enumerate(later) if p.kind in _TAKES_BACK), default=None)
        replaced = last is not None and any(_is_value(p, answers) for p in later[last:])
        back = _is_value(part, answers) and last is not None and not replaced
        (taken if back else stand).append(part)
    return stand, taken


def _status(parts: list[Part], answers: dict[str, str], instruct: bool) -> tuple[str, bool]:
    """(what the caller did with the asked step, whether a part answers it outright)."""
    from .detectors import detect_cannot_now

    kinds = [p.kind for p in parts]
    facts = {f"{k}={v}" for k, v in filter(None, (_fact_of(p, answers) for p in parts))}
    if instruct:
        said_done = any(
            p.kind == "done" or (p.kind == "answer" and p.value == "yes") for p in parts
        )
        denied = any(p.kind in ("answer", "correction") and p.value == "no" for p in parts)
        if said_done and not denied:
            return "answered", True
    elif facts & set(answers.values()) or any(
        p.kind in ("answer", "done", "correction") and p.value in ("yes", "no") for p in parts
    ):
        return "answered", True
    if "refusal" in kinds:
        refused = next(p for p in parts if p.kind == "refusal")
        away = detect_cannot_now(refused.quote) or refused.value == "reachable=no"
        return ("not_now" if away else "refuses"), False
    if "question" in kinds or "unclear" in kinds:
        return "asks_back", False
    if "waiting" in kinds:
        return "doing", False
    if "answer" in kinds or "done" in kinds:
        return "answered", False
    return "off_topic", False


def _step(
    status: str,
    outright: bool,
    parts: list[Part],
    facts: dict[str, str],
    quotes: dict[str, str],
    options: dict[str, str],
    answers: dict[str, str],
) -> dict[str, Any] | None:
    from .understand import step_from_status

    if status == "answered" and not outright:
        # They said something about it that is none of the step's answers: no value comes from
        # it, and the engine's own word readers still read the sentence.
        return {
            "label": "unclear",
            "is_answer": True,
            "internally_inconsistent": False,
            "confidence": 1.0,
        }
    step = step_from_status(status, facts, quotes, options, answers)
    if status == "answered" and step and step["label"] == "unclear":
        said = next((p.value for p in reversed(parts) if p.value in ("yes", "no")), None)
        if said in options:
            # A yes / no no fact stands for: the model alone read it, so the engine confirms it.
            return {**step, "label": said, "is_answer": True, "confidence": 0.6}
    return step


def understood(facts: dict[str, str]) -> str:
    """What was understood, in the facts' own prepared words; empty when no fact was taken."""
    from ..fact_catalog import said_back

    return ", ".join(filter(None, (said_back(k, v) for k, v in facts.items())))


def _problem(parts: list[Part]) -> dict[str, Any] | None:
    from .nlu import classify_problem

    said = [p for p in parts if p.fact and p.fact[0] == "problem"]
    if not said:
        return None
    part = said[0]
    label = part.fact[1] if part.fact else None
    if part.hedged:
        confidence = _PROBLEM_DOUBTED
    elif classify_problem(part.quote) == label:
        confidence = 1.0
    else:
        confidence = _PROBLEM_TO_CONFIRM
    return {"label": label, "confidence": confidence}


def _ticket(parts: list[Part]) -> dict[str, Any] | None:
    """The contact dialogue's answer, as `understand` gives it."""
    for kind in ("answer", "question", "refusal"):
        part = next((p for p in parts if p.kind == kind), None)
        if part is not None:
            return {"type": kind, "value": part.quote[:80] if kind == "answer" else None}
    return {"type": "other", "value": None}


def project(
    parts: list[Part],
    *,
    step_options: dict[str, str] | None = None,
    step_answers: dict[str, str] | None = None,
    ticket_stage: str | None = None,
    problem_open: bool = False,
) -> dict[str, Any]:
    """The parts in the shape the engine reads. What no field takes stays in `parts`."""
    answers = step_answers or {}
    stand, taken = _split(parts, answers)
    facts: dict[str, str] = {}
    quotes: dict[str, str] = {}
    hedged: set[str] = set()
    for part in stand:
        fact = _fact_of(part, answers)
        if fact is None:
            continue
        key, value = fact
        facts[key] = value
        quotes[key] = part.quote[:120]
        (hedged.add if part.hedged else hedged.discard)(key)
    kinds = {p.kind for p in parts}
    turn_type = "answer"
    if "question" in kinds:
        turn_type = "question"
    elif kinds == {"unclear"}:
        turn_type = "confusion"
    elif "correction" in kinds:
        turn_type = "contradiction"
    status = step = None
    if step_options:
        instruct = set(step_options) == {"done", "waiting"}
        status, outright = _status(stand, answers, instruct)
        step = _step(status, outright, stand, facts, quotes, step_options, answers)
    cancelled = {f[0]: f[1] for f in (_fact_of(p, answers) for p in taken) if f is not None}
    return {
        "facts": facts,
        "quotes": quotes,
        "knowledge": None,
        "ticket": _ticket(stand) if ticket_stage else None,
        "problem": _problem(stand) if problem_open else None,
        "type": turn_type,
        "understood": understood(facts),
        "confusion": "; ".join(p.quote for p in parts if p.kind == "unclear")[:200]
        if turn_type == "confusion"
        else "",
        "confidence": 1.0,
        "step": step,
        "status": status,
        "hedged": sorted(hedged),
        "parts": [p.model_dump() for p in parts],
        "cancelled": {k: v for k, v in cancelled.items() if k not in facts},
        "taken_back": bool(taken),
    }


# --- The call --------------------------------------------------------------------------------


def messages(
    utterance: str,
    *,
    anchor: str,
    needs: str,
    ledger_summary: str,
    history_tail: list[dict[str, str]] | None,
    allowed_map: dict[str, set[str]],
    step_options: dict[str, str] | None,
    problems: dict[str, str],
) -> list[dict[str, str]]:
    from ..fact_catalog import fact_line
    from ..prompts import load_node_prompt
    from .understand import _knowledge_map, _may_ask

    step = ""
    if step_options:
        step = "ŽINGSNIS LAUKIA VIENO IŠ ŠIŲ ATSAKYMŲ:\n" + "\n".join(
            f'    - "{k}": {v}' for k, v in step_options.items()
        )
    knows = _may_ask(utterance)
    rules = ""
    if knows:
        rules = load_node_prompt("sensors/knowledge_route").replace(
            "<<documents>>", _knowledge_map()[0]
        )
    fill = {
        "anchor": anchor,
        "needs": needs,
        "ledger": ledger_summary or "(nieko)",
        "step": step,
        "extra_json": ', "knowledge": int|null' if knows else "",
        "allowed": "\n".join(fact_line(k, v) for k, v in sorted(allowed_map.items())),
        "problems": "\n".join(f"    - problem={k}: {v}" for k, v in problems.items()),
        "extra_example": ', "knowledge": null' if knows else "",
        "extra_rules": rules,
    }
    system = load_node_prompt("sensors/turn_parts")
    for token, text in fill.items():
        system = system.replace(f"<<{token}>>", text)
    out = [{"role": "system", "content": system.strip()}]
    for m in (history_tail or [])[-limits.get("understand_history_messages") :]:
        if m.get("content"):
            role = "assistant" if m.get("role") == "assistant" else "user"
            out.append({"role": role, "content": m["content"][:200]})
    return [*out, {"role": "user", "content": utterance[:400]}]


def read(
    utterance: str,
    *,
    anchor: str,
    needs: str,
    ledger_summary: str,
    history_tail: list[dict[str, str]] | None = None,
    model: str | None = None,
    allowed_extra: dict[str, set[str]] | None = None,
    step_options: dict[str, str] | None = None,
    ticket_stage: str | None = None,
    problem_options: dict[str, str] | None = None,
    step_answers: dict[str, str] | None = None,
) -> dict[str, Any] | None:
    """Read one caller turn into parts. None on any failure → the engine's word readers."""
    from ..intents import problem_catalog_options
    from .understand import _knowledge_map, _merged_allowed, perception_model

    if not utterance or not utterance.strip():
        return None
    allowed_map = _merged_allowed(allowed_extra)
    problems = problem_catalog_options()
    try:
        from src.services.llm.client import llm_json_completion

        data = llm_json_completion(
            messages=messages(
                utterance,
                anchor=anchor,
                needs=needs,
                ledger_summary=ledger_summary,
                history_tail=history_tail,
                allowed_map=allowed_map,
                step_options=step_options,
                problems=problems,
            ),
            model=perception_model(model),
            role="perception",
            temperature=limits.get("perception_temperature"),
            max_tokens=limits.get("parts_max_tokens"),
        )
        if not isinstance(data, dict) or not isinstance(data.get("parts"), list):
            return None
        said = parse(data, allowed_map, set(problems))
        kept = grounded(said, utterance)
        out = project(
            kept,
            step_options=step_options,
            step_answers=step_answers,
            ticket_stage=ticket_stage,
            problem_open=bool(problem_options),
        )
        out["dropped"] = [p.model_dump() for p in said if own_words(utterance, p.quote) is None]
        sources = _knowledge_map()[1]
        picked = str(data.get("knowledge") or "")
        if picked.isdigit() and 1 <= int(picked) <= len(sources):
            out["knowledge"] = sources[int(picked) - 1]
        return out
    except Exception as e:  # any failure -> the deterministic readers
        logger.warning(f"turn parts pass failed: {e}")
        return None
