"""The agent hears what the caller said and nothing more — regression fixtures from
phone-line audio and transcripts:

- the Whisper prompt carries no agent sentence, so near-silence cannot come back as one;
- a transcript that is the agent's own recent text, or has more words than the voice could
  carry, is not the caller's;
- a short phone „taip" starts a VAD segment;
- one answer in pieces is one turn with one reply; a stale reply is not said;
- a clear „taip" over the agent's yes/no question is taken; silence after it repeats it."""

from __future__ import annotations

import asyncio
import wave
from pathlib import Path

import pytest

pytest.importorskip("pipecat")

from adapters.asr.lt_text import (  # noqa: E402
    agent_phantom,
    compose_prompt,
    is_asr_noise,
    prompt_words,
)
from app.pipecat_call import (  # noqa: E402
    EngineProcessor,
    PacedHoldGate,
    SpokenTracker,
    StandaloneTurns,
    is_clear_yes_no,
    is_yes_no_question,
)

FUNCTION = "Balso įvesties vientisumas"

# 1.4 s of a phone-line caller track, cut on the VAD's 32 ms frame grid as the whole track
# runs: the agent ends „Ar teisingai?", the caller says a short „taip" (~0.12 s loud).
FIXTURE = Path(__file__).parent / "fixtures" / "phone_short_yes.wav"

# A reply, and Whisper's copy of one of its sentences from 0.3 s of line noise.
DEBT_REPLY = (
    "Malonu, Tomai! Patikrinau — paslauga sustabdyta dėl neapmokėtų sąskaitų. Skola 49 eurai "
    "98 centai už liepą ir rugpjūtį. Paskutinis mokėjimas gautas birželio 5 d. Apmokėjus, "
    "paslauga įsijungs automatiškai — nieko papildomai daryti nereikia. Ar dar kuo galiu padėti?"
)
DEBT_PHANTOM = (
    "Paskutinis mokėjimas gautas birželio 5 d. Apmokėjus, paslauga įsijungs automatiškai."
)
# A reply half copied from 0.38 s of VAD voice.
NAME_REPLY = (
    "Malonu susipažinti, Rasa. Dėl to, kaip tai veikia, dar negaliu pasakyti, tad palaukite, "
    "kol patikrinsiu ryšį. Ar routerio lemputės šiuo metu dega?"
)
NAME_PHANTOM = (
    "Dėl to, kaip tai veikia, dar negaliu pasakyti, kad varžovai šiandien reikia pasakyti. Aarau."
)


class TestThePromptHasNoAgentSentence:
    def test_the_debt_news_is_not_in_the_prompt(self):
        prompt = compose_prompt("Domenas.", f"Klausimas: {DEBT_REPLY}")
        assert "Paskutinis" not in prompt and "mokėjimas" not in prompt
        assert "Klausimas" not in prompt  # a copied label is not a caller turn
        assert prompt == "Domenas. galiu, padėti."

    def test_the_question_words_and_the_name_stay(self):
        words = prompt_words("Klausimas: Išgirdau — Tomas. Ar teisingai? Vardas: Tomas")
        assert words == "Tomas, teisingai."

    def test_open_question_words_bias_the_answer(self):
        words = prompt_words(
            "Klausimas: Suprantu. Dar pasakykite — kokią sumą ir kokiu būdu — banku, "
            "savitarnoje ar grynais?"
        )
        assert words == "pasakykite, kokią, sumą, kokiu, būdu, banku, savitarnoje, grynais."

    def test_no_question_no_words(self):
        assert prompt_words("Klausimas: Užregistravau jūsų klausimą.") == ""
        assert prompt_words(None) == ""


