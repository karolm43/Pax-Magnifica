---
id: T-0186
title: Relic units - plots and opponents' faction abilities, card purge removes the unit
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

In a PAX game the Firmament/Obsidian plots can no longer touch Tyrant's Lament or Plenary Orbital, no opponent's
faction ability can affect the Plenary Orbital, and purging either relic card (Neuraloop or any other effect)
also removes the unit from the board.

## Context

- Rulings (in force): `docs/rules_pax/C_relics.md` — Plenary Orbital first `[U]` (opponents' action cards and
  faction abilities, plots included; owner's own apply), Tyrant's Lament `[U]` Assail and Siphon points,
  `[U]` purge points under Plenary Orbital, Tyrant's Lament and Neuraloop. User decisions 2026-12-07 (T-0185
  "### User answers").
- Contradicting code (T-0185 report):
  1. Assail offers the Tyrant type — `src/core/hooks/firmament_pax.py:117-124`.
  2. Siphon offers/takes the Plenary and Tyrant cards — `src/core/hooks/firmament_pax.py:435-444`, `:452-458`.
  3. Purging the card leaves the unit — `src/core/hooks/relics_events.py:230-231`, `src/core/relics.py:246-259`
     (one-way link in `src/core/hooks/relics_pax_b.py:1088-1098`).
  6. Plenary immunity covers action cards only — `src/core/hooks/relics_pax_b.py:1101-1118`,
     `src/core/unit_immunity.py:29-31` (no faction-ability kind).
- T-0176 built `unit_immunity.py`; extend it, do not add a second filter. Faction abilities include plots
  (user: plots are printed on the faction sheet).
- **Precondition:** T-0116/T-0119/T-0126/T-0130/T-0176 are committed first (these files carry their uncommitted
  hunks). Do not start while `git status` shows them modified.

## Steps

1. `src/core/unit_immunity.py` — an `OPPONENT_FACTION_ABILITY` kind (plots included); the Plenary hook refuses it
   for opponents, allows the owner; the Tyrant keeps "owner's faction abilities/technologies" and gains "plots"
   from any player (Assail/Siphon).
2. `firmament_pax.py` — Assail and Siphon candidates go through the immunity check (no per-card `if`).
3. Central relic purge (`src/core/relics.py`) — purging a relic-unit card removes its unit (activity event);
   Neuraloop and any other purge path use it.
4. Tests in `tests/test_pax_relics_b.py` (or the T-0176 test file) + an API scenario in
   `tests/factions/test_flows_firmament.py`: Assail does not offer the Tyrant type; Siphon does not offer either
   card; an opponent faction ability cannot target the Plenary while the owner's can; Neuraloop purging the
   Tyrant card removes the ship. Activity feed line for the removal (`tests/test_activity.py`).

## Done when

- The four behaviours above hold through the API; `tests/test_ruling_coverage.py`, `test_flow_coverage.py`,
  `test_activity.py` green.

