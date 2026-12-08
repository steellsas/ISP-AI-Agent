"""Identifikacija — Identifikacijos pokalbis."""

from agent.call_record.finalizer import build_call_summary, finalize
from agent.graph_v2.state import (
    ClosingState,
    DiagnosisState,
    DialogState,
    GraphState,
    IdentityState,
    IntakeState,
    ResolutionState,
    TicketContext,
    TicketState,
    TurnScratch,
)

from tests.engine_fakes import as_call

FUNCTION = "Identifikacijos pokalbis"

# --- from test_fault_packs.py ---


class TestIdentificationF:
    """F (2026-08-20): identifikacija kaip pokalbis — pasakyk, ką radai ir ko
    ne; paragink su KODĖL; nesėkmę užfiksuok įraše."""

    def test_diag_street_found_house_not(self):
        from agent.execute.identification import address_diag_note

        note = address_diag_note(
            {
                "success": False,
                "resolution": {
                    "city": {"status": "ok", "matched": "Šiauliai"},
                    "street": {"status": "ok", "matched": "Vilniaus g."},
                    "house": {"status": "not_found", "given": "39", "known_houses": [29, 31]},
                    "apartment": {"status": "skipped"},
                },
            }
        )
        assert note and "RANDU" in note and "39" in note and "29" in note

    def test_diag_street_elsewhere_and_fuzzy(self):
        from agent.execute.identification import address_diag_note

        note = address_diag_note(
            {
                "success": False,
                "resolution": {
                    "city": {"status": "ok", "matched": "Šiauliai"},
                    "street": {
                        "status": "not_in_city",
                        "given": "Vilniaus g.",
                        "found_elsewhere": [{"city": "Kuršėnai"}],
                    },
                    "house": {"status": "skipped"},
                },
            }
        )
        assert note and "NERANDU" in note and "Kuršėnai" in note
        fuzzy = address_diag_note(
            {
                "success": False,
                "resolution": {
                    "city": {"status": "ok", "matched": "Šiauliai"},
                    "street": {"status": "unclear", "fuzzy_candidates": ["Vytauto", "Vilniaus"]},
                    "house": {"status": "skipped"},
                },
            }
        )
        assert fuzzy and "Vytauto" in fuzzy
        assert address_diag_note({"success": False, "resolution": {}}) is None

    def test_diag_note_lands_in_facts_block(self, db_connection):
        from agent.speak.context_card import context_card

        from tests.calls import make_agent

        agent = make_agent("unknown")
        agent.state.turn.address_lookup_note = "- ADRESO PAIEŠKOS DIAGNOZĖ: gatvę RANDU, namo NĖRA."
        block = context_card(agent.state, agent.runtime)
        assert block and "ADRESO PAIEŠKOS DIAGNOZĖ" in block

    def test_encouragement_appears_once(self, db_connection):
        from agent.speak.context_card import context_card

        from tests.calls import make_agent

        agent = make_agent("unknown")
        agent.state.intake.problem_type = "internet_down"
        agent.state.dialog.turn_count = 5
        first = context_card(agent.state, agent.runtime) or ""
        second = context_card(agent.state, agent.runtime) or ""
        assert "ADDRESS ENCOURAGEMENT" in first
        assert "ADDRESS ENCOURAGEMENT" not in second

    def test_failed_identification_lands_on_the_record(self, db_connection):
        from tests.calls import make_agent

        agent = make_agent("unknown")
        agent.state.intake.problem_type = "internet_down"
        agent.state.intake.heard_utterances.extend(["neveikia internetas", "Vilnaus gatve kazkur"])
        summary = build_call_summary(agent.state, agent.runtime)
        fail = summary["identifikacija_nepavyko"]
        assert fail and "Vilnaus gatve kazkur" in fail["girdeta"]
