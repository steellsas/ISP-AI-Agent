"""
Klasifikacijos kaskada ir kompetencijų politika (DIALOGO_ETALONAS diskusija,
2026-09-02): L1 trigger'iai + L2 LLM iš failo katalogo, politikos
(solve / not_ours / chat), patvirtinimo laiptai, vartų kopėčios ir
„neaiškaus gedimo" tiketo tipas.
"""

import json

import pytest

FUNCTION = "Problemos klasifikavimas"


def gap(text, expect, label, why):
    return pytest.param(text, expect, id=label, marks=pytest.mark.xfail(strict=True, reason=why))


# The engine's own reader (L1, intents.yaml triggers): the common phrasings, no model.
PURPOSES = [
    pytest.param("neveikia internetas", "internet_down", id="neveikia internetas"),
    pytest.param("nėra interneto", "internet_down", id="nėra interneto"),
    pytest.param("dingo internetas", "internet_down", id="dingo internetas"),
    pytest.param("internetas nustojo veikti", "internet_down", id="nustojo veikti"),
    pytest.param("negaliu prisijungti prie interneto", "internet_down", id="negaliu prisijungti"),
    pytest.param("nėra ryšio", "internet_down", id="nėra ryšio"),
    pytest.param("wifi neveikia", "internet_down", id="wifi neveikia"),
    pytest.param("kompiuteris nerodo interneto", "internet_down", id="kompiuteris nerodo"),
    pytest.param("neina internetas", "internet_down", id="neina"),
    pytest.param("nera interneto", "internet_down", id="be diakritikų"),
    pytest.param("internetas neveika", "internet_down", id="ASR: neveika"),
    pytest.param("inter netas neveikia", "internet_down", id="ASR: inter netas"),
    pytest.param("internetas labai lėtas", "internet_slow", id="lėtas"),
    pytest.param("lėtai krauna puslapius", "internet_slow", id="lėtai krauna"),
    pytest.param("video stringa", "internet_slow", id="video stringa"),
    pytest.param("neveikia televizija", "tv", id="neveikia televizija"),
    pytest.param("nerodo televizorius", "tv", id="nerodo televizorius"),
    pytest.param("kai kurie kanalai nerodo", "tv", id="kanalai nerodo"),
    pytest.param(
        "internetas ir televizija neveikia", "internet_down", id="abu kartu — internetas pirma"
    ),
    pytest.param("dėl sąskaitos", "billing", id="sąskaita"),
    pytest.param("noriu nutraukti sutartį", "disconnection", id="nutraukti sutartį"),
    pytest.param("kraustausi į kitą butą", "relocation", id="kraustausi"),
    pytest.param("kada atvyks meistras", "ticket_status", id="kada atvyks meistras"),
    pytest.param("laba diena", None, id="pasisveikinimas — ne problema"),
    pytest.param("alio, ar girdit", None, id="alio — ne problema"),
    # A fault without its service is no type: the gate asks which service (T28, #111).
    pytest.param("neveikia elektra", None, id="elektra — ne mūsų"),
    pytest.param("telefonas neveikia", None, id="telefonas — ne mūsų"),
    pytest.param("neveikia tas jūsų daiktas", None, id="daiktas — be paslaugos"),
    pytest.param("dėžutė neveikia kažkokia", None, id="dėžutė — be paslaugos"),
    pytest.param("nebeveikia", None, id="plikas nebeveikia"),
    # --- known gaps: a WRONG class (a miss is the model's job, below) ---
    gap(
        "vaizdas stringa per televizorių",
        "tv",
        "TV vaizdas stringa",
        "„stringa“ paverčia internet_slow",
    ),
    gap(
        "internetas vis nutrūksta",
        "internet_slow",
        "vis nutrūksta",
        "katalogas: nutrūksta = internet_slow, skaitytuvas sako internet_down",
    ),
    gap(
        "norėčiau nutraukti interneto sutartį",
        "disconnection",
        "nutraukti interneto sutartį",
        "žodis „interneto“ paverčia internet_down",
    ),
    gap(
        "interneto bėdų neturiu, tik dėl sąskaitos",
        "billing",
        "neigimas ir tikras tikslas",
        "neigimas užgožia „dėl sąskaitos“",
    ),
]


