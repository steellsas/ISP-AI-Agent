"""A joined turn's text is not doubled (#135, T38): Whisper writes the same number once in
digits and once in words, and the turn already read is rewound — the engine reads the newest
transcript of the whole turn, not the old one with the new one after it.
"""

from __future__ import annotations

import asyncio

import pytest

pytest.importorskip("pipecat")

from pipecat.frames.frames import TranscriptionFrame  # noqa: E402

FUNCTION = "Sujungto ėjimo tekstas"

# The D1 call (12-18, `…143035…`): the caller's whole-turn transcripts in order.
D1_FIRST = "49.18. sumokėjau"
D1_WHOLE = "Ketrašimt devynius dėšimt aštuonius mokėjau lapkačio mėnesį."


@pytest.mark.parametrize(
    ("sent", "whole", "tail"),
    [
        (  # digits once, words the next time
            "Mokėjau 49,98 eurų",
            "Mokėjau keturiasdešimt devynis devyniasdešimt aštuonis eurus lapkričio penkioliktą",
            "lapkričio penkioliktą",
        ),
        (  # words once, digits the next time
            "Mokėjau keturiasdešimt devyni eurus",
            "Mokėjau 49 eurus per Swedbank.",
            "per Swedbank.",
        ),
        (  # D1: the number misheard into words that are no numbers — cut by the word count
            D1_FIRST,
            "Ketrašimt devynius diešimt aštuonius mokėjau lapkačio mėnesį.",
            "lapkačio mėnesį.",
        ),
        (  # D1: „15." heard again as „15.15." — nothing new
            "49.18 mokėjau lapkačio mėnesį, 15.",
            "49.18. sumokėjau lapkaičio mėnesį, 15.15.",
            "",
        ),
        ("Butas 12.", "Butas dvylika, laiptinė antra.", "laiptinė antra."),
        # a long number first heard as other words is new
        ("Aš toniu, ta 0 šiandien.", "068321001", "068321001"),
        ("Aš toniu, ta 0 šiandien.", "Taip, 0683 21 001.", "0683 21 001."),
        ("Rašykit, šeši.", "Rašykit 860012345", "860012345"),
        # the same number again, a short one, and no number at all are not
        ("068321001", "0683 21001", ""),
        ("Mano 860012345.", "Manau 860012346", ""),
        ("Nulis šeši aštuoni trys du vienas", "068321", ""),
        ("Aš toniu, ta šiandien.", "Namas 60.", ""),
        ("Trečią dieną neveikia.", "3 dieną neveikia.", ""),
        ("Galo jau?", "Galiu jau.", ""),
        # a date written in digits is the same date; the number after it is still new
        ("Sumokėjau gruodžio dvidešimt aštuntą", "Sumokėjau 2026-12-28", ""),
        ("Nuo gruodžio neveikia", "Nuo 2026 12 28 neveikia", ""),
        ("Sumokėjau gruodžio dvidešimt aštuntą", "Sumokėjau 28-12-2026", ""),
        ("Nuo gruodžio toniu", "Nuo 2026-12-28 068321001", "068321001"),
        ("Aš toniu", "0683 20261", "0683 20261"),
    ],
)
def test_a_number_is_one_word_however_written(sent, whole, tail):
    from app.pipecat_call import new_tail

    assert new_tail(sent, whole) == tail


@pytest.mark.parametrize(
    "word",
    ["49", "devyni", "devynius", "keturiasdešimt", "penkiolikos", "dvylika", "šimtą", "dviem"],
)
def test_number_words(word):
    from app.pipecat_call import _is_number_word

    assert _is_number_word(word)


@pytest.mark.parametrize(
    "word", ["duok", "dukra", "penktadienį", "vienoje", "mokėjau", "tai", "trečiadienį"]
)
def test_words_that_only_look_like_numbers(word):
    from app.pipecat_call import _is_number_word

    assert not _is_number_word(word)


class Aggregator:
    """`WholeTurnUserAggregator` fed transcripts as `EngineSTT` gives them, its pushes caught."""

    def __init__(self):
        from app.pipecat_call import WholeTurnUserAggregator
        from pipecat.processors.aggregators.llm_context import LLMContext
        from pipecat.processors.aggregators.llm_response_universal import (
            LLMContextAggregatorPair,
        )

        user, _ = LLMContextAggregatorPair(LLMContext())
        user.__class__ = WholeTurnUserAggregator
        self.user, self.pushed = user, []

        async def push_frame(frame, *_a, **_k):
            self.pushed.append(frame)

        async def handler(*_a, **_k):
            return None

        user.push_frame = push_frame
        user._call_event_handler = handler

    def hear(self, text: str, replaces: int = 1) -> str:
        frame = TranscriptionFrame(text, "", "", result={"replaces": replaces})
        asyncio.run(self.user._handle_transcription(frame))
        return self.user.aggregation_string()

    def push(self) -> str:
        return asyncio.run(self.user._push_aggregation())

    def whole_frames(self):
        from app.pipecat_call import WholeTurnTextFrame

        return [f for f in self.pushed if isinstance(f, WholeTurnTextFrame)]


