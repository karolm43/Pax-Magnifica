---
id: T-0635
title: Top bar decluttered - short step trail, fewer chips, every function still reachable
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

The top bar during a game reads at a glance. Today it is cluttered: the step trail lists all four phases plus every
tactical step and its sub-steps, and next to it sit many separate chips and buttons (game tabs, seat badge, turn
status, live badge, PAX badge, invites, rules, bug report, God Mode). After this ticket the bar shows what a player
needs all the time (where we are in the round / in my tactical action, whose move it is) in a short, calm form, and
the rest is grouped or moved behind one control. Nothing is lost - every function stays reachable.

## Context

- User request 2026-12-16: "the top panel with the phases is clutter" - both the trail being too long and too many
  chips; the whole bar is the designer's to redo. Designer has full authority over the look (QUEUE block 87 notes);
  the problems and hard constraints below are binding.
- Director 2026-12-16 ("one panel that changes", `docs/UI_DECISIONS.md` (a)/(g) after T-0637): the action panel
  (T-0640..T-0642) shows the step title; the trail only shows position (phase, current step, sub-step) and marks
  steps the engine skipped as skipped - it is not a second title. The invasion window's own phase pill row goes away
  with T-0640, so the trail is the only place for invasion sub-steps.
- This ticket takes over the trail look from T-0582 (step 1 there is removed; T-0582 keeps the step box and the
  activation bubble).
- `frontend/src/layout/SiteHeader.tsx:15-27` renders `AppHeader` (`frontend/src/shared/ui/AppHeader.tsx:19`, height
  60 px `:11`, `:30`) with children:
  - `GamesBar` `:18` -> `frontend/src/layout/GamesBar.tsx:12` -> `HeaderMenu`
    (`frontend/src/domains/tabs/components/HeaderMenu.tsx:114`);
  - `WhoAmIBadge` `:20` -> `frontend/src/domains/network/WhoAmIBadge.tsx:34`;
  - `TurnStatusChip` `:22` -> `frontend/src/domains/network/TurnStatusChip.tsx:23`;
  - `TacticalTrail` `:23` -> `frontend/src/domains/game-shell/components/TacticalTrail/TacticalTrail.tsx:61`
    (phases `<ol aria-label="Phases">` `:83-98`, tactical steps `:99-140`; steps and sub-steps from `trailSteps.ts`
    `:55-81`, `:126-156`, `:175-210`; compact mode at <=1200 px `TacticalTrail.tsx:11-29`, `compactTrail`
    `trailSteps.ts:220-231`);
  - `LiveBadge` `:24` -> `frontend/src/domains/network/LiveBadge.tsx:8`;
  - children from `frontend/src/pages/GameMapPage.tsx:195-198`: `PaxBadge` and `HeaderGameControls`
    (`frontend/src/shared/ui/HeaderGameControls.tsx:31` - GodModeMenu host-only, InvitesButton, Rules link,
    BugReportButton); `MapHeaderSwitch.tsx:23-33` adds a toggle.
- Hard constraints: header height (`--app-header-height` 60 px, `frontend/src/styles/themeSharedTokens.css:29-32`) and
  `--map-viewport-top` unchanged; nothing covers the top bar; fits at 1280, 1366 and 1920 px; 12 px text floor
  (`frontend/src/styles/minFontSize.test.ts`); z-index only from `frontend/src/styles/zIndexVariables.css`; tests
  query by ARIA roles - the trail keeps `nav "Turn steps"` and the current step/sub-step stays readable by role;
  rule tooltips on trail steps stay. `docs/UI_DECISIONS.md` (a)-(f), especially (f) no jumping.
- Existing tests: `TacticalTrail/*.test.*`, `domains/network/*.test.*`, `shared/ui/*.test.*` - update a query only
  when the element really moved, never delete a behaviour check.
- Opus screenshot check closes the ticket.

## Steps

1. Shots before: a game in the action phase (my tactical action in movement and in invasion, and another player's
   turn) at 1280x720, 1366x768, 1920x1080 on :5273 (`npm run e2e` stack or dev server). List what clutters.
