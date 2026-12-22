"""The caller's payment claim in a debt dispute — when, how and how much they paid.

The responsible person searches for the payment by these details, so the agent asks for the
missing ones and the ticket carries them as the caller said them.
"""

from __future__ import annotations

import re

from ..contract.locale import lang, vocab, vocab_map

PARTS = ("when", "how", "amount")
# The order the agent asks in: the way of paying last — it carries its examples.
ASK_ORDER = ("when", "amount", "how")


def read_payment_claim(text: str | None) -> dict[str, str]:
    """The parts of a payment the caller named in this sentence („liepą, 40 eurų, banku")."""
    if not text:
        return {}
    low = _norm(text)
    found: dict[str, str] = {}
    amount = _sum_with_currency(low)
    if amount:
        found["amount"] = amount
    when = _when(low)
    if when:
        found["when"] = when
    how = _how(low)
    if how:
        found["how"] = how
    return found


def _how(low: str) -> str | None:
    """„pavedimu per Swedbank" → „banko pavedimu, per Swedbank"; a vague „per banką" only alone."""
    named = {s: label for s, label in vocab_map("payment_methods").items() if s in low}
    vague = set(vocab("payment_methods_vague"))
    if any(s not in vague for s in named):
        named = {s: label for s, label in named.items() if s not in vague}
    labels = list(dict.fromkeys(named.values()))
    return ", ".join(labels) or None


def merge_claim(old: dict[str, str], new: dict[str, str]) -> dict[str, str]:
    """A later sentence corrects the date and the sum but adds to the way of paying."""
    merged = {**old, **new}
    before, after = old.get("how"), new.get("how")
    vague = {vocab_map("payment_methods")[s] for s in vocab("payment_methods_vague")}
    if before and after and before not in vague and after not in before:
        merged["how"] = f"{before}, {after}"
    elif before and after and after in before:
        merged["how"] = before
    return merged


def _norm(text: str) -> str:
    """Lower case, number words as digits, a day in words („penkioliktą") as „15-ą"."""
    low = lang().normalize_numbers(text).lower()
    for stem, day in vocab_map("payment_day_words").items():
        low = re.sub(rf"\b{stem}\w*", f"{day}-ą", low)
    return low


def _sum_with_currency(low: str) -> str | None:
    """„49 eurai 18 centų", „40 eur"; „49.18" is a sum by its cents (never „11.15", a date or a time)."""
    m = re.search(r"(\d+(?:[.,]\d{1,2})?)\s*(?:eur\w*|€)(?:\s*(?:ir\s+)?(\d{1,2})\s*cent)?", low)
    if m:
        cents = f",{int(m.group(2)):02d}" if m.group(2) else ""
        return f"{m.group(1).replace('.', ',')}{cents} €"
    for m in re.finditer(r"(?<![\d.,])(\d{1,4})[.,](\d{2})(?![\d]|[.,]\d)", low):
        if int(m.group(1)) > 31 or int(m.group(2)) > 59:
            return f"{m.group(1)},{m.group(2)} €"
    return None


# „15-ą", „15-ąją", „15 d.": a number that says itself it is a day.
_DAY_MARKED = re.compile(r"(?<![\d.,])(\d{1,2})(?:-?\s?(?:ą|ąją|os|ta|tą)\b|\s*d\b)")


def _day(number: str | None) -> str | None:
    return str(int(number)) if number and 1 <= int(number) <= 31 else None


def _marked_day(low: str) -> str | None:
    m = _DAY_MARKED.search(low)
    return _day(m.group(1)) if m else None


def _when(low: str) -> str | None:
    """A month („liepą", „liepos 10 d.") or a relative day („vakar", „prieš savaitę"). „Už liepą"
    names the bill paid, not when; „ne lapkričio, spalio" says October."""
    for stem, month in vocab_map("payment_months").items():
        # „liepą 40 eur" names the sum, not the 40th day.
        m = re.search(
            rf"(?<!\bne )(?<!\buž )(?<!\buz )\b{stem}\w*"
            r"(?:\s+(?:mėn\w*\.?\s+)?(\d{1,2})(?![\d]|[.,]\d|\s*(?:eur|€)))?",
            low,
        )
        if m:
            day = _day(m.group(1)) or _marked_day(low)
            return f"{month.split()[0]} {day} d." if day else month
    for word in vocab("payment_relative_days"):
        # „prieš savaitę", „praeitą mėnesį" need their next word; „vakar" stands alone.
        tail = r"\s+(?:\d+\s+)?\w+" if word in vocab("payment_relative_needs_next") else ""
        m = re.search(rf"\b{re.escape(word)}\w*{tail}", low)
        if m:
            return m.group(0).strip()
    return None