class TestTheAggregatorMeasuresAgainstTheWholeTurn:
    def _d1_first_turn(self) -> Aggregator:
        agg = Aggregator()
        agg.hear("Ketrašimt devynius", 0)
        agg.hear("Ketrašimt devynius dėšimt aštuonius mokėjau")
        assert agg.hear(D1_FIRST) == D1_FIRST
        assert agg.push() == D1_FIRST
        return agg

    def test_a_second_re_listen_keeps_only_the_new_end(self):
        """D1 14:32:17: the turn heard again a second time went on whole."""
        agg = self._d1_first_turn()
        assert agg.hear("Ketrašimt devynius diešimt aštuonius mokėjau lapkačio mėnesį.") == (
            "lapkačio mėnesį."
        )
        assert agg.hear(D1_WHOLE) == "lapkačio mėnesį."

    def test_the_engine_is_told_the_whole_turn_with_its_new_end(self):
        agg = self._d1_first_turn()
        agg.hear(D1_WHOLE)
        assert agg.push() == "lapkačio mėnesį."
        (whole,) = agg.whole_frames()
        assert (whole.sent, whole.whole, whole.tail) == (D1_FIRST, D1_WHOLE, "lapkačio mėnesį.")

    def test_the_next_re_listen_is_measured_against_the_whole_turn(self):
        """D1 14:32:26: measured against „15." alone, the turn came back from „18."."""
        agg = self._d1_first_turn()
        agg.hear(D1_WHOLE)
        agg.push()
        assert agg.hear("49.18 mokėjau lapkačio mėnesį, 15.") == "15."
        agg.push()
        assert agg.whole_frames()[-1].sent == D1_WHOLE
        assert agg.hear("49.18. sumokėjau lapkaičio mėnesį, 15.15.") == ""

    def test_a_re_listen_with_nothing_new_keeps_the_end_held(self):
        """Whisper drops the end of the turn the next time: what it heard before stays."""
        agg = self._d1_first_turn()
        agg.hear(D1_WHOLE)
        assert agg.hear("49.18 sumokėjau.") == "lapkačio mėnesį."
        agg.push()
        (whole,) = agg.whole_frames()
        assert whole.whole == D1_WHOLE

    def test_words_of_a_new_turn_are_not_a_turn_end(self):
        agg = self._d1_first_turn()
        agg.hear(D1_WHOLE)
        agg.hear("Per Swedbank.", 0)
        agg.push()
        assert agg.whole_frames() == []

    def test_nothing_new_tells_the_engine_nothing(self):
        agg = self._d1_first_turn()
        assert agg.hear("49.18 sumokėjau.") == ""
        agg.hear("Per Swedbank.", 0)
        agg.push()
        assert agg.whole_frames() == []

    def test_a_lost_rest_takes_the_held_end_with_it(self):
        from app.pipecat_call import HearingLostFrame
        from pipecat.processors.frame_processor import FrameDirection

        agg = self._d1_first_turn()
        agg.hear(D1_WHOLE)
        lost = HearingLostFrame(reason="timeout", sent=True)

        async def go():
            from unittest.mock import patch

            async def plain(_self, _frame, _direction):
                return None

            with patch(
                "pipecat.processors.aggregators.llm_response_universal.LLMUserAggregator.process_frame",
                plain,
            ):
                await agg.user.process_frame(lost, FrameDirection.DOWNSTREAM)

        asyncio.run(go())
        assert lost.heard == "lapkačio mėnesį."
        agg.hear("Per Swedbank.", 0)
        agg.push()
        assert agg.whole_frames() == []

    def test_a_first_transcript_needs_no_whole(self):
        agg = Aggregator()
        agg.hear("Labas.", 0)
        agg.push()
        assert agg.whole_frames() == []


@pytest.mark.parametrize(
    ("before", "text", "read"),
    [
        ("", D1_FIRST, None),
        (D1_FIRST, "lapkačio mėnesį.", ("", D1_WHOLE)),
        (f"Ar sumokėjau? {D1_FIRST}", "lapkačio mėnesį.", ("Ar sumokėjau?", D1_WHOLE)),
        (  # a superseded reply's words before the new end
            D1_FIRST,
            "Taip. lapkačio mėnesį.",
            ("", f"Taip. {D1_WHOLE}"),
        ),
        ("Kažkas kita.", "lapkačio mėnesį.", ("Kažkas kita.", "lapkačio mėnesį.")),
        (D1_FIRST, "Per Swedbank.", (D1_FIRST, "Per Swedbank.")),
    ],
)
def test_the_rewound_turn_reads_whole(before, text, read):
    from app.pipecat_call import WholeTurnTextFrame, read_whole_turn

    whole = WholeTurnTextFrame(sent=D1_FIRST, whole=D1_WHOLE, tail="lapkačio mėnesį.")
    if read is None:
        assert read_whole_turn(before, text, whole) == ("", D1_FIRST)
    else:
        assert read_whole_turn(before, text, whole) == read


