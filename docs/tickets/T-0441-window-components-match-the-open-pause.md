---
id: T-0441
title: Riftmeld (and any "Use" row) is offered only in the window its text names, never in an unrelated reaction pause
status: done
owner: builder
scope: mixed
created: 2026-12-12
---

## Goal

During a reaction pause (e.g. "commodities replenished"), the Decisions panel offers only components whose
timing matches that moment. Riftmeld ("When you research a unit upgrade technology") never shows a "Use" button
outside research.

## Context

- Finding N8 first half (`docs/audit/2026-12-09/WINDOWS_REVIEW.md:68`), shot 07.4
  `heldPlay|pendingWindow=REACTION|reactionPause=economy.commodities_replenished.when` (PAX game).
- Card text: `assets/data/abilities/pok.json:36-41` (window "When you research a unit upgrade technology");
  PAX list entry `assets/data/abilities/project_pi.json:513` - check whether the PAX variant differs.
- Hook: `src/core/hooks/factions/cabal.py:243-248` - only a PERMIT on `POINT_TECHNOLOGY_CAPTURED_SKIP`
  (`rules_hooks.py:520`, used in research `technology.py:287,1267`). No `window_use` registration; mode derivation
  `src/core/faction_components.py:263-270` gives "passive"; `available_now` filters non-window modes (`:639`).
  So today's backend should not list it - the explore pass could not explain the shot.
- Generic paths that can show a "Use" row beside any pause:
  1. `frontend/src/domains/offers/AbilityPrompts.tsx:238-259` - renders every `available-now` moment
     (`Use ${row.name}` `:254`) with no check against the open pause's event; fetched from
     `GET /bot/faction-component/available-now` (`:90-100`).
  2. `src/api/web_game.py:201-217` `_window_components` - gated only on pause/held play/combat presence.
- Correct scoping examples: `src/core/hooks/factions/jolnar.py:526-533` (Doctor Sucaban `window_use` blocker),
  `letnev.py:180` (Munitions Reserves).
- Tests: `tests/factions/test_cabal.py:508-524` (ruling `abilities:riftmeld#1`); flow guard
  `tests/factions/test_flow_coverage.py`.

## Steps

1. Reproduce first: build the 07.4 state (sweep key above; PAX sources; Cabal seat) in a test and query
   `available_now` / web-data `windowComponents`. Record in `## Result` which path produced the Riftmeld row.
2. If reproduced: fix at the central point (the `available_now` / `_window_components` filter or the missing
   `window_use` blocker for that component), not with `if faction ==`. The component may appear only when its
   window matches the live pause/step.
3. Whether reproduced or not: `tests/factions/test_cabal.py` - new test: during a commodities-replenished pause,
   Riftmeld is not in `available_now` nor web-data window components; during unit-upgrade research it still works
   (existing test).
4. If the frontend path (1) is the cause, filter rows in `AbilityPrompts.tsx` by the backend's eligibility only
   (no rule logic in the frontend) and add a vitest.

## Done when

- The new test is green; Riftmeld absent in the 07.4 state; research behaviour unchanged.
- If not reproducible on today's code, `## Result` says so with the test as the regression guard.

## QA

```bash
uv run pytest -q tests/factions/test_cabal.py tests/test_faction_components.py tests/factions/test_flow_coverage.py
uv run ruff check src/core/faction_components.py src/api/web_game.py src/core/hooks/factions/cabal.py tests/factions/test_cabal.py
uv run mypy src/core/faction_components.py src/api/web_game.py src/core/hooks/factions/cabal.py tests/factions/test_cabal.py
```

## Out of scope

- Two banners stacked (T-0434). Riftmeld's research effect.

## Result

Reproduction (shot 07.4 state built in a probe: Cabal seat with a captured cruiser,
`reaction_pause=economy.commodities_replenished.when` + a held play, both content sets):
**today's Riftmeld never lists** - its mode is `passive` (PERMIT only, no `window_use`),
so `available_now`, web-data `_window_components` and `_reaction_options` are all empty
in both official and PAX (`project_pi.json:513` reuses the same pok Riftmeld; no PAX
variant). The PAX entry differs in nothing relevant. So the exact shot-07.4 row is not
reproducible on today's backend, and neither frontend "Use" path
(`AbilityPrompts.tsx`, `reactionPlayables.ts`) invents rows - both render only
`available-now` rows.

The structural leak behind the finding is real, though: `available_now` listed *any*
playable window component during *any* open pause, whatever its own window. Probe with a
temporary always-`None` `window_use` for Riftmeld: rows appeared in `available_now`,
`_window_components` and `_reaction_options` beside the commodities pause.

Fix (central, no faction check): in `faction_components.available_now`, when a reaction
pause is open, a non-standing window component is offered only if its own classified
window point belongs to the pause's group (`_in_pause_group`, the same T-0353 predicate
used for queue scoping; unclassified components keep its moment fallback; standing
phase-long windows stay offered). `play` legality is unchanged - only the automatic
offer/banner rows are scoped. `_window_components` inherits this via `available_now`;
`src/api/web_game.py` needed no change.

Changed files: `src/core/faction_components.py` (the filter),
`tests/factions/test_cabal.py` (new parametrized test over official + PAX: passive
Riftmeld absent from all three surfaces in the 07.4 state; with a temporary
`window_use` it lists with no pause and inside a `technology.research` pause but not
beside commodities; existing research ruling test unchanged and green).

QA:
- `uv run pytest -q tests/factions/test_cabal.py tests/test_faction_components.py tests/test_web_data.py tests/factions/test_flow_coverage.py` - 123 passed.
- Neighbours: `uv run pytest -q tests/factions/test_nomad.py tests/test_reaction_pacing.py tests/test_reaction_window.py` - 84 passed.
- `uv run ruff check src/core/faction_components.py tests/factions/test_cabal.py` - clean.
- `uv run mypy src/core/faction_components.py tests/factions/test_cabal.py` - clean.
- Skipped: frontend QA (no frontend change in scope; the frontend-cause branch of the ticket was not needed), full suite.

### Anti-vacuity

Disabled the new filter in `available_now` (`if False and not _in_pause_group(...)`, own
file edited only), ran the new test:
`test_riftmeld_not_offered_outside_its_research_window` FAILED in both parametrizations -
`tests/factions/test_cabal.py:581: AssertionError: assert [{'player_id': ... 'Riftmeld', ...}] == []`
(and the `_window_components` row appeared pre-fix in the probe). Restored the filter:
3 passed (both parametrizations + the existing research ruling test).
