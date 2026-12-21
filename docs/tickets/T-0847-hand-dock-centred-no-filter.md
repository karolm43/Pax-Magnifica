---
id: T-0847
title: Hand dock always centred, Filter button removed, timing label helper for hand cards
status: done
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

The hand dock sits in the middle of the screen and does not move or shrink when the Events (Activity) rail opens;
on narrow screens the rail may cover the dock's right edge. The dock has no `Filter` button any more: every tab
(Planets, Action cards, Objectives, Notes, Relics, Techs) is always shown. Hand cards get a short timing word
(ACTION / AFTER / WHEN / BEFORE / START / END) ready for the new card look (T-0848).

## Context

- Spec: `docs/plans/ui-sound-and-dock.md` (decisions D1, D2, D3 data part).
- Dock placement: `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.module.css:8-66` -
  `--dock-left-min` (:36), `--dock-right-clear` uses `--activity-w` (:37), `--dock-avail` (:47), `--dock-w`
  (:48-52), `left` (:53-56). `--activity-w` is published by `FloatingMapToolbar.module.css:159-161`.
  New rule: centred on the viewport; width = `min(880px, 100% - 2 * side-clear)` where side-clear keeps the left
  column and the action-column window clear (`max(332px, var(--hud-left-w) + 12px)` today) and also
  `--hud-right-w` while the turn panels are still on the right (T-0849 moves them); `--activity-w` is no longer
  an input. Keep the battle / invasion scene override (`BottomHandDock.test.tsx:663-670`).
- Filter: `BottomHandDock.tsx:736-769` (Popover + `UnstyledButton aria-label="Filter"`), state `filterOpen`
  (:410), `useVisibleHandTabs` (:134-168, key `HAND_TABS_KEY = "ti4_hand_tabs"` :127), `onToggleTab` (:446-452),
  `TABS.filter(...)` (:700); CSS `.filter*` `BottomHandDock.module.css:257-289`.
