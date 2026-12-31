"""What the caller says beside the answer (contract 2.1): the turn is split into its asides and
the words that answer.

An aside is a whole clause that asks or tells the agent something of its own („Tu robotas?", „Ką
daryt?"). It is taken out of the turn, so every reader reads the answer as if nothing else had
been said; the engine reacts to the aside first (`decide/rules/react.py`) and the question whose
turn it is comes after it.

It reads the caller's words only. A clause is an aside only when nothing in it answers: what the
rules are not sure of stays in the turn.
"""

from __future__ import annotations

import re

from pydantic import BaseModel

from ..contract.locale import vocab

WHAT_NEXT = "what_next"
ROBOT = "robot"
PERSON = "person"
TECHNICIAN = "technician"
NUMBER = "number"
MOVED = "moved"
MOVING = "moving"

# Between the clauses of one turn: the end of a sentence, or a comma no digit follows („868, 321").
_CLAUSE_RE = re.compile(r"(?<=[.!?…])\s+|(?<=,)\s+(?!\d)")


class Aside(BaseModel):
    """One thing said beside the answer, with the caller's own words. `value`: why they want the
    person, or the number to call them on, when they said it."""

    kind: str
    value: str = ""
    quote: str = ""


def split(text: str | None, requests: tuple[str, ...] = ()) -> tuple[str, list[Aside]]:
    """(the words that answer, the asides). The text comes back untouched when it has none.
    `requests`: which requests the engine takes out now (PERSON, TECHNICIAN); any other stays."""
    said = (text or "").strip()
    clauses = _clauses(said)
    kinds = [_kind(clause, clauses[i + 1 :], requests) for i, clause in enumerate(clauses)]
    clauses, kinds = _leave_the_rest(clauses, kinds)
    if WHAT_NEXT in kinds and not _answers(
        [c for c, k in zip(clauses, kinds, strict=True) if not k]
    ):
        # „Ką man daryti?" alone, or after „nesupratau", asks for help with the step that is out.
        kinds = [None if k == WHAT_NEXT else k for k in kinds]
    _take_the_reason(clauses, kinds)
    asides = _asides(clauses, kinds)
    if not asides:
        return said, []
    kept = [c for c, k in zip(clauses, kinds, strict=True) if not k]
    if not _says_anything(kept):
        kept = []
    return " ".join(kept).strip().rstrip(",").strip(), asides


def _clauses(said: str) -> list[str]:
    """The turn's clauses; „noriu, kad paskambintų žmogus" and „…, nes nesuprantu" are one."""
    out: list[str] = []
    joins = set(vocab("clause_joins"))
    glue = {*vocab("aside_filler"), *vocab("person_glue")}
    for clause in (c for c in _CLAUSE_RE.split(said) if c.strip()):
        before = out[-1] if out else ""
        words = _words(clause)
        after_comma = before.rstrip().endswith(",")
        if out and _only_digits(clause) and _number_not_said_yet(before):
            out[-1] = f"{before} {clause}"  # „Skambinkite kitu numeriu. 868…", „…, aštuoni, šeši"
        elif (
            after_comma
            and (
                words[:1]
                and words[0] in joins
                or all(w in glue for w in _words(before))
                or _starts(
                    words[:1], vocab("moving_infinitive")
                )  # „Galvoju, kraustytis kitą mėnesį"
                and _starts(_words(before)[-1:], vocab("moving_plans"))
            )
        ):
            out[-1] = f"{before} {clause}"
        else:
            out.append(clause)
    return out


def _only_digits(clause: str) -> bool:
    """„868, 321", „aštuoni,": nothing but a number, said as digits or as words."""
    from ..contract.locale import lang

    said = lang().normalize_numbers(clause)
    return bool(re.search(r"\d", said)) and not re.search(r"[^\W\d_]", said)


