"""The fault path, decided by the Case (wave 3f).

This replaces three drivers with one. Before: the ledger's evidence layer asked, the LLM
solver sometimes spoke, and the walker held a pointer into a pack's steps, with handover
rules between them (review finding N — 263 bailouts in the traces). Now every turn on the
fault path asks the Case one question and carries out its answer:

    learn      a probe (look), a module (do it together) or a question (ask)
    solve      the settled fault's own steps, one per turn
    escalate   a technician, honestly

The plan says WHAT the turn must achieve; the narrator words it (wave 2b skills) and the
gate runs the effects (wave 1b). Nothing here speaks and nothing here touches a tool.
"""

from __future__ import annotations

from typing import Any

from ... import ledger, modules
from ...case import judge, next_move
from ...contract import cards as catalog
from ...contract import narration
from ...contract.locale import maybe_phrase, phrase, vocab
from ...identification import identification_open
from ...perceive import clarify_answer
from ...understanding import guard
from ..plan import Action, Say, TurnPlan
from . import clarify


def plan(state: Any, rt: Any) -> TurnPlan | None:
    """This turn on the fault path."""
    if identification_open(state):
        # The Case may THINK while the caller is still being identified — the line is read,
        # the candidates narrow, the finding is worked out — but it may not ASK. Andrius
        # (2026-09-30): *„kol neįvyko identifikavimas, neturi painiotis su analize… vardo
        # pasiklausimas ir tikslinimas tai dar identifikavimo dalis."*
        #
        # Live that day: the lights question was planned on the turn the holder clarification
        # owned, was never spoken — and the caller's answer about the CONTRACT was then read
        # as the answer about the LIGHTS.
        facts = ledger.facts_of(state)
        _diagnose_quietly(state, rt, facts)
        return None
    reflect = _reflect_plan(state, rt)
    if reflect is not None:
        return reflect
    # The caller answered another phase's question (D-31): the Case reads none of it — no step
    # answer, no „not now", no request for a technician; it plans from the facts it has.
    mine = not _not_mine(state)
    how = _how_to_plan(state, rt) if mine else None
    if how is not None:
        return how
    if mine:
        _hear_the_confirm(state, rt)
    slow = (_hear_how(state, rt) or _hear_the_choice(state, rt)) if mine else None
    if slow is not None:
        return slow
    waiting = _wait_on_the_conflict(state, rt)
    if waiting is not None:
        return waiting
    if _said_again(state) and _held_for_contradiction(state, rt):
        return None
    unsettled = _ask_unsettled(state, rt) if mine else None
    if unsettled is not None:
        return unsettled
    facts = ledger.facts_of(state)
    if _hear_cannot_now(state, rt):
        facts = ledger.facts_of(state)
    if mine and facts.get("reachable") == "no":
        demanded = _away_and_wants_technician(state, rt)
        if demanded is not None:
            return demanded
    back = _back_at_the_device(state, rt) if mine else None
    if back is not None:
        return back
    facts = ledger.facts_of(state)
    later = _not_now_plan(state, rt, facts) if mine else None
    if later is not None:
        return later
    if state.case.fault is not None and _ruled_out_now(state, facts):
        # A fact arrived mid-fix that this card itself calls disqualifying. Live 2026-09-28:
        # the caller plugged a computer into the line, `device_registered=foreign` landed —
        # which `router_hung` lists in `rules_out` — and the engine carried on rebooting a
        # router that was no longer the one on the line. `rules_out` was read when the card
        # was CHOSEN and never again.
        _drop_card(state, rt, "ruled_out")
    asked_for = _technician_wanted(state, rt) if mine else None
    if asked_for is not None:
        return asked_for
    from .head import case_owes_ticket

    if case_owes_ticket(state):
        # The conclusion for a technician was said: the engine's decision stands, the
        # registration starts now — not the card's next step (eval D8d, 2026-10-14: after the
        # caller declined the reboot and heard the conclusion, they were told to reboot again).
        return _escalate(state, rt, state.case.fault)
    _hear_late_answer(state, rt)
    facts = ledger.facts_of(state)
    if _branch_changed(state, rt, facts):
        facts = ledger.facts_of(state)
    if state.case.fault is not None:
        status = _absorb(state, rt, facts)
        # The caller's physical action must reach the line BEFORE anything reads it again,
        # or the verification judges a reboot the database never saw (live probe, S6).
        reflect = _reflect_plan(state, rt)
        if reflect is not None:
            return reflect
        if status == "failed":
            return _escalate(state, rt, state.case.fault)
        if status == "reopen":
            facts = ledger.facts_of(state)  # the verification's own reading is part of them now
        if status == "handed_over":
            from .head import case_owes_ticket

            if case_owes_ticket(state):
                # The summary turn returns before the contact dialogue starts, so "handed over"
                # was handed to nobody: the caller heard „Ar dar galiu kuo padėti?" after the
                # router was declared dead (wave 9, eval S4b). The registration starts now.
                return _escalate(state, rt, state.case.fault)
            return None  # the ticket dialogue owns the rest of the call
        if status == "escalating":
            return _escalate(state, rt, state.case.fault)
        if status == "solved":
            return _resolved(state, rt)
        if status == "confirm":
            return _confirm_plan(state, rt)
        if status == "clarify":
            return _clarify_plan(state)
        if status == "works_badly":
            return _works_badly(state, rt)
        if status == "clarify_out":
            return _clarify_out(state, rt)
        if status == "claim_unseen":
            return _claim_unseen_plan(state, rt)
        if status == "claim_insisted":
            return _claim_insisted_plan(state, rt)
        if status == "not_now":
            return _not_now_plan(state, rt, ledger.facts_of(state))
        if status == "pushback":
            return _pushback_plan(state, rt)
        if status == "explain_refusal":
            return _refusal_explained(state, rt)
        if status == "declined_action":
            how = (state.case.declined[-1] if state.case.declined else {}).get("how")
            why = "klientas_negali" if how == "cant" else "klientas_nenori"
            return _escalate(state, rt, state.case.fault, why=why)
        step = _current(state)
        if step is not None:
            if _needs_the_caller(step) and _held_for_contradiction(state, rt):
                return None
            # The facts this turn's words established belong to THIS turn's decision. Live
            # 2026-09-30: the caller said „Nenoriu" to the temporary line, `bridge_agreed=no`
            # was written by `_absorb` — and the step was still chosen against the snapshot
            # taken before they spoke, so the cable instruction went out anyway.
            return _step_plan(state, rt, step, ledger.facts_of(state))
    if _not_a_fault(facts, state) and state.case.fault is None and _told(state):
        # An outage or a suspended service is NOT a fault we diagnose: the inform path owns
        # the turn, and escalating here hijacked it (full eval: four inform scenarios).
        return None
    move = _overheard_first(state, next_move(facts, unavailable=ledger.unavailable(state)), facts)
    if _poses_a_question(state, move) and _held_for_contradiction(state, rt):
        return None
    unclear = _unclear_need(state, rt, move)
    if unclear in ("confirm", "clarify"):
        return _confirm_plan(state, rt) if unclear == "confirm" else _clarify_plan(state)
    # A question the ladder ended without, or one the caller stays silent to, is not asked
    # again. What happens instead is the CARD's to say: `assume` carries the call forward with
    # the value it names — a hung router is rebooted anyway, because that is its primary fix and
    # a ticket without it would be help we never gave (Andrius, 2026-09-23). Only a fact with no
    # assumption is a dead end.
    while move.kind == "learn" and (unclear is not None or _asked_enough(state, move)):
        if unclear == "clarify_out":
            clarify.note_unclear(state, move.fact, clarify.what(state, move.fact))
        if unclear is not None:
            clarify.close(state)
        assumed = _assume(state, rt, move)
        ledger.record_unavailable(state, rt, move.fact)
        rt.tracer.emit(
            "case",
            move="assume" if assumed else "give_up",
            fact=move.fact,
            why={None: "asked, no answer", "told": "told, no value"}.get(unclear, "unclear"),
        )
        facts = ledger.facts_of(state)
        move = next_move(facts, unavailable=ledger.unavailable(state))
        unclear = None
    rt.tracer.emit("case", move=move.kind, fact=move.fact, fault=move.fault, why=move.why)
    if move.kind == "inform":
        state.case.dropped = None  # the news is what they hear, not the card we left
        # Nothing to diagnose: record what the news IS where the inform path reads it, and
        # let that path speak (its templates and clarity rules live in inform.yaml).
        network = state.diagnosis.verdicts.setdefault("network", {})
        if network.get("reason") != move.fault:
            network["reason"] = move.fault
            rt.tracer.emit("verdict", reason=move.fault, source="card")
        return None
    if move.kind == "learn":
        return _learn(state, rt, move, facts)
    if move.kind == "solve":
        if move.fault in state.case.spent:
            # Its fix already ran and did not work: the honest next step is a technician,
            # not the same instruction again.
            return _escalate(state, rt, move.fault)
        _begin(state, rt, move.fault, facts)
        step = _current(state)
        return (
            _step_plan(state, rt, step, facts)
            if step
            else _escalate(state, rt, move.fault, why="telefonu_nepataisoma")
        )
    return _escalate(state, rt, move.fault)


def _needs_the_caller(call: Any) -> bool:
    """A question, an instruction or a check: it stands on what the caller told us, so two
    values of a fact are settled before it."""
    spec = catalog.module(call.module)
    return spec is not None and spec.kind in ("ask", "instruct", "verify")


def _asks_the_caller(call: Any) -> bool:
    """Is this step a question or an instruction to the caller (not an engine action)?"""
    spec = catalog.module(call.module)
    return spec is not None and spec.kind in ("ask", "instruct")


def _poses_a_question(state: Any, move: Any) -> bool:
    """Would this move ask the caller something, or start a fix that does?"""
    if move.kind == "learn":
        return move.source.kind != "probe"
    return move.kind == "solve" and move.fault not in state.case.spent


def _contradiction_due(state: Any, rt: Any) -> bool:
    from .reply import askable_contradiction

    return askable_contradiction(state, rt) is not None


def _held_for_contradiction(state: Any, rt: Any) -> bool:
    """A contradiction waits for its confirm question (D-05): the Case asks and instructs
    nothing this turn, the reply layer asks it. The standing question's marks are taken back,
    so the answer is not read as an answer to the step."""
    if not _contradiction_due(state, rt):
        return False
    state.case.step_said, state.case.guide_said = -1, -1
    state.case.awaiting = None
    state.diagnosis.pending_evidence_key = None
    state.dialog.awaiting = None
    rt.tracer.emit("case", move="hold", why="contradiction")
    return True


# Facts that mean someone else owns the turn: there is nothing to diagnose, only news to
# deliver (a registered outage, a suspended service).
NOT_OUR_FAULT = ("area_outage", "service_suspended")


def _told(state: Any) -> bool:
    """Has the news already been named? Until it is, the Case still has to name it (wave 4)."""
    return bool(((state.diagnosis.verdicts or {}).get("network") or {}).get("reason"))


def _not_a_fault(facts: dict[str, str], state: Any | None = None) -> bool:
    if any(facts.get(fact) == "yes" for fact in NOT_OUR_FAULT):
        return True
    if state is None:
        return False
    from ...inform import is_news

    return is_news(((state.diagnosis.verdicts or {}).get("network") or {}).get("reason"))


def _not_now_plan(state: Any, rt: Any, facts: dict[str, str]) -> TurnPlan | None:
    """The caller cannot get to the device right now.

    Nothing about the fault changes — what changes is WHEN. They get the instruction for
    later and are asked whether that suits them; a yes closes the call as a callback, a no
    means they would rather have a technician. Never the other way round: an agent that
    pushes a technician at someone who is simply not at home is not helping (P-C).
    """
    if facts.get("reachable") != "no":
        return None
    if state.case.summarised and state.case.technician_offer == "answered":
        return None  # #86: the technician they asked for is on its way — no „kada galėsite?"
    agreed = facts.get("later_agreed")
    if agreed is None and state.case.awaiting == "later_agreed":
        if guard.read_offer(state.dialog.last_heard) == "waiting":
            waiting = _wait_on_a_question(state, rt, "homework")
            if waiting is not None:
                return waiting
        agreed = _read_homework_answer(state, rt)
    if agreed == "yes":
        rt.tracer.emit("case", move="callback", fault=state.case.fault)
        return TurnPlan(
            owner="closing",
            rule="case.later_agreed",
            action=Action(type="close", name="callback"),
            say=Say(
                kind="directive",
                goal="thank them warmly, repeat in one sentence what to check when they are back "
                "and that when they call we will check it together, then say goodbye"
                + _when_note(state),
                stage="closing",
            ),
        )
    if agreed == "no":
        return _escalate(state, rt, state.case.fault, why="klientas_nenori")
    # N1 (Andrius, 2026-10-09): first WHEN they can get to it — once. „Nežinau" / „negalėsiu" is
    # not a refusal (U9): a technician is the honest way on.
    heard = state.dialog.last_heard or ""
    if state.case.facts.get("_when_asked") and state.case.awaiting != "later_agreed":
        if state.turn.can_now or _has_the_device_now(state):
            # „Kada galėsite?" — „Šiandien galiu dabar…" (live 2026-11-24 got the homework for
            # later), „Negaliu dabar. Ai, galiu." (#126): they can NOW, and the instruction
            # follows at once.
            ledger.record_client(state, rt, "reachable", "yes")
            device = state.case.facts.get("_device_away")
            for mark in ("_available_when", "_device_away"):
                state.case.facts.pop(mark, None)
            rt.tracer.emit("case", move="can_now_after_all", fault=state.case.fault)
            if device:
                # „Jau turiu" is about the device: the step itself is said, not answered.
                clarify.close(state)
                state.case.step_said = -1
                return _step_plan(state, rt, _current(state), ledger.facts_of(state))
            return None
        reach = _current(state)
        model = (state.turn.perception or {}).get("step") or {}
        if model.get("label") == "yes" and reach is not None and reach.module == "reach":
            # Only the model heard „I can now" (#126): asked back, never dropped — the
            # caller's yes records it, a no leaves the call where it was.
            _park(state, rt, reach, "reachable", "yes")
            return _confirm_plan(state, rt)
    when = state.case.facts.get("_available_when")
    if not when and state.case.facts.get("_when_asked"):
        when = _when_from(heard)
        if when:
            state.case.facts["_available_when"] = when
        elif any(m in heard.lower() for m in vocab("never_available")):
            rt.tracer.emit("case", move="cannot_say_when", fault=state.case.fault)
            return _escalate(state, rt, state.case.fault, why="klientas_negali")
        elif state.case.awaiting != "later_agreed":
            asked_again = _clarify_when(state, rt)
            if asked_again is not None:
                return asked_again
    elif not when:
        state.case.facts["_when_asked"] = "1"
        rt.tracer.emit("case", move="ask_when", fault=state.case.fault)
        from ...contract.locale import phrase

        return TurnPlan(
            owner="procedure",
            rule="case.ask_when",
            say=Say(kind="phrase", text=phrase(_when_ask_key(state)), stage="diagnosis"),
        )
    if state.case.homework_asks >= _homework_asks_max(state):
        # They have been told twice and the answer is not readable. Asking again is pressure;
        # the honest end is a warm goodbye with the door open.
        rt.tracer.emit("case", move="callback", fault=state.case.fault, why="homework_untold")
        return TurnPlan(
            owner="closing",
            rule="case.later_assumed",
            action=Action(type="close", name="callback"),
            say=Say(
                kind="directive",
                goal="say warmly that they can call back any time if it does not help, then goodbye",
                stage="closing",
            ),
        )
    from ...contract.schema import ModuleCall

    call = ModuleCall(module="homework", args={"device": _device_type(state)})
    step = modules.plan_step(call, model=_device_model(state))
    state.case.awaiting = "later_agreed"
    state.case.homework_asks += 1
    state.diagnosis.pending_evidence_key = "later_agreed"
    rt.tracer.emit("case", move="homework", fault=state.case.fault)
    return TurnPlan(
        owner="procedure",
        rule="case.homework",
        say=Say(
            kind="directive",
            text=_homework_words(state, call),
            goal=step.goal if step else "agree what they will do when they are back",
            stage="diagnosis",
        ),
        awaiting="later_agreed",
    )


def _when_ask_key(state: Any) -> str:
    away = state.case.facts.get("_device_away")
    return f"modules.homework.when_ask_device.{away}" if away else "modules.homework.when_ask"


def _clarify_when(state: Any, rt: Any) -> TurnPlan | None:
    """„Kada galėsite prieiti?" got no time: the ladder. None when it told the time, or ended
    without one — the call back is agreed all the same, and the ticket says what is not known."""
    question = "_device_when" if state.case.facts.get("_device_away") else "_available_when"
    said = clarify.read(state)
    if said:
        state.case.facts["_available_when"] = said
        clarify.close(state)
        return None
    if not state.dialog.last_heard or state.turn.step_doing or _asks_us(state):
        return None
    if clarify.climb(state, rt, question) == "clarify_out":
        clarify.note_unclear(state, question, clarify.what(state, question))
        clarify.close(state)
        return None
    return _clarify_plan(state)


def _homework_asks_max(state: Any) -> int:
    """Two unreadable answers end the call kindly; „Nesupratau, ką man daryti?" is a question, not
    one of them: it gets the instruction once more."""
    read = (state.turn.perception or {}).get("turn_type")
    asks = read in ("question", "confusion") or guard.asks_back(state.dialog.last_heard)
    return 3 if asks else 2


def _read_homework_answer(state: Any, rt: Any) -> str | None:
    """The answer to „…Gerai?" after the homework, read with the homework module's own reader.

    Nothing read it: the step readers follow the CARD's step, and the homework is not one —
    the caller's „Gerai, tinka, paskambinsiu" got the homework again (eval S4c). A goodbye on
    this question is the consent (as the head rule already treats it).
    """
    from ...perceive.detectors import detect_farewell

    heard = state.dialog.last_heard or ""
    spec = catalog.module("homework")
    label = modules.label_from(spec.detector, heard) if spec and spec.detector else None
    said = (spec.answers.get(label) or "") if (spec and label) else ""
    value = said.split("=", 1)[1] if "=" in said else None
    words = {w.strip(".,!?…—-") for w in heard.lower().split()}
    if value is None and (words & set(vocab("homework_agree")) or detect_farewell(heard)):
        value = "yes"
    if value is not None:
        ledger.record_client(state, rt, "later_agreed", value)
        value = ledger.facts_of(state).get("later_agreed")  # None when the guard held it
    return value


def _hear_cannot_now(state: Any, rt: Any) -> bool:
    """„Nesu namuose", „esu darbe", „grįšiu po valandos" — at ANY question of the fix (N1).

    The Case used to learn `reachable=no` only from the answer to „ar galite prieiti?"; said
    while it asked about the lights or the bridge, it went unheard and the plan went on
    (live 2026-10-09: four times „nesu namuose", and the agent kept instructing). Returns
    True when the fact changed.
    """
    from ...perceive.detectors import detect_cannot_now

    heard = state.dialog.last_heard or ""
    if state.case.fault is None or state.ticket.stage or _not_mine(state):
        return False
    missing = _device_not_with_them(state)
    if not detect_cannot_now(heard) and not missing and state.turn.reply_status != "not_now":
        return False
    if not detect_cannot_now(heard) and not missing and _a_garble(heard):
        # Live 2026-11-24: „Lidu." (galiu) — the model's „not now" on a word nobody can read
        # became „Kada galėsite prieiti?". Patikslinti, ne spėti: the step asks again.
        rt.tracer.emit("case", move="garble_not_cannot", heard=heard)
        return False
    when = _when_from(heard)
    if when:
        state.case.facts["_available_when"] = when
    if missing:
        state.case.facts["_device_away"] = missing
    else:
        state.case.facts.pop("_device_away", None)
    changed = ledger.record_client(state, rt, "reachable", "no")
    if changed:
        rt.tracer.emit("case", move="cannot_now", fault=state.case.fault, when=when)
    return changed


def _device_not_with_them(state: Any) -> str | None:
    """„Neturiu to telefono" while a step on that device is out: which device it is."""
    from ...perceive.detectors import device_not_here

    call = _current(state)
    if call is None or not clarify.patient(call.module) or not _step_was_asked(state):
        return None
    device = str((call.args or {}).get("device") or "")
    return device if device_not_here(state.dialog.last_heard, device) else None


def instruction_out(state: Any) -> str | None:
    """The words of the instruction the caller was given and has not done yet."""
    from ..asked import CASE, out

    asked, call = out(state), _current(state)
    if asked is None or asked.owner != CASE or call is None or not _step_was_asked(state):
        return None
    step = modules.plan_step(call, model=_device_model(state))
    if step is None or step.kind != "instruct" or not step.text:
        return None
    # The Case's last words were this instruction, not a conclusion or an offer said over it.
    return step.text if step.text in ((state.case.said_mark or {}).get("words") or "") else None


def _has_the_device_now(state: Any) -> bool:
    """„Dabar jau turiu" to „Kada turėsite tą telefoną?"."""
    from ...perceive.detectors import starts_a_word

    heard = state.dialog.last_heard or ""
    return (
        bool(state.case.facts.get("_device_away"))
        and starts_a_word(heard, vocab("device_here"))
        and _when_from(heard) is None
        and _device_not_with_them(state) is None
    )


def _a_garble(heard: str | None) -> bool:
    """One or two words the engine cannot read as anything — not a yes, no or a time."""
    from ...perceive.detectors import detect_reach, detect_yes_no

    words = [w.strip(".,!?…") for w in (heard or "").lower().split()]
    if not words or len(words) > 2:
        return False
    if detect_yes_no(heard) is not None or detect_reach(heard) is not None:
        return False
    return not any(w.startswith(m) for w in words for m in vocab("reach_later_words"))


def _away_and_wants_technician(state: Any, rt: Any) -> TurnPlan | None:
    """„Negaliu, nesu namie. Atvažiuokit, sutvarkykit" — the caller cannot do the phone work
    now AND asks for the technician (#86, live 2026-11-23: they heard „Kada galėsite prieiti —
    šiandien ar vėliau?" and then „Ar tikrai norite baigti pokalbį?").

    Andrius (2026-11-23): while the cause is not clear, a technician is not registered at the
    first word — the caller hears what it costs them (a call back, a wait) and that a few steps
    usually do it, when they are back. Once; their answer decides."""
    s = state
    if s.ticket.stage or s.ticket.ticket_id or s.case.summarised or not s.case.in_progress:
        return None
    offered = s.case.facts.get("_away_offer")
    if offered and offered not in ("callback", "register", "unanswered"):
        return _answer_to_the_away_offer(state, rt, offered)
    if offered in ("callback", "register") or not guard.demands_ticket(s.dialog.last_heard):
        return None
    pending = _phone_work_left(state, s.case.fault)
    if pending is None:
        card = catalog.card(s.case.fault) if s.case.fault else None
        must = list(card.escalate.only_after or []) if card and card.escalate else []
        pending = must[0] if must else "reach"
    if offered == "unanswered":
        return _register_away(state, rt, pending)  # they heard the offer; now they ask clearly
    _new_offer(state)
    s.case.technician_offer = "answered"
    s.case.facts["_away_offer"] = pending
    rt.tracer.emit("case", move="away_offer", fault=s.case.fault, module=pending)
    return _phrase_plan("case.away_offer", "case.away_offer")


def _phrase_plan(rule: str, key: str) -> TurnPlan:
    from ...contract.locale import phrase

    return TurnPlan(
        owner="procedure", rule=rule, say=Say(kind="phrase", text=phrase(key), stage="diagnosis")
    )


def _answer_to_the_away_offer(state: Any, rt: Any, module: str) -> TurnPlan | None:
    """„Ar vis tiek registruoti meistrą?" — „paskambinsiu, kai grįšiu" / „ne": the call back
    (the instruction for later, then goodbye); „taip" / „registruokit": registered, and the
    ticket says the checks could not be done. Unclear: asked once more; a second unclear answer
    registers nothing (D-32) and goes back to „when can you get to it"."""
    s = state
    answer = guard.read_offer(s.dialog.last_heard, no=tuple(vocab("away_callback_words")))
    if answer == "no":
        s.case.facts["_away_offer"] = "callback"
        rt.tracer.emit("case", move="away_callback", fault=s.case.fault)
        ledger.record_client(state, rt, "later_agreed", "yes", confirmed=True)
        return _not_now_plan(state, rt, ledger.facts_of(state))
    if answer not in ("yes", "demand"):
        stays = _offer_stays(state, rt, answer, "case.away_offer", "case.away_offer_clarify")
        if stays is None:
            s.case.facts["_away_offer"] = "unanswered"
        return stays
    return _register_away(state, rt, module)


def _register_away(state: Any, rt: Any, module: str) -> TurnPlan:
    s = state
    s.case.facts["_away_offer"] = "register"
    s.case.facts["_phone_work_offer"] = "declined"
    s.case.facts["_phone_work_declined"] = module
    # Said as „nepatikrinta: routerio lemputės (negalėjote)" — not „nenorėjote".
    s.case.declined.append({"module": module, "how": "cant"})
    rt.tracer.emit("case", move="away_register", fault=s.case.fault, module=module)
    # They asked for a technician and confirmed it: their request, not „cannot do the steps".
    return _escalate(state, rt, s.case.fault, why="klientas_praso")


def _when_from(text: str) -> str | None:
    """When the caller can get to the device, as they said it („po valandos", „vakare")."""
    low = (text or "").lower()
    return next((m for m in vocab("available_when") if m in low), None)


def _when_note(state: Any) -> str:
    when = state.case.facts.get("_available_when")
    return f" — they said they can get to it {when}; repeat that time back to them" if when else ""


def _homework_words(state: Any, call: Any) -> str | None:
    """The instruction they were about to be given, framed for later.

    The words come from the two places that own them: the equipment catalogue (what to do)
    and the homework module (when, and the promise to call back).
    """
    later = modules.question_of(call, model=_device_model(state))
    doing = None
    for pending in (_current(state), _following(state)):
        # The caller is usually standing at the "can you reach it" question, so the thing
        # they were about to be asked to DO is the step after it.
        planned = modules.plan_step(pending, model=_device_model(state)) if pending else None
        if planned is not None and planned.kind == "instruct" and planned.text:
            doing = planned.text
            break
    if doing and later:
        return f"{doing} {later}"
    return later or doing


# --- learning a fact ------------------------------------------------------------------


def _not_mine(state: Any) -> bool:
    """This turn answered another phase's question (D-31): the Case does not read it."""
    from ..asked import case_owns_turn

    return bool(state.turn.ident_answer) or not case_owns_turn(state)


OVERHEARD = "overheard:"  # the `why` of a move that confirms an overheard fact


def _overheard_first(state: Any, move: Any, facts: dict[str, str]) -> Any:
    """A fact overheard while the caller answered another phase's question (D-31, 2.4.4) moves
    its own question to the front, asked as a confirmation; it decides nothing by itself."""
    if move.kind != "learn":
        return move
    from ...case import Move, open_candidates, sources_for
    from ...perceive import overheard

    unavailable = ledger.unavailable(state)
    for candidate in open_candidates(facts):
        card = catalog.card(candidate.fault)
        for fact in card.needs if card is not None else {}:
            if fact == move.fact or fact in facts or fact in unavailable:
                continue
            if overheard.heard(state, fact) is None:
                continue
            ask = next((s for s in sources_for(fact, card) if s.kind == "ask"), None)
            if ask is not None:
                return Move("learn", fact=fact, source=ask, why=f"{OVERHEARD} confirm it first")
    return move


