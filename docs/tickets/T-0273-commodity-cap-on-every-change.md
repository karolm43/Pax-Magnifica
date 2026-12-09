---
id: T-0273
title: Commodities never exceed the commodity value - excess returns whenever the value drops
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

A player never holds more commodities than their current commodity value. Whenever the value drops - a law
repealed, Dynamis Core lost, a station changing hands, or a law blanked for one turn by Law's Order - the excess
returns to the supply at once and does not come back when the value rises again. Today the cap runs at only
three call sites, so 3 of 96 PAX fuzz games reached an illegal state (`p5.commodities 5 > value 3`).

## Context

- User decision 2026-12-09: the excess returns on every drop, including a temporary blank (Law's Order); it is
  not restored afterwards.
- Rulings (checked by `rulings` 2026-12-09): `docs/rules_tirules/R_commodities.md:11` (value = the maximum a
  player can have), `:12` (replenish up to the value); `docs/rules_pax/C_agendas.md:222` (Economic Equality: a
  player above the value returns the excess); `docs/rules_pax/C_relics.md:32,34` (Dynamis Core lost/purged).
  `C_agendas/economic-equality/3` has no test and no status.
- Finding: `docs/audit/2026-12-09/FUZZ_PAX.md` Findings 1 (seeds 16/mixed, 60/agenda, 78/random; replays there).
  Seeds 60/78: Law's Order blanks the Economic Equality law (`assets/data/abilities/other.json:106-111`,
  `src/core/rules_hooks.py:1893-1894`). Seed 16: the extra commodity enters after the cap at
  `agendas_pax.py:432` ran - trace it step by step before choosing the fix; the suspected uncapped write is
  `src/core/economy.py:135` (`refund_spent`).
- Code: `src/core/economy.py:226-229` `cap_commodities`, called only from `control.py:287`,
  `hooks/agendas_pax.py:432`, `hooks/relics_passive.py:331`; replenish `economy.py:269`.
- Central point (RULES 43.1a): commodities have one write path. The fix is one central rule, not more call
  sites: every commodity write goes through the capped function, and the value is re-checked after any state
  change that can lower it (find the existing post-action settle step, e.g. where invariants/elimination settle,
  and cap there for all players).
- Starts after T-0271 (both touch `src/core/hooks/agendas_pax.py`).

## Steps

1. Trace seed 16 and write the cause into `## Result`.
2. `src/core/economy.py` - all commodity gains/refunds go through the capped path; one "settle commodities for
   every player" function that returns the excess.
3. Call that settle from the single central place that runs after every state change (or after law
   blank/unblank, law repeal, relic loss and control change if no such place exists - name it in `## Result`).
4. Activity feed: returned commodities are visible (`core/activity.py`, `describeActivity.tsx`,
   `tests/test_activity.py`).
5. Tests: `@ruling("C_agendas/economic-equality/3")` if the ID exists in the PAX contract (otherwise cite it in
   the docstring and say so); Law's Order blank -> excess returned and not restored at end of turn; refund above
   value -> capped.
6. Re-run the three replays.

## Done when

- The three replays no longer break the commodity invariant.
- No commodity write bypasses the cap (grep proof in `## Result`).
- Fuzz corpus: NOT run by the builder (user decision 2026-12-09: parallel corpus runs starve each other). The orchestrator runs it once per batch before commit.

## QA

```bash
uv run pytest -q tests/test_economy.py tests/test_pax_agendas_0.py tests/test_pax_agendas_4.py tests/test_activity.py tests/rulings_general/test_rulings_agendas.py
uv run ruff check src/core tests
uv run mypy src/core/economy.py src/core/hooks/agendas_pax.py src/core/activity.py
```

If a named test file does not exist, use the one that covers the module and say so in `## Result`.

## Out of scope

- The guard gap "PAX rulings are never scanned by `tests/rulings.py`" (separate ticket).
- Command tokens (T-0271), triggers (T-0268), engine planners. Trailer files of the parallel session.

## Result

### Changed files

- `src/core/economy.py` — `_add_capped` (the ONE capped commodity add), `refund_spent` now goes
  through it, `gain_commodities` reuses it, new `settle_commodities(state)` caps every player.
- `src/core/step_settle.py` — `economy.settle_commodities(after)` at the end of `_apply_rules`
  (the post-step rule path reached by every non-exempt commit; also after `_auto_advance`).
- `tests/test_economy.py` — settle-for-every-player and refund-cap tests.
- `tests/test_pax_agendas_0.py` — `@pax_ruling("C_agendas/economic-equality/2")` on the existing
  excess-return test; new Law's Order blank/un-blank test marked
  `@pax_ruling("C_agendas/economic-equality/3")`.
- `tests/test_activity.py` — returned commodities reach the feed (`economy.settle_commodities` in
  the before/after diff).
- `tests/test_transaction.py` — the hand-built fixture now sets `commodity_value` (the settle
  returned its illegal `commodities=2` with value 0 at commit); the cap was NOT weakened.
- `tests/pax_rulings_status.json` — dropped the `economic-equality/2` and `/3` `todo` entries now
  cited by tests (guard `test_pax_ruling_coverage.py` still green).
- `frontend/**` untouched: `describeActivity.tsx` already renders the `commodities` fact and its
  delta, so the returned excess shows as a negative commodities fact. No new fact type was needed;
  the feed is diff-based and cannot name a cause without a new state trace.

