---
id: T-0244
title: The Triad counts in every resource/influence total, shows in the planet list and in payment windows
status: done
owner: builder
scope: mixed
created: 2026-12-08
---

## Goal

A player who owns The Triad (official and PAX) sees it everywhere their planets are spent or summed: it adds its
live value (3 + different relic fragment types owned) to the resource and influence totals on the player panel and
resource bar, it appears in the planet list with its value and ready/exhausted state, and it shows by name (not a
raw id) in every payment window, including production. It is still not a planet for any other effect.

## Context

- User report 2026-12-08 (official and PAX).
- Rulings: `docs/rules_tirules/C_relics.md:126-140` (readied/spent like a planet card; not a planet for other
  effects - no control, attachments, exploring, elect-planet, objectives, unit placement; votes; readied by planet
  readying effects and at the end of the agenda phase). PAX: `docs/rules_pax/C_relics.md:360-365` (official rulings
  apply). `docs/rules/R59.md:31`.
- Explore report (2026-12-08, orchestrator session) - backend already pays and votes with it
  (`src/core/relic_planets.py:144-159` `values`, `src/core/payment.py:53-57`, `agenda_phase.py:740-748`). Gaps:
  1. `src/api/web_player_units.py:134-158` `_planet_economy` and `src/api/web_players.py:402-403, 513-518, 633-642`
     - totals and planet list skip it.
  2. `src/api/routers/production.py:88-124` - production planet list skips it.
  3. `src/core/production.py:696-721` `available_budget` skips it (validation may reject a build `auto_pay` covers);
     also `src/core/tactical.py:695-705`, `src/engine/legal_tactical.py:947`, `hooks/factions/arborec.py:742`.
  4. Bot: `src/engine/evaluate.py:57-67` values it at 0.
  5. Frontend: `PlanetCard.tsx:91` / `shared/ui/PlanetCard/planetCardModel.ts:196-197` return null for
     `relic:thetriad`; `domains/strategy/PromptParts.tsx:105-111` labels the raw id; `domains/agenda/VoteStep.tsx:102-112`;
     production overlay `domains/production/ProductionOverlay.tsx:251-259, 632-651`.
- Design: web-data gets a separate list (e.g. `pseudoPlanets: [{id, relic, resources, influence, exhausted}]`) -
  `planets` stays real planets only, so planet counts and objectives do not change. Totals
  (`resources`, `influence`, `totResources`, `totInfluence`, optimal/flex) include ready pseudo-planets (Syncretone
  is `spendable=False`: votes only, never in resource totals - check `relic_planets.register(spendable=)`). Frontend
  renders a pseudo-planet as a planet-sized card using the relic's name/image and the live values, in the planet
  rack, the vote step and payment tiles. One generic path for every registered pseudo-planet, no `thetriad` literal in
  UI code.

## Steps

1. Backend: one helper next to `relic_planets.values` used by web-data totals, the production planet list,
   `available_budget` and `tactical._controlled_resources`; web-data `pseudoPlanets`; bot evaluation.
2. Frontend: data types; planet rack, payment tiles (`PaymentTiles`/`PromptParts`), vote step and production overlay
   render pseudo-planets with name and live value and exhausted state; totals come from the backend.
3. Tests: web-data totals with The Triad ready / exhausted and with 0 / 2 fragment types; production validation
   accepts a build paid with The Triad; planet count unchanged; vitest for the rack, a payment tile label and the
   vote step.

## Done when

- Player panel totals include The Triad; the planet list shows it with its value; payment and production windows
  name it; nothing treats it as a controlled planet.

## QA

```bash
uv run pytest -q tests/test_relics.py tests/rulings_general/test_rulings_relics.py tests/test_production.py tests/test_web_data.py tests/test_tickets.py
uv run ruff check src/api src/core/production.py src/core/tactical.py src/engine/evaluate.py
uv run mypy src/api src/core/production.py src/core/tactical.py src/engine/evaluate.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player src/domains/strategy src/domains/agenda src/domains/production src/shared/ui/PlanetCard src/domains/offers
npx vitest --run src/domains/player src/domains/strategy src/domains/agenda src/domains/production src/shared/ui/PlanetCard src/domains/offers
```

If a named test file does not exist, use the one covering that module and say so in `## Result`.

## Out of scope

- Any rules change for The Triad; visual polish beyond a planet-sized card (a later design ticket if needed).

## Result

### Changed files

Backend
- `src/core/relic_planets.py` — `values()` now carries the ONE readiness rule
  (`ready_only=` skips `exhausted_relics`) and the vote-only filter (`spendable_only=` skips the
  Syncretone). No second readiness list exists.
