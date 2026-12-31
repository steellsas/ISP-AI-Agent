"""The one way knowledge files reach the engine.

`startup()` validates every knowledge file, the active locale and every prompt, and
raises one readable error listing each broken file and key — a broken pack stops the
app, not a call. Readers get parsed YAML through `read_yaml()` (cached), and
`reload()` drops every knowledge cache so edited files take effect without a restart.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .schema import KNOWLEDGE_DIR, Knowledge, KnowledgeError, validate_knowledge

logger = logging.getLogger(__name__)


@lru_cache(maxsize=64)
def read_yaml(path: Path) -> Any:
    """A knowledge file's parsed YAML; KnowledgeError when it cannot be read."""
    try:
        return yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise KnowledgeError([f"{_rel(path)}: cannot read ({e})"]) from e


def read_yaml_dir(path: Path, key_field: str) -> dict[str, dict[str, Any]]:
    """Every *.yaml in `path` keyed by its `key_field` value."""
    out: dict[str, dict[str, Any]] = {}
    for f in sorted(Path(path).glob("*.yaml")):
        spec = read_yaml(f)
        if not isinstance(spec, dict) or not spec.get(key_field):
            raise KnowledgeError([f"{_rel(f)}: missing '{key_field}'"])
        out[str(spec[key_field])] = spec
    return out


def validate() -> Knowledge:
    """Validate the knowledge files, the active locale and the prompts (uncached)."""
    from ..prompts import PromptError, check_prompts
    from .locale import active_language

    knowledge = validate_knowledge(language=active_language())
    _check_adapters(knowledge)
    _check_cards()
    _check_equipment()
    _check_registration()
    _check_knowledge_base()
    try:
        check_prompts()
    except PromptError as e:
        raise KnowledgeError([f"prompts: {e}"]) from e
    _check_questions()
    return knowledge


def _check_questions() -> None:
    """D-29: every question read through the understanding layer has a handler for every
    answer kind — a missing one stops the service at start, not a call."""
    from ..decide.dispatch import check

    errors = check()
    if errors:
        raise KnowledgeError([f"understanding: {e}" for e in errors])


def _check_registration() -> None:
    """Every registration reason says who gets it, with a ticket type of the same group: a gap
    stops the service at start, not a caller's registration."""
    from . import registration
    from .locale import active_language, load_locale

    catalogue = read_yaml(KNOWLEDGE_DIR / "ticket_types.yaml") or {}
    errors = registration.problems(
        registration.reasons(),
        catalogue.get("ticket_types") or {},
        catalogue.get("by_verdict") or {},
        load_locale(active_language()),
    )
    if errors:
        raise KnowledgeError(errors)


def _check_knowledge_base() -> None:
    """Kiekvienas žinių dokumentas prieš kontroliuojamą žodyną (RAG planas, E1).

    Iki E1 `tags` buvo laisvai rašomi, ir žinių bazėje gyveno 91 tagas — tarp jų „lemputes" ir
    „lemputė", „letas" ir „lėtas". Prie 17 dokumentų tai dar veikė, prie 40+ laisvi tagai kertasi,
    o filtras yra vienintelis dalykas, kuris išlaiko tikslumą bazei augant. Todėl technikas
    negali įrašyti tago, kurio nėra `_vocabulary.yaml`: programa sustoja dabar, o ne per skambutį.
    """
    import yaml

    from ..knowledge_base import KB_DIR, documents

    path = KB_DIR / "_vocabulary.yaml"
    if not path.exists():  # pragma: no cover - žodynas keliauja su repozitorija
        raise KnowledgeError([f"knowledge base: no controlled vocabulary at {path}"])
    vocabulary = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    allowed = {
        field: set(vocabulary.get(field) or ())
        for field in ("kinds", "problems", "equipment", "tags")
    }

    errors: list[str] = []
    for doc in documents():
        at = f"knowledge base: {doc['source']}"
        if doc["kind"] not in allowed["kinds"]:
            errors.append(f"{at}: unknown kind '{doc['kind']}' (see _vocabulary.yaml)")
        for field, key in (("tags", "tags"), ("problems", "problem"), ("equipment", "equipment")):
            unknown = sorted(set(doc[key]) - allowed[field])
            if unknown:
                errors.append(f"{at}: {key} {unknown} not in _vocabulary.yaml")
        if not doc["tags"]:
            errors.append(f"{at}: no tags — no filter can reach it")
        if not doc["keywords"]:
            errors.append(f"{at}: no keywords — the caller's own words cannot reach it")
    if errors:
        raise KnowledgeError(errors)


