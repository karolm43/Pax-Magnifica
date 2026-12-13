---
id: T-0447
title: Custodia Vigilia's Favour reaches the holder when another player scores Imperial
status: open
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

When a rival plays Imperial and gains the Mecatol Rex victory point, the player holding Custodia Vigilia is
offered Custodian's Favour (gain up to 2 command tokens) and can still spend a gained token on Imperial's
secondary in the same strategic action. Today the primary step fails with HTTP 422 and the rival's point is
not scored at all.

## Context

- Card: `assets/planets/custodiavigilia.json:16-23` (Custodian's Favour: "Gain 2 command tokens when another
  player gains a victory point using the second clause of Imperial").
- Rulings: `docs/rules_tirules/F_keleres.md:58-73` - `custodia-vigilia/7` (tokens only for the Imperial Mecatol
  VP), `custodia-vigilia/8` (the holder may spend a gained token on Imperial's secondary in the same strategic
  action). `docs/rules_tirules/R_imperial.md:11-12`. Our summaries: `docs/rules/R60.md:23`, `docs/rules/R62.md:399-400`.
- Hook: `src/core/hooks/planets_legendary.py:751-770` - `IMPERIAL_VICTORY_POINT` AFTER, `decide=True`,
  condition scorer != holder (`:737-739`), amount `min(2, reinforcements)` (`:733-734`).
- Failing sequence (verified):
  1. `src/core/strategic_action.py:605` `submit_primary_step` -> `spec.on_step` -> `src/core/strategy_cards/imperial.py:99`
     `award_points`, `:101-104` `triggers.fire(state, IMPERIAL_VICTORY_POINT, AFTER, ...)` with the default
     `open_window=True`.
  2. `src/core/triggers.py:209-210` / `_decide` `:348-351` / `_publish_offers` `:374-379` create a mandatory offer
     and open a REACTION `pending_window`.
  3. `strategic_action.py:615-623` -> `_finish_primary` `:234-244` -> `timing.open_window(STRATEGY_SECONDARY)` ->
     `src/core/timing.py:84-85` raises "Another timing window is already open"; the API returns 422 and the clone
     (VP included) is discarded.
- The deferral pattern already exists for after-primary offers: `_finish_primary` fires with `open_window=False`
  (`strategic_action.py:225-228`) and opens the offers window via `open_offers_window` (`:231`, `:241`). Imperial
  is the only `triggers.fire` inside a strategy card's `on_step` (grep `src/core/strategy_cards`).
- Required order (ruling /8): the Favour offer is resolved BEFORE the strategy secondary window opens, so the
  holder can spend the new token on the secondary.
- Strict xfail to flip: `tests/factions/test_flows_planets.py:326-378` (`@covers("planets:custodiavigilia")`).
  Core tests that fire the event directly: `tests/test_legendary_planets.py:330-352`,
  `tests/factions/test_keleres.py:1436-1522`.
- Guards: `tests/factions/test_flow_coverage.py`, `tests/test_activity.py` (the token gain must stay visible).

## Steps

1. `src/core/strategy_cards/imperial.py:101-104` - fire `IMPERIAL_VICTORY_POINT` with `open_window=False`, so its
   offers are published without opening a window inside `on_step`.
2. `src/core/strategic_action.py` (`_finish_primary`, `:225-244`) - make sure offers published during the primary
   step open their window (via the existing `open_offers_window` path) before `STRATEGY_SECONDARY`, and that the
   secondary window opens once they are resolved. Reuse the after-primary path; no Imperial-specific branch.
3. `tests/factions/test_flows_planets.py` - remove the strict xfail; the scenario asserts: primary step 200, the
   rival scores 1 VP, the holder gets the Favour offer, accepts, tokens land in the chosen pool, then the holder
   follows Imperial's secondary paying with a gained token (ruling /8).
4. `tests/test_strategy_diplomacy_politics_imperial.py` - one test: Imperial primary with no Custodia holder still
   opens the secondary window directly (no regression).

## Done when

- `POST /strategy/primary-step` for Imperial succeeds while a rival holds Custodia Vigilia; the VP is scored.
- The Favour offer appears before the secondary window; after it is resolved the secondary window opens.
- The flow scenario passes without xfail; `### Anti-vacuity`: it fails with step 1 reverted.
- Activity shows the VP and the token gain (`tests/test_activity.py` green).

## QA

```bash
uv run pytest -q tests/factions/test_flows_planets.py tests/test_legendary_planets.py tests/factions/test_keleres.py tests/test_strategy_diplomacy_politics_imperial.py tests/test_strategic_action.py tests/test_activity.py tests/factions/test_flow_coverage.py
uv run ruff check src/core/strategy_cards/imperial.py src/core/strategic_action.py tests/factions/test_flows_planets.py tests/test_strategy_diplomacy_politics_imperial.py
uv run mypy src/core/strategy_cards/imperial.py src/core/strategic_action.py tests/factions/test_flows_planets.py tests/test_strategy_diplomacy_politics_imperial.py
```

## Out of scope

- The Favour amount when reinforcements run short (engine-derived `min(2, reinforcements)`, keep it).
- Other strategy cards, the hook itself, frontend. Backend restart is needed for manual play (note it in `## Result`).