def _learn(state: Any, rt: Any, move: Any, facts: dict[str, str]) -> TurnPlan:
    """Look, act together, or ask — whichever the index offered as cheapest."""
    source = move.source
    state.case.awaiting = move.fact
    if move.fault and source.kind == "ask":
        # The fault is settled and only its branch is still open: the caller hears what we
        # see on the line before the first question (Andrius, 2026-11-03: „patikrinau ryšį iki
        # jūsų ir matau…"). Live that day the first thing they heard was „visuose ar viename?".
        card = catalog.card(move.fault)
        if card is not None:
            _announce_finding(state, rt, card, facts)
    elif source.kind == "ask" and not move.why.startswith(OVERHEARD):
        # Several faults are still open: the caller hears what the line showed (or what we
        # just ruled out) before the question that separates them (contract §2.5). Not with
        # an overheard confirmation: that question is the reply's one thing to say.
        _announce_line(state, rt, facts)
    if source.kind == "probe":
        # The engine looks and decides again in the SAME turn: the caller is not asked to
        # wait for something we can read ourselves.
        return TurnPlan(
            owner="diagnosis",
            rule="case.probe",
            action=Action(type="tool", name=source.tool, args={"customer_id": _cid(state)}),
            say=Say(kind="none"),
            awaiting=move.fact,
            redecide_after_action=True,
        )
    if source.kind == "module":
        call = _call_for(source.module, state)
        return _module_plan(state, rt, call, facts, rule=f"case.learn.{source.module}")
    # The reading layer gives a short answer its meaning from the question that is out
    # ("Tik viename." only means fail_scope=one because that is what we asked).
    state.diagnosis.pending_evidence_key = move.fact
    from ...case import reason_for

    card = catalog.card(state.case.fault or move.fault)
    why = reason_for(move.fact, card)
    goal = f"learn {move.fact} — only the caller can tell us"
    if why:
        # A caller who knows WHY answers better, and follows the instruction that comes next.
        goal = f"{goal}. Say why in half a sentence: {why}"
    asked = state.case.asks.setdefault(move.fact, [])
    need = card.needs.get(move.fact) if card and move.fact else None
    looking = _wait_while_looking(state, rt, card, move, asked)
    if looking is not None:
        return looking
    if state.dialog.turn_count not in asked and not (asked and _still_on_it(state)):
        asked.append(state.dialog.turn_count)
        state.turn.asked_fact = move.fact
    words = maybe_phrase(source.ask)
    heard = _overheard_recheck(state, move.fact)
    ladder = clarify.current(state, move.fact)
    if ladder is not None and state.dialog.last_heard and not _asked_to_repeat(state):
        words = clarify.again(state, ladder)  # back to it after something else
        if not _asks_us(state):
            return _clarify_plan(state, words)
    if ladder is None and len(asked) > 1 and need is not None and need.again:
        # They answered about something else. The same sentence again is what makes an agent
        # sound like a machine — the card's second wording says it differently, usually with
        # an example of how to check (live 2026-09-23).
        words = _again_words(card, need, move.fact, facts) or words
        goal = f"{goal}. They did not answer this yet, so ask it DIFFERENTLY and say why it matters"
    if (
        words
        and card is not None
        and card.pace == "guided"
        and not finding_for_speaker(state)
        and not heard
    ):
        # A guided card's questions go out as written: the model turned „Kuriame įrenginyje
        # neveikia?" into „Ar kiti įrenginiai taip pat neveikia?", and the caller answered the
        # wrong question twice (live 2026-11-05). The finding goes first in the engine's own
        # words (`execute/say.py`); only a finding without them goes through the narrator.
        lead = _ask_lead(card, need, move.fact, facts) if len(asked) == 1 else ""
        return TurnPlan(
            owner="diagnosis",
            rule="case.ask",
            say=Say(kind="phrase", text=f"{lead} {words}".strip(), stage="diagnosis", written=True),
            awaiting=move.fact,
        )
    return TurnPlan(
        owner="diagnosis",
        rule="case.ask",
        say=Say(kind="directive", text=words, goal=goal, stage="diagnosis"),
        awaiting=move.fact,
    )


def _looking_now(state: Any, move: Any) -> bool:
    """The caller is going to look for the answer to a guided card's question already asked
    („Taip, pažiūrėsiu", „Palaukite"), within `step_doing_max` such turns in a row."""
    from ...contract import limits

    card = catalog.card(state.case.fault or move.fault)
    asked = state.case.asks.get(move.fact or "", [])
    if card is None or card.pace != "guided" or not asked:
        return False
    if asked[-1] == state.dialog.turn_count or not state.dialog.last_heard:
        return False
    if state.case.doing_turns >= limits.get("step_doing_max"):
        return False
    from ...perceive.detectors import INTENT_IN_PROGRESS

    # Only words that say they are looking: a noise or an „mhm" is asked again, not waited on.
    low = state.dialog.last_heard.lower()
    return state.dialog.last_intent == INTENT_IN_PROGRESS or any(
        m in low for m in vocab("in_progress")
    )


def _wait_while_looking(
    state: Any, rt: Any, card: Any, move: Any, asked: list[int]
) -> TurnPlan | None:
    """„Taip, pažiūrėsiu" to a guided card's question already asked: the caller goes to look,
    so the agent waits — „Gerai, palauksiu." — instead of asking again (contract 6.4). Past
    `step_doing_max` such turns in a row the question is asked again."""
    if card is None or not _looking_now(state, move):
        if asked and asked[-1] != state.dialog.turn_count:
            state.case.doing_turns = 0
        return None
    state.case.doing_turns += 1
    rt.tracer.emit("case", move="wait_looking", fact=move.fact, turns=state.case.doing_turns)
    return TurnPlan(
        owner="diagnosis",
        rule="case.wait_doing",
        say=Say(kind="phrase", text=_wait_words(state), stage="diagnosis", written=True),
        awaiting=move.fact,
    )


def _ask_lead(card: Any, need: Any, fact: str | None, facts: dict[str, str]) -> str:
    """What the question rests on, said back before it („Supratau — internetas neveikia
    telefone. O kitame įrenginyje…?", K10), so a wrong reading is corrected before we go on.
    Words: `pack.<fault>.<fact>.lead.<values of the facts its `when` names>`."""
    from ...contract.locale import phrase_or
    from ...contract.schema import Condition

    if need is None or not need.when or not fact:
        return ""
    values = [facts.get(Condition.parse(t).fact) for t in need.when]
    if not all(values):
        return ""
    return phrase_or(f"pack.{card.fault}.{fact}.lead.{'.'.join(values)}", None) or ""


def _again_words(card: Any, need: Any, fact: str | None, facts: dict[str, str]) -> str | None:
    """The card's second wording, named for what its question rests on when the locale has it:
    `pack.<fault>.<fact>.again_on.<values of the facts its `when` names>` („kompiuteryje ar
    kitame telefone" for a phone, never the device that fails), else `again`."""
    from ...contract.locale import phrase_or
    from ...contract.schema import Condition

    values = [facts.get(Condition.parse(t).fact) for t in need.when] if fact else []
    if values and all(values):
        own = phrase_or(f"pack.{card.fault}.{fact}.again_on.{'.'.join(values)}", None)
        if own:
            return own
    return maybe_phrase(need.again)


def _overheard_recheck(state: Any, fact: str | None) -> bool:
    """The caller mentioned this fact while answering another question: the question says what
    we heard and asks them to confirm it („Minėjote, kad … — ar teisingai?")."""
    from ...fact_catalog import said_back
    from ...perceive import overheard

    note = overheard.heard(state, fact) if fact else None
    words = said_back(fact, note.value) if note is not None else None
    if not words:
        return False
    state.turn.directives.recheck = {"faktas": words}
    return True


def _unchecked_words(state: Any) -> str:
    """What we could not check together, and what we are working with instead.

    The caller hears it before anything is asked of them or registered in their name: an
    assumption said out loud can be corrected, a silent one cannot (Andrius, 2026-09-23).
    """
    from ...facts import gloss

    bits = []
    for fact, value in (state.case.assumed or {}).items():
        said = gloss(fact, value)
        if said:
            bits.append(said)
    left_out = {d.get("fact") for d in state.case.declined}
    unclear = clarify.still_unclear(state)
    bits += unclear.values()
    for fact in state.case.unavailable or []:
        if fact in unclear:
            continue
        if fact in (state.case.assumed or {}) or fact in left_out:
            continue  # a step they declined is said as such („nepatikrinta: …")
        card = catalog.card(state.case.fault)
        need = card.needs.get(fact) if card else None
        label = maybe_phrase(need.ask) if need else None
        if label:
            bits.append(label)
    return "; ".join(bits)


def _asks_max() -> int:
    from ...contract import limits

    return int(limits.get("case_fact_asks_max"))


def _assume(state: Any, rt: Any, move: Any) -> bool:
    """Carry the call forward on the card's own assumption, and remember to say it."""
    card = catalog.card(state.case.fault or move.fault)
    need = card.needs.get(move.fact) if card and move.fact else None
    if need is None or not need.assume:
        return False
    return ledger.record_assumed(state, rt, move.fact, need.assume)


def _asked_enough(state: Any, move: Any) -> bool:
    """Has this fact already been asked as often as we may ask?

    Only a QUESTION counts: a probe costs the caller nothing and a module is something we do
    together, so neither wears out. Words that do not answer it climb the ladder; this counts
    the asks a silent caller gets (`silence_repeat_max`).
    """
    from ...contract import limits

    if move.source is None or move.source.kind != "ask" or not move.fact:
        return False
    if _looking_now(state, move):
        return False  # „Taip, pažiūrėsiu": they are finding out — wait, do not assume
    if state.dialog.last_heard:
        return False
    return len(state.case.asks.get(move.fact, [])) >= limits.get("silence_repeat_max")


def _call_for(module: str, state: Any):
    """A module run to LEARN something: the device is whatever the line shows the caller
    has, so `check_lights` asks about the box they actually own."""
    from ...contract.schema import ModuleCall

    return ModuleCall(module=module, args={"device": _device_type(state)})


# --- running a solution ---------------------------------------------------------------


def _still_on_it(state: Any) -> bool:
    """„Patikrinsiu", „palaukit", „mhm", a noise — the caller is still on the question, so
    asking it again does not count as asked twice (live 2026-11-04: „Nežinau… Patikrinsiu" and
    an „A. A." made the engine assume and jump ahead while the caller was going to look)."""
    from adapters.asr.lt_text import is_asr_noise

    from ...perceive.detectors import INTENT_IN_PROGRESS

    heard = (state.dialog.last_heard or "").strip()
    if not heard:
        return False  # silence has its own patience; it is not an answer either
    if clarify.bare_answer(state):
        return False  # „Taip" to the ladder's choice names no option
    if is_asr_noise(heard) or state.dialog.last_intent == INTENT_IN_PROGRESS:
        return True
    low = heard.lower()
    if any(m in low for m in vocab("in_progress")):
        return True
    words = [w.strip(".,!?…") for w in low.split() if w.strip(".,!?…")]
    return len(words) <= 2 and all(w in vocab("barge_consent_tokens") for w in words)


MAX_REBRANCHES = 2


def _branch_changed(state: Any, rt: Any, facts: dict[str, str]) -> bool:
    """The facts now lead to another branch of the same card than the one being walked.

    „Kompiuteryje veikia" said after the engine had assumed one device only: the branch is
    chosen again from what the caller said (live 2026-11-04). Since stage 4 (2026-11-11) this
    holds after something was DONE too — „telefonas" → Wi-Fi did not help → „niekas neveikia"
    goes to the router, not on through the phone's ladders. What already ran is skipped in the
    new branch (`_done_before`), and a card is re-branched at most `MAX_REBRANCHES` times."""
    if state.case.fault is None or state.case.solution is None:
        return False
    card = catalog.card(state.case.fault)
    if card is None:
        return False
    from ...case import branch_of
    from ...contract.schema import Condition

    current = state.case.solution
    broken = any(Condition.parse(t).holds(facts) is False for t in card.solution[current].when)
    found = branch_of(card, facts, ledger.unavailable(state))
    target = found[0] if found else None
    if not broken and (target is None or target == current):
        return False
    count = state.case.rebranched.get(card.fault, 0)
    if count >= MAX_REBRANCHES:
        rt.tracer.emit("case", move="rebranch_limit", fault=card.fault, was=current, to=target)
        return False
    state.case.rebranched[card.fault] = count + 1
    rt.tracer.emit("case", move="rebranch", fault=state.case.fault, was=current, to=target)
    _forget_other_devices_system(state, rt, card.solution[current].when, facts)
    state.case.solution, state.case.step = None, 0
    state.case.awaiting, state.case.step_said = None, -1
    state.case.retrying = False
    return True


def _forget_other_devices_system(
    state: Any, rt: Any, was: list[str], facts: dict[str, str]
) -> None:
    """„Ai ne, kompiuteryje neveikia": the system we heard was the old device's — „Samsung"
    says nothing about the computer. It is forgotten with its asks, so the new device's system
    question is asked afresh (S6)."""
    from ...contract.schema import Condition

    old = next(
        (c.value for c in map(Condition.parse, was) if c.fact == "fail_device" and not c.negated),
        None,
    )
    if not old or old == facts.get("fail_device") or "device_os" not in state.case.facts:
        return
    state.case.facts.pop("device_os", None)
    facts.pop("device_os", None)
    state.case.assumed.pop("device_os", None)
    state.case.asks.pop("device_os", None)
    state.case.asks.pop("_device_os_said", None)
    state.case.said = [f for f in state.case.said if f != "device_os"]
    (state.diagnosis.evidence or {}).pop("device_os", None)
    rt.tracer.emit("case", move="forget", fact="device_os", was=old)


def _cause_fact(call: Any) -> str | None:
    """`fixes: pack.healthy_to_router.cause.router_reboot` → `tried_router_reboot`."""
    fixes = getattr(call, "fixes", None)
    return f"tried_{fixes.rsplit('.', 1)[-1]}" if fixes else None


def _fix_did_not_help(state: Any, rt: Any, call: Any, *, by_words: bool = False) -> str:
    """A fix check came back negative (stage 4, 2026-11-11).

    What did not help becomes a FACT the cards can reason over (`tried_<cause>=failed`), and
    the case is judged again before the next step: the card may rule itself out, or the facts
    may now lead to another branch. Only when neither happens does the card go on."""
    rt.tracer.emit("case", move="fix_check_negative", fault=state.case.fault)
    fact = _cause_fact(call)
    if fact and state.case.facts.get(fact) != "failed":
        state.case.facts[fact] = "failed"
        rt.tracer.emit("facts", source="engine", changed={fact: "failed"})
    facts = ledger.facts_of(state)
    if _ruled_out_now(state, facts) or _branch_changed(state, rt, facts):
        if state.case.solution is not None:  # ruled out: the card is dropped
            _drop_card(state, rt, "did_not_help")
        if by_words:
            state.case.moved_on_turn = state.dialog.turn_count
        return "reopen"
    return _advance(state, rt, by_words=by_words)


def _step_key(call: Any) -> str:
    return f"{call.module}:{(call.args or {}).get('device', '')}"


def _mark_done(state: Any, call: Any) -> None:
    if call is not None and call.module != "verify":
        key = _step_key(call)
        if key not in state.case.done_steps:
            state.case.done_steps.append(key)


def _done_before(state: Any, call: Any, facts: dict[str, str]) -> bool:
    """After a rebranch: was this step already done in this call? Then the new branch passes
    over it — the caller is not asked to reconnect the same phone twice. A check goes with
    the step it checks, and a fix check whose fix already failed is not run again."""
    if not state.case.rebranched.get(state.case.fault or ""):
        return False
    if call.module == "verify":
        fact = _cause_fact(call)
        if fact and facts.get(fact) == "failed":
            return True
        return state.case.skipped_done == state.case.step - 1
    if _is_escalate(call) or catalog.module(call.module) is None:
        return False
    spec = catalog.module(call.module)
    if spec.kind not in ("action", "instruct"):
        return False  # a question is passed over by its answer, not by having been asked
    return _step_key(call) in state.case.done_steps


def _hear_late_answer(state: Any, rt: Any) -> None:
    """A question we gave up on and ASSUMED, answered later („Aa, kompiuteryje veikia"): the
    caller's word replaces the assumption. Read with the card's own answer words."""
    if not state.case.assumed or state.case.fault is None or not state.dialog.last_heard:
        return
    if state.turn.contradiction_answer or _not_mine(state):
        return
    from ...evidence import heard_in_passing, read_pending_answer, spec_for

    client = (spec_for(state.case.fault) or {}).get("client") or {}
    for fact in list(state.case.assumed):
        item = heard_in_passing(client.get(fact))
        value = read_pending_answer(fact, state.dialog.last_heard, item)
        if value and ledger.record_client(state, rt, fact, value):
            state.case.assumed.pop(fact, None)
            state.case.unavailable = [f for f in state.case.unavailable if f != fact]
            rt.tracer.emit("case", move="late_answer", fact=fact, value=value)


def _understood(state: Any) -> str:
    """„Supratau — kituose įrenginiuose veikia, o telefone ne." The branch's first step says
    back what the caller told us, so a mistake is corrected before anything is done
    (Andrius, 2026-11-04). Words: `pack.<fault>.understood.<the values of the facts the branch
    names>` — a `!=` condition names its fact too: „telefone, kitame veikia" is
    `understood.phone.one` („Vadinasi, routeris veikia, bėda telefone.", K10)."""
    from ...contract.locale import phrase_or
    from ...contract.schema import Condition

    card = catalog.card(state.case.fault) if state.case.fault else None
    if card is None or state.case.solution is None or state.case.step != 0:
        return ""
    facts = state.case.facts
    named = [Condition.parse(t).fact for t in card.solution[state.case.solution].when]
    values = [facts[f] for f in named if facts.get(f)]
    return phrase_or(f"pack.{card.fault}.understood.{'.'.join(values)}", None) or ""


def _begin(state: Any, rt: Any, fault: str | None, facts: dict[str, str]) -> None:
    """Start the fault's solution: the branch whose conditions the facts satisfy."""
    card = catalog.card(fault) if fault else None
    if card is None:
        return
    from ...contract.schema import Condition

    for index, solution in enumerate(card.solution):
        conditions = [Condition.parse(t) for t in solution.when]
        if all(c.holds(facts) is True for c in conditions) and solution.steps:
            state.case.fault, state.case.solution, state.case.step = fault, index, 0
            state.case.awaiting = None
            clarify.close(state)
            state.case.step_said = -1  # the diagnosis questions were not this step's
            state.case.dead_end_step = -1  # a dead end seen while diagnosing is not this step's
            state.case.guide_step, state.case.guide_said = 0, -1
            # The fault the Case settled on IS the call's verdict — what the record, the
            # ticket and the eval all read (wave 4: the tree that used to name it is gone).
            network = state.diagnosis.verdicts.setdefault("network", {})
            if network.get("reason") != fault:
                network["reason"] = fault
                rt.tracer.emit("verdict", reason=fault, source="card")
            _announce_finding(state, rt, card, facts)
            rt.tracer.emit("case", move="begin", fault=fault, solution=index)
            return


def announce(state: Any, rt: Any, fault: str) -> None:
    """Work out and hold this fault's finding, for a path that does not run through the Case.

    The TV-with-no-card road (`execute/diagnosis.py`) registers a ticket without ever asking
    the Case anything, so the caller heard "priežastis telefonu nenustatyta" with no word of
    what HAD been checked (live 2026-09-23).
    """
    card = catalog.card(fault)
    if card is not None:
        _announce_finding(state, rt, card, ledger.facts_of(state))


def _announce_finding(state: Any, rt: Any, card: Any, facts: dict[str, str]) -> None:
    """Say what we found before asking for anything.

    A caller who does not know WHY does not follow the instruction (Andrius, 2026-09-22), so
    the turn that starts a fix also carries the finding: what we see, and what it means. The
    facts are the card's own reasons (`when`), glossed for a person; the conclusion is the
    card's. The narrator says it through the `explain_finding` skill (wave 2b).
    """
    from ...contract.locale import maybe_phrase
    from ...facts import summary

    if _not_about_the_connection(state):
        return  # a finding is news only to a caller asking about the connection
    pivot = _pivot_words(state, card.fault)
    if card.fault in state.case.announced and not pivot:
        return  # a finding is news once
    conclusion = maybe_phrase(card.explain.get("conclusion"))
    if pivot:
        # The direction changed: what we ruled out and the new conclusion are the two
        # sentences there is room for before the question (contract §2.5).
        seen = ""
    else:
        reasons = [str(c.fact) for c in (judge(card, facts).why and _reasons(card))]
        # Plus whatever else the card says is worth telling (the honest ending matches on
        # nothing, yet the caller must hear that the line up to their flat was checked).
        seen = summary(facts, reasons + [f for f in card.explain_facts if f not in reasons])
    if not seen and not conclusion and not pivot:
        return
    if card.fault not in state.case.announced:
        state.case.announced.append(card.fault)
    told = {
        "anksciau": pivot,
        "faktai": seen,
        "isvada": conclusion or "",
        "solutions": "",
        "offer": "",
        # What the caller could not tell us and what we are assuming instead — said out loud,
        # so they can correct it before anything is done in their name.
        "prielaida": _unchecked_words(state),
    }
    told["told"] = _told_words(card, pivot, told["prielaida"])
    state.turn.directives.findings = told
    # It is also kept OUTSIDE the turn: if another rule owns this turn (the name question, the
    # ticket intro), the finding is said with that reply instead of being lost.
    state.case.finding = told
    rt.tracer.emit("case", move="finding", fault=card.fault, facts=seen, pivot=bool(pivot))


def _told_words(card: Any, pivot: str, unchecked: str) -> str:
    """The finding in the engine's own words (contract §2.5, T40): the card's `explain.told`,
    after a dropped card led by what we ruled out. Empty when there are no
    written words for it (an assumption to say out loud, a card without `told`): then the
    speaker words it, as before."""
    from ...contract.locale import maybe_phrase, template

    if unchecked:
        return ""
    told = maybe_phrase(card.explain.get("told")) or ""
    if not pivot:
        return told
    # After a dropped card: what we ruled out, then the card's own words without their „I
    # checked the line" opening — never the raw conclusion, which may say what the engine
    # holds back until it is checked („sugedęs" before the lights).
    opening = template("case.line_told").split("{faktai}")[0]
    rest = told[len(opening) :] if told.startswith(opening) else told
    if not rest:
        return pivot
    return f"{pivot} {rest[0].upper()}{rest[1:]}"


def finding_words(state: Any) -> str | None:
    """The finding this reply opens with, when the engine has its words (S1, T40)."""
    found = state.turn.directives.findings or state.case.finding
    return (found or {}).get("told") or None


def finding_for_speaker(state: Any) -> bool:
    """A finding is due that only the speaker can word (no engine words for it)."""
    found = state.turn.directives.findings or state.case.finding
    return bool(found) and not found.get("told")


LINE = "_line"  # the `announced` mark of the line finding


def _announce_line(state: Any, rt: Any, facts: dict[str, str]) -> None:
    """What the line check showed, before the first question that separates several faults —
    or, after a card was dropped, what we ruled out. Said once; a card's own finding
    replaces it once a card is settled."""
    from ...facts import summary

    if _not_about_the_connection(state) or state.turn.directives.findings:
        return
    pivot = _pivot_words(state, None)
    first = LINE not in state.case.announced and not state.case.announced
    seen = summary(facts, narration.get().line_facts) if first and not pivot else ""
    if not seen and not pivot:
        return
    if LINE not in state.case.announced:
        state.case.announced.append(LINE)
    told = {"anksciau": pivot, "faktai": seen, "isvada": "", "solutions": "", "offer": ""}
    told["told"] = pivot or phrase("case.line_told", faktai=seen)
    state.turn.directives.findings = told
    state.case.finding = told
    rt.tracer.emit("case", move="finding", fault=None, facts=seen, pivot=bool(pivot))


def _drop_card(state: Any, rt: Any, how: str) -> None:
    """The card we worked on is no longer the hypothesis: forget its place, remember that it
    was dropped and how — the next narration says so before the new direction."""
    rt.tracer.emit("case", move="ruled_out", fault=state.case.fault)
    if state.case.fault:
        state.case.dropped = {"fault": state.case.fault, "how": how}
    state.case.fault, state.case.solution, state.case.step = None, None, 0
    state.case.awaiting, state.case.awaiting_probe = None, False
    state.case.guide_step, state.case.guide_said = 0, -1
    state.case.line_at, state.case.doing_turns = None, 0
    state.case.fix_said = None
    clarify.close(state)
    from .. import hypothesis

    hypothesis.over(state, rt, "another_fault")


def _pivot_words(state: Any, new_fault: str | None) -> str:
    """„Tai nepadėjo, vadinasi, bėda ne X." — once, from the dropped card's own words
    (`verdict.<fault>.not`), and only when the new direction is another card."""
    from ...contract.locale import phrase_or

    dropped = state.case.dropped
    if not dropped:
        return ""
    state.case.dropped = None  # said now, or never: the same card came back
    if dropped.get("fault") == new_fault:
        return ""
    how = dropped.get("how") or "did_not_help"
    ne = phrase_or(f"verdict.{dropped.get('fault')}.not", None)
    return phrase(f"case.pivot.{how}", ne=ne) if ne else phrase(f"case.pivot.{how}_plain")


def _reasons(card: Any) -> list:
    """The conditions the card itself names — what we would tell the caller we saw."""
    from ...contract.schema import Condition

    return [Condition.parse(text) for text in card.when.all + card.when.any]


def _following(state: Any):
    """The step after the one we are on (what the caller was about to be asked to do)."""
    card = catalog.card(state.case.fault)
    if card is None or state.case.solution is None:
        return None
    steps = card.solution[state.case.solution].steps
    index = state.case.step + 1
    return steps[index] if index < len(steps) else None


def _current(state: Any):
    """The module call this turn is on, or None when the solution is finished."""
    card = catalog.card(state.case.fault)
    if card is None or state.case.solution is None:
        return None
    steps = card.solution[state.case.solution].steps
    if state.case.step >= len(steps):
        return None
    step = steps[state.case.step]
    if state.case.retrying and step.on_fail is not None:
        return step.on_fail  # the card's clarified second attempt
    return step


def _diagnose_quietly(state: Any, rt: Any, facts: dict[str, str]) -> None:
    """The silent half of the Case: settle the card and hold its finding, say nothing.

    The finding is NOT lost — `state.case.finding` carries it into the reply the
    identification rule is building, which is how the caller hears what the line showed in
    the same breath as the answer to their own question.
    """
    if state.case.fault is not None or _not_about_the_connection(state):
        return
    move = next_move(facts, unavailable=ledger.unavailable(state))
    if move.kind == "solve" and move.fault and move.fault not in state.case.spent:
        _begin(state, rt, move.fault, facts)


def _not_about_the_connection(state: Any) -> bool:
    """The call is a request (a bill, a registration's status), so the line is not its subject.

    The background reading still arrives, but what it shows is no news to this caller: on a
    billing call they heard "problema tikriausiai kliento pusėje" (eval R1, 2026-11-09). Nothing
    is marked as announced, so a connection problem raised later still gets its finding.
    """
    from ...intents import problem_policy

    problem = state.intake.problem_type
    return bool(problem) and problem_policy(problem) in ("register", "answer")


def _ruled_out_now(state: Any, facts: dict[str, str]) -> bool:
    """Does the card we are working on now rule ITSELF out?

    `rules_out` is read when a card is chosen; a fact that arrives later (the caller plugs a
    different device into the line, the neighbours' outage is confirmed) makes the same card
    wrong, and nothing was re-reading it.
    """
    from ...contract.schema import Condition

    card = catalog.card(state.case.fault)
    if card is None or not card.rules_out:
        return False
    return any(Condition.parse(text).holds(facts) is True for text in card.rules_out)


