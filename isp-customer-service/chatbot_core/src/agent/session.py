"""
AgentSession — stable, framework-free entry point for one conversation.

`handle_turn(text) -> reply` is the single seam that every transport (API,
voice, eval) calls. Callers never touch the agent
loop, tool plumbing or message history directly, so those internals — history
management, model swap, prompt changes — can evolve *behind* this boundary
without breaking any caller. This is the "lock the interface first" step:
later work (e.g. memory management) plugs in inside, not on top.

Design: AgentSession owns the call's LangGraph graph and its AgentRuntime and
exposes a small, intentional surface. The call state lives in the checkpoint;
the session keeps the last committed snapshot for read-only views.

Usage:
    session = AgentSession(caller_phone="+37060012345", language="lt")
    print(session.greeting())            # opening line, no user input yet
    print(session.handle_turn("Labas"))  # one utterance in -> one reply out
"""

from __future__ import annotations

import contextlib
import logging
import threading
from typing import Any

from .call_record.finalizer import finalize
from .config import AgentConfig
from .delivery import apply_delivery
from .graph_v2 import GraphState, TurnScratch, build_graph
from .runtime import new_call

logger = logging.getLogger(__name__)


# How long the call's end waits for a turn still running; a stuck turn never keeps a call
# from being recorded.
TURN_END_WAIT_S = 15


class _BackgroundTracer:
    """The call's tracer for work between turns (analyst, telemetry re-check): every event
    carries `background=True`, so a turn that runs meanwhile does not count it as its own
    (`app.sessions.build_turn_summary`)."""

    def __init__(self, tracer: Any) -> None:
        self._tracer = tracer

    def emit(self, event_type: str, **fields: Any) -> None:
        self._tracer.emit(event_type, background=True, **fields)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._tracer, name)


