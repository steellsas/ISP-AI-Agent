"""Ėjimo perdarymas telefono linijoje.

One answer said in two pieces is one turn, and the reply to its first piece is never heard:
- a „taip" / „ne" taken over the agent and the words after it are heard as one answer;
- while the joined piece is heard, the reply not yet begun waits, so a rewind repeats nothing
  the caller heard („Malonu, Tom—", then „Malonu, Tomai! …" in full);
- a reply whose turn has not begun is read together with the turn after it;
- words kept over the agent open the turn the caller has already begun.
And the latency causes that cost nothing to fix: the work between turns does not hold up the
next one, and a cut turn does not generate a reply nobody hears.
"""

from __future__ import annotations

import asyncio
import threading
import time

import pytest

pytest.importorskip("pipecat")

from pipecat.frames.frames import (  # noqa: E402
    TranscriptionFrame,
    TTSAudioRawFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection  # noqa: E402

from tests.voice.test_barge_in import FakeTracker  # noqa: E402
from tests.voice.test_held_words import Call, wav  # noqa: E402

FUNCTION = "Ėjimo perdarymas"

ASKED = "Išgirdau — Gnomos. Ar teisingai?"


def _answer_call(monkeypatch, *texts: str) -> Call:
    call = Call(monkeypatch, ASKED, *texts)
    call.stt._tracker = FakeTracker(ASKED, True)  # a yes/no question is being asked
    return call


async def _transcripts(call: Call, secs: float = 1.0) -> list[TranscriptionFrame]:
    return [f async for f in call.stt.run_stt(wav(secs))]


def _answers(call: Call) -> list[str]:
    from app.pipecat_call import HeldWordsFrame

    return [f.text for f in call.pushed if isinstance(f, HeldWordsFrame) and f.answers]


class TestTheRestOfAnAnswerTakenOverTheAgent:
    """„Ne, Tomas." is taken as the answer to „… Ar teisingai?"; the caller goes on 0.4 s
    later, while the agent still ends its phrase. Kept apart, „mano vardas." would wait over
    the reply and be read as the answer to a later question."""

    def test_the_words_after_it_are_heard_with_it(self, monkeypatch):
        call = _answer_call(monkeypatch, "Ne, Tomas.", "Ne, Tomas, mano vardas.")

        async def go():
            await call.say()  # over the question: taken as its answer
            # the agent is still ending its phrase as the caller goes on
            await call.frame(VADUserStartedSpeakingFrame())
            await call.frame(VADUserStoppedSpeakingFrame())
            return await _transcripts(call)

        frames = asyncio.run(go())
        assert _answers(call) == ["Ne, Tomas."]
        assert [(f.text, f.result["replaces"]) for f in frames] == [("Ne, Tomas, mano vardas.", 1)]
        assert call.verdicts() == ["taken"]  # the rest is not „over the agent", not held
        assert call.held() == [("Ne, Tomas.", True)]  # only the answer frame itself
        assert call.gate.holding  # the reply to „Ne, Tomas." waits for the whole answer

    def test_when_the_caller_went_on_before_the_answer_was_transcribed(self, monkeypatch):
        """„Teisingai." begins 0.3 s after „Taip." ends, before „Taip." is transcribed."""
        call = _answer_call(monkeypatch, "Taip.", "Taip. Teisingai.")

        async def go():
            await call.frame(VADUserStartedSpeakingFrame())
            await call.frame(VADUserStoppedSpeakingFrame())
            await call.frame(VADUserStartedSpeakingFrame())  # going on already
            first = await _transcripts(call)  # „Taip." is taken now
            await call.frame(VADUserStoppedSpeakingFrame())
            return first, await _transcripts(call)

        first, rest = asyncio.run(go())
        assert first == [] and _answers(call) == ["Taip."]
        assert [(f.text, f.result["replaces"]) for f in rest] == [("Taip. Teisingai.", 1)]
        assert call.gate.holding

    def test_words_long_after_it_are_a_turn_of_their_own(self, monkeypatch):
        call = _answer_call(monkeypatch, "Ne, Tomas.", "Aš sumokėjau.")
        call.stt.TURN_JOIN_SECS = -1.0  # past the join window

        async def go():
            await call.say()
            call.gate.busy = False
            await call.frame(VADUserStartedSpeakingFrame())
            await call.frame(VADUserStoppedSpeakingFrame())
            return await _transcripts(call)

        frames = asyncio.run(go())
        assert [(f.text, f.result["replaces"]) for f in frames] == [("Aš sumokėjau.", 0)]
        assert not call.gate.holding

    def test_noise_after_it_lets_the_reply_play(self, monkeypatch):
        call = _answer_call(monkeypatch, "Ne, Tomas.", "")

        async def go():
            await call.say()
            await call.frame(VADUserStartedSpeakingFrame())
            await call.frame(VADUserStoppedSpeakingFrame())
            return await _transcripts(call)

        assert asyncio.run(go()) == []
        assert not call.gate.holding and call.gate.released == 1

    def test_the_aggregator_passes_on_only_the_new_words(self):
        from app.pipecat_call import HeldWordsFrame, WholeTurnUserAggregator
        from pipecat.processors.aggregators.llm_context import LLMContext
        from pipecat.processors.aggregators.llm_response_universal import (
            LLMContextAggregatorPair,
        )

        user, _ = LLMContextAggregatorPair(LLMContext())
        user.__class__ = WholeTurnUserAggregator
        user._sent = "Gnomos."  # the turn before

        async def go():
            async def plain(_self, _frame, _direction):
                return None

            from unittest.mock import patch

            with patch(
                "pipecat.processors.aggregators.llm_response_universal.LLMUserAggregator.process_frame",
                plain,
            ):
                answer = HeldWordsFrame(text="Ne, Tomas.", asked=True, answers=True)
                await user.process_frame(answer, FrameDirection.DOWNSTREAM)
            rest = TranscriptionFrame("Ne, Tomas, mano vardas.", "", "", result={"replaces": 1})
            await user._handle_transcription(rest)
            return user.aggregation_string()

        assert asyncio.run(go()) == "mano vardas."

    def test_a_piece_said_wholly_over_the_agent_is_not_its_rest(self, monkeypatch):
        """„Ne, Tomas." and then „mhm" over the question's tail, both before „Ne, Tomas." is
        transcribed: the „mhm" stays a piece over the agent."""
        call = _answer_call(monkeypatch, "Ne, Tomas.", "Mhm.")

        async def go():
            for _ in range(2):
                await call.frame(VADUserStartedSpeakingFrame())
                await call.frame(VADUserStoppedSpeakingFrame())
            first = await _transcripts(call)
            return first, await _transcripts(call)

        first, rest = asyncio.run(go())
        assert first == [] and _answers(call) == ["Ne, Tomas."]
        assert not call.gate.holding
        assert all(f.result["replaces"] == 0 for f in rest)
        assert not [k for k, _f in call.session.events if k == "turn_join"]

    def test_the_join_window_counts_from_the_end_of_its_voice(self, monkeypatch):
        call = _answer_call(monkeypatch, "Ne, Tomas.")

        async def go():
            await call.frame(VADUserStartedSpeakingFrame())
            await call.frame(VADUserStoppedSpeakingFrame())
            stopped = time.monotonic()
            await asyncio.sleep(0.05)  # the ASR takes its time
            await _transcripts(call)
            return stopped

        stopped = asyncio.run(go())
        assert _answers(call) == ["Ne, Tomas."]
        assert call.stt._turn_end_at <= stopped


class TestTheReplyWaitsWhileTheAnswerGoesOn:
    """While a joined piece is heard, a reply that has not begun to play does not begin: it is
    most likely stale, and once heard it cannot be taken back."""

    def _gate(self):
        from app.pipecat_call import PacedHoldGate

        gate = PacedHoldGate()
        gate.out = []

        async def push(frame, *_a):
            gate.out.append(frame)

        gate.push_frame = push
        return gate

    @staticmethod
    def _audio(ctx: str) -> TTSAudioRawFrame:
        return TTSAudioRawFrame(b"\x10\x27" * 320, 8000, 1, context_id=ctx)

    async def _feed(self, gate, ctx: str) -> None:
        from unittest.mock import patch

        async def plain(_self, _frame, _direction):
            return None

        with patch("pipecat.processors.frame_processor.FrameProcessor.process_frame", plain):
            await gate.process_frame(self._audio(ctx), FrameDirection.DOWNSTREAM)

    def _run(self, gate, body):
        async def go():
            gate._pump = asyncio.get_running_loop().create_task(gate._run())
            try:
                return await body()
            finally:
                gate._pump.cancel()

        return asyncio.run(go())

    def test_a_new_reply_does_not_begin_while_held(self):
        gate = self._gate()

        async def body():
            gate.hold_new_reply(5.0)
            await self._feed(gate, "reply")
            await asyncio.sleep(0.15)
            return len(gate.out)

        assert self._run(gate, body) == 0
        # The agent is silent: what the caller says meanwhile is not said over it.
        assert not gate.busy

    def test_released_it_plays(self):
        gate = self._gate()

        async def body():
            gate.hold_new_reply(5.0)
            await self._feed(gate, "reply")
            await asyncio.sleep(0.05)
            gate.release_hold()
            await asyncio.sleep(0.1)
            return len(gate.out)

        assert self._run(gate, body) == 1

    def test_dropped_as_stale_it_is_never_heard(self):
        gate = self._gate()

        async def body():
            gate.hold_new_reply(5.0)
            await self._feed(gate, "stale")
            gate.drop_reply()
            gate.release_hold()
            await self._feed(gate, "stale")  # the TTS still hands over the rest of it
            await self._feed(gate, "whole")  # the reply to the whole turn
            await asyncio.sleep(0.1)
            return [f.context_id for f in gate.out]

        assert self._run(gate, body) == ["whole"]

    def test_the_hold_runs_out(self):
        gate = self._gate()

        async def body():
            gate.hold_new_reply(0.1)
            await self._feed(gate, "reply")
            await asyncio.sleep(0.3)
            return len(gate.out)

        assert self._run(gate, body) == 1

    def test_audio_already_playing_goes_on(self):
        gate = self._gate()

        async def body():
            await self._feed(gate, "question")
            await asyncio.sleep(0.05)
            gate.hold_new_reply(5.0)
            await self._feed(gate, "question")
            await asyncio.sleep(0.1)
            return [f.context_id for f in gate.out]

        assert self._run(gate, body) == ["question", "question"]

    def test_a_joined_piece_holds_the_reply(self, monkeypatch):
        from tests.voice.test_whole_turn import Call as WholeCall

        call = WholeCall(monkeypatch, "A. Aš mokėjau.", "A. Aš mokėjau, liepos mėnesį.")
        from pipecat.frames.frames import UserStoppedSpeakingFrame

        call.piece(1.0)
        call.frame(UserStoppedSpeakingFrame())
        assert not call.gate.holding
        call.say(0.5)  # the caller goes on before the reply plays
        assert call.gate.holding
        holds = call.gate.holds
        call.say(0.5)  # and on: the hold lasts
        assert call.gate.holds > holds

    def test_a_joined_piece_that_is_noise_lets_the_reply_play(self, monkeypatch):
        """The same words heard again are judged by the aggregator (`test_reply_waits_t53`)."""
        from pipecat.frames.frames import UserStoppedSpeakingFrame

        from tests.voice.test_whole_turn import Call as WholeCall

        call = WholeCall(monkeypatch, "A. Aš mokėjau.", "")
        call.piece(1.0)
        call.frame(UserStoppedSpeakingFrame())
        call.say(0.5)
        assert call.gate.holding
        call.hear(0.5)
        assert not call.gate.holding and call.gate.released == 1


class TestAReplyNotYetBegunIsReadWithTheNextTurn:
    """A turn that comes while the reply to the one before still waits for its turn to begin:
    both are read as one turn, and only one reply is made."""

    def _engine(self, block: threading.Event):
        from app.pipecat_call import EngineProcessor, SpokenTracker, StandaloneTurns

        class Session:
            is_complete = False

            def __init__(self) -> None:
                self.turns: list[str] = []
                self.events: list[str] = []
                outer = self

                class Tracer:
                    def emit(_self, kind, **_fields):
                        outer.events.append(kind)

                self.tracer = Tracer()

            def handle_turn_stream(self, text):
                self.turns.append(text)
                block.wait(5)  # the turn before is still being answered
                yield "Gerai."

            def refresh_telemetry_next(self) -> None:
                return None

            def analyst_next(self) -> None:
                return None

            def rewind_cut_turn(self) -> str:
                return "Gnomos."

        session = Session()
        engine = EngineProcessor(session, StandaloneTurns(), SpokenTracker())

        async def push(*_a, **_k):
            return None

        engine.push_frame = push
        engine.start_ttfb_metrics = push
        engine.stop_ttfb_metrics = push
        engine.create_task = lambda coro: asyncio.get_running_loop().create_task(coro)
        return engine, session

    def test_the_two_are_one_turn(self):
        block = threading.Event()
        engine, session = self._engine(block)

        async def go():
            engine._start_reply("Labas.")
            await asyncio.sleep(0.05)  # its turn runs
            engine._start_reply("Ne, Tomas.")  # waits for it
            engine._start_reply("mano vardas.")
            block.set()
            await engine._task
            await engine._between_task

        asyncio.run(go())
        assert session.turns == ["Labas.", "Ne, Tomas. mano vardas."]
        assert "reply_merged" in session.events

    def test_what_it_rewound_goes_with_them(self):
        block = threading.Event()
        engine, session = self._engine(block)

        async def go():
            engine._start_reply("Labas.")
            await asyncio.sleep(0.05)
            engine._cut_unheard = True  # the reply it waits for is cut unheard
            engine._start_reply("Ne, Tomas.")
            engine._start_reply("mano vardas.")
            block.set()
            await engine._task
            await engine._between_task

        asyncio.run(go())
        assert session.turns == ["Labas.", "Gnomos. Ne, Tomas. mano vardas."]

    def test_a_turn_after_the_reply_began_is_its_own(self):
        block = threading.Event()
        engine, session = self._engine(block)
        block.set()

        async def go():
            engine._start_reply("Labas.")
            await engine._task
            engine._start_reply("Ne.")
            await engine._task
            await engine._between_task

        asyncio.run(go())
        assert session.turns == ["Labas.", "Ne."]


class TestKeptWordsOpenTheTurnAlreadyBegun:
    """Words kept over the agent („Ne, Tomas.") and the caller beginning „Aš sumokiau…" just
    before the agent stops: one turn, not the kept words alone while the caller speaks."""

    def test_they_open_it(self, monkeypatch):
        call = Call(
            monkeypatch, "Skola 49 eurai. Ar dar kuo galiu padėti?", "Ne, Tomas.", "Aš sumokiau."
        )
        call.stt._tracker = FakeTracker("Skola 49 eurai.", False)

        async def go():
            await call.say()  # kept over the news
            await call.frame(VADUserStartedSpeakingFrame())  # the caller begins …
            await call.agent_stops()  # … as the agent ends
            await asyncio.sleep(0.05)
            await call.frame(VADUserStoppedSpeakingFrame())
            return await _transcripts(call)

        frames = asyncio.run(go())
        assert [f.text for f in frames] == ["Ne, Tomas. Aš sumokiau."]
        assert [t for t, _ in call.held()] == []

    def test_with_the_caller_silent_they_go_alone(self, monkeypatch):
        call = Call(monkeypatch, "Skola 49 eurai.", "Ne, Tomas.")
        call.stt._tracker = FakeTracker("Skola 49 eurai.", False)

        async def go():
            await call.say()
            await call.agent_stops()
            await asyncio.sleep(0.05)

        asyncio.run(go())
        assert [t for t, _ in call.held()] == ["Ne, Tomas."]


class TestTheWorkBetweenTurnsWaitsForNoTurn:
    """An analyst read between turns can take seconds; the next turn does not wait for it."""

    def test_the_next_reply_begins_at_once(self):
        from app.pipecat_call import EngineProcessor, SpokenTracker, StandaloneTurns

        class Session:
            is_complete = False

            def __init__(self) -> None:
                self.turns: list[tuple[str, float]] = []

            def handle_turn_stream(self, text):
                self.turns.append((text, time.monotonic()))
                yield "Gerai."

            def refresh_telemetry_next(self) -> None:
                release.wait(5)  # a slow read, still going when the next turn comes

            def analyst_next(self) -> None:
                return None

        release = threading.Event()
        session = Session()
        engine = EngineProcessor(session, StandaloneTurns(), SpokenTracker())

        async def push(*_a, **_k):
            return None

        engine.push_frame = push
        engine.start_ttfb_metrics = push
        engine.stop_ttfb_metrics = push
        engine.create_task = lambda coro: asyncio.get_running_loop().create_task(coro)

        async def go():
            first = engine.create_task(engine._reply("Taip.", None))
            await first
            await engine._reply("Ne.", first)
            still_reading = not engine._between_task.done()
            release.set()
            await engine._between_task
            return still_reading

        assert asyncio.run(go())  # the second turn ran while the read was going on
        assert [t for t, _ in session.turns] == ["Taip.", "Ne."]

    def test_its_events_are_not_counted_in_the_turn(self):
        from app.sessions import build_turn_summary

        events = [
            {"type": "llm", "model": "m", "input_tokens": 900, "background": True},
            {"type": "tool_result", "name": "telemetry", "ok": True, "background": True},
            {"type": "llm", "model": "m", "input_tokens": 10, "output_tokens": 5},
        ]
        summary = build_turn_summary(events, wall_ms=100)
        assert summary["llm_calls"] == 1 and summary["input_tokens"] == 10
        assert summary["tools"] == []

    def test_the_telemetry_recheck_is_marked_and_leaves_the_call_state(self, diagnosing):
        c = diagnosing("no_mac_observed")
        before = c.session._state.model_dump()
        seen = len(c.tracer.events)
        c.session.refresh_telemetry_next()
        new = c.tracer.events[seen:]
        assert new and all(e.get("background") for e in new)
        assert c.session._state.model_dump() == before


class TestACutTurnSaysNothing:
    """A cut that comes while the turn is still read (perception) reaches the speaker: no reply
    is generated for nobody, and the joined turn does not wait for it."""

    def _at_the_lights(self, diagnosing):
        c = diagnosing("no_mac_observed")
        for text in ["Gerai", "Taip, galiu."]:
            c.say(text)
        return c

    def test_cut_while_read_no_reply_is_generated(self, diagnosing, monkeypatch):
        c = self._at_the_lights(diagnosing)
        session = c.session
        original = session._graph_input

        def cut_during_the_turn(text):
            update = original(text)
            session.request_cancel()  # the caller goes on while the turn is read
            return update

        monkeypatch.setattr(session, "_graph_input", cut_during_the_turn)
        before = len(c.of("llm_input"))
        reply = c.say("Ne, palaukit")
        assert reply == ""
        assert len(c.of("llm_input")) == before  # the speaker never asked the model
        assert c.of("turn_cancelled")

    def test_a_cut_between_turns_does_not_cancel_the_next(self, diagnosing):
        c = self._at_the_lights(diagnosing)
        c.session.request_cancel()  # a cut that came after the last turn ended
        assert c.say("Ne, palaukit") != ""
        assert not c.of("turn_cancelled")
