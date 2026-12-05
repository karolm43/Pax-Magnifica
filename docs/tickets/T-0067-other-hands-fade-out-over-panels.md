---
id: T-0067
title: Another player's hand fades out when it leaves the map instead of vanishing
status: done
owner: builder
scope: frontend
created: 2026-12-05
---

## Goal

When another player moves their pointer from the map onto a panel (strategy card, hand dock, any window), their hand
on my map no longer vanishes in one frame: it stays where it left the map and fades out softly.

## Context

- User report 2026-12-05: "myszki innych graczy znikają nagle jak wyjadą oni na jakiś kawałek interfejsu ... albo niech
  nie znikają albo fade out". Decision: fade out.
- `usePresenceSender.ts` sends `pointer: null` as soon as the pointer is over anything that is not the map
  (`isOverMap`). `presenceStore.receivePresence` deleted the hand on `pointer: null`, so `PlayerHands` unmounted it
  at once. The idle fade (5 s, `data-idle`, 600 ms) already exists and is the model.
- Presentation only (RULES.md 44.8); nothing on the wire or in the backend changes.

## Steps

1. `presenceStore.ts`: `pointer: null` marks the hand `leaving` and keeps its last pointer; a timer removes it after
   `LEAVE_MS`. A new pointer before that clears `leaving` and the hand glides back.
2. `PlayerHands.tsx` / `.module.css`: `data-leaving` fades the hand out after a short delay, so a quick pass over a
   panel edge does not blink.
3. Tests in `PlayerHands.test.tsx`.

## Done when

- A null pointer leaves the hand in the DOM, marked leaving, and it is gone after `LEAVE_MS`.
- A pointer that comes back within `LEAVE_MS` shows the hand again, not leaving.

## QA

```bash
cd frontend
npx vitest --run src/domains/presence
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/presence
```

## Review fixes (reviewer 2026-12-05, decisions of the orchestrator)

1. Reduced motion: no fade, but keep the 120 ms delay, then opacity 0 at once (e.g. `transition: opacity 0ms linear 120ms`
   for `.hand[data-leaving]`). The hand must never vanish in the frame the null arrives, for any user.
2. `docs/rules/R44.md` §44.8 (around line 204-209) still says "`pointer: null` = the hand disappears". Update it: the
   hand stays at its last pointer, fades out (120 ms delay + 450 ms) and is forgotten after `LEAVE_MS` (700 ms); a new
   pointer in that window brings it back. Presentation only, unchanged wire format.
3. Guard the fade timing in a test: import the CSS `?raw` (vitest runs with `css: false`) and assert the delay plus
   duration of `.hand[data-leaving]` is below `LEAVE_MS`, and that the reduced-motion rule keeps the delay.
4. Test: `clearHands()` while a hand is leaving cancels the pending removal; a new hand for the same player afterwards
   is not removed by the old timer.
5. `presenceStore.ts`: rename `idleTimers` to `handTimers` (one slot per player, idle mark or removal deadline) with a
   one-line comment; each callback deletes the slot only if it is still its own timer.
6. `leave()` uses the functional updater's `hands`, not a `getState()` snapshot.
7. The CSS comment names `LEAVE_MS` in `presenceStore.ts` without repeating the number.

## Out of scope

- The sender, the server relay, the idle fade timing.

## Result

- `presenceStore.ts`: new `leaving` flag and `LEAVE_MS = 700`. `pointer: null` keeps the hand at its last pointer,
  marks it leaving and removes it after `LEAVE_MS`; a new pointer in that window clears the flag (the hand glides
  back, the removal is cancelled; a hand that had already idle-faded reappears at the new spot without a glide, as
  before). A null for a hand never shown does nothing.
- `PlayerHands.tsx` / `.module.css`: `data-leaving` → opacity 0, 120 ms delay + 450 ms fade; no transition with
  reduced motion.
- `PlayerHands.test.tsx`: the old "null pointer removes at once" assertion is replaced by three cases (fades in
  place and is removed after `LEAVE_MS`, comes back within the window, null for an unknown hand).
- QA: `npx vitest --run src/domains/presence src/domains/network` 77 passed; `tsc` 0 errors; `eslint` clean.
- Not checked: a real two-player network game (the user must look: hand leaving onto a strategy card fades).

### Review fixes

- `presenceStore.ts` (points 5, 6): `idleTimers` → `handTimers` (one slot per player: idle mark or removal deadline, with
  a comment); every callback deletes the slot only if it is still its own timer; `receivePresence` disarms through one
  `disarm()` helper. `leave()` marks the hand through the functional updater's `hands` (no `getState()` snapshot
  overwriting a newer `held`/pointer) and arms removal only for a hand that exists.
- `PlayerHands.module.css` (points 1, 7): under `prefers-reduced-motion` the leaving hand now uses
  `transition: opacity 0ms linear 120ms` — no fade, same 120 ms wait, so it never vanishes in the frame the null
  arrives. The comment above `.hand[data-leaving]` names `LEAVE_MS` in `presenceStore.ts` without the number.
- `docs/rules/R44.md` §44.8 (point 2): `pointer: null` now states the hand stays at its last pointer, fades out
  (120 ms delay + 450 ms), is forgotten after `LEAVE_MS` (700 ms) and comes back on a new pointer within that window;
  wire format unchanged.
- `PlayerHands.test.tsx` (points 3, 4): three tests added — the fade delay + duration stay below `LEAVE_MS`; the
  reduced-motion rule keeps the wait (0 ms duration, same delay); `clearHands()` during a leave cancels the removal and
  a new hand for that player lives on (still there past `LEAVE_MS`, idle-faded after `IDLE_MS`).
  Note: `?raw` imports are swallowed by Vitest's `css: false` handling (returns the CSS-module proxy, not a string), so
  the test reads the stylesheet with `node:fs`, as `src/styles/reducedMotion.test.ts` already does.
- QA (this session, `frontend/`): `npx vitest --run src/domains/presence src/domains/network` — 12 files, 80 tests
  passed; `npx tsc --noEmit -p tsconfig.app.json` — 0 errors; `npx eslint src/domains/presence` — clean. Root:
  `uv run pytest -q tests/test_tickets.py` — 3 passed.
- Not checked: a real two-player network game; the reduced-motion fade was checked only through the stylesheet rules,
  not in a browser with the OS setting on.
