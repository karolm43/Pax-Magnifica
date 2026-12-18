---
id: T-0710
title: Designer - battle and invasion scenes keep their actions reachable at 1366 and 2560 (T-0574 O1, S2, N3)
status: done
owner: designer
scope: frontend
created: 2026-12-18
---

## Goal

In the battle and invasion scenes, the player can always see and press the step's main action without hunting
under a "More below" cue. At 1366x768 the battle centre column shows the current step, its buttons and the Victory
summary. At 2560x1440, Space Cannon Defense shows Fire / Don't fire with one defender. A Capacity / Fleet pool
modal over a battle sits cleanly over the scene.

## Context

- Report `docs/audit/2026-12-15/WINDOWS_VERIFY.md`:
  - **O1 (high, 1366)**: the battle centre column is too short. Primary step content and buttons sit under the cue,
    the sticky assign-hits box covers the step tracker, and the Victory title and summary are cut. 9 shots are listed
    in the report row. The same keys are clean at 2560.
  - **S2 (high, 2560, regression)**: `flows/activeInvasion-SPACE_CANNON_DEFENSE-4b5ff9f1__...-gw3-22__2560.png`,
    `no-clipped-button` "Fire" / "Don't fire" cut. T-0498 fixed it (`docs/tickets/T-0498-invasion-hint-contrast-and-scd-buttons.md`
    Result). Later rewrites changed the planet card grid and are the likely cause: `910d5779` (`.sides` floor 104 ->
    60 px) and `eae9da64` (fixed `.planet` grid rows with a 92 px footer, `overflow:auto`, the
    `@container (height < 470px)` rules). Files: `frontend/src/domains/invasion/InvasionPlanetCard.tsx:743-787`,
    `frontend/src/domains/invasion/InvasionOverlay.module.css:157-169,237-248,421-430,834-913`.
  - **N3 (low, 2560)**: a Capacity / Fleet pool modal over an open battle sits on the centre column and leaves a
    sliced "Your move" line above it (`official/pendingWindow-CAPACITY-reactionPause-combat.won.after-f602d79d__official-combat-seed17__2560.png`,
    `pax/pendingWindow-FLEET_POOL-reactionPause-combat.end-de0c2d89__pax-mixed-seed30__2560.png`).
- Battle layout: `frontend/src/domains/battle/BattleOverlay.module.css` `.field` `:170-181`, `.center`
  `:1453-1478`, low-height media `:1947-2001`, sticky `.actionCard[data-assign]` `:4595-4605`, `.closeBar`
  `:4573-4585`, `.cueDock` `:4612-4624`; `frontend/src/domains/battle/BattleCenter.tsx:357-370,581-638,680-706`.
  At 1366x768 the UI scale is 0.85 (floor), so the layout viewport is about 1607x904.
- Layout contract tests that must stay meaningful: `frontend/src/domains/battle/battleCenterLayout.test.tsx`
  (`:183-331`), `frontend/src/domains/invasion/InvasionPlanetCard.test.tsx:201-230`. The T-0498 test `:221` passes
  with the regression. Tighten it so it would have caught S2, for example by asserting the footer row can never be
  squeezed by the sides.
- Constraints: `docs/UI_DECISIONS.md` (scene under the top bar and the banner slot), `frontend/src/ds/STYLE.md`,
  12 px floor, stacking only from `frontend/src/styles/zIndexVariables.css`, ARIA-role tests. 2560 is the primary
  viewport, and 1920 and 1366 must not regress.
- Designer authority (QUEUE.md): look and layout only. `--hand-dock-clear` is fixed by T-0708 (builder); do not
  rewrite the hook.
- LORE-1 freeze: never touch `frontend/src/entities/lore/**`.

## Steps

1. Baseline: the narrowed sweep on the O1, S2 and N3 keys (QA). Look at 1366, 1920 and 2560.
2. Layout fixes in the battle scene (O1), the invasion planet card (S2) and the modal-over-scene placement (N3).
3. Tighten the layout contract tests so they guard O1 and S2, and update selectors you touch.
4. Run the same narrowed sweep again. List the before and after shots in `## Result` with the `no-clipped-button` /
   `not-covered` verdicts.

