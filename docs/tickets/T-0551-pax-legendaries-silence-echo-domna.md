---
id: T-0551
title: PAX legendary planets Silence, Echo and Domna (end-of-turn, map choices)
status: open
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

In a PAX game, the controller of Silence, Echo or Domna gets an offer at the end of their turn while the card is
ready: Silence places 1 cruiser from reinforcements in a system with one of their ships; Echo places a frontier token
in a planetless system without one; Domna moves 1 of their ships to an adjacent system without other players' ships.
Every choice is made on the map; the card exhausts; the Activity feed shows what happened.

## Context

- Rules: `docs/rules/R60.md` entries for Silence, Echo, Domna (T-0549, incl. user decisions on Domna / Echo);
  texts `assets/planets/{silence,echo,domna}.json`.
- Planets exist only in the PAX registry after T-0550.
- Pattern: `src/core/hooks/planets_legendary.py` - timed optional offers `_register_timed` / `_register_one`
  (`:88-149`, `covers=f"planets:{planet_id}"`, `exhaust.exhaust_legendary`), examples Mallice `:172-178`, Hope's End
  `:297-303`, Emelpar `:448-454`; effect with inputs: Avernus `:827-850` (`register_effect_inputs` +
  `register_effect`), `docs/rules/R60.md:7`. Find an existing "end of your turn" timed hook in that file or
  `docs/ARCHITEKTURA_KODU.md` §3a before adding a timing.
- Central points (RULES 43.1a): unit placement, tokens (frontier), exhaust - use the existing core functions, no
  local mutation.
- Guards: `tests/factions/test_flow_coverage.py:106-123` (each `covers=planets:<id>` needs an `@covers` scenario in
  `tests/factions/test_flows_planets.py`), `tests/test_activity.py` + `core/activity.py` +
  `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `tests/test_actor_guard.py`.
- UI: systems are picked only on the map; the offer pops up automatically (AGENTS.md). If the generic effect-input UI
  already supports "pick a system" / "pick a unit", only wire it; otherwise extend it minimally and list it in Result.

## Steps

1. `src/core/hooks/planets_legendary.py` - three offers with inputs and legality (Silence: cruiser in
   reinforcements, target has 1+ own ship; Echo: target has no planets and no frontier token; Domna: own ship, target
   adjacent incl. wormholes, no other player's ships, transported units stay).
2. `src/core/activity.py` + `describeActivity.tsx` - one line per ability.
3. `tests/test_legendary_planets.py` - legal / illegal cases per planet, exhausted card gives no offer, official
   registry has no offer.
4. `tests/factions/test_flows_planets.py` - one `@covers("planets:silence")`, `echo`, `domna` API scenario each
   (offer appears at end of turn, map choice, result on the board).
5. `tests/test_activity.py` - the three lines.

## Done when

- The three offers appear for their controller at end of turn in PAX, resolve correctly and exhaust the card.
- Tests above green; flow and ruling coverage guards green; ruff + mypy + tsc clean.

## QA

```bash
uv run pytest -q tests/test_legendary_planets.py tests/factions/test_flows_planets.py tests/factions/test_flow_coverage.py tests/test_activity.py tests/test_actor_guard.py
uv run ruff check src/core/hooks/planets_legendary.py src/core/activity.py
uv run mypy src/core/hooks/planets_legendary.py src/core/activity.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Prism and Tarrock (T-0552); lore (T-0553); bot use of these abilities.
