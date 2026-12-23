---
id: T-0874
title: After an expedition the Expedition button and window are closed until the next turn
status: done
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

The button now needs both the local end-of-turn rule and a fresh `canPerform` from the server; its hint is the server's
`blockReason`. The server is asked only on the desk player's own turn, and again on every change of the web-data document.
While the answer is loading or has failed, the button stays inactive ("Checking..." / "Could not check...").
The window disables the slices and clears the choice (its payment section goes with it) when `canPerform` is false. It does the
same when the turn has passed to another player while it was open, because `canPerform` then speaks about that player.

Changed files:

- `frontend/src/domains/thunders-edge/useThundersEdge.ts` (`useExpeditionPermission`)
- `frontend/src/domains/game-shell/components/TurnControls/useTurnActions.ts`
- `frontend/src/domains/thunders-edge/ExpeditionModal.tsx`
- `frontend/src/domains/game-shell/components/TurnControls/TurnControls.test.tsx` (7 new tests, real QueryClient, StrictMode)
- `frontend/src/domains/thunders-edge/ExpeditionModal.test.tsx` (new, 4 tests)

`expeditionButton.ts` and its test needed no change.

### QA

- `npx tsc --noEmit -p tsconfig.app.json`: exit 0, no errors.
- `npx eslint src/domains/thunders-edge src/domains/game-shell/components/TurnControls`: no issues.
- `npx vitest --run src/domains/thunders-edge src/domains/game-shell`: 128 files passed, 928 tests passed.
- Skipped: Playwright and a check in a running game (told not to run / not to touch the live game); backend QA (no backend change).

### Anti-vacuity

Reverted by editing the own files, then restored; the run above is the green run after the restore.

| Revert | Failing tests | Failure |
|---|---|---|
| `useTurnActions`: button ignores `expedition.allowed` | closes after the expedition; ignores an older answer; loading; failed | `toHaveAttribute("title", "You already performed...")`, `toBeDisabled()`, `toBeDisabled()`, `title` not `/^Could not check/` |
| `useExpeditionPermission`: no refresh effect | closes after the expedition / opens next turn; ignores an older answer | `toHaveAttribute("title", "You already performed...")`, `toBeDisabled()` |
| no `cancelQueries` before the invalidation | ignores an older answer | `toBeDisabled()` |
| no `fetchStatus` guard | loading, with an older yes | `toBeDisabled()` |
| `isError` ignored when old data exists | failed, with an older yes | `title` not `/^Could not check/` |
| `isAction` gate off (`inAction`) | player who is not active | `toBeDisabled()` |
| `ExpeditionModal`: slices ignore `canPick` | reason and nothing picked; clears a choice; next player's permission | `toBeDisabled()` |
| `ExpeditionModal`: choice not cleared | clears a choice | card button expected to be null |
| `ExpeditionModal`: no turn check | next player's permission | "It is not your turn." not found |

The last four `useThundersEdge` / `isAction` reverts were run together, as were the last two of the window. The tests "is possible
after a pass / in the held end-of-turn window" and "lets a slice and its payment be picked" guard unchanged behaviour, so no
revert makes them fail.

### Open questions

- None. Note: on a web-data change at the end of the own turn the button is inactive for the length of one request.

### Attempt 2

Where this differs from the text above, this section holds.

1. `useExpeditionPermission` is the one source of the rule and the wording for the button and the window. It returns `allowed`,
   `blocked` (server says no) or `unknown` (loading, asking again, failed) with the reason, plus the view. The window adds only
   "It is not your turn.". Blocked: reason, nothing pickable, choice cleared. Unknown: reason, nothing pickable, choice kept.
   The window's own refresh effect is gone; the hook asks again on every game-state change.
2. "It is not your turn." needs a known own colour. Without one the server's answer decides.
3. The comment now says what happens: only the slice is dropped; the payment is neither shown nor sent without it, and `choose`
   resets it.
4. Action cards, secrets, tech planets, `PaymentPicker` and the commodities switch share the slices' condition (`canPick`).
5. Added: after a failed answer the query asks again every `FALLBACK_POLL_MS` (2 s) until it succeeds. Without it the button
   stayed closed until the next game change, although the server was answering again.

Changed files: `useThundersEdge.ts`, `ExpeditionModal.tsx`, `ExpeditionModal.test.tsx` (rewritten on the real hook and
QueryClient, 10 tests), `useTurnActions.ts`, `TurnControls.test.tsx` (+1 test).

QA after the last restore:

- `npx tsc --noEmit -p tsconfig.app.json`: exit 0.
- `npx eslint src/domains/thunders-edge src/domains/game-shell/components/TurnControls`: no issues.
- `npx vitest --run src/domains/thunders-edge src/domains/game-shell`: 128 files passed, 938 tests passed.
- Skipped: Playwright, a check in a running game, backend QA.

Anti-vacuity (own files edited, then restored; the first three reverts were run together):

| Revert | Failing tests | Failure |
|---|---|---|
| card, secret and planet pickers not disabled | holds the payment (3 cases); asking again; failed answer | `toBeDisabled()` |
| no known-colour check | own colour is not known | `toBeEnabled()` |
| no `refetchInterval` after an error | button recovers after a failed answer | `toBeEnabled()` |
| unknown also clears the choice | asking again; failed answer, then a fresh yes | button "one" not found |
| unknown counts as pickable (the reviewed bug) | asking again; failed answer | `toBeDisabled()` |
| reason shown only when blocked | asking again; failed answer; first answer failed | "Checking..." / "Could not check..." not found |

Known limits:

- On every game-state change at the end of the own turn the button and the open window show "Checking..." for the length of one
  request (orchestrator decision: no fingerprint query key, it would copy the inputs of the server rule).
- `.cardPick` has no `:disabled` style, so a held card or planet chip looks the same as before (the look is out of scope).

### Orchestrator check

- Reviews (Muse Ember 1.1): round 1 both CHANGES_REQUESTED (window trusted a stale yes), round 2 both APPROVE.
- Own QA after round 2: tsc and eslint clean, 94 vitest tests in `thunders-edge` and `TurnControls` green. The reviewer re-ran the full ticket QA: 938 passed.
- Reviewer trial: Muse found the stale answer in the window, which the orchestrator had not noticed in its own reading. No wrong BLOCKER. The proposed
  fingerprint query key was rejected: it would list the inputs of the server rule twice.
- Not done: no look in a running game, no Playwright. Not covered by a test: button and window mounted together, the 2 s retry also runs for `ThundersEdgeOverlay`.
- For the director: disabled card and planet chips in this window look the same as active ones (`.cardPick` has no `:disabled` style).
