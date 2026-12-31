"""
Knowledge schema — pydantic models for every file in `agent/knowledge/` plus the
cross-reference checks a model alone cannot express (services, ticket types and
phrase keys exist; vocabulary names are lists).

`validate_knowledge()` reads the files, validates them and raises one
KnowledgeError listing every problem as `file: path: message`. It changes no
behaviour: the runtime loaders still read the files themselves.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    StrictFloat,
    StrictInt,
    ValidationError,
    model_validator,
)

AGENT_DIR = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = AGENT_DIR / "knowledge"

# Detectors implemented in code (perceive.detectors.DETECTORS); detectors.yaml may add
# LLM-only ones.
CODE_DETECTORS = frozenset(
    {"yes_no", "restored", "reboot_check", "scope", "conn", "port", "lights", "have_device"}
)


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --- Catalog and other knowledge files ------------------------------------------


class Intent(_Model):
    # The service the complaint is about (knowledge/services.yaml); None for non-service
    # intents (billing, chat…).
    service: str | None = None
    description: str | None = None  # for the LLM classifier
    examples_key: str | None = None  # locale examples file/section, one phrasing per line
    policy: Literal["solve", "register", "answer", "not_ours", "chat"] = "solve"
    # register: the ticket type the request becomes (knowledge/ticket_types.yaml, M6 step 4)
    ticket_type: str | None = None
    confirm_question_key: str | None = None
    boundary_reply_key: str | None = None
    triggers_vocab: str | None = None  # a vocabulary list name
    # The problem said back when it is taken (D-26, „Supratau — …").
    said_back_key: str | None = None
    # The type taken when the caller names only the service („Kas neveikia — …?", T28).
    service_default: bool = False


class IntentsCatalog(_Model):
    intents: dict[str, Intent]


# Who acts on a registration: a technician on site, the network team, a colleague who reviews the
# call and phones back, or the department the question belongs to.
RegistrationGroup = Literal["meistras", "tinklas", "perziura", "skyrius"]


class TicketType(_Model):
    group: RegistrationGroup
    department: str
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    append_only: bool = False


class TicketTypes(_Model):
    ticket_types: dict[str, TicketType]
    # Which verdict becomes which ticket, where the generic `fault_technician` is not enough:
    # a dead router is an EQUIPMENT REPLACEMENT, and the technician has to know before
    # loading the van (Andrius, 2026-09-30).
    by_verdict: dict[str, str] = {}


class RegistrationReason(_Model):
    """One reason of `registracija.yaml`: why the engine registers and who gets it."""

    kada: str
    sutikimas: Literal["taip", "ne"]
    tiketui: str
    grupe: RegistrationGroup
    tipas: str
    # Review reasons only: the phrase key the caller hears (null = nobody is there to hear it)
    # and what the colleague asks when no card question is left unanswered.
    klientui: str | None = None
    paklausti: str | None = None


class RegistrationReasons(_Model):
    priezastys: dict[str, RegistrationReason]


class ServiceSpec(_Model):
    technologies: list[str]


class Dependency(_Model):
    service: str
    technology: str
    depends_on: str


class Services(_Model):
    services: dict[str, ServiceSpec]
    dependencies: list[Dependency] = []


class Detectors(_Model):
    detectors: dict[str, dict[str, str]]


class FaqEntry(_Model):
    topic: str
    keywords_vocab: str
    answer_key: str
    # The news whose own facts answer this question once it has been delivered. Without it
    # the agent denied a debt figure it had just read out (live 2026-09-23).
    answer_from_news: str | None = None
    # A keyword the caller applies to themselves is not a question about the topic.
    skip_self_description: bool = False


class Faq(_Model):
    faq: list[FaqEntry]


class InformEntry(_Model):
    template_key: str
    fallback_key: str | None = None
    # What to say when the caller asks about this news AFTER hearing it — rendered from the
    # same facts, so the answer can never contradict what was just delivered.
    asked_again_key: str | None = None
    # The figures of a debt, said only when the caller asks for them.
    amount_key: str | None = None
    last_payment_key: str | None = None
    # „Kada sutvarkysit?", „Atsiųskit meistrą" after the news; `_unknown_key` when a fact the
    # answer needs (the deadline) is missing.
    when_key: str | None = None
    when_unknown_key: str | None = None
    technician_key: str | None = None
    technician_unknown_key: str | None = None
    # The system's facts for the responsible person's ticket (a disputed debt).
    ticket_key: str | None = None
    clarity_requirements: list[
        Literal[
            "what_is_wrong", "what_to_do", "what_is_being_done", "when_restored", "how_notified"
        ]
    ] = []


class Inform(RootModel[dict[str, InformEntry]]):
    pass


class IdentificationPolicy(_Model):
    offer_phone_address: bool = True
    require_apartment: bool = True
    ask_caller: bool = True
    # Names of `identification.questions.<name>` phrases.
    extra_questions: list[str] = []


class Identification(_Model):
    identification: IdentificationPolicy


class VerdictFlags(_Model):
    unresolved_after_fix: bool = False
    line_fault: bool = False
    device_visible: bool = True
    healthy_up_to_router: bool = False
    inform: Literal["debt", "outage", "network", "service", "ticket"] | None = None
    auto_ticket: bool = False


class Verdicts(RootModel[dict[str, VerdictFlags]]):
    pass


class Limit(_Model):
    value: StrictInt | StrictFloat
    env: str | None = None  # an environment variable that wins when set


class Limits(RootModel[dict[str, StrictInt | StrictFloat | Limit]]):
    def entries(self) -> dict[str, Limit]:
        return {k: v if isinstance(v, Limit) else Limit(value=v) for k, v in self.root.items()}


# --- Signals -> facts (wave 3) ----------------------------------------------------


class Threshold(_Model):
    """A numeric signal read against a limit from limits.yaml."""

    limit: str
    then: str
    otherwise: str = Field(alias="else")


class SignalMap(_Model):
    """How ONE telemetry signal becomes a fact. Exactly one reading is declared:
    `map` (value -> value, with `*` and `null`), `present` (did we see anything at all),
    `above` (a numeric limit) or `derive` (a named reader in agent/facts.py, for the two
    readings that compare signals with each other)."""

    signal: str | None = None
    map: dict[str, str] | None = None
    present: bool = False
    above: Threshold | None = None
    derive: str | None = None
    values: list[str] = []  # required for `derive`: what the reader can return

    def value_set(self) -> frozenset[str]:
        """Every value this fact can take — what a card condition is checked against."""
        if self.values:
            return frozenset(self.values)
        if self.map:
            return frozenset(self.map.values())
        if self.present:
            return frozenset({"yes", "no"})
        if self.above:
            return frozenset({self.above.then, self.above.otherwise, "unknown"})
        return frozenset()

    @model_validator(mode="after")
    def _one_reading(self) -> SignalMap:
        if self.derive and not self.values:
            raise ValueError("a derived fact must declare its `values`")
        readings = [bool(self.map), self.present, bool(self.above), bool(self.derive)]
        if sum(readings) != 1:
            raise ValueError("declare exactly one of: map, present, above, derive")
        if not self.derive and not self.signal:
            raise ValueError("a signal name is required unless the fact is derived")
        return self


class Signals(_Model):
    # The tool whose observation carries these signals: how the engine knows it can LOOK
    # instead of asking the caller.
    probe: str | None = None
    facts: dict[str, SignalMap]


# --- Fault cards v2 and modules (wave 3) ------------------------------------------


# A condition on ONE fact: `traffic=none` / `device_registered!=foreign`; `fail_scope=any` holds
# once the fact is known, whatever its value.
ANY_VALUE = "any"
CONDITION_RE = re.compile(r"^(?P<fact>[a-z][a-z0-9_]*)(?P<op>!?=)(?P<value>[a-z0-9_]+)$")


class Condition(_Model):
    """A card's claim about one fact, parsed from `fact=value` / `fact!=value`."""

    fact: str
    value: str
    negated: bool = False

    @classmethod
    def parse(cls, text: str) -> Condition:
        match = CONDITION_RE.match(str(text).strip())
        if not match:
            raise ValueError(f"condition {text!r} is not fact=value or fact!=value")
        return cls(fact=match["fact"], value=match["value"], negated=match["op"] == "!=")

    def holds(self, facts: dict[str, str]) -> bool | None:
        """True / False, or None when the fact is not known yet — "we have not asked"
        must never read as "it is not so"."""
        known = facts.get(self.fact)
        if known is None:
            return None
        if self.value == ANY_VALUE:
            return not self.negated
        return (known != self.value) if self.negated else (known == self.value)

    def __str__(self) -> str:
        return f"{self.fact}{'!=' if self.negated else '='}{self.value}"


