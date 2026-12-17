"""T32: the agent narrates the Case (contract §2.5) — what it checked, what it thinks, what comes
next — and the engine composes every word of it from the Case.

Four places: entering the analysis, a hypothesis that changes, the step's reason, and the
summary before a ticket (#131: „pasirinkote specialistą" to a caller who chose nothing).
"""

import pytest
from agent.contract import narration
from agent.contract.locale import phrase
from agent.decide.rules import case_rule
from agent.ledger import record_telemetry

from tests.diagnosis.test_case_rule import escalation, said
from tests.diagnosis.test_facts import BASE

PART_OF_AREA = ("analysis", "solution")
SILENT = {**BASE, "dhcp_status": "no_requests", "traffic": "flowing"}  # dhcp_silent


@pytest.fixture
def call(make_state, make_runtime):
    state, rt = make_state("+37060020106"), make_runtime()
    state.identity.customer_id = "CUST106"
    return state, rt


# --- 4. the summary before a ticket: the reason from the facts (#131) ------------------------


class TestTheSummaryReasonComesFromTheFacts:
    def test_no_device_is_said_as_no_device_not_as_a_choice(self, call):
        """#131: „Ne, neturiu" to the browser question; `offer_guide` sets `guide_agreed=no`
        from it — the caller chose nothing, and the summary says what they lacked."""
        state, rt = call
        record_telemetry(state, rt, SILENT)
        case_rule.plan(state, rt)
        said(state, rt, "panel_device", "no")

        escalation(state, rt)

        told = state.case.summary["nepavyko"]
        assert "pasirink" not in told
        assert phrase("summary.no_panel_device") in told
        assert "guide_agreed" in state.case.derived

    def test_a_caller_who_chose_the_technician_hears_that_they_chose(self, call):
        state, rt = call
        record_telemetry(state, rt, SILENT)
        case_rule.plan(state, rt)
        said(state, rt, "panel_device", "yes")
        case_rule.plan(state, rt)
        said(state, rt, "guide_agreed", "no")

        escalation(state, rt)

        assert phrase("summary.declined_guide") in state.case.summary["nepavyko"]

    def test_the_ticket_of_a_call_hung_up_says_the_same(self, call):
        """The finalizer builds the summary for a hang-up from the same words."""
        state, rt = call
        record_telemetry(state, rt, SILENT)
        case_rule.plan(state, rt)
        said(state, rt, "panel_device", "no")
        case_rule.plan(state, rt)

        told = case_rule._summary_words(state, None, dict(state.case.facts))

        assert told is not None and "pasirink" not in told["nepavyko"]


@pytest.mark.parametrize(
    "rule", [r for r in narration.get().missed if r.chosen], ids=lambda r: r.say
)
def test_no_summary_says_the_caller_chose_without_their_choice(rule):
    """Every „you chose" rule: worked out by the engine — or not said at all — it is not said."""
    facts = {}
    for text in rule.when:
        fact, value = text.split("=", 1)
        facts[fact] = value
    assert rule.say in narration.missed(facts, said={rule.chosen}, derived=set())
    assert rule.say not in narration.missed(facts, said={rule.chosen}, derived={rule.chosen})
    assert rule.say not in narration.missed(facts, said=set(), derived=set())


def test_a_choice_phrase_without_a_choice_fact_stops_the_app(monkeypatch):
    from agent.contract.locale import active_language, load_locale

    spec = narration.Narration(
        missed=[narration.MissedRule(when=["panel_device=no"], say="summary.declined_guide")]
    )
    monkeypatch.setattr(narration, "get", lambda: spec)
    errors = narration.check({"panel_device": {"yes", "no"}}, load_locale(active_language()))
    assert any("names no `chosen` fact" in e for e in errors)


def test_a_group_says_its_first_reason_only():
    keys = narration.missed(
        {"has_computer": "no", "bridge_agreed": "no"}, said={"bridge_agreed"}, derived=set()
    )
    assert keys == ["summary.no_computer"]


