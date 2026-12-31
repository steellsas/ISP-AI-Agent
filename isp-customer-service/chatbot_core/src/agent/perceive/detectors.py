"""Keyword and regex readers of one caller utterance — pure functions over the
locale vocabulary (yes/no, restored, farewell, ticket consent, turn intent, …).
They read; the rules that act on a reading live in decide."""

from __future__ import annotations

import re

from ..contract import limits
from ..contract.locale import vocab, vocab_map, vocab_re, vocab_set
from ..resolution import Outcome


def confirms_device_change(text: str | None) -> bool:
    """True if the caller clearly stated they changed/connected a device."""
    if not text:
        return False
    low = text.lower()
    if any(m in low for m in vocab("neg")):
        return False
    return any(m in low for m in vocab("device_change"))


def detect_yes_no(text: str | None) -> Outcome | None:
    """YES / NO / None from a free-text caller reply (Lithuanian). Denials win over
    affirmatives ('routerio nekeičiau' -> NO), so an ambiguous or negative answer
    never advances a CONFIRM step into a binding action."""
    if not text:
        return None
    low = text.lower()
    if any(m in low for m in vocab("neg")):
        return Outcome.NO
    if vocab_re("bare_no").search(low):
        return Outcome.NO
    if any(m in low for m in vocab("pos")):
        return Outcome.YES
    return None


def detect_restored(text: str | None) -> Outcome | None:
    """YES (internet is back) / NO (still down) / None, for the verify_restored
    step. Separate from detect_yes_no because the vocabulary differs and 'neveikia'
    must read as NO even though it contains 'veik'."""
    if not text:
        return None
    low = text.lower()
    if names_a_failure(text, vocab("restored_no")):
        return Outcome.NO
    if vocab_re("bare_no").search(low) or low.strip() in vocab("bare_no_replies"):
        return Outcome.NO
    if any(m in low for m in vocab("restored_yes")):
        return Outcome.YES
    # "jo" only as a standalone word — as a substring it matched "nepadėjo"/"jos"
    # (live 2026-09-11 / S6) and flipped a NO report to YES.
    if vocab_re("bare_yes_jo").search(low):
        return Outcome.YES
    return None


def names_a_failure(text: str | None, words: list[str]) -> bool:
    """„Neveikia", „nepradėjo": one of the failure words. „Dar nepradėjau" is about the caller."""
    low = without_words(text, vocab("not_begun")).lower()
    return any(m in low for m in words)


def names_the_result(text: str | None) -> bool:
    """The internet's state in so many words („neveikia", „atsirado") — not a bare „ne" / „taip",
    which answers the question the step itself asked („Ar matote mygtukus?" — „Ne")."""
    if not text:
        return False
    low = text.lower()
    return names_a_failure(text, vocab("result_no")) or any(m in low for m in vocab("works_words"))


def statements_only(text: str | None) -> str:
    """The sentences that are not questions — „Ar veikia jūsų sistema?" says nothing worked."""
    import re

    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return " ".join(p for p in parts if p and not p.rstrip().endswith("?"))


def says_it_works(text: str | None) -> bool:
    """The caller SAYS the service is back, in a statement and in so many words („veikia",
    „atsirado") — a bare „taip" answers whatever was asked, a question says nothing."""
    low = statements_only(text).lower()
    if not low or names_a_failure(low, vocab("restored_no")):
        return False
    return any(m in low for m in vocab("works_words"))


def says_it_fails(text: str | None) -> bool:
    """The caller says it still does not work, in a statement."""
    low = statements_only(text).lower()
    return names_a_failure(low, vocab("restored_no"))


def detect_reboot_check(text: str | None) -> Outcome | None:
    """YES/NO/None for the S6 post-reboot check ("ar lemputė mirksi?
    pabandykite atsidaryti puslapį"). Dedicated vocabulary: NEGATION WINS
    ("dega, bet nemirksi" = NO), plain "dega" alone is UNCLEAR (a burning
    light is not working internet), the classifier settles the rest via the
    pack's `answers:` glosses."""
    if not text:
        return None
    low = text.lower()
    if any(m in low for m in vocab("reboot_no")):
        return Outcome.NO
    if vocab_re("bare_no").search(low) or low.strip() in vocab("bare_no_replies"):
        return Outcome.NO
    if any(m in low for m in vocab("reboot_yes")):
        return Outcome.YES
    return None


def detect_scope(text: str | None) -> str | None:
    """Route the "all devices or one?" question. Returns 'all', 'phone' (a Wi-Fi-only
    device — phone/tablet/TV), 'computer', or None if unclear. A named single device
    implies scope=one, so we key off the device word first."""
    if not text:
        return None
    low = text.lower()
    if any(m in low for m in vocab("one_phone")) or vocab_re("tv_word").search(low):
        return "phone"
    if any(m in low for m in vocab("one_computer")):
        return "computer"
    if any(m in low for m in vocab("all_mark")):
        return "all"
    # "tik viename" WITHOUT naming the device: scope answered, device not — route to
    # the WHICH-device step ('one'), never guess a device (guessing "computer" once
    # made the agent ask a phone user about cables). Checked AFTER _ALL_MARK so "nei
    # viename" (= none work = all down) is not misread as one.
    if any(m in low for m in vocab("one_mark")):
        return "one"
    return None


def detect_conn(text: str | None) -> str | None:
    """Route "wired or Wi-Fi?". Returns 'wired', 'wifi', or None. Wi-Fi is tested
    FIRST because "belaidis" (wireless) contains "laid". A phone/tablet can only be
    wireless, so naming one answers the question."""
    if not text:
        return None
    low = text.lower()
    if any(m in low for m in vocab("conn_wifi")) or any(m in low for m in vocab("wireless_only")):
        return "wifi"
    if any(m in low for m in vocab("conn_wired")):
        return "wired"
    return None


def detect_port(text: str | None) -> str | None:
    """Route the incoming-cable question. 'wan' (Internet/WAN port — correct) / 'lan'
    (LAN or another port — must move) / None if unclear (stay and re-ask, do NOT
    assume). LAN is tested first so an explicit 'LAN' wins."""
    if not text:
        return None
    low = text.lower()
    if any(m in low for m in vocab("port_lan")):
        return "lan"
    if any(m in low for m in vocab("port_wan")):
        return "wan"
    return None


# Spalvos, kurias klientas gali pavadinti. Ką kiekviena REIŠKIA, sako įrangos katalogas
# (`lights.<name>.means`) — čia tik atpažįstame, kuri pasakyta (4b banga).
LIGHT_COLOURS = ("green", "red", "orange", "blue", "white")


def _colour_words() -> dict[str, tuple[str, ...]]:
    """Colour -> the words a caller uses for it. Named literally, so the knowledge schema test
    can check both directions: no missing list, and no list nobody reads."""
    return {
        "green": vocab("light_colour_green"),
        "red": vocab("light_colour_red"),
        "orange": vocab("light_colour_orange"),
        "blue": vocab("light_colour_blue"),
        "white": vocab("light_colour_white"),
    }


def detect_light_colour(text: str | None) -> str | None:
    """Which colour the caller named, or None. Negation wins: „nedega žalia" is not green."""
    if not text:
        return None
    from ..contract.locale import lang

    low = lang().fold(text)
    if any(m in low for m in vocab("lights_no")) or vocab_re("bare_no").search(low):
        return None
    for colour, words in _colour_words().items():
        if any(lang().fold(m) in low for m in words):
            return colour
    return None


def detect_other_socket(text: str | None) -> str | None:
    """„Pabandykite kitą rozetę. Ar tada užsidega bent viena lemputė?" — "yes" / "no" / None.
    A colour named („dega žalia") is lit too (#155)."""
    label = detect_lights(text)
    if label in (None, "yes", "no"):
        return label
    return "yes"


def _nothing_does_something_else(low: str) -> bool:
    """„Niekas neveikia", „niekas nepasikeitė": „niekas" with another verb is not the lights."""
    words = [w.strip(".,!?…") for w in low.split()]
    return "niekas" in words and any(w.startswith("ne") and len(w) > 3 for w in words)


