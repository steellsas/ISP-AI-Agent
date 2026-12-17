"""Vienas klausimas, vienas savininkas (T31, D-31, contract 2.4): the caller's answer is read only
by the question the engine just asked; every other reader only overhears it.

#121 the Case read the name check's „Ne" as `lights=off`, ruled its card out and registered a
ticket; #122 the contact dialogue took the name correction as a phone answer.
"""

FUNCTION = "Vienas klausimas, vienas savininkas"

HUNG = "+37060020112"  # CUST112 — the line shows `router_hung`


def _at_the_name_check(call):
    """„Išgirdau — Povalas. Ar teisingai?" is out; the Case has its card in the background."""
    c = call(HUNG)
    c.say("Neveikia internetas")
    c.say("Taip")
    c.say("Povalas")
    assert c.rule == "identification.name_confirm"
    assert c.state.dialog.asked is not None and c.state.dialog.asked.id == "name_confirm"
    return c


def _ticketless(c):
    assert c.state.ticket.stage is None and c.state.ticket.ticket_id is None


def test_a_no_to_the_name_check_is_no_fact_about_the_fault(call):
    """#121: „Ne, nepovelos." answers the name check — the lights are not „off"."""
    c = _at_the_name_check(call)
    c.say("Ne, nepovelos.")
    assert "lights" not in c.state.case.facts
    assert c.state.case.fault != "unclear_fault"
    _ticketless(c)


def test_the_turn_after_the_name_correction(call):
    """#121, the next turn: the name is taken, the card stands, no ticket."""
    c = _at_the_name_check(call)
    c.say("Ne, nepovelos.")
    c.say("Paulius")
    assert c.identity.caller_name == "Paulius"
    assert "lights" not in c.state.case.facts
    _ticketless(c)


def test_a_fault_fact_in_the_name_answer_is_overheard(call):
    """A mixed turn: the name and the lights in one breath. The name is the answer; the lights
    are noted, not a fact the Case rules a card out by."""
    c = _at_the_name_check(call)
    c.say("Ne, mano vardas Paulius, lemputės nedega")
    assert c.identity.caller_name == "Paulius"
    assert "lights" not in c.state.case.facts
    heard = [n for n in c.state.notes.items if n.kind == "fact" and n.part == "lights"]
    assert heard and heard[-1].status == "heard" and heard[-1].phase == "identify"
    _ticketless(c)


# --- the mechanism --------------------------------------------------------------------------------


def _ticket_and_name_check(make_state):
    """The contact dialogue started in the background while the name check is out (#122)."""
    from agent.decide.asked import ask_now
    from agent.graph_v2.state import TicketContext

    state = make_state()
    state.identity.customer_id = "CUST101"
    state.identity.name_confirm_open = True
    state.identity.name_confirm_asked = True
    state.ticket.stage = "phone"
    state.ticket.context = TicketContext(phone_asked=True)
    ask_now(state, "name_confirm")
    return state


def test_the_asked_question_reads_not_the_first_open_one(make_state):
    """Two questions are open by their state; the one asked owns the answer."""
    from agent.decide.dispatch import may_read, open_question

    state = _ticket_and_name_check(make_state)
    assert open_question(state).id == "name_confirm"
    assert may_read(state, "name_confirm")
    assert not may_read(state, "ticket_phone")
    assert not may_read(state, "free_turn")


def test_the_contact_dialogue_waits_for_the_name_check(make_state, make_runtime):
    """#122: the ticket rule does not take a turn the name check owns."""
    from agent.decide.rules import ticket

    state = _ticket_and_name_check(make_state)
    state.turn.user_input = "Ne, kęstutis, mano vardas."
    assert ticket.plan(state, make_runtime()) is None


def test_a_closed_asked_question_gives_way_to_a_standing_one(make_state):
    """The asked question's own state closed it: a standing question reads the next turn."""
    from agent.decide.dispatch import may_read, open_question

    state = _ticket_and_name_check(make_state)
    state.identity.name_confirm_open = False
    state.ticket.stage = None
    state.case.fault, state.case.solution = "router_hung", 0  # mid-fix: `free_turn` is open
    assert open_question(state).id == "free_turn"
    assert may_read(state, "free_turn")


def test_the_case_owns_its_own_question(make_state):
    from agent.decide.asked import case_owns_turn
    from agent.graph_v2.state import AskedQuestion

    state = make_state()
    state.identity.customer_id = "CUST112"
    state.dialog.asked = AskedQuestion(id="case.lights", owner="case")
    assert case_owns_turn(state)
    state.dialog.asked = None
    assert case_owns_turn(state)  # the caller's own story: no question was out


def test_a_spoken_reply_records_what_it_asked(make_state, make_runtime):
    """The same question asked again counts; a reply that asks nothing new keeps it out while
    its state holds it open (an answer to the caller's question), and closes it after."""
    from agent.decide.asked import ask, commit
    from agent.decide.plan import Say, TurnPlan

    state = _ticket_and_name_check(make_state)
    state.ticket.stage = None
    rt = make_runtime()
    plan = TurnPlan(
        owner="identification", rule="identification.name_confirm", say=Say(kind="none")
    )
    ask(state, "name_confirm")
    commit(state, rt, plan)
    assert state.dialog.asked.id == "name_confirm" and state.dialog.asked.asks == 2
    commit(state, rt, plan)
    assert state.dialog.asked.id == "name_confirm"
    state.identity.name_confirm_open = False
    commit(state, rt, plan)
    assert state.dialog.asked is None