@pytest.mark.parametrize(("said", "purpose"), PURPOSES)
def test_the_engine_reads_the_purpose(said, purpose):
    """Variklis atpažįsta, dėl ko skambina"""
    from agent.perceive.nlu import classify_problem

    assert classify_problem(said) == purpose


# Not the engine's lane: no trigger fires, and the model (L2) reads the context. A test here
# fails the day a trigger starts to catch it — then move the row up.
FOR_THE_MODEL = [
    pytest.param("niekas nekrauna", id="niekas nekrauna"),
    pytest.param("noriu sužinoti kiek esu skolingas", id="kiek skolingas"),
    pytest.param("routeris mirksi raudonai", id="routeris mirksi"),
    pytest.param("norėčiau greitesnio plano", id="greitesnis planas"),
]


@pytest.mark.parametrize("said", FOR_THE_MODEL)
def test_what_the_engine_leaves_to_the_model(said):
    """Ką variklis palieka modeliui"""
    from agent.perceive.nlu import classify_problem

    assert classify_problem(said) is None


def _agent():
    from tests.calls import make_agent

    return make_agent("unknown")


class TestCatalog:
    def test_policy_declared_and_default(self):
        from agent.intents import problem_policy

        assert problem_policy("internet_down") == "solve"
        assert problem_policy("tv") == "solve"
        assert problem_policy("billing") == "register"
        assert problem_policy("ticket_status") == "answer"
        assert problem_policy("not_ours") == "not_ours"
        assert problem_policy("chat") == "chat"
        assert problem_policy("nezinomas_tipas") == "solve"  # default
        assert problem_policy(None) == "solve"

    def test_catalog_options_built_from_descriptions(self):
        from agent.intents import problem_catalog_options

        opts = problem_catalog_options()
        assert "internet_down" in opts and "nekrauna" in opts["internet_down"]
        assert "billing" in opts and "chat" in opts

    def test_boundary_phrases_exist(self):
        from agent.intents import problem_boundary_reply, problem_confirm_question

        assert "nepadėsiu" in problem_boundary_reply("not_ours")
        assert "internet" in problem_boundary_reply("chat")
        assert "?" in problem_confirm_question("internet_down")

    def test_l1_still_classifies_solvable_types(self):
        from agent.perceive.nlu import classify_problem

        assert classify_problem("neveikia internetas") == "internet_down"
        assert classify_problem("baisiai lėtas internetas") == "internet_slow"
        assert classify_problem("skambinu dėl sąskaitos") == "billing"

    def test_negated_problem_is_not_a_problem(self):
        """Live G2 (2026-09-02): 'interneto bėdų NETURIU, tik dėl sąskaitos'
        committed internet_down via the bare trigger."""
        from agent.perceive.nlu import classify_problem

        assert classify_problem("Ne, interneto bėdų neturiu, tik dėl sąskaitos") is None
        assert classify_problem("internetas veikia, bėdų nėra") is None