def test_an_engine_marker_is_a_reason_too():
    assert narration.missed({"_lost_the_thread": "yes"}, set(), set()) == [
        "summary.lost_the_thread"
    ]


# --- through the whole call: each narration, and the turn after it -------------------------

FIX_CARDS = [
    "router_hung",
    "no_mac_observed",
    "foreign_mac",
    "link_down_local",
    "dhcp_silent",
    "crc_errors",
    "healthy_to_router",
]


def _card_line(c, mark: str) -> str:
    """The line of the model's latest context card that carries `mark`."""
    card = c.llm_cards[-1] if c.llm_cards else ""
    return next((line for line in card.splitlines() if mark in line), "")


def _ruled_out_mid_fix(state, rt):
    """The line now shows another device: `router_hung` lists that in its `rules_out`."""
    state.case.facts["device_registered"] = "foreign"


def _narrated(diagnosing, where: str):
    """A call standing right after the narration `where` was spoken."""
    if where == "finding":
        c = diagnosing("router_hung")
        c.say("Gerai")
    elif where == "pivot":
        c = diagnosing("router_hung")
        c.say("Gerai")
        c.say("Taip, galiu")
        c.session._write_between_turns(_ruled_out_mid_fix)
        c.say("Gerai")
    elif where == "step":
        c = diagnosing("dhcp_silent")
        c.say("Gerai")
        c.say("Gerai")
    else:  # summary
        c = diagnosing("dhcp_silent")
        c.say("Gerai")
        c.say("Gerai")
        c.say("Ne, neturiu.")
    return c


class TestEnteringTheAnalysis:
    @pytest.mark.parametrize("card", FIX_CARDS)
    def test_the_first_turn_says_what_the_line_showed_and_what_it_means(self, diagnosing, card):
        c = diagnosing(card)
        c.say("Gerai")

        line = _card_line(c, "FINDINGS MOMENT")
        assert card in c.state.case.announced
        assert "together we established —" in line and "Conclusion:" in line

    def test_several_faults_open_the_first_question_carries_the_line(self, call):
        """No card settled yet: the question that separates them goes out with the line."""
        state, rt = call
        state.case.announced = []
        facts = {"node_reachable": "yes", "line_link": "up", "traffic": "flowing"}
        state.case.facts.update(facts)

        case_rule._announce_line(state, rt, facts)

        told = state.turn.directives.findings
        assert told["faktai"] and not told["isvada"] and not told["anksciau"]
        assert case_rule.LINE in state.case.announced
        state.turn.directives.findings = None
        case_rule._announce_line(state, rt, facts)
        assert state.turn.directives.findings is None, "the line is said once"


class TestTheHypothesisChanges:
    def test_a_ruled_out_card_is_said_before_the_new_direction(self, diagnosing):
        c = _narrated(diagnosing, "pivot")

        line = _card_line(c, "FINDINGS MOMENT")
        pivot = phrase("case.pivot.ruled_out", ne=phrase("verdict.router_hung.not"))
        assert f"SAY FIRST, in one short sentence: „{pivot}“" in line
        assert "together we established" not in line, "two sentences: the pivot and the new one"
        assert c.state.case.dropped is None, "said once"

    def test_a_fix_that_did_not_help_says_so(self, call):
        state, rt = call
        record_telemetry(state, rt, SILENT)
        state.case.dropped = {"fault": "router_hung", "how": "did_not_help"}

        case_rule.plan(state, rt)

        told = state.case.finding or state.turn.directives.findings
        assert told["anksciau"] == phrase(
            "case.pivot.did_not_help", ne=phrase("verdict.router_hung.not")
        )

    def test_nothing_left_to_try_goes_to_the_summary_not_a_pivot(self, call):
        state, rt = call
        state.case.dropped = {"fault": "dhcp_silent", "how": "did_not_help"}
        state.case.fault = "dhcp_silent"
        case_rule._escalate(state, rt, "dhcp_silent")
        assert state.case.dropped is None

    def test_every_fix_card_names_what_it_rules_out(self):
        from agent.contract import cards as catalog
        from agent.contract.locale import active_language, load_locale

        locale = load_locale(active_language())
        missing = [
            name
            for name, card in catalog.cards().items()
            if not card.news and not card.fallback and not locale.has(f"verdict.{name}.not")
        ]
        assert not missing, f"no `verdict.<fault>.not` for {missing}"