def _conditions(values: Any) -> list[Condition]:
    return [Condition.parse(v) for v in (values or [])]


class Candidacy(_Model):
    """When a card is a candidate: every `all` condition and at least one `any`."""

    all: list[str] = []
    any: list[str] = []

    def parsed(self) -> tuple[list[Condition], list[Condition]]:
        return _conditions(self.all), _conditions(self.any)


class Need(_Model):
    """A fact the card still needs, and HOW to get it (P-2): a probe if one exists, a
    question otherwise — the engine chooses, the card only declares what is possible."""

    probe: str | None = None  # tool name
    ask: str | None = None  # phrase key for the question
    values: dict[str, str] = {}  # value -> "confirms" | "rules_out" | "hands_to=<fault>"
    # value -> the locale vocabulary list that recognises it in the caller's words. This is
    # what reads "tik viename" as `fail_scope=one` with no model call at all.
    answers: dict[str, str] = {}
    # What to say when the caller answers a bare "ne": it could mean either reading, so the
    # engine clarifies instead of acting (it used to live in the evidence drive).
    clarify: str | None = None
    # Values that FLIP the story when the caller volunteers them out of turn ("rozetė
    # neveikia" while we asked about the lights): parked for one confirm question rather than
    # accepted silently.
    confirm_values: list[str] = []
    # Conditions on other facts that must hold before this one is worth asking. Asking about
    # the cable type before we know it is a computer makes the agent sound like a form.
    when: list[str] = []
    # Half a sentence on why we are asking. A caller who knows why answers better — and
    # follows the instruction that comes next.
    why: str | None = None
    # The SECOND wording, for a caller whose answer was about something else. Asking the
    # identical question again is what made the agent sound like a machine (live 2026-09-23:
    # the same question four turns running), so the card says it differently — usually with
    # an example of how to check.
    again: str | None = None
    # What to carry on with when the caller cannot or will not tell us. A hung router is
    # rebooted anyway (that is its primary fix); a line that carries traffic is assumed to be
    # failing at one device. The engine says the assumption out loud and writes it on the
    # ticket — it never pretends the caller answered (Andrius, 2026-09-23).
    assume: str | None = None
    # Never asked — used only when the caller says it themselves. "Esu prie routerio, lemputės
    # dega" confirms a hung router on the spot, but nobody would ask about the lights before
    # the reboot: for this fault the reboot is the first move.
    volunteered: bool = False
    # Read from ANY utterance, not only the answer to its own question: „telefone neveikia"
    # names the failing device whatever was asked (live 2026-11-05).
    heard_anytime: bool = False
    # There is no going on without it: instead of a third wording or a silent assumption, the
    # caller is told WHY it is needed and what happens if we do not know.
    critical: bool = False
    # The reader (perceive/detectors.detect_<reader>) for the answer to THIS question, when a
    # word list cannot read it: a bare „taip" answers „O kitame įrenginyje veikia?" (K10) but
    # means nothing heard in passing. `answers` still read the fact out of turn.
    reader: str | None = None
    # value -> a vocabulary list: out of turn the value is taken only from a clause that has one
    # of these words. „Neturiu kito laido" says nothing about other devices.
    passing_with: dict[str, str] = {}
    # The card's own question goes before a module that produces the same fact: K10 is asked
    # in the card's words right after the device; `other_devices` asks it later only if the
    # caller could not tell.
    prefer_ask: bool = False
    # Values that close the question but tell nothing („nežinau" → `unsure`): a later word
    # replaces them, and a step that asks for this fact asks again.
    tells_nothing: list[str] = []

    @model_validator(mode="after")
    def _reachable(self) -> Need:
        if not self.probe and not self.ask and not self.volunteered:
            raise ValueError(
                "a need must be reachable: declare `probe`, `ask`, or `volunteered: true`"
            )
        if self.critical and self.assume:
            raise ValueError("critical and assume contradict: either we can go on, or we cannot")
        if self.volunteered and (self.ask or self.again or self.assume):
            raise ValueError("a volunteered need is never asked, so it has no wording to assume")
        for value, meaning in self.values.items():
            if meaning not in ("confirms", "rules_out") and not meaning.startswith("hands_to="):
                raise ValueError(
                    f"values.{value}: expected confirms / rules_out / hands_to=<fault>"
                )
        for value in self.tells_nothing:
            if value not in self.values:
                raise ValueError(f"tells_nothing: {value!r} is not one of {sorted(self.values)}")
        if self.prefer_ask and not self.ask:
            raise ValueError("prefer_ask needs the card's own question (`ask`)")
        if self.assume is not None and self.assume not in self.values:
            raise ValueError(f"assume: {self.assume!r} is not one of {sorted(self.values)}")
        return self