def _number_not_said_yet(clause: str) -> bool:
    """„Skambinkite kitu numeriu", „Skambinkite numeriu 868,": the number goes on after it."""
    from .rules.ticket import dialable

    words = _words(clause)
    if _starts(words, vocab("call_me_not")) or dialable(clause):
        return False
    return _starts(words, vocab("call_me_words")) and (
        call_me_on(clause) == "" or _starts(words, vocab("number_words"))
    )


def _leave_the_rest(
    clauses: list[str], kinds: list[str | None]
) -> tuple[list[str], list[str | None]]:
    """„Registruokit kitu numeriu 868…", „Persikrausčiau ir neveikia": the words that are not about
    the number or the move stay in the turn."""
    out: list[tuple[str, str | None]] = []
    for clause, kind in zip(clauses, kinds, strict=True):
        left = ""
        if kind == NUMBER:
            left = _beside_the_number(clause)
        elif kind in (MOVED, MOVING):
            left = " ".join(_beside_the_move(clause))
        out += [(left, None), (clause, kind)] if left else [(clause, kind)]
    return [c for c, _ in out], [k for _, k in out]


def _beside_the_number(clause: str) -> str:
    from ..contract.locale import lang
    from .rules.ticket import clear_hours, without_phone

    clause = lang().normalize_numbers(clause)
    words = re.findall(r"\w+(?:-\w+)*", without_phone(clause))
    glue = {*vocab("call_me_glue"), *vocab("aside_filler")}
    left = [
        w
        for w in words
        if w.lower() not in glue and not w.lower().startswith(tuple(vocab("call_me_words")))
    ]
    if clear_hours(clause) or not any(re.search(r"[^\W\d_]", w) for w in left):
        return ""
    return " ".join(left)


def call_me_on(clause: str) -> str | None:
    """The number to call on („Skambinkite kitu numeriu 868…"), "" when only „kitu numeriu" was
    said, None when the clause says neither."""
    from .rules.ticket import dialable, other_number

    words = _words(clause)
    if _starts(words, vocab("call_me_not")):
        return None
    asked_for = _starts(words, tuple(vocab("call_me_words")))
    number = dialable(clause)
    if number and (asked_for or _starts(words, vocab("number_words"))):
        return number
    return "" if asked_for and other_number(clause) else None


def _beside_the_move(clause: str) -> list[str]:
    """What the clause says beside the move. „Ar užsirašėt, kad persikraustau?" says only that."""
    from ..perceive.detectors import names_a_fault

    before, told, after = clause.partition(" kad ")
    if told and not names_a_fault(before) and _plans_or_moves(_words(after)):
        clause = after
    known = {*vocab("moving_glue"), *vocab("aside_filler")}
    stems = (
        *vocab("moved_words"),
        *vocab("moving_words"),
        *vocab("moving_infinitive"),
        *vocab("moving_plans"),
    )
    return [
        w
        for w in re.findall(r"[^\W\d_]+", clause)
        if w.lower() not in known and not w.lower().startswith(stems)
    ]


def _plans_or_moves(words: list[str]) -> str | None:
    if _starts(words, vocab("moved_words")):
        return MOVED
    planned = _starts(words, vocab("moving_infinitive")) and _starts(words, vocab("moving_plans"))
    return MOVING if planned or _starts(words, vocab("moving_words")) else None


def moves(clause: str) -> str | None:
    """MOVED („persikrausčiau"), MOVING („kraustysiuos", „galvoju kraustytis"): the caller's own.
    „Persikrausčiau į Dainų 5" names another address, „kai persikrausčiau" is part of a story,
    „kaimynas persikraustė" is someone else: none of them is an aside. A question is one only when
    it tells of the move („Ar užsirašėt, kad persikraustau?")."""
    words = _words(clause)
    kind = _plans_or_moves(words)
    if kind is None or "?" in clause and "kad" not in words:
        return None
    stories = set(vocab("story_openers"))
    if set(words) & (set(vocab("condition_openers")) - stories):
        return None
    move = (*vocab("moved_words"), *vocab("moving_words"), *vocab("moving_infinitive"))
    first = next(i for i, w in enumerate(words) if w.startswith(move))
    if set(words[:first]) & stories:
        return None  # „Persikrausčiau ir nuo tada neveikia" opens with the move itself
    left = _beside_the_move(clause)
    after = re.search(r"\bį\s+([^\W\d_]+)", clause.lower())
    where = after and after.group(1) in [w.lower() for w in left]
    return None if left and (where or re.search(r"\d", clause)) else kind


