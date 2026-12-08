"""The name read-back answer („Ar teisingai išgirdau — jūsų vardas X?") — the legacy reading
(`UNDERSTANDING=legacy`): the caller's text is read here. Deleted with the flag (N4)."""

from __future__ import annotations

from typing import Any

from ...contract.locale import vocab
from .head import _clarify_if_not_holder, mark_name_heard


def answer(state: Any, rt: Any, user_input: str) -> bool:
    """The answer to „Ar teisingai išgirdau — jūsų vardas X?" (Andrius, 2026-10-14:
    „išgirdau Giedris — Giedrius sakiau — malonu, Giedriau")."""
    s = state
    if not (s.identity.name_confirm_open and s.identity.name_confirm_asked):
        return False
    from ...perceive.caller import extract_caller_name, holder_spelling, reports_the_case
    from ...perceive.detectors import detect_yes_no, is_hesitant_yes
    from ...resolution import Outcome

    s.identity.name_confirm_open = False
    s.identity.name_confirm_asked = False
    from ..question import clear as _q_clear

    _q_clear(state, rt, "name_confirm")
    state.turn.ident_answer = True  # not an answer to the Case
    from ...perceive.caller import detect_caller_relation

    relation = detect_caller_relation(user_input)
    if relation in ("family", "tenant", "helper", "other"):
        # „Žmonos vardu sutartis" — the name stands, and the contract question is answered
        # before it was asked.
        s.identity.caller_relation = relation
        mark_name_heard(state)
        rt.tracer.emit("decision", intent="caller_name", action="confirmed", relation=relation)
        return True
    from ...perceive.detectors import is_real_question

    low = user_input.lower()
    if any(m in low for m in vocab("caller_name_refused")):
        # #78 (live 2026-11-20: „Ne, aš tiesiog nesakysiu" became the name „Nezakysiu"): the
        # caller will not say it — taken as that, the call goes on.
        s.identity.caller_name = "nenurodyta"
        s.identity.caller_relation = "unknown"
        rt.tracer.emit("decision", intent="caller_name", action="refused")
        return True
    asking = is_real_question(user_input)
    # „Mhm nu" — still thinking: no yes; the name stands unconfirmed and the turn goes on.
    hesitant = is_hesitant_yes(user_input)
    answer = None if hesitant else detect_yes_no(user_input)
    names_self = any(m in low for m in vocab("caller_own_name_markers"))
    tokens = [t.strip(".,!?") for t in low.split() if t.strip(".,!?")]
    yes_like = tuple(vocab("name_check_yes_like"))
    if answer is None and tokens and len(tokens) <= 2 and not asking and not hesitant:
        # „Teiks." is speech's „tiks" — a yes, not a new name (#85). The first word is enough:
        # „Teikti sengą." („tinka, teisingai") became the name „Teikti" (live 2026-11-24).
        if tokens[0].startswith(yes_like):
            answer = Outcome.YES
    # A correction is a name given AS one: after „ne", with „mano vardas", or the reply is the
    # name alone. „Taip. Visingai žiūrėtum." confirms — its stray word is no new name (#78).
    # „Lemputės dega" tells about the fault: no name in it, whatever word is capitalized.
    correcting = (
        not asking
        and not reports_the_case(user_input)
        and (answer is Outcome.NO or names_self or (answer is not Outcome.YES and len(tokens) <= 2))
    )
    corrected = extract_caller_name(user_input) if correcting else None
    if corrected and corrected.lower().startswith(yes_like):
        corrected = None  # a misheard „tinka / teisingai" is never the name
    if corrected and corrected.lower() != (s.identity.caller_name or "").lower():
        s.identity.caller_name = holder_spelling(state, corrected) or corrected
        mark_name_heard(state)
        rt.tracer.emit("decision", intent="caller_name", action="corrected", value=corrected)
        _clarify_if_not_holder(state, rt)
        return True
    if answer is Outcome.NO and not asking:
        # „Ne" and no name in it — ask the name again (the ladder does).
        s.identity.caller_name = None
        s.identity.caller_name_reasked = True
        rt.tracer.emit("decision", intent="caller_name", action="confirm_denied")
        return True
    if answer is not Outcome.YES:
        # Not an answer to it („O ar šitas skambutis kainuos?", eval S1v): nobody objected to
        # the name — it stands, and the turn goes on to what they did say.
        state.turn.ident_answer = False
        rt.tracer.emit("decision", intent="caller_name", action="confirm_passed")
        _clarify_if_not_holder(state, rt)
        return False
    mark_name_heard(state)
    rt.tracer.emit(
        "decision", intent="caller_name", action="confirmed", value=s.identity.caller_name
    )
    _clarify_if_not_holder(state, rt)
    return True
