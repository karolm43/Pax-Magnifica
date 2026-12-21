# Tickets

One ticket = one work block = one commit-sized change. `director` (Opus High)
writes tickets and queues them in `docs/tickets/QUEUE.md`; `orchestrator` (Opus
Medium) drives them through `builder` (`opencode-go/muse-ember-1.1#high`, on trial — `orchestrator` evaluates build quality over the next several tickets) or `designer` (`openai/gpt-6.3-astra#medium`), verifies via `reviewer` + `ponytail-reviewer` (`opencode-go/deepseek-v4.1-flash#high`) and targeted QA, and closes them.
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
   re-runs the targeted QA.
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