def _take_the_reason(clauses: list[str], kinds: list[str | None]) -> None:
    """„Sujunkit su žmogumi, noriu pasikalbėti normaliai": the clause that says why goes with it."""
    for i, kind in enumerate(kinds[:-1]):
        if kind in (PERSON, TECHNICIAN) and kinds[i + 1] is None and says_why(clauses[i + 1]):
            kinds[i + 1] = kind


def _asides(clauses: list[str], kinds: list[str | None]) -> list[Aside]:
    """One aside per kind, in the order said."""
    out = []
    for kind in dict.fromkeys(k for k in kinds if k):
        quote = " ".join(c.strip() for c, k in zip(clauses, kinds, strict=True) if k == kind)
        request = kind in (PERSON, TECHNICIAN)
        value = quote if request and says_why(quote) else ""
        if kind == NUMBER:
            value = call_me_on(quote) or ""
        out.append(Aside(kind=kind, quote=quote, value=value))
    return out


def _words(clause: str) -> list[str]:
    return re.findall(r"\w+", clause.lower())


def _kind(clause: str, after: list[str], requests: tuple[str, ...]) -> str | None:
    if _asks_what_next(clause, after):
        return WHAT_NEXT
    if asks_robot(clause):
        return ROBOT
    if PERSON in requests and wants_person(clause):
        return PERSON
    if TECHNICIAN in requests and wants_technician(clause):
        return TECHNICIAN
    if NUMBER in requests and call_me_on(clause) is not None:
        return NUMBER
    if MOVED in requests:
        return moves(clause)
    return None


def _starts(words: list[str], stems: tuple[str, ...]) -> bool:
    return any(w.startswith(tuple(stems)) for w in words)


def wants_person(text: str | None) -> bool:
    """„Sujunkit su žmogumi", „Noriu pakalbėti su operatoriumi", „Su robotu nekalbėsiu". Not „ne su
    žmogumi", „nereikia žmogaus", „kalbėjau su žmogumi", „ar žmogus atvažiuos?", „perjunkit laidą"."""
    from ..perceive.detectors import denies_consent, starts_a_word

    words = _words(text or "")
    if refuses_robot(text):
        return True
    if denies_consent(text) or _starts(words, vocab("person_not")):
        return False
    person = starts_a_word(text, vocab("person_words"), not_after=vocab("handover_negation"))
    if _starts(words, vocab("person_connect")):
        # „Sujunkit" alone, or with a person; „perjunkit laidą", „perjungti?" are about the
        # equipment.
        rest = [w for w in words if not w.startswith(tuple(vocab("person_connect")))]
        alone = _starts(words, vocab("person_connect_alone")) or "mane" in words
        glue = {*vocab("person_glue"), *vocab("aside_filler")}
        return person or alone and all(w in glue for w in rest)
    if _starts(words, vocab("person_wish")) and _starts(words, vocab("person_calls")):
        # „Noriu, kad man kas nors paskambintų"; „galit paskambinti po 17", „…numeriu 868…" say
        # when or where to call.
        someone = starts_a_word(text, vocab("person_someone"))
        return person or someone or not _says_when_or_where(text)
    return person and _starts(words, vocab("person_wish"))


def _says_when_or_where(text: str | None) -> bool:
    from .rules.ticket import dialable, other_number, said_hours

    return bool(said_hours(text) or dialable(text) or other_number(text))


