"""LangSmith stays off: langgraph brings it in, and it would send the caller's words to the cloud."""

import os

import pytest
from utils.config import TRACING_VARS, load_env

FUNCTION = "Asmens duomenys"


def _all_off() -> bool:
    return all(os.environ[var] == "false" for var in TRACING_VARS)


@pytest.mark.parametrize("name", TRACING_VARS)
def test_an_env_file_cannot_turn_tracing_on(tmp_path, monkeypatch, name):
    for var in TRACING_VARS:
        monkeypatch.delenv(var, raising=False)
    env_file = tmp_path / "settings.env"
    env_file.write_text(f"{name}=true\n", encoding="utf-8")

    assert load_env(env_file)
    assert _all_off()


def test_the_shell_cannot_turn_tracing_on_either(tmp_path, monkeypatch):
    for var in TRACING_VARS:
        monkeypatch.setenv(var, "true")

    load_env(tmp_path / "missing.env")
    assert _all_off()