def detect_lights(text: str | None) -> str | None:
    """Route "is any light on the router lit?".

    A COLOUR is the more precise answer and comes first: „oranžinė" and „žalia" mean different
    things on the same light, and the catalogue knows which (wave 4b). Otherwise 'yes' / 'no' /
    None if unclear.
    """
    text = standing_words(text)  # „Nedega. Ai ne, dega viena": what stands is „dega viena"
    if not text:
        return None
    text = _lights_not_the_blinking(_after_the_no(text))
    colour = detect_light_colour(text)
    if colour:
        return colour
    low = text.lower()
    if any(m in low for m in vocab("lights_no")) or vocab_re("bare_no").search(low):
        return "no"
    # „Jokios … dega" is not Lithuanian: a negative pronoun takes a negated verb, so the
    # „ne" was lost by ASR („Jokios net dega", live 2026-10-07 → read as lit; wave 10, V4).
    if any(m in low for m in vocab("lights_none_pronoun")):
        return None if _nothing_does_something_else(low) else "no"
    if vocab_re("lights_none_digit").search(low):
        return "no"
    if garbled("lights", text):
        return None
    if any(m in low for m in vocab("lights_yes")):
        return "yes"
    return None


def _after_the_no(text: str) -> str:
    """„Ne, dega viena": the „ne" set apart by a comma objects to what was understood, and the
    words after it say what is seen. „Ne dega" and „Ne, nedega" stay a no."""
    found = re.match(r"\W*(?:(?:ai|oi|ne)\W+)*?ne\s*[,.;!]\s*(?=\w)", text, re.IGNORECASE)
    if found is None:
        return text
    rest = text[found.end() :]
    low = rest.lower()
    denied = any(m in low for m in (*vocab("lights_no"), *vocab("lights_none_pronoun")))
    if denied or vocab_re("bare_no").search(low):
        return text
    return rest if any(m in low for m in vocab("lights_yes")) else text


def _lights_not_the_blinking(text: str) -> str:
    """„Dega visos, nė viena nemirksi" without the clause that denies only the blinking, when
    another clause says whether they are lit."""
    clauses = [c for c in re.split(r"(?<=[,.;!?])", text) if c.strip()]
    about_blinking = vocab("lights_blink_denied")
    rest = [c for c in clauses if not any(m in c.lower() for m in about_blinking)]
    lit = (*vocab("lights_yes"), *vocab("lights_no"))
    if len(rest) == len(clauses) or not any(m in c.lower() for c in rest for m in lit):
        return text
    return " ".join(c.strip() for c in rest)


def garbled(fact: str, text: str | None) -> bool:
    """Did ASR leave the answer to this fact unreadable („Net net dega")? Then no reader's value
    for it is taken, the model's neither: the question is asked again."""
    pattern = vocab_map("garbled_answers").get(fact)
    return bool(pattern and text and re.search(pattern, text.lower()))


def detect_have_device(text: str | None) -> str | None:
    """Route "do you have a computer / another router we could plug into?".

    Read CLAUSE BY CLAUSE: "neturiu kito routerio, aš tik kompiuterį turiu" is a YES —
    a computer is exactly what the bridge needs. Scanning the whole sentence for
    "neturiu" answered NO and told the caller nothing could be done, with a usable
    machine sitting right there."""
    return _device_answer(text, vocab("usable_device"))


def detect_panel_device(text: str | None) -> str | None:
    """Tas pats skaitymas, bet TINKAMI įrenginiai kiti: routerio nustatymus atidaro bet kas su
    naršykle — ir telefonas. Tiltui telefonas netinka (nėra kur kišti laido), o
    perkonfigūravimui tinka, tad žodynai du (7 banga, Andrius 2026-10-01: *„klientas turi per
    savo naršyklę suvesti routerio adresą ir tai perkonfigūruoti"*)."""
    return _device_answer(text, vocab("browser_device"))


def _device_answer(text: str | None, words: list[str]) -> str | None:
    """„Ar turite <įrenginį>?" — perskaityta sakinio dalimis, su savo įrenginių žodynu."""
    if not text:
        return None
    low = text.lower()
    clauses = [c for c in vocab_re("clause_split").split(low) if c.strip()]
    saw_device_clause = False
    for c in clauses:
        if not any(d in c for d in words):
            continue
        saw_device_clause = True
        if not any(m in c for m in vocab("device_denial")) and not vocab_re("bare_no").search(c):
            return "yes"  # a device named without being denied — that is enough
    if saw_device_clause:
        return "no"  # every device they mentioned was denied
    # Nieko neįvardijo IR dar daro („Palaukit, pažiūrėsiu, kas čia yra") — tai ne atsakymas.
    # Be šito žodis „yra" tokiame sakinyje reikšdavo „turiu" (7b banga). Įvardijus įrenginį
    # laikas nesvarbu: „atsinešiu kompiuterį" yra atsakymas apie TURĖJIMĄ, todėl tikrinam tik
    # čia, po punktų skaitymo.
    if detect_turn_intent(text) == INTENT_IN_PROGRESS:
        return None
    # No device named at all — fall back to a plain yes/no, denial first.
    if (
        any(m in low for m in vocab("neg"))
        or vocab("device_denial")[0] in low
        or vocab_re("bare_no").search(low)
    ):
        return "no"
    # Teigiamo žodžio ieškom tik NENEIGTUOSE žodžiuose: „yra" yra ir „nėra" viduje, ir būtent
    # todėl „jo šiandien nėra" buvo perskaityta kaip „turiu" (7b banga). Diakritikai nuvalomi,
    # nes neiginio priešdėlis gyvai skamba ir „nė-", ir „ne-".
    plain = " ".join(w for w in low.split() if not _fold(w).startswith(vocab("negation_prefixes")))
    if any(m in plain for m in vocab("device_yes")) or any(m in plain for m in vocab("pos")):
        return "yes"
    return None


def _fold(word: str) -> str:
    """Žodis be diakritikų — „nėra" -> „nera", kad neiginio priešdėlis būtų atpažintas."""
    import unicodedata

    return "".join(
        ch for ch in unicodedata.normalize("NFKD", word) if not unicodedata.combining(ch)
    )


def _yn(text: str | None) -> str | None:
    o = detect_yes_no(text)
    return o.value if o else None


def _restored(text: str | None) -> str | None:
    o = detect_restored(text)
    return o.value if o else None


# Named detectors a CONFIRM step selects with Step.detector. Each maps the caller's
# reply to a routing KEY (or None = unclear, stay and re-ask).
def _reboot_check(text: str | None) -> str | None:
    o = detect_reboot_check(text)
    return o.value if o else None


DETECTORS = {
    "yes_no": _yn,
    "restored": _restored,
    "reboot_check": _reboot_check,
    "scope": detect_scope,
    "conn": detect_conn,
    "port": detect_port,
    "lights": detect_lights,
    "have_device": detect_have_device,
}


# --- Turn intent -------------------------------------------------------------
# What KIND of turn the caller just took. Only ANSWER and DONE may advance a step;
# everything else holds the walker where it is. Without this every non-answer
# ("einu prie routerio", "nesuprantu", "o kiek kainuos?") collapsed into "repeat the
# question", and the agent ran ahead of the caller.
INTENT_ANSWER = "answer"  # a real answer to what we asked -> route it


INTENT_IN_PROGRESS = "in_progress"  # "einu / atsinešiu / tuoj" -> wait, do NOT check


INTENT_DONE = "done"  # "padariau / įkišau" -> the action completed


INTENT_QUESTION = "question"  # asking us something -> answer it, stay


INTENT_CONFUSED = "confused"  # does not follow -> explain finer, stay


INTENT_SILENCE = "silence"  # nothing usable -> wait, do not scold


INTENT_UNKNOWN = "unknown"  # safe default: hold and ask, never advance