class TestEveryStepSaysWhy:
    def test_every_question_or_instruction_step_has_its_reason(self):
        """`step_why.<module>` or the card's `needs.<fact>.why` (contract §2.5)."""
        from agent.contract import cards as catalog
        from agent.contract.locale import active_language, load_locale

        locale = load_locale(active_language())
        missing = set()
        for card in catalog.cards().values():
            for solution in card.solution:
                for call in solution.steps:
                    spec = catalog.module(call.module)
                    if spec is None or spec.kind not in ("ask", "instruct"):
                        continue
                    produced = [f for f in spec.produces if f in card.needs]
                    if locale.has(f"step_why.{call.module}") or any(
                        card.needs[f].why for f in produced
                    ):
                        continue
                    missing.add(call.module)
            for fact, need in card.needs.items():
                if need.ask and not need.why:
                    missing.add(f"{card.fault}.needs.{fact}")
        assert not missing, sorted(missing)

    def test_the_step_card_carries_the_reason(self, diagnosing):
        c = _narrated(diagnosing, "step")
        assert c.rule == "case.panel_device"
        assert phrase("step_why.panel_device") in _card_line(c, "Why this step")


class TestTheSummaryThroughTheCall:
    def test_131_no_device_is_not_a_choice(self, diagnosing):
        c = _narrated(diagnosing, "summary")

        assert c.rule == "case.summary"
        line = _card_line(c, "SUM UP")
        assert phrase("summary.no_panel_device") in line
        assert "pasirink" not in c.heard_everything()


# The turn after each narration: a question is answered and the call stays where it was;
# „gerai" goes on; a refusal or a goodbye is asked about, never taken as the end.
NEXT = {
    "finding": {
        "Kodėl?": "dialog.question_passthrough",
        "Gerai": "case.reach",
        "Nenoriu nieko daryti": "dialog.confirm_end",
        "Viso gero": "dialog.confirm_end",
    },
    "pivot": {
        "Kodėl?": "dialog.question_passthrough",
        "Gerai": "case.ask",
        "Nenoriu nieko daryti": "dialog.confirm_end",
        "Viso gero": "dialog.confirm_end",
    },
    "step": {
        "Kodėl?": "dialog.question_passthrough",
        "Gerai": "case.panel_device",
        "Nenoriu nieko daryti": "dialog.confirm_end",
        "Viso gero": "dialog.confirm_end",
    },
}


@pytest.mark.parametrize(
    "where,said,rule",
    [(w, s, r) for w, answers in NEXT.items() for s, r in answers.items()],
    ids=lambda v: v if isinstance(v, str) and len(v) < 25 else None,
)
def test_the_turn_after_a_narration(diagnosing, where, said, rule):
    c = _narrated(diagnosing, where)
    fault = c.state.case.fault

    c.say(said)

    assert c.rule == rule
    assert not c.state.closing.case_closed
    if rule == "dialog.question_passthrough":
        assert c.state.case.fault == fault, "a question does not move the Case"
        assert _card_line(c, "FINDINGS MOMENT") == "", "the narration is not said again"


