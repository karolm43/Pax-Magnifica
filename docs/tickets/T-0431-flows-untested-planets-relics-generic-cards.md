---
id: T-0431
title: API flow scenarios for untested legendary planets, relics and Thunder's Edge generic cards
status: open
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every planet ability card (10), relic (5 official / 12 PAX) and Thunder's Edge generic card (5) that the gate
lists as "untested" is used once through the API in the situation its text describes, and the player is offered
it at that moment (offer/component action), with one visible effect and Activity.

## Context

- List: `uv run python -m src.audit.compliance_sweep` -> `## Untested` -> `### planets`, `### relics`,
  `### genericcards`, both content sets. Official today - planets: avernus, custodiavigilia, industrex,
  lockedmallice, mallice, mirage, ordinian, ordinianc4, styx, tempesta; relics: emphidia, enigmaticdevice,
  metalivoidarmaments, obsidian, quantumcore; generic: assail, enervate, extract, seethe, siphon.
- Patterns: `tests/factions/test_flows_planets.py` (`@covers("planets:illusion")`), offers via `flow.offers(seat)`,
  component actions via the faction-component / component-action routes used in existing flows.
  Keys: `@covers("planets:<id>")`, `@covers("relics:<id>")`, `@covers("genericcards:<id>")` - check the exact
  category prefix the sweep expects in `src/audit/compliance_sweep.py` before writing.
- Rules: `docs/rules_tirules/C_relics.md`, `docs/rules_pax/C_relics.md`, legendary planet rulings in
  `docs/rules_tirules/`; numbers from `assets/`.
- Failures: strict xfail with reason, no `src/` change, list in `## Result`.

## Steps

1. `tests/factions/test_flows_planets.py` - the 10 planet ids.
2. `+tests/factions/test_flows_relics.py` - relic ids (official + PAX).
3. `+tests/factions/test_flows_generic_cards.py` - the 5 generic cards.
4. Re-run sweep and gate with `--write`; counts in `## Result`.

## Done when

- The three categories leave `## Untested` in both sets, or each leftover has a strict xfail in `## Result`.

## QA

```bash
uv run pytest -q tests/factions/test_flows_planets.py tests/factions/test_flows_relics.py tests/factions/test_flows_generic_cards.py tests/factions/test_flow_coverage.py tests/test_activity.py
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check tests/factions
uv run mypy tests/factions/test_flows_planets.py tests/factions/test_flows_relics.py tests/factions/test_flows_generic_cards.py
```

## Out of scope

- `src/` changes, explores (T-0428), technologies and units (T-0432).
