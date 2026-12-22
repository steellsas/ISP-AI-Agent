"""Rule readers for the identification questions (D-29, T21).

One reader serves every identification family: it reads the answer kind (yes, no, a value, a
question, a refusal, a goodbye) and the parts said (the address the perceive parser heard, the
account code, a name, a place, the letters of a spelling) and the signals that are no answer
kind („tas pats", „palaukit", the code named). The language checks that the identify phase used
to make on the raw text live here; the engine reads the `Reading`.

A yes / no is read from WORDS: „ne" said as a word, or a yes word negated („neteisingai",
„netinka") — never a fragment („nes", „nesgi" are no „ne"). A yes / no in a longer reply to a
confirming question is weak: the model is asked too, and a disagreement is asked again
(`Expectation.consensus`, D-23).
"""

from __future__ import annotations

import re
from typing import Any

from ...contract import limits
from ...contract.locale import vocab, vocab_map
from ..contracts import AnswerKind, Expectation, Part, Reading, SideFact

# The question families and the identify steps each one reads. `None` is the turn the phase
# takes the call on (nothing asked yet): read like a part question.
FAMILIES: dict[str, tuple[str | None, ...]] = {
    "ident_confirm": ("address_confirm", "note_confirm", "offer", "code_offer"),
    "ident_choice": (
        "choose_locality",
        "ask_village",
        "locality_unclear",
        "locality_elsewhere",
        "house_elsewhere",
        "choose_street",
        "choose_street_one",
    ),
    "ident_part": (
        None,
        "ask_address",
        "ask_service_address",
        "ask_locality",
        "locality_unserved",
        "ask_street",
        "ask_house",
        "house_again",
        "ask_apartment",
        "apartment_again",
        "no_contract",
    ),
    "ident_code": ("ask_code", "code_miss", "code_go"),
    "ident_again": ("address_again", "more_info"),
    "ident_city_unserved": ("city_not_served",),
}

ADDRESS = ("city", "street", "house", "apartment")
# The address questions before the street: an unasked spelling there is the street when no
# street was heard with it („Vilniaus gatvė, V kaip Vilnius" keeps the street said).
ADDRESS_STEPS = (None, "ask_address", "ask_service_address")
# What the model may read in an identification reply.
MODEL_PARTS = [*ADDRESS, "account_code", "name"]
# The signals the rules give (closed set): the engine reads these, never the words.
SIGNALS = (
    "yes_word",  # a yes said with a value („Taip, Tilžės 60")
    "code_lettered",  # the code said with its letters („AB 10104")
    "names_code",  # the caller speaks of the code („diktuoju abonento kodą")
    "code_wait",  # „palaukit, ieškau" — looking for the code
    "served_city",  # a served place named while the code is asked
    "place_named",  # only a place named („Ginkūnai", „Šiaulių rajonas"): the `place` part
    "spelling",  # the asked spelling („Ž kaip Žemaitija"): the `spelled` part holds the letters
    "this_address",  # „dėl šito adreso": the yes points at the address offered
    "same_address",  # „tas pats", „jau sakiau"
    "said_before",  # „jau sakiau", „nebesakysiu" — the value was given already
    "names_self",  # „mano vardas Jonas": the name given as the caller's own
    "not_me",  # „aš ne Tomas": the name held is denied by name
)
REFUSALS = ["no_address", "no_code"]


def family_of(step: str | None) -> str | None:
    return next((f for f, steps in FAMILIES.items() if step in steps), None)


def _fold(text: str) -> str:
    from ...evidence import _fold as fold

    return fold(text or "")


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", _fold(text))


def _reading(
    exp: Expectation,
    text: str,
    kind: AnswerKind,
    value: str | None = None,
    parts: list[Part] | None = None,
    signals: list[str] | None = None,
) -> Reading:
    return Reading(
        question_id=exp.question_id,
        kind=kind,
        value=value,
        quote=text.strip(),
        source="rule",
        confidence=1.0,
        parts=parts or [],
        signals=signals or [],
        utterance=text,
    )


# --- yes / no from words ------------------------------------------------------------------------


