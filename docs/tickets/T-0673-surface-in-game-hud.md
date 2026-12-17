---
id: T-0673
title: Surface pass - in-game HUD - top bar, sidebar, right rail, bottom zone, announcements and floating windows as one screen (absorbs T-0636, T-0571, T-0586, T-0667)
status: done
owner: designer
scope: frontend
created: 2026-12-17
---

## Goal

The game screen is designed once, as one composition around the map: the top bar, the left turn-order sidebar, the
right Activity rail, the map tools and turn controls, the bottom zone (hand dock with planets, follow / held-play
prompts, my strategy card, the turn panel), phase announcements and the floating decision windows each have their
place, nothing covers anything else, nothing jumps when a prompt appears or the turn changes, and everything uses
the same frame, gold, fonts and controls as the scenes and the menu. The designer owns the look and composition of
this whole surface.

## Context

- User 2026-12-17: "denerwuje mnie ze robimy ta sama robote w malutkich ticketach zamiast miec porzadny UI";
  user decision 2026-12-17: one large designer ticket per surface. This one absorbs four open designer tickets; their
  problem lists, findings and behaviour stay binding - read them as the brief:
  - T-0636 `docs/tickets/T-0636-bottom-hud-zone-one-layout.md` - bottom zone in one layout, dock sized to its cards,
    map-pick yield via the T-0497 mechanism, planet cards in the hand, `--hand-dock-clear` / `--hud-right-w` kept
    measured from the real boxes; AG-19, AG-29, AG-30;
  - T-0571 `docs/tickets/T-0571-floating-modals-clear-dock-and-politics.md` - floating windows centred in the free band
    between the banner slot and the dock, More-below cue never on text, Politics full card names; SC-11, AG-06, AG-07,
    AG-10..12, AG-14, AG-15;
  - T-0586 `docs/tickets/T-0586-activity-feed-docked-right-rail.md` - Activity feed as a docked, foldable right rail
    (`L`, remembered, folded by default under 1440 px) styled as the turn log; this includes its small behaviour
    (fold state, keyboard) - the designer may write it, with tests;
  - T-0667 `docs/tickets/T-0667-phase-announcement-full-width-once.md` - one phase announcement, edge to edge across
    the map area, text centred; other notices evenly inset.
