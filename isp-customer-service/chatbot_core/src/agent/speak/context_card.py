"""The context card — the engine's current truth for the speaking LLM (D-02).

Every line comes from typed state or the turn's plan: what is known, what is being
tested, what the caller just said, and the ONE goal this reply must reach. No line may
change WHAT happens — the rules in `decide` chose that; the card only says what the
speaker may say and must not say.

Sections, in the order they carry weight on a phone call:
  DIALOGUE                      the acknowledgement + the ONE dialogue move (agent/dialogue.py)
  TICKET DIALOGUE               the contact questions
  DELIVERY                      what the caller did or did not hear (voice)
  CALLER / PROBLEM / TICKET     durable identity and case facts
  CASE                          closed, registered, resolved states
  DIALOGUE                      stuck, silence, waiting, plain-words requests
  HYPOTHESIS / EVIDENCE         what we believe, why, what is settled and open
  STEP                          the procedure step's goal, hint and playbook
  PLAN GOAL                     the one instruction for this reply
"""

from __future__ import annotations

import json  # noqa: F401  (used by moved bodies)
import os  # noqa: F401
import re  # noqa: F401
from typing import Any  # noqa: F401

from ..contract.locale import phrase, phrase_or

HEADER = "CONTEXT CARD (the engine's truth for this reply — never re-ask what it holds):"


def context_card(state, rt) -> str | None:
    """The card for this turn, or None when nothing is known yet."""
    if state.turn.identify_goal:
        # D-23: the identify phase owns the turn — its address card and goal ARE the card.
        # Nothing about the fault, the knowledge base or the case reaches the speaker before
        # the caller is identified.
        lines = [HEADER, "THIS REPLY:", *(f"- {line}" for line in state.turn.identify_goal)]
        return "\n".join(lines)
    # Built in this order on purpose: several sections consume one-shot notes and mark the step
    # as said, and later ones read those marks. Only the ORDER SHOWN below differs from it.
    built = {
        section: section(state, rt) or []
        for section in (
            _dialogue,
            _ticket_dialogue,
            _delivery,
            _identification_notes,
            _case_facts,
            _case_closing,
            _tool_trouble,
            _case_step,
            _dialogue_state,
            _plan_goal,
            _recall_and_notes,
        )
    }
    story = case_story(state, rt)
    this_reply = (
        built[_ticket_dialogue]
        + built[_identification_notes]
        + built[_case_closing]
        + built[_tool_trouble]
        + built[_dialogue_state]
        + built[_case_step]
        + built[_plan_goal]
    )
    # The goal comes last, nearest the reply, and what the model only needs if it comes up is
    # kept out of its way (2026-11-09).
    this_reply += _open_question(state, this_reply)
    blocks = (
        ("JUST NOW:", built[_delivery] + built[_dialogue] + built[_recall_and_notes]),
        ("THE CASE SO FAR (yours to explain; only the engine decides and registers):", story),
        ("KNOWN, use only if it comes up:", built[_case_facts]),
        ("THIS REPLY:", this_reply),
    )
    if not any(lines for _, lines in blocks):
        return None
    out = [HEADER]
    for title, lines in blocks:
        if lines:
            out.append(title)
            out += [f"- {line}" for line in lines]
    return "\n".join(out)


# --- what the speaker knows about the case ---------------------------------------------------


def case_story(state, rt) -> list[str]:
    """What was checked, tried and found, why this step, and what comes next.

    Andrius (2026-11-09): the speaker should be able to explain how things went and why it asks
    for something; only registering stays out of its hands. So every line is the engine's own
    record in words the caller may hear: never fact names, branches or rules.
    """
    from ..fact_catalog import said_back

    case = state.case
    card = _active_card(state)
    if card is None or state.closing.case_closed:
        return []
    out: list[str] = []
    checked = [
        words
        for key in case.said
        if not key.startswith("_") and (words := said_back(key, case.facts.get(key)))
    ]
    if checked:
        out.append("What the caller told us: " + ", ".join(checked[-4:]) + ".")
    tried = _tried(state)
    if tried:
        after = phrase("case.still_down") if case.facts.get("restored") == "no" else ""
        out.append("What we tried: " + ", ".join(tried) + (f" — {after}" if after else "") + ".")
    if case.fault in case.announced:
        meaning = phrase_or(str(card.explain.get("conclusion") or ""), "")
        if meaning:
            out.append(f"What it means: {meaning}")
    why = _why_this_step(state, card)
    if why:
        out.append(f"Why this step: {why}")
    following = _following_step(state, card)
    if following is not None and following.module == "escalate" and not following.run_when:
        out.append("If this does not help: " + phrase(_handover_key(state)) + ".")
    if not out:
        return []
    registered = "registered" if state.ticket.ticket_id else "NOT registered, never say it is"
    out.append(f"Ticket: {registered}.")
    out.append(
        "Use this to explain when a step did not help, when the direction changes, or when "
        "they ask why or what happened. Otherwise do not recite it."
    )
    return out


def _active_card(state):
    from ..contract import cards as catalog

    card = catalog.card(getattr(state.case, "fault", None))
    return card if card is not None and state.case.solution is not None else None


def _tried(state) -> list[str]:
    """The work actually done, never the questions: the same words the ticket gets."""
    found: list[str] = []
    for module in state.case.worked:
        words = phrase_or(f"summary.did.{module}", "")
        if words and words not in found:
            found.append(words)
    return found


def _current_call(state, card):
    steps = card.solution[state.case.solution].steps
    return steps[state.case.step] if 0 <= state.case.step < len(steps) else None


def _following_step(state, card):
    steps = card.solution[state.case.solution].steps
    index = state.case.step + 1
    return steps[index] if 0 <= index < len(steps) else None


def _why_this_step(state, card) -> str:
    call = _current_call(state, card)
    if call is None:
        return ""
    written = phrase_or(f"step_why.{call.module}", "")
    if written:
        return written
    need = card.needs.get(state.case.awaiting) if state.case.awaiting else None
    return phrase_or(str(need.why), "") if need is not None and need.why else ""


def _handover_key(state) -> str:
    return "case.next_colleague" if _callback_only(state) else "case.next_technician"


# --- the turn is off the fault path ------------------------------------------------------


def _faq_answer(state, rt, entry: dict) -> str:
    """The answer to a side question — from the NEWS's own facts when that news has been
    delivered in this call (live 2026-09-23: the agent read out a debt of 49,98 € and then
    answered "tikslios sumos aš nematau")."""
    news = entry.get("answer_from_news")
    if news:
        from ..inform import inform_text

        reason = (state.diagnosis.verdicts.get("network") or {}).get("reason")
        if reason == news:
            said = inform_text(state, rt, reason, key="asked_again_key")
            if said:
                return said
    return phrase(entry["answer_key"])


def _kb_answer(state, rt) -> str:
    """Žinių bazės atsakymas atviram klausimui — kai FAQ jo neturi (radinys AK, 4b banga).

    Nuo E3b ieškoma ne viso kliento sakinio, o POREIKIO (`knowledge_need`). Du dalykai iš to:

      * paieška gauna MŪSŲ žodžius, o ne visą frazę. Išmatuota, kad tai svarbiausia: kliento sakiniu
        hit@1 54 % / hit@2 57 %, o agento poreikiu (kai jį formuluoja kortelė) 90 % / 95 %;
      * jei apie tai ieškoti neleidžiama — NEIEŠKOM. Ne mūsų sritis („koks oras", „autoremontas"),
        ne mūsų paskirtis („kurį routerį pirkti") ir paties prietaiso bėdos („Windows nepasileidžia")
        žinių bazės net nepasiekia. Atsisakymas įrašomas į žurnalą, kad ribą vėliau būtų galima
        peržiūrėti faktais, o ne nuomone.
    """
    from ..identify import phase_owned
    from ..knowledge_base import find
    from ..knowledge_need import Refusal, device_markers, from_caller

    if phase_owned("identify") and not state.identity.customer_id:
        # D-23: no troubleshooting text before the caller is identified.
        return ""
    # Which family of device this caller actually has: the catalogue already answers that
    # from the line's own reading ("TP-Link Archer C80" -> tplink), and `level` names the file
    # that won — exactly the tag the documents carry.
    signals = (state.diagnosis.verdicts.get("network") or {}).get("signals") or {}
    equipment = None
    if signals.get("device_model") or signals.get("device_type"):
        from ..equipment import for_signals

        device = for_signals(signals)
        equipment = device.level if device else None

    need = from_caller(
        state.dialog.last_heard or "",
        equipment=equipment,
        # ŠIO skambučio paslauga: TV dokumentas neturi būti kandidatas interneto gedime, o neutralios
        # žinios (įrangos instrukcija, procedūra, FAQ) praleidžiamos per bet kurį gedimą.
        problem=_service_of(state),
        # Ar klientas apskritai KLAUSĖ. Tipą pasako supratimo sluoksnis; nusivylimui ar pakartotam
        # atsakymui žinių nereikia, ir jos kenkia (A1).
        turn_type=str((getattr(state.turn, "understanding", None) or {}).get("type") or "") or None,
    )
    # AGENTO sprendimas, ko jam reikia: dokumentą jis pasirinko iš savo žinių žemėlapio dar
    # suprasdamas ėjimą (`understand`). Kliento žodžiai toliau reikalingi, bet tik SKYRIUI tame
    # dokumente ir patikimumui. Išmatuota: taip randama 66 %, ieškant vien kliento sakiniu — 57 %.
    routed = str((getattr(state.turn, "understanding", None) or {}).get("knowledge") or "") or None
    if isinstance(need, Refusal):
        if rt is not None and getattr(rt, "tracer", None) is not None:
            rt.tracer.emit("knowledge", refused=need.why, said=need.said[:60])
        try:
            from adapters.retrieval.health import counters

            counters.refused(need.why)
        except Exception:  # pragma: no cover - skaitliukai niekada nelaužia atsakymo
            pass
        return ""
    # Klausimas VEDIMO viduryje atsakomas iš TO PATIES dokumento, per kurį klientas vedamas.
    # Gyvai 2026-09-30 (dhcp_silent): „prisijungiu prie naršyklės, išmetė langą — kokį slaptažodį
    # vesti?" liko neatsakytas, nors dokumente parašyta: prisijungimo vardas ir slaptažodis ant
    # lipduko, dažnai admin/admin.
    guided = _guide_document(state)
    found = (
        (find(need.words, source=guided, limit=2) if guided else [])
        or _in_routed_document(need, routed)
        or find(
            need.words,
            equipment=need.equipment,
            problem=need.problem,
            # Klientas įvardino telefoną ar kompiuterį: pirmumas TO įrenginio instrukcijai.
            prefer=device_markers(need.device),
            limit=2,
        )
    )
    if rt is not None and getattr(rt, "tracer", None) is not None:
        rt.tracer.emit(
            "knowledge",
            asked_by=need.asked_by,
            words=need.words[:60],
            found=",".join(p.source for p in found)[:80] or "-",
            sure=any(p.sure for p in found),
        )
    if not found:
        return ""
    said = " ".join(f"[{p.kind}: {p.title}] {p.text}" for p in found)
    if need.device and all(p.specific is False for p in found):
        # Turim bendrą tvarką, bet ne to įrenginio. Andrius (2026-09-24): „jei to nėra, sako —
        # neturiu informacijos, kaip toks įrenginys nustatomas, bet galiu bendra tvarka pasakyti."
        said = (
            f"(NO instructions for THIS device — say first that you do not have the exact steps "
            f"for their {need.device}, then give this GENERAL procedure) {said}"
        )
    if all(not p.sure for p in found):
        # Spėjimas, ne atsakymas: agentas privalo pasakyti, kad nėra tikras, ir patikslinti.
        # Iki E1 tokiu atveju būdavo grąžinama NIEKO, o modelis improvizuodavo.
        return f"(NOT SURE this answers the question, say so and ask to rephrase) {said}"
    return said