def _said_unnegated(low: str, marks) -> bool:
    """A mark inside a word that is not itself negated: „nedarysiu" holds „darysiu" but says
    the opposite (2026-10-14: a refusal was read as „still doing it")."""
    negation = vocab("negation_prefixes")
    for token in low.split():
        word = token.strip(".,!?…")
        if any(m in word for m in marks):
            hit = next(m for m in marks if m in word)
            if word.startswith(negation) and not hit.startswith(negation):
                continue
            return True
    return any(" " in m and m in low for m in marks)


def names_a_fault(text: str | None) -> bool:
    """Something is wrong in these words: „televizorius nerodo", not „rodo televizorius"."""
    return starts_a_word(text, vocab("fault_words"))


def doing_tail(text: str | None) -> str | None:
    """The words after the caller's last „still doing it" mark („palaukit", „tikrinu"), or None
    when no such mark was said (unnegated). „Palaukit… taip, įkišta" gives „taip, įkišta": what
    comes after the mark may be the result; „Taip, palaukit, tikrinu" gives ""."""
    found = doing_mark(text)
    return found[1] if found is not None else None


def looks_to_see(text: str | None) -> bool:
    """„Tuoj pažiūrėsiu, ar dega", „tikrinu, kur tas laidas": a look-or-check word, then what
    the caller is going to look at. That is still doing it — what follows is no result and no
    question to us."""
    found = doing_mark(text)
    if found is None:
        return False
    mark, tail = found
    words = [w.strip(".,!?…") for w in tail.lower().split()]
    return (
        any(mark.startswith(m) for m in vocab("look_marks"))
        and bool(words)
        and words[0] in vocab("tail_ask_words")
        and "?" not in tail
    )


def tail_asks(tail: str | None) -> bool:
    """The words after a „still doing it" mark ask us something: a question, even without „?"
    („Tuoj, o kurią rozetę"), confusion („Palaukite, nesupratau") or a repeat or how-to request
    („Palaukit, pakartokit"). Then the caller is not just doing the step."""
    if not tail:
        return False
    low = tail.lower()
    words = [w.strip(".,!?…") for w in low.split()]
    while words and words[0] in vocab("tail_leading_words"):
        words = words[1:]
    return (
        bool(words and words[0] in vocab("tail_ask_words"))
        or is_real_question(tail)
        or detect_confusion(low)
        or any(m in low for m in vocab("repeat_request"))
        or any(m in low for m in vocab("how_to_request"))
    )


def not_there_yet(text: str | None) -> str | None:
    """„Aš dar ne prie jo, prie routerio": the caller is on the way to the device. The sentences
    after the one that says it (they may hold the answer), or None when it was not said."""
    low = (text or "").lower()
    at = max((low.rfind(m) for m in vocab("not_there_yet")), default=-1)
    if at < 0:
        return None
    end = re.search(r"[.!?]+", text[at:])
    return text[at + end.end() :].strip() if end else ""


def _bare_words(text: str | None) -> list[re.Match]:
    return list(re.finditer(r"\w+", text or ""))


def correction(text: str | None) -> tuple[str, str] | None:
    """(the words before the caller's last „ai ne", „apsirikau", the words after it), or None. A
    turn that opens with it („Ai ne") takes nothing back: it is a plain „no"."""
    found = _bare_words(text)
    words = [m.group().lower() for m in found]
    last = None
    for mark in vocab("correction_marks"):
        parts = mark.split()
        for i in range(1, len(words) - len(parts) + 1):
            if words[i : i + len(parts)] == parts and (last is None or i > last[0]):
                last = (i, i + len(parts))
    if last is None:
        return None
    start = found[last[0]].start()
    end = found[last[1] - 1].end()
    return text[:start].strip(" .,!?…"), text[end:].strip(" .,!…")


def opens_with_correction(text: str | None) -> str | None:
    """„Ai ne, nedega": the words after a correction the sentence opens with — it takes back
    something said before and is no „ne" to the question out. „Ai ne" alone is a plain no."""
    found = _bare_words(text)
    words = [m.group().lower() for m in found]
    for mark in vocab("correction_marks"):
        parts = mark.split()
        if words[: len(parts)] == parts and len(words) > len(parts):
            return text[found[len(parts) - 1].end() :].strip(" .,!…")
    return None


def standing_words(text: str | None) -> str:
    """The words the caller did not take back: all of them, or those after „ai ne"."""
    found = correction(text)
    return answer_words(text if found is None else found[1])


_SOUND = re.compile(r"[oaeiu]+[jiy]*|h+m+|nu|na")


def objects_to_us(text: str | None) -> str | None:
    """„Ne, aš sakiau televizorius": the caller objects to how we understood them, and that „ne"
    answers nothing. The words after it („televizorius", or ""), else None. „Ne, neįkištas" and
    „Ne, nesakiau" are plain answers."""
    found = _bare_words(text)
    words = [m.group().lower() for m in found]
    at = 0
    while at < len(words) and _SOUND.fullmatch(words[at]):
        at += 1
    no = at
    while at < len(words) and words[at] == "ne":
        at += 1
    if at == no:
        return None
    while at < len(words) and words[at] in vocab("objection_before"):
        at += 1
    if at == len(words) or words[at] not in vocab("objection_verbs"):
        return None
    at += 1
    while at < len(words) and words[at] in vocab("objection_after"):
        at += 1
    return text[found[at].start() :].strip() if at < len(words) else ""


def answer_words(text: str | None) -> str:
    """The words that may answer our question: an objection's „ne, aš sakiau" is left out."""
    said = objects_to_us(text)
    return (text or "") if said is None else said


def without_words(text: str | None, stems: list[str]) -> str:
    """The text without the words that start with one of the stems."""
    return " ".join(w for w in (text or "").split() if not starts_a_word(w, stems))


def bare_answer(text: str | None) -> bool:
    """„Taip", „Ne", „Gerai", „Turiu kompiuterį": an answer only to a question that was heard —
    none of its words say what is answered."""
    words = [m.group().lower() for m in _bare_words(text)]
    low = " ".join(words)
    if any(m in low for m in vocab("goodbye_markers")) or set(words) & vocab_set(
        "goodbye_followers"
    ):
        return False  # „Viso gero", „Ne, iki": a goodbye needs no question
    return bool(words) and all(
        w in vocab("answer_filler") or w.startswith(tuple(vocab("bare_have"))) for w in words
    )


def doing_mark(text: str | None) -> tuple[str, str] | None:
    """(the last unnegated „still doing it" word, the words after it), or None. „Galiu palaukti"
    is the caller waiting for us, not such a word."""
    if not text:
        return None
    marks = vocab("in_progress")
    negation = vocab("negation_prefixes")
    tokens = text.split()
    last = None
    for index, token in enumerate(tokens):
        word = token.lower().strip(".,!?…")
        hit = next((m for m in marks if m in word), None)
        if hit is None or (word.startswith(negation) and not hit.startswith(negation)):
            continue
        if _waits_for_us(tokens, index):
            continue
        last = index
    if last is None:
        return None
    return tokens[last].lower().strip(".,!?…"), " ".join(tokens[last + 1 :]).strip(" .,!…")


def _waits_for_us(tokens: list[str], index: int) -> bool:
    """„Galiu palaukti", „negaliu palaukti", „palauksiu"."""
    word = tokens[index].lower()
    if word.startswith(tuple(vocab("caller_waits"))):
        return True
    said = [t.lower().strip(".,!?…") for t in tokens[:index]]
    return word.startswith(tuple(vocab("wait_verb"))) and not _asks_us(said)


def _asks_us(before: list[str]) -> bool:
    """„Ar galit truputį" before „palaukti"."""
    return any(word in vocab("wait_request_words") for word in before[-3:])


