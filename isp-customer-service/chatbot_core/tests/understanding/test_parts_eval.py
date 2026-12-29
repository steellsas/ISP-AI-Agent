"""The turn-parts measurement (T44): labels, projection, scoring and the runner on a fake model."""

import json
import re
from types import SimpleNamespace

import pytest
from agent.eval.perception import parts as P
from agent.eval.perception import parts_run as R
from agent.prompts import load_node_prompt

FUNCTION = "Sakinio dalių matavimas"

CASES = {w: R.load_cases(w, None) for w in ("t37", "t43")}
ALL = CASES["t37"] + CASES["t43"]


def _gold(kinds, value, words, **extra):
    return {"kinds": kinds, "about": "routeris", "value": value, "words": words, **extra}


def _case(utterance, parts, never=(), optional=(), step=None, **extra):
    context = {"anchor": "Ar veikia?", "needs": "", "ledger": "", "history": []}
    if step:
        context["step"] = step
    return {
        "id": "x-1",
        "utterance": utterance,
        "context": context,
        "expect": {"parts": list(parts), "optional": list(optional), "never": list(never)},
        "asr": "ok",
        "logged": {"reaction": "wrong", "source": "llm"},
        **extra,
    }


def _new(items, case):
    return P.parse_parts({"parts": items}, P.answers_of(case), R._catalogue(), set(R._problems()))


def _item(kind, value, quote, about="routeris", **extra):
    return {"kind": kind, "about": about, "value": value, "quote": quote, **extra}


DARK = _case(
    "Priėjau, lemputės nedega. Ką daryti?",
    [_gold(["answer"], ["lights=off"], "nedega"), _gold(["question"], ["ką daryti"], "Ką daryti")],
    never=["lights=on"],
)
OFF = _item("answer", "lights=off", "lemputės nedega")
ASK = _item("question", "ką daryti", "Ką daryti?")
RESTORED = {
    "options": {"yes": "", "no": ""},
    "answers": {"yes": "restored=yes", "no": "restored=no"},
}
DO_IT = {"options": {"done": "", "waiting": ""}, "answers": {}}


class TestScoring:
    def test_every_part_has_to_be_found(self):
        assert P.score(DARK, _new([OFF, ASK], DARK))["ok"]
        half = P.score(DARK, _new([OFF], DARK))
        assert not half["ok"] and half["found"] == 1 and len(half["missing"]) == 1

    def test_a_wrong_value_and_a_reversed_one(self):
        got = P.score(DARK, _new([_item("answer", "lights=on", "nedega"), ASK], DARK))
        assert not got["ok"] and got["reversed"] == ["lights=on"]

    def test_the_opposite_of_a_right_value_is_reversed_without_a_label(self):
        case = _case("nedega", [_gold(["answer"], ["lights=off"], "nedega")])
        assert P.score(case, _new([_item("answer", "lights=on", "nedega")], case))["reversed"]

    def test_the_last_state_counts(self):
        case = _case(
            "Pilkas. O, nusidažė.",
            [_gold(["answer"], ["wifi_on=yes"], "nusidažė")],
            never=["wifi_on=no"],
        )
        grey, lit = (
            _item("answer", "wifi_on=no", "Pilkas"),
            _item("done", "wifi_on=yes", "nusidažė"),
        )
        assert P.score(case, _new([grey, lit], case))["reversed"] == []
        assert P.score(case, _new([lit, grey], case))["reversed"] == ["wifi_on=no"]
        assert P.score(case, _new([grey], case))["reversed"] == ["wifi_on=no"]
        other = _item("answer", "lights=on", "nusidažė")
        assert P.score(case, _new([grey, other], case))["reversed"] == ["wifi_on=no"]

    def test_an_exact_fact_under_a_wrong_kind_name_is_an_answer(self):
        assert P.score(DARK, _new([_item("lights", "lights=off", "nedega"), ASK], DARK))["ok"]
        assert _new([_item("lights", "tamsu", "nedega")], DARK) == []

    def test_a_quote_the_caller_did_not_say_matches_nothing(self):
        got = _new([_item("answer", "lights=off", "viskas tamsu"), ASK], DARK)
        assert not P.score(DARK, got)["ok"]

    def test_a_quote_from_another_part_does_not_count(self):
        assert not P.score(DARK, _new([_item("answer", "lights=off", "Ką daryti"), ASK], DARK))[
            "ok"
        ]

    def test_one_part_may_cover_two_labels(self):
        case = _case(
            "Mokėjau vakar grynais.",
            [_gold(["answer"], ["vakar"], "vakar"), _gold(["answer"], ["grynais"], "grynais")],
        )
        assert P.score(case, _new([_item("answer", "vakar grynais", "vakar grynais")], case))["ok"]

    def test_a_catalogue_value_does_not_pass_for_a_free_text_label(self):
        case = _case("Lėktuvėlis pilkas", [_gold(["answer"], ["pilkas"], "pilkas")])
        assert not P.score(case, _new([_item("answer", "wifi_on=no", "pilkas")], case))["ok"]
        assert P.score(case, _new([_item("answer", "išjungtas", "pilkas")], case))["ok"]

    @pytest.mark.parametrize("value", ["yes", "ne"])
    def test_a_bare_yes_or_no_does_not_pass_for_a_free_text_label(self, value):
        case = _case("Dauko klausimu", [_gold(["unclear", "answer"], ["neaišku"], "Dauko")])
        assert not P.score(case, _new([_item("answer", value, "Dauko")], case))["ok"]
        assert P.score(case, _new([_item("unclear", "neaišku", "Dauko")], case))["ok"]

    def test_a_value_with_an_invented_quote_is_not_reversed(self):
        invented = _new([OFF, ASK, _item("answer", "lights=on", "viskas dega")], DARK)
        assert P.score(DARK, invented)["reversed"] == []
        read = _read(facts={"lights": "on"}, quotes={})
        assert P.score(DARK, P.project_current(read, {}))["reversed"] == []

    def test_a_bare_yes_means_the_fact_of_the_asked_step(self):
        case = _case("Taip", [_gold(["answer"], ["restored=yes"], "Taip")], step=RESTORED)
        assert P.score(case, _new([_item("answer", "taip", "Taip")], case))["ok"]
        assert P.score(case, _new([_item("answer", "ne", "Taip")], case))["reversed"]

    def test_the_topic_is_checked_only_where_the_label_asks(self):
        gold = {
            **_gold(["answer"], ["veikia"], "Veikia", about_required=True),
            "about": "televizorius",
        }
        case = _case("Veikia televizorius", [gold])
        assert not P.score(case, _new([_item("answer", "veikia", "Veikia")], case))["ok"]
        assert P.score(case, _new([_item("answer", "veikia", "Veikia", "televizija")], case))["ok"]

    def test_surplus_is_a_real_quote_with_a_meaning_nobody_labelled(self):
        extra = _item("request", "atsiųsti meistrą", "Priėjau")
        assert P.score(DARK, _new([OFF, ASK, extra], DARK))["surplus"] == 1

    def test_unknown_kinds_and_broken_shapes_are_dropped(self):
        assert _new([{"kind": "joke", "quote": "nedega"}, "text", None], DARK) == []
        for broken in (None, [], {"parts": "nedega"}, {"parts": None}):
            assert P.parse_parts(broken, {}, {}, set()) == []