def _guide_document(state) -> str | None:
    """The document the caller is being walked through right now, if any.

    A question asked in the middle of a written procedure belongs to THAT procedure: the
    password the panel is asking for is written two lines below the address they were just
    given (live 2026-09-30).
    """
    from ..contract import cards as catalog

    card = catalog.card(getattr(state.case, "fault", None))
    solution = getattr(state.case, "solution", None)
    if card is None or solution is None:
        return None
    steps = card.solution[solution].steps
    index = getattr(state.case, "step", 0)
    if not 0 <= index < len(steps):
        return None
    call = steps[index]
    return str(call.args.get("knowledge") or "") or None if call.module == "guide" else None


def _in_routed_document(need, routed: str | None):
    """Skyrius TAME dokumente, kurį agentas pasirinko — arba nieko, ir tada ieškom įprastai.

    Kodėl dokumentas iš agento, o skyrius iš kliento žodžių: ieškant vien poreikiu balas normuojamas
    pagal poreikį ir tampa 1,000 — viskas atrodytų „tvirta". Kliento žodžiai išlaiko patikimumą
    sąžiningą, o agento pasirinkimas pataiso vietą. Jei jo dokumente nieko nėra, GELBSTI įprasta
    paieška: be to septyni klausimai iš 68 būtų likę be atsakymo (išmatuota).
    """
    if not routed:
        return []
    from ..knowledge_base import find
    from ..knowledge_need import device_markers

    return find(
        need.words,
        source=routed,
        prefer=device_markers(need.device),
        limit=2,
    )


def _service_of(state) -> str | None:
    """Kurios paslaugos gedimą sprendžia šio skambučio kortelė (`internet`), arba None.

    `case.fault` yra KORTELĖS vardas (`dhcp_silent`), ne problemos šeima — paduoti jį filtrui
    reikštų išmesti visus gedimų dokumentus. Šeimą pasako kortelės `service`, o `any` reiškia
    „netaikoma": tiketo būsena ar skolos žinia neturi savo problemų šeimos.
    """
    if not state.case.fault:
        return None
    from ..contract import cards as catalog

    card = catalog.cards().get(state.case.fault)
    service = getattr(card, "service", None)
    return service if service and service != "any" else None


def _mark_written_step_said(state) -> None:
    """A step counts as SAID when a reply is actually being built for it.

    Marking it when the plan was built was wrong: on a turn the identification rule owned, the
    guide plan existed, was never spoken, and the caller's next words finished a step they had
    never heard (2026-09-23). The same holds for every card step — a step whose question was
    never asked must not have its readers applied to somebody else's answer (2026-09-30).
    """
    from ..execute.step import mark_case_step_said

    mark_case_step_said(state)


def _asked_how(state, rt) -> list[str]:
    """Klientas paklausė „kaip…", o ėjimas paleistas per narratorių (`question_passthrough`).

    Iki 4b bangos šiam ėjimui kortelė nesakė NIEKO — ir modelis improvizavo: į „kaip pakeisti
    wifi slaptažodį" atsakė „užregistruosiu jūsų klausimą" (gyvai 2026-09-23). Dabar atsakymas
    turi šaltinį: pažymėta žinių bazė (įrangos instrukcija, konfigūravimo algoritmas, patarimas),
    atfiltruota pagal ŠIO kliento įrangą. Nieko neradus — sąžiningai pasakoma, kad nežino.
    """
    plan = state.turn.plan or {}
    if str(plan.get("rule") or "") != "dialog.question_passthrough":
        return []
    if state.turn.side_topic_active:
        return []  # the side-topic section owns that turn, with its own FAQ/news answer
    said = _kb_answer(state, rt)
    if not said:
        return [
            "THE CALLER ASKED HOW: we have no written answer for it. Say honestly that you "
            "cannot advise on that, promise nothing, invent nothing (no registration, no "
            "prices, no deadlines), and return to what the engine is waiting for."
        ]
    if said.startswith("(NOT SURE"):
        # Spėjimas nėra atsakymas į „kaip…": žingsnių sakyti negalima, nes gali būti ne tos
        # įrangos ar ne to dalyko. Todėl patikslinam, o ne skaitom (E1, trys lygiai).
        return [
            "THE CALLER ASKED HOW: the written knowledge we found may not be about their "
            "question, so do NOT read steps from it. Say in one sentence that you are not sure "
            f"you understood, ask them to say it in other words, and invent nothing. {said}"
        ]
    return [
        "THE CALLER ASKED HOW: answer in ONE or TWO sentences using ONLY this written "
        f"knowledge — {said} Invent nothing beyond it (no prices, deadlines, promises, no "
        # Paskutinė sąžiningumo linija. Balas negali atskirti „apie tą temą" nuo „atsako į tą
        # klausimą": „ar wifi kenkia sveikatai" gauna 0,26 ir laikomas tvirtu, nes WiFi tikrai mūsų
        # tema. Ar tekstas ATSAKO į klausimą, sprendžia modelis — tai kaip tik tas darbas, kurį jis
        # moka, o rikiuotojas ne.
        "registration). KEEP the concrete detail the knowledge names — an address like 192.168.0.1, "
        "a setting's name, where to look — because that is what the caller acts on; a summary "
        "without it is not an answer. If this knowledge does not actually answer what they asked, "
        "say honestly that you cannot advise on that instead of stretching it. Then return to what "
        "the engine is waiting for."
    ]


def _news_facts(state, rt) -> str:
    """The news already told in this call (outage, debt, network fault) — the facts every later
    answer about the fault comes from; empty before the news or for a fault being worked on."""
    from ..inform import inform_text, is_news

    s = state
    reason = (s.diagnosis.verdicts.get("network") or {}).get("reason")
    if not is_news(reason) or not (s.diagnosis.news_delivered or s.diagnosis.outage_reported):
        return ""
    return inform_text(state, rt, reason) or ""


def _asks_about_the_fault(state, text: str | None) -> bool:
    """After the news: a question about that fault — what it is, or when it will work."""
    from ..contract.locale import vocab
    from ..evidence import _fold
    from ..perceive.detectors import asks_about_the_news

    low = _fold(text or "")
    return asks_about_the_news(state, text) or any(
        _fold(m) in low for m in vocab("news_when_marks")
    )


def _side_topic(state, rt) -> list[str]:
    """A deviation: the ONLY permitted content is the FAQ hit (or an honest "not my
    area"), then the return anchor — the engine's exact pending question."""
    if not state.turn.side_topic_active:
        return []
    from ..dialog_utils import anchor_text
    from ..faq import match as faq_match

    hits = faq_match(state.dialog.last_heard)
    news = _news_facts(state, rt)
    # „O kada sutvarkysit?" after the network-fault news is about that fault: the news
    # answers it, and nothing else. A knowledge-base hit there was a troubleshooting step
    # („…paklausti, ar internetas atsirado"), and the agent asked it (eval 2026-11-16, #59).
    about_news = bool(news) and _asks_about_the_fault(state, state.dialog.last_heard)
    known = " ".join(f"[{e.get('topic')}] {_faq_answer(state, rt, e)}" for e in hits) or (
        # After the news, a question about the fault is answered from the news' own facts.
        # Beyond the five FAQ topics there is a tagged knowledge base — equipment
        # instructions, configuration algorithms, tips (wave 4b, finding AK). It answers, or
        # the agent says honestly that it is not its area.
        " ".join(
            p
            for p in (
                (f"[the news already told] {news}" if news else ""),
                "" if about_news else _kb_answer(state, rt),
            )
            if p
        )
        or "(NO KNOWN ANSWER for this topic - say politely that it is not your area)"
    )
    # The topic is DETERMINISTIC when the FAQ matched — the model once copied a prompt
    # example ("Klausiate apie kainą") for a topic the caller never raised.
    topic = phrase(f"faq_topic.{hits[0]['topic']}") if hits else ""
    naming = (
        f"The caller's topic: {topic}. "
        if topic
        else "Name the topic from the caller's LAST phrase - no other topic. "
    )
    return [
        "SIDE TOPIC: the caller asked about something other than the fault. "
        f"{naming}Answer in ONE or TWO sentences using ONLY these known answers: "
        f"{known} Invent NOTHING (no sums, deadlines, promises). Then ALWAYS return to the "
        f"fault by repeating: „{anchor_text(state, rt)}“"
    ]


