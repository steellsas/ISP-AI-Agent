"""Rule readers for the ticket contact questions (D-29, T20).

The closed, short answers are read here without the model: a number, „tinka šis", „bet kada",
„neregistruokit". Each reader returns a `Reading` and whether it is STRONG (taken as it is) or
only a fallback for when the model cannot read the turn. The value parsers (`hours_words`, the
phone grounding) are the ones the contact dialogue used before the layer, moved here unchanged.
"""

from __future__ import annotations

import re

from ...contract import limits
from ...contract.locale import vocab, vocab_map
from ..contracts import AnswerKind, Expectation, Reading, SideFact

# Laiko atsakymo skaitymas (hours_words): paliekam tik raides, skaitmenis, dvitaškį ir brūkšnį.
_CLEAN_RE = re.compile(r"[^\w\s:\-\u2013]")
_SPACE_RE = re.compile(r"\s+")
_HOUR = r"(\d{1,2})(?::\d{2})?"
_HOUR_RE = re.compile(_HOUR)
_NUO_IKI_RE = re.compile(r"(?:nuo\s+)?" + _HOUR + r"[^\d]{0,14}?iki\s+" + _HOUR)
_DASH_RE = re.compile(_HOUR + r"\s*[-\u2013]\s*" + _HOUR)
_PO_RE = re.compile(r"(po)\s+(?:\w+\s+){0,2}?" + _HOUR)
_IKI_RE = re.compile(r"(iki)\s+(?:\w+\s+){0,2}?" + _HOUR)
_APIE_RE = re.compile(r"(apie)\s+(?:\w+\s+){0,2}?" + _HOUR)


def hours_words(text: str) -> str:
    """Kada skambinti — perskaitoma eilutė, arba "" jei atsakyme laiko nėra.

    „na dvylikos, iki trilykos, valandos" ar „6 00 123 0" atrodo „patikimi", nes turi
    skaitmenį ar žodį „val", bet meistrui neperskaitomi, tad laikas SURENKAMAS: valandų
    žodžiai paverčiami skaičiais (ASR juos darko, tad lyginama žodžio pradžia), o iš jų
    statoma „nuo 12 iki 13 val.", „po 17 val." arba dienos dalis („bet kada", „vakarais").
    Neperskaitomas atsakymas grąžina "" — tada suveikia esamas vienas perklausimas, o po jo
    „bet kada".
    """
    text, heard = _daypart_heard(text or "")
    low = _CLEAN_RE.sub(" ", text.lower())
    low = _SPACE_RE.sub(" ", low).strip()
    if not low:
        return ""
    words = vocab_map("hour_words")
    spelled = [
        next((digits for stem, digits in words.items() if token.startswith(stem)), token)
        for token in low.split()
    ]
    low = " ".join(spelled)
    anytime = any(w in low for w in vocab("hours_anytime_words"))
    when = [w for w in vocab("hours_when_words") if w in low]
    # The day and the part of the day are part of WHEN: „Nuo 5 iki 6 vakare" is not „nuo 5
    # iki 6 val." (a technician would call at five in the morning), „Rytoj, nuo 8 iki 10"
    # keeps „rytoj", and „darbo laiku" is not „bet kada".
    day = next((d for stem, d in vocab_map("hours_day_words").items() if stem in low), "")
    pm = any(w in low for w in vocab("hours_pm_words"))
    prefix = f"{day} " if day else ""

    def _clock(hour: int) -> int:
        return hour + 12 if pm and hour < 12 else hour

    span = _NUO_IKI_RE.search(low) or _DASH_RE.search(low)
    if span:
        first, second = int(span.group(1)), int(span.group(2))
        if second < first and second + 12 <= 24:
            second += 12  # „nuo 12 iki 1" runs into the afternoon: 12–13
        if first <= 24 and second <= 24:
            return f"{prefix}nuo {_clock(first)} iki {_clock(second)} val."
    one = _PO_RE.search(low) or _IKI_RE.search(low) or _APIE_RE.search(low)
    if one and int(one.group(2)) <= 24:
        return f"{prefix}{one.group(1)} {_clock(int(one.group(2)))} val."
    if any(w in low for w in vocab("hours_workday_words")):
        return f"{prefix}darbo laiku"
    if anytime:
        return f"{prefix}bet kada"
    if when and heard:
        # „Vakarė, apsakė": the words around a garbled part of the day are no time either.
        return f"{prefix}{heard}"
    if when:
        # Dienos dalis perskaitoma ir kliento žodžiais („per pietus arba ryte"), tad sakinys su
        # ja paliekamas, o ne suvienodinamas iki vieno žodžio.
        said = _hours_only(_SPACE_RE.sub(" ", re.sub(r"[?!]", " ", text or "")).strip(" .,"))
        return said if len(said.split()) <= 6 else when[0]
    hours = [int(h) for h in _HOUR_RE.findall(low) if int(h) <= 24]
    if len(hours) == 1:
        return f"{prefix}apie {_clock(hours[0])} val."
    return ""  # nei laiko, nei dienos dalies — perklausiam