def _absorb(state: Any, rt: Any, facts: dict[str, str]) -> str:
    """Did the step we are on finish?

    A verification is settled by its own evidence (the probe). A question is settled by the
    fact arriving. An instruction is settled by the caller SAYING they did it — which is
    the one thing the engine cannot read from the line.

    Returns "waiting", "moved", "solved", "failed", "handed_over" or "escalating".
    """
    call = _current(state)
    if call is not None:
        _tick_waiting(state, rt, call)
    if call is None:
        if state.case.summarised:
            # Išvada jau pasakyta — šis skambutis eina pas meistrą. Be šito ėjimas po išvados
            # grįždavo į „žingsnių nebėra, vadinasi išspręsta" ir agentas pasakydavo, kad
            # internetas veikia (7c banga).
            return "handed_over" if state.ticket.stage else "escalating"
        return "solved" if state.case.fault and state.case.solution is not None else "waiting"
    if (
        call is not None
        and call.module == "guide"
        and state.case.guide_said != state.case.guide_step
    ):
        # This written step has not been SAID yet, so nothing the caller says can finish it.
        # The mark is set when the reply is built (`speak/context_card.py`), never when the plan
        # is made: on a turn the identification rule owned, the guide plan existed, was never
        # spoken, and the caller's next words skipped the first step (2026-09-23).
        rt.tracer.emit(
            "case", move="guide_wait", at=state.case.guide_step, said=state.case.guide_said
        )
        return "waiting"
    if state.turn.contradiction_answer:
        return "waiting"  # these words answered the contradiction question, not the step
    if _not_mine(state):
        # This utterance answered an IDENTIFICATION question („Taip, kitas šeimos nario
        # vardu"): it is not the answer to the Case's step (N2, live 2026-10-09: read as
        # „yes, I can reach the router"). The Case may still speak this turn — it just does not
        # take these words.
        return "waiting"
    if _is_escalate(call) and state.ticket.stage:
        # The technician has been asked for and the contact dialogue is collecting the
        # details: the Case has nothing left to add, and re-planning the same step made the
        # agent promise "užregistruosiu meistrą" on every turn of that dialogue.
        return "handed_over"
    if _action_ran(state, call):
        # An engine action needs nothing from the caller: once its tool has actually run the
        # step is done. Measured on the tool COUNTER, because a planned action may never run
        # (a scripted reply overrode the plan and the engine walked past the bind).
        spec = catalog.module(call.module)
        if call.module == "bind" and state.turn.tool_ok.get(spec.tool or ""):
            ledger.record_bound(state, rt, str((call.args or {}).get("device") or ""))
        if spec.announce and state.turn.tool_ok.get(spec.tool or ""):
            # It ran in this turn and the turn goes on to the check (#152): the check says it.
            state.turn.action_done = {
                "module": call.module,
                "device": str((call.args or {}).get("device") or ""),
            }
        return _advance(state, rt)
    if state.case.awaiting_probe:
        return "waiting"  # its own reading has not come back yet
    if _claim_unseen(state, rt, call, facts):
        return "claim_unseen"
    claim = state.case.claimed or {}
    if claim.get("how") == "insisted" and claim["module"] == call.module and _step_was_asked(state):
        claim["how"] = "told"  # asked to do it again: from here on the line tells
    if claim.get("how") == "insisted" and _verify_must_be_told(state, call):
        return "claim_insisted"
    if (state.case.claimed or {}).get("how") == "told" and _step_was_asked(state):
        # The answer to „Perkrovimo nematau. Ar galite dabar…?"
        if _claims_it_was_done(state, _claimed_step(state)):
            walked = _jumped_ahead(state, rt)
            if walked is not None:
                return walked
        if call.module == "reach" and clarify.bare_ack(state.dialog.last_heard):
            ledger.record_client(state, rt, "reachable", "yes", confirmed=True)
            return _advance(state, rt, by_words=True)
    seen = _line_shows_it_done(state, rt, call, facts)
    if seen is not None:
        return seen
    if _step_was_asked(state) and clarify.bare_answer(state):
        return _answer_was_unclear(state, rt, call)  # „Taip" to „dabar ar vėliau?"
    if state.turn.taken_back and not state.turn.step_doing:
        return _answer_was_unclear(state, rt, call)  # „Dega… ai ne, čia televizorius"
    if state.turn.step_held:
        # Still doing it: nothing this turn, nor a „neveikia" said before this step, judges the
        # step (#172).
        return "waiting"
    back = _not_done_yet(state, rt, call)
    if back is not None:
        return back
    hedge = _caller_hedges(state, rt, call)
    if hedge is not None:
        return hedge
    works = _works_now(state, rt, call)
    if works is not None:
        return works
    if not call.args.get("evidence"):
        held = _ask_held_result(state, rt, call)
        if held is not None:
            return held
    facts = ledger.facts_of(state)
    settled = modules.step_done(call, facts)
    if settled is True and call.args.get("ask") and not _verify_must_be_told(state, call):
        # THE GUARD (Andrius, 2026-10-13): the line showing it works is half of it — the
        # caller's own answer is the other half. „Vis tiek neveikia" / „vėl nebeveikia" means
        # the fault is NOT fixed; an answer that says neither is asked again, simply.
        said = _caller_on_the_check(state, rt, call, facts)
        if said == "no":
            rt.tracer.emit("case", move="check_denied_by_caller", step=state.case.step)
            if getattr(call, "fixes", None):
                return _fix_did_not_help(state, rt, call)  # the fix check found nothing
            return _retry_or_give_up(state, rt)
        if said is None:
            held = _ask_held_result(state, rt, call)
            return held if held is not None else _answer_was_unclear(state, rt, call)
        state.case.confirming = None
    if settled is True and getattr(call, "fixes", None) and not _verify_must_be_told(state, call):
        # A FIX CHECK came back (v3 stage 4): the fault is solved by what the caller just did,
        # and the cause is known — it goes into the conclusion they hear.
        state.case.cause = call.fixes
        rt.tracer.emit("case", move="fixed_by", fault=state.case.fault, cause=call.fixes)
        return "solved"
    if settled is True:
        if _verify_must_be_told(state, call):
            # Įrodymas yra, bet klientas jo dar NEIŠGIRDO. Gyvai 2026-10-02: po pririšimo
            # telemetrija jau rodė `device_seen=yes, traffic=flowing`, patikra užsidarė tylėdama,
            # ir tą patį ėjimą kortelė nuėjo į eskalaciją — klientas išgirdo tik „telefonu
            # neišspręsime", o paskui dar ir kad internetas neveiks, nors kompiuteris jau buvo
            # pririštas. Andrius (2026-09-28): *„turėtų pasakyti, kad matau, jog srautas atsirado,
            # ir pasiklausti kliento — įsitikinti, ar problema išspręsta."*
            return "waiting"
        return _advance(state, rt)
    if settled is False:
        if state.dialog.last_intent == "in_progress" or (
            _model_says_not_an_answer(state) and not _says_the_failure(state)
        ):
            # Linija dar nerodo pokyčio, bet klientas dar DARO („ir rodo atsiverti…") — išvadų
            # dabar neskubam (Andrius, 2026-10-05: *„kad agentas neskubėtų su veiksmais ir
            # nenubėgtų į išvadas"*).
            return "waiting"
        if getattr(call, "fixes", None):
            # The fix check did not bring the line back: that is information, not a spent
            # card — the case is judged again, and the card goes on (v3 stage 4).
            return _fix_did_not_help(state, rt, call)
        return _retry_or_give_up(state, rt)
    if (
        catalog.module(call.module).kind == "instruct"
        and _step_was_asked(state)
        and _fix_took(call, facts)
    ):
        # A fix that was said and now no longer applies because of what the caller did („Wi-Fi
        # įjungtas", #154): it took — the check after it goes next, not past it.
        rt.tracer.emit("case", move="fix_took", module=call.module)
        return _advance(state, rt, by_words=True)
    if _skip_now(call, facts, fixed=_fix_just_said(state, call)):
        # It stopped applying while it was out („Neturiu kompiuterio" to „įkiškite laidą į
        # kompiuterį", live 2026-10-14: the same step was confirmed twice, then booked as done).
        state.case.confirming = None
        rt.tracer.emit("case", move="no_longer_applies", module=call.module)
        moved = _advance(state, rt, ran=False)
        state.case.reflect = None  # it did not happen — the demo line must not show it either
        return moved
    if state.case.confirming and state.case.confirming.get("step") == state.case.step:
        if not _check_denied(state, call) and not _confirmation_passed(state, rt):
            return _read_confirmation(state, rt, call)
    state.case.confirming = None  # the step it was about is behind us
    works = _works_said_at_a_step(state, rt, call) if _step_was_asked(state) else None
    if works is None:
        works = _ask_held_result(state, rt, call)
    if works is not None:
        return works
    later = _heard_later(state, rt)
    if later:
        facts = ledger.facts_of(state)
        readiness = (
            call.module in _READINESS and state.case.awaiting and state.case.awaiting not in facts
        )
        if _step_was_asked(state) and (readiness or _asks_its_own_question(state, call)):
            # „Patikrinau, WiFi įjungtas" to „ar galite pasižiūrėti?" / „Išjungtas" to „Ar
            # matote „Wi-Fi“?": they have looked — the step is answered by the answer to the
            # NEXT one (eval S9, S9b).
            if readiness:
                ledger.record_client(
                    state, rt, state.case.awaiting, _done_value(state.case.awaiting)
                )
            rt.tracer.emit("case", move="ready_by_answer", module=call.module, heard=later)
            moved = _advance(state, rt, by_words=True)
            _say_back_heard(state)
            return moved
    walked = _jumped_ahead(state, rt)
    if walked is not None:
        return walked
    if state.case.moved_on_turn == state.dialog.turn_count:
        return "waiting"  # their words already moved us once this turn
    # A module that asks reads its OWN answer (the generic policies own their questions) — but
    # ONLY when that question was actually asked. A plan can be built and never spoken (the
    # identification or ticket rule owns the turn), and then its readers meet an answer to a
    # different question: live 2026-09-30 „Ne, tai mano vardu, Giedriaus vardu" was read as
    # `lights=no`, the lights question counted as answered, and the agent jumped to the power
    # lead without ever asking what the caller saw.
    if _step_was_asked(state) and call.module not in _CANNOT_IS_THE_ANSWER:
        # A refusal word wins over a bare „ne": „Ne, nesakysiu" to the lights question is not
        # „not lit" (2026-10-14).
        refused = _step_refused(state, rt, call)
        if refused is not None:
            return refused
        if state.turn.reply_status == "pushback" and _pushback_once(state):
            # „O kam to reikia?" questions the step, it does not decline it: they hear why, and
            # the same step stands (2026-11-06).
            rt.tracer.emit("case", move="pushback", module=call.module)
            return "pushback"
    if _step_was_asked(state) and not _model_says_not_an_answer(state):
        # Kontekstą turintis skaitymas viršesnis už bekontekstį: jei jis sako, kad klientas dar
        # daro arba klausia atgal, tai nei žodynas, nei euristikos žingsnio nejudina. „Einu
        # pasižiūrėti, ar tas kompiuteris veikia" žodynui atrodo „turi kompiuterį" (paminėtas ir
        # nepaneigtas), bet tai dar ne atsakymas (7b banga).
        read = modules.read_answer(call, state.dialog.last_heard, device=_device(state))
        if read is not None:
            fact, value = read
            ledger.record_client(state, rt, fact, value)
            facts = ledger.facts_of(state)
            held = _ask_held_result(state, rt, call)
            if held is not None:
                return held
        # What the CALLER owns, beside what their answer MEANS: the lights they see are
        # theirs, `wan_link` is the line's, and only the first settles a question we asked.
        own = modules.client_fact(call, state.dialog.last_heard)
        if own is not None:
            ledger.record_client(state, rt, own[0], own[1])
            facts = ledger.facts_of(state)
        # Antra eilė po žodyno (7 banga): tą patį sakinį to paties ėjimo supratimo kvietimas
        # perskaitė ŽINODAMAS, ko paklausėme, ir grąžino etiketę iš UŽDARO šio modulio sąrašo.
        # Žodynas lieka pirmas (jis nemokamas ir tikslus), bet jo tyla nebėra aklavietė:
        # 2026-10-01 „Neturiu." ir „tik telefonas" žodynui nereiškė nieko, ir klausimas
        # kartojosi tris kartus.
        if state.case.awaiting and state.case.awaiting not in facts:
            model = _model_read(state, rt, call)
            if model is not None and call.module == "reach" and _a_garble(state.dialog.last_heard):
                # „Lidu." (live 2026-11-24): a word nobody can read is no answer to confirm.
                rt.tracer.emit("case", move="garble_reask", module=call.module)
                return _answer_was_unclear(state, rt, call)
            if model is not None:
                # Only the model read it — no word of theirs says so. Ask, do not guess
                # (Andrius, 2026-10-12; eval S4: „Vis tiek nedega" became „the lead was out").
                return _park_a_guess(state, rt, call, model[0], model[1])
            else:
                _note_reader_silent(state, rt, call)
        system = _system_not_told(state, rt, call)
        if system is not None:
            return system
    awaited = state.case.awaiting
    confirming = _confirms_hypothesis(call)
    if confirming and awaited and not _client_said(state, awaited):
        # Hipotezę patvirtinantį klausimą užskaito TIK paties kliento atsakymas. Nei „taip,
        # padariau", nei linijos duomenys, nei bendras „gerai" nepasako, ar lemputė dega —
        # 2026-10-01 gyvai tokiu neaiškiu atsakymu buvo peršokta prie maitinimo klausimo, o
        # paskui gedimas konstatuotas be lempučių. Perklausiame paprastai.
        return _answer_was_unclear(state, rt, call)
    if awaited and awaited in facts:
        if awaited == "restored" and getattr(call, "fixes", None) and not call.args.get("evidence"):
            # A fix check only the caller can answer (nothing on the line shows a phone's
            # Wi-Fi): „veikia" solves the fault with its cause, „ne" sends the card on.
            if facts[awaited] == "yes":
                state.case.cause = call.fixes
                rt.tracer.emit("case", move="fixed_by", fault=state.case.fault, cause=call.fixes)
                return "solved"
            return _fix_did_not_help(state, rt, call, by_words=True)
        if awaited == "restored" and facts[awaited] == "no":
            # Their own answer says it did not work: the card decides what that means.
            return _retry_or_give_up(state, rt)
        if awaited == "reachable" and facts[awaited] == "no":
            return "not_now"  # „Ne, negaliu": when they can, not the step that needs them there
        return _advance(state, rt, by_words=True)
    if call.module == "guide" and _walk_brought_nothing(state, call):
        # „Ne, vis tiek neveikia" to the document's last action: there is no action left to say,
        # and the check after it decides by the line.
        rt.tracer.emit("case", move="walk_failed", at=state.case.guide_step)
        return _advance(state, rt, by_words=True)
    if call.module == "guide" and _answered_the_written_step(state):
        # A written step is walked by TELLING them one action and hearing what happened. Any
        # substantive answer — "radau", "pasirinkau", "atsidarė langas" — finishes that action;
        # waiting for the word "padariau" left the agent re-wording the same line while the
        # caller was already two actions ahead (live 2026-09-30).
        return _advance(state, rt, by_words=True)
    if call.module == "guide" and _action_not_finished(state):
        return "waiting"
    if confirming:
        return _answer_was_unclear(state, rt, call)
    if _model_says_not_an_answer(state):
        # Kontekstą turintis skaitymas pasakė, kad klientas dar daro arba klausia atgal. Tada
        # bekontekstės euristikos („veikia" sakinyje = rezultatas) nebeturi teisės pajudinti
        # žingsnio: „Einu pasižiūrėti, ar tas kompiuteris veikia" nėra sutikimas su tiltu.
        # The model says the same of words about something else: those are the ladder's turn.
        if state.turn.reply_status != "doing" and _said_nothing_we_read(state, call):
            return _answer_was_unclear(state, rt, call)
        return "waiting"
    if (
        _step_was_asked(state)
        and call.module not in _OS_QUESTIONS  # „Patikrinau" names no system
        and not _model_says_still_working(state)
        and (_reported_done(state) or _model_reports_done(state) or _reported_outcome(state, call))
    ):
        # They DID it. That answers any question about being able to (live S6: "ištraukiau
        # iš routerio ir įkišau atgal" against "can you get to it now" — the engine waited
        # three turns for a yes it no longer needed) and finishes an instruction.
        if not (_reported_done(state) or _reported_outcome(state, call)):
            from ...perceive.detectors import says_done_action

            if _does_not_see_it(state, call):
                return "waiting"  # „Mygtukų nematau" is a no: said another way, not „padarėte?"
            if says_done_action(state.dialog.last_heard):
                pass  # their own words say it is done („Patikrinau…", eval S9)
            elif _bare_acknowledgement(state) or state.dialog.last_intent == "in_progress":
                # „Gerai" to an instruction is „ok, doing it", not „done" — wait, do not ask
                # whether it is done (eval S4b under 6a: two extra turns of „Ar jau padarėte?").
                return "waiting"
            else:
                # The model's word alone (eval S4: „Neturiu kito routerio, tik kompiuterį" read
                # as „done" — and the demo powered the router on for it). Ask first.
                return _park_a_guess(state, rt, call, None, None)
        if awaited:
            from ...perceive.evidence import can_mean

            if not can_mean(state, awaited, _done_value(awaited), state.dialog.last_heard):
                return _answer_was_unclear(state, rt, call)
            ledger.record_client(state, rt, awaited, _done_value(awaited))
            if (state.turn.held_fact or {}).get("fact") == awaited:
                return _answer_was_unclear(state, rt, call)  # the guard did not take it as said
        return _advance(state, rt, by_words=True)
    if _said_nothing_we_read(state, call):
        return _answer_was_unclear(state, rt, call)
    return "waiting"


# --- facts heard out of turn, the caller's doubt, and a „why?" (2026-11-06) ------------------

# Readers whose words NAME the thing („įjungtas", „savo tinklas", „įkištas") — only these may
# read a later step's answer out of turn. Every other reader falls back to a bare „taip", and
# „taip" belongs to the question that was asked.
_AHEAD_DETECTORS = ("switched", "wifi_network", "power_cable")


def _without_polarity(text: str) -> str:
    from ...fact_catalog import content_words

    return content_words(text)


def _later_awaits(state: Any) -> dict[str, Any]:
    """fact -> step call, for the asks AFTER the current step of this branch."""
    out: dict[str, Any] = {}
    steps = _solution_steps(state)
    for call in steps[state.case.step + 1 :]:
        plan = modules.plan_step(call)
        if plan is not None and plan.kind == "ask" and plan.awaits and plan.awaits not in out:
            out[plan.awaits] = call
    return out


def _heard_later(state: Any, rt: Any) -> list[str]:
    """Answers to LATER steps of this branch the caller gave this turn.

    Two readers, one rule: what the perception pass wrote with a quote (it now may write any
    fact a caller can state — `fact_catalog`), and the later step's OWN vocabulary when its
    words name the thing. What lands is in the ledger; the step itself passes itself over when
    it comes (`_client_said`). Said back to the caller, so a misreading is corrected at once.
    """
    if _not_mine(state) or not state.dialog.last_heard:
        return []
    later = _later_awaits(state)
    if not later:
        return []
    turn = state.dialog.turn_count
    heard = [
        key
        for key, entry in (state.diagnosis.evidence or {}).items()
        if key in later and entry.get("turn") == turn and key in state.case.facts
    ]
    from ...fact_catalog import hedged

    text = state.dialog.last_heard or ""
    content = _without_polarity(text)
    if content and _step_was_asked(state):
        for fact, call in later.items():
            if fact in heard or _client_said(state, fact):
                continue
            spec = catalog.module(call.module)
            if spec is None or spec.detector not in _AHEAD_DETECTORS:
                continue
            if spec.detector == "switched" and modules.label_from("lights", text):
                continue  # „dega žalia" is the router's lights, not a switch
            read = modules.read_answer(call, content, device=_device(state))
            if read is None or read[0] != fact:
                continue
            if hedged(text):
                state.case.hedged[fact] = {"value": read[1], "quote": text, "turn": turn}
                continue
            if ledger.record_client(state, rt, fact, read[1]):
                heard.append(fact)
    if heard:
        rt.tracer.emit("case", move="heard_ahead", facts=heard)
        for fact in heard:
            if fact not in state.turn.said_back:
                state.turn.said_back.append(fact)
    return heard


def _caller_hedges(state: Any, rt: Any, call: Any) -> str | None:
    """„Lyg ir veikia", „turbūt dega" — the answer to THIS step, said with the caller's doubt.

    Their doubt is not a fact: it may not settle the step or close the call. What they seem to
    say is reminded and asked about; once they choose or look, what they say is taken.
    """
    from ...fact_catalog import hedged

    fact = state.case.awaiting
    if not fact or not _step_was_asked(state) or _not_mine(state):
        return None
    turn = state.dialog.turn_count
    held = state.case.hedged.get(fact)
    value = held.get("value") if held and held.get("turn") == turn else None
    if value is None and hedged(state.dialog.last_heard):
        read = modules.read_answer(call, state.dialog.last_heard, device=_device(state))
        if read is not None and read[0] == fact:
            value = read[1]
            state.case.hedged[fact] = {
                "value": value,
                "quote": state.dialog.last_heard,
                "turn": turn,
            }
    if value is None:
        return None
    ladder = clarify.open_ladder(state)
    one_way = guard.fact_held(
        fact, str(value), state.dialog.last_heard, asked=True, fixing=ledger.fixing_words(state)
    )
    patient = clarify.patient(call.module)
    asked = clarify.key_of(state, fact)
    looked = ladder is not None or state.case.doubt_asked == asked
    if looked and not one_way:
        # Asked to choose or to look, and still in doubt: what they say is taken, unless it ends
        # the fix (D-32).
        rt.tracer.emit("case", move="hedge_taken", fact=fact, value=value)
        state.case.hedged.pop(fact, None)
        ledger.record_client(state, rt, fact, str(value))
        return None
    rt.tracer.emit("case", move="hedge_held", fact=fact, value=value)
    if patient:
        state.case.doubt_asked = asked  # the step is asked again in its other words
    state.case.hedged.pop(fact, None)
    return _answer_was_unclear(state, rt, call, value=str(value))


def _works_now(state: Any, rt: Any, call: Any) -> str | None:
    """„Taip, dabar veikia" said BEFORE the check was asked (finding #57, eval S9).

    A check only the caller can answer (a phone's Wi-Fi) is answered by them now. A check the
    line reads is left to the line, so a reboot is never declared a success on words alone
    (Andrius, 2026-10-13).
    """
    if _not_mine(state):
        return None
    if call.module == "verify" and _step_was_asked(state):
        return None  # asked: its answer is read the usual way
    entry = (state.diagnosis.evidence or {}).get("restored") or {}
    if state.case.facts.get("restored") != "yes" or entry.get("turn") != state.dialog.turn_count:
        return None
    if call.module == "verify":
        # The check is due but not yet asked, and they said it first (eval S9c, 2026-11-11:
        # „gedimo nebėra, viskas susitvarkė" was answered with „ar dabar veikia?").
        check = call
    else:
        steps = _solution_steps(state)
        at = next(
            (i for i in range(state.case.step + 1, len(steps)) if steps[i].module == "verify"),
            None,
        )
        if at is None:
            return None
        check = steps[at]
    if check.args.get("evidence"):
        # The LINE reads this check: the steps before it (a reboot the demo must reflect) run
        # in their order, and the probe decides — words alone never close it.
        return None
    rt.tracer.emit("case", move="works_now", fault=state.case.fault)
    if getattr(check, "fixes", None):
        state.case.cause = check.fixes
    return "solved"


def _check_ahead(state: Any) -> Any:
    """The check of this branch that comes next, or None."""
    steps = _solution_steps(state)
    return next((s for s in steps[state.case.step + 1 :] if s.module == "verify"), None)


def _works_not_quite(state: Any, rt: Any, call: Any) -> str | None:
    """„Veikia, bet lėtai", „kartais veikia": it works, but not as it should, so nothing is solved.
    Slow or breaking off goes to a colleague at once; a „kartais" or a „tik" is asked about once."""
    if _not_mine(state) or state.turn.step_doing or state.turn.step_held:
        return None
    asked = call.module == "verify" and _step_was_asked(state)
    how = guard.how_it_works(
        state.dialog.last_heard, asked=asked, fixing=ledger.fixing_words(state)
    )
    if how is None:
        return None
    if not asked:
        check = call if call.module == "verify" else _check_ahead(state)
        if check is None or check.args.get("evidence"):
            return None  # the line reads the check ahead
    ledger.forget(state, "restored")
    if how in (guard.SOMETIMES, guard.SOME):
        clarify.ask_how(state, rt, how)
        return "clarify"
    state.case.facts["_result_how"] = how
    return "works_badly"


def _hear_how(state: Any, rt: Any) -> TurnPlan | None:
    """The answer to „visą laiką ar kartais dingsta?": all the time ends the fix, anything else
    but a question of theirs or a „palaukit" goes to a colleague with what they said."""
    how = clarify.asked_how(state)
    call = _current(state)
    if how is None or call is None or state.turn.step_doing or _says_in_progress(state):
        return None
    if _asks_us(state) or state.turn.goodbye_unsure or state.dialog.end_confirm_pending:
        return None
    heard = state.dialog.last_heard
    if not heard or guard.demands_ticket(heard) or _asked_to_repeat(state):
        return None
    said = clarify.read(state)
    worse = guard.how_it_works(heard, asked=True, fixing=ledger.fixing_words(state))
    if worse in (guard.SLOW, guard.DROPS):
        how, said = worse, "no"
    elif how == guard.SOMETIMES and said is None and guard.denies_the_result(heard):
        clarify.close(state)
        return None  # „Ne, vėl neveikia": the check's own answer, read the usual way
    clarify.close(state)
    rt.tracer.emit("case", move="how_heard", how=how, value=said)
    if said == "yes" and guard.tail(heard) is None:
        if _result_confirmed(state, rt, call) == "solved":
            return _resolved(state, rt)
        return None
    state.case.facts["_result_how"] = how
    return _works_badly(state, rt)


def _works_badly(state: Any, rt: Any) -> TurnPlan:
    """A colleague reviews it, with the caller's own „lėtai" or „kartais" on the ticket."""
    how = state.case.facts["_result_how"]
    rt.tracer.emit("case", move="works_badly", how=how, heard=state.dialog.last_heard)
    clarify.close(state)
    state.case.confirming = None
    state.case.facts["_result_said"] = phrase(f"case.clarify.how.{how}.ticket")
    if _technician_follows(state):
        # The temporary internet is no fix: how well it works does not change who has to come.
        state.case.facts.pop("_result_how")
        while _current(state).module != "escalate":
            _advance(state, rt, by_words=True)
        return _step_plan(state, rt, _current(state), ledger.facts_of(state))
    return _hand_to_a_colleague(state, rt, _current(state), "neaiskus_rezultatas")


def _technician_follows(state: Any) -> bool:
    """The caller's device was bound to the line for the time being, and the branch goes on to a
    technician whatever the check says."""
    ahead = _solution_steps(state)[state.case.step :]
    return _bridge_bound(state, ledger.facts_of(state)) and any(
        step.module == "escalate" for step in ahead
    )


def _ask_held_result(state: Any, rt: Any, call: Any) -> str | None:
    """A „veikia" the guard held (D-32): the ladder asks what they mean. None when there is
    nothing to ask — nothing was held, or the line will read the check ahead."""
    not_quite = _works_not_quite(state, rt, call)
    if not_quite is not None:
        return not_quite
    asked = call.module == "verify" and _step_was_asked(state)
    held = state.turn.held_fact
    if asked and held is None and state.case.facts.get("restored") is None:
        why = guard.not_the_result(
            state.dialog.last_heard, asked=True, fixing=ledger.fixing_words(state)
        )
        if why and _model_read(state, rt, call) == ("restored", "yes"):
            held = {"fact": "restored", "value": "yes", "why": why}
    if held is None or held["fact"] != "restored" or _not_mine(state):
        return None
    if held["why"] == guard.TAKEN_BACK:
        return _answer_was_unclear(state, rt, call) if asked else None
    if not asked:
        check = call if call.module == "verify" else _check_ahead(state)
        if check is None or check.args.get("evidence") or held["why"] == "other_thing":
            return None  # „Veikia televizorius" out of turn says nothing about the internet
    if asked:
        return _answer_was_unclear(state, rt, call)
    branch = f"{state.case.fault}.{state.case.solution}"
    if state.case.guard_asked == branch:
        return None
    state.case.guard_asked = branch
    return _park(state, rt, call, "restored", "yes")


def _check_denied(state: Any, call: Any) -> bool:
    """„Neveikia" to „Sakėte, kad internetas veikia…" at the check itself is the check's own
    answer: read the usual way. A bare „ne" only says we understood them wrong."""
    from ...perceive.detectors import bare_yes_no

    if state.case.confirming.get("fact") != "restored" or call.module != "verify":
        return False
    if state.case.confirming.get("turn") == _utterance_mark(state):
        return False
    if bare_yes_no(state.dialog.last_heard):
        return False
    return modules.read_answer(call, state.dialog.last_heard) == ("restored", "no")


def _result_confirmed(state: Any, rt: Any, call: Any) -> str:
    """„Taip" to „internetas dabar veikia — ar teisingai?": the check's answer."""
    ledger.record_client(state, rt, "restored", "yes", confirmed=True)
    state.case.facts["_restored_step"] = str(state.case.step)
    check = call if call.module == "verify" else _check_ahead(state)
    fixes = getattr(check, "fixes", None) if check is not None else None
    if call.module == "verify" and not fixes:
        return _advance(state, rt, by_words=True)
    if fixes:
        state.case.cause = fixes
    return "solved"


def _pushback_once(state: Any) -> bool:
    """A „why?" is explained once per step; asked again, the step is simply asked."""
    key = f"pushback.{state.case.fault}.{state.case.step}"
    count = state.case.refused.get(key, 0)
    state.case.refused[key] = count + 1
    return count == 0


def _pushback_plan(state: Any, rt: Any) -> TurnPlan:
    """Why this step matters, in one sentence — then the same step. Not a refusal."""
    call = _current(state)
    step = modules.plan_step(call, model=_device_model(state)) if call is not None else None
    why = _why_words(state, state.case.awaiting) or (step.goal if step else "")
    return TurnPlan(
        owner="procedure",
        rule="case.pushback",
        say=Say(
            kind="directive",
            text=step.text if step else None,
            goal=(
                "they ask why this is needed — they have not refused. Say plainly, in one "
                "sentence, why this step matters"
                + (f" ({why})" if why else "")
                + " — then ask the same thing once more. No technician, no pressure"
            ),
            stage="diagnosis",
        ),
        awaiting=state.case.awaiting,
    )


# --- what the caller has actually told us, and where they have walked to -------------------