class TestPolitikaIngest:
    """not_ours/chat tipai NIEKADA netampa problem_type — vartai atsako
    riba, identifikacija neprasideda. Sąskaitos klausimas (D-11) — užklausa:
    identifikacija ir tiketas atsakingam žmogui, be diagnostikos."""

    def test_billing_is_a_request(self, db_connection):
        from tests.calls import hear

        agent = _agent()
        hear(agent, "Kodėl man tokia didelė sąskaita?")
        assert agent.state.intake.problem_type == "billing"
        assert agent.state.intake.boundary_problem is None

    def test_boundary_reply_states_competence(self, db_connection, monkeypatch):
        from agent.decide.rules.reply import scripted_words

        monkeypatch.setenv("CLASSIFIER", "on")
        agent = _agent()
        text = "Kiek kainuoja picos pristatymas?"
        # The legacy gate takes the intake's one-shot; the layer reads this turn's label.
        agent.state.intake.boundary_problem = "not_ours"
        agent.state.turn.perception = {
            "utterance": text,
            "problem": {"label": "not_ours", "confidence": 0.9},
        }
        reply = scripted_words(agent.state, agent.runtime, text)
        assert reply and "nepadėsiu" in reply
        assert agent.state.intake.problem_type is None and not agent.state.closing.case_closed

    def test_solvable_problem_still_flows(self, db_connection):
        from tests.calls import hear

        agent = _agent()
        hear(agent, "Labas, neveikia internetas")
        assert agent.state.intake.problem_type == "internet_down"


class TestGateGuessConfirm:
    """Patvirtinimo laiptai: „Ar gerai suprantu — …?" → „taip" komituoja ir
    pokalbis TĘSIASI tą patį turn'ą (vartai nebaigia pokalbio, kuris juda)."""

    def test_no_keeps_gate_open(self, db_connection):
        from agent.decide.rules.reply import scripted_words

        agent = _agent()
        agent.state.intake.problem_guess = "internet_down"
        scripted_words(agent.state, agent.runtime, "Ne, ne dėl to skambinu")
        assert agent.state.intake.problem_type is None
        assert not agent.state.closing.case_closed
        assert agent.state.intake.problem_guess is None  # spėjimas nunaudotas, kopėčios tęsiasi


class TestGateL2:
    """L2 LLM spėjimas iš konteksto (klasifikatorius mock'intas)."""

    def _gate(self, agent, text):
        from agent.decide.rules.reply import scripted_words

        return scripted_words(agent.state, agent.runtime, text)

    def test_high_confidence_commits_implicitly(self, db_connection, monkeypatch):
        from agent.perceive import nlu

        monkeypatch.setenv("CLASSIFIER", "on")
        monkeypatch.setattr(
            nlu, "classify_problem_llm", lambda t, model=None: ("internet_down", 0.9)
        )
        agent = _agent()
        self._gate(agent, "Niekas man nekrauna nuo pat ryto")
        assert agent.state.intake.problem_type == "internet_down"
        assert not agent.state.closing.case_closed

    def test_medium_confidence_asks_confirmation(self, db_connection, monkeypatch):
        from agent.perceive import nlu

        monkeypatch.setenv("CLASSIFIER", "on")
        monkeypatch.setattr(
            nlu, "classify_problem_llm", lambda t, model=None: ("internet_down", 0.6)
        )
        agent = _agent()
        reply = self._gate(agent, "Kažkas namuose ne taip")
        assert agent.state.intake.problem_type is None
        assert agent.state.intake.problem_guess == "internet_down"
        assert reply and "Ar gerai suprantu" in reply

    def test_boundary_type_from_context(self, db_connection, monkeypatch):
        from agent.perceive import nlu

        monkeypatch.setenv("CLASSIFIER", "on")
        monkeypatch.setattr(nlu, "classify_problem_llm", lambda t, model=None: ("not_ours", 0.8))
        agent = _agent()
        reply = self._gate(agent, "Man šiukšlių neišveža jau savaitę")
        assert agent.state.intake.problem_type is None
        assert reply and "nepadėsiu" in reply
        assert not agent.state.closing.case_closed

    def test_unclear_falls_to_ladder(self, db_connection, monkeypatch):
        from agent.perceive import nlu

        monkeypatch.setenv("CLASSIFIER", "on")
        monkeypatch.setattr(nlu, "classify_problem_llm", lambda t, model=None: (None, 0.0))
        agent = _agent()
        reply = self._gate(agent, "Mendulija kadulija")
        assert agent.state.intake.problem_type is None
        assert reply is not None or agent.state.turn.directives.ident is not None


