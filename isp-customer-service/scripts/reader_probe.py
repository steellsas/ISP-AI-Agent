"""Does the perception model take a JSON schema? One reader call each way (D-29, T20).

The reader sends `response_format: json_object` by default and checks the answer with Pydantic.
`READER_RESPONSE_FORMAT=json_schema` sends the expectation's schema instead; this script shows
whether the provider accepts it and what each way returns. Two short model calls.

    uv run python scripts/reader_probe.py
    uv run python scripts/reader_probe.py --text "Po pietų, bet ne vėliau penktos"
"""

from __future__ import annotations

import argparse
import contextlib
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("chatbot_core", "chatbot_core/src"):
    path = str(ROOT / sub)
    if path not in sys.path:
        sys.path.insert(0, path)


def main() -> int:
    ap = argparse.ArgumentParser(description="Reader: json_object vs json_schema")
    ap.add_argument("--text", default="Galima po pietų, bet ne vėliau kaip penktą")
    args = ap.parse_args()
    with contextlib.suppress(AttributeError, ValueError):
        sys.stdout.reconfigure(encoding="utf-8")

    from agent.eval.run_eval import _load_env

    _load_env()
    from agent.contract import loader

    loader.startup()
    from agent.config import get_config
    from agent.perceive.understand import perception_model
    from agent.understanding import reader
    from agent.understanding.contracts import Expectation

    exp = Expectation(
        question_id="ticket_hours",
        expects="value",
        value_type="hours",
        anchor="Kada jums patogiausia, kad paskambintų?",
        refusals=["no_ticket", "keep_solving", "call_back"],
    )
    model = perception_model(get_config().model)
    print(f"model: {model}\ntext:  {args.text!r}\n")
    failed = False
    for mode in ("json_object", "json_schema"):
        os.environ["READER_RESPONSE_FORMAT"] = mode
        start = time.perf_counter()
        try:
            from src.services.llm.client import llm_json_completion

            data = llm_json_completion(
                messages=[
                    {"role": "system", "content": reader.system_prompt(exp)},
                    {"role": "user", "content": args.text},
                ],
                model=model,
                role="reader",
                temperature=0.0,
                max_tokens=200,
                response_format=reader.response_format(exp),
            )
            ms = (time.perf_counter() - start) * 1000
            print(f"[{mode}] {ms:.0f} ms · {data}")
        except Exception as e:  # the point is to see the provider's answer
            failed = True
            print(f"[{mode}] FAILED: {type(e).__name__}: {e}")
    print(
        "\njson_schema works: set READER_RESPONSE_FORMAT=json_schema"
        if not failed
        else "\nKeep the default (json_object)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
