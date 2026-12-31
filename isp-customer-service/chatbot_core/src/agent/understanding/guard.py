"""The guard before a one-way step (D-32): registering, ending the call, „it is fixed".

Such a step is taken only on words that stand. A value is held when the caller took it back
later in the turn („Dega… ai ne, čia televizorius") or asked us to wait („Taip, palaukit"), when
the engine's own word readers do not hear it, or when it is about another thing („Veikia
televizorius"). What is held is asked once more by the question's own rule; nothing here acts.

It reads the caller's words, never the model's, so it holds for every reader.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence

from ..contract.locale import vocab
from .contracts import AnswerKind, Expectation, Reading
from .validate import unclear

# Notes on a reading the guard held.
WAITING = "waiting"
TAKEN_BACK = "taken_back"
HEDGED = "hedged"
HOLDS = (WAITING, TAKEN_BACK, HEDGED)
ASKS = "asks"

_K = AnswerKind
# What the words after „palaukit" / „ai ne" may say in place of the held kind.
_SAYS_MORE = (_K.YES, _K.NO, _K.VALUE, _K.QUESTION, _K.REFUSAL, _K.FAREWELL)


def held(reading: Reading) -> bool:
    return any(note in reading.notes for note in HOLDS)


def tail(text: str | None) -> tuple[str, str] | None:
    """(why, the words that still count) when the caller asked us to wait or corrected
    themselves; the last such mark decides. None when neither was said."""
    from ..perceive.detectors import asks_us_to_wait, correction

    found = []
    waits = asks_us_to_wait(text)
    if waits is not None:
        found.append((WAITING, waits))
    corrected = correction(text)
    if corrected is not None:
        found.append((TAKEN_BACK, corrected[1]))
    return min(found, key=lambda f: len(f[1])) if found else None


def not_standing(text: str | None, says: Callable[[str], bool]) -> str | None:
    """Why the words do not stand, or None: a „palaukit" or a correction came after them, and
    what follows it does not say the same again („Palaukit. Taip, registruokit" stands)."""
    found = tail(text)
    return None if found is None or (found[1] and says(found[1])) else found[0]


def waits(text: str | None) -> bool:
    """„Palaukit", „Palaukit, paieškosiu numerio": the caller asks for time and answers nothing."""
    from ..perceive.detectors import starts_a_word

    found = tail(text)
    if found is None or found[0] != WAITING:
        return False
    return not found[1] or (starts_a_word(found[1], vocab("busy_words")) and not asks_back(text))


def asks_back(text: str | None) -> bool:
    """„Nesupratau, tai ką man daryti?": a question, or words that did not follow ours."""
    from ..perceive.detectors import detect_confusion, is_real_question

    return is_real_question(text) or detect_confusion(text)


# --- a question of the layer -------------------------------------------------------------------


def _one_way(exp: Expectation, reading: Reading) -> bool:
    return reading.kind in exp.irreversible or (
        # „Paskambinsiu vėliau" ends the call whatever was asked.
        reading.kind == _K.REFUSAL and reading.value == "call_back"
    )


def check(
    exp: Expectation, text: str, reading: Reading, reread: Callable[[str], Reading | None]
) -> Reading:
    """The final reading of a question, held (UNCLEAR, its reason in the notes) when it would
    take a one-way step on words that do not stand. The words after the mark are read by the
    question's own rules: they may give the answer themselves."""
    found = tail(text)
    if not _one_way(exp, reading):
        nothing_said = found == (WAITING, "") and reading.kind == _K.OTHER_ANSWER
        if nothing_said or (reading.kind == _K.UNCLEAR and waits(text)):
            return unclear(reading, WAITING)
        return reading
    if found is not None:
        why, rest = found
        after = reread(rest) if rest else None
        if after is not None and after.kind == reading.kind:
            return reading
        if after is not None and after.kind in _SAYS_MORE:
            return after.model_copy(update={"utterance": text, "notes": [*after.notes, why]})
        return unclear(reading, why)
    if reading.kind == _K.YES and _doubted(text):
        return unclear(reading, HEDGED)
    return reading


def _doubted(text: str) -> bool:
    """„Turbūt taip" — unless they ask for it outright („Gal galit registruoti")."""
    from ..fact_catalog import hedged
    from ..perceive.detectors import detect_refuse_or_ticket

    return hedged(text) and detect_refuse_or_ticket(text) != "demand"


# --- the registration the caller asks for or is offered in a fix -------------------------------


def demands_ticket(text: str | None) -> bool:
    """The caller asks to register, and the words stand."""
    from ..perceive.detectors import detect_refuse_or_ticket

    def says(words: str) -> bool:
        return detect_refuse_or_ticket(words) == "demand"

    return says(text or "") and not_standing(text, says) is None


def read_offer(text: str | None, *, yes: tuple[str, ...] = (), no: tuple[str, ...] = ()) -> str:
    """The answer to an offer made in the middle of a fix: "demand" (register it), "yes", "no",
    "question", "waiting" or "unclear". `yes` / `no`: this offer's own words for them."""
    from ..perceive.detectors import (
        detect_step_refusal,
        detect_yes_no,
        is_real_question,
        refuses_to_continue,
        starts_a_word,
    )
    from ..resolution import Outcome

    def plain(words: str) -> str:
        if demands_ticket(words):
            return "demand"
        if no and starts_a_word(words, no):
            return "no"
        if yes and starts_a_word(words, yes):
            return "yes"
        if is_real_question(words):
            return "question"
        if any(m in words.lower() for m in vocab("shrug")) or _doubted(words):
            return "unclear"
        said = detect_yes_no(words)
        if said is Outcome.YES:
            return "yes"
        if said is Outcome.NO or refuses_to_continue(words) or detect_step_refusal(words):
            return "no"
        return "unclear"

    found = tail(text)
    if found is None:
        return plain(text or "")
    why, rest = found
    after = plain(rest) if rest else "unclear"
    if after != "unclear":
        return after
    return "waiting" if why == WAITING else "unclear"


# --- „it works" --------------------------------------------------------------------------------


def not_the_result(text: str | None, *, asked: bool, fixing: Sequence[str] = ()) -> str | None:
    """Why the caller's words are not „the internet works", or None when they are.

    Asked („Ar internetas veikia?"): a yes the word readers hear, about the internet or about
    nothing named. Not asked: they also name the internet, the page or the fault, or say a
    change („dabar veikia", „susitvarkė"). `fixing`: the words for the caller's own device the
    fix is about — „telefonas jau veikia" is the result when the phone is what did not work."""
    from ..fact_catalog import hedged
    from ..perceive.detectors import detect_restored, says_it_works, starts_a_word
    from ..resolution import Outcome

    text = text or ""
    low = text.lower()

    def works(words: str) -> bool:
        return says_it_works(words) or detect_restored(words) is Outcome.YES

    if not_standing(text, works) is not None:
        return TAKEN_BACK
    if detect_restored(text) is Outcome.NO and not says_it_works(text):
        return "says_no"
    if not works(text):
        return "not_heard"
    if hedged(text):
        return HEDGED
    internet = starts_a_word(text, vocab("result_internet"))
    others = [m for m in vocab("result_other_thing") if not m.startswith(tuple(fixing))]
    another = any(m in low for m in others)
    if not internet and another:
        return "other_thing"
    if any(m in low for m in vocab("result_complaint")):
        return "complaint"
    change = starts_a_word(text, vocab("result_change"))
    if not internet and not change:
        if any(m in low for m in vocab("result_my_place")):
            return "no_thing_named"
        if not asked:
            return "not_asked"
    if not another and low.split()[-1].strip(".,!?…") == "ne":
        return "says_no"
    return None


def confirms_the_result(text: str | None, *, fixing: Sequence[str] = ()) -> bool:
    """A yes to „internetas dabar veikia — ar teisingai?" that puts nothing against it („Taip,
    bet lėtai", „Taip, veikia televizorius" do)."""
    return not_the_result(text, asked=True, fixing=fixing) in (None, "not_heard", "no_thing_named")


def says_the_result(text: str | None, *, fixing: Sequence[str] = ()) -> bool:
    """„It works", said about the service and not taken back: worth the Case's reading."""
    from ..perceive.detectors import says_it_works

    return says_it_works(text) and not_the_result(text, asked=True, fixing=fixing) not in (
        TAKEN_BACK,
        "other_thing",
    )


def fact_held(
    fact: str, value: str, text: str | None, *, asked: bool, fixing: Sequence[str] = ()
) -> str | None:
    """Why a fact that takes a one-way step on the caller's word is not written yet, or None.

    `restored=yes` ends the fix, `fix_wanted=yes` registers the paid help, `later_agreed=yes`
    ends the call until the caller phones back, `changed_device=yes` binds the line to the device
    on it."""
    if value != "yes":
        return None
    if fact == "restored":
        return not_the_result(text, asked=asked, fixing=fixing)
    if fact == "fix_wanted":
        from ..perceive.detectors import detect_ticket_consent

        def says(words: str) -> bool:
            return detect_ticket_consent(words) == "yes"

        if not says(text or ""):
            return "not_heard"
        return not_standing(text, says) or (HEDGED if _doubted(text or "") else None)
    if fact == "later_agreed":
        found = tail(text)
        return found[0] if found is not None and not found[1] else None
    if fact == "changed_device":
        return _change_doubted(text)
    return None


def _change_doubted(text: str | None) -> str | None:
    """„Nežinau, kažką keičiau": something was changed, not that it was the router. „Kaip
    keičiau?" asks us. „Nežinau, bet routerį pakeičiau" names it and stands; „routerio nekeičiau" does not."""
    from ..perceive.detectors import is_real_question, starts_a_word

    marks = vocab("answers_foreign_mac_changed_device_yes")
    clauses = [
        c for c in re.split(r"(?<=[,.!?…])", text or "") if any(m in c.lower() for m in marks)
    ]
    if clauses and all(is_real_question(c) for c in clauses) and not _statement(clauses[0]):
        return ASKS
    named = [c.lower() for c in clauses if starts_a_word(c, vocab("router_names"))]
    changed = [c for c in named if not _denies(c, marks)]
    if len(changed) < len(named):
        return HEDGED  # „Routerio nekeičiau, tik kažką prijungiau"
    if starts_a_word(text or "", vocab("unsure_words")) or _doubted(text or ""):
        return None if changed else HEDGED
    return None


def _denies(clause: str, marks: Sequence[str]) -> bool:
    return any("ne" + m in clause for m in marks)


def _statement(clause: str) -> bool:
    """„Pakeičiau routerį?" is an answer said with a rising voice."""
    from ..perceive.detectors import is_real_question

    return not is_real_question(clause.rstrip(" ?"))