def says_yes(text: str) -> bool:
    """A yes said as a word („taip", „jo", „mhm"), never a marker inside another word."""
    low = _fold(text)
    tokens = _words(text)
    words = [_fold(w) for w in vocab("ident_yes_words")]
    return any(t == w or (len(w) >= 5 and t.startswith(w)) for t in tokens for w in words) or any(
        _fold(m) in low for m in vocab("ident_yes_phrases")
    )


def _yes_word(token: str) -> bool:
    words = [_fold(w) for w in vocab("ident_yes_words")]
    return any(token == w or (len(w) >= 5 and token.startswith(w)) for w in words if len(w) >= 3)


def says_no(text: str) -> bool:
    """A no said as a word: „ne", or a yes word negated („neteisingai", „netinka"). A word that
    only starts like a negation („nes", „nesgi", „neveikia") is no „ne"."""
    tokens = _words(text)
    no_words = {_fold(w) for w in vocab("ident_no_words")}
    if any(t in no_words for t in tokens):
        return True
    if any(_fold(m) in _fold(text) for m in vocab("addr_no")):
        return True
    for t in tokens:
        for prefix in sorted(vocab("negation_prefixes"), key=len, reverse=True):
            if t.startswith(prefix) and _yes_word(t[len(prefix) :]):
                return True
    return False


def _said_as_words(text: str, markers: list[str]) -> bool:
    """A marker said as words of their own: „jo" is not in „jos", „dėl šio" is two words; a
    marker of five letters or more is a stem („teising" in „teisingai")."""
    tokens = _words(text)

    def same(token: str, word: str) -> bool:
        return token == word or (len(word) >= 5 and token.startswith(word))

    for marker in markers:
        words = _words(marker)
        for i in range(len(tokens) - len(words) + 1):
            if words and all(same(tokens[i + j], w) for j, w in enumerate(words)):
                return True
    return False


def yes_no(text: str) -> str | None:
    """'yes', 'no', or None (neither, or both: a garble is asked again, never acted on). A yes
    is a confirming word („taip", „teisingai") said as a word — „ten" or „tinka" alone are
    read by the questions that ask for them; a sound with a hesitation („Mhm nu") is none."""
    from ...perceive.detectors import is_hesitant_yes

    if is_hesitant_yes(text):
        return None  # „Mhm nu" — still thinking: asked again
    yes = says_yes(text) and _said_as_words(text, vocab("address_yes"))
    no = says_no(text)
    if yes and no:
        return None
    if yes and any(m in text.lower() for m in vocab("in_progress")):
        return None  # „Taip, palauk." — the caller is still thinking
    return "yes" if yes else "no" if no else None


# --- the account code ---------------------------------------------------------------------------

_CODE_TOKEN_RE = re.compile(r"\d+|[^\W\d_]+")


def read_account_code(text: str | None) -> tuple[str | None, bool]:
    """(code, said with its letters). The words as written first, then with number words
    read as digits („vienas nulis…")."""
    from ...contract.locale import lang

    raw = text or ""
    found = _code_in_text(raw.lower())
    if found[0]:
        return found
    return _code_in_text(lang().normalize_numbers(raw).lower())


def _code_in_text(low: str) -> tuple[str | None, bool]:
    """After its letters the digits may be split by anything but a word. Bare digits are one
    group only when said apart by spaces („10 104") or one by one („1, 0, 1, 0, 4"): „25-45"
    and „25, 45" are a house and a flat."""
    found = list(_CODE_TOKEN_RE.finditer(low))
    tokens = [m.group() for m in found]
    letter_a, letter_b = vocab("account_code_letter_a"), vocab("account_code_letter_b")

    def digits_from(start: int) -> str:
        run = ""
        for tok in tokens[start:]:
            if not tok.isdigit():
                break
            run += tok
        return run

    for i, tok in enumerate(tokens):
        if tok == "ab":
            start = i + 1
        elif tok in letter_a and i + 1 < len(tokens) and tokens[i + 1] in letter_b:
            start = i + 2
        else:
            continue
        run = digits_from(start)
        if 4 <= len(run) <= 6:
            return f"AB-{run}", True
    nums = [i for i, tok in enumerate(tokens) if tok.isdigit()]
    if not nums or nums != list(range(nums[0], nums[0] + len(nums))):
        return None, False
    spaced = all(not low[found[i].end() : found[i + 1].start()].strip() for i in nums[:-1])
    one_by_one = all(len(tokens[i]) == 1 for i in nums)
    run = "".join(tokens[i] for i in nums)
    if (spaced or one_by_one) and 4 <= len(run) <= 6:
        return f"AB-{run}", False
    return None, False


