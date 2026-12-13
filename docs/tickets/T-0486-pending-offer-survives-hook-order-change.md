---
id: T-0486
title: A saved offer keeps its own component after a code update (stable hook identity)
status: done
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

## Result

Stable hook identity implemented. Every registered hook now gets
`hook_id = "<module>.<qualname>|<point>|<source.kind>:<component_id>|<covers>|<variant>|<extra>"`
(`extra` = the event hook's `where` filter, needed because e.g. Public Execution registers one
function twice for two `where` variants), computed at registration by
`rules_hooks._unique_hook_id`. Duplicate ids for named functions raise `ValueError` at
registration (verified against the real registry: 1164 hooks, 1164 unique ids, none empty);
lambdas / `<locals>` test doubles that reuse a qualname get a `#n` suffix instead.
`Hook.hook_id` defaults to `""` so direct `Hook(...)` constructions in existing tests keep working.
One resolver, `rules_hooks.hook_by_id_or_seq(hook_id, seq)`: prefers `hook_id`, falls back to
`hook_seq` only when `hook_id` is missing (old saves); a present-but-unknown `hook_id` resolves
to `None` rather than to the wrong hook now at that seq. `hook_by_id(id)` added beside `hook_by_seq`.

Models changed (grep `hook_seq` in `src/` - only these two store it; `HeldPlay`/`QueuedPlay`
store stable card/item ids, no `hook_seq`):

- `src/core/game_state.py` - `PendingOffer.hook_id: str | None = None`; `BoostOffer.hook_id: str | None = None`.

Writers changed (grep `PendingOffer(`/`BoostOffer(` in `src/` - all sites):

- `src/core/triggers.py` `_new_offer` - writes `hook_id=hook.hook_id or None`.
- `src/core/cooperative.py` `intercept` (BoostOffer), `_turn_end_previews` (BoostOffer; its
  ephemeral preview id now embeds the hook_id instead of the seq), `request` (PendingOffer from
  boost), `accept` (probe BoostOffer copies `offer.hook_id`).

Readers changed (grep `hook_by_seq` in `src/core/` - after the change the only remaining
`hook_by_seq` call is inside `hook_by_id_or_seq` itself; the `hook_seq == COMPONENT_HOOK`
comparisons remain, they detect component deals, they do not resolve a hook):

- `src/core/offers.py` `offer_view`.
- `src/core/triggers.py` - `restore_offers`, `withdraw_component_offers`, `_offer_has_answer`,
  `_mandatory_lapse_reason`, `_lapsed_component`, `_require_explored_before_control_abilities`,
  `_drop_stale_offers`, `accept_offer`, `_reopen_for_decliners`; plus `offer_new_source`
  already-offered identity now keyed by hook_id (seq fallback for old saves).
- `src/core/cooperative.py` - `_hook_live` (boost), `_set_aside_own_copies`, `accept`.
- `src/core/limits.py` - `_deferred`.
- No `hook_seq`/`hook_by_seq` readers exist in `src/api/` or `src/engine/` (grep: no matches);
  the engine reaches resolution through `offers`/`triggers`, whose monkeypatch-friendly seq
  fallback (`hook_id=None` -> `hook_by_seq`) is preserved.

Tests added:

