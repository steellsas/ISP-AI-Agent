"""One call through Pipecat's voice layer — shared by the dashboard and `pipecat_bot.py`.

Pipecat does the call around the engine: WebRTC audio, Silero VAD, Smart Turn v3
(end-of-turn from the voice), interruptions and audio pacing. What stays ours: the
`AgentSession` (every decision and reply), Groq ASR with the Lithuanian prompt and the
agent's last question as context, number normalisation and the noise filter, and Piper
with our Lithuanian phonemizer (in its worker pool).

In the dashboard (`run_dashboard_call`) the session is the one `POST /sessions` made, so
the brain panel, the archive and the simulate buttons see this call like any other: every
turn runs under the session lock and ends with the same `turn_summary`.

Env: SMART_TURN_STOP_SECS (silence fallback when Smart Turn says “not finished”, default
1.2 — 2.0 left a caller waiting 1.5 s after a finished “Ne, …”, DELSA §5.4), VAD_STOP_SECS (pause that triggers a Smart Turn check, default 0.2).
VAD_START_SECS / VAD_MIN_VOLUME (voice needed to start a segment, defaults 0.1 / 0.4, see `vad_params`);
VAD_PHONE_START_SECS / VAD_PHONE_MIN_VOLUME the same on the phone line (0.1 / 0.3).
PHONE_LINE=on (the caller's audio through an 8 kHz G.711 line, `call_audio`).
ASR_WHOLE_TURN (default on): every VAD segment is transcribed together with the turn so far,
and the turn's text replaces what the turn had — Whisper never hears half a sentence.
ASR_WAIT_MAX_S (limits `asr_wait_max_s`, 4 s): from the end of a phrase, the most the agent waits
for its words; then it says what it heard and what it still needs (`HearingLostFrame`).

After a barge-in the engine hears which sentences were played out (`SpokenTracker`), as on
the old voice path. Not yet: check-ins.
"""

from __future__ import annotations

import asyncio
import collections
import contextlib
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from agent.barge_in import overlap_decision
from loguru import logger
from pipecat.audio.turn.smart_turn.base_smart_turn import SmartTurnParams
from pipecat.audio.turn.smart_turn.local_smart_turn_v3 import LocalSmartTurnAnalyzerV3
from pipecat.audio.utils import pcm_to_wav
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    DataFrame,
    EndWorkerFrame,
    Frame,
    InterruptionFrame,
    LLMContextFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    SystemFrame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    TTSTextFrame,
    UserStoppedSpeakingFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.observers.user_bot_latency_observer import UserBotLatencyObserver
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregator,
    LLMUserAggregatorParams,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.settings import STTSettings, TTSSettings
from pipecat.services.stt_service import SegmentedSTTService
from pipecat.services.tts_service import TTSService
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.turns.types import ProcessFrameResult
from pipecat.turns.user_start.base_user_turn_start_strategy import BaseUserTurnStartStrategy
from pipecat.turns.user_stop.turn_analyzer_user_turn_stop_strategy import (
    TurnAnalyzerUserTurnStopStrategy,
)
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.utils.time import time_now_iso8601


