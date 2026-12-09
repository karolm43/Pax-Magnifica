---
id: T-0288
title: A Sling Relay production paid with commodities as trade goods can always be finished (fuzz seed 16 stall)
status: open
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
