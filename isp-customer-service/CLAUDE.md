# ISP customer-service agent

> Location: `isp-customer-service/CLAUDE.md`. Git root is the parent `ISP-AI-Agent/`
> (remote `steellsas/ISP-AI-Agent`, base branch `develop`).

A Lithuanian voice agent for an ISP helpdesk: identifies the caller, reads telemetry, diagnoses
with fault cards, guides fixes, registers tickets. Simulated CRM and network; Pipecat voice.

## Read first
| File | When |
|---|---|
| `docs/STATUS.md` | what works, what does not, risks |
| `docs/ROADMAP.md` | current stage and what is next |
| `docs/ARCHITECTURE.md` | before touching the engine, perceive, speak or tools |
| `docs/DECISIONS.md` | D-xx decisions; if a change contradicts one, stop and ask |
| `docs/design/POKALBIO_SUTARTIS.md` | before changing what the agent says or asks, or how it reacts to an answer (D-30) |
| `docs/tasks/` | the task this session was started for |
| `docs/review/PROMPTAI.md` | prompt and LLM-parameter change log |

## Commands (from `isp-customer-service/`)
- Service + dashboard: `uv run uvicorn --app-dir chatbot_core src.app.main:app --port 8080`
- Voice bot: `.venv/Scripts/python.exe chatbot_core/src/app/pipecat_bot.py -t webrtc` (port 7860)
- Tests: `uv run pytest` · lint: `uv run ruff check . && uv run ruff format --check .`
  After a change in `knowledge/`, the first partial run includes `chatbot_core/tests/contract`: it
  checks that the service still starts.
- Eval (real LLM, costs ~0.10 USD per run): `uv run python chatbot_core/src/agent/eval/run_eval.py [--only ID] [--runs N] [--voice]`
  Ask before running the full eval. A scenario that newly fails is first run on `develop` with
  `--only ID --runs 5` in the same session, before any fix.
  The order is tests, review, fixes, eval, live calls, also for fixes made after live calls: a
  review done after the eval costs another eval.
- How to check and fix: `docs/testing/KAIP_TIKRINTI_IR_TAISYTI.md`
- A PR is merged only when its CI is green. A conflict in the `docs/` tables is resolved locally,
  where pre-commit checks for repeated rows, not in GitHub's editor. CI does not install the voice
  packages: a test that needs them calls `pytest.importorskip` before it imports `app.pipecat_*`.

## Tests in a git worktree
The venv's editable `.pth` files point at the main checkout. In a worktree:
1. Copy gitignored files from the main checkout: `database/*.db`, `database/eval.sqlite`,
   `chatbot_core/.api_config.json`. Never print `.env`.
2. Use the main venv python with PYTHONPATH in Windows form:
   `W=$(cygpath -w "$PWD")`;
   `PYTHONPATH="$W\chatbot_core;$W\crm_service\src;$W\shared\src;$W\network_diagnostic_service\src"`.
   Without it the two copies mix (`No module named repository.customer_repo`). Quote every path
   (the checkout path has a space), and before a long run check
   `python -c "import repository; print(repository.__file__)"` prints the worktree's path.
   Run pytest with `-p no:cacheprovider -p no:warnings`: without the latter it can crash
   (segfault) while printing the warnings summary.
3. The eval needs `.env` (API keys), which a worktree does not have; never copy or print it.
   To measure `develop`, run the eval from the main checkout while it is on `develop` and clean.
   To measure a branch's own code, ask Andrius how to run it.
4. Never run `uv sync` from a worktree: it repoints the main venv's editable packages to the
   worktree and removes packages only the main checkout uses (pipecat). Check a dependency change
   with `uv sync --dry-run`; to drop a package, run `uv lock` and
   `uv pip uninstall --python <main venv> <pkg>`.

## Design rules
- **The conversation contract is the standard** (D-30, `docs/design/POKALBIO_SUTARTIS.md`): a task names
  the row it implements, and a change that breaks a row is a review finding.
- **The engine decides, the LLM only speaks.** Every action (register, inform, close) is an engine
  rule with a named reason (`knowledge/registracija.yaml`). A model suggestion returns to the engine
  as an analyst signal; it never becomes an action.
- **Confirm, do not guess.** An unclear caller answer gets a clarifying question
  („… — ar teisingai?“), read through `case.confirm`.
- **A new engine question lists its answers.** Before building it, list every answer kind the
  dialogue already handles (yes, no, new value, question, refusal, farewell, hang-up, an answer
  to another question or a fact given out of turn, a name or role where a value is expected, an
  answer combined with other content in one turn) and test each one plus the turn after it. A rule
  that vetoes or overrides an answer is tested with the mixed turn too („Ne, mano vardas Jonas,
  internetas neveikia“, „Ar gerai užrašėte? Taip, teisingai“). Tests go through `stage.plan`; every open state the
  question creates has a named asker, a closer and a cap: resetting a once-only flag (re-ask,
  retry) for a new round needs a round limit in `limits.yaml`; the closer also covers the turn
  another rule takes (a goodbye, a greeting), tested with the answer after it. A value the engine
  holds to say later (a dropped card, a held result) is an open state too: it is cleared on every
  path (said, the same card back, news, escalation), each with a test. The paths include a change of
  address (also a second one, a return to the same address, and an answer given in the same
  sentence) and a call reopened after "solved".
- **A voice state that waits has a closer on every path.** A hold, a join or kept words in the
  transport (`app/pipecat_call.py`) ends on each way out (dropped, no new words, noise, timeout,
  another turn) and each way has a test. Work moved to run alongside a turn first lists what it
  shares with the turn (state, tracer, DB, threads) and settles each one (copy, mark, lock).
- **The engine reads a Reading, not text** (D-29). A question moved to `agent/understanding/`
  declares an Expectation and a handler per AnswerKind; new text matching in `decide/` is a
  review finding.
- **A widened reader rule lists what it must still reject.** A reader rule taken to new input (a
  new step, a wider character class, a new precedence) first names the neighbouring inputs it
  must still reject (an acronym, speech that looks like the new form, another person's intro, an
  answer with no value) and tests them before the review. A narrowed rule lists what it accepted
  until now, and names who reads each of those answers from now on, with a test.
- **What the engine holds back stays off the LLM card.** A rule that withholds a result or a
  fact (the result waits for the name, a holder's name) also checks what the context card gives
  the model: what the model sees, it can say.
- **Code = mechanics, files = behaviour.** Cards, modules, equipment and phrases are YAML.
- **Prompt changes** are proposed with what and why, agreed with the owner, then logged in
  `docs/review/PROMPTAI.md`.
- People are reached only through tickets. No live/warm transfer.
- „maršrutizatorius“ is correct Lithuanian; do not replace it.

## Conventions
- Docs: English; Lithuanian working documents (demo/, testing/, instructor/) stay Lithuanian.
- Historical comments in code (dates, “fixed after…”) are being removed on purpose; do not add new ones.