def _check_adapters(knowledge: Knowledge) -> None:
    """Every tool manifest must name an adapter something can answer (wave 2c-5) — a typo,
    or a switch to `mcp:network` before that client exists, stops the app instead of
    quietly running against the demo database."""
    from ..tooling import adapters

    known = adapters.known()
    errors = [
        f"tools/{name}.yaml: adapter '{tool.adapter}' is not registered "
        f"(known: {', '.join(sorted(known))})"
        for name, tool in knowledge.tools.items()
        if tool.adapter not in known
    ]
    if errors:
        raise KnowledgeError(errors)


def _check_cards(cards: dict | None = None, modules: dict | None = None) -> None:
    """Hold the v2 cards to their vocabulary (wave 3).

    A card is edited by a technician, so a typo must stop the app, not a call: every
    condition names a fact that exists and a value that fact can take, every module call
    exists with its required arguments, every `hands_to` points at a real card, and every
    phrase key is in the locale. This is what replaces the decision tree's compiler —
    without it, `traffic=non` would simply never match anything.
    """
    from ..contract import cards as catalog
    from ..contract import signals as signal_catalog
    from ..contract import tools as manifests
    from .locale import active_language, load_locale
    from .schema import ANY_VALUE, Condition

    whole_catalogue = cards is None and modules is None
    cards = catalog.cards() if cards is None else cards
    modules = catalog.modules() if modules is None else modules
    locale = load_locale(active_language())
    errors: list[str] = []

    # The fact vocabulary: what telemetry reads, what the modules establish, and what the
    # cards themselves declare they will ask the caller.
    values: dict[str, set[str]] = {k: set(v.value_set()) for k, v in signal_catalog.get().items()}
    for card in cards.values():
        for fact, need in card.needs.items():
            values.setdefault(fact, set()).update(need.values)
        # A fix check that did not help is a fact of its own (`tried_<cause>=failed`, stage 4).
        for solution in card.solution:
            for step in solution.steps:
                if step.fixes:
                    values.setdefault(f"tried_{step.fixes.rsplit('.', 1)[-1]}", set()).add("failed")
                # What a check asks the caller („ar veikia?") is a fact they state.
                if step.args.get("ask"):
                    values.setdefault(str(step.args["ask"]), set()).update({"yes", "no"})
    for spec in modules.values():
        for fact in spec.produces:
            values.setdefault(fact, set())
        # `answered_when` nustato faktą — vadinasi, modulis jį ir gamina.
        for rule in spec.answered_when:
            try:
                values.setdefault(Condition.parse(rule.set).fact, set())
            except ValueError:
                pass  # sintaksės klaidą pasakys patikra žemiau

    def check_conditions(where: str, raw: list[str]) -> None:
        for text in raw:
            try:
                condition = Condition.parse(text)
            except ValueError as e:
                errors.append(f"{where}: {e}")
                continue
            known = values.get(condition.fact)
            if known is None:
                errors.append(f"{where}: unknown fact '{condition.fact}' in '{text}'")
            elif condition.value == ANY_VALUE and condition.negated:
                errors.append(f"{where}: '{text}' — „!=any“ never holds once the fact is known")
            elif known and condition.value not in known and condition.value != ANY_VALUE:
                errors.append(
                    f"{where}: '{text}' — {condition.fact} is never "
                    f"{condition.value!r} (it is one of {sorted(known)})"
                )

    # `answered_when`: abi pusės yra sąlygos tuo pačiu faktų žodynu, ir abi tikrinamos čia —
    # klaidinga nuoroda modulyje kainuotų tylų praleistą žingsnį pokalbio viduryje.
    for name, spec in modules.items():
        if spec.done_means and whole_catalogue:
            check_conditions(f"modules/{name}.yaml: done_means", [spec.done_means])
        for i, rule in enumerate(spec.answered_when):
            where = f"modules/{name}.yaml: answered_when.{i}"
            if whole_catalogue:
                # `when` faktą deklaruoja kortelė (`needs`) arba kitas modulis, tad jį galima
                # tikrinti tik tada, kai kataloge yra visi — testai validuoja po vieną kortelę.
                check_conditions(f"{where}.when", [rule.when])
            else:
                try:
                    Condition.parse(rule.when)
                except ValueError as e:
                    errors.append(f"{where}.when: {e}")
            check_conditions(f"{where}.set", [rule.set])

    fallbacks = [name for name, card in cards.items() if card.fallback]
    if len(fallbacks) > 1:
        errors.append(f"cards: more than one fallback card ({', '.join(sorted(fallbacks))})")
    for name, card in cards.items():
        where = f"cards/{name}.yaml"
        if card.fallback and (card.when.all or card.when.any or card.rules_out):
            errors.append(f"{where}: a fallback card must not declare conditions")
        check_conditions(f"{where}: when", card.when.all + card.when.any)
        check_conditions(f"{where}: rules_out", card.rules_out)
        for key in card.explain.values():
            if not locale.has(key):
                errors.append(f"{where}: explain phrase '{key}' is missing")
        for fact in card.explain_facts:
            if fact not in values:
                errors.append(f"{where}: explain_facts: unknown fact '{fact}'")
        for fact, need in card.needs.items():
            if need.ask and not locale.has(need.ask):
                errors.append(f"{where}: needs.{fact}.ask phrase '{need.ask}' is missing")
            if need.again and not locale.has(need.again):
                errors.append(f"{where}: needs.{fact}.again phrase '{need.again}' is missing")
            if need.why and not locale.has(need.why):
                errors.append(f"{where}: needs.{fact}.why phrase '{need.why}' is missing")
            if need.probe and manifests.manifest(need.probe) is None:
                errors.append(f"{where}: needs.{fact}.probe '{need.probe}' has no tool manifest")
            for value, meaning in need.values.items():
                if meaning.startswith("hands_to=") and meaning.split("=", 1)[1] not in cards:
                    errors.append(f"{where}: needs.{fact}.values.{value} hands to an unknown card")
            for value, vocab in need.answers.items():
                # The vocabulary is what recognises the answer without a model call; a
                # missing list would silently send every answer to the LLM.
                if not isinstance(locale.vocabulary.get(vocab), tuple):
                    errors.append(
                        f"{where}: needs.{fact}.answers.{value} '{vocab}' is not a vocabulary list"
                    )
                if value not in need.values:
                    errors.append(f"{where}: needs.{fact}.answers.{value} is not one of its values")
            for value, vocab in need.passing_with.items():
                if not isinstance(locale.vocabulary.get(vocab), tuple):
                    errors.append(
                        f"{where}: needs.{fact}.passing_with.{value} '{vocab}' is not a vocabulary list"
                    )
                if value not in need.answers:
                    errors.append(f"{where}: needs.{fact}.passing_with.{value} has no answers list")
        if card.escalate and card.escalate.need and not locale.has(card.escalate.need):
            errors.append(f"{where}: escalate.need phrase '{card.escalate.need}' is missing")
        for field in ("cause", "because"):
            for i, line in enumerate(getattr(card.escalate, field) if card.escalate else []):
                check_conditions(f"{where}: escalate.{field}.{i}", line.when)
                if not locale.has(line.say):
                    errors.append(f"{where}: escalate.{field}.{i} phrase '{line.say}' is missing")
        for field in ("only_after", "offer_before"):
            for name in getattr(card.escalate, field) if card.escalate else []:
                if name not in modules:
                    errors.append(f"{where}: escalate.{field} names unknown module '{name}'")
                elif not any(call.module == name for s in card.solution for call in s.steps):
                    errors.append(
                        f"{where}: escalate.{field} '{name}' is not a step of any solution"
                    )
        for i, solution in enumerate(card.solution):
            check_conditions(f"{where}: solution.{i}.when", solution.when)
            if solution.hands_to and solution.hands_to not in cards:
                errors.append(f"{where}: solution.{i} hands to unknown card '{solution.hands_to}'")
            errors += _check_steps(where, f"solution.{i}", solution.steps, modules, values)
    if whole_catalogue:
        from . import narration

        errors += narration.check(values, locale)
    if errors:
        raise KnowledgeError(errors)


