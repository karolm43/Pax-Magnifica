---
id: T-0486
title: A saved offer keeps its own component after a code update (stable hook identity)
status: open
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

A save made on older code and loaded on newer code shows every pending offer, held play and queued play with its
own component name, text and confirm button. Today the offer for The Stillness of Stars can show up framed as
"Riftmeld", and Viscount Unlenn / Subatomic Splicer / 4X41D offers show a neighbour's confirm label ("Gain trade
goods", "Place an inactive breach", "Ionian Fuel Refinery"), because the save stores only the hook's position in
the registry.

## Context

- Findings: S1 in `docs/audit/2026-12-13/WINDOWS_VERIFY.md` (shot
  `pax/heldPlay-pendingWindow-REACTION-reactionPause-economy.commodities_replenished.wh-632bd3bb__pax-cards-seed5__1366.png`)
  and its "Not verified" confirm-label leads. T-0441 could not reproduce Riftmeld on fresh code - consistent with
  this cause (the pax/official sweep saves were dumped on older code).
- Root cause: `PendingOffer.hook_seq: int` (`src/core/game_state.py:187`; a second model at `:1673`), set at
  `src/core/triggers.py:322`, assigned as `len(_REGISTRY)` at import (`src/core/rules_hooks.py:797-798`) and
  resolved by a first-match scan (`:1242-1245`). Adding/removing any hook earlier in import order shifts every
  later seq by one. Cabal: seq N = `abilities:riftmeld` (`src/core/hooks/factions/cabal.py:243-248`), N+1 =
  `leaders:cabalagent` "The Stillness of Stars" (`cabal.py:361-364`).
- Name/label use: `src/core/offers.py:32-42,64-65` (`hook_by_seq` -> `describe_component(registry, hook.covers)`).
- Other examples to use as tests: `src/core/hooks/factions/letnev.py:448-450` (Viscount Unlenn),
  `src/core/hooks/factions/crimson.py:394-396` (Subatomic Splicer), `src/core/hooks/planets_legendary.py:773-792`
  (Ionian Fuel Refinery) / 4X41D (`R60.md:18`).
- Every model storing `hook_seq` must be covered (grep `hook_seq` in `src/`).
- Saves: `saves/` resume after a restart; old saves have no new field and must still load (fallback to seq).

## Steps

1. `src/core/rules_hooks.py` - give every registered hook a stable id that does not depend on import order
   (e.g. `f"{fn.__module__}.{fn.__qualname__}"` plus `covers`; reuse an existing stable name if the registry has
   one). Add `hook_by_id(id)`; unique ids enforced at registration (raise on duplicates).
2. `src/core/game_state.py` - every model with `hook_seq` gets `hook_id: str | None = None`.
3. `src/core/triggers.py` (and any other writer of `hook_seq`) - write `hook_id` too.
4. Resolution (one helper in `rules_hooks.py`, used by `offers.py` and every other `hook_by_seq` reader): prefer
   `hook_id`; fall back to `hook_seq` only when `hook_id` is missing (old saves).
5. `tests/test_rules_hooks.py` - ids are unique and stable; a `PendingOffer` with a valid `hook_id` and a WRONG
   `hook_seq` resolves to the right hook (simulates a shifted registry).
6. `tests/factions/test_cabal.py` - Stillness of Stars offer serialized, its `hook_seq` shifted by one, reloaded:
   the offer payload name is "The Stillness of Stars", not "Riftmeld".

## Done when

- Offers, held plays and queued plays resolve by `hook_id`; old saves still load.
- Tests of steps 5-6 green; `### Anti-vacuity`: the step-6 test fails with step 4 reverted.
- `## Result` lists every model/reader changed (grep evidence).

## QA

```bash
uv run pytest -q tests/test_rules_hooks.py tests/factions/test_cabal.py tests/test_offers.py tests/test_triggers.py tests/test_queued_plays.py tests/test_card_hold.py
uv run pytest -q -n auto --dist worksteal tests/factions
uv run ruff check src/core/rules_hooks.py src/core/game_state.py src/core/triggers.py src/core/offers.py tests/test_rules_hooks.py tests/factions/test_cabal.py
uv run mypy src/core/rules_hooks.py src/core/game_state.py src/core/triggers.py src/core/offers.py tests/test_rules_hooks.py tests/factions/test_cabal.py
```

## Out of scope

- Re-dumping the sweep saves (the next sweep does that); frontend offer rendering; changing any hook's behaviour.