def _daypart_heard(text: str) -> tuple[str, str]:
    """The answer with a part of the day as speech recognition wrote it („Vokarė") replaced by
    the word itself („vakare"), and that word ("" when none was replaced)."""
    heard = vocab_map("hours_daypart_heard")
    when = vocab("hours_when_words")
    alone = set(vocab("hours_daypart_alone"))
    single = len(re.findall(r"\w+", text)) == 1
    found = ""

    def _swap(m: re.Match) -> str:
        nonlocal found
        word = m.group(0).lower()
        if any(word.startswith(w) for w in when) or (word in alone and not single):
            return m.group(0)
        canon = next((c for stem, c in heard.items() if word.startswith(stem)), None)
        if canon is None:
            return m.group(0)
        found = found or canon
        return canon

    return re.sub(r"\w+", _swap, text), found


def clear_hours(text: str | None) -> str:
    """The time to call said where it was not asked for („Bet kada" to the number question): only
    words of time and of calling, and a figure only with „val.", „po", „nuo", „iki", „apie" or as
    18:30. „Butas 5", „Dainų 60-7", „Vakar nuo 18:30" and „Kada skambinsit?" are no such time."""
    low = _PHONE_RUN_RE.sub(" ", without_phone((text or "").lower()))
    words = re.findall(r"[^\W\d_]+", low)
    if not words and not re.search(r"\d:\d\d", low) or "kada" in words and "bet" not in words:
        return ""
    known = tuple(
        w
        for name in ("hours_when_words", "hours_anytime_words", "hours_workday_words")
        for phrase in vocab(name)
        for w in phrase.split()
        if len(w) > 2
    )
    stems = (
        *known,
        *vocab_map("hour_words"),
        *vocab_map("hours_day_words"),
        *vocab("hours_calling_words"),
    )
    plain = {*vocab("hours_glue_words"), *vocab("hours_said_fillers")}
    if any(w == "vakar" or not (w in plain or w.startswith(stems)) for w in words):
        return ""
    figure = bool(re.search(r"\d", low)) or any(
        w.startswith(tuple(vocab_map("hour_words"))) for w in words
    )
    marked = re.search(r"\d:\d\d", low) or {"po", "nuo", "iki", "apie"} & set(words)
    if figure and not marked and not any(w.startswith("val") for w in words):
        return ""
    return hours_words(_clean_hours(low))[:80]


def said_hours(text: str | None) -> str:
    """The caller's answer as it goes on the ticket when no time could be read from it — only
    when it speaks of a time („Kai grįšiu iš darbo"); "" for „Nežinau" or a fault report."""
    said = _clean_hours(text or "")
    low = said.lower()
    if not (re.search(r"\d", said) or any(m in low for m in vocab("contact_hours_marks"))):
        return ""
    return said[:80]


