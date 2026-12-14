---
id: T-0516
title: Both heroes purged at the end of a round get their own hero moment
status: open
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