class TestLabelOutsideTheCatalog:
    """T11: a label the catalog (intents.yaml) does not know is the model's own — never taken as
    the problem; the ladder asks again, and a real problem the turn after is taken."""

    def _gate(self, agent, text):
        from agent.decide.rules.reply import scripted_words

        return scripted_words(agent.state, agent.runtime, text)

    def test_classifier_label_outside_the_catalog_is_asked_again(self, db_connection, monkeypatch):
        from agent.perceive import nlu

        monkeypatch.setenv("CLASSIFIER", "on")
        monkeypatch.setattr(
            nlu, "classify_problem_llm", lambda t, model=None: ("router_on_fire", 0.95)
        )
        agent = _agent()
        reply = self._gate(agent, "Mendulija kadulija")
        assert agent.state.intake.problem_type is None
        assert agent.state.intake.problem_guess is None
        assert reply is not None or agent.state.turn.directives.ident is not None
        monkeypatch.setattr(
            nlu, "classify_problem_llm", lambda t, model=None: ("internet_down", 0.9)
        )
        self._gate(agent, "Niekas man nekrauna nuo pat ryto")
        assert agent.state.intake.problem_type == "internet_down"

    def test_perception_label_outside_the_catalog_is_asked_again(self, db_connection, monkeypatch):
        from agent.perceive import nlu

        monkeypatch.setenv("CLASSIFIER", "on")
        monkeypatch.setattr(nlu, "classify_problem_llm", lambda t, model=None: (None, 0.0))
        agent = _agent()
        text = "Kažkas namuose ne taip kaip turėtų"
        agent.state.turn.perception = {
            "utterance": text,
            "problem": {"label": "router_on_fire", "confidence": 0.95},
        }
        self._gate(agent, text)
        assert agent.state.intake.problem_type is None

    def test_understand_drops_a_label_outside_the_catalog(self, monkeypatch):
        from agent.perceive import understand

        for label, kept in (("router_on_fire", None), ("internet_down", "internet_down")):
            reply = {"type": "answer", "facts": {}, "problem": {"label": label, "confidence": 0.9}}
            monkeypatch.setattr(
                "src.services.llm.client.llm_json_completion", lambda *a, _r=reply, **k: _r
            )
            read = understand.understand("Kažkas neveikia", anchor="", needs="", ledger_summary="")
            assert read is not None and read["problem"]["label"] == kept


class TestAccumulatedContext:
    """Sukaupto konteksto principas (Andrius 2026-09-02: „kai informacija
    pasipildo, ateina supratimas") — VAD sukarpyta mintis klasifikuojama iš
    replikų uodegos, ne vienos frazės."""

    def test_l2_reads_the_joined_tail(self, db_connection, monkeypatch):
        from agent.decide.rules.reply import scripted_words
        from agent.perceive import nlu

        got: list = []

        def _fake(text, model=None):
            got.append(text)
            return ("internet_down", 0.9)

        monkeypatch.setenv("CLASSIFIER", "on")
        monkeypatch.setattr(nlu, "classify_problem_llm", _fake)
        agent = _agent()
        agent.state.intake.heard_utterances.extend(["Labai diena.", "Ora šiandien kažkoks netoks."])
        # No fragment names the problem by a trigger (one that did would be taken at intake).
        agent.state.intake.heard_utterances.append("gal dėl to man niekas nebeatsidaro?")
        scripted_words(agent.state, agent.runtime, "gal dėl to man niekas nebeatsidaro?")
        assert got and "netoks" in got[0] and "nebeatsidaro" in got[0]
        assert agent.state.intake.problem_type == "internet_down"