class TestPhantoms:
    @pytest.mark.parametrize(
        "heard, replies, voiced, why",
        [
            (DEBT_PHANTOM, [DEBT_REPLY], 0.40, "agent_text"),
            (NAME_PHANTOM, [NAME_REPLY], 0.48, "rate"),
            # The same copies, whatever the VAD measured.
            (DEBT_PHANTOM, ["Tomas — ar teisingai?", DEBT_REPLY], 3.0, "agent_text"),
        ],
    )
    def test_the_agents_text_back_is_not_the_caller(self, heard, replies, voiced, why):
        assert agent_phantom(heard, replies, voiced) == why

    @pytest.mark.parametrize(
        "heard, reply, voiced",
        [
            ("A. Aš mokėjau pinigus.", DEBT_REPLY, 1.1),
            ("Mokėjau 39 eurus.", DEBT_REPLY, 3.4),
            ("Tiks numeris, iš kurio skambinu.", "Ar tiks numeris, iš kurio skambinate?", 1.0),
            (
                "Taip, dėl Tilžės g. 60, butas 3. Šiauliai.",
                "Patikrinsiu liniją — ar skambinate dėl Tilžės g. 60, butas 3?",
                2.5,
            ),
            ("Tai nevyk internetas, kas yra, kuo tyrit.", "Kuo galiu padėti?", 0.48),
            ("Taip.", "Išgirdau — Tomas. Ar teisingai?", 0.2),
            # The address read back: the facts are shared, the agent's wording is not.
            (
                "Dėl Tilžės g. 60, butas 3.",
                "Patikrinsiu liniją — ar skambinate dėl Tilžės g. 60, butas 3?",
                1.6,
            ),
            ("Ne, dėl Tilžės g. 60, butas 3.", "Ar skambinate dėl Tilžės g. 60, butas 3?", 1.8),
        ],
    )
    def test_a_caller_using_the_agents_words_is_heard(self, heard, reply, voiced):
        assert agent_phantom(heard, [reply], voiced) == ""

    @pytest.mark.parametrize("heard", ["Thank you.", "Dr. D. D.", "M. M.", "A. A. A."])
    def test_noise_markers(self, heard):
        assert is_asr_noise(heard)

    @pytest.mark.parametrize("heard", ["Ne, ne S. S.", "5. 5.", "A. Taip.", "Ne ne.", "O ką?"])
    def test_short_real_answers_are_not_noise(self, heard):
        assert not is_asr_noise(heard)

    def test_the_stt_drops_the_phantom(self, monkeypatch):
        from tests.voice.test_held_words import Call

        call = Call(monkeypatch, DEBT_REPLY, DEBT_PHANTOM)
        call.gate.busy = False  # the agent had stopped
        asyncio.run(call.say())
        assert call.heard == []
        asr = [f for k, f in call.session.events if k == "asr"]
        assert asr[-1]["dropped"] and asr[-1]["phantom"] == "agent_text"


class TestThePhoneYes:
    def _starts(self, params) -> bool:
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

    @pytest.fixture(autouse=True)
    def _clean_env(self, monkeypatch):
        for key in (
            "VAD_START_SECS",
            "VAD_MIN_VOLUME",
            "VAD_PHONE_START_SECS",
            "VAD_PHONE_MIN_VOLUME",
            "VAD_STOP_SECS",
        ):
            monkeypatch.delenv(key, raising=False)

    def test_the_phone_line_hears_the_short_yes(self):
        from app.pipecat_call import vad_params

        assert self._starts(vad_params(phone=True))

    def test_with_the_browser_thresholds_it_was_lost(self):
        """At 0.4 the loudness reaches it one frame too late."""
        from app.pipecat_call import vad_params

        assert not self._starts(vad_params(phone=False))

    def test_each_line_reads_its_own_thresholds(self, monkeypatch):
        from app.pipecat_call import vad_params

        monkeypatch.setenv("VAD_MIN_VOLUME", "0.5")
        monkeypatch.setenv("VAD_PHONE_MIN_VOLUME", "0.25")
        monkeypatch.setenv("VAD_PHONE_START_SECS", "0.15")
        assert vad_params().min_volume == 0.5
        phone = vad_params(phone=True)
        assert (phone.min_volume, phone.start_secs) == (0.25, 0.15)


