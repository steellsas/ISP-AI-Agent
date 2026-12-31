"""What the call's PROBLEM is — the policy over this turn's problem reading (wave 1c).

perceive hears a label ("this sounded like internet_down"); what the call is ABOUT is a
decision:

- the PRIMARY problem is the caller's stated call reason and never flips mid-call (an STT
  garble once switched it to billing live);
- a later mention of ANOTHER fault becomes a SECONDARY problem — noted, asked about at the
  end, listed on the ticket;
- a label outside the agent's competence (not_ours / chat) never becomes the problem: the
  boundary reply answers it instead (2026-09-02);
- before identification a clearer self-correction may still replace the primary.

It writes no plan: it is the bookkeeping the rules below it read. Before wave 1c this
lived in perceive, which therefore decided as well as read.
"""

from __future__ import annotations

from typing import Any


def apply_readings(state: Any, rt: Any) -> None:
    """Commit what this turn's readings mean for the call."""
    _apply_caller_relation(state, rt)
    _apply_stated_relation(state, rt)
    _apply_problem(state, rt)
    from . import contact_note, moving_note
    from .person_request import note

    note(state)
    contact_note.note(state, rt)
    moving_note.note(state, rt)


def _apply_caller_relation(state: Any, rt: Any) -> None:
    """The answer to the holder clarification: it records WHO is calling (never a gate,
    D-09) and closes the clarification."""
    relation = state.turn.caller_relation_reading
    if not relation:
        return
    s = state
    state.turn.ident_answer = True  # the Case does not read this utterance (N2)
    state.turn.perception_step = None  # nor the model's step label taken from it
    if relation == "unknown" and _asks_back(state, rt):
        # Answered, and our question is said again with the answer: it stays open, and the
        # result waits with it.
        s.identity.holder_clarify_deferred += 1
        rt.tracer.emit("decision", intent="holder_name", action="clarify_kept")
        return
    s.identity.holder_clarify_open = False
    s.identity.holder_clarify_asked = False
    from ..question import clear as _q_clear

    _q_clear(state, rt, "holder_clarify")
    # The same answer often CORRECTS the name: live 2026-09-30 the caller said „Ne, mano vardu
    # Giedrius" and heard „Gedriau" for the rest of the call — the name question was already
    # closed, so nothing was listening. A name given here wins over what was misheard.
    from ...perceive.caller import holder_spelling

    corrected, own = _name_in_answer(state, rt)
    if corrected:
        # #85 (live 2026-11-23: „Tomo vardu sudaryta" → „Malonu, Tomo!"): the holder's own
        # spelling for an inflected or garbled form of the same name.
        corrected = holder_spelling(state, corrected) or corrected
    # Only a name the caller gives as THEIR OWN corrects the record. Live 2026-10-07:
    # „Taip, mano tėtis Gedrius yra vardu" renamed the caller Andrius to the HOLDER Gedrius,
    # and „Aršku ačių lauksu" renamed Rasa to „Aršku" (wave 10, V5).
    if corrected and own and corrected != s.identity.caller_name:
        rt.tracer.emit("caller_intro", name=corrected, was=s.identity.caller_name, corrected=True)
        s.identity.caller_name = corrected
    if relation != "unknown":
        s.identity.caller_relation = relation
        rt.tracer.emit(
            "caller_intro", name=s.identity.caller_name, relation=relation, clarified=True
        )


def _asks_back(state: Any, rt: Any) -> bool:
    """„O kam to reikia?" to the holder clarification is no answer (`holder_clarify_defer_max`)."""
    from ...contract import limits
    from ..dispatch import read_free

    if not state.identity.result_pending:
        return False
    if state.identity.holder_clarify_deferred >= limits.get("holder_clarify_defer_max"):
        return False
    heard = state.dialog.last_heard
    return bool(heard) and read_free(state, rt, "free_turn", heard).has("question")


def _apply_stated_relation(state: Any, rt: Any) -> None:
    """„Skambinu dėl tėvo": kept while the caller is being identified, for the holder check."""
    from ...identification import identification_open

    said = state.turn.stated_relation_reading
    if said is None or not identification_open(state):
        return
    state.identity.stated_relation = said or None
    rt.tracer.emit("decision", intent="holder_name", action="relation_heard", relation=said)


def _name_in_answer(state: Any, rt: Any) -> tuple[str | None, bool]:
    """The name in the answer to the holder clarification, and whether the caller gives it as
    their own („mano vardas …")."""
    heard = state.dialog.last_heard or ""
    from ..dispatch import read_quiet

    reading = read_quiet(state, rt, "caller_name", heard)
    return reading.part("name"), reading.has("names_self")


def _apply_problem(state: Any, rt: Any) -> None:
    """Commit / file this turn's problem reading (no-op without one)."""
    problem = state.turn.problem_reading
    if not problem:
        return
    from ...intents import BOUNDARY_POLICIES, problem_policy

    s = state
    policy = problem_policy(problem)
    if policy in BOUNDARY_POLICIES:
        if s.intake.problem_type is None:
            s.intake.boundary_problem = problem  # one-shot for the boundary reply
        return
    if s.intake.problem_type is None:
        s.intake.problem_type = problem
        # A guess out for confirmation is answered by the problem the caller named.
        s.intake.problem_guess = None
        s.intake.problem_confirm_asks = 0
        rt.tracer.emit("decision", intent="problem", action="primary", value=problem)
        return
    if problem == s.intake.problem_type:
        return
    if _is_secondary(state, problem, policy):
        s.intake.secondary_problems.append(
            {
                "type": problem,
                "text": (s.dialog.last_heard or "").strip()[:120],
                "turn": s.dialog.turn_count,
            }
        )
        rt.tracer.emit("decision", intent="problem", action="secondary", value=problem)
        return
    code_asked = (s.identify.asked or {}).get("step") in ("ask_code", "code_miss", "code_go")
    if s.identify.active and code_asked:
        # „Ieškau sąskaitos" while looking for the account code is no billing question.
        rt.tracer.emit("decision", intent="problem", action="kept", value=problem)
        return
    if not s.identity.customer_id:
        # Early self-correction, before anything was checked, is fine; it is said back again.
        s.intake.problem_type = problem
        s.intake.problem_said_back = False
        s.intake.problem_line_check = False
        rt.tracer.emit("decision", intent="problem", action="corrected", value=problem)


def _model_heard(state: Any, problem: str) -> bool:
    parts = (state.turn.perception or {}).get("parts") or []
    return any(p.get("value") == f"problem={problem}" for p in parts)


def _is_secondary(state: Any, problem: str, policy: str | None) -> bool:
    """Another FAULT mentioned while one is being solved. A request (billing…) is not a
    secondary tech problem — it gets its own ticket later (F-28); a garble
    ("Žemės gatvės") is not a complaint."""
    s = state
    return (
        policy == "solve"
        # Being solved = identified and worked on. v1 marked it with `resolution.procedure`,
        # which a v2 Case call never filled, so a TV problem mentioned mid-fix was dropped
        # and never reached the ticket (wave 10, S6).
        and bool(s.identity.customer_id)
        and not s.closing.case_closed
        and not s.ticket.stage
        and len((s.dialog.last_heard or "").split()) >= 3
        # „Taip, rodo televizorius" names a service, not a problem (#171).
        and (s.turn.fault_named or _model_heard(state, problem))
        and not any(x.get("type") == problem for x in s.intake.secondary_problems)
    )
