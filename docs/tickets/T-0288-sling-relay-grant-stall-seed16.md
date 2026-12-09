---
id: T-0288
title: A Sling Relay production paid with commodities as trade goods can always be finished (fuzz seed 16 stall)
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

A player who uses Sling Relay is never stuck in its production window. If the engine offered the system
because the ship was affordable (including commodities spent as trade goods), the same production can then be
paid and finished, by a human in the window and by a bot. Today PAX fuzz `mixed` seed 16 stalls in round 8:
Keleres p3 uses Sling Relay with `commodities_as_trade_goods: yes`, the mandatory 1-ship grant opens, and no
legal answer finishes it.

## Context

- Ruling: `docs/rules_tirules/C_technology.md:32` - "Sling Relay cannot be used without producing a unit."
  Rules summary: `docs/rules/R57.md:7` (only a system where a ship can REALLY be produced is offered; T-0014:
  the grant is mandatory, so an unanswerable one would end the game) and `:11` (free grants). PAX variant:
  `docs/rules/R57.md:30`, `docs/rules_pax/C_technology.md:200`.
- Finding: T-0273 `## Result` "Replays" + reviewer NIT; replay bundle `fuzz_reports/replay_pax/fuzz_mixed_seed16.json`
  (git-ignored, present locally). Stall: `waiting: phase ACTION, round 8; p3 (keleresa) produce: producing units`.
  State at the stall: `production_grant = {player_id: p3, position: 308, units: 1, source: Sling Relay, free: True,
  ships_only: True, mandatory: True}`; p3 has `trade_goods 0`, `commodities 1`, `sr` exhausted; system 308 holds
  p3's space dock on `cealdri` and 1 destroyer. Last actions: `offer_accept of202 {pay: commodity}`, then
  `component_action sr {commodities_as_trade_goods: yes, system: 308}`.
- Hypothesis to confirm or reject (do not fix before tracing): `sling_relay_inputs` / `sling_relay`
  (`src/core/hooks/technologies_actions.py:104-152`) call `production.producible_ships` inside the
  `spend_scope.commodities_as_trade_goods` opt-in (Keleres/Xander PERMIT, `src/core/spend_scope.py:42`,
  `src/core/economy.py:141-175`), so the commodity counts as a trade good. The grant's production
  (`POST /tactical/produce`, `src/api/routers/tactical.py:271-273`) only counts it when the request opts in
  again; the bot's grant answers (`src/engine/legal.py:200-203`, `src/engine/legal_tactical.py:1006`,
  `src/engine/actions_tactical.py:96,341`) may never set `commodities_as_trade_goods`, so the bot has no
  affordable order and cannot skip (mandatory).
- Central point (RULES 43.1a): payment. The fix lives in ONE place - either the legal generator offers the
  opt-in whenever the affordability check needed it, or the grant remembers the opt-in chosen at activation.
  Pick the one that also holds for a human in the production window, name it in `## Result`.
- Existing tests to extend: `tests/engine/test_legal_windows.py:542-590` (mandatory Sling Relay grant
  answerable), `tests/rulings_general/test_rulings_economy.py:782-810`, `tests/test_technologies_actions.py:65`,
  PAX `tests/test_pax_tech_generic_b.py:364-420`.
- Guards: `tests/engine/test_legal_choices.py` (every legal choice accepted by core).

## Steps

1. Replay seed 16 to the stall step and write the exact cause into `## Result` (which check said "affordable",
   which answer the bot then lacked):
   `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_mixed_seed16.json --out fuzz_reports/replay_pax`.
2. Fix it in the one place chosen per `## Context` (`src/engine/legal.py` / `src/engine/legal_tactical.py`, or
   `src/core/hooks/technologies_actions.py` + `src/core/hooks/technologies_pax.py` if the grant must carry the
   opt-in). The same rule covers the PAX Sling Relay (`technologies_pax.py:1290-1325`).
3. `tests/engine/test_legal_windows.py` - a grant opened with commodities as trade goods: the legal generator
   returns a production answer that core accepts and that closes the grant.
4. If core changed: `tests/rulings_general/test_rulings_economy.py` - the same affordability holds from
   activation to payment for a human request.
5. Re-run the replay; it must pass round 8 (record the step count or the next, different finding).

## Done when

- The seed 16 replay no longer stalls on the Sling Relay grant.
- A Sling Relay activation that is legal only thanks to commodities as trade goods can always be paid in the
  grant window (bot and human paths); tests cover both.
- `tests/engine/test_legal_choices.py` stays green.

## QA

```bash
uv run pytest -q tests/engine/test_legal_windows.py tests/engine/test_legal_choices.py tests/rulings_general/test_rulings_economy.py tests/test_technologies_actions.py tests/test_pax_tech_generic_b.py
uv run ruff check src/core src/engine tests
uv run mypy src/engine/legal.py src/engine/legal_tactical.py src/core/hooks/technologies_actions.py src/core/hooks/technologies_pax.py
```

## Out of scope

- The fuzz corpus (orchestrator runs it once per batch). Other grants (Integrated Economy, Freelancers) unless
  the trace shows the same cause - then list them in `## Result`, do not fix them here.
- Frontend production window.

## Result

### Cause (traced, not guessed)

Replaying `fuzz_reports/pax/fuzz_mixed_seed16.json` on today's HEAD passes seed 16 (`1563` steps, round 9,
`0 failed`); the stored stall bundle `fuzz_reports/replay_pax/fuzz_mixed_seed16.json` was written at 15:55,
before T-0273 (commodity cap, 16:56) and T-0276 (automatic phase advance, 17:41), so the whole-game replay no
longer reaches that state. The stall itself is still fully reproducible one step at a time from the bundle's
`state`, which is what step 1 asked for:

