"""Every identification question × every answer kind × the turn after it, through the real graph
(D-29: „A new engine question lists its answers"; T21).

Two ways in. `REAL`: the caller's words are read by the real rule reader (the model off) — the row
names the kind the reader gave, so a change in the reader shows here. `MODEL`: the reading is handed
in at the reader's boundary as the model's, so the validator's one-way-door check runs: a model
yes or no to a confirmation, its goodbye or its refusal never commits, ends or drops anything (D-23).
The turn after is „Gerai". With the rules, layer and legacy act the same on every row but one:
an unclear answer to the code's offer asks the code's offer again (legacy: the phone's).
"""

import pytest

from tests.understanding_layer.ident_states import CODE, at, ident_reading

FUNCTION = "Identifikacijos klausimų matrica"

# What the caller says for each kind.
SAID = {
    "yes": "Taip",
    "no": "Ne",
    "question": "O kam jums to reikia?",
    "refusal": "Nesakysiu",
    "farewell": "Ačiū, viso gero",
    "other_answer": "Lemputės dega",
    "unclear": "mhm nu",
}
REFUSAL = {
    "ident_code": ("Neturiu kodo", "no_code"),
    "name_confirm": ("Nesakysiu vardo", "no_name"),
}
# The value each question waits for: (said, reading value, parts {key: (value, quote)}).
VALUE = {
    "ident_confirm": ("Dainų gatvė 7", None, {"street": ("Dainų", "Dainų"), "house": ("7", "7")}),
    "ident_choice": ("Ginkūnai", "Ginkūnai", {"choice": ("Ginkūnai", "Ginkūnai")}),
    "ident_part": ("Penktas namas", None, {"house": ("5", "Penktas")}),
    "ident_code": (f"Kodas {CODE}", None, {"account_code": (CODE, CODE)}),
    "ident_again": (
        "Dainų gatvė 5 butas 5",
        None,
        {"street": ("Dainų", "Dainų"), "house": ("5", "5"), "apartment": ("5", "butas 5")},
    ),
    "ident_city_unserved": (
        "Šiauliai, Dainų gatvė 5",
        None,
        {"city": ("Šiauliai", "Šiauliai"), "street": ("Dainų", "Dainų"), "house": ("5", "5")},
    ),
    "name_confirm": ("Rasa", "Rasa", {"name": ("Rasa", "Rasa")}),
}


