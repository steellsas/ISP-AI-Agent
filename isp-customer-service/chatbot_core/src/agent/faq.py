"""FAQ loader — the KNOWN ANSWERS for side-topic questions (2026-08-07).

The side_topic node may only answer off-fault questions from THIS file: a
matched entry's answer phrase is the whole permitted content; no match means
"ne mano sritis" + the return anchor.
"""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_PATH = Path(__file__).resolve().parent / "knowledge" / "faq.yaml"


@lru_cache(maxsize=1)
def _entries() -> list[dict[str, Any]]:
    from .contract.loader import read_yaml

    data = read_yaml(_PATH) or {}
    items = data.get("faq") if isinstance(data, dict) else None
    return [i for i in (items or []) if isinstance(i, dict) and i.get("answer_key")]


def reload() -> None:
    _entries.cache_clear()


def match(text: str | None) -> list[dict[str, Any]]:
    """FAQ entries whose keywords appear in the utterance (usually 0 or 1)."""
    if not text:
        return []
    from .contract.locale import vocab

    low = text.lower()
    return [
        e
        for e in _entries()
        if any(
            not (e.get("skip_self_description") and describes_caller(low, at))
            for k in vocab(e.get("keywords_vocab") or "")
            for at in _starts(low, str(k).lower())
        )
    ]


def _starts(low: str, keyword: str) -> list[int]:
    """Where a word begins with the keyword; a keyword ending in a space is the whole word."""
    end = r"(?!\w)" if keyword.endswith(" ") else ""
    return [m.start() for m in re.finditer(r"(?<!\w)" + re.escape(keyword.rstrip()) + end, low)]


def describes_caller(text: str, at: int) -> bool:
    """Is the word starting at `at` what the caller calls themselves („nesu technikė",
    „aš technikas nesu") rather than someone they ask about? Punctuation ends the reach."""
    from .contract.locale import vocab
    from .evidence import _fold

    def any_of(words) -> str:
        return "|".join(re.escape(_fold(w)) for w in words)

    before, after = _fold(text[:at]), _fold(text[at:])
    if not re.match(rf"\W*(?:{any_of(vocab('self_description_nouns'))})", after):
        return False
    gap = rf" +(?:(?:{any_of(vocab('self_description_fillers'))}) +)*"
    marks = "|".join(
        gap.join(re.escape(w) for w in _fold(mark).split())
        for mark in vocab("self_description_before")
    )
    leads = rf"(?<!\w)(?:{marks}){gap}$"
    trails = rf"\W*\w+{gap}(?:{any_of(vocab('self_description_after'))}) *(?:$|[.,!?…])"
    return bool(re.search(leads, before) or re.match(trails, after))
