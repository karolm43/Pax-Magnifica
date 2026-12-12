---
id: T-0412
title: PAX Discretionary Spending - Agency Supply Network waits until the spending menu is finished
status: open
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