class TestYesNo:
    @pytest.mark.parametrize(
        "question, yes_no",
        [
            ("Ar teisingai?", True),
            ("Išgirdau — Tomas. Ar teisingai?", True),
            (
                "Atsiprašau, noriu įsitikinti — ar užregistruoti jūsų klausimą dėl sąskaitos, "
                "kad atsakingas žmogus su jumis susisiektų?",
                True,
            ),
            ("Dainų gatvė, 5, 5-as butas — taip?", True),
            ("O su kuo kalbu — koks jūsų vardas?", False),
            ("Kuo galiu padėti?", False),
            ("O kada patogiausia jums skambinti?", False),
            ("Kokiu būdu — ar banku, ar grynais?", False),
        ],
    )
    def test_which_questions_taip_answers(self, question, yes_no):
        assert is_yes_no_question(question) is yes_no

    @pytest.mark.parametrize(
        "said, clear",
        [
            ("Taip, būtent.", True),
            ("Ne.", True),
            ("Jo, teisingai", True),
            ("Taip, bet aš mokėjau liepą.", False),
            ("Mhm.", False),
            ("Betune.", False),
        ],
    )
    def test_a_clear_yes_or_no(self, said, clear):
        assert is_clear_yes_no(said) is clear


class Session:
    def __init__(self) -> None:
        self.events: list[str] = []
        self.is_complete = False
        self.cancelled = 0
        self.delivered = None

        class Tracer:
            def emit(_self, kind, **_fields):
                self.events.append(kind)

        self.tracer = Tracer()

    def request_cancel(self) -> None:
        self.cancelled += 1

    def apply_delivery(self, sentences, delivered) -> None:
        self.delivered = (sentences, delivered)

    def awaiting_caller(self) -> bool:
        return True

    def awaiting_closing_answer(self) -> bool:
        return False


class Gate:
    def __init__(self) -> None:
        self.dropped = 0
        self.released = 0
        self.context_started_at = 0.0

    def drop_reply(self) -> None:
        self.dropped += 1

    def no_reply_before(self, _at: float) -> None:
        return None

    def release_hold(self) -> None:
        self.released += 1


def _engine(reply: str, spoken: list[str]) -> tuple[EngineProcessor, Session, Gate]:
    from app.pipecat_call import CallerClock

    tracker = SpokenTracker()
    tracker.reply, tracker.spoken = reply, spoken
    session, gate = Session(), Gate()
    engine = EngineProcessor(session, StandaloneTurns(), tracker, gate=gate, clock=CallerClock())
    engine.create_task = lambda coro: asyncio.get_running_loop().create_task(coro)
    engine.pushed = []

    async def push(frame, *_a):
        engine.pushed.append(frame)

    engine.push_frame = push

    async def done():
        return None

    async def make_task():
        engine._task = asyncio.get_running_loop().create_task(done())
        await engine._task

    asyncio.run(make_task())
    return engine, session, gate