class TestPendingFallback:
    """2026-09-03 (eval S6 flake): the pack's first question may go out from
    the STEP HINT before the drive's ask bookkeeping — with no pending key the
    deterministic answer read was skipped and the fact lived or died on the
    LLM pass. Now the NEXT MISSING evidence key stands in; its conservative
    marks still must hit."""

    def test_answer_lands_without_pending_key(self, db_connection, monkeypatch):
        from types import SimpleNamespace as NS
        from unittest.mock import patch

        from agent.perceive.evidence import ingest_client_evidence

        from tests.calls import make_agent

        agent = make_agent("+37060020112")
        agent.state.identity.customer_id = "CUST112"
        agent.state.intake.problem_type = "internet_down"
        # Wave 3: the fault in play is the Case's, and the reading layer takes its
        # vocabulary from that card. Wave 4a: the scope question moved to the card it serves
        # (the line carries traffic and the caller still has nothing).
        agent.state.case.fault = "healthy_to_router"
        assert agent.state.diagnosis.pending_evidence_key is None  # no ask yet
        canned = NS(
            type="answer",
            facts={},
            supratau="x",
            pasitikejimas=1.0,
            atsakymo_kokybe="pilnas",
        )
        with patch("agent.perceive.understand.understand", return_value=canned):
            ingest_client_evidence(agent.state, agent.runtime, "Telefone")
        # 2026-11-05: the device is the client-side card's first question now.
        assert agent.state.diagnosis.evidence["fail_device"]["value"] == "phone"

    def test_unrelated_utterance_commits_nothing(self, db_connection):
        from unittest.mock import patch

        from agent.perceive.evidence import ingest_client_evidence

        from tests.calls import make_agent

        agent = make_agent("+37060020112")
        agent.state.identity.customer_id = "CUST112"
        agent.state.intake.problem_type = "internet_down"
        with patch("agent.perceive.understand.understand", return_value=None):
            ingest_client_evidence(agent.state, agent.runtime, "O kiek visa tai kainuos?")
        assert agent.state.diagnosis.evidence.get("fail_scope") is None


class TestUnclearFaultTicket:
    def test_ticket_need_without_verdict_is_honest(self, db_connection):
        from agent.decide.rules.ticket import ticket_need

        agent = _agent()
        agent.state.intake.problem_type = "tv"
        assert "neaiškus" in ticket_need(agent.state, agent.runtime)

    def test_the_ticket_reason_is_the_cards(self, db_connection):
        """Wave 3: the reason comes from the fault the Case settled on, worded by its card —
        a damaged cable used to announce itself as "gedimo tipas neaiškus".

        Wave 4a: the card's wording describes the state AFTER its fix ran, so it is used once
        something WAS tried (`spent`).
        """
        from agent.decide.rules.ticket import ticket_need

        agent = _agent()
        agent.state.case.fault = "no_mac_observed"
        agent.state.case.spent.append("no_mac_observed")
        assert "maršrutizatorius" in ticket_need(agent.state, agent.runtime)

        agent.state.case.fault = "crc_errors"
        agent.state.case.spent.append("crc_errors")
        assert "laid" in ticket_need(agent.state, agent.runtime)

    def test_a_fix_that_never_ran_is_not_described_as_done(self, db_connection):
        """Live 2026-09-23: "routeris perkrautas, bet ryšys neatsistatė" went out on a call
        where nobody was ever asked to reboot anything."""
        from agent.decide.rules.ticket import ticket_need

        agent = _agent()
        agent.state.case.fault = "router_hung"

        need = ticket_need(agent.state, agent.runtime)

        assert "perkraut" not in need
        assert "įtariama" in need and "nepavyko" in need


class TestCompetenceSurface:
    def test_greeting_discloses_ai_and_scope(self, db_connection):
        from agent.config import AgentConfig

        g = AgentConfig().greeting_message
        assert "dirbtinio intelekto" in g
        assert "televizijos" in g


