# Tickets

One ticket = one work block = one commit-sized change. `director` (Opus High)
writes tickets and queues them in `docs/tickets/QUEUE.md`; `orchestrator` (Opus
Medium) drives them through `builder` (`claude-agent/opus#medium`, user decision 2026-12-25) or `designer` (`claude-agent/opus#high`), verifies via `reviewer` + `ponytail-reviewer` (`opencode-go/deepseek-v4.1-flash#high`) and targeted QA, and closes them.
Code review never runs on Opus (user decision 2026-12-12): no `model` override to `claude-agent/opus*`
for `reviewer`; if DeepSeek V4.1 Flash is unavailable, use `opencode-go/glm-5.3#high` (or a fresh `muse-ember-1.1#high` `reviewer`). Exception: screenshot
eye review (T-0294, T-0345) may use non-Opus workers and Opus. Lore prose tickets (block LORE-1,
T-0687..T-0695) follow the user sample gate of `docs/LORE_STYLE.md` section 7; writer and reviewer come from
different model families (the Opus-reviews-Opus rule of 2026-12-17 is retired), and the user's verdict on the
sample is final.

## Files

- `docs/tickets/T-<nnnn>-<slug>.md` — live and finished tickets. Never delete,
  never renumber; `done` tickets stay as history.
- `docs/tickets/_TEMPLATE.md` — copy this, do not edit it.
- `tests/test_tickets.py` — format guard. Run it after touching a ticket:
  `uv run pytest -q tests/test_tickets.py`.

Next id: list `T-*.md`, take the highest number, add one. Slugs are lowercase
ASCII with hyphens.

## Frontmatter

```yaml
---
id: T-0001
title: Short imperative title
status: open
owner: builder
scope: backend
created: 2026-12-02
---
```

| Field | Values |
| --- | --- |
| `status` | `open`, `in-progress`, `review`, `blocked`, `done` |
| `owner` | `builder`, `designer`, `orchestrator`, `scribe`, `rulings` |
| `scope` | `backend`, `frontend`, `rules`, `docs`, `mixed` |
| `created` | ISO date, `YYYY-MM-DD` |

## Body

Required sections, in this order:

1. `## Goal` — one paragraph of visible game behaviour.
2. `## Context` — the rules section, existing files, guards the worker must read.
3. `## Steps` — ordered, small, each file named.
4. `## Done when` — observable acceptance criteria, including the test cases.
5. `## QA` — exact commands. "Run the tests" is not a command.
6. `## Out of scope` — what the worker must not touch, so scope cannot drift.

A ticket that the builder still has to execute (`open`, `in-progress`, `blocked`) marks every file it creates
with `+` in `## Steps`, for example `` `+tests/test_new.py` ``. A `## QA` command may then name that file; every
other path in `## QA` must exist. `## Steps` paths are not checked yet: a step may name a file owned by an open
prerequisite ticket (T-0083 reads a file T-0082 creates).

`## Question` exists only while `status: blocked`: the exact decision needed, with the options. `review` must not
carry one — a ticket waiting for an answer is `blocked`, not `review`.

A finished ticket appends `## Result` (changed files, QA outcome, skipped checks, open questions, and
`### Anti-vacuity`: the new test failing with the production change reverted, then green - user decision
2026-12-07) and gets
`status: done`. There is exactly one `## Result` per ticket; a rework round goes under it as
`### Attempt 2 — <reason>`.

## Test budget

User decision 2026-12-23: over five days 40-50% of worker time went into running checks. Small targeted tests are cheap and stay;
the slow ones are limited.

| Check | Who | When |
| --- | --- | --- |
| Targeted pytest / vitest, `ruff`, `mypy`, `tsc`, `eslint` | worker | while working, on the changed files and folders |
| `### Anti-vacuity` run | worker | once per new behaviour, only the new tests |
| Playwright specs named in `## QA` | worker | once, when everything above is green; again only after a fix for a failure it showed |
| `tests/engine/` files | worker | only when `## QA` names them, because the ticket touches the bot or move legality |
| The ticket's `## QA` | `orchestrator` | once, after both reviews approve |
| Full pytest, with `tests/engine/` | `orchestrator` | once per step of `## Order` in `QUEUE.md`, when all its tickets are done (the batch run) |

- Find bugs with a pytest or vitest case, not by re-running Playwright. After 3 red Playwright runs in one attempt the worker stops and
  reports the failure to `orchestrator`. No temporary Playwright specs to probe behaviour. A ticket whose product is a Playwright spec
  may run that one spec while writing it. Screenshots: see below.