class TestAStaleReplyIsNotSaid:
    """A reply that began while the caller was still on the rest of their answer is not
    said: otherwise the reply to that rest comes right after it — two replies, one answer."""

    def test_a_reply_not_yet_played_is_dropped_and_the_turns_read_as_one(self):
        engine, session, gate = _engine("Suprantu. Kokią sumą?", [])
        engine._clock.turn_speech_at = 10.0
        engine._reply_audio_at = None

        asyncio.run(_drop(engine))
        assert gate.dropped == 1 and "stale_reply" in session.events
        assert _interrupted(engine) == 1  # the TTS drops what it still has of it
        assert engine._cut_unheard  # → rewind_cut_turn joins the two turns

    def test_a_reply_already_cut_is_not_cut_and_reported_again(self):
        """The joined turn's start interrupts first; its context then must not cut again."""
        engine, session, gate = _engine("Suprantu. Kokią sumą?", [])
        engine._reply_audio_at = None

        async def go():
            engine._cut_reply("interrupted")
            await engine._delivery_task
            first = engine._delivery_task
            await _drop(engine)
            return first

        first = asyncio.run(go())
        assert engine._delivery_task is first and gate.dropped == 0
        assert session.events.count("interrupted") == 1 and "stale_reply" not in session.events

    def test_audio_that_followed_the_last_without_a_pause_counts_as_played(self):
        """No BotStartedSpeaking for it: the gate's new-context time tells when it began."""
        engine, session, gate = _engine("Suprantu. Kokią sumą?", ["Suprantu."])
        engine._reply_audio_at = None
        engine._reply_begun_at = 5.0
        gate.context_started_at = 6.0
        engine._clock.turn_speech_at = 8.0  # they spoke after hearing it begin
        asyncio.run(_drop(engine))
        assert gate.dropped == 0

    def test_a_reply_begun_after_the_caller_started_this_turn_is_stale(self):
        engine, session, gate = _engine("Suprantu. Kokią sumą?", [])
        engine._clock.turn_speech_at = 10.0
        engine._reply_audio_at = 10.8  # began while they were speaking
        asyncio.run(_drop(engine))
        assert gate.dropped == 1

    def test_a_reply_the_caller_answers_is_not_stale(self):
        engine, session, gate = _engine("Suprantu. Kokią sumą?", ["Suprantu."])
        engine._reply_audio_at = 10.0
        engine._clock.turn_speech_at = 11.5  # they spoke after hearing it
        asyncio.run(_drop(engine))
        assert gate.dropped == 0 and "stale_reply" not in session.events

    def test_a_reply_heard_whole_is_left(self):
        engine, session, gate = _engine("Gerai.", ["Gerai."])
        engine._reply_audio_at = None
        asyncio.run(_drop(engine))
        assert gate.dropped == 0

    def test_a_reply_still_being_worked_out_is_stale(self):
        """„…perlo terminalę" and then „grynais" while the engine still worked on the first:
        it is cut and the two are read as one, not answered one after the other."""
        engine, session, gate = _engine("", [])

        async def go():
            engine._task = asyncio.get_running_loop().create_task(asyncio.sleep(0.05))
            await _drop(engine)

        asyncio.run(go())
        assert gate.dropped == 1 and "stale_reply" in session.events
        assert session.cancelled == 1 and engine._cut_unheard

    def test_a_finished_turn_with_no_reply_is_not_stale(self):
        engine, session, gate = _engine("", [])
        asyncio.run(_drop(engine))
        assert gate.dropped == 0 and session.cancelled == 0


async def _drop(engine) -> None:
    await engine._drop_if_stale()
    if engine._delivery_task is not None:
        await engine._delivery_task


def _interrupted(engine) -> int:
    from pipecat.frames.frames import InterruptionFrame

    return sum(isinstance(f, InterruptionFrame) for f in engine.pushed)


def test_the_gate_throws_away_what_the_tts_still_makes_of_a_stale_reply():
    from pipecat.frames.frames import TTSAudioRawFrame, TTSTextFrame

    gate = PacedHoldGate()
    out: list = []

    async def push(frame, *_a):
        out.append(frame)

    gate.push_frame = push

    async def go():
        from pipecat.processors.frame_processor import FrameDirection

        down = FrameDirection.DOWNSTREAM
        gate._pump = object()  # no pacing task: frames stay queued
        await gate.process_frame(TTSAudioRawFrame(b"\x00" * 640, 8000, 1, context_id="old"), down)
        gate.drop_reply()
        await gate.process_frame(TTSAudioRawFrame(b"\x00" * 640, 8000, 1, context_id="old"), down)
        await gate.process_frame(
            TTSTextFrame("Senas.", aggregated_by="sentence", context_id="old"), down
        )
        await gate.process_frame(TTSAudioRawFrame(b"\x00" * 640, 8000, 1, context_id="new"), down)

    asyncio.run(_with_processor_setup(gate, go))
    assert out == []
    assert {getattr(f, "context_id", None) for f in gate._queue} == {"new"}


async def _with_processor_setup(gate, go):
    from unittest.mock import patch

    async def plain(self, frame, direction):
        return None

    with patch("pipecat.processors.frame_processor.FrameProcessor.process_frame", plain):
        await go()