def _hours_only(text: str) -> str:
    """Keep the part of the answer that says WHEN.

    A caller answers a whole thought — "Galit meistrą registruoti. Nuo 12 iki 1" — and all of
    it would land on the ticket and be read back to them. Sentences with a time stay, the rest
    goes; when nothing looks like a time, the answer is kept whole.
    """
    parts = [p.strip(" .,") for p in re.split(r"(?<=[.!?])\s+", text) if p.strip(" .,")]
    if len(parts) < 2:
        return text
    marks = vocab("contact_hours_marks")
    kept = [p for p in parts if re.search(r"\d", p) or any(m in p.lower() for m in marks)]
    return " ".join(kept) if kept else text


def _clean_hours(text: str) -> str:
    """The hours answer without STT punctuation — „Bet kada? Bet kurio laiko?" carries „?"
    mid-string, and none of it belongs on the ticket or in the announce."""
    clean = (text or "").strip().strip(" .?!,")
    return re.sub(r"\s+", " ", re.sub(r"[?!]", " ", clean)).strip(" .,")


# A run of digits long enough for a phone number.
_PHONE_RUN_RE = re.compile(r"\+?\d(?:[\s\-]*\d){7,}")
_PHONE_COMMA_RE = re.compile(r"\+?\d(?:[\s,\-]*\d){7,}")
_DATE_RE = re.compile(r"(?:19|20)\d\d[\s.\-]*(?:0?[1-9]|1[0-2])[\s.\-]*(?:0?[1-9]|[12]\d|3[01])")


def _phone_run(text: str) -> str | None:
    """The phone number in the text, as it stands there: „868 321 007", „868, 321, 007"."""
    for pattern in (_PHONE_RUN_RE, _PHONE_COMMA_RE):
        for run in pattern.findall(text):
            if re.fullmatch(r"(?:370|8|0)?[3-7]\d{7}", re.sub(r"\D", "", run)):
                return run
    return None


def dialable(text: str | None) -> str | None:
    """A Lithuanian phone number in the words, as said: +370, 8 or 0 before it, or its eight
    digits alone. A date, a sum or a contract number is none."""
    from ...contract.locale import lang

    for heard in (text or "", lang().normalize_numbers(text or "")):
        run = _phone_run(heard)
        if run:
            return re.sub(r"[^\d+]", "", run)
    return None


def without_phone(text: str) -> str:
    run = _phone_run(text)
    return text.replace(run, " ", 1) if run else text


def other_number(text: str | None) -> bool:
    """„Skambinkite kitu numeriu", „Ne šiuo, kitu telefonu" — not „kokiu numeriu?", nor „kitu
    numeriu nereikia"."""
    from ...perceive.detectors import is_real_question, starts_a_word

    return (
        starts_a_word(text, vocab("other_number"))
        and not is_real_question(text)
        and not turns_down_other(text)
    )


def turns_down_other(text: str | None) -> bool:
    """„Kitu numeriu nereikia", „Ne kitu numeriu, šituo": the number they call from fits."""
    from ...perceive.detectors import starts_a_word

    other = vocab("other_number")
    if not starts_a_word(text, other):
        return False
    own = starts_a_word(text, vocab("own_number_words"))
    for clause in re.split(r"[.,;!?]", text or ""):
        refused = starts_a_word(clause, vocab("other_number_not_needed"))
        if (
            refused
            and starts_a_word(clause, other)
            and not starts_a_word(clause, vocab("own_number_words"))
        ):
            return True
    return own and not starts_a_word(text, other, not_after=vocab("handover_negation"))


_DIGIT_RUN_RE = re.compile(r"\d[\d\s\-]*\d|\d")


def _said_numbers(text: str) -> set[str]:
    """The numbers the caller said — each run of digits („8 612 34567") as one number, as
    written and with spoken number words read as digits."""
    from ...contract.locale import lang

    raw = text or ""
    runs = _DIGIT_RUN_RE.findall(raw) + _DIGIT_RUN_RE.findall(lang().normalize_numbers(raw))
    return {re.sub(r"\D", "", run) for run in runs}


