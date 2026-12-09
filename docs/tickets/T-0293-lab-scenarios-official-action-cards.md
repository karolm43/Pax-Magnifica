---
id: T-0293
title: Card lab - flow scenarios for a first batch of 14 official action cards
status: open
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

The Components library's "Try it" button (T-0282) appears on deck cards for the first time: 14 official action
cards, one per common timing window, each get an API flow scenario that leaves a lab save at the moment the card
can be played from hand. One click in the library opens the game with that card playable.

## Context

- Lab build: `tests/lab_build.py` collects every `@covers` key from `tests/factions/test_flows_*.py` (`:55-73`)
  and the harness saves the game the first time a scenario looks at `offers` / `available` / `playable` /
  `play_note` (`tests/factions/flow_harness.py`, `covers` at `:62`, save naming `:226-227`).
- Guard that blocks this today: `tests/factions/test_flow_coverage.py:102-108`
  (`test_covers_wskazuje_prawdziwe_komponenty`) accepts only faction component keys. Extend `known` with deck
  cards that exist in the registry catalog (`registry.catalog`, action cards category), so a typo still fails.
  `test_kazdy_interaktywny_komponent_ma_scenariusz` (`:82`) stays faction-only.
- Library key: `ComponentsLibrary.tsx:138` `labComponentKey` = `"<paxCategory>:<entry.alias>"`; T-0282's test
  uses `"action_cards:fs1"`. For a card with several copies, find which alias the library row carries and cover
  that one (write it in `## Result`).
- Cards (aliases from `assets/data/action_cards/action_cards.json`, source base):
  `fs1` Flank Speed (after you activate a system), `upgrade` Upgrade (after you activate a system with your
  ships), `mb1` Morale Boost and `s_retreat1` Skilled Retreat (start of a combat round), `dh1` Direct Hit
  (after SUSTAIN DAMAGE cancels your hit), `mjets1` Maneuvering Jets (before assigning SPACE CANNON hits),
  `parley` Parley (after another player commits units to your planet), `sabo1` Sabotage (when another player
  plays an action card), `distinguished` Distinguished Councilor (after you cast votes), and ACTION cards
  `ghost_ship`, `f_deployment` Frontline Deployment, `plague`, `messiah` Rise of a Messiah,
  `industrial_initiative`.
- Reuse existing setups: grep `tests/` for each alias first (action-card tests already build these windows);
  same client routes a player uses (hand, `playable`, play). Official content set (default registry).
- No new rule enters code; if a card cannot be reached by the routes, stop and set `blocked` with `## Question`.

## Steps

1. `tests/factions/test_flow_coverage.py` - `known` also accepts catalog deck-card keys (action cards first).
2. `+tests/factions/test_flows_action_cards.py` - one `@covers("action_cards:<alias>")` scenario per card above:
   reach the window, assert the card is `playable` for the holder, play it, assert one visible effect.
3. Build the lab locally and confirm the 14 keys are in the index (paste the count in `## Result`):
   `uv run python -m tests.lab_build`.

## Done when

- `tests/factions/test_flows_action_cards.py` has 14 scenarios, all green, each with one `@covers` key.
- The rebuilt `fuzz_reports/lab/index.json` contains the 14 `action_cards:` keys.
- A misspelt deck-card `@covers` key still fails `test_flow_coverage.py` (anti-vacuity).

## QA

```bash
uv run pytest -q tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py
uv run ruff check tests/factions
uv run mypy tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py
```

## Out of scope

- Other decks (agendas, relics, objectives, explores) and PAX action cards - later batches.
- Frontend (T-0282 already draws the button). Core changes.