def _ticket_dialogue(state, rt) -> list[str]:
    """The caller asked something instead of answering the contact question."""
    from ..execute.ticket import caller_id, fmt_phone

    out: list[str] = []
    ctx = state.ticket.context
    read_back = (
        phrase("identification.ticket_phone_confirm", phone=fmt_phone(ctx.phone_pending))
        if ctx is not None and ctx.phone_confirm_out and ctx.phone_pending
        else None
    )
    if state.ticket.stage in ("phone", "hours"):
        from ..decide.rules.ticket import ticket_need

        pending = (
            read_back
            if state.ticket.stage == "phone" and read_back
            else phrase(
                "identification.ticket_phone"
                if state.ticket.stage == "phone"
                else "identification.ticket_hours"
            )
        )
        out.append(
            "TICKET DIALOGUE: we are registering the fault (reason: "
            f"{ticket_need(state, rt)}). The caller's number: "
            f"{fmt_phone(caller_id(state)) or 'hidden — ask for it'}. The ticket is NOT "
            "registered yet — never say „užregistravau“. Answer the caller's question in "
            f"ONE sentence and then repeat the question: „{pending}“"
        )
    elif read_back and state.ticket.ticket_id:
        out.append(
            "NUMBER READ-BACK: the fault is registered; the caller gave another number to call "
            "and has not confirmed it yet. Answer the caller's question in ONE sentence, then "
            f"repeat word for word: „{read_back}“"
        )
    # A refusal WITH solving content: the dialogue was dropped, the call stays open.
    if state.ticket.resume_fix_note:
        state.ticket.resume_fix_note = False
        out.append(
            "REGISTRATION DECLINED, THE CALLER WANTS TO KEEP SOLVING: say in one sentence "
            "that you are not registering a technician, and GO BACK to the last solving "
            "instruction — repeat it or answer their question about it. Do NOT end the call."
        )
    return out


def _case_step(state, rt) -> list[str]:
    """What the CASE decided this turn (wave 3): the one thing to achieve, and the words the
    equipment catalogue guarantees for this caller's device.

    The v1 packs reached the narrator through the pack's step hint; a v2 module reaches it
    here, which is why this section exists at all — without it the engine decided to
    instruct a reboot and the reply never said so (live probe, S6).
    """
    plan = state.turn.plan or {}
    rule = str(plan.get("rule") or "")
    if not rule.startswith("case."):
        return []
    say = plan.get("say") or {}
    goal, words = say.get("goal"), say.get("text")
    from .. import dialogue

    # A step not said yet is never swallowed by the wait (live 2026-10-14: the conclusion and
    # the offer were planned, the card said „the step waits", and neither was ever spoken).
    if dialogue.choose(state).move == dialogue.WAIT and state.case.step_said == state.case.step:
        # They are on their way / still doing it: the step waits, and saying it again under
        # „palauksiu" was the live 2026-10-12 mix-up („palauksiu… pažiūrėkite į panelę").
        # Nothing of the step is said, so nothing to check it against (`speak.node._checked`).
        say["fallback"] = None
        return ["THE STEP WAITS for them — do not say it again and give no new step."]
    out: list[str] = []
    if goal:
        out.append(f"PLAN GOAL — {goal}. Nothing else in this reply.")
    if say.get("lead"):
        out.append(
            f"SAY FIRST: „{say['lead']}“ — in your words, but the caller must hear that it did "
            "NOT help before the next step. Do not guess a new cause."
        )
    if words:
        # Precision beats style here: these words come from the equipment catalogue, so the
        # concrete action and the device must survive the paraphrase (full eval: the reboot
        # instruction lost the words "maitinimo laidą" when the model reworded it freely).
        out.append(
            f"SAY THIS STEP: „{words}“ — you may shorten it or lead with a short reaction, "
            "but KEEP the concrete action and the part of the device it names. Do not add "
            "steps of your own and do not replace it with a question."
        )
    out += _step_knowledge(state, rt)
    return out


def _step_knowledge(state, rt) -> list[str]:
    """Gilesnės žinios ŠIAM žingsniui, jei kortelė jų paprašė (`knowledge_need`, E3b).

    Kortelė sprendžia gedimą; žinių bazė ją papildo. Agentas klausia „kokios spalvos lemputė", ir
    jei klientas paklaus „kuri iš jų", atsakymas turi būti po ranka — ne improvizuotas.

    Paieška čia vyksta AGENTO poreikiu, ne kliento sakiniu, ir būtent todėl ji tiksli: išmatuota
    hit@1 90 % prieš 54 %. Žinia paduodama kaip ATSARGA, o ne kaip tai, ką reikia pasakyti — kitaip
    agentas skaitytų instrukciją tada, kai jos niekas neprašė.
    """
    need_text = _current_need(state)
    if not need_text:
        return []
    from ..knowledge_base import find
    from ..knowledge_need import from_card

    need = from_card(need_text, equipment=_equipment_of(state), problem=_service_of(state))
    found = find(need.words, equipment=need.equipment, problem=need.problem, limit=1)
    if rt is not None and getattr(rt, "tracer", None) is not None:
        rt.tracer.emit(
            "knowledge",
            asked_by="card",
            words=need.words[:60],
            found=found[0].source if found else "-",
        )
    if not found:
        return []
    # Atsargai pakanka kelių sakinių. Visa dalis (iki 700 simbolių) kiekviename tų žingsnių ėjime
    # tik ilgina kortelę ir atsakymą, o balse ilgesnis atsakymas kainuoja laiko: D5 pilname balso
    # rinkime dėl to prarado ėjimą ir tiketas nebeįvyko (2026-09-25).
    return [
        "DEEPER KNOWLEDGE for this step (use ONLY if the caller asks about it; do not read it "
        f"out on your own): [{found[0].title}] {found[0].text[:240]}"
    ]


def _current_need(state) -> str | None:
    """Ką šio ėjimo žingsnis deklaravo kaip savo žinių poreikį."""
    plan = state.turn.plan or {}
    need = (plan.get("action") or {}).get("knowledge_need") or (plan.get("say") or {}).get(
        "knowledge_need"
    )
    return str(need) if need else None


def _equipment_of(state) -> str | None:
    """Kliento įrangos lygis iš linijos rodmenų — tas pats tagas, kurį nešasi dokumentai."""
    signals = (state.diagnosis.verdicts.get("network") or {}).get("signals") or {}
    if not (signals.get("device_model") or signals.get("device_type")):
        return None
    from ..equipment import for_signals

    device = for_signals(signals)
    return device.level if device else None


def _tool_trouble(state, rt) -> list[str]:
    """A system we depend on did not answer this turn (wave 2c-4). The narrator must not
    report a check that never ran — it says what is unavailable, in its own words, and the
    plan's goal says what happens instead."""
    trouble = state.turn.tool_trouble
    if not trouble:
        return []
    line = phrase_or(trouble.get("say_key") or "", "")
    if not line:
        return []
    return [
        "A SYSTEM DID NOT ANSWER (do NOT say you checked anything, do not name the system "
        f"or the error): say this in your own words — „{line}“"
    ]


# --- what reached the caller's ear -------------------------------------------------------


def _delivery(state, rt) -> list[str]:
    """Voice delivery notes: a barge-in cut the reply, the caller spoke over it, or the
    question never went out. One-shot — each is consumed as it is rendered."""
    out: list[str] = []
    just = state.voice.just_said
    if just:
        state.voice.just_said = None
        out.append(
            f"YOU HAVE JUST SAID (the caller missed it earlier, the engine said it again): "
            f"„{just[:220]}“ — do NOT repeat any of it; go on with the rest of your reply."
        )
    from ..perceive.detectors import is_real_question

    if is_real_question(state.dialog.last_heard) and (
        state.voice.undelivered_tail or state.voice.unheard_question
    ):
        # The caller has moved on and asks something new: the words they missed are stale —
        # repeating them buried the answer (live 2026-10-29).
        import re

        asked = [
            x
            for x in re.split(r"(?<=[.!?])\s+", state.voice.unheard_question or "")
            if x.endswith("?")
        ]
        state.voice.undelivered_tail = None
        state.voice.unheard_question = None
        out.append(
            "THE CALLER ASKED A NEW QUESTION over your last reply: answer THAT. Do NOT repeat "
            "your earlier reply they did not hear"
            + (f" — only end with its question: „{asked[-1]}“" if asked else ".")
        )
    tail = state.voice.undelivered_tail
    if tail:
        state.voice.undelivered_tail = None
        out.append(
            f"NOT HEARD (the caller cut in): „{tail[:160]}“ — if it matters, say it again "
            "briefly in your own words."
        )
    unheard = state.voice.unheard_question
    if unheard:
        state.voice.unheard_question = None
        out.append(
            "YOUR QUESTION NEVER WENT OUT: the caller did not hear it (they cut in "
            "earlier), so their words are NOT an answer to it. React to what they said "
            f"first, then ask it anew in your own words (one „?“): „{unheard[:160]}“"
        )
    return out


def _acknowledge(state) -> list[str]:
    """The plain acknowledgement that makes the caller feel heard.

    On the fault path the ENGINE says what it heard (2026-11-06): only what it actually wrote
    into the ledger, in the fact's own prepared words, and only when that changes something
    (said out of turn, a correction, several facts). The perception's `understood` sentence is
    the model's internal summary — it stays in the trace and the archive, never in the reply:
    it was third-person („Klientas patikrino…") and could echo a fact the engine lost (S9).
    """
    if getattr(getattr(state, "case", None), "fault", None):
        heard = (state.turn.heard_said or "").strip()
        if not heard:
            return []
        return [
            f"ACKNOWLEDGE exactly this, in half a sentence („Supratau, {heard}“) — then continue "
            "with one question or step. Nothing else about what they said."
        ]
    understood = ((state.turn.understanding or {}).get("understood") or "").strip()
    if not understood:
        return []
    # The pass's summary is INTERNAL wording, often third-person about the caller; quoted
    # verbatim it became the agent's broadcast thought („Supratau — Paulius atliko veiksmą“
    # spoken TO Paulius). Then the instruction goes out without the quote.
    name = (state.identity.caller_name or "").strip()
    third_person = (bool(name) and name.lower() in understood.lower()) or any(
        m in understood.lower()
        for m in ("klientas", "klientė", "kliente", "naudotojas", "vartotojas")
    )
    if third_person:
        return [
            "ACKNOWLEDGE in half a sentence IN YOUR OWN WORDS, addressing the caller in the "
            "SECOND person („Supratau…“, „Gerai…“) — never quote an internal summary and "
            "never speak about the caller in the third person. Reflect only what they SAID; "
            "do not credit them with an action nobody reported (live 2026-09-28: the caller "
            "said „Galiu?“ and heard „Gerai, kad perkrovėte“)."
        ]
    return [
        f"ACKNOWLEDGE what you understood in half a sentence („{understood}“) — then "
        "continue with one question or step. Address the CALLER („Supratau — …“), never "
        "speak about them in the third person (NOT „Klientas sutinka…“)."
    ]


