---
id: T-0066
title: Full check of the UI block before it is committed
status: done
owner: builder
scope: mixed
created: 2026-12-04
---

## Goal

One table says whether the whole block T-0041 to T-0072 is green, and what exactly is not.

## Context

- About 240 changed or new files, nothing committed. Targeted tests were green per ticket; the full suites have not run since the morning.
- This ticket **changes no code**: it only runs and reports. A failure is described, not repaired.

## Steps

1. Run the commands of `## QA` one after the other, each to its end, also when an earlier one fails.
2. For each failure: test or file, the message, the ticket that probably caused it (from the files named in its `## Result`), and whether it also fails alone (flaky or real).
3. Browser tests with `--output` in the temp directory: Playwright empties its output folder, and `frontend/test-results` holds the pictures of all tickets. Check before and after that the number
   of files in `frontend/test-results` is the same.
4. `git status --short` grouped by topic (battle, animations with the engine part, tutorial and training game, agenda, bots and config, packaging, agents and docs) as a proposal for the commits. Name stray files
   that belong to nobody.

## Done when

- The `## Result` has the table (command, exit code, passed, failed, time), the failures and the proposal for the commits.

## QA

```bash
uv run ruff check src tests
uv run mypy src tests
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run pytest -q tests/engine/test_bot_runner.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src e2e
npx vitest --run
npm run build -- --outDir <temp folder>
npm run e2e -- --output <temp folder>
```

## Out of scope

- Repairs, commits, `git add`, the servers on :8000 and :5173, `saves/`.

## Result

