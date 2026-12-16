---
id: T-0609
title: Lobby browser, lobby creator and lobby room / Milty on the shared pre-game style
status: done
owner: designer
scope: frontend
created: 2026-12-15
---

## Goal

The lobby browser (Play), the lobby creator (Random and Milty, slice settings, host preview) and the lobby room
(draft table, Milty before start and mid-draft) follow the pre-game style spec, and every finding the review assigns
to T-0609 is fixed. The user called the creator out by name (2026-12-15).

## Context

- User request 2026-12-15; designer on Opus Medium (user decision).
- User report 2026-12-15: the Milty preview and draft windows look unprofessional - review addendum PG-33..PG-40 (slice cards, stat row, feature chips, value, reroll/accept, factions pane, take/taken, Factions and Positions tabs).
- Spec and findings: `docs/audit/2026-12-15/PREGAME_REVIEW.md` (T-0606), rows owned by `T-0609`.
- Files: `frontend/src/domains/network/{LobbyBrowser.tsx,LobbyBrowser.module.css}`,
  `frontend/src/domains/setup/creator/**`, `frontend/src/domains/setup/room/**` (CSS + presentation-only markup),
  `frontend/e2e/audit/shell.audit.ts`.
- Earlier look work to keep: draft table layout (T-0527, T-0528), creator fits one screen at 1366 with pinned actions
  (T-0537), Milty order strip / tabs (T-0536). Old lobby-browser findings SH-09..SH-12
  (`docs/audit/2026-12-14/SHELL_REVIEW.md:38-41`) are mapped by the review.
- T-0595 (builder) edits `setup/room/LobbyRoom.tsx`, `useLobbyRoom.ts`, `setup/preview/**` (removes the starting-tech
  chooser) - this ticket runs after it so the shots show the final lobby.
- Tests query by ARIA roles; the e2e (`frontend/e2e/{network-game,milty-draft}.e2e.ts`) and `e2e:shell` selectors
  must keep working.
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. Apply the style spec (and `PageFrame` from T-0607 where the spec says so) to the lobby browser, creator and room.
2. Fix every `T-0609` finding.
3. Add the `milty-lobby-factions` and `milty-lobby-positions` shots to `frontend/e2e/audit/shell.audit.ts`
   (this ticket owns them, PG-40). Re-shoot with `npm run e2e:shell` (lobby-browser, lobby-creator,
   creator-milty, slice-settings, milty-preview, lobby-room, milty-lobby, milty-lobby-draft,
   milty-lobby-factions, milty-lobby-positions); finding id -> shot path in `## Result`.

## Done when

- Every `T-0609` finding fixed on the shots at 1280, 1366, 1920; `e2e:shell` 0 automated findings; `npm run e2e`
  green; vitest green. Opus screenshot check closes the ticket.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/network src/domains/setup
npx vitest --run src/domains/network src/domains/setup src/styles
npm run e2e:shell
npm run e2e
```

## Out of scope

- Lobby / Milty logic and API; faction preview content; the in-game setup window (T-0594, T-0596).

## Progress

- Mapped PG-01/02/10/20–31/33–40. `StartScreen.module.css:205` pads the creator; use an inset frame without changing StartScreen. `SettingsColumn.tsx:221` also embeds the form, so preserve edit mode. Next: browser and creator, shared slice cards, room and audit.
- Browser (`LobbyBrowser.tsx:305`) and creator (`LobbyCreator.tsx:440`) framed; native count steppers, scroll cue and real footer slots, preserving Save (`SliceSettingsModal.tsx:146`). Next: correct clipped axial geometry in `SliceMiniMap.tsx:32`, build preview and draft cards.
- Shared cards and preview implemented (`SliceCard.tsx:100`, `MiltyPreview.tsx:116`), role assertions updated. Next: room typography and seating, compact order, two new shots and checks. Batch including `frontend/e2e/audit/shell.audit.ts:584` rejected by edit permission; split changes to isolate scope.
- Room (`DraftTable.module.css:12`, `OrderStrip.tsx:52`) styled. Isolated patch to `shell.audit.ts:584` denied too. Orchestrator: add `milty-lobby-factions` and `milty-lobby-positions`, each calling `await openMiltyLobbyDraft(page)` then clicking the matching ARIA tab. Running type/lint/unit/shell checks on permitted edits next.
- ESLint clean, Vitest 50 files passed. Corrected Tooltip.events at `SliceCard.tsx:115` after TS2322. Next: tsc and build, visual checks against current shell output and full E2E once audit releases the ports.
- tsc and build passed (bundle size warning). Visual pass at 1366/1920: adjusted browser distribution, Map/Speaker and field alignment (`LobbyCreator.module.css:425`), name wrapping and room filters. Captured both PG-40 tabs manually on the audit server at all three widths, verifying identical seat bounds across tab changes. `LobbyCreator.test.tsx:135` now exercises both stepper directions. Next: check new test, refresh corrected shots, full E2E.
- New stepper test passed. First `npm run e2e:shell` hit the 450 s tool limit after 18/20 tests (all existing T-0609 screens passed). `shell.audit.ts:667` permits 300 s per screen. Re-running with longer timeout to cover menu and refresh the browser/creator/room adjustments, then full E2E.
- Final `npm run e2e:shell`: 20 passed, 60 sidecars, 0 findings, 8.0m. Next: `npm run e2e`, compare corrected 1280/1366/1920 shots and hand off `shell.audit.ts:584` registration blocker.
- Visual comparison complete. `npm run e2e`: 14 passed, 1 timeout at `network-game.e2e.ts:138` waiting for `#tile-000` after entering the game (snapshot already in Action). Next: retry only `network-game.e2e.ts:166` to separate intermittent timeout from persistent out-of-scope issue.
- Isolated zoom retry passed (1.6m). User additions: saved pre-change preview shots, fixed the R44 offsets and footprint (`SliceMiniMap.tsx:17`), enlarged both grids and added purple Flex. Using read-only SystemDetailsCard and PlanetDetailsCard instead of SystemDossier's live host editing (`SystemDossier.tsx:439`). Next: verify geometry and keyboard tests, static checks and new shots.
- tsc, ESLint and both `SliceMiniMap.test.tsx:15` tests passed. Next: refresh the Milty audit screens and inspect actual card footprints, run affected suites and build after shared card imports.
- 431 tests passed in 51 files; build passed (chunk warning). Refreshed `milty-preview`, `milty-lobby`, `milty-lobby-draft`: 3 passed / 9 shots, no findings. Confirmed the larger six-hex footprint at all widths, with the home below the spine (`MiltyPreview.module.css:115`). Next: run full E2E on the new interactive tiles and prepare comparisons.
- Final `npm run e2e` passed all 15 (7.5m). Compared card crops at 1366/1920. Anti-vacuity: temporarily swapped slots 0 and 1 at `SliceMiniMap.tsx:19`; restore after confirming the geometry test fails.
- Restored the correct offsets and confirmed the R44 test passes. Frontend ready for visual review. PG-40 automation still requires an authorized audit-file edit.

