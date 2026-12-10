---
id: T-0308
title: The window screenshot sweep reaches the deal offer and the command-token pools offer
status: done
owner: builder
scope: backend
created: 2026-12-10
---

## Goal

The decision-window sweep photographs every kind of offer card a player can see. Two kinds were never photographed
(`docs/audit/2026-12-09/WINDOWS.md:424-430`): the **deal** card (a boost asked from another player, with the deal
subtitle and "Accept" / "Decline") and the **pools** card (Predictive Intelligence: split command tokens between
the tactic, fleet and strategy pools). After this ticket both appear in `fuzz_reports/windows/flows/index.json`, so
the T-0294 sweep shows them to a human. User decision 2026-12-10: the sweep must cover both.

## Context

- Why they were never keyed (verified by director 2026-12-10):
  1. **Pools never matched.** `tests/engine/fuzz.py:476` `_POOL_INPUT_KEYS = frozenset({"t", "f", "s"})` copies
     the *keys* of `OffersModal.POOL_KEYS` (`frontend/src/domains/offers/OffersModal.tsx:34`
     `{ t: "tactical", f: "fleet", s: "strategic" }`), but the offer inputs are keyed by the *values*:
     `src/core/hooks/technologies_actions.py:563-565` `oi.number("tactical"|"fleet"|"strategic", ...)`, and
     `isPoolsOffer` (`OffersModal.tsx:36-41`) tests `Object.values(POOL_KEYS)`. So `_offer_kinds`
     (`fuzz.py:479-506`) can never return `pools`.
  2. **Deal is masked.** A deal offer is created by `core.cooperative.request` (`src/core/cooperative.py:840-908`)
     through `triggers.add_offer` (`src/core/triggers.py:790-797`), which also opens a REACTION `pending_window`.
     `_primary_surface` (`fuzz.py:509-565`) checks `pending_window` (`:531-532`) before `pending_offers`
     (`:533-535`), and `_window_segments` (`:568-590`) adds only `pendingWindow`, `reactionPause` and `heldPlay` as
     extra segments - so the state is keyed `pendingWindow=REACTION` and the offer class is lost. The same holds for
     the Predictive Intelligence offer (`triggers._publish_offers`, `triggers.py:362-379`, opens a window by default).
- The deal offer is already reached by flow scenarios that call `Flow.request_boost`
  (`tests/factions/flow_harness.py:439-445`), e.g. `tests/factions/test_flows_empyrean.py:54-64` (Aetherpassage).
  `Flow.post` snapshots after every request (`flow_harness.py:367`), so once the key carries the offer class the
  existing flows produce a `pendingOffers=deal` key with no new scenario.
- The pools offer: official Predictive Intelligence, `predictive_intelligence_inputs`
  (`src/core/hooks/technologies_actions.py:549-567`), hook `GameEvent.TURN, Moment.END, optional=True`
  (`:570-579`). **No flow scenario reaches it** (only unit tests: `tests/test_technologies_actions.py:527`,
  `tests/rulings_general/test_rulings_technology.py:847-870`). Generic technologies are not under
  `test_flow_coverage.py` (it only lists faction technologies, `tests/factions/test_flow_coverage.py:48`), so a new
  flow needs no `@covers` entry to pass the guard, but give it `@covers("technologies:pi")` if the harness accepts a
  generic tech key (check how `test_flows_pax_tech.py` does it) so the card lab also gets a save.
- The frontend side already handles a non-primary offer segment: `seenForGroup` in
  `frontend/e2e/audit/windows.audit.ts:604-614` reads every `pendingOffers=` segment of a key, `+`-split. No change
  in `frontend/` is needed.
- Key stability: do **not** add a `pendingOffers=generic` segment - that would re-key hundreds of existing windows
  (`pendingWindow=REACTION` with a plain offer) and break comparison with the morning run. Add the offer segment only
  when the class list contains something other than `generic`.
- Window index pipeline: `tests/window_dump.py` (`snapshot` `:131-173`, `merge` `:254-284`), env
  `CUSTODIAN_DUMP_WINDOWS`; existing key tests in `tests/engine/test_fuzz_games.py:195-221` (they build a state by
  hand and call `decision_window`) and `tests/test_flow_window_dump.py`.

## Steps

1. `tests/engine/fuzz.py:476` - `_POOL_INPUT_KEYS = frozenset({"tactical", "fleet", "strategic"})`; fix the comment
   to say it mirrors the *values* of `OffersModal.POOL_KEYS`.
2. `tests/engine/fuzz.py` `_window_segments` (`:568-590`) - when `state.pending_offers` is non-empty and the primary
   surface is not already `pendingOffers=...`, compute `_offer_kinds` (only when `registry` is not `None`) and add
   `pendingOffers=<kinds joined by +>` if any kind is not `generic`. Update the docstrings of `_window_segments` and
   `decision_window` to name the new discriminator.
3. `tests/engine/test_fuzz_games.py` - two hand-built key tests next to `:195-221`: (a) a pending deal offer + a
   REACTION `pending_window` gives a key containing `pendingOffers=deal` and `pendingWindow=REACTION`; (b) a pending
   Predictive Intelligence offer (inputs built by `predictive_intelligence_inputs` or the real hook) gives
   `pendingOffers=pools`; (c) a plain generic offer + REACTION window keeps the old key with no `pendingOffers`
   segment.
4. `+tests/factions/test_flows_generic_tech.py` - one API flow scenario: a player owning official Predictive
   Intelligence (ready) ends their turn, the pools offer is pending, the player accepts a redistribution, the pools
   change. Use only `Flow` helpers (`tests/factions/flow_harness.py`); set up ownership with `Flow.edit` like the
   other flow files.
