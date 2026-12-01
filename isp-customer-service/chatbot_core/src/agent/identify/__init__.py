"""The identify phase that owns its goal (D-23): notes, the address card and the next step.

Behind the flag `PHASE_OWNED=identify` the phase keeps every turn until the customer is
found and confirmed. The engine picks WHAT to ask from the registry's per-part answer
(`resolve_address` resolution); the speaker only words it.
"""

from __future__ import annotations

import os


def phase_owned(phase: str) -> bool:
    """`PHASE_OWNED` names the phases that own their goal (comma-separated, read per call)."""
    raw = os.getenv("PHASE_OWNED", "")
    return phase in {p.strip().lower() for p in raw.split(",") if p.strip()}


def identify_owned(state) -> bool:
    """The identify phase holds this turn: the flag is on and nobody is identified yet."""
    return phase_owned("identify") and not state.identity.customer_id and state.identify.active
