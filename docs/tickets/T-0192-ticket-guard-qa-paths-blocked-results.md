---
id: T-0192
title: Ticket guard checks QA paths, blocked questions and one Result
status: review
owner: orchestrator
scope: mixed
created: 2026-12-07
---

## Goal

A ticket that can still be picked up cannot send a worker to a file that does not exist, cannot hide a pending
decision in prose, and cannot end with several competing `## Result` sections.

## Context

- Audit 2026-12-07 of 184 tickets: 17 `## QA` blocks named a file that does not exist. Recurring cases:
  `tests/test_flow_coverage.py` (the guard lives at `tests/factions/test_flow_coverage.py`; T-0094, T-0103,
  T-0104, T-0186, T-0187), `tests/test_objectives.py` and `tests/test_objective_payment.py` (the real files are
  `test_objective_events.py`, `test_objective_progress.py`, `test_objective_rulings.py`; T-0092, T-0100, T-0190),
  and frontend paths written as `src/...` instead of `frontend/src/...` (T-0069, T-0080, T-0086, T-0103, T-0138,
  T-0153, T-0157, T-0183). T-0190 reported the missing `tests/test_objectives.py` in its own `## Result`.
- `status: blocked` appears 0 times in 184 tickets, although T-0190 finished in `review` with an open decision for
  the orchestrator. A pending decision must be visible as a status, not as a paragraph at the end of a Result.
- Six done tickets carry two or three `## Result` headings: T-0051, T-0116, T-0119, T-0130, T-0172, T-0176.
  The format says "append `## Result`", so the rework is legal but the current result is ambiguous.
- `tests/test_tickets.py` is the format guard; `docs/tickets/README.md` documents the contract.
- A parallel session holds uncommitted changes in `T-0190` and `T-0188`: do not touch either. T-0190 stays
  `review` for now and the guard will check it when it is reopened.
- Scope decision: path checks run for executable statuses only (`open`, `in-progress`, `blocked`). `review` and
  `done` are history; `review` forbids `## Question`, `blocked` requires it.
- A test file the ticket creates cannot be prefixed in `## QA` (the command must stay runnable), so the ticket
  declares it in `## Steps` as `+tests/<new>.py` and `## QA` may then name it without the marker.

## Steps

1. `tests/test_tickets.py`:
   - `_path_errors`: for `open`, `in-progress` and `blocked`, every backticked path in `## QA` must exist unless
     it is declared with `+` in `## Steps`; skip placeholders (`<`, `{`, `*`).
   - `_question_errors`: `blocked` needs a non-empty `## Question`; `review` must not have one.
   - `_result_errors`: at most one `^## Result` heading; `done` still requires it.
2. `docs/tickets/_TEMPLATE.md`: the `+` marker in `## Steps`, the `## Question` rule, the rework line under
   `## Result`.
3. `docs/tickets/README.md`: the same rules, with the reason `## Steps` paths are not enforced yet (a path may
   belong to an open prerequisite ticket).
4. `docs/tickets/T-0051-dice-roll-without-a-hitch.md`, `T-0116-pax-mechs-and-breakthroughs.md`,
   `T-0119-pax-promissory-notes.md`, `T-0130-pax-incentive-program-choice.md`,
   `T-0172-ipswitch-taken-ships-fact.md`, `T-0176-pax-relic-unit-immunity.md`: demote every later
   `## Result ...` heading to `### Rework — ...`; no text changes.
5. `docs/tickets/T-0082-pax-lore-audit-and-map.md`: mark `paxLore.ts`, `docs/PAX_LORE_AUDIT.md` and
   `tests/test_gen_lore_template.py` with `+` in `## Steps`.
6. `docs/tickets/T-0087-player-facing-error-messages.md`: mark `tests/test_messages.py` with `+` in `## Steps`.
7. `docs/tickets/T-0186-pax-relic-units-plot-immunity.md`, `T-0187-pax-relic-ruling-fixes.md`: replace
   `tests/test_flow_coverage.py` with `tests/factions/test_flow_coverage.py` in `## QA` (T-0186 already notes the
   correct path in its `## Result`).