def asks_us_to_wait(text: str | None) -> str | None:
    """„Taip, palaukit": the words after the caller's last request to wait, which may hold the
    answer; None when they did not ask („negaliu palaukti", „tuoj išeinu", „užtruks minutėlę")."""
    found = _bare_words(text)
    words = [m.group().lower() for m in found]
    end = None
    for i, word in enumerate(words):
        clause_starts = i == 0 or bool(
            re.search(r"[.,!?…;:–-]", text[found[i - 1].end() : found[i].start()])
        )
        moment = clause_starts or words[i - 1] in vocab("wait_moment_before")
        if (
            word in vocab("asks_to_wait")
            or (word.startswith(tuple(vocab("wait_verb"))) and _asks_us(words[:i]))
            or (word in vocab("wait_moment_words") and moment)
            or (word in vocab("wait_soon_words") and moment and i == len(words) - 1)
        ):
            end = found[i].end()
    if end is None:
        return None
    rest = text[end:].strip(" .,!…")
    return rest if _bare_words(rest) else ""  # „Ar galit palaukti?"


def only_agrees(text: str | None) -> bool:
    """„Gerai", „Nu gerai, pabandysiu": an agreement and nothing else said."""
    words = [m.group().lower() for m in _bare_words(text)]
    agrees = vocab("agrees_to_act")
    return any(w in agrees for w in words) and all(
        w in agrees or w in vocab("agrees_to_act_filler") for w in words
    )


def bare_yes_no(text: str | None) -> bool:
    """„Taip", „Ne, ačiū", „Taip, teisingai": a yes or a no with nothing else said."""
    words = [m.group().lower() for m in _bare_words(text)]
    return detect_yes_no(text) is not None and all(w in vocab("answer_filler") for w in words)


def detect_turn_intent(text: str | None) -> str:
    """Classify the caller's turn before the walker routes it.

    Deterministic on purpose (same reasoning as the step detectors): the model
    phrases, the engine decides whether the conversation may move. Order matters —
    confusion and questions are checked before completion words, because "nesuprantu,
    ką padariau" is confusion, not a completed action."""
    if not text or not text.strip():
        return INTENT_SILENCE
    low = text.lower()
    if detect_confusion(low):
        return INTENT_CONFUSED
    if "?" in low or _has_question_mark(low):
        return INTENT_QUESTION
    if doing_mark(low) is not None or not_there_yet(low) is not None:
        return INTENT_IN_PROGRESS
    if any(m in low for m in vocab("done")):
        return INTENT_DONE
    return INTENT_ANSWER


def says_done_action(text: str | None) -> bool:
    """Ar šiame ėjime pasakyta, kad veiksmas ATLIKTAS — net jei ėjimas yra klausimas.

    `detect_turn_intent` tikrina klausimą PIRMIAU už atlikimą, ir tai teisinga: „nesuprantu, ką
    padariau" nėra atliktas veiksmas. Bet gyvai 2026-09-28 (C1 skambutis) klientas pasakė
    „Tai padariau. Ką tik padariau? Kas toliau?" — klaustukas nugalėjo, žingsnis nepajudėjo, ir
    ta pati instrukcija nuskambėjo šešis kartus.

    Todėl šis tikrinimas yra atskiras ir siauresnis: tik būtojo laiko veiksmo žodžiai
    (`done_actions`), be „jau" ar „viskas", kurie klausime reikštų visai ką kita.
    """
    if not text:
        return False
    low = text.lower()
    return any(marker in low for marker in vocab("done_actions"))


def detect_confusion(text: str | None) -> bool:
    """True when the caller signals they do not follow the technical wording ("kas tas
    WAN?", "nesuprantu", "neišmanau"). Raises the clarity level for the rest of the
    call so the agent explains in plain, visual words instead of repeating jargon."""
    if not text:
        return False
    low = text.lower()
    return any(m in low for m in vocab("confused"))


def detect_address_confirm(text: str | None) -> str | None:
    """Read the reply to an address OFFER ("Ar skambinate dėl X?") without trusting a
    bare leading "taip": 'yes' only when the confirmation is CLEAN, 'no' when they
    deny / name another address, None when mixed or garbled (-> re-ask, never commit).

    Live bug this guards: STT turned "ne, 60-7" into "Taip, nebija" — the model saw
    "Taip…" and committed the WRONG apartment. Problem words ("neveikia", "nėra
    interneto") are not denials; any OTHER "ne-" token alongside a "taip" is."""
    if not text or not text.strip():
        return None
    if is_hesitant_yes(text):
        return None  # „Mhm nu" — still thinking: asked again
    low = text.lower()
    if any(m in low for m in vocab("addr_no")):
        return "no"
    ne_tokens = [
        t
        for t in vocab_re("negated_word").findall(low)
        # the PROBLEM being negated is not an address denial:
        if not t.startswith(vocab("problem_negations"))
    ]
    has_yes = any(m in low for m in vocab("address_yes"))
    if ne_tokens:
        return "no" if not has_yes else None  # mixed "taip…ne…" garble -> re-ask
    if has_yes and any(m in low for m in vocab("in_progress")):
        # „Taip, palauk." (live 2026-11-23) is no confirmation — the caller is still thinking.
        return None
    return "yes" if has_yes else None


def detect_cannot_now(text: str | None) -> bool:
    """True when the caller signals they CANNOT act right now (not at home,
    inconvenient, no time) — the flow must STOP and clarify, never push the
    next instruction."""
    if not text:
        return False
    low = text.lower()
    return any(m in low for m in vocab("cannot_now"))


def device_not_here(text: str | None, device: str) -> bool:
    """„Neturiu to telefono dabar prie savęs": the device being fixed is not with the caller.
    Not „neturiu telefono numerio" or „neturiu kito telefono"."""
    from ..contract.locale import lang

    if any(_os_named(text, device)):
        return False  # „Neturiu Samsung telefono, turiu iPhone": which phone it is, not where
    fold = lang().fold
    stems = [fold(m) for m in vocab_map("device_away_stems").get(device) or ()]
    for clause in re.split(r"[,.;!?]|\bbet\b|\bo\b", fold(text or "")):
        if not any(stem in clause for stem in stems):
            continue
        if any(fold(m) in clause for m in vocab("device_away_not")):
            continue
        if any(fold(m) in clause for m in vocab("device_away")):
            return True
    return False


def refuses_to_continue(text: str | None) -> bool:
    """„Nebenoriu", „nutraukite" — the caller does not WANT to go on (U3/U6). Not being able to
    right now („nesu namuose") is not refusing (U9)."""
    low = (text or "").lower()
    return any(m in low for m in vocab("refuse_to_continue"))


def detect_address_correction(text: str | None) -> bool:
    """True when an ALREADY-identified caller says they are calling about a different
    address ("tai ne dėl to adreso skambinu", "kitas butas") — the engine must reopen
    identification instead of carrying on about the wrong account (observed live)."""
    if not text:
        return False
    low = text.lower()
    return any(m in low for m in vocab("addr_no"))


def detect_step_refusal(text: str | None) -> str | None:
    """„wont" / „cant" / None — the caller declines THIS step (Andrius, 2026-10-14).

    Not a refusal: „nesu namuose / neturiu laiko" (cannot NOW — the Case's later/callback path,
    N1), „dar darau", „nesuprantu" (they are working with us), a done-report („perkroviau, bet
    nieko" is done, without a result).
    """
    if not text or detect_cannot_now(text):
        return None
    if detect_turn_intent(text) in (INTENT_IN_PROGRESS, INTENT_CONFUSED, "done"):
        return None
    if says_done_action(text):
        return None
    low = text.lower()
    if any(m in low for m in vocab("step_wont")):
        return "wont"
    if any(m in low for m in vocab("step_cant")):
        return "cant"
    return None


