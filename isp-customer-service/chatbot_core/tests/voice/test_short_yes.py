"""A short „taip“ / „ne“ said as the agent ends its question is heard the first time (T06).

`fixtures/short_yes.wav` is 1.2 s of the caller track of the live call 2026-11-27 15:43
(43.4–44.6 s): the agent's „Ar teisingai?“ ends, the caller says „taip“ (~0.2 s)."""

from __future__ import annotations

import wave
from pathlib import Path

import pytest

FUNCTION = "Pertraukimai"

pytest.importorskip("pipecat")

from tests.voice.test_barge_in import FakeGate, FakeTracker, run_strategy  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "short_yes.wav"
ASKED = "Išgirdau — Tomas. Ar teisingai?"


def _starts_a_segment(params) -> bool:
    from pipecat.audio.vad.silero import SileroVADAnalyzer
    from pipecat.audio.vad.vad_analyzer import VADState

    with wave.open(str(FIXTURE)) as w:
        rate = w.getframerate()
        pcm = w.readframes(w.getnframes())
    vad = SileroVADAnalyzer(params=params)
    vad.set_sample_rate(rate)
    step = vad.num_frames_required() * 2
    return any(
        vad._run_analyzer(pcm[i : i + step]) == VADState.SPEAKING
        for i in range(0, len(pcm) - step, step)
    )


def test_the_short_yes_starts_a_segment(monkeypatch):
    from app.pipecat_call import vad_params

    for key in ("VAD_START_SECS", "VAD_STOP_SECS", "VAD_MIN_VOLUME"):
        monkeypatch.delenv(key, raising=False)
    assert _starts_a_segment(vad_params())


def test_with_pipecat_defaults_the_short_yes_was_lost():
    """The live call: no `vad_start`, the caller had to say it again 5 s later."""
    from pipecat.audio.vad.vad_analyzer import VADParams

    assert not _starts_a_segment(VADParams(stop_secs=0.2))


def test_the_vad_thresholds_come_from_the_environment(monkeypatch):
    from app.pipecat_call import vad_params

    monkeypatch.setenv("VAD_START_SECS", "0.2")
    monkeypatch.setenv("VAD_MIN_VOLUME", "0.6")
    monkeypatch.setenv("VAD_STOP_SECS", "0.3")
    p = vad_params()
    assert (p.start_secs, p.min_volume, p.stop_secs, p.confidence) == (0.2, 0.6, 0.3, 0.7)


@pytest.mark.parametrize("said", ["Taip.", "Ne."])
def test_a_short_answer_as_the_agent_ends_is_the_turn(monkeypatch, said):
    """The demo mode: the voice begins over the agent's last syllable and goes on past it."""
    monkeypatch.setenv("BARGE_IN", "0")
    gate = FakeGate(busy=True)
    _, _, started, _ = run_strategy(gate, FakeTracker(ASKED, True), said, stop_busy=False)
    assert started == [True] and gate.calls == []


@pytest.mark.parametrize("said", ["Taip.", "Ne."])
def test_with_barge_in_a_short_answer_over_the_question_takes_the_turn(monkeypatch, said):
    monkeypatch.setenv("BARGE_IN", "1")
    gate = FakeGate(busy=True)
    _, _, started, events = run_strategy(gate, FakeTracker(ASKED, True), said)
    assert gate.calls == ["hold", "drop"] and started == [True]
    assert events == [("barge_in", "yield")]


@pytest.mark.parametrize("barge", ["0", "1"])
def test_the_turn_after_the_short_answer_starts_at_once(monkeypatch, barge):
    """The agent answered and stopped: the caller's next words start the turn from VAD."""
    from pipecat.turns.types import ProcessFrameResult

    monkeypatch.setenv("BARGE_IN", barge)
    gate = FakeGate(busy=False)
    first, _, started, _ = run_strategy(gate, FakeTracker(ASKED, False), "Mano vardas Tomas")
    assert first == ProcessFrameResult.STOP and started == [True] and gate.calls == []