- Reviewers read code and `## Result`; they run no tests, type checks or linters. Missing QA or anti-vacuity evidence is a finding.
- A ticket's `## QA` never holds the full pytest suite or a bare `npm run e2e`.
- Batch run: `uv run pytest -q -n auto --dist worksteal`, in the background, with no other test run beside it. A red test goes to the
  ticket of that step whose files it covers, as a rework round or a fix ticket. The next step is not closed before the batch is green.
  Skip it when the step changed only `frontend/` or docs.

### Screenshots (user decisions 2026-12-24 and 2026-12-25: the designer takes too many and works too long)

This limit wins over every ticket and plan that asks for more.

- **No shots of the old state** and no old/new comparisons. The ticket already says what is wrong.
- **While working**: one shot at 2560x1440 per finished change, of the screen that changed. Not after every small correction, not in several sizes or states.
- **At the end, once**: at most 6 shots per ticket at 2560x1440, of the most important states, and one at 1920x1080 of the most crowded one. They serve the orchestrator's check and the user; nobody takes a second set.
- Other states named in a ticket are covered by a vitest case or one look in the open page, without saved shots.
- After a rework only the screen that changed is shot again. No frame time runs, no pixel comparisons, no shots at 1366x768.
- Animations: one still per animation. Motion is judged on the `/dev` page.

### Wider checks (user decision 2026-12-24: "I want full tests and checking")

These lines win over the table above where they differ.

- **Risk cases first.** Before coding the worker lists in `## Result` what can break: neighbouring mechanics, the moment, two uses in a row, save and load, bots, what other players see. Each case names its test, or
  says why it has none. The reviewer checks the list for gaps.
- **Hidden cards are tested on projections** (`visibility.project_strict`, `observe`), never on the full state.
- **Old tests of the changed mechanic run too**, found by a search over `tests/`, not only the files the ticket names.
- **Full pytest before the commit of every ticket that changes `src/`**, run by `orchestrator` after both reviews approve; two finished tickets may share one run. A frontend change gets the whole `npx vitest --run`,
  `tsc` and `npm run build`. At the end of each step of the queue also the whole `npm run e2e`.
- Long bot games stay off until the user allows them (`QUEUE.md`, standing rules).

## Release gate

Run `uv run python -m src.audit.gate --write`; the director writes fix tickets from the red
rows of `docs/audit/GATE.md`; slow rows (D, E, F) are refreshed by their own runs (T-0257,
T-0294, the user's game). Row F follows `docs/audit/PLAYTEST_CHECKLIST.md`.
Only official content decides a row's state for v1 (user decision 2026-12-19); the PAX (v1.1)
column and its offenders are informational.

## Lifecycle

1. `director` creates `open` tickets and lists them in `docs/tickets/QUEUE.md`.
2. `orchestrator` gives `builder` (or `designer`) the ticket path plus a short brief.
3. Worker sets `in-progress`, implements, runs QA, sets `review`, writes
   `## Result` (with `### Anti-vacuity` when behavior changed).
4. `orchestrator` runs `reviewer` (`opencode-go/deepseek-v4.1-flash#high`, Code Review),
   `ponytail-reviewer` (`opencode-go/deepseek-v4.1-flash#high`, Ponytail Review), and
   then runs the ticket's `## QA` once (see `## Test budget`).
   Both clean (`APPROVE`) → `done`; not clean → back to the same worker with the exact
   failure (max 2 rework rounds). Ambiguity → `blocked` with `## Question`, never
   `review` with the question in prose.
5. `scribe` writes the `docs/PROGRESS.md` entry and the English commit message.
6. `orchestrator` commits the explicit files. Never `git add .`, never
   `git push` without the user's consent.
7. When a block closes, `orchestrator` moves its `done` rows from `docs/tickets/QUEUE.md` to `docs/tickets/QUEUE_HISTORY.md`.

## Rules of thumb

- One block per ticket. If it needs two, write two tickets.
- Parallel tickets are allowed only when their file sets do not overlap.
- At most one `designer` at a time: avoid overlapping edits in `frontend/src/**` and concurrent browser/test runs.
- A ticket names its tests. A player-usable component names its flow scenario
  in `tests/factions/test_flows_<faction>.py`.
- A ticket that can still be picked up names only files that exist, except the
  `+`-marked files it creates. Run `uv run pytest -q tests/test_tickets.py` after
  writing or editing one.
- A mechanic without a `docs/rules/R<NN>.md` source is `⚠️ ASSUMPTION`; the ticket
  goes `blocked` until the user decides.