def detect_refuse_or_ticket(text: str | None) -> str | None:
    """'demand' (register it, now) / 'refuse' (won't troubleshoot) / None.

    Polarity-aware for DEMAND marks (2026-08-13): "NEregistruokite" carries the
    'registruok' substring but is the OPPOSITE of a demand — a mark only counts
    when the word carrying it is not itself negated."""
    if not text:
        return None
    low = text.lower()
    raw = low.split()
    words = [token.strip(".,!?…") for token in raw]
    negation = vocab("negation_prefixes")
    # An intent word counts only when it is not itself negated: „nenoriu", „nereikia" carry
    # „noriu" / „reik" but mean the opposite (2026-10-14: „Nereikia registruoti" was a demand —
    # and a demand now registers mid-fix).
    intent = any(
        c in w and not w.startswith(negation) for w in words for c in vocab("ticket_demand_intent")
    )
    for i, word in enumerate(words):
        if word.startswith(negation):
            continue
        if (
            i
            and words[i - 1].startswith(negation)
            and words[i - 1] not in ("ne",)
            and not raw[i - 1].endswith((".", "!", "?", "…"))
        ):
            # „nereikia registruoti", „nenoriu registruoti" — but not across a sentence end:
            # „Negaliu, nenamos. Atvažiuokit…" is a demand (#86).
            continue
        if any(m in word for m in vocab("ticket_demand")):
            return "demand"
        if any(m in word for m in vocab("ticket_demand_inf")) and intent:
            return "demand"
    if any(m in low for m in vocab("ticket_refuse")):
        return "refuse"
    return None


def is_greeting(text: str | None) -> bool:
    """A short greeting/small-talk opener with NO problem content ("Labadiena!").
    Live 2026-08-06: such a turn fell to the LLM, which jumped straight to the
    address offer BEFORE any problem was stated — the ladder then re-offered it
    and the caller got the same question twice."""
    if not text:
        return False
    low = text.lower()
    if len(low.split()) > limits.get("greeting_max_words"):
        return False
    return starts_a_word(low, vocab("greeting"))


def detect_power_cable(text: str | None) -> str | None:
    """„Ar maitinimo laidas tvirtai įkištas?" — „yes" įkištas, „no" ištrauktas, kliento žodžiais.

    Iki 2026-10-12 šį klausimą skaitė tik `yes_no`, tad „Laidas įkištas, tvirtai" nereiškė
    nieko, o „Vis tiek nedega" modelis perskaitė kaip „ištrauktas" (eval S4). Neiginys pirmas:
    „neįkištas" savyje turi „įkištas". Be šių žodžių — įprastas taip / ne.
    """
    if not text:
        return None
    low = text.lower()
    if any(m in low for m in vocab("power_cable_out")):
        return "no"
    if any(m in low for m in vocab("power_cable_in")):
        return "yes"
    outcome = detect_yes_no(text)
    return outcome.value.lower() if outcome is not None else None


def detect_switched(text: str | None) -> str | None:
    """„Ar įjungtas Wi-Fi?" / „ar tinklo jungtis įjungta?" — „yes" įjungta, „no" išjungta.

    Klientas dažnai skaito, kas parašyta ekrane: „Disable parašyta", „pilkas" yra atsakymas
    „išjungta" (gyvai 2026-11-03 jis liko neperskaitytas). Neiginys pirmas: „neįjungtas" savyje
    turi „įjungtas". Be šių žodžių — įprastas taip / ne.
    """
    if not text:
        return None
    low = f" {text.lower()} "
    if any(m in low for m in vocab("switched_off")):
        return "no"
    if any(m in low for m in vocab("not_joined")):
        # „Wi-Fi neprisijungta": joined to no network says nothing about the switch.
        rest = f" {without_words(text, vocab('not_joined')).lower()} "
        return "yes" if any(m in rest for m in vocab("switched_on")) else None
    if any(m in low for m in vocab("switched_on")):
        return "yes"
    if _not_looked(low):
        return None
    outcome = detect_yes_no(text)
    return outcome.value.lower() if outcome is not None else None


def _not_looked(low: str) -> bool:
    """„Aš netikrinau, nežinau" carries a „ne" that is no answer: the caller has not looked yet
    (live 2026-11-04 it became „Wi-Fi off"). Unknown is never a fact."""
    return any(m in low for m in vocab("shrug")) or any(m in low for m in vocab("not_looked"))


def says_not_done_yet(text: str | None) -> bool:
    """„Dar neįjungiau", „nespėjau" — the instruction before the check is not done yet."""
    low = (text or "").lower()
    return any(m in low for m in vocab("not_done_yet"))


def detect_wifi_network(text: str | None) -> str | None:
    """„Ar prisijungęs prie savo tinklo?" — „own" savas, „other" kaimyno arba jokio."""
    if not text:
        return None
    low = text.lower()
    if any(m in low for m in vocab("wifi_network_other")):
        return "other"
    if any(m in low for m in vocab("wifi_network_own")):
        return "own"
    if _not_looked(low):
        return None
    outcome = detect_yes_no(text)
    if outcome is None:
        return None
    return "own" if outcome.value.lower() == "yes" else "other"


def detect_how_to(text: str | None) -> bool:
    """The caller asks HOW to do the step or WHERE to look („kur man eiti?", „nemoku")."""
    low = (text or "").lower()
    return any(m in low for m in vocab("how_to_request"))


def _os_named(text: str | None, device_type: str) -> tuple[str | None, bool]:
    """The system the words name, and whether it was named only to deny it („Ne iPhone").
    A word counts from the start of a word only („informacija" names no Mac), a short one as
    a whole word („mačiau" spelled „maciau" is not a Mac)."""
    words = re.findall(r"\w+", (text or "").lower())
    denied = False
    for name, marks in _os_choices(device_type).items():
        for mark in marks:
            stem = mark.strip()
            for at, word in enumerate(words):
                if not (word == stem or (len(stem) > 3 and word.startswith(stem))):
                    continue
                before = words[max(0, at - 2) : at]
                if before and (before[-1] in ("ne", "neturiu") or before == ["ne", "iš"]):
                    denied = True
                    continue
                return name, False
    return None, denied


def detect_device_os(text: str | None, device_type: str) -> str | None:
    """Which system the caller's device runs, from their words („Samsung" → android)."""
    return _os_named(text, device_type)[0]


def _os_answer(text: str | None, device_type: str) -> str | None:
    """„Koks jūsų telefonas?" / „Windows ar Mac?" — the system, „unsure", or „no" (cannot now).

    „Ne iPhone" / „Aš ne iš Apple" name a system only to deny it: no answer, the question
    stays. „Telefone" / „Taip" name none."""
    if not text:
        return None
    if detect_cannot_now(text):
        return "no"
    named, denied = _os_named(text, device_type)
    if named or denied:
        return named
    from ..contract.locale import lang

    folded = lang().fold(text)
    if any(lang().fold(m) in folded for m in vocab("shrug")) or "nezinau" in folded:
        return "unsure"
    return None


def detect_phone_os(text: str | None) -> str | None:
    return _os_answer(text, "phone")


def detect_computer_os(text: str | None) -> str | None:
    return _os_answer(text, "computer")


def _os_choices(device_type: str) -> dict[str, tuple[str, ...]]:
    if device_type == "phone":
        return {"android": vocab("device_os_android"), "iphone": vocab("device_os_iphone")}
    return {"windows": vocab("device_os_windows"), "mac": vocab("device_os_mac")}


def detect_reach(text: str | None) -> str | None:
    """„Ar galite dabar prieiti prie routerio?" — „einu / tuoj" dar NĖRA atsakymas.

    Gyvai 2026-10-12: „Palaukite, einu prie routerio" buvo „taip", ir agentas tame pačiame
    sakinyje pasakė „palauksiu" ir davė lempučių žingsnį.
    """
    if not text:
        return None
    low = text.lower()
    cannot = detect_cannot_now(text)
    if (
        not cannot
        and any(m in low for m in vocab("reach_there"))
        and not any(m in low for m in vocab("reach_not_there"))
        and not any(m in low for m in vocab("in_progress"))
    ):
        from ..understanding.step_words import at_another_place

        return None if at_another_place(text) else "yes"  # „Esu prie jūros"
    if detect_turn_intent(text) == INTENT_IN_PROGRESS:
        return None
    # „Galo." — „galiu" through a phone line (live 2026-11-18, #75): the model read it as
    # „no" and the agent asked when they could. Only a short answer: „iki galo" is not it —
    # unless the answer is about NOW („galiu prieiti", „galiu dabar"; live 2026-11-24).
    words = [w.strip(".,!?…") for w in low.split()]
    can = any(w in vocab("reach_can_asr") for w in words)
    if "?" in low and can and not any(w in vocab("reach_can_words") for w in words):
        # „galo?" is only the ASR's guess at „galiu", and asked back (#144): not an answer —
        # the question is put again as taip/ne.
        return None
    later = any(w.startswith(m) for w in words for m in vocab("reach_later_words"))
    if can and not cannot and not later:
        if len(words) <= 2 or any(w.startswith(m) for w in words for m in vocab("reach_now_words")):
            return "yes"
    outcome = detect_yes_no(text)
    return outcome.value.lower() if outcome is not None else None


