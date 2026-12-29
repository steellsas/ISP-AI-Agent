"""The turn read as parts (D-32): what the engine gets from them, and the reader switch."""

import pytest
from agent.contract import limits
from agent.perceive import parts as P
from agent.versions import flags

FUNCTION = "Sakinio dalys varikliui"

RESTORED = {
    "step_options": {"yes": "veikia", "no": "neveikia"},
    "step_answers": {"yes": "restored=yes", "no": "restored=no"},
}
DO_IT = {"step_options": {"done": "", "waiting": ""}, "step_answers": {}}
CATALOGUE = {"restored": {"yes", "no"}, "lights": {"on", "off"}, "reachable": {"yes", "no"}}
PROBLEMS = {"internet_down", "tv", "internet_slow"}


def _part(kind, value="", quote="x", **extra):
    return {"kind": kind, "about": "", "value": value, "quote": quote, **extra}


def _read(items, step=None, **extra):
    parts = P.parse({"parts": items}, CATALOGUE, PROBLEMS)
    return P.project(parts, **(step or {}), **extra)


class TestEveryKindReachesTheEngine:
    @pytest.mark.parametrize(
        ("items", "status", "label"),
        [
            ([_part("answer", "yes")], "answered", "yes"),
            ([_part("answer", "restored=no")], "answered", "no"),
            ([_part("waiting")], "doing", "unclear"),
            ([_part("question", "ką daryti")], "asks_back", "unclear"),
            ([_part("unclear")], "asks_back", "unclear"),
            ([_part("refusal", "nenori", "nenoriu")], "refuses", "unclear"),
            ([_part("refusal", "reachable=no", "nesu namie")], "not_now", "unclear"),
            ([_part("problem", "problem=tv")], "off_topic", "unclear"),
            ([_part("goodbye")], "off_topic", "unclear"),
            ([_part("answer", "nesuprantamas žodis")], "answered", "unclear"),
        ],
    )
    def test_to_a_question(self, items, status, label):
        got = _read(items, RESTORED)
        assert (got["status"], got["step"]["label"]) == (status, label)

    @pytest.mark.parametrize(
        ("items", "label"),
        [
            ([_part("done", "atjungė")], "done"),
            ([_part("answer", "yes")], "done"),
            ([_part("answer", "no")], "unclear"),
            ([_part("done"), _part("correction", "no")], "unclear"),
            ([_part("waiting")], "waiting"),
        ],
    )
    def test_to_an_instruction(self, items, label):
        assert _read(items, DO_IT)["step"]["label"] == label

    @pytest.mark.parametrize(
        ("items", "kind"),
        [
            ([_part("answer", "yes"), _part("question", "kiek kainuos")], "question"),
            ([_part("unclear")], "confusion"),
            ([_part("answer", "yes"), _part("unclear")], "answer"),
            ([_part("correction", "ne routeris")], "contradiction"),
            ([_part("answer", "yes")], "answer"),
            ([], "answer"),
        ],
    )
    def test_the_type_of_the_turn(self, items, kind):
        assert _read(items)["type"] == kind

    def test_an_answer_with_a_question_keeps_its_fact(self):
        got = _read([_part("answer", "restored=yes"), _part("question", "o kodėl")], RESTORED)
        assert got["facts"] == {"restored": "yes"} and got["type"] == "question"

    def test_what_no_field_takes_stays_in_the_parts(self):
        got = _read([_part("answer", "yes"), _part("request", "greičiau", "greičiau")], RESTORED)
        assert [p["kind"] for p in got["parts"]] == ["answer", "request"]

    def test_a_contact_answer_question_and_refusal(self):
        for kind in ("answer", "question", "refusal"):
            assert _read([_part(kind, "po penkių")], ticket_stage="hours")["ticket"]["type"] == kind
        assert _read([_part("waiting")], ticket_stage="hours")["ticket"]["type"] == "other"


class TestTakenBack:
    @pytest.mark.parametrize("later", ["waiting", "correction"])
    def test_a_value_before_it_is_no_fact(self, later):
        got = _read([_part("answer", "restored=yes"), _part(later)], RESTORED)
        assert not got["facts"] and got["cancelled"] == {"restored": "yes"} and got["taken_back"]
        assert got["step"]["label"] == "unclear" and got["understood"] == ""

    @pytest.mark.parametrize("later", ["waiting", "correction"])
    def test_a_value_after_it_counts(self, later):
        got = _read([_part("answer", "yes"), _part(later), _part("answer", "restored=yes")], RESTORED)  # fmt: skip
        assert got["facts"] == {"restored": "yes"} and not got["cancelled"]

    def test_a_correction_with_the_right_value_replaces_the_wrong_one(self):
        got = _read([_part("answer", "lights=on"), _part("correction", "lights=off")])
        assert got["facts"] == {"lights": "off"}

    def test_a_bare_no_that_only_corrects_states_nothing(self):
        got = _read([_part("answer", "lights=on"), _part("correction", "no", "ai ne")])
        assert not got["facts"] and got["cancelled"] == {"lights": "on"}