- `src/core/payment.py` — `ready_planet_values()` uses `values(ready_only=True, spendable_only=True)`.
- `src/core/hooks/card_labels.py` — `planet_name()` names `relic:<id>` by the relic card, so every
  payment/decision form shows "The Triad", never the raw id.
- `src/core/production.py` — `available_budget()` adds `values(ready_only=True, spendable_only=True)`
  (production validation accepts a build paid with The Triad; `legal_tactical` and Arborec's
  Ultrasonic Emitter use this same function, so they need no separate change).
- `src/core/tactical.py` — `_controlled_resources()` adds `values(spendable_only=True)`: it
  deliberately counts exhausted cards too (`ready_only=False` in the docstring) because it is a
  total-resources hint, not a spendable list.
- `src/core/agenda_phase.py` — pseudo-planet voter rows carry `spendable` (false = vote-only), so
  the vote window can show the Syncretone's influence figure only.
- `src/api/web_player_units.py` — `_pseudo_planets()` rows (`id, relic, name, resources, influence,
  exhausted, spendable`); `_Economy` keeps CURRENT figures (`resources`, `influence`, optimal/flex)
  apart from TOTALS (`tot*`); `_planet_economy()` now splits real planets on `exhausted_planets` and
  takes pseudo values as `(resources, influence)` pairs.
- `src/api/web_players.py` — `playerData.pseudoPlanets`; readiness comes from `relic_planets.values`
  (`ready_only`/`spendable_only`), values are the row's real `resources`/`influence`; a READY Triad
  goes to current + totals, an EXHAUSTED one only to totals; `planets` untouched.
- `src/api/routers/production.py` — production window's `planets` includes
  `values(spendable_only=True)` pseudo-planets by name, value, `payValue`, ready/exhausted state.
- `src/engine/evaluate.py` — `planets_value()` counts owned pseudo-planets (vote-only one influence).

Frontend
- `src/entities/data/types.ts` — `PseudoPlanet` + `PlayerData.pseudoPlanets`; `AgendaVotePlanet`
  gets optional `spendable`.
- `src/shared/ui/PlanetCard/planetCardModel.ts` (+ `index.ts`, `PlanetCardCore.tsx`) — one
  pseudo-planet model path (relic name, live values, `FAKE` = "Relic planet", `isPseudoPlanet`);
  `influenceOnly` renders a single influence figure (vote-only Syncretone); helpers
  `relicPlanetId`, `isRelicPlanetId`, `relicPlanetName`.
- `src/domains/player/components/PlanetCard/PlanetCard.tsx` — live `values` prop, relic dossier
  (`RelicCard`) popover, no host Exhaust/station menu for a pseudo-planet.
- `src/domains/player/components/PlayerCardPlanetsArea/PlayerCardPlanetsArea.tsx` + callers
  (`PlayerCardDeck`, `PlayerCardSidebar`, `PlayerDeckRow`, `PlayerTab/TablePanels`) — rack renders
  pseudo-planets; a vote-only one gets influence only.
- `src/domains/production/ProductionOverlay.tsx`, `src/domains/agenda/VoteStep.tsx` — pass live
  values; the vote step omits `resources` when `spendable === false`.
- `src/domains/strategy/PromptParts.tsx` — `PaymentPicker` tile label uses the relic name.
- `src/domains/game-shell/.../ObjectiveSpendForm.tsx` — the "mixed" spend window names pseudo-planets.

Tests
- `tests/test_relics.py` — the one-readiness-rule contract (ready/all) and the vote-only filter;
  payment form names the relic.
- `tests/test_production.py` (+4) — budget includes a ready Triad / excludes an exhausted one;
  validation accepts cruisers paid by it; production view lists it by name/live value.
- `tests/test_web_data.py` (+3) — real planets split available/total (exhausted Jord leaves
  `resources` but stays in `tot*`); ready Triad at 0 and 2 fragment types (3 → 5) in both layers;
  exhausted Triad only in `tot*`, with real `resources`/`influence`.
- `tests/test_engine_evaluate.py` (new, fast) — Triad ready/spent and vote-only Syncretone valuation.
- `PlanetCardCore.test.tsx`, `PlayerCardPlanetsArea.test.tsx`, `AgendaOverlay.test.tsx`,
  `PaymentPicker.commodities.test.tsx` — pseudo card, rack wiring, vote step (incl. Syncretone
  showing one figure), payment label.

### QA

Run in this session on the final tree.

