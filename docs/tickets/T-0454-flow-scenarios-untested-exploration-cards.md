---
id: T-0454
title: API flow scenarios for the untested exploration cards in both content sets
status: done
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

Every exploration card the gate lists as untested is explored once through the API in both content sets, and the
scenario checks what the card text says happens: Entropic Field, Gamma Relay, Lost Crew (both copies), Propulsion
Research Facility, Tomb of Emphidia, and the PAX-changed Abandoned Warehouses (4 copies) and Freelancers
(3 copies).

## Context

- Rulings check done (director, 2026-12-13). Entropic, Gamma, Lost Crew, Propulsion and Tomb have EMPTY tirules
  headings (`docs/rules_tirules/C_exploration_cards.md:38,51,83,101,105`): assert the asset text, never invent
  `@ruling` ids for them. General: `docs/rules_tirules/R_exploration.md:21-22`, `docs/rules/R46.md` (X3-X8).
- Implementations: `src/core/hooks/explores.py:25-66` (ids); dispatch by card name `src/core/exploration.py:894-923`.
  Entropic + Lost Crew `src/core/exploration_frontier.py:102-140,229-236`; Gamma `exploration.py:1080-1091,1170-1171`;
  attach (Propulsion, Tomb) `exploration.py:950,1141-1166` + `src/core/planet_stats.py:65-88,149-161`;
  Warehouses official `exploration.py:660,684`, PAX `:487-527,852-858`; Freelancers official `:414-452`,
  PAX `:455-484,859-865`.
- What each scenario asserts (assets are the source of every number):
  - `ent` (`assets/data/explores/codex3.json:12-16`): choose a pool -> +1 token there, reinforcements -1, +2 TG,
    card to the frontier discard. With empty reinforcements: still +2 TG, no token.
  - `gamma` (`assets/data/explores/explores.json:559-566`): gamma wormhole token placed once in the system, card
    purged (not discarded). In an entropic scar: no token, card still purged (`R_entropic_scars.md:18-22`).
  - `lc1`, `lc2` (`explores.json:578-594`): exactly the top 2 action cards to the hand, card discarded.
  - `propulsion` (`explores.json:474-480`, `assets/data/attachments/attachments.json:80-93`): planet without a
    specialty -> blue specialty, values unchanged, token `propulsion`; planet with a specialty -> +1/+1, token
    `propulsionstat`.
  - `toe` (`explores.json:94-100`, `attachments.json:122-126`): attached, influence +1. Crown of Emphidia holder
    controlling that planet: official offer at status END (`assets/data/relics/pok.json:52-57`, `docs/rules/R59.md:27`),
    PAX at status START (`assets/data/relics/absol.json:130-134`, `R59.md:45`, `docs/rules_pax/C_relics.md:232-235`);
    accept -> +1 VP, Crown purged; no offer when the holder does not control the planet.
  - `aw1-aw4` official (`explores.json:348-375`): gain 2 commodities capped at the commodity value, or convert up
    to 2 commodities to TG. PAX (`assets/data/explores/black_spectrum.json:39-73`, rulings
    `docs/rules_pax/C_exploration_cards.md:26-33`): +1 TG, may convert 1, then +1 commodity per controlled
    industrial planet (attachment trait counts), capped; convert happens first.
  - `frln1-frln3` official (`explores.json:3-9`, `C_exploration_cards.md:42-45`): grant 1 unit in the explored
    system, influence may pay as resources; decline -> nothing. PAX (`black_spectrum.json:3-27`,
    `docs/rules_pax/C_exploration_cards.md:50-61`): same plus cost -1 floored at 0 (infantry 1->0, cruiser 2->1).
- Pattern to copy: `tests/factions/test_flows_relics.py:43-57` (`_resolve_exploration`: draw -> option -> resolve)
  and its use at `:76-97`; put a named card on the deck top as that file does.
- Keys: official `@covers("explores:<id>")`; PAX `@covers("pax:explores:<id>")` (T-0452 rule). Copies may share
  one parametrised scenario that lists every copy key.