def has_code_prefix(text: str | None) -> bool:
    """The code said with its letters („AB 10104", „A, B, 1, 0…"): a code whatever was asked."""
    return read_account_code(text)[1]


def names_code(text: str) -> bool:
    """The caller speaks of the code („abonento kodas", „AB 10104"), not of „kodėl"."""
    if has_code_prefix(text):
        return True
    stems = tuple(_fold(w) for w in vocab("account_code_words"))
    not_code = tuple(_fold(w) for w in vocab("account_code_not_words"))
    return any(w.startswith(stems) and not w.startswith(not_code) for w in _words(text))


def says_no_code(text: str) -> bool:
    """„Neturiu kodo", „ne": no code to give („neprisimenu" is not a no)."""
    low = text.lower()
    words = [w.strip(".,!?…") for w in low.split()]
    return any(m in low for m in vocab("no_account_code")) or any(
        w in words for w in vocab("no_account_code_words")
    )


def has_marker(text: str, markers: tuple[str, ...] | list[str]) -> bool:
    """One of the markers in the caller's words, accents ignored."""
    low = _fold(text)
    return any(_fold(m) in low for m in markers)


# --- places -------------------------------------------------------------------------------------


def city_outside_zone(text: str | None) -> bool:
    """A city outside the service area named as a city (Vilnius, Kaunas…), not Šiauliai.
    „Vilniaus gatvė" is a street in Šiauliai: a city word followed by a street marker is a
    street name."""
    low = (text or "").lower()
    named = any(
        re.search(c + r"\w*", low) and not re.search(c + r"\w*\s+(g\.|g\b|gatv)", low)
        for c in vocab("big_city_stems")
        if c in low
    )
    return named and not any(c in low for c in vocab("served_city_stems"))


def unserved_city(text: str | None) -> str | None:
    """The city outside the service area the caller named („Vilnius"), or None."""
    if not city_outside_zone(text):
        return None
    low = (text or "").lower()
    return next((name for stem, name in vocab_map("big_city_names").items() if stem in low), None)


def place_only(text: str | None, street_read: bool, localities: list[str]) -> dict | None:
    """The turn names only WHERE — a served city, a district, a village of the registry — and
    no street or number: {"locality": registry name or None, "district": bool}. None otherwise."""
    low = _fold(text or "")
    if not low or any(ch.isdigit() for ch in low):
        return None
    if street_read or any(_fold(w) in low for w in vocab("street_kind_words")):
        return None
    district = any(m in low for m in vocab("district_words"))
    city = vocab("district_city")[0]
    found = [n for n in localities if _fold(n)[: max(4, len(_fold(n)) - 3)] in low]
    # A village wins over the district's city („Šiaulių rajonas, Ginkūnai").
    locality = next((n for n in found if n != city), found[0] if found else None)
    if locality is None and not district:
        return None
    return {"locality": locality, "district": district}


def _place(text: str, street_read: bool, localities: list[str]) -> tuple[str | None, bool]:
    """The locality a place-only answer names (a district alone is the district's own name),
    and whether one was named at all."""
    place = place_only(text, street_read, localities)
    if place is None:
        return None, False
    locality = place.get("locality")
    if place.get("district") and (locality is None or locality == vocab("district_city")[0]):
        locality = vocab("district_name")[0]
    return locality, True


def spell_prefix(text: str | None) -> str:
    """First letters from an anchor-word spelling. Two spoken forms exist:
    "K kaip Kaunas" (the letter BEFORE "kaip") and the caller's spontaneous
    "taip kaip tėtis, ir kaip Ignas" (the anchor AFTER "kaip"). Per pair: a single-letter
    token before "kaip" wins; else the first letter of the word after it. Without any
    "kaip", every word's first letter counts ("Kaunas Upė" -> "ku")."""
    toks = [t.strip(".,!?-").lower() for t in (text or "").split() if t.strip(".,!?-")]
    if not toks:
        return ""
    letters: list[str] = []
    anchor = vocab("spell_anchor")[0]
    if anchor in toks:
        for i, t in enumerate(toks):
            if t != anchor:
                continue
            before = toks[i - 1] if i > 0 else ""
            after = toks[i + 1] if i + 1 < len(toks) else ""
            if len(before) == 1 and before.isalpha():
                letters.append(before)
            elif after.isalpha():
                letters.append(after[0])
    else:
        letters = [t[0] for t in toks if t.isalpha() and len(t) >= 2]
    return "".join(letters)


