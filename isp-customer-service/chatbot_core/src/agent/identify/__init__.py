"""The identify phase that owns its goal (D-23): notes, the address card and the next step.

Behind the flag `PHASE_OWNED=identify` the phase keeps every turn until the customer is
found and confirmed. The engine picks WHAT to ask from the registry's per-part answer
(`resolve_address` resolution); the speaker only words it.
"""

from __future__ import annotations

import os


def _owned() -> list[str]:
    """`PHASE_OWNED` names the phases that own their goal (comma-separated, read per call;
    unset, empty or `off` = none). The config page sets it; a value in the process
    environment at start wins over the page's saved one (`app/runtime_config.py`)."""
    raw = os.getenv("PHASE_OWNED", "")
    phases = [p.strip().lower() for p in raw.split(",") if p.strip()]
    return [p for p in dict.fromkeys(phases) if p != "off"]


def phase_owned(phase: str) -> bool:
    return phase in _owned()


def phase_owned_value() -> str:
    """The path a call runs on, as traces and the eval history record it: `off` or the
    owned phases (`identify`)."""
    return ",".join(_owned()) or "off"


def identify_owned(state) -> bool:
    """The identify phase holds this turn: the flag is on and nobody is identified yet."""
    return phase_owned("identify") and not state.identity.customer_id and state.identify.active
