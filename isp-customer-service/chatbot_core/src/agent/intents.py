"""Call intents — what the caller wants, and what the agent does about it (D-11).

`knowledge/intents.yaml` declares each intent: how it is recognised (trigger words, then
an LLM pick from the descriptions), and its POLICY — solve the fault, register a ticket of
a type, answer from data, say it is not ours, or just talk. Code enforces the behaviour
per policy; the file decides which intent gets which."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

_INTENTS_PATH = Path(__file__).parent / "knowledge" / "intents.yaml"


@lru_cache(maxsize=1)
def _catalog() -> dict[str, Any]:
    """The intents catalog (knowledge/intents.yaml `intents:`)."""
    from .contract.loader import read_yaml

    data = read_yaml(_INTENTS_PATH) or {}
    intents = data.get("intents") if isinstance(data, dict) else None
    return intents if isinstance(intents, dict) else {}


def reload() -> None:
    _catalog.cache_clear()


def classify_purpose(text: str | None) -> str | None:
    """The caller's intent from the utterance, using the catalog's triggers.
    Order matters (a specific problem before a broader one), which YAML preserves.
    Returns None when nothing matches, so the caller can fall back to its own table."""
    if not text:
        return None
    from .contract.locale import vocab

    low = f" {text.lower()} "
    problems = _catalog()
    if not isinstance(problems, dict):
        return None
    matched = [
        str(problem)
        for problem, spec in problems.items()
        if any(
            str(trig).lower() in low
            for trig in (
                vocab((spec or {}).get("triggers_vocab"))
                if (spec or {}).get("triggers_vocab")
                else ()
            )
        )
    ]
    if not matched:
        return None
    return _depended_on_first(matched, low) or matched[0]


def _depended_on_first(matched: list[str], low: str) -> str | None:
    """Two services named together, one riding on the other ("internetas, televizija,
    niekas neveikia"): the problem is the service the other depends on (D-10) — the TV
    comes back once the internet does. Only when that service is NAMED, not when a
    looser trigger of its type happens to match."""
    from .contract.locale import vocab
    from .services import depended_on

    first = intent_service(matched[0])
    base = depended_on(first)
    if not base:
        return None
    named = base == "internet" and any(m in low for m in vocab("service_mentions_internet"))
    if not named:
        return None
    return next((m for m in matched if intent_service(m) == base), None)


def intent_service(problem: str | None) -> str | None:
    """The service a complaint is about (knowledge/intents.yaml `service`), or None."""
    return problem_entry(problem).get("service") or None


def problem_entry(problem: str | None) -> dict[str, Any]:
    """The intent-catalog entry (knowledge/intents.yaml) for a PROBLEM type."""
    if not problem:
        return {}
    entry = (_catalog() or {}).get(problem)
    return entry if isinstance(entry, dict) else {}


def is_known_problem(problem: str | None) -> bool:
    """The label names a problem type in the catalog (a model's own label does not)."""
    return bool(problem_entry(problem))


def intent_for_ticket_type(ticket_type: str | None) -> str | None:
    """The intent a ticket type registers (billing_request → billing), or None."""
    for name, entry in (_catalog() or {}).items():
        if isinstance(entry, dict) and ticket_type and entry.get("ticket_type") == ticket_type:
            return name
    return None


BOUNDARY_POLICIES = frozenset({"not_ours", "chat"})


def problem_policy(problem: str | None) -> str:
    """The competence policy for a problem type: solve (default) | register | answer |
    not_ours | chat. Files declare WHAT the agent solves; code only enforces the
    behaviour per policy."""
    v = problem_entry(problem).get("policy")
    return str(v) if v in ("solve", "register", "answer", "not_ours", "chat") else "solve"


def problem_boundary_reply(problem: str | None) -> str | None:
    """The scripted boundary reply for a not_ours / chat type."""
    from .contract.locale import maybe_phrase

    return maybe_phrase(problem_entry(problem).get("boundary_reply_key"))


def problem_confirm_question(problem: str | None) -> str | None:
    """The explicit-confirmation question for a medium-confidence LLM guess."""
    from .contract.locale import maybe_phrase

    return maybe_phrase(problem_entry(problem).get("confirm_question_key"))


def problem_catalog_options() -> dict[str, str]:
    """{type: meaning} for the L2 LLM classifier — each entry's `description`
    plus a couple of the locale's example phrasings. Only entries WITH a
    description participate (a triggers-only entry stays L1-only)."""
    from .contract.locale import examples

    out: dict[str, str] = {}
    for name, entry in (_catalog() or {}).items():
        if not isinstance(entry, dict):
            continue
        desc = entry.get("description")
        if not desc:
            continue
        key = entry.get("examples_key")
        samples = [ln for ln in examples(key).splitlines() if ln.strip()][:2] if key else []
        out[str(name)] = str(desc) + (f" (e.g.: {'; '.join(samples)})" if samples else "")
    return out


# --- services: the choice „Kas neveikia — internetas ar televizija?" -------------------------


def services() -> list[str]:
    """The services the agent solves faults of, in catalog order (`service` of the `solve`
    types). A new service is a catalog entry, its triggers and its word in the phrases."""
    out: list[str] = []
    for entry in (_catalog() or {}).values():
        if not isinstance(entry, dict) or problem_policy_of(entry) != "solve":
            continue
        service = entry.get("service")
        if service and service not in out:
            out.append(str(service))
    return out


def problem_policy_of(entry: dict[str, Any]) -> str:
    v = entry.get("policy")
    return str(v) if v in ("solve", "register", "answer", "not_ours", "chat") else "solve"


def service_problem(service: str | None) -> str | None:
    """The problem type taken when the caller names only the service: the entry marked
    `service_default`, else the service's first `solve` type."""
    first = None
    for name, entry in (_catalog() or {}).items():
        if not isinstance(entry, dict) or entry.get("service") != service:
            continue
        if problem_policy_of(entry) != "solve":
            continue
        if entry.get("service_default"):
            return str(name)
        first = first or str(name)
    return first


def services_named(text: str | None) -> list[str]:
    """The services whose fault triggers occur in the words, in catalog order („ir internetas,
    ir televizija" names both)."""
    if not text:
        return []
    from .contract.locale import vocab

    low = f" {text.lower()} "
    named: list[str] = []
    for entry in (_catalog() or {}).values():
        if not isinstance(entry, dict) or problem_policy_of(entry) != "solve":
            continue
        service = entry.get("service")
        trig = entry.get("triggers_vocab")
        if not service or not trig or service in named:
            continue
        if any(str(t).lower() in low for t in vocab(trig)):
            named.append(str(service))
    return [s for s in services() if s in named]


def service_word(service: str | None) -> str:
    """The caller's word for a service (`problem.service.<service>` in the phrases)."""
    from .contract.locale import maybe_phrase

    return maybe_phrase(f"problem.service.{service}") or str(service or "")


def service_options() -> str:
    """„internetas ar televizija" — the choice in the caller's words, from the catalog."""
    words = [service_word(s) for s in services()]
    if len(words) <= 1:
        return "".join(words)
    return f"{', '.join(words[:-1])} ar {words[-1]}"


def problem_said_back(problem: str | None) -> str | None:
    """The problem said back to the caller (D-26), or None when the type has no such words."""
    from .contract.locale import maybe_phrase

    return maybe_phrase(problem_entry(problem).get("said_back_key"))
