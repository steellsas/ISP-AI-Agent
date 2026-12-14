"""The understanding layer (D-29): caller text in, a typed `Reading` out.

An engine question declares an `Expectation`; `read()` returns a `Reading` (kind, value, quote,
source, confidence, side facts). Rules read closed short answers first, one LLM call reads the
rest against a schema built from the expectation, and a validator keeps only what the caller's
own words carry. The engine acts on the reading through the question's handlers
(`decide/dispatch.py`) and never reads the text itself.
"""
