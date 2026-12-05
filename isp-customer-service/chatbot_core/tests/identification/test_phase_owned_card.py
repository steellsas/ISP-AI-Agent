"""Adreso kortelė ir kitas žingsnis (D-23) — one step for every `resolution` status.

`card.next_step` reads the registry's per-part answer (`resolve_address` resolution), never its
`hint` text. Each row: the slots heard and the registry's answer → the step the engine asks.
"""

import pytest
from agent.graph_v2.state import GraphState
from agent.identify import card
from agent.slots import SlotStatus

FUNCTION = "Adreso kortelė"


def _state(slots: dict, resolution: dict, found: str | None = None) -> GraphState:
    s = GraphState()
    for part, value in slots.items():
        getattr(s.identity.profile, part).propose(value, 0.9, SlotStatus.HEARD)
    s.identify.resolution = resolution
    s.identify.found_customer = found
    return s


def _r(**parts):
    """A resolution with the given per-part statuses (the rest skipped)."""
    out = {p: {"status": "skipped"} for p in card.PARTS}
    for part, info in parts.items():
        out[part] = info if isinstance(info, dict) else {"status": info}
    return out


STEPS = [
    pytest.param({}, _r(), "ask_address", id="nieko negirdėta"),
    pytest.param(
        {"street": "Dainų g."},
        _r(
            city={"status": "derived", "matched": "Šiauliai"},
            street={"status": "ok", "matched": "Dainų g."},
            house="not_given",
        ),
        "ask_house",
        id="city derived → namas",
    ),
    pytest.param(
        {"city": "Šiaulių r."},
        _r(city={"status": "ambiguous", "candidates": [{"city": "Bubiai"}, {"city": "Ginkūnai"}]}),
        "ask_village",
        id="city ambiguous (rajonas) → kaimas",
    ),
    pytest.param(
        {"street": "Sodo g."},
        _r(
            city={
                "status": "ambiguous",
                "candidates": [{"city": "Bubiai"}, {"city": "Vinkšnėnai"}],
            },
            street={"status": "skipped", "given": "Sodo g."},
        ),
        "choose_locality",
        id="city ambiguous (gatvė keliose) → kuri vietovė",
    ),
    pytest.param(
        {"city": "Šiaulei"},
        _r(city={"status": "not_found", "candidates": [{"city": "Šiauliai"}]}),
        "locality_unclear",
        id="city not_found su kandidatais",
    ),
    pytest.param(
        {"city": "Vilnius"},
        _r(city={"status": "not_found", "candidates": []}),
        "locality_unserved",
        id="city not_found be kandidatų",
    ),
    pytest.param(
        {"city": "Šiauliai", "street": "Kalnų"},
        _r(city={"status": "recovered", "matched": "Šiauliai"}, street={"status": "not_found"}),
        "ask_locality",
        id="street not_found → vietovė",
    ),
    pytest.param(
        {"city": "Šiauliai", "street": "Žeimių"},
        _r(
            city={"status": "ok", "matched": "Šiauliai"},
            street={
                "status": "not_in_city",
                "found_elsewhere": [{"city": "Ginkūnai", "street": "Žeimių g."}],
            },
        ),
        "locality_elsewhere",
        id="street not_in_city, yra kitur",
    ),
    pytest.param(
        {"city": "Ginkūnai", "street": "Kalnų"},
        _r(
            city={"status": "ok", "matched": "Ginkūnai"},
            street={"status": "not_in_city", "found_elsewhere": []},
        ),
        "ask_street",
        id="street not_in_city, niekur",
    ),
    pytest.param(
        {"city": "Ginkūnai", "street": "Žėmo"},
        _r(
            city={"status": "ok", "matched": "Ginkūnai"},
            street={"status": "unclear", "fuzzy_candidates": ["Žeimių g."]},
        ),
        "choose_street_one",
        id="street unclear, vienas variantas",
    ),
    pytest.param(
        {"city": "Šiauliai", "street": "Dai"},
        _r(
            city={"status": "ok", "matched": "Šiauliai"},
            street={"status": "unclear", "fuzzy_candidates": ["Dainų g.", "Dailės g."]},
        ),
        "choose_street",
        id="street unclear, keli variantai",
    ),
    pytest.param(
        {"city": "Ginkūnai"},
        _r(city={"status": "ok", "matched": "Ginkūnai"}, street="not_given"),
        "ask_street",
        id="street not_given",
    ),
    pytest.param(
        {"street": "Dainų g.", "house": "99"},
        _r(
            city={"status": "derived", "matched": "Šiauliai"},
            street={"status": "ok", "matched": "Dainų g."},
            house={"status": "not_found", "given": "99", "found_elsewhere": []},
        ),
        "house_again",
        id="house not_found",
    ),
    pytest.param(
        {"street": "Aušros g.", "house": "8"},
        _r(
            city={"status": "ok", "matched": "Šiauliai"},
            street={"status": "ok", "matched": "Aušros g."},
            house={
                "status": "not_found",
                "given": "8",
                "found_elsewhere": [{"city": "Bubiai", "street": "Aušros g."}],
            },
        ),
        "house_elsewhere",
        id="house not_found, yra kitur",
    ),
    pytest.param(
        {"street": "Žeimių g.", "house": "12"},
        _r(
            city={"status": "derived", "matched": "Ginkūnai"},
            street={"status": "ok", "matched": "Žeimių g."},
            house={"status": "ok", "matched": "12"},
            apartment={"status": "required", "contracts_count": 1},
        ),
        "ask_apartment",
        id="apartment required",
    ),
    pytest.param(
        {"street": "Žeimių g.", "house": "12", "apartment": "9"},
        _r(
            city={"status": "derived", "matched": "Ginkūnai"},
            street={"status": "ok", "matched": "Žeimių g."},
            house={"status": "ok", "matched": "12"},
            apartment={"status": "not_found", "given": "9"},
        ),
        "apartment_again",
        id="apartment not_found",
    ),
    pytest.param(
        {"street": "Vilniaus g.", "house": "1"},
        _r(
            city={"status": "derived", "matched": "Šiauliai"},
            street={"status": "ok", "matched": "Vilniaus g."},
            house={"status": "ok", "matched": "1"},
            apartment="no_contracts",
        ),
        "no_contract",
        id="apartment no_contracts",
    ),
]