def _model_read(state: Any, rt: Any, call: Any) -> tuple[str, str] | None:
    """Atsakymas į ŠĮ klausimą, perskaitytas to paties ėjimo supratimo kvietime.

    Tai ne naujas kvietimas: `perceive` kiekvieną ėjimą paduoda modeliui šio žingsnio
    variantus (`perceive/evidence.py::_case_step_options`) ir gauna
    `{label, is_answer, internally_inconsistent, confidence}`. Čia tik nusprendžiama, ar tuo
    pasitikėti, ir etiketė verčiama faktu modulio taisyklėmis.

    Trys atsisakymo atvejai, kurie NĖRA „nesupratau": `label="unclear"` (modelis sąžiningai
    nepriskyrė), `is_answer=false` (klientas dar daro arba klausia atgal) ir sakinys, kuris
    pats sau prieštarauja.
    """
    from ...contract import limits
    from ...perceive.detectors import answer_words

    read = (state.turn.perception or {}).get("step") or {}
    label = str(read.get("label") or "")
    if not label or label == "unclear" or not read.get("is_answer"):
        return None
    if read.get("internally_inconsistent"):
        return None
    confidence = float(read.get("confidence") or 0.0)
    if confidence < limits.get("reading_confirm_confidence"):
        return None
    answer = modules.answer_from_label(call, label, device=_device(state))
    if answer is None:
        return None
    if label == "no" and not _heard_a_negation(answer_words(state.dialog.last_heard)):
        # Modelis gali atverti duris, bet ne užverti jų be kliento žodžio. Eval D8: į „Visuose"
        # (atsakymą apie įrenginius) modelis atsakė, kad klientas prie routerio prieiti NEGALI —
        # pasitikėjimas 1,0 — ir skambutis nuėjo į namų darbus. Lietuviškas atsakymas „ne" beveik
        # visada nešasi neiginį; be jo tai spėjimas, ir klausiame iš naujo (7e banga).
        rt.tracer.emit("case", move="model_no_without_words", module=call.module, label=label)
        return None
    from ...perceive.detectors import INTENT_IN_PROGRESS

    if state.dialog.last_intent == INTENT_IN_PROGRESS:
        # „Palaukite, einu prie routerio" is somebody on their way, not a yes (live 2026-10-12:
        # the agent said „palauksiu" and gave the lights step in the same breath).
        rt.tracer.emit("case", move="model_while_in_progress", module=call.module, label=label)
        return None
    rt.tracer.emit(
        "case",
        move="read_by_model",
        module=call.module,
        label=label,
        confidence=round(confidence, 2),
        sets=f"{answer[0]}={answer[1]}",
    )
    return answer


def _utterance_mark(state: Any) -> list[int]:
    return clarify.mark(state)


def _park(state: Any, rt: Any, call: Any, fact: str | None, value: str | None) -> str:
    """Hold a reading only the model made (fact None = done) and climb the ladder with it: the
    caller hears it back once; the same guess again asks the question itself."""
    question = clarify.question_id(fact, call.module)
    status = clarify.climb(state, rt, question, value if fact else clarify.DONE)
    if status == "confirm":
        state.case.confirming = {
            "step": state.case.step,
            "fact": fact,
            "value": value,
            "turn": _utterance_mark(state),
        }
    return status


def _park_a_guess(state: Any, rt: Any, call: Any, fact: str | None, value: str | None) -> str:
    """A reading only the model made is said back when the caller's words are about it. „Neturiu
    kito routerio" is not „kitoje rozetėje nedega": the choice is asked instead."""
    if clarify.is_about(state, clarify.question_id(fact, call.module), value):
        return _park(state, rt, call, fact, value)
    rt.tracer.emit("case", move="guess_dropped", fact=fact, value=value)
    return _answer_was_unclear(state, rt, call)


def _confirmation_passed(state: Any, rt: Any) -> bool:
    """„… — ar teisingai?" was followed by „palaukit" and now by something else than a bare yes or
    no: the caller went on doing, so their words are read afresh, not as the old question's
    answer. „Ar veikia?" itself stays with the guard, which holds it to clear words."""
    from ...perceive.detectors import bare_yes_no

    held = state.case.confirming or {}
    if not held.get("waited") or held.get("fact") == "restored" or state.turn.step_held:
        return False
    if bare_yes_no(state.dialog.last_heard):
        return False
    rt.tracer.emit("case", move="confirm_passed", fact=held.get("fact"), value=held.get("value"))
    return True


def _read_confirmation(state: Any, rt: Any, call: Any) -> str:
    """The caller's answer to „Sakėte, kad …?" — yes takes the reading, no drops it.

    „Taip" answers OUR question, not the step's (a yes/no step would read it as its own yes).
    After a no, their own words may still carry the answer: „Ne, jis įkištas".
    """
    from ...perceive.detectors import bare_yes_no, detect_yes_no
    from ...resolution import Outcome

    held = state.case.confirming or {}
    if held.get("turn") == _utterance_mark(state):
        return "confirm"  # asked this very turn — nothing to read yet
    fact, value = held.get("fact"), held.get("value")
    heard = state.dialog.last_heard or ""
    answer = detect_yes_no(heard)
    if fact == "restored" and value == "yes" and answer is not Outcome.NO:
        # „Dabar veikia" is a yes; „Taip, bet lėtai" is no clear one to a one-way step.
        own_device = ledger.fixing_words(state)
        said_yes = (
            answer is Outcome.YES
            or guard.not_the_result(heard, asked=True, fixing=own_device) is None
        )
        clear = said_yes and guard.confirms_the_result(heard, fixing=own_device)
        answer = Outcome.YES if clear else None
    # „Ne, ne įkišau, nes neturiu" holds „įkišau" — a no is never a done-report (live
    # 2026-10-14: the ticket said „prijungėme kompiuterį" for a caller with no computer).
    if answer is Outcome.YES or (
        fact is None and answer is not Outcome.NO and _reported_done(state)
    ):
        state.case.confirming = None
        rt.tracer.emit("case", move="confirmed", fact=fact, value=value)
        if fact == "restored" and value == "yes":
            return _result_confirmed(state, rt, call)
        if fact:
            ledger.record_client(state, rt, fact, value, confirmed=True)
        elif state.case.awaiting:
            ledger.record_client(state, rt, state.case.awaiting, _done_value(state.case.awaiting))
        return _advance(state, rt, by_words=True)
    own = None
    if fact and not bare_yes_no(heard):  # „Ne" is about our sentence, not the step's no
        own = modules.read_answer(call, heard, device=_device(state))
    if own == ("restored", "yes"):
        own = None  # only a clear yes ends the fix
    # Their own words settle it either way — the guess in their words is a yes, another
    # value is the correction; a „ne" with the guess's own value in it is a denial.
    if own is not None and own[0] == fact and not (answer is Outcome.NO and own[1] == value):
        state.case.confirming = None
        rt.tracer.emit("case", move="confirm_own_words", fact=fact, value=own[1])
        ledger.record_client(state, rt, fact, own[1])
        return _advance(state, rt, by_words=True)
    if _asks_us(state) or _model_says_still_working(state):
        held["turn"] = _utterance_mark(state)
        return "waiting"  # their question first; the reading still waits for its answer
    state.case.confirming = None
    denied = answer is Outcome.NO
    rt.tracer.emit(
        "case", move="confirm_denied" if denied else "confirm_unclear", fact=fact, value=value
    )
    if denied and not fact:
        return "waiting"  # not done yet — the step stays
    return _answer_was_unclear(state, rt, call)  # ask the question itself, simply


def _confirm_plan(state: Any, rt: Any) -> TurnPlan:
    """„Sakėte, kad … Kalbate apie …?" — the ladder's first rung."""
    ladder = state.case.clarify
    return TurnPlan(
        owner="procedure",
        rule="case.confirm",
        say=Say(kind="phrase", text=clarify.words(state, ladder), stage="diagnosis", written=True),
        awaiting=state.case.awaiting,
    )


def _clarify_plan(state: Any, text: str | None = None) -> TurnPlan:
    """The ladder's choice or its third question, in written words."""
    ladder = state.case.clarify
    fact = None if ladder["question"].startswith("_") else ladder["question"]
    if fact:
        state.case.awaiting = fact
        state.diagnosis.pending_evidence_key = fact
        state.dialog.awaiting = fact
    return TurnPlan(
        owner="procedure",
        rule="case.clarify",
        say=Say(
            kind="phrase",
            text=text or clarify.words(state, ladder),
            stage="diagnosis",
            written=True,
        ),
        awaiting=fact,
    )


def _clarify_out(state: Any, rt: Any) -> TurnPlan:
    """The ladder ended without an answer: what stayed unclear is written down and a colleague
    reviews it — or, for the paid help, nothing is registered."""
    question = state.case.clarify["question"]
    why = clarify.why(question)
    rt.tracer.emit("case", move="clarify_out", question=question, why=why)
    clarify.close(state)
    call = _current(state)
    if why == "conclude":
        state.case.facts[question] = "no"
        state.case.derived.append(question)
        _advance(state, rt, ran=False)
        return _step_plan(state, rt, _current(state), ledger.facts_of(state))
    clarify.note_unclear(state, question, clarify.what(state, question))
    offer = (clarify.config().get("optional") or {}).get(question)
    if offer:
        # Nobody agreed to the offer, so its steps are left out and the card ends its own way.
        state.case.facts[offer] = "no"
        state.case.derived.append(offer)
        _advance(state, rt, ran=False)
        while (step := _current(state)) and modules.plan_step(step).awaits == offer:
            _advance(state, rt, ran=False)  # not offered: we do not know they could take it
        return plan(state, rt)
    if question == "restored":
        state.case.facts["_result_said"] = state.dialog.last_heard or ""
    return _hand_to_a_colleague(state, rt, call, why)


def _hand_to_a_colleague(state: Any, rt: Any, call: Any, why: str) -> TurnPlan:
    """The registration in this same turn: its first words say what stayed unclear, so the
    conclusion gets no turn of its own."""
    if call is not None and call.module not in state.case.did:
        # It was tried: `escalate.only_after` must not lead back to the same step.
        state.case.did.append(call.module)
    card = catalog.card(state.case.fault) if state.case.fault else None
    told = _summary_words(state, card, ledger.facts_of(state))
    state.case.summarised = state.case.summary_said = True
    state.case.summary = told or None
    state.case.facts["_escalate_why"] = why
    return _escalate(state, rt, state.case.fault, why=why)


def _hear_the_confirm(state: Any, rt: Any) -> None:
    """A clear yes to „Ar gerai supratau, kad …?" writes the card's fact, also one that names the
    thing again („Taip, routerį"). A yes with something else in it („Taip, bet tik laidą") or a
    doubt said again goes on up the ladder."""
    ladder = clarify.asks_to_confirm(state)
    if ladder is None or _asks_us(state) or state.turn.taken_back:
        return
    from ...perceive.detectors import bare_yes_no, detect_yes_no, without_words
    from ...resolution import Outcome

    fact, value = ladder["question"], ladder["value"]
    heard = without_words(state.dialog.last_heard, vocab("router_names"))
    if detect_yes_no(heard) is not Outcome.YES or not bare_yes_no(heard):
        return
    rt.tracer.emit("case", move="confirmed", fact=fact, value=value)
    clarify.close(state)
    ledger.record_client(state, rt, fact, value, confirmed=True)


def _hear_the_choice(state: Any, rt: Any) -> TurnPlan | None:
    """The answer to the ladder's choice or third question, in the words it offered. „Lėtai" is
    an answer too: it works, but not as it should, and a colleague reviews it."""
    ladder = clarify.open_ladder(state)
    if ladder is None or state.turn.step_doing or _says_in_progress(state):
        return None
    if clarify.asked_how(state):
        return None  # `_hear_how` read it
    if state.turn.taken_back or guard.tail(state.dialog.last_heard) is not None:
        return None  # „Dega… ai ne, čia televizorius": the readers of a correction decide
    question, heard = ladder["question"], state.dialog.last_heard
    said = clarify.read(state)
    if said in (None, clarify.TOLD) or _asks_us(state):
        return None
    if said == clarify.SLOW:
        state.case.facts["_result_how"] = guard.SLOW
        return _works_badly(state, rt)
    if said == clarify.NOT_YET:
        state.turn.step_held = state.turn.step_doing = True  # the agent waits (`step_doing_max`)
        return None
    if question.startswith("_step_"):
        state.turn.done_report_key = question
        return None
    if question in ("_available_when", "_device_when"):
        return None  # read where the time is asked
    call = _current(state)
    own = modules.read_answer(call, heard, device=_device(state)) if call is not None else None
    if own is not None and own[0] == question and own != ("reachable", "no"):
        return None  # the step's own reader knows these words
    if question == "restored" and said == "yes" and not _stands_as_working(state):
        return None
    rt.tracer.emit("case", move="choice_heard", fact=question, value=said)
    ledger.record_client(state, rt, question, said, confirmed=True)
    if question == "restored" and state.case.facts.get("restored") == said:
        state.case.facts["_restored_step"] = str(state.case.step)
    return None


def _wait_on_the_conflict(state: Any, rt: Any) -> TurnPlan | None:
    """„Palaukit" to „Kaip yra iš tiesų?": we wait. Past the cap the question is said again, and
    past its own cap the fact stays unclear."""
    from .. import hypothesis

    c = state.diagnosis.contradiction
    if c is None or c.kind != "conflict" or not c.asked or not guard.waits(state.dialog.last_heard):
        return None
    held = _wait_on_a_question(state, rt, "fact_conflict")
    if held is None and not hypothesis.say_again(state, c):
        hypothesis.give_up(state, rt, c)
    return held


def _said_again(state: Any) -> bool:
    """The conflict question went out before and is due once more."""
    c = state.diagnosis.contradiction
    return c is not None and c.kind == "conflict" and not c.asked and c.asks > 0


def _ask_unsettled(state: Any, rt: Any) -> TurnPlan | None:
    """„Pirmiau supratau, kad dega, o dabar — kad nedega" got no value: the ladder goes on from
    its choice. A question without a ladder is asked again by its own step."""
    from ...perceive.detectors import detect_step_refusal

    heard = state.dialog.last_heard
    leaving = state.turn.goodbye_unsure or state.dialog.end_confirm_pending
    wants_out = guard.demands_ticket(heard) or detect_step_refusal(heard)
    fact = state.turn.unsettled_fact
    if fact is not None:
        if leaving or wants_out or not clarify.has_ladder(fact):
            _back_to_the_question(state, rt, fact)
            return None
        status = clarify.climb(state, rt, fact)
        state.case.clarify["unsettled"] = True
    else:
        ladder = clarify.open_ladder(state)
        if ladder is None or not ladder.get("unsettled"):
            return None
        fact = ladder["question"]
        if fact in state.case.said:
            clarify.close(state)
            return None
        if not heard or leaving or state.turn.step_doing or _says_in_progress(state):
            return None
        if _asks_us(state) or wants_out:
            clarify.close(state)
            _back_to_the_question(state, rt, fact)
            return None
        status = clarify.climb(state, rt, fact)
    # The step that was out is not what the next words answer.
    state.case.step_said, state.case.guide_said = -1, -1
    return _clarify_out(state, rt) if status == "clarify_out" else _clarify_plan(state)


def end_the_conflict(state: Any, rt: Any, reason: str) -> None:
    """The caller wants something else than to say which of their two values is true: the question
    is over, and the fact is asked again if the fix goes on."""
    from .. import hypothesis

    fact = hypothesis.over(state, rt, reason)
    if fact is not None:
        _back_to_the_question(state, rt, fact)


def _back_to_the_question(state: Any, rt: Any, fact: str) -> None:
    """The fact is open again: back to the step that asks for it, or to the card's own question
    when the branch was chosen by it. A fact nothing asks for simply stays unknown."""
    from ...contract.schema import Condition

    state.case.asks.pop(fact, None)
    state.case.unavailable = [f for f in state.case.unavailable if f != fact]
    card = catalog.card(state.case.fault) if state.case.fault else None
    if card is None or state.case.solution is None:
        return
    steps = _solution_steps(state)
    for index in range(min(state.case.step, len(steps) - 1), -1, -1):
        plan_ = modules.plan_step(steps[index])
        if plan_ is not None and plan_.kind == "ask" and plan_.awaits == fact:
            state.case.step, state.case.step_said, state.case.awaiting = index, -1, None
            # Its answer is gone, so it does not count as work already done (`only_after`).
            state.case.did = [m for m in state.case.did if m != steps[index].module]
            rt.tracer.emit("case", move="back_to_step", module=steps[index].module, fact=fact)
            return
    chosen_by = {Condition.parse(t).fact for t in card.solution[state.case.solution].when}
    if fact in chosen_by:
        state.case.rebranched[card.fault] = state.case.rebranched.get(card.fault, 0) + 1
        state.case.solution, state.case.step = None, 0
        state.case.step_said, state.case.awaiting = -1, None
        rt.tracer.emit("case", move="branch_open", fact=fact)


def _stands_as_working(state: Any) -> bool:
    """„Greitai" to „greitai, lėtai ar visai neatsidaro?" ends the fix only without a doubt, a
    correction, a „bet" or a „kartais" (D-32)."""
    from ...fact_catalog import hedged
    from ...perceive.detectors import correction

    heard = state.dialog.last_heard or ""
    return not (
        hedged(heard)
        or correction(heard) is not None
        or guard.limited(heard, fixing=ledger.fixing_words(state))
    )


def _asks_us(state: Any) -> bool:
    """The caller asked something or did not follow: they get their answer first, and the
    ladder stays where it is."""
    turn_type = str((getattr(state.turn, "understanding", None) or {}).get("type") or "")
    return (
        turn_type in ("question", "confusion")
        or state.dialog.last_intent in ("question", "confused")
        or guard.asks_back(state.dialog.last_heard)
    )


def _says_in_progress(state: Any) -> bool:
    """„Dar kraunasi", „einu pažiūrėti": the answer is on its way."""
    from ...perceive.detectors import starts_a_word

    heard = state.dialog.last_heard or ""
    if state.dialog.last_intent == "in_progress":
        return True
    marks = (*vocab("in_progress"), *vocab("still_loading"))
    return starts_a_word(heard, marks) and not starts_a_word(heard, vocab("caller_waits"))


def _said_nothing_we_read(state: Any, call: Any) -> bool:
    """Words came to the step that is out, and they are no answer, no question, no news and no
    „I am on it": the ladder's turn."""
    spec = catalog.module(call.module)
    if spec is None or spec.kind not in ("ask", "instruct", "verify"):
        return False
    if not state.dialog.last_heard or not _step_was_asked(state) or _asks_us(state):
        return False
    if state.turn.step_doing or _says_in_progress(state):
        return False
    if state.case.dead_end_step == state.case.step:
        return True  # the analyst saw no way on: one unclear turn
    if _model_says_still_working(state):
        return False
    return not (spec.kind == "instruct" and _bare_acknowledgement(state))


def _unclear_need(state: Any, rt: Any, move: Any) -> str | None:
    """The card's question was out and the caller's words did not answer it: the ladder."""
    if move.kind != "learn" or move.source is None or move.source.kind != "ask":
        return None
    from ...perceive.detectors import detect_step_refusal

    fact = move.fact
    asked = state.case.asks.get(fact or "", [])
    if not asked or asked[-1] == state.dialog.turn_count or state.case.awaiting != fact:
        return None
    if not state.dialog.last_heard or _not_mine(state) or not clarify.has_ladder(fact):
        return None
    if _still_on_it(state) or _looking_now(state, move) or _asks_us(state):
        return None
    if _asked_to_repeat(state) or state.turn.goodbye_unsure:
        return None
    if len(asked) == 1 and clarify_answer.not_yet(fact, state.dialog.last_heard):
        return None  # asked to look first, in the card's own words
    if len(asked) > 1 and detect_step_refusal(state.dialog.last_heard):
        return "clarify_out"  # they will not or cannot look: the card goes on without it
    if clarify.read(state) == clarify.TOLD:
        return "told"  # „Vakar vakare" to „kada paskutinį kartą veikė?": answered, no value
    doubt = state.case.hedged.get(fact) or {}
    value = doubt.get("value") if doubt.get("turn") == state.dialog.turn_count else None
    return clarify.climb(state, rt, fact, value)


def _caller_on_the_check(state: Any, rt: Any, call: Any, facts: dict[str, str]) -> str | None:
    """„yes" / „no" / None: what the caller said about the check we asked („ar veikia?")."""
    from ...perceive.detectors import says_it_fails

    here = str(state.case.step)
    if state.case.facts.get("restored") in ("yes", "no") and "restored" in (state.case.said or []):
        return state.case.facts["restored"]  # this check was answered (cleared when it began)
    heard = state.dialog.last_heard
    said = None
    if says_it_fails(heard):
        said = "no"
    else:
        read = modules.read_answer(call, heard, device=_device(state)) if heard else None
        if read is not None and read[0] == "restored":
            said = read[1]
    if said:
        ledger.record_client(state, rt, "restored", said)
        if state.case.facts.get("restored") != said:
            return None  # held by the guard, or the line says otherwise
        state.case.facts["_restored_step"] = here
    return said


def _caller_says_it_works(state: Any) -> bool:
    from ...perceive.detectors import says_it_works

    return says_it_works(state.dialog.last_heard)


def _verify_must_be_told(state: Any, call: Any) -> bool:
    """Ar ši patikra turi pirma PASAKYTI, ką linija rodo, ir paklausti kliento?

    Taikoma tik patikrai, kuri pati turi klausimą (`ask:`): tada telemetrijos įrodymas yra
    pagrindas PASAKYTI, o ne praleisti žingsnį. Kai klausimas jau nuskambėjo, kliento atsakymas
    žingsnį užbaigia įprastu keliu.
    """
    spec = catalog.module(call.module)
    if spec is None or spec.kind != "verify" or not call.args.get("ask"):
        return False
    return state.case.step_said != state.case.step


def _model_reports_done(state: Any) -> bool:
    """Ar šio ėjimo skaitymas (su ŠIO žingsnio variantais) pasakė, kad veiksmas ATLIKTAS?

    Nurodymo žingsnis nelaukia jokio fakto, tad per `state.case.awaiting` einanti antra eilė jo
    neapima — o būtent čia žodynas ir pralenda. Gyvai 2026-10-02: ASR sudarkė „įkišau" į „Iki
    šau", liko tik „pavyko", modelis grąžino `label="done", is_answer=true, confidence=1.0`, o
    variklis to nepaėmė ir pakartojo tą pačią instrukciją (7c banga).
    """
    from ...contract import limits

    read = (state.turn.perception or {}).get("step") or {}
    if read.get("label") != "done" or not read.get("is_answer"):
        return False
    return float(read.get("confidence") or 0.0) >= limits.get("reading_accept_confidence")


def _heard_a_negation(heard: str | None) -> bool:
    """Ar kliento sakinyje apskritai yra neiginys / atsisakymas?

    Tai ne atsakymo skaitymas, o SARGAS modelio „ne": be jokio „ne-" sakinyje toks atsakymas
    yra spėjimas (eval D8: „Visuose" perskaityta kaip „negaliu prieiti").
    """
    from ...evidence import _fold

    if not heard:
        return False
    # Lietuviškas neiginys yra priešdėlis: „ne-" / „nė-" („nedega", „nėra", „neturiu",
    # „nebūtina", „nelabai"). Tad užtenka vieno tokio žodžio — o „Visuose" jo neturi.
    return any(_fold(token).startswith("ne") for token in heard.lower().split())


def _model_says_still_working(state: Any) -> bool:
    """Ar šio ėjimo skaitymas sako, kad veiksmas DAR vyksta (`waiting`)?

    Tada nei „matau", nei „gerai" neužskaito žingsnio: gyvai 2026-10-05 „Matau admin, admin sakot
    įvesti, ne?" per `detect_restored` pajudino vedimą, nors klientas tik klausė, ką vesti.
    """
    read = (state.turn.perception or {}).get("step") or {}
    return read.get("label") == "waiting"


def _model_says_not_an_answer(state: Any) -> bool:
    """Ar šio ėjimo skaitymas (su ŠIO klausimo variantais) pasakė, kad tai ne atsakymas?

    `is_answer=false` reiškia „dar daro / klausia atgal / nesupranta" — ne „nesupratau aš".
    Tai vienintelis signalas, kuris žino KLAUSIMĄ, tad jis viršesnis už bekontekstes
    euristikas (7 banga).
    """
    read = (state.turn.perception or {}).get("step") or {}
    return "is_answer" in read and not read.get("is_answer")


def _note_reader_silent(state: Any, rt: Any, call: Any) -> None:
    """Niekas nesuprato atsakymo į klausimą, kurį uždavėme — ir tai turi būti MATOMA.

    Be šito „kitais žodžiais" radiniai ateina tik iš gyvų skambučių ir tik tada, kai agentas
    jau užsiciklino. Dabar po testų sesijos trace'e yra sąrašas, ko žodynai ir modelis
    nesuprato — iš jo auga žodynai ir parafrazių testai (7 banga).
    """
    spec = catalog.module(call.module)
    if spec is None or spec.kind != "ask" or not state.dialog.last_heard:
        return
    rt.tracer.emit(
        "reader_silent",
        module=call.module,
        detector=spec.detector,
        fact=state.case.awaiting,
        heard=state.dialog.last_heard,
        turn=state.dialog.turn_count,
    )


def _tick_waiting(state: Any, rt: Any, call: Any) -> None:
    """Ar šis ėjimas ką nors PRIDĖJO — ir kiek jau laukiam šio žingsnio.

    Žmogus suporte neskaičiuoja pakartojimų; jis stebi, ar kitas žmogus vis dar dirba su juo.
    Tą ir skaičiuojam: tušti ėjimai (nei informacijos, nei veiksmo, nei klausimo) didina
    `case.stall`, o bet kokia įnašas jį nulina. Tyla turi savo kelią — ji nėra tuščias ėjimas.
    """
    state.case.waits += 1
    heard = (state.dialog.last_heard or "").strip()
    if not heard:
        state.case.silence_asks += 1
        rt.tracer.emit("case", move="silence", step=state.case.step, asks=state.case.silence_asks)
        return
    state.case.silence_asks = 0
    if _turn_contributed(state, heard):
        state.case.stall = 0
        return
    state.case.stall += 1
    rt.tracer.emit(
        "case", move="stall", step=state.case.step, stall=state.case.stall, heard=heard[:60]
    )


def _turn_contributed(state: Any, heard: str) -> bool:
    """Ar klientas pridėjo ką nors: faktą, veiksmą, klausimą ar bent naują sakinį."""
    from ...dialog_utils import similar
    from ...perceive.detectors import INTENT_IN_PROGRESS, is_real_question

    if (state.turn.perception or {}).get("facts"):
        return True  # naujas faktas — net jei ne tas, kurio klausėm
    if state.dialog.last_intent == INTENT_IN_PROGRESS:
        return True  # „einu", „tuoj", „ieškau" — klientas dirba
    if is_real_question(heard):
        return True  # klausia — vadinasi, įsitraukęs
    if _only_a_shrug(heard):
        return False  # trumpas „nežinau" be jokios detalės nieko nepridėjo
    return not any(similar(heard, earlier) for earlier in state.dialog.recent_heard)


def _only_a_shrug(heard: str) -> bool:
    """Ar tai tik „nežinau" be jokios detalės?

    Viskas, kas pasako, KUR klientas užstrigo („nerandu", „čia dvi dėžutės"), yra informacija —
    su ja agentas dirba toliau. Tuščias yra tik trumpas gūžtelėjimas pečiais.
    """
    from ...contract.locale import vocab

    low = heard.lower().strip(" .,!?")
    if len(low.split()) > 3:
        return False
    return any(mark in low for mark in vocab("shrug"))


def _confirms_hypothesis(call: Any) -> bool:
    """Ar šis žingsnis yra klausimas, kuriuo laikosi hipotezė (`confirms: true`)?

    Andrius (2026-09-30): *„žingsniai, kurių negalima praleisti — tie, kurie patvirtina
    hipotezę."* Tokio klausimo negalima nei praleisti (`_jumped_ahead`), nei užskaityti iš
    netiesioginio atsakymo (čia).
    """
    spec = catalog.module(call.module)
    if spec is None or spec.kind != "ask":
        return False
    return bool(getattr(spec, "confirms", False))


# Why a held value is not something they said: „Veikia televizorius" is no word about the
# internet, so „Sakėte, kad internetas veikia" would not be true.
_NOT_SAID = (guard.TAKEN_BACK, ledger.CHOSE_NOTHING, "says_no", "other_thing")


def _answer_was_unclear(state: Any, rt: Any, call: Any, value: str | None = None) -> str:
    """The question stands and the answer was unclear: the ladder's next rung. `value`: what
    they seem to have said. A step on the caller's own device keeps its patient wording."""
    if not state.dialog.last_heard or not _step_was_asked(state) or _asks_us(state):
        return "waiting"
    if _asked_to_repeat(state) or _says_in_progress(state) or state.turn.goodbye_unsure:
        return "waiting"
    if state.dialog.end_confirm_pending:
        return "waiting"  # a goodbye is no answer: „ar tikrai baigti?" is asked this turn
    if _asks_the_caller(call) and _contradiction_due(state, rt):
        return "waiting"  # the contradiction question goes first (D-05); nothing is climbed
    step = modules.plan_step(call, model=_model_for(state, call))
    spec = catalog.module(call.module)
    fact = step.awaits if step is not None else None
    if spec is not None and spec.kind == "verify":
        fact = "restored"
    question = clarify.question_id(fact, call.module)
    if clarify.patient(call.module) or not clarify.has_ladder(question):
        return "waiting"
    held = state.turn.held_fact or {}
    if value is None and held.get("fact") == fact and held.get("why") not in _NOT_SAID:
        value = held.get("value")
    if value is not None:
        return _park(state, rt, call, fact, value)
    state.case.confirming = None
    return clarify.climb(state, rt, question)