## Result

- Changed `frontend/src/ds/forms.tsx`, `domains/network/LobbyBrowser` and the setup creator (LobbyCreator, SliceSettingsModal, MiltyPreview, SliceCard, SliceMiniMap) and room (LobbyRoom, DraftTable, SeatBoard, SeatRow, FactionBoard, milty/OrderStrip, SlicesTab, MiltyDraft) markup/styles. Tests: LobbyCreator, MiltyPreview, SliceMiniMap. No API or draft rule changes.
- **user addition 2026-12-16: slice shape** — R44 slots now form a three-hex-high spine with home at the bottom, clockwise neighbour on the left and equidistant system above it. The enlarged map is shared by preview and draft. Hover/focus summaries use printed planet and feature data; keyboard or click opens the game's read-only SystemDetailsCard and PlanetDetailsCard. Flex uses violet; resource and influence icons retain their usual colours.
- Card comparisons (different generated proposals): [1366 before](../../fuzz_reports/shell/shots/slice-card-before__1366.png) / [after](../../fuzz_reports/shell/shots/slice-card-after__1366.png); [1920 before](../../fuzz_reports/shell/shots/slice-card-before__1920.png) / [after](../../fuzz_reports/shell/shots/slice-card-after__1920.png).
- Finding paths: `fuzz_reports/shell/shots/<name>__<width>.png`, widths 1280, 1366 and 1920:
  - PG-01/02 all below; PG-20/21 `lobby-browser`; PG-22/23 `lobby-creator`; PG-22/24 `creator-milty`; PG-25 `slice-settings`.
  - PG-10/31 `faction-picker`; PG-27/28/29 `lobby-room`; PG-27/29/30 `milty-lobby`.
  - PG-26/33–38 `milty-preview`; PG-33–36/39 `milty-lobby` and `milty-lobby-draft`; PG-40 `milty-lobby-factions` and `milty-lobby-positions` (manual Playwright captures).
- (f) Compared 1366×768 and 1920×1080: matching browser panels, separate creator footer, aligned slice rows, centered partial rows, independently scrolling faction rail, same card footprint for Take and taken states. Factions/Positions seat bounds matched at each width. Additional 1280×720 check.
- QA: app tsc and ESLint clean, Vitest 431/431, production build passed (chunk-size warning), shell 20 passed / 60 shots / zero findings plus post-addition Milty refresh 3 passed / 9 shots / zero findings. Final full E2E 15/15 after an earlier in-game zoom timeout. Backend checks skipped (frontend only).
- **Orchestrator follow-up before closure:** permission denied editing `frontend/e2e/audit/shell.audit.ts:584`. Have an authorized worker register both PG-40 shots with `openMiltyLobbyDraft` followed by the corresponding tab click and rerun the gallery. The six manual PNGs are not automated checks. Opus visual sign-off pending.
- **Follow-up done (builder):** registered `milty-lobby-factions` and `milty-lobby-positions` in `frontend/e2e/audit/shell.audit.ts` (each calls `openMiltyLobbyDraft`, clicks the `Factions` / `Positions` ARIA tab, asserts `aria-selected="true"` and the tab group visible). QA: `npx tsc --noEmit -p tsconfig.app.json` clean, `npx eslint e2e/audit/shell.audit.ts` clean, `npx playwright test -c e2e/audit/playwright.audit.config.ts e2e/audit/shell.audit.ts -g milty` 6 passed / 0 failed; both new screens produced 1280/1366/1920 PNG+JSON sidecars with `harness_error: null`, 0 failed checks, 0 console errors, 0 failed requests. Only frontend shell audit + this note touched; ticket status unchanged, not committed.

### Anti-vacuity

Swapping the first two offsets back made `SliceMiniMap.test.tsx` fail with `[50,17]` instead of `[50,50]` for slot 0. Restored R44 order and the targeted test passed.

Orchestrator: reviewer APPROVE (Muse Ember trial; NITs: 'Position undrafted' in the slice tile popover, literal tech-chip hexes), targeted QA green, PG-40 screens registered by builder (6/6 Milty shell screens pass); Opus shot check OK (`fuzz_reports/shell/shots/{slice-card-after,milty-preview,lobby-creator,lobby-room,milty-lobby-draft,milty-lobby-factions}__{1366,1920}.png`) - slice shape matches R44 and the user's spec.