- Before this ticket: T-0670 (one gold, one type system, `tokenDiscipline.test.ts`), T-0668 (alignment / band-width
  audit findings), T-0672 (aligned DS primitives - build on them, do not fork them), T-0671 (scene family - the HUD
  must leave the scenes' frame and the dock contract intact), T-0662 (dock above scenes, real `--map-viewport-top`).
- Edge ownership and per-width rules already exist: `frontend/src/ds/STYLE.md` "Edge ownership" and the 1280 / 1366 /
  1920 paragraph - implement them; change STYLE.md only where this pass sets a better rule.
- Large ticket: the orchestrator may commit at zone checkpoints (top + sidebar, right rail, bottom zone, windows +
  announcements) under this one ticket, each with green QA; `## Result` keeps one section with `### Checkpoint n`.
- Hard constraints: `docs/UI_DECISIONS.md` (e) top bar and the reaction / held-play banner slot never covered, the
  Decisions panel collapses to its pill while another decision window is open, (f) balanced at 1366x768 and
  1920x1080 (also 1280x720), (g) click budget unchanged; planets and systems picked only on the map (plus planet cards
  in the dock during a payment); cards played by dragging from the hand, also while the dock is collapsed; no colour or
  font literal; layers only from `frontend/src/styles/zIndexVariables.css`; 12 px floor; tests by ARIA role.

## Steps

1. Baseline shots at 1280, 1366, 1920 for every state named in T-0636, T-0571, T-0586 and T-0667 Steps 1, plus a
   battle scene and the action panel open (`npm run e2e:windows`, `npm run e2e:shell`, `npm run e2e:flow`); record
   each listed finding as present or gone.
2. Zone by zone, in the order the orchestrator commits: top bar + left sidebar; right rail (T-0586); bottom zone
   (T-0636); floating windows (T-0571) and phase announcement (T-0667).
3. Tests updated for each zone (rail fold + `L` persistence, one announcement per phase change, AppModal bottom
   clearance, Politics full names, dock map-pick yield), e2e selectors updated.
4. After shots at the same states and widths; `## Result` lists every finding from the four absorbed tickets as
   gone or still present (with the reason), and what was checked for (f).

## Done when

- At 1280/1366/1920 no HUD piece overlaps another or the top bar / banner slot; nothing moves on prompt or turn
  change; the dock is no larger than its cards and yields to map picks.
- The findings of T-0636, T-0571, T-0586, T-0667 are gone on the after-shots; T-0668 alignment findings zero for HUD
  components.
- Click budget unchanged; existing and new tests green; `tokenDiscipline.test.ts` green; Opus shot check closes each
  checkpoint.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell src/shared/ui src/domains/strategy src/domains/map/components src/domains/player/components
npx vitest --run src/domains/game-shell src/shared/ui src/domains/strategy src/domains/map/components src/domains/player/components src/styles
npm run build
npm run e2e:flow
npm run e2e:windows
```

## Out of scope

- `frontend/src/ds/**` primitives (T-0672 owns them; report a primitive bug instead of patching it locally),
  scenes (T-0671), pre-game screens (T-0672), the briefing window (T-0618), game rules and phase flow in `src/`.

## Progress

- Read all four briefs. `windows.audit.ts:76` lacks 1280; add that width and capture targeted baselines before changing HUD. `PannableMapView.tsx:219` hosts tools separately from dock and turn controls (299–304); reserve rail via shared CSS. Added scope per orchestrator: counters, alignment and setup/lobby leftovers.
- Top track and setup corrections implemented. `fitStrip.ts:7` drops only help/labels; `themeSharedTokens.css:210` reserves the second row. Existing held-play shot shows the dock tools escaping the bar. Next: persistent Activity rail and coordinated tracks; no checkpoint QA yet.
- Rail/store (`appStore.ts:702`), turn/hand tracks (`TurnControls.module.css:17`, `BottomHandDock.module.css:34`), shared pick measurement (`PromptDock.tsx:96`), windows (`AppModal.tsx:265`) and single phase band (`PhaseSweep.tsx:67`) implemented. New tests include pick clearance and persisted L. Next run static, unit and build checks; inspect screenshots for fit and remaining audit offenders.
- First tsc and ESLint passed. Vitest 1398/1402; updated three old geometry assumptions and removed the mocked clearance hook (`BottomHandDock.test.tsx:68`). Added breakpoint-resize handling for the shared audit page and aligned hint icon, compact hand fan and Played badge. Next: rerun failed tests and after shots.
- Rerun 46/46 passed, build passed (chunk warning). 8100/5273 busy on baseline. `windows.audit.ts:1587` cycles the three widths. Next: flow and targeted after sweep on alternate ports while baseline owns defaults.
- `fuzz_reports/673/board-{1280,1366,1920}.png`: stores fit, rail reserves 365px at 1920, collapsed dock ends 12px before actions. Refined hand tiles, rail search, short-screen card slot and removal footer (`RemovalWindowModal.tsx:150`). Flow failed waiting for tile 101 and lost shared Playwright artifacts; `tactical-flow.e2e.ts:434` now contains updated setup handling from another session. Retry with isolated output, validate latest changes.
- Latest tsc, lint, 53 affected suites passed. Isolated flow trace ended while still loading Vite modules (831 requests, black frame); setup helper was already in HEAD. Gate `tactical-flow.e2e.ts:484` on successful web-data before looking for overlays; no click or tile assertions removed. Next: retry and inspect fresh isolated shots.
- Flow 1 passed (2.6m); narrowed windows + shell 33 passed, broad baseline 170 passed. Inspected 27 isolated frames (`fuzz_reports/673/m{1280,1366,1920}.jpg`): Politics now fits, production and removal still intersected, 720p secondary cut off. Adjusted production track (`CapacityModal.module.css:9`), cue edge, planet centring, tech padding and secondary spacing. Next: focused QA and fresh regression shots for these decisions.
- 83 regression tests and affected ESLint passed. Added actual toolbar breakpoint/remembered-fold coverage (`FloatingMapToolbar.test.tsx:34`), kept temporary hand display from persisting a rail fold. Next verify rail and review shell and final sidecars.
- Rail 5/5 after waiting for the real transition; shell contact sheet `fuzz_reports/673/shell.jpg` inspected. Six-save audit passed but two sidecars still had clipped buttons (Politics 1366, Trade 1280). `StrategyPrompt.module.css:475` now gives occupied pile extra width and uses one row of controls; compacted Trade, added planet payment outline/lift. Next: recheck both saves and final types.
- Final Politics/Trade sidecars clean at all widths, tsc passed. 152/154 tests passed; the two failed checks selected `.fan .card` instead of `.card` (and similarly `.cardName`). Anchored the helper in `HandCard.test.tsx` and asserted both the base and fan variants. Next: run this file, verify remaining shot coverage.
- `HandCard.test.tsx` 10/10; lint clean. No Council/Fleet Pool repro among nine official fleet saves (`fuzz_reports/673/council.jpg`). Next: capture sustain and phase bands using an isolated viewer and client-only phase changes, then report.
- `fuzz_reports/673/last.jpg`: action band x=0 width=1280 centred; injected status did not appear on the synthetic tactical state. Sustain buttons clear at all sizes but 1920 space cannon intersected the removal window. Extended `CapacityModal.module.css:20` measured offset to every slotted tactical step. Next: verify this case and phase geometry.
- Sustain after fix: tactical right 752, modal left 781.6. Action band x=0 widths 1280/1366/1555.2 (rail 364.8). No injected status shot; parameterised `PhaseSweep.test.tsx:12` with `status.scoring`. Sidecars also identified the AutoButton flex-start override in Funds (`ProductionPanelBody.module.css`, `.fundsHead`); centre it locally. Next: final targeted tests and handoff.
- Phase and production 16/16, lint clean. Handing off for shot review; evidence and outstanding cases below.

- Attempt 2: measured actual desktop CSS in Chromium with a 520px toast and both rail states. `TurnControls.module.css:17,361` share a 268px track. Retained actionDrag; strengthened `TableRoll.layout.test.ts:27` and corrected comments. Next: whole Vitest, tsc, touched-file lint.
- Attempt 2 checks complete: 3677/3677 tests passed, app tsc and touched-file ESLint clean. Ready for review.

## Result

### Checkpoint 1 — stores, sidebar and setup

- `ResourceBar`, `themeSharedTokens.css`, `MapUI.module.css`, `PlayerStatsArea`, `ScoredSecret`, `Tech`, `ProductionPanelBody`: all counter groups visible at 1280/1366/1920. Narrow tables reserve a second row. The 300px sidebar retains its existing fold mechanism; the hand now clears it. TG/commodity and hint offsets gone in sampled audits; secret and tech insets balanced. PromissoryNote already has equal 9px padding; the seal is intentional. Funds Auto alignment corrected after the last shots, not remeasured. ObjectiveTable baselines and StoresGauge gutters left unchanged as directed.
- `ObjectiveDetailsCard`, `GameSetupOverlay`, `LobbyBrowser`, `SeatBoard`: tightened reveal layout, restored CTA focus colour, removed stretched lobby spacing and merged speaker CSS. See `fuzz_reports/673/shell.jpg`.

### Checkpoint 2 — Activity

- T-0586 floating map obstruction gone in sampled desktop shots. `FloatingMapToolbar`, `PannableMapView`, `ActivityPanel`, `AbilityPrompts`, `appStore.ts`, new `state/activityRail.ts`, shortcut and toolbar tests: rail defaults open from 1440, saved choice overrides breakpoint, L toggles. Map width 1555.2 at 1920. Battle uses the full scene. Search, export, fold headers and quieter skipped facts remain in the same log. Snapshot saves showed an empty history; populated multi-round density still needs visual review.

### Checkpoint 3 — bottom zone

- `BottomHandDock`, `TurnControls`, `PromptDock`, `HoldControls`, `HeldPlayBanner`, `TacticalActionWindow`: AG-19 and AG-30 gone on sampled held-play/placement shots (whole labels, horizontal fan scroll, sidebar clear). AG-29 gone for the measured target in the new yield test; ingress save showed the folded dock, not a live human pick. Planet cards use the existing payment handlers. No z-order changes.

### Checkpoint 4 — decisions and announcements

- `AppModal`, `CapacityModal`, `RemovalWindowModal`, `SecondaryDecisionModal`, `StrategyPrompt`, Politics tests: SC-11 and AG-10 gone on production/removal shots; AG-11 gone with fixed footer and sealed scroll cue. AG-06/07 gone (whole drawn names and placement controls), AG-14/15 gone (Trade and secondary clear hand/banner). AG-12 **unverified**: no Council + Fleet Pool combination among nine official fleet saves; retain for review rather than assuming fixed.
- `PhaseSweep`, new `PhaseSweep.test.tsx`, `PhaseNoticePanel`, `NotificationArea`: duplicate notice removed, even insets, Action band fills map at all three widths. Both phase transitions passed unit tests. Synthetic status change did not show a band in browser; verify a real action → status transition before sign-off.
- (f) `fuzz_reports/673/` has three-width `action-*`, `sustain-*`, battle, held-play, production and strategy captures; `m*.jpg` are intermediate contact sheets. Prefer latest `fuzz_reports/windows/shots/official/` PNG/JSON pairs for Politics, Trade, capacity, fleet grant and secondary. Last six targeted cases have no failed window checks across the three widths after the two-case rerun. Layout warnings are separate from those checks.

### QA and handoff

- App tsc, scoped ESLint and build passed (large chunk warning; build before final refinements). Initial scoped Vitest 1398/1402; all failures corrected and rerun, including later fan-selector and rail-transition tests. Styles/token checks passed. No final monolithic rerun.
- `e2e/tactical-flow.e2e.ts` waits for web-data before dismissing setup on cold Vite; flow passed 1/1 with unchanged click budget. `e2e/audit/windows.audit.ts` adds 1280. Filtered baseline 170 passed; `npm run e2e:windows` with AUDIT_ONLY 33 passed including shell; follow-ups 6/6 and 2/2. Full unfiltered gallery, exhaustive before/after pairs, backend QA and Opus review not run. Orchestrator to review the outstanding shots above. No commit.

### Attempt 2

- Retained `actionDrag.el` for `--hud-right-w`. Chromium with the real CSS and maximum 520px toast measured identical action/card left edges. At 1280/1366/1920 the toast cleared them by 96/139/416px folded and 12/12/51.2px with Activity open.
- `TableRoll.layout.test.ts` now guards both track widths and offsets, the measured edge, toast width, shift and clamp. Corrected stale comments in `TableRoll.module.css`, `PhaseSweep.tsx` and `TurnControls.tsx`.
- Whole `npx vitest --run`: 478/478 files, 3677/3677 tests passed (150.63s). App tsc and ESLint on all three touched TS/TSX files exited 0. No runtime change; build and full e2e not repeated. Status review, uncommitted.

- Opus shot check: OK (`fuzz_reports/673/action-{1280,1920}.png`, `heldPlay-534-1366.png`): all top-bar counters visible at 1280/1366 (second row), Activity rail open at 1920 beside the map, dock and action panel clear, sabotage banner in its slot. Follow-ups (not Done-when failures): at 1366 the hand fan's `+1 >` button overlaps the 4th card's text; AG-12 (Council + Fleet Pool overlap), a populated multi-round Activity rail and a live action -> status band remain unverified (no save with that state). Reviewer APPROVE (nit: rail `--activity-w` snaps before the 180 ms close slide). Orchestrator QA: tsc 0, full vitest 478 files after attempt 2 (3677 passed per designer; my rerun of dice/TurnControls/KeyMoments 337 passed), build OK.

