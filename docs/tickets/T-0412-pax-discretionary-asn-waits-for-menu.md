---
id: T-0412
title: PAX Discretionary Spending - Agency Supply Network waits until the spending menu is finished
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

During PAX Discretionary Spending, a player with Agency Supply Network finishes the agenda's spending menu (every
purchase) first; only afterwards is the ASN offer made, for a unit that did not produce during the agenda. Today
ASN fires immediately after the menu's PRODUCTION and overwrites the open production grant, stranding the menu.

## Context

- Ruling: `docs/rules_pax/C_agendas.md:648` (`discretionary-spending/2`).
- Card: `assets/data/agendas/absol.json:133`.
- Code: ASN trigger `src/core/hooks/factions/keleres.py:482-486` (`PRODUCTION_USED` / AFTER); `_asn_ready`
  (`:450-456`) checks only `production_grant`; accepting overwrites `state.production_grant` (`:505-509`). The
  menu chain lives in `src/core/hooks/agendas_pax_4.py` (`_chain_current`).
- Strict xfail to flip: `tests/factions/test_flows_absol.py:1716`
  (`test_ag6_discretionary_asn_only_after_the_agenda`).
- Asymmetry by hook, never `if faction ==`: expose a small public predicate in `agendas_pax_4.py` (e.g.
  `discretionary_chain_open(state)`) and have `_asn_ready` consult it; then make sure the ASN offer is actually
  presented once the chain closes (deferred, not lost) - if the existing trigger cannot re-fire, record it as a
  pending offer through the existing offers mechanism.
- Guard: `tests/factions/test_flow_coverage.py` (the offer still pops up automatically).

## Steps

1. `src/core/hooks/agendas_pax_4.py` - public "chain open" predicate.
2. `src/core/hooks/factions/keleres.py` - `_asn_ready` false while the chain is open; the offer appears when the
   chain finishes, for a unit that did not produce during the agenda.
3. `tests/factions/test_flows_absol.py` - remove the xfail; assert the offer appears after the last purchase.
4. Orchestrator at commit: drop the `todo` for `C_agendas/discretionary-spending/2`.

## Done when

- Menu completes uninterrupted; ASN offered afterwards; ASN outside the agenda unchanged.

## QA

```bash
uv run pytest -q tests/factions/test_flows_absol.py tests/factions/test_keleres.py tests/factions/test_flow_coverage.py tests/test_pax_agendas_4.py
uv run ruff check src/core/hooks/factions/keleres.py src/core/hooks/agendas_pax_4.py
uv run mypy src/core/hooks/factions/keleres.py src/core/hooks/agendas_pax_4.py
```

## Out of scope

- `src/core/agenda_phase.py` (T-0413).

## Result

- `src/core/hooks/agendas_pax_4.py`: public `discretionary_chain_open(state)` predicate;
  `SPENDING_ASN_AFTER` internal ability; `_menu_advance` now captures, per player, the
  `system:` purchases used during the agenda before removing the chain effect and fires the
  deferred follow-up (`_fire_spending_asn_after`, FACTION_ABILITY_USED/AFTER with
  `exclude_positions`) for every player who produced during the agenda, once the chain closes.
- `src/core/hooks/factions/keleres.py`: `_asn_ready` is false while the discretionary chain is
  open; `asn_units` honors `exclude_positions`; new optional deferred offer
  `agency_supply_network_after_spending` (same ASN source/inputs/label/handler) presented when
  the chain closes, for a unit that did not produce during the agenda. ASN outside the agenda
  is unchanged (the predicate is only true during the spending chain).
- `tests/factions/test_flows_absol.py`: removed the strict xfail from
  `test_ag6_discretionary_asn_only_after_the_agenda`; the flow now finishes the agenda
  production window (`/tactical/production/skip-grant`, as the sibling any-order test does),
  asserts the menu resumed for the same player, asserts no premature ASN offer, then asserts
  the ASN offer after the menus finish with the second system offered and home excluded.
- Orchestrator at commit: drop the `todo` for `C_agendas/discretionary-spending/2` in
  `tests/pax_rulings_status.json` (out of scope here).

### QA

- `uv run pytest -q tests/factions/test_flows_absol.py tests/factions/test_keleres.py tests/factions/test_flow_coverage.py tests/test_pax_agendas_4.py`
  -> `221 passed in 68.86s`.
- `uv run ruff check src/core/hooks/factions/keleres.py src/core/hooks/agendas_pax_4.py`
  -> `Ruff: No issues found`.
- `uv run mypy src/core/hooks/factions/keleres.py src/core/hooks/agendas_pax_4.py`
  -> `mypy: No issues found`.
- Single test after anti-vacuity restore:
  `uv run pytest -q tests/factions/test_flows_absol.py::test_ag6_discretionary_asn_only_after_the_agenda`
  -> `1 passed`.

### Anti-vacuity

- Temporarily replaced the `not agendas_pax_4.discretionary_chain_open(state)` term in
  `_asn_ready` with `True` (edit tool, own file only), ran the test:
  FAILED - the premature ASN offer's reaction window blocked the menu accept:
  `AssertionError: /offers/accept: {"detail": "It is now The Emirates of Hacan (red)'s turn to respond."}`
  (`tests/factions/flow_harness.py:369`, `1 failed in 3.93s`).
- Restored the term and re-ran: `1 passed in 3.78s`.

### Skipped checks

- Full suite not run (per instructions; parallel builders' tests are not this ticket's).
  No frontend changes.
