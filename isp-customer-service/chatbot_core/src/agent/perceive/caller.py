"""The caller's introduction — the name, the relation to the contract, and whether
the name plausibly matches the contract holder."""

from __future__ import annotations

import re

from ..contract.locale import vocab, vocab_map, vocab_set, vocab_text


def holder_name_matches(state, rt, caller_name: str) -> bool:
    """Does the caller's stated first name plausibly match the CRM account
    holder's name? Fuzzy by 4-letter prefix (STT garbles endings). True also
    when the holder name is unknown — no basis to challenge."""

    holder = state.identity.customer_name or (state.identity.phone_candidate or {}).get("name")
    if not holder:
        return True
    return (
        holder_spelling(state, caller_name) is not None
        or _begins_holder(caller_name, holder)
        or not _tokens(caller_name, holder)
    )


def holder_name_exact(state, heard: str | None) -> bool:
    """The name as heard IS the holder's first name, in any case form — nothing to say back (K8).
    Letter case and diacritics are ignored; the accusative counts only as written („Romą", never
    „Roma", another person's name). A garbled or cut name („Gedrus", „Pau") is not exact."""
    from ..contract.locale import lang
    from ..evidence import _fold

    holder = str(state.identity.customer_name or "").split()
    if not heard or not holder:
        return False
    forms, accusative = lang().first_name_forms(holder[0])
    said = heard.strip().lower()
    return said == accusative or _fold(said) in {_fold(f) for f in forms}


def _begins_holder(caller_name: str, holder: str) -> bool:
    """The heard name is the start of the holder's („Pau" for „Paulius"): speech cut it short,
    it is no other name. Only a match, never a spelling: the rest is not said back."""
    from ..evidence import _fold

    heard = [t for t in _fold(caller_name).split() if len(t) >= 3]
    names = [_fold(t) for t in str(holder).split() if len(t) >= 3]
    return any(h.startswith(c) for c in heard for h in names)


def _tokens(caller_name: str, holder: str | None) -> bool:
    from ..evidence import _fold

    return bool(
        [t for t in _fold(caller_name).split() if len(t) >= 3]
        and [t for t in _fold(str(holder or "")).split() if len(t) >= 3]
    )


def holder_spelling(state, caller_name: str) -> str | None:
    """The holder's own spelling of the name the caller said, when what we heard is that name
    garbled by speech recognition („Gedrus" → „Giedrius", „Paulus" → „Paulius"); None when it
    is a different name. Saying it back reveals nothing — it is the name the caller gave.

    2026-10-14: a 4-letter prefix was too strict („gedr" ≠ „gied") and opened the „contract in
    another name" question for the holder himself.
    """
    from ..evidence import _fold

    holder = state.identity.customer_name or (state.identity.phone_candidate or {}).get("name")
    if not holder:
        return None
    for c in [t for t in _fold(caller_name).split() if len(t) >= 3]:
        for raw in str(holder).split():
            h = _fold(raw)
            if len(h) < 3:
                continue
            # #78 (live 2026-11-20: „Roma" → „Tomas", „Darasa" → „Rasa"): only the same name
            # garbled — the same first letter, close in length — takes the holder's spelling;
            # anything else is another name, said back as heard.
            if c[0] != h[0] or abs(len(c) - len(h)) > 2:
                continue
            if c[:4] == h[:4] or (min(len(c), len(h)) >= 4 and _distance(c, h) <= 2):
                return raw.capitalize()
    return None


def _distance(a: str, b: str) -> int:
    """Edit distance — how many letters differ (insert, drop, swap one)."""
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def detect_caller_relation(text: str | None, *, holder_asked: bool = False) -> str:
    """Keyword-read the caller's relation to the contract from their intro. Record
    + confidence signal only — never a gate. `holder_asked`: the words answer our question
    whose the contract is, so a plain „taip" / „aš" says it is theirs; „Aš Lukas" to any other
    question says nothing about it."""
    if not text:
        return "unknown"
    low = text.lower()
    # Relation words WIN over a contract mention: "žmona sutartį sudariusio" names the
    # HOLDER'S wife — the caller is family, even though "sutart..." appears.
    for rel in ("family", "tenant", "helper"):
        if any(m in low for m in vocab_map("caller_relation_marks")[rel]):
            return rel
    if any(m in low for m in vocab("caller_not_holder")):
        return "other"  # explicitly not the holder, relation unstated
    if any(m in low for m in vocab_map("caller_relation_marks")["holder"]):
        return "holder"
    if holder_asked and set(re.findall(r"\w+", low)) & set(vocab("caller_plain_yes")):
        return "holder"  # a plain yes to "ar jūs sutartį sudaręs asmuo?"
    return "unknown"