class ModuleCall(_Model):
    """One step of a solution: a module with its arguments, and what to do when the
    verification it produces says it did not work."""

    module: str
    args: dict[str, Any] = {}
    on_fail: ModuleCall | None = None
    # Facts that mean this step is ALREADY achieved, so it is skipped rather than asked for
    # ("esu prie routerio" answers "ar galite prieiti?"). The order of a fix is not loosened by
    # this — a procedure has an order (Andrius, 2026-09-23: "sprendimui reikia tikslaus
    # algoritmo, analizei — ne") — only what is already true is passed over.
    done_when: list[str] = []
    # Faktai, dėl kurių šis žingsnis NETAIKOMAS — pakanka BET KURIO (ARBA), skirtingai nei
    # `done_when` (IR). „Nėra kompiuterio" turi praleisti visus tilto žingsnius bet kurioje
    # vietoje, ne tik prie pasiūlymo (7d banga, gyvai 2026-10-02).
    skip_when: list[str] = []
    # Gilesnės žinios, kurių šiam žingsniui gali prireikti: „tplink lemputės", „wan dhcp".
    # Kortelė sprendžia gedimą, o žinių bazė ją PAPILDO — Andrius (2026-09-24): „jei jam reikia
    # gilesnių žinių apie routerio lemputes ar jungtis, jas gauna". Paieška čia vyksta AGENTO
    # poreikiu, ne kliento sakiniu, ir tai išmatuota: poreikiu hit@1 90 %, sakiniu 54 %.
    # Startinis validatorius tikrina, kad poreikis ką nors randa — pažadas be atsakymo neleidžiamas.
    knowledge_need: str | None = None
    # v3 stage 4: this step applies ONLY when every condition holds (IR). „Įkiškite maitinimą"
    # makes sense only when the caller said the lead was out.
    run_when: list[str] = []
    # v3 stage 4: this step is a FIX CHECK — the line coming back here means the fault is
    # SOLVED, and this phrase says why it happened („routeris buvo be maitinimo"). When it does
    # not come back, the card simply goes on (the check never spends the card).
    fixes: str | None = None


