---
id: T-0568
title: Galactic Council and setup objectives - no dead bands, readable planet tiles in the vote tray, cues never hide text
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The Galactic Council window has a ~250 px dead band at the top at 1920, squeezes the planet tiles of the vote tray
into 35 px slivers with rotated names next to a 500 px empty area, leaves a ~900 px void in its footer, and at 1366
its bottom panel covers the hand dock. The "More below" pill hides the "Against:" line and the agenda flavour text.
The setup objectives window sits ~70 px too high. After this ticket the council fills its space evenly, vote tiles
are readable, no cue covers text, and the setup window is centred.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: AG-02 (`:96`), AG-03 (`:97`, verified), AG-05 (`:99`, re-check
  first), AG-21 (`:113`), AG-22 (`:114`), AG-23 (`:115`), AG-24 (`:116`, measured dy -74), AG-25 (`:117`),
  SC-19 (`:94`, re-check after T-0520); AG-01 and AG-04 were rejected on the image - leave them.
- Files: `frontend/src/domains/agenda/AgendaOverlay.tsx` + `AgendaOverlay.module.css` (`:354` cue), `CouncilWindow.tsx`,
  `VoteStep.tsx`, `Ballot.tsx`, `AgendaCard.tsx:3,38` (`MoreBelowCue`), `CouncilStatus.tsx`, `AgendaHistory.tsx`.
- Planet tiles: same squeeze as production (pattern 5, `SHELL_REVIEW.md:135-136`); keep the tile's readable minimum
  width and let the tray wrap. Planets are picked only by clicking the map or these tiles as today (no new lists).
- Shared shell `frontend/src/ds/FullscreenWindow.tsx:19-26` is optional here; the council must respect the same
  clearance tokens and leave the hand dock (`--hand-dock-clear`) visible.
- Opus screenshot check closes the ticket (T-0542).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. Re-shoot first (`AUDIT_ONLY=agenda npm run e2e:windows`) and mark AG-05 / SC-19 as still present or gone.
2. `CouncilWindow.tsx` / `AgendaOverlay.module.css` - vertical balance (no top dead band), footer content grouped,
   bottom panel above the hand dock at 1366.
3. `VoteStep.tsx` / `Ballot.tsx` - planet tiles at readable width, names horizontal, tray wraps into the free area.
4. `AgendaCard.tsx` - the cue sits below the last text line (reserve padding), never over "Against:" or flavour text.
5. Setup objectives overlay - centred (`centred` check ok at 1920 and 1366).
6. Tests in `frontend/src/domains/agenda/` for the tile min-width and the cue padding class; shots in `## Result`.

## Done when