def can_now_after_all(text: str | None) -> bool:
    """„Negaliu dabar. Ai, galiu." — the caller's last word on reaching the router says they can
    now (#126): the line joins a turn to the one before it, and the later sentence corrects the
    earlier. A sentence that says neither („Einu prie routerio, palaukite") is passed over."""
    sentences = [x for x in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if x.strip()]
    for sentence in reversed(sentences):
        cannot = detect_cannot_now(sentence)
        reach = detect_reach(sentence)
        if cannot or reach is not None:
            return reach == "yes" and not cannot
    return False


def detect_others(text: str | None) -> str | None:
    """„O kitame įrenginyje internetas veikia?" (K10, #149) — „one" kitame veikia, „all" irgi
    neveikia, „single" kito nėra, „unsure" nežino, „untried" dar nežiūrėjo (no value: the
    engine offers once to look), None when it is no answer (a bare „ne", a question).

    Read clause by clause with the negation guard: a device that WORKS anywhere in the turn wins
    over „neturiu" („Neturiu kompiuterio, bet vyro telefone veikia")."""
    from ..evidence import _fold, _mark_hit, read_pending_answer

    if not text or is_backchannel(text):
        return None
    # „Taip, pažiūrėsiu" — going to look: no result yet, unless the turn also gives one
    # („Palaukite… kompiuteryje veikia").
    looking = any(m in text.lower() for m in vocab("in_progress"))
    low = _fold(text.lower())
    if any(_mark_hit(low, m) for m in vocab("others_untried")):
        return None if looking else "untried"
    if any(_mark_hit(low, m) for m in vocab("others_unknown")):
        return None if looking else "unsure"
    words = {
        "answers": {
            "all": "answers_healthy_to_router_fail_scope_all",
            "one": "answers_healthy_to_router_fail_scope_one",
        }
    }
    clauses = [c for c in vocab_re("clause_split").split(low) if c.strip()] or [low]
    read = [read_pending_answer("fail_scope", c, words) for c in clauses]
    if "all" in read:
        return "all"  # „Kompiuteryje irgi neveikia": the other device fails too
    if "one" in read:
        return "one"
    only_one = vocab("answers_healthy_to_router_fail_scope_single") + vocab("others_none")
    if any(_mark_hit(low, m) for m in only_one):
        return "single"
    if any(m in low for m in vocab("others_fail")):
        if any(m in low for m in vocab("others_also")):
            return "all"  # „Telefone neveikia, kompiuteryje irgi"
        named = vocab("answers_healthy_to_router_fail_device_phone") + vocab(
            "answers_healthy_to_router_fail_device_computer"
        )
        if not any(_fold(d) in low for d in named):
            return "all"  # „Ne, neveikia" — answering THIS question, it is „irgi neveikia"
        return None  # „Telefone neveikia" may only say the failing device again: clarify
    if looking or is_real_question(text):
        return None
    if vocab_re("bare_no").search(low):
        return None  # a bare „ne" could mean either: the engine clarifies
    outcome = detect_yes_no(text)
    return "one" if outcome is not None and outcome.value.lower() == "yes" else None


def detect_ready(text: str | None) -> str | None:
    """„Ar galite dabar pasižiūrėti?" before a guided check: „dabar", „gerai", „kaip tai
    padaryti?" all mean yes — the caller is ready, and „how" is answered by the next step
    (live 2026-11-05: „Dabar." was not read and the agent gave up)."""
    if not text:
        return None
    low = f" {text.lower()} "
    if any(m in low for m in vocab("ready_not_now")):
        return "no"
    if any(m in low for m in vocab("ready_yes")) or any(m in low for m in vocab("how_to_request")):
        return "yes"
    outcome = detect_yes_no(text)
    return outcome.value.lower() if outcome is not None else None


def detect_bridge_have(text: str | None) -> str | None:
    """„Ar turite kompiuterį?" — „yes" / „no" / „refused" / None (#144).

    Having a computer is only that: „Turiu kompiuterį" is not consent to plug it in (live
    2026-12-21). A demand for the technician or „nenoriu" declines the bridge itself, whatever
    else is said („Turiu, bet nenoriu")."""
    if not text or is_backchannel(text) or _asks_not_answers(text):
        return None
    if detect_refuse_or_ticket(text) == "demand" or detect_step_refusal(text) == "wont":
        return "refused"
    low = text.lower()
    if any(m in low for m in vocab("no_bridge_device")):
        return "no"
    answer = detect_have_device(text)
    if answer is not None:
        return answer
    # A bare „taip" / „ne" answers the possession question.
    return detect_ticket_consent(text)


def _asks_not_answers(text: str) -> bool:
    """A question with no answer in it: „Kodėl taip?" is no „taip" (contract 2.3.9, B). „Taip, o
    kada?" and „Turiu kompiuterį, o kur jungti?" still answer."""
    if not is_real_question(text) or detect_ticket_consent(text) is not None:
        return False
    low = text.lower()
    return not any(d in low for d in vocab("usable_device"))


def detect_bridge_consent(text: str | None) -> str | None:
    """Atsakymas į PASIŪLYMĄ laikinai paleisti internetą į vieną įrenginį.

    Gyvai 2026-10-01: „Neturiu." ir „Neturiu kompiuterą." šiam klausimui nieko nereiškė
    (`ticket_consent` jų nemato), tad pasiūlymas nuskambėjo tris kartus; o „Aš noriu tada
    registruoti gedimą ir lauksime meistro" buvo perskaityta kaip SUTIKIMAS, nes sutikimo
    žodyne yra „noriu" — ir klientas, neturintis kompiuterio, gavo nurodymą kišti laidą.

    Tad čia dvi taisyklės eina pirmiau įprasto sutikimo: nėra ką jungti — „ne"; prašo
    registruoti gedimą — irgi „ne" (tiketo dialogas pasileidžia savo keliu).
    """
    if not text:
        return None
    # „Mhm" yra „klausausi", ne sutikimas (gyvai 2026-10-14: „Mhm." tapo bridge_agreed=yes, ir
    # klientas, pasiūlymo negirdėjęs, gavo nurodymą kišti laidą į kompiuterį). Patikslinti, ne
    # spėti — pasiūlymas pakartojamas.
    if is_backchannel(text) or _asks_not_answers(text):
        return None
    # Prašymas registruoti gedimą yra atsisakymas, kad ir kokie žodžiai aplink jį; „nenoriu"
    # irgi, net su „turiu" šalia („Turiu, bet nenoriu", #144).
    if detect_refuse_or_ticket(text) == "demand" or detect_step_refusal(text) == "wont":
        return "no"
    low = text.lower()
    # Nėra KO jungti laidu. Telefonas šiam pasiūlymui netinka (nėra kur kišti kabelio), o
    # nuogas „netur-" kamienas čia netinka: „Neturiu kito routerio, tik kompiuterį" kompiuterį turi.
    if any(m in low for m in vocab("no_bridge_device")):
        return "no"
    # Having a computer is not agreeing to plug it in: „Turiu nešiojamą" is asked back, only
    # „neturiu" settles the offer.
    if detect_have_device(text) == "no":
        return "no"
    if vocab_re("bridge_yes").search(low):
        return "yes"
    if vocab_re("bridge_wait").search(low):
        return "no"
    if vocab_re("bridge_wait_bare").search(low):
        return None
    return detect_ticket_consent(text)


