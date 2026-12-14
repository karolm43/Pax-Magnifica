---
id: T-0551
title: PAX legendary planets Silence, Echo and Domna (end-of-turn, map choices)
status: done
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

## Result

Implementation (R60 60.7, verbatim texts from `assets/planets/{silence,echo,domna}.json`):

- `src/core/hooks/planets_legendary.py` - three end-of-turn timed offers via `_register_timed`
  (extended with a `variant` parameter): Silence places 1 cruiser from reinforcements through
  `unit_ops.place_units` in a system with 1+ own ships (no offer when cruiser reinforcements are
  empty); Echo places a frontier token in any board system without a (non-station) planet and
  without a frontier token (`board_graph.ensure_system` + flag, HOOK-CANDIDATE comment - the
  setup-only `game_setup.place_frontier_tokens` is not a single-place setter); Domna moves 1 of
  the player's ships via `unit_ops.transfer_units` to a system adjacent through the central
  adjacency/wormhole layer (`board_graph.neighbors_for_player` on the bound/state grid) without
  another player's ships - one choice option per legal `(source|ship|destination)` move, so every
  form answer is legal by construction and transported units stay. All three register with
  `variant="uncharted_space"`: a DS planet is a NEW PAX component, and the variant gate
  (`variants.entry_active`) keeps a `variant=None` registration inactive in a PAX game - without
  this no offer ever appears. Card exhausts centrally (`exhaust.exhaust_legendary` in
  `_register_one`); illegal answers raise `ValueError` (422 via the offers endpoint).
- `src/core/activity.py` - new derived fact `legendary_ability` (planet, ship/frontier detail,
  target system, Domna's source system) from the newly-exhausted-card diff; needed because
  Domna's move nets to zero in the plain `units` totals.
- `frontend/.../ActivityPanel/describeActivity.tsx` - tier-1 headline + fact line per ability
  ("used Silence: placed 1 cruiser in …", "used Echo: placed a frontier token in …",
  "used Domna: moved 1 destroyer from … to …"). No other frontend change needed: the generic
  offer form already renders system-valued `choice` inputs as map picks (`optionKinds` /
  `GroupedMapField`: Silence/Echo options are plain positions, Domna's options group by source
  system; verified in `frontend/src/domains/offers/`), so the offers pop up automatically like
  the other legendary offers. Note: `frontend/src/entities/data/planets.ts` has no
  silence/echo/domna entries yet - the feed falls back to the prettified planet name; entity
  data for the DS tiles is outside this ticket's files.
- `tests/test_compliance_sweep.py` - silence/echo/domna removed from the T-0550 temporary
  DS-legendary exemption (prism/tarrock stay for T-0552).
- Tests: `tests/test_legendary_planets.py` (10 new: legal/illegal per planet, empty cruiser
  reinforcements -> no offer, official registry -> no offer, exhausted card -> no second offer,
  wormhole adjacency via token wormholes, carried units stay, save/load mid-offer round-trip),
  `tests/factions/test_flows_planets.py` (3 PAX API scenarios, `@covers("pax:planets:<id>")` -
  the prefixed key is required to credit the PAX set and to name a real component there),
  `tests/test_activity.py` (3 fact tests), `describeActivity.legendaries.test.tsx` (3 tests).

### Anti-vacuity

Production changes temporarily disabled by editing only my own files (no git), tests run, then
restored exactly:

- Backend: commented out Silence's `unit_ops.place_units`, Echo's frontier flag set, Domna's
  `unit_ops.transfer_units` and the `_legendary_ability_facts` extend in `activity.py`.
  `uv run pytest -q tests/test_legendary_planets.py -k "silence_places or echo_places or domna_moves" tests/test_activity.py -k "legendary or silence_places or echo_places or domna_moves"`
  -> **9 failed**, e.g. `test_domna_use_is_one_legendary_ability_line`: `assert entry is not None`
  (`tests/test_activity.py:3414`) and `test_silence_places_a_cruiser_with_own_ships_and_exhausts`,
  `test_echo_places_a_frontier_token_in_a_planetless_system`. After restoring: green (below).
- Frontend: both `legendary_ability` cases in `describeActivity.tsx` temporarily returned
  `null` -> `npx vitest --run .../describeActivity.legendaries.test.tsx` **3 failed** (headline
  no longer names the ability). After restoring: green.

QA (targeted, this session; full suite not run - another builder runs pytest in parallel):

- `uv run pytest -q tests/test_legendary_planets.py tests/factions/test_flows_planets.py tests/factions/test_flow_coverage.py tests/test_activity.py tests/test_actor_guard.py tests/test_compliance_sweep.py` -> **615 passed**.
- `uv run ruff check src/core/hooks/planets_legendary.py src/core/activity.py` (+ changed test files) -> all checks passed.
- `uv run mypy src/core/hooks/planets_legendary.py src/core/activity.py` -> success, no issues.
- frontend: `npx tsc --noEmit -p tsconfig.app.json` -> clean; `npx vitest --run src/domains/game-shell/components/ActivityPanel` -> **34 files, 146 tests passed**.
- Skipped: full backend suite (per instructions), `npm run build` (no imports/assets/Vite change), e2e.

Open questions: none. One naming note: the feed line uses the planet name ("used Silence")
because the frontend planet entity data has no DS legendary ability names yet (see above);
the backend fact carries the planet id for a future data-driven rename.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (Echo space-station decision kept - sourced in
R_space_stations.md:25 and R46 X6b):

- SHOULD_FIX (`planets_legendary.py`, `_domna_moves`): the destination check now excludes
  `NEUTRAL_PLAYER_ID` (`core/neutral.py:18`) alongside the owner - neutral (Guardian) ships
  are not "another player's ships", there is no neutral player (the `coexistence.players_on`
  precedent). New test `test_domna_allows_a_destination_with_only_neutral_ships`: a cruiser
  is placed into a system holding only a neutral destroyer, which stays put.
- NIT (adjacency): destinations are now enumerated over `board_graph.board_positions(state)`
  and filtered with the symmetric `board_graph.are_adjacent_for_player` (extra/cut adjacency
  read from both ends) instead of the one-directional `neighbors_for_player`; the docstring
  says why. The existing wormhole test still passes through the symmetric path.
- NIT (Echo station pin): new test `test_echo_allows_a_station_only_system_but_not_a_real_planet`
  - The Watchtower tile (117, sole planet entry is a space station) accepts Echo's frontier
  token while a real-planet system is rejected, citing R_space_stations.md:25 (and :30).

Anti-vacuity (attempt 2): temporarily removed `other != NEUTRAL_PLAYER_ID` and replaced the
station filter with `if planets:` (edit tool only, no git), then
`uv run pytest -q tests/test_legendary_planets.py -k "neutral or station_only"` ->
**2 failed** (`ValueError: Choose a valid option for: Ship to place in an adjacent system.`
at `src/core/offer_inputs.py:485` for Domna; the station system drops out of Echo's options).
Restored exactly; the two tests pass again.

QA (attempt 2, targeted):

- `uv run pytest -q tests/test_legendary_planets.py tests/factions/test_flows_planets.py tests/factions/test_flow_coverage.py tests/test_activity.py tests/test_compliance_sweep.py` -> **277 passed**. (`test_actor_guard.py` intentionally not run - another builder edits it for Milty.)
- `uv run ruff check src/core/hooks/planets_legendary.py src/core/activity.py tests/test_legendary_planets.py` -> all checks passed.
- `uv run mypy src/core/hooks/planets_legendary.py src/core/activity.py` -> success, no issues.
- Skipped: full suite, frontend QA (no frontend change in attempt 2), actor guard (parallel builder).