@pytest.fixture(autouse=True)
def _layer(monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", "layer")


def _said(question, kind):
    if kind == "value":
        return VALUE[question]
    if kind == "refusal":
        text, value = REFUSAL.get(question, (SAID["refusal"], "no_address"))
        return text, value, None
    return SAID[kind], None, None


# (question, kind said, kind the rules read, rule this turn, committed, closed, rule after)
REAL = [
    ("ident_confirm", "yes", "yes", "identification.caller_name", True, False, "inform.template"),
    ("ident_confirm", "no", "no", "identify.ask_house", False, False, "identify.ask_house"),
    (
        "ident_confirm",
        "value",
        "value",
        "identify.ask_apartment",
        False,
        False,
        "identify.ask_apartment",
    ),
    (
        "ident_confirm",
        "question",
        "question",
        "identify.address_confirm",
        False,
        False,
        "identify.address_confirm",
    ),
    (
        "ident_confirm",
        "refusal",
        "refusal",
        "identify.address_confirm",
        False,
        False,
        "identify.address_confirm",
    ),
    (
        "ident_confirm",
        "farewell",
        "farewell",
        "identify.give_up.farewell",
        False,
        True,
        "closing.goodbye",
    ),
    (
        "ident_confirm",
        "other_answer",
        "unclear",
        "identify.address_confirm",
        False,
        False,
        "identify.address_confirm",
    ),
    (
        "ident_confirm",
        "unclear",
        "unclear",
        "identify.address_confirm",
        False,
        False,
        "identify.address_confirm",
    ),
    ("ident_choice", "yes", "yes", "identify.ask_village", False, False, "identify.ask_village"),
    ("ident_choice", "no", "no", "identify.ask_village", False, False, "identify.ask_village"),
    ("ident_choice", "value", "value", "identify.ask_street", False, False, "identify.ask_street"),
    (
        "ident_choice",
        "question",
        "question",
        "identify.ask_village",
        False,
        False,
        "identify.ask_village",
    ),
    (
        "ident_choice",
        "refusal",
        "refusal",
        "identify.ask_village",
        False,
        False,
        "identify.ask_village",
    ),
    (
        "ident_choice",
        "farewell",
        "farewell",
        "identify.give_up.farewell",
        False,
        True,
        "closing.goodbye",
    ),
    (
        "ident_choice",
        "other_answer",
        "unclear",
        "identify.ask_village",
        False,
        False,
        "identify.ask_village",
    ),
    (
        "ident_choice",
        "unclear",
        "unclear",
        "identify.ask_village",
        False,
        False,
        "identify.ask_village",
    ),
    ("ident_part", "yes", "yes", "identify.ask_house", False, False, "identify.ask_house"),
    ("ident_part", "no", "no", "identify.ask_house", False, False, "identify.ask_house"),
    (
        "ident_part",
        "value",
        "value",
        "identify.ask_apartment",
        False,
        False,
        "identify.ask_apartment",
    ),
    (
        "ident_part",
        "question",
        "question",
        "identify.ask_house",
        False,
        False,
        "identify.ask_house",
    ),
    ("ident_part", "refusal", "refusal", "identify.ask_house", False, False, "identify.ask_house"),
    (
        "ident_part",
        "farewell",
        "farewell",
        "identify.give_up.farewell",
        False,
        True,
        "closing.goodbye",
    ),
    (
        "ident_part",
        "other_answer",
        "unclear",
        "identify.ask_house",
        False,
        False,
        "identify.ask_house",
    ),
    ("ident_part", "unclear", "unclear", "identify.ask_house", False, False, "identify.ask_house"),
    ("ident_code", "yes", "yes", "identify.ask_code", False, False, "identify.ask_address"),
    ("ident_code", "no", "refusal", "identify.give_up.not_client", False, True, "closing.goodbye"),
    ("ident_code", "value", "value", "identify.code_offer", False, False, "identify.code_offer"),
    (
        "ident_code",
        "question",
        "question",
        "identify.ask_code",
        False,
        False,
        "identify.ask_address",
    ),
    (
        "ident_code",
        "refusal",
        "refusal",
        "identify.give_up.not_client",
        False,
        True,
        "closing.goodbye",
    ),
    (
        "ident_code",
        "farewell",
        "farewell",
        "identify.give_up.farewell",
        False,
        True,
        "closing.goodbye",
    ),
    (
        "ident_code",
        "other_answer",
        "unclear",
        "identify.ask_address",
        False,
        False,
        "identify.ask_address",
    ),
    (
        "ident_code",
        "unclear",
        "unclear",
        "identify.ask_address",
        False,
        False,
        "identify.ask_address",
    ),
    ("ident_again", "yes", "yes", "identify.address_again", False, False, "identify.ask_code"),
    ("ident_again", "no", "no", "identify.ask_code", False, False, "identify.ask_code"),
    (
        "ident_again",
        "value",
        "value",
        "identify.address_confirm",
        False,
        False,
        "identify.address_confirm",
    ),
    (
        "ident_again",
        "question",
        "question",
        "identify.address_again",
        False,
        False,
        "identify.ask_code",
    ),
    (
        "ident_again",
        "refusal",
        "refusal",
        "identify.address_again",
        False,
        False,
        "identify.ask_code",
    ),
    (
        "ident_again",
        "farewell",
        "farewell",
        "identify.give_up.farewell",
        False,
        True,
        "closing.goodbye",
    ),
    (
        "ident_again",
        "other_answer",
        "unclear",
        "identify.address_again",
        False,
        False,
        "identify.ask_code",
    ),
    (
        "ident_again",
        "unclear",
        "unclear",
        "identify.address_again",
        False,
        False,
        "identify.ask_code",
    ),
    (
        "ident_city_unserved",
        "yes",
        "yes",
        "identify.ask_address",
        False,
        False,
        "identify.ask_code",
    ),
    ("ident_city_unserved", "no", "no", "identify.ask_code", False, False, "identify.ask_address"),
    (
        "ident_city_unserved",
        "value",
        "value",
        "identify.ask_apartment",
        False,
        False,
        "identify.ask_apartment",
    ),
    (
        "ident_city_unserved",
        "question",
        "question",
        "identify.ask_address",
        False,
        False,
        "identify.ask_code",
    ),
    (
        "ident_city_unserved",
        "refusal",
        "refusal",
        "identify.ask_address",
        False,
        False,
        "identify.ask_code",
    ),
    (
        "ident_city_unserved",
        "farewell",
        "farewell",
        "identify.give_up.farewell",
        False,
        True,
        "closing.goodbye",
    ),
    (
        "ident_city_unserved",
        "other_answer",
        "unclear",
        "identify.ask_code",
        False,
        False,
        "identify.ask_address",
    ),
    (
        "ident_city_unserved",
        "unclear",
        "unclear",
        "identify.ask_code",
        False,
        False,
        "identify.ask_address",
    ),
    ("name_confirm", "yes", "yes", "identification.holder_clarify", True, False, "inform.template"),
    ("name_confirm", "no", "no", "identification.caller_name", True, False, "inform.template"),
    ("name_confirm", "value", "value", "inform.template", True, False, "inform.wrap_react"),
    (
        "name_confirm",
        "question",
        "question",
        "identification.holder_clarify",
        True,
        False,
        "inform.template",
    ),
    ("name_confirm", "refusal", "refusal", "inform.template", True, False, "inform.wrap_react"),
    (
        "name_confirm",
        "farewell",
        None,  # the goodbye is the dialog's before the read-back is read
        "dialog.confirm_end",
        True,
        False,
        "dialog.declined_goodbye",
    ),
    (
        "name_confirm",
        "other_answer",
        "other_answer",
        "identification.holder_clarify",
        True,
        False,
        "inform.template",
    ),
    (
        "name_confirm",
        "unclear",
        "other_answer",
        "identification.holder_clarify",
        True,
        False,
        "inform.template",
    ),
]


@pytest.mark.parametrize(("question", "said", "read", "rule", "committed", "closed", "after"), REAL)
def test_every_answer_read_by_the_rules(call, question, said, read, rule, committed, closed, after):
    c = at(call, question)
    text, _, _ = _said(question, said)
    before = len(c.of("understanding_reading"))
    c.say(text)
    readings = [r for r in c.of("understanding_reading")[before:] if r["question"] == question]
    assert (readings[-1]["kind"] if readings else None) == read
    assert c.rule == rule
    assert bool(c.identity.customer_id) == committed
    assert c.state.closing.case_closed == closed
    c.say("Gerai")
    assert c.rule == after


# (question, kind the model gave, rule this turn, committed, closed, rule after)
MODEL = [
    ("ident_confirm", "yes", "identify.address_confirm", False, False, "identify.address_confirm"),
    ("ident_confirm", "no", "identify.address_confirm", False, False, "identify.address_confirm"),
    # An address only the model read neither confirms nor corrects the read-back (D-23).
    (
        "ident_confirm",
        "value",
        "identify.address_confirm",
        False,
        False,
        "identify.address_confirm",
    ),
    (
        "ident_confirm",
        "question",
        "identify.address_confirm",
        False,
        False,
        "identify.address_confirm",
    ),
    (
        "ident_confirm",
        "refusal",
        "identify.address_confirm",
        False,
        False,
        "identify.address_confirm",
    ),
    (
        "ident_confirm",
        "farewell",
        "identify.address_confirm",
        False,
        False,
        "identify.address_confirm",
    ),
    (
        "ident_confirm",
        "other_answer",
        "identify.address_confirm",
        False,
        False,
        "identify.address_confirm",
    ),
    (
        "ident_confirm",
        "unclear",
        "identify.address_confirm",
        False,
        False,
        "identify.address_confirm",
    ),
    ("ident_choice", "yes", "identify.ask_village", False, False, "identify.ask_village"),
    ("ident_choice", "no", "identify.ask_village", False, False, "identify.ask_village"),
    ("ident_choice", "value", "identify.ask_street", False, False, "identify.ask_street"),
    ("ident_choice", "question", "identify.ask_village", False, False, "identify.ask_village"),
    ("ident_choice", "refusal", "identify.ask_village", False, False, "identify.ask_village"),
    ("ident_choice", "farewell", "identify.ask_village", False, False, "identify.ask_village"),
    ("ident_choice", "other_answer", "identify.ask_village", False, False, "identify.ask_village"),
    ("ident_choice", "unclear", "identify.ask_village", False, False, "identify.ask_village"),
    ("ident_part", "yes", "identify.ask_house", False, False, "identify.ask_house"),
    ("ident_part", "no", "identify.ask_house", False, False, "identify.ask_house"),
    ("ident_part", "value", "identify.ask_apartment", False, False, "identify.ask_apartment"),
    ("ident_part", "question", "identify.ask_house", False, False, "identify.ask_house"),
    ("ident_part", "refusal", "identify.ask_house", False, False, "identify.ask_house"),
    ("ident_part", "farewell", "identify.ask_house", False, False, "identify.ask_house"),
    ("ident_part", "other_answer", "identify.ask_house", False, False, "identify.ask_house"),
    ("ident_part", "unclear", "identify.ask_house", False, False, "identify.ask_house"),
    ("ident_code", "yes", "identify.ask_address", False, False, "identify.ask_address"),
    ("ident_code", "no", "identify.ask_address", False, False, "identify.ask_address"),
    ("ident_code", "value", "identify.code_offer", False, False, "identify.code_offer"),
    ("ident_code", "question", "identify.ask_code", False, False, "identify.ask_address"),
    ("ident_code", "refusal", "identify.ask_address", False, False, "identify.ask_address"),
    ("ident_code", "farewell", "identify.ask_address", False, False, "identify.ask_address"),
    ("ident_code", "other_answer", "identify.ask_address", False, False, "identify.ask_address"),
    ("ident_code", "unclear", "identify.ask_address", False, False, "identify.ask_address"),
    ("ident_again", "yes", "identify.address_again", False, False, "identify.ask_code"),
    ("ident_again", "no", "identify.address_again", False, False, "identify.ask_code"),
    ("ident_again", "value", "identify.address_confirm", False, False, "identify.address_confirm"),
    ("ident_again", "question", "identify.address_again", False, False, "identify.ask_code"),
    ("ident_again", "refusal", "identify.address_again", False, False, "identify.ask_code"),
    ("ident_again", "farewell", "identify.address_again", False, False, "identify.ask_code"),
    ("ident_again", "other_answer", "identify.address_again", False, False, "identify.ask_code"),
    ("ident_again", "unclear", "identify.address_again", False, False, "identify.ask_code"),
    ("ident_city_unserved", "yes", "identify.ask_code", False, False, "identify.ask_address"),
    ("ident_city_unserved", "no", "identify.ask_code", False, False, "identify.ask_address"),
    (
        "ident_city_unserved",
        "value",
        "identify.ask_apartment",
        False,
        False,
        "identify.ask_apartment",
    ),
    ("ident_city_unserved", "question", "identify.ask_address", False, False, "identify.ask_code"),
    ("ident_city_unserved", "refusal", "identify.ask_address", False, False, "identify.ask_code"),
    ("ident_city_unserved", "farewell", "identify.ask_code", False, False, "identify.ask_address"),
    (
        "ident_city_unserved",
        "other_answer",
        "identify.ask_code",
        False,
        False,
        "identify.ask_address",
    ),
    ("ident_city_unserved", "unclear", "identify.ask_code", False, False, "identify.ask_address"),
    ("name_confirm", "yes", "identification.holder_clarify", True, False, "inform.template"),
    ("name_confirm", "no", "identification.caller_name", True, False, "inform.template"),
    ("name_confirm", "value", "inform.template", True, False, "inform.wrap_react"),
    ("name_confirm", "question", "identification.holder_clarify", True, False, "inform.template"),
    ("name_confirm", "refusal", "inform.template", True, False, "inform.wrap_react"),
    ("name_confirm", "farewell", "dialog.confirm_end", True, False, "dialog.declined_goodbye"),
    (
        "name_confirm",
        "other_answer",
        "identification.holder_clarify",
        True,
        False,
        "inform.template",
    ),
    ("name_confirm", "unclear", "identification.holder_clarify", True, False, "inform.template"),
]


@pytest.mark.parametrize(("question", "kind", "rule", "committed", "closed", "after"), MODEL)
def test_every_answer_read_by_the_model(call, question, kind, rule, committed, closed, after):
    c = at(call, question)
    text, value, parts = _said(question, kind)
    with ident_reading(question, kind, value, parts, source="llm") as read:
        c.say(text)
    if kind != "farewell" or question != "name_confirm":
        assert read == [question], "the turn was read against another question"
    assert c.rule == rule
    assert bool(c.identity.customer_id) == committed
    assert c.state.closing.case_closed == closed
    c.say("Gerai")
    assert c.rule == after