## Done when

- O1 keys at 1366: the active step's buttons and the Victory summary are visible without scrolling, or reachable
  with a cue that does not cover them. The assign-hits box does not cover the step tracker.
- S2 key at 2560: Fire and Don't fire are fully inside the window (`no-clipped-button` green). 1366 and 1920 stay
  green.
- N3 keys: no sliced line of the battle shows above the modal.
- tsc, eslint, vitest (battle + invasion) and the build are green. The user reviews the 2560 and 1366 shots.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/domains/invasion src/domains/map/components
npx vitest --run src/domains/battle src/domains/invasion src/domains/map
npm run build
$env:AUDIT_ONLY="activeCombat,COMBAT_RETREAT,COMBAT_ASSIGN_HITS,combat.won,combat.start,combat.end,combat.round.start,4b5ff9f1,f602d79d,de0c2d89"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts
```

Back up `fuzz_reports/windows/shots/catalogue.json` before narrowed runs and restore it after.

## Out of scope

- Battle logic, dice, hit assignment rules.
- `useHandDockClear` (T-0708).
- `frontend/src/entities/lore/**`.

## Progress

- Located the twelve target shots in WINDOWS_VERIFY.md:97,108,111. Next: preserve catalogue and baseline all widths (windows.audit.ts:78-80), then inspect centre and footer sizing.
- Baseline running with catalogue backup in fuzz_reports/windows/T0710. Added regression contracts in battleCenterLayout.test.tsx:213 and InvasionPlanetCard.test.tsx:216. The S2 footer also includes the Plasma Scoring picker (InvasionPlanetCard.tsx:751), missing from the old mock. Next: fit content to field height and reserve the picker's full track.
- Red run confirmed all three new assertions fail on the original layout (23 prior tests pass). CapacityModal.module.css:9 already owns placement for both removal windows; keep their shared AppModal and use the free side track on large battle fields. Waiting for the baseline before editing live CSS.
- Baseline: 129 passed in 54.1m; all 36 requested shots inspected in T0710/before/sheet.jpg. Only S2 at 2560 red in sidecars; visual clipping at other sizes too. Catalogue restored. Implemented field-aware layout (BattleOverlay.module.css:188,4671), intrinsic open defense footer (InvasionOverlay.module.css:162), and right-side removal track (CapacityModal.module.css:19). Next: focused shot check, static/unit QA, build and final sweep.
- TypeScript and scoped ESLint exited 0; Vitest passed 756 tests in 93 files including the three red contracts (battleCenterLayout.test.tsx:213 and InvasionPlanetCard.test.tsx:216). Next: inspect the twelve live saves, build, and run the complete narrowed comparison.
- Focused run passed 14 saves (including duplicate matches). T0710/check.jpg showed the second retreat button edge and the last casualty rows still touching the cue. Compacted those rows and paired the cue with Close battle (BattleOverlay.module.css:4733–4770). S2 and N3 visually clear. Next: production build and final 129-save sweep, restore catalogue, compare all three widths.
- Build passed in 2m06s (chunk warning). Starting the ticket's exact final AUDIT_ONLY sweep (windows.audit.ts:1232); archive the target sidecars and images under T0710/after, then compare against T0710/before.
- Final sweep passed 129/129 in 37.6m. Catalogue restored byte-for-byte. Compared the 36 target pairs and sidecars; ready for visual review.

## Result

- `frontend/src/domains/battle/{BattleOverlay.module.css,battleCenterLayout.test.tsx}`: size the centre from the available stage and field. At 1366 the retreat, barrage and pick controls clear the cue, the tracker clears assignment, and the Victory summary and Close fit. The cue still pages longer volley history.
- `frontend/src/domains/invasion/{InvasionPlanetCard.tsx,InvasionOverlay.module.css,InvasionPlanetCard.test.tsx}`: reserve intrinsic space for the open defense decision in both grids. Tested with the real Plasma Scoring picker; both buttons are fully visible at all three widths.
- `frontend/src/domains/map/components/CapacityModal.module.css`: both removal windows use the right wing of a spacious space battle. No sliced status line above either modal.
- QA: tsc and scoped ESLint clean, scoped Vitest 756/756 (93 files), production build passed with large-chunk warning. Three new tests failed before implementation. Final CSS spacing refinement followed Vitest and preceded build and final browser sweep. No ticket checks skipped; backend and unrelated suites out of scope.
- Exact AUDIT_ONLY: 129 passed before and after. `no-clipped-button` 35/36 → 36/36; `not-covered` 36/36 → 36/36. The separate `centred` check still flags the same 33 battle shots in both runs (hand reserve). No change to shell layout. User to review 1366 and 2560.

Before and after paths: prefix each row with `fuzz_reports/windows/T0710/before/` and `fuzz_reports/windows/T0710/after/`; expand `{1366,1920,2560}` in that order. Matching `.json` files contain the checks. **All rows pass both checks before and after at every width except S2 before at 2560**, where `no-clipped-button` failed on Fire and Don't fire. O1 and N3 were visual findings; compare `before/sheet.jpg` and `after/sheet.jpg` or the full shots.

```text
official/activeCombat-space.RETREAT-09227fa5__official-mixed-seed2__{1366,1920,2560}.png
official/heldPlay-pendingWindow-COMBAT_RETREAT-132249cc__official-combat-seed52__{1366,1920,2560}.png
official/heldPlay-reactionPause-combat.won.after-b7e97a0a__official-agenda-seed25__{1366,1920,2560}.png
official/reactionPause-combat.won.after-25709504__official-mixed-seed2__{1366,1920,2560}.png
pax/pendingWindow-COMBAT_RETREAT-reactionPause-combat.round.start-920e80b1__pax-mixed-seed16__{1366,1920,2560}.png
pax/pendingWindow-COMBAT_ASSIGN_HITS-reactionPause-combat.start-e13b7b7f__pax-mixed-seed30__{1366,1920,2560}.png
pax/pendingWindow-REACTION-reactionPause-combat.start-34505a12__pax-mixed-seed16__{1366,1920,2560}.png
pax/reactionPause-combat.start-a5eb3ffe__pax-mixed-seed16__{1366,1920,2560}.png
pax/reactionPause-combat.end-e63d4d53__pax-mixed-seed16__{1366,1920,2560}.png
flows/activeInvasion-SPACE_CANNON_DEFENSE-4b5ff9f1__tests-factions-test_flows_action_cards.py-test_pax_lucky_sho-608ee9a9-gw3-22__{1366,1920,2560}.png
official/pendingWindow-CAPACITY-reactionPause-combat.won.after-f602d79d__official-combat-seed17__{1366,1920,2560}.png
pax/pendingWindow-FLEET_POOL-reactionPause-combat.end-de0c2d89__pax-mixed-seed30__{1366,1920,2560}.png
```

Opus shot check: OK (fuzz_reports/windows/T0710/after/official/activeCombat-space.RETREAT-09227fa5__official-mixed-seed2__1366.png, .../reactionPause-combat.won.after-25709504__official-mixed-seed2__1366.png, .../pax/pendingWindow-COMBAT_ASSIGN_HITS-reactionPause-combat.start-e13b7b7f__pax-mixed-seed30__1366.png, .../official/heldPlay-pendingWindow-COMBAT_RETREAT-132249cc__official-combat-seed52__1920.png, .../flows/activeInvasion-SPACE_CANNON_DEFENSE-4b5ff9f1__...-gw3-22__2560.png, .../official/pendingWindow-CAPACITY-reactionPause-combat.won.after-f602d79d__official-combat-seed17__2560.png): step buttons, Victory summary and Close visible at 1366, tracker clear of assign hits, Fire / Don't fire inside at 2560, Capacity modal in the right wing with no sliced line. Reviewer NIT left: battleCenterLayout.test.tsx:217 should assert container-type on .stage.
