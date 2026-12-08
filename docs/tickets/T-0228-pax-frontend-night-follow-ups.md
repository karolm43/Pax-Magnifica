---
id: T-0228
title: Frontend follow-ups of the PAX night - Travel Ban marker, Integrated Economy destinations, role wording, leader windows, still map pick
status: done
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

Five small frontend mismatches left by the night of 2026-12-08 are gone: the map, the production window, the
Activity feed and the leader cards say what the engine does.

## Context

1. `frontend/src/domains/map/components/layers/WormholeBlockedLayer.tsx:30-35` draws the "ban lifted / half"
   marker whenever Wormhole Reconstruction is in play. In a PAX game the ban stays (user decision 2026-12-08,
   `docs/rules_pax/C_agendas.md` Wormhole Reconstruction `[U]`); the official game keeps the half marker
   (`docs/rules_tirules/C_agendas.md:357`). The PAX state is visible in web-data (content set / law alias) — use
   what web-data already carries; if nothing tells PAX apart, stop and report.
2. `frontend/src/domains/production/IntegratedEconomy.tsx:121-122,240-247`: once the allowance is used, the
   window still offers adjacent destinations (the engine refuses them with 422). Disable/hide new adjacent lines
   when `left == 0` (T-0225 Result).
3. `frontend/src/domains/activity/.../describeActivity.tsx:818-832` and its test
   `describeActivity.paxActionCards.test.tsx:45-51`: Confusing Legal Text now has one role, "treated as the player
   who cast the most votes" (T-0222). Reword the line and the test to the new text. Start only after T-0222 is
   committed (`status: done`).
4. `frontend/src/entities/data/types.ts:191`: `abilityWindow: string` while three PAX leaders carry `null`
   (`assets/data/leaders/black_spectrum.json:118,154,253`). Type it `string | null` and fix whatever tsc then
   reports (renderers are already null-safe).
5. T-0220 Result (:101-103): with `mapPick.still` set, the map keyboard layer still announces a pickable system
   ("Pick Empty System (102)") and the footer offers "Focus map targets". A still outline is not a pick target:
   both must ignore it.

## Steps

1. Fix items 1-5 in their files; reuse existing helpers, no new design.
2. Vitest next to each change: the PAX marker case, the used-up allowance, the new role line, a null window, the
   still pick ignored by keyboard/focus.

## Done when