def _asked_us_to_call(words: list[str], i: int, marks: dict) -> bool:
    """„Tėvas prašė paskambinti": the call is made for them. Not „meistras prašė paskambinti",
    „mama sakė, kad neveikia", „tėvas neprašė", „kaimynas liepė išjungti, paskambinau jums"."""
    if words[i] not in (*marks["family_asks"], *marks["helper_asks"]):
        return False
    said = words[i + 1 : i + 8]
    asked = next((n for n, w in enumerate(said) if w.startswith(tuple(marks["asked"]))), None)
    if asked is None or any(w in ".,!?;:" for w in said[:asked]):
        return False
    what = said[asked + 1 :]
    if what[:1] == [","] and what[1:2] == ["kad"]:
        what = what[1:]
    stop = next((n for n, w in enumerate(what) if w in ".,!?;:"), len(what))
    what = what[:stop]
    if what[:1] == ["kad"]:
        return any(w.startswith(tuple(marks["that_i_call"])) for w in what)
    return any(w in marks["to_call"] for w in what)


def stated_relation(text: str | None) -> str | None:
    """Whose contract the call is about, said unasked: „skambinu dėl tėvo", „dėl mamos, jai
    neveikia", „tėvo vardu", „tėvas prašė paskambinti". "family" / "helper", or None.

    Only a sentence about the CALL counts. A relative who is merely mentioned („mama sakė",
    „brolis atjungė laidą"), a thing of theirs („dėl vaiko pamokų") or a denial („ne tėvo vardu")
    says nothing about the contract."""
    import re as _re

    from ..evidence import _fold

    raw = _re.findall(r"\w+|[.,!?;:]", text or "")
    words = [_fold(w) for w in raw]
    marks = vocab_map("stated_relation")
    for i, word in enumerate(words):
        relation = next((r for r in ("family", "helper") if word in marks[r]), None)
        if relation is None:
            if _asked_us_to_call(words, i, marks):
                return "helper" if word in marks["helper_asks"] else "family"
            continue
        after = i + 1
        if word in marks["with_member"] and words[after : after + 1] == ["nario"]:
            after += 1
        before = i - 1
        while before >= 0 and words[before] in marks["own"]:
            before -= 1
        lead = words[before] if before >= 0 else ""
        if words[after : after + 1] == ["vardu"]:
            if lead != "ne":
                return relation
            continue
        if lead != "del" or (before and words[before - 1] == "ne"):
            continue
        about_them = (
            after >= len(words)
            or words[after] in ".,!?;:"
            or raw[after][0].isupper()
            or raw[after][0].isdigit()
            or words[after].startswith(tuple(marks["then"]))
        )
        called = any(
            w.startswith(tuple(marks["calling"])) for w in words[max(0, before - 3) : before]
        )
        for_them = any(w in marks["for_them"] for w in words[after : after + 3])
        if about_them and (called or for_them):
            return relation
    return None


def contract_is_mine(text: str | None) -> bool:
    """„Ne, sutartis mano", „mano vardu sutartis": the caller takes the relation back. „Ne mano
    vardu" and „sutartis mano mamos" say the opposite."""
    from ..evidence import _fold

    words = [_fold(w) for w in re.findall(r"\w+|[^\w\s]", text or "")]
    marks = vocab_map("stated_relation")
    others = {*marks["family"], *marks["helper"]}
    for mine in (m.split() for m in marks["mine"]):
        n = len(mine)
        for i in range(len(words) - n + 1):
            if words[i : i + n] != mine or (i and words[i - 1] == "ne"):
                continue
            if not others & set(words[i + n : i + n + 1]):
                return True
    return False


def reports_the_case(text: str | None) -> bool:
    """A reply that tells about the fault, not who is calling („Lemputės dega", „Internetas
    neveikia"): a client fact or a device / service state word in it. Such a reply to the name
    read-back is no new name."""
    if not text:
        return False
    from ..evidence import extract_client_facts

    if extract_client_facts(text):
        return True
    words = [t.strip(".,!?…").lower() for t in text.split()]
    stems = tuple(vocab("case_report_stems"))
    return any(w.startswith(stems) for w in words if w)


def extract_caller_name(text: str | None) -> str | None:
    """Pull the bare NAME out of an intro sentence — "Mano vardas Andrius" -> "Andrius".
    The pattern after "vardas/vardu" („vardu esu Paulius") wins; otherwise the first
    capitalized token that is not a filler. None when nothing name-like is found (caller
    stays verbatim-less; the capture records "nenurodyta" via its own filter)."""
    if not text:
        return None
    import re as _re

    m = _re.search(
        rf"vard(?:as|u)(?:\s+(?:yra|esu))?\s+({vocab_text('name_word')})", text, _re.IGNORECASE
    )
    if m and m.group(1).lower() not in vocab_set("name_stop_words") and not _place(m.group(1)):
        return m.group(1).capitalize()
    if about_an_address(text, city_counts=False):
        # #85 (live 2026-11-23: „Taip, dėl V. 29 Šiauliai" → „Išgirdau — Šiauliai"; „Aš
        # skambinau dėl Vilniaus gatvės" → „Vilniaus"): a sentence about the address names no
        # caller — nothing is taken, and the name is asked again. A city alone does not make
        # it one (live 2026-11-24: „Šiauliuose, jo, Šiauliai. Giedrius, manau" lost „Giedrius"):
        # the city is skipped as a place below.
        return None
    for tok in _re.findall(vocab_text("name_word"), text):
        if tok.lower() not in vocab_set("name_stop_words") and len(tok) >= 3:
            if _place(tok):
                continue
            if _garbled_marker(tok):
                continue  # „Panavardos" — STT of „mano vardas" (live 2026-10-12)
            return tok.capitalize()
    return None