class AgentSession:
    """One customer support conversation behind a stable turn interface."""

    def __init__(
        self,
        caller_phone: str = "unknown",
        language: str = "lt",
        config: AgentConfig | None = None,
        tracer=None,
        checkpointer=None,
        thread_id: str | None = None,
        session_tag: str | None = None,
    ):
        """
        Start a session.

        Args:
            caller_phone: Customer's phone number.
            language: Language code ("lt" or "en").
            config: Optional agent configuration (defaults applied if None).
            tracer: Optional ConversationTracer (defaults to the JSONL sink).
            checkpointer: The process-wide checkpoint saver (the API service's
                SqliteSaver); None keeps the call state in memory.
            thread_id: Continue an existing call from the checkpointer (defaults
                to this session's own id — a new call).
            session_tag: Appended to the session id and the trace file name (the eval
                scenario id).
        """
        # The initial state seeds the first invoke; afterwards the checkpoint
        # holds the call and _state is the last committed snapshot.
        self._state, self._runtime = new_call(
            caller_phone, language, config, tracer, session_tag=session_tag
        )
        self._graph = build_graph(checkpointer)
        self._graph_config = {"configurable": {"thread_id": thread_id or self._runtime.session_id}}
        if thread_id:
            self._refresh_state()
        # Results of background work (the analyst, the telemetry refresh),
        # handed to the NEXT turn through its graph input — no thread writes state.
        self._inbox: dict[str, Any] = {}
        self._inbox_lock = threading.Lock()
        # Held while a turn runs. The call's end waits for it: a hang-up during the last turn
        # used to finalize the state from BEFORE that turn and register a second ticket next to
        # the one the turn had just made (live 2026-11-05).
        self._turn_running = threading.RLock()
        self._plans_emitted = 0

    def _graph_input(self, text: str | None) -> dict:
        """Shape one turn's graph input: a fresh turn scratch. The rest of the state
        comes from the checkpoint — on the very first invoke it is seeded from the
        engine's initial state (caller phone, config-derived limits)."""
        with self._inbox_lock:
            inbox, self._inbox = self._inbox, {}
        # A cut that came between turns never cancels this one; one that comes while it runs
        # holds until the speaker (`speak.node.stream_reply`).
        self._runtime.cancel.clear()
        turn = TurnScratch(
            user_input=text,
            bg_diagnosis=inbox.get("bg_diagnosis"),
            analyst_signals=inbox.get("analyst_signals"),
        )
        values = self._graph.get_state(self._graph_config).values
        # What the call was before this turn, so a turn cut before the caller heard a word of
        # it can be undone and run again with the rest of their words (`rewind_cut_turn`).
        self._before_turn = GraphState(**values).model_copy(deep=True) if values else None
        self._turn_text = text
        update: dict[str, Any] = {}
        if not values:
            initial = self._state
            update = {name: getattr(initial, name) for name in type(initial).model_fields}
        update["turn"] = turn
        return update

    def _current_state(self) -> GraphState:
        """The call state as checkpointed after the last turn (the initial state
        before the first one)."""
        values = self._graph.get_state(self._graph_config).values
        return GraphState(**values) if values else self._state

    def _refresh_state(self) -> None:
        self._state = self._current_state()

    def _emit_turn_plan(self) -> None:
        """One `turn_plan` trace event per turn — the plan the turn ran."""
        from .decide.plan import Say, TurnPlan

        plan = self._state.turn.plan
        if plan is None:  # a cancelled or failed turn
            owner = "diagnosis" if self._state.identity.customer_id else "identification"
            plan = TurnPlan(owner=owner, rule="dialog.no_reply", say=Say(kind="none")).model_dump(
                mode="json"
            )
        # The greeting is turn 0; every caller turn after it is numbered in order.
        # `hops` = how many times the turn went back to decide after an action (1a).
        self._runtime.tracer.emit(
            "turn_plan",
            turn_index=self._plans_emitted,
            hops=self._state.turn.plan_hops,
            **plan,
        )
        self._plans_emitted += 1

    def _write_between_turns(self, write) -> None:
        """Run a write outside a turn — `write(state, rt)` on a copy of the
        checkpointed state, stored back with graph.update_state (before the first
        turn the initial state is edited and seeds the first invoke)."""
        if not self._graph.get_state(self._graph_config).values:
            write(self._state, self._runtime)
            return
        state = self._current_state().model_copy(deep=True)
        write(state, self._runtime)
        self._graph.update_state(
            self._graph_config,
            {name: getattr(state, name) for name in type(state).model_fields if name != "turn"},
        )
        self._state = state

    def _background_runtime(self):
        """The runtime for work between turns: the same call, its events marked background."""
        import dataclasses

        rt = self._runtime
        return dataclasses.replace(rt, tracer=_BackgroundTracer(rt.tracer))

    def _observe_llm(self, role: str, stats: dict, tracer: Any = None) -> None:
        """Every sensor LLM call of this conversation (perception, classifiers, solver,
        analyst) lands in the trace and the call's totals — the speaker reports its
        own streamed call (review finding B: only the speaker's calls were visible)."""
        rt = self._runtime
        rt.llm_stats.add_call(
            input_tokens=stats.get("input_tokens", 0),
            output_tokens=stats.get("output_tokens", 0),
            cost=stats.get("cost", 0),
            latency_ms=stats.get("latency_ms", 0),
            cached=stats.get("cached", False),
            model=stats.get("model", rt.config.model),
        )
        (tracer or rt.tracer).emit(
            "llm",
            role=role,
            model=stats.get("model", rt.config.model),
            input_tokens=stats.get("input_tokens", 0),
            output_tokens=stats.get("output_tokens", 0),
            latency_ms=round(stats.get("latency_ms", 0)),
            cached=stats.get("cached", False),
            success=stats.get("success", True),
            # DEBUG_LLM=full (the development default): what the model saw and answered.
            **{k: stats[k] for k in ("messages", "output", "error") if stats.get(k) is not None},
        )

    @contextlib.contextmanager
    def _observing(self, tracer: Any = None):
        """The block whose LLM calls belong to THIS conversation.

        Two things follow from that: the calls are reported to this session's stats, and they
        are counted against this conversation's own LLM budget. The budget used to be a
        process counter, so a server refused every caller after ~100 calls (R-16).
        """
        from src.services.llm.client import observe_llm_calls
        from src.services.llm.rate_limiter import conversation_scope

        def observe(role: str, stats: dict) -> None:
            self._observe_llm(role, stats, tracer)

        with observe_llm_calls(observe), conversation_scope(self.session_id):
            yield

    @staticmethod
    def _graph_reply(out: dict) -> str | None:
        """Read the reply from the graph's output state."""
        turn = out.get("turn")
        return turn.reply if turn is not None else None

    def end_session(self, transport_end: str | None = None) -> None:
        """Mark the conversation finished (emits session_end to the trace).

        Idempotent. Transports call this when the call ends (voice hang-up, API
        delete, eval) so every conversation's trace is properly closed. The
        hang-up net and the call record run on the checkpointed state.
        """
        waited = self._turn_running.acquire(timeout=TURN_END_WAIT_S)
        try:
            self._write_between_turns(
                lambda state, rt: finalize(state, rt, transport_end=transport_end)
            )
        finally:
            if waited:
                self._turn_running.release()

    @property
    def session_id(self) -> str:
        """The conversation's trace id (also the JSONL filename stem)."""
        return self._runtime.session_id

    @property
    def versions(self) -> dict | None:
        """What this call runs on: code, knowledge and prompt hashes, models."""
        return self._runtime.versions

    @property
    def tracer(self):
        """The ConversationTracer for this call (lets the voice pipeline log)."""
        return self._runtime.tracer

    def asr_context(self) -> str | None:
        """Per-turn STT biasing context (VOICE_PLAN V1): the agent's LAST
        question. Whisper biases decoding toward prompt vocabulary, so short/garbled
        answers ("nedaga") decode toward what the conversation expects
        ("nedega"). Best-effort — None on any hiccup, the ASR then uses only
        its static domain prompt."""
        try:
            a = self
            parts: list[str] = []
            q = (a.state.dialog.last_question or "").strip()
            if q:
                parts.append(f"Klausimas: {q}")
            name = self._expected_name()
            if name:
                parts.append(f"Vardas: {name}")
            return (" ".join(parts)[:400]) or None
        except Exception:  # pragma: no cover - biasing must never break a turn
            return None

    def _expected_name(self) -> str | None:
        """While the agent asks who is calling (or checks the name it heard): the contract
        holder's first name, so Whisper spells it as the CRM does — on a phone line „Lina"
        came back as „Lenakas", then „Liūna" (live 2026-11-18). The caller says the name;
        the prompt only biases its spelling, and a different name is still heard as said.
        Never spoken to the caller (the agent does not reveal the holder's name)."""
        s = self._state.identity
        question = self._state.dialog.active_question
        asking = (question is not None and question.key == "caller_name") or s.name_confirm_open
        if not asking:
            return None
        holder = s.customer_name or (s.phone_candidate or {}).get("name")
        first = str(holder or "").split()
        return first[0] if first else None

    def apply_delivery(self, sentences: list[str], delivered: int) -> None:
        """D1: after a barge-in, keep in history only the sentences the caller
        actually heard; the unheard tail resurfaces via the narrator next turn."""
        self._write_between_turns(lambda state, rt: apply_delivery(state, rt, sentences, delivered))

    def use_background_analyst(self) -> None:
        """The transport has a background window (voice): the analyst reads there, so no
        turn waits for it."""
        self._write_between_turns(lambda state, rt: setattr(state.voice, "background_reads", True))

    def analyst_next(self) -> None:
        """The analyst's background read (ANALYST_MODE=async, the voice default). The
        read runs on the last committed snapshot, but its signals are NOT applied
        there — a snapshot write never reaches the checkpoint (live bug C, review
        2026-09-18: secondary problems and contradictions vanished). They ride the
        inbox into the next turn's input and the perceive node applies them to the
        checkpointed state."""
        from .analyst.node import mode, read

        if mode(self._state) != "async":
            return
        rt = self._background_runtime()
        with self._observing(rt.tracer):
            signals = read(self._state, rt)
        if not signals:
            return
        with self._inbox_lock:
            self._inbox["analyst_signals"] = [s.model_dump() for s in signals]

    def refresh_telemetry_next(self) -> None:
        """A READ-ONLY telemetry refresh while the caller is busy — the result is folded
        in at the next turn's start (never mid-turn)."""
        try:
            state = self._state
            cid = state.identity.customer_id
            if not cid or state.closing.case_closed:
                return
            from .tooling import telemetry

            # On a copy: it may run while the next turn does, and the gateway counts the call
            # on the state it is given.
            result = telemetry(
                state.model_copy(deep=True),
                self._background_runtime(),
                mode="recheck",
                reason="background_refresh",
            )
        except Exception:  # pragma: no cover - background best-effort
            return
        with self._inbox_lock:
            self._inbox["bg_diagnosis"] = result.observation

    def awaiting_caller(self) -> bool:
        """True while the call is open and a question/instruction is standing —
        the gate for the silence check-in (G3): 'Kaip sekasi?' only makes sense
        when the caller was asked to DO or ANSWER something."""
        try:
            s = self._state
            return not s.closing.case_closed and bool((s.dialog.last_question or "").strip())
        except Exception:  # pragma: no cover
            return False

    def greeting(self) -> str:
        """
        Return the conversation's opening message.

        The first turn has no user input — the agent greets, then waits for the
        customer's problem. Voice/telephony speak this before listening.
        """
        with self._observing():
            out = self._graph.invoke(
                self._graph_input(None), self._graph_config, context=self._runtime
            )
        self._refresh_state()
        self._emit_turn_plan()
        return self._graph_reply(out)

    def handle_turn(self, text: str) -> str:
        """
        Process one customer utterance and return the agent's reply.

        This is THE interface. It runs the full internal tool loop (the model
        may call several tools) and returns only the customer-facing text.

        Args:
            text: The customer's message for this turn.

        Returns:
            The agent's reply string.
        """
        with self._turn_running:
            with self._observing():
                out = self._graph.invoke(
                    self._graph_input(text), self._graph_config, context=self._runtime
                )
            self._refresh_state()
            self._emit_turn_plan()
            return self._graph_reply(out)

    def handle_turn_stream(self, text: str):
        """Streaming variant of handle_turn (Pillar C3): a generator yielding the
        reply's text tokens as the LLM produces them, so the voice pipeline can
        synthesize per sentence and start speaking sooner.

        LangGraph stays the orchestrator — the graph nodes stream their tokens via
        the stream writer and `graph.stream(stream_mode="custom")` surfaces them.
        """
        # Nodes stream their tokens through the custom stream writer; they only surface
        # with subgraphs=True, which wraps every chunk in a (namespace, chunk)
        # pair; unwrap so transports receive raw tokens.
        self._turn_running.acquire()
        try:
            with self._observing():
                for _ns, chunk in self._graph.stream(
                    self._graph_input(text),
                    self._graph_config,
                    context=self._runtime,
                    stream_mode="custom",
                    subgraphs=True,
                ):
                    yield chunk
        finally:
            try:
                self._refresh_state()
                self._emit_turn_plan()
            finally:
                self._turn_running.release()

    def awaiting_closing_answer(self) -> bool:
        """The agent's last question was the closing one („Ar dar kuo galiu padėti?") and the
        call is still open — the transport waits for the answer (closing_silence_s)."""
        from .contract.locale import vocab
        from .evidence import _fold

        s = self._state
        if s.closing.is_complete:
            return False
        question = _fold(s.dialog.last_question or "")
        return bool(question) and any(
            _fold(m) in question for m in vocab("closing_question_markers")
        )

    def close_on_silence(self) -> str:
        """No answer to the closing question: the polite goodbye, and the call ends. Written
        between turns, like the delivery report; returns the words to speak."""
        from .closing import close_call
        from .contract.locale import phrase

        text = phrase("identification.silence_goodbye")
        self._closed_before_silence = self._state.closing.case_closed

        def write(state, rt) -> None:
            close_call(state, rt, "keep", complete=True)
            state.messages.append({"role": "assistant", "content": text})
            rt.tracer.emit("closing_silence", text=text)
            rt.tracer.emit("agent_reply", text=text)

        self._write_between_turns(write)
        return text

    def reopen_after_silence_goodbye(self) -> None:
        """The caller spoke while the silence goodbye was still going out (#82, live 2026-11-20:
        „Ką reikia daryti?" over „Geros dienos!" — and the line went down). The goodbye was the
        engine's guess that they were gone; their words prove it wrong, so the call goes on."""
        from .closing import reopen_after_silence

        closed = bool(getattr(self, "_closed_before_silence", False))

        def write(state, rt) -> None:
            reopen_after_silence(state, rt, closed)

        self._write_between_turns(write)

    def close_on_lost_hearing(self, heard: str = "") -> str:
        """Speech recognition failed for the caller again and again (T38): the call ends
        honestly. As on a hang-up, a fault still being solved is registered (`nebaigtas`) — but
        here the caller is told so. `heard`, words recognised before the rest was lost, go on
        the record. Written between turns; returns the words to speak."""
        from .call_record.finalizer import settle_cut_call
        from .closing import close_call
        from .contract.locale import phrase
        from .execute.ticket import NO_NUMBER, caller_id
        from .trace import trace_note

        said: dict[str, str] = {}

        def write(state, rt) -> None:
            if heard:
                state.messages.append({"role": "user", "content": heard})
            settle_cut_call(state, rt, why="not_heard")
            ticket = state.ticket
            if ticket.ticket_id and not ticket.request_type:
                phone = ticket.contact_phone or caller_id(state)
                key = (
                    "asr_end_ticket" if phone and phone != NO_NUMBER else "asr_end_ticket_no_number"
                )
            else:
                key = "asr_end"
            text = phrase(f"identification.{key}")
            close_call(state, rt, "keep", complete=True)
            if not state.identity.customer_id:
                # Nobody is identified and nothing is registered: a person looks at the call.
                trace_note(
                    rt.tracer,
                    state,
                    "asr",
                    "call ended: the caller could not be heard",
                    level="error",
                )
            state.messages.append({"role": "assistant", "content": text})
            rt.tracer.emit("asr_gave_up", text=text, ticket_id=ticket.ticket_id, heard=heard)
            rt.tracer.emit("agent_reply", text=text)
            said["text"] = text

        self._write_between_turns(write)
        return said["text"]

    def rewind_cut_turn(self) -> str | None:
        """Undo the last turn — it was cut before the caller heard a word of it, and they are
        still talking. Returns its words, to run again together with the rest.

        Live: 19 of 1244 caller turns came in two pieces („Adreso su…" and then the whole
        address). Run alone, the first piece is read as an answer — „Ne, palaukit…" can write
        `no` — and its turn is cut by the second. Nothing of it was heard, so it is as if it
        never ran: the state goes back to before it, and the next turn reads both pieces as
        one. A turn that changed something outside the call (a ticket, a port reset, a
        simulated reboot) is never undone — only its marks are (`unsay_unheard_step`)."""
        before, text = getattr(self, "_before_turn", None), getattr(self, "_turn_text", None)
        self._before_turn = self._turn_text = None
        if before is None or not text:
            return None
        now = self._current_state()
        wrote = [
            name
            for name, count in now.tools.calls.items()
            if count > before.tools.calls.get(name, 0) and _changes_the_world(name)
        ]
        if wrote:
            self._runtime.tracer.emit("turn_rewind", done=False, why="acted", tools=wrote)
            return None
        self._graph.update_state(
            self._graph_config,
            {name: getattr(before, name) for name in type(before).model_fields if name != "turn"},
        )
        self._state = before
        self._runtime.tracer.emit("turn_rewind", done=True, text=text[:160])
        return text

    def request_cancel(self) -> None:
        """Barge-in (Phase 5 PR3): stop the running streaming turn — the engine's
        token loop closes the LLM stream and re-asks the interrupted question.
        Thread-safe; no-op when no turn is running."""
        self._runtime.cancel.set()

    # --- Read-only views for transports / debug UIs ------------------------
    # Exposed as properties (not the agent itself) so callers depend on this
    # surface, not on engine internals.

    @property
    def is_complete(self) -> bool:
        """Whether the conversation has ended."""
        return self._state.closing.is_complete

    @property
    def state(self) -> GraphState:
        """The call state after the last turn (customer info, history, flags)."""
        return self._state

    @property
    def config(self) -> AgentConfig:
        """The agent configuration in use (model, language, messages...)."""
        return self._runtime.config

    @property
    def stats(self) -> dict[str, Any]:
        """Accumulated LLM statistics for this conversation."""
        return self._runtime.llm_stats.to_dict()


# Tools that change something outside the call: a turn that ran one is never undone.
_WORLD_CHANGING = ("action", "ticketing", "simulate")


def _changes_the_world(tool: str) -> bool:
    from .contract import tools as manifests

    spec = manifests.manifest(tool)
    return spec is None or spec.capability in _WORLD_CHANGING