class Ladder(_Model):
    """A reusable run of steps (`knowledge/v2/ladders/`): the Wi-Fi checks are the same for
    a phone and a computer, so a card names the ladder and its device instead of repeating
    them. `{device}` in an argument is filled from the card's `args`."""

    ladder: str
    params: list[str] = []
    steps: list[ModuleCall] = []


def _fill(value: Any, args: dict[str, Any]) -> Any:
    if isinstance(value, str):
        return value.format(**args) if "{" in value else value
    if isinstance(value, list):
        return [_fill(v, args) for v in value]
    if isinstance(value, dict):
        return {k: _fill(v, args) for k, v in value.items()}
    return value


def expand_ladders(steps: list[Any]) -> list[Any]:
    """`{ladder: wifi, args: {device: phone}}` -> the ladder's own steps for that device."""
    from . import ladders

    out: list[Any] = []
    for raw in steps:
        if not (isinstance(raw, dict) and "ladder" in raw):
            out.append(raw)
            continue
        found = ladders.get().get(str(raw["ladder"]))
        if found is None:
            raise ValueError(f"unknown ladder '{raw['ladder']}'")
        args = dict(raw.get("args") or {})
        missing = [p for p in found.params if p not in args]
        if missing:
            raise ValueError(f"ladder '{found.ladder}' needs {missing}")
        for step in found.steps:
            out.append(_fill(step.model_dump(exclude_defaults=True), args))
    return out


class Solution(_Model):
    """What to DO once the card is confirmed — or which card takes over instead."""

    when: list[str] = []
    steps: list[ModuleCall] = []
    hands_to: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _ladders(cls, data: Any) -> Any:
        if isinstance(data, dict) and isinstance(data.get("steps"), list):
            return {**data, "steps": expand_ladders(data["steps"])}
        return data

    @model_validator(mode="after")
    def _does_something(self) -> Solution:
        if bool(self.steps) == bool(self.hands_to):
            raise ValueError("a solution either runs steps or hands over, not both/neither")
        return self


class TicketLine(_Model):
    """One ticket sentence (a phrase key) that is true when all its facts hold."""

    when: list[str] = []
    say: str


class Escalation(_Model):
    # Why the technician is needed. Optional: some faults escalate with the generic
    # reason, exactly as their v1 packs did.
    need: str | None = None
    note: str | None = None  # what the ticket must say
    # Modules that must have been RUN (or proved impossible) before a technician is sent: a
    # technician must not arrive to power-cycle a router the phone could have power-cycled
    # (Andrius, 2026-09-23). When one is missing and still possible, the engine does it first;
    # when it cannot be done, the ticket says so.
    only_after: list[str] = []
    # OFFERS made once before the technician is registered, however the registration came
    # about — the caller asked, or the card ran out. Not a precondition: the ticket goes in
    # either way. A dead router is replaced by a technician, but the caller can have the
    # internet on a computer until then (Andrius, 2026-11-24: „nebepasiūlė pajungti interneto
    # tiesiai per kabelį").
    offer_before: list[str] = []
    # What the technician should check, as phrase keys — a ticket is a task, not „call them
    # back and find out" (Andrius, 2026-11-05).
    checks: list[str] = []
    # The CAUSE the checks support, for the ticket's first line: the first line whose facts
    # all hold. A technician reads „sugedęs routeris", not „linijoje nematoma jokio įrenginio"
    # (Andrius, 2026-11-24: „iš kur suprasti, kad gedimas dėl routerio").
    cause: list[TicketLine] = []
    # WHY we think so — every line whose facts hold, in order (lights off, power in, the
    # computer works straight on the line).
    because: list[TicketLine] = []


