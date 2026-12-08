"""UNDERSTANDING=layer|legacy, normalized; anything but legacy is layer (the default)."""

import pytest
from agent.understanding import layer_on, mode

FUNCTION = "Vėliava"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, "layer"),
        ("", "layer"),
        ("layer", "layer"),
        (" LAYER ", "layer"),
        ("legacy", "legacy"),
        ("on", "layer"),
        (" Legacy ", "legacy"),
    ],
)
def test_the_flag_is_normalized(monkeypatch, raw, expected):
    if raw is None:
        monkeypatch.delenv("UNDERSTANDING", raising=False)
    else:
        monkeypatch.setenv("UNDERSTANDING", raw)
    assert mode() == expected
    assert layer_on() == (expected == "layer")