## Done when

- A ticket whose `## QA` names a missing file fails `tests/test_tickets.py` unless the file is declared `+` in
  `## Steps`.
- `blocked` without `## Question`, `review` with `## Question`, and a second `## Result` all fail the guard.
- The current tree is green: every executable ticket's QA paths exist or are declared, and every ticket has at
  most one `## Result`.

## QA

```bash
uv run pytest -q tests/test_tickets.py
uv run ruff check tests/test_tickets.py
uv run mypy tests/test_tickets.py
```

Frontend and the engine suite are not affected.

## Out of scope

- `blocked_by` frontmatter and dependency checking (follow-up ticket).
- Enforcing `## Steps` paths (T-0083 names a file T-0082 creates, so the rule needs the dependency field first).
- A retro-pass over the 169 done tickets beyond the six Result headings.
- `T-0190` and `T-0188` while the parallel session holds them.

## Result

The guard now fails on the three defect classes and the tree is green. Path check: 17 `## QA` blocks named a
missing file before the change; the executable tickets (`open`, `in-progress`, `blocked`) now have none. T-0082
declares its new test with `+` and keeps a runnable QA command. Six done tickets keep one `## Result` and put the
later rounds under it as `### Attempt N — <reason>`.

### Changed files

- `tests/test_tickets.py` — `_path_errors` (QA paths for executable statuses, `+` declaration from Steps,
  placeholder skip), `_question_errors` (`blocked` needs `## Question`, `review` forbids it), `_result_errors`
  (one `^## Result`), plus three negative tests: `test_qa_path_must_exist_or_be_declared_in_steps`,
  `test_blocked_needs_a_question_and_review_forbids_it`, `test_only_one_result_heading`.
- `docs/tickets/README.md` — the `+` marker, the `## Question` rule, one `## Result` and why `## Steps` paths are
  not checked yet.
- `docs/tickets/_TEMPLATE.md` — the `+` hint and two HTML comments for `## Question` and rework rounds.
- `docs/tickets/T-0051-dice-roll-without-a-hitch.md`, `T-0116-pax-mechs-and-breakthroughs.md`,
  `T-0119-pax-promissory-notes.md`, `T-0130-pax-incentive-program-choice.md`,
  `T-0172-ipswitch-taken-ships-fact.md`, `T-0176-pax-relic-unit-immunity.md` — later `## Result` headings
  demoted to `### Attempt N — ...`; text unchanged (one in-text reference in T-0051 updated to the new heading).
- `docs/tickets/T-0082-pax-lore-audit-and-map.md` — `+` on the three files it creates.
- `docs/tickets/T-0087-player-facing-error-messages.md` — `+tests/test_messages.py`.
- `docs/tickets/T-0186-pax-relic-units-plot-immunity.md`, `T-0187-pax-relic-ruling-fixes.md` — QA guard path
  corrected to `tests/factions/test_flow_coverage.py`.

### QA — all run in this session

| command | result |
| --- | --- |
| `uv run pytest -q tests/test_tickets.py` | **6 passed** |
| `uv run ruff check tests/test_tickets.py` | **clean** |
| `uv run mypy tests/test_tickets.py` | **clean** |

### Skipped / not run

- `T-0190` and `T-0188` untouched: the parallel session holds uncommitted changes there. T-0190 stays `review`
  and its QA still names `tests/test_objectives.py`, which does not exist — the next worker on it must replace
  that with `tests/test_objective_rulings.py tests/test_objective_progress.py`.
- `## Steps` path enforcement deferred; it needs `blocked_by` (T-0083 reads a file T-0082 creates). Documented
  in the README, out of scope here.
- Full suite, `ruff src tests`, `mypy src tests` not run: no runtime code changed.
- `docs/PROGRESS.md` not edited: the block is in `review`, the orchestrator or `scribe` closes it.

