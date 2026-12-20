---
id: T-0815
title: Delete core helpers that nothing calls
status: done
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

No behaviour change. The rules code loses about 95 lines of helpers that nothing calls, so nobody reads
them as a live path or keeps them in sync.

## Context

- Source: ponytail audit 2026-12-20, finding 3. An AST + `git grep -w` scan over `src/`, `tests/`, `scripts/`,
  `frontend/`, `packaging/`, `docs/`, `assets/` found each name below ONLY at its definition. Decorated
  registrations (`register_effect`, `register`, etc.) were excluded.
- The list (re-check every name with `git grep -w <name>` before deleting; keep any name that has a hit):
  - `src/core/extra_dice.py:132` `as_view`
  - `src/core/fracture.py:509` `pending_candidates`
  - `src/core/galvanize.py:44` `in_system`
  - `src/core/planet_stats.py:24` `PlanetLookup` (Protocol)
  - `src/core/plots.py:188` `mark_plot_scored`
  - `src/core/relic_actions.py:215` `relic_text`
  - `src/core/rules_hooks.py:1479` `covered_variant_components`
  - `src/core/technology.py:1174` `assimilation_owner`
  - `src/core/unit_catalog.py:120` `async_id_of`
  - `src/core/hooks/action_card_inputs_economy.py:45` `_skip_input`
  - `src/core/hooks/agendas_directives.py:1023` `_redistribution_controller`
  - `src/core/hooks/factions/empyrean.py:117` `empyrean_player`
  - `src/core/hooks/factions/naaz.py:278` `_forgery_owner`
  - `src/core/hooks/factions/ralnel.py:146` `ralnel_player`
  - `src/core/hooks/factions/arborec.py:379` `_bio_pax_ready` - its only other hit is the string key
    `"_bio_pax_ready"` in `tests/test_pax_literal_guard.py:3011` (allow-list entry); remove that entry too.
  - `src/core/hooks/factions/nekro.py:129` `nekro_player` - the only other hit is an unrelated local variable
    in `tests/factions/test_deepwrought.py:534`; leave the test alone.
- Imports that only served a deleted helper go too (ruff `F401` shows them).

## Steps

1. For each name above: `git grep -w <name>`; if only the definition (or the two noted test hits) remain,
   delete the definition and any import that becomes unused.
2. `tests/test_pax_literal_guard.py` - drop the `"_bio_pax_ready"` allow-list entry.
3. List in `## Result` any name kept because a hit appeared.

## Done when

- Each listed name is gone or listed as kept with its hit.
- Ruff, mypy and the suite (minus `tests/engine`) stay green.

## QA

```bash
uv run ruff check src tests
uv run mypy src tests
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
```

## Out of scope

- Test-only helpers (T-0816).
- Any behaviour change, any rename, any other cleanup in these files.

## Result

Deleted all 16 listed helpers (0 kept) and the `"_bio_pax_ready"` allow-list entry. Per-helper
`git grep -w <name> -- src tests frontend scripts packaging docs assets` check (all hits only at definition
unless noted):

| File | Helper | Hits | Action |
|---|---|---|---|
| `src/core/extra_dice.py` | `as_view` | definition only | deleted |
| `src/core/fracture.py` | `pending_candidates` | definition only | deleted |
| `src/core/galvanize.py` | `in_system` | definition only | deleted |
| `src/core/planet_stats.py` | `PlanetLookup` | definition only | deleted (+ unused `Protocol` import) |
| `src/core/plots.py` | `mark_plot_scored` | definition only | deleted |
| `src/core/relic_actions.py` | `relic_text` | definition only | deleted |
| `src/core/rules_hooks.py` | `covered_variant_components` | definition only | deleted |
| `src/core/technology.py` | `assimilation_owner` | definition only | deleted |
| `src/core/unit_catalog.py` | `async_id_of` | definition only | deleted |
| `src/core/hooks/action_card_inputs_economy.py` | `_skip_input` | definition only | deleted (+ unused `technology` import) |
| `src/core/hooks/agendas_directives.py` | `_redistribution_controller` | definition only | deleted |
| `src/core/hooks/factions/empyrean.py` | `empyrean_player` | definition only | deleted |
| `src/core/hooks/factions/naaz.py` | `_forgery_owner` | definition only | deleted |
| `src/core/hooks/factions/ralnel.py` | `ralnel_player` | definition only | deleted |
| `src/core/hooks/factions/arborec.py` | `_bio_pax_ready` | definition + string key in `tests/test_pax_literal_guard.py:3011` | deleted both |
| `src/core/hooks/factions/nekro.py` | `nekro_player` | definition + unrelated local var in `tests/factions/test_deepwrought.py:534-537` | deleted definition; test untouched |

Changed files: the 16 `src/core/**` files above + `tests/test_pax_literal_guard.py`.

QA:

- `uv run ruff check <17 changed files>` — No issues found.
- `uv run mypy <17 changed files>` — Success: no issues found in 17 source files.
- `uv run mypy src` — No issues found.
- Targeted tests (serial): 20 test files covering the touched modules/factions
  (`tests/test_pax_literal_guard.py`, `tests/test_rules_hooks.py`, `tests/test_rules_hooks_points.py`,
  `tests/test_technology.py`, `tests/rulings_general/test_rulings_technology.py`,
  `tests/rulings_general/test_rulings_r_move_fracture.py`, `tests/test_pax_gate_plots.py`,
  `tests/factions/test_{empyrean,naaz,ralnel,arborec,nekro,bastion}.py`,
  `tests/factions/test_flows_{empyrean,naaz,ralnel,arborec,nekro}.py`, `tests/test_relics.py`,
  `tests/rulings_general/test_rulings_agendas.py`) — 670 passed.
- `uv run pytest -q -n 4 --ignore=tests/engine` — 11762 passed, 112 skipped, 1 failed:
  `tests/test_central_points.py::test_setattr_tylko_w_dozwolonych_modulach` on `core/battle.py:640/642/657`
  (unrelated file, not touched by this ticket, no uncommitted diff there).

Anti-vacuity: pure deletion with no behaviour change and no new test; guard change is removing a stale
allow-list entry, `tests/test_pax_literal_guard.py` passes.

Skipped: e2e (T-0748 running); full `ruff check src tests` / `mypy src tests` (ran changed files + `mypy src`
per orchestrator instruction).