5. Rebuild the flows index once and check both keys are in it (see QA). Record the two keys and their save paths in
   `## Result`.

## Done when

- `fuzz_reports/windows/flows/index.json` contains at least one key with `pendingOffers=deal` and one with
  `pendingOffers=pools`, each with a loadable save.
- Keys of windows without a deal / pools / research / hyperlane offer are unchanged (test (c)).
- New tests green; `test_flow_window_dump.py` green.

## QA

```bash
uv run pytest -q tests/engine/test_fuzz_games.py -k "window or key or offer"
uv run pytest -q tests/test_flow_window_dump.py tests/factions/test_flows_generic_tech.py tests/factions/test_flows_empyrean.py
uv run ruff check tests/engine/fuzz.py tests/engine/test_fuzz_games.py tests/factions/test_flows_generic_tech.py
uv run mypy tests/engine/fuzz.py tests/engine/test_fuzz_games.py tests/factions/test_flows_generic_tech.py
uv run pytest -q tests/test_tickets.py
```

Index rebuild (PowerShell; nothing else on the CPU, not during a Playwright run):

```powershell
$env:CUSTODIAN_DUMP_WINDOWS = "fuzz_reports/windows"
uv run pytest -q -n 4 tests/factions
uv run python -m tests.window_dump fuzz_reports/windows
Remove-Item Env:CUSTODIAN_DUMP_WINDOWS
Select-String -Path fuzz_reports/windows/flows/index.json -Pattern 'pendingOffers=(deal|pools)'
```

## Out of scope

- Any change in `src/`, `frontend/`, the sweep (`frontend/e2e/audit/**`) or the sheet script.
- Running the screenshot sweep itself (T-0294 does it).
- Re-running the official / PAX fuzz `--dump-windows` indexes.
- Trailer files (`frontend/trailer/**`, `docs/trailer/**`).

## Result

Changed files:

- `tests/engine/fuzz.py` — `_POOL_INPUT_KEYS` now the pool VALUES (`tactical` / `fleet` /
  `strategic`); `_window_segments` adds `pendingOffers=<kinds>` when the offers are not the
  primary surface and any class is not `generic`; docstrings of `_window_segments` and
  `decision_window` name the new discriminator.
- `tests/engine/test_fuzz_games.py` — three hand-built key tests: deal + REACTION window,
  Predictive Intelligence pools + REACTION window, plain generic offer + REACTION window (old key).
- `tests/factions/test_flows_generic_tech.py` — NEW API scenario for official Predictive
  Intelligence: ready owner ends the turn, the pools offer is pending, accepts a redistribution
  (strategy -> tactic, fleet untouched), pools change and `pi` is exhausted. No `@covers`:
  `test_flow_coverage.py` only accepts faction components / action cards, so a generic
  `technologies:pi` key would fail its typo guard (`test_covers_wskazuje_prawdziwe_komponenty`).

QA (all run in this session):

```text
uv run pytest -q tests/engine/test_fuzz_games.py -k "window or key or offer"  -> 9 passed in 74.92s
uv run pytest -q tests/test_flow_window_dump.py tests/factions/test_flows_generic_tech.py tests/factions/test_flows_empyrean.py -> 22 passed in 17.09s
uv run ruff check tests/engine/fuzz.py tests/engine/test_fuzz_games.py tests/factions/test_flows_generic_tech.py -> No issues found
uv run mypy tests/engine/fuzz.py tests/engine/test_fuzz_games.py tests/factions/test_flows_generic_tech.py -> No issues found
uv run pytest -q tests/test_tickets.py -> 6 passed in 0.39s
```

Index rebuild (`CUSTODIAN_DUMP_WINDOWS=fuzz_reports/windows`, `-n 4 tests/factions`):
`1933 passed in 175.92s`; `python -m tests.window_dump fuzz_reports/windows` wrote
`fuzz_reports/windows/flows/index.json`. `Select-String` found both keys:

```text
"pendingOffers=deal|pendingWindow=REACTION"
"pendingOffers=pools|pendingWindow=REACTION"
```

Keys and their (first) save paths:

- `pendingOffers=deal|pendingWindow=REACTION` ->
  `fuzz_reports/windows/flows/pendingOffers-deal-pendingWindow-REACTION-799e9703__tests-factions-test_flows_empyrean.py-test_aetherpassage_po_-a5ba69da-gw3-71.db`
  (second save from `tests/factions/test_flows_keleres.py`).
- `pendingOffers=pools|pendingWindow=REACTION` ->
  `fuzz_reports/windows/flows/pendingOffers-pools-pendingWindow-REACTION-551bb06c__tests-factions-test_flows_generic_tech.py-test_predictive_in-367a1159-gw3-105.db`
  (second save from `tests/factions/test_flows_mahact.py`).

Both first saves load through `POST /saves/load` (200).

### Anti-vacuity

Reverted only in my own edit, never with git:

1. `_POOL_INPUT_KEYS` back to `{"t", "f", "s"}` ->
   `test_window_key_names_the_predictive_intelligence_pools_offer` fails at
   `tests/engine/test_fuzz_games.py:295` `assert None == 'pools'` (key stayed
   `pendingWindow=REACTION`). Restored -> green.
2. The `_window_segments` offer-class block removed ->
   `test_window_key_names_a_deal_behind_its_reaction_window` fails at
   `tests/engine/test_fuzz_games.py:259` `assert None == 'deal'` and the pools test fails at
   `:295` `assert None == 'pools'`; the plain-offer stability test still passes (it guards the
   unchanged key). Restored -> all three green.

Skipped: none (the screenshot sweep itself is T-0294, out of scope).