class TestTheWordsBehindIt:
    def test_a_part_without_the_callers_words_is_dropped(self):
        parts = P.parse({"parts": [_part("answer", "yes", "taip, veikia")]}, CATALOGUE, PROBLEMS)
        assert P.grounded(parts, "Palaukit") == []

    def test_the_quote_is_the_callers_own_spelling(self):
        parts = P.parse({"parts": [_part("answer", "yes", "TAIP veikia")]}, CATALOGUE, PROBLEMS)
        assert P.grounded(parts, "Nu taip, veikia.")[0].quote == "taip, veikia"

    def test_a_question_never_carries_a_fact(self):
        assert not _read([_part("question", "restored=yes")], RESTORED)["facts"]

    def test_a_doubted_fact_is_marked(self):
        assert _read([_part("answer", "restored=yes", hedged=True)], RESTORED)["hedged"] == [
            "restored"
        ]


class TestTheProblem:
    def test_the_engines_own_words_agree(self):
        got = _read([_part("problem", "problem=internet_down", "neveikia internetas")], problem_open=True)  # fmt: skip
        assert got["problem"] == {"label": "internet_down", "confidence": 1.0}

    def test_only_the_model_read_it_so_the_engine_asks(self):
        got = _read([_part("problem", "problem=tv", "kaip ir žys šitas")], problem_open=True)
        assert (
            limits.get("problem_llm_confirm_confidence")
            <= got["problem"]["confidence"]
            < limits.get("problem_llm_commit_confidence")
        )

    def test_once_the_problem_is_known_none_is_read(self):
        assert _read([_part("problem", "problem=tv")])["problem"] is None


class TestTheCall:
    def _call(self, monkeypatch, answer, text="Taip, veikia"):
        seen = {}

        def _fake(**kw):
            seen.update(kw)
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr("src.services.llm.client.llm_json_completion", _fake)
        got = P.read(text, anchor="Ar veikia?", needs="", ledger_summary="", **RESTORED)
        return got, seen

    def test_its_own_token_limit(self, monkeypatch):
        got, seen = self._call(monkeypatch, {"parts": [_part("answer", "yes", "Taip, veikia")]})
        assert seen["max_tokens"] == limits.get("parts_max_tokens") == 400
        assert limits.get("perception_max_tokens") == 200
        assert got["facts"] == {"restored": "yes"}

    @pytest.mark.parametrize("answer", [RuntimeError("down"), {}, {"parts": None}, []])
    def test_no_usable_answer_leaves_the_turn_to_the_word_readers(self, monkeypatch, answer):
        assert self._call(monkeypatch, answer)[0] is None

    def test_an_invented_quote_is_reported(self, monkeypatch):
        got, _ = self._call(monkeypatch, {"parts": [_part("answer", "yes", "viskas gerai")]})
        assert not got["facts"] and got["dropped"][0]["quote"] == "viskas gerai"


@pytest.mark.parametrize(
    ("value", "reader"), [(None, "parts"), ("parts", "parts"), ("status", "status")]
)
def test_the_switch_picks_the_reader(db_connection, monkeypatch, value, reader):
    from agent.perceive.perception import read_turn

    from tests.calls import make_agent

    called = []
    for name, target in (("parts", "parts.read"), ("status", "understand.understand")):
        monkeypatch.setattr(f"agent.perceive.{target}", lambda *a, n=name, **k: called.append(n))
    monkeypatch.setenv("CLASSIFIER", "on")
    monkeypatch.delenv("TURN_READING", raising=False)
    if value:
        monkeypatch.setenv("TURN_READING", value)
    agent = make_agent("+37060012353")
    agent.state.identity.customer_id = "CUST009"
    agent.state.intake.problem_type = "internet_down"
    read_turn(agent.state, agent.runtime, "Čia kažkas labai keistai atrodo šiandien pas mus")
    assert called == [reader]
    assert flags()["turn_reading"] == reader