def _spelled(text: str) -> bool:
    return f" {vocab('spell_anchor')[0]} " in f" {text.lower()} "


def spelled_unasked(text: str) -> bool:
    """The caller spells without being asked: at least two letter pairs, each a short word
    (the letter or its sound: „T", „taip", „ir") then „kaip" and an anchor word
    („Taip kaip Tomas ir kaip Ieva"). „Kaip ir sakiau, kaip visada" or „Ne taip kaip
    anksčiau" is speech, not spelling."""
    toks = [t.strip(".,!?-").lower() for t in (text or "").split() if t.strip(".,!?-")]
    anchor = vocab("spell_anchor")[0]
    pairs = 0
    for i, t in enumerate(toks):
        if t != anchor or i == 0 or i + 1 >= len(toks):
            continue
        before, after = toks[i - 1], toks[i + 1]
        if before.isalpha() and len(before) <= 4 and after.isalpha() and len(after) >= 3:
            pairs += 1
    return pairs >= 2


def spells_letters(text: str) -> bool:
    """The caller spells letter by letter: at least two pairs of ONE letter, „kaip" and an
    anchor word („V kaip Vilnius, I kaip Ignas"). Stricter than `spelled_unasked`, where „taip"
    or „ir" may stand for the letter: here no speech („ne taip kaip Vilniuje, o kaip Kaune")
    passes for a spelling."""
    toks = [t.strip(".,!?-…").lower() for t in (text or "").split() if t.strip(".,!?-…")]
    anchor = vocab("spell_anchor")[0]
    pairs = sum(
        1
        for i, t in enumerate(toks)
        if t == anchor
        and 0 < i < len(toks) - 1
        and len(toks[i - 1]) == 1
        and toks[i - 1].isalpha()
        and len(toks[i + 1]) >= 3
    )
    return pairs >= 2


def introduces_caller(text: str, names: list[str]) -> bool:
    """„Petras, nuomininkas", „Jonas, aš sutartį sudaręs": the caller says who they are."""
    low = text.lower()
    marks = [m for group in vocab_map("caller_relation_marks").values() for m in group]
    if any(m in low for m in (*marks, *vocab("caller_not_holder"))):
        return True
    known = {_fold(n) for n in names}
    return any(_fold(w.strip(".,!?")) in known for w in text.split())


def raw_street(text: str, ctx: dict[str, Any]) -> str | None:
    """The street was asked and no registry street was read: the word the caller said is
    kept as heard, so the registry can be searched around it in the known locality
    („Žėmo" in Ginkūnai → „Žeimių g.?")."""
    if any(ch.isdigit() for ch in text) or not ctx.get("city_known"):
        return None  # no locality to search around: „Andrius" is not a street to look up
    if introduces_caller(text, ctx.get("note_names") or []):
        return None
    if len(text.split()) > limits.get("short_utterance_max_words"):
        return None  # a sentence, not a street said alone — the model reads those
    skip = tuple(_fold(w) for w in vocab("ident_not_a_street"))
    words = [w.strip(".,!?") for w in text.split()]
    words = [w for w in words if len(w) >= 4 and w.isalpha() and not _fold(w).startswith(skip)]
    return max(words, key=len) if words else None


def pick(text: str, choices: list[str], *, locality: bool) -> str | None:
    """The choice the caller named: by name or by position („antrą")."""
    from ...tooling.address_matching import locality_match_score, street_match_score

    if not choices:
        return None
    low = _fold(text)
    for i, words in enumerate(vocab("choice_ordinals")):
        if i < len(choices) and any(_fold(w) in low for w in words.split("|")):
            return choices[i]
    score = locality_match_score if locality else street_match_score
    scored = []
    for choice in choices:
        best = max(
            (score(tok, choice) for tok in text.replace(",", " ").split() if len(tok) >= 3),
            default=0.0,
        )
        scored.append((best, choice))
    scored.sort(key=lambda x: x[0], reverse=True)
    if scored and scored[0][0] >= limits.get("ident_choice_match_min"):
        return scored[0][1]
    return None


