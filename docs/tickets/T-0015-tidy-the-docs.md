---
id: T-0015
title: Tidy the docs - archive finished plans, shorten the long living files
status: done
owner: orchestrator
scope: docs
created: 2026-12-02
---

## Goal

`docs/` shows at a glance what is alive. Finished plans, decided questions and closed reviews leave
the top level, files read at the start of a session are short again, and no link points at a file
that moved. No behaviour of the game changes.

## Context

- Index: `docs/README.md`. Limit: `docs/PROGRESS.md` stays under 40 KB (it had grown to 115 KB).
- Generated files keep their paths, because scripts write them: `docs/OKNA_CZASOWE.md`,
  `docs/POKRYCIE_HOOKOW.md`, `docs/pokrycie_hookow/`, `docs/AUDIT_OFFER_INPUTS.md`.
- `docs/rules/`, `docs/rules_tirules/` and `docs/tickets/` are contracts read by tests.
- Guards: `tests/test_docs_numbering.py`, `tests/test_tickets.py`, `tests/test_signature_fx_guard.py`.

## Steps

1. `docs/archive/` - finished plans, decided assumptions, closed reviews and `PROGRESS_ARCHIWUM.md`.
2. `docs/plans/` - plans not started yet: PAX, bot, balance, accounts. Content untouched.
3. `docs/PROGRESS.md` - keep the status table and the newest blocks, move the rest to the archive.
4. `docs/README.md`, `docs/ANIMATIONS.md`, `docs/ARCHITEKTURA_KODU.md` - shorten; the `web-data`
   contract moves from the archived migration document to `docs/ARCHITEKTURA_KODU.md` §4c.
5. Fix every reference in code comments, rules, agent prompts and READMEs.

## Done when

- Every relative link in the living docs resolves, and no living file names an old path.
- Nothing is deleted: each moved section exists in `docs/archive/` or `docs/plans/`.
- The three guards above stay green.

## QA

```bash
uv run pytest -q tests/test_docs_numbering.py tests/test_tickets.py tests/test_signature_fx_guard.py tests/test_cooperative_specs.py
uv run ruff check src/core/cooperative.py src/core/hooks/factions/__init__.py src/core/strategic_action.py src/core/tactical.py src/core/turn_flow.py tests/factions/completeness.py tests/test_cooperative_specs.py
```

## Out of scope

- The wording of `docs/rules/` (only link targets change there), `docs/rules_tirules/`, the PAX and bot
  plans, and other tickets.
- `docs/bot/FUZZER.md` and the new text in `docs/rules/R65.md`, edited by a parallel session.

## Result

- Moved: 16 documents to `docs/archive/`, 5 to `docs/plans/`; added
  `docs/archive/ANIMATIONS_PLAN_2026-12-01.md` (full copy of the old `ANIMATIONS.md`).
- Shortened: `PROGRESS.md` 115 -> 27 KB (54 blocks to the archive), `ANIMATIONS.md` 26 -> 11 KB,
  `README.md` 13 -> 7 KB. `ARCHITEKTURA_KODU.md` gained §4c and lost the outdated router table.
- Repaired 327 dead links in `docs/rules/`. Path references updated in `src/` (5 files), `tests/` (2),
  `frontend/src/` (2), both READMEs, `AGENTS.md`, `CLAUDE.md` and two agent prompts - comments only.
- `statistics.json` (234 MB, not in git) moved from `docs/` to `data.local/asyncti4/`; noted in `docs/README.md`.
- Checked by script: all 67 old `PROGRESS.md` blocks exist in `PROGRESS.md` or the archive, no dead
  relative links, every document is in the index.
- QA: the four test files above and `tests/test_ruling_coverage.py` pass; `ruff` and `eslint` clean.
- Skipped: full pytest, mypy, vitest and build - only comments changed outside `docs/`.