def _check_steps(where: str, path: str, steps, modules, values) -> list[str]:
    """Every module call: the module exists, its required arguments are given, and a
    closed-set argument stays inside its set."""
    from .schema import Condition

    errors: list[str] = []
    for i, call in enumerate(steps):
        at = f"{where}: {path}.steps.{i}"
        spec = modules.get(call.module)
        if spec is None:
            errors.append(f"{at}: unknown module '{call.module}'")
            continue
        for param, rules in spec.params.items():
            if rules.required and param not in call.args:
                errors.append(f"{at}: {call.module} needs '{param}'")
            given = call.args.get(param)
            if given is not None and rules.values and str(given) not in rules.values:
                errors.append(f"{at}: {call.module}.{param}={given!r} is not one of {rules.values}")
        for extra in set(call.args) - set(spec.params):
            errors.append(f"{at}: {call.module} has no parameter '{extra}'")
        for field in ("done_when", "skip_when"):
            for text in getattr(call, field, None) or []:
                try:
                    condition = Condition.parse(text)
                except ValueError as e:
                    errors.append(f"{at}: {field}: {e}")
                    continue
                if condition.fact not in values:
                    errors.append(f"{at}: {field}: unknown fact '{condition.fact}'")
        if call.module == "guide":
            # A card may send the caller through a WRITTEN procedure; if the document is not
            # there, or has no steps, the app stops now and not mid-call (wave 4b).
            from ..knowledge_base import document, steps

            source = str(call.args.get("knowledge") or "")
            if document(source) is None:
                errors.append(f"{at}: guide: no knowledge document '{source}'")
            elif not steps(source):
                errors.append(
                    f"{at}: guide: '{source}' has no steps "
                    f"(headings like 'Žingsnis 1: …' are what the engine walks)"
                )
        if call.knowledge_need:
            # Poreikis, kurio niekas neatsako, yra pažadas be turinio: sustojam starte.
            from ..knowledge_base import find

            if not find(call.knowledge_need, limit=1):
                errors.append(
                    f"{at}: knowledge_need '{call.knowledge_need}' finds nothing in the knowledge base"
                )
        if spec.kind == "verify" and not (call.args.get("evidence") or call.args.get("ask")):
            errors.append(f"{at}: a verification needs `evidence`, `ask`, or both")
        for text in call.args.get("evidence") or []:
            try:
                Condition.parse(text)
            except ValueError as e:
                errors.append(f"{at}: evidence: {e}")
        if call.on_fail is not None:
            errors += _check_steps(
                where, f"{path}.steps.{i}.on_fail", [call.on_fail], modules, values
            )
    return errors