def _national(digits: str) -> str:
    """A Lithuanian number without its country code or trunk prefix (370… / 8…)."""
    if digits.startswith("370") and len(digits) == 11:
        return digits[3:]
    if digits.startswith("8") and len(digits) == 9:
        return digits[1:]
    return digits


def _same_phone(a: str, b: str) -> bool:
    return _national(re.sub(r"\D", "", a)) == _national(re.sub(r"\D", "", b))


def _grounded_phone(value: str, user_input: str) -> str | None:
    """The ticket reader's number, when the caller said that whole number; else None."""
    digits = re.sub(r"\D", "", value or "")
    if len(digits) < 6:
        return None
    if any(_national(digits) == _national(said) for said in _said_numbers(user_input)):
        return re.sub(r"[^\d+]", "", value)[:20]
    return None


def _hours_grounded(value: str, user_input: str) -> bool:
    """The ticket reader's hours are made of the caller's words: every number is one they
    said, and every word shares its stem with one of theirs (Lithuanian endings change:
    „ryte" / „ryto", „pietų" / „pietus"); short words („po", „iki") must match whole."""
    from ...contract.locale import lang

    value_low = lang().normalize_numbers(value or "").lower()
    said_low = lang().normalize_numbers(user_input or "").lower()
    if not set(re.findall(r"\d+", value_low)) <= set(re.findall(r"\d+", said_low)):
        return False
    said_words = re.findall(r"[^\W\d_]+", said_low)
    glue = set(vocab("hours_glue_words"))
    for word in re.findall(r"[^\W\d_]+", value_low):
        if word in glue:
            continue
        if len(word) <= 2:
            if word not in said_words:
                return False
            continue
        stem = word[: 3 if len(word) <= 4 else 4]
        if not any(w.startswith(stem) for w in said_words):
            return False
    return True


def same_phone(a: str | None, b: str | None) -> bool:
    """Two numbers are the same line (country code and trunk prefix aside)."""
    return bool(a and b) and _same_phone(a, b)


def says_same_number(text: str | None) -> bool:
    """The caller's own words take the number they call from („Taip", „tinka tas pats")."""
    from ...perceive.detectors import detect_ticket_consent, is_hesitant_yes, is_real_question

    low = (text or "").lower()
    if is_hesitant_yes(text):
        return False  # „Mhm nu" — still thinking, not agreeing
    if any(w.startswith("ne") for w in low.split()):
        return False  # „Ne, ne šis" / „netinka" — the model reads what they want instead
    if is_real_question(text):
        return False  # „Kada skambinsit, į tą patį?" asks, it does not agree
    return detect_ticket_consent(text) == "yes" or any(w in low for w in vocab("same_number_words"))


def _opens_with_a_yes(text: str) -> bool:
    first = re.split(r"[.,;!?]", text.strip())[0]
    return says_same_number(first) or text.lower().split()[:1] == ["taip"]


def keep_solving(text: str | None) -> bool:
    """A ticket refusal that CARRIES solving content („Ne, tai mes pajunkim tą kompiuterį…") —
    the caller refuses the REGISTRATION, not the help. An explicit registration demand is never
    one; a solving mark counts only when its word is not itself negated („nebesprendžiam")."""
    from ...evidence import extract_client_facts
    from ...perceive.detectors import detect_refuse_or_ticket

    if detect_refuse_or_ticket(text) == "demand":
        return False
    low = (text or "").lower()
    if bool(extract_client_facts(text)):
        return True
    for token in low.split():
        word = token.strip(".,!?…")
        if any(m in word for m in vocab("continue_solving_marks")) and not word.startswith(
            vocab("negation_prefixes")
        ):
            return True
    return False