class CallRecorder:
    """The call's audio, turn by turn, where the old voice path kept it: the caller's
    `turn_NN_user.wav` and the agent's `turn_NN_agent.wav` in `logs/sessions/<id>/`, with
    `manifest.jsonl` — so the archive plays a Pipecat call and the offline tools
    (`smart_turn_eval.py`) read it. The greeting is `turn_00_agent.wav`. Off with
    API_RECORD_AUDIO=0."""

    def __init__(self, session_id: str, enabled: bool | None = None, line: str = "browser") -> None:
        if enabled is None:
            enabled = os.environ.get("API_RECORD_AUDIO", "1") != "0"
        self.enabled = enabled
        self._sid = session_id
        # The whole caller side before VAD (call_audio.RawCallTrack) — what a noise filter
        # is measured on; the turn files below keep only what VAD let through.
        from .call_audio import RawCallTrack
        from .voice import _record_dir

        self.raw = RawCallTrack(_record_dir(session_id) if enabled else None, line)
        self._turn = 0
        self._caller = bytearray()
        self._caller_rate = 16000
        self._agent = bytearray()
        self._agent_rate = 22050
        self._cancelled = False

    def caller(self, wav: bytes) -> None:
        """One VAD segment (a WAV container) of the caller's speech."""
        if not self.enabled:
            return
        import io
        import wave

        try:
            with wave.open(io.BytesIO(wav)) as w:
                self._caller_rate = w.getframerate()
                self._caller += w.readframes(w.getnframes())
        except Exception:  # pragma: no cover - a recording never breaks a call
            logger.debug("caller segment not recorded", exc_info=True)

    def agent(self, pcm: bytes, rate: int) -> None:
        if self.enabled:
            self._agent_rate = rate
            self._agent += pcm

    def interrupted(self) -> None:
        self._cancelled = True

    def next_turn(self) -> None:
        """A reply starts: the previous agent audio and this turn's caller audio go to disk."""
        self._write_agent()
        self._turn += 1
        if self._caller:
            self._write(
                f"turn_{self._turn:02d}_user.wav", self._caller, self._caller_rate, "caller"
            )
        self._caller = bytearray()

    def close(self) -> None:
        self.raw.close()
        self._write_agent()
        if self._caller:  # the caller spoke after the last reply (a goodbye over the hang-up)
            self._turn += 1
            self._write(
                f"turn_{self._turn:02d}_user.wav", self._caller, self._caller_rate, "caller"
            )
            self._caller = bytearray()

    def _write_agent(self) -> None:
        if self._agent:
            extra = {"cancelled": True} if self._cancelled else {}
            self._write(
                f"turn_{self._turn:02d}_agent.wav", self._agent, self._agent_rate, "agent", **extra
            )
        self._agent = bytearray()
        self._cancelled = False

    def _write(self, name: str, pcm: bytearray, rate: int, side: str, **extra) -> None:
        if not self.enabled:
            return
        import wave

        from .voice import _manifest, _record_dir

        try:
            d = _record_dir(self._sid)
            d.mkdir(parents=True, exist_ok=True)
            with wave.open(str(d / name), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(bytes(pcm))
            _manifest(d, side, name, **extra)
        except Exception:  # pragma: no cover - a recording never breaks a call
            logger.warning(f"audio recording failed: {name}", exc_info=True)


@dataclass
class CallerClock:
    """When the caller began to speak in the turn now open (monotonic seconds) — shared by
    the STT, which sees the voice, and the engine processor, which judges whether the reply
    it still has to say is older than that turn (`EngineProcessor._stale_reply`)."""

    turn_speech_at: float | None = None
    # The caller is speaking, and pieces of theirs wait for or are in speech recognition:
    # their words may still come (`EngineProcessor._deliver_heard` waits for them).
    speaking: bool = False
    pending: int = 0
    # Is there a reply the caller has not heard a word of (`EngineProcessor.reply_unheard`)?
    # Their voice then only holds it; their new words replace it.
    reply_unheard: Callable[[], bool] = lambda: False
    # Pieces in a row that added no words, since the reply was last held.
    empty_pieces: int = 0

    @property
    def hearing(self) -> bool:
        return self.speaking or self.pending > 0

    def nothing_new(self) -> bool:
        """A piece added no words: may the held reply play? Not when the caller is already
        heard again — that piece decides. After a second empty piece it may all the same:
        a noise that keeps coming back is not the caller going on."""
        self.empty_pieces += 1
        return self.empty_pieces > 1 or not self.hearing


@dataclass
class ReplyTextFrame(LLMTextFrame):
    """Words of a reply, with the mark that it has been cut: an interruption overtakes text
    still queued before the TTS, and the stale words would be said after it."""

    cut: threading.Event | None = None

    @property
    def stale(self) -> bool:
        return self.cut is not None and self.cut.is_set()


@dataclass
class CallerWordsFrame(DataFrame):
    """What a transcript of the turn now open adds to what the engine has
    (`WholeTurnUserAggregator`): `new` words — a reply not yet heard is stale; none — the
    reply held while the piece was heard may play. `voice_end`: when the voice of the piece
    stopped (0 = said over the agent)."""

    new: bool = True
    voice_end: float = 0.0


@dataclass
class HeldWordsFrame(DataFrame):
    """Words the caller said wholly over the agent, kept until it finished and the caller
    did not go on (`EngineSTT`): the engine decides whether they are a turn.
    `asked`: the agent was asking a question while they were said."""

    text: str = ""
    asked: bool = False
    # „Taip" / „ne" to the yes/no question being asked: the rest of the reply is not said.
    answers: bool = False


@dataclass
class HearingLostFrame(DataFrame):
    """Speech recognition gave no words for what the caller said while they wait for the
    agent (`EngineSTT`): the engine processor says what it heard and what it still needs.
    `sent`: words of this turn had already gone to the aggregator; `prefix`: words kept over
    the agent that were to open the turn. The aggregator fills `heard` with the turn's words
    it still holds (they are taken out of the turn), or marks `answered` when they already
    went to the engine."""

    reason: str = ""
    sent: bool = False
    prefix: str = ""
    heard: str = ""
    answered: bool = False


@dataclass
class WholeTurnTextFrame(DataFrame):
    """Sent by the aggregator just before a turn whose words are only the new end of a turn
    the engine already read (`WholeTurnUserAggregator`): `sent` is the turn's text the engine
    had, `whole` the newest transcript of the whole turn, `tail` the words that go on. When
    the engine rewinds that reading, it reads `whole` in place of `sent` + `tail`."""

    sent: str = ""
    whole: str = ""
    tail: str = ""


class EngineSTT(SegmentedSTTService):
    """Our ASR on each VAD segment: Lithuanian domain prompt + the agent's last question
    as context, numbers normalised, noise dropped.

    Whole turn (ASR_WHOLE_TURN, default on): VAD ends a segment at a 0.2 s pause, so a
    sentence with a pause in it came as pieces ("Mano vardas yra" / "Tomas."), each heard
    without the rest — on 8 kHz phone audio that cost a third of the letters (noise bench,
    2026-11-13: CER 33 % → 23 %). Now a segment is transcribed with the turn so far, and its
    text replaces what the turn sent before (`WholeTurnUserAggregator`). Turn-taking does
    not change: VAD and Smart Turn see the same pauses, and only the last ASR call is waited
    for, as before. A segment said wholly over the agent (no barge-in) never joins a turn.

    Held words (Andrius 2026-11-16: what the caller says over the agent must not be lost):
    without barge-in the agent finishes its phrase, and a segment said wholly over it is
    kept — unless it is noise, our own words heard back or a backchannel
    (`overlap_decision`). When the agent stops: if the caller goes on within
    `HELD_WAIT_SECS`, the kept words open that turn; if not, they go to the engine as a
    `HeldWordsFrame`, which decides whether they are the caller's turn.

    No words in time (`asr_wait_max_s` from the end of the phrase, queueing included): the
    piece is traced (`asr_error`) and, when the caller now waits for the agent, a
    `HearingLostFrame` goes to the engine processor. While they go on speaking the piece
    stays in the turn's audio and is heard with the next one. A piece whose turn already has
    a later piece queued is not sent alone: the later request hears it too."""

    MAX_TURN_SECS = 30.0  # longer, and the turn starts afresh (its text is then appended)
    HELD_WAIT_SECS = 0.5  # after the agent stops: does the caller go on?
    UNFINISHED_WAIT_SECS = 1.5  # after „Nuo…": does the caller go on? (#73)
    # The caller goes on this soon after their turn ended, before the reply to it plays:
    # it is the same answer, heard as one turn (`_join_turn`).
    TURN_JOIN_SECS = 2.0
    # While a joined piece is being heard, the reply not yet begun waits this long after the
    # caller's last voice event (`PacedHoldGate.hold_new_reply`).
    JOIN_HOLD_SECS = 3.0

    def __init__(
        self,
        session,
        asr,
        recorder: CallRecorder,
        gate: PacedHoldGate | None = None,
        tracker: SpokenTracker | None = None,
        clock: CallerClock | None = None,
        vad_start_secs: float = 0.1,
        **kwargs,
    ) -> None:
        super().__init__(settings=STTSettings(model=None, language=None), **kwargs)
        self._session = session
        self._clock = clock or CallerClock()
        self._vad_start_secs = vad_start_secs
        self._asr = asr
        self._recorder = recorder
        self._gate = gate
        self._tracker = tracker
        self._held: list[str] = []
        self._held_asked = False
        self._held_task: asyncio.Task | None = None
        self._prefix = ""  # held words that open the turn `_prefix_turn`
        self._prefix_turn = -1
        self._started_over = False
        self._over_agent = False
        self._whole_turn = whole_turn_enabled()
        # Each queued segment's (turn, said wholly over the agent, VAD starts so far, seconds
        # of voice, goes on with a joined turn, when its voice stopped), in queue order: the
        # segment is transcribed later, by when the next turn may have begun.
        self._queued: collections.deque[tuple[int, bool, int, float, bool, float]] = (
            collections.deque()
        )
        self._vad_t0 = 0.0  # when the current VAD segment began
        self._turn_open = False  # the caller has spoken since the last turn ended
        self._turn_end_at = 0.0
        self._agent_since_end = True  # the agent has begun to speak since the turn ended
        self._turn_voiced = 0.0  # seconds of voice in `_turn_pcm`
        self._turn = 0  # moves on when the turn ends or the agent speaks
        self._turn_of_pcm = -1
        self._turn_pcm = bytearray()
        self._turn_rate = 0
        self._turn_start = 0.0
        self._turn_sent = 0  # transcripts of this turn the aggregator holds
        self._turn_kept = False  # an unfinished start is in `_turn_pcm`, not yet sent
        self._vad_starts = 0  # how many times the caller began to speak
        self._speaking = False  # between the caller's VAD start and stop
        self._joining = False  # the segment now spoken goes on with the turn just ended
        self._vad_stop_secs = 0.0  # the silence VAD waits for before it says the voice stopped
        self._piece_pending = False  # the segment in `run_stt` is still counted as pending
        self._hold_task: asyncio.Task | None = None  # keeps the hold on (`_hold_while_heard`)

    def can_generate_metrics(self) -> bool:
        return True

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        # Without barge-in a segment begun AND ended while the agent spoke is not heard: noise,
        # an „aha" or a word to someone in the room must not answer the next question (live
        # 2026-11-04). One still going on when the agent ends is the caller's answer.
        if isinstance(frame, (UserStoppedSpeakingFrame, BotStartedSpeakingFrame)):
            self._turn += 1
        if isinstance(frame, UserStoppedSpeakingFrame):
            self._turn_open = False
            self._turn_end_at = time.monotonic()
            self._agent_since_end = False
        if isinstance(frame, BotStartedSpeakingFrame):
            self._agent_since_end = True
            self._turn_open = False  # what the caller says next starts a turn of its own
        if isinstance(frame, BotStoppedSpeakingFrame):
            self._arm_held()
        joined = held_back = False
        if isinstance(frame, (VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame)):
            self._speaking = isinstance(frame, VADUserStartedSpeakingFrame)
            self._clock.speaking = self._speaking
        if isinstance(frame, VADUserStartedSpeakingFrame):
            self._vad_starts += 1
            self._vad_t0 = time.monotonic()
            joined = self._join_turn()
            if not joined and self._clock.reply_unheard() and not self._agent_busy():
                # Past the join window, or over a reply already being cut: a turn of its own,
                # and the reply not yet heard waits for its words all the same.
                held_back = True
                self._hold_reply()
            # Every piece of a joined turn goes on with it, not only the first.
            self._joining = joined or held_back or (self._joining and self._turn_open)
            if not self._turn_open and not joined:
                self._clock.turn_speech_at = self._vad_t0
            self._turn_open = True
        if self._gate is not None and isinstance(frame, VADUserStartedSpeakingFrame):
            # Going on with the turn whose reply has not begun is not speaking over the agent.
            self._started_over = self._gate.busy and not (joined or held_back)
            if self._held and not self._gate.busy:
                # The caller goes on after the agent: the kept words open this turn.
                self._cancel_held()
                self._prefix, self._prefix_turn = " ".join(self._held), self._turn
                self._held, self._held_asked = [], False
        if isinstance(frame, VADUserStoppedSpeakingFrame):
            self._over_agent = self._gate is not None and self._started_over and self._gate.busy
            now = time.monotonic()
            self._vad_stop_secs = frame.stop_secs
            voiced = now - self._vad_t0 + self._vad_start_secs
            self._queued.append(
                (self._turn, self._over_agent, self._vad_starts, voiced, self._joining, now)
            )
            self._clock.pending += 1
        if self._joining and isinstance(
            frame, (VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame)
        ):
            self._keep_holding()  # the caller is still going on with the joined turn
        await super().process_frame(frame, direction)

    def _join_turn(self) -> bool:
        """The caller begins again soon after their turn ended (`TURN_JOIN_SECS`), and the
        agent has not begun its reply: it is the same answer. The segment is heard together
        with that turn's audio and replaces its text (`WholeTurnUserAggregator` passes on
        only the new words); the engine drops the reply it had begun and reads the turn
        whole (`EngineProcessor._drop_if_stale`, `rewind_cut_turn`)."""
        if (
            not self._whole_turn
            or self._turn_open
            or self._agent_since_end
            or time.monotonic() - self._turn_end_at > self.TURN_JOIN_SECS
            or self._turn_of_pcm != self._turn - 1
            or not self._turn_sent
        ):
            return False
        self._turn_of_pcm = self._turn
        self._session.tracer.emit("turn_join", transport="pipecat")
        self._hold_reply()
        return True

    def _agent_busy(self) -> bool:
        return self._gate is not None and self._gate.busy

    def _hold_reply(self) -> None:
        """A joined piece is being heard: the reply to the turn so far must not begin to
        play — it is dropped once the whole turn is read, and what was heard of it would be
        said again in full."""
        if self._gate is None:
            return
        if not self._gate.holding:
            self._clock.empty_pieces = 0
        self._gate.hold_new_reply(self.JOIN_HOLD_SECS)
        if self._hold_task is None or self._hold_task.done():
            self._hold_task = asyncio.get_running_loop().create_task(self._hold_while_heard())

    async def _hold_while_heard(self) -> None:
        """The hold lasts for as long as the caller speaks or a piece of theirs is being
        recognised, however long that takes — but no longer than one turn may
        (`MAX_TURN_SECS`). It ends by itself `JOIN_HOLD_SECS` after that."""
        until = time.monotonic() + self.MAX_TURN_SECS
        while self._clock.hearing and self._gate.holding and time.monotonic() < until:
            self._gate.hold_new_reply(self.JOIN_HOLD_SECS)
            await asyncio.sleep(self.JOIN_HOLD_SECS / 4)

    def _keep_holding(self) -> None:
        if self._gate is not None and self._gate.holding:
            self._gate.hold_new_reply(self.JOIN_HOLD_SECS)

    def _release_reply(self) -> None:
        """The joined piece adds nothing to read: the reply to the turn is the right one and
        plays, unless the caller is already heard again."""
        self._piece_heard()
        if not self._clock.nothing_new():
            return
        self._joining = False
        if self._gate is not None:
            self._gate.release_hold()

    def _close_answer_turn(
        self, audio: bytes, start: float, voiced: float, stopped_at: float
    ) -> None:
        """A „taip" / „ne" taken over the agent ends a turn of its own, as Smart Turn would
        end it: its audio is the turn so far, and what the caller says next within
        `TURN_JOIN_SECS` is the same answer („Ne, Tomas." … „mano vardas."), not words kept
        over the reply and read as the answer to its question. When the caller already
        began again while the answer was transcribed, that segment joins it now — unless it
        is one more piece said wholly over the agent („mhm" over the question's tail)."""
        import io
        import wave

        try:
            with wave.open(io.BytesIO(audio)) as w:
                rate = w.getframerate()
                pcm = w.readframes(w.getnframes())
        except Exception:  # pragma: no cover - not a WAV: nothing to join to
            return
        pad = int(rate * self._trailing_silence_secs) * 2
        speech = pcm[: len(pcm) - pad] if pad and len(pcm) > pad else pcm
        self._turn_of_pcm, self._turn_rate = self._turn, rate
        self._turn_pcm = bytearray(speech)
        self._turn_start = start
        self._turn_sent = 1
        self._turn_kept = False
        self._turn_voiced = voiced
        self._turn += 1
        self._turn_open = False
        self._turn_end_at = stopped_at  # the join window counts from the end of the voice
        self._agent_since_end = False
        if self._queued:
            turn, over, starts, secs, _joined, stop = self._queued[0]
            if over:
                return  # said wholly over the agent: not the rest of the answer
            self._queued[0] = (self._turn, False, starts, secs, True, stop)
        elif not self._speaking:
            return
        # The caller is already going on: that segment is the rest of the answer. One still
        # being said is not over the agent: the agent ends its phrase now.
        self._turn_of_pcm = self._turn
        self._turn_open = True
        self._started_over = False
        self._joining = True
        self._session.tracer.emit("turn_join", transport="pipecat", after="answer")
        self._hold_reply()

    async def _goes_on(self, starts_at_stop: int) -> bool:
        """After an unfinished phrase: does the caller begin to speak again within
        `UNFINISHED_WAIT_SECS`? (Counted from the segment's VAD stop: they may already have.)"""
        deadline = time.monotonic() + self.UNFINISHED_WAIT_SECS
        while self._vad_starts <= starts_at_stop and time.monotonic() < deadline:
            await asyncio.sleep(0.05)
        return self._vad_starts > starts_at_stop

    def _hold(self, text: str) -> str:
        """Words said wholly over the agent: "held" when kept, "ignored" when not."""
        if self._tracker is None:
            return "ignored"
        asked = self._tracker.agent_asked()
        decision = overlap_decision(
            text, self._tracker.reply, asked, self._tracker.question_is_yes_no()
        )
        if decision != "yield":
            return "ignored"
        self._held.append(text)
        self._held_asked = self._held_asked or asked
        if self._gate is None or not self._gate.busy:  # the agent finished meanwhile
            self._arm_held()
        return "held"

    def _answers_over_agent(self, text: str) -> bool:
        """A clear „taip" / „ne" said over the agent while its yes/no question is open (asked
        and heard, or being said) is the answer — the caller should not have to say it
        again. Not when the agent's question has that word in it („…— taip?"): then it may
        be the agent heard back."""
        import re

        if self._tracker is None or not is_clear_yes_no(text):
            return False
        if not (self._tracker.agent_asked() and self._tracker.question_is_yes_no()):
            return False
        first = re.findall(r"[^\W\d_]+", text.lower())[0]
        question = re.findall(r"[^\W\d_]+", self._tracker.last_question().lower())
        return first not in question

    def _arm_held(self) -> None:
        if self._held and (self._held_task is None or self._held_task.done()):
            self._held_task = asyncio.get_running_loop().create_task(self._deliver_held())

    def _cancel_held(self) -> None:
        if self._held_task is not None and not self._held_task.done():
            self._held_task.cancel()
        self._held_task = None

    async def _deliver_held(self) -> None:
        await asyncio.sleep(self.HELD_WAIT_SECS)
        if not self._held or (self._gate is not None and self._gate.busy):
            return
        text, asked = " ".join(self._held), self._held_asked
        self._held, self._held_asked = [], False
        talking = self._speaking or any(not over for _t, over, *_r in self._queued)
        sent = self._turn_sent and self._turn_of_pcm == self._turn
        if talking and not sent:
            # The caller began a turn as the agent ended: the kept words open that turn, not
            # one of their own.
            self._prefix, self._prefix_turn = text, self._turn
            return
        await self.push_frame(HeldWordsFrame(text=text, asked=asked))

    def _with_the_turn(
        self, segment: bytes, turn: int, start: float, voiced: float = 0.0
    ) -> tuple[bytes, float, int, float]:
        """The segment joined to its turn so far: (audio for ASR, where the audio starts in
        the raw track, how many earlier transcripts of this turn it replaces, seconds of
        voice in that audio)."""
        import io
        import wave

        try:
            with wave.open(io.BytesIO(segment)) as w:
                rate = w.getframerate()
                pcm = w.readframes(w.getnframes())
        except Exception:  # pragma: no cover - not a WAV: heard alone
            return segment, start, 0, voiced
        pad = int(rate * self._trailing_silence_secs) * 2
        speech = pcm[: len(pcm) - pad] if pad and len(pcm) > pad else pcm
        too_long = (len(self._turn_pcm) + len(speech)) / 2 / rate > self.MAX_TURN_SECS
        # A turn whose earlier pieces were all noise starts over from this one; an unfinished
        # start kept back (`_turn_kept`) stays.
        started = self._turn_sent or self._turn_kept
        if turn != self._turn_of_pcm or rate != self._turn_rate or too_long or not started:
            self._turn_of_pcm, self._turn_rate = turn, rate
            self._turn_pcm = bytearray()
            self._turn_start = start
            self._turn_sent = 0
            self._turn_kept = False
            self._turn_voiced = 0.0
        self._turn_pcm += speech
        self._turn_voiced += voiced
        if self._turn_sent == 0 and not self._turn_kept:
            return segment, start, 0, voiced
        self._turn_kept = False
        audio = pcm_to_wav(bytes(self._turn_pcm) + bytes(pad), rate)
        return audio, self._turn_start, self._turn_sent, self._turn_voiced

    async def run_stt(self, audio: bytes):
        """`_hear` for one VAD segment; the caller's piece is no longer pending once its words
        are known."""
        self._piece_pending = True
        try:
            async for frame in self._hear(audio):
                self._piece_heard()
                yield frame
        finally:
            self._piece_heard()

    def _piece_heard(self) -> None:
        if self._piece_pending:
            self._piece_pending = False
            self._clock.pending = max(0, self._clock.pending - 1)

    async def _hear(self, audio: bytes):
        from adapters.asr.lt_text import (
            agent_phantom,
            is_asr_noise,
            is_prompt_echo,
            is_unfinished,
            normalize_lt_numbers,
        )

        await self.start_processing_metrics()
        turn, over_agent, starts_at_stop, voiced, joined, stopped_at = (
            self._queued.popleft()
            if self._queued
            else (self._turn, self._over_agent, self._vad_starts, 0.0, False, time.monotonic())
        )
        self._recorder.caller(audio)
        segment_end = self._recorder.raw.t
        start = max(segment_end - _wav_secs(audio), 0.0)
        replaces = 0
        if self._whole_turn and not (over_agent and not barge_in_enabled()):
            audio, start, replaces, voiced = self._with_the_turn(audio, turn, start, voiced)
            if self._superseded(turn):
                # A later piece of this turn is already queued: its request hears this one too.
                self._turn_kept = True
                await self.stop_processing_metrics()
                self._session.tracer.emit("asr_skipped", transport="pipecat", replaces=replaces)
                self._recorder.raw.mark("asr", start=round(start, 3), end=segment_end, skipped=True)
                return
        t0 = time.perf_counter()
        queue_ms = round((time.monotonic() - stopped_at) * 1000)
        context = self._session.asr_context()
        attempts: list[dict] = []
        try:
            raw = await self._transcribe(audio, context, stopped_at, attempts)
        except Exception as exc:
            await self.stop_processing_metrics()
            lost = self._lost(
                exc, attempts, turn=turn, over_agent=over_agent, joined=joined, queue_ms=queue_ms
            )
            self._recorder.raw.mark(
                "asr", start=round(start, 3), end=segment_end, error=lost.reason or "lost"
            )
            if lost.reason:
                yield lost
            return
        await self.stop_processing_metrics()
        text = normalize_lt_numbers(raw or "")
        dropped = not text or is_asr_noise(text)
        # Whisper copying its prompt (the agent's question) on noise is not the caller.
        echo = not dropped and is_prompt_echo(text, context)
        dropped = dropped or echo
        # The agent's own text, or more words than the voice could carry: not the caller.
        agent = self._tracker.agent_texts() if self._tracker is not None else []
        phantom = "" if dropped else agent_phantom(text, agent, voiced)
        dropped = dropped or bool(phantom)
        taken_over_agent = False
        if not dropped and over_agent and not barge_in_enabled():
            taken_over_agent = self._answers_over_agent(text)
            verdict = "taken" if taken_over_agent else self._hold(text)
            self._session.tracer.emit(
                "barge_in", verdict=verdict, transcript=text, transport="pipecat"
            )
            dropped = not taken_over_agent
        self._session.tracer.emit(
            "asr",
            raw=raw,
            transcript=text,
            ms=round((time.perf_counter() - t0) * 1000),
            dropped=dropped,
            context=context or "",
            transport="pipecat",
            replaces=replaces,
            echo=echo,
            phantom=phantom,
            voiced=round(voiced, 2),
            queue_ms=queue_ms,
            **_attempt_fields(attempts),
        )
        # Where in call_caller_raw.wav this audio lies (its end ≈ when VAD handed it over).
        self._recorder.raw.mark(
            "asr",
            start=round(start, 3),
            end=segment_end,
            transcript=text,
            dropped=dropped,
            over_agent=over_agent,
            replaces=replaces,
            echo=echo,
            phantom=phantom,
        )
        if dropped:
            if joined and not taken_over_agent:
                self._release_reply()  # nothing to add: the reply to the turn plays
            return
        if taken_over_agent:
            # „Taip" to the open yes/no question: the agent ends its phrase, the rest of the
            # reply is not said, and the engine takes the words as the answer.
            if self._whole_turn:
                self._close_answer_turn(audio, start, voiced, stopped_at)
            if self._gate is not None:
                await self._gate.finish_phrase()
            await self.push_frame(HeldWordsFrame(text=text, asked=True, answers=True))
            return
        if (
            self._whole_turn
            and turn == self._turn_of_pcm
            and is_unfinished(text)
            and await self._goes_on(starts_at_stop)
        ):
            # „Nuo…" / „Mano vardas…" and the caller goes on: no transcript yet — Smart Turn
            # waits for one, so the turn stays open, and the next piece is heard with this one
            # (#73, live 2026-11-18). Silent instead: the words go out as they are.
            self._turn_kept = True
            self._session.tracer.emit("asr_unfinished", transcript=text, transport="pipecat")
            return
        if self._whole_turn and turn == self._turn_of_pcm:
            self._turn_sent = 1  # the aggregator now holds one transcript for the turn
        if self._prefix and turn == self._prefix_turn:
            # Words held over the agent open the turn (each whole-turn text carries them).
            text = f"{self._prefix} {text}"
            if not self._whole_turn:
                self._prefix = ""
        # Late: the turn this segment belongs to ended while it was transcribed (with its
        # earlier words, or with none when Pipecat gave up waiting), and the agent has not
        # begun its reply — the words still belong to that turn.
        late = turn < self._turn and not self._agent_since_end
        yield TranscriptionFrame(
            text,
            self._user_id,
            time_now_iso8601(),
            result={
                "replaces": replaces,
                "late": late,
                "voice_end": 0.0 if over_agent else stopped_at - self._vad_stop_secs,
            },
        )

    def _superseded(self, turn: int) -> bool:
        """A later piece of the same turn is already queued, not said over the agent: one
        request for the two. Not when the two would pass `MAX_TURN_SECS`: the turn then
        starts afresh with the later piece, and this one's audio would go with it."""
        if not self._queued or self._turn_of_pcm != turn:
            return False
        next_turn, next_over, _starts, next_voiced, *_rest = self._queued[0]
        if next_turn != turn or next_over:
            return False
        held = len(self._turn_pcm) / 2 / self._turn_rate
        return held + next_voiced + 1.0 <= self.MAX_TURN_SECS

    async def _transcribe(self, audio: bytes, context: str, stopped_at: float, attempts: list):
        """The ASR call within what is left of `asr_wait_max_s` since the phrase ended, and
        never less than one request (`asr_attempt_timeout_s`): a piece that waited behind a
        slow one is still asked about. An adapter that keeps to the budget itself
        (`honours_budget`) is also cut off a moment after it, should its connection hang; its
        late result is dropped."""
        import functools

        from agent.contract import limits

        left = float(limits.get("asr_wait_max_s")) - (time.monotonic() - stopped_at)
        budget = max(left, float(limits.get("asr_attempt_timeout_s")))
        call = functools.partial(
            self._asr.transcribe,
            audio,
            language="lt",
            context=context,
            budget_s=budget,
            attempts=attempts,
        )
        guard = budget + 1.0 if getattr(self._asr, "honours_budget", False) else None
        return await asyncio.wait_for(asyncio.to_thread(call), guard)

    def _lost(
        self,
        exc: Exception,
        attempts: list,
        *,
        turn: int,
        over_agent: bool,
        joined: bool,
        queue_ms: int,
    ) -> HearingLostFrame:
        """No words for this piece. What happens next depends on the caller: still speaking —
        the audio stays in the turn and the next piece hears it; said wholly over the agent —
        nothing (the agent is speaking anyway); a joined piece — the reply to the turn plays;
        waiting for the agent — a `HearingLostFrame` (its `reason` empty in every other case)."""
        reason = getattr(exc, "reason", None) or (
            "timeout" if isinstance(exc, TimeoutError) else type(exc).__name__
        )
        attempts = list(getattr(exc, "attempts", None) or attempts)
        more = self._speaking or any(not over for _t, over, *_r in self._queued)
        in_turn = self._whole_turn and turn == self._turn_of_pcm
        frame = HearingLostFrame()
        if over_agent and not barge_in_enabled():
            action = "over_agent"
        elif more:
            action = "kept" if in_turn else "more_coming"
            if in_turn:
                self._turn_kept = True
        elif joined:
            action = "reply_plays"
            self._release_reply()
        else:
            action = "said"
            frame = HearingLostFrame(reason=reason, sent=bool(in_turn and self._turn_sent))
            if self._prefix and turn == self._prefix_turn:
                frame.prefix, self._prefix = self._prefix, ""
            if in_turn:
                # The turn starts afresh: what the caller says again is not heard twice.
                self._turn_pcm = bytearray()
                self._turn_sent, self._turn_kept = 0, False
                self._turn_voiced = 0.0
                self._turn_of_pcm = -1
        self._session.tracer.emit(
            "asr_error",
            reason=reason,
            action=action,
            queue_ms=queue_ms,
            transport="pipecat",
            **_attempt_fields(attempts, always=True),
        )
        logger.warning(f"ASR lost a piece ({reason}, {action}): {attempts}")
        return frame


def _attempt_fields(attempts: list, always: bool = False) -> dict:
    """The ASR requests behind one transcript, for the trace: how many, how long they waited
    in all, and each one in full when any failed."""
    if not attempts and not always:
        return {}
    waited = sum(a.get("wait_ms", 0) for a in attempts)
    fields: dict = {"tries": len(attempts), "wait_ms": waited}
    if always or any(a.get("status") not in (200, "local") for a in attempts):
        fields["attempts"] = attempts
        fields["codes"] = [a.get("status") for a in attempts]
    return fields


class WholeTurnUserAggregator(LLMUserAggregator):
    """Pipecat's user aggregator, where a transcript of the whole turn so far replaces the
    turn's earlier ones (`EngineSTT`, ASR_WHOLE_TURN) instead of being added after them.
    Pipecat builds its own in `LLMContextAggregatorPair`; `build_call` swaps the class."""

    _sent = ""  # the whole text of the turn the engine already has
    _whole = ""  # the newest whole-turn text whose new end the aggregation holds

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        if isinstance(frame, HearingLostFrame):
            # The rest of the turn was lost: its words still held here are taken out — the
            # engine processor says them back, and they open the caller's next turn.
            held = self.aggregation_string().strip()
            if held:
                self._aggregation = []
                self._whole = ""
                frame.heard = held
            elif frame.sent:
                frame.answered = True  # the turn's words already went to the engine
            else:
                frame.heard = frame.prefix
        if isinstance(frame, HeldWordsFrame) and frame.answers:
            # A „taip" taken over the agent went to the engine as it was: what the caller
            # says on with it is heard together with it, and only the new words go on.
            self._sent = frame.text
        await super().process_frame(frame, direction)

    async def _handle_transcription(self, frame: TranscriptionFrame):
        replaces = frame.result.get("replaces", 0) if isinstance(frame.result, dict) else 0
        if replaces and frame.text.strip() and self._sent:
            # The turn's earlier words already went to the engine, so this whole-turn text is
            # them again plus what came after: only the new end goes on, measured against all
            # the engine has of the turn — every time, also when the end is already held
            # here. Appended whole, the old words are read twice (#83, #135).
            whole = frame.text
            tail = new_tail(self._sent, whole)
            if not tail:
                # Nothing past what the engine has: an end held here stays as it is, and the
                # reply to the turn is the right one.
                await self.push_frame(CallerWordsFrame(new=False))
                return
            if self._aggregation:
                del self._aggregation[-min(replaces, len(self._aggregation)) :]
            self._whole = whole
            frame.text = tail
        elif frame.text.strip():
            if replaces and self._aggregation:
                del self._aggregation[-min(replaces, len(self._aggregation)) :]
            self._whole = ""  # no turn already read: the aggregation is no end of one
        await super()._handle_transcription(frame)
        if frame.text.strip():
            result = frame.result if isinstance(frame.result, dict) else {}
            await self.push_frame(CallerWordsFrame(voice_end=result.get("voice_end", 0.0)))
        late = isinstance(frame.result, dict) and frame.result.get("late")
        in_turn = getattr(self._user_turn_controller, "_user_turn", True)
        if late and not in_turn:
            # The rest of a turn that already went, and the caller is silent: it goes to
            # the engine now, not as the opening of their next answer. The engine drops the
            # reply it had begun, if not yet heard, and reads the turn whole.
            await self._push_aggregation()

    async def _push_aggregation(self, *, run_llm: bool = True) -> str:
        whole, self._whole = self._whole, ""
        if whole and run_llm and self._aggregation:
            tail = self.aggregation_string()
            await self.push_frame(WholeTurnTextFrame(sent=self._sent, whole=whole, tail=tail))
        sent = await super()._push_aggregation(run_llm=run_llm)
        if sent:
            # The turn's whole text, not only its new end: the next whole-turn text is
            # measured against all of it.
            self._sent = whole or sent
        return sent


def _words_of(text: str) -> list[str]:
    import re

    return re.findall(r"\w+", text.lower())


def new_tail(sent: str, whole: str) -> str:
    """What `whole` (a fresh transcript of the turn) says beyond `sent` (what already went).

    The two transcripts of the same audio differ in places („Ei, na, dabar esu…" / „E, na
    dabar su…"), so the cut is where the last words both share end; with nothing shared,
    after as many words as were sent. A long number not heard before is new wherever it stands
    (`_number_not_sent`). When all that was sent is a hesitation („Hmm."),
    whatever follows it is new, not the sound heard as a word. A number is one word however it
    is written („49,98" / „keturiasdešimt devynis devyniasdešimt aštuonis")."""
    import difflib
    import re

    sent_spans = list(re.finditer(r"\w+", sent))
    old_keyed = _number_keys(sent_spans)
    old = [key for key, _ in old_keyed]
    spans = list(re.finditer(r"\w+", whole))
    keyed = _number_keys(spans)
    new = [key for key, _ in keyed]
    if not new:
        return ""
    matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
    # A word of the tail that happens to repeat a sent one („…skambinu. Dėl Žeimių…") is not
    # where the sent part ends: only matches that start within the sent length count.
    blocks = [b for b in matcher.get_matching_blocks() if b.size and b.b <= len(old) + 1]
    if blocks:
        # The sent words after the last shared one were heard differently this time
        # („iš kurios skambinate" / „iš kurio skambinu"): as many words of the new text.
        last = blocks[-1]
        cut = last.b + last.size + (len(old) - last.a - last.size)
        if last.a + last.size == len(old) and old[-1] == "#":
            # The sent words end on a number the new text goes on with word for word
            # („860" → „860 12345"): its continuation is new.
            on = _number_goes_on(sent_spans, old_keyed[-1][1], spans, keyed[cut - 1][1])
            if on is not None:
                return whole[spans[on].start() :].strip()
    elif all(_is_hesitation(word) for word in old):
        cut = next((i for i, word in enumerate(new) if not _is_hesitation(word)), len(new))
    else:
        cut = len(old)
    if cut >= len(new):
        return _number_not_sent(sent, whole)
    # Cut the original text before its cut-th word, keeping its punctuation and case.
    return whole[spans[keyed[cut][1]].start() :].strip()


# Digits in a row that are a number told to us (a phone, a customer code), not a house or a day.
_TOLD_NUMBER_DIGITS = 5
_YEAR, _MONTH, _DAY = r"20\d\d", r"(?:0?[1-9]|1[0-2])", r"(?:0?[1-9]|[12]\d|3[01])"
# Not inside a longer number: „8600 2026 12 28" is a number told in groups.
_DATE = rf"(?<!\d)(?<!\d[ -])(?:{_YEAR}[ -]{_MONTH}[ -]{_DAY}|{_DAY}[ -]{_MONTH}[ -]{_YEAR})(?!\d)"


def _number_not_sent(sent: str, whole: str) -> str:
    """„068321001" for the words first heard as „Aš toniu, ta 0 šiandien": the number was not in
    them, so it is new. Nothing when what was sent has a number of its own, in digits or in
    words: then it is the same one heard again. A date („2026-12-28") is not such a number."""
    import re

    # The dates are blanked in place, so a position in `undated` is the same one in `whole`.
    undated = re.sub(_DATE, lambda m: "." * len(m.group()), whole)
    runs = re.finditer(r"\d(?:[ -]?\d)*", undated)
    told = max(runs, key=lambda m: len(m.group()), default=None)
    if told is None or len(re.sub(r"\D", "", told.group())) < _TOLD_NUMBER_DIGITS:
        return ""
    sent_numbers = [w for w in _words_of(sent) if _is_number_word(w)]
    size = sum(len(w) if w.isdigit() else 1 for w in sent_numbers)
    return "" if size > 2 else whole[told.start() :].strip()


def _is_hesitation(word: str) -> bool:
    """„Hmm", „mmm", „eee", „nu": a sound before the answer, however long it is drawn."""
    import re

    from agent.contract.locale import vocab

    short = re.sub(r"(.)\1+", r"\1", word)
    return short in vocab("hesitation_words")


_NUMBER_STEM = None


def _is_number_word(word: str) -> bool:
    """Digits, or a Lithuanian number word in any case form („devynius", „penkiolikos")."""
    global _NUMBER_STEM
    import re

    from adapters.asr.lt_text import _ALL_NUMBER_WORDS

    if word.isdigit() or word in _ALL_NUMBER_WORDS:
        return True
    if _NUMBER_STEM is None:
        _NUMBER_STEM = re.compile(
            r"(vien|dv|tri|ketur|penk|šeš|septyn|aštuon|devyn)(i|o|a|ą|u|ų|ie|iem|iom|ias|ius|"
            r"ių|is|ys|os|ioms|iems|iose)|\w*(dešimt|šimt|olik|ylik)\w{0,4}"
        )
    return bool(_NUMBER_STEM.fullmatch(word))


def _number_goes_on(old_spans: list, old_at: int, new_spans: list, new_at: int) -> int | None:
    """Where the new number run goes on past the sent one, when it repeats it word for word
    and has more; None otherwise (the same number written another way, or said again, is
    not more)."""

    def run(spans: list, at: int) -> list[str]:
        words = []
        for m in spans[at:]:
            word = m.group().lower()
            if not _is_number_word(word):
                break
            words.append(word)
        return words

    sent_run, new_run = run(old_spans, old_at), run(new_spans, new_at)
    if len(new_run) <= len(sent_run) or new_run[: len(sent_run)] != sent_run:
        return None
    more = new_run[len(sent_run) :]
    if len(more) % len(sent_run) == 0 and more == sent_run * (len(more) // len(sent_run)):
        return None  # the same number heard twice („15." / „15.15."), not a continuation
    return new_at + len(sent_run)


def _number_keys(spans: list) -> list[tuple[str, int]]:
    """Each word's comparison key with the index of its first span; a run of number words
    and digits is one key."""
    keys: list[tuple[str, int]] = []
    for i, m in enumerate(spans):
        word = m.group().lower()
        if _is_number_word(word):
            if keys and keys[-1][0] == "#":
                continue
            keys.append(("#", i))
        else:
            keys.append((word, i))
    return keys


def read_whole_turn(before: str, text: str, whole: WholeTurnTextFrame) -> tuple[str, str]:
    """`before` (the rewound reading) and `text` (the new turn), with the turn's sent words at
    the end of `before` and its new end at the end of `text` replaced by its whole newest
    transcript. Unchanged when either is not where it should be."""
    sent, tail = whole.sent.strip(), whole.tail.strip()
    before, text = before.strip(), text.strip()
    if not sent or not tail or not before.endswith(sent) or not text.endswith(tail):
        return before, text
    return before[: -len(sent)].strip(), f"{text[: -len(tail)].strip()} {whole.whole}".strip()


def join_heard(heard: str, text: str) -> str:
    """Words heard before the rest was lost, and what the caller says after „Pasakykite tik
    pabaigą": the end alone goes after them; the whole said again from its start replaces
    them."""
    import difflib

    old, new = _words_of(heard), _words_of(text)
    if not old:
        return text
    if not new:
        return heard
    matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
    shared = sum(b.size for b in matcher.get_matching_blocks() if b.size and b.b < len(old) + 2)
    if new[0] == old[0] and 2 * shared >= len(old):
        return text
    return f"{heard} {text}"


def whole_turn_enabled() -> bool:
    """ASR_WHOLE_TURN (default on): each segment heard with the turn so far."""
    return os.environ.get("ASR_WHOLE_TURN", "on").lower() in ("on", "1", "true")


class EnginePiperTTS(TTSService):
    """Piper with our Lithuanian phonemizer and recipe, phrase by phrase as PCM."""

    def __init__(self, session, provider, recorder: CallRecorder, **kwargs) -> None:
        super().__init__(
            push_start_frame=True,
            push_stop_frames=True,
            settings=TTSSettings(model=None, voice=None, language=None),
            **kwargs,
        )
        self._session = session
        self._provider = provider
        self._recorder = recorder

    def can_generate_metrics(self) -> bool:
        return True

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        if isinstance(frame, ReplyTextFrame) and frame.stale:
            return
        await super().process_frame(frame, direction)

    async def run_tts(self, text: str, context_id: str):
        from agent.voice_pipeline import speech_text

        await self.start_tts_usage_metrics(text)
        t0 = time.perf_counter()
        # The spoken form („Tilžės g. 60-3" → „Tilžės gatvė 60, butas 3"), as the prewarmed
        # cache holds it — the dashboard and traces keep the written form.
        pieces = self._provider.stream_pcm(speech_text(text))
        first = await asyncio.to_thread(next, pieces, None)
        first_ms = round((time.perf_counter() - t0) * 1000)
        if first is None:
            await self.stop_ttfb_metrics()
            return
        sample_rate = first[1]
        size = len(first[0])
        self._recorder.agent(first[0], sample_rate)

        async def phrases():
            nonlocal size
            yield first[0]
            while (piece := await asyncio.to_thread(next, pieces, None)) is not None:
                size += len(piece[0])
                self._recorder.agent(piece[0], sample_rate)
                yield piece[0]

        async for frame in self._stream_audio_frames_from_iterator(
            phrases(), in_sample_rate=sample_rate, context_id=context_id
        ):
            await self.stop_ttfb_metrics()
            yield frame
        # `ms` = the first phrase (what the caller waits for); `all_ms` = the sentence
        self._session.tracer.emit(
            "tts",
            ms=first_ms,
            all_ms=round((time.perf_counter() - t0) * 1000),
            chars=len(text),
            bytes=size,
        )


class PacedHoldGate(FrameProcessor):
    """Between the TTS and the audio output: the agent's audio goes out at speaking pace
    (a quarter second ahead of the speaker, not the whole reply at once), so the agent can
    stop at the end of its current phrase and go on from there (PERZIURA §6 I-3).

    open       audio flows at speaking pace
    finishing  the caller spoke: the current phrase plays out up to its pause (the recipe's
               silence after a comma or a full stop), at most `barge_finish_max_ms`
    held       nothing more goes out; `release()` goes on from here, `drop()` (or a barge-in
               interruption) throws the rest away
    """

    CHUNK_S = 0.04
    LEAD_S = 0.25
    SILENT_RMS = 60.0

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._queue: collections.deque = collections.deque()
        self._wake = asyncio.Event()
        self._state = "open"
        self._deadline = 0.0
        self._out_until = 0.0  # when the audio already handed to the output ends
        self._pump = None
        self._context: str | None = None  # the TTS context of the reply coming through
        self._out_context: str | None = None  # the TTS context of the audio going out
        self.context_started_at = 0.0  # when audio of a new TTS context began to go out
        self._discarded: set[str] = set()  # TTS contexts of stale replies (`drop_reply`)
        self._hold_until = 0.0  # a reply not yet begun waits until then (`hold_new_reply`)
        self._floor_until = 0.0  # and until then, held or not (`no_reply_before`)

    @property
    def busy(self) -> bool:
        """The agent is speaking, or holds speech it may still say. A reply held back while
        the caller goes on with their turn (`hold_new_reply`) is not speech: the agent is
        silent, and what the caller says meanwhile is not said over it."""
        now = time.monotonic()
        if self._state != "open" or now < self._out_until:
            return True
        return bool(self._queue) and not self._held_back(self._queue[0], now)

    def _held_back(self, frame, now: float) -> bool:
        """Audio of a reply that has not begun, while the hold or the floor lasts."""
        ctx = getattr(frame, "context_id", None)
        return now < max(self._hold_until, self._floor_until) and ctx != self._out_context

    def finish_then_hold(self) -> None:
        from agent.contract import limits

        if self._state == "open" and self.busy:
            self._state = "finishing"
            self._deadline = time.monotonic() + limits.get("barge_finish_max_ms") / 1000
            self._wake.set()

    def release(self) -> None:
        self._state = "open"
        self._wake.set()

    async def finish_phrase(self) -> None:
        """Let the phrase playing now end at its pause (`finish_then_hold`) and wait for it,
        at most `barge_finish_max_ms` and a little. With nothing left queued, the phrase
        is the audio already out: it ends when that has played."""
        from agent.contract import limits

        self.finish_then_hold()
        deadline = time.monotonic() + limits.get("barge_finish_max_ms") / 1000 + 0.3
        while self._state == "finishing" and time.monotonic() < deadline:
            if not self._queue and time.monotonic() >= self._out_until:
                return
            await asyncio.sleep(0.02)

    @property
    def holding(self) -> bool:
        return self._hold_until > time.monotonic()

    def hold_new_reply(self, secs: float) -> None:
        """The caller goes on with the turn just ended: audio of a reply that has not begun
        to play waits (at most `secs` from now) — it is most likely stale, and once heard it
        cannot be taken back. Audio already playing goes on. `release_hold` ends the wait."""
        self._hold_until = time.monotonic() + secs
        self._wake.set()

    def no_reply_before(self, at: float) -> None:
        """A reply that has not begun does not begin before `at`: the caller has just said
        something and may go on. `release_hold` does not lift it."""
        self._floor_until = at
        self._wake.set()

    def release_hold(self) -> None:
        if self._hold_until:
            self._hold_until = 0.0
            self._wake.set()

    def drop(self) -> None:
        self._queue.clear()
        self._state = "open"
        self._out_until = time.monotonic()

    def drop_reply(self) -> None:
        """A stale reply (`EngineProcessor`): what it still has queued goes, and so does
        what the TTS has yet to make of it — its audio and text are told by their TTS
        context. The next reply has a context of its own and plays as usual."""
        if self._context is not None:
            self._discarded.add(self._context)
        for frame in self._queue:
            ctx = getattr(frame, "context_id", None)
            if ctx is not None:
                self._discarded.add(ctx)
        self.drop()

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, InterruptionFrame):
            self.drop()
            await self.push_frame(frame, direction)
            return
        if direction != FrameDirection.DOWNSTREAM or isinstance(frame, SystemFrame):
            await self.push_frame(frame, direction)
            return
        ctx = getattr(frame, "context_id", None)
        if ctx is not None and ctx in self._discarded:
            return  # a stale reply's audio or text, still coming from the TTS
        if isinstance(frame, (TTSAudioRawFrame, TTSTextFrame)) and ctx is not None:
            self._context = ctx
        if isinstance(frame, TTSAudioRawFrame):
            self._enqueue_audio(frame)
        elif self._queue:
            self._queue.append(frame)  # keeps its place behind the audio (TTSTextFrame timing)
        else:
            await self.push_frame(frame, direction)
            return
        if self._pump is None:
            self._pump = self.create_task(self._run())
        self._wake.set()

    def _enqueue_audio(self, frame: TTSAudioRawFrame) -> None:
        step = int(frame.sample_rate * self.CHUNK_S) * 2 * frame.num_channels
        audio = frame.audio
        for i in range(0, len(audio), step):
            self._queue.append(
                TTSAudioRawFrame(
                    audio[i : i + step],
                    frame.sample_rate,
                    frame.num_channels,
                    context_id=getattr(frame, "context_id", None),
                )
            )

    def _silent(self, frame: TTSAudioRawFrame) -> bool:
        import numpy as np

        pcm = np.frombuffer(frame.audio, dtype=np.int16)
        if pcm.size == 0:
            return True
        return float(np.sqrt(np.mean(pcm.astype(np.float32) ** 2))) < self.SILENT_RMS

    async def _run(self) -> None:
        while True:
            if not self._queue or self._state == "held":
                self._wake.clear()
                await self._wake.wait()
                continue
            frame = self._queue[0]
            if isinstance(frame, TTSAudioRawFrame):
                now = time.monotonic()
                if self._state == "finishing" and (self._silent(frame) or now >= self._deadline):
                    self._state = "held"  # the phrase is over: the agent stops here
                    continue
                if self._held_back(frame, now):
                    # A reply not yet begun, while the caller goes on with their turn.
                    self._wake.clear()
                    with contextlib.suppress(asyncio.TimeoutError):
                        until = max(self._hold_until, self._floor_until)
                        await asyncio.wait_for(self._wake.wait(), until - now)
                    continue
                lead = self._out_until - now
                if lead > self.LEAD_S:
                    self._wake.clear()
                    with contextlib.suppress(asyncio.TimeoutError):
                        await asyncio.wait_for(self._wake.wait(), lead - self.LEAD_S)
                    continue
                self._queue.popleft()
                ctx = getattr(frame, "context_id", None)
                if ctx is not None and ctx != self._out_context:
                    self._out_context = ctx
                    self.context_started_at = now
                duration = len(frame.audio) / (2 * frame.num_channels * frame.sample_rate)
                self._out_until = max(self._out_until, now) + duration
                await self.push_frame(frame)
            else:
                self._queue.popleft()
                await self.push_frame(frame)


def reply_floor_secs() -> float:
    """The least time from the end of the caller's voice to the agent's (`limits.yaml`)."""
    from agent.contract import limits

    return float(limits.get("voice_reply_floor_s") or 0)


def vad_params(phone: bool = False) -> VADParams:
    """Silero VAD for the caller's line.

    The voice must last `start_secs` with both Silero confidence and the smoothed loudness
    over their thresholds. The loudness is a 400 ms window, so it climbs for ~160 ms after a
    word begins: with Pipecat's 0.2 s / 0.6 a 0.2 s „taip“ never started a segment.
    Confidence stays at Pipecat's 0.7: it is what tells a voice from room noise.

    The phone line has its own start thresholds (VAD_PHONE_START_SECS / VAD_PHONE_MIN_VOLUME):
    without the browser's level control a short „taip" is ~4× quieter (RMS ~800 vs ~3600),
    and at 0.4 its loudness reached the threshold one frame too late."""
    if phone:
        start = os.environ.get("VAD_PHONE_START_SECS", "0.1")
        volume = os.environ.get("VAD_PHONE_MIN_VOLUME", "0.3")
    else:
        start = os.environ.get("VAD_START_SECS", "0.1")
        volume = os.environ.get("VAD_MIN_VOLUME", "0.4")
    return VADParams(
        start_secs=float(start),
        stop_secs=float(os.environ.get("VAD_STOP_SECS", "0.2")),
        min_volume=float(volume),
    )


def is_yes_no_question(question: str) -> bool:
    """A question that „taip" / „ne" answers: it, or one of its clauses, opens with „Ar …"
    („Atsiprašau, noriu įsitikinti — ar užregistruoti …?"), or it ends „…, taip?"."""
    import re

    q = re.split(r"(?<=[.!?])\s+", " ".join(question.lower().split()))[-1]
    clauses = [c.strip() for c in re.split(r"\s[—–-]\s|[,:;]\s", q) if c.strip()]
    # „… — ar banku, ar grynais?" offers a choice: not answered by „taip".
    asking = [c for c in clauses if c.startswith("ar ")]
    return len(asking) == 1 or bool(re.search(r"(?:[,—–-]\s*)taip\s*\?$", q))


_YES_NO_FIRST = frozenset(["taip", "ne", "jo", "nea"])


def is_clear_yes_no(text: str) -> bool:
    """A plain „taip" / „ne" answer: at most three words, the first of them yes or no
    („Taip, būtent.", „Ne.", „Jo, teisingai")."""
    import re

    words = re.findall(r"[^\W\d_]+", text.lower())
    return 0 < len(words) <= 3 and words[0] in _YES_NO_FIRST


def barge_in_enabled() -> bool:
    """`BARGE_IN=1` lets the caller interrupt the agent; off (the demo) it always finishes."""
    from agent.contract import limits

    return bool(limits.get("barge_in_enabled"))


class FinishThenDecideUserTurnStartStrategy(BaseUserTurnStartStrategy):
    """Who takes the turn when the caller speaks (PERZIURA §6 I-3).

    The agent is silent: the caller's voice starts the turn at once (VAD).
    The agent is speaking: it finishes its phrase and holds (`PacedHoldGate`); once the
    caller's words are transcribed, `agent.barge_in.overlap_decision` decides: an answer, a
    question, a halt -> the caller's turn (and the D1 report of what they heard); a
    backchannel, our own echo, nothing readable -> the agent goes on from where it stopped.
    No words within `barge_wait_transcript_ms` after the caller stops -> it goes on too.
    A reply not yet heard is on its way: the turn starts, but the voice alone does not cut
    the reply (`_start_turn`)."""

    def __init__(
        self,
        gate: PacedHoldGate,
        tracker: SpokenTracker,
        session,
        clock: CallerClock | None = None,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._clock = clock or CallerClock()
        self._gate = gate
        self._tracker = tracker
        self._session = session
        self._pending = False
        self._timer = None

    async def process_frame(self, frame: Frame) -> ProcessFrameResult:
        if not barge_in_enabled():
            return await self._without_barge_in(frame)
        if isinstance(frame, VADUserStartedSpeakingFrame):
            if self._gate.busy:
                self._pending = True
                self._cancel_timer()
                self._gate.finish_then_hold()
                return ProcessFrameResult.CONTINUE
            await self._start_turn()
            return ProcessFrameResult.STOP
        if isinstance(frame, VADUserStoppedSpeakingFrame) and self._pending:
            self._cancel_timer()
            self._timer = asyncio.create_task(self._give_up())
        elif isinstance(frame, TranscriptionFrame) and self._pending:
            self._pending = False
            self._cancel_timer()
            asked = self._tracker.agent_asked()
            decision = overlap_decision(
                frame.text, self._tracker.reply, asked, self._tracker.question_is_yes_no()
            )
            self._session.tracer.emit(
                "barge_in",
                verdict=decision,
                transcript=frame.text,
                asked=asked,
                transport="pipecat",
            )
            if decision == "yield":
                self._gate.drop()
                await self.trigger_user_turn_started()
                return ProcessFrameResult.STOP
            self._gate.release()
        return ProcessFrameResult.CONTINUE

    async def _start_turn(self) -> None:
        """The voice starts the turn. A reply the caller has not heard a word of is not cut by
        it: the sound may carry no new words, and nothing would then make the reply again.
        The STT holds it; new words drop it (`CallerWordsFrame`)."""
        if self._clock.reply_unheard():
            await self.trigger_user_turn_started(enable_interruptions=False)
        else:
            await self.trigger_user_turn_started()

    async def _without_barge_in(self, frame: Frame) -> ProcessFrameResult:
        """The demo mode: the agent never stops. A voice over it waits for its words — the
        STT drops a segment said wholly over the agent, so words that do arrive are a turn."""
        if isinstance(frame, VADUserStartedSpeakingFrame):
            if self._gate.busy:
                self._pending = True
                return ProcessFrameResult.CONTINUE
            self._pending = False
            await self._start_turn()
            return ProcessFrameResult.STOP
        if isinstance(frame, TranscriptionFrame) and self._pending:
            self._pending = False
            await self.trigger_user_turn_started()
            return ProcessFrameResult.STOP
        return ProcessFrameResult.CONTINUE

    async def _give_up(self) -> None:
        from agent.contract import limits

        await asyncio.sleep(limits.get("barge_wait_transcript_ms") / 1000)
        if self._pending:  # the caller made a sound, not words
            self._pending = False
            self._session.tracer.emit(
                "barge_in", verdict="continue", transcript="", transport="pipecat"
            )
            self._gate.release()

    def _cancel_timer(self) -> None:
        if self._timer is not None and not self._timer.done():
            self._timer.cancel()
        self._timer = None


class StandaloneTurns:
    """Turn bookkeeping when nothing else owns the session (`pipecat_bot.py`)."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()

    @contextlib.asynccontextmanager
    async def turn(self):
        async with self._lock:
            yield

    def locked(self):
        """Write between turns (the delivery report) without counting a turn."""
        return self._lock

    async def call_ended(self) -> None:
        return None


class DashboardTurns:
    """Turn bookkeeping for a dashboard session: the session lock, activity for the idle
    sweep, `turn_start` for the brain panel, the same `turn_summary` as every other turn."""

    def __init__(self, ms, manager, session_id: str) -> None:
        self._ms = ms
        self._manager = manager
        self._sid = session_id

    @contextlib.asynccontextmanager
    async def turn(self):
        from .sessions import build_turn_summary

        ms, hub = self._ms, self._manager.hub
        async with ms.lock:
            ms.last_activity = time.monotonic()
            mark = hub.mark(self._sid)
            ms.session.tracer.emit("turn_start", transport="pipecat")
            t0 = time.perf_counter()
            try:
                yield
            finally:
                wall_ms = int((time.perf_counter() - t0) * 1000)
                ms.turn_count += 1
                ms.last_activity = time.monotonic()
                summary = build_turn_summary(hub.events_since(self._sid, mark), wall_ms)
                ms.session.tracer.emit("turn_summary", **summary)

    def locked(self):
        """Write between turns (the delivery report) without counting a turn."""
        return self._ms.lock

    async def call_ended(self) -> None:
        self._ms.session.tracer.emit("call_ended", transport="pipecat")


class SpokenTracker(FrameProcessor):
    """After the audio output: which sentences of the current reply the caller actually
    heard. A TTS service without word timestamps queues each sentence's `TTSTextFrame`
    behind that sentence's audio, so it passes here once the sentence has been played
    out — the Pipecat twin of the old voice path's “played N chunks” count (D1)."""

    RECENT_REPLIES = 2  # the agent texts a transcript is checked against (`agent_phantom`)

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.reply = ""
        self.spoken: list[str] = []
        self._recent: collections.deque[str] = collections.deque(maxlen=self.RECENT_REPLIES)

    def start(self) -> None:
        if self.reply.strip():
            self._recent.append(self.reply)
        self.reply = ""
        self.spoken = []

    def agent_texts(self) -> list[str]:
        """The agent's recent replies, the current one included: what Whisper may write out
        again as the caller's words."""
        return [*self._recent, *([self.reply] if self.reply.strip() else [])]

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSTextFrame) and frame.text.strip():
            self.spoken.append(frame.text.strip())
        await self.push_frame(frame, direction)

    def agent_asked(self) -> bool:
        """Has the agent asked a question in this reply - one already played out, or the
        sentence playing now? Then any words from the caller are an answer."""
        import re

        if any("?" in sentence for sentence in self.spoken):
            return True
        current = re.split(r"(?<=[.!?])\s+", self.unheard(), maxsplit=1)[0]
        return current.rstrip().endswith("?")

    def question_is_yes_no(self) -> bool:
        """A Lithuanian yes/no question opens with „Ar …" — „taip", „mhm" answer it; an open
        one („Kuo galiu padėti?", „Koks jūsų vardas?") is not answered by a backchannel."""
        import re

        sentences = [*self.spoken, *re.split(r"(?<=[.!?])\s+", self.unheard())]
        questions = [s for s in sentences if s.rstrip().endswith("?")]
        if not questions:
            return True
        return is_yes_no_question(questions[-1])

    def last_question(self) -> str:
        """The reply's last question as the caller would need it again: its question
        sentence, with the sentence before it when the question alone is too short to stand
        („Išgirdau — Tomas. Ar teisingai?"). '' when the reply asks nothing."""
        import re

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", self.reply.strip()) if s.strip()]
        for i in range(len(sentences) - 1, -1, -1):
            if sentences[i].endswith("?"):
                if len(sentences[i].split()) < 4 and i > 0:
                    return f"{sentences[i - 1]} {sentences[i]}"
                return sentences[i]
        return ""

    def unheard(self) -> str:
        """The part of the reply after the sentences played out ('' = heard it all).
        Whitespace is compared folded: the TTS aggregator joins tokens its own way."""
        reply = " ".join(self.reply.split())
        pos = 0
        for sentence in self.spoken:
            sentence = " ".join(sentence.split())
            at = reply.find(sentence, pos)
            if at < 0:
                break
            pos = at + len(sentence)
        return reply[pos:].strip()


class EngineProcessor(FrameProcessor):
    """Stands where an LLM service would: the user's finished turn in, the engine's
    reply out as LLM text frames (the TTS splits it into sentences).

    On an interruption the reply's remaining words are no longer spoken, but the engine's
    turn still runs to its end (it closes the LLM stream itself on `request_cancel`): an
    abandoned turn would leave the graph's last step unsaved. Then the engine is told
    what the caller actually heard (`apply_delivery`), as on the old voice path."""

    def __init__(
        self,
        session,
        turns,
        tracker: SpokenTracker,
        recorder: CallRecorder | None = None,
        gate: PacedHoldGate | None = None,
        clock: CallerClock | None = None,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._session = session
        self._turns = turns
        self._clock = clock or CallerClock()
        self._clock.reply_unheard = self.reply_unheard
        # When the running reply's audio began to play (None: not yet) — `_stale_reply`.
        self._reply_audio_at: float | None = None
        self._reply_begun_at = 0.0  # when the running reply began
        self._reply_cut = False  # the running reply has been cut (reported once)
        self._tracker = tracker
        self._recorder = recorder or CallRecorder("", enabled=False)
        self._gate = gate
        self._task = None
        self._delivery_task = None
        self._between_task = None  # telemetry re-check and analyst after a reply
        # (task, words) of a reply queued behind another whose engine turn has not begun:
        # a turn that comes meanwhile is read together with it (`_start_reply`).
        self._waiting: tuple | None = None
        self._superseded: set = set()  # waiting replies whose words went to a later one
        self._carry: str | None = None  # words a superseded reply had rewound
        self._stop = threading.Event()
        self._checkin_task = None
        self._hangup_task = None
        # The goodbye going out is the silence one — the engine's guess, not the caller's (#82).
        self._silence_goodbye = False
        self._checked_in = False
        # The running reply was cut before the caller heard a word of it: their next words
        # are the rest of the same utterance (`AgentSession.rewind_cut_turn`).
        self._cut_unheard = False
        # The „neskubėkite, aš čia" of this turn's silence has been said (`_checkin`).
        self._held = False
        # The yes/no question has been said again after a silence (`_checkin`).
        self._repeated = False
        # Pieces lost to speech recognition in a row (`HearingLostFrame`), each one's number
        # (`_lost_seq`: a newer loss or the caller's words make an older one's speech moot),
        # the words heard before the rest was lost, and the task that will say it.
        self._lost = 0
        self._lost_seq = 0
        self._lost_task = None
        self._heard_part = ""
        self._heard_task = None
        # The next turn is only the new end of a turn already read (`WholeTurnTextFrame`).
        self._whole_text: WholeTurnTextFrame | None = None

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, BotStartedSpeakingFrame) and self._reply_audio_at is None:
            self._reply_audio_at = time.monotonic()
        if isinstance(frame, BotStoppedSpeakingFrame):
            self._arm_checkin()
        elif isinstance(frame, (BotStartedSpeakingFrame, LLMContextFrame, InterruptionFrame)):
            await self._disarm_checkin()
        if isinstance(frame, WholeTurnTextFrame):
            self._whole_text = frame
            return
        if isinstance(frame, CallerWordsFrame):
            if not frame.new:
                if self._clock.nothing_new():
                    self._gate_may_play()
                return
            self._clock.empty_pieces = 0
            if self._gate is not None and frame.voice_end:
                self._gate.no_reply_before(frame.voice_end + reply_floor_secs())
            if self.reply_unheard() and not self._session.is_complete:
                await self._drop_if_stale()
            return
        if isinstance(frame, LLMContextFrame):
            whole, self._whole_text = self._whole_text, None
            text = _last_user_text(frame.context)
            if text:
                text = await self._heard_again(text)
                await self._reopen_if_still_here(text)
            if text and not self._session.is_complete:  # after the goodbye: no more turns
                await self._drop_if_stale()
                self._release_hold()
                self._start_reply(text, whole)
            elif text:
                self._release_hold()  # the goodbye held while they spoke plays
        elif isinstance(frame, HeldWordsFrame):
            # Words said over the agent, the caller silent since: the engine decides.
            from agent.barge_in import held_words_count

            taken = held_words_count(frame.text, frame.asked)
            if taken:
                frame.text = await self._heard_again(frame.text)
            if not taken and await self._reopen_if_still_here(frame.text):
                taken = True  # over the silence goodbye: any real words are a turn (#82)
            self._session.tracer.emit(
                "held_words",
                transcript=frame.text,
                asked=frame.asked,
                taken=taken,
                transport="pipecat",
            )
            if taken and not self._session.is_complete:
                await self._disarm_checkin()
                if frame.answers:
                    await self._cut_for_answer()
                else:
                    await self._drop_if_stale()
                    self._release_hold()
                self._start_reply(frame.text)
        elif isinstance(frame, HearingLostFrame):
            await self._hearing_lost(frame)
        elif isinstance(frame, InterruptionFrame):
            self._cut_reply("interrupted")
            await self.push_frame(frame, direction)
        else:
            await self.push_frame(frame, direction)

    async def _hearing_lost(self, frame: HearingLostFrame) -> None:
        """Speech recognition lost what the caller said while they wait (T38). The agent says
        what it heard and what it still needs (`_say_lost`), never silence; after
        `asr_lost_max` such losses in a row it ends the call honestly."""
        if self._session.is_complete:
            return
        if frame.answered:
            # The turn's first words already went to the engine: its reply answers them.
            self._session.tracer.emit("asr_lost", action="answered", transport="pipecat")
            return
        if frame.heard.strip():
            heard = frame.heard.strip()
            self._heard_part = join_heard(self._heard_part, heard) if self._heard_part else heard
        self._lost += 1
        self._lost_seq += 1
        self._lost_task = self.create_task(self._say_lost(self._lost_seq, self._lost))

    async def _say_lost(self, seq: int, count: int) -> None:
        from agent.contract import limits
        from agent.contract.locale import phrase

        # Not over the agent's own words: a reply being worked out or played goes first.
        running = self._task
        if running is not None and not running.done():
            # Waited for, not awaited: a reply that failed or was stopped does not stop this.
            await asyncio.wait({running})
        while self._gate is not None and self._gate.busy:
            await asyncio.sleep(0.05)
        if seq != self._lost_seq or self._session.is_complete:
            return  # the caller has been heard since, or lost again: that one speaks
        await self._disarm_checkin()
        if count > int(limits.get("asr_lost_max")):
            # Between turns, under the turn lock: a turn the caller began meanwhile either runs
            # first (and makes this loss moot) or finds the call ended.
            async with self._turns.locked():
                if seq != self._lost_seq or self._session.is_complete:
                    return
                heard, self._heard_part = self._heard_part, ""
                text = await asyncio.to_thread(self._session.close_on_lost_hearing, heard)
            await self._cancel_heard()
            await self._speak(text)
            self._hangup_task = self.create_task(self._hang_up())
            return
        question = self._tracker.last_question()
        if self._heard_part:
            text = phrase("identification.asr_heard_part", heard=self._heard_part)
        elif question:
            key = "identification.asr_lost" if count == 1 else "identification.asr_lost_again"
            text = phrase(key, question=question)
        else:
            text = phrase("identification.asr_lost_no_question")
        self._session.tracer.emit(
            "asr_lost", action="said", text=text, count=count, transport="pipecat"
        )
        await self._speak(text)
        if self._heard_part:
            await self._cancel_heard()
            self._heard_task = self.create_task(self._deliver_heard())

    async def _speak(self, text: str) -> None:
        """Words of the agent's own between replies (a check-in, a hearing loss): the reply
        tracker keeps the question the caller still owes an answer to."""
        await self.push_frame(LLMFullResponseStartFrame())
        await self.push_frame(LLMTextFrame(text))
        await self.push_frame(LLMFullResponseEndFrame())

    async def _deliver_heard(self) -> None:
        """The words heard before the rest was lost wait `asr_heard_part_wait_s` after the
        agent said them back; the caller silent, they go to the engine as they are."""
        from agent.contract import limits

        started = time.monotonic()
        while self._gate is not None and not self._gate.busy and time.monotonic() - started < 3:
            await asyncio.sleep(0.05)  # the words said back are still being synthesized
        while self._gate is not None and self._gate.busy:
            await asyncio.sleep(0.05)
        # Silence counts, not time: while the caller speaks or a piece of theirs is still
        # being recognised, the rest may be on its way.
        wait = float(limits.get("asr_heard_part_wait_s"))
        quiet_since = until = time.monotonic()
        until += wait + EngineSTT.MAX_TURN_SECS  # never held for longer than one turn
        while time.monotonic() - quiet_since < wait and time.monotonic() < until:
            if self._clock.hearing:
                quiet_since = time.monotonic()
            await asyncio.sleep(0.05)
        heard, self._heard_part = self._heard_part, ""
        if not heard or self._session.is_complete:
            return
        self._session.tracer.emit("asr_lost", action="heard_part_alone", transport="pipecat")
        self._lost = 0
        self._lost_seq += 1
        await self._disarm_checkin()
        self._start_reply(heard)

    async def _cancel_heard(self) -> None:
        task, self._heard_task = self._heard_task, None
        if task is not None and not task.done() and task is not asyncio.current_task():
            await self.cancel_task(task)

    async def _heard_again(self, text: str) -> str:
        """The caller is heard: losses are over, and words heard before a loss open the turn."""
        self._lost = 0
        self._lost_seq += 1
        heard, self._heard_part = self._heard_part, ""
        await self._cancel_heard()
        return join_heard(heard, text) if heard else text

    def _cut_reply(self, event: str) -> None:
        """The running reply stops where the caller is: the engine's turn (if still running)
        is cancelled, and once it drains the engine hears what was played out. Nothing of it
        heard → the caller's next words are the rest of the same utterance (rewind)."""
        if self._reply_cut:
            return  # already cut and reported
        self._reply_cut = True
        running = self._task is not None and not self._task.done()
        if not self._tracker.spoken and (running or self._tracker.unheard()):
            self._cut_unheard = True
        if running or self._tracker.unheard():
            # The moment of the cut: with the next `user_turn` it measures what it costs
            # before the new turn starts.
            self._session.tracer.emit(
                event,
                running=running,
                heard=len(self._tracker.spoken),
                transport="pipecat",
            )
        self._stop.set()  # the running reply (if any) stops speaking
        if running:
            self._session.request_cancel()
        if self._delivery_task is None or self._delivery_task.done():
            self._delivery_task = self.create_task(self._report_delivery(self._task))

    def reply_unheard(self) -> bool:
        """A reply is on its way and the caller has not heard a word of it: the engine works
        on it, its turn waits to begin, or its audio has not begun to play."""
        if self._waiting is not None and not self._waiting[0].done():
            return True
        if self._reply_cut or self._task is None or self._reply_audio_at is not None:
            return False
        if self._gate is not None and self._gate.context_started_at >= self._reply_begun_at > 0:
            return False
        return not self._task.done() or bool(self._tracker.unheard())

    def _stale_reply(self) -> bool:
        """Is the reply still to be said older than the caller's turn now in? It is when its
        audio has not begun, or began only after the caller had started this turn: they never
        reacted to it, and the turn now in already says more than it answered."""
        if self._reply_cut or self._task is None:
            return False
        if not self._tracker.reply.strip():
            # The engine is still working it out: nothing of it can have been heard.
            return not self._task.done()
        if not self._tracker.unheard():
            return False
        audio_at = self._reply_audio_at
        if audio_at is None and self._gate is not None:
            # Its audio followed the previous one without a pause: no BotStartedSpeaking.
            if self._gate.context_started_at >= self._reply_begun_at > 0:
                audio_at = self._gate.context_started_at
        if audio_at is None:
            return True
        started = self._clock.turn_speech_at
        return started is not None and started < audio_at

    async def _drop_if_stale(self) -> None:
        """A new caller turn while the previous reply is stale: that reply is not said — the
        interruption goes down the pipeline (the TTS drops its text, the gate and the output
        its audio, and audio the TTS still hands over is told by its context) — and the
        engine re-reads both turns as one when nothing of it was heard (`rewind_cut_turn`).
        One answer, one reply. Down only: an interruption back through this processor would
        cut the new reply."""
        if not self._stale_reply():
            return
        self._cut_reply("stale_reply")
        if self._gate is not None:
            self._gate.drop_reply()
        await self.push_frame(InterruptionFrame(), FrameDirection.DOWNSTREAM)

    def _start_reply(self, text: str, whole: WholeTurnTextFrame | None = None) -> None:
        """Queue the reply to a caller turn. A reply still waiting for its turn to begin (the
        one before it, or its delivery report, not yet done) has had no engine turn and no
        audio: the new words go with its words as one turn, and it gives way — otherwise
        two replies answer one answer („Ne, Tomas." taken over the agent, then „mano
        vardas." before its reply even began)."""
        waiting = self._waiting
        if waiting is not None and not waiting[0].done():
            self._superseded.add(waiting[0])
            text = f"{waiting[1]} {text}"
            self._session.tracer.emit("reply_merged", text=text[:160], transport="pipecat")
        task = self.create_task(self._reply(text, self._task, whole))
        self._waiting = (task, text)
        self._task = task

    def _release_hold(self) -> None:
        """A turn is in and the stale reply (if any) dropped: the reply to it may play.
        Not after a „taip" taken over the agent: the caller may still be going on with it
        (`EngineSTT._close_answer_turn`). Nor when they are already heard again: what that
        piece adds decides (`CallerClock.nothing_new`)."""
        if not self._clock.hearing:
            self._gate_may_play()

    def _gate_may_play(self) -> None:
        if self._gate is not None:
            self._gate.release_hold()

    async def _cut_for_answer(self) -> None:
        """„Taip" / „ne" to the question being asked: the rest of the reply is not said, the
        engine hears what was played out — and the answer is not the rest of an utterance,
        so nothing is rewound."""
        self._cut_reply("answered_over_agent")
        self._cut_unheard = False
        if self._gate is not None:
            self._gate.drop_reply()
        await self.push_frame(InterruptionFrame(), FrameDirection.DOWNSTREAM)

    async def say(self, text: str) -> None:
        """Speak text the engine already produced (the greeting)."""
        self._reply_audio_at = None
        self._reply_begun_at = time.monotonic()
        self._reply_cut = False
        self._tracker.start()
        self._tracker.reply = text
        await self.push_frame(LLMFullResponseStartFrame())
        await self.push_frame(LLMTextFrame(text))
        await self.push_frame(LLMFullResponseEndFrame())

    # The agent accompanies the caller through a task (G3, as the old voice path): after it
    # stops speaking, if the caller stays silent past `voice_checkin_after_s` while the engine
    # waits for them, it speaks first — „Kaip sekasi — ar pavyksta?". Once per turn.
    def _arm_checkin(self) -> None:
        if self._checked_in or os.getenv("VOICE_CHECKIN", "on").lower() != "on":
            return
        if self._heard_part:  # the words said back wait for the rest (`_deliver_heard`)
            return
        if self._task is None:  # not after the greeting — only once the caller has a task
            return
        if self._checkin_task is None or self._checkin_task.done():
            self._checkin_task = self.create_task(self._checkin())

    async def _disarm_checkin(self) -> None:
        if self._checkin_task is not None and not self._checkin_task.done():
            await self.cancel_task(self._checkin_task)
        self._checkin_task = None

    async def _checkin(self) -> None:
        from agent.contract import limits
        from agent.contract.locale import phrase

        # The closing question („Ar dar kuo galiu padėti?") waits for an answer; none within
        # closing_silence_s → the polite goodbye and the line goes down (Andrius 2026-10-20).
        if self._session.awaiting_closing_answer():
            await asyncio.sleep(float(limits.get("closing_silence_s")))
            if self._session.is_complete or not self._session.awaiting_closing_answer():
                return
            self._checked_in = True
            self._silence_goodbye = True
            text = await asyncio.to_thread(self._session.close_on_silence)
            await self.push_frame(LLMFullResponseStartFrame())
            await self.push_frame(LLMTextFrame(text))
            await self.push_frame(LLMFullResponseEndFrame())
            # Its own task: the goodbye starting to play disarms (cancels) this check-in task.
            self._hangup_task = self.create_task(self._hang_up())
            return
        # After a task („įkiškite laidą") the caller needs time; after a question, silence
        # more likely means they did not hear it (F4).
        asked = self._tracker.reply.rstrip().endswith("?") and not self._held
        question = self._tracker.last_question() if asked and not self._repeated else ""
        if question and is_yes_no_question(question):
            # Silence after a yes/no question: most likely the „taip" got lost on the line —
            # the same question once more, not „Ar mane girdite?". The next silence gets
            # the usual check-in.
            await asyncio.sleep(float(limits.get("voice_repeat_yes_no_s")))
            if self._session.is_complete or not self._session.awaiting_caller():
                return
            self._repeated = True
            self._session.tracer.emit("checkin", text=question, transport="pipecat", repeat=True)
            await self.push_frame(LLMFullResponseStartFrame())
            await self.push_frame(LLMTextFrame(question))
            await self.push_frame(LLMFullResponseEndFrame())
            return
        delay = (
            limits.get("voice_checkin_question_s") if asked else limits.get("voice_checkin_after_s")
        )
        hold = float(limits.get("voice_hold_after_s") or 0)
        if not asked and 0 < hold < float(delay):
            if not self._held:
                # First a short „neskubėkite, aš čia" — 35 s of silence sounds like a dropped
                # line. Speaking ends this task; the next one waits the rest (2026-11-11).
                await asyncio.sleep(hold)
                if self._session.is_complete or not self._session.awaiting_caller():
                    return
                self._held = True
                text = phrase("identification.hold_on")
                self._session.tracer.emit("checkin", text=text, transport="pipecat", hold=True)
                await self.push_frame(LLMFullResponseStartFrame())
                await self.push_frame(LLMTextFrame(text))
                await self.push_frame(LLMFullResponseEndFrame())
                return
            delay = float(delay) - hold
        await asyncio.sleep(float(delay))
        if self._session.is_complete or not self._session.awaiting_caller():
            return
        self._checked_in = True
        text = phrase("identification.checkin_question" if asked else "identification.checkin")
        self._session.tracer.emit("checkin", text=text, transport="pipecat")
        await self.push_frame(LLMFullResponseStartFrame())
        await self.push_frame(LLMTextFrame(text))
        await self.push_frame(LLMFullResponseEndFrame())

    async def _reopen_if_still_here(self, text: str) -> bool:
        """Words while the SILENCE goodbye plays or waits to hang up: the caller is still there —
        the line stays up and the call goes on (#82). Not after a real ending (their own
        goodbye, a registered ticket): those are the caller's, and the line goes down."""
        from agent.barge_in import held_words_count
        from agent.perceive.detectors import detect_farewell

        pending = self._hangup_task is not None and not self._hangup_task.done()
        if not (self._silence_goodbye and pending and self._session.is_complete):
            return False
        if not held_words_count(text, True) or detect_farewell(text):
            return False  # „mhm", „ačiū, viso gero" — the goodbye stands
        await self.cancel_task(self._hangup_task)
        self._hangup_task = None
        self._silence_goodbye = False
        await asyncio.to_thread(self._session.reopen_after_silence_goodbye)
        return True

    async def _hang_up(self) -> None:
        """The goodbye plays out, a short pause, then the line goes down — the call does not
        end on the agent's last syllable (Andrius 2026-10-20)."""
        from agent.contract import limits

        await self._turns.call_ended()
        if self._gate is not None:
            started = time.monotonic()
            while not self._gate.busy and (self._gate.holding or time.monotonic() - started < 3):
                await asyncio.sleep(0.05)  # the goodbye is still being synthesized, or held
            while self._gate.busy:
                await asyncio.sleep(0.1)
        await asyncio.sleep(float(limits.get("goodbye_hangup_after_s")))
        await self.push_frame(EndWorkerFrame())

    async def _report_delivery(self, reply_task) -> None:
        """After an interruption — mid-turn or while the finished reply was still
        playing — tell the engine which sentences the caller heard."""
        if reply_task is not None and not reply_task.done():
            await reply_task  # the engine's turn drains first
        tail = self._tracker.unheard()
        if not tail:
            return
        self._recorder.interrupted()
        heard = list(self._tracker.spoken)
        async with self._turns.locked():
            await asyncio.to_thread(self._session.apply_delivery, [*heard, tail], len(heard))

    async def _reply(self, text: str, previous, whole: WholeTurnTextFrame | None = None) -> None:
        for task in (previous, self._delivery_task):
            if task is not None and not task.done():
                await task  # one reply at a time; the last delivery report lands first
        # Words read before this turn's own: those a superseded reply passed on, and the
        # turn rewound under this one.
        prefix = [self._carry] if self._carry else []
        self._carry = None
        if self._cut_unheard:
            self._cut_unheard = False
            before = await asyncio.to_thread(self._session.rewind_cut_turn)
            if before:
                prefix.append(before)
        me = asyncio.current_task()
        if self._waiting is not None and self._waiting[0] is me:
            self._waiting = None
        if me in self._superseded:
            # Its words are read with the reply after it (`_start_reply`), and so is
            # what it had taken on.
            self._superseded.discard(me)
            self._carry = " ".join(prefix) or None
            return
        if prefix and whole is not None:
            # The rewound turn ends with what the engine had of this one, and the new end is
            # its rest: the newest transcript of the whole turn reads in place of both (#135).
            before, text = read_whole_turn(" ".join(prefix), text, whole)
            prefix = [before] if before else []
        if prefix:
            text = f"{' '.join(prefix)} {text}"
        stop = self._stop = threading.Event()
        self._checked_in = False
        self._held = False
        self._repeated = False
        self._reply_audio_at = None
        self._reply_begun_at = time.monotonic()
        self._reply_cut = False
        self._tracker.start()
        self._recorder.next_turn()
        async with self._turns.turn():
            if self._session.is_complete:
                return  # the call ended while this turn waited (`close_on_lost_hearing`)
            tokens = lambda: self._session.handle_turn_stream(text)  # noqa: E731
            await self.push_frame(LLMFullResponseStartFrame())
            await self.start_ttfb_metrics()
            try:
                async for token in _in_one_thread(tokens):
                    self._tracker.reply += token
                    if not stop.is_set():
                        await self.stop_ttfb_metrics()
                        await self.push_frame(ReplyTextFrame(token, cut=stop))
            finally:
                await self.push_frame(LLMFullResponseEndFrame())
        if self._session.is_complete:
            await self._hang_up()
            return
        # Between turns, as the voice transport does: fresh telemetry, the analyst. Its own
        # task: the next reply does not wait for it (an analyst read can take seconds). Its
        # results reach the turn after it lands, through the session's inbox.
        if self._between_task is None or self._between_task.done():
            self._between_task = self.create_task(asyncio.to_thread(self._between_turns))

    def _between_turns(self) -> None:
        try:
            self._session.refresh_telemetry_next()
            self._session.analyst_next()
        except Exception:  # pragma: no cover - background best-effort
            logger.exception("between-turn work failed")


async def _in_one_thread(make_tokens):
    """The engine's token stream, run start to end in ONE thread.

    The session's turn opens a ContextVar scope (`AgentSession._observing`: LLM stats, the
    conversation's LLM budget) and closes it when the stream ends. Pulled token by token
    through `asyncio.to_thread`, every step ran in a fresh copy of the context, the close
    failed (`ValueError: token created in a different Context`) and the reply task died at
    every turn's end — no hang-up after the goodbye, no between-turn analyst or telemetry
    (live 2026-10-20, F3). The old voice path consumed the stream in one thread too."""
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()
    end = object()

    def run() -> None:
        try:
            for token in make_tokens():
                loop.call_soon_threadsafe(queue.put_nowait, token)
        except BaseException as exc:  # handed to the awaiting side
            loop.call_soon_threadsafe(queue.put_nowait, exc)
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, end)

    threading.Thread(target=run, name="engine-turn", daemon=True).start()
    while (item := await queue.get()) is not end:
        if isinstance(item, BaseException):
            raise item
        yield item