def says_same(text: str) -> bool:
    """„Tas pats", „jau sakiau" said as words — never „ne tas pats" nor inside other words."""
    tokens = [t.strip(".,!?…—-") for t in _fold(text).split()]
    negations = {_fold(w) for w in vocab("negation_prefixes")}
    for marker in vocab("ident_same_address"):
        words = _fold(marker).split()
        for i in range(len(tokens) - len(words) + 1):
            if tokens[i : i + len(words)] == words and (i == 0 or tokens[i - 1] not in negations):
                return True
    return False


def says_said_before(text: str) -> bool:
    """„Jau sakiau", „3 kartą jau sakau", „nebesakysiu": the caller already gave it."""
    return says_same(text) or has_marker(text, vocab("ident_said_before"))


# --- the reader -----------------------------------------------------------------------------------


def _parts(exp: Expectation, text: str) -> tuple[list[Part], list[str]]:
    """The parts and signals the rules see in this reply."""
    from ...perceive.caller import name_in_passing

    ctx = exp.context
    step = ctx.get("step")
    parts: list[Part] = []
    signals: list[str] = []

    def add(key: str, value: Any) -> None:
        if value not in (None, ""):
            parts.append(Part(key=key, value=str(value), quote=text.strip()))

    asked_spelling = bool(ctx.get("spell")) and _spelled(text)
    letters = spells_letters(text)
    heard = {} if asked_spelling else dict(ctx.get("address_reading") or {})
    spelling = (
        asked_spelling
        or (step == "ask_street" and spelled_unasked(text))
        or (letters and step in ADDRESS_STEPS and not heard.get("street"))
    )
    if spelling:
        # The letters are the street; a house or flat said with them unasked still counts.
        heard = {k: v for k, v in heard.items() if k in ("house", "apartment")}
    if (
        step in ("ask_apartment", "apartment_again")
        and heard.get("house")
        and not (heard.get("street") or heard.get("apartment") or heard.get("anchored"))
        and ctx.get("house_known")
    ):
        # The flat was asked and the caller says only a number („5"): that number is the flat.
        heard["apartment"], heard["house"] = heard["house"], None
    for key in ADDRESS:
        add(key, heard.get(key))
    if spelling:
        signals.append("spelling")
        add("spelled", spell_prefix(text))
    add("name", name_in_passing(text, ctx.get("street_names") or []))
    if ctx.get("anamnesis_open"):
        from ...perceive.nlu import extract_anamnesis

        story = extract_anamnesis(text)
        if story.get("when") not in (None, "unknown") or story.get("trigger"):
            add("anamnesis_when", story.get("when"))
            add("anamnesis_trigger", story.get("trigger"))
            add("anamnesis", text.strip()[:200])
    code, lettered = read_account_code(text)
    add("account_code", code)
    if lettered:
        signals.append("code_lettered")
    no_code = says_no_code(text)
    if names_code(text) and not no_code:
        signals.append("names_code")
    if step in FAMILIES["ident_code"]:
        if has_marker(text, vocab("account_code_wait")):
            signals.append("code_wait")
        if has_marker(text, vocab("served_city_stems")):
            signals.append("served_city")
    choice = pick(text, exp.choices or [], locality=bool(ctx.get("locality_choice")))
    if not (spelling or letters or choice):
        # „V kaip Vilnius, I kaip Ignas" spells letters at any step, and „Vilniaus" picks the
        # offered Vilniaus g.: neither names a city.
        add("city_outside", unserved_city(text))
    if not heard.get("city") and not spelling:
        locality, named = _place(text, bool(heard.get("street")), ctx.get("localities") or [])
        add("place", locality)
        if named:
            signals.append("place_named")
    add("choice", choice)
    if has_marker(text, vocab("offer_this_address")):
        signals.append("this_address")
    if says_same(text):
        signals.append("same_address")
    if says_said_before(text):
        signals.append("said_before")
    return parts, signals