def test_a_yes_over_the_question_cuts_the_rest_without_a_rewind():
    """„Taip" to the question being asked answers it: the rest of the reply goes, the engine
    hears what was played out, and the turn that asked is not undone."""
    from app.pipecat_call import HeldWordsFrame
    from pipecat.processors.frame_processor import FrameDirection

    engine, session, gate = _engine("Supratau. Ar registruoti? Tada paskambins žmogus.", [])
    replies: list[str] = []

    async def reply(text, _previous, _whole=None):
        replies.append(text)

    engine._reply = reply

    async def go():
        frame = HeldWordsFrame(text="Taip, būtent.", asked=True, answers=True)
        await engine.process_frame(frame, FrameDirection.DOWNSTREAM)
        await engine._task
        await engine._delivery_task

    asyncio.run(_with_processor_setup(engine, go))
    assert replies == ["Taip, būtent."] and gate.dropped == 1 and _interrupted(engine) == 1
    assert not engine._cut_unheard and session.delivered is not None


def test_a_yes_after_the_question_was_all_sent_does_not_wait_for_a_phrase_end():
    """Nothing left queued: the phrase ends when the audio out has played, not after
    `barge_finish_max_ms` (7 s of silence after a „taip" on the phone line)."""
    import time

    gate = PacedHoldGate()

    async def go():
        gate._out_until = time.monotonic() + 0.1  # the question's last audio plays out
        started = time.monotonic()
        await gate.finish_phrase()
        return time.monotonic() - started

    took = asyncio.run(go())
    assert 0.08 <= took < 0.5


class TestAContextWithNoNewWords:
    """Pipecat runs the LLM for a turn with no words by adding a note of its own; the engine
    must not take the caller's previous words from further back and answer them again."""

    def _context(self, *messages):
        from pipecat.processors.aggregators.llm_context import LLMContext

        return LLMContext(messages=list(messages))

    def test_the_callers_newest_words_are_read(self):
        from app.pipecat_call import _last_user_text

        context = self._context(
            {"role": "assistant", "content": "Kokiu būdu?"},
            {"role": "user", "content": "perlo terminalę."},
        )
        assert _last_user_text(context) == "perlo terminalę."

    def test_a_note_after_them_asks_nothing(self):
        from app.pipecat_call import _last_user_text

        context = self._context(
            {"role": "user", "content": "perlo terminalę."},
            {"role": "developer", "content": "The user turn had no transcript."},
        )
        assert _last_user_text(context) == ""


class TestSilenceAfterAYesNoQuestion:
    def _checkin(self, monkeypatch, reply: str, *, repeated: bool = False) -> list[str]:
        from pipecat.frames.frames import LLMTextFrame

        monkeypatch.setenv("VOICE_REPEAT_YES_NO_S", "0")
        monkeypatch.setenv("VOICE_CHECKIN_QUESTION_S", "0")
        tracker = SpokenTracker()
        tracker.reply = reply
        engine = EngineProcessor(Session(), StandaloneTurns(), tracker)
        engine._repeated = repeated
        pushed: list = []

        async def push(frame, *_a):
            pushed.append(frame)

        engine.push_frame = push
        asyncio.run(engine._checkin())
        return [f.text for f in pushed if isinstance(f, LLMTextFrame)]

    def test_the_same_question_once_more(self, monkeypatch):
        """The „taip" may have been lost on the line: ask it again."""
        said = self._checkin(monkeypatch, "Išgirdau — Tomas. Ar teisingai?")
        assert said == ["Išgirdau — Tomas. Ar teisingai?"]

    def test_then_the_usual_check_in(self, monkeypatch):
        from agent.contract.locale import phrase

        said = self._checkin(monkeypatch, "Išgirdau — Tomas. Ar teisingai?", repeated=True)
        assert said == [phrase("identification.checkin_question")]

    def test_an_open_question_gets_the_usual_check_in(self, monkeypatch):
        from agent.contract.locale import phrase

        said = self._checkin(monkeypatch, "Supratau. O su kuo kalbu — koks jūsų vardas?")
        assert said == [phrase("identification.checkin_question")]
