"""A broken `registracija.yaml` stops the service: every reason has its group and type, every
review reason its words for the caller and its question for the colleague."""

import copy

import pytest

FUNCTION = "Registracijos priežasčių patikra"


def _problems(change):
    from agent import ticket_types
    from agent.contract import locale, registration

    raw = copy.deepcopy(registration.reasons())
    change(raw)

    return registration.problems(raw, ticket_types._catalog(), {}, locale.current())


def test_the_shipped_reasons_are_complete():
    assert _problems(lambda raw: None) == []


@pytest.mark.parametrize(
    ("why", "field", "value", "said"),
    [
        ("nesusikalbame", "tipas", "nera_tokio", "not in ticket_types.yaml"),
        ("nesusikalbame", "tipas", "fault_technician", "grupe 'perziura'"),
        ("nesusikalbame", "tipas", "pagal_gedima", "technician's"),
        ("nesusikalbame", "klientui", "identification.nera", "is missing"),
        ("nesusikalbame", "paklausti", None, "needs `paklausti`"),
        ("sprendimas_baigtas", "grupe", "perziura", "technician's"),
    ],
)
def test_a_gap_is_named(why, field, value, said):
    errors = _problems(lambda raw: raw[why].__setitem__(field, value))
    assert any(why in e and said in e for e in errors), errors


def test_a_gap_stops_the_start(monkeypatch):
    from agent.contract import loader, registration
    from agent.contract.schema import KnowledgeError

    monkeypatch.setattr(registration, "problems", lambda *a, **k: ["registracija.yaml: x"])
    with pytest.raises(KnowledgeError, match="registracija.yaml: x"):
        loader.validate()