class ParamSpec(_Model):
    """One module parameter: required, a closed set of values, or a default."""

    required: bool = False
    values: list[str] = []
    default: Any = None


class AnsweredWhen(_Model):
    """Kada šio modulio klausimo nebereikia — faktas, kuris JAU atsako, ir ką tai reiškia.

    Kortelės `done_when` sąlygos jungiamos IR, tad „praleisk, jei atsisakė ARBA jei nėra ko
    jungti" joje neišreiškiama. Čia pasakoma kitaip: nėra kompiuterio -> pasiūlymas atsakytas
    „ne", ir visi tilto žingsniai praleidžiami savo esamu `done_when: [bridge_agreed=no]`.
    Gyvai 2026-10-01: klientas tris kartus pasakė, kad kompiuterio neturi, o tiltas vis tiek
    buvo vykdomas.
    """

    when: str  # fact=value, kuris jau atsako į šį klausimą
    set: str  # fact=value, kurį tai nustato


class ModuleSpec(_Model):
    """A reusable instruction (P-8 §3): what it does, what it needs to know, and which
    facts it can establish. The words come from the equipment catalogue, so the same
    module speaks differently for a TP-Link router and a TV box."""

    module: str
    # inform — the engine's conclusion is said and the call goes on to its end, nothing to do
    kind: Literal["ask", "instruct", "action", "verify", "escalate", "inform"]
    params: dict[str, ParamSpec] = {}
    goal: str
    text: str | None = None  # equipment:… / device:… / procedure:… reference
    tool: str | None = None  # an engine action's tool (kind: action)
    probe: str | None = None  # the tool that verifies (kind: verify)
    produces: list[str] = []  # facts this module can establish
    # The facts doing this fix changes (an instruct step): the caller's new value for one of
    # them means the fix took, and the check after it runs although its `run_when` reads that
    # fact (#154). A `run_when` on any other fact stopping to hold still means „no longer applies".
    changes: list[str] = []
    # A module that asks carries its own question and its own reader, so the generic
    # policies (can you reach it, is it back) work for any device and any fault.
    ask: str | None = None  # phrase key for a question
    # The question when the card step before it did not run: it opens the topic itself, so it
    # carries the context the step before would have given (T39: the bridge consent with the
    # conclusion when „Ar turite kompiuterį?" was not asked — the computer was known).
    ask_first: str | None = None
    # The question asks for an action first („Pabandykite … Ar užsidega?"): „gerai" agrees to do
    # it and says nothing about the result.
    acts_first: bool = False
    announce: str | None = None  # phrase key for what the agent SAYS while the engine acts
    detector: str | None = None  # a reader in perceive/detectors.py
    answers: dict[str, str] = {}  # the detector's label -> "fact=value"
    # The SAME news under another key. The reading layer has its own vocabulary from v1
    # ("esu prie routerio" lands as `device_present=found`), and without this the engine asked
    # "ar galite prieiti?" right after the caller said they were standing at it (live
    # 2026-09-23). Shape: {other_key: {other_value: this_module's_fact_value}}.
    also: dict[str, dict[str, str]] = {}
    # Does this question CONFIRM OR RULE OUT the hypothesis? Andrius (2026-09-30):
    # *"žingsniai, kurių negalima praleisti — tie, kurie patvirtina hipotezę. Routerio gedimui
    # nustatyti reikia lempučių ir ar elektra pasiekia įrenginį."* Such a question is never
    # passed over, not even when the caller has walked ahead; "can you reach it" is not one
    # of them — somebody who just unplugged the router can obviously reach it.
    confirms: bool = False
    # Words that mean THE CALLER SAYS THEY DID THIS step, even if the engine has not asked
    # for it yet. A caller who walks ahead ("išjungiau iš elektros ir persikrauna" while we
    # are still asking whether they can reach the router) must not be told to do what they
    # have already done (live 2026-09-29/30). Names a vocabulary list, so the words are a
    # technician's business, not the engine's.
    reported: str | None = None
    # „Jau perkroviau" said before the step was asked for: the words (a vocabulary list), what the
    # line shows after a real one („fact=value") and what is said when it does not (a phrase key).
    claimed: str | None = None
    witness: str | None = None
    unseen: str | None = None
    # The question a caller answers by doing this step before it was asked („fact=value"): the
    # computer they plugged into the line on their own is the consent to plug it in.
    done_means: str | None = None
    # A question asked only where the equipment catalogue words it for this device (the
    # system question is the phone's and the computer's; the readiness question is the
    # generic device's): elsewhere the step is skipped, not asked in generic words.
    worded_only: bool = False
    # Words that report THIS step done once it is out („Matau", „Paspaudžiau"): a vocabulary
    # list, read only for the step being asked and never as a walk ahead — the small steps of
    # one ladder share them (K12). „Nematau" is not „matau".
    done_words: str | None = None
    # DEMO ONLY: the tool that makes the seeded database reflect what the caller just did
    # physically, and the environment flag that allows it. Off in production, where the
    # line changes by itself.
    simulate: str | None = None
    simulate_env: str | None = None
    # Klausimas, į kurį atsakymas jau žinomas iš kito fakto (žr. `AnsweredWhen`).
    answered_when: list[AnsweredWhen] = []
    # What the LINE must show before an action runs („fact=value"), and what to say when it
    # does not (N3, live 2026-10-09: „Matau linijoje naują įrenginį — pririšiu" with no device
    # on the line — the caller's „done" was a misread question).
    requires: list[str] = []
    unmet: str | None = None  # phrase key