def _caller_confused(state) -> list[str]:
    confusion = (state.turn.understanding or {}).get("confusion")
    return [
        f"NOT UNDERSTOOD BY THE CALLER: {confusion} — explain in OTHER, simpler, "
        "everyday words; do not repeat the same sentence."
    ]


# --- the dialogue move (agent/dialogue.py chooses ONE) ---------------------------------------

_MOVE_LABEL = {
    "return": "answer briefly, then bring them back",
    "answer": "answer their question first",
    "wait": "say you will wait",
    "explain": "explain more simply",
    "clarify": "say what you heard and ask for the missing part",
    "check_in": "check in with them",
}


def _dialogue(state, rt) -> list[str]:
    """[acknowledgement] + [ONE dialogue move]; the goal follows further down the card.

    Before stage 5 every signal here wrote its own section, and up to five landed in one
    card — the model got „say you cannot advise" and „NEVER say you cannot advise" in the
    same turn. The chooser picks one; this only words it.
    """
    from .. import dialogue

    chosen = dialogue.choose(state)
    out: list[str] = []
    if chosen.ack == dialogue.ACK_CONFIRM:
        out += _reading_to_confirm(state)
    elif chosen.ack == dialogue.ACK_PLAIN:
        out += _acknowledge(state)
    if chosen.move == dialogue.NONE:
        return out
    words = _MOVE_WORDS[chosen.why](state, rt)
    if not words:
        return out
    out.append(
        f"THIS REPLY'S DIALOGUE MOVE — {_MOVE_LABEL[chosen.move]}; then the goal below. "
        "One question at most."
    )
    return out + words


def _answer_mid_fix(state, rt) -> list[str]:
    """A question while the fix runs: the written answer when there is one, then the SAME
    step — never „I cannot advise" (that line is for questions outside our area)."""
    said = _kb_answer(state, rt)
    lead = []
    if said and not said.startswith("(NOT SURE"):
        lead = [
            "THE CALLER ASKED HOW: answer in ONE or TWO sentences using ONLY this written "
            f"knowledge — {said} KEEP the concrete detail it names (an address like 192.168.0.1, "
            "a setting's name, where to look). Invent nothing."
        ]
    return lead + _question_mid_fix(state)


_MOVE_WORDS = {
    "side_topic": lambda state, rt: _side_topic(state, rt),
    "asked_how": lambda state, rt: _asked_how(state, rt),
    "question_mid_fix": _answer_mid_fix,
    "also_asked": lambda state, rt: _also_asked(state, rt),
    "asked_while_waiting": lambda state, rt: [_AWAITING["asked_while_waiting"]],
    "in_progress": lambda state, rt: [_AWAITING["in_progress"]],
    "did_not_follow": lambda state, rt: [_AWAITING["did_not_follow"]],
    "long_wait": lambda state, rt: [_AWAITING["long_wait"]],
    "caller_confused": lambda state, rt: _caller_confused(state),
    "unclear_answer": lambda state, rt: _unclear_case_answer(state),
    "recheck": lambda state, rt: _recheck_to_ask(state),
    "change_tactic": lambda state, rt: _stuck(state, rt),
    "not_understood": lambda state, rt: _stuck(state, rt),
    "quiet": lambda state, rt: _stuck(state, rt),
    "silence": lambda state, rt: _assist_the_caller(state),
    "still_on_step": lambda state, rt: _assist_the_caller(state),
}


# --- identification ----------------------------------------------------------------------


def _identification_notes(state, rt) -> list[str]:
    """Address notes the guards wrote this turn, the encouragement, the phone account, the
    proactive outage and the deterministically heard address parts."""
    s = state
    out: list[str] = []
    if state.turn.address_confirm_note:
        out.append(state.turn.address_confirm_note)
    # The failed lookup's per-level diagnosis: tell the caller what WAS found and ask to
    # correct only the missing part.
    if state.turn.address_lookup_note and not s.identity.customer_id:
        out.append(state.turn.address_lookup_note)
    if (
        not s.identity.customer_id
        and s.intake.problem_type
        and s.dialog.turn_count >= 4
        and not s.identity.profile.street.value
        and not state.identity.address_encouraged
    ):
        state.identity.address_encouraged = True
        out.append(
            "ADDRESS ENCOURAGEMENT (once, warmly): explain WHY you need the address — "
            "without it you cannot see the caller's line or check the fault. Hints: the "
            "contract may be in another family member's name; a street may have been "
            "renamed; the street and house number are enough. Ask what they know."
        )
    news = _news_facts(state, rt)
    if news:
        out.append(
            "THE NEWS YOU ALREADY TOLD — a question about the fault, when it will work or what "
            f"to do is answered briefly ONLY from these facts, never „not my area“: {news} If "
            "they get the notice that it is fixed and it still does not work, they should call us."
        )
    if state.closing.wrap_react_note:
        state.closing.wrap_react_note = False
        # What "they paid" means for the service is a business fact, so it is knowledge:
        # the demo says an hour, production says whatever is true — one locale line, no code
        # change (Andrius, 2026-09-23).
        paid = phrase_or("inform.billing_suspended.paid_just_now", "")
        out.append(
            "WRAP-UP PHASE: the business is done but the caller SAID something — react to "
            "THAT specifically: a name → welcome them warmly („Malonu!“); they PAID → "
            f"say exactly this and nothing more about timing: „{paid}“; a "
            "new problem → answer briefly. No long re-explanations. End with „Ar dar kuo "
            "galiu padėti?“."
        )
    if state.turn.reopen_note and not s.identity.customer_id:
        out.append(
            "THE CALLER CORRECTED US: they are calling about a DIFFERENT address than the "
            "one we resolved. Apologise in one sentence and ask for the address they are "
            "calling about (if they already said it — see HEARD ADDRESS and use it). Do not "
            "mention the previous address or its diagnosis again."
        )
    out += _phone_account(state, rt)
    if state.turn.db_address_note and not s.identity.customer_id:
        out.append(state.turn.db_address_note)
    if not s.identity.customer_id:
        from ..identification import extra_questions_guidance

        extra = extra_questions_guidance()
        if extra:
            out.append(extra)
    return out


def _phone_account(state, rt) -> list[str]:
    """The caller's number is in the DB: offer ITS address first — the number is already
    tied to it, so it reveals nothing new and saves the STT-fragile spoken house number.
    Every named part must match (or be unsaid): the same street with a DIFFERENT flat is
    someone else's address (observed: said butas 3, resolved butas 7)."""
    s = state
    from ..identification import offer_phone_address

    def fits(said, mine) -> bool:
        return not said or str(said).lower() == str(mine or "").lower()

    c = s.identity.phone_candidate
    if not (
        offer_phone_address()
        and not s.identity.customer_id
        and c
        and c.get("street")
        # A directive turn owns the moment — the ladder decides WHEN the offer happens.
        and not state.turn.directives.ident
        and not state.turn.directives.ticket
        # The offer comes AFTER the problem and the anamnesis — a garbled first utterance
        # must not trigger it.
        and s.intake.problem_type
        and fits(s.identity.profile.street.value, c.get("street"))
        and fits(s.identity.profile.house.value, c.get("house"))
        and fits(s.identity.profile.apartment.value, c.get("apartment"))
    ):
        return []
    flat = f", butas {c['apartment']}" if c.get("apartment") else ""
    return [
        f"PHONE ACCOUNT: the caller's number is registered at {c['address']}. Offer THIS "
        "address FIRST, before asking them to dictate anything: "
        f"„Ar skambinate dėl {c['street']} {c['house']}{flat}?“. A clean yes identifies them "
        "(the engine looks the address up). If they say a DIFFERENT address (someone "
        "else's — that is allowed), ask them to state the address where the fault is and "
        "take THAT."
    ]


# --- durable case facts --------------------------------------------------------------------


def _case_facts(state, rt) -> list[str]:
    """Identity, problem, ticket, and the closed-case states."""
    s = state
    out: list[str] = []
    if s.identity.customer_id:
        out.append(f"Customer ID: {s.identity.customer_id}")
    # The contract holder's name is NOT on the card (2026-10-14): a rule „never say it" did not
    # hold — the model asked „sutartis Giedriaus Giedraičio vardu?" on its own. What the model
    # never sees it cannot say; only the engine compares names.
    if s.identity.customer_address:
        out.append(f"Address: {s.identity.customer_address}")
    if s.intake.problem_type:
        out.append(f"Problem type: {s.intake.problem_type}")
    if s.intake.symptoms:
        parts = ", ".join(f"{k}={v}" for k, v in s.intake.symptoms.items())
        out.append(f"SYMPTOMS (the caller's — ask only what is missing): {parts}.")
    if s.ticket.ticket_id:
        out.append(f"Ticket: {s.ticket.ticket_id}")
    out += _debt_facts(state, rt)
    return out


