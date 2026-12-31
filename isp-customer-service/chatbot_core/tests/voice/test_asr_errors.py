"""Atpažinimo klaidos (T38, #146, #159): speech recognition never stalls the call.

- the Groq adapter retries on its own within a time budget, records every request (status,
  wait, rate-limit headers, which limit) and gives up at once on a wait that does not fit;
- `EngineSTT` traces a lost piece (`asr_error`) and decides by the caller: still speaking —
  the audio stays in the turn; over the agent — nothing; a joined piece — the reply plays;
  waiting — a `HearingLostFrame`;
- the engine processor says what it heard and what it still needs, twice, then ends the
  call honestly (`AgentSession.close_on_lost_hearing`).
"""

from __future__ import annotations

import asyncio
import threading
import time

import httpx
import pytest

pytest.importorskip("pipecat")

from pipecat.frames.frames import (  # noqa: E402
    LLMTextFrame,
    TranscriptionFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection  # noqa: E402

from tests.voice.test_whole_turn import Call, replaces, segment  # noqa: E402

FUNCTION = "Atpažinimo klaidos"

RPD_429 = (
    "Rate limit reached for model `whisper-large-v3` in organization `org_secret123` service "
    "tier `on_demand` on requests per day (RPD): Limit 100, Used 100, Requested 1. Please try "
    "again in 14m24s. Need more tokens? Upgrade to Dev Tier today."
)


# --- the adapter ------------------------------------------------------------------------


def _groq(handler, **kw):
    from adapters.asr.groq_asr import GroqWhisperASR
    from openai import OpenAI

    asr = GroqWhisperASR(api_key="test", **kw)
    asr._client = OpenAI(
        api_key="test",
        base_url="https://groq.test/v1",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    return asr


def _answers(*responses):
    """A handler that answers each request with the next response (callables run)."""
    queue = list(responses)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        reply = queue.pop(0)
        return reply(request) if callable(reply) else reply

    handler.seen = seen
    return handler


def _limited(after: str, message: str = "Rate limit reached") -> httpx.Response:
    return httpx.Response(
        429,
        headers={"retry-after": after, "x-ratelimit-remaining-requests": "0"},
        json={"error": {"message": message, "type": "requests"}},
    )


def _ok(text: str = "Tomas.") -> httpx.Response:
    return httpx.Response(
        200,
        text=text,
        headers={"x-ratelimit-limit-requests": "2000", "x-ratelimit-remaining-requests": "1999"},
    )


class TestTheAdapter:
    def test_a_short_wait_is_waited_and_recorded(self):
        handler = _answers(_limited("0.2"), _ok())
        attempts: list[dict] = []
        text = _groq(handler).transcribe(b"\0\0" * 800, budget_s=4.0, attempts=attempts)
        assert text == "Tomas."
        assert [a["status"] for a in attempts] == [429, 200]
        assert attempts[0]["wait_ms"] == 200 and attempts[0]["retry_after_s"] == 0.2
        assert attempts[1]["ratelimit"] == {"limit_requests": "2000", "remaining_requests": "1999"}
        assert all("ms" in a for a in attempts)

    def test_a_wait_that_does_not_fit_is_not_waited(self):
        from ports.asr import ASRError

        handler = _answers(_limited("864", RPD_429))
        t0 = time.monotonic()
        with pytest.raises(ASRError) as lost:
            _groq(handler).transcribe(b"\0\0" * 800, budget_s=4.0)
        assert time.monotonic() - t0 < 1.0
        assert lost.value.reason == "rate_limited"
        (only,) = lost.value.attempts
        assert only["status"] == 429 and only["limit"] == "RPD 100/100, again in 14m24s"
        assert "org_" not in repr(lost.value.attempts)  # the organisation is not traced

    def test_server_errors_are_retried_until_the_budget_ends(self):
        from ports.asr import ASRError

        handler = _answers(*[httpx.Response(503) for _ in range(20)])
        t0 = time.monotonic()
        with pytest.raises(ASRError) as lost:
            _groq(handler).transcribe(b"\0\0" * 800, budget_s=1.0)
        assert time.monotonic() - t0 < 1.2
        assert lost.value.reason == "http_503"
        assert len(lost.value.attempts) >= 2

    def test_a_request_error_is_not_retried(self):
        from ports.asr import ASRError

        handler = _answers(httpx.Response(400, json={"error": {"message": "bad audio"}}))
        with pytest.raises(ASRError) as lost:
            _groq(handler).transcribe(b"\0\0" * 800, budget_s=4.0)
        assert lost.value.reason == "http_400" and len(handler.seen) == 1

    def test_a_slow_request_times_out_and_is_tried_again(self):
        def slow(request):
            raise httpx.ReadTimeout("slow", request=request)

        handler = _answers(slow, _ok("Taip."))
        attempts: list[dict] = []
        text = _groq(handler, attempt_timeout_s=0.5).transcribe(
            b"\0\0" * 800, budget_s=4.0, attempts=attempts
        )
        assert text == "Taip."
        assert [a["status"] for a in attempts] == ["timeout", 200]

    def test_the_sdk_does_not_retry_on_its_own(self):
        from adapters.asr.groq_asr import GroqWhisperASR

        asr = GroqWhisperASR(api_key="test")
        assert asr._ensure_client().max_retries == 0


# --- EngineSTT --------------------------------------------------------------------------


class Lost(Exception):
    reason = "rate_limited"
    attempts = [{"status": 429, "ms": 120, "retry_after_s": 864.0}]


class FailingAsr:
    """Says what it is told to; an exception in the list is raised instead."""

    def __init__(self, *texts) -> None:
        self.texts = list(texts)
        self.heard: list[float] = []
        self.budgets: list[float] = []

    def transcribe(self, audio, budget_s=None, attempts=None, **_k):
        from tests.voice.test_whole_turn import secs_of

        self.heard.append(round(secs_of(audio), 2))
        self.budgets.append(budget_s)
        reply = self.texts.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        if attempts is not None:
            attempts.append({"status": 200, "ms": 5})
        return reply


def _call(monkeypatch, *texts) -> Call:
    call = Call(monkeypatch)
    call.asr = call.stt._asr = FailingAsr(*texts)
    call.pushed = []
    return call


def _lost_frames(call):
    from app.pipecat_call import HearingLostFrame

    return [f for f in call.frames if isinstance(f, HearingLostFrame)]


def _errors(call) -> list[dict]:
    return [fields for kind, fields in call.session.events if kind == "asr_error"]


class TestALostPiece:
    def test_the_caller_waiting_gets_a_frame_and_the_trace_says_why(self, monkeypatch):
        call = _call(monkeypatch, Lost())
        call.piece(1.0)
        (frame,) = _lost_frames(call)
        assert frame.reason == "rate_limited" and not frame.sent
        (error,) = _errors(call)
        assert error["action"] == "said" and error["codes"] == [429]
        assert error["attempts"][0]["retry_after_s"] == 864.0
        assert "queue_ms" in error

    def test_the_budget_counts_from_the_end_of_the_phrase(self, monkeypatch):
        monkeypatch.setenv("ASR_WAIT_MAX_S", "4")
        call = _call(monkeypatch, "Taip.")
        call.say(1.0)
        call.stt._queued[0] = (*call.stt._queued[0][:5], time.monotonic() - 1.5)
        call.hear(1.0)
        assert 2.3 < call.asr.budgets[0] <= 2.5  # 1.5 s already went by in the queue

    def test_a_piece_that_waited_behind_a_slow_one_still_gets_a_request(self, monkeypatch):
        monkeypatch.setenv("ASR_WAIT_MAX_S", "4")
        monkeypatch.setenv("ASR_ATTEMPT_TIMEOUT_S", "2.5")
        call = _call(monkeypatch, "Taip.")
        call.say(1.0)
        call.stt._queued[0] = (*call.stt._queued[0][:5], time.monotonic() - 3.9)
        assert [f.text for f in call.hear(1.0)] == ["Taip."]
        assert call.asr.budgets[0] == 2.5  # one full request, not the 0.1 s left

    def test_the_caller_still_speaking_keeps_the_audio_for_the_next_piece(self, monkeypatch):
        call = _call(monkeypatch, Lost(), "Mano vardas Tomas.")
        call.say(1.0)
        call.stt._speaking = True  # the caller is on to the next piece
        assert call.hear(1.0) == []
        call.stt._speaking = False
        call.piece(0.5)
        assert [f.text for f in call.frames] == ["Mano vardas Tomas."]
        assert call.asr.heard == [1.5, 2.0]  # the lost piece is heard again with the next
        assert _errors(call)[0]["action"] == "kept"

    def test_a_piece_is_pending_from_its_end_until_it_is_heard_or_lost(self, monkeypatch):
        call = _call(monkeypatch, "Taip.", Lost())
        call.say(1.0)
        assert call.stt._clock.pending == 1 and not call.stt._clock.speaking
        call.hear(1.0)
        assert call.stt._clock.pending == 0
        call.piece(1.0)  # lost
        assert call.stt._clock.pending == 0 and not call.stt._clock.hearing

    def test_a_piece_said_wholly_over_the_agent_says_nothing(self, monkeypatch):
        call = _call(monkeypatch, Lost())
        call.piece(1.0, over_agent=True)
        assert call.frames == [] and _errors(call)[0]["action"] == "over_agent"

    def test_a_joined_piece_lets_the_reply_to_the_turn_play(self, monkeypatch):
        call = _call(monkeypatch, "Tomas.", Lost())
        call.piece(1.0)
        call.frame(UserStoppedSpeakingFrame())
        call.piece(0.5)  # joins the turn just ended
        assert call.gate.holds and call.gate.released == 1
        assert _lost_frames(call) == [] and _errors(call)[0]["action"] == "reply_plays"

    def test_words_already_sent_are_marked_and_the_turn_starts_afresh(self, monkeypatch):
        call = _call(monkeypatch, "Mokėjau lapkričio.", Lost(), "Penkioliktą.")
        call.piece(1.0)
        call.piece(0.5)  # the rest of the same turn is lost
        (frame,) = _lost_frames(call)
        assert frame.sent
        call.piece(0.7)  # „Pasakykite tik pabaigą": the end alone
        assert call.asr.heard[-1] == 1.2  # heard alone, not with the lost audio
        assert replaces(call.frames[-1:]) == [0]

    def test_a_hanging_connection_is_cut_after_the_budget(self, monkeypatch):
        monkeypatch.setenv("ASR_WAIT_MAX_S", "0.1")
        monkeypatch.setenv("ASR_ATTEMPT_TIMEOUT_S", "0.1")

        class Hangs:
            honours_budget = True

            def transcribe(self, *_a, **_k):
                time.sleep(3)
                return "late"

        call = Call(monkeypatch)
        call.stt._asr = Hangs()
        call.say(1.0)

        async def hear():
            t0 = time.monotonic()
            frames = [f async for f in call.stt.run_stt(segment(1.0))]
            return frames, time.monotonic() - t0

        (frame,), took = asyncio.run(hear())  # the loop's end still waits for the thread
        assert took < 1.5
        assert frame.reason == "timeout"

    def test_a_late_transcript_of_a_turn_ended_empty_goes_on(self, monkeypatch):
        """Pipecat ends a turn with no words after 5 s; words that come later belong to it."""
        call = _call(monkeypatch, "Penkioliktą.")
        call.say(1.0)
        call.frame(UserStoppedSpeakingFrame())  # the turn ended with no transcript
        (frame,) = call.hear(1.0)
        assert frame.result["late"] is True and frame.result["replaces"] == 0


# --- the aggregator -----------------------------------------------------------------------


def _aggregator():
    from app.pipecat_call import WholeTurnUserAggregator
    from pipecat.processors.aggregators.llm_context import LLMContext
    from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair

    user, _ = LLMContextAggregatorPair(LLMContext())
    user.__class__ = WholeTurnUserAggregator
    return user


def _through(user, frame):
    from unittest.mock import patch

    async def plain(_self, _frame, _direction):
        return None

    async def go():
        with patch(
            "pipecat.processors.aggregators.llm_response_universal.LLMUserAggregator.process_frame",
            plain,
        ):
            await user.process_frame(frame, FrameDirection.DOWNSTREAM)

    asyncio.run(go())
    return frame


class TestTheAggregatorGivesBackTheHeardPart:
    def test_the_words_it_holds_are_taken_out_of_the_turn(self):
        from app.pipecat_call import HearingLostFrame

        user = _aggregator()

        async def hold():
            await user._handle_transcription(TranscriptionFrame("Mokėjau lapkričio", "", ""))

        asyncio.run(hold())
        frame = _through(user, HearingLostFrame(reason="timeout", sent=True))
        assert frame.heard == "Mokėjau lapkričio" and not frame.answered
        assert user.aggregation_string() == ""

    def test_words_already_gone_to_the_engine_are_answered(self):
        from app.pipecat_call import HearingLostFrame

        frame = _through(_aggregator(), HearingLostFrame(reason="timeout", sent=True))
        assert frame.answered and frame.heard == ""

    def test_a_late_transcript_with_the_turn_over_goes_to_the_engine_at_once(self):
        user = _aggregator()
        pushed: list[str] = []

        async def push(*, run_llm: bool = True) -> str:
            text = user.aggregation_string()
            pushed.append(text)
            user._aggregation = []
            return text

        user._push_aggregation = push
        user._user_turn_controller._user_turn = False  # Pipecat ended the turn, empty

        async def go():
            late = TranscriptionFrame("Penkioliktą.", "", "", result={"replaces": 0, "late": True})
            await user._handle_transcription(late)

        asyncio.run(go())
        assert pushed == ["Penkioliktą."]

    def test_kept_words_that_were_to_open_the_turn_are_heard(self):
        from app.pipecat_call import HearingLostFrame

        frame = _through(_aggregator(), HearingLostFrame(reason="timeout", prefix="Palaukit"))
        assert frame.heard == "Palaukit"


# --- the engine processor -----------------------------------------------------------------

QUESTION = "Koks jūsų buto numeris?"


class Session:
    def __init__(self) -> None:
        self.is_complete = False
        self.turns: list[str] = []
        self.events: list[tuple[str, dict]] = []
        self.ended_with: str | None = None
        outer = self

        class Tracer:
            def emit(_self, kind, **fields):
                outer.events.append((kind, fields))

        self.tracer = Tracer()

    def handle_turn_stream(self, text):
        self.turns.append(text)
        yield f"Gerai. {QUESTION}"

    def close_on_lost_hearing(self, heard: str = "") -> str:
        self.ended_with = heard
        self.is_complete = True
        return "Atsiprašau, … Geros dienos!"

    def refresh_telemetry_next(self) -> None:
        return None

    def analyst_next(self) -> None:
        return None

    def awaiting_caller(self) -> bool:
        return True

    def awaiting_closing_answer(self) -> bool:
        return False


class Gate:
    busy = False
    context_started_at = 0.0

    def no_reply_before(self, _at: float) -> None:
        return None

    def release_hold(self) -> None:
        return None

    def drop_reply(self) -> None:
        return None


def _engine(monkeypatch):
    from app.pipecat_call import EngineProcessor, SpokenTracker, StandaloneTurns

    monkeypatch.setenv("ASR_HEARD_PART_WAIT_S", "0.05")
    monkeypatch.setenv("VOICE_CHECKIN", "off")
    tracker = SpokenTracker()
    tracker.reply = f"Ačiū. {QUESTION}"
    session = Session()
    engine = EngineProcessor(session, StandaloneTurns(), tracker, gate=Gate())
    engine.create_task = lambda coro: asyncio.get_running_loop().create_task(coro)
    engine.said = []

    async def push(frame, *_a):
        if isinstance(frame, LLMTextFrame):
            engine.said.append(frame.text)

    async def nothing(*_a, **_k):
        return None

    async def cancel(task, *_a):
        task.cancel()

    engine.push_frame = push
    engine.cancel_task = cancel
    engine.start_ttfb_metrics = nothing
    engine.stop_ttfb_metrics = nothing
    engine._hang_up = nothing
    return engine, session


async def _lose(engine, **kw):
    from app.pipecat_call import HearingLostFrame

    await engine.process_frame(HearingLostFrame(reason="timeout", **kw), FrameDirection.DOWNSTREAM)
    if engine._lost_task is not None:
        await engine._lost_task


async def _hear(engine, text: str):
    from app.pipecat_call import LLMContextFrame
    from pipecat.processors.aggregators.llm_context import LLMContext

    context = LLMContext([{"role": "user", "content": text}])
    await engine.process_frame(LLMContextFrame(context=context), FrameDirection.DOWNSTREAM)
    await engine._task


class TestWhatTheAgentSays:
    def test_nothing_heard_the_question_again(self, monkeypatch):
        engine, _session = _engine(monkeypatch)
        asyncio.run(_lose(engine))
        assert engine.said == [f"Atsiprašau, neišgirdau. {QUESTION}"]

    def test_twice_then_the_call_ends_honestly(self, monkeypatch):
        engine, session = _engine(monkeypatch)

        async def go():
            for _ in range(3):
                await _lose(engine)

        asyncio.run(go())
        assert engine.said[1] == f"Atsiprašau, vis dar negirdžiu. Atsakykite trumpai: {QUESTION}"
        assert engine.said[2] == "Atsiprašau, … Geros dienos!"
        assert session.is_complete and session.ended_with == ""

    def test_a_turn_begun_while_the_end_waits_goes_first(self, monkeypatch):
        """The third loss waits for the turn lock; the caller is heard meanwhile: the call goes
        on, and nothing ends it."""
        from app.pipecat_call import HearingLostFrame

        engine, session = _engine(monkeypatch)

        async def go():
            await _lose(engine)
            await _lose(engine)
            lock = engine._turns.locked()
            await lock.acquire()
            await engine.process_frame(
                HearingLostFrame(reason="timeout"), FrameDirection.DOWNSTREAM
            )
            await asyncio.sleep(0.05)  # the end waits for the lock
            from app.pipecat_call import LLMContextFrame
            from pipecat.processors.aggregators.llm_context import LLMContext

            context = LLMContext([{"role": "user", "content": "Keturiasdešimt penki."}])
            await engine.process_frame(LLMContextFrame(context=context), FrameDirection.DOWNSTREAM)
            lock.release()
            await engine._lost_task
            await engine._task

        asyncio.run(go())
        assert session.ended_with is None and not session.is_complete
        assert session.turns == ["Keturiasdešimt penki."]

    def test_a_turn_waiting_while_the_call_ends_does_not_run(self, monkeypatch):
        engine, session = _engine(monkeypatch)

        async def go():
            lock = engine._turns.locked()
            await lock.acquire()
            engine._start_reply("Taip.")
            await asyncio.sleep(0.05)
            session.is_complete = True  # the call ended (`close_on_lost_hearing`) meanwhile
            lock.release()
            await engine._task

        asyncio.run(go())
        assert session.turns == [] and engine.said == []

    def test_no_question_open_the_last_sentence(self, monkeypatch):
        engine, _session = _engine(monkeypatch)
        engine._tracker.reply = "Ištraukite laidą ir palaukite."
        asyncio.run(_lose(engine))
        assert engine.said == ["Atsiprašau, neišgirdau. Pakartokite tik paskutinį sakinį."]

    def test_the_caller_heard_starts_the_count_again(self, monkeypatch):
        engine, session = _engine(monkeypatch)

        async def go():
            await _lose(engine)
            await _lose(engine)
            await _hear(engine, "Keturiasdešimt penki.")
            await _lose(engine)

        asyncio.run(go())
        assert engine.said[-1] == f"Atsiprašau, neišgirdau. {QUESTION}"
        assert not session.is_complete

    def test_words_already_with_the_engine_say_nothing(self, monkeypatch):
        engine, _session = _engine(monkeypatch)
        asyncio.run(_lose(engine, answered=True))
        assert engine.said == [] and engine._lost == 0

    def test_after_the_end_nothing_is_said(self, monkeypatch):
        engine, session = _engine(monkeypatch)
        session.is_complete = True
        asyncio.run(_lose(engine))
        assert engine.said == []

    def test_a_reply_being_worked_out_goes_first(self, monkeypatch):
        engine, session = _engine(monkeypatch)
        release = threading.Event()

        def slow(text):
            session.turns.append(text)
            release.wait(5)
            yield "Gerai. Kuo dar galiu padėti?"

        session.handle_turn_stream = slow

        async def go():
            engine._start_reply("Taip.")
            await asyncio.sleep(0.05)
            from app.pipecat_call import HearingLostFrame

            await engine.process_frame(
                HearingLostFrame(reason="timeout"), FrameDirection.DOWNSTREAM
            )
            await asyncio.sleep(0.05)
            assert engine.said == []  # nothing over the reply still being worked out
            release.set()
            await engine._lost_task

        asyncio.run(go())
        assert engine.said == [
            "Gerai. Kuo dar galiu padėti?",
            "Atsiprašau, neišgirdau. Kuo dar galiu padėti?",
        ]

    def test_a_reply_that_failed_does_not_silence_it(self, monkeypatch):
        engine, session = _engine(monkeypatch)
        release = threading.Event()

        def broken(text):
            release.wait(5)
            raise RuntimeError("LLM down")
            yield ""

        session.handle_turn_stream = broken

        async def go():
            engine._start_reply("Taip.")
            await asyncio.sleep(0.05)
            from app.pipecat_call import HearingLostFrame

            await engine.process_frame(
                HearingLostFrame(reason="timeout"), FrameDirection.DOWNSTREAM
            )
            release.set()
            await engine._lost_task

        asyncio.run(go())
        # The failed reply said nothing, so no question to ask again.
        assert engine.said == ["Atsiprašau, neišgirdau. Pakartokite tik paskutinį sakinį."]


class TestTheHeardPartIsNotLost:
    def test_it_is_said_back_and_the_end_goes_after_it(self, monkeypatch):
        engine, session = _engine(monkeypatch)
        monkeypatch.setenv("ASR_HEARD_PART_WAIT_S", "5")

        async def go():
            await _lose(engine, heard="Mokėjau lapkričio")
            await _hear(engine, "penkioliktą, per banką.")

        asyncio.run(go())
        assert engine.said[0] == (
            "Išgirdau: „Mokėjau lapkričio“, o toliau nutrūko. Pasakykite tik pabaigą."
        )
        assert session.turns == ["Mokėjau lapkričio penkioliktą, per banką."]
        assert engine._heard_part == "" and engine._heard_task is None

    def test_said_again_from_the_start_it_is_not_doubled(self, monkeypatch):
        engine, session = _engine(monkeypatch)
        monkeypatch.setenv("ASR_HEARD_PART_WAIT_S", "5")

        async def go():
            await _lose(engine, heard="Mokėjau lapkričio")
            await _hear(engine, "Mokėjau lapkričio penkioliktą.")

        asyncio.run(go())
        assert session.turns == ["Mokėjau lapkričio penkioliktą."]

    def test_words_over_the_words_said_back_join_it(self, monkeypatch):
        from app.pipecat_call import HeldWordsFrame

        engine, session = _engine(monkeypatch)
        monkeypatch.setenv("ASR_HEARD_PART_WAIT_S", "5")

        async def go():
            await _lose(engine, heard="Mokėjau lapkričio")
            held = HeldWordsFrame(text="penkioliktą dieną.", asked=True)
            await engine.process_frame(held, FrameDirection.DOWNSTREAM)
            await engine._task

        asyncio.run(go())
        assert session.turns == ["Mokėjau lapkričio penkioliktą dieną."]
        assert engine._lost == 0

    def test_the_caller_silent_it_goes_to_the_engine_alone(self, monkeypatch):
        engine, session = _engine(monkeypatch)

        async def go():
            await _lose(engine, heard="Mokėjau lapkričio")
            await engine._heard_task
            await engine._task

        asyncio.run(go())
        assert session.turns == ["Mokėjau lapkričio"]
        assert engine._heard_part == ""

    def test_it_waits_while_the_caller_speaks_the_rest(self, monkeypatch):
        """The wait is silence, not time: the caller still speaking or a piece of theirs still
        being recognised holds the heard part back."""
        engine, session = _engine(monkeypatch)
        monkeypatch.setenv("ASR_HEARD_PART_WAIT_S", "0.2")
        engine._clock.speaking = True

        async def go():
            await _lose(engine, heard="Mokėjau lapkričio")
            await asyncio.sleep(0.4)
            held_while_speaking = engine._heard_part
            engine._clock.speaking = False
            engine._clock.pending = 1  # the rest is being recognised
            await asyncio.sleep(0.4)
            held_while_pending = engine._heard_part
            engine._clock.pending = 0
            await engine._heard_task
            await engine._task
            return held_while_speaking, held_while_pending

        assert asyncio.run(go()) == ("Mokėjau lapkričio", "Mokėjau lapkričio")
        assert session.turns == ["Mokėjau lapkričio"]

    def test_the_rest_arriving_meanwhile_takes_it_along(self, monkeypatch):
        engine, session = _engine(monkeypatch)
        monkeypatch.setenv("ASR_HEARD_PART_WAIT_S", "0.2")
        engine._clock.speaking = True

        async def go():
            await _lose(engine, heard="Mokėjau lapkričio")
            await asyncio.sleep(0.4)
            engine._clock.speaking = False
            await _hear(engine, "penkioliktą.")

        asyncio.run(go())
        assert session.turns == ["Mokėjau lapkričio penkioliktą."]
        assert engine._heard_task is None

    def test_at_the_end_it_goes_on_the_record(self, monkeypatch):
        engine, session = _engine(monkeypatch)
        monkeypatch.setenv("ASR_HEARD_PART_WAIT_S", "5")

        async def go():
            await _lose(engine, heard="Mokėjau lapkričio")
            await _lose(engine)
            await _lose(engine)

        asyncio.run(go())
        assert session.ended_with == "Mokėjau lapkričio"
        assert engine._heard_part == "" and (engine._heard_task is None)

    @pytest.mark.parametrize(
        ("heard", "text", "joined"),
        [
            ("Mokėjau lapkričio", "penkioliktą.", "Mokėjau lapkričio penkioliktą."),
            ("Mokėjau lapkričio", "Mokėjau lapkričio 15.", "Mokėjau lapkričio 15."),
            ("Mokėjau lapkričio", "mokėjau lapkritį, 15.", "mokėjau lapkritį, 15."),
            ("Dariaus ir Girėno", "25, butas 45.", "Dariaus ir Girėno 25, butas 45."),
            ("Taip", "taip, teisingai.", "taip, teisingai."),
        ],
    )
    def test_join_heard(self, heard, text, joined):
        from app.pipecat_call import join_heard

        assert join_heard(heard, text) == joined


# --- the engine's honest ending ---------------------------------------------------------


class TestTheHonestEnding:
    def test_a_fault_being_solved_is_registered_and_said(self, diagnosing):
        call = diagnosing("router_hung")
        call.say("Taip.")
        assert call.state.case.in_progress
        text = call.session.close_on_lost_hearing("Mokėjau")
        state = call.session.state
        assert state.ticket.ticket_id and state.ticket.reason == "nebaigtas"
        assert "kliento nebegirdėjo" in state.ticket.ticket_type + str(state.case.facts)
        assert text.startswith("Atsiprašau, dėl techninių kliūčių")
        assert "Gedimą užregistravau — kolega jums paskambins." in text
        assert state.closing.is_complete
        assert {"role": "user", "content": "Mokėjau"} in state.messages
        assert call.of("asr_gave_up")

    def test_an_unknown_caller_is_asked_to_call_again(self):
        from tests.phases import CallDriver

        call = CallDriver()
        try:
            text = call.session.close_on_lost_hearing()
            assert text.endswith("Paskambinkite, prašau, kiek vėliau. Geros dienos!")
            assert not call.session.state.ticket.ticket_id
            assert any(e.get("level") == "error" for e in call.of("error"))
        finally:
            call.close()


def test_the_transcript_shows_the_lost_piece_and_what_was_said(tmp_path):
    from adapters.tracing import JsonlFileTracer

    tracer = JsonlFileTracer("sess-asr", trace_dir=tmp_path, redact=False)
    tracer.emit("asr", raw="Taip.", transcript="Taip.", codes=[429, 200], wait_ms=200)
    tracer.emit(
        "asr_error", reason="rate_limited", action="said", codes=[429], wait_ms=0, queue_ms=40
    )
    tracer.emit("asr_lost", action="said", text="Atsiprašau, neišgirdau. Koks jūsų vardas?")
    text = tracer.export_txt().read_text(encoding="utf-8")
    assert "asr retried [429, 200] waited=200ms" in text
    assert "!! ASR rate_limited -> said codes=[429]" in text
    assert "AGENT: Atsiprašau, neišgirdau. Koks jūsų vardas?  (not heard)" in text