def _wav_secs(wav: bytes) -> float:
    """Length of a WAV segment in seconds (0 when it cannot be read)."""
    import io
    import wave

    try:
        with wave.open(io.BytesIO(wav)) as w:
            return w.getnframes() / w.getframerate()
    except Exception:
        return 0.0


def phone_line_enabled() -> bool:
    """PHONE_LINE=on: the caller's audio through an 8 kHz G.711 line (call_audio)."""
    return os.environ.get("PHONE_LINE", "off").lower() in ("on", "1", "true")


def _last_user_text(context: LLMContext) -> str:
    """The caller's words that this context asks a reply to: its newest message, when that
    is the caller's. A context ending in anything else (a note Pipecat adds for a turn
    with no words) asks nothing — taking the caller's last words from further back would
    answer them a second time."""
    messages = context.get_messages()
    if not messages or messages[-1].get("role") != "user":
        return ""
    content = messages[-1].get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict)).strip()
    return ""


def build_call(connection, session, asr, tts_provider, turns, greeting: str | None):
    """The pipeline for one call; returns its worker and the call's audio recorder (close it
    when the call ends). `greeting=None` asks the engine for one when the browser connects;
    a string is spoken as is (the dashboard made it)."""
    from .call_audio import PHONE_RATE, CallerTap, PhoneLineFilter

    phone = phone_line_enabled()
    transport = SmallWebRTCTransport(
        webrtc_connection=connection,
        params=TransportParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            # A phone call's input is 8 kHz: run it so, the transport resamples (no delay).
            audio_in_sample_rate=PHONE_RATE if phone else None,
            audio_in_filter=PhoneLineFilter() if phone else None,
        ),
    )
    tracker = SpokenTracker()
    gate = PacedHoldGate()
    recorder = CallRecorder(session.session_id, line="phone" if phone else "browser")
    clock = CallerClock()
    engine = EngineProcessor(session, turns, tracker, recorder, gate, clock)
    vad = vad_params(phone)
    user_params = LLMUserAggregatorParams(
        vad_analyzer=SileroVADAnalyzer(params=vad),
        # A turn with no words (noise, or a piece that added none to the joined turn) is
        # not answered: the engine has nothing new to read.
        empty_user_turn=None,
        user_turn_strategies=UserTurnStrategies(
            start=[FinishThenDecideUserTurnStartStrategy(gate, tracker, session, clock)],
            stop=[
                TurnAnalyzerUserTurnStopStrategy(
                    turn_analyzer=LocalSmartTurnAnalyzerV3(
                        params=SmartTurnParams(
                            stop_secs=float(os.environ.get("SMART_TURN_STOP_SECS", "1.2"))
                        )
                    )
                )
            ],
        ),
    )
    user_agg, assistant_agg = LLMContextAggregatorPair(LLMContext(), user_params=user_params)
    user_agg.__class__ = WholeTurnUserAggregator  # same object, the turn's text revisable
    pipeline = Pipeline(
        [
            transport.input(),
            CallerTap(recorder.raw),
            EngineSTT(session, asr, recorder, gate, tracker, clock, vad.start_secs),
            user_agg,
            engine,
            EnginePiperTTS(session, tts_provider, recorder),
            gate,
            transport.output(),
            tracker,
            assistant_agg,
        ]
    )

    latency = UserBotLatencyObserver()

    @latency.event_handler("on_latency_breakdown")
    async def _on_breakdown(_observer, breakdown):
        parts = {c.key: round(c.duration_secs * 1000) for c in breakdown.contributions}
        total_ms = round(breakdown.total_secs * 1000)
        session.tracer.emit(
            "pipecat_latency",
            total_ms=total_ms,
            user_turn_ms=round((breakdown.user_turn_secs or 0) * 1000),
            parts=parts,
            # After a barge-in the observer loses the turn start and measures from the call's
            # first request (G19: 19.8 s, 56 s, 97 s) — kept in the trace, left out of reports.
            suspect="first_request" in parts or "transcription" not in parts or total_ms > 15000,
        )
        logger.info(f"user→bot {breakdown.total_secs:.2f}s {parts}")

    worker = PipelineWorker(
        pipeline,
        params=PipelineParams(
            # VAD, Smart Turn and the STT take the input rate from here, not from the
            # transport: at 16 kHz they read an 8 kHz call as twice its speed.
            audio_in_sample_rate=PHONE_RATE if phone else 16000,
            enable_metrics=True,
            enable_usage_metrics=True,
        ),
        observers=[latency],
    )

    @transport.event_handler("on_client_connected")
    async def _on_connected(_transport, _client):
        text = greeting if greeting is not None else await asyncio.to_thread(session.greeting)
        await engine.say(text)

    @transport.event_handler("on_client_disconnected")
    async def _on_disconnected(_transport, _client):
        await worker.cancel()

    session.tracer.emit("transport", name="pipecat", line="phone" if phone else "browser")
    return worker, recorder


async def run_dashboard_call(connection, manager, session_id: str) -> None:
    """Run the Pipecat call of a dashboard session until the browser or the agent ends it.
    The session itself is ended by the dashboard (DELETE /sessions/{id}), as for every call."""
    from pipecat.workers.runner import WorkerRunner

    from .voice import _build_asr, _build_tts

    ms = manager.get(session_id)
    asr, tts = await asyncio.to_thread(lambda: (_build_asr(), _build_tts()))
    if not hasattr(tts, "stream_pcm"):
        raise RuntimeError("Pipecat voice needs Piper (TTS_ENGINE=piper)")
    ms.session.use_background_analyst()
    worker, recorder = build_call(
        connection, ms.session, asr, tts, DashboardTurns(ms, manager, session_id), ms.greeting
    )
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)
    try:
        await runner.run()
    finally:
        recorder.close()
        # The agent hung up (or the browser left): close the line, the dashboard ends the call.
        with contextlib.suppress(Exception):
            await connection.disconnect()