def detect_no_device(text: str | None) -> bool:
    """The caller has NO device to bridge through ("neturiu kompiuterio", "tik
    telefonas"). Meaningful only right after the bridge OFFER — the caller
    checks the question context. Discipline rule 2026-08-05: this answer routes
    to the TICKET deterministically; the thinker may not wander back to
    re-checks (observed live: 6x disambiguate after "Neturiu.", then a full
    walker rewind to dr_intro)."""
    if not text:
        return False
    low = text.lower()
    return any(m in low for m in vocab("no_device"))


def detect_plugged(text: str | None) -> bool:
    """True when the caller reports a COMPLETED plug-in ("įkišau į kompiuterį") — the
    discipline gate for a bind: the change runs only after the client actually did
    the work (and thereby agreed to it), never on the solver's anticipation.
    Diacritics-folded (STT drops ogonek letters); negation-prefix aware ("dar
    NEprijungiau" is not a report)."""
    if not text:
        return False
    from ..evidence import _fold, _mark_hit

    low = _fold(text)
    return any(_mark_hit(low, m) for m in vocab("plugged"))


def detect_ticket_consent(text: str | None) -> str | None:
    """'yes' / 'no' / None from the caller's reply to "užregistruosiu gedimą — ar
    tinka?". Denials win within a sentence; a bare "ne" is a decline; anything unclear
    returns None so the step holds and re-asks instead of registering on a garble.

    Across sentences the caller's LAST answer counts: „Ne. Taip, registruokit." corrects
    itself. Live 2026-11-18 the start said over the agent came out as „Būtų ne." and the
    clear „Būtinai, registruoju." after it lost to that „ne" — the agent said „Gerai,
    neregistruoju" and the caller needed two more turns to get the ticket."""
    if not text:
        return None
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    if len(sentences) > 1:
        for sentence in reversed(sentences):
            answer = _ticket_consent_in(sentence)
            if answer is not None:
                return answer
        return None
    return _ticket_consent_in(text)


def _ticket_consent_in(text: str) -> str | None:
    """A question takes no action (contract 2.3.9, B): „O kodėl taip yra?" holds a „taip" and
    „O kodėl ne?" a „ne", neither answers the offer. In a question only a denial word, a verb
    of consent („registruokit") or a consent that opens it („Taip, ir kada paskambinsit?")
    counts."""
    low = text.lower()
    if _marked(low, vocab("consent_no")):
        return "no"
    if not is_real_question(text):
        if vocab_re("bare_no").search(low):
            return "no"
        return "yes" if _marked(low, vocab("consent_yes")) else None
    opener = " ".join(low.split()[:1]).strip(".,!?…")
    if opener in vocab_set("consent_yes") or _marked(low, vocab("consent_yes_in_question")):
        return "yes"
    return None


_LT_LETTER = "a-ząčęėįšųūž"


def _marked(low: str, marks: tuple[str, ...] | list[str]) -> bool:
    """Ar sakinyje yra bent vienas žymeklis — trumpieji skaitomi kaip ŽODŽIAI ir tik sakinio
    PRADŽIOJE.

    Lietuviškas „jo" yra ir šnekamasis „taip", ir įvardis: „jo šiandien nėra" per paprastą
    substring'ą tapdavo sutikimu, o „nešviečia JOkia lemputė" — irgi. Šnekamasis sutikimas
    beveik visada stovi pirmas („Jo, gerai"), tad trumpiems žymekliams to ir reikalaujam.
    Ilgi žymekliai (kamienai „sutink-", „registruok-") lieka substring'ai, kaip ir buvo.
    """
    import re as _re

    head = " ".join(low.split()[:2])
    for mark in marks:
        if len(mark) > 3:
            if mark in low:
                return True
        elif _re.search(rf"(?<![{_LT_LETTER}]){_re.escape(mark)}(?![{_LT_LETTER}])", head):
            return True
    return False


def denies_consent(text: str | None) -> bool:
    """A denial word in the reply („nereikia", „nenoriu", „neregistruokit") — not a bare „ne",
    which may answer an earlier question in the same breath („Ne, noriu, kad sujungtumėt")."""
    return _marked((text or "").lower(), vocab("consent_no"))


def starts_a_word(text: str | None, stems: list[str], not_after: list[str] = ()) -> bool:
    """A stem at the start of a word: „noriu" in „Noriu dar", not in „Nebenoriu" (a negation).
    A stem of several words („su žmog") matches the words in a row; punctuation is ignored inside
    a stem („noriu, kad paskambint"); a stem that ends in a space is a whole word („dar "). A stem
    right after a word of `not_after` („ne su žmogumi") does not count; a comma between them
    („Ne, sujunkite") keeps it."""
    tokens = re.findall(r"\w+|[^\w\s]", (text or "").lower())
    at = [i for i, t in enumerate(tokens) if t[0].isalnum() or t[0] == "_"]
    words = [tokens[i] for i in at]
    banned = {w.lower() for w in not_after}
    for stem in stems:
        parts = re.findall(r"\w+", stem.lower())
        if not parts:
            continue
        whole = stem.endswith(" ")
        n = len(parts)
        for k in range(len(words) - n + 1):
            head, last = words[k : k + n - 1], words[k + n - 1]
            if head != parts[:-1]:
                continue
            if not (last == parts[-1] if whole else last.startswith(parts[-1])):
                continue
            before = at[k] - 1
            if before >= 0 and tokens[before] in banned:
                continue
            return True
    return False


def detect_farewell(text: str | None) -> bool:
    """True when, after the case is closed, the caller signals they are done — a
    goodbye or a plain 'no' to 'anything else?'. Used to end the call so the agent
    does not loop goodbyes. A 'no' that carries a new question/topic does NOT count.
    The bare-"ne"/"viskas" fallback fires only on SHORT utterances (<=3 words): a long
    sentence containing "ne" is content, not a goodbye ("Ne, mano vardas Tomas, aš
    esu kaimynas" was read as a farewell and hung up on the caller — observed live)."""
    if not text:
        return False
    low = text.lower()
    words = [t.strip(".,!?…") for t in low.split()]
    tokens = set(words)

    # "Ačiū, nereikia" / "nebereikia" = polite done-signal (live 2026-08-13:
    # the thanks swallowed the refusal and the agent read it as gratitude).
    if "?" not in low and (
        tokens & vocab_set("no_longer_needed")
        or (tokens & vocab_set("not_needed") and tokens & vocab_set("thanks_words"))
    ):
        return True

    # "iki"/"ate" must match as WHOLE WORDS — as substrings they hide inside
    # "neveIKIa" / "ATEina" and read a fault report as a goodbye (caught by tests
    # the moment farewell started being checked on every turn). And "iki" counts
    # ONLY standalone — as a PREPOSITION it is content, not a goodbye: "Pajungtas
    # IKI GALO" ended a live bridge in a ticket (2026-08-11), "iki 17 valandos"
    # is a ticket-hours answer, "Iki šau" is STT of "Įkišau". A goodbye "iki" is
    # the LAST word or leads a farewell phrase ("iki pasimatymo").
    def _standalone_goodbye(word: str) -> bool:
        for i, w in enumerate(words):
            if w != word:
                continue
            nxt = words[i + 1] if i + 1 < len(words) else None
            if nxt is None or nxt in vocab_set("goodbye_followers"):
                return True
        return False

    from ..contract.locale import lang

    # Folded on both sides: STT drops the ogonek — „Ne, ačiu, viskas" is „ačiū, viskas", and
    # unread it turned into „still not working" and reopened a solved call (eval S1, 6a).
    folded = lang().fold(low)
    if any(lang().fold(m) in folded for m in vocab("farewell")):
        return True
    if any(w in tokens and _standalone_goodbye(w) for w in vocab("standalone_goodbye")):
        return True
    has_followup = any(w in low for w in vocab("followup_marks"))
    short = len(low.split()) <= limits.get("short_utterance_max_words")
    # Bare "ne" is NEVER a farewell (Andrius 2026-08-20): a lone "Ne." to a
    # standing question is an ANSWER — its owner clarifies what the "ne"
    # means. Only "viskas"-style closers reach the pure-decline fallback.
    if not (short and not has_followup and any(w in low for w in vocab("closing_done"))):
        return False
    # The bare-"ne" fallback must be a PURE decline — every token a known
    # closing word. "Ne daganiai 1." (STT of "nedega nė viena") fast-forwarded
    # the ticket dialogue to done-with-defaults (observed live 2026-08-10):
    # unknown content words mean the caller is SAYING something, not leaving.
    return all(not t or t in vocab_set("closing_words") for t in tokens)