def _case_closing(state, rt) -> list[str]:
    """How the case stands at its end: these lines tell the reply what to do."""
    s = state
    out: list[str] = []
    resolved_now = str((s.turn.plan or {}).get("rule") or "") == "case.resolved"
    if s.closing.case_closed and s.closing.is_complete and resolved_now:
        pass  # „veikia… viso gero": the PLAN GOAL says the result AND the goodbye (2026-10-13)
    elif s.closing.case_closed and s.closing.is_complete:
        out.append(
            "CALL OVER: the caller said goodbye / has nothing more. Say ONLY one short "
            "farewell („Ačiū, kad paskambinote. Geros dienos!“) and NOTHING else — no new "
            "questions."
        )
    elif s.closing.case_closed:
        out.append(f"CASE CLOSED (reason: {s.closing.closed_reason or 'resolved'}).")
        # An engine-registered ticket (consent-free escalate): ANNOUNCE it — never ask
        # permission or offer to register again.
        if s.closing.closed_reason == "registered" and s.ticket.ticket_id:
            out.append(
                "REGISTERED: the fault is already registered (the engine did it). Say in one "
                "sentence that you registered the fault and colleagues will get in touch and "
                "explain in more detail. Do NOT ask for consent, do NOT offer to register "
                "again, do not read the ticket ID."
            )
        # Just resolved: confirm briefly, then OFFER one more thing and WAIT — the engine
        # ends the call once the caller declines.
        # v1 gated this on `resolution.procedure`, so it never showed after `case.resolved`
        # (wave 10, S7).
        if s.closing.closed_reason == "resolved" and s.case.fault:
            out.append(
                "SOLVED: the caller confirmed the internet works. Be glad briefly and ask "
                "„Ar dar kuo nors galiu padėti?“. Do NOT say goodbye yet, do NOT ask about "
                "equipment, do NOT ask them to check again."
            )
    return out


def _debt_facts(state, rt) -> list[str]:
    """The debt figures of a suspended service are OURS to state — they explain why the
    internet is off (live: „kokia skola?“ got „nematau… buhalterija“). Only billing
    DISPUTES go to customer service."""
    from ..faults import verdict_flag

    net = state.diagnosis.verdicts.get("network") or {}
    if verdict_flag(net.get("reason"), "inform") != "debt":
        return []
    debt = (net.get("signals") or {}).get("billing_debt") or {}
    if not debt.get("amount"):
        return []
    from ..contract.locale import lang

    bits = [f"skola {lang().money(float(debt['amount']))}"]
    months = lang().months(debt.get("months") or [])
    if months:
        bits.append(f"už {months}")
    last_payment = lang().date(debt.get("last_payment"))
    if last_payment:
        bits.append(f"paskutinis mokėjimas gautas {last_payment}")
    return [
        "DEBT FACTS (asked about the sum or the months — SAY these numbers, they are in "
        "your system): "
        + "; ".join(bits)
        + ". After payment the service comes back automatically within an hour. Send them to "
        "customer service ONLY for invoice disputes or a breakdown; never offer to connect "
        "them to any department — you have no such service."
    ]


# --- the dialogue's own state ----------------------------------------------------------------


def _dialogue_state(state, rt) -> list[str]:
    """What the call stands on beyond the move: the whole address heard so far, an announced
    outage, the line's proof, the sum-up, the last chance, plain-words requests."""
    s = state
    out: list[str] = []
    # Once stuck AND still unidentified, hand over EVERYTHING the caller said: VAD/STT
    # splits and garbles spoken numbers, and no single turn resolves — the whole buffer
    # lets the model infer the intended address.
    if (
        not s.identity.customer_id
        and s.dialog.stuck_count >= 1
        and len(s.intake.heard_utterances) >= 2
    ):
        recent = " | ".join(s.intake.heard_utterances[-8:])
        out.append(
            f'ALL HEARD (reconcile): the caller has said these pieces so far: "{recent}". '
            "STT may have split or garbled a spoken number („šešiasdešimt“ 60 can arrive as "
            "„šešias dešimt“ and mis-parse to 10). Infer the MOST LIKELY full address from "
            "everything above (prefer the latest correction) and say it back for a yes/no "
            "confirmation — do not make the caller repeat again if you can reasonably infer it."
        )
    if s.diagnosis.outage_reported and not s.closing.case_closed:
        out.append(
            "OUTAGE ANNOUNCED for this street — that IS the final answer. Do NOT ask for the "
            "house or flat, do NOT diagnose, do NOT suggest power or cables. Answer the "
            "caller's questions about the outage (time, progress, compensation). When they "
            "understand / will wait — say goodbye; the engine closes the call."
        )
    out += _proof_to_tell(state)
    out += _summary_to_tell(state)
    out += _one_more_chance(state)
    if s.dialog.clarity_level == "basic" and not s.closing.case_closed:
        out.append(
            "PLAIN WORDS: the caller said they do not follow technical words. Speak "
            "VISUALLY, no jargon, ONE action at a time. Instead of terms say: routeris = "
            "„dėžutė su lemputėmis“; the WAN/internet socket = „lizdas, į kurį įkištas "
            "kabelis, ateinantis iš sienos, dažnai atskiras ir pažymėtas Internet“; LAN = "
            "„kiti lizdai šalia, į kuriuos jungiami namų įrenginiai“; MAC = „įrenginio "
            "numeris mūsų sistemoje“. Say WHERE to look („routerio galinėje pusėje“), not "
            "only WHAT."
        )
    return out


def _stuck(state, rt) -> list[str]:
    """The caller's last reply did not advance us: acknowledge, narrow, change tactic —
    never loop the same question. The account-code tactic belongs to identification only."""
    s = state
    if s.dialog.stuck_count >= 2 and not s.identity.customer_id:
        return [
            "STUCK: do NOT repeat the same question. Change tactic — offer the account code "
            "(„Gal turite abonento kodą nuo sąskaitos?“). Promise no registration — the "
            "engine decides that."
        ]
    if s.dialog.stuck_count >= 2:
        return [
            "STUCK: do NOT repeat the same question. Rephrase it differently — a smaller, "
            "simpler question. Promise no registration or technician — the engine decides "
            "that. Do NOT ask for the account code — the caller is already identified."
        ]
    if s.dialog.stuck_count != 1:
        return []
    extra = (
        " You asked the previous question word for word — you MUST rephrase it."
        if state.dialog.last_reply_repeated
        else ""
    )
    if s.dialog.last_heard:
        # We DID hear them — we just could not use it. Never say „neišgirdau“ here.
        #
        # The example used to end in „nesupratau GATVĖS“, and on 2026-09-30 the model said
        # exactly that three times — while the caller was unplugging a router and later
        # dictating a phone number, with the address long since confirmed. An example in a
        # directive becomes a sentence in the call, so it names nothing concrete now: what
        # was unclear is THIS turn's own question.
        return [
            f"DID NOT UNDERSTAND (but heard!): the caller just said „{s.dialog.last_heard}“ "
            "and it did not give what is needed. Do NOT say „neišgirdau“ — say what you heard "
            "and name, IN YOUR OWN WORDS, the part of YOUR OWN LAST QUESTION that is still "
            "missing, then ask only for that. Never ask for something you did not ask for "
            "this turn (an address that is already confirmed, a name you already have). If "
            "the caller is actually talking ABOUT SOMETHING ELSE (asking, clarifying) — "
            "answer THAT instead of repeating your question." + extra
        ]
    # Silence. They may be listening or thinking, so do not apologise at them —
    # „neišgirdau“ after they said nothing reads as if THEY failed.
    return [
        "SILENCE (the caller said nothing): do NOT say „neišgirdau“ — they may just be "
        "listening or thinking. Calmly, without apologising, ask for what is needed (e.g. "
        "the street), or check in with „Ar mane girdite?“. Do not rush." + extra
    ]


def _assist_the_caller(state) -> list[str]:
    """Agento repertuaras, kol kliento atsakymo dar nėra — ir tylos kelias.

    Andrius (2026-10-05): *„vieni klientai padarys iš karto, kitiems gal reikės padėti ir 10
    klausimų… jei klientas tyli, reikia suprasti kodėl: nežino, ką pasakyti, ir pan.
    Pasiteirauti, pasitikslinti — panašiai kaip identifikacijoje: klausiame, tiksliname,
    paaiškiname, kodėl ta informacija svarbi."*

    Tad eilė yra agento, ne kliento: perfrazuoti → mažiausia dalis → kaip surasti IR kodėl to
    reikia. Kol klientas dirba, ši eilė tiesiog eina giliau — niekas nenutraukiama.
    """
    from ..contract import limits

    case = state.case
    if not case.in_progress or state.closing.case_closed:
        return []
    out: list[str] = []
    if case.silence_asks:
        # Tyla NĖRA tuščias ėjimas. Pirma — ar jis dar čia ir kaip sekasi; paskui — kodėl to
        # prašome (žmogus, kuris žino, kodėl, atsako geriau).
        if case.silence_asks == 1:
            out.append(
                "SILENCE: they said nothing. Do NOT repeat the instruction and do NOT apologise "
                "at them — ask warmly whether they are still there and how it is going („Ar "
                "pavyksta? Gal pasakykite, ką matote“). Nothing else in this reply."
            )
        else:
            out.append(
                "STILL SILENT: now say WHY you need this and what it changes, in one short "
                "sentence, then ask the smallest possible question about it (something they can "
                "answer with yes or no). Do NOT mention a technician yet."
            )
    elif case.waits >= limits.get("waits_before_help"):
        out.append(
            "THEY ARE STILL ON THIS STEP: do not say the same sentence again. Go one level "
            "DEEPER: name WHERE to look and what the thing looks like, break the step into the "
            "smallest piece they can confirm, and say in half a sentence why it matters. They "
            "are working with you — do NOT hurry them, do NOT conclude anything, and do NOT "
            "offer a technician while they are still trying."
        )
    return out


def _one_more_chance(state) -> list[str]:
    """Nepavyksta išsiaiškinti — pasakom tai sąžiningai ir duodam dar vieną šansą.

    Andrius (2026-10-05): *„agentas gali pasakyti, kad mums nepavyksta surasti routerio, jūs
    negalite pasakyti — klientas turi dar šansą pabandyti… dar vienas šansas visada, kad
    išvengtume, kai agentas nesuprato arba klientas nesuprato, ko nori agentas."*
    """
    told = state.turn.directives.last_chance
    if not told:
        return []
    what = told.get("kas") or "to, ko reikia"
    why = f" Why it matters: {told['kodel']}." if told.get("kodel") else ""
    return [
        f"WE ARE NOT GETTING THERE — say it plainly and give ONE more try: name what we could "
        f"not establish together ({what}), without blaming them.{why} Then ask them to try that "
        "one thing once more. Promise nothing about a technician or a registration — if it "
        "does not work, the engine decides what comes next."
    ]