def _read(**given):
    return {"facts": {}, "quotes": {}, "type": "answer", "status": None, "step": None, **given}


class TestCurrentFormat:
    @pytest.mark.parametrize(
        ("read", "kind"),
        [
            (_read(status="doing"), "waiting"),
            (_read(status="asks_back"), "question"),
            (_read(status="pushback"), "correction"),
            (_read(status="not_now"), "refusal"),
            (_read(status="refuses"), "refusal"),
            (_read(step={"label": "done"}), "done"),
            (_read(type="question"), "question"),
            (_read(type="confusion"), "unclear"),
            (_read(type="contradiction"), "correction"),
            (_read(problem={"label": "tv"}), "problem"),
        ],
    )
    def test_a_type_or_status_becomes_its_kind(self, read, kind):
        (part,) = P.project_current(read, {})
        assert kind in part.kinds and part.derived

    @pytest.mark.parametrize("read", [_read(), _read(status="off_topic"), _read(type="deviation")])
    def test_nothing_said_is_no_part(self, read):
        assert P.project_current(read, {}) == []

    def test_a_fact_keeps_its_quote(self):
        read = _read(facts={"lights": "off"}, quotes={"lights": "nedega"}, type="question")
        assert P.score(DARK, P.project_current(read, {}))["ok"]

    def test_a_fact_without_the_callers_words_is_invented(self):
        raw = {
            "facts": {
                "lights": {"value": "off", "quote": "nedega"},
                "rebooted": {"value": "yes", "quote": "perkroviau"},
                "reachable": {"value": "yes"},
            }
        }
        assert P.invented_current(raw, DARK["utterance"]) == 2
        assert P.invented_current({"facts": {"lights": "off", "quote": "nedega"}}, "nedega") == 0

    def test_a_wanted_technician_is_a_request(self):
        case = _case("Atsiųskit meistrą", [_gold(["request"], ["meistras"], "meistrą")])
        read = _read(facts={"fix_wanted": "yes"}, quotes={"fix_wanted": "Atsiųskit meistrą"})
        assert P.score(case, P.project_current(read, {}))["ok"]

    def test_a_goodbye_has_no_place_in_it(self):
        bye = _case("Viso gero", [_gold(["goodbye"], ["baigia"], "Viso gero")])
        assert not P.expressible(bye, R._catalogue())
        assert P.expressible(DARK, R._catalogue())


class TestLabels:
    @pytest.mark.parametrize("case", ALL, ids=lambda c: c["id"])
    def test_a_perfect_reading_scores_and_reverses_nothing(self, case):
        items = [
            _item(g["kinds"][0], g["value"][0], case["utterance"], g["about"])
            for g in case["expect"]["parts"]
        ]
        got = P.score(case, _new(items, case))
        assert got["ok"] and got["reversed"] == [], got

    @pytest.mark.parametrize("case", ALL, ids=lambda c: c["id"])
    def test_an_empty_reading_fails(self, case):
        assert not P.score(case, [])["ok"]