def _client_said(state: Any, fact: str | None) -> bool:
    """Did the CALLER tell us this — or did a probe merely fill the same fact name?

    A question exists to hear what only the caller can see. `check_lights` waits for
    `wan_link`, which the line also produces, so on 2026-09-30 the whole lights / power /
    socket conversation was skipped as "already known" and the agent went straight to the
    bridge: it had never established that the router was even alive. Telemetry cannot see
    whether a box is unplugged; that is the caller's to say.

    Andrius (2026-09-30): *„žingsniai, kurių negalima praleisti — tie, kurie patvirtina hipotezę.
    Routerio gedimui nustatyti reikia lempučių ir ar elektra pasiekia įrenginį."*
    """
    if not fact:
        return False
    value = state.case.facts.get(fact)
    # „Nežinau" told us nothing the step asks for: a step for that fact asks again (K10).
    return fact in (state.case.said or []) and bool(value) and not tells_nothing(state, fact)


def tells_nothing(state: Any, fact: str) -> bool:
    """Is the fact's value one its card says tells nothing (`tells_nothing`, „nežinau")?"""
    value = state.case.facts.get(fact)
    for card in (catalog.card(state.case.fault),) if state.case.fault else catalog.cards().values():
        need = card.needs.get(fact) if card else None
        if need is not None and value in need.tells_nothing:
            return True
    return False


def _solution_steps(state: Any) -> list:
    card = catalog.card(state.case.fault)
    if card is None or state.case.solution is None:
        return []
    return list(card.solution[state.case.solution].steps)


def _reported_index(state: Any, steps: list) -> int | None:
    """The LAST step whose own words the caller just used — how far ahead they have walked.

    The words belong to the module (`reported:`), not to the engine, so a technician can
    widen them without touching this file.
    """
    heard = (state.dialog.last_heard or "").lower()
    if not heard:
        return None
    from ...contract.locale import vocab
    from ...understanding import step_words

    found = None
    for index, call in enumerate(steps):
        spec = catalog.module(call.module)
        key = getattr(spec, "reported", None) if spec else None
        if not key or not _heard_any(heard, vocab(key)):
            continue
        if step_words.not_done(heard, vocab(key)) or step_words.about_another_time(
            heard, vocab(key)
        ):
            continue  # „neperkroviau", „vakar perkroviau"
        found = index
    return found


def _jumped_ahead(state: Any, rt: Any) -> str | None:
    """The caller did more than they were asked — accept it, but never skip a question.

    Two rules, and they come from the same place (Andrius, 2026-09-30): an instruction the
    LINE can verify may be taken on the caller's word (" įrenginys dingo iš linijos" is a fact
    we can read), but a question whose answer only THEY have — the lights, the socket, a
    computer in the house — confirms the hypothesis and cannot be passed over. So a jump
    forward is accepted over `instruct` steps and stops at the first unanswered `ask`.
    """
    steps = _solution_steps(state)
    here = state.case.step
    said = _reported_index(state, steps)
    if said is None or said <= here or said >= len(steps):
        return None
    out = catalog.module(steps[here].module)
    # „Perkroviau" to „Ištraukite laidą" finishes the fix's second half too (S5): the very next
    # step only — never a step two rungs further on.
    second_half = said == here + 1
    if state.case.moved_on_turn == state.dialog.turn_count or (
        out is not None and out.kind == "instruct" and _step_was_asked(state) and not second_half
    ):
        # „Perkroviau" answered the instruction that was out — the phone they were asked to
        # restart — and the same words do not walk on to the router two steps later (the
        # client-side ladders, 2026-11-04).
        return None
    blocking = None
    for index in range(here, said):
        plan = modules.plan_step(steps[index])
        spec = catalog.module(steps[index].module)
        if plan is not None and plan.kind == "ask" and not _client_said(state, plan.awaits):
            # „Pilkas, dabar paspaudžiau" answers the question it walks past: the answer is
            # kept even when that question is not one the hypothesis stands on (K12). A question
            # the caller never heard is answered only by a word that names its value: their
            # bare „taip" belongs to the question that was asked.
            heard = state.dialog.last_heard or ""
            text = heard if getattr(spec, "confirms", False) else _without_polarity(heard)
            read = modules.read_answer(steps[index], text, device=_device(state)) if text else None
            if read is not None:
                ledger.record_client(state, rt, read[0], read[1])
        if plan is None or plan.kind != "ask" or not getattr(spec, "confirms", False):
            # An instruction the line can verify, or a question that only arranges the work
            # ("can you reach it"): somebody who just unplugged the router can reach it.
            continue
        # The same words may answer this question too ("galiu prieiti, jau išjungiau iš
        # elektros" answers BOTH): its reader had first refusal above.
        if not _client_said(state, plan.awaits):
            blocking = index
            break
    if blocking is not None:
        # Back to the question the hypothesis stands on — and the reply says what we already
        # know, so the caller hears WHY they are asked to step back.
        state.case.step = blocking
        state.case.awaiting = None
        state.case.retrying = False
        rt.tracer.emit(
            "case",
            move="back",
            fault=state.case.fault,
            to=steps[blocking].module,
            because=steps[said].module,
        )
        _explain_retry(state, rt)
        return "moved"
    claimed = _claims_it_was_done(state, steps[said])
    state.case.step = said
    rt.tracer.emit("case", move="jumped", fault=state.case.fault, to=steps[said].module)
    done = catalog.module(steps[said].module)
    if claimed:
        told = (state.case.claimed or {}).get("fault") == state.case.fault
        state.case.claimed = {
            "fault": state.case.fault or "",
            "module": steps[said].module,
            "how": "insisted" if told else "checking",
        }
    if done is not None and done.done_means:
        fact, _, value = done.done_means.partition("=")
        ledger.record_client(state, rt, fact, value, confirmed=True)
    moved = _advance(state, rt, by_words=True)
    if claimed:
        state.case.reflect = None  # done before the call, if at all: the line shows it or not
    return moved


def _claims_it_was_done(state: Any, call: Any) -> bool:
    """„Jau perkroviau" to a step nobody asked for yet — not „perkroviau" to our instruction,
    nor „jau perkroviau" after a „palaukit, darau"."""
    from ...understanding import step_words

    spec = catalog.module(call.module)
    if spec is None or not spec.claimed or not spec.witness:
        return False
    heard = state.dialog.last_heard
    if not step_words.claims(heard, vocab(spec.claimed)):
        return False
    before = step_words.said_as_before(heard)
    told = state.case.claimed or {}
    if told.get("fault") == state.case.fault:
        return before  # asked to do it now: a plain „perkroviau" is that
    here = catalog.module(_current(state).module)
    if here is not None and here.kind == "instruct" and _step_was_asked(state):
        return before and state.case.waited_at != _step_key_now(state)
    return True


def _claim_unseen(state: Any, rt: Any, call: Any, facts: dict[str, str]) -> bool:
    """The line was read for a step the caller says was done: did it show none of it? Said once;
    a line that shows it, or that works, or that did not answer leaves the check as it is."""
    claim = state.case.claimed or {}
    if claim.get("how") != "checking" or claim.get("fault") != state.case.fault:
        return False
    spec = catalog.module(claim["module"])
    witness, _, value = (spec.witness or "").partition("=")
    evidence = [str(e).partition("=") for e in call.args.get("evidence") or []]
    others = [(f, v) for f, _, v in evidence if f != witness]
    unseen = (
        any(f == witness for f, _, _ in evidence)
        and facts.get(witness) not in (None, value)
        and not (others and all(facts.get(f) == v for f, v in others))
        and _reach_before(state) is not None
    )
    rt.tracer.emit("case", move="claim_checked", module=claim["module"], seen=not unseen)
    if not unseen:
        state.case.claimed = None
    return unseen


def claim_unproven(state: Any) -> bool:
    """They insist a step was done and the line still shows none of it."""
    claim = state.case.claimed or {}
    if claim.get("how") != "insisted" or claim.get("fault") != state.case.fault:
        return False
    witness, _, value = (catalog.module(claim["module"]).witness or "").partition("=")
    return ledger.facts_of(state).get(witness) != value


def _claimed_step(state: Any) -> Any:
    module = state.case.claimed["module"]
    return next(c for c in _solution_steps(state) if c.module == module)


def _reach_before(state: Any) -> int | None:
    steps = _solution_steps(state)[: state.case.step]
    return next((i for i, call in enumerate(steps) if call.module == "reach"), None)


def _claim_unseen_plan(state: Any, rt: Any) -> TurnPlan:
    """„Perkrovimo nematau. Ar galite dabar…?" is the question whether they can do it now: the
    step that asks it is out again, with its own answers (yes, later, no, wait)."""
    claim = state.case.claimed
    spec = catalog.module(claim["module"])
    claim["how"] = "told"
    for index in range(_reach_before(state), state.case.step):
        # Nothing of it was seen: the ticket and the recap do not call it done.
        step = _solution_steps(state)[index]
        for done, key in (
            (state.case.did, step.module),
            (state.case.worked, step.module),
            (state.case.done_steps, _step_key(step)),
        ):
            if key in done:
                done.remove(key)
    state.case.step = _reach_before(state)
    for store in (state.case.facts, state.diagnosis.evidence):
        store.pop("reachable", None)
    if "reachable" in state.case.said:
        state.case.said.remove("reachable")
    reach = modules.plan_step(_current(state))
    state.case.awaiting = reach.awaits
    state.diagnosis.pending_evidence_key = reach.awaits
    state.dialog.awaiting = reach.awaits
    state.case.delivered = state.case.step
    return TurnPlan(
        owner="procedure",
        rule="case.claim_unseen",
        say=Say(kind="phrase", text=phrase(spec.unseen), stage="diagnosis", written=True),
        awaiting=reach.awaits,
    )


def _claim_insisted_plan(state: Any, rt: Any) -> TurnPlan:
    """„Tikrai perkroviau": they heard once that the line saw nothing. The check asks what it
    would ask; the ticket carries both (`executor_flow`)."""
    answer = modules.answer_from_label(_current(state), "yes")
    awaits = answer[0] if answer else None
    state.case.awaiting = awaits
    state.diagnosis.pending_evidence_key = awaits
    rt.tracer.emit("case", move="claim_insisted", module=state.case.claimed["module"])
    return TurnPlan(
        owner="procedure",
        rule="case.verify",
        say=Say(
            kind="phrase", text=phrase("case.works_now.default"), stage="diagnosis", written=True
        ),
        awaiting=awaits,
    )


def _back_at_the_device(state: Any, rt: Any) -> TurnPlan | None:
    """„Atėjau, ką man daryti?" (contract 6.4): the caller is at the device, the call goes on
    from the step it stopped at — also when the later time was already being agreed."""
    from ...understanding import step_words

    call = _current(state)
    heard = state.dialog.last_heard
    device = str((getattr(call, "args", None) or {}).get("device") or "router")
    if call is None or state.case.summarised or not step_words.came_back(heard, device):
        return None
    spec = catalog.module(call.module)
    if spec is None or spec.kind not in ("ask", "instruct"):
        return None
    away = ledger.facts_of(state).get("reachable") == "no"
    if away or call.module == "reach":
        for mark in ("_when_asked", "_available_when", "_device_away"):
            state.case.facts.pop(mark, None)
        ledger.record_client(state, rt, "reachable", "yes", confirmed=True)
        state.case.awaiting = None
        state.case.homework_asks = 0
    if not step_words.only_came_back(heard, device):
        return None  # „Atėjau, lemputės nedega": the step reads its answer
    rt.tracer.emit("case", move="came_back", module=call.module, was_away=away)
    clarify.close(state)
    state.turn.came_back = True
    if call.module == "reach":
        _advance(state, rt, by_words=True)
        call = _current(state)
    state.case.step_said, state.case.delivered = -1, None
    state.case.doing_turns = 0
    return _step_plan(state, rt, call, ledger.facts_of(state)) if call is not None else None


def _step_was_asked(state: Any) -> bool:
    """Did THIS step's own question actually go out to the caller?

    The mark is set where the reply is built (`speak/context_card.py`), never where the plan
    is made — a plan another rule overrode was never heard, and nothing the caller says next
    is an answer to it.
    """
    return state.case.step_said == state.case.step


def _says_the_failure(state: Any) -> bool:
    """„Vis tiek neveikia" in so many words, not a bare „ne" or „dar ne"."""
    from ...perceive.detectors import names_the_result, says_it_fails

    heard = state.dialog.last_heard
    return says_it_fails(heard) and names_the_result(heard)


def _walk_brought_nothing(state: Any, call: Any) -> bool:
    """The document's last action was said, and the caller says the internet still does not work."""
    return (
        state.case.guide_said == state.case.guide_step
        and not _more_guide_steps(state, call)
        and state.dialog.last_intent != "in_progress"
        and _says_the_failure(state)
    )


def _action_not_finished(state: Any) -> bool:
    """„Dar ne", „Nerandu tokio lango", „Vis tiek neveikia": no word that the action was done."""
    from ...perceive.detectors import says_done_action, says_it_works

    heard = state.dialog.last_heard
    return _heard_a_negation(heard) and not (
        says_done_action(heard) or says_it_works(heard) or _model_reports_done(state)
    )


def _answered_the_written_step(state: Any) -> bool:
    """Did they answer the action we just read out?

    An ANSWER moves the written procedure; a question or a confusion does not — those are
    replied to (from the same document, `speak/context_card.py`) and the action stands. A bare
    "gerai" is not an answer either: they are about to do it, not reporting.
    """
    if state.case.guide_said != state.case.guide_step:
        return False  # this action has not been spoken yet
    heard = (state.dialog.last_heard or "").strip()
    if not heard or _just_acknowledged(state):
        return False
    # Modelis, gavęs ŠIO punkto variantus (`instruct_done`), pasako „done" arba „waiting" — ir
    # gyvai 2026-10-05 jis buvo teisus kiekviename ėjime, o variklis jo neklausė: „gerai,
    # pažiūrėsiu ant lipduko" ir „matau admin, sakot įvesti, ne?" buvo `waiting`, bet dokumentas
    # vis tiek pajudėdavo — tad agentas prašė „Išsaugoti", kai klientas dar nieko nebuvo padaręs.
    from ...perceive.detectors import INTENT_IN_PROGRESS

    read = (state.turn.perception or {}).get("step") or {}
    if read.get("label") == "waiting" or read.get("is_answer") is False:
        return False
    if state.dialog.last_intent == INTENT_IN_PROGRESS:
        return False  # „einu", „tuoj pažiūrėsiu" — dar ne rezultatas
    if _action_not_finished(state):
        return False
    turn_type = str((getattr(state.turn, "understanding", None) or {}).get("type") or "answer")
    return turn_type == "answer"


def _queue_reflection(state: Any) -> None:
    """The step we are leaving was something the caller DID; in the demo the line has to
    show it before anything reads the line again."""
    call = _current(state)
    if call is None:
        return
    spec = catalog.module(call.module)
    if spec is not None and spec.simulate:
        state.case.reflect = spec.simulate


def _reported_outcome(state: Any, call: Any) -> bool:
    """Did they report the RESULT instead of the step? "Mirksi, puslapis atsidaro — veikia"
    is not an answer to "can you reach it", it is the outcome — so the step it was on is
    finished and the verification takes over (live probe, S6)."""
    from ...perceive.detectors import answer_words, detect_restored, names_the_result

    spec_kind = getattr(catalog.module(call.module), "kind", None)
    if spec_kind not in ("instruct", "ask"):
        return False
    heard = answer_words(state.dialog.last_heard)
    if detect_restored(heard) is None:
        return False
    step = (
        modules.plan_step(call, model=_model_for(state, call)) if spec_kind == "instruct" else None
    )
    if step is not None and (step.text or "").rstrip().endswith("?"):
        # „Ar matote mygtukus?" — „Ne" answers that question, not whether the internet works.
        return names_the_result(heard)
    return True


def _system_not_told(state: Any, rt: Any, call: Any) -> str | None:
    """The system question's closer: asked `case_fact_asks_max` times and still no system
    („Telefone", „Patikrinau, WiFi įjungtas") — the general words are used, the same as
    „nežinau", and the call goes on (S6)."""
    if call.module not in _OS_QUESTIONS or "device_os" in state.case.facts:
        return None
    if modules.read_answer(call, state.dialog.last_heard or "", device=_device(state)):
        return None  # „Negaliu dabar" answers it: the readiness path takes that, not a guess
    turns = state.case.asks.setdefault("device_os", [])
    if state.dialog.turn_count not in turns:
        turns.append(state.dialog.turn_count)
    if len(turns) < _asks_max():
        return None
    ledger.record_assumed(state, rt, "device_os", "generic")
    rt.tracer.emit("case", move="assume", fact="device_os", value="generic")
    return _advance(state, rt)


def _system_asked_enough(state: Any, call: Any) -> bool:
    """The system question is about to be said again: was it said `case_fact_asks_max` times
    already? Counted by what the caller heard, whatever they answered in between."""
    if call.module not in _OS_QUESTIONS or "device_os" in state.case.facts:
        return False
    if state.case.step_said != state.case.step:
        return False  # not said yet since the step came
    said = state.case.asks.setdefault("_device_os_said", [])
    if state.dialog.turn_count not in said:
        said.append(state.dialog.turn_count)
    return len(said) >= _asks_max() and not _asks_us(state)


def _asks_its_own_question(state: Any, call: Any) -> bool:
    """An instruction worded as a question („Nubraukite… Ar matote mygtukus?", K12)."""
    spec = catalog.module(call.module)
    if spec is None or spec.kind != "instruct":
        return False
    step = modules.plan_step(call, model=_model_for(state, call))
    return step is not None and (step.text or "").rstrip().endswith("?")


def _works_said_at_a_step(state: Any, rt: Any, call: Any) -> str | None:
    """„Taip, dabar veikia" to „Ar matote tinklų sąrašą?": the result, in so many words, at a
    step before the check. It is the check's answer (`_works_now`), not a nod that walks one
    step on to the next question."""
    spec = catalog.module(call.module)
    if spec is None or spec.kind != "instruct" or not _caller_says_it_works(state):
        return None  # an ask's „veikia" may be its own answer; only an instruction's is the result
    steps = _solution_steps(state)
    check = next(
        (s for s in steps[state.case.step + 1 :] if s.module == "verify"),
        None,
    )
    if check is None or check.args.get("evidence") or _not_mine(state):
        return None  # no check, or the line reads it: words alone never close it
    ledger.record_client(state, rt, "restored", "yes")
    if state.case.facts.get("restored") != "yes":
        return None  # the line says otherwise: nothing is closed and nothing is left behind
    rt.tracer.emit("case", move="works_now", fault=state.case.fault, at=call.module)
    if getattr(check, "fixes", None):
        state.case.cause = check.fixes
    return "solved"


def _done_value(fact: str) -> str:
    """What a done-report settles: being able to reach something is proven by having done
    it; anything else is simply confirmed."""
    return "yes"


def _bare_acknowledgement(state: Any) -> bool:
    """„Gerai", „Ok", „Aha" — a short nod with nothing else in it."""
    from ...contract.locale import vocab

    low = (state.dialog.last_heard or "").lower().strip(" .!,")
    return 0 < len(low.split()) <= 3 and any(mark in low for mark in vocab("acknowledge"))


def _just_acknowledged(state: Any) -> bool:
    """Was the caller's turn a plain acknowledgement of an instruction we already gave?"""
    if state.case.delivered != state.case.step or state.turn.contradiction_answer:
        return False
    from ...perceive.detectors import detect_turn_intent

    heard = (state.dialog.last_heard or "").strip()
    if not heard or detect_turn_intent(heard) == "done":
        return False
    from ...contract.locale import vocab

    low = heard.lower()
    return len(low.split()) <= 4 and any(mark in low for mark in vocab("acknowledge"))


def _step_key_now(state: Any) -> str:
    """The step we are on, across cards and solutions („no_mac_observed.0.6")."""
    return f"{state.case.fault}.{state.case.solution}.{state.case.step}"


def _action_needs(state: Any) -> list[Any]:
    """What the line must show for the engine action right after this step (`requires`)."""
    from ...contract.schema import Condition

    following = _following(state)
    spec = catalog.module(following.module) if following is not None else None
    if spec is None or spec.kind != "action":
        return []
    return [Condition.parse(text) for text in (spec.requires or [])]


def _note_the_line(state: Any, facts: dict[str, str]) -> None:
    """An instruction goes out: what the line shows now for the next action's needs, once per
    step — so a later change is the caller's doing (#150)."""
    needs = _action_needs(state)
    if not needs:
        return
    if (state.case.line_at or {}).get("step") == _step_key_now(state):
        return
    state.case.line_at = {
        "step": _step_key_now(state),
        "facts": {c.fact: facts.get(c.fact) for c in needs},
    }


def _line_shows_it_done(state: Any, rt: Any, call: Any, facts: dict[str, str]) -> str | None:
    """The instruction is done when the line shows what the next action needs and did not show
    it when the instruction went out: „Kišau" (or nothing readable) while the computer appears
    on the line (live 2026-12-21, #150: the plug instruction was said twice more over a line
    that already saw the computer). Only for an instruction that was said, never on words."""
    if not _line_moved(state, call, facts):
        return None
    before = state.case.line_at or {}
    rt.tracer.emit("case", move="line_shows_done", module=call.module, facts=before.get("facts"))
    state.case.line_at = None
    return _advance(state, rt, by_words=True)


def _line_moved(state: Any, call: Any, facts: dict[str, str]) -> bool:
    spec = catalog.module(call.module) if call is not None else None
    if spec is None or spec.kind != "instruct" or not _step_was_asked(state):
        return False
    before = state.case.line_at or {}
    if before.get("step") != _step_key_now(state):
        return False
    needs = _action_needs(state)
    if not needs or not all(c.holds(facts) is True for c in needs):
        return False
    # Already shown when the instruction went out: the line says nothing about the caller.
    return not all(c.holds(before.get("facts") or {}) is True for c in needs)


def line_shows_done_due(state: Any) -> bool:
    """The said instruction's result is on the line now: the Case keeps this turn even when the
    words around it read as a side question (#150: „Kabelis, kuris…? Kišau")."""
    if state.case.fault is None or not state.case.line_at:
        return False
    return _line_moved(state, _current(state), ledger.facts_of(state))


def _action_ran(state: Any, call: Any) -> bool:
    """Did this step's own tool actually run since the step was entered?"""
    spec = catalog.module(call.module)
    if spec is None or spec.kind != "action" or not spec.tool:
        return False
    return state.tools.calls.get(spec.tool, 0) > state.case.act_count


def _heard_any(heard: str | None, markers: list[str]) -> bool:
    """A marker in the caller's words, diacritics folded on both sides (ASR drops or swaps
    them: „Ikišau", „ikisau", „įkišau")."""
    from ...evidence import _fold

    low = _fold((heard or "").lower())
    return bool(low) and any(_fold(m.lower()) in low for m in markers)


def _heard_done(heard: str | None, markers: list[str]) -> bool:
    """A done-word in the caller's words, but not its negation („nematau", „neatsidarė")."""
    from ...evidence import _fold

    low = _fold((heard or "").lower())
    for marker in markers:
        word = _fold(marker.lower())
        if word in low and f"ne{word}" not in low:
            return True
    return False


def _does_not_see_it(state: Any, call: Any) -> bool:
    """„Mygtukų nematau", „neatsidarė": the step's own done-word, denied. Not „nematau
    problemos" or „nematau, kad veiktų", which are about the result."""
    from ...evidence import _fold

    spec = catalog.module(call.module)
    key = getattr(spec, "done_words", None) if spec else None
    low = _fold((state.dialog.last_heard or "").lower())
    if not key or any(_fold(m) in low for m in vocab("not_seen_of_result")):
        return False
    return any(f"ne{_fold(m.lower())}" in low for m in vocab(key))


def _reported_done(state: Any) -> bool:
    """Did the caller just say they did it?

    Deliberately narrow: the turn INTENT ("ištraukiau ir įkišau atgal" -> done), the
    perception layer's done-report, or a plain yes. A mere "answer" is not a done-report —
    reading it as one would advance a step on any reply at all.
    """
    from ...understanding import step_words

    said, actions = state.dialog.last_heard, vocab("done_actions")
    if step_words.about_another_time(said, actions) or step_words.not_done(said, actions):
        return False  # „Vakar perkroviau", „Neperkroviau"
    if state.turn.done_report_key or state.dialog.last_intent == "done":
        return True
    from ...perceive.detectors import detect_turn_intent, detect_yes_no, says_done_action
    from ...resolution import Outcome

    heard = state.dialog.last_heard
    intent = detect_turn_intent(heard)
    if intent == "done":
        return True
    # The step's own words, whatever the ASR did to the letters: „Ikišau." (live 2026-10-12) is
    # neither „įkišau" nor „ikisau" until both are folded — and the agent asked twice.
    call = _current(state)
    spec = catalog.module(call.module) if call is not None else None
    key = getattr(spec, "reported", None) if spec else None
    if key and _heard_any(heard, vocab(key)):
        return True
    own = getattr(spec, "done_words", None) if spec else None
    if own and _heard_done(heard, vocab(own)):
        return True
    # A done-report WITH a question in it is still a done-report (live 2026-09-28, C1):
    # "Tai padariau. Kas toliau?" was read as a question, the step never moved, and the same
    # instruction came back six times. Only a question — confusion keeps its own path, because
    # "nesuprantu, ką padariau" is not a completed action.
    if intent in ("question", "answer") and says_done_action(heard):
        # …and so is a plain past-tense report the turn intent did not list („Perkišau",
        # eval D5 2026-10-13: the confirm „Ar jau perkišote laidą?" was asked twice).
        return True
    return detect_yes_no(heard) is Outcome.YES


def _reflect_plan(state: Any, rt: Any) -> TurnPlan | None:
    """DEMO: make the seeded line show what the caller just did, then decide again in the
    same turn so the verification reads the NEW state (the S6 probe registered a ticket
    for a reboot the database never saw)."""
    import os

    tool = state.case.reflect
    if not tool:
        return None
    state.case.reflect = None
    spec = next(
        (m for m in catalog.modules().values() if m.simulate == tool),
        None,
    )
    flag = spec.simulate_env if spec else None
    if flag and os.getenv(flag, "off").lower() != "on":
        return None  # production: nothing simulates anything
    rt.tracer.emit("case", move="reflect", tool=tool)
    return TurnPlan(
        owner="procedure",
        rule="case.reflect",
        action=Action(type="tool", name=tool, args={"customer_id": _cid(state)}),
        say=Say(kind="none"),
        redecide_after_action=True,
    )


def _remember_what_we_heard(state: Any) -> None:
    """What the engine says back this turn („Supratau, Wi-Fi įjungtas"), or nothing.

    Andrius (2026-11-06): say back only when it CHANGES something — a fact said out of turn
    (a step is passed over because of it), a correction, several facts at once. A plain „taip"
    to the question we asked gets „Gerai" from the narrator, not an echo. The words are the
    fact's own prepared phrase (`evidence.said_back`), never a label glued to a value — that
    is how „ar galite pasižiūrėti — ar teisingai?" was born (finding #56).
    """
    from ...fact_catalog import said_back

    state.turn.heard_said = None
    facts = ledger.facts_of(state)
    items: list[str] = []
    key = state.case.awaiting
    value = facts.get(key) if key else None
    if key and value and not _bare_answer(state):
        words = said_back(key, value)
        if words:
            items.append(words)
    for fact in state.turn.said_back:
        words = said_back(fact, facts.get(fact) or "")
        if words and words not in items:
            items.append(words)
    state.turn.heard_said = " ir ".join(items[:2]) or None


def _say_back_heard(state: Any) -> None:
    """Only what was said OUT of turn — the step it answered was implied, not asked."""
    from ...fact_catalog import said_back

    facts = ledger.facts_of(state)
    items: list[str] = []
    for fact in state.turn.said_back:
        words = said_back(fact, facts.get(fact) or "")
        if words and words not in items:
            items.append(words)
    state.turn.heard_said = " ir ".join(items[:2]) or None


def _bare_answer(state: Any) -> bool:
    """„Taip", „Ne", „Jo, galiu" — a plain answer to the question we asked: nothing to echo."""
    from ...perceive.detectors import detect_yes_no

    heard = (state.dialog.last_heard or "").strip(" .!?,")
    return 0 < len(heard.split()) <= 3 and detect_yes_no(heard) is not None


def fact_words(key: str, value: str) -> str:
    """A fact said back to the caller: „Wi-Fi išjungtas", never „Wi-Fi Wi-Fi išjungtas" (the
    value already names it) nor „restored turite" (no words for it — then nothing)."""
    from ...contract.locale import phrase_or
    from ...evidence import gloss_label, gloss_value

    whole = phrase_or(f"evidence.said_back.{key}.{value}", None)
    if whole:
        return whole  # the fact as one phrase („kituose įrenginiuose internetas veikia")
    label, said = gloss_label(key), gloss_value(value, key)
    if not said or label == key:
        return ""
    if label and label.lower() in said.lower():
        return said
    return f"{label} {said}".strip()


def _asked_to_repeat(state: Any) -> bool:
    """Ar klientas PATS paprašė pakartoti. Tada teisingas atsakymas yra tie PATYS žodžiai —
    žmogus pakartoja sakinį, o ne perfrazuoja jį iš naujo (gyvai 2026-10-02)."""
    heard = (state.dialog.last_heard or "").lower()
    return bool(heard) and any(mark in heard for mark in vocab("repeat_request"))


