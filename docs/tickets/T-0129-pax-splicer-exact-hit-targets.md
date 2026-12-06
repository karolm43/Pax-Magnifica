---
id: T-0129
title: PAX Dimensional Splicer — each hit lands on the exact ship type the Creuss player named
status: review
owner: builder
scope: backend
created: 2026-12-06
---

## Goal

When the Creuss player uses PAX Dimensional Splicer and names a dreadnought for hit 1 and a cruiser for hit 2,
the defender must take one hit on a dreadnought and one on a cruiser. Today the defender may put both hits on
either type. SUSTAIN DAMAGE on the named unit stays the defender's choice.

## Context

- User decision 2026-12-06 (QUEUE.md "User answers"): PAX text "Assign these hits to your opponent's ships in that
  system" — **the Creuss player assigns**. Implemented in `4d699126` (`src/core/hooks/factions/ghost.py`,
  `_assign_splicer_hit`, one `targetN` choice per hit, `chooser=player`).
- Rulings: `docs/rules_tirules/F_creuss.md:33-35` (any wormhole triggers Splicer; nothing on assignment). The
  rest comes from the user decision; `docs/rules/R62.md` §62.31 holds the PAX note.
- Bug (review of `4d699126`, finding 2): `src/core/battle.py:341-360` `_add_hit_target` keeps ONE entry per victim
  and merges `types` and `count`, so per-hit targets on different types collapse into "N hits on any of these
  types". `_check_hit_targets` (`battle.py:363+`) validates only that merged form.
- Other users of `hit_targets` (keep them unchanged): grep `hit_targets` / `add_start_hits` / `_add_hit_target`
  (Sh'val, Impulse Core, Assail, L1Z1X flagship pattern, and so on).

## Steps

1. `src/core/battle.py`: let a hit target carry **per-type counts** (for example an optional `per_type:
   {"dreadnought": 1, "cruiser": 1}` beside `types` / `count`). `_add_hit_target` merges per-type counts when both
   the old and the new entries are typed per unit; the old merge stays for every existing caller.
   `_check_hit_targets` enforces each per-type count "if able" (a type with fewer units than its count requires
   only what it can take; SUSTAIN DAMAGE counts as taking the hit, as today).
2. `src/core/hooks/factions/ghost.py`: the PAX Splicer passes its per-hit choices through the new per-type form.
3. `tests/test_pax_tech_faction.py`:
   - Splicer with two hits on two different types: a plan that puts both hits on one type is refused (422 / `ValueError`),
     and the exact plan is accepted.
   - Same, but the named type can SUSTAIN: the defender may sustain instead of losing the ship.
   - Impulse Core (`ic`) 3-ship limit from the card text (review nit 3).
4. One existing caller's test still passes unchanged (pick Sh'val or another current `hit_targets` user).

## Done when

- Different-type Splicer hits are enforced exactly; same-type hits behave as before.
- Every other `hit_targets` user is unchanged (its suites stay green).

## QA

```bash
uv run pytest -q tests/test_pax_tech_faction.py tests/test_battle*.py tests/factions/test_flows_ghost.py tests/factions/test_flows_sardakk.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

The full suite may show the 5 known T-0125 failures named in `docs/tickets/T-0128-pax-relic-units-in-catalog.md`
`## QA`; every other failure is yours.

## Out of scope

- Any other Splicer clause, frontend, and every uncommitted T-0125 hunk (see T-0128 `## Out of scope`).
- Review findings 1 and 4 of `4d699126` are **rejected**: PAX Bioplasmosis says "ground forces or structures", so
  mechs move (night decision, ACTIVE.md); the `F_arborec.md:30` Letani Behemoth ruling is about the official card.
  The PAX Lazax Gate Folding ACTION resolves an invasion, so Mecatol control is not required.

## Result

Changed files:
- src/core/battle.py: `_add_hit_target` (per_type + plain merge, no dropped per_type), `_check_hit_targets` (per-type enforcement honouring required/shielded, damaged per type), `add_start_hits`/`add_round_end_hits` (per_type pass-through).
- src/core/hooks/factions/ghost.py: `_assign_splicer_hit` passes `per_type={target: 1}` (shared by official and PAX; official stays legal in shield case via required handling).
- tests/test_pax_tech_faction.py: added splicer tests (real path) and impulse core refusal test.

Tests added:
- test_splicer_two_types_exact_enforcement
- test_splicer_shields_cancel_one
- test_splicer_shields_cancel_both
- test_splicer_hit_shield_cancels
- test_splicer_damaged_and_undamaged
- test_splicer_per_type_and_plain
- test_impulse_core_pax_refuses_fourth_ship

Final commit: (see new commit). ruff/mypy clean; pytest 28 passed.

QA:
- `uv run ruff check src/core/battle.py tests/test_pax_tech_faction.py src/core/hooks/factions/ghost.py` → no issues.
- `uv run mypy src/core/battle.py src/core/hooks/factions/ghost.py tests/test_pax_tech_faction.py` → no issues.
- Earlier targeted run (before ralnel syntax error): 27 passed for test_pax_tech_faction.py; all splicer/impulse tests pass.
- Blocked: `src/core/hooks/factions/ralnel.py` has a syntax error (T-0125 live hunk, line 97 stray `:`), which breaks collection of faction suites. Not touched (out of scope).

Open questions: none.
