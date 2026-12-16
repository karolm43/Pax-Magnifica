---
id: T-0588
title: Hand dock gets a Planets tab - my planet cards, exhausted state, attachments, group filter
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

In the hand dock at the bottom, the first tab is **Planets**: one planet card per planet I control (relic
pseudo-planets like The Triad after them), the same cards as in my player panel - values, traits, attachments,
legendary ability - and exhausted ones visibly exhausted. Hovering or clicking a card opens the same preview as in the
player panel. A "Filter" button in the dock bar lets me tick which tabs the dock shows (Planets, Action cards,
Objectives, Notes, Relics, Techs); the choice is remembered on this device.

## Context

- User decision 2026-12-14: planets in the hand "like there, but in our style", and they can be exhausted from the
  hand (T-0589). Recorded by T-0578. Our dock keeps its tabs (one group at a time); Planets becomes the first tab.
- Dock: `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.tsx` (805 lines) - tab state
  `:266` (`useState<HandTab>("actions")`, reset to `"actions"` at `:324`, `:683`, `:691`), tab bar `:498-516`.
  `HandCard.tsx:42-67` `HandTab` / `TABS`; `PLAYABLE_TABS` `:95` and `DRAG_TYPE` `:98-102` (planets are NOT playable
  by drag-to-play).
- Planet cards: reuse `frontend/src/domains/player/components/PlanetCard` exactly as
  `frontend/src/domains/player/components/PlayerCardPlanetsArea/PlayerCardPlanetsArea.tsx:25-68` does (regular,
  pseudo-planets with their `values`, ocean planets; `isExhausted`, `legendaryAbilityExhausted`, `playerId`). Same
  game object = same component (AGENTS.md) - no new planet card.
- Viewer's data: web-data `PlayerData.planets` (`frontend/src/entities/data/types.ts:1285`), `exhaustedPlanets`
  (`:1290`), `pseudoPlanets` (`:1289`); viewer seat via the hook the dock already uses for its hand.
- Runs after T-0563 and T-0572 (same dock files); the dock's default tab stays "actions" for now (T-0589 switches to
  Planets while a payment is open).

## Steps

1. `HandCard.tsx` - add `"planets"` to `HandTab` and as the first `TABS` entry (label "Planets", a planet icon from
   `@tabler/icons-react`); not in `PLAYABLE_TABS` / `DRAG_TYPE`.
2. `BottomHandDock.tsx` - Planets tab body renders the viewer's planets with `PlanetCard` as in
   `PlayerCardPlanetsArea` (extract the shared list into
   `+frontend/src/domains/player/components/PlayerCardPlanetsArea/planetCardList.tsx` if needed so both use it);
   empty state "No planets yet"; spectators see no Planets tab.
3. `BottomHandDock.tsx` - "Filter" button (ds `Popover` + `ToggleChip`s, one per tab), hidden tabs leave the bar,
   `localStorage` key `ti4_hand_tabs`; at least one tab stays on.
4. Tests: `BottomHandDock.test.tsx` - Planets tab lists a button per controlled planet (by accessible name); an
   exhausted planet is marked exhausted; unticking Planets in Filter hides the tab and survives a remount;
   `PlayerCardPlanetsArea.test.tsx` stays green.

## Done when

- Planets tab works for the viewer; filter persists; new tests red on HEAD, green after.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/domains/player/components
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/player/components
```

## Out of scope

- Picking planets for payment (T-0589), visual polish (T-0590), backend.

## Result

Changed files:

- `frontend/src/domains/game-shell/components/BottomHandDock/HandCard.tsx` — `"planets"` added to `HandTab` and as first `TABS` entry (label "Planets", `IconPlanet`, green tone); excluded from `CardTab` / `TileKind`, so not in `PLAYABLE_TABS` or `DRAG_TYPE`.
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.tsx` — Planets tab body (`PlanetFan`) reuses `PlayerCardPlanetsArea` directly (no extraction needed: real planets, ocean planets, pseudo-planets with live values, `isExhausted`, `legendaryAbilityExhausted`, `playerId`), empty state "No planets yet". Filter button (ds `Popover` + `ToggleChip` per tab) in the dock bar; hidden tabs leave the bar, current hidden tab falls back to a visible one, last remaining tab chip is disabled and the handler also refuses to turn it off; choice saved under `localStorage` key `ti4_hand_tabs` (`{ tabs: [...] }`) and restored on mount. Planets count added to the tab badge. Spectators get no dock at all via the existing `useDeskPlayer` gate (T-0475), hence no Planets tab.
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.module.css` — `.filter`, `.filterLabel`, `.filterPanel`, `.filterChips`, `.planetFan`.
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.test.tsx` — mutable desk-player mock with planets fields; `PlanetCard` stubbed as a button named after the planet carrying `data-exhausted`; tests for Planets tab buttons + exhausted mark, "No planets yet", and Filter unticking Planets / last-tab guard / persistence across remount.