def hours_value(llm_value: str | None, text: str) -> str:
    """The hours for the ticket when the model read `llm_value`: a clock time in the caller's
    own words is final; „bet kada" or a part of the day may be narrowed by the model's value only
    when that value is itself made of their words. "" = no hours in the answer."""
    own = _clean_hours(text)
    said = re.sub(r"[?!]", " ", llm_value or "").strip(" .,")
    when = hours_words(own)
    if said and not re.search(r"\d", when) and _hours_grounded(said, text):
        when = hours_words(said) or when or _hours_only(said)
    return when[:80]


def grounded_phone(value: str | None, text: str) -> str | None:
    """The model's number, when the caller said that whole number; else None."""
    return _grounded_phone(value or "", text)


def said_numbers(text: str | None) -> set[str]:
    return _said_numbers(text or "")


# --- the readers ------------------------------------------------------------------------------


def _short(text: str) -> bool:
    from ...perceive.detectors import detect_confusion

    return len(text.split()) <= limits.get("fast_read_max_words") and not detect_confusion(text)


def _reading(
    exp: Expectation,
    text: str,
    kind: AnswerKind,
    value: str | None = None,
    signals: list[str] | None = None,
) -> Reading:
    if kind is AnswerKind.QUESTION:
        from .debt import asks_amount, asks_last_payment

        # „O kiek aš skolingas?" during a debt registration: the engine says the figure (K11).
        asked = (("asks_amount", asks_amount), ("asks_last_payment", asks_last_payment))
        signals = [*(signals or []), *(name for name, asks in asked if asks(text))]
    return Reading(
        signals=signals or [],
        question_id=exp.question_id,
        kind=kind,
        value=value,
        quote=text.strip(),
        source="rule",
        confidence=1.0,
        utterance=text,
    )


def _digits(text: str) -> str | None:
    """A number of six digits or more, said as digits or as number words (the „+" kept);
    content beats form."""
    from ...contract.locale import lang

    phone = dialable(text)
    if phone:
        return phone[:20]  # „868321007 po 17": the hours are no part of it
    for heard in (text or "", lang().normalize_numbers(text or "")):
        if _DATE_RE.fullmatch(re.sub(r"[^\d\s.\-]", "", heard).strip(" .-")):
            continue  # „2026 12 31"
        said = re.sub(r"[^\d+]", "", heard)
        if len(re.sub(r"\D", "", said)) >= 6:
            return said[:20]
    return None


def side_facts(exp: Expectation, text: str) -> list[SideFact]:
    """Facts the caller said out of turn that the readers can see without the model: answers to
    the steps already walked (`exp.listen`) and the keyword client facts."""
    from ...contract.schema import ModuleCall
    from ...evidence import extract_client_facts
    from ...fact_catalog import allowed_map
    from ...modules import read_answer

    found: dict[str, str] = {}
    for item in exp.listen:
        call = ModuleCall(module=item["module"], args=item.get("args") or {})
        read = read_answer(call, text, device=None)
        if read is not None:
            found.setdefault(read[0], read[1])
    allowed = allowed_map()
    for key, value in extract_client_facts(text).items():
        if value in allowed.get(key, set()):
            found.setdefault(key, value)
    return [SideFact(key=k, value=v, quote=text.strip()) for k, v in found.items()]


def _prefix(exp: Expectation, text: str) -> Reading | None:
    """What every contact question reads first: „I'll call back myself" and, when the caller
    asked for the technician, a change of mind back to the fix."""
    if exp.context.get("technician_choice"):
        from ...decide.rules.case_rule import technician_choice

        if technician_choice(text) == "try":
            return _reading(exp, text, AnswerKind.REFUSAL, "keep_solving")
    low = text.lower()
    if any(m in low for m in vocab("will_call_back_first_person")):
        return _reading(exp, text, AnswerKind.REFUSAL, "call_back")
    return None


def _asks(low: str) -> bool:
    """A question word that starts a word: „ar " is not the end of „dar "."""
    return any(
        re.search(r"(?<!\w)" + re.escape(m), low) for m in vocab("ticket_offscript_question")
    )