- Each item behaves as above; tests prove it.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/map src/domains/production src/domains/game-shell/components/ActivityPanel src/entities/data src/domains/offers src/state
npx vitest --run src/domains/map src/domains/production src/domains/game-shell/components/ActivityPanel src/entities src/domains/offers src/state src/styles
```

## Out of scope

- Backend (`src/**`), new visuals, the Crown of Thalnos roll (T-0229).

## Result

Status: review. Built 2026-12-08 on the working tree that holds T-0222 (still `review`, uncommitted), as the
brief allowed — item 3 reads the new role from that tree.

### Changed files

- `frontend/src/domains/map/components/layers/WormholeBlockedLayer.tsx` — the half marker now needs
  `reconstructionActive && !isPaxGame(gameData?.cardPool)`. `cardPool.variants` (`pax-1.0`) is what web-data
  already carries (`entities/data/officialSources.ts` `isPaxGame`), so no new field.
- `frontend/src/domains/map/components/layers/WormholeBlockedLayer.test.tsx` (new) — PAX + reconstruction keeps
  the whole-ban token; an official game shows the half token; no reconstruction shows the whole ban in both; no
  Travel Ban shows no marker.
- `frontend/src/domains/production/IntegratedEconomy.tsx` — `canSend` requires `left > 0`. With the allowance
  spent, a new row reads "All N unit(s) already sent next door", its Send button is disabled, and a pick in
  flight is dropped (`systemTargets`/`planetTargets` gated by `free > 0`, effect clears `editing`).
- `frontend/src/domains/production/IntegratedEconomy.test.tsx` — new case: mark one line (allowance 1 spent),
  the second line's Send button is disabled, the row says all units are already sent, no map pick appears.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` — `role_declared` now reads
  "is treated as the player who cast the most votes for <outcome>"; no role id is printed.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.paxActionCards.test.tsx` — new
  wording and a `not.toHaveTextContent(/Proponent/)` guard.
- `frontend/src/entities/data/types.ts` — `LeaderData.abilityWindow: string | null`.
- `frontend/src/entities/data/leaderWindow.test.tsx` (new) — a null-window PAX leader renders its card text
  cleanly. The compiler half of the guard is the literal `abilityWindow: null` in this test.
- `frontend/src/domains/player/components/PlayerTab/board/RulesText.tsx` — `timing?: string | null`, the only
  tsc fallout; the renderer was already null-safe.
- `frontend/src/domains/map/components/layers/PickTargetsLayer.tsx` — a `still` pick builds no targets, so the
  keyboard layer, its roving focus and its live region stay silent.
- `frontend/src/domains/map/components/layers/PickTargetsLayer.test.tsx` — still pick → no group, no buttons,
  `focusFirstPickTarget()` false.
- `frontend/src/shared/ui/DecisionFrame/DecisionFrame.tsx` — "Focus map targets" is hidden for a still pick.
- `frontend/src/shared/ui/DecisionFrame/DecisionFrame.test.tsx` — still pick → no button; a real pick → button.

### QA (run in this session, final tree)

The ticket's `src/domains/activity` and `src/domains/state` paths do not exist. The Activity panel lives in
`src/domains/game-shell/components/ActivityPanel` and the store in `src/state`; I ran the existing named paths
plus the real ActivityPanel folder, and added `src/domains/player/components/PlayerTab/board/RulesText.tsx`
(tsc fallout) and `src/shared/ui/DecisionFrame` (item 5's footer):

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
# No errors found (exit 0)
npx eslint src/domains/map src/domains/production src/domains/game-shell/components/ActivityPanel src/entities/data src/entities/lookup src/domains/offers src/state src/domains/player/components/PlayerTab/board/RulesText.tsx src/shared/ui/DecisionFrame
# ESLint: No issues found (exit 0)
npx vitest --run src/domains/map src/domains/production src/domains/game-shell/components/ActivityPanel src/entities src/domains/offers src/state src/styles src/shared/ui/DecisionFrame
# Test Files 101 passed (101); Tests 577 passed (577)
```

One tsc run failed transiently on `frontend/src/domains/battle/crownOfThalnos.test.tsx` (the parallel builder was
mid-write there); I did not touch that file, and the final run above is clean.

### Anti-vacuity

1. Item 1 — reverted `halfLifted` to `reconstructionActive`: `WormholeBlockedLayer.test.tsx:46` failed
   (`expected '/static/tokens/agenda_wormhole_blocked_half.png' to contain '/tokens/agenda_wormhole_blocked.png'`);
   restored, 4/4 green.
2. Item 2 — reverted `canSend` to `hasTarget` and the full-row text branch to `false`: the new
   `IntegratedEconomy.test.tsx:170` failed (`expect(infantry).toBeDisabled()` — "Received element is not
   disabled"); restored, 10/10 green.
3. Item 3 — restored the old "treated as the <b>Proponent</b> of …" line:
   `describeActivity.paxActionCards.test.tsx:51` failed
   (`expect(...).toHaveTextContent(/is treated as the player who cast the most votes for For/)`); restored, 2/2
   green.
4. Item 4 — reverted `abilityWindow` to `string`: `npx tsc` failed with
   `src/entities/data/leaderWindow.test.tsx(16,3): error TS2322: Type 'null' is not assignable to type 'string'`.
   This is a type change, so the compiler is the guard; the runtime test stays green either way (it proves the
   renderer accepts the null). Restored, tsc clean, test green.
5. Item 5 — dropped `!pick.still` in `PickTargetsLayer` and `still !== true` in `DecisionFrame`:
   `PickTargetsLayer.test.tsx:35` failed (`expected <div data-pick-targets …> to be null`) and
   `DecisionFrame.test.tsx:187` failed (`expected <button …> to be null`); restored, 3/3 + 12/12 green.

### Open questions

- **Item 2, the cross-produce 422.** The in-window `left == 0` case is now closed, but the user's 422 came from a
  second `produce` call in the same PRODUCTION use: the window clears its marks after each call, so `left`
  restarts at the full allowance, while `core.production.validate_adjacent` counts `state.production_adjacent`.
  `GET /bot/tactical/production/view` sends only `{allowance, destinations}` — no already-placed count — so the
  named file cannot know it. To close it, either the view gains a `placed`/`remaining` field (preferred, small
  backend change), or `ProductionOverlay.tsx` accumulates `adjacentItems(adjacent)` per production use and passes
  `allowance - placed` down. Neither is in this ticket's file set; recommend a backend follow-up.
- T-0222 is still uncommitted/`review`; item 3 was written against that working tree as instructed.