QA (run in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — passed (No errors found).
- `npx eslint src/domains/game-shell/components/BottomHandDock src/domains/player/components/PlayerCardPlanetsArea` — passed (No issues found).
- `npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/player src/styles` — passed (202 passed, 0 failed), includes `PlayerCardPlanetsArea.test.tsx` and `HandCard.test.tsx`.

Skipped: e2e (ports belong to the designer, per task), `npm run build` (no imports/assets/Vite changes beyond normal modules; not required by ticket QA).

Open questions: none.

### Anti-vacuity

Temporarily disabled `PlanetFan` render (`{false && tab === "planets" && ...}`) and changed the filter button's `aria-label` to `"Filter-disabled"` in `BottomHandDock.tsx`, ran `npx vitest --run src/domains/game-shell/components/BottomHandDock/BottomHandDock.test.tsx -t "T-0588"`:

- `lists a button per controlled planet; an exhausted planet is marked exhausted` → failed: `TestingLibraryElementError: Unable to find an accessible element with the role "tabpanel" and name "Planets"` (the `getByRole("tabpanel", { name: "Planets" })` line).
- `shows 'No planets yet' when the viewer controls none` → failed: `TestingLibraryElementError: Unable to find an element with the text: No planets yet`.
- `Filter unticking Planets hides the tab, keeps at least one on, and persists on remount` → failed: `TestingLibraryElementError: Unable to find an accessible element with the role "button" and name "Filter"`.

Restored both edits, then the full QA run above passed green (202/202), including the three tests.

### Attempt 2 (rework)

Changed files (no CSS changes this round; existing additions left minimal):

- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.tsx`:
  - `PlanetFan` now passes `wrap="nowrap"` to `PlayerCardPlanetsArea`, so many planets stay in one horizontal strip inside `.planetFan` and scroll sideways instead of growing the dock.
  - `useVisibleHandTabs` returns a third `show(key)` action; `saveJsonSettings` moved out of the `setVisible` updater into the save/handler path (`toggle` and `show` compute the next set from current state, then save, like `useDockOpen`). Corrupt/unknown storage still restores all tabs.
  - The over-hand-limit effect now calls `showTab("actions")` before `setTab("actions")`, so a filter that hid Action cards brings that tab back (and persists it), and the actions fan is what shows under the "drag action cards" banner.
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.test.tsx`:
  - Made the hand-limit mock controllable (`mockHandLimit.discard`, default 0; PT-07 test sets 3).
  - Added tests: planets area row has `--ds-wrap: nowrap`; corrupt/unknown `ti4_hand_tabs` restores all 6 tabs; Actions hidden in `ti4_hand_tabs` + over limit makes the Action cards tab visible/selected with the actions fan (`ac0`).

QA (run in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — passed (No errors found; no unrelated TurnControls error at run time).
- `npx eslint src/domains/game-shell/components/BottomHandDock src/domains/player/components/PlayerCardPlanetsArea` — passed (No issues found).
- `npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/player src/styles` — passed (205 passed, 0 failed).

Skipped: e2e (ports belong to the designer), `npm run build` (not required by ticket QA).

Open questions: none.

#### Anti-vacuity (Attempt 2)

- Removed `wrap="nowrap"` from `PlanetFan`, ran `-t "nowrap"`: failed `AssertionError: expected '--ds-gap: 4px; --ds-align: flex-start…' to contain '--ds-wrap: nowrap'` at the style assertion. Restored → green.
- Removed `showTab("actions")` from the over-limit effect, ran `-t "over the hand limit"`: failed `TestingLibraryElementError: Unable to find role="tab" and name /^Action cards/`. Restored → green.
- Temporarily made the invalid-storage fallback return only `["actions"]`, ran `-t "corrupt or names"`: failed `AssertionError: expected [ …(1) ] to have a length of 6 but got 1`. Restored → green.
- Full QA after restoring: 205 passed, 0 failed.

Orchestrator: reviewer (Muse Ember) APPROVE on attempt 2 (attempt 1: planet row wrapped and grew the dock; over-limit banner over a hidden Actions tab). Targeted QA green (vitest 205). CSS additions are functional only; the look belongs to T-0636.