2. `TacticalTrail/**` - short trail: current phase and, during a tactical action, the current step with its
   sub-step; the full list available on demand (hover / focus / click), not always spread out.
3. `SiteHeader.tsx`, `HeaderGameControls.tsx`, `WhoAmIBadge.tsx`, `TurnStatusChip.tsx`, `LiveBadge.tsx`,
   `GameMapPage.tsx` (header children only) - group or merge the chips; rarely used actions (invites, rules, bug
   report, God Mode) behind one control; keep the turn status visible.
4. Shots after at the three widths in `## Result`, plus what was checked for (f).

## Done when

- The top bar shows phase / current step and turn status in a short form at 1280, 1366 and 1920 px; the full trail
  and every former chip/button is still reachable; header height unchanged.
- Existing tests green (queries updated only where an element moved); no text under 12 px.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/layout src/shared/ui src/domains/network src/domains/game-shell/components/TacticalTrail src/pages
npx vitest --run src/layout src/shared/ui src/domains/network src/domains/game-shell/components/TacticalTrail src/styles
```

## Out of scope

- The tactical step box and the activation bubble (T-0582); the map tab strip / `ResourceBar` under the header
  (T-0632 reviews it); what the wait reasons say (`waitReasons.ts`).

## Progress

- Located shared trail statuses (`trailSteps.ts:175`) and flow reader (`e2e/flowBudget.ts:145`); preserve deepest current item and data-kind. Next: capture baseline using isolated :8135 and :5273, then implement disclosures.
- Nine baseline shots captured. At 1280 invasion the seat consumed 445px, leaving 101px for status and 49px for four utilities (`SiteHeader.tsx:20-25`); trail labels collided. Next: fixed position summary and full trail disclosure.
- Position and skipped count now use `TacticalTrail.tsx:61`, with rule tips in the full list and Escape restoration tested. Next: group utilities while preserving modal owners (`BugReportButton.tsx:26`, `NetworkPanel.tsx`).
- Grouped utilities, including host seat toggle, behind More (`HeaderGameControls.tsx:65`), quieted seat/status chrome and reserved live width (`LiveBadge.tsx:24`). Next: run browser sweep, type, lint, Vitest and build checks.
- First sweep and QA passed (314 tests). Montage showed unused empty tabs width at 1280 and clipped seat name. Removed empty flex allocation (`SiteHeader.tsx:18`); retained observed steps per action (`TacticalTrail.tsx:86`) because the battle snapshot disappears on resolution. Next: verify these changes, refresh shots and build.
- Final screenshots show identical slot positions for all scenes (trail at x=714/800/1354); 17 trail tests and changed-file ESLint green. Next: verify modal handoff from More (`HeaderGameControls.tsx:90`) while build runs.

- Attempt 2: removed passive seat tab stop, reduced phase-only track (`TacticalTrail.module.css:20`) and added outside-click coverage (`TacticalTrail.test.tsx:31`). Ports 8100/5273 free. Next: verify e2e edit permissions, targeted checks and reshoot.
- Attempt 2 QA: typecheck/lint green, 316 tests passed. Edit permission denied for `frontend/e2e/tools.e2e.ts:76`; unmodified spec 1 passed, 2 timed out (setup and hidden Report bug). Next: refresh screenshots and verify the More path manually on isolated :8135.

- Attempt 3: `ds/base.css:76` isolates the DS portal; `TutorialSpotlight.module.css:112` boosts the guide above normal layers. Shared the portal, added a disclosure-only layer (`zIndexVariables.css:67`) and constrained the boost while menus are open. Next: test guide relocation and layers, run QA. Ports 8100/5273 occupied by another worker; leave untouched.

- Attempt 3: TS and ESLint clean, Vitest 500/500 including live guide relocation (`TutorialSpotlight.test.tsx:132`) and token order. Ports 8100/5273 remain occupied (seed-saves worker); next run tools spec with isolated ports via a temporary config importing the repo config.

- Attempt 3 tools run: shortcuts and Report bug passed with the guide present (Report bug 53.6s). Zoom timed out during `beforeEach` at `tools.e2e.ts:13`. Next: retry only Zoom on the isolated stack with one warm retry.

- Attempt 3 completed: Zoom warm retry passed in 23.4s; see results below. Ready for review.

## Result

- `frontend/src/domains/game-shell/components/TacticalTrail/{TacticalTrail.tsx,TacticalTrail.module.css,TacticalTrail.test.tsx,trailSteps.ts}`: compact position, skip count, full list with tips, one current item. Skip detection uses existing snapshot evidence plus steps seen during this action, not a persisted history across reloads.
- `frontend/src/layout/SiteHeader.tsx`, `domains/network/{LiveBadge.tsx,WhoAmIBadge.tsx,WhoAmIBadge.module.css,TurnStatusChip.module.css}`, `shared/ui/{HeaderGameControls.tsx,HeaderGameControls.module.css,HeaderGameControls.test.tsx}`: fixed tracks, More with host-only tools, seat switch, invites, rules and bug report. Confirmed in Chromium that More closes and the report dialog stays open.
- QA: `npx tsc --noEmit -p tsconfig.app.json` and ticket ESLint passed. Requested Vitest folders: 40 files, 314 passed; after adding battle retention, affected trail suite 17 passed and changed-file lint clean. `npm run build` passed (large chunk warning). Backend QA and full e2e skipped: frontend-only. Outside scope, `frontend/e2e/tools.e2e.ts` needs to open More before querying Report bug.
- Shots: `C:\Users\Karol\AppData\Local\Temp\opencode\T-0635\{before,after}-{movement,invasion,other}-{1280,1366,1920}.png` (720/768/1080 high respectively), `More.png`, `All turn steps.png`, `final.png` (header montage). Playwright :5273, isolated :8135 scenario from tactical-flow, network identity stubbed to p1 host. Both owned servers stopped.
- (f): checked all three sizes visually and measured slot positions across scenes. Header 60px, unchanged viewport boundary, same target positions and vertical alignment, no collisions. At 1280 the wait explanation can ellipsize after the full Hacan name; title retains full text. Opus screenshot review pending.

### Attempt 2

- `TacticalTrail.module.css:20` uses 168px when only a phase is shown, keeping the disclosure chevron and utilities anchored. The status has 399px at 1280 and 468px at 1366. Verified the full Hacan name and wait reason fit on one line. Removed `WhoAmIBadge.tsx`'s passive tab stop and added an outside-click test in `TacticalTrail.test.tsx:31`.
- Refreshed `after-other-1280.png`, `after-other-1366.png`, `after-invasion-1366.png` and made `attempt2.png` in `C:\Users\Karol\AppData\Local\Temp\opencode\T-0635\`. The invasion step, sub-step and skip count remain visible.
- TypeScript and ESLint passed. Requested Vitest folders: `40 passed (40)` files, `316 passed (316)` tests.
- **Outstanding:** workspace edit permission denied for `frontend/e2e/tools.e2e.ts`. An authorized worker must insert `await page.getByRole("button", { name: "More", exact: true }).click();` before line 76 and rerun. Separately ran the existing report assertions with that click in Chromium on the screenshot fixture: `More -> Report bug -> screenshot -> send -> close OK`.
- `npx playwright test e2e/tools.e2e.ts` (unchanged spec, repo config):

```text
2 failed
  Zoom: Test timeout of 60000ms exceeded while running "beforeEach" hook (tools.e2e.ts:13:3)
  Report bug: locator.click: Test timeout of 60000ms exceeded.
    waiting for getByRole('button', { name: 'Report bug' }) (tools.e2e.ts:76:58)
