---
id: T-0939
title: Start from a situation - a fight, an agenda, a card or a relic on the table in half a minute
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

In the library, next to "Try it", the user opens "Start from a situation", chooses what to test (a space combat against a chosen faction, an invasion, a chosen agenda, or an ordinary turn with chosen cards, relics and technologies) and plays that moment at once in a
test game of its own. The game that was running is untouched and can be continued afterwards.

## Context

- User decision 2026-12-25: the menu is in the library beside "Try it" and starts a separate test game.
- **Card lab.** `src/api/routers/lab.py`: `GET /lab`, `POST /lab/load` (host only, 409 in a network game) opens a copy through `AppContext.load_copy` (`src/api/context.py:395`), outside `saves/`. `tests/test_lab.py` proves that saves are not touched.
  Frontend: `frontend/src/domains/library/labApi.ts`, `LabAction` in `ComponentsLibraryBody.tsx:208`. The saves come from the flow scenarios (`tests/lab_build.py`), so only what has a scenario with a snapshot can be tried; most agendas have none, because their
  scenarios never call the four helpers that take it (`tests/factions/flow_harness.py:214`).
- **What can build a table.** The ordinary new game (`src/core/new_game.py`), `src/core/board_edit.py` (`set_space_units` :151, `set_planet_units` :180, `edit_player` with relics :400, leaders :541, `set_player_hand` :562, tokens :591).
  `GodModePatch` has no agenda. Patterns: `frontend/e2e/tacticalScenario.ts:47`, `tests/hidden_walk_kit.py:68`.
- God-Mode bypasses the rules on purpose; the bot must never use it. Active content comes from `assets/enabled_sources.json` and the chosen content set.

## Steps

1. `+src/core/situations.py`: a pure function from a description to a state: content set, own faction, opponent's faction, kind, chosen cards, relics, technologies, units. It starts from the ordinary new game and `board_edit`, then goes the **ordinary** way into the
   moment (activate and move for a combat, commit for an invasion, reveal for an agenda), so that every "at the start of" window opens as in a real game. No second way of starting a combat or an agenda.
   Units default to a sensible fleet of both sides, taken from the data of the factions and not from fixed numbers.
2. `src/api/routers/lab.py`: `POST /lab/situation`, host only, not in a network game, started through the same copy as a lab save. What cannot be built is refused with a clear sentence (422), before the running game is replaced.
3. Agendas in the lab: a snapshot when an agenda scenario reaches its agenda, so "Try it" exists for them too.
4. Library: one window with the choices, built from the pickers and chips that exist; the last choice is remembered, "Again" starts the same situation anew. In a network game the button says why it is off. After the start the user plays the seat of their own faction.
5. Way back: the user sees how to return to the game that was running before. It is one click, or, if today's "Load game" is enough, the window says so.
6. `+tests/test_situations.py` and vitest cases of the window.

## Done when

- From the library to the first dice of a space combat against a chosen faction: at most five clicks.
- One test for each kind: the windows that a real game would open are there (for example cards "at the start of a space combat", votes for a chosen agenda), in the official and the PAX set.
- A card in the hand can be played by dragging when its moment is there; a relic and a technology work.
- The saves and the game before it are byte for byte the same after three situations.
- `## Result` has the list of risk cases and `### Anti-vacuity`; at most two final shots.

## QA

```bash
uv run pytest -q tests/test_situations.py tests/test_lab.py tests/test_actor_guard.py tests/factions/test_flows_agendas.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/library
npx vitest --run src/domains/library
npm run build
```

## Out of scope

- Network games, saving own situations under a name, a map editor, changes of the God-Mode menu.