def _refusal(exp: Expectation, text: str) -> Reading:
    return _reading(
        exp, text, AnswerKind.REFUSAL, "keep_solving" if keep_solving(text) else "no_ticket"
    )


def read_ticket_phone(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    from ...perceive.detectors import (
        detect_farewell,
        detect_ticket_consent,
        is_backchannel,
        is_bare_negation,
        is_hesitant_yes,
        is_real_question,
    )

    first = _prefix(exp, text)
    if first is not None:
        return first, True
    number = _digits(text)
    if number:
        return _reading(exp, text, AnswerKind.VALUE, number), True
    if is_hesitant_yes(text):
        # „Mhm nu" — still thinking: the number is asked again, never taken as a yes.
        return _unclear(_reading(exp, text, AnswerKind.UNCLEAR), "hesitant_yes"), True
    if other_number(text):
        return _reading(exp, text, AnswerKind.NO, signals=["other_number"]), True
    if turns_down_other(text):
        return _reading(exp, text, AnswerKind.YES), True
    if clear_hours(text) and not says_same_number(text):
        yes = _opens_with_a_yes(text)  # „Taip, bet kada"
        kind = AnswerKind.YES if yes else AnswerKind.UNCLEAR
        return _reading(exp, text, kind, signals=["hours"]), True
    short = _short(text) and "?" not in text
    if says_same_number(text):
        return _reading(exp, text, AnswerKind.YES), short
    low = text.lower()
    bare = is_bare_negation(text)
    said_no = detect_ticket_consent(text) == "no" or bare
    # „Ne, dar pats pabandysiu": a no with solving content refuses the ticket, whatever
    # question word sits in it — the model reads it, this is the reading if it cannot.
    if said_no and not bare and keep_solving(text):
        return _reading(exp, text, AnswerKind.REFUSAL, "keep_solving"), False
    if _asks(low) or is_real_question(text):
        return _reading(exp, text, AnswerKind.QUESTION), False
    if any(m in low for m in vocab("ticket_cancel")):
        return _refusal(exp, text), False
    if detect_farewell(text):
        return _reading(exp, text, AnswerKind.FAREWELL), False
    if detect_ticket_consent(text) == "yes" or is_backchannel(text):
        return _reading(exp, text, AnswerKind.YES), False
    if said_no:
        # Only a bare „Ne" is final; „Nereikia jokios registracijos" may be a refusal of the
        # ticket — the model reads it.
        return _reading(exp, text, AnswerKind.NO), bare and short
    return None


def _anytime_alone(low: str) -> bool:
    """„Bet kada?" — the question mark is the phone line's; only words of calling are left beside
    it („Bet kada galit skambinti?"). „Bet kada jūs atvažiuosit?" still asks."""
    rest, found = low, False
    for said in vocab("hours_anytime_said"):
        if said in rest:
            rest, found = rest.replace(said, " "), True
    words = re.findall(r"\w+", rest)
    return found and all(w.startswith(tuple(vocab("hours_calling_words"))) for w in words)


def _asks_when_we_call(low: str) -> bool:
    """„Kada skambinsit?" to our question when to call."""
    return bool(re.search(r"\bkada\b", low)) and any(
        re.search(rf"\b{m}", low) for m in vocab("hours_we_call")
    )


def read_ticket_hours(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    from ...perceive.detectors import (
        detect_farewell,
        detect_ticket_consent,
        is_backchannel,
        is_bare_negation,
        is_real_question,
    )

    first = _prefix(exp, text)
    if first is not None:
        return first, True
    when = hours_words(_clean_hours(text))
    has_digit = bool(re.search(r"\d", text))
    if when and (has_digit or (_short(text) and "?" not in text)):
        return _reading(exp, text, AnswerKind.VALUE, when[:80]), True
    low = text.lower()
    if when and _anytime_alone(low):
        return _reading(exp, text, AnswerKind.VALUE, when[:80]), True
    if not has_digit and _asks_when_we_call(low):
        return _reading(exp, text, AnswerKind.QUESTION, signals=["asks_call_time"]), True
    if not has_digit and (_asks(low) or is_real_question(text)):
        return _reading(exp, text, AnswerKind.QUESTION), False
    if any(m in low for m in vocab("ticket_cancel")):
        return _refusal(exp, text), False
    if detect_farewell(text):
        return _reading(exp, text, AnswerKind.FAREWELL), False
    if when:
        return _reading(exp, text, AnswerKind.VALUE, when[:80]), False
    if is_bare_negation(text):
        return _reading(exp, text, AnswerKind.NO), False
    if detect_ticket_consent(text) == "yes" or is_backchannel(text):
        # „Taip" carries no time: past the retry it is „bet kada", not the word itself.
        return _reading(exp, text, AnswerKind.YES), False
    return None


def _read_back(exp: Expectation, text: str, *, registered: bool) -> tuple[Reading, bool] | None:
    """The answer to „Užrašiau {numeris} — ar teisingai?", in the order the read-back always
    used: a number beats every word around it, a question beats a yes inside it. A yes carrying
    a fact is a yes (E6 (1)) and the fact rides along (before the registration a finding in it
    reopens the fix); solving content without a yes refuses the ticket before the registration."""
    from ...perceive.detectors import (
        detect_farewell,
        detect_ticket_consent,
        is_backchannel,
        is_bare_negation,
        is_hesitant_yes,
        is_real_question,
    )

    number = _digits(text)
    if number:
        return _reading(exp, text, AnswerKind.VALUE, number), True
    if is_real_question(text):
        return _reading(exp, text, AnswerKind.QUESTION), True
    if is_hesitant_yes(text):
        # „Mhm nu" — still thinking: the read-back is asked again, never taken as a yes.
        return _unclear(_reading(exp, text, AnswerKind.UNCLEAR), "hesitant_yes"), True
    consent = detect_ticket_consent(text)
    yes = consent == "yes" or is_backchannel(text)
    if not registered and not yes and keep_solving(text):
        return _reading(exp, text, AnswerKind.REFUSAL, "keep_solving"), True
    if any(m in text.lower() for m in vocab("ticket_cancel")):
        return _reading(exp, text, AnswerKind.REFUSAL, "no_ticket"), True
    if consent == "no" or is_bare_negation(text):
        return _reading(exp, text, AnswerKind.NO), True
    if yes:
        return _reading(exp, text, AnswerKind.YES), True
    if detect_farewell(text):
        return _reading(exp, text, AnswerKind.FAREWELL), True
    if registered and keep_solving(text):
        return _reading(exp, text, AnswerKind.OTHER_ANSWER), True
    return None


def read_phone_readback(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    first = _prefix(exp, text)
    if first is not None:
        return first, True
    return _read_back(exp, text, registered=False)


def read_post_registration_readback(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    return _read_back(exp, text, registered=True)


def read_post_registration_phone(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """After the registration, with no read-back out: a number said — as a statement or as a
    question („Ar galite skambinti 868…?", E6 (4)) — is a value; a question is a question."""
    from ...perceive.detectors import (
        detect_farewell,
        detect_ticket_consent,
        is_backchannel,
        is_bare_negation,
        is_real_question,
    )

    number = _digits(text)
    if number:
        return _reading(exp, text, AnswerKind.VALUE, number), True
    if is_real_question(text):
        return _reading(exp, text, AnswerKind.QUESTION), True
    # Read here, never by the model: this question does not replace the turn's reading, so a
    # model call would be one more per closing turn, and a number the model heard in fewer than
    # six digits could never be grounded.
    if detect_farewell(text):
        return _reading(exp, text, AnswerKind.FAREWELL), True
    consent = detect_ticket_consent(text)
    if consent == "no" or is_bare_negation(text):
        return _reading(exp, text, AnswerKind.NO), True
    if consent == "yes" or is_backchannel(text):
        return _reading(exp, text, AnswerKind.YES), True
    return _reading(exp, text, AnswerKind.OTHER_ANSWER), True


def read_ticket_cancel_confirm(exp: Expectation, text: str) -> tuple[Reading, bool] | None:
    """„Registruoti, ar tikrai nereikia?": a refusal with solving content goes back to the fix;
    a bare „ne" or a confirmed „nereikia" cancels; anything else resumes."""
    from ...perceive.detectors import is_bare_negation

    if keep_solving(text):
        return _reading(exp, text, AnswerKind.REFUSAL, "keep_solving"), True
    if is_bare_negation(text):
        return _reading(exp, text, AnswerKind.NO), True
    if any(m in text.lower() for m in vocab("ticket_cancel_confirmed")):
        return _reading(exp, text, AnswerKind.REFUSAL, "no_ticket"), True
    return None


READERS = {
    "ticket_phone": read_ticket_phone,
    "ticket_hours": read_ticket_hours,
    "phone_readback": read_phone_readback,
    "ticket_cancel_confirm": read_ticket_cancel_confirm,
    "post_registration_readback": read_post_registration_readback,
    "post_registration_phone": read_post_registration_phone,
}


# --- after any reading (rules or model) -------------------------------------------------------


def adjust(exp: Expectation, text: str, reading: Reading) -> Reading:
    """Question-specific checks on the final reading."""
    from ...barge_in import token_overlap

    q = exp.question_id
    if q == "ticket_cancel_confirm" and reading.source == "llm" and reading.value == "cancel":
        # „cancel" closes the registration: a one-way door the caller's own words must open.
        return _unclear(reading, "llm_cancel")
    if (
        reading.kind == AnswerKind.REFUSAL
        and "keep_solving" in exp.refusals
        and reading.value != "keep_solving"
        and keep_solving(text)
    ):
        # „Dar pabandysiu pats" is a refusal of the ticket that keeps the fix going.
        reading = reading.model_copy(update={"value": "keep_solving"})
    if q == "ticket_phone":
        # Our own offer echoed back with a rising tone („Ar tiks tas, iš kurio skambinu?") is
        # consent, not a question to answer.
        if (
            reading.kind == AnswerKind.QUESTION
            and exp.context.get("caller_id")
            and token_overlap(text, exp.anchor) >= limits.get("echo_overlap_threshold")
        ):
            return reading.model_copy(update={"kind": AnswerKind.YES, "notes": ["echo_consent"]})
        # Only the caller's own words take the number they call from.
        if (
            reading.source == "llm"
            and reading.kind == AnswerKind.YES
            and not says_same_number(text)
        ):
            return _unclear(reading, "yes_not_grounded")
    if q in ("phone_readback", "post_registration_readback") and exp.context.get("after_question"):
        # After a question, a yes / no / unclear answers the read-back only when the reply said
        # the number again; otherwise the read-back is asked again.
        pending = str(exp.context.get("pending") or "")
        repeated = any(len(n) >= 6 and _same_phone(n, pending) for n in _said_numbers(exp.anchor))
        if not repeated and reading.kind in (AnswerKind.YES, AnswerKind.NO, AnswerKind.UNCLEAR):
            return _unclear(reading, "readback_not_repeated")
    return reading


def _unclear(reading: Reading, note: str) -> Reading:
    notes = reading.notes if note in reading.notes else [*reading.notes, note]
    return reading.model_copy(update={"kind": AnswerKind.UNCLEAR, "value": None, "notes": notes})


def check_value(exp: Expectation, text: str, reading: Reading) -> Reading:
    """A model's VALUE kept only when the caller's own words carry it."""
    if reading.kind != AnswerKind.VALUE:
        return reading
    if exp.value_type == "phone":
        number = grounded_phone(reading.value, text)
        if number is None:
            return _unclear(reading, "phone_not_grounded")
        return reading.model_copy(update={"value": number})
    if exp.value_type == "hours":
        when = hours_value(reading.value, text)
        if not when:
            return _unclear(reading, "hours_not_grounded")
        return reading.model_copy(update={"value": when})
    return reading