No code changed. Every command ran to its end, also after the failures. Logs and the two
out-of-tree builds: `C:\Users\Karol\AppData\Local\Temp\opencode\t0066\`.

### The table

| # | command | exit | passed | failed | time |
| --- | --- | --- | --- | --- | --- |
| 1 | `uv run ruff check src tests` | 0 | all checks | 0 | 0.1 s |
| 2 | `uv run mypy src tests` | 0 | 731 files | 0 | 21.2 s |
| 3 | `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` | **1** | 6385 passed, 112 skipped | **1** | 73.2 s |
| 4 | `uv run pytest -q tests/engine/test_bot_runner.py` | 0 | 16 | 0 | 82.7 s |
| 5 | `npx tsc --noEmit -p tsconfig.app.json` | 0 | — | 0 | 17.1 s |
| 6 | `npx eslint src e2e` | 0 | no output | 0 | 41.1 s |
| 7 | `npx vitest --run` | **1** | 245 files / 1652 tests | **1 suite (0 tests)** | 54.1 s |
| 8 | `npm run build -- --outDir %TEMP%\opencode\t0066\dist` | 0 | built in 1 m 50 s | 0 | 111.4 s |
| 9 | `npm run e2e -- --output %TEMP%\opencode\t0066\pw-output` | **1** | 10 | **2** | 392.5 s |

`frontend/test-results`: **5911 files before, 5911 after** (checked before the e2e run, after it,
and at the end of all single reruns). Both builds wrote outside the repo; nothing landed in
`frontend/test-results`, `frontend/dist` or `frontend/playwright-report`. `git status --short` is
306 entries before and after the run. :8000/:5173 and `saves/` were not touched (Playwright used
its own :8100/:5273).

### Failures

**F1 — backend guard vs the frontend recipe table (real, fails alone)**

- `tests/test_hero_board_fx_guard.py::test_kazdy_bohater_silnika_ma_efekt_na_planszy`
  `AssertionError: assert ['redcreusshero'] == []` (line 31).
- The guard builds the hero list from `rules_hooks.covered_components()` (the engine still
  registers `redcreusshero`) and requires a key in `HERO_BOARD_FX`
  (`frontend/src/domains/game-shell/components/KeyMoments/heroBoardFx.ts`). T-0072 removed that key
  on purpose (Codex 4 preview, Liberation of Ordian), but its QA was frontend-only and could not see
  this cross-layer guard. Fix belongs to **T-0072**: either the guard skips leaders the registry
  marks superseded, or the key comes back.
- Alone: **yes** — `1 failed in 0.75 s`, same message.

**F2 — vitest collects a scratch copy left in `test-results` (real, fails alone)**

- Suite `test-results/T-0052/mine/battleSmoke.test.tsx`:
  `Failed to resolve import "./BattleOverlay.module.css" from "test-results/T-0052/mine/BattleSmoke.tsx"`.
  245 files / 1652 tests pass; only this suite fails, and it collects **no tests** — it is a copy of
  `BattleSmoke.tsx` (plus 9 siblings) that **T-0052** left in `frontend/test-results/T-0052/mine/`.
  Vitest's default include is `**/*.test.tsx` and `test-results` is not in `exclude`.
- Probable ticket: **T-0052**. Fix: delete the copied tree, and/or add
  `test-results` + `playwright-report` to `test.exclude` in `vite.config`.
- Alone: **yes** — same error, 0.85 s.

**F3 — e2e `network-game.e2e.ts:196` "host + gość: ręka gospodarza nad tym samym kaflem…" (real, fails alone)**

- `locator.click: Test timeout of 120000ms exceeded` waiting for
  `getByRole('dialog', { name: 'Screen tour' }).getByRole('button', { name: 'Not now' })`
  (`e2e/network-game.e2e.ts:173`). The snapshot shows the host at
  "Your move - picking a strategy card" and no tour offer at all.
- Cause: `offerAllowed()` (`frontend/src/domains/tutorial/gameNeed.ts:174-178`) refuses the first
  visit offer in the strategy phase until the viewer has picked their Strategy Card. T-0044's
  Context records the user decision the other way round ("the offer appears in the strategy phase
  before the player has picked a card"). Probable ticket: **T-0048** (offer gating, "never before the
  pick"); secondary: the T-0044 spec line.
- Alone: **yes** — `npx playwright test e2e/network-game.e2e.ts:196` → 1 failed in 136.7 s, same
  locator.

**F4 — e2e `tools.e2e.ts:28` "Ctrl + kółko i klawisze +/-/0 zmieniają zoom mapy" (real, fails alone)**

- `locator.click: Test timeout of 60000ms exceeded` for "Collapse strategy cards": 77 of 89 retries
  report `<li data-current="true" aria-current="step">…</li> from <div id="ds-portal-root">…</div>
  subtree intercepts pointer events`. The snapshot shows a portaled tutorial callout ("Pick a
  Strategy Card", `Callout`/`Ticks`) sitting over the strategy banner.
- Probable ticket: **T-0044** (live guide + `Callout` placement); T-0053 owns the "never cover a
  decision" rule and is the natural second owner.
- Alone: **yes** — `npx playwright test e2e/tools.e2e.ts` → 1 failed / 2 passed in 131.8 s, identical
  interceptor.

No flaky result was seen: all four reproduce in a single rerun. Nothing else failed.

### Commit proposal (`git status --short`, 306 entries)

Written as the order they would go in; every group is green on its own QA except where a failure
above is named.

| commit | entries | content / tickets |
| --- | --- | --- |
| 1. battle | 41 | `domains/battle/**` (BattleCenter, BattleSmoke, BattleVolley, volleyField, patrols, flightMath, dicePainter, flightDirector, formationLayout, manoeuvres, BattleSignatureFx, useBattleFx + tests), `entities/replay/**`, `map/components/UnitStack*`, `UnitStack/*`, `layers/MapUnitTransitionLayer.tsx`, `layers/WarSunGates*`, `map/components/Token*` — T-0041, T-0042, T-0051, T-0052 |
| 2. animations + engine facts | 100 | `src/core/{activity,ability_notes,capture,game_state,unit_ops,triggers}.py`, `src/core/hooks/factions/**`, `tests/factions/**`, `tests/test_activity.py`, `tests/test_triggers.py`, `api/boardQueries.ts`, `KeyMoments/**`, `layers/{Bastion,Firmament,Hero,Keleres,RalNel,signature}*`, `heroFxStage*`, `yinPodSpot.ts`, `shared/ui/SignatureMarks/**`, `pages/DevFxPage*`, `ActivityPanel/describeActivity.tsx`, `docs/rules/R64.md` — T-0043…T-0045 (fx), T-0054…T-0065, T-0071, T-0072 (F1 breaks the backend guard here) |
| 3. tutorial + training game | 54 | `domains/tutorial/**` (incl. `guides/`, `Callout`, `domSignals`, `gameNeed`, `placement`), `domains/setup/TrainingGame*`, `trainingGame*`, `e2e/training-game.e2e.ts`, `tutorialTarget` attributes in `exploration/`, `production/`, `technology/`, `relics/`, `invasion/`, `map/components/{MapTile,MultiSelectHud}`, `game-shell/{GameStatePanel,SecondaryDecisionModal,StatusPhasePanel,TacticalActionWindow}` — T-0044, T-0046, T-0047, T-0048, T-0053 (F3, F4 break here) |
| 4. agenda | 22 | `domains/agenda/**`, `game-shell/components/Notifications/**` (`inlineRefusal.ts`), `PhaseNoticePanel.tsx` — T-0045, T-0049, T-0056 |
| 5. presence + hands | 13 | `domains/presence/**`, `BottomHandDock/**` (incl. `ReactionBannerShell`, `useHandDockClear`), `docs/rules/R44.md` — T-0067 |
| 6. menu, strategy card, popovers | 21 | `pages/MainMenu*`, `pages/StartScreen.tsx`, `shared/ui/SmoothPopover.tsx`, `shared/ui/StrategyCardPicker/**`, `game-shell/components/TurnControls/**` (`cardZoneLayering`, `StrategyCardImage`), `ResourceBar/fitStrip.ts` + `useFitStrip.test.tsx`, `hooks/useHudMetric*`, `navigation/cleanView.ts`, `settings/`, `main.tsx` — T-0052 (banner height), T-0061, T-0068, T-0069, T-0070 |
| 7. bots and config | 6 | `assets/config/engine_config.json`, `src/api/app.py`, `tests/engine/test_bot_runner.py`, `tests/test_wait_reasons.py`, `docs/rules/R65.md`, `docs/bot/ARENA.md` — T-0050 |
| 8. packaging | 2 | `packaging/build_release.py`, `build.cmd` — **no ticket** (see stray) |
| 9. agents and docs | 14 | `.opencode/agents/*` (8), `.opencode/opencode.json`, `docs/README.md`, `docs/ANIMATIONS.md`, `docs/ANIMATIONS_LORE.md`, `docs/ANIMATIONS_PLAN.md`, `docs/handoff/` |
| 10. tickets | 33 | `docs/tickets/T-0041…T-0072` + `docs/tickets/README.md` |

### Stray files that belong to no ticket

- **`build.cmd` + the `--dated` half of `packaging/build_release.py`** (`tag_folder_with_date`,
  `--dated` flag, zip named after the dated folder). No ticket mentions it; T-0050 explicitly wrote
  "`packaging/`: no code change needed". It is a finished one-click release wrapper — the
  orchestrator has to decide whether it is a commit of its own or gets dropped.
- **`docs/ANIMATIONS_PLAN.md`** — the per-faction tick sheet dated 2026-12-05, a working document of
  the orchestrator/user; no ticket names it (T-0043/T-0057/T-0064 only name
  `docs/ANIMATIONS_LORE.md`).
- **`frontend/test-results/T-0052/mine/`** — a copied source tree (10 files, two of them
  `*.test.tsx`) from T-0052's screenshot A/B. It is the direct cause of F2. The screenshots in
  `frontend/test-results/T-00xx/` are intended evidence and git-ignored; this subfolder is not.
- **`frontend/src/domains/game-shell/components/BottomHandDock/ClaimableObjectivesBanner.module.css`**
  — modified, named by no ticket (probably T-0061's shell layout; harmless either way).

### Skipped

- None of the ticket's commands. `tests/engine/` was run only as `test_bot_runner.py`, as the ticket
  asks. `docs/handoff/` and `docs/tickets/README.md` were only counted, not read.

### Open questions

1. F1: should the guard skip superseded leaders (`declare_superseded`), or is `heroBoardFx.ts` meant
   to keep a recipe for every engine hero? That decides the fix owner (guard vs T-0072).
2. F3: is the user decision in T-0044 still binding (offer before the pick)? If yes, `offerAllowed`
   must change; if T-0048's rule wins, `network-game.e2e.ts` must change instead.
3. F4: is the callout allowed to sit over the strategy banner's own collapse button, or is it a
   placement bug with a known fix? It is a pointer-receiving overlay, so it also blocks the banner
   for a real player, not only for the test.