def asked_day(text: str | None) -> str | None:
    """The day in the answer to „Kada mokėjote?": „15.", „penkioliktą" — not „pirmą kartą", not a
    sum, not a number of days („prieš 2 savaites")."""
    if not text:
        return None
    low = _norm(text)
    marked = _marked_day(low)
    if marked:
        return marked
    for m in re.finditer(r"(?<![\d.,])(\d{1,2})(?!\d|[.,]\d)(?=\W*(\w*))", low):
        if m.group(2).startswith(tuple(vocab("payment_not_a_day"))):
            continue
        day = _day(m.group(1))
        if (
            day
            and _when(low) != f"prieš {m.group(1)}"
            and not re.search(rf"prie[sš]\s+{m.group(1)}\b", low)
        ):
            return day
    return None


def asked_amount(text: str | None) -> str | None:
    """The sum in the answer to „Kokią sumą sumokėjote?" — the phone line loses „eurų" („39 sol."),
    splits the cents off („49 98") and says the digits twice („50. 5 0."). A day („lapkričio 15"),
    a time ago („prieš 2 savaites"), a count („už du mėnesius", „2 kartus"), an hour to call
    („po 17") or a phone number is no sum."""
    if not text:
        return None
    low = _norm(text)
    named = _sum_with_currency(low)
    if named:
        return named
    low = _DAY_MARKED.sub(" ", low)
    for stem in vocab_map("payment_months"):
        low = re.sub(rf"\b{stem}\w*\s+(?:0?[1-9]|[12]\d|3[01])(?!\d|[.,]\d)", " ", low)
    low = re.sub(r"\bprie[sš]\s+\d+\s+\w+", " ", low)
    hour_before = "|".join(map(re.escape, vocab("payment_hour_before")))
    low = re.sub(rf"\b(?:{hour_before})\s+\d+(?:[.:]\d{{2}})?", " ", low)
    counted = "|".join(map(re.escape, vocab("payment_not_a_sum")))
    low = re.sub(rf"(?<![\d.,])\d+(?:[.,]\d{{1,2}})?(?=\s*(?:{counted}))", " ", low)
    numbers = re.findall(r"\d+(?:[.,]\d{1,2})?", low)
    if not numbers or not 0 < float(numbers[0].replace(",", ".")) < 10000:
        return None
    first, rest = numbers[0], numbers[1:]
    if len(rest) == 1 and len(rest[0]) == 2 and first.isdigit() and 1 < len(first) < 4:
        return f"{first},{rest[0]} €" if rest[0] != first else f"{first} €"
    if rest and "".join(rest) != first and any(r != first for r in rest):
        return None  # several numbers: which one is the sum is not a guess
    return f"{first.replace('.', ',')} €"


def corrected(text: str | None) -> dict[str, str]:
    """A bare number that corrects what was read back: „Ne, 49 mokėjau. Taip, registruoti." (the
    sum), „Ne, 16-ą" (the day). Only in a sentence that opens with „ne", speaks of paying or holds
    nothing else — „Taip, skambinkit po 17" corrects nothing."""
    if not text:
        return {}
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    for sentence in sentences:
        low = sentence.lower()
        opens_no = re.match(r"ne\b", low) is not None
        only_number = re.fullmatch(r"[\d\s.,]+", lang().normalize_numbers(low)) is not None
        if not (opens_no or only_number or any(w in low for w in vocab("payment_claim_words"))):
            continue
        day = _marked_day(_norm(sentence))
        if day:
            return {"day": day}
        amount = asked_amount(sentence)
        if amount:
            return {"amount": amount}
    return {}


def with_day(claim: dict[str, str], day: str) -> str:
    """„lapkričio mėn." and the day 15 → „lapkričio 15 d."; a day alone stands as said."""
    month = (claim.get("when") or "").split()
    known = {m.split()[0] for m in vocab_map("payment_months").values()}
    return f"{month[0]} {day} d." if month and month[0] in known else f"{day} d."


def missing_parts(claim: dict[str, str]) -> list[str]:
    return [p for p in ASK_ORDER if not claim.get(p)]