def _also_asked(state, rt) -> list[str]:
    """Klientas atsakė ir tame pačiame sakinyje paklausė, o ėjimą paliko Case (9 banga, T2).

    Gyvai 2026-10-07: „Gerai, ačiū, veikia. Alio, kada dėl routerio paskambinsit?" — klausimas
    paėmė visą ėjimą, Case išvada nukrito, o modelis pažadėjo „užregistruosiu jūsų klausimą".
    Klausimas „kaip…" gauna žinių bazės atsakymą, kaip ir perduotame ėjime (eval K1).
    """
    if not state.turn.also_asked:
        return []
    heard = (state.dialog.last_heard or "").strip()
    said = _kb_answer(state, rt)
    if said and not said.startswith("(NOT SURE"):
        return [
            f"THE CALLER ALSO ASKED („{heard}“): answer it FIRST in ONE or TWO sentences using ONLY "
            f"this written knowledge — {said} KEEP the concrete detail it names (an address like "
            "192.168.0.1, a setting's name, where to look). Invent nothing and promise no "
            "registration. Then do what this reply is for (below)."
        ]
    return [
        f"THE CALLER ALSO ASKED SOMETHING („{heard}“): answer it FIRST in ONE short sentence from "
        "what you already know. If it is not yours to know (a date, a price, when someone will "
        "call), say plainly that the colleague who takes it over will tell them — invent no date "
        "and promise no registration of your own. Then do what this reply is for (below)."
    ]


def _question_mid_fix(state) -> list[str]:
    """Klientas paklausė, o gedimo sprendimas VYKSTA: atsakom ir tęsiam tą patį žingsnį.

    Gyvai 2026-10-02 (tiltas): į „laukiu, sakykit kada" atsakymą pasiėmė klausimo perdavimas, ir
    naratorius prisigraibė žinių ribos frazės — klientas išgirdo *„deja, negaliu patarti, kaip tai
    padaryti"* kaip tik tada, kai pririšimas buvo sėkmingas. Riba yra MŪSŲ srities klausimams, ne
    sprendimo viduriui.
    """
    rule = str((state.turn.plan or {}).get("rule") or "")
    if rule != "dialog.question_passthrough" or not state.case.in_progress:
        return []
    nxt = _next_step_words(state)
    if nxt:
        state.case.step_said = state.case.step
    tail = (
        f" Then continue with THIS step, word for word: „{nxt}“."
        if nxt
        else " Then say what you are waiting for — do not invent a new step."
    )
    return [
        "THEY ASKED SOMETHING WHILE THE FIX IS IN PROGRESS: answer it in ONE short sentence from "
        "what you already know." + tail + " NEVER say you cannot advise or that you will register "
        "the problem instead — the fix is running, and that phrase belongs to questions outside "
        "our area."
    ]


def _summary_to_tell(state) -> list[str]:
    """IŠVADA prieš registraciją — tai, ką klientas atsimins.

    Andrius (2026-10-02): *„patikrinome routerį, lemputės nedega, maitinimas ateina, laikinai
    prijungėme kitą įrenginį — internetas laikinai veiks, kol nepakeisime routerio… pasakyti, ką
    padarėme ir kodėl registruojame. Tai svarbu klientui: jis atsimins galutinį pokalbį, ir jei
    gedimo nepavyko išspręsti dėl jo atsisakymo, tai irgi turi būti pasakyta."*
    """
    told = state.turn.directives.summary or (
        None if state.case.summary_said else state.case.summary
    )
    if not told:
        return []
    state.case.summary_said = True  # klientui sakoma vieną kartą; duomenys lieka tiketui
    parts = [f"WHAT WE DID: {told['padaryta']}" if told.get("padaryta") else ""]
    if told.get("isvada"):
        parts.append(f"WHAT IT MEANS: {told['isvada']}")
    if told.get("dabar"):
        parts.append(f"WHAT WORKS NOW: {told['dabar']}")
    if told.get("nepavyko"):
        parts.append(f"WHAT WE COULD NOT DO (say it plainly, no blame): {told['nepavyko']}")
    callback = _callback_only(state)
    if told.get("kodel") and not callback:
        parts.append(f"WHY A TECHNICIAN: {told['kodel']}")
    body = " · ".join(part for part in parts if part)
    # Linija rodo, kad veikia, o klientas sako, kad ne: ne meistras — kolega peržiūrės ir
    # perskambins (Andrius, 2026-10-22).
    handover = (
        "that the line shows it working but it does not work for them, so you are registering "
        "it for a colleague who will review it and call back — do NOT promise a technician"
        if callback
        else "that you are registering a technician"
    )
    return [
        "SUM UP THE CALL BEFORE REGISTERING — this is what the caller will remember. "
        f"{body}. At most THREE short sentences, in this order: what we did, what it means / "
        f"what works now, and {handover}. No greeting, no new "
        "question, do NOT ask for contact details in this reply — that is the next turn."
    ]


def _callback_only(state) -> bool:
    """This registration is a call-back by a colleague, not a technician."""
    from ..ticket_types import callback_only

    why = state.ticket.reason or (state.case.facts or {}).get("_escalate_why")
    return callback_only(state.case.fault, why)


def _recheck_to_ask(state) -> list[str]:
    """Klientas tai jau užsiminė pakeliui, bet šis klausimas patvirtina hipotezę — tad
    patikslinam, o ne klausiam tuščiai. Gyvai 2026-10-02 iš „dėžutė atrodo kaip be maitinimų"
    buvo padarytas faktas, ir maitinimo klausimas praleistas (7d banga)."""
    told = state.turn.directives.recheck
    if not told or not told.get("faktas"):
        return []
    if told.get("nedrąsiai"):
        # 2026-11-06: they said it earlier WITH DOUBT („lyg ir įjungtas") — ask them to look.
        return [
            f"THEY SAID IT EARLIER, UNSURE ({told['faktas']}) — say what they told you and ask "
            "them to LOOK now and tell you what they see. Never „ar tikrai?“ — they would not know."
        ]
    return [
        f"THEY ALREADY MENTIONED IT IN PASSING ({told['faktas']}) — but this question is what the "
        "diagnosis stands on, so CONFIRM it instead of asking blankly: name what you heard and "
        "ask them to check it for certain („jūs sakėte… patikslinu: ar…“)."
    ]


def _proof_to_tell(state) -> list[str]:
    """Linija jau rodo, kad veiksmas suveikė — tai pasakoma, ir klientas paprašomas patikrinti.

    Gyvai 2026-10-02: po pririšimo telemetrija rodė įrenginį ir srautą, bet klientas apie tai
    neišgirdo nė žodžio — iš karto gavo „telefonu neišspręsime". Andrius (2026-09-28):
    *„įsitikinti, ar problema išspręsta."*
    """
    told = state.turn.directives.proof
    if not told or not told.get("faktai"):
        return []
    return [
        f"THE LINE NOW SHOWS IT WORKED: {told['faktai']}. Say that FIRST, in your own words and "
        "plainly (what you see on the line), then ask them to check on their own device — „ar "
        "jums jau veikia?“. Do NOT close the call and do NOT register anything in this reply: "
        "the caller's own answer decides what happens next."
    ]


def _reading_to_confirm(state) -> list[str]:
    """Atsakymą perskaitė modelis vidutiniu pasitikėjimu — pasakom, ką supratom.

    Tai ne papildomas klausimas: patvirtinimas įsiterpia į tą patį atsakymą („Supratau —
    lemputės nedega. Tada patikrinkim maitinimą…"), kad klientas galėtų pataisyti, o agentas
    neapsimestų tikras. Slenksčiai — `limits.yaml` (7 banga).
    """
    said = getattr(state.turn, "confirm_reading", None)
    if not said or state.closing.case_closed:
        return []
    return [
        f"SAY WHAT YOU UNDERSTOOD FIRST: you read their answer as „{said}“, but not with full "
        "certainty — open the reply by naming it in your own words („Supratau — {said}.“) so "
        "they can correct you, then go on with what this reply is for. If they correct it, the "
        "correction wins.".replace("{said}", said)
    ]


def _unclear_case_answer(state) -> list[str]:
    """Hipotezę patvirtinantis klausimas negavo atsakymo — perklausiama paprastai.

    Gyvai 2026-10-01: į „ar interneto lemputė dega?" klientas atsakė ne apie lemputę, o
    agentas tai užskaitė ir nuėjo prie maitinimo laido — gedimas tuomet konstatuotas be to,
    ką hipotezė turėjo patvirtinti. Dabar žingsnis stovi, o atsakymas perklausiamas dviem
    pasirinkimais, kad klientui būtų lengva atsakyti.
    """
    if state.case.unclear != state.case.step or state.closing.case_closed:
        return []
    return [
        "ANSWER WAS NOT CLEAR (and this question is the one the diagnosis stands on): the "
        "caller said something, but NOT what you asked. Do NOT move on, do NOT conclude "
        "anything from it, do NOT repeat the same sentence. Say what you heard, then ask the "
        "SAME thing as a simple choice of two („Tai lemputė dega ar nedega?“) so it is easy "
        "to answer. If they are asking something instead — answer that first, then ask again."
    ]


# Why the turn did not move us on — so the reply answers what the caller actually did instead
# of re-asking the same sentence.
_AWAITING = {
    "in_progress": (
        "THE CALLER IS STILL DOING IT: they said they are going / fetching / about to — "
        "it is NOT done yet. Briefly confirm that you will wait („Gerai, palauksiu — "
        "pasakykite, kai būsite pasiruošęs“) and WAIT. Do NOT repeat the instruction, do "
        "NOT assume it failed, do NOT move on."
    ),
    "asked_while_waiting": (
        "THE CALLER ASKED SOMETHING: answer their question simply first, then gently "
        "return to what you asked for. Never repeat your question without answering."
    ),
    # Antros pakopos („2+ kartus nesupranta — imk mažiausią įmanomą dalį, paskui siūlyk
    # meistrą") čia nebėra: ji skaitė `dialog.step_confusions`, kurio v2 niekada nerašė, ir dar
    # siūlė meistrą tuo metu, kai klientas dirba — o 8 banga būtent tai uždraudė. Pakopą dabar
    # veda `case.stall` per `_assist_the_caller`.
    "did_not_follow": (
        "THE CALLER DID NOT FOLLOW: do NOT repeat the same words. Break this step into "
        "a SMALLER one — first lead them to WHERE to look and what it looks like, and "
        "ask for that one thing only."
    ),
    "long_wait": (
        "LONG WAIT: several turns without progress. Check in like a human, ask how it is "
        "going and where they are („Ar pavyksta rasti? Gal pasakykite, ką matote“). Promise "
        "no registration — the engine decides that."
    ),
}