- Failures: strict xfail with the reason, no `src/` change, list them in `## Result` for the director.

## Steps

1. `+tests/factions/test_flows_explores.py` - one scenario per card (parametrised over copies), official and PAX,
   asserting the list above through the API (`/exploration/*`, `/history/activity` for the visible effect).
2. Run `uv run python -m src.audit.compliance_sweep --write` locally; record that `## Untested` has no explores in
   either set (or the xfail leftovers) in `## Result`; do not stage the generated file.

## Done when

- The 21 ids (6 shared in both sets, 7 PAX-changed in both sets) leave `## Untested`, or each leftover has a strict
  xfail listed in `## Result`.
- `tests/factions/test_flow_coverage.py` green.

## QA

```bash
uv run pytest -q tests/factions/test_flows_explores.py tests/factions/test_flow_coverage.py tests/test_exploration.py tests/test_pax_exploration.py
uv run python -m src.audit.compliance_sweep --write
uv run ruff check tests/factions/test_flows_explores.py
uv run mypy tests/factions/test_flows_explores.py
```

## Out of scope

- `src/` changes (findings go to the director), other explores, rulings status files.

## Result

- Changed files: `tests/factions/test_flows_explores.py` (new, 38 scenarios), this ticket, and one
  neighbour line in `tests/factions/test_flow_coverage.py` (see Findings). No `src/` change, no xfail:
  every card behaved as its asset text says.
- Coverage per set (sweep regenerated locally, generated files NOT staged): official `## Untested`
  contains no explores (was 6: `ent`, `gamma`, `lc1`, `lc2`, `propulsion`, `toe`); PAX `## Untested`
  contains no explores (was 13: those 6 plus `aw1`-`aw4`, `frln1`-`frln3`). All 13 ids now carry an
  official `@covers("explores:<id>")` scenario and a PAX `@covers("pax:explores:<id>")` scenario
  (`Flow(..., pax=True)`), incl. the different-text pairs (official Warehouses gain/convert and
  Freelancers at printed cost; PAX Warehouses +1 TG / convert-first / per-industrial with the
  Terraform attachment counting, Freelancers at cost -1 with cruiser 2->1 and infantry 1->0).
  Gamma is a frontier-deck card, so it is reached by Exploration Probe like Entropic Field and
  Lost Crew; the scar case (tile 116) asserts no token with the card still purged. Tomb/Crown:
  official offer only at status END, PAX at status START, and no offer in either set when the
  holder does not control the planet.
- QA: `uv run pytest -q tests/factions/test_flows_explores.py tests/factions/test_flow_coverage.py
  tests/test_exploration.py tests/test_pax_exploration.py` -> 91 passed; after the ruff line-length
  fixes the new file + coverage guard were re-run -> 42 passed. `uv run ruff check
  tests/factions/test_flows_explores.py` -> all checks passed. `uv run mypy
  tests/factions/test_flows_explores.py` -> no issues. `uv run python -m
  src.audit.compliance_sweep --write` -> regenerated both lists (above). Nothing skipped.

### Anti-vacuity

Sampled as instructed (tests-only ticket, so the scenario assertion itself was broken and restored
via the edit tool; no production code was touched). In `_entropic_field`:
`assert int(after["trade_goods"]) == tg_before + 2` was temporarily changed to `tg_before + 3`.
`test_entropic_field_gains_a_token_and_two_trade_goods` went red:
`assert 2 == (0 + 3)` at `tests/factions/test_flows_explores.py:180`. Restored to `+ 2`; the same
test passed again (1 passed), and the full file is green in the QA runs above.

### Findings for the director

- `tests/factions/test_flow_coverage.py::_known_keys` had no `ComponentCategory.EXPLORATION`, so
  the guard rejected every `explores:<id>` key as unknown (verified failing before the fix:
  `test_covers_wskazuje_prawdziwe_komponenty` listed all explores ids). One-line neighbour fix
  added `EXPLORATION` to the known-categories tuple; the guard is green. This file is outside the
  ticket's Steps list but named in its QA and required by Done-when.
- No card misbehaved; no strict xfail was needed.
