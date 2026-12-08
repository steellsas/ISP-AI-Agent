"""UNDERSTANDING=legacy|layer, normalized; anything else is legacy."""

import pytest
from agent.understanding import layer_on, mode

FUNCTION = "Vėliava"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, "legacy"),
        ("", "legacy"),
        ("layer", "layer"),
        (" LAYER ", "layer"),
        ("legacy", "legacy"),
        ("on", "legacy"),
    ],
)
def test_the_flag_is_normalized(monkeypatch, raw, expected):
    if raw is None:
        monkeypatch.delenv("UNDERSTANDING", raising=False)
    else:
        monkeypatch.setenv("UNDERSTANDING", raw)
    assert mode() == expected
    assert layer_on() == (expected == "layer")