# --- what we believe and what is settled ------------------------------------------------------


def _caller_pending(state) -> bool:
    """The identification ladder's last rung: the caller-intro question is owed this reply,
    so the deferred check result and the findings stay out of it."""
    return bool(
        state.identity.customer_id
        and state.identity.result_pending
        and not state.identity.caller_name
    )  # --- the one instruction for this reply --------------------------------------------------------


def _open_question(state, lines: list[str]) -> list[str]:
    """One open question, and it is the engine's (2026-10-14).

    Live call 2: the card had no PLAN GOAL, the model filled the gap with „ar visame bute?",
    and the caller's „Taip" was booked as the answer the Case awaited (reachable). When nothing
    on the card says what to ask, the open Case question is repeated — never a new one.
    """
    if not getattr(state.case, "fault", None):
        return []
    if any(
        line.startswith(("PLAN GOAL", "SAY THIS STEP", "THE STEP WAITS", "NUMBER READ-BACK"))
        for line in lines
    ):
        return []
    asked = state.case.awaiting and state.case.step_said == state.case.step
    words = _next_step_words(state) if asked else ""
    if words:
        return [
            f"OPEN QUESTION — still waiting for: „{words}“. If this reply asks anything, it "
            "asks THIS; never a question of your own."
        ]
    return ["NO QUESTION of your own in this reply — the engine decides what is asked next."]


def _plan_goal(state, rt) -> list[str]:
    """The goal directives the rules composed this turn: the identification moment, the
    ticket question, the recap, the findings, the evidence question. Normally exactly one
    of them is set, and it is what this reply must achieve."""
    out: list[str] = []
    out += _goal_secondary_problems(state, rt)
    out += _goal_resync(state, rt)
    out += _goal_caller_intro(state, rt)
    out += _goal_identification(state, rt)
    out += _goal_ticket(state, rt)
    out += _goal_holder_clarify(state, rt)
    _mark_written_step_said(state)
    out += _goal_recap_and_findings(state, rt)
    return out


def _goal_secondary_problems(state, rt) -> list[str]:
    """Before the goodbye the agent asks back about the OTHER complaints heard mid-call;
    they are already on the ticket."""
    s = state
    if not (s.closing.case_closed and getattr(s.intake, "secondary_problems", None)):
        return []
    rechecks = [x for x in s.intake.secondary_problems if x.get("source") == "dependency"]
    if rechecks and not rechecks[0].get("asked"):
        rechecks[0]["asked"] = True  # one-shot: the caller answers it once
        label = phrase_or(f"service_label.{rechecks[0].get('service')}", "")
        return [
            "PLAN GOAL — RE-CHECK THE SERVICE THEY CALLED ABOUT: the fix was on the "
            f"connection their {rechecks[0].get('service')} depends on. Ask whether "
            f"it works now (e.g. „Ar {label} dabar veikia?“) before saying goodbye."
        ]
    others = [x for x in s.intake.secondary_problems if x.get("source") != "dependency"]
    if not others:
        return []
    topics = "; ".join(f"„{x['text']}“" for x in others)
    return [
        "PLAN GOAL — SECONDARY PROBLEMS (ask before saying goodbye): the caller mentioned "
        f"{topics}. Ask whether it is still relevant; say it was passed to the technician "
        "(already on the registration)."
    ]


def _goal_resync(state, rt) -> list[str]:
    """Return after a detour: re-anchor from the LEDGER, never improvise a fresh diagnostic
    (live: „ar prijungtas prie maitinimo?“ re-asked after a detour while all three facts
    were already established)."""
    if not state.dialog.resync_note:
        return []
    state.dialog.resync_note = False
    established = ""
    if state.diagnosis.evidence:
        from ..evidence import summary_lt

        established = summary_lt(state.diagnosis.evidence)
    return [
        "PLAN GOAL — BACK TO SOLVING (after the detour): in one sentence remind where we "
        + (f"are — established: {established} — " if established else "are ")
        + "and continue from the CURRENT goal below. Ask NOTHING again that is already established; if the conclusion is clear "
        "— say it and offer the solution."
    ]


def _goal_caller_intro(state, rt) -> list[str]:
    """The caller just introduced themselves — accept warmly, once."""
    from ..decide.rules.head import name_welcome_due

    if not name_welcome_due(state):
        state.identity.caller_name_heard = False
        return []
    state.identity.caller_name_heard = False
    name = state.identity.caller_name
    if not name or name == "nenurodyta":
        return []
    return [
        f"THE CALLER INTRODUCED THEMSELVES: open with a warm welcome — „Malonu, {name}!“ (or "
        "similar) — and carry on with your thought."
    ]


def _goal_identification(state, rt) -> list[str]:
    """The identification moment: the address offer, the problem gate, the address ask."""
    s = state
    idd = state.turn.directives.ident
    if not idd:
        return []
    out: list[str] = []
    # The opening already said WHEN it broke — the caller must HEAR they were heard, one
    # short acknowledgement before the address ask, never a repeated „kada dingo?“.
    if state.intake.opening_heard_note:
        state.intake.opening_heard_note = False
        when = (
            phrase_or(f"anamnesis.when.{s.intake.anamnesis_when}", s.intake.anamnesis_when)
            if s.intake.anamnesis_when
            else phrase_or(
                f"anamnesis.trigger.{s.intake.anamnesis_trigger}", s.intake.anamnesis_trigger
            )
            if s.intake.anamnesis_trigger
            else ""
        )
        out.append(
            "THE CALLER ALREADY SAID when it broke"
            + (f" („{when}“)" if when else "")
            + " — show in a couple of words that you heard it (e.g. „Aišku — nuo vakar.“), and "
            "do NOT ask when it broke."
        )
    if idd["kind"] == "address_offer":
        # No jump: first a short reaction to what the caller JUST said, then the bridge into
        # the address. The question's core stays word for word — the deterministic confirm
        # guard keys off it.
        problem = phrase_or(f"problem_label.{s.intake.problem_type or ''}", "")
        heard = f" („Suprantu — {problem}.“)" if problem else ""
        out.append(
            "PLAN GOAL — IDENTIFICATION STEP: with the first SHORT sentence show that you "
            f"heard what the caller said{heard}, then bridge — the check needs the address — "
            f"and the question's core WORD FOR WORD: „Ar skambinate dėl {idd['adresas']}?“ Do "
            "not change the address. Whole reply example: „Suprantu — dingo internetas. "
            f"Patikrinsiu liniją — ar skambinate dėl {idd['adresas']}?“"
        )
    elif idd["kind"] == "problem_gate":
        out.append(
            "PLAN GOAL — PROBLEM GATE: the caller has not named a clear problem in OUR area. "
            "YOUR COMPETENCE: you solve ONLY internet and TV technical faults — invoices, "
            "contracts and other matters you do NOT solve, and you say so openly. Find out "
            "whether they have an internet or TV problem. If the topic is not yours (an "
            "invoice, „vaikai neklauso“) — name the boundary politely and ask whether there is "
            "a connection or TV problem. If the caller ASKS something — answer in one sentence "
            "and ask about the problem again. Do NOT ask for the address and check nothing. "
            f"(Backup: „{idd['fallback']}“)"
        )
    else:
        out.append(
            "PLAN GOAL — IDENTIFICATION STEP: explain that a check down to the flat needs the "
            f"address, and ask ONLY for the address. (Backup: „{idd['fallback']}“)"
        )
    return out


def _goal_holder_clarify(state, rt) -> list[str]:
    """Vardas nesutampa su sutarties vardu, o klientas apie sutartį nieko nesakė.

    Andrius (2026-10-01): *„pasimetė vardo patikslinimas."* Patikslinimas čia PRISIDEDA prie
    šio ėjimo atsakymo, o ne jį pakeičia: eval'e tas pats klausimas kaip atskiras atsakymas
    atėmė avarijos žinią, „televizijos paslaugos sutartyje nėra" ir atvirą tiketą. Sakinys
    duodamas tiksliai — sutarties vardas NIEKADA negarsinamas, todėl formuluotė nėra laisva.
    """
    s = state
    # 2026-10-14 (Andrius): identification ends before the finding is told — the clarification
    # is its own scripted turn (decide/rules/reply.py), never a question riding along.
    if True:
        return []
    if not (s.identity.holder_clarify_open and s.identity.holder_clarify_soft):
        return []
    if s.identity.holder_clarify_asked or s.closing.case_closed:
        return []
    from ..contract.locale import phrase

    s.identity.holder_clarify_asked = True
    from ..decide.question import register as _q_register

    _q_register(state, rt, "ident", "holder_clarify")
    rt.tracer.emit("decision", intent="holder_name", action="clarify_ask", soft=True)
    return [
        "END WITH THIS QUESTION (the name does not match the contract): say it WORD FOR WORD — "
        f"„{phrase('identification.holder_mismatch_clarify')}“ — after whatever this reply is "
        "about; it is the reply's ONE question, so ask nothing else. NEVER say the name that is in our system, and do not drop what this "
        "reply had to say."
    ]


def _goal_ticket(state, rt) -> list[str]:
    """The ticket dialogue's question moments — the engine owns the stages and the capture;
    only the WORDING is free."""
    td = state.turn.directives.ticket
    if not td:
        return []
    from ..decide.rules.ticket import ticket_need

    if td["kind"] == "phone_intro":
        if state.case.summarised:
            # Išvada ką tik nuskambėjo savo ėjimu — kartoti „kodėl" reikštų tą patį du kartus.
            goal = (
                "you have JUST summed up what was done and why it is registered — do NOT "
                "repeat it. Ask ONE thing only: whether the number they are calling from suits "
                "for contact"
            )
        elif _callback_only(state):
            goal = (
                "say that the line shows it working but it does not work for them, and that a "
                "colleague will review it and call back (no technician); ask ONE thing only: "
                "whether the number they are calling from suits for contact"
            )
        elif state.resolution.bridge_bound:
            goal = (
                "give the good news — the internet works through the computer for now — and "
                "that you are registering a technician for a new router; ask ONE thing only: "
                "whether the number they are calling from suits for contact"
            )
        else:
            goal = (
                f"tell them this cannot be solved over the phone ({ticket_need(state, rt)}) and "
                "that you are registering a technician; ask ONE thing only: whether the number "
                "they are calling from suits for contact"
            )
    elif td["kind"] == "hours":
        # The LLM echoed the just-captured number back with the „iš kurio skambinate“
        # template — the number is DONE, this turn is hours only.
        goal = (
            "ask ONE thing only: when it is most convenient for the caller to be called. The "
            "number is ALREADY captured — do not mention or ask it again"
        )
    else:
        goal = "ask ONE thing only: whether the number the caller is calling from suits for contact"
    return [
        f"PLAN GOAL — TICKET STEP: {goal}. The registration has NOT happened — say "
        f"„užregistruosiu“, never „užregistravau“. (Backup: „{td['fallback']}“)"
    ]