@pytest.mark.parametrize("slots,resolution,step", STEPS)
def test_next_step_for_each_status(slots, resolution, step):
    assert card.next_step(_state(slots, resolution)).kind == step


def test_found_customer_is_read_back_for_confirmation():
    s = _state(
        {"street": "Dainų g.", "house": "5", "apartment": "5"},
        _r(
            city={"status": "derived", "matched": "Šiauliai"},
            street="ok",
            house="ok",
            apartment="ok",
        ),
        found="CUST102",
    )
    step = card.next_step(s)
    assert step.kind == "address_confirm"
    assert step.vars["address"] == "Šiauliai, Dainų g. 5, butas 5"


def test_street_not_found_narrows_the_next_search():
    s = _state({"street": "Kalnų"}, _r(street={"status": "not_found"}))
    card.next_step(s)
    assert s.identify.narrow_street


def test_card_lines_say_what_is_held():
    s = _state(
        {"city": "Ginkūnai", "street": "Žeimių g.", "house": "12"},
        _r(
            city={"status": "ok", "matched": "Ginkūnai"},
            street={"status": "ok", "matched": "Žeimių g."},
            house="ok",
            apartment="required",
        ),
    )
    s.identity.profile.city.propose("Ginkūnai", 1.0, SlotStatus.CONFIRMED)
    lines = card.render(s, card.next_step(s))
    assert "  city: Ginkūnai — confirmed" in lines
    assert "  street: Žeimių g. — found in the registry, said back" in lines
    assert "  apartment: — — needed (the contract here is in a flat)" in lines
    assert lines[-1].startswith("GOAL: The contract here is in a flat")


def test_street_narrowed_in_its_locality(resolver):
    # „Žėmo" is no street anywhere; in Ginkūnai the closest one is offered.
    assert (
        resolver(city="Ginkūnai", street="Žėmo")["resolution"]["street"]["status"] == "not_in_city"
    )
    narrowed = resolver(city="Ginkūnai", street="Žėmo", loose_street=True)["resolution"]["street"]
    assert narrowed["status"] == "unclear"
    assert narrowed["fuzzy_candidates"] == ["Žeimių g."]
    assert narrowed["loose"] is True


def test_street_not_found_is_named_in_the_locality_question():
    from agent.contract.locale import phrase

    s = _state(
        {"city": "Šiauliai", "street": "Tomo g."},
        _r(city={"status": "ok", "matched": "Šiauliai"}, street={"status": "not_found"}),
    )
    step = card.next_step(s)
    assert step.vars["street"] == "Tomo gatvės"
    assert phrase("identification.phase.ask_locality", **step.vars).startswith(
        "Tomo gatvės neradau."
    )


@pytest.mark.parametrize(
    ("street", "said"),
    [("Tomo g.", "Tomo gatvės"), ("Gedimino pr.", "Gedimino prospekto"), ("Tomo", "Tomo gatvės")],
)
def test_street_genitive(street, said):
    from agent.contract.locale import lang

    assert lang().street_genitive(street) == said