class FaultCard(_Model):
    """One fault, as a technician can edit it (wave 3): when it is a candidate, what
    would settle it, how it is fixed, and what happens when it is not."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    fault: str
    service: str
    symptom: str | None = None
    explain: dict[str, str] = {}
    # Facts to TELL when this card's finding is announced, beyond the conditions it matched
    # on. The honest-ending card matches on nothing, so without this it said only "gedimo
    # tipas neaiškus" — the caller never heard that the line up to their flat is fine (live
    # 2026-09-23).
    explain_facts: list[str] = []
    # A fallback card is taken ONLY when no other card fits, so an honest "we cannot tell
    # over the phone" can never compete with a real diagnosis.
    fallback: bool = False
    # NEWS, not a fault: there is nothing to diagnose, only something to tell (a debt, an
    # outage, a node fault). The inform path speaks it from inform.yaml.
    news: bool = False
    # The engine names this one instead of the facts (a service never ordered, a ticket
    # already open — both come from the CRM profile, not from the line), so it is never a
    # candidate from facts.
    set_by: Literal["facts", "rule"] = "facts"
    # This card means the network up to the caller's own equipment is fine. A service that
    # RIDES on another one (IPTV over the internet) reads it to tell "fix the internet
    # first" from "the TV is its own fault" — wave 4: it used to read the verdict tree.
    line_ok: bool = False
    # How its solution is walked: "quick" (the default — a few empty turns end in a ticket) or
    # "guided" (the caller does things on their own device: the agent waits, leads step by step
    # and never gives up for them — Andrius, 2026-11-04).
    pace: Literal["quick", "guided"] = "quick"
    when: Candidacy = Candidacy()
    rules_out: list[str] = []
    needs: dict[str, Need] = {}
    solution: list[Solution] = []
    escalate: Escalation | None = None
    knowledge: str | None = None


# --- Equipment catalogue (wave 3, P-8) --------------------------------------------


class LightSpec(_Model):
    """One indicator: how to ask about it, and what each answer MEANS as a fact. This is
    what keeps model knowledge out of the fault cards."""

    ask_key: str | None = None
    means: dict[str, str] = {}


class EquipmentSpec(_Model):
    """One level of the catalogue: a model, a manufacturer family, or the basic device.

    `extends` names the level below; what is written here overrides it, and everything
    else is inherited — so the basic file carries what is true of every router and a
    family file only what is not.
    """

    equipment: str
    type: str  # router | modem | ont | tv_box | computer …
    extends: str | None = None
    matches: list[str] = []  # what the CRM model string / the caller's words may contain
    name_key: str | None = None
    locate_key: str | None = None
    actions: dict[str, str] = {}  # "reboot.power" -> phrase key
    lights: dict[str, LightSpec] = {}


# --- Tools (P-7 manifests) --------------------------------------------------------


# What a tool DOES, which is what the engine reasons about — never the implementation.
TOOL_CAPABILITIES = ("probe", "action", "crm", "outages", "ticketing", "knowledge", "simulate")
# demo_db and fake run in-process; mcp:<server> / http:<service> arrive with the real
# systems (stage 12), and switching one tool over is this one line.
ADAPTER_RE = re.compile(r"^(demo_db|rag_local|fake|mcp:[a-z0-9_]+|http:[a-z0-9_]+)$")
# "08-22" — the hours the tool may run at all (equipment reboots are not a night job).
HOURS_RE = re.compile(r"^([01]\d|2[0-3])-([01]\d|2[0-3])$")


class ToolGuards(_Model):
    """Per-tool limits the gateway enforces before the adapter is ever reached."""

    max_per_call: StrictInt | None = None
    cooldown_s: StrictInt | None = None
    allowed_hours: str | None = None

    @model_validator(mode="after")
    def _hours(self) -> ToolGuards:
        if self.allowed_hours and not HOURS_RE.match(self.allowed_hours):
            raise ValueError(f"allowed_hours '{self.allowed_hours}' is not HH-HH (e.g. 08-22)")
        return self


class ToolRateLimit(_Model):
    per_minute: StrictInt


class ToolFailure(_Model):
    """What happens when the tool does not answer: what the caller hears, and which way
    the call goes on. `fallback` is a PLAN, not an excuse — the engine keeps the call
    moving instead of stalling on a system that is down."""

    say_key: str | None = None  # required unless the call simply goes on (fallback: skip)
    fallback: Literal["ask_client", "ticket", "skip", "end_call"]
    alert: Literal["ops"] | None = None

    @model_validator(mode="after")
    def _say(self) -> ToolFailure:
        if self.fallback != "skip" and not self.say_key:
            raise ValueError(f"on_failure.fallback '{self.fallback}' needs a say_key")
        return self


class ToolManifest(_Model):
    """One tool's contract (P-7): what it can do, who may call it, how long it may take,
    and what happens when it fails. A new tool is this file plus an adapter."""

    tool: str
    capability: Literal[TOOL_CAPABILITIES]  # type: ignore[valid-type]
    adapter: str
    args: dict[str, str] = {}
    returns: list[str] = []  # evidence keys / facts the observation may bring
    requires: list[Literal["identified"]] = []
    guards: ToolGuards = ToolGuards()
    timeout_s: StrictInt | StrictFloat
    retries: StrictInt = 0
    rate_limit: ToolRateLimit | None = None
    filler_key: str | None = None  # what to say while the caller waits
    on_failure: ToolFailure
    audit: bool = False

    @model_validator(mode="after")
    def _adapter(self) -> ToolManifest:
        if not ADAPTER_RE.match(self.adapter):
            raise ValueError(
                f"adapter '{self.adapter}' is not demo_db, fake, mcp:<server> or http:<service>"
            )
        if self.timeout_s <= 0:
            raise ValueError("timeout_s must be positive")
        return self


class Policies(_Model):
    # Who may call a tool is declared per tool (knowledge/tools/*.yaml -> requires).
    forbidden_actions: list[str] = []
    forbidden_topics: list[str] = []


# --- Validation -------------------------------------------------------------------


class KnowledgeError(Exception):
    """Every problem found in the knowledge files, one `file: path: message` per line."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("knowledge files are invalid:\n  " + "\n  ".join(errors))


