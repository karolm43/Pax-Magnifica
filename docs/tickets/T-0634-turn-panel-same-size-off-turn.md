---
id: T-0634
title: Turn panel (Pass / End turn) keeps its size when it is not my turn - buttons greyed, "Turn - <player>" line
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

In the action phase the turn panel in the bottom-right corner (Activate system, Pass, Component action, Transaction,
End turn) no longer shrinks to its header when another player is taking a turn and grows back when my turn starts.
The box stays the same size: the same buttons are there but greyed and not clickable, and a short line says whose
turn it is ("Turn - <player name>"). When my turn starts only the state of the buttons changes; nothing moves.

## Context

- User decision 2026-12-16: "same size, greyed" (chosen over a collapsed pill). Balanced layout, no jumping:
  `docs/UI_DECISIONS.md` (f).
- `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx`:
  - `isTurnPlayer` colour match `:277-280`; `isAction = phase === "action" && (isTurnPlayer || active?.active === true)`
    `:281` - false on another player's turn, so the whole button block `{isAction && (...)}` `:553-706` is not
    rendered and the reserved hint slot `{isAction && <div className={styles.hintSlot}>}` `:809-818` disappears.
  - Button enablement already exists: `canComponentAction = isAction && hasActionLeft && !hasPassed && !windowOpen`
    `:350`, `canStrategicAction` `:373`. The header (`actionHead`, phase + player + `ReactionSettings`) stays; the
    `othersTurn` prop to `ReactionSettings` `:545` is unchanged.
  - Mounted in `frontend/src/domains/game-shell/layouts/PannableMapView.tsx:304`.
- `TurnControls.module.css`: `.actionZone` `:356-370` (fixed, `width: 268px`, no min-height); `.actionBtns:empty
  { display: none }` `:470-472`; `.hintSlot` reserved min-height `:523-525`, `:750-752`.
- The turn player's display name: reuse what `actionHead` already shows for the active player - no new name helper.
- Same rule when I have passed and others still play: buttons visible and disabled.
- Tests query by ARIA roles (AGENTS.md). There is no `TurnControls.test.tsx` yet; sibling tests in the folder show the
  store/fixture setup (`useDeskPlayer.test.tsx`, `cardZoneLayering.test.ts`).
- Look (colours of the greyed state, spacing) is the designer's in T-0636; this ticket keeps CSS changes minimal
  (remove the shrink, a plain disabled state).

## Steps

1. `TurnControls.tsx` - split "action phase" from "my turn": render the action button block and the hint slot for
   every seated player during the action phase; each button is `disabled` unless it is my turn and its existing
   condition holds. Add one line "Turn - <player>" in the hint slot when it is not my turn.
2. `TurnControls.module.css` - only what is needed so the box height does not depend on whose turn it is (drop
   reliance on `.actionBtns:empty` in the action phase; a plain disabled look).
3. `+frontend/src/domains/game-shell/components/TurnControls/TurnControls.test.tsx` - another player's turn: the
   Pass / End turn buttons exist (`getByRole("button", { name: /pass/i })`) and are disabled, the "Turn - <name>" line
   is shown; my turn: the same buttons are enabled; after I pass: disabled.

## Done when

- In the action phase the panel shows the same buttons on my turn and on other players' turns; off-turn they are
  disabled and the turn player's name is shown; the panel height does not change at the turn change.
- `TurnControls.test.tsx` covers off-turn, on-turn and passed.
- Existing tests in `TurnControls/` stay green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TurnControls
npx vitest --run src/domains/game-shell/components/TurnControls
```

## Out of scope

- Strategy, status and agenda phase branches (`:712-770`); the strategy card slot (`.cardZone`); `ReactionSettings`.
- Visual polish of the panel and its place in the bottom HUD (T-0636).

## Result

### Changed files

- `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx`
  - Added `inAction = phase === "action"` for rendering; kept `isAction` as the "my action turn"
    gate for every button's existing condition.
  - Action button block and hint slot now render for every seated player in the action phase; off-turn
    all buttons are disabled (`!isAction` added to Activate, Pass, Transaction; Component/End turn/Expedition
    already inherit `isAction` through their existing conditions).
  - Hint slot shows `Turn - <player>` off-turn, using `getPlayerFactionDisplayName` for the player whose
    color matches `gameState.activeTurnPlayer` (fallback: desk player name, same as the header).
- `frontend/src/domains/game-shell/components/TurnControls/TurnControls.module.css`
  - Comments only: `.actionZone` always renders buttons + hint slot in the action phase; `.actionBtns:empty`
    now only covers non-action phases (plain ds disabled look reused, no new colour rules - left to T-0636).
- `frontend/src/domains/game-shell/components/TurnControls/TurnControls.test.tsx` (new)
  - Off-turn (another player's turn): Pass/End turn/Activate/Component/Transaction all present and disabled,
    `Turn - Blue` shown.
  - On my turn: Pass/Transaction/Activate enabled, End turn still waits for an action or pass (existing rule),
    no `Turn -` line.
  - Passed on my turn: Pass disabled, End turn enabled, existing "You passed. Press End turn." hint.
  - Passed while others play: same buttons visible, all disabled, `Turn - Blue` shown.

### QA

- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — clean (no errors).
- `npx eslint src/domains/game-shell/components/TurnControls` — clean (no issues).
- `npx vitest --run src/domains/game-shell/components/TurnControls src/styles` — PASS (57) FAIL (0).
- E2E not run (ports belong to the designer, per orchestrator instructions).

### Anti-vacuity

Temporarily reverted the production hunks in `TurnControls.tsx` (button block and hint slot gates
`inAction` → `isAction`, dropped `!isAction` from Activate/Pass/Transaction disabled props), ran
`npx vitest --run src/domains/game-shell/components/TurnControls/TurnControls.test.tsx`:
- `on another player's turn: the same buttons exist, all disabled, and the line names the turn player`
  failed at `TurnControls.test.tsx:167` (`passButton` → `getByRole("button", { name: /^pass$/i })`,
  called from line 179): `Unable to find an accessible element with the role "button" and name /^pass$/i`
  (panel showed empty `.actionBtns`, no hint slot).
- `after I passed while others play: the same buttons stay visible and disabled` failed at line 213 with
  the same `Unable to find ... /^pass$/i` on the empty button grid.
Restored all hunks; re-run green: `PASS (57) FAIL (0)`.

### Skipped / open

- E2E skipped intentionally (designer owns the ports). No open questions.

Orchestrator: reviewer (Muse Ember) APPROVE (NITs: no click-fires-nothing test; off-turn name falls back to the desk player while the active player is unknown; Expedition / tactical chip off-turn untested). Targeted QA green (vitest 57). No visual shot needed (layout polish is T-0636).
