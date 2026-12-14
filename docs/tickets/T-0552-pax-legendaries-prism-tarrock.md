---
id: T-0552
title: PAX legendary planets Prism (tech swap) and Tarrock (agenda prediction)
status: open
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

In a PAX game: Prism's controller may, at the end of their turn, exhaust it and purge one of their non-faction,
non-unit-upgrade technologies to gain any other such technology with the same number of prerequisites (any colour,
prerequisites ignored), chosen in the Technology overlay. Tarrock's controller gets an offer right after an agenda is
revealed to exhaust it and publicly predict an outcome; if that outcome resolves, they draw 1 secret objective.

## Context

- Rules: `docs/rules/R60.md` entries for Prism and Tarrock (T-0549, incl. user decisions); texts
  `assets/planets/prism.json:27-28`, `assets/planets/tarrock.json:28-29`.
- Planets exist only in the PAX registry after T-0550.
- Pattern + guards as T-0551: `src/core/hooks/planets_legendary.py` (`_register_timed` `:88-149`, Avernus effect
  inputs `:827-850`), `tests/factions/test_flow_coverage.py:106-123`, `tests/test_activity.py`.
- Agenda reveal windows: `src/core/agenda_phase.py` and the after-reveal protective pause (T-0307 pattern,
  `src/core/reaction_pause.py`); outcome resolution in `agenda_phase.py`. Secret objective draw and technology
  gain / purge: use the central `core` functions (RULES 43.1a), no local mutation.
- UI: technologies are chosen only in `TechnologyOverlay`; an agenda outcome is chosen with the same outcome chips the
  voting window uses (reuse, do not rebuild).

## Steps

1. `src/core/hooks/planets_legendary.py` - Prism end-of-turn offer (inputs: purged tech, gained tech; legality per
   R60) and Tarrock after-reveal offer (input: outcome); prediction stored on the agenda state, checked at
   resolution, cleared after.
2. `src/core/activity.py` + `describeActivity.tsx` - Prism swap line; Tarrock prediction line (public) and result
   line.
3. Frontend: Prism picks in `TechnologyOverlay` (purge then gain), Tarrock outcome chips in its offer window - only if
   the generic offer UI cannot already do it.
4. `tests/test_legendary_planets.py` - Prism: same prerequisite count only, faction / unit upgrade refused, owned tech
   refused, prerequisites ignored; Tarrock: correct -> 1 secret objective, wrong -> none, agenda discarded -> none.
5. `tests/factions/test_flows_planets.py` - `@covers("planets:prism")`, `@covers("planets:tarrock")` scenarios.
6. `tests/test_activity.py` - the new lines.

## Done when

- Both abilities work in PAX through the API and the UI; tests green; coverage guards green; ruff + mypy + tsc clean.

## QA

```bash
uv run pytest -q tests/test_legendary_planets.py tests/factions/test_flows_planets.py tests/factions/test_flow_coverage.py tests/test_activity.py tests/test_agenda_phase.py
uv run ruff check src/core/hooks/planets_legendary.py src/core/activity.py
uv run mypy src/core/hooks/planets_legendary.py src/core/activity.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/technology
```

## Out of scope

- Silence, Echo, Domna (T-0551); lore (T-0553); bot use.
