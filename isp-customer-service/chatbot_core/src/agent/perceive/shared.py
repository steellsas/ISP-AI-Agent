"""What the readers of a caller's turn share: the model they run on, the facts a caller can state,
the documents the agent knows it has, and the asked step's answer made from a reading's status.
"""

from __future__ import annotations

import os
from typing import Any

# Canonical values per key — the model may only pick from these (plus omit).
ALLOWED = {
    "device_present": {"found", "not_found"},
    "lights": {"off", "on", "blinking"},
    "power_cable": {"plugged", "unplugged"},
    "outlet_works": {"tried", "not_working"},
    "has_computer": {"yes", "no"},
    # Bridge phase (2026-08-12): the COMPUTER's network state after the cable
    # was replugged — without this key, "rodo LAN veikia" landed on the ROUTER
    # lights and dragged the call back to a buried hypothesis (live).
    "lan_active": {"active", "inactive"},
}


def perception_model(fallback: str | None) -> str | None:
    """The PERCEPTION-family model (VOICE_PLAN tempo wave): the reading
    pass and the step classifier may run on a FASTER model than the narrator
    (e.g. groq/openai/gpt-oss-120b — Groq inference is ~10x quicker, and the
    perception JSON task is enum-validated, so it degrades safely). Set via
    PERCEPTION_MODEL on the config page; 'default'/empty = the agent model."""
    m = os.getenv("PERCEPTION_MODEL", "").strip()
    return m if m and m != "default" else fallback


def enabled() -> bool:
    if os.getenv("CLASSIFIER", "on").lower() == "off":
        return False  # deterministic test mode — no model calls at all
    return os.getenv("UNDERSTAND", "on").lower() == "on"


def merged_allowed(extra: dict[str, set[str]] | None) -> dict[str, set[str]]:
    """EVERY fact a caller can state (`fact_catalog`, 2026-11-06) + whatever the active spec
    adds. Collect everything, use by branch: before this only the active card's needs were
    allowed, and „Patikrinau, WiFi įjungtas" had no key to land on (eval S9)."""
    from ..fact_catalog import allowed_map

    merged = {k: set(v) for k, v in ALLOWED.items()}
    for k, vals in allowed_map().items():
        merged[k] = merged.get(k, set()) | vals
    for k, vals in (extra or {}).items():
        merged[k] = merged.get(k, set()) | {str(v) for v in vals}
    return merged


def knowledge_map() -> tuple[str, list[str]]:
    """Agento ŽINIŲ ŽEMĖLAPIS promptui: ką jis apie save žino turįs.

    Andrius (2026-09-25): *„rag žinios tai agento žinios supratimui ir informacijos papildymui —
    agentas turi susirasti sau informaciją"*. Todėl paieškos įvadas yra ne kliento sakinys, o AGENTO
    sprendimas, ko jam reikia. Išmatuota (68 klausimai): kliento sakiniu randama 57 %, LLM laisvai
    sugalvotu poreikiu 53 % (blogiau!), o LLM pasirinkimu IŠ ŠIO ŽEMĖLAPIO — 69 %. Skirtumas
    paprastas: čia modeliui nebereikia atspėti mūsų žodžių, jis renkasi iš to, kas tikrai yra.

    Žemėlapis yra dokumentų pavadinimai, tad naujas dokumentas jį išplečia savaime. Prie kelių šimtų
    dokumentų jį reikės sutraukti (pvz. iki rūšių ar temų), bet prie septyniolikos tai septyniolika
    eilučių.
    """
    from ..knowledge_base import documents

    sources = [doc["source"] for doc in documents()]
    listing = "\n".join(f"    {i + 1}. {doc['title']}" for i, doc in enumerate(documents()))
    return listing, sources


def may_ask(utterance: str) -> bool:
    """Could this turn be the caller asking us something? Generous on purpose: a „?" from the
    STT, or a question by its words — a missed question loses its document, an extra one only
    costs the list."""
    from .detectors import is_real_question

    return "?" in (utterance or "") or is_real_question(utterance)


def step_from_status(
    status: str | None,
    facts: dict[str, str],
    quotes: dict[str, str],
    options: dict[str, str],
    answers: dict[str, str] | None,
) -> dict[str, Any] | None:
    """The asked step's answer in the shape the engine reads, made from the reply STATUS and
    the FACTS (2026-11-06: the model no longer returns a separate step label).

    An instruction: answered → done, doing → waiting. A question: the label is the one whose
    `fact=value` the facts carry. „answered" with no such fact is not an answer (the phantom
    answer: „Aha, supratau") — the step is asked again, briefly. A fact with no quote is the
    model's guess: it rides as the label, so the engine confirms it before using it.
    """
    if status is None:
        return None
    unclear = {"label": "unclear", "is_answer": False, "internally_inconsistent": False}
    if set(options) == {"done", "waiting"}:
        if status == "answered":
            return {"label": "done", "is_answer": True, "internally_inconsistent": False,
                    "confidence": 1.0}  # fmt: skip
        label = "waiting" if status == "doing" else "unclear"
        return {**unclear, "label": label, "confidence": 1.0}
    if status == "answered":
        for label, stated in (answers or {}).items():
            if label not in options or "=" not in stated:
                continue
            key, value = stated.split("=", 1)
            if facts.get(key) == value:
                return {
                    "label": label,
                    "is_answer": True,
                    "internally_inconsistent": False,
                    "confidence": 1.0 if quotes.get(key) else 0.6,
                }
        # The phantom answer: answered, but nothing this step waits for. No VALUE comes from it
        # — yet it is not „still doing" either: the engine's own readers („ištraukiau ir
        # įkišau atgal" = done) still get to read it (eval S6, 2026-11-06).
        return {**unclear, "is_answer": True, "confidence": 1.0}
    return {**unclear, "confidence": 1.0}
