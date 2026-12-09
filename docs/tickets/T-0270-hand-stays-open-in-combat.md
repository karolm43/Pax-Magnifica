---
id: T-0270
title: The hand stays as it is during combat and invasion instead of collapsing
status: done
owner: builder
scope: frontend
created: 2026-12-09
---

## Goal

During space combat, ground combat and invasion the player's hand (bottom hand dock) looks and behaves exactly
as during the rest of the game: if the player had it open, the card fan stays open and cards can be dragged to
play. Today the battle/invasion window forces the fan closed (user report 2026-12-09: "the same hand as in the
game, just do not hide it in battle"). Other fullscreen overlays keep today's behaviour.

## Context

- UI only, no rules change. The backend already accepts combat-window cards (`src/api/routers/action_cards.py:28-54`,
  `action_cards.playability`); only the collapsed fan blocks them.
- Dock: `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.tsx:143`; covered state
  `:162` `useDockCovered(...)`, `:194` `overlayOpen = covered || (inAreas && mustDiscard === 0)`, `:198`
  `open = overlayOpen ? peek : storedOpen`; fan `:393`.
- Hiding condition: `useDockCovered.ts:26-28` returns covered when any `[data-fullscreen-overlay]` exists
  (`frontend/src/hooks/useDecisionZone.ts:17`).
- Overlays: `frontend/src/domains/battle/BattleOverlay.tsx:508` and `frontend/src/domains/invasion/InvasionOverlay.tsx:328`
  set `data-fullscreen-overlay`. Dock z-index 3050 is above battle 2900 (`zIndexVariables.css:48-49`); overlays
  reserve 66 px for the bar (`frontend/src/styles/overlays.css:62-70`).
- Decision (orchestrator): mark the battle and invasion overlays as "hand stays" (e.g. a
  `data-keeps-hand` attribute next to `data-fullscreen-overlay`) and make `useDockCovered` ignore overlays that
  carry it. No new layout, no new styling, no compact mode.

## Steps

1. `BattleOverlay.tsx`, `InvasionOverlay.tsx` - add the marker attribute on the element that already has
   `data-fullscreen-overlay`.
2. `useDockCovered.ts` - an overlay with the marker does not cover the dock; any other fullscreen overlay still
   does. Keep the selector constants in one place (`useDecisionZone.ts`).
3. `+frontend/src/domains/game-shell/components/BottomHandDock/useDockCovered.test.tsx` (or the matching
   test name) - battle overlay present -> not covered; another fullscreen overlay -> covered. Query by ARIA
   roles where a render is needed (`getByRole('region', { name: 'Your hand' })`).

## Done when

- With the hand open, starting a space combat or invasion leaves the fan open; closed stays closed.
- Other fullscreen overlays still collapse the hand.
- The new vitest file passes.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/domains/battle/BattleOverlay.tsx src/domains/invasion/InvasionOverlay.tsx src/hooks/useDecisionZone.ts
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/battle src/domains/invasion
```

## Out of scope

- Any visual redesign of the dock or the combat window (no compact mode, no new CSS).
- `HandReactionPrompts` / "Window open now" prompts (unchanged).
- Backend; trailer files of the parallel session.

## Result

### Changed files

- `frontend/src/hooks/useDecisionZone.ts` — new contract, all in one place:
  `KEEPS_HAND_ATTRIBUTE = "data-keeps-hand"`, JSX props `KEEPS_HAND`, and
  `HAND_COVERING_OVERLAY_SELECTOR = "[data-fullscreen-overlay]:not([data-keeps-hand])"`.
  `useDomPresence` also watches the new attribute (same idiom as `data-council` in
  `ReactionBannerShell`).
- `frontend/src/domains/game-shell/components/BottomHandDock/useDockCovered.ts` — the dock is folded by
  `HAND_COVERING_OVERLAY_SELECTOR` instead of every fullscreen overlay; doc comment and the
  MutationObserver `attributeFilter` updated. No other logic touched: `BottomHandDock.tsx` still derives
  `open = overlayOpen ? peek : storedOpen`, so an open hand stays open and a closed hand stays closed.
- `frontend/src/domains/battle/BattleOverlay.tsx` — `{...KEEPS_HAND}` next to `data-fullscreen-overlay`.
- `frontend/src/domains/invasion/InvasionOverlay.tsx` — same.
- `frontend/src/domains/game-shell/components/BottomHandDock/useDockCovered.test.tsx` — new vitest file:
  plain fullscreen window -> covered; the same window re-rendered with the marker -> open; battle window
  plus a plain one above -> covered, and back to open when the plain one unmounts; selector contract test
  (marked overlay not matched, marker without a fullscreen overlay marks nothing). The dock is queried by
  role (`getByRole("region", { name: "Your hand" })`).

### QA

All run inside `frontend/`, all green:

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0, no output.
- `npx eslint src/domains/game-shell/components/BottomHandDock src/domains/battle/BattleOverlay.tsx
  src/domains/invasion/InvasionOverlay.tsx src/hooks/useDecisionZone.ts` — exit 0, no output.
- `npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/battle
  src/domains/invasion` — `Test Files 57 passed (57)`, `Tests 477 passed (477)`. The `act(...)` warning
  printed by `ReactionQuickPass.test.tsx` is pre-existing and does not fail the run.

### Anti-vacuity

Reverted only the production line (import `FULLSCREEN_OVERLAY_SELECTOR`, query it in `useDockCovered`,
i.e. the pre-ticket behaviour), same test file:

```
FAIL useDockCovered > keeps the hand open once the window is marked as keeping it
AssertionError: expected 'covered' to be 'open'   (useDockCovered.test.tsx:59)
FAIL useDockCovered > folds again when another fullscreen window opens over the combat window
AssertionError: expected 'covered' to be 'open'   (useDockCovered.test.tsx:70)
Tests  2 failed | 2 passed (4)
```

Restored the change and re-ran: `4 passed (4)`. The two tests that stayed green under the revert are the
ones that must not depend on it (plain window -> covered; the selector contract), so nothing is vacuous.

### Skipped checks

- No backend QA (frontend-only ticket).
- `npm run build` — not run: no imports/assets/Vite config changed, and `tsc` already type-checks.
- `BattleOverlay` / `InvasionOverlay` are not rendered in the new test (they need the full query/router/dice
  provider stack); the marker they add is covered by the selector contract test plus the hook test.
- `uv run pytest -q tests/test_tickets.py` currently fails on other tickets' `## QA` paths
  (`T-0268` names `src/core/agendas_directives.py`); this ticket's own paths (`src/domains/...` after
  `cd frontend`) are not checked once the status is `review`. Pre-existing, not caused by this change.

### Open questions for the reviewer

- The fan is 220 px tall and the combat windows only reserve 66 px for the collapsed bar
  (`frontend/src/styles/overlays.css:68`), so an OPEN hand covers the bottom strip of the combat window
  (dice tray / footer buttons). That is the behaviour the ticket asks for ("no new layout"), but it is
  visible in play and may want a follow-up ticket.
- The combat window is a modal `Dialog`, so while it is open the rest of the app gets `aria-hidden` from
  base-ui (not `inert`): the dock is clickable and draggable, but hidden from assistive tech. Unchanged by
  this ticket, worth knowing for accessibility.