def says_when_to_call(text: str | None) -> bool:
    """„Kad kas nors paskambintų po 17" to the contact questions: the answer, not a request."""
    from ..perceive.detectors import starts_a_word

    asks = (*vocab("person_words"), *vocab("person_connect"))
    return _says_when_or_where(text) and not starts_a_word(text, asks)


def refuses_robot(text: str | None) -> bool:
    """„Su robotu nekalbėsiu", „Nenoriu kalbėti su robotu"."""
    words = _words(text or "")
    return any(
        a == "su" and b.startswith("robot") for a, b in zip(words, words[1:], strict=False)
    ) and _starts(words, vocab("robot_refused"))


def wants_technician(text: str | None) -> bool:
    """„Užregistruokit meistrą": the technician named, not only „registruokit gedimą"."""
    from .guard import demands_ticket

    return demands_ticket(text) and _starts(_words(text or ""), vocab("technician_nouns"))


def says_why(text: str | None) -> bool:
    """The reason is in the words: „nes…", „nenoriu pats krapštytis", „su robotu nekalbėsiu"."""
    from .guard import demands_ticket

    if refuses_robot(text):
        return True
    words = _words(text or "")
    if any(w in vocab("reason_joins") for w in words):
        return True
    clauses = _clauses((text or "").strip())
    return any(
        _starts(_words(c), vocab("reason_openers")) and not demands_ticket(c) and not wants_plain(c)
        for c in clauses
    )


def wants_plain(clause: str) -> bool:
    """The request itself, with nothing about why."""
    known = {*vocab("person_glue"), *vocab("aside_filler")}
    return wants_person(clause) and all(
        w in known
        or w.startswith(
            (
                *vocab("person_words_alone"),
                *vocab("person_connect"),
                *vocab("person_wish"),
                *vocab("person_calls"),
            )
        )
        for w in _words(clause)
    )


def _says_anything(clauses: list[str]) -> bool:
    """More than „o", „tai", „klausykit" is left."""
    filler = set(vocab("aside_filler"))
    return any(w not in filler for c in clauses for w in _words(c))


def _answers(clauses: list[str]) -> bool:
    """What is left tells something: not a question of its own, nor „nesupratau"."""
    from ..perceive.detectors import detect_confusion, is_real_question

    rest = " ".join(clauses)
    return _says_anything(clauses) and not detect_confusion(rest) and not is_real_question(rest)


def _asks_what_next(clause: str, after: list[str]) -> bool:
    """„Ką daryt?", „Kas toliau?": nothing but asking for the next step. „Ką daryt, jei
    neveiks?" asks something else."""
    words = _words(clause)
    if not set(words) & set(vocab("what_next_asks")):
        return False
    if not set(words) & set(vocab("what_next_step")):
        return False
    known = {*vocab("what_next_asks"), *vocab("what_next_step"), *vocab("what_next_filler")}
    if not set(words) <= known:
        return False
    following = _words(after[0]) if after and clause.rstrip().endswith(",") else []
    return not following or following[0] not in vocab("condition_openers")


def asks_robot(clause: str) -> bool:
    """„Tu robotas?", „Ar aš su robotu kalbu?". „Su robotu nekalbėsiu", „robotas siurblys",
    „ne robotas" and „gal automatas?" ask nothing about the agent."""
    words = _words(clause)
    if not any(w.startswith(tuple(vocab("robot_words"))) for w in words):
        return False
    if not _starts(words, vocab("robot_words_sure")) and not set(words) & set(
        vocab("robot_addressed")
    ):
        return False  # „Gal automatas?" is the circuit breaker
    if any(
        w not in vocab("robot_question_words") and not w.startswith(tuple(vocab("robot_words")))
        for w in words
    ):
        return False
    return "?" in clause or bool(set(words) & set(vocab("robot_question_openers")))
