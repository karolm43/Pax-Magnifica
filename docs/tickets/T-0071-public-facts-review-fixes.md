---
id: T-0071
title: The animation facts of the engine say exactly what happened (review fixes before the commit)
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

The facts the engine writes for animations and the Activity feed match the board: a ship lost in a gravity rift is
not drawn as arrived, one use of an ability is one feed line, two placements are two distinguishable lines.

## Context

- `reviewer` on the whole uncommitted `src/core` diff of the UI block (T-0054..T-0064), 2026-12-05: no blockers,
  findings below. Contract: `docs/rules/R64.md` 64.4-64.5 ("the ships that really arrived; a gravity-rift loss never
  arrived", R64.md:63).
- Decisions of the orchestrator are in the steps.

## Steps

1. `src/core/hooks/factions/l1z1x.py:534-544` — `hero_ships` is built from the planned moves before `apply_moves`
   rolls the gravity rift (`direct_move.py:130-137`). Count only the ships that really arrived, the same way as
   Argent (before/after diff), so both heroes agree. Test with a rift loss.
2. `src/core/hooks/factions/nekro.py:329-332, 353-355` — the Z-token and assimilate branches of
   `apply_gain` write notes under `breakthroughs:...` / `technologies:...`, so `_run_visible`
   (`triggers.py:284-291`) still appends the generic `abilities:singularity` note: two `ability_used` facts for one
   use. Write them under the hook's `covers` id (`abilities:{SINGULARITY}`) with the tech / Z detail. Test: one use =
   one fact in each branch.
3. `src/core/hooks/factions/argent.py:572-585` — the destination diff is not safe for chained moves (A->B and B->C in
   one use). Compute arrivals from the moves actually applied minus rift losses, not a net diff. Test with a chain.
4. `src/core/hooks/factions/titans.py:452-457` — Awaken on two sleepers gives two identical feed lines. Keep one note
   per planet (the marks need it) but name the planet in each detail so the lines differ. Test.
5. `src/core/activity.py:694` — emit `hero_ships` facts sorted, like `hero_units` (`:687`).
6. `src/core/ability_notes.py:15-18` — docstring: `units` also covers the ships that rolled (Ambush, Devotion);
   `lost` = destroyed or captured pieces; absent = old save, `{}` = nothing.
7. `docs/rules/R64.md` 64.5 (around lines 104-119) — one sentence: Pillage's `position` is the victim's home
   system (a recorded decision of T-0054/T-0064), the exception to "the system where the effect happens".
8. `src/core/hooks/factions/xxcha.py:265-266` — the comment: the discarded agenda is public; not naming it is a
   presentation choice, not a secrecy requirement.

## Done when

- Tests of steps 1-4 are green and fail without the fix; QA green.

## QA

```bash
uv run pytest -q tests/factions/test_l1z1x.py tests/factions/test_nekro.py tests/factions/test_argent.py tests/factions/test_titans.py tests/test_activity.py tests/test_triggers.py tests/test_tickets.py
uv run pytest -q tests/factions/test_flows_l1z1x.py tests/factions/test_flows_nekro.py tests/factions/test_flows_argent.py tests/factions/test_flows_titans.py
uv run ruff check <changed files>
uv run mypy <changed files>
```

## Out of scope

- Frontend, drawings, other factions, new fields. Do not use `pytest -n auto` (a performance measurement may run on
  this machine).

## Result

Changed files:
- `src/core/hooks/factions/l1z1x.py` — `hero_ships` from the destination before/after diff (flagship first), so a
  gravity-rift loss is not drawn as arrived.
- `src/core/hooks/factions/argent.py` — arrivals = applied moves minus rift losses, computed with the ships that
  left each destination (`now - before + moved_out`), so a chained A->B, B->C move reports both arrivals.
- `src/core/hooks/factions/nekro.py` — the Z-token and assimilate branches write their note under
  `abilities:technological_singularity` (the hook's `covers`) with the tech / Z detail.
- `src/core/hooks/factions/titans.py` — Awaken note detail names the planet (`replaced 1 sleeper token on <name>`),
  keeping one note per planet.
- `src/core/activity.py` — `hero_ship` facts emitted sorted by base type, like `hero_planet`.
- `src/core/ability_notes.py` — docstring: `units` also covers the ships that rolled (Ambush, Devotion); `lost` =
  destroyed or captured pieces; absent = old save, `{}` = nothing.
- `src/core/hooks/factions/xxcha.py` — comment: the discarded agenda is public; not naming it is presentation.
- `docs/rules/R64.md` 64.5 — one sentence: Pillage's `position` is the victim's home system (decision T-0054/T-0064).
- `tests/factions/test_l1z1x.py`, `test_argent.py`, `test_titans.py`, `test_nekro.py`, `tests/test_activity.py` — new /
  extended regression tests for steps 1-5. Each was verified to FAIL with the old code restored and PASS with the fix
  (all five: 1 failed each in a scratch revert).

QA (all run in this session):
- `uv run pytest -q tests/factions/test_l1z1x.py tests/factions/test_nekro.py tests/factions/test_argent.py tests/factions/test_titans.py tests/test_activity.py tests/test_triggers.py tests/test_tickets.py` — 279 passed.
- `uv run pytest -q tests/factions/test_flows_l1z1x.py tests/factions/test_flows_nekro.py tests/factions/test_flows_argent.py tests/factions/test_flows_titans.py` — 26 passed.
- Combined rerun after the ruff fix: 305 passed.
- `uv run ruff check <changed .py files>` — no issues (first run B007 in argent, fixed).
- `uv run mypy <changed .py files>` — no issues.

Note: through `triggers.accept_offer` the Singularity hook is `optional=True`, so the generic `_run_visible` note was
not actually appended on the accept path in this tree; the old branches produced one fact under the wrong component
(`technologies:vax` / `breakthroughs:nekrobt`), leaving the signature without its own fact. The regression test pins
both properties (one fact, under `abilities:technological_singularity`), which fails on the old code.