- The state has `production_grant = {p3, position 308, units 1, source Sling Relay, free, ships_only,
  mandatory}`, `p3` = keleresa with `trade_goods 0`, `commodities 1`; every planet that has resources is
  exhausted (`ylirk` and `cealdri` are 0-resource), so `production.available_budget` = 0.
- Which check said "affordable": `sling_relay_pax` (and the official `sling_relay`) is registered through
  `rules_hooks.register_effect`/`register_effect_inputs`, which wrap it in `spend_forms.wrap_effect` /
  `wrap_inputs` (`src/core/rules_hooks.py:893,898,912,917`). `spend_forms.build` (`src/core/spend_forms.py:69-82`)
  saw the strict form empty and the `potential()` form offering the dock system, marked the toggle `required`,
  and `wrap_effect` ran the effect inside `spend_scope.commodities_as_trade_goods` - so
  `production.producible_ships` -> `validate_production` -> `available_budget` counted p3's commodity as a
  trade good (Keleres Xander permit, `economy.commodity_lender`) and opened the grant. Verified: with the
  registry bound, `component_action.play_component_action(..., {"commodities_as_trade_goods": "yes",
  "system": "308"})` sets the grant on the stored state.
- Which answer the bot then lacked: the grant window goes to `legal.py:198-206` -> `lt.production_orders`,
  whose `_production_allowed` called `production.validate_production` **outside** the scope, so
  `economy.spendable_trade_goods` was 0 and every order was rejected; it also built `TacticalProduce`
  without `commodities_as_trade_goods` (the action and `actions_tactical._produce` already support it).
  Traced on the stored state: `production_orders` returned `[]`; `legal_actions` returned 0 candidates; the
  grant is mandatory, so `legal.py` offers no `production_skip` -> no legal answer (the stall).

### Fix (one central place)

`src/engine/legal_tactical.py` - `production_orders`: when a **mandatory** grant has no plain answer, the
generator retries the same orders inside `spend_scope.commodities_as_trade_goods(pid)` and emits the answers
with `commodities_as_trade_goods=True`; `_production_allowed`/`_explicit_spend` validate under that same
scope. Named central point: `spend_scope.commodities_as_trade_goods` (RULES 43.1a **payment**) - the opt-in
the ACTION's own wrapped form used is the opt-in the grant window now offers; no second affordability rule,
no hardcoded numbers, no faction check. The human path needs no engine change: the production overlay's
`CommoditiesSwitch` sends `request.spend.commoditiesAsTradeGoods` to `POST /tactical/produce`, which already
wraps `production.produce` in the same scope (`src/api/routers/tactical.py:271-274`).

### Changed files

- `src/engine/legal_tactical.py` (fix)
- `tests/engine/test_legal_windows.py` (new test, bot path)
- `tests/rulings_general/test_rulings_economy.py` (new test, activation -> human payment path)
- this ticket

Nothing outside `## Steps` was touched; the parallel builder's changes (QUEUE, handoff, other tickets,
frontend CSS, `tests/factions/test_flow_coverage.py`) were left alone.

### QA (run in this session, real output)

```
uv run pytest -q tests/engine/test_legal_windows.py tests/engine/test_legal_choices.py tests/rulings_general/test_rulings_economy.py tests/test_technologies_actions.py tests/test_pax_tech_generic_b.py
  281 passed in 347.10s (0:05:47)
uv run ruff check src/core src/engine tests
  All checks passed!
uv run mypy src/engine/legal.py src/engine/legal_tactical.py src/core/hooks/technologies_actions.py src/core/hooks/technologies_pax.py tests/engine/test_legal_windows.py tests/rulings_general/test_rulings_economy.py
  Success: no issues found in 6 source files
```

Skipped: none. No core hook file changed (`technologies_actions.py` / `technologies_pax.py` untouched); the
only core action was reading the existing wrapped-form registration.

### Anti-vacuity

Test: `tests/engine/test_legal_windows.py::test_a_mandatory_grant_payable_only_with_commodities_stays_answerable`.

- Without the fix (`if False and not result and grant is not None and grant.mandatory:` - the retry block
  disabled in my own file, restored right after):
  `FAILED ... assert produces` at `tests/engine/test_legal_windows.py:623`
  (`E assert []`), i.e. the mandatory grant has 0 legal answers again.
- Restored: `1 passed, 44 deselected in 1.26s`.
- The one-step trace on the stored stall state agrees: `production_orders` 0 candidates before, 2 after
  (`tactical_produce` destroyer with `commodities_as_trade_goods: True`, both accepted and closing the grant).
- `test_sling_relay_activation_and_its_production_share_the_commodity_opt_in` guards the pre-existing human
  path (activation form `required` toggle -> `production.produce` pays the commodity inside the scope); it is
  green with the fix and does not depend on it - recorded as a guard, not as this fix's proof.

### Replay

`uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_mixed_seed16.json --out fuzz_reports/replay_pax`
-> `OK seed=16 mixed players=5 round=9 steps=1563 682.4s`, `1 games, 1563 steps, 0 failed` (passes round 8).
This single replay was the only fuzz run; no corpus, no other seeds. The stored 15:55 stall bundle stays as
the one-step repro above (it is stale against HEAD, so it no longer replays the same game).

### Open questions

- None. Same cause, not fixed here (out of scope): a **non**-grant tactical PRODUCTION also never tries the
  commodities opt-in, but there the bot can close with `production_skip`, so it does not stall; mention only.