def holder_said(text: str | None) -> str | None:
    """„Tomo vardu sutartis" — the word before „vardu" names whose the contract is (the
    genitive, as said), not the caller. None when the sentence is no such statement („mano
    vardu", „žmonos vardu" are the caller's own or a relation's)."""
    if not text:
        return None
    import re as _re

    m = _re.search(rf"({vocab_text('name_word')})\s+vardu\b", text)
    if not m:
        return None
    word = m.group(1)
    if not word[:1].isupper() or word.lower() in vocab_set("name_stop_words"):
        return None
    if _place(word) or len(word) < 3:
        return None
    return word


def _place(token: str) -> bool:
    """A city word („Šiauliai", „Vilniaus") — a place, never a caller's name."""
    low = token.lower()
    return any(low.startswith(s) for s in (*vocab("served_city_stems"), *vocab("big_city_stems")))


def about_an_address(text: str, city_counts: bool = True) -> bool:
    """The sentence talks about an address: a house number, a street, a district, the word
    „adresas" — or a city (unless `city_counts` is False)."""
    import re as _re

    low = f" {text.lower()} "
    if _re.search(r"\d", low):
        return True
    marks = (
        *vocab("address_content_words"),
        *vocab("street_kind_words"),
        *vocab("district_words"),
        *vocab("address_topic_words"),
    )
    if any(m in low for m in marks):
        return True
    return city_counts and any(_place(t) for t in _re.findall(r"\w+", text))


def _garbled_marker(token: str) -> bool:
    """A word that is no name: the name QUESTION's own vocabulary mangled by STT, or a filler."""
    low = token.lower()
    if len(set(low)) <= 2:
        return True  # „Ėėė", „Mmm" — a filler sound, not a name
    return any(m in low for m in vocab("name_marker_stems"))


def introduced_name(text: str | None) -> str | None:
    """A name the caller GAVE unasked — „Labą dieną, esu Paulius, neveikia internetas".

    Strict on purpose (it runs over sentences that were about something else): only after an
    introduction marker, and only a capitalised word that is not a filler. „Aš esu darbe" is
    no name. Live 2026-10-12 the caller said „esu Paulius" first and was asked for the name
    anyway („tikiuosi minėjau").
    """
    if not text:
        return None
    import re as _re

    markers = "|".join(_re.escape(m) for m in vocab("caller_intro_markers"))
    m = _re.search(
        rf"(?:^|[\s,.;])(?:{markers})\s+({vocab_text('name_word')})", text, _re.IGNORECASE
    )
    if not m:
        return None
    name = m.group(1)
    if not name[:1].isupper() or name.lower() in vocab_set("name_stop_words"):
        return None
    after = text[m.end() :].strip().lower().split()
    if after and (
        after[0][:1].isdigit() or any(after[0].startswith(w) for w in vocab("not_name_followers"))
    ):
        return None  # „čia Vilniaus g. 29" — an address, not a name
    if len(name) < 3 or _garbled_marker(name):
        return None
    return name.capitalize()


def name_in_passing(text: str | None, streets: list[str] | None = None) -> str | None:
    """A name said in any turn, before anyone asked (D-23 notes): „esu Paulius", and the name
    put before the word itself — „Tomas, manau, vardas", „rasa, manau vardas" (ASR also writes
    „varnas"). Never from a question („O koks jūsų vardas?"), a pronoun or filler before the
    word, or a street of the registry (`streets`). The note is confirmed before it is used."""
    name = introduced_name(text)
    if name or not text:
        return name
    import re as _re

    from .detectors import is_real_question

    if is_real_question(text):
        return None

    word = vocab_text("name_word")
    m = _re.search(
        rf"({word}),?\s+(?:manau,?\s+(?:vard|varn)\w*|(?:mano\s+)?vardas\b)", text, _re.IGNORECASE
    )
    if not m:
        return None
    name = m.group(1)
    low = name.lower()
    if low in vocab_set("name_stop_words") or low in vocab_set("not_a_name") or len(name) < 3:
        return None
    if low in vocab_set("not_a_name_before_vardas"):
        return None
    if _place(name) or _garbled_marker(name):
        return None
    from ..evidence import _fold

    if any(_fold(name) == _fold(str(s)) for s in streets or ()):
        return None  # „Tilžės, manau, varnas" — the street, garbled „gatvė"
    return name.capitalize()