- Tests pinning the old behaviour: `BottomHandDock.test.tsx:270-358` (tab filter T-0588, corrupt key, over-limit
  unhide, Filter dialog), `:606-624` (tab switch through the filter popover while paying - keep the "player tab
  change while paying" case, drive it through the tab bar), and the dock formula pins in
  `frontend/src/domains/game-shell/components/TurnControls/cardZoneLayering.test.ts:74-95`.
- Timing source: `ActionCard.window` (`frontend/src/entities/data/types.ts:1632-1642`, data
  `entities/data/actionCards.ts`, lookup `getActionCard` `entities/lookup/actionCards.ts:7`). Values: "Action",
  "After ...", "When ...", "Before ...", "At the start of ...", "At the end of ...". Current tag logic:
  `useCardLabel` `HandCard.tsx:121-163`.
- Guard: gate row E red case "turn-actions covers-hand-dock at 1920x1080 ?activity=1" (`docs/audit/GATE.md`) -
  re-check with the slot sweep after T-0849, not here.

## Steps

1. `BottomHandDock.module.css` - centred placement per Context; drop `--activity-w` from the dock formulas; remove
   `.filter*` rules.
2. `BottomHandDock.tsx` - remove the Filter popover, `filterOpen`, `useVisibleHandTabs`, `HAND_TABS_KEY` and
   `onToggleTab`; render all `TABS`. Leave a stale `ti4_hand_tabs` value in localStorage harmless (ignored).
3. `+frontend/src/domains/game-shell/components/BottomHandDock/cardTiming.ts` - pure
   `timingWord(window: string): "ACTION" | "AFTER" | "WHEN" | "BEFORE" | "START" | "END" | null`.
4. `HandCard.tsx` - `useCardLabel` also returns `timing` for action cards (no visual change in this ticket beyond
   what the existing tag shows).
5. `BottomHandDock.test.tsx` - remove the filter cases, add: all six tabs render with a stale `ti4_hand_tabs`
   value present; no `Filter` button. `cardZoneLayering.test.ts` - pin the centred formula and that it does not
   read `--activity-w`.
6. `+frontend/src/domains/game-shell/components/BottomHandDock/cardTiming.test.ts` - every distinct `window`
   value in `actionCards.ts` maps to a non-null word (data-driven), plus the six prefixes.
7. `docs/UI_DECISIONS.md` - section (d): one line "hand dock always centred, all tabs always shown, no Filter
   (user decision 2026-12-21)".

## Done when

- Opening Events leaves the dock exactly where it was (same `left` and width at 1920x1080).
- No `Filter` button; all tabs show.
- `timingWord` covers every action card `window` in the catalog.
- vitest green; anti-vacuity: the centred-formula pin fails with `--activity-w` put back.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/domains/game-shell/components/TurnControls
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/game-shell/components/TurnControls
```

## Out of scope

- Card look (T-0848) and turn panel placement (T-0849).
- Activity rail width or behaviour.

## Result

Changed files:

- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.module.css`
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.tsx`
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.test.tsx`
- `frontend/src/domains/game-shell/components/BottomHandDock/HandCard.tsx`
- `frontend/src/domains/game-shell/components/BottomHandDock/cardTiming.ts` (new)
- `frontend/src/domains/game-shell/components/BottomHandDock/cardTiming.test.ts` (new)
- `frontend/src/domains/game-shell/components/TurnControls/cardZoneLayering.test.ts`
- `docs/UI_DECISIONS.md` (section (d) line)
- `docs/tickets/T-0847-hand-dock-centred-no-filter.md`

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - passed when first run; final run reports one error in
  `src/shared/audio/uiSynthRecipes.ts(57,3)` (`'hover' does not exist in type Record<UiSound, UiSoundDef>`),
  a file being edited by the parallel audio builder and outside this ticket. No errors in ticket files.
- `npx eslint src/domains/game-shell/components/BottomHandDock src/domains/game-shell/components/TurnControls` - no issues.
- `npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/game-shell/components/TurnControls` -
  27 files, 175 tests passed.

Skipped: none (e2e / geometric slot sweep is deferred to T-0849 per ticket).

### Anti-vacuity

- `cardZoneLayering.test.ts` - "the hand dock is always centred on the viewport and ignores --activity-w (T-0847)":
  temporarily put `- var(--activity-w, 0px)` back into `--dock-w`; the test failed at
  `expect(rule).toMatch(/--dock-w: min(880px, max(0px, calc(100% - 2 * var(--dock-side))))/)` (line 83).
  Restored the formula; test green.
- `cardTiming.test.ts` - temporarily made `timingWord` return `null` for any non-empty input; both tests failed at
  `expect(timingWord("Action")).toBe("ACTION")` (line 15) and the data-driven catalog test. Restored; tests green.

### Attempt 2

- `--dock-w` now has a 300px floor (capped by the viewport - 24px):
  `min(880px, max(min(300px, calc(100% - 24px)), calc(100% - 2 * var(--dock-side))))`. The dock stays centred
  with no `--activity-w` input. At narrow widths the dock may sit under a side slot; T-0849 moves the turn
  panels to the left column and the slot sweep there re-checks this. Floor pinned in `cardZoneLayering.test.ts`
  alongside the no-`--activity-w` pin; the vacuous `--dock-avail` assertion and the old 260px negative
  assertion were deleted.
- `timingWord("At the start or end of a combat round")` now returns `null` (ambiguous start-or-end; T-0848 falls
  back to the full tag). `cardTiming.test.ts` asserts the exact expected word for every distinct catalog window
  via an explicit table (including the start-or-end null and the mid-sentence "During ... when ..." -> `WHEN`).
- `BottomHandDock.test.tsx`: re-added the filter-free over-limit test (Planets -> Action cards when `discard > 0`).
- Fixed the stale "five icon+count tabs" CSS comment (now six) and the grammar in `cardTiming.ts` docstring.
- QA: `npx tsc --noEmit -p tsconfig.app.json` no errors; eslint no issues; vitest
  `BottomHandDock` + `TurnControls` 27 files / 176 tests passed.
- Anti-vacuity: temporarily reverting `--dock-w` to `max(0px, ...)` failed the floor pin at
  `cardZoneLayering.test.ts:85` (`expect(rule).toMatch(/--dock-w:\s*min\(880px,\s*max\(min\(300px, .../))`);
  restored and green.