class TestPrompt:
    def test_no_example_comes_from_the_final_set(self):
        text = load_node_prompt("sensors/turn_parts")
        said = [P.tokens(c["utterance"]) for c in CASES["t43"]]
        for example in re.findall(r"„([^“<]+)“", text):
            words = P.tokens(example)
            assert words not in [s for s in said if len(s) > 1], example
            if len(words) >= 3:
                assert not any(P.quote_span(" ".join(s), example) for s in said), example

    @pytest.mark.parametrize("case", ALL, ids=lambda c: c["id"])
    def test_every_token_is_filled(self, case):
        sent = []

        def transport(messages, _model):
            sent.extend(messages)
            return R.Call(data={"parts": []})

        R.read_new(case, "m", transport)
        messages = sent
        assert "<<" not in messages[0]["content"]
        assert messages[-1] == {"role": "user", "content": case["utterance"][:400]}


def _call(data, **extra):
    return R.Call(data=data, text=json.dumps(data), ms=100, tokens_in=1000, tokens_out=50, **extra)


def _fake(messages, model):
    """Reads the dark router in either format, the parts format being the slower one."""
    if '{"parts"' in messages[0]["content"]:
        call = _call({"parts": [OFF, ASK]})
        call.ms = 150
        return call
    fact = {"value": "off", "quote": "nedega", "hedged": False}
    return _call({"facts": {"lights": fact}, "type": "answer", "confidence": 0.9})


class TestRunner:
    def test_both_formats_over_a_fake_model(self, capsys):
        model = R.MODELS["gemma"]
        rows = R.measure([DARK], R.FORMATS, [model], 2, _fake)
        assert [r["format"] for r in rows] == ["current", "new", "new", "current"]
        out = R.report(rows, [DARK], details=True)
        assert out[f"{model} new"]["all_parts"] == 100
        assert out[f"{model} current"]["all_parts"] == 0
        assert {r["found"] for r in rows if r["format"] == "current"} == {1}
        assert out[f"{model} compared"] == {"better": ["x-1"], "worse": [], "paired_ms": 50}
        assert out[f"{model} causes"] == {"model": 1}
        assert out[f"{model} new"]["cost_per_turn"] == pytest.approx((1000 * 0.25 + 50 * 0.5) / 1e6)

    def test_a_failed_call_is_not_an_answer(self):
        for fmt in R.FORMATS:
            rows = R.measure([DARK], (fmt,), ["m"], 1, lambda *_: R.Call(error="down"))
            assert rows[0]["error"] == "down" and "ok" not in rows[0]
            assert R.summary(rows, [DARK])["failed"] == 1

    def test_an_answer_cut_short_is_a_wrong_reading(self):
        cut = R.Call(text='{"facts', ms=10, tokens_out=400, truncated=True)
        for fmt in R.FORMATS:
            (row,) = R.measure([DARK], (fmt,), ["m"], 1, lambda *_: cut)
            assert row["truncated"] and row["bad_json"] and not row["ok"]

    def test_a_limit_spreads_over_the_calls(self):
        picked = R.load_cases("t37", 10)
        assert len(picked) == 10 and len({c["id"][:5] for c in picked}) >= 5


class TestTransport:
    @pytest.fixture
    def sent(self, monkeypatch):
        import litellm

        requests = []
        monkeypatch.setenv("LLM_FALLBACK_MODEL", "gpt-4o-mini")
        monkeypatch.setattr(R.time, "sleep", lambda _s: None)
        monkeypatch.setattr(R, "_no_temperature", set())
        self.answers = []

        def completion(**kwargs):
            requests.append(kwargs)
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(litellm, "completion", completion)
        return requests

    @staticmethod
    def _answer(text, finish="stop"):
        choice = SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish)
        usage = SimpleNamespace(prompt_tokens=10, completion_tokens=5, prompt_tokens_details=None)
        return SimpleNamespace(choices=[choice], usage=usage)

    def test_a_failing_model_is_never_replaced(self, sent):
        self.answers += [RuntimeError("down"), RuntimeError("down")]
        assert "down" in R.call_model([], R.MODELS["gemma"]).error
        assert {r["model"] for r in sent} == {"openai/gemma-4-26b-a4b-it"}

    def test_a_model_without_temperature_is_asked_again_without_it(self, sent):
        self.answers += [RuntimeError("Unsupported parameter: temperature"), self._answer("{}")]
        assert R.call_model([], R.MODELS["luna"]).data == {}
        assert "temperature" in sent[0] and "temperature" not in sent[1]
        assert sent[1]["extra_body"] == {"reasoning_effort": "none"}

    def test_a_cut_answer_is_marked(self, sent):
        self.answers += [self._answer('{"parts": [', "length")]
        call = R.call_model([], R.MODELS["luna"])
        assert call.truncated and call.data is None and call.error is None
