---
id: T-0567
title: Battle window - header below the banner, battle summary reachable, readable withdrawal caption, assign-hits rows not cut
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

A held-play banner covers the combat header title. In round 2 the battle summary sits below the fold and the
"Fleet withdrew" caption is unreadable over the planet art. In Assign hits at 1366 the defender roll rows are cut at
the card bottom and the "Assign hits" button label wraps. After this ticket the battle header always sits under the
banner slot, the summary is reachable with a visible cue, captions have a backing, and the assign-hits card fits.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: AG-17 (`:109`), AG-18 (`:110`, `battle/BattleFleet.tsx:730,1023`),
  AG-27 (`:119`); pattern 1.
- `frontend/src/domains/battle/BattleOverlay.tsx:506` (`<FullscreenWindow ...>` without `layout`),
  `BattleOverlay.module.css` (large file - change only the rules you need), `BattleFleet.tsx`,
  `BattleCenter.tsx:34,236` (already uses `MoreBelowCue`).
- Shared shell: `frontend/src/ds/FullscreenWindow.tsx:19-26`. The battle stage is a full-bleed scene; moving it onto
  `layout="scene"` is optional - the requirement is the same clearance (`--map-viewport-top`, `--banner-slot-h`) and
  one visible scroll cue.
- T-0521: the battle return pill lives in `PillTray` - keep it. T-0561 added the withdrawal wording - text unchanged.
- Every roll is a physical d10 on the 3D stage (AGENTS.md) - do not touch dice.
- Director 2026-12-16 ("one panel that changes", `docs/UI_DECISIONS.md` (a)/(g) after T-0637): the battle scene opens
  from the action panel and returns to it; after T-0639 closing the battle continues the action without a "Next step"
  click. Use the public `SceneShell` from T-0631 (runs first) and make the scene's open/close read as coming from and
  going back to the panel (T-0642 owns the panel side). Style: `frontend/src/ds/STYLE.md` (T-0633).
- Opus screenshot check closes the ticket (T-0542).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `BattleOverlay.tsx` / `.module.css` - header and stage start below `max(--map-viewport-top, --banner-slot-h)`.
2. `BattleFleet.tsx` (+ CSS) - withdrawal / fleet captions on a scrim with design-system text contrast; summary block
   reachable with the existing `MoreBelowCue`.
3. Assign-hits card at 1366 - roll rows fit or scroll inside the card with a cue; the button label on one line.
4. Tests in `frontend/src/domains/battle/` - caption scrim class, cue rendered when the summary overflows.
5. Visual check: `AUDIT_ONLY=activeCombat,COMBAT_ASSIGN_HITS npm run e2e:windows` at 1366 and 1920, including a held
   play over combat; shots in `## Result`.

## Done when

