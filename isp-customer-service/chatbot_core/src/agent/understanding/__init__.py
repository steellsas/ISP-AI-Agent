"""The understanding layer (D-29): caller text in, a typed `Reading` out.

An engine question declares an `Expectation`; `read()` returns a `Reading` (kind, value, quote,
source, confidence, side facts). Rules read closed short answers first, one LLM call reads the
rest against a schema built from the expectation, and a validator keeps only what the caller's
own words carry. The engine acts on the reading through the question's handlers
(`decide/dispatch.py`) and never reads the text itself.

Behind the flag `UNDERSTANDING=layer|legacy` (env > config page > layer), read per call; `legacy`
keeps the text readers until N4.
"""

from __future__ import annotations

import os

MODES = ("legacy", "layer")


def mode() -> str:
    """The normalized flag value: `legacy` when asked for, `layer` for anything else (unset, empty,
    unknown)."""
    raw = os.getenv("UNDERSTANDING", "").strip().lower()
    return raw if raw in MODES else "layer"


def layer_on() -> bool:
    return mode() == "layer"