def read_ident(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """Every identification family: the kind as the phase read it, the parts, the signals."""
    from ...decide.rules.head import refuses_to_continue
    from ...perceive.detectors import detect_farewell, is_real_question

    parts, signals = _parts(exp, text)
    ctx = exp.context
    step = ctx.get("step")
    has_value = any(p.key in ADDRESS for p in parts)

    def done(kind: AnswerKind, value: str | None = None, strong: bool = True):
        return _reading(exp, text, kind, value, parts, signals), strong

    if detect_farewell(text) or refuses_to_continue(text):
        return done(AnswerKind.FAREWELL)
    if any(m in text.lower() for m in vocab("address_refused")):
        return done(AnswerKind.REFUSAL, "no_address")
    # No code to give: to the code question any „ne"; to the whole-address-again question only
    # when the code is named („Neturiu jokio kodo"), a bare „ne" there is no to the address.
    if says_no_code(text) and "code_wait" not in signals:
        stems = tuple(_fold(w) for w in vocab("account_code_words"))
        named = any(w.startswith(stems) for w in _words(text))
        if step in FAMILIES["ident_code"] or (exp.question_id == "ident_again" and named):
            return done(AnswerKind.REFUSAL, "no_code")
    if "spelling" in signals:
        return done(AnswerKind.VALUE)  # „Ž kaip Žemaitija" is letters, not a question
    verdict = yes_no(text)
    long_reply = len(text.split()) > limits.get("fast_read_max_words")
    weak = exp.consensus and long_reply
    if verdict == "no":
        return done(AnswerKind.NO, strong=not (weak and not has_value))
    if verdict == "yes" and not has_value:
        return done(AnswerKind.YES, strong=not weak)
    if is_real_question(text) and not has_value:
        return done(AnswerKind.QUESTION)
    if has_value or verdict == "yes":
        if verdict == "yes":
            signals.append("yes_word")
        return done(AnswerKind.VALUE)
    if any(p.key in ("account_code", "city_outside", "place", "choice", "spelled") for p in parts):
        return done(AnswerKind.VALUE)
    if signals and set(signals) & {"names_code", "code_wait", "same_address"}:
        return done(AnswerKind.OTHER_ANSWER)
    # Nothing the rules can tell: the model reads it — when the reply is long enough to.
    short = len(text.split()) < limits.get("ident_reader_min_words")
    raw = raw_street(text, ctx) if step in ("ask_street", "ask_address") else None
    if raw:
        parts.append(Part(key="street_raw", value=raw, quote=text.strip()))
        parts.append(Part(key="street_garble", value=_fold(raw), quote=text.strip()))
    return done(AnswerKind.UNCLEAR, strong=short)


def read_name_confirm(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """„Ar teisingai išgirdau — jūsų vardas X?": whose the contract is (OTHER_ANSWER with the
    relation), the name refused, a correction (VALUE with the name), no, yes, or a question /
    something else (the name stands). Rules only: the name is the caller's own word."""
    from ...perceive.caller import (
        detect_caller_relation,
        extract_caller_name,
        reports_the_case,
    )
    from ...perceive.detectors import (
        detect_farewell,
        detect_yes_no,
        is_hesitant_yes,
        is_real_question,
    )
    from ...resolution import Outcome

    if detect_farewell(text):
        return _reading(exp, text, AnswerKind.FAREWELL), True
    relation = detect_caller_relation(text)
    if relation in ("family", "tenant", "helper", "other"):
        # „Žmonos vardu sutartis" — the name stands, and the contract question is answered
        # before it was asked.
        part = Part(key="relation", value=relation, quote=text.strip())
        return _reading(exp, text, AnswerKind.OTHER_ANSWER, parts=[part]), True
    low = text.lower()
    if any(m in low for m in vocab("caller_name_refused")):
        return _reading(exp, text, AnswerKind.REFUSAL, "no_name"), True
    asking = is_real_question(text)
    # „Mhm nu" — still thinking: no yes; the name stands unconfirmed and the turn goes on.
    hesitant = is_hesitant_yes(text)
    answer = None if hesitant else detect_yes_no(text)
    names_self = any(m in low for m in vocab("caller_own_name_markers"))
    tokens = [t.strip(".,!?") for t in low.split() if t.strip(".,!?")]
    yes_like = tuple(vocab("name_check_yes_like"))
    if answer is None and tokens and len(tokens) <= 2 and not asking and not hesitant:
        # „Teiks." is speech's „tiks" — a yes, not a new name. The first word is enough.
        if tokens[0].startswith(yes_like):
            answer = Outcome.YES
    # A correction is a name given AS one: after „ne", with „mano vardas", or the reply is the
    # name alone. „Taip. Visingai žiūrėtum." confirms — its stray word is no new name.
    # A bare „Lemputės dega" tells about the fault: no name in it, whatever word is capitalized.
    bare_name = answer is not Outcome.YES and len(tokens) <= 2 and not reports_the_case(text)
    correcting = not asking and (answer is Outcome.NO or names_self or bare_name)
    corrected = extract_caller_name(text) if correcting else None
    if corrected and corrected.lower().startswith(yes_like):
        corrected = None  # a misheard „tinka / teisingai" is never the name
    held = str(exp.context.get("name") or "").lower()
    denied = ["not_me"] if held and re.search(rf"\bne {re.escape(held)}\b", low) else []
    if corrected and corrected.lower() != held:
        part = Part(key="name", value=corrected, quote=text.strip())
        own = ["names_self"] if names_self else []
        return _reading(
            exp, text, AnswerKind.VALUE, corrected, parts=[part], signals=own + denied
        ), True
    if (answer is Outcome.NO or denied) and not asking:
        return _reading(exp, text, AnswerKind.NO, signals=denied), True
    if asking and denied and re.search(rf"\bar ne {re.escape(held)}\b", low):
        denied = []  # „Ar ne Tomas sutartis?" asks; it objects to nothing
    if asking and (names_self or denied):
        # „Ne, aš ne Tomas, o kiek skolingas?": a question, and the objection stays on it.
        own = extract_caller_name(text) if names_self else None
        if own and (own.lower() == held or own.lower().startswith(yes_like)):
            own = None
        parts = [Part(key="name", value=own, quote=text.strip())] if own else []
        signals = (["names_self"] if own else []) + denied
        return _reading(exp, text, AnswerKind.QUESTION, parts=parts, signals=signals), True
    if answer is not Outcome.YES:
        kind = AnswerKind.QUESTION if asking else AnswerKind.OTHER_ANSWER
        return _reading(exp, text, kind), True
    return _reading(exp, text, AnswerKind.YES), True


READERS = {**dict.fromkeys(FAMILIES, read_ident), "name_confirm": read_name_confirm}


# --- after any reading (rules or model) -------------------------------------------------------


def side_facts(exp: Expectation, text: str) -> list[SideFact]:
    """The identify turns leave the client facts to the perception pass that still runs."""
    return []


def adjust(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading


def check_value(exp: Expectation, text: str, reading: Reading) -> Reading:
    return reading


def _digits_said(text: str) -> str:
    from ...contract.locale import lang

    return re.sub(r"\D", "", text) + " " + re.sub(r"\D", "", lang().normalize_numbers(text))


def check_part(exp: Expectation, text: str, part: Part) -> Part | None:
    """A model's part stands on the caller's words: a number only from digits or number words
    said, a code only as the caller's digits, a confident enough reading."""
    if part.confidence < limits.get("ident_reader_min_confidence"):
        return None
    if part.key in ("house", "apartment"):
        digits = re.sub(r"\D", "", part.value)
        said = _digits_said(text)
        return part if digits and digits in said else None
    if part.key == "account_code":
        code, _ = read_account_code(part.value)
        if not code:
            return None
        digits = re.sub(r"\D", "", code)
        return part.model_copy(update={"value": code}) if digits in _digits_said(text) else None
    if part.key == "name":
        # A name in passing only from a sentence that introduces one („mano vardas", „čia …",
        # „aš esu"): „D. Devinis." to the house question is no name (#113).
        if not has_name_marker(text):
            return None
        return part.model_copy(update={"value": part.value.strip().capitalize()})
    return part


def has_name_marker(text: str | None) -> bool:
    """The words introduce the speaker (`caller_intro_markers`, `caller_own_name_markers`; a
    marker starts a word, a stem such as „mano pavard" may go on)."""
    low = (text or "").lower()
    markers = {*vocab("caller_intro_markers"), *vocab("caller_own_name_markers")}
    return any(re.search(rf"(?<!\w){re.escape(m.strip())}", low) for m in markers if m.strip())
