---
id: T-0671
title: Surface pass - scenes - invasion and battle as one framed, flowing scene family (absorbs T-0663, T-0666)
status: done
owner: designer
scope: frontend
created: 2026-12-17
---

## Goal

The big moments of a turn feel like one film, not a stack of boxes: when my tactical action reaches the invasion,
the invasion scene opens on its own with the system's planets as the stage; ground combat flows into the battle
scene and back; space combat uses the same battle scene. Every scene sits under the top bar with its own proper
frame, keeps the hand dock visible at the bottom, puts the current step's controls in one obvious place and never
jumps between sub-steps. Council, technology and the production grant scene stay in the same family (same frame,
same header, same action place). The designer owns the look and the composition of this whole surface.

## Context

- User 2026-12-17: "mamy regres ze nagle panel inwazji zostal zredukowany do jakiegos boxa, a chcialem zeby fazy
  byly plynniejsze, nie ma tyle klikania, otwieraja sie same"; "denerwuje mnie ze robimy ta sama robote w malutkich
  ticketach zamiast miec porzadny UI". User decision 2026-12-17: one large designer ticket per surface; this one
  absorbs T-0663 (battle frame) and T-0666 (invasion look + transition).
- User decisions 2026-12-16 (T-0664): invasion = fullscreen scene ("jak bylo wczesniej, ale nie 1 do 1, tylko
  porzadnie"), then the ground battle as a second scene, smooth hand-over; battle "pod paskiem, ale z wlasna
  ramka"; the hand dock visible in battle.
- Behaviour is done before this ticket: T-0661 (landing not stuck), T-0662 (scene portal layer under the dock, real
  `--map-viewport-top`), T-0665 (tactical invasion opens the scene, ground combat follows and returns, no click
  added), T-0670 (one gold, one type system - use tokens only). Do not re-do their logic; class and attribute hooks in
  their `.tsx` files are allowed.
- Reference for "before": `git show 50f20a0d:frontend/src/domains/invasion/InvasionOverlay.tsx` (the liked fullscreen
  invasion); what the user called ugly: `frontend/fuzz_reports/642/attempt2/*/06-invasion-commit.png`.
- Problem lists to clear (carried over): T-0663 `docs/tickets/T-0663-battle-scene-framed-under-top-bar.md` (battle top
  looks cut off by the bar, empty band where the dock should be, unbalanced sides); T-0666
  `docs/tickets/T-0666-invasion-scene-look-and-transition.md` (pairing of forces per planet, one control place,
  continuous scene <-> battle move); findings SC-05, SC-06, AG-28 (`docs/audit/2026-12-14/SHELL_REVIEW.md:80-81,120`).
- Where things live: `frontend/src/domains/invasion/**` (`InvasionOverlay`, `InvasionPanelBody`, `InvasionPlanetCard`,
  `InvasionFx`), `frontend/src/domains/battle/**` (`BattleOverlay` and sub-components), the shared shell
  `frontend/src/ds/FullscreenWindow.*` and `SceneShell` (a frame that belongs to every scene goes here; then check
  Council, technology and production grant shots too).
- Hard constraints: `frontend/src/ds/STYLE.md` (incl. the "Single sources" rule from T-0670 - no colour or font
  literal; `tokenDiscipline.test.ts` must stay green); `docs/UI_DECISIONS.md` (a) as rewritten by T-0664, (e) nothing
  covers the top bar or the reaction / held-play banner slot, (f) balanced at 1366x768 and 1920x1080, (g) click
  budget unchanged (`frontend/e2e/flowBudget.ts`); 12 px floor (`frontend/src/styles/minFontSize.test.ts`); layers
  only from `frontend/src/styles/zIndexVariables.css`; dice only on the 3D stage; `prefers-reduced-motion` = instant
  swap; tests by ARIA role.
- Tests to keep green (update CSS-contract strings if a rule moves): `frontend/src/domains/battle/battleCenterLayout.test.tsx`,
  `BattleOverlay.*.test.tsx`, `InvasionPlanetCard.test.tsx`, `InvasionOverlay.test.tsx`, `InvasionPanelBody.test.tsx`,
  `frontend/src/ds/FullscreenWindow.test.tsx`; e2e `frontend/e2e/tactical-flow.e2e.ts`.

## Steps

1. Baseline shots at 1280, 1366, 1920 (`npm run e2e:flow` plus `npm run e2e:windows`): space combat, assign hits,
   every invasion sub-step (bombardment, landing, Space Cannon Defense, establish control) for a 1-planet and a
   2-planet system, ground combat entry and return, a component invasion, a reaction banner over a scene, Council
   and technology scene for the family check.
2. Design and implement the scene family: shared frame and header, stage, one action place, dock in the composition.
3. Invasion scene content per sub-step and the scene <-> battle transition (reduced motion: instant).
4. Update CSS-contract tests and e2e selectors touched.
5. After shots at the same states and widths; `## Result` lists what was checked for (f) and which T-0663 / T-0666
   problems are gone.

## Done when

- Invasion, space and ground combat at 1280/1366/1920: framed header directly under the top bar, nothing clipped,
  hand dock visible and the stage ends cleanly above it, reaction slot free.
- Invasion controls visible without scrolling at 1366x768 for a 2-planet system; paired forces same height; nothing
  moves between sub-steps; entering and leaving ground combat reads as one continuous move.
- Council, technology and grant scenes share the frame and still fit; click budget unchanged.
- All listed tests green; `tokenDiscipline.test.ts` green; Opus shot check on the after-shots.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion src/domains/battle src/ds
npx vitest --run src/domains/invasion src/domains/battle src/ds src/styles
npm run e2e:flow
```

## Out of scope

- Invasion / battle logic and routing (T-0665), stacking and `--map-viewport-top` (T-0662), dice logic, rules.
- The rest of the game screen (T-0673) and pre-game screens (T-0672).

## Progress

- Located separate layouts: `InvasionPanelBody.module.css:55` stacks full-width cards;
  `BattleOverlay.module.css:28` carries dock clearance inside the art. `tactical-flow.e2e.ts:483`
  fixes 1600x900, so capture additional viewports at the same checkpoints before styling.
- Baselines in `frontend/fuzz_reports/671/before/{1280,1366,1920}`: the flow actually has three
  planets, third clipped and top chrome missing. `InvasionFx.tsx:58` assumes a 350px stage;
  scale its complete coordinate system, not the globe alone. Council (`CouncilWindow.tsx:238`)
  and grant (`ProductionOverlay.tsx:93`) are not SceneShell users; share the header treatment
  through existing DOM markers, without moving them. Next: shared frame, card row and QA.
- First layout pass in `FullscreenWindow.module.css:44`, `InvasionPanelBody.module.css:3`,
  `BattleOverlay.module.css:14`. Next: verify card geometry and hand clearance live, then QA.
  `reactionPause-invasion.start` audit saves reject PAX 1.0; official battle held-play saves load.
- `check/activeInvasion-COMMIT.png` showed a 19px overflow with a full hand. Added a short
  side-by-side track in `InvasionOverlay.module.css:800` and a shared art viewport in
  `InvasionFx.tsx:115`. Removed the legacy fullscreen top override in `HeldPlayBanner.module.css:32`
  and corrected `NotificationArea.module.css:27`. Next: replay at all widths, inspect overflow.
- First three-width replay passed all click budgets. `after/1920/06-invasion-commit.png`
  exposed dock name overlap: `BottomHandDock.module.css:69` now centres the hand independently
  of covered HUD slots. `PhaseNoticePanel.module.css:102` fits short notices to the header.
  Added motion and clearance tests. Next: saved positions, final screenshots and required checks.
- TypeScript and ESLint passed. Vitest passed 681 tests in 84 files including token discipline,
  dock and notification suites. Saved-game review exposed the six-tab case at 1120px dock width
  and 11px overflow with Plasma at 1280; adjusted `BottomHandDock.module.css:77`,
  `InvasionPanelBody.module.css:7` and shallow field spacing in `BattleOverlay.module.css:280`.
  Next: final capture, isolated flow and filtered window sweep.
- Family check: Council and technology retain their internal scroll cues and production remains
  a map-side grant. The 1280 combat place name needed a dedicated second line
  (`FullscreenWindow.module.css:103`). Finishing with the standard flow and visual comparison.
- Final live captures include visible-dialog checks and supplemental Playwright view fixtures
  for missing save combinations. No control overflow measured at the three widths. An isolated
  flow on 8145/5345 timed out on a blank page before map readiness (`tactical-flow.e2e.ts:486`)
  during concurrent captures; the live replay completed with zero panel drift. Release capture
  servers and retry the standard command on the default ports.
- Default run lost a shared trace file; isolated output showed 175 pending Vite requests at the
  same map wait (`tactical-flow.e2e.ts:486`). Retry with trace recording off and separate output;
  no spec, timeout, configuration or budget changes.
- Trace-off also hit the cold map wait. Windows ran 22 shell tests successfully before the
  first ground save timed out (`windows.audit.ts:1552`); eight skipped. Next: use Playwright's
  own retry on the same Vite instance for the flow, then report any remaining failure.
- Flow passed on retry, all 11 budgets met, 0px panel drift (`frontend/fuzz_reports/671/retry.log`).
  Ready for Opus visual review.

## Result

- `frontend/src/ds/FullscreenWindow.module.css` shares header treatment across battle,
  invasion, Council, research and grant, with motion only when permitted. `domains/battle/BattleOverlay.tsx`
  and its CSS frame the fleets, centre actions and clear the hand. `domains/invasion/InvasionOverlay.tsx`,
  `InvasionPanelBody.tsx`, their CSS and `InvasionFx.tsx` align paired forces, fit the entire
  orbital effect and keep step controls above the dock. No changes to routing, dice, layers or clicks.
- Additional visual fixes in `domains/game-shell/components/`: `BottomHandDock/BottomHandDock.module.css`
  centres the tray and prevents name/tab collisions; `BottomHandDock/HeldPlayBanner.module.css`
  removes the top-bar overlap; `Notifications/NotificationArea.module.css` and
  `PhaseNoticePanel/PhaseNoticePanel.module.css` position and compact scene notices.
- Checked 1280×720, 1366×768 and 1920×1080 for top/hand clearance, step alignment, banner,
  readable location, paired forces and accessible actions. Dense force summaries can scroll
  internally; the two-planet controls fit without scrolling. Grant remains map-side.
- PNGs under `frontend/fuzz_reports/671/after/{1280,1366,1920}/` (each width):
  `04-space-combat.png`, `SPACE_COMBAT-assign.png`, `05-invasion-bombardment.png`,
  `06-invasion-commit.png`, `07-invasion-space-cannon-defense.png`, `invasion-fight.png`,
  `08-invasion-ground-combat.png`, `INVASION_GROUND_COMBAT-assign.png`, `09-invasion-establish.png`,
  `10-invasion-close.png`. Overview: `frontend/fuzz_reports/671/after/final.jpg`.
  Saved positions: `official-random-seed1-activeInvasion-COMMIT.png`,
  `official-random-seed1-activeInvasion-ESTABLISH.png`, `official-mixed-seed9-activeInvasion-SPACE.png`,
  `official-mixed-seed2-activeInvasion-BOMB.png`, `official-combat-seed17-heldPlay-pendingWindow-COMBAT_ASSIGN_HITS-reaction.png`,
  `official-agenda-seed4-agendaPhase-VOTE.png`, `official-mixed-seed2-pendingStrategy-research-.png`,
  `official-mixed-seed2-productionGrant-.png`. Supplemental view fixtures, not live rules
  scenarios: `component.png`, `variant-single-scd.png`, `variant-pair-bombard.png`.
- TypeScript and ESLint passed. Vitest 681/681 (84 files, including token discipline,
  `FullscreenWindow.test.tsx`, `battleCenterLayout.test.tsx`, `InvasionPlanetCard.test.tsx`)
  before final CSS spacing adjustments. `npm run e2e:flow -- --retries=1 --output=fuzz_reports/671/retry`
  reported **1 flaky**: cold map wait failed, retry passed unchanged. Filtered `e2e:windows`:
  22 passed, ground ROLL timed out, eight not run. No build (no imports/assets/config moved)
  or backend QA. Orchestrator: Opus shot check and repeat the timed-out windows sweep in isolation.

### Attempt 2

Progress: `BattleOverlay.module.css:170` shares the roster track; `:1452` caps the round card
without stretching it. `NotificationArea.module.css:35` confines the compact notice to the
reserved middle track. Next: isolated ground ROLL, three-width captures and QA.

Isolated `windows.audit.ts` passed 1/1 in 45.7s with a 360s ceiling, ports 8100/5273.
Verified ground ROLL in `fuzz_reports/windows/shots/official/activeCombat-ground.ROLL-053ee3ca__official-siege-seed6__{1366,1920}.png`.
Next: verify unequal roster geometry and compact notices in live flow.

`frontend/fuzz_reports/671/attempt2/{1280,1366,1920}/04-space-combat.png` and
`06-invasion-commit.png`: both roster frames measure y511–586, 559–634 and 849–946
respectively; the 1920 round card ends at y540. The 34px notice sits in the free
middle track at y123–157, clear of title, faction and Hide. `08-invasion-ground-combat.png`
also has matching rosters. Next: release capture servers and run standard QA.

TypeScript, ESLint and 570 Vitest tests in 68 files passed, including
`NotificationArea.layout.test.ts:19` and `battleCenterLayout.test.tsx:175`. Next: tactical flow.

`npm run e2e:flow -- --output=fuzz_reports/671/attempt2/flow --retries=1` reported
**1 flaky**: cold map wait at `#tile-101` timed out, retry passed all budgets with 0px drift.
No spec/config changes. No build or backend checks (CSS and test-only revision).
Ready for shot review; three-width contact sheet: `frontend/fuzz_reports/671/attempt2/preview.jpg`.

### Attempt 3

Investigating the initial wait at `frontend/e2e/tactical-flow.e2e.ts:486`. Compare cold
starts on 8100/5273 with the eight ticket stylesheets served from HEAD versus the working
tree. Keep shared files, test assertions, timeouts and the other workers' servers unchanged.

Cold A passed (2.2m). Vite-only read substitution logged all eight HEAD CSS loads in
`frontend/fuzz_reports/671/a3-head.log:6` onward. Next: same flow with current CSS, trace on.

Cold B timed out. In `0-trace.network` the first `web-data` response finished at +30.143s
versus A's +28.409s relative to the 30s assertion; A found the circle at +29.897s. B's
failure snapshot contains zero planet circles, not hidden ones. Repeat both to check variance.

Second pair: current timed out before the request started; HEAD passed at +25.816s.
`GameMapPage.tsx:251–255` mounts `PannableMapView` only with data. Next: matched read-through
control on both arms (same disk I/O, replace returned CSS only) to check startup variance.

Matched pair 3: HEAD passed at +26.654s, current timed out; its first full snapshot
at +30.521s already had tile 101 and 41 circles (`a3-current3/**/trace.zip`). CSS request
time alone did not predict failure: battle CSS took 28ms in current2 and 1624ms in HEAD1.
Next: reverse order on the matched pair to test whether the split persists.

**Result: the same timeout reproduces without the ticket CSS.** Reversing the matched
pair, current4 passed the entire flow (2.3m); head4 failed at the same locator at +30.003s.
The eight `AB-head4` reads are in `frontend/fuzz_reports/671/a3-head4.log`. Traces:
`frontend/fuzz_reports/671/a3-{head4,current4}/tactical-flow.e2e.ts-one-f-ec19d-anel-position-shot-per-step-chromium/trace.zip`.
All runs used fresh servers on 8100/5273, `npm run e2e:flow -- --output=… --trace on`, no retries.
Across all four pairs HEAD passed 3/4 and current 1/4; this is not evidence of equal failure rates.

- HEAD4 had not requested `web-data` by timeout. Current4 requested it at +26.387s,
  completed at +26.720s and found the visible circle at +28.063s. Its +28.380s snapshot
  contained 41 circles, tile 101 and no scene or keeps-hand overlay. Neither the notice
  nor dock scene selectors, pseudo-element or battle field apply at this point.
- The 30s assertion races the cold Vite module graph and initial data fetch. No evidence of
  CSS hiding or zero-sizing circles; concurrent CPU pressure was not measured. No code change.
  Suggested separate harness follow-up: await `waitForTableCode` (`e2e/fixtures.ts:103`)
  before starting the existing visibility wait, retaining all map and click assertions.
  No build, lint or unit rerun for this diagnostic-only attempt.

- Opus shot check: OK (`fuzz_reports/671/attempt2/1366/06-invasion-commit.png`, `1920/04-space-combat.png`, `1280/08-invasion-ground-combat.png`): scenes framed under the top bar, dock visible, notice in the header middle zone, fleet tables on one baseline. Orchestrator QA: eslint 0, `npm run e2e:flow` 2/2 passed on an idle CPU (earlier failures were load-induced: same failure on ed38bb93 under load).

