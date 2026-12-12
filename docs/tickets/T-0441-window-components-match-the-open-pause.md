---
id: T-0441
title: Riftmeld (and any "Use" row) is offered only in the window its text names, never in an unrelated reaction pause
status: open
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