@dataclass
class Knowledge:
    intents: IntentsCatalog | None = None
    services: Services | None = None
    ticket_types: TicketTypes | None = None
    registration: RegistrationReasons | None = None
    detectors: Detectors | None = None
    faq: Faq | None = None
    inform: Inform | None = None
    identification: Identification | None = None
    verdicts: Verdicts | None = None
    limits: Limits | None = None
    policies: Policies | None = None
    signals: Signals | None = None
    tools: dict[str, ToolManifest] = field(default_factory=dict)


def _non_string_keys(data: Any, loc: str = "") -> list[str]:
    """YAML 1.1 reads unquoted on/yes/no keys as booleans — name each one."""
    out = []
    if isinstance(data, dict):
        for key, value in data.items():
            here = f"{loc}.{key}" if loc else str(key)
            if not isinstance(key, str):
                out.append(
                    f"{loc or '<root>'}: key {key!r} is not a string (quote it: 'on', 'yes', 'no')"
                )
            out += _non_string_keys(value, here)
    elif isinstance(data, list):
        for i, value in enumerate(data):
            out += _non_string_keys(value, f"{loc}.{i}" if loc else str(i))
    return out


def _read(path: Path, model: type[BaseModel], errors: list[str], root: Path) -> Any:
    rel = path.relative_to(root).as_posix()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        errors.append(f"{rel}: cannot read ({e})")
        return None
    bad_keys = _non_string_keys(data)
    if bad_keys:
        errors += [f"{rel}: {e}" for e in bad_keys]
        return None
    try:
        return model.model_validate(data if data is not None else {})
    except ValidationError as e:
        for err in e.errors():
            loc = ".".join(str(p) for p in err["loc"]) or "<root>"
            errors.append(f"{rel}: {loc}: {err['msg']}")
        return None


def phrase_refs(k: Knowledge) -> list[tuple[str, str]]:
    """(where, phrase key) for every locale sentence the knowledge files name."""
    refs: list[tuple[str, str]] = []

    def add(where: str, key: str | None) -> None:
        if key:
            refs.append((where, key))

    if k.intents:
        for name, intent in k.intents.intents.items():
            add(f"intents.yaml: intents.{name}.confirm_question_key", intent.confirm_question_key)
            add(f"intents.yaml: intents.{name}.boundary_reply_key", intent.boundary_reply_key)
            add(f"intents.yaml: intents.{name}.said_back_key", intent.said_back_key)
    if k.faq:
        for i, entry in enumerate(k.faq.faq):
            add(f"faq.yaml: faq.{i}.answer_key", entry.answer_key)
    if k.inform:
        for verdict, entry in k.inform.root.items():
            add(f"inform.yaml: {verdict}.template_key", entry.template_key)
            add(f"inform.yaml: {verdict}.fallback_key", entry.fallback_key)
    if k.detectors:
        for name, options in k.detectors.detectors.items():
            for key, phrase_key in options.items():
                add(f"detectors.yaml: {name}.{key}", phrase_key)
    if k.identification:
        for name in k.identification.identification.extra_questions:
            add("identification.yaml: extra_questions", f"identification.questions.{name}")
    for name, tool in k.tools.items():
        add(f"tools/{name}.yaml: on_failure.say_key", tool.on_failure.say_key)
        add(f"tools/{name}.yaml: filler_key", tool.filler_key)
    return refs