## QA

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/factions/test_flows_firmament.py tests/test_activity.py tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py
uv run ruff check src/core/unit_immunity.py src/core/relics.py src/core/hooks/firmament_pax.py src/core/hooks/relics_pax_b.py src/core/hooks/relics_events.py
uv run mypy src/core/unit_immunity.py src/core/relics.py src/core/hooks/firmament_pax.py src/core/hooks/relics_pax_b.py src/core/hooks/relics_events.py
```

## Out of scope

- Other relic fixes (T-0187), `frontend/**`, `docs/rules_pax/**` (a mismatch with a ruling ⇒ `blocked`).

## Result

Status: implemented, all QA green. The four behaviours hold through the card/plot path.

### Changed files

- `src/core/unit_immunity.py` - new kind `OPPONENT_FACTION_ABILITY` (plots count as faction
  abilities, user decision 2026-12-07) and `immune_to_faction_ability(...)`; module docstring
  describes what each relic unit refuses.
- `src/core/hooks/relics_pax_b.py` - the Plenary hook refuses `ACTION_CARD` and
  `OPPONENT_FACTION_ABILITY` of another player and allows its owner; the Tyrant hook adds
  `OPPONENT_FACTION_ABILITY` (plots from every player); `relics.link_unit(...)` registers both
  relic -> unit pairs once.
- `src/core/relics.py` - `link_unit` / `unit_of_relic` (variant-aware through
  `variants.active_entries`) and `_remove_linked_unit`; `purge_relic` now takes the card's unit
  off the board (space or planet zone, via `unit_ops.remove_units`), so Neuraloop, Lightrail and
  The Silver Flame all get it. No recursion: the card leaves the player's zone before the removal
  fires `UNIT_REMOVED`, and the card's own "purge when lost" hook checks ownership.
- `src/core/hooks/firmament_pax.py` - `assail_ship_types(state, puppet, source_player)` drops a
  ship type immune to the plot (the Tyrant is no longer offered, at the reveal and at the pick);
  new `siphon_relics(state, player_id, puppet)` filters the Siphon candidates the same way and the
  reveal only fires when something is left. No per-card `if`.
- `tests/test_pax_relic_immunity.py` - Tyrant immune to plots of every player; Plenary refuses an
  opponent's faction ability and allows the owner; Assail's real reveal offer (via
  `offers.offer_view`) never lists the Tyrant type and rejects it on accept; Siphon's offer lists
  only the non-unit relic and rejects both relic-unit cards.
- `tests/test_pax_relics_b.py` - Neuraloop (real `neuraloop_inputs` + `neuraloop`) still OFFERS the
  Tyrant card and purging it removes the ship; purging the Plenary card removes the orbital; an
  official game has no relic-unit link (the unit stays).
- `tests/factions/test_flows_firmament.py` - two API scenarios: `test_pax_assail_cannot_name_the_
  tyrants_lament` (offer options + the puppet's "which ships" offer + the actual destruction) and
  `test_pax_siphon_cannot_take_a_relic_unit_card` (only `quantumcore` offered, the Plenary card
  stays with the owner).
- `tests/test_activity.py` - one appended test: the derived activity entry for a purge carries the
  `units` fact (`tyrantslament`, delta -1) and the `relic` "lost" fact.
- `tests/factions/test_flows_absol.py` (review fix) - Neuraloop purging the Tyrant card through the
  real endpoint, with the Activity feed read back from `/history/activity`.
- `docs/rules/R67.md`, `docs/rules/R59.md` (review fix) - 67.11b and the two 59.10 relic entries.

### QA (run in this session)

- `uv run pytest -q tests/test_pax_relic_immunity.py tests/test_pax_relics_b.py tests/test_activity.py
  tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py
  tests/factions/test_flows_firmament.py tests/test_pax_gate_plots.py` - **238 passed**.
  (Note: `tests/test_flow_coverage.py` does not exist; the guard lives at
  `tests/factions/test_flow_coverage.py`.)
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` - **8779 passed, 112 skipped**
  (whole backend, because `purge_relic` is central).
- `uv run ruff check` on the 5 source files + 4 test files - **All checks passed**.
- `uv run mypy` on the same 9 files - **Success: no issues found**.

Skipped: `tests/engine/` (slow bot/parity/fuzz simulation, untouched; another builder is working
there). Frontend QA not applicable.

### Review fixes

1. **Seethe (HIGH).** `seethe_capture` (the once-per-combat PERMIT at
   `POINT_CAPTURE_DESTROYED`) now asks the same immunity through the new
   `firmament_pax._plot_immune` (a plot = a faction ability), so a destroyed Tyrant's Lament is
   not captured; with nothing captured, the status clause (`capture.return_unit` +
   `board_reinforcements.place_unit`) has nothing to place back. Tests:
   `tests/factions/test_flows_firmament.py::test_pax_seethe_never_captures_the_tyrants_lament`
   (real API: p2 attacks the Obsidian, its damaged Tyrant dies in the space combat, the ship is
   not in `captured_units`, the card is purged, and the status phase opens no Seethe offer) and
   `tests/test_pax_relic_immunity.py::test_seethe_capture_never_takes_the_tyrant` (the permit
   refuses the Tyrant and still allows an ordinary ship).
2. **Docs.** `docs/rules/R67.md` §67.11a now points to the new **§67.11b** "Plots and the relic
   units; purging the card removes the unit" (plot = faction ability, Assail/Siphon/Seethe,
   `take_refused`/`transfer`, `link_unit`/`purge_relic`, feed facts), citing the
   `docs/rules_pax/C_relics.md` points. `docs/rules/R59.md` §59.10: the Plenary Orbital and
   Tyrant's Lament entries carry the plot immunity and the "purging the card removes the unit"
   rule.
3. **Neuraloop through the API.** New
   `tests/factions/test_flows_absol.py::test_neuraloop_purging_the_tyrant_card_removes_the_ship`:
   the status-phase objective reveal opens the real Neuraloop offer (`/offers/accept`), the
   Tyrant leaves the board, the card is in `decks.purged`, and the assertion reads the facts the
   server stored in `/history/activity` (`relic`/`lost` + `units` `tyrantslament` `-1`).
4. **English comments.** The relic-unit block, `unit_of_relic`, `take_refused`,
   `_remove_linked_unit` and every new `#` comment in `relics.py` are English (the Polish module
   docstring that was already there is untouched).
5. **No silent `None` registry.** `unit_of_relic(registry, relic_id)` now requires a
   `StaticDataRegistry`; the new `relics._required_registry` resolves the argument or the hooks'
   bound registry and raises `ValueError` when neither exists. `link_unit`'s dead `variant=None`
   branch is gone (`variant` is a required keyword) together with the official dict.
6. **Assail docstring.** The "untyped ship" justification is dropped: only the immunity filter
   decides.
7. **The guard moved into `relics.transfer`.** `relics.take_refused` is one predicate
   (immunity of the card's unit against another player's faction ability); `transfer` raises on
   it, so any clause that would move a relic-unit card is refused, and `siphon_relics` asks the
   same predicate first so the card is never listed (the module comment now describes exactly
   that).

Review-fix QA (this session): the targeted batch incl. the flow/ruling/ticket guards and
`tests/factions/test_flows_absol.py`, `test_pax_gate_plots.py`, `test_pax_action_cards.py`,
`test_pax_capture.py` - **317 passed**; whole backend `-n auto --ignore=tests/engine` -
**8792 passed, 112 skipped**; `ruff check` and `mypy` on the 5 source + 5 test files - clean.

### Open questions

- **Seethe:** fixed above; the reveal clause on a planet needs no extra check today (neither relic
  unit can be a capturable unit on a planet - the Plenary is a structure and the Tyrant is in
  space), so no unreachable guard was added.
- The distinguishing line between a plain opponent's faction ability (which the R67 ruling lets
  reach the Tyrant) and a plot is carried by the KIND itself: `OPPONENT_FACTION_ABILITY` means
  "another player's faction ability, plots included", and the Tyrant refuses it outright. No
  non-plot faction ability reaches a unit through that check today; when one appears it must pass
  more information instead of reusing this kind blindly.