def _say_as_written(state: Any, step: Any, rt: Any = None) -> bool:
    """Ar šį ėjimą galima pasakyti PARAŠYTAIS žodžiais, be narratoriaus (L2, 2026-10-05)?

    Taip — kai ėjimas neturi ką kita pasakyti: žingsnio sakinys yra kataloge ar dokumente,
    klausimas dar nenuskambėjo, klientas tik atsakė, ir nė viena kita direktyva nelaukia žodžių.
    Visais kitais atvejais — kaip iki šiol, per modelį: narratorius reikalingas būtent tada, kai
    reikia ATSAKYTI, perfrazuoti, paaiškinti ar sudėti kelis dalykus į vieną atsakymą.

    Pamatuota 2026-10-05: 49 ėjimai iš 62 ėjo per modelį, nors 16 iš jų buvo nurodymas, kurio
    sakinys kataloge jau parašytas — ir būtent tas sakinys yra tai, ko klientas turi išgirsti
    nepakeisto (7d banga: modelis buvo išradęs mygtuką, kurio dokumente nėra).
    """
    from ...contract import limits
    from ...perceive.detectors import INTENT_CONFUSED, INTENT_QUESTION

    d = state.turn.directives
    why = None
    if not limits.get("scripted_step_words") and not _guided(state):
        # A guided fix on the caller's own device always says the catalogue's words: the model
        # invented a symbol to look for there (live 2026-11-04).
        why = "off"
    elif _phrased(state, step):
        # …unless the speaker words it and the engine checks it kept the step (2026-11-10).
        why = "phrased"
    elif step.kind not in ("ask", "instruct"):
        why = f"kind={step.kind}"
    elif state.case.step_said == state.case.step:
        why = "already_said"  # jau sakyta — perfrazuoti moka modelis
    elif any(
        (
            d.evidence,
            finding_for_speaker(state),
            d.recap,
            d.ident,
            d.ticket,
            d.proof,
            d.recheck,
            d.summary,
            d.last_chance,
        )
    ):
        why = "directive"
    elif state.turn.confirm_reading or state.turn.side_topic_active:
        why = "confirm_or_side"
    elif finding_for_speaker(state) or state.case.delivered != state.case.step:
        # The finding is not said yet and has no engine words: it goes with this reply, through
        # the narrator. One with engine words is said first by `execute/say.py` (T40).
        why = "finding"
    elif state.dialog.last_intent in (INTENT_QUESTION, INTENT_CONFUSED):
        why = f"intent={state.dialog.last_intent}"
    elif state.case.stall or state.case.silence_asks or state.case.retrying:
        why = "assisting"
    elif state.case.waits >= limits.get("waits_before_help"):
        why = "waiting"  # jau laukiam antrą ėjimą — reikia asistavimo, ne to paties sakinio
    elif state.identity.result_pending or state.identity.holder_clarify_open or state.ticket.stage:
        why = "other_owner"
    if why and rt is not None:
        rt.tracer.emit("case", move="narrator_words", why=why)
    return why is None


def _written_words(state: Any, step: Any, asked: str | None) -> str:
    """Parašytas atsakymas: ką ką tik išgirdom + žingsnio sakinys + („pasakykite, kai
    padarysite") nurodymui. Visos trys dalys — iš frazių katalogo, ne iš kodo."""
    said = (asked or step.text or "").strip()
    lead = _understood(state)
    if not lead and state.turn.heard_said:
        lead = heard_lead(state)
    lead = " ".join(part for part in (lead, _did_not_help(state, step)) if part)
    done = "case.say_when_done_guided" if _guided(state) else "case.say_when_done"
    # A step that ends in its own question („Paspauskite jį. Ar nusidažė?") is answered, not
    # reported done: one question per turn (K12).
    own_tail = (
        said.endswith("?") or phrase("case.say_when_done").split(",")[0].lower() in said.lower()
    )
    tail = phrase(done) if step.kind == "instruct" and not own_tail else ""
    return " ".join(part for part in (lead, said, tail) if part).strip()


def _did_not_help(state: Any, step: Any) -> str:
    """A check just showed the last action did not help: say so, and why we go on to this.

    A written step would otherwise jump straight to the next instruction (2026-11-09). Worked
    out from what happened THIS turn, so it can neither repeat nor outlive the moment.
    """
    from ...contract.locale import phrase_or

    case = state.case
    if case.moved_on_turn != state.dialog.turn_count or case.facts.get("restored") != "no":
        return ""
    if len(case.worked) < 2 or case.worked[-1] != "verify":
        return ""
    tried = phrase_or(f"summary.did.{case.worked[-2]}", "")
    if not tried:
        return ""
    told = phrase("case.did_not_help", tried=tried[0].upper() + tried[1:])
    call = _current(state)
    why = phrase_or(f"step_why.{call.module}", "") if call is not None else ""
    # The instruction is the part the caller acts on; a long one leaves no room for the reason.
    return f"{told} {why}" if why and len(step.text or "") <= 140 else told


def heard_lead(state: Any) -> str:
    """„Supratau, …" / „Aišku, …" / „Gerai, …" in turn — the same word three times running is
    what makes an agent sound like a machine."""
    if not state.turn.heard_said:
        return ""
    keys = ("case.heard", "case.heard_2", "case.heard_3")
    return phrase(keys[state.dialog.turn_count % len(keys)], said=state.turn.heard_said)


def _written_plan(state: Any, rt: Any, call, step, asked: str | None, rule: str) -> TurnPlan:
    """Žingsnio planas, kurio žodžiai eina kaip parašyti (L2)."""
    words = _written_words(state, step, asked)
    # Žymės, kad klausimas nuskambėjo, čia NEDEDAM: planą gali perimti kita taisyklė, ir tada
    # šie žodžiai niekada nenuskambės. Ją padeda `say.py`, kai atsakymas tikrai ištariamas.
    rt.tracer.emit("case", move="said_as_written", module=call.module, chars=len(words))
    return TurnPlan(
        owner="procedure",
        rule=rule,
        say=Say(kind="phrase", text=words, stage="diagnosis", written=True),
        awaiting=step.awaits,
    )


def _advance(state: Any, rt: Any, *, by_words: bool = False, ran: bool = True) -> str:
    if by_words:
        state.case.moved_on_turn = state.dialog.turn_count
        _remember_what_we_heard(state)
    state.case.retrying = False
    clarify.close(state)
    state.case.stall, state.case.waits, state.case.silence_asks = 0, 0, 0
    state.case.doing_turns = 0
    state.case.line_at = None
    done = _current(state)
    if _more_guide_steps(state, done):
        # A written procedure is walked one step per turn: the card step is not finished until
        # its document is (wave 4b).
        state.case.guide_step += 1
        state.case.awaiting = None
        rt.tracer.emit("case", move="guide", step=state.case.guide_step, module="guide")
        return "moved"
    if done is not None and done.module not in state.case.did:
        state.case.did.append(done.module)
    if ran and done is not None and done.module not in state.case.worked:
        state.case.worked.append(done.module)
    if ran:
        _mark_done(state, done)
    spec_done = catalog.module(done.module) if done is not None else None
    if (
        ran
        and spec_done is not None
        and spec_done.kind == "instruct"
        and spec_done.changes  # a fix, not a step that only opens a screen (K12)
        and _step_was_asked(state)
    ):
        state.case.fix_said = _step_key_now(state)
    _queue_reflection(state)
    state.case.step += 1
    state.case.awaiting = None
    # Entering a verification means we need a reading of our OWN, taken after the action:
    # the previous one is what told a caller whose internet was back to reboot again. An
    # action step records how often its tool has run so far, so "it happened" is a fact.
    following = _current(state)
    if following is not None:
        spec = catalog.module(following.module)
        state.case.awaiting_probe = bool(spec and spec.kind == "verify")
        if spec is not None and spec.kind == "verify" and following.args.get("ask"):
            # A new check asks anew: an earlier check's „ne" (the power fix check) is not this
            # check's answer (the bridge) — the guard reads only what was said about THIS one.
            state.case.facts.pop("restored", None)
            state.case.facts.pop("_restored_step", None)
            state.diagnosis.evidence.pop("restored", None)  # or the next turn mirrors it back
            state.case.guard_asked = ""
            if "restored" in (state.case.said or []):
                state.case.said.remove("restored")
        if spec is not None and spec.kind == "action" and spec.tool:
            state.case.act_count = state.tools.calls.get(spec.tool, 0)
    if _current(state) is None:
        rt.tracer.emit("case", move="solution_done", fault=state.case.fault)
        # A branch whose last step is ESCALATE ends with a technician, not with a working
        # line: "solved" here would have the narrator say the service is back (the dhcp_silent
        # card has no other step, and only the ticket dialogue holding the turn hid it).
        return "handed_over" if _ended_in_escalate(state) else "solved"
    return "moved"


def _ended_in_escalate(state: Any) -> bool:
    card = catalog.card(state.case.fault)
    if card is None or state.case.solution is None:
        return False
    steps = card.solution[state.case.solution].steps
    return bool(steps) and _is_escalate(steps[-1])


def _at_guide_step(state: Any, call: Any):
    """A `guide` call carries WHICH step of the document this turn is on (wave 4b)."""
    if call is None or call.module != "guide":
        return call
    return call.model_copy(update={"args": {**call.args, "at": state.case.guide_step}})


def _more_guide_steps(state: Any, call: Any) -> bool:
    """Is there another written step after this one? Then the card step stays where it is."""
    if call is None or call.module != "guide":
        return False
    return state.case.guide_step + 1 < modules.guide_length(call)


def _answered_elsewhere(state: Any, rt: Any, call: Any, facts: dict[str, str]) -> bool:
    """Ar į šio modulio klausimą jau atsako kitas faktas (modulio `answered_when`)?

    Gyvai 2026-10-01: klientas pasakė, kad kompiuterio neturi, o tiltas vis tiek buvo
    siūlomas ir paskui vykdomas — kortelės `done_when` sąlygos jungiamos IR, tad „praleisk,
    jei atsisakė ARBA jei nėra ko jungti" joje neišreiškiama. Modulis tai pasako pats, ir
    atsakymas įrašomas kaip kliento (jis juk tai ir pasakė), kad tolesni žingsniai praleistų
    save savo esamu `done_when`.
    """
    from ...contract.schema import Condition

    spec = catalog.module(call.module)
    for rule in getattr(spec, "answered_when", None) or []:
        if Condition.parse(rule.when).holds(facts) is not True:
            continue
        fact, value = rule.set.split("=", 1)
        if facts.get(fact) != value:
            ledger.record_client(state, rt, fact, value)
            if fact not in state.case.derived:
                state.case.derived.append(fact)
            rt.tracer.emit(
                "case", move="answered_elsewhere", module=call.module, by=rule.when, sets=rule.set
            )
        return True
    return False


def _skip_now(call: Any, facts: dict[str, str], *, fixed: frozenset[str] = frozenset()) -> bool:
    """Ar šis žingsnis NETAIKOMAS (`skip_when`) — bet kuri sąlyga pakanka.

    `done_when` reiškia „jau padaryta" ir jungia sąlygas IR; čia reikėjo ARBA: tilto žingsnių
    nebėra ko daryti, jei klientas atsisakė ARBA jei nėra kompiuterio. Gyvai 2026-10-02
    „neturiu kompiuterio" atėjo jau PO pasiūlymo, tad `answered_when` nebeveikė, ir agentas
    tris kartus prašė kišti laidą į kompiuterį, kurio nėra — o paskui naratorius išsigalvojo
    perkrovimą (7d banga).
    """
    from ...contract.schema import Condition

    for text in getattr(call, "skip_when", None) or []:
        if Condition.parse(text).holds(facts) is True:
            return True
    # v3 stage 4: `run_when` — the step applies only when ALL of it holds. The check after a fix
    # that was said reads past the facts that fix changed (`fixed`, #154: Wi-Fi switched on,
    # `wifi_on=yes`, the check was skipped); its other conditions still hold it back.
    run_when = [
        c
        for c in (Condition.parse(text) for text in (getattr(call, "run_when", None) or []))
        if c.fact not in fixed
    ]
    return bool(run_when) and not all(c.holds(facts) is True for c in run_when)


def _fix_took(call: Any, facts: dict[str, str]) -> bool:
    """A said fix stopped applying because of the fact it changes (`changes`): every `run_when`
    condition that no longer holds is on such a fact, and `skip_when` does not hold."""
    from ...contract.schema import Condition

    spec = catalog.module(call.module)
    changes = set(spec.changes if spec is not None else [])
    if not changes:
        return False
    if any(
        Condition.parse(t).holds(facts) is True for t in (getattr(call, "skip_when", None) or [])
    ):
        return False
    broken = [
        c
        for c in (Condition.parse(t) for t in (getattr(call, "run_when", None) or []))
        if c.holds(facts) is not True
    ]
    return bool(broken) and all(c.fact in changes for c in broken)


def _fix_just_said(state: Any, call: Any) -> frozenset[str]:
    """The facts the fix straight before this check changed, when it was said and done (#154);
    empty otherwise."""
    spec = catalog.module(call.module) if call is not None else None
    if spec is None or spec.kind != "verify" or state.case.solution is None:
        return frozenset()
    before = f"{state.case.fault}.{state.case.solution}.{state.case.step - 1}"
    if state.case.fix_said != before:
        return frozenset()
    card = catalog.card(state.case.fault)
    steps = card.solution[state.case.solution].steps if card is not None else []
    if not 0 < state.case.step <= len(steps):
        return frozenset()
    fix = catalog.module(steps[state.case.step - 1].module)
    return frozenset(fix.changes if fix is not None else [])


def _already_done(call: Any, facts: dict[str, str]) -> bool:
    """Does the card itself say this step is achieved (`done_when`)?"""
    from ...contract.schema import Condition

    conditions = [Condition.parse(text) for text in (getattr(call, "done_when", None) or [])]
    return bool(conditions) and all(c.holds(facts) is True for c in conditions)


def _is_escalate(call: Any) -> bool:
    spec = catalog.module(call.module) if call is not None else None
    return bool(spec and spec.kind == "escalate")


def _last_chance(state: Any, rt: Any, call: Any, step: Any) -> TurnPlan | None:
    """Tušti ėjimai kaupiasi — pirma sąžiningai pasakom, ko nepavyksta, ir duodam DAR VIENĄ šansą.

    Andrius (2026-10-05): *„agentas gali pasakyti, kad mums nepavyksta surasti routerio, jūs
    negalite pasakyti — klientas turi dar šansą pabandyti… dar vienas šansas visada, kad
    išvengtume, kai agentas nesuprato arba klientas nesuprato, ko nori agentas."*

    Vieną kartą vienam žingsniui. Jei po jo klientas vėl nieko nepridės, pasiduos `_repeat_guard`
    ir skambutis baigsis išvada bei meistru.
    """

    if not _no_way_forward(state):
        return None
    key = f"{state.case.fault}.{state.case.step}"
    if state.case.chances.get(key):
        return None
    state.case.chances[key] = True
    if _guided(state):
        # On their own device the caller decides: go on together, or a technician helps. The
        # words are written — the model used to improvise a step here (live 2026-11-04).
        rt.tracer.emit("case", move="guided_offer", module=call.module, fact=step.awaits)
        return TurnPlan(
            owner="procedure",
            rule="case.guided_offer",
            say=Say(
                kind="phrase", text=phrase("case.guided_offer"), stage="diagnosis", written=True
            ),
            awaiting=step.awaits,
        )
    state.turn.directives.last_chance = {
        "kas": _need_words(state, step.awaits) or "",
        "kodel": _why_words(state, step.awaits) or "",
    }
    rt.tracer.emit("case", move="last_chance", module=call.module, fact=step.awaits)
    return TurnPlan(
        owner="procedure",
        rule="case.last_chance",
        say=Say(kind="directive", goal=step.goal, stage="diagnosis"),
        awaiting=step.awaits,
    )


def _no_way_forward(state: Any) -> bool:
    """Ar šiame žingsnyje judėti pirmyn nebėra kaip?

    Dvi skirtingos kantrybės: tušti ėjimai (klientas kalba, bet nieko nepriduria) ir tyla
    (klientas nieko nesako). Tyla kantresnė ir turi savo žodžius, bet ir ji negali tęstis
    amžinai (8 banga).
    """
    from ...contract import limits

    if _guided(state):
        stall = limits.get("guided_stall_before_offer")
        silence = limits.get("guided_silence_before_offer")
    else:
        # Words that do not answer climb the ladder; only silence wears a step out.
        return state.case.silence_asks >= limits.get("silence_before_last_chance")
    return state.case.stall >= stall or state.case.silence_asks >= silence


def _not_done_yet(state: Any, rt: Any, call: Any) -> str | None:
    """„Dar neįjungiau" to „ar dabar veikia?" — the instruction before it is not done yet.

    Back to that instruction, said again — not the check asked once more, and never a „ne"
    that says the fix failed (live 2026-11-04: the check went round while the caller had not
    yet found the switch, and the model invented a symbol to look for)."""
    from ...perceive.detectors import says_not_done_yet

    if call.module != "verify" or not _step_was_asked(state):
        return None
    if not says_not_done_yet(state.dialog.last_heard):
        return None
    steps = _solution_steps(state)
    before = state.case.step - 1
    if not (0 <= before < len(steps)):
        return None
    spec = catalog.module(steps[before].module)
    if spec is None or spec.kind != "instruct":
        return None
    state.case.step = before
    state.case.awaiting = None
    state.case.step_said = -1
    state.case.stall = 0
    state.turn.heard_said = ""
    state.case.facts.pop("restored", None)
    state.diagnosis.evidence.pop("restored", None)
    state.case.said = [f for f in state.case.said if f != "restored"]
    rt.tracer.emit("case", move="back_to_step", module=steps[before].module)
    return "moved"


def reopen_on_finding(state: Any, rt: Any, text: str | None) -> bool:
    """During the registration the caller reports something the fix can act on („Wi-Fi
    išjungtas"): the walked ladder opens again at the step that finding leads to.

    A finding is an answer to one of the solution's own questions whose value some later step
    is waiting for (`run_when: [wifi_on=no]`). Only on a guided card, and never after the ticket
    exists."""
    if not text or state.ticket.ticket_id or not _guided(state):
        return False
    steps = _solution_steps(state)
    for index, call in enumerate(steps[: state.case.step]):  # only what we already walked
        spec = catalog.module(call.module)
        if spec is None or spec.kind != "ask":
            continue
        read = modules.read_answer(call, text, device=None)
        if read is None:
            continue
        fact, value = read
        if state.case.facts.get(fact) == value:
            continue
        if not _opens_fix(steps, index, spec, fact, value):
            continue
        _reopen_at(state, rt, index, fact, value)
        return True
    return False


def finding_listen(state: Any) -> list[dict[str, Any]]:
    """The ask steps already walked whose answer could be a finding during the registration,
    as plain {"module", "args"} — what the understanding layer reads the turn against (D-29).
    Empty when a finding cannot reopen the fix (no guided card, or the ticket exists)."""
    if state.ticket.ticket_id or not _guided(state):
        return []
    out = []
    for call in _solution_steps(state)[: state.case.step]:
        spec = catalog.module(call.module)
        if spec is not None and spec.kind == "ask":
            out.append({"module": call.module, "args": dict(call.args or {})})
    return out


def reopen_on_facts(state: Any, rt: Any, facts: dict[str, str]) -> bool:
    """`reopen_on_finding` for a finding the understanding layer already read: the facts the
    caller said, matched to the walked ask steps that state them (`answers: label -> fact=value`).
    """
    if not facts or state.ticket.ticket_id or not _guided(state):
        return False
    steps = _solution_steps(state)
    for index, call in enumerate(steps[: state.case.step]):
        spec = catalog.module(call.module)
        if spec is None or spec.kind != "ask":
            continue
        stated = set((spec.answers or {}).values())
        for fact, value in facts.items():
            if f"{fact}={value}" not in stated or state.case.facts.get(fact) == value:
                continue
            if _opens_fix(steps, index, spec, fact, value):
                _reopen_at(state, rt, index, fact, value)
                return True
    return False


def _opens_fix(steps: list, index: int, spec: Any, fact: str, value: str) -> bool:
    """A finding opens a FIX — an instruction waiting for exactly this value („Taip, tinka" to
    the contact question opened the paid-help step before this check)."""
    return any(
        f"{fact}={value}" in (later.run_when or [])
        and (catalog.module(later.module) or spec).kind == "instruct"
        for later in steps[index + 1 :]
    )


def _reopen_at(state: Any, rt: Any, index: int, fact: str, value: str) -> None:
    ledger.record_client(state, rt, fact, value)
    state.case.step, state.case.step_said, state.case.awaiting = index + 1, -1, None
    clarify.close(state)
    state.case.summarised, state.case.summary = False, None
    for mark in ("_escalate_why", "_ticket_note", "_result_how", "_result_said"):
        state.case.facts.pop(mark, None)
    state.ticket.reason = None
    state.case.facts["_reopened"] = "1"
    rt.tracer.emit("case", move="reopened_by_finding", fact=fact, value=value)


def _with_how_to_tell(words: str) -> str:
    """„… Pasakykite, ką matote." — unless the words already end in their own question."""
    if words.rstrip().endswith("?"):
        return words
    return f"{words} {phrase('case.how_to_tell')}"


def _guided_variant(state: Any, call: Any, model: str | None) -> str | None:
    """The step's next wording when it has to be said again: simpler, then where to tap, then
    the first wording — round and round, never the model's improvisation."""
    from ...contract.locale import phrase_or

    device = str((call.args or {}).get("device") or "")
    again = phrase_or(f"equipment.{device}.again.{call.module}", None) or phrase_or(
        f"modules.{call.module}.again", None
    )
    how = modules.how_words(call, model=model)
    how = _with_how_to_tell(how) if how else None
    said = modules.question_of(call, model=model)
    # „Mygtukų nematau" (#177): a step with no other words of its own is said the general way.
    plain = modules.question_of(call) if model and not again and not how else None
    words = [w for w in (again, how, plain if plain != said else None, said) if w]
    if not words:
        return None
    return words[(max(state.case.waits, 1) - 1) % len(words)]


def _guided(state: Any) -> bool:
    """Is the caller being led through a fix on their own device (`pace: guided`)?

    Diagnosis keeps its quick pace; once the solution runs, the agent waits as long as the
    caller works, and a step may take many turns (Andrius, 2026-11-04)."""
    if state.case.fault is None or state.case.solution is None:
        return False
    card = catalog.card(state.case.fault)
    return card is not None and card.pace == "guided"


def _need_words(state: Any, fact: str | None) -> str | None:
    """Ko nepavyksta išsiaiškinti — kliento kalba („kokios lemputės dega")."""
    if not fact:
        return None
    from ...evidence import gloss_label

    return gloss_label(fact) or None


def _why_words(state: Any, fact: str | None) -> str | None:
    """Kodėl to reikia — kortelės `needs.<faktas>.why`, jei ji tai pasako."""
    from ...contract.locale import maybe_phrase

    card = catalog.card(state.case.fault)
    need = card.needs.get(fact) if card and fact else None
    return maybe_phrase(need.why) if need else None


def _repeat_guard(state: Any, rt: Any, call: Any) -> TurnPlan | None:
    """A step that keeps being re-said is a step that is not working.

    Live 2026-09-28: the same reboot instruction went out six times because nothing counted.
    After `silence_repeat_max` the card decides — its `on_fail` runs once (different words, and
    the REASON with them) — and when there is none, the honest answer is a technician.
    """
    from ...contract import limits

    # Vedimas yra VIENAS kortelės žingsnis, einamas per daug punktų — tad raktas turi įtraukti ir
    # punktą. Gyvai 2026-10-01: kiekvienas atsakytas punktas didino tą patį skaitliuką, ir po
    # trečio agentas pasakė „telefonu neišspręsime, registruoju meistrą" — kaip tik tada, kai klientas
    # jau buvo prisijungęs prie routerio skydelio.
    if not _no_way_forward(state):
        # Klientas vis dar dirba su mumis (pridėjo faktą, klausė, pasakė „einu") — tai ne ciklas,
        # ir žingsnio atsisakyti negalima, kad ir kiek ėjimų tai užimtų (Andrius, 2026-10-05).
        return None
    key = f"{state.case.fault}.{state.case.step}"
    if call.module == "guide":
        key = f"{key}.{state.case.guide_step}"
    if _guided(state) and state.case.stall < 2 * limits.get("guided_stall_before_offer"):
        return None  # a guided step is said again in other words; only a long silence ends it
    seen = state.case.repeats.get(key, 0)
    if seen < limits.get("silence_repeat_max"):
        state.case.repeats[key] = seen + 1
        return None
    card = catalog.card(state.case.fault)
    steps = (
        card.solution[state.case.solution].steps if card and state.case.solution is not None else []
    )
    on_fail = steps[state.case.step].on_fail if 0 <= state.case.step < len(steps) else None
    if on_fail is not None and not state.case.retrying:
        state.case.retrying = True
        state.case.repeats[key] = 0
        rt.tracer.emit("case", move="repeat_limit", fault=state.case.fault, module=call.module)
        _explain_retry(state, rt)
        following = _current(state)
        return (
            _module_plan_inner(state, rt, following, ledger.facts_of(state), rule="case.retry")
            if following is not None
            else None
        )
    # The step WAS attempted — three times. Without recording that, `escalate.only_after`
    # sends us straight back into the same branch and the call spins (eval X_dhcp_silent,
    # 2026-09-30: repeat_gave_up -> phone_work_first -> the same step, for the rest of the
    # call).
    if call.module not in state.case.did:
        state.case.did.append(call.module)
    rt.tracer.emit("case", move="repeat_gave_up", fault=state.case.fault, module=call.module)
    state.case.facts.setdefault("_lost_the_thread", "yes")  # the conclusion says it
    clarify.note_unclear(state, call.module, clarify.patient_what(state, call.module))
    return _escalate(state, rt, state.case.fault, why="nesusikalbame")


def _retry_or_give_up(state: Any, rt: Any) -> str:
    """The verification says it did not work. The CARD decides what that means: its
    `on_fail` runs once, and when there is none — or it has already run — the fix is spent
    and a technician is the honest next step."""
    previous = state.case.step - 1
    card = catalog.card(state.case.fault)
    steps = (
        card.solution[state.case.solution].steps if card and state.case.solution is not None else []
    )
    previous = _retry_start(steps, previous)
    retry = steps[previous].on_fail if 0 <= previous < len(steps) else None
    key = f"{state.case.fault}.{previous}"
    if retry is not None and state.case.attempts.get(key, 0) == 0:
        state.case.attempts[key] = 1
        state.case.step = previous  # the card's clarified retry, once
        state.case.retrying = True
        state.case.awaiting = None
        _explain_retry(state, rt)
        rt.tracer.emit("case", move="retry", fault=state.case.fault, step=previous)
        return "moved"
    if state.case.fault and state.case.fault not in state.case.spent:
        state.case.spent.append(state.case.fault)
    state.case.awaiting = None
    if state.case.fault:
        state.case.dropped = {"fault": state.case.fault, "how": "did_not_help"}
    rt.tracer.emit("case", move="fix_failed", fault=state.case.fault)
    # The fix did not work, and the reading has changed since it started. Before a technician,
    # the CASE looks again: another card may still be open and one cheap question may settle it
    # ("klausimai patikrina ar atmeta hipotezę" — Andrius, 2026-09-23). It is the same facts,
    # so nothing is guessed; if nothing is left, the next pass escalates honestly.
    state.case.solution, state.case.step = None, 0
    return "reopen"


def _retry_start(steps: list, previous: int) -> int:
    """Where the card's retry starts: the step before the check, or — when that fix is said in
    several turns („Ištraukite…" → „Palaukite… ir įkiškite…", S5) — the instruction before it
    that carries the `on_fail`."""
    index = previous
    while 0 <= index < len(steps) and steps[index].on_fail is None:
        spec = catalog.module(steps[index].module)
        if spec is None or spec.kind != "instruct" or index == 0:
            return previous
        index -= 1
    return index if 0 <= index < len(steps) else previous


def _explain_retry(state: Any, rt: Any) -> None:
    """Why we are asking again. "Nematome, kad įrenginys būtų buvęs išjungtas" is the whole
    reason the caller is asked to repeat the reboot at the router's own socket — said kindly,
    never as blame."""
    from ...facts import gloss

    facts = ledger.facts_of(state)
    told = [
        part
        for part in (
            gloss("port_flapped", facts.get("port_flapped"), facts.get("line_device")),
            gloss("traffic", facts.get("traffic"), facts.get("line_device")),
        )
        if part
    ]
    if not told:
        return
    state.turn.directives.findings = {
        "faktai": ", ".join(told),
        "isvada": "",
        "solutions": "",
        "offer": "",
    }


