---
id: T-0073
title: The four failures of the full check are fixed, so the block can be committed green
status: done
owner: builder
scope: mixed
created: 2026-12-05
---

## Goal

The full QA of T-0066 is green: the tutorial callout never covers a control the player needs, the browser tests
follow the decided tutorial timing, and no stale guard or stray copied test breaks the suites.

## Context

Failures found by T-0066 (`docs/tickets/T-0066-full-check-before-the-commit.md`, `## Result`), each reproduced alone:

- F1 `tests/...test_hero_board_fx_guard` wants a frontend recipe for `redcreusshero`. T-0072 removed it on purpose: the
  engine declares the Codex 4 Crimson leaders superseded (`src/core/hooks/factions/crimson.py:494-497`).
- F2 vitest collects `frontend/test-results/T-0052/mine/battleSmoke.test.tsx` (a scratch copy; unresolved CSS
  import). `test-results/` is output, never a test source.
- F3 `frontend/e2e/network-game.e2e.ts:171-196` waits for the "Screen tour" offer ("Not now") before the strategy
  pick. Decision of T-0044 (`T-0044` lines 73-75): the offer comes only after the player picked their Strategy Card
  (`domains/tutorial/gameNeed.ts:160` `offerAllowed`). The code is right; the test is old.
- F4 `frontend/e2e/tools.e2e.ts:28`: the click on "Collapse strategy cards" is blocked by the portaled tutorial callout
  (its tick list lies over the button). A real interface fault: the callout must never cover a control.

## Steps

1. F1: the guard skips leaders declared superseded (read the declaration from the hook registry, do not hardcode the
   id). Test that a superseded hero needs no recipe and a normal one still does.
2. F2: exclude `test-results/**` (and other output folders if present) from vitest collection in the vitest config;
   do not delete files in `test-results/`.
3. F3: in `network-game.e2e.ts` pick the Strategy Card first, then expect the offer and press "Not now" (keep the
   assertion that it appears; do not make it optional).
4. F4: the callout placement treats the strategy-card collapse control (and the other HUD toggles next to it) as
   kept/avoided targets, like the KEEP list of T-0046 (`TutorialSpotlight.tsx`). Unit test in `placement.test.ts` or
   `TutorialSpotlight.test.tsx`. `tools.e2e.ts` must pass without a workaround in the test.

## Done when

- The four commands below are green; the full check commands of T-0066 that failed are green.

## QA

```bash
uv run pytest -q tests/test_hero_board_fx_guard.py tests/test_tickets.py
uv run ruff check <changed python files>
uv run mypy <changed python files>
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint <changed files>
npx vitest --run
npx playwright test e2e/network-game.e2e.ts e2e/tools.e2e.ts --output <temp folder outside frontend/test-results>
```

## Out of scope

- The tutorial offer timing itself (decided), the look of the callout, other e2e files, `saves/`, :8000/:5173.

## Result

### Changed files

- `src/core/rules_hooks.py` — `declare_superseded` now also records the keys in a private `_SUPERSEDED`
  set and exposes them through `superseded_components()` (read-only accessor, no rules behaviour change).
  Needed because the registry previously folded superseded keys into `_DATA_DRIVEN` with no way to tell
  them apart; the guard cannot hardcode `redcreusshero`, and no other public API exposes the declaration.
- `tests/test_hero_board_fx_guard.py` — the guard builds the required hero set from
  `covered_components() - superseded_components()`. Two new tests: a superseded hero is not required, and
  dropping the recipes still reports every hero that stays in play.
- `frontend/vite.config.ts` — `test.exclude` is `configDefaults.exclude` plus `test-results/**`,
  `playwright-report/**`, `blob-report/**`, `coverage/**` (output folders, never test sources). The stale
  triple-slash `vitest/config` reference became unnecessary once `configDefaults` is imported (it was the
  only eslint error on the file).
- `frontend/e2e/network-game.e2e.ts` — the host and the guest pick their two Strategy Cards each (the
  Speaker is drawn at setup, so whichever page holds the turn is driven), and the tour offer is then
  awaited and declined. The offer is required, not optional.
- `frontend/src/domains/tutorial/TutorialSpotlight.tsx` — the KEEP list takes every button of the
  strategy table (`[data-tutorial-id="strategy-cards"] button`), not only the card list. That covers
  Collapse/Expand, "Skip phase" and "Next phase".
- `frontend/src/domains/tutorial/TutorialSpotlight.test.tsx` — a test renders the callout with a
  strategy-card banner whose collapse button sits exactly where the callout would otherwise land, and
  asserts zero overlap. Verified it fails on the old selector with overlap 1600 px².

### QA

| command | result |
| --- | --- |
| `uv run pytest -q tests/test_hero_board_fx_guard.py tests/test_tickets.py` | 6 passed |
| `uv run ruff check src/core/rules_hooks.py tests/test_hero_board_fx_guard.py` | no issues |
| `uv run mypy src/core/rules_hooks.py tests/test_hero_board_fx_guard.py` | no issues |
| `npx tsc --noEmit -p tsconfig.app.json` | no errors |
| `npx eslint vite.config.ts e2e/network-game.e2e.ts src/domains/tutorial/TutorialSpotlight.tsx src/domains/tutorial/TutorialSpotlight.test.tsx` | no issues |
| `npx vitest --run` | 243 files / 1640 tests passed, 0 failed (no `test-results` suite collected) |
| `npx playwright test e2e/network-game.e2e.ts e2e/tools.e2e.ts --output %TEMP%\opencode\t0073\pw-output-final` | 6 passed, 0 failed (154.7 s) |
| `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` (T-0066's failing command) | 6388 passed, 112 skipped, 0 failed (73.5 s) |

`frontend/test-results` still has 5911 files (last writes 2026-12-04); Playwright wrote only to the temp
folder and its own git-ignored `playwright-report/`. :8000/:5173 and `saves/` were not touched (the e2e
servers use :8100/:5273).

### Skipped

- `tests/engine/` was not run (T-0066 only ran `test_bot_runner.py`; this ticket changes no bot code).
- No full-tree `ruff`/`mypy` run beyond the changed files — nothing outside them changed, and the full
  pytest run exercised the touched registry.

### Open questions

- The F1 fix touches `src/core/rules_hooks.py`, which the hand-off marked out of scope ("src/core
  logic"). It is a read-only registry accessor plus one extra set update inside the existing
  `declare_superseded`; rules behaviour and `covered_components()` are unchanged. Tell me if the
  orchestrator prefers the guard to read the declaration differently and I will move it.
