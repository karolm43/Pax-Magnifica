---
id: T-0190
title: PAX fuzzer findings - Economic Equality cap, AFB deadlock, Checks and Balances VP source
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Three faults the PAX fuzzer found (T-0184) are gone: after Economic Equality "For" no player keeps more
commodities than the pinned value; a combat no longer freezes in the Anti-Fighter Barrage step; Checks and
Balances "Against" keeps a record of where the kept victory points came from.

## Context

- Evidence and analysis: `docs/tickets/T-0184-fuzzer-pax-content-set.md` "### Found problems" items 1, 2, 4
  (seeds, `fuzz_reports/pax/**/fuzz_*_seed*.json`, first `file:line`). Item 3 (Covert Legislation) is NOT here:
  it belongs to the "nothing manual" block (handoff).
- 1: `src/core/hooks/agendas_pax.py:306` `equality_for` never calls `economy.cap_commodities`
  (`src/core/economy.py:219-226`). Rule source: find the tirules ruling that a player returns commodities above a
  lowered commodity value (e.g. `docs/rules_tirules/C_relics.md#Dynamis Core`, `R_commodities.md`); cite it in the
  test. No source ⇒ `blocked`.
- 2: `src/engine/legal_tactical.py:1088` `_seat_with_afb_choice` treats a seat that already stored its AFB
  extra-dice pick as still choosing and withholds the other side's `BattleAfb` (bot generator; reachable via
  Plasma Scoring `technologies_pax.py:1606`). Check whether an official game can reach the same state (any AFB
  extra-dice source) and say so in `## Result`.
- 4: `src/core/hooks/agendas_pax_3.py:378` → `objectives.clear_public_scores` (`src/core/objectives.py:380-390`)
  deletes `objectives.scored` while the VP stay, without a `point_sources` row; mirror the Custodians-token ledger
  so VP provenance stays complete.
- **Precondition:** the five pending PAX tickets (T-0116, T-0119, T-0126, T-0130, T-0176) are committed - these
  files carry their hunks.

## Steps

1. Economic Equality "For": cap through the central `economy.cap_commodities`; test with sheet value 4.
2. AFB: a seat that already picked is not "still choosing"; regression test from the stalled seed state
   (`BotTable.inject` or a minimal state) - both sides get a legal action.
3. Checks and Balances "Against": cleared public scores keep a VP source entry; test that recomputed VP equals
   `victory_points`.
4. Replay the failing seeds: `uv run python -m tests.engine.fuzz --content pax --replay <seed> --scenario <s>` for
   mixed 9, 11, 16, 39, 42 and combat 14 - all OK; add them to `tests/engine/fuzz_seeds.json` with
   `"content": "pax"`.

## Done when

- The six seeds replay OK; new tests green; Activity feed covers any new visible effect.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_0.py tests/test_objectives.py tests/engine/test_fuzz_games.py tests/test_activity.py
uv run ruff check src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_3.py src/core/objectives.py src/engine/legal_tactical.py
uv run mypy src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_3.py src/core/objectives.py src/engine/legal_tactical.py
```

## Out of scope

- Covert Legislation (item 3), `frontend/**`, `docs/rules_pax/**`.
