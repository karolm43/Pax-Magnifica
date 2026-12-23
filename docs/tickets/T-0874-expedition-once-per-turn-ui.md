---
id: T-0874
title: After an expedition the Expedition button and window are closed until the next turn
status: open
owner: builder
scope: frontend
created: 2026-12-23
---

## Goal

A player who has performed an expedition this turn sees at once that a second one is not possible: the Expedition button is
inactive and says why, and the window lets nothing be picked.

## Context

Reported by the user on 2026-12-23, present on `main`. The rule already holds: the server refuses a second expedition in a turn
(`expedition_block_reason` in `src/core/expeditions.py:81-126`, RULES 50.1, `docs/rules_tirules/R_expedition.md`). Only the UI
invites the player to try.

- The button follows `canExpedition` (`TurnControls/expeditionButton.ts`), a frontend mirror of the server rule that does not
  know about the expedition already performed. After T-0867 its caller is `TurnControls/useTurnActions.ts`.
- `GET /bot/thunders-edge` already returns `canPerform` and `blockReason` (`frontend/src/domains/thunders-edge/useThundersEdge.ts`).
  Prefer that answer to a second copy of the rule.
- `canPerform` is computed for the active player (`src/api/routers/thunders_edge.py:53-59`).
- `ExpeditionModal.tsx` shows the reason but disables only "Claim slice"; slices and payments stay clickable.

Start only when T-0867 is merged into `main`: it rewrites the turn controls.

## Steps

1. `frontend/src/domains/game-shell/components/TurnControls/useTurnActions.ts` (and `expeditionButton.ts` if needed) - the button
   is inactive after the expedition and its hint gives the server's reason.
2. `frontend/src/domains/thunders-edge/ExpeditionModal.tsx` - when `canPerform` is false, slices and payment choices are disabled
   and a choice made before is cleared.
3. Tests: `TurnControls/expeditionButton.test.ts` or the test of `useTurnActions`, and `+frontend/src/domains/thunders-edge/ExpeditionModal.test.tsx`.

## Done when

- After an expedition the button is inactive with the reason; on the player's next turn it works again without a page reload.
- The window opened by any other way shows the reason and nothing in it can be picked.
- While the answer is loading or has failed, the button does not become active for a player the old rule already blocked.
- An expedition is still possible in the held end-of-turn window (T-0863) and after a pass.

### Anti-vacuity

Each new test must fail when its fix is reverted; list the reverts and the failures in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/thunders-edge src/domains/game-shell/components/TurnControls
npx vitest --run src/domains/thunders-edge src/domains/game-shell
```

## Out of scope

- The server rule and the expedition costs.
- The look of the window (it follows the shared style of T-0867).

## Result