def validate_knowledge(
    knowledge_dir: Path = KNOWLEDGE_DIR,
    language: str = "lt",
    locales_dir: Path | None = None,
) -> Knowledge:
    """Validate every knowledge file against the schema and the `language`
    locale; raise KnowledgeError listing all problems."""
    from .locale import LOCALES_DIR, LocaleError, load_locale

    errors: list[str] = []
    root = knowledge_dir
    k = Knowledge()

    single_files: dict[str, tuple[str, type[BaseModel]]] = {
        "intents": ("intents.yaml", IntentsCatalog),
        "services": ("services.yaml", Services),
        "ticket_types": ("ticket_types.yaml", TicketTypes),
        "registration": ("registracija.yaml", RegistrationReasons),
        "detectors": ("detectors.yaml", Detectors),
        "faq": ("faq.yaml", Faq),
        "inform": ("inform.yaml", Inform),
        "identification": ("identification.yaml", Identification),
        "verdicts": ("verdicts.yaml", Verdicts),
        "limits": ("limits.yaml", Limits),
        "policies": ("policies.yaml", Policies),
        "signals": ("signals.yaml", Signals),
    }
    for attr, (name, model) in single_files.items():
        setattr(k, attr, _read(root / name, model, errors, root))

    tool_files: dict[str, str] = {}
    for path in sorted((root / "tools").glob("*.yaml")):
        tool = _read(path, ToolManifest, errors, root)
        if tool is None:
            continue
        rel = path.relative_to(root).as_posix()
        if tool.tool in k.tools:
            errors.append(f"{rel}: tool '{tool.tool}' also in {tool_files[tool.tool]}")
        k.tools[tool.tool] = tool
        tool_files[tool.tool] = rel

    declared = set(k.detectors.detectors) if k.detectors else set()
    for name in sorted(CODE_DETECTORS - declared):
        errors.append(f"detectors.yaml: detector '{name}' has no answer meanings")
    if k.services:
        known = set(k.services.services)
        for i, dep in enumerate(k.services.dependencies):
            for field in ("service", "depends_on"):
                if getattr(dep, field) not in known:
                    errors.append(
                        f"services.yaml: dependencies.{i}.{field} '{getattr(dep, field)}' is not a service"
                    )
            if (
                dep.service in known
                and dep.technology not in k.services.services[dep.service].technologies
            ):
                errors.append(
                    f"services.yaml: dependencies.{i}.technology '{dep.technology}' is not a technology of {dep.service}"
                )
        for name, intent in (k.intents.intents if k.intents else {}).items():
            if (
                intent.ticket_type
                and k.ticket_types
                and intent.ticket_type not in k.ticket_types.ticket_types
            ):
                errors.append(
                    f"intents.yaml: intents.{name}.ticket_type '{intent.ticket_type}' is not a ticket type"
                )
            if intent.service and intent.service not in known:
                errors.append(
                    f"intents.yaml: intents.{name}.service '{intent.service}' is not a service"
                )
    try:
        locale = load_locale(language, locales_dir or LOCALES_DIR)
    except LocaleError as e:
        errors.append(str(e))
    else:
        for where, key in phrase_refs(k):
            if not locale.has(key):
                errors.append(f"{where}: phrase '{key}' is missing in locale '{language}'")
        from .locale import _examples

        for i, entry in enumerate(k.faq.faq if k.faq else []):
            if not isinstance(locale.vocabulary.get(entry.keywords_vocab), tuple):
                errors.append(
                    f"faq.yaml: faq.{i}.keywords_vocab '{entry.keywords_vocab}' is not a vocabulary list"
                )
        for name, intent in (k.intents.intents if k.intents else {}).items():
            if intent.triggers_vocab and not isinstance(
                locale.vocabulary.get(intent.triggers_vocab), tuple
            ):
                errors.append(
                    f"intents.yaml: intents.{name}.triggers_vocab '{intent.triggers_vocab}' is not a vocabulary list"
                )
            if intent.examples_key:
                try:
                    _examples(language, intent.examples_key)
                except LocaleError as e:
                    errors.append(f"intents.yaml: intents.{name}.examples_key: {e}")
    if errors:
        raise KnowledgeError(errors)
    return k