class TestNoPathTicket:
    """Kelio-nėra taisyklė (Andrius 2026-09-03): in-scope problema +
    identifikuotas klientas + nėra pack'o → sąžiningas „neaiškaus gedimo"
    tiketas, ne svetimo domeno improvizacija (gyvai: TV skambutis buvo
    vedamas per interneto WiFi klausimus)."""

    def test_problem_has_a_card(self):
        """v3 stage 3: a card for the reported problem (its `symptom`) is the path."""
        from agent.execute.diagnosis import _has_cards

        assert _has_cards("internet_down") is True
        assert _has_cards("tv") is False
        assert _has_cards("internet_slow") is False
        assert _has_cards(None) is False

    def test_tv_goes_to_unclear_ticket_not_internet_pack(self, db_connection):
        from agent.execute.diagnosis import ensure_diagnosed

        agent = _agent()
        agent.state.identity.customer_id = "CUST009"
        agent.state.intake.problem_type = "tv"
        assert ensure_diagnosed(agent.state, agent.runtime) is True
        # v3 3c: the Case's unclear_fault card, not v1's procedure
        assert agent.state.case.fault == "unclear_fault"
        assert agent.state.diagnosis.verdicts["network"]["reason"] == "unclear_fault"
        assert agent.state.ticket.stage == "phone"  # dialogue began deterministically
        from agent.decide.rules.ticket import ticket_need

        assert "neaiškus" in ticket_need(agent.state, agent.runtime)

    def test_internet_down_still_diagnoses(self, db_connection):
        from agent.execute.diagnosis import ensure_diagnosed

        agent = _agent()
        agent.state.identity.customer_id = "CUST009"
        agent.state.intake.problem_type = "internet_down"
        ensure_diagnosed(agent.state, agent.runtime)
        assert agent.state.case.fault != "unclear_fault"


class TestGateMaxTurns:
    def test_knob_controls_the_close(self, db_connection, monkeypatch):
        from agent.decide.rules.reply import scripted_words

        monkeypatch.setenv("GATE_MAX_TURNS", "2")
        monkeypatch.setenv("NARRATOR_QUESTIONS", "off")
        agent = _agent()
        r1 = scripted_words(agent.state, agent.runtime, "Mendulija kadulija")
        assert not agent.state.closing.case_closed and r1
        r2 = scripted_words(agent.state, agent.runtime, "Kadulija mendulija")
        assert agent.state.closing.case_closed and "skambinkite" in r2
        assert agent.state.ticket.ticket_id is None  # no customer -> no ticket, ever


class TestRepeatedTokenNoise:
    def test_whisper_loop_is_noise(self):
        from src.adapters.asr.lt_text import is_asr_noise

        assert is_asr_noise("Žemės gatvės gatvės gatvės") is True
        assert is_asr_noise("Žemės gatvės gatvės gatvės interneto lizdą.") is True

    def test_real_speech_is_not(self):
        from src.adapters.asr.lt_text import is_asr_noise

        assert is_asr_noise("Ne ne ne, palaukit!") is False  # short refusal exempt
        assert is_asr_noise("Labai labai gerai") is False  # only 2 in a row
        assert is_asr_noise("Radau routerį prie lango") is False


# --- from test_live_calls_m6.py ---


class TestServiceNamedTogether:
    """D — „tvarkykit" matched the TV trigger; „internetas, televizija" became a TV fault."""

    def test_tvarkykit_is_not_tv(self):
        from agent.perceive.nlu import classify_problem

        assert (
            classify_problem("Labą dieną, neveikia internetas. Nežinau, tvarkykit jūs")
            == "internet_down"
        )

    def test_internet_and_tv_together_is_the_internet(self):
        from agent.perceive.nlu import classify_problem

        assert (
            classify_problem("Labas, neveikia internetas, televizija, niekas neveikia")
            == "internet_down"
        )

    def test_tv_alone_is_still_tv(self):
        from agent.perceive.nlu import classify_problem

        assert classify_problem("televizorius neveikia") == "tv"
        assert classify_problem("neberodo tv, kanalai dingo") == "tv"