1 passed (3.0m)
```

### Attempt 2 - e2e

- Edited only `frontend/e2e/tools.e2e.ts`: added `await page.getByRole("button", { name: "More", exact: true }).click();` before the Report bug click (now line 76).
- `cd frontend; npx playwright test e2e/tools.e2e.ts` (repo config, ports 8100/5273 free):

```text
2 failed
  [chromium] e2e\tools.e2e.ts:28:1 › Ctrl + kółko i klawisze +/-/0 zmieniają zoom mapy
  [chromium] e2e\tools.e2e.ts:82:1 › Report bug: zrzut + opis trafia do hosta
1 passed (3.3m)
```

- **Zoom beforeEach timeout — pre-existing cold-start, not caused by T-0635.** Rerun alone reproduced it identically (stack: `apiRequestContext.get: Test timeout of 60000ms exceeded` at `e2e/fixtures.ts:83` `makeHumanSpeaker` called from `startSoloGame`). The trace shows `waitForTableCode`'s `import("/src/pages/GameMapPage.tsx")` (fixtures.ts:104) taking 25.4s → 62.8s (~37s) on the fresh Vite dev server, so the 60s test timeout expires during setup; the error then surfaces on the next API request. The remaining tests share the warmed server and proceed, and the unmodified run in Attempt 2 had the same setup timeout. No header component is in that path.
- **Report bug still times out — caused by the T-0635 header move.** The new `More` click succeeds, then `page.getByRole("button", { name: "Report bug" })` (tools.e2e.ts:77) waits 60s and Playwright logs: `<button title="Close guide" aria-label="Close guide" ...> from <div id="ds-portal-root">...</div> subtree intercepts pointer events`. That is the automatic "Pick a Strategy Card" live guide (`MilestoneTips.tsx:120`, `TutorialSpotlight.tsx`), visible in Strategy Phase on a fresh context. Before T-0635 Report bug sat in the inline `header`, which the callout avoids (`AVOID` includes `header`, `TutorialSpotlight.tsx:72`); now it lives in the portaled `#game-tools` dropdown under the header (`top: header + 6px`, right 14px, `HeaderGameControls.module.css:2-6`) at `--z-header-menu: 3300` while the callout is `--z-tutorial: 3400` (`TutorialSpotlight.module.css:9`, `zIndexVariables.css:59,65`), so the callout covers the open menu. Fix options (src untouched per instruction): add `#game-tools` to the callout's `AVOID`/raise the menu above the tutorial, or have the e2e spec dismiss the guide before opening More.

