---
id: T-0516
title: Both heroes purged at the end of a round get their own hero moment
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

Ahk-Syl Siven (Nomad) and Darktalon Treilla (Letnev) are purged at the end of the round (T-0302). When both purges land in
one Activity entry, only the first hero gets its key-moment scene; the second purge passes silently. Every hero purge
must show its scene, one after another.

## Context

- `frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts:325-345` - hero detection, "one moment per hero per
  entry" (`out.some(m => m.kind === "hero" && m.leaderId === heroId)`); T-0302 follow-up points at `:331-340`.
- Backend facts: `src/core/hooks/factions/nomad.py`, `letnev.py` round-end purge (T-0302) - `leader` fact with
  `detail: "purged"`; check whether both purges really come in one entry or whether the second is dropped earlier (e.g. a
  "one hero moment per entry" rule elsewhere in `keyMoments.ts`).
- Existing tests: `KeyMoments/nomadFx.test.ts`, `KeyMomentStage.weld.test.tsx`, `signatureMoments.test.ts`.

## Steps

1. `keyMoments.ts` - two different heroes purged in one entry yield two hero moments in fact order; the same hero is still
   one moment.
2. `+frontend/src/domains/game-shell/components/KeyMoments/roundEndPurge.test.ts` - entry with Nomad + Letnev purges -> two
   moments; entry with one hero purge + a later note of the same hero -> one.

## Done when

- Two round-end purges -> two scenes (test fails on today's code).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments
npx vitest --run src/domains/game-shell/components/KeyMoments
```

## Out of scope

- Scene visuals, backend purge timing.

## Answered question

Answer (orchestrator, 2026-12-14): option (a) - scope extended to `KeyMomentStage.tsx`; see `### Attempt 2`.

The ticket's premise does not reproduce in the scoped files — which fix does the director want?

Evidence (all reproduced this session):

- Backend: both purges really are one entry. `test_activity.py::test_heroes_are_purged_at_the_end_of_the_round_in_the_feed`
  passes, and dumping `derive_activity("round:next", …)` gives exactly: `leader p1 nomadhero purged`,
  `leader p2 letnevhero purged`, `ability_used p2 leaders:letnevhero`, `ability_used p1 leaders:nomadhero`.
- Detector (`keyMoments.ts:343-352`): already dedupes per `leaderId`, not per entry. The new
  `roundEndPurge.test.ts` (real fact shape above) **passes on today's code with no production change** —
  two hero moments in fact order; same-hero purge + note = one. So "Done when: test fails on today's
  code" is false for `momentsForEntry`, and the mandatory anti-vacuity check cannot be satisfied in scope.
- Stage (jsdom, real timers faked, scratch test since deleted): with that same entry, `KeyMomentStage`
  queued both moments and played both portrait scenes (Ahk-Syl Siven, then Darktalon Treilla) and both
  board FX runs (`nomadhero`, `letnevhero`).

Remaining suspects for the in-browser "second purge passes silently" report, both outside the ticket scope:

1. `KeyMomentStage.tsx:1132` — stage div key is `` `${current.seq}-${current.kind}` ``, identical for both
   heroes of one entry: React reuses the DOM node, so the CSS entry animations do not restart for the
   second hero (and `HeroScene`'s `figureCx` state carries over). In jsdom this is invisible; in a browser
   the second scene would appear static. Fix = include the hero/moment identity in the key (stage file).
2. `keyMoments.ts:371` — enrichment (`replaced`/`areas`/`planets`/`heroUnits`/`heroShips`/`heroTechs`/
   `victim`/`lost`) attaches to the FIRST hero only (`out.find(m => m.kind === "hero")`). Real for two
   heroes in one entry, but the round-end purges carry none of those facts, so it does not explain a
   silently passing Nomad/Letnev purge.

Decision needed: (a) extend scope to `KeyMomentStage.tsx` for suspect 1 (most likely the user's symptom),
(b) fix suspect 2 in `keyMoments.ts` as the intended "first hero only" bug, or (c) close as already-correct
with `roundEndPurge.test.ts` kept as the regression pin.

## Result

- Changed: `frontend/src/domains/game-shell/components/KeyMoments/roundEndPurge.test.ts` (new, 3 tests);
  no production change — none was needed in scope (see ## Question). Ticket status → `blocked`.
- QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` — no errors. `npx eslint
  src/domains/game-shell/components/KeyMoments` — no issues. `npx vitest --run
  src/domains/game-shell/components/KeyMoments` — 23 files, 278 tests passed.
- Anti-vacuity: NOT satisfiable in scope — the new tests pass on unmodified production code (that is the
  blocker; the detector already yields two moments). A scratch stage test (deleted after use) also showed
  both scenes + both board runs playing.
- Skipped: backend QA (no backend change; the one backend test above was run read-only, 1 passed).
- Open questions: see ## Question.

### Attempt 2

Orchestrator decision: option 1 (stage key), scope extended to `KeyMomentStage.tsx`.

- Changed: `KeyMomentStage.tsx` — new exported `momentSceneKey(moment)` (`seq-kind-player-identity`,
  identity per kind: `leaderId` for heroes, `breakthroughId`, planet, token@position, ability, …) and the
  scene div now uses `key={momentSceneKey(current)}` instead of `` `${seq}-${kind}` ``. Two heroes purged
  in one entry (same seq + kind) now get distinct keys (`42-hero-p1-nomadhero` vs `42-hero-p2-letnevhero`),
  so React mounts a fresh scene DOM node for the second hero and its entry animations restart.
- Changed: `roundEndPurge.test.ts` — added `momentSceneKey` tests (distinct keys for the two round-end
  heroes; stable for the same moment, different across entries). The detector tests from attempt 1 stay as
  the regression pin.
- Left as is (per decision, noted only): first-hero enrichment at `keyMoments.ts:371`
  (`areas`/`planets`/`victim`/`lost`/… attach to the first hero moment of an entry) — round-end purges
  carry none of those facts, so it does not affect this ticket's scenes.
- Anti-vacuity: temporarily reverted `momentSceneKey` to the old `` `${seq}-${kind}` `` formula (edit to
  own file only) — `roundEndPurge.test.ts` failed: `AssertionError: expected '42-hero' to be
  '42-hero-p1-nomadhero'` (1 failed, 4 passed). Restored the helper — 5 passed.
- QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` — no errors. `npx eslint
  src/domains/game-shell/components/KeyMoments` — no issues. `npx vitest --run
  src/domains/game-shell/components/KeyMoments` — 23 files, 280 tests passed.
- Skipped: backend QA (no backend change).