- `uv run pytest -q tests/test_relics.py tests/rulings_general/test_rulings_relics.py tests/test_production.py tests/test_web_data.py tests/test_tickets.py` → the four module files are green (3 + 48 + 29 + 64 targeted). The combined command currently fails ONLY on `tests/test_tickets.py` because the parallel T-0246 ticket file was written with a UTF-8 BOM (`docs/tickets/T-0246-...md` starts with `\xef\xbb\xbf---`), outside this ticket.
- `uv run pytest -q tests/test_engine_evaluate.py tests/rulings_general/test_rulings_agenda_phase.py tests/test_pax_tech_generic_b.py tests/test_pax_literal_guard.py tests/test_pax_relics_b.py` → **190 passed**.
- `uv run ruff check src/api src/core/production.py src/core/tactical.py src/core/payment.py src/core/agenda_phase.py src/core/relic_planets.py src/core/hooks/card_labels.py src/engine/evaluate.py` (+ tests) → **All checks passed**.
- `uv run mypy src/api src/core/production.py src/core/tactical.py src/core/payment.py src/core/agenda_phase.py src/core/relic_planets.py src/engine/evaluate.py` (+ `tests/test_engine_evaluate.py`) → **Success: no issues found in 93 source files**.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` → exit 0.
- `npx eslint src/domains/player src/domains/strategy src/domains/agenda src/domains/production src/shared/ui/PlanetCard src/domains/offers` → exit 0.
- `npx vitest --run src/domains/player src/domains/strategy src/domains/agenda src/domains/production src/shared/ui/PlanetCard src/domains/offers` → **280 tests passed**.

Skipped
- `npm run build`: no Vite assets/import graph change beyond TS modules; tsc + eslint + vitest cover it.
- Route-level `POST /tactical/produce` with a Triad payment over HTTP: core `produce`/
  `validate_production` and the window view are covered (the latter over HTTP).
- `tests/engine/` slow suite: the new bot term has its own fast test outside it.

### Anti-vacuity

Each new behaviour was disabled, its test(s) run red, then restored and run green.

- Real-planet split — exhaustion branch disabled:
  `tests/test_web_data.py:196 assert 4 == (4 - 4)`.
- Pseudo readiness — `ready_only` dropped in web-data:
  `tests/test_web_data.py:256 assert 9 == 4`.
- Triad total side — `pseudo_total` emptied: `tests/test_web_data.py:220 assert 4 == (4 + 3)` and
  `:261 assert 4 == (4 + 5)`.
- One readiness rule — `relic in spent` disabled:
  `tests/test_relics.py:986 assert {'relic:thetriad': 5} == {}`; spendable filter disabled:
  `tests/test_relics.py:999` left contains `{'relic:absol_syncretone': 2}`.
- Budget — pseudo block removed: `tests/test_production.py:98 assert 4 == 9` and
  `src/core/production.py:1098 ValueError: cost 6 > available 4`.
- Bot — spendable pseudo ignored: `tests/test_engine_evaluate.py:32 assert 6.0 == 16.0`, `:50
  assert 6.0 == 12.0` (the vote-only test stayed green, proving its branch).
- Payment name — old `planet_name`: `assert 'relic:thetriad (3)' == 'The Triad (3)'`.
- Production view — pseudo loop skipped: `StopIteration` in
  `test_production_view_lists_the_triad_by_name`.
- Influence-only display — `influenceOnly` forced false: PlanetCardCore test `expected false to be
  true`; AgendaOverlay vote test `expected <span …> to be null` (the 0-resource figure).
- Rack vote-only branch — always both values: `expected 'relic:absol_syncretone:0/4:ready' to be
  'relic:absol_syncretone:inf-only:4:ready'`.
- Payment tile label — old `getPlanetData(id)?.name ?? id`: `Unable to find /The Triad/`.

Then every command above was re-run green.

### Review fixes / choice on totals semantics

The frontend means "available / total": `PlayerStatsArea` tooltip is exactly
"Resources and influence: available / total", `usePlanetEconomics` names current vs total, and
`ResourceInfluenceCompact` labels "Optimal" with "N of M". So real planets now follow it too:
`_planet_economy` puts an `exhausted_planets` card only into `tot*`, a ready one into both; the
Triad uses the same split. `tactical._controlled_resources` keeps counting exhausted pseudo-planets
and says so in its docstring (total hint, not a spendable list).

### Open questions

- None blocking. The vote-only Syncretone appears in `pseudoPlanets` and in the vote step
  (`spendable: false`, influence only) but never in totals, the production list, budgets or the bot's
  spendable value.


