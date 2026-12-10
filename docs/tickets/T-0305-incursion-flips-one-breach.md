---
id: T-0305
title: Incursion flips one breach per activation
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

When the Crimson Rebellion activates a system with breaches, Incursion offers to flip one breach ("that breach");
with several breaches in the system the player picks which one. Today the form lets them flip all of them.

## Context

- Rules: `docs/rules/R62.md:451` (after T-0300). User decision 2026-12-09: card text wins.
- Card text `assets/data/abilities/te_abilities.json:68` ("...you may flip that breach..."). Rulings
  `docs/rules_tirules/F_rebellion.md:16-17` - only the status-phase removal grants "any or all".
- Code `src/core/hooks/factions/crimson.py`: `_breach_chips` `:247-255`; Incursion inputs `:262-266`
  (`oi.multi("breaches", "Breaches to flip", chips, 1, len(chips))`); effect `:274-285` flips every picked chip.
- Tests: `tests/factions/test_crimson.py`, `tests/factions/test_flows_crimson.py` (the API scenario must keep its
  `@covers`).
- Frontend: a single choice of chips is rendered by the generic offer form - no frontend change expected.

## Steps

1. `src/core/hooks/factions/crimson.py` - Incursion input becomes a single choice among `_breach_chips` (one chip;
   with one breach the form still asks, as it is a "may"); the effect flips that one breach; a value naming more
   than one breach -> `ValueError`.
2. `tests/factions/test_crimson.py` - two breaches in the system: the form offers one pick; flipping one leaves the
   other as it was; a two-breach payload is rejected. Update `tests/factions/test_flows_crimson.py` if it sends a
   list.

## Done when

- Incursion flips exactly one breach per activation; the tests above are green.

## QA

```bash
uv run pytest -q tests/factions/test_crimson.py tests/factions/test_flows_crimson.py tests/factions/test_flow_coverage.py
uv run ruff check src/core/hooks/factions/crimson.py
uv run mypy src/core/hooks/factions/crimson.py
```

## Out of scope

- The status-phase removal (any or all stays); `docs/rules/**` (T-0300).

## Result

Status: review.

### Changed files

- `src/core/hooks/factions/crimson.py` — `incursion_inputs` now returns one
  `oi.choice("breaches", "Breach to flip", chips, always=True)` (map chips, one pick, `always` so a
  single-breach "may" still asks); `incursion_flip` flips exactly one chip and raises
  `ValueError("Choose one breach ...")` for anything that does not name exactly one breach
  (a two-breach list included). The status-phase `remove_breach` / `removal_inputs` are untouched.
- `tests/factions/test_crimson.py` — `test_incursion_flips_the_breach_of_the_activated_system`:
  asserts a `choice` input with `always` for one breach, that two breaches offer
  `["active:0", "inactive:0", "inactive:1"]`, that flipping `active:0` leaves the others
  `(0, 3)`, that a two-breach payload is rejected by the effect directly and cannot come out of
  the form.
- `tests/factions/test_flows_crimson.py` — `test_incursion_flip_and_removal` (`@covers` kept):
  sends the scalar choice value `"inactive:0"` and asserts `kind == "choice"`.
- `docs/tickets/T-0305-incursion-flips-one-breach.md` — this ticket.

### QA

```text
$ uv run pytest -q tests/factions/test_crimson.py tests/factions/test_flows_crimson.py tests/factions/test_flow_coverage.py
61 passed in 9.60s

$ uv run ruff check src/core/hooks/factions/crimson.py
Ruff: No issues found

$ uv run mypy src/core/hooks/factions/crimson.py
mypy: No issues found
```

### Anti-vacuity

1. Reverted **both** hunks (old `oi.multi` input + old multi-flip effect), same tests:
   - `test_crimson.py::test_incursion_flips_the_breach_of_the_activated_system` fails at
     `tests\factions\test_crimson.py:342`:
     `assert inputs[0]["kind"] == "choice" and inputs[0]["always"]` →
     `AssertionError: assert ('multi' == 'choice')`.
   - `test_flows_crimson.py::test_incursion_flip_and_removal` fails at
     `tests\factions\test_flows_crimson.py:68`: `assert offer["inputs"][0]["kind"] == "choice"` →
     `AssertionError: assert 'multi' == 'choice'`.
   - Result: `2 failed in 2.23s`.
2. Restored the `choice` input, kept the old multi-flip effect: the unit test fails at
   `tests\factions\test_crimson.py:360`, `with pytest.raises(ValueError, match="one breach")` →
   `Failed: DID NOT RAISE ValueError` (the old effect flipped both breaches). Result:
   `1 failed in 1.13s`.
3. Restored the effect hunk: `61 passed in 9.60s`.

### Skipped checks

- Frontend QA (`tsc` / `eslint` / `vitest`): no frontend file changed — the generic offer form
  already renders a `choice` as chips with map references.
- `tests/test_activity.py` and the rest of the suite: not in the ticket's QA; the `breach_flipped`
  fact is emitted by `core/activity.py` unchanged and the flow test still sees it.

### Open questions

None.