class TestTheEngineReadsTheNewestWholeTurn:
    def _engine(self, rewound: str | None):
        from app.pipecat_call import EngineProcessor, SpokenTracker, StandaloneTurns

        class Session:
            is_complete = False

            def __init__(self):
                self.turns: list[str] = []

                class Tracer:
                    def emit(_self, *_a, **_k):
                        return None

                self.tracer = Tracer()

            def handle_turn_stream(self, text):
                self.turns.append(text)
                yield "Gerai."

            def refresh_telemetry_next(self) -> None:
                return None

            def analyst_next(self) -> None:
                return None

            def rewind_cut_turn(self):
                return rewound

        session = Session()
        engine = EngineProcessor(session, StandaloneTurns(), SpokenTracker())

        async def push(*_a, **_k):
            return None

        engine.push_frame = push
        engine.start_ttfb_metrics = push
        engine.stop_ttfb_metrics = push
        engine.create_task = lambda coro: asyncio.get_running_loop().create_task(coro)
        return engine, session

    def _reply(self, rewound: str | None, text: str, *, cut: bool = True, whole=True):
        from app.pipecat_call import WholeTurnTextFrame

        engine, session = self._engine(rewound)
        frame = WholeTurnTextFrame(sent=D1_FIRST, whole=D1_WHOLE, tail="lapkačio mėnesį.")

        async def go():
            engine._cut_unheard = cut
            engine._start_reply(text, frame if whole else None)
            await engine._task
            await engine._between_task

        asyncio.run(go())
        return session.turns

    def test_the_rewound_turn_is_read_as_its_newest_transcript(self):
        """D1 14:32:18: „49.18. sumokėjau Ketrašimt devynius… mokėjau lapkačio mėnesį."."""
        assert self._reply(f"Ar sumokėjau? {D1_FIRST}", "lapkačio mėnesį.") == [
            f"Ar sumokėjau? {D1_WHOLE}"
        ]

    def test_a_reply_that_was_heard_reads_only_the_new_end(self):
        assert self._reply(D1_FIRST, "lapkačio mėnesį.", cut=False) == ["lapkačio mėnesį."]

    def test_nothing_rewound_reads_only_the_new_end(self):
        assert self._reply(None, "lapkačio mėnesį.") == ["lapkačio mėnesį."]

    def test_without_the_whole_the_rewound_words_go_first(self):
        assert self._reply(D1_FIRST, "lapkačio mėnesį.", whole=False) == [
            f"{D1_FIRST} lapkačio mėnesį."
        ]


def test_the_whole_text_goes_with_the_turn_after_it_and_no_further():
    """The engine processor keeps the frame for the turn the aggregator pushes right after it,
    and passes it nowhere."""
    from app.pipecat_call import EngineProcessor, SpokenTracker, StandaloneTurns, WholeTurnTextFrame
    from pipecat.processors.frame_processor import FrameDirection

    class Session:
        is_complete = False

    engine = EngineProcessor(Session(), StandaloneTurns(), SpokenTracker())
    pushed = []

    async def push(frame, *_a, **_k):
        pushed.append(frame)

    engine.push_frame = push
    started = []
    engine._start_reply = lambda text, whole=None: started.append((text, whole))

    async def noop(*_a, **_k):
        return None

    engine._disarm_checkin = noop
    engine._drop_if_stale = noop
    engine._reopen_if_still_here = noop
    engine._release_hold = lambda: None

    from pipecat.frames.frames import LLMContextFrame
    from pipecat.processors.aggregators.llm_context import LLMContext

    def context(text):
        ctx = LLMContext()
        ctx.add_message({"role": "user", "content": text})
        return LLMContextFrame(ctx)

    frame = WholeTurnTextFrame(sent=D1_FIRST, whole=D1_WHOLE, tail="lapkačio mėnesį.")

    async def go():
        from unittest.mock import patch

        async def plain(_self, _frame, _direction):
            return None

        with patch("pipecat.processors.frame_processor.FrameProcessor.process_frame", plain):
            await engine.process_frame(frame, FrameDirection.DOWNSTREAM)
            await engine.process_frame(context("lapkačio mėnesį."), FrameDirection.DOWNSTREAM)
            await engine.process_frame(context("Per Swedbank."), FrameDirection.DOWNSTREAM)

    asyncio.run(go())
    assert pushed == []
    assert started == [("lapkačio mėnesį.", frame), ("Per Swedbank.", None)]


@pytest.mark.parametrize(
    ("sent", "whole", "tail"),
    [
        ("Mano numeris 860", "Mano numeris 860 12345", "12345"),
        (
            "Mano numeris aštuoni šeši nulis",
            "Mano numeris aštuoni šeši nulis vienas du trys",
            "vienas du trys",
        ),
        ("Butas 12", "Butas 12, 3 laiptinė", "3 laiptinė"),
        ("Mokėjau 49", "Mokėjau 49", ""),
        ("Mokėjau keturiasdešimt devyni", "Mokėjau 49 per banką", "per banką"),
    ],
)
def test_a_number_dictated_in_pieces_goes_on(sent, whole, tail):
    """The same number again is not new, but its continuation is."""
    from app.pipecat_call import new_tail

    assert new_tail(sent, whole) == tail
