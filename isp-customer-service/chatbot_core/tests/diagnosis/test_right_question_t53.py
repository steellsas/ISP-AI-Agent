"""An answer goes to the question it answers (T53): „ne, aš sakiau…" objects and answers nothing,
and a bare „taip" is no answer to a question the caller never heard."""

import pytest

from tests.replay import reopened_at

FUNCTION = "Atsakymas teisingam klausimui (T53)"
PART_OF_AREA = ("solution",)

OFFER = (
    "Supratau, ir kitoje rozetėje nedega.",
    "Kol meistras atvyks, galiu laikinai paleisti internetą per jūsų kompiuterį.",
    "Ar norite?",
)


@pytest.fixture
def at_cable(diagnosing):
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu.", "Nedega nė viena"]:
        c.say(text)
    assert c.rule == "case.check_power"
    return c


# --- the objection --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("words", "rest"),
    [
        ("Ooooj, ne, aš pasakiau televizorius.", "televizorius."),
        ("Ne, sakiau, kad įkištas", "įkištas"),
        ("Ne, ne, aš gi sakiau ne", "ne"),
        ("Ne, sakiau.", ""),
        ("Ne", None),
        ("Ne, neįkištas", None),
        ("Ne, ištrauktas", None),
        ("Ne, nesakiau", None),
        ("Ne, mano vardas Jonas", None),
        ("Taip, sakiau", None),
        ("Sakiau, kad ne", None),
        ("", None),
    ],
)
def test_what_is_an_objection(words, rest):
    from agent.perceive.detectors import objects_to_us

    assert objects_to_us(words) == rest


@pytest.mark.parametrize(
    ("words", "value"),
    [
        ("Ne", "unplugged"),
        ("Ne, neįkištas", "unplugged"),
        ("Ne, ištrauktas", "unplugged"),
        ("Ne, sakiau, kad ištrauktas", "unplugged"),
        ("Ne, sakiau, kad įkištas", "plugged"),
        ("Ne, aš sakiau televizorius", None),
        ("Ne, sakiau.", None),
        ("Nedega nė viena", None),
    ],
)
def test_what_the_cable_question_hears(at_cable, words, value):
    c = at_cable
    c.say(words)
    assert c.state.case.facts.get("power_cable") == value


# --- the step asked again after an objection: every way out ----------------------------------


@pytest.fixture
def objected(at_cable):
    at_cable.say("Ne, aš sakiau televizorius")
    assert at_cable.state.case.step_said == at_cable.state.case.step
    assert "laidas" in at_cable.replies[-1]
    return at_cable


def test_the_step_is_answered_after_the_objection(objected):
    objected.say("Tvirtai įkištas")
    assert objected.state.case.facts["power_cable"] == "plugged"


def test_objections_end_at_the_ladders_cap(objected):
    for _ in range(8):
        objected.say("Ne, aš sakiau televizorius")
        if objected.rule != "case.clarify":
            break
    assert objected.rule != "case.clarify"
    assert "power_cable" not in objected.state.case.facts


def test_a_goodbye_after_the_objection(objected):
    objected.say("Viso gero")
    assert objected.rule == "dialog.confirm_end"
    objected.say("Ne")
    assert "power_cable" not in objected.state.case.facts


# --- the question the caller talked over before it was said ----------------------------------


@pytest.fixture
def offer_cut(at_cable):
    """The computer is known, so the consent question opens the topic with the finding and the
    offer; the caller speaks over the first sentence."""
    c = at_cable
    c.say("Maitinimo laidas įkištas tvirtai.")
    c.say("Turiu kompiuterį.")
    c.say("Ne, ir kitoje rozetėje nedega.", llm=" ".join(OFFER))
    assert c.rule == "case.bridge_consent", c.rules
    assert c.state.dialog.asked.unheard is None
    c.session.apply_delivery(list(OFFER), 0)
    assert c.state.dialog.asked.unheard == "cut"
    return c