### Attempt 3

- `HeaderGameControls.tsx` now portals More into the same DS root as the guide and the full trail. `HeaderGameControls.module.css` and `TacticalTrail.tsx` use `--z-header-disclosure` from `styles/zIndexVariables.css`, above guides but below modals and reactions. Other menus keep their old token.
- `TutorialSpotlight.tsx` repositions around More on visibility changes. `TutorialSpotlight.module.css` suspends the callout's hover-card elevation while either disclosure is expanded, including during repositioning. Regression coverage in `TutorialSpotlight.test.tsx` and `zIndexVariables.test.ts`.
- `npx tsc --noEmit -p tsconfig.app.json` and ESLint clean. Requested Vitest folders including tutorial: **57 files, 500 tests passed**. No assets, module paths or Vite config moved; build not repeated.
- Both standard ports were occupied by another worker's seed-saves stack. Ran `npx playwright test e2e/tools.e2e.ts --config "$env:TEMP/opencode/t635-pw3.config.ts"` importing the repo config with isolated 8135/5274 and adjusted working directories. No guide dismissal or timeout changes. Retried Zoom only with `-g 'zoom mapy' --retries=1`. Logs: `%TEMP%\opencode\t635-pw3.log`, `t635-zoom3.log`.

```text
Zoom: Test timeout of 60000ms exceeded while running "beforeEach" hook (tools.e2e.ts:13:3)
ok 2  Shortcuts (27.1s)
ok 3  Report bug: zrzut + opis trafia do hosta (53.6s)
1 failed, 2 passed (2.6m)

Zoom only: cold beforeEach timeout; retry #1 passed (23.4s)
1 flaky
```

Opus shot check: OK (C:\Users\Karol\AppData\Local\Temp\opencode\T-0635\after-{movement,invasion,other}-{1280,1366,1920}.png, More.png; 1280 waiting status fits on one line after Attempt 2)
