# Perception eval — is the READING right?

The conversation eval (`agent/eval/`) scores whole calls. This one scores the single
thing every call depends on: **what the agent understood from one utterance** — the turn
type and the canonical facts. It is how a model swap, a prompt change or a prompt
LANGUAGE change becomes measurable (P-5, review finding AR).

```bash
cd chatbot_core
uv run python src/agent/eval/perception/run.py                  # both case files
uv run python src/agent/eval/perception/run.py --only reviewed   # the curated set
uv run python src/agent/eval/perception/run.py --limit 20 --json report.json
```

## The two case files

| File | What it is | How to read a failure |
|---|---|---|
| `cases_reviewed.json` | **Curated**: expectations a human confirmed. | A failure is a real defect — the run exits non-zero. |
| `cases.json` | **Baseline**: what the system read on recorded calls (auto-collected from traces, unreviewed). Scored on FACTS only — a baseline case was read with its whole call in view, while the harness reconstructs the position, not the conversation. | A drop is a regression signal; a difference may be an improvement. Review the case, then move it to the curated file (with `check_type` if the turn type matters). |

## A case

```json
{
 "utterance": "Visuose įrenginiuose",
 "context": {"verdict": "router_hung", "pending": "fail_scope",
             "question": "Ar internetas neveikia visuose įrenginiuose, ar tik viename?"},
 "expect": {"turn_type": "answer", "facts": {"fail_scope": "all"}}
}
```

`context` puts the call in position: `verdict` activates that fault's evidence spec,
`pending` is the evidence question that is out, `question` is what the agent just asked.
`expect.facts` are canonical values (the pack's own), so a case survives re-wording.

## Growing the set

1. A misread in a live call → add the utterance with the RIGHT expectation to
   `cases_reviewed.json` (this is the wave-0/9 data flywheel: `needs_review` calls are
   the queue).
2. Re-collect the baseline from fresh traces when the reading changes on purpose.
3. Keep cases short and about ONE thing: they are a table, not a conversation.

## Turn parts

`--parts` asks whether the agent caught **everything** the caller said in one turn, and compares
two readers of the agent: `current` (`perceive/understand.py`, `TURN_READING=status`) and `new`
(`perceive/parts.py`, the default; prompt `prompts/sensors/turn_parts.md`).

```bash
uv run python chatbot_core/src/agent/eval/perception/run.py --parts t37 --format both --model all --runs 1 --limit 10 --json logs/t44-01-smoke.json
```

- `cases_parts_t37.json` tunes the prompt; `cases_parts_t43.json` is the final check, so it prints
  totals only unless `--details` is given. The labels were approved by the owner
  (`docs/testing/T44_ZYMES.md`); do not change them to fit a result.
- `expect.parts` must all be found: `kinds` (any of them), `value` (any of them), `words` (the
  quote has to touch them), `about` (checked only with `about_required`). `optional` parts cost
  nothing. `never` lists the values that would reverse the meaning; an earlier value is fine when
  a later part gives the right one, because the last state counts.
- A free-text value is matched by its kind and quote; the text itself is not compared, but a bare
  yes or no is not free text.
- A value with an invented quote counts as invented, never as reversed: the agent drops it.
- The current format is projected to parts in its favour: a type or a status needs no quote and no
  topic. `ceiling_current` is what it could reach with a perfect model.
- `all_parts_read_today` counts only the turns the perception reads in a live call; the others
  (address, name, ticket) belong to another reader.
- The fallback model is never used. A failed call is listed and left out of the scores; an answer
  that is not JSON counts as a wrong reading.

`run.py --replay logs/<report>.json … [--checkpoints logs/graph_checkpoints.sqlite]` calls no
model and needs no keys (`replay.py`). Each labelled turn starts from the recorded call's own state
before it and runs through the whole engine, the reader answering with the recorded output of
`--parts … --json` (`new` as `TURN_READING=parts`, `current` as `status`). It prints the one-way
steps (solved, registered, call ended):

- `WRONG` – no label of the turn allows the step; the run exits with 1;
- `its own` – no label allows it, and the engine takes it on an empty „Hmm" too: a limit, the end of
  a card, the goodbye after a ticket. Read these by hand, an unclear answer that registers would
  land here as well;
- `not taken` – a label allows it and the engine asked or answered something first;
- `right`.

A regression test, not independent proof: the guards were chosen after the T43 errors were seen.