def _readable_light_answers() -> frozenset[str]:
    """What `detect_lights` can actually return: lit, not lit, or a colour it has words for.

    Asked from the reader itself, so a colour cannot be added to a catalogue while the reader
    stays deaf to it (wave 4b).
    """
    from ..perceive.detectors import LIGHT_COLOURS

    return frozenset({"yes", "no", "blinking"}) | frozenset(LIGHT_COLOURS)


def _check_equipment() -> None:
    """The catalogue must always be able to answer (wave 3e, P-8).

    Every device type needs a basic level — that is the promise that the agent never gives
    up on a device it does not know — every `extends` must resolve, every phrase key must
    be in the locale, and a light may only mean a fact the cards can actually read.
    """
    from ..contract import equipment as catalog
    from ..contract import signals as signal_catalog
    from .locale import active_language, load_locale

    specs = catalog.get()
    locale = load_locale(active_language())
    known_facts = set(signal_catalog.get())
    for card in _card_catalogue().values():
        known_facts.update(card.needs)
    for spec in _module_catalogue().values():
        known_facts.update(spec.produces)

    errors: list[str] = []
    for name, spec in specs.items():
        where = f"equipment/{name}.yaml"
        if spec.extends and spec.extends not in specs:
            errors.append(f"{where}: extends unknown level '{spec.extends}'")
        for key in (spec.name_key, spec.locate_key, *spec.actions.values()):
            if key and not locale.has(key):
                errors.append(f"{where}: phrase '{key}' is missing")
        for light, described in spec.lights.items():
            if described.ask_key and not locale.has(described.ask_key):
                errors.append(f"{where}: lights.{light}.ask_key '{described.ask_key}' is missing")
            for seen, meaning in described.means.items():
                fact = meaning.split("=", 1)[0]
                if fact not in known_facts:
                    errors.append(
                        f"{where}: lights.{light}.means.{seen} sets unknown fact '{fact}'"
                    )
                if str(seen) not in _readable_light_answers():
                    # A colour nobody can recognise is a promise the reader cannot keep: the
                    # caller would say it and the engine would hear nothing (wave 4b).
                    errors.append(
                        f"{where}: lights.{light}.means.{seen} — the reader never returns "
                        f"'{seen}' (it returns {', '.join(sorted(_readable_light_answers()))})"
                    )
    for device_type in sorted({s.type for s in specs.values()}):
        if catalog.basic(device_type) is None:
            errors.append(f"equipment: type '{device_type}' has no basic level")
    if errors:
        raise KnowledgeError(errors)


