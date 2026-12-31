"""Every place that registers a ticket or ends the call is listed here with what lets it act.

A new call fails until it is listed: under GUARDED when the caller's answer decides it (then the
answer passes `understanding/guard.py`), under NOT_AN_ANSWER when something else does."""

import ast
from pathlib import Path

FUNCTION = "Saugiklis prieš vienakryptį žingsnį"
PART_OF_AREA = ("solution",)

SRC = Path(__file__).resolve().parents[2] / "src"
CALLS = {
    "request_ticket",
    "close_call",
    "hang_up",
    "register_ticket",
    "register_ticket_from_state",
}
ACTIONS = {"close", "register_ticket"}

# (file, function) -> the question or the reading whose guarded answer leads here.
GUARDED = {
    ("agent/decide/rules/case_rule.py", "_resolved"): "the fact `restored` (ledger, guard)",
    ("agent/decide/rules/case_rule.py", "_escalate"): "the offers (guard.read_offer), the demand",
    ("agent/decide/rules/case_rule.py", "_not_now_plan"): "the callback the caller chose",
    ("agent/decide/rules/closing.py", "_escalate"): "ticket_demand / still_down in the closing",
    ("agent/decide/rules/closing.py", "_goodbye"): "closing_turn",
    ("agent/decide/rules/closing.py", "_finish"): "closing_turn",
    ("agent/decide/rules/closing.py", "_close_inform"): "inform_wrap",
    ("agent/decide/rules/head.py", "_end_declined"): "end_confirm / end_ticket_offer",
    ("agent/decide/rules/head.py", "_offer_register"): "end_ticket_offer",
    ("agent/decide/rules/person_request.py", "_register"): "person_why / person_choice",
    ("agent/decide/rules/reply.py", "wrap_goodbye"): "the goodbye to the wrap question",
    ("agent/decide/rules/requests.py", "start_request"): "debt_offer; a request the caller named",
    ("agent/decide/rules/ticket.py", "_callback_close"): "a refusal call_back (guard._one_way)",
    ("agent/decide/rules/wrap_handover.py", "_yes"): "wrap_handover",
}

# (file, function) -> why no answer of the caller decides it.
NOT_AN_ANSWER = {
    ("agent/call_record/finalizer.py", "settle_cut_call"): "the line was cut",
    ("agent/closing.py", "hang_up"): "carries out the close already decided",
    ("agent/closing.py", "_close_stuck"): "the limit of turns without progress",
    ("agent/decide/rules/case_rule.py", "_module_plan_inner"): "the card's own last step",
    ("agent/decide/rules/identify_mech.py", "give_up"): "the identification limit",
    ("agent/decide/rules/problem_gate.py", "_limit_reached"): "the limit of the problem question",
    ("agent/decide/rules/person_request.py", "not_found_again"): "asked twice, nobody identified",
    ("agent/decide/rules/reply.py", "reply_plan"): "the ticket dialogue is complete",
    ("agent/decide/rules/reply.py", "_backstop_plan"): "the limit of turns without progress",
    ("agent/decide/rules/ticket.py", "route_after_capture"): "the ticket dialogue is complete",
    ("agent/decide/rules/tools.py", "plan"): "a failed tool",
    ("agent/execute/actions.py", "run_action"): "carries out the action already decided",
    ("agent/execute/diagnosis.py", "_no_path_ticket"): "no card for what the line shows",
    ("agent/execute/ticket.py", "finish_ticket_dialogue"): "the ticket dialogue is complete",
    ("agent/session.py", "write"): "silence or a hang-up",
}


def _is_one_way(call: ast.Call) -> bool:
    name = getattr(call.func, "id", None) or getattr(call.func, "attr", None)
    if name in CALLS:
        return True
    return name == "Action" and any(
        isinstance(v, ast.Constant) and v.value in ACTIONS
        for v in [*call.args, *(k.value for k in call.keywords if k.arg == "type")]
    )


def _found() -> set[tuple[str, str]]:
    found = set()

    def walk(node, where, function):
        for child in ast.iter_child_nodes(node):
            inside = function
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
                inside = child.name
            if isinstance(child, ast.Call) and _is_one_way(child):
                found.add((where, inside))
            walk(child, where, inside)

    for path in SRC.rglob("*.py"):
        if "eval" not in path.parts:
            where = path.relative_to(SRC).as_posix()
            walk(ast.parse(path.read_text(encoding="utf-8")), where, "")
    return found


def test_every_one_way_call_is_listed():
    assert not GUARDED.keys() & NOT_AN_ANSWER.keys()
    assert _found() == GUARDED.keys() | NOT_AN_ANSWER.keys()
