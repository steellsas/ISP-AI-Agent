"""The caller goes on after their turn ended, before the reply to it is heard.

The whole voice path without the network: the real STT step, Pipecat's turn controller, the
engine processor and the gate; the ASR, the engine, the TTS and the loudspeaker are fakes.

- a sound that adds no words (noise, the same words heard again) only holds the reply: it is
  said after it, not lost;
- new words replace it: one reply, to the whole turn;
- the agent does not begin before `voice_reply_floor_s` from the end of the caller's voice.
"""

from __future__ import annotations

import asyncio
import threading
import time

import pytest

pytest.importorskip("pipecat")

from pipecat.audio.turn.base_turn_analyzer import BaseTurnAnalyzer, EndOfTurnState  # noqa: E402
from pipecat.frames.frames import (  # noqa: E402
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    InputAudioRawFrame,
    LLMTextFrame,
    TTSAudioRawFrame,
    TTSTextFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.pipeline.pipeline import Pipeline  # noqa: E402
from pipecat.pipeline.worker import PipelineParams, PipelineWorker  # noqa: E402
from pipecat.processors.aggregators.llm_context import LLMContext  # noqa: E402
from pipecat.processors.aggregators.llm_response_universal import (  # noqa: E402
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor  # noqa: E402
from pipecat.turns.user_stop.turn_analyzer_user_turn_stop_strategy import (  # noqa: E402
    TurnAnalyzerUserTurnStopStrategy,
)
from pipecat.turns.user_turn_strategies import UserTurnStrategies  # noqa: E402

FUNCTION = "Ėjimo perdarymas"

RATE = 8000


class Complete(BaseTurnAnalyzer):
    """Smart Turn that takes every pause for the end of the turn."""

    @property
    def speech_triggered(self):
        return False

    @property
    def params(self):
        return None

    def append_audio(self, _buffer, _is_speech):
        return EndOfTurnState.INCOMPLETE

    async def analyze_end_of_turn(self):
        return EndOfTurnState.COMPLETE, None

    def clear(self):
        return None


class Tts(FrameProcessor):
    """Each reply is 0.2 s of sound in a TTS context of its own, its text behind it."""

    def __init__(self) -> None:
        super().__init__()
        self._n = 0

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if getattr(frame, "stale", False):
            return  # as `EnginePiperTTS` does
        if not isinstance(frame, LLMTextFrame):
            await self.push_frame(frame, direction)
            return
        self._n += 1
        ctx = f"r{self._n}"
        pcm = (1000).to_bytes(2, "little", signed=True) * int(RATE * 0.2)
        await self.push_frame(TTSAudioRawFrame(pcm, RATE, 1, context_id=ctx))
        await self.push_frame(TTSTextFrame(frame.text, aggregated_by="sentence", context_id=ctx))


class Speaker(FrameProcessor):
    """The loudspeaker: what the caller heard and when it began."""

    def __init__(self) -> None:
        super().__init__()
        self.heard: list[str] = []
        self.began: list[float] = []
        self._ctx = None

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSAudioRawFrame) and frame.context_id != self._ctx:
            self._ctx = frame.context_id
            self.began.append(time.monotonic())
            await self.push_frame(BotStartedSpeakingFrame(), FrameDirection.UPSTREAM)
        if isinstance(frame, TTSTextFrame):
            self.heard.append(frame.text)
            await self.push_frame(BotStoppedSpeakingFrame(), FrameDirection.UPSTREAM)
        await self.push_frame(frame, direction)


class Session:
    is_complete = False

    def __init__(self, think: float) -> None:
        self.think = think
        self.read: list[str] = []
        self.events: list[str] = []
        self._cancel = threading.Event()
        outer = self

        class Tracer:
            def emit(_self, kind, **_fields):
                outer.events.append(kind)

        self.tracer = Tracer()

    def asr_context(self) -> str:
        return ""

    def handle_turn_stream(self, text):
        self._cancel.clear()
        self.read.append(text)
        if not self._cancel.wait(self.think):
            yield f"Atsakymas: {text}"

    def request_cancel(self) -> None:
        self._cancel.set()

    def rewind_cut_turn(self):
        return self.read[-1] if self.read else None

    def awaiting_caller(self) -> bool:
        return True

    def awaiting_closing_answer(self) -> bool:
        return False

    def refresh_telemetry_next(self) -> None:
        return None

    def analyst_next(self) -> None:
        return None

    def apply_delivery(self, *_a) -> None:
        return None


class Asr:
    def __init__(self, texts) -> None:
        self.texts = list(texts)
        self.delay = 0.0

    def transcribe(self, *_a, **_k):
        time.sleep(self.delay)
        text = self.texts.pop(0)
        if isinstance(text, Exception):
            raise text
        return text


class Line:
    """One phone line: `say` a piece, `quiet` for a while."""

    def __init__(self, *texts, think: float = 0.1) -> None:
        from app.pipecat_call import (
            CallerClock,
            CallRecorder,
            EngineProcessor,
            EngineSTT,
            FinishThenDecideUserTurnStartStrategy,
            PacedHoldGate,
            SpokenTracker,
            StandaloneTurns,
            WholeTurnUserAggregator,
        )

        self.session = Session(think)
        self.tracker, self.gate, clock = SpokenTracker(), PacedHoldGate(), CallerClock()
        self.speaker = Speaker()
        self.voice_end = 0.0
        recorder = CallRecorder("", enabled=False)
        stt = self.stt = EngineSTT(
            self.session, Asr(texts), recorder, self.gate, self.tracker, clock, vad_start_secs=1.0
        )
        engine = EngineProcessor(
            self.session, StandaloneTurns(), self.tracker, recorder, self.gate, clock
        )
        user, assistant = LLMContextAggregatorPair(
            LLMContext(),
            user_params=LLMUserAggregatorParams(
                empty_user_turn=None,
                user_turn_strategies=UserTurnStrategies(
                    start=[
                        FinishThenDecideUserTurnStartStrategy(
                            self.gate, self.tracker, self.session, clock
                        )
                    ],
                    stop=[TurnAnalyzerUserTurnStopStrategy(turn_analyzer=Complete())],
                ),
            ),
        )
        user.__class__ = WholeTurnUserAggregator
        self.worker = PipelineWorker(
            Pipeline([stt, user, engine, Tts(), self.gate, self.speaker, self.tracker, assistant]),
            params=PipelineParams(audio_in_sample_rate=RATE),
            cancel_on_idle_timeout=False,
            enable_rtvi=False,
        )

    async def say(self, secs: float = 0.1) -> None:
        await self.worker.queue_frame(VADUserStartedSpeakingFrame())
        pcm = (1000).to_bytes(2, "little", signed=True) * int(RATE * secs)
        await self.worker.queue_frame(InputAudioRawFrame(pcm, RATE, 1))
        await asyncio.sleep(secs)
        self.voice_end = time.monotonic()
        await self.worker.queue_frame(VADUserStoppedSpeakingFrame(stop_secs=0.0))

    async def quiet(self, secs: float) -> None:
        await asyncio.sleep(secs)


def run(line_of, steps) -> Line:
    async def go():
        from pipecat.workers.runner import WorkerRunner

        line = line_of()
        ready = asyncio.Event()

        @line.worker.event_handler("on_pipeline_started")
        async def _started(*_a):
            ready.set()

        runner = WorkerRunner(handle_sigint=False)
        await runner.add_workers(line.worker)
        task = asyncio.create_task(runner.run())
        await asyncio.wait_for(ready.wait(), 5)
        try:
            await steps(line)
        finally:
            await line.worker.cancel()
            await asyncio.wait_for(task, 5)
        return line

    return asyncio.run(go())


@pytest.fixture(autouse=True)
def _voice(monkeypatch):
    monkeypatch.setenv("ASR_WHOLE_TURN", "on")
    monkeypatch.setenv("BARGE_IN", "0")
    monkeypatch.setenv("VOICE_CHECKIN", "off")
    monkeypatch.setenv("VOICE_REPLY_FLOOR_S", "0.3")


class TestASoundWithNoNewWords:
    @pytest.mark.parametrize("think", [0.05, 0.6])
    @pytest.mark.parametrize("piece", ["Jau įkištas.", ""])
    def test_the_reply_is_said_after_it(self, think, piece):
        """2026-12-30: „Jau į kompiuterį įkištas." heard twice; 13 s of silence."""

        async def steps(line):
            await line.say()
            await line.quiet(0.15)
            await line.say()
            await line.quiet(1.8)

        line = run(lambda: Line("Jau įkištas.", piece, think=think), steps)
        assert line.speaker.heard == ["Atsakymas: Jau įkištas."]
        assert line.session.read == ["Jau įkištas."]


class TestNewWordsReplaceTheReply:
    @pytest.mark.parametrize("think", [0.05, 0.6])
    @pytest.mark.parametrize("pause", [0.1, 0.2])
    def test_one_reply_to_the_whole_turn(self, think, pause):
        async def steps(line):
            await line.say()
            await line.quiet(pause)
            await line.say()
            await line.quiet(2.0)

        line = run(lambda: Line("Ne.", "Ne, mano vardas Jonas.", think=think), steps)
        assert line.speaker.heard == ["Atsakymas: Ne, mano vardas Jonas."]

    def test_new_words_then_a_noise_do_not_bring_the_old_reply_back(self):
        async def steps(line):
            await line.say()
            await line.quiet(0.1)
            await line.say()
            await line.quiet(0.05)
            await line.say()
            await line.quiet(2.0)

        line = run(lambda: Line("Ne.", "Ne, Jonas.", "Ne, Jonas.", think=0.3), steps)
        assert line.speaker.heard == ["Atsakymas: Ne, Jonas."]

    def test_a_word_after_a_hesitation_is_new(self):
        """2026-12-21: „Telefonas?" after „Hmm." was taken for „Hmm." heard again."""

        async def steps(line):
            await line.say()
            await line.quiet(0.1)
            await line.say()
            await line.quiet(2.0)

        line = run(lambda: Line("Hmm.", "Telefonas?", think=0.3), steps)
        assert line.speaker.heard == ["Atsakymas: Telefonas?"]


class TestTheCallerGoesOnForLong:
    """The reply waits for as long as the caller speaks or their words are being recognised."""

    @pytest.fixture(autouse=True)
    def _short_hold(self, monkeypatch):
        from app.pipecat_call import EngineSTT

        monkeypatch.setattr(EngineSTT, "JOIN_HOLD_SECS", 0.5)

    def test_a_long_sentence_is_not_spoken_over(self):
        async def steps(line):
            await line.say()
            await line.quiet(0.1)
            await line.say(1.5)
            assert line.speaker.heard == []
            await line.quiet(1.5)

        line = run(lambda: Line("Ne.", "Ne, mano vardas Jonas."), steps)
        assert line.speaker.heard == ["Atsakymas: Ne, mano vardas Jonas."]

    @pytest.mark.parametrize(
        "piece, heard", [("Ne, Jonas.", "Ne, Jonas."), ("", "Ne."), ("Ne.", "Ne.")]
    )
    def test_a_slow_recognition_is_waited_for(self, piece, heard):
        async def steps(line):
            await line.say()
            await line.quiet(0.1)
            line.stt._asr.delay = 1.5
            await line.say()
            await line.quiet(1.2)
            assert line.speaker.heard == []
            await line.quiet(2.0)

        line = run(lambda: Line("Ne.", piece), steps)
        assert line.speaker.heard == [f"Atsakymas: {heard}"]

    def test_a_noise_before_the_sentence_does_not_let_the_reply_play_over_it(self):
        async def steps(line):
            await line.say()
            await line.quiet(0.1)
            line.stt._asr.delay = 0.4
            await line.say()
            await line.quiet(0.1)
            await line.say(1.5)
            assert line.speaker.heard == []
            await line.quiet(2.0)

        line = run(lambda: Line("Ne.", "", "Ne, mano vardas Jonas."), steps)
        assert line.speaker.heard == ["Atsakymas: Ne, mano vardas Jonas."]

    def test_an_unfinished_phrase_is_waited_for_too(self):
        """„… kas tas routeris yra": its words come out only after `UNFINISHED_WAIT_SECS`."""

        async def steps(line):
            await line.say()
            await line.quiet(0.1)
            await line.say()
            await line.quiet(4.0)

        line = run(lambda: Line("Palaukite.", "Palaukite, kas tas routeris yra."), steps)
        assert line.speaker.heard == ["Atsakymas: Palaukite, kas tas routeris yra."]

    def test_a_voice_that_never_ends_does_not_hold_it_for_ever(self, monkeypatch):
        from app.pipecat_call import EngineSTT

        monkeypatch.setattr(EngineSTT, "MAX_TURN_SECS", 1.0)

        async def steps(line):
            await line.say()
            await line.quiet(0.1)
            await line.say(3.0)
            assert line.speaker.heard == ["Atsakymas: Ne."]

        run(lambda: Line("Ne.", ""), steps)


class TestNoiseAgainAndAgain:
    """Sounds with no new words, one after another, do not keep the agent silent."""

    @pytest.mark.parametrize("piece", ["", "Ne."])
    @pytest.mark.parametrize("delay", [0.0, 0.5])
    def test_the_reply_is_said_among_them(self, monkeypatch, piece, delay):
        monkeypatch.setenv("VOICE_REPLY_FLOOR_S", "1.0")

        async def steps(line):
            await line.say()
            await line.quiet(0.1)
            line.stt._asr.delay = delay
            for _ in range(6):
                await line.say()
                await line.quiet(0.4)
            assert line.speaker.heard[:1] == ["Atsakymas: Ne."]

        run(lambda: Line("Ne.", *[piece] * 6), steps)

    def test_words_after_the_noise_set_the_floor_anew(self, monkeypatch):
        monkeypatch.setenv("VOICE_REPLY_FLOOR_S", "0.8")

        async def steps(line):
            await line.say()
            await line.quiet(0.1)
            await line.say()
            await line.quiet(0.1)
            await line.say()
            await line.quiet(2.0)

        line = run(lambda: Line("Ne.", "", "Ne, Jonas.", think=0.02), steps)
        assert line.speaker.heard == ["Atsakymas: Ne, Jonas."]
        assert line.speaker.began[0] - line.voice_end >= 0.75


def test_a_number_first_heard_as_words_reaches_the_engine():
    async def steps(line):
        await line.say()
        await line.quiet(0.1)
        await line.say()
        await line.quiet(2.0)

    line = run(lambda: Line("Aš toniu, ta 0 šiandien.", "068321001", think=0.3), steps)
    assert line.speaker.heard == ["Atsakymas: 068321001"]


@pytest.mark.parametrize("cut", [True, False])
def test_the_tts_does_not_say_the_words_of_a_cut_reply(monkeypatch, cut):
    """An interruption overtakes text still queued before the TTS."""
    from app.pipecat_call import EnginePiperTTS, ReplyTextFrame

    passed = []

    async def base(_self, frame, _direction):
        passed.append(frame.text)

    monkeypatch.setattr("pipecat.services.tts_service.TTSService.process_frame", base)
    stop = threading.Event()
    if cut:
        stop.set()
    tts = EnginePiperTTS(Session(0), None, None)
    frame = ReplyTextFrame("Atsakymas.", cut=stop)
    asyncio.run(tts.process_frame(frame, FrameDirection.DOWNSTREAM))
    assert passed == ([] if cut else ["Atsakymas."])


class TestPastTheJoinWindow:
    """The engine takes long and the caller speaks again later than `TURN_JOIN_SECS`: a turn
    of its own, and still a reply nobody has heard."""

    def _line(self, *texts):
        line = Line(*texts, think=0.8)
        line.stt.TURN_JOIN_SECS = -1.0
        return line

    async def _steps(self, line):
        await line.say()
        await line.quiet(0.2)
        await line.say()
        await line.quiet(2.5)

    @pytest.mark.parametrize("piece", ["", RuntimeError("asr")])
    def test_a_noise_or_a_lost_piece_lets_the_reply_play(self, piece):
        line = run(lambda: self._line("Jau įkištas.", piece), self._steps)
        assert line.speaker.heard == ["Atsakymas: Jau įkištas."]

    def test_new_words_replace_it(self):
        line = run(lambda: self._line("Jau įkištas.", "Dega žaliai."), self._steps)
        assert line.speaker.heard == ["Atsakymas: Jau įkištas. Dega žaliai."]


class TestTheGoodbye:
    """The turn ended the call and its goodbye is on its way when the caller makes a sound."""

    def test_it_is_said(self):
        async def steps(line):
            line.session.handle_turn_stream = goodbye(line.session)
            await line.say()
            await line.quiet(0.1)
            await line.say()
            await line.quiet(1.5)

        def goodbye(session):
            def stream(text):
                session.is_complete = True
                yield "Viso gero!"

            return stream

        line = run(lambda: Line("Viso gero.", "Viso gero. Ačiū."), steps)
        assert line.speaker.heard == ["Viso gero!"]


class TestTheFloor:
    def _began(self, monkeypatch, floor, think=0.02):
        monkeypatch.setenv("VOICE_REPLY_FLOOR_S", floor)

        async def steps(line):
            await line.say()
            await line.quiet(1.5)

        line = run(lambda: Line("Taip.", think=think), steps)
        assert line.speaker.heard == ["Atsakymas: Taip."]
        return line.speaker.began[0] - line.voice_end

    def test_a_ready_reply_waits_for_it(self, monkeypatch):
        assert 0.75 <= self._began(monkeypatch, "0.8") < 1.1

    def test_a_slower_reply_is_not_made_slower(self, monkeypatch):
        assert self._began(monkeypatch, "0.5", think=0.6) < 0.8

    def test_zero_turns_it_off(self, monkeypatch):
        assert self._began(monkeypatch, "0") < 0.5

    def test_going_on_before_it_is_not_spoken_over(self, monkeypatch):
        """„Ne." … „Mano vardas yra Giedrius.": the ready reply had begun after 0.5 s."""
        monkeypatch.setenv("VOICE_REPLY_FLOOR_S", "0.8")

        async def steps(line):
            await line.say()
            await line.quiet(0.5)
            await line.say()
            await line.quiet(2.0)

        line = run(lambda: Line("Ne.", "Ne, mano vardas Giedrius.", think=0.02), steps)
        assert line.speaker.heard == ["Atsakymas: Ne, mano vardas Giedrius."]
        assert len(line.speaker.began) == 1

    def test_the_agent_already_speaking_goes_on(self, monkeypatch):
        """A sound over the agent sets no floor."""
        from app.pipecat_call import PacedHoldGate

        gate = PacedHoldGate()
        gate._out_context = "r1"
        gate.no_reply_before(time.monotonic() + 5)
        audio = TTSAudioRawFrame(b"\0\0", RATE, 1, context_id="r1")
        assert not gate._held_back(audio, time.monotonic())


@pytest.mark.parametrize(
    "sent, whole, tail",
    [
        ("Hmm.", "Telefonas?", "Telefonas?"),
        ("Mmm.", "Vakar.", "Vakar."),
        ("Eee, nu.", "Eee, nu, dega žaliai.", "dega žaliai."),
        ("Hmm.", "Hm.", ""),
        ("Hmm.", "Mmm, eee.", ""),
        # The same words heard another way are not more of them.
        ("Galo?", "Galiu.", ""),
        ("Mhm.", "Taip.", ""),
        ("Taip.", "Taip.", ""),
        ("Ne, 50.", "Ne 50.", ""),
        ("Nu, dega.", "Nu, daga.", ""),
    ],
)
def test_what_is_new_after_a_hesitation(sent, whole, tail):
    from app.pipecat_call import new_tail

    assert new_tail(sent, whole) == tail
