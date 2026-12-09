"""Neaiški gatvė — a street the registry does not recognise.

The spelling readers (decide/rules/identification.py) and the identify phase reading the
caller's spelling („V kaip Vilnius").
"""

import os

import pytest
from agent.understanding import layer_on

from .helpers import _agent

FUNCTION = "Neaiški gatvė"


# --- from test_nlu_wave.py ---


class TestSpellingRung:
    """Blokas 4 (Andriaus idėja): paraidžiui su inkaro žodžiais."""

    def test_spell_prefix_parsing(self):
        from agent.decide.rules.identification import _spell_prefix

        assert _spell_prefix("V kaip Vilnius, I kaip Ieva, L kaip Lina") == "vil"
        assert _spell_prefix("Kaunas Upė Kelias") == "kuk"  # be „kaip" — pirmos raidės
        assert _spell_prefix("") == ""

    def test_spell_prefix_client_form(self):
        """Kliento spontaniška forma: inkaras PO „kaip" (gyva: „Taip kaip
        tėtis ir kaip Ignas" = T, I)."""
        from agent.decide.rules.identification import _spell_prefix

        assert _spell_prefix("Taip kaip tėtis ir kaip Ignas") == "ti"
        assert _spell_prefix("K kaip Kaunas, U kaip upė") == "ku"

    def test_letters_filter_garble_in_subset(self, db_connection):
        """Raidė + darkinys kartu: prefiksas „t" + girdėtas „Tilžiuko" →
        Tilžės g. (fuzzy pogrupyje)."""
        from agent.decide.rules.identification import _street_by_prefix_and_garble

        agent = _agent()
        cand = _street_by_prefix_and_garble(agent.state, agent.runtime, "t", "tilziuko")
        assert cand and cand.lower().startswith("til")  # TIL pogrupis: Tilžės/Tilvyčio

    def test_spell_turn_prefill_silent(self, db_connection):
        """„K kaip Kaunas" spell turn'e NEtampa miestu Kaunu."""
        from agent.perceive.slots import prefill_slots_from_text

        agent = _agent()
        agent.state.intake.problem_type = "internet_down"
        agent.state.identity.spell_mode = True
        prefill_slots_from_text(agent.state, agent.runtime, "K kaip Kaunas, U kaip upė")
        assert agent.state.identity.profile.city.value is None


# --- the identify phase reads spelling (T19: phase gaps, ROADMAP E5a) ---------------------

_SPELL_GAP = "T19 phase gap: spelled letters are read as a city, not as the street (ROADMAP E5a)"
_CLIENT_SPELL_GAP = "legacy: letters the caller spells unasked are not read (layer reads them, T24)"


@pytest.mark.xfail(not layer_on(), strict=True, reason=_SPELL_GAP)
def test_the_phase_reads_the_asked_spelling_as_the_street(call):
    c = call("unknown")
    for text in ("Neveikia internetas", "Šiauliai, Kosmonautų alėja 7", "Kosmonautų alėja"):
        c.say(text)
    c.say("Kosmonautų")
    assert c.rule == "identify.ask_street" and c.state.identify.asked["spell"]
    c.say("V kaip Vilnius, I kaip Ieva, L kaip Lina")
    assert c.rule != "identify.city_not_served"
    assert (c.identity.profile.street.value or "").lower().startswith("vil")


@pytest.mark.xfail(not layer_on(), strict=True, reason=_CLIENT_SPELL_GAP)
def test_the_phase_reads_spelling_the_caller_starts(call):
    c = call("unknown")
    c.say("Neveikia internetas")
    c.say("Šiauliai, Tilžiuko gatvė")
    c.say("Taip kaip Tomas ir kaip Ieva, taip kaip Lina")
    assert (c.identity.profile.street.value or "").lower().startswith("til")