def _proof_plan(state: Any, rt: Any, call: Any, facts: dict[str, str], step: Any, rule: str):
    """Patikra, kurios įrodymas jau yra: pasakom, ką matom, ir paklausiam kliento.

    Be šio ėjimo telemetrija uždarydavo patikrą tyliai: gyvai 2026-10-02 po pririšimo klientas
    nieko negirdėjo apie tai, kad srautas atsirado, o po sekundės išgirdo „telefonu
    neišspręsime" ir dar kad internetas neveiks — nors kompiuteris jau buvo pririštas.
    """
    from ...contract.schema import Condition
    from ...facts import summary as facts_summary

    keys = [Condition.parse(text).fact for text in (call.args.get("evidence") or [])]
    state.turn.directives.proof = {"faktai": facts_summary(facts, keys)}
    if (state.case.claimed or {}).get("how") == "checking":
        state.case.claimed = None  # the line shows it
    # Klausiam, tad ir laukiam atsakymo: be šito kliento „ne, vis tiek neveikia" niekur
    # nenukeliautų — žingsnį uždarytų ta pati telemetrija, kuri jau sako, kad veikia.
    answer = modules.answer_from_label(call, "yes")
    awaits = step.awaits or (answer[0] if answer else None)
    state.case.awaiting = awaits
    if awaits:
        state.diagnosis.pending_evidence_key = awaits
    rt.tracer.emit("case", move="proof", module=call.module, facts=state.turn.directives.proof)
    words = _after_action_words(state)
    if words:
        rt.tracer.emit("case", move="check_after_action", done=state.turn.action_done)
        return TurnPlan(
            owner="procedure",
            rule=rule,
            say=Say(kind="phrase", text=words, stage="diagnosis", written=True),
            awaiting=awaits,
        )
    return TurnPlan(
        owner="procedure",
        rule=rule,
        say=Say(kind="directive", goal=step.goal, stage="diagnosis"),
        awaiting=awaits,
    )


def _after_action_words(state: Any) -> str | None:
    """The engine's own action ran in this turn and the line shows it worked (#152): what was
    done, what the line shows, and the check — in written words, with the device that was
    bound („Matau linijoje jūsų kompiuterį — pririšau jį…", not „routerį", #153)."""
    from ...contract.locale import phrase_or

    done = state.turn.action_done
    if not done:
        return None
    if ledger.facts_of(state).get("traffic") != "flowing":
        return None  # the line shows no traffic: no „Srautas jau eina" (`action_done_words`)
    device = done.get("device") or "router"
    told = action_done_words(state)
    ask = phrase_or(f"case.works_now.{device}", None) or phrase_or("case.works_now.default", None)
    if not told or not ask:
        return None
    done["told"] = True
    return " ".join(part for part in (told, phrase_or("case.line_flowing", ""), ask) if part)


def action_done_words(state: Any) -> str | None:
    """What the engine's own action did in this turn („Matau linijoje jūsų kompiuterį —
    pririšau jį…"), when the check has not said it yet: the reply says it first, whatever the
    turn goes on to (#152: with no traffic yet the check is worded by the model and the bind
    went untold)."""
    from ...contract.locale import phrase_or

    done = state.turn.action_done
    if not done or done.get("told"):
        return None
    device = done.get("device") or "router"
    return phrase_or(f"modules.{done['module']}.done.{device}", None)


def _cause_words(state: Any) -> str:
    """WHY it happened, when a fix check found it (U10: the ending carries its conclusion)."""
    from ...contract.locale import phrase_or

    cause = phrase_or(state.case.cause, None) if state.case.cause else None
    return f" and, in one sentence, why it happened: {cause}" if cause else ""


def _conclusion(state: Any) -> str:
    """The solved fault in the caller's words: what it was, what we did, that it works.

    Andrius (2026-10-13): *„turime visuomet išvadą, koks gedimas čia buvo"* — before this a
    rebooted router ended in „Džiaugiuosi, kad viskas susitvarkė", with nothing about what
    had been wrong. Everything comes from what the engine already holds: the fix check's
    cause or the card's own words, and the steps that actually ran.
    """
    from ...contract.locale import phrase, phrase_or

    what = (phrase_or(state.case.cause, None) if state.case.cause else None) or phrase_or(
        f"summary.resolved.{state.case.fault}", None
    )
    did = []
    for module in state.case.worked:
        words = phrase_or(f"summary.did.{module}", "")
        if words and words not in did:
            did.append(words)
    parts = []
    if what:
        parts.append(f"what the fault was — {what}")
    if did:
        parts.append(f"what we did — {', '.join(did)}")
    parts.append(f"that it works now — {phrase('summary.resolved.works_now')}")
    return "; ".join(parts)


def _resolved(state: Any, rt: Any) -> TurnPlan:
    """The solution ran and the line agrees: say it works and close warmly. The engine
    closes on ITS verdict, never on the caller's word alone (D-07)."""
    rt.tracer.emit("case", move="resolved", fault=state.case.fault)
    clarify.close(state)
    from ...perceive.detectors import detect_farewell

    if detect_farewell(state.dialog.last_heard):
        # They said goodbye in the same breath as „veikia": no „anything else?" — the result,
        # its cause, and the goodbye, and the call ends (live 2026-10-13).
        return TurnPlan(
            owner="diagnosis",
            rule="case.resolved",
            action=Action(type="close", name="resolved", args={"complete": True}),
            say=Say(
                kind="directive",
                goal="the CONCLUSION in one or two short sentences — "
                + _conclusion(state)
                + " — then thank them and say a warm goodbye; no question",
                stage="closing",
            ),
        )
    return TurnPlan(
        owner="diagnosis",
        rule="case.resolved",
        action=Action(type="close", name="resolved"),
        say=Say(
            kind="directive",
            goal="the CONCLUSION in one or two short sentences — "
            + _conclusion(state)
            + " — and only then ask whether they have any other questions; the goodbye comes "
            "when they decline",
            stage="diagnosis",
        ),
    )


# --- one module, one turn -------------------------------------------------------------


def _step_plan(
    state: Any, rt: Any, call, facts: dict[str, str], rule: str | None = None
) -> TurnPlan:
    return _module_plan(state, rt, call, facts, rule=rule or f"case.{call.module}")


def _module_plan(state: Any, rt: Any, call, facts: dict[str, str], *, rule: str) -> TurnPlan:
    """What this module asks of the turn."""
    # The Case decides this turn: an evidence question left by the old reading layer is not
    # this turn's goal (it chose the narrator's skill and overrode the step).
    state.turn.directives.evidence = None
    return _module_plan_inner(state, rt, call, facts, rule=rule)


def _module_plan_inner(state: Any, rt: Any, call, facts: dict[str, str], *, rule: str) -> TurnPlan:
    """What this module asks of the turn. `on_fail` retries are the card's business, and a
    step the equipment catalogue cannot word is skipped rather than improvised."""
    from ...contract import limits

    model = _model_for(state, call)
    call = _at_guide_step(state, call)
    step = modules.plan_step(call, model=model)
    spec = catalog.module(call.module)
    worded_only = step is not None and (step.kind == "instruct" or (spec and spec.worded_only))
    if step is None or (worded_only and not step.text):
        rt.tracer.emit("case", move="skip", module=call.module, why="no wording for this device")
        _advance(state, rt, ran=False)
        following = _current(state)
        if following is not None:
            return _module_plan_inner(state, rt, following, facts, rule=f"case.{following.module}")
        return _escalate(state, rt, state.case.fault)

    settled = _answered_elsewhere(state, rt, call, facts)
    if settled:
        facts = ledger.facts_of(state)
    insists = _confirms_hypothesis(call) and state.case.step_said != state.case.step
    done_before = _done_before(state, call, facts)
    already = (
        settled
        or done_before
        or _skip_now(call, facts, fixed=_fix_just_said(state, call))
        or _already_done(call, facts)
        or (
            step.kind == "ask"
            and step.awaits
            and _client_said(state, step.awaits)
            # Hipotezę patvirtinančio klausimo NEPRALEIDŽIA pakeliui pasakytas faktas. Gyvai
            # 2026-10-02: iš „dėžutė visiškai atrodo kaip be maitinimų" modelis padarė
            # `power_cable=unplugged`, ir maitinimo klausimas — be kurio „routeris sugedęs" yra
            # spėjimas — buvo praleistas kaip „jau žinomas". Spėjimas apie išvaizdą nėra
            # atsakymas (7d banga).
            and not insists
        )
    )
    if already:
        # They already told us, or the card says this step is achieved — asking again is how an
        # agent stops sounding like a person ("ar galite prieiti prie routerio?" right after
        # "esu prie routerio"). The ORDER of the fix is untouched: only what is already true is
        # passed over.
        rt.tracer.emit("case", move="known", module=call.module, fact=step.awaits)
        if done_before:
            rt.tracer.emit("case", move="done_before", module=call.module)
            state.case.skipped_done = state.case.step
        _advance(state, rt, ran=False)
        following = _current(state)
        if following is not None:
            return _module_plan_inner(state, rt, following, facts, rule=f"case.{following.module}")
        return _escalate(state, rt, state.case.fault)
    state.case.awaiting = step.awaits
    if step.awaits:
        state.diagnosis.pending_evidence_key = step.awaits
    # Pokalbio sluoksnio laukimo būsena. Iki 8 bangos `dialog.awaiting` ir `awaiting_turns` v2
    # variklyje buvo tik SKAITOMI — niekas jų nepildė, tad visa kantrybės direktyvų šeima
    # („klientas dar daro, nekartok", „suskaidyk į mažesnį", „pasiteirauk, kaip sekasi") niekada
    # nesuveikdavo. Tai penktas tos pačios šeimos radinys po `step_perception_options`,
    # `bridge_bound`, `step_said` ir `progress_key`.
    state.dialog.awaiting = step.awaits or ("client_action" if step.kind != "action" else None)
    state.dialog.awaiting_turns = state.case.waits
    if not state.turn.heard_said and state.turn.said_back:
        _say_back_heard(state)
    doubted = state.case.hedged.get(step.awaits or "")
    if doubted and not _client_said(state, step.awaits) and state.case.step_said != state.case.step:
        # They said it earlier, with their own doubt („lyg ir įjungtas"): the step is asked,
        # and the reply says what they told us, so they know why we look again.
        from ...fact_catalog import said_back

        words = said_back(step.awaits, str(doubted.get("value") or ""))
        if words:
            state.turn.directives.recheck = {"faktas": words, "nedrąsiai": True}
    elif (
        step.awaits
        and not _client_said(state, step.awaits)
        and state.case.step_said != state.case.step
    ):
        _overheard_recheck(state, step.awaits)
    if insists and step.awaits and _client_said(state, step.awaits):
        # Klientas tai jau užsiminė, bet klausimas yra per svarbus, kad eitume iš spėjimo:
        # patikslinam, o ne klausiam tuščiai („jūs sakėte, kad… patikslinu").
        value = state.case.facts.get(step.awaits) or ""
        state.turn.directives.recheck = {"faktas": fact_words(step.awaits, value)}
    asked = _opening_question(state, call) or modules.question_of(call, model=model)
    if step.kind == "instruct":
        _note_the_line(state, facts)
    waiting = _wait_while_doing(state, rt, call, step)
    if waiting is not None:
        return waiting
    if step.kind == "instruct" and _just_acknowledged(state):
        # They said "gerai" — they are doing it. Repeating the instruction is what makes an
        # agent sound like a machine; the 2b skill already knows how to wait.
        rt.tracer.emit("case", move="wait", module=call.module)
        return TurnPlan(
            owner="procedure",
            rule="case.wait",
            say=Say(
                kind="directive",
                goal="they are doing it — say you will wait, nothing else",
                stage="diagnosis",
            ),
            awaiting=step.awaits,
        )
    ladder = clarify.open_ladder(state)
    if (
        ladder is not None
        and state.case.step_said == state.case.step
        and state.dialog.last_heard
        and step.kind in ("ask", "instruct", "verify")
        and not _asked_to_repeat(state)
    ):
        # Back to the question after something else: in the other rung's words, none climbed.
        asked = clarify.again(state, ladder)
        if not _asks_us(state) and not state.turn.also_asked:
            return _clarify_plan(state, asked)
    if (
        step.kind in ("ask", "instruct")
        and limits.get("scripted_step_words")
        and _asked_to_repeat(state)
        and (asked or step.text)
    ):
        # Klientas paprašė pakartoti: tie patys žodžiai, be modelio ir be naujos redakcijos.
        rt.tracer.emit("case", move="repeat_as_asked", module=call.module)
        return TurnPlan(
            owner="procedure",
            rule=rule,
            say=Say(
                kind="phrase",
                text=(asked or step.text or "").strip(),
                stage="diagnosis",
                written=True,
            ),
            awaiting=step.awaits,
        )
    if _system_asked_enough(state, call):
        ledger.record_assumed(state, rt, "device_os", "generic")
        rt.tracer.emit("case", move="assume", fact="device_os", value="generic")
        _advance(state, rt, ran=False)
        return _step_plan(state, rt, _current(state), ledger.facts_of(state))
    if step.kind in ("ask", "instruct"):
        chance = _last_chance(state, rt, call, step)
        if chance is not None:
            return chance
        exhausted = _repeat_guard(state, rt, call)
        if exhausted is not None:
            return exhausted
    state.case.delivered = state.case.step
    if step.kind == "escalate":
        # The card itself ends with a technician (a dead router): not fixable by phone.
        why = str(call.args.get("why") or "telefonu_nepataisoma")
        return _escalate(state, rt, state.case.fault, note=step.note, why=why)
    if step.kind == "inform":
        # The conclusion with nothing registered: the service works, the caller declined help.
        rt.tracer.emit("case", move="conclude", module=call.module)
        return TurnPlan(
            owner="procedure",
            rule="case.conclude",
            action=Action(type="close", name="inform"),
            say=Say(kind="phrase", text=asked or "", stage="closing", written=True),
        )
    if step.kind == "action":
        waits = _line_does_not_show(state, rt, call, facts)
        if waits is not None:
            return waits
        # A module with words ANNOUNCES what the engine is doing and the turn ends there —
        # the caller hears "pririšiu, sekundėlę" instead of a silent chain of tools (full
        # eval, S1). A module without words is internal plumbing: silent, same turn.
        # The turn goes on to the check (#152): „pririšiu, sekundėlę" and then 15 s of silence
        # until the caller spoke again (live 2026-12-21). The words it announces are said by the
        # check, in the past tense; they stay here for a turn whose hop budget ends at the action.
        speaks = bool(asked)
        return TurnPlan(
            owner="procedure",
            rule=rule,
            action=Action(type="tool", name=step.tool, args={"customer_id": _cid(state)}),
            say=Say(kind="directive", text=asked, goal=step.goal, stage="diagnosis")
            if speaks
            else Say(kind="none"),
            redecide_after_action=True,
        )
    if step.kind == "verify":
        if _verify_must_be_told(state, call) and modules.step_done(call, facts) is True:
            # Įrodymas jau yra (zondas atsakė ankstesniame ėjime), tad šis ėjimas nebezonduoja —
            # jis PASAKO, ką linija rodo, ir paklausia kliento. Andrius (2026-09-28): *„turėtų
            # pasakyti, kad matau, jog srautas atsirado… ir pasiklausti kliento."*
            if _caller_says_it_works(state) and _line_and_caller_agree(state, rt):
                # …unless they already said it („Gerai, ačiū, veikia…"): the line agrees and
                # their answer is in — asking „ar jums jau veikia?" again drifted the call away
                # from the registration (eval S4b, 2026-10-12). Settle it and decide again.
                state.case.step_said = state.case.step
                state.case.facts["_restored_step"] = str(state.case.step)
                rt.tracer.emit("case", move="restored_unasked", step=state.case.step)
                return TurnPlan(
                    owner="procedure",
                    rule=rule,
                    say=Say(kind="none"),
                    redecide_after_action=True,
                )
            return _proof_plan(state, rt, call, facts, step, rule)
        state.case.awaiting_probe = True
        return TurnPlan(
            owner="procedure",
            rule=rule,
            action=Action(type="tool", name=step.tool, args={"customer_id": _cid(state)}),
            say=Say(
                kind="directive",
                goal=step.goal,
                stage="diagnosis",
                knowledge_need=call.knowledge_need,
            ),
            awaiting=step.awaits,
            redecide_after_action=True,
        )
    if (
        _guided(state)
        and step.kind in ("ask", "instruct")
        and state.case.step_said == state.case.step
    ):
        variant = _guided_variant(state, call, model)
        if variant:
            # The same step again, in OTHER written words: a simpler question, then where to tap
            # (Andrius, 2026-11-05: „pasitikslinti galima tą pačią info kitokiais klausimais").
            rt.tracer.emit("case", move="said_differently", module=call.module, at=state.case.waits)
            if not _phrased(state, step):
                return _written_plan(state, rt, call, step, variant, rule)
            asked = variant
    if (asked or step.text) and _say_as_written(state, step, rt):
        return _written_plan(state, rt, call, step, asked, rule)
    return TurnPlan(
        owner="procedure",
        rule=rule,
        # A module that asks speaks its own question; an instruction speaks the catalogue's
        # words for this device, and both are a FALLBACK — the narrator words them.
        say=Say(
            kind="directive",
            text=asked or step.text,
            goal=step.goal,
            stage="diagnosis",
            # Kortelės paprašytos gilesnės žinios keliauja su ŠIO žingsnio planu: jei žingsnį perėmė
            # kitas modulis (praleistas, jau padarytas), poreikis eina su juo, ne su šiuo.
            knowledge_need=call.knowledge_need,
            fallback=_written_words(state, step, asked) if _phrased(state, step) else None,
            lead=(_did_not_help(state, step) or None) if _phrased(state, step) else None,
        ),
        awaiting=step.awaits,
    )


def _line_and_caller_agree(state: Any, rt: Any) -> bool:
    """Their „veikia" is taken as the check's answer, unless the guard holds it."""
    ledger.record_client(state, rt, "restored", "yes")
    return state.case.facts.get("restored") == "yes"


def _opening_question(state: Any, call: Any) -> str | None:
    """The module's `ask_first` when the card step before it did not run (it opens the topic)."""
    spec = catalog.module(call.module)
    if spec is None or not spec.ask_first or state.case.solution is None:
        return None
    card = catalog.card(state.case.fault)
    steps = card.solution[state.case.solution].steps if card is not None else []
    before = steps[state.case.step - 1] if 0 < state.case.step <= len(steps) else None
    if before is not None and before.module in state.case.worked:
        return None
    return maybe_phrase(spec.ask_first)


def _wait_words(state: Any) -> str:
    """„Gerai, palauksiu." once; the next in a row is not the same words again."""
    return phrase("case.wait_doing" if state.case.doing_turns <= 1 else "case.wait_still")


def _wait_on_a_question(state: Any, rt: Any, what: str) -> TurnPlan | None:
    """„Palaukit" to an offer or an agreement that is no step: we wait and it stays open. None
    past `step_doing_max` in a row: it is asked again."""
    from ...contract import limits

    if state.case.doing_turns >= limits.get("step_doing_max"):
        rt.tracer.emit("case", move="doing_cap", module=what, turns=state.case.doing_turns)
        return None
    state.case.doing_turns += 1
    state.turn.step_doing = True  # they are busy: the run counts on, the reply is no loop
    rt.tracer.emit("case", move="wait_doing", module=what, turns=state.case.doing_turns)
    return TurnPlan(
        owner="procedure",
        rule="case.wait_doing",
        say=Say(kind="phrase", text=_wait_words(state), stage="diagnosis", written=True),
    )


def _wait_while_doing(state: Any, rt: Any, call: Any, step: Any) -> TurnPlan | None:
    """„Taip, palaukit, tikrinu" to a step already said (#139, #151, contract 6.4): the agent
    waits — „Gerai, palauksiu." in written words, the step not said again. Perceive held what
    the turn said (`turn.step_doing`). Past `step_doing_max` such turns in a row the step gets
    its usual help (said in other words)."""
    from ...contract import limits

    if not state.turn.step_doing or step.kind not in ("ask", "instruct", "verify"):
        return None
    if state.case.step_said != state.case.step:
        return None
    if state.case.doing_turns >= limits.get("step_doing_max"):
        rt.tracer.emit("case", move="doing_cap", module=call.module, turns=state.case.doing_turns)
        return None
    state.case.doing_turns += 1
    state.case.waited_at = _step_key_now(state)
    if state.case.confirming:
        state.case.confirming["waited"] = True
    rt.tracer.emit("case", move="wait_doing", module=call.module, turns=state.case.doing_turns)
    return TurnPlan(
        owner="procedure",
        rule="case.wait_doing",
        say=Say(kind="phrase", text=_wait_words(state), stage="diagnosis", written=True),
        awaiting=step.awaits,
    )


def _phrased(state: Any, step: Any) -> bool:
    """Does the speaker word this guided step itself, checked by the engine?

    Live 2026-11-10: the written words went out the same whatever the caller had just said
    („palaukit", „kurį tinklą?"), with the same prefix and tail each turn. The speaker sees the
    case and the moment; the engine still decides the step and checks the reply kept it."""
    from ...contract import limits

    return (
        bool(limits.get("phrase_guided_steps"))
        and _guided(state)
        and step.kind in ("ask", "instruct")
    )


def _line_does_not_show(state: Any, rt: Any, call, facts: dict[str, str]) -> TurnPlan | None:
    """An action whose `requires` the line does not show waits (N3): the step that should have
    produced it is taken back, and the caller hears what we do NOT see yet."""
    from ...contract.locale import phrase

    spec = catalog.module(call.module)
    if spec is None or not spec.requires:
        return None
    missing = [
        need for need in spec.requires if facts.get(need.split("=", 1)[0]) != need.split("=", 1)[1]
    ]
    if not missing:
        return None
    turn = str(state.dialog.turn_count)
    if state.case.facts.get("_line_read_turn") != turn:
        # Read the line FIRST, in this same turn: the caller may have just done it, and the
        # facts are from the last read (the demo's plug simulation changes the line too).
        state.case.facts["_line_read_turn"] = turn
        rt.tracer.emit("case", move="line_check_before", module=call.module, missing=missing)
        return TurnPlan(
            owner="diagnosis",
            rule="case.probe",
            action=Action(
                type="tool", name="diagnose_connection", args={"customer_id": _cid(state)}
            ),
            say=Say(kind="none"),
            redecide_after_action=True,
        )
    rt.tracer.emit("case", move="action_waits", module=call.module, missing=missing)
    if state.case.step > 0:
        state.case.step -= 1  # the step that was to produce it is not done after all
        before = _current(state)
        if before is not None:
            for done in (state.case.did, state.case.worked):
                if done and done[-1] == before.module:
                    done.pop()
    return TurnPlan(
        owner="procedure",
        rule=f"case.{call.module}.waits",
        say=Say(kind="phrase", text=phrase(spec.unmet) if spec.unmet else None, stage="diagnosis"),
    )


def _escalate(
    state: Any,
    rt: Any,
    fault: str | None,
    note: str | None = None,
    why: str = "sprendimas_baigtas",
) -> TurnPlan:
    """Telephone help is over: the contact dialogue collects the details and the engine
    registers (the ticket path is unchanged — wave 1b).

    Before it is over, the card gets a say: `escalate.only_after` names the phone work that
    must have been done, because a technician arriving to power-cycle a router is a visit we
    wasted (Andrius, 2026-09-23). When that work is still possible, it happens instead.
    """
    from ...execute.ticket import request_ticket
    from ...ticket_types import is_review, review_goal

    state.case.dropped = None  # nothing new to try: the summary says what was tried
    if why == "sprendimas_baigtas" and state.case.facts.get("_escalate_why"):
        why = state.case.facts["_escalate_why"]  # said on the conclusion turn, kept for this one
    elif state.case.facts.get("_offered_before") and state.case.facts.get("_escalate_why"):
        # The card's own end after the offer on the way: the caller's reason still stands.
        why = state.case.facts["_escalate_why"]
    walked = _guided(state) and bool(state.case.worked)
    if why in ("sprendimas_baigtas", "telefonu_nepataisoma") and walked:
        # The whole ladder was walked together: a technician, not a call-back (2026-11-05).
        why = "visi_veiksmai"
    if why in ("sprendimas_baigtas", "telefonu_nepataisoma"):
        # Nothing says what a technician would do there: the line works and the caller says it
        # does not, or no card explains the fault (Andrius, 2026-10-22). A colleague reviews it.
        why = _review_by_fault(fault) or why
    pending = _phone_work_left(state, fault)
    if pending is not None and why in ("klientas_praso", "klientas_nenori"):
        # The CALLER asked for a technician while phone work is left (Andrius, 2026-10-14):
        # one honest offer — „we can fix it now, together" — and their answer decides. Not
        # insisting: the second time it is their call, and the ticket says what was not done.
        if "_phone_work_offer" not in state.case.facts:
            state.case.facts["_phone_work_offer"] = pending
            end_the_conflict(state, rt, "phone_work_offer")
            _new_offer(state)
            rt.tracer.emit("case", move="phone_work_offer", fault=fault, module=pending)
            from ...contract.locale import phrase, phrase_or

            work = phrase_or(f"summary.work_noun.{pending}", None)
            text = (
                phrase("case.phone_work_offer", work=work)
                if work
                else phrase("case.phone_work_offer_plain")
            )
            return TurnPlan(
                owner="procedure",
                rule="case.phone_work_offer",
                say=Say(kind="phrase", text=text, stage="diagnosis"),
            )
        pending = None  # offered once already — their choice stands
    if pending is not None:
        rt.tracer.emit("case", move="phone_work_first", fault=fault, module=pending)
        started = _start_branch_with(state, rt, fault, pending)
        if started is not None:
            return started
    offered = _offer_before(state, rt, fault, why)
    if offered is not None:
        return offered
    card = catalog.card(fault) if fault else None
    if card is not None and card.escalate and not state.case.facts.get("_phone_work_declined"):
        # (the card's note assumes its phone work ran — not when the caller declined it)
        note = note or card.escalate.note
    state.case.fault = state.case.fault or fault
    # IŠVADA prieš registraciją — savo ėjimu. Andrius (2026-10-02): *„pasakyti, ką padarėme ir
    # kodėl registruojame tiketą… klientas atsimins galutinį pokalbį."* Atskiras ėjimas, nes
    # išvada + kontakto klausimas viename atsakyme nebetelpa: srauto sargas baigia atsakymą ties
    # 200 simbolių, ir klausimas nukristų (7 bangos G34). Tiketo dialogas pradedamas TIK po jos,
    # kad tiketo taisyklė (3 eilutė) šio ėjimo nepaimtų.
    live_facts = ledger.facts_of(state)
    if _bridge_live(state, live_facts):
        # Laikinas internetas tikrai PALEISTAS. Šią žymę rašė tik v1 vedlys (`execute/diagnosis`),
        # tad v2 skambutyje tiketo įvadas „internetas kol kas veikia per kompiuterį" ir tiketo
        # aprašymas apie tiltą buvo tamsūs: gyvai 2026-10-02 klientas išgirdo „telefonu
        # neišspręsime", o paskui dar ir kad internetas neveiks, nors kompiuteris buvo pririštas.
        state.resolution.bridge_bound = True
    if not state.case.summarised and why != "kliento_pagalba":
        # (Paid help the caller has just agreed to: they heard the conclusion with the offer.)
        told = _summary_words(state, card, live_facts)
        state.case.summarised = True
        state.case.facts["_escalate_why"] = why
        if told:
            state.turn.directives.summary = told
            state.case.summary = told
            rt.tracer.emit("case", move="summary", fault=fault, said=told)
            goal = "sum up what was done and why"
            if walked:
                # Andrius (2026-11-05): „atlikome visus veiksmus, kuriuos galima telefonu — registruoju
                # meistrui". The technician gets the whole walked path on the ticket.
                goal = (
                    "say that together you did everything that can be done by phone (name it "
                    "briefly), the internet still does not work, so you are registering it for a "
                    "technician who will already know what was checked"
                )
            return TurnPlan(
                owner="procedure",
                rule="case.summary",
                say=Say(kind="directive", goal=goal, stage="diagnosis"),
            )
    if note:
        state.case.facts.setdefault("_ticket_note", note)
    request_ticket(state, rt, why)
    rt.tracer.emit("case", move="escalate", fault=fault, note=note)
    goal = "say WHY the phone cannot fix this and that a technician will be registered"
    if why == "kliento_pagalba":
        goal = (
            "say you are registering the paid help they agreed to: a technician will call them "
            "and tell the price and the options — promise nothing else"
        )
    elif is_review(state):
        goal = review_goal(state)
    unchecked = _unchecked_words(state)
    if unchecked:
        # "Jūs nežinote, ar neveikia visuose įrenginiuose" — the caller must hear what stayed
        # unclear BEFORE a technician is registered in their name (Andrius, 2026-09-23).
        goal = f"{goal}. Say plainly what we could not check together: {unchecked}"
    return TurnPlan(
        owner="ticket",
        rule="case.escalate",
        say=Say(kind="directive", goal=goal, stage="ticket"),
    )