def _next_step_words(state) -> str:
    """The card's OWN next step, worded for this caller — or "" when there is none."""
    from .. import modules
    from ..contract import cards as catalog

    card = catalog.card(getattr(state.case, "fault", None))
    solution = getattr(state.case, "solution", None)
    if card is None or solution is None:
        return ""
    steps = card.solution[solution].steps
    index = getattr(state.case, "step", 0)
    if not 0 <= index < len(steps):
        return ""
    call = steps[index]
    plan = modules.plan_step(call)
    return (modules.question_of(call) or (plan.text if plan else "") or "").strip()


def _instruction_turn(state) -> bool:
    """Is this turn's own goal something the caller must DO?

    Then the finding shares the reply with an instruction, and the instruction is the part
    that must survive: with the full list of what we checked the reply ran to 291 characters
    and the guard cut the instruction off (voice eval C2, 2026-09-23).
    """
    rule = str((state.turn.plan or {}).get("rule") or "")
    return rule.startswith("case.") and rule not in ("case.escalate", "case.resolved")


def _telling_facts(seen: str, short: bool) -> str:
    """The facts as the finding names them — the two most telling when the reply is shared.

    The last conditions a card names are the ones that decide it ("įrenginys matomas, bet
    srautas nevaikšto"), so a shortened finding keeps the END of the list, not its start.
    """
    parts = [p for p in seen.split(", ") if p]
    if not short or len(parts) <= 2:
        return seen
    return ", ".join(parts[-2:])


def _goal_recap_and_findings(state, rt) -> list[str]:
    """The recap reads the gathered facts back in the speaker's own words; the findings
    moment states what was established, the conclusion and the choice."""
    out: list[str] = []
    rd = state.turn.directives.recap
    if rd:
        out.append(
            f"PLAN GOAL — CHECK BACK: did you understand it right — {rd['faktai']}. End with a "
            "confirming question („ar taip?“)."
        )
    fd = state.turn.directives.findings
    if not fd and state.case.finding:
        # The Case worked out a finding on a turn another rule owned (the name question, the
        # ticket intro). It is said WITH this reply — a caller who hears "telefonu
        # neišspręsime" without knowing what we found has been told nothing (Andrius,
        # 2026-09-23). One line, before this turn's own goal.
        pending = state.case.finding
        state.case.finding = None
        instructing = _instruction_turn(state)
        seen = _telling_facts(pending["faktai"], instructing)
        head = f"{seen} — {pending['isvada']}" if seen else pending["isvada"]
        unchecked = (
            ""
            if instructing or not pending.get("prielaida")
            else f" We could not check this together: {pending['prielaida']}."
        )
        # When this turn has no instruction of its own, the reply must STOP after the
        # finding. Live 2026-09-30 (dhcp_silent): the finding landed on the name turn, the
        # turn had no goal, and the model filled the silence with „perkraukite routerį" —
        # a step this card does not have at all (its fix is the written procedure).
        # Live 2026-09-30 (dhcp_silent): the finding landed on the name turn, the turn had no
        # step of its own, and the model filled the silence with „perkraukite routerį" — a step
        # this card does not have at all (its fix is a written procedure). So either the
        # card's OWN next step is named here, or nothing is.
        nxt = _next_step_words(state)
        if nxt:
            # Klausimas nuskamba ŠIAME atsakyme, nors ėjimą pasiėmė identifikacija — tad ir
            # pažymim. Gyvai 2026-10-02: „ar galite prieiti prie routerio?" nuskambėjo
            # identifikacijos atsakyme, žymė neatsirado, kliento „galiu prieiti" buvo atmestas
            # („klausimo juk nebuvo"), ir tas pats klausimas nuskambėjo antrą kartą (7e banga).
            state.case.step_said = state.case.step
        nothing_yet = (
            ""
            if instructing
            else (
                f" If you end with something for the caller to do, it must be THIS and nothing "
                f"else: „{nxt}“."
                if nxt
                else " This turn has NO step of its own: say what we found and STOP — do not "
                "ask them to do anything, and do not invent a next step."
            )
        )
        tail = (
            " Then this turn's own goal — that is the part the caller must act on, so it must "
            "survive: keep the whole reply to two sentences."
            if instructing
            else ""
        )
        out.append(
            f"PLAN GOAL — OPEN THE REPLY WITH THIS, in ONE short clause, before anything "
            f"else: {head}.{unchecked}{nothing_yet}{tail}"
        )
    if fd:
        state.case.finding = None
        # Ticket-first faults script their own offer (`offer_goal` in the pack): the primary
        # outcome first, the convenience as the question.
        if fd.get("offer"):
            solution = f" {fd['offer']}"
        elif fd.get("solutions"):
            solution = f" Offer the choice ({fd['solutions']}) and ask how we proceed."
        else:
            solution = ""
        # The findings turn said „Užregistravau“ while create_ticket was still turns away.
        tense = (
            ""
            if state.ticket.ticket_id
            else " The registration has NOT happened — if you mention it, say "
            "„užregistruosiu“, never „užregistravau“."
        )
        unchecked = (
            f" We could NOT check this together — say so and ask them to correct us if it is "
            f"not so: {fd['prielaida']}."
            if fd.get("prielaida")
            else ""
        )
        # A finding TELLS. The instruction is the next turn's, and the engine has not
        # planned it yet — an agent that asks "ar galėtumėte perkrauti?" here, and only then
        # asks whether they can reach the router, is talking backwards (live 2026-09-23).
        wait = (
            ""
            if (fd.get("offer") or fd.get("solutions") or _instruction_turn(state))
            else " Do NOT ask them to do anything yet and do NOT name the next step — say "
            "what we found and stop."
        )
        instructing = _instruction_turn(state)
        seen = _telling_facts(fd["faktai"], instructing)
        room = (
            " This reply also carries the thing the caller must DO — that part must survive, "
            "so keep the finding to one clause and the whole reply to two sentences."
            if instructing
            else " Two or three sentences, no lists or colons."
        )
        out.append(
            f"PLAN GOAL — FINDINGS MOMENT:{tense} together we established — {seen}. "
            f"Conclusion: {fd['isvada']}.{unchecked}{solution}{wait}{room}"
        )
    return out


def _recall_and_notes(state, rt) -> list[str]:
    """The caller's own earlier words they referenced, and the analyst's advisory notes."""
    from .history import recall_lines

    out: list[str] = []
    recall = recall_lines(state, rt)
    if recall:
        out.append(recall)
    out += _analyst_tone(state)
    return out


def _analyst_tone(state) -> list[str]:
    """The analyst's tone signals: how the caller is doing, never what to do. One-shot —
    the deciding signals were applied by the engine when they arrived."""
    signals = state.voice.analyst_signals
    if not signals:
        return []
    state.voice.analyst_signals = None
    out = []
    for signal in signals:
        quote = f" („{signal['quote']}“)" if signal.get("quote") else ""
        if signal.get("type") == "frustration":
            out.append(
                f"TONE: the caller is losing patience{quote} — acknowledge it plainly, keep "
                "the reply short, and make the next step the smallest possible one."
            )
        elif signal.get("type") == "off_topic":
            out.append(
                f"OFF THE QUESTION: the caller's last words do not answer what you asked{quote} "
                "— answer them briefly, then bring the conversation back to your question."
            )
    return out


def result_narration_tail(state, rt) -> str:
    """The narration directive once the identity has committed and the silent
    diagnose ran. Identification LADDER (2026-07-31): if the caller-intro question
    is still owed (WHO is calling — name + relation, for the record), ask THAT
    first and hold the result one turn (identity.result_pending); otherwise narrate the
    check announce + the REAL result in this one reply (arc v3)."""
    from ..identification import ask_caller, caller_question

    if ask_caller() and not state.identity.caller_name:
        state.identity.result_pending = True
        return (
            " Identifikacijos pabaiga: patikra atlikta TYLIAI, bet rezultato dar "
            f"NESAKYK. Šiame atsakyme TIK: „{caller_question()}“ (galima trumpai "
            "patvirtinti adresą prieš klausimą). Jokio rezultato, jokių instrukcijų."
        )
    d = state.diagnosis.verdicts.get("network") or {}
    gloss = phrase_or(f"verdict.{d.get('reason')}.gloss", d.get("reason") or "—")
    from ...inform import is_news

    if not is_news(d.get("reason")):
        # A fault: the CASE narrates its finding and its step (wave 3). This turn only
        # confirms that the check happened — the walker's own result narration is gone.
        return (
            f" Patikra atlikta. REZULTATAS: {gloss}. Pasakyk jį trumpai ir pereik prie to, "
            "ko reikia toliau (PLAN GOAL). NEkartok adreso klausimo, be instrukcijų sąrašo."
        )
    state.diagnosis.news_delivered = True  # the news goes out in THIS reply — never repeat it
    return (
        f" Patikra atlikta. ŽINIA: {gloss}. Šiame VIENAME atsakyme, šia tvarka: "
        "(1) 'Patikrinsiu būseną šiuo adresu… Patikrinau:' (2) pasakyk žinią "
        "VIENĄ kartą trumpai (jei skola — BŪTINAI pridėk: „apmokėjus sąskaitą, "
        "paslauga bus įjungta“), (3) paklausk „Ar dar kuo galiu padėti?“. "
        "NEkartok adreso klausimo ir daugiau šios žinios NEBEKARTOK."
    )
