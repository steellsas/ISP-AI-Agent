"""What the caller says about the step without answering it: they came back to the device, or they
say they did the thing before anyone asked.

The word lists live in `locales/<lang>/vocabulary.yaml`. Nothing here moves the call.
"""

from __future__ import annotations

import re

from ..contract.locale import vocab, vocab_map


def _clause_said(text: str | None, words: list[str]) -> str | None:
    """The clause that says one of `words` about now: „kai atėjau, nedegė" and „atėjau namo
    vakar" tell of another time."""
    from ..perceive.detectors import starts_a_word

    for clause in re.split(r"[.!?…,;]+", (text or "").lower()):
        if not starts_a_word(clause, words):
            continue
        first = clause.split()[0]
        if first not in vocab("time_clause_openers") and not starts_a_word(
            clause, vocab("another_time")
        ):
            return clause
    return None


def came_back(text: str | None, device: str = "router") -> bool:
    """„Atėjau", „Jau esu prie routerio" — said by the caller about themselves, now, and about no
    other place: „grįžau į darbą", „esu prie kompiuterio" (the step is about the router)."""
    from ..perceive.detectors import detect_cannot_now, not_there_yet, starts_a_word

    low = (text or "").lower()
    clause = _clause_said(low, vocab("came_back"))
    if clause is None or not_there_yet(low) is not None or detect_cannot_now(low):
        return False
    if starts_a_word(low, vocab("came_back_cannot")):
        return False
    return not _elsewhere(clause, device)


def _elsewhere(clause: str, device: str) -> bool:
    """A place named after „prie", „į"… that is not the device."""
    names = vocab_map("came_back_device")
    known = (*vocab("came_back_here"), *names.get(device, names["router"]))
    words = [w for w in re.findall(r"\w+", clause) if w not in vocab("place_pointers")]
    return any(
        w in vocab("place_openers") and not after.startswith(known)
        for w, after in zip(words, words[1:], strict=False)
    )


def at_another_place(text: str | None) -> bool:
    """„Esu prie jūros": where they stand, and nothing of the device in the whole turn („esu prie
    spintos, routeris čia" does name it)."""
    clause = _clause_said(text, vocab("came_back"))
    return (
        clause is not None
        and _elsewhere(clause, "router")
        and not any(w in (text or "").lower() for w in vocab("relative_where_things"))
    )


def only_came_back(text: str | None, device: str = "router") -> bool:
    """The turn says nothing else: „Atėjau, lempučių nedega" answers a step too."""
    if not came_back(text, device):
        return False
    from ..perceive.detectors import starts_a_word

    left = (text or "").lower()
    for words in sorted(vocab("came_back"), key=len, reverse=True):
        left = re.sub(rf"(?<!\w){re.escape(words)}(?!\w)", " ", left)
    return all(starts_a_word(w, vocab("came_back_fillers")) for w in re.findall(r"\w+", left))


def about_another_time(text: str | None, words: list[str]) -> bool:
    """„Vakar perkroviau": done, but not now — it finishes no step. „Kai įkišau, užsidegė" is now."""
    from ..perceive.detectors import starts_a_word

    said = [c for c in re.split(r"[.!?…,;]+", (text or "").lower()) if starts_a_word(c, words)]
    return bool(said) and all(starts_a_word(c, vocab("another_time")) for c in said)


def not_done(text: str | None, words: list[str]) -> bool:
    """„Neperkroviau" — and nothing of `words` done beside it („ištraukiau, bet neįkišau")."""
    from ..perceive.detectors import starts_a_word

    return starts_a_word(text, [f"ne{w}" for w in words]) and not starts_a_word(text, words)


def claims(text: str | None, words: list[str]) -> bool:
    """„Jau perkroviau", „perkroviau prieš skambindamas" — not „neperkroviau", not „vakar"."""
    return _clause_said(text, words) is not None


def said_as_before(text: str | None) -> bool:
    """„JAU perkroviau", „TIKRAI perkroviau": done before it was asked for."""
    from ..perceive.detectors import starts_a_word

    return starts_a_word(text, vocab("said_as_before"))