def carries_more(text: str | None) -> bool:
    """A yes or a no with more in the same turn („Ne, Tomas", „Taip, turiu dar klausimą"): words
    beyond the answer, its courtesy words (`answer_filler`) and the words that say all is well
    (`answer_settled`: „Ne, viskas veikia, ačiū" ends the call) that are not themselves a goodbye
    or a wish to stop („Ne, nebenoriu kalbėti")."""
    tokens = [t.strip('.,!?…;:"„“()') for t in (text or "").lower().split()]
    plain = vocab_set("answer_filler") | vocab_set("answer_settled")
    rest = [t for t in tokens if len(t) > 1 and t not in plain]
    if not rest:
        return False
    rest_text = " ".join(rest)
    return not (detect_farewell(rest_text) or refuses_to_continue(rest_text))


def is_backchannel(text: str | None) -> bool:
    """True for a bare acknowledgement noise / one-letter crumb — hold, don't route."""
    if not text:
        return False
    tokens = [t.strip(".,!?…") for t in text.lower().split()]
    tokens = [t for t in tokens if t]
    return bool(tokens) and all(t in vocab_set("backchannel") for t in tokens)


def is_hesitant_yes(text: str | None) -> bool:
    """A sound-only yes with a hesitation beside it („Mhm nu", „Aha, hm"): no confirmation —
    the question is asked again. A bare „Mhm" and „Nu taip" are not hesitant."""
    if not text:
        return False
    tokens = [t.strip(".,!?…") for t in text.lower().split()]
    tokens = [t for t in tokens if t]
    sounds, hesitations = vocab_set("sound_yes"), vocab_set("hesitation_words")
    return (
        bool(tokens)
        and all(t in sounds or t in hesitations for t in tokens)
        and any(t in sounds for t in tokens)
        and any(t in hesitations for t in tokens)
    )


def is_bare_done_report(text: str | None) -> bool:
    """A DONE-report without a result: "Mhm, patikrinau." says the caller DID
    the check but not WHAT they found. Live 2026-08-11 the understanding pass
    invented the missing value (power_cable=atjungtas — echoed from the agent's
    own explanation) and the hypothesis never confirmed. Such a turn earns an
    acknowledge-and-ask-what-you-found clarify, never an invented fact.
    "Patikrinau, laidas įkištas" carries content — not bare."""
    if not text:
        return False
    tokens = [t.strip(".,!?…") for t in text.lower().split()]
    tokens = [t for t in tokens if t and t not in vocab_set("done_acks")]
    if not tokens or len(tokens) > limits.get("short_utterance_max_words"):
        return False
    return all(any(t.startswith(s) for s in vocab("done_stems")) for t in tokens)


def is_bare_negation(text: str | None) -> bool:
    """A short negation-only reply ("Ne.", "Ne, nežinau.") — a NO without an object.
    It says nothing about WHAT is denied: the pending check, the whole process, or
    a truncated "ne(dega)…" after a barge-in (live 2026-08-11: exactly that "Ne."
    was read as "won't check together" and killed the call with a cancelled
    ticket). Such a reply may answer a clarify question, never drive a destructive
    transition on its own."""
    if not text:
        return False
    tokens = [t.strip(".,!?…") for t in text.lower().split()]
    tokens = [t for t in tokens if t]
    if not tokens or len(tokens) > limits.get("short_utterance_max_words"):
        return False
    return any(t in vocab_set("negation_tokens") for t in tokens) and all(
        t in vocab_set("negation_tokens") or len(t) <= 2 for t in tokens
    )


def asks_about_the_news(state, text: str | None) -> bool:
    """After the news (outage, debt) the caller asks about the fault itself — „Tai koks
    gedimas?", „Kodėl neveikia internetas?": the answer is the news again, in the engine's
    words, not a side topic and not a goodbye."""
    from ..inform import is_news

    reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
    if not text or not is_news(reason):
        return False
    if not (state.diagnosis.news_delivered or state.diagnosis.outage_reported):
        return False
    return asks_about_news_text(text)


def asks_about_news_text(text: str | None) -> bool:
    """The words of a question about the news („Tai koks gedimas?", „pakartokite"), whatever
    the state."""
    from ..evidence import _fold

    low = _fold(text or "")
    return any(_fold(m) in low for m in vocab("news_asked_marks")) or any(
        _fold(m) in low for m in vocab("repeat_request")
    )


def asks_when_fixed_text(text: str | None) -> bool:
    """The words of a question about when the fault is fixed („O kada sutvarkys?", „kiek ilgai")."""
    from ..evidence import _fold

    low = _fold(text or "")
    return any(_fold(m) in low for m in vocab("news_when_marks"))


def _has_question_mark(low: str) -> bool:
    """A question word at the START of a word: „niekur neveikia" and „niekada" are answers,
    not questions (2026-11-11 — „kur " matched inside „niekur ")."""
    low = _without_relative_where(low)
    return any(re.search(r"(?<!\w)" + re.escape(m), low) for m in vocab("question_marks"))


def _without_relative_where(low: str) -> str:
    """„Routerį, tą dėžutę, kur su antenėle yra, keičiau" tells which thing: its „kur" is no
    question word. „Kur tas routeris?", „laidą kur kišti", „laidas kur turi būti" still ask, and
    so does a sentence with another question word („lemputė, kur dega, ką ji reiškia")."""
    things = "|".join(map(re.escape, vocab("relative_where_things")))
    after = "|".join(map(re.escape, vocab("relative_where_next")))
    asks = "|".join(map(re.escape, vocab("relative_where_asks")))
    must_do = r"(?!turi(?!\w)[^,]*\wti(?!\w))"
    clause = rf"(?<!\w)((?:{things})\w*,?\s+)kur(\s+{must_do}(?:{after})(?!\w))"

    def told(sentence: re.Match[str]) -> str:
        said = sentence.group()
        if "?" in said or re.search(rf"(?<!\w)(?:{asks})(?!\w)", said):
            return said
        return re.sub(clause, r"\1\2", said)

    return re.sub(r"[^.!?…]+[.!?…]*", told, low)


def is_real_question(text: str | None) -> bool:
    """A QUESTION by its words, not by punctuation — STT sticks '?' onto rising
    intonation ("Tomas?"), which is not the caller asking us something. Token
    based (2026-08-07): "Aš skola kokia." closed the call because the old
    substring list required "kokia " with a trailing space."""
    if not text:
        return False
    low = _without_relative_where(text.lower())
    if _has_question_mark(low) or any(low.startswith(w) for w in vocab("question_openers")):
        return True
    # „Ar galite …?" — the last sentence opens with „ar" (not „dar", not „ar" mid-sentence).
    # „Ar gerai užrašėte? Taip, teisingai" answers its own question: the answer stands.
    sentences = [x.strip(" ,") for x in re.split(r"[.!?…]+", low) if x.strip(" ,")]
    if sentences and sentences[-1].split()[:1] == ["ar"]:
        return True
    tokens = [t.strip(".,!?") for t in low.split()]
    return any(t in vocab_set("question_tokens") for t in tokens)