@pytest.mark.parametrize("words", ["Turiu.", "Turiu, nešiuojam.", "Taip.", "Gerai.", "Ne."])
def test_a_bare_answer_to_an_unheard_question_is_none(offer_cut, words):
    c = offer_cut
    c.say(words, llm=" ".join(OFFER))
    assert "bridge_agreed" not in c.state.case.facts
    assert c.rule == "case.bridge_consent"
    assert c.replies[-1].endswith("Ar norite?")
    assert c.state.dialog.asked.unheard is None
    c.say("Taip")
    assert c.state.case.facts["bridge_agreed"] == "yes"


def test_a_question_added_to_a_long_reply_was_heard(at_cable):
    """The reply ended at its length before the question and the engine added it: „Taip" to it
    is an answer, not one more round of the same question."""
    c = at_cable
    c.say("Maitinimo laidas įkištas tvirtai.")
    c.say("Turiu kompiuterį.")
    long = (
        "Supratau, kitoje rozetėje taip pat nešviečia, taigi viską patikrinome iki galo. "
        "Panašu, kad routeris sugedo ir jį reikės pakeisti, todėl gedimą perduosime meistrui. "
        "Kol jis atvyks, galiu laikinai paleisti internetą į jūsų kompiuterį. Ar norite?"
    )
    c.say("Ne, ir kitoje rozetėje nedega.", llm=long)
    assert any(e.get("reason") == "question_left_out" for e in c.of("reply_guard"))
    assert c.replies[-1].count("Ar norite?") == 1
    assert c.state.dialog.asked.unheard is None
    c.say("Taip")
    assert c.state.case.facts["bridge_agreed"] == "yes"


def test_consent_needs_the_offer_to_be_heard(offer_cut):
    """„Sutinku, junkim" over an offer nobody heard: it is asked once more, then counts."""
    c = offer_cut
    c.say("Gerai, sutinku, junkim", llm=" ".join(OFFER))
    assert c.rule == "case.bridge_consent" and "bridge_agreed" not in c.state.case.facts
    c.say("Gerai, sutinku, junkim")
    assert c.state.case.facts["bridge_agreed"] == "yes"


def test_a_question_before_the_unheard_one_is_answered(offer_cut):
    c = offer_cut
    c.say("O kiek tai kainuos?", llm="Tai nieko nekainuos.")
    assert "bridge_agreed" not in c.state.case.facts
    c.say("Gerai", llm=" ".join(OFFER))
    assert c.rule == "case.bridge_consent" and "bridge_agreed" not in c.state.case.facts
    c.say("Taip")
    assert c.state.case.facts["bridge_agreed"] == "yes"


def test_a_goodbye_over_the_unheard_question(offer_cut):
    c = offer_cut
    c.say("Viso gero")
    assert c.rule == "dialog.confirm_end"
    c.say("Ne")
    assert "bridge_agreed" not in c.state.case.facts


# --- a reply cut before its question, another phase's question --------------------------------


def _cut_before_the_question(c):
    c.session.apply_delivery(["Pirmas sakinys.", "Antras sakinys.", "Ar taip?"], 0)


def test_a_cut_ticket_question_is_asked_again(diagnosing):
    from tests.ticket.conftest import TO_CONTACTS

    c = diagnosing("no_mac_observed")
    for text in TO_CONTACTS:
        c.say(text)
    assert c.rule == "ticket.phone_intro"
    _cut_before_the_question(c)
    c.say("Taip")
    assert c.state.dialog.asked.owner == "ticket"
    assert c.rule != "ticket.hours"
    c.say("Taip")
    assert c.rule == "ticket.hours"


def test_an_answer_over_the_last_word_of_the_question_counts(diagnosing):
    from tests.ticket.conftest import TO_CONTACTS

    c = diagnosing("no_mac_observed")
    for text in TO_CONTACTS:
        c.say(text)
    c.session.apply_delivery(["Registruoju meistrą.", "Ar tiks šis numeris?"], 1)
    c.say("Taip")
    assert c.rule == "ticket.hours"


OTHER = "Ne, skambinu dėl Dainų gatvės 9"


def test_an_address_change_leaves_no_unheard_question(offer_cut):
    c = reopened_at(offer_cut, OTHER)
    assert "bridge_agreed" not in c.state.case.facts
    assert c.state.dialog.asked is None or c.state.dialog.asked.unheard is None


def test_an_address_change_after_an_objection(objected):
    c = reopened_at(objected, OTHER)
    assert "power_cable" not in c.state.case.facts