- AG-17, AG-18, AG-27 gone on the shots; no `no-clipped-button` on combat keys.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle
```

## Out of scope

- Dice stage, battle lore texts, combat rules, the banner component (T-0563), hidden-under-production (T-0569).

## Progress

- Mapped the current window: `BattleOverlay.tsx:506` lacks scene layout; `BattleCenter.tsx:613,734`
  puts rolls after the sticky assignment controls. `BattleFleet.tsx:734` has the shared empty-fleet caption.
  Next: regression tests, then scene clearance and roll/footer order. Both audit ports listening; waiting for ports.
- `battleCenterLayout.test.tsx:175,205` adds checks for footer order, overflow paging, caption backing and
  shell clearance instead of the old per-column offset. Next: red test run before production changes.
- Red run: four expected failures, 13 passed. `BattleOverlay.tsx:506` now uses the modal scene layout;
  `BattleCenter.tsx:570` places the volley before assignment and keeps the close footer outside the
  animated result. `BattleOverlay.module.css:14,520` clears the scene and backs the caption.
  Next: app typecheck, battle lint, battle/styles suites and build; check audit ports before shots.
- App tsc, battle ESLint and 48 Vitest files passed (jsdom canvas warning). `BattleOverlay.module.css:16`
  leaves bottom padding entirely to the shared dock rule; tightened horizontal button padding for Windows
  scrollbars. Next: production build and final port check. Both listeners still busy at the preceding check.
- Build passed (large chunk warning). Ports released; `frontend/e2e/audit/windows.audit.ts:68` covers
  both required sizes. Next: filtered windows sweep, inspect shots and report findings.
- Sweep passed 83 Playwright cases but its JSON included 12 `no-clipped-button` findings for Roll,
  Retreat or AFB at 1366. `windows.audit.ts:568` treats the outermost coincident edge as binding.
  At both sizes the three target saves showed a clear banner, readable withdrawal and reachable cues,
  but the dock reserve was a blank band. `BattleOverlay.module.css:23` now reserves the hand *inside*
  full-height art, separating the scroll edge from the scene clip. Next: rerun affected windows only.
- Final `windows.audit.ts` pass: 61 saves, 122 reports, zero clipped buttons or centring failures.
  Reviewed both sizes for the three official saves below. Next: Opus screenshot sign-off.

## Result

- `frontend/src/domains/battle/BattleOverlay.tsx`, `BattleOverlay.module.css`: modal scene layout with
  the full stage below the trail/banner, stable central track, dock inset inside the scenery.
  `BattleFleet.tsx`: backed empty-fleet status. `BattleCenter.tsx`: roll columns above assignment,
  summary before the pinned close footer, one centre cue; removed duplicate banner observation.
  `battleCenterLayout.test.tsx`: regression coverage. No change to dice, pill, close handler or auto-continuation.
- Passed app tsc, ESLint battle, Vitest battle + styles (48 files, jsdom canvas warnings), build (chunk warning).
  `AUDIT_ONLY=activeCombat,COMBAT_ASSIGN_HITS npm run e2e:windows` passed 83 cases. After the final CSS
  inset correction, reran `windows.audit.ts` with the same filter: 61/61, no `no-clipped-button` or
  centring failures in 122 JSON reports. Five `no-clipped-text` findings remain on reaction text
  ("After another player makes a BOM..." and "When another player plays an act..."), not combat buttons.
  Refer those to the reaction UI owner. No backend checks (frontend only); no e2e source changes needed.
- Visual check at 1366x768 and 1920x1080: matched fleet baselines, centred round and footer, single-line
  Assign hits and action buttons, held-play clearance, contrasting withdrawal label. At 1366 the summary
  and rolls have More below above the pinned controls; at 1920 both fit in the unbannered examples.
  Opus review shots under `fuzz_reports/windows/shots/official/`, each with `__1366.png` and `__1920.png`:
  `heldPlay-pendingWindow-COMBAT_ASSIGN_HITS-91db8652__official-combat-seed3`,
  `activeCombat-space.DONE-97f3979f__official-random-seed1`,
  `pendingWindow-COMBAT_ASSIGN_HITS-e4d5334c__official-mixed-seed2`.

### Anti-vacuity

Before production edits the focused suite failed all four changed checks (scene, caption, summary paging,
roll order); 13 others passed. All four passed with the implementation.

Orchestrator: reviewer (Muse Ember) APPROVE (vitest 457 green; NITs: wiped-fleet live region does not name the side; scene clearance tested by CSS string). e2e:flow green with this diff (orchestrator run for T-0640). Opus shot check OK (`fuzz_reports/windows/shots/official/{heldPlay-pendingWindow-COMBAT_ASSIGN_HITS-91db8652__official-combat-seed3,activeCombat-space.DONE-97f3979f__official-random-seed1}__{1366,1920}.png`). Follow-ups for the director: at 1366 the Sabotage reaction banner overlaps the top bar (faction name cut); reaction card window texts clipped in HandCard / HoldControls (5 no-clipped-text findings).
