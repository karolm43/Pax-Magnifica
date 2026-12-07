---
id: T-0156
title: Proxima Targeting VI - send each roll's target and cancelled hits to the battle view
status: done
owner: builder
scope: backend
created: 2026-12-06
---

## Goal

The battle window draws Proxima Targeting VI from real facts: for each Proxima roll the backend says which side
it targets and how many hits galvanized units cancelled, so the animation is right even with hit modifiers.

## Context

- T-0147 `## Result` (Proxima, "Builder follow-up"): the frontend `ProximaVolley.tsx` currently guesses the target
  from the roll label and computes cancelled hits from the dice; with a hit doubler (e.g. X-89 Bacterial Weapon)
  it shows 0 cancelled.
- Existing note: `src/core/hooks/factions/bastion.py:473-476` (`technologies:proxima`, "{hits} bombardment hits",
  position, victim). Galvanize cancel logic: `src/core/hooks/factions/galvanize.py`.
- Rules: Proxima Targeting VI text in `assets/data/technologies/`; check `docs/rules_tirules/F_bastion.md`
  (or the Bastion faction file) before changing behaviour. This ticket adds data only, no rule change.

## Steps

1. Add to the Proxima roll's battle-view record (or its note): `target` (`own` / `enemy`) and `cancelled` (count
   of hits stopped by galvanized units, after modifiers).
2. Frontend: `ProximaVolley.tsx` reads the new fields when present, keeps the current guess as fallback.
3. Tests: backend unit test for both fields (incl. a hit-doubling case); vitest for the reader.

## Done when

- The fields are sent and read; with a hit modifier the cancelled count is right; QA green.

## QA

```bash
uv run pytest -q tests/factions/test_bastion.py tests/test_activity.py
uv run ruff check src tests
uv run mypy src tests
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npx vitest --run src/domains/battle
```

## Out of scope

- Any change to how Proxima or Galvanize resolve; visuals.

## Result

### Changed files

- `src/core/combat_bombardment.py` — `fixed_roll` now logs `target` as `"own"` / `"enemy"` (the
  battle-view record; it already logged `cancelled` after modifiers). This is the record builder
  named by Step 1, although the orchestrator's scope summary listed only `bastion.py`.
- `src/api/schemas/combat.py` — `BattleLogView.target: str = ""`, `BattleLogView.cancelled: int = 0`.
- `src/api/routers/battle.py` — forwards `target` and `cancelled` from the combat log.
- `frontend/src/api/boardQueries.ts` — `BattleLogEntry.target?: "own" | "enemy" | ""` and
  `cancelled?: number`.
- `frontend/src/domains/battle/useBattleFx.ts` — `proximaOf` reads the engine's `target` and
  `cancelled`; without them (old save) it keeps the label/dice guess. `ProximaVolley.tsx` consumes
  `volley.proxima` unchanged, so the reader is this function, not the component.
- `tests/factions/test_bastion.py` — target assertions; a new hit-doubler test (X-89 ΩΩ) where the
  dice alone would say 0 cancelled but the log says 1.
- `frontend/src/domains/battle/galvanizeProxima.test.tsx` — vitest for the reader (engine facts win
  over the label/dice guess). Note: this file also carries another worker's T-0155 hunks; I only
  added the `proximaOf` test.
- `docs/tickets/T-0156-proxima-roll-facts.md` — status and this Result.

### QA (run in this session)

- `uv run pytest -q tests/factions/test_bastion.py tests/test_activity.py` — 121 passed.
- `uv run ruff check src tests` — no issues.
- `uv run mypy src tests` — no issues.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `cd frontend && npx vitest --run src/domains/battle` — 253 passed, 0 failed.
- Extra: `npx eslint` on the changed frontend files — no issues.

### Skipped

- None of the ticket's QA commands were skipped.

### Open questions

- `combat_bombardment.py` was touched as the record builder; if the orchestrator wants the
  own/enemy marker added only in `bastion.py` instead, say so and I will move it.
- `useBattleFx.ts` / `boardQueries.ts` are the real reader and type for `ProximaVolley.tsx`; they
  were not in the scope summary but are its immediate neighbours.

### Review fixes

- **1 (medium):** `proximaOf` now treats only `target === "own"` / `target === "enemy"` as an
  engine fact. An old save's player id (e.g. `"p1"`) is truthy but falls back to the label guess.
  `BattleLogEntry.target` is typed `string` to reflect that. Vitest covers `target: "p1"` on both
  rolls.
- **2 (low):** `BattleLogView.cancelled` is `int | None = None`; the router passes `None` when the
  core log has no `cancelled` key, so the JSON carries `cancelled: null` and the dice fallback stays
  reachable. `BattleLogEntry.cancelled?: number | null`; the old-save vitest also passes
  `cancelled: null`.
- **4 (low):** `test_flows_bastion.test_proxima_at_the_start_of_a_ground_combat_round` now asserts
  via `flow.battle()["log"]` that the two Proxima entries carry `target` `["enemy", "own"]` and a
  `cancelled` key (`null` with no galvanized unit).
- **3 (note only, visual, out of scope):** with X-89, `cancelled` counts against doubled hits while
  `ProximaVolley` draws one ward per hitting die, so a cancelled count greater than the dice cannot
  be expressed. Left as a note for a future visual ticket.

Review-fix QA: `uv run pytest -q tests/factions/test_bastion.py tests/test_activity.py
tests/factions/test_flows_bastion.py` — 131 passed; `ruff`/`mypy` clean;
`npx tsc --noEmit -p tsconfig.app.json` clean; `npx vitest --run src/domains/battle` — 254 passed.