### Seed 16 trace (step 1)

The pre-state has `decks.agenda_laws["economic_equality"] = "for"` AND
`active_effects = abilities:laws_order {laws_blank: True, by: p3}`. The pin would give every
player value 3, but Law's Order blanks it, so `economy.commodity_value` reads Hacan p5's sheet
value 6. The last actions include `p5 faction_component_play hacanagent target=self` (Carth of
Golden Sands: +2 commodities, `core/hooks/factions/hacan.py:369`) — legal at value 6: p5 went
3 → 5. The failing commit was `attempt: p2 turn_end`: `triggers.fire(TURN, END)` expired the
`Duration.TURN` blank effect, the law came back, the value fell 6 → 3 with 5 held, and nothing
capped it. Seeds 60/78 are the mirror case: the blank ACTIVATES in the failing step (value
3 → raw 2 for p1/p2 while they hold 3). The suspected `refund_spent` write
(`economy.py:135`) was a real uncapped path but not seed 16's route (Hacan agent + gain/replenish
are capped); it is fixed anyway.

### Central place (steps 2-4)

`step_settle._apply_rules` is the existing post-step rule path (`state_service._draft` →
`step_settle.settle_step` for every commit, the same path the bot uses, RULES.md 65.1). The cap
runs there for all players, after control/destruction/elite settles, so every Law's Order
blank/unblank, law repeal, Dynamis Core loss and station change is covered by one call.

Grep proof — every `Commodities` write in `src/`:

```
rg -n "\.commodities\s*(\+=|-=|=)" src
src/core/economy.py:230  player.commodities = min(...)         # cap
src/core/economy.py:259  .commodities += gained                # _add_capped (capped)
src/core/economy.py:293  player.commodities = max(...)         # replenish (never above value)
src/core/economy.py:313  player.commodities -= amount          # spend (decrease)
src/core/transaction.py:91  self.commodities == 0              # comparison, not a write
```

### QA

- `uv run pytest -q tests/test_economy.py tests/test_pax_agendas_0.py tests/test_pax_agendas_4.py tests/test_activity.py tests/rulings_general/test_rulings_agendas.py tests/test_transaction.py`
  → **302 passed**.
- `uv run ruff check src/core tests` → **All checks passed!**
- `uv run mypy src/core/economy.py src/core/hooks/agendas_pax.py src/core/activity.py` →
  **Success: no issues found in 3 source files.**
- Extra: `uv run mypy src/core/step_settle.py tests/test_economy.py tests/test_pax_agendas_0.py tests/test_activity.py tests/test_transaction.py`
  → success; `tests/test_central_points.py` + `tests/test_pax_ruling_coverage.py` → 10 passed.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` → **9442 passed, 112 skipped
  in 274.30s**, no failures (includes the parallel T-0276 changes in progress in this tree).

### Replays (step 6)

`uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/<bundle> --out fuzz_reports/replay_pax`

- `fuzz_agenda_seed60.json` → **OK, 1909 steps, 0 failed** (~858 s).
- `fuzz_random_seed78.json` → **OK, 1671 steps, 0 failed** (~889 s).
- `fuzz_mixed_seed16.json` → **no commodity invariant failure** (ran 1540 steps; the old failure
  was at 736). It now stalls at round 8 with `p3 (keleresa) produce: producing units` — a later,
  different stall reached only because the state diverges after the fixed blank; not a commodity
  breach. Flagged for the orchestrator as a separate finding.

### Anti-vacuity

All edits were reverted and restored with the edit tool in my own files only.

1. `test_laws_order_blank_returns_the_excess_and_it_is_not_restored` — with
   `economy.settle_commodities(after)` disabled: `tests/test_pax_agendas_0.py:705
   assert 3 == 2` (FAILED). Restored: 1 passed.
2. `test_refund_never_exceeds_the_current_commodity_value` — with `refund_spent` writing
   `.commodities +=` again: `tests/test_economy.py:108 assert 3 == 2` (FAILED). Restored: passed.
3. `test_settle_commodities_returns_every_players_excess` — with the loop in
   `settle_commodities` disabled: `tests/test_economy.py:94 assert 5 == 3` (FAILED). Restored:
   passed.
4. `test_commodities_returned_by_the_value_cap_in_feed` — with `settle_commodities` disabled:
   `tests/test_activity.py:558 assert 3 == 2` (FAILED). Restored: passed.

### Skipped / open

- Fuzz corpus: not run by the builder, per `Done when` and the user decision 2026-12-09.
- `tests/engine/`: not touched.
- Open: seed 16's later production stall (above). No rules/source gaps found; no `status: blocked`.


### Review (orchestrator)

reviewer: VERDICT APPROVE, NITs only (not fixed): `replenish_commodities` keeps its own `max` cap instead of `_add_capped`; the settle sees the value only at the end of a step (a drop and rise inside one step returns nothing - no real path found); `docs/rules/R51.md:154-156` / `R46.md:13` do not yet state the 2026-12-09 decision; the `test_transaction.py` fixture comment overstates its reason; fuzz seed 16 stalls on a production step at round 8 (separate finding, needs a ticket). The `step_settle.py` hunk is inside T-0276's `_apply_rules` extraction and is committed with T-0276.