@pytest.mark.parametrize("said", ["Kodėl?", "Gerai", "Nenoriu nieko daryti", "Viso gero"])
def test_the_turn_after_the_summary_keeps_the_registration(diagnosing, said):
    """After the summary the registration is the engine's decision: no turn drops it, and a
    question is answered first."""
    c = _narrated(diagnosing, "summary")

    c.say(said)

    assert not c.state.closing.case_closed
    if said == "Kodėl?":
        assert c.rule == "dialog.question_passthrough"
    else:
        assert c.state.ticket.stage, c.rule


class TestTheModelHearsOnlyWhatTheEnginePassed:
    def test_the_findings_line_is_built_from_the_engine_values_only(self, diagnosing):
        c = diagnosing("router_hung")
        c.say("Gerai")

        seen = [e for e in c.of("case") if e.get("move") == "finding"][-1]["facts"]
        line = _card_line(c, "FINDINGS MOMENT")
        assert f"together we established — {seen}." in line
        assert f"Conclusion: {phrase('verdict.router_hung.gloss')}." in line
        assert "SAY FIRST" not in line, "nothing was ruled out, so nothing is said as ruled out"

    def test_a_finding_held_for_the_name_is_not_on_the_card(self, diagnosing):
        """The finding waits for the caller's name (#114): until then the model is not given it."""
        c = diagnosing("router_hung", caller_name=None)

        def name_not_yet(state, rt):
            state.identity.result_pending = True

        c.session._write_between_turns(name_not_yet)
        c.say("Gerai")

        assert c.rule.startswith("identification."), c.rule
        assert c.state.case.fault == "router_hung", "the Case worked it out quietly"
        everything = "\n".join(c.llm_cards)
        assert "FINDINGS MOMENT" not in everything and "OPEN THE REPLY" not in everything
        assert phrase("verdict.router_hung.gloss") not in everything


class TestTheDroppedCardIsSaidAtItsMomentOnly:
    def test_the_same_card_back_forgets_the_drop(self, call):
        """A card ruled out and then settled again: nothing to say, and nothing left to say
        later about another card."""
        state, rt = call
        state.case.dropped = {"fault": "dhcp_silent", "how": "ruled_out"}
        assert case_rule._pivot_words(state, "dhcp_silent") == ""
        assert state.case.dropped is None
        assert case_rule._pivot_words(state, "router_hung") == ""

    def test_news_forgets_the_drop(self, call):
        state, rt = call
        record_telemetry(state, rt, {**BASE, "billing_suspended": True})
        state.case.dropped = {"fault": "router_hung", "how": "ruled_out"}

        case_rule.plan(state, rt)

        assert state.case.dropped is None


class TestTheLineFindingAndAnOverheardConfirmation:
    def test_the_overheard_question_goes_alone(self, call, monkeypatch):
        """„Minėjote, kad … — ar teisingai?" is the reply's one thing: no line finding with it."""
        from agent.case import Move, Source

        state, rt = call
        record_telemetry(state, rt, SILENT)
        state.case.announced = []
        move = Move(
            "learn",
            fact="fail_device",
            source=Source("ask", "fail_device", ask="pack.healthy_to_router.fail_device.question"),
            why=f"{case_rule.OVERHEARD} confirm it first",
        )

        case_rule._learn(state, rt, move, dict(state.case.facts))

        assert state.turn.directives.findings is None
        assert case_rule.LINE not in state.case.announced

    def test_an_ordinary_separating_question_carries_the_line(self, call):
        from agent.case import Move, Source

        state, rt = call
        record_telemetry(state, rt, SILENT)
        state.case.announced = []
        move = Move(
            "learn",
            fact="fail_device",
            source=Source("ask", "fail_device", ask="pack.healthy_to_router.fail_device.question"),
            why="2 faults still open",
        )

        case_rule._learn(state, rt, move, dict(state.case.facts))

        assert state.turn.directives.findings["faktai"]


def test_a_knowledge_reload_reads_narration_again(monkeypatch):
    from agent.contract import loader

    first = narration.get()
    loader.reload()
    assert narration.get() is not first