- AG-02, AG-03, AG-21..AG-25 (and AG-05, SC-19 if still present) gone on the shots; `centred` ok on setup OBJECTIVES.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.
- Public agenda and objective card texts are centred; the agenda boxes in one row have the same height.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/agenda
npx vitest --run src/domains/agenda
```

## Out of scope

- Voting rules, agenda texts, the fleet-pool modal over the council (AG-12, T-0571), council hidden under production
  (SC-18, T-0569), `frontend/src/ds/**`.
- Step 5 (setup objectives overlay centring, AG-24) is dropped: `GameSetupOverlay` is rebuilt by T-0594 / T-0596
  (director 2026-12-14); do not touch `frontend/src/domains/setup/**`.

## Progress

- Scope checked: T-0568:61 drops setup including AG-24. IG-16 (INGAME_REVIEW.md:41) added. Next: baseline agenda shots, verify AG-05/SC-19.
- Baseline VOTE (official agenda + cards, PAX agenda, 1366): AG-05/SC-19 not reproduced, dock below tray. PlanetCard.module.css:12 and :166 hardcode the 44px sideways rack; use shared PlanetCardCore parts for horizontal buttons. AgendaOverlay.module.css:24 covers the header, :407 tilts text. Next: layout and regression tests; preserve explicit choices, no extra confirmations (UI_DECISIONS.md:57).
- Implemented clearance, balanced chamber, stable ballot and grouped footer (AgendaOverlay.module.css:24, :908), fixed cue lane (:355), upright reveal and shared horizontal planet faces (VoteStep.tsx:26). Added ARIA and CSS regressions. Next: tsc, lint, Vitest, build and fresh visual sweep.
- ESLint passed. Vitest mocked CSS `?raw` as an object (AgendaOverlay.test.tsx:76); changed both tests to the ProductionOverlay.shell.test.tsx:97 file reader pattern. Next: rerun failed tests and inspect shots.
- TSC passed. Both corrected files green (23/23, 95 total including the other 10 green files). Rechecked baseline generic offers with resolved agendas: SC-19 gone; dock clear. Next: post-change audit including research and generic offers (windows.audit.ts:944 filters by save name or key).
- Build passed (3m19s, chunk-size warning). Baseline audit completed 105/105, but Council sidecars still show y=0. On resume both ports were occupied (8100 PID 2668, 5273 PID 10416); no processes touched. Next: check ports before post-change screenshots, inspect (f) and IG-16, then set review. For a focused pass use `AUDIT_ONLY=agendaPhase,pendingOffers-research-399fe392__pax-agenda,ag6_discretionary,reactionPause-agenda.revealed.after` with `npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts` to omit the unrelated 9-minute pregame suite.

- Post-change Playwright audit finished (75/75). Reviewed both sizes and checked sidecars. Council begins at y=114 in all 132 Council reports. Only remaining coverage warning is the separate private scoring banner (ClaimableObjectivesBanner.module.css:22–23, outside ownership). Playwright shut down both servers; no listeners on 8100/5273. Next: orchestrator screenshot sign-off.

- Attempt 2: reproduced the clipped last rules line in the seed4 RESOLVED frame (AgendaOverlay.module.css:453) and excess footer background (:911). Next: prove the result must be outside the card and exhausted planets inspectable, move the stamp to a centred footer, then run QA and fresh shots.

- Both new assertions failed on attempt 1 (AgendaOverlay.test.tsx:81 and result status). Stamp moved to the footer (CouncilWindow.tsx:313), short footers now use one compact plate (AgendaOverlay.module.css:922); shared planet/relic details restored (VoteStep.tsx:43). Next: QA including build for imports and focused shot review.

- Attempt 2 QA passed: tsc, eslint, 95 Vitest tests and build. Next: guarded ports check, focused shots and compare the RESOLVED/COUNTED footer and cue against the original seed4 crop (AgendaOverlay.module.css:922).

- Attempt 2 visual review completed: focused Playwright 75/75, 24 COUNTED/RESOLVED frames compared. The last seed4 Against line now sits above the lore and cue; the result has its own footer position (CouncilWindow.tsx:313). Both ports released. Next: Opus sign-off.

## Result

- In `frontend/src/domains/agenda/`: `CouncilWindow.tsx`, `AgendaOverlay.module.css`, `AgendaCard.tsx`, `VoteStep.tsx`, `AgendaCard.test.tsx`, `AgendaOverlay.test.tsx`. No setup edits (explicit scope exclusion at lines 61–62, AG-24/25).
- `npx tsc --noEmit -p tsconfig.app.json`, `npx eslint src/domains/agenda`, `npm run build` passed. Vitest `src/domains/agenda src/styles`: 95 passing across 12 files after rerunning the two corrected files. Backend QA skipped (frontend only).
- `AUDIT_ONLY=agenda npm run e2e:windows` baseline 105 passed. Post-change focused `windows.audit.ts` run (filter above) 75 passed, 7.4 min. `git diff --check` clean.
- Reviewed both **1366×768 and 1920×1080** under `fuzz_reports/windows/shots/` (each stem below has both `__1366.png` and `__1920.png`):
  - `official/agendaPhase-VOTE-69420875__official-agenda-seed4`, `official/agendaPhase-VOTE-69420875__official-cards-seed5`
  - `official/agendaPhase-REVEAL-a9a99d1b__official-agenda-seed4`, `official/agendaPhase-TIEBREAK-b79fec92__official-agenda-seed4`, `official/agendaPhase-RESOLVED-5f01a3af__official-agenda-seed4`
  - `flows/agendaPhase-COUNTED-78b9d3a4__tests-factions-test_flows_absol.py-test_ag6_discretionary_ag-2f10a340-gw2-40`, `flows/pendingOffers-generic-888e1d62__tests-factions-test_flows_absol.py-test_ag6_discretionary_an-9c8265ff-gw2-38`
  - `pax/pendingOffers-research-399fe392__pax-agenda-seed11`, `pax/reactionPause-agenda.revealed.after-abfa6860__pax-agenda-seed4`
- (f) Compared reveal, voting, timer, counted, tie and resolved frames: stable chamber and ballot placement, centred card text, matching outcome heights, grouped history/action, horizontal planet labels and clear hand strip. More below has its own row below rules/lore and above the stamp. IG-16: both HUD rows visible above Council, no tilted/scaled reveal, rules 14/17px and lore 12.5/14.5px. No Council font-floor or centring failures.
- **Orchestrator follow-up outside scope:** `official/agendaPhase-RESOLVED-5f01a3af__official-cards-seed5` at both widths has the only Council `not-covered` findings. The separate “Objective achieved” banner covers part of the HUD and Show board because `BottomHandDock/ClaimableObjectivesBanner.module.css:23` pins it at 62px. Assign that owner a reserved placement below the HUD clear of Council controls. No e2e changes required.

### Attempt 2 — keep the entire card for reading and balance the footer

- Moved the stamp out of `AgendaCard` into `CouncilWindow` between the record and action. Updated the `agendaView.ts` comment. `AgendaOverlay.module.css` centres short footers in one compact plate while preserving the ballot track. `VoteStep` now exposes canonical planet details (including legendary ability) or relic details on hover/focus, including exhausted buttons, without allowing selection.
- QA: `npx tsc --noEmit -p tsconfig.app.json`, `npx eslint src/domains/agenda`, `npx vitest --run src/domains/agenda src/styles` (95/95) and `npm run build` passed (chunk-size warning).
- Focused `windows.audit.ts` rerun: 75/75 passed. Checked all 12 RESOLVED/COUNTED frames per size at 1366×768 and 1920×1080 (`fuzz_reports/windows/shots/{official,pax,flows}/agendaPhase-{RESOLVED-5f01a3af,COUNTED-78b9d3a4}*__{1366,1920}.png`). In `official/agendaPhase-RESOLVED-5f01a3af__official-agenda-seed4__1366.png` the entire “technology that they own.” line is visible above lore and the cue. At both sizes the stamp is centred below the card between history and action; COUNTED groups its hint and action without a blank left panel. The separate scoring-banner warning remains on official-cards-seed5 at both sizes. Servers stopped, `git diff --check` clean.
- **T-0636 follow-up:** `official/agendaPhase-VOTE-69420875__official-agenda-seed4__1920.png` shows “The Federation of Sol” wrapped over three overlapping lines in the collapsed hand bar. Dock outside scope.

### Anti-vacuity

Before production changes `npx vitest --run src/domains/agenda/AgendaOverlay.test.tsx -t 'wraps readable|counts, then'` failed both tests: the stamp lacked an independent result status and exhausted Jord had native disabled rather than a focusable disabled state. Both green in the full 95-test run; the tests check that the stamp lives outside the article with the ballot and clicking spent Jord cannot select it.

Orchestrator: reviewer (Muse Ember) APPROVE on attempts 1 and 2; Opus shot check: attempt 1 rejected (result stamp covered the agenda rules text at 1366; unbalanced RESOLVED footer), attempt 2 OK (`fuzz_reports/windows/shots/official/agendaPhase-{VOTE-69420875__official-agenda-seed4,VOTE-69420875__official-cards-seed5,RESOLVED-5f01a3af__official-agenda-seed4}__{1366,1920}.png`). IG-16 fixed: council starts under the top bar, upright agenda text >= 12 px. Follow-ups outside scope: ClaimableObjectivesBanner covers the HUD (director); collapsed hand dock wraps the faction name at 1920 (T-0636).