def _card_catalogue():
    from ..contract import cards as catalog

    return catalog.cards()


def _module_catalogue():
    from ..contract import cards as catalog

    return catalog.modules()


def startup() -> Knowledge:
    """Validate everything once at startup; raise KnowledgeError when anything is broken."""
    knowledge = validate()
    from . import cards

    logger.info(
        f"knowledge loaded: {len(cards.cards())} fault cards, {len(cards.modules())} modules"
    )
    # Kuri saugykla atsakys į žinių paiešką (RAG planas, E2): failai arba Qdrant indeksas. Čia, nes
    # tai ta pati vieta, kur žinios patikrinamos — ir todėl bloga konfigūracija pasimato starte.
    from adapters.retrieval import configure_from_env

    logger.info(f"knowledge search: {configure_from_env()}")
    return knowledge


def reload() -> None:
    """Drop every knowledge cache (files, locale, derived readers).

    Call this BEFORE validating an edit, not after — see `revalidate()`.
    """
    from .. import detectors, faq, faults, identification, inform, intents, services, ticket_types
    from . import cards, equipment, ladders, limits, locale, narration, policies, signals, tools

    read_yaml.cache_clear()
    for module in (
        locale,
        limits,
        policies,
        faults,
        intents,
        services,
        ticket_types,
        detectors,
        faq,
        identification,
        inform,
        signals,
        ladders,
        cards,
        equipment,
        tools,
        narration,
    ):
        module.reload()


def revalidate() -> Knowledge:
    """Drop the caches, then validate what is really on disk.

    The order matters, and it was wrong until wave 5. `/admin/knowledge/reload` used to
    validate FIRST and clear the caches after, so validation read the files as they were at
    startup: a freshly edited card was not seen at all, and a phrase key just added to
    `phrases.yaml` looked missing. Measured 2026-09-28 — a card edited to reference a
    non-existent phrase passed validation, and the endpoint answered `reloaded` while putting
    the never-validated file live. The promise ("a broken edit is refused") was inverted.

    What this cannot do is undo a bad edit: the caches only memoise files, so once they are
    dropped the next reader sees whatever is on disk. Hence the honest contract — a broken
    edit is REPORTED with its errors, and the file has to be fixed and reloaded again.
    """
    reload()
    return validate()


def _rel(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(KNOWLEDGE_DIR.resolve()).as_posix()
    except ValueError:
        return str(path)