- `tests/test_rules_hooks.py` - ids unique/non-empty over the whole registry and identical when
  the same hooks register in reverse order; duplicate stable id raises; a `PendingOffer` with a
  valid `hook_id` and a WRONG `hook_seq` (neighbour's) resolves to the right hook; an old-save
  offer (no `hook_id` field) falls back to seq; an unknown `hook_id` resolves to `None`.
- `tests/factions/test_cabal.py` - `test_agent_offer_survives_hook_seq_shift`: The Stillness of
  Stars offer serialized via `model_dump`, `hook_seq` shifted by one onto the neighbouring hook,
  reloaded via `model_validate`; `offers.offer_view` name is "The Stillness of Stars" and source
  is `leaders:cabalagent`.

### Anti-vacuity

Reverted step 4 only (`src/core/offers.py`: `hook_by_id_or_seq(...)` -> `hook_by_seq(offer.hook_seq)`),
by edit tool, then restored it.

Failing run (change reverted):

```
uv run pytest -q tests/factions/test_cabal.py::test_agent_offer_survives_hook_seq_shift
>       assert view["name"] == "The Stillness of Stars"
E       AssertionError: assert 'That Which Molds Flesh' == 'The Stillness of Stars'
tests\factions\test_cabal.py:765: AssertionError
1 failed in 1.18s
```

Green run (change restored):

```
uv run pytest -q tests/factions/test_cabal.py::test_agent_offer_survives_hook_seq_shift tests/test_rules_hooks.py
11 passed in 0.87s
```

### QA (exact ticket commands, plus ruff/mypy on the extra in-scope files cooperative.py/limits.py)

```
uv run pytest -q tests/test_rules_hooks.py tests/factions/test_cabal.py tests/test_offers.py tests/test_triggers.py tests/test_queued_plays.py tests/test_card_hold.py
185 passed in 12.84s

uv run pytest -q -n auto --dist worksteal tests/factions
2167 passed, 2 xfailed in 137.82s

uv run ruff check src/core/rules_hooks.py src/core/game_state.py src/core/triggers.py src/core/offers.py tests/test_rules_hooks.py tests/factions/test_cabal.py
Ruff: No issues found   (+ same for src/core/cooperative.py src/core/limits.py)

uv run mypy src/core/rules_hooks.py src/core/game_state.py src/core/triggers.py src/core/offers.py tests/test_rules_hooks.py tests/factions/test_cabal.py
Success: no issues found in 6 source files   (+ same for cooperative.py/limits.py)
```

Skipped: full suite and `tests/engine` (per ticket QA; not run). No frontend touched.
Changed files: `src/core/rules_hooks.py`, `src/core/game_state.py`, `src/core/triggers.py`,
`src/core/offers.py`, `src/core/cooperative.py`, `src/core/limits.py`,
`tests/test_rules_hooks.py`, `tests/factions/test_cabal.py`, this ticket.
Open questions: none.

### Attempt 2

Reviewer changes addressed (CURRENT_SAVE_VERSION left as is):

1. SHOULD_FIX `offer_new_source` dedupe (`src/core/triggers.py`): the attempt-1 code keyed a
   legacy offer (``hook_id=None``) by ``seq:{hook_seq}`` but the hook by ``hook.hook_id``, so an
   already-pending legacy offer was offered again. Now symmetric: offers WITH an id block the
   hook with that id (``offered_ids``), legacy offers block the hook now at their seq
   (``offered_seqs``); a hook is excluded when either matches.
   Regression test `tests/test_triggers.py::test_offer_new_source_nie_ponawia_legacy_oferty_bez_hook_id`:
   a pending legacy offer (``hook_id=None``, correct seq, optional hook in an open REACTION
   window) is not re-offered; control arm proves the same hook IS offered once the legacy
   offer is removed.
2. NIT duplicate ids (`src/core/rules_hooks.py` `_unique_hook_id`): an order-dependent ``#n``
   suffix is now given ONLY to genuine test doubles - lambdas or functions whose module is a
   test module (``tests`` / ``tests.*``). The ``<locals>`` exception is gone, so a real
   (``src/``) hook duplicate always raises ``ValueError``. The duplicate test now stamps a
   ``src.core.hooks.*`` module on its double to prove the raise, and asserts the test-double
   ``#2`` path still works. Real registry re-verified: 1164 hooks, 1164 unique ids, none empty,
   none suffixed.
3. NIT `Hook.hook_id` comment now states the real format
   ``<module>.<qualname>|<point>|<source.kind>:<component_id>|<covers>|<variant>|<extra>``.
4. NIT typo "heald" -> "held" in `tests/test_rules_hooks.py`.

Anti-vacuity (attempt 2): temporarily reverted the dedupe to the attempt-1 asymmetric form
(by edit tool only, then restored):

```
uv run pytest -q tests/test_triggers.py::test_offer_new_source_nie_ponawia_legacy_oferty_bez_hook_id
>           assert triggers.offer_new_source(state, "p1", "abilities:legacy_test") == []
E           AssertionError: assert [PendingOffer...mandatory=False)] == []
tests\test_triggers.py:322: AssertionError
1 failed in 0.76s
```

Green again after restoring:

```
uv run pytest -q tests/test_triggers.py::test_offer_new_source_nie_ponawia_legacy_oferty_bez_hook_id tests/test_rules_hooks.py tests/factions/test_cabal.py::test_agent_offer_survives_hook_seq_shift
12 passed in 0.93s
```

QA (exact ticket commands; ruff/mypy additionally on cooperative.py/limits.py/test_triggers.py):

```
uv run pytest -q tests/test_rules_hooks.py tests/factions/test_cabal.py tests/test_offers.py tests/test_triggers.py tests/test_queued_plays.py tests/test_card_hold.py
186 passed in 18.35s

uv run pytest -q -n auto --dist worksteal tests/factions
2167 passed, 2 xfailed in 111.28s

uv run ruff check <ticket files>                      -> Ruff: No issues found (+ cooperative/limits/test_triggers)
uv run mypy <ticket files>                            -> Success: no issues found in 6 source files (+ 3 more)
```

Skipped: full suite and `tests/engine` (per ticket QA). No frontend touched. Not committed.