def _technician_wanted(state: Any, rt: Any) -> TurnPlan | None:
    """The caller wants a technician — the engine decides, and asks when it only inferred it.

    Andrius (2026-10-13): „klientas pats prašo meistro" is a reason to register. An explicit
    request („registruokit meistrą") is the caller's own decision: the engine registers. The
    analyst's `wants_technician` is an inference („gal geriau atvažiuotų kas nors"), so the
    engine asks first — „patikslinti, ne spėti".
    """
    s = state
    if not (s.case.fault and s.case.in_progress) or s.ticket.stage or s.ticket.ticket_id:
        return None
    if s.case.summarised:
        return None  # the registration is already on its way
    heard = s.dialog.last_heard
    out = _current(state)
    if out is not None and out.module == "offer_fix" and _step_was_asked(state):
        # „Taip, registruokite" answers the paid-help offer that is out: the Case reads it and
        # registers as that help, not as a technician the caller demanded.
        return None
    offered = s.case.facts.get("_phone_work_offer")
    if offered and offered not in _OFFER_SETTLED:
        return _answer_to_the_phone_work_offer(state, rt, offered, heard)
    if guard.demands_ticket(heard):
        # The caller said it themselves: the engine handles it now, and the analyst's later
        # inference of the same wish must not ask it again (eval D8e).
        s.case.technician_offer = "answered"
        # The same words may answer the question that is out („Aš noriu registruoti gedimą" to
        # the bridge offer is also a no to the bridge) — the ticket says what they declined.
        call = _current(state)
        if call is not None and _step_was_asked(state):
            read = modules.read_answer(call, heard, device=_device(state))
            if read is not None:
                ledger.record_client(state, rt, read[0], read[1])
        rt.tracer.emit("case", move="technician_demanded", fault=s.case.fault)
        return _escalate(state, rt, s.case.fault, why="klientas_praso")
    if s.case.technician_offer in ("asked", "clarify"):
        s.turn.answers_offer = True
        # „Meistrą ar pabandome kartu?" is a choice, not a yes/no (#79, live 2026-11-20: „Taip,
        # galvojau." registered, and „Galiu prieiti, pabandome kartu" could not undo it).
        choice = technician_choice(heard)
        if choice == "technician" and guard.not_standing(
            heard, lambda words: technician_choice(words) == "technician"
        ):
            choice = None  # „Meistrą… palaukit": put off, not chosen
        fixed = guard.not_the_result(heard, asked=False, fixing=ledger.fixing_words(s)) is None
        if choice is None and fixed:
            s.case.technician_offer = "answered"
            return None  # „Jau veikia" to the offer: the check has its answer
        if choice is None and s.case.technician_offer == "asked":
            s.case.technician_offer = "clarify"
            rt.tracer.emit("case", move="technician_offer_clarify", fault=s.case.fault)
            from ...contract.locale import phrase

            return TurnPlan(
                owner="procedure",
                rule="case.technician_offer",
                say=Say(
                    kind="phrase", text=phrase("case.technician_offer_clarify"), stage="diagnosis"
                ),
            )
        s.case.technician_offer = "answered"
        if choice == "technician":
            rt.tracer.emit("case", move="technician_agreed", fault=s.case.fault)
            return _escalate(state, rt, s.case.fault, why="klientas_praso")
        rt.tracer.emit("case", move="technician_not_wanted", fault=s.case.fault)
        return None  # „pabandom kartu" (or still no choice) — the fix goes on
    if s.case.technician_offer == "due" and _technician_on_the_way(state):
        # The card already got to its pre-technician offer („meistrą registruosime, o kol
        # atvyks — internetas per kompiuterį?"): the inferred wish is moot, and asking it would
        # cut that offer off (replay of live 2026-11-24: „Ar norite meistro?" in its place).
        s.case.technician_offer = "answered"
        rt.tracer.emit("case", move="technician_offer_moot", fault=s.case.fault)
        return None
    if s.case.technician_offer == "due":
        s.case.technician_offer = "asked"
        rt.tracer.emit("case", move="technician_offer", fault=s.case.fault)
        from ...contract.locale import phrase

        return TurnPlan(
            owner="procedure",
            rule="case.technician_offer",
            say=Say(kind="phrase", text=phrase("case.technician_offer"), stage="diagnosis"),
        )
    return None


def technician_question_open(state: Any) -> bool:
    """„Užregistruokit meistrą" mid-fix, before it was talked over: phone work the card insists on
    is left, and no offer to do it, nor any other registration offer, went out."""
    s = state
    facts = s.case.facts
    out = _current(state)
    return bool(
        s.case.fault
        and s.case.in_progress
        and not s.case.summarised
        and not facts.get("_phone_work_offer")
        and not facts.get("_away_offer")
        and s.case.technician_offer not in ("asked", "clarify")
        and not (out is not None and out.module == "offer_fix" and _step_was_asked(state))
        and not _technician_on_the_way(state)
        and _phone_work_left(state, s.case.fault) is not None
    )


def technician_asked(state: Any, rt: Any, *, declined: bool) -> TurnPlan | None:
    """The technician the caller asked for, after they were asked what for: the one offer to do the
    phone work together, or — `declined`: they asked again — the conclusion and the registration."""
    fault = state.case.fault
    if not fault or state.case.summarised:
        return None
    pending = _phone_work_left(state, fault)
    if declined and pending is not None:
        state.case.facts["_phone_work_offer"] = "declined"
        state.case.facts["_phone_work_declined"] = pending
        # They asked twice: the card's own offer is not a third thing in the way.
        state.case.facts["_offered_before"] = "declined"
    rt.tracer.emit("case", move="technician_demanded", fault=fault)
    return _escalate(state, rt, fault, why="klientas_praso")


def _technician_on_the_way(state: Any) -> bool:
    """The card is at (or past) a step it offers before the technician — the technician is
    its own conclusion now, not a question."""
    s = state
    if s.case.facts.get("_offered_before"):
        return True
    card = catalog.card(s.case.fault) if s.case.fault else None
    if card is None or card.escalate is None or not card.escalate.offer_before:
        return False
    if s.case.solution is None or s.case.step is None:
        return False
    steps = card.solution[s.case.solution].steps
    at = [i for i, call in enumerate(steps) if call.module in card.escalate.offer_before]
    return bool(at) and s.case.step >= at[0]


def technician_choice(heard: str | None) -> str | None:
    """The answer to „meistrą ar pabandome kartu?": "technician", "try" or None (no choice in
    it — a bare „taip" answers neither). When both are said, the later one counts — the caller
    talks their way to it."""
    from ...evidence import _fold
    from ...faq import describes_caller
    from ...perceive.detectors import detect_refuse_or_ticket

    low = _fold(heard or "")
    if not low:
        return None
    negation = tuple(_fold(n) for n in vocab("negation_prefixes"))

    def last(marks: list[str], exact: tuple[str, ...] = ()) -> int:
        at = -1
        words = low.split()
        written = (heard or "").lower().split()  # folding keeps the words aligned
        bare = [w.strip(".,!?…") for w in words]
        pos = 0
        for i, word in enumerate(words):
            pos = low.find(word, pos)
            # „nereikia meistro" negates the next word; a bare „Ne," answers, it does not.
            negated = bare[i].startswith(negation) or (
                i and bare[i - 1].startswith(negation) and bare[i - 1] != "ne"
            )
            hit = any(_fold(m) in word for m in marks) or any(m in written[i] for m in exact)
            if hit and not negated and not describes_caller(low, pos):
                at = pos
            pos += len(word)
        return at

    tech = last(vocab("technician_choice_tech"), vocab("technician_choice_tech_exact"))
    if detect_refuse_or_ticket(heard) == "demand":
        tech = max(tech, 0)
    tries = max(last(vocab("technician_choice_try")), low.rfind("prie router"))
    if tech < 0 and tries < 0:
        return None
    return "technician" if tech > tries else "try"


# The phone-work offer is behind us: taken, declined, or left without a clear answer.
_OFFER_SETTLED = ("accepted", "declined", "unanswered")


def _new_offer(state: Any) -> None:
    """A registration offer goes out: its own unclear answers and questions are counted."""
    state.case.offer_unclear = state.case.offer_explained = 0


def _offer_key(module: str) -> str:
    from ...contract.locale import phrase_or

    named = phrase_or(f"summary.work_noun.{module}", None)
    return "case.phone_work_offer" if named else "case.phone_work_offer_plain"


def _offer_stays(state: Any, rt: Any, answer: str, rule: str, key: str) -> TurnPlan | None:
    """An answer that settles no registration offer: „palaukit" — we wait; a question — it is
    answered and the offer asked again; anything unclear — asked once more. None past that: the
    offer is over, nothing is registered on it."""
    from ...contract import limits

    s = state
    if answer == "waiting":
        waiting = _wait_on_a_question(state, rt, rule)
        if waiting is not None:
            return waiting
        s.case.doing_turns = 0
    if answer == "question" and s.case.offer_explained < limits.get("debt_offer_explain_max"):
        s.case.offer_explained += 1
        rt.tracer.emit("case", move="offer_question", rule=rule)
        return TurnPlan(
            owner="procedure",
            rule=rule,
            say=Say(
                kind="directive",
                text=phrase(key),
                goal="they asked something instead of answering: answer it in one sentence from "
                "the facts, then ask this same offer again — register nothing yet",
                stage="diagnosis",
            ),
        )
    if s.case.offer_unclear >= 1:
        rt.tracer.emit("case", move="offer_unanswered", rule=rule)
        return None
    s.case.offer_unclear += 1
    rt.tracer.emit("case", move="offer_clarify", rule=rule)
    return _phrase_plan(rule, key)


def _answer_to_the_phone_work_offer(
    state: Any, rt: Any, module: str, heard: str | None
) -> TurnPlan | None:
    """„Gal pabandome?" — yes: the fix goes on with that work; no, or „registruokit": registered,
    and the ticket and the conclusion say what they did not want to do now. Unclear: asked once
    more; a second unclear answer registers nothing (D-32) and the fix goes on from its step."""
    s = state
    s.case.confirming = None  # an older „ar teisingai?" is not what they are answering now
    answer = guard.read_offer(heard, yes=tuple(vocab("phone_work_try")))
    if answer not in ("yes", "no", "demand"):
        stays = _offer_stays(state, rt, answer, "case.phone_work_offer", _offer_key(module))
        if stays is None:
            s.case.facts["_phone_work_offer"] = "unanswered"
            for store in (s.case.facts, s.diagnosis.evidence):
                store.pop("later_agreed", None)  # the no that led to the offer is spent with it
        return stays
    wants_to_try = answer == "yes"
    if wants_to_try:
        s.case.facts["_phone_work_offer"] = "accepted"
        rt.tracer.emit("case", move="phone_work_accepted", fault=s.case.fault, module=module)
        from ...perceive.detectors import detect_reach

        if detect_reach(heard) == "yes":
            # „Gerai, pabandom, galiu prieiti" also answers „Ar galite prieiti?" — the branch
            # starts past it (replay 2026-11-24: „nesėkmingai susitarėm, ar pavyksta prieiti?").
            ledger.record_client(state, rt, "reachable", "yes")
        return _start_branch_with(state, rt, s.case.fault, module)
    s.case.facts["_phone_work_offer"] = "declined"
    s.case.facts["_phone_work_declined"] = module
    rt.tracer.emit("case", move="phone_work_declined", fault=s.case.fault, module=module)
    return _escalate(state, rt, s.case.fault, why="klientas_nenori")


# Steps where „no" IS the answer, not a refusal: being able to get to the device („negaliu" →
# the later/callback path) and OFFERS — „nenoriu laikino interneto" declines the bridge, it
# does not refuse a step (eval S4e, 2026-10-14).
_CANNOT_IS_THE_ANSWER = ("reach", "offer_bridge", "bridge_consent", "offer_guide", "homework")


def _step_refused(state: Any, rt: Any, call: Any) -> str | None:
    """The caller declines this step (Andrius, 2026-10-14).

    The first time is never the end: they hear WHY it matters and are asked once more. The
    second time the engine decides — a question can be left out and the fix goes on with what
    is still possible (no lights, but the power can still be checked); an action the rest of
    the card stands on cannot, so the call ends in the conclusion („we did X, you could not /
    did not want to do Y") and a registration.
    """
    from ...perceive.detectors import detect_step_refusal

    how = detect_step_refusal(state.dialog.last_heard) or (
        "wont" if state.turn.reply_status == "refuses" else None
    )
    if how is None:
        return None
    _unsay(state, call, state.case.awaiting)
    key = f"{state.case.fault}.{state.case.step}"
    count = state.case.refused.get(key, 0) + 1
    state.case.refused[key] = count
    spec = catalog.module(call.module)
    fact = state.case.awaiting
    if count == 1:
        rt.tracer.emit("case", move="refusal_explain", module=call.module, how=how)
        return "explain_refusal"
    state.case.declined.append({"module": call.module, "fact": fact, "how": how})
    rt.tracer.emit("case", move="step_declined", module=call.module, how=how)
    if spec is not None and spec.kind == "ask":
        if fact:
            ledger.record_unavailable(state, rt, fact)
        return _advance(state, rt, ran=False)  # left out — the fix goes on without it
    # Declined twice already — the phone-work offer would be a third time (pressure).
    state.case.facts["_phone_work_offer"] = "declined"
    state.case.facts["_phone_work_declined"] = call.module
    return "declined_action"


def _unsay(state: Any, call: Any, fact: str | None) -> None:
    """A refusal is not an answer: what the readers wrote from „Ne, nesakysiu" for THIS step
    goes (eval S4e, 2026-10-14: the ticket said „routerio lemputės: nedega" for a caller who
    would not look)."""
    spec = catalog.module(call.module)
    for name in {fact, *(spec.produces if spec else [])} - {None}:
        if name in (state.case.said or []):
            state.case.said.remove(name)
            state.case.facts.pop(name, None)
        state.diagnosis.evidence.pop(name, None)
    if fact:
        state.case.facts.pop(fact, None)


def _refusal_explained(state: Any, rt: Any) -> TurnPlan:
    """Why this step matters, then the same step once more — no technician, no giving up."""
    call = _current(state)
    step = modules.plan_step(call, model=_device_model(state)) if call is not None else None
    card = catalog.card(state.case.fault)
    need = card.needs.get(state.case.awaiting) if card and state.case.awaiting else None
    why = (maybe_phrase(need.why) if need and need.why else None) or (step.goal if step else "")
    return TurnPlan(
        owner="procedure",
        rule="case.refusal_explained",
        say=Say(
            kind="directive",
            text=step.text if step else None,
            goal=(
                "they do not want to or cannot do this. Do NOT give up and do NOT mention a "
                "technician: say plainly, in one sentence, why this step matters"
                + (f" ({why})" if why else "")
                + " — then ask the same thing once more, warmly"
            ),
            stage="diagnosis",
        ),
        awaiting=state.case.awaiting,
    )


def _summary_words(state: Any, card: Any, facts: dict[str, str]) -> dict[str, str] | None:
    """Kas padaryta, ką tai reiškia, kas veikia dabar ir ko nepavyko — kliento kalba.

    Viskas iš to, ką variklis jau turi: `case.did` (kas tikrai VYKO), kortelės išvada, tilto
    būsena, atsisakymai ir tai, ko nepavyko patikrinti. Nieko naujo neskaičiuojama — todėl ši
    išvada negali prasilenkti su tuo, kas skambutyje buvo.
    """
    from ...contract.locale import maybe_phrase, phrase_or

    did: list[str] = []
    for module in state.case.worked:
        # Tik DARBAI: klausimų moduliai (ar galite prieiti, ar turite kompiuterį) čia frazės
        # neturi, ir to pakanka, kad į išvadą nepakliūtų.
        words = phrase_or(f"summary.did.{module}", "")
        if words and words not in did:
            did.append(words)
    # What we could not do, from the facts (`knowledge/narration.yaml`): „you chose" only for
    # a choice the caller made, never for one the engine worked out (#131).
    missed: list[str] = [
        phrase_or(key, "")
        for key in narration.missed(
            {**state.case.facts, **facts}, set(state.case.said), set(state.case.derived)
        )
    ]
    for left_out in state.case.declined:
        what = phrase_or(f"summary.step_name.{left_out.get('module')}", None)
        if what:
            how = "nenorėjote" if left_out.get("how") == "wont" else "negalėjote"
            missed.append(phrase("summary.step_declined", what=what, how=how))
    declined = facts.get("_phone_work_declined") or state.case.facts.get("_phone_work_declined")
    if declined and any(d.get("module") == declined for d in state.case.declined):
        declined = None  # already said as a left-out step above
    if declined:
        missed.append(
            phrase_or(f"summary.work_declined.{declined}", None)
            or phrase_or("summary.work_declined_plain", "")
        )
    unchecked = _unchecked_words(state)
    if unchecked:
        missed.append(unchecked)
    told = {
        "padaryta": ", ".join(did),
        # Po gyvo tilto kortelės išvada jau pasenusi: linijoje DABAR matomas kliento
        # kompiuteris, tad „linijoje jūsų įrenginio nematome" būtų netiesa (gyvai 2026-10-02).
        # Kodėl reikia meistro, pasako `kodel` (kortelės `escalate.need`).
        "isvada": (
            ""
            if _bridge_bound(state, facts)
            else (maybe_phrase(card.explain.get("conclusion")) if card else "") or ""
        ),
        "dabar": (phrase_or("summary.bridge_live", "") if _bridge_live(state, facts) else ""),
        "nepavyko": "; ".join(part for part in missed if part),
        "kodel": _technician_why(state, card),
    }
    if not (told["padaryta"] or told["dabar"] or told["nepavyko"]):
        return None  # nieko nebuvo padaryta — nėra ko ir sumuoti
    return told


def _callback_card(fault: str | None) -> bool:
    """The card's ticket is a call-back, not a technician (`ticket_types.yaml` by_verdict)."""
    return _review_by_fault(fault) == "linija_veikia"


def _review_by_fault(fault: str | None) -> str | None:
    """The review reason this fault itself is, or None when a technician can act on it."""
    from ...ticket_types import fault_type

    kinds = {"call_unfinished": "linija_veikia", "fault_unclear": "neaiskus_gedimas"}
    return kinds.get(fault_type(fault)) if fault else None


def _technician_why(state: Any, card: Any) -> str:
    """Why a technician is needed — honest about what was tried (live 2026-10-14: the
    conclusion said „Išbandėme perkrauti, bet neatsistatė" to a caller who never rebooted).
    The card's `escalate.need` describes the state AFTER its fix; until the fix ran, the
    words are what we suspect — the same rule as the ticket's own `ticket_need`."""
    from ...contract.locale import phrase_or
    from .ticket import _fix_was_tried

    if not (card and card.escalate and card.escalate.need):
        return ""
    if _fix_was_tried(state, state.case.fault or ""):
        return maybe_phrase(card.escalate.need) or ""
    gloss = phrase_or(f"verdict.{state.case.fault}.gloss", None)
    prefix = phrase("ticket.need_suspected", gloss=gloss) if gloss else ""
    return prefix + phrase("ticket.need_not_checked")


def _bridge_live(state: Any, facts: dict[str, str]) -> bool:
    """Ar laikinas internetas tikrai PALEISTAS (ne pasiūlytas): pririšimas įvyko ir linija mato
    tą patį įrenginį. Gyvai 2026-10-02 klientas apie tai neišgirdo nė žodžio."""
    return _bridge_bound(state, facts) and not _bridge_doubted(state)


def _bridge_bound(state: Any, facts: dict[str, str]) -> bool:
    return "bind" in state.case.did and facts.get("device_registered") == "match"


def _bridge_doubted(state: Any) -> bool:
    """The caller did not confirm it works on the device we bound: their answer to the check was
    „no" or stayed unclear, or — once another card asks its own check — the binding card did
    not help."""
    said = state.case.facts.get("restored")
    if said in ("yes", "no"):
        return said == "no"
    ladder = clarify.open_ladder(state)
    if "restored" in state.case.not_clear or (ladder and ladder["question"] == "restored"):
        return True
    spent = (catalog.card(fault) for fault in state.case.spent)
    return any(
        call.module == "bind" for card in spent if card for s in card.solution for call in s.steps
    )


def _phone_work_left(state: Any, fault: str | None) -> str | None:
    """The module the card insists on before a technician — if it has not run and still can.

    "Still can" is the honest part: a caller who cannot get to the device (or refused) is not
    made to, and the ticket records that the work was not possible.
    """
    card = catalog.card(fault) if fault else None
    if card is None or not card.escalate or not card.escalate.only_after:
        return None
    facts = ledger.facts_of(state)
    if (
        facts.get("reachable") == "no"
        or facts.get("later_agreed") == "no"
        or facts.get("guide_agreed") == "no"
    ):
        # Not at the device, asked for a technician, or declined to be walked through the
        # settings: there is nothing left to insist on, and insisting is not help.
        return None
    if state.case.facts.get("_phone_work_declined"):
        return None  # offered and declined — the ticket says so (2026-10-14)
    for name in card.escalate.only_after:
        spec = catalog.module(name)
        if (
            spec is not None
            and spec.detector
            and (facts.get(spec.detector) or spec.detector in ledger.unavailable(state))
        ):
            # Its answer is known (said ahead of the question counts, #79) — or it was asked
            # until we gave up: asked is attempted, never asked again in a loop.
            continue
        if name in state.case.did:
            # Walked without an answer — the repeat guard gave up on it. Insisting on the
            # card's next must-do would walk the same branch again (a loop); the ticket says
            # what could not be done.
            return None
        return name
    return None


# Registrations where an offer on the way makes no sense: the caller does not want to do
# anything now, cannot get to the device, we cannot understand each other, or this is paid
# help / a call-back, not a visit.
_NO_OFFER_BEFORE = (
    "klientas_nenori",
    "klientas_negali",
    "nesusikalbame",
    "kliento_pagalba",
    "linija_veikia",
    "neaiskus_gedimas",
    "neaiskus_rezultatas",
)


def _offer_before(state: Any, rt: Any, fault: str | None, why: str) -> TurnPlan | None:
    """The card's `escalate.offer_before`: offered ONCE before the technician is registered.

    Live 2026-11-24: the router was dead, the caller asked for a technician after the power
    check, and the summary said „telefonu daugiau nieko nepadarysim" — the card's temporary
    internet over a computer was never offered. The technician is still registered whatever
    the answer: the offer's own steps run, and the card's `escalate` step ends them.
    """
    if state.case.summarised or why in _NO_OFFER_BEFORE or _callback_card(fault):
        return None
    if state.case.facts.get("_offered_before") or state.case.facts.get("_away_offer"):
        return None  # offered once already, or they are away: nobody is there to plug it in
    from ...contract.schema import Condition

    card = catalog.card(fault) if fault else None
    if card is None or not card.escalate or not card.escalate.offer_before:
        return None
    facts = ledger.facts_of(state)
    if facts.get("reachable") == "no" or facts.get("later_agreed") == "no":
        return None  # not at the device — nothing to plug in now
    for name in card.escalate.offer_before:
        spec = catalog.module(name)
        if name in state.case.did or spec is None:
            continue
        if any(facts.get(p) for p in spec.produces):
            continue  # already answered („neturiu kompiuterio" said ahead counts)
        if any(Condition.parse(r.when).holds(facts) is True for r in spec.answered_when):
            continue
        for index, solution in enumerate(card.solution):
            at = next((i for i, c in enumerate(solution.steps) if c.module == name), None)
            if at is None:
                continue
            if any(Condition.parse(text).holds(facts) is False for text in solution.when):
                continue
            state.case.facts["_offered_before"] = name
            state.case.facts["_escalate_why"] = why  # the registration keeps the caller's reason
            state.case.solution, state.case.step, state.case.awaiting = index, at, None
            rt.tracer.emit("case", move="offer_before_technician", fault=fault, module=name)
            return _step_plan(state, rt, solution.steps[at], facts)
    return None


def _start_branch_with(state: Any, rt: Any, fault: str | None, module: str) -> TurnPlan | None:
    """Enter the solution branch that contains this module, at its first unfinished step."""
    card = catalog.card(fault) if fault else None
    if card is None:
        return None
    from ...contract.schema import Condition

    facts = ledger.facts_of(state)
    for index, solution in enumerate(card.solution):
        if not any(call.module == module for call in solution.steps):
            continue
        # A branch whose conditions are CONTRADICTED is not the road; unknowns are fine here —
        # we are past asking, and the card named this work as necessary anyway.
        if any(Condition.parse(text).holds(facts) is False for text in solution.when):
            continue
        state.case.fault, state.case.solution, state.case.step = card.fault, index, 0
        state.case.awaiting = None
        step = _current(state)
        return _step_plan(state, rt, step, facts) if step is not None else None
    return None


# --- what the line says the caller has ------------------------------------------------


def _signals(state: Any) -> dict[str, Any]:
    return ((state.diagnosis.verdicts or {}).get("network") or {}).get("signals") or {}


def _device(state: Any):
    """The caller's device as the catalogue describes it (for reading light answers)."""
    from ...equipment import for_signals

    return for_signals(_signals(state))


def _device_type(state: Any) -> str:
    return str(_signals(state).get("device_type") or "router")


def _device_model(state: Any) -> str | None:
    return _signals(state).get("device_model")


# The caller's own devices: their words depend on the system the caller named, not on the
# router the CRM knows.
_OS_DEVICES = ("phone", "computer")
_READINESS = ("wifi_ready", "cable_ready")
_OS_QUESTIONS = ("phone_os", "computer_os")


def _model_for(state: Any, call: Any) -> str | None:
    device = str((call.args or {}).get("device") or "") if call is not None else ""
    if device in _OS_DEVICES:
        return state.case.facts.get("device_os")
    if device == "device":
        return None  # not said which — the generic words
    return _device_model(state)


def _how_to_call(state: Any):
    """The step on the caller's own device whose question or instruction is out, if any."""
    if state.case.fault is None or state.ticket.stage:
        return None
    call = _current(state)
    if call is None or state.case.step_said != state.case.step:
        return None
    spec = catalog.module(call.module)
    if str(call.args.get("device") or "") not in (*_OS_DEVICES, "device"):
        return None
    if call.module in _OS_QUESTIONS:
        return None  # „Kaip?" to „Koks jūsų telefonas?" is a question about the question
    return call if spec is not None and spec.kind in ("ask", "instruct") else None


def how_to_due(state: Any) -> bool:
    """„Kur man eiti?" belongs to the device step that is out — not a side topic."""
    from ...perceive.detectors import detect_how_to

    if _how_to_call(state) is None:
        return False
    return (
        state.case.facts.get("_os_asked") == "pending"
        or detect_how_to(state.dialog.last_heard)
        or (state.turn.reply_status == "asks_back" and state.case.step_said == state.case.step)
    )


def _how_to_plan(state: Any, rt: Any) -> TurnPlan | None:
    """„Kur man eiti?", „nemoku" while a step on the caller's device is out: where exactly to
    tap, for THEIR device.

    The system (Android, iPhone, Windows, Mac) is asked only now, when an instruction needs it
    (Andrius, 2026-11-04). Live 2026-11-03 these questions went to the narrator as a side topic,
    and the caller heard an invented „padėsiu nustatyti routerį iš naujo".
    """
    from ...perceive.detectors import detect_device_os, detect_how_to

    call = _how_to_call(state)
    if call is None:
        return None
    heard = state.dialog.last_heard
    if call.module in _READINESS and detect_how_to(heard):
        # „Kaip tai padaryti?" to „ar galite pasižiūrėti?" is a yes: the check itself, with the
        # words for where to tap, is the answer (live 2026-11-05: the agent asked which phone,
        # then gave up).
        ledger.record_client(state, rt, "device_ready", "yes")
        _advance(state, rt, by_words=True)
        call = _current(state)
        if call is None or call.module in _READINESS:
            return None
        state.case.step_said = state.case.step  # its words go out in this very reply
    device = str(call.args.get("device"))
    facts = state.case.facts
    if device in _OS_DEVICES and "device_os" not in facts and facts.get("_os_asked") != "pending":
        # „Androidinis" said in passing, before or after we asked — taken whenever it comes
        # (live 2026-11-04 the late answer was dropped).
        named = detect_device_os(heard, device)
        if named:
            ledger.record_client(state, rt, "device_os", named)
    if facts.get("_os_asked") == "pending":
        facts["_os_asked"] = "done"
        named = detect_device_os(heard, device)
        if named:
            ledger.record_client(state, rt, "device_os", named)
        elif modules.read_answer(call, heard) is not None:
            return None  # they answered the step itself — that is the Case's to read
    elif not detect_how_to(heard):
        return None
    elif device in _OS_DEVICES and "device_os" not in facts and facts.get("_os_asked") != "done":
        facts["_os_asked"] = "pending"
        rt.tracer.emit("case", move="ask_os", module=call.module, device=device)
        return TurnPlan(
            owner="procedure",
            rule="case.how_to_os",
            say=Say(
                kind="phrase",
                text=phrase(f"case.device_os_question.{device}"),
                stage="diagnosis",
                written=True,
            ),
            awaiting=state.case.awaiting,
        )
    words = modules.how_words(call, model=facts.get("device_os"))
    if not words:
        return None
    rt.tracer.emit("case", move="how_to", module=call.module, os=facts.get("device_os"))
    return TurnPlan(
        owner="procedure",
        rule="case.how_to",
        say=Say(
            kind="phrase",
            text=_with_how_to_tell(words),
            stage="diagnosis",
            written=True,
        ),
        awaiting=state.case.awaiting,
    )


def _cid(state: Any) -> str | None:
    return state.identity.customer_id
