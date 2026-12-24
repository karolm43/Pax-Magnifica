---
id: T-0911
title: The second research in one window shows what the engine will really accept
status: open
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

A player who researches two technologies with the Technology card sees, for the second one, exactly what is possible after the first: the right technologies are free to
pick, the right planets can pay, and nothing is offered that the game then refuses.

## Context

- Today the window guesses: `afterFirstResearch` (`frontend/src/domains/technology/techModel.ts:281`) rebuilds the options in the browser from the first pick. The engine decides differently in at least
  these cases (reviews of T-0878 and T-0902, read in the code):
  - a technology that becomes reachable with a planet only after the first pick stays `locked`;
  - Brother Omar's infantry and Riftmeld are still offered when the first pick spent the last unit;
  - Psychoarchaeology as the first pick does not open the exhausted planets for the second one;
  - the second window can offer a technology whose prerequisite is met only by a first pick that did not count, and the engine refuses it.
- Each was one more special case in the browser. The cause is that the rules are written twice, so the fix is one answer from the engine and not four more cases.
- Engine: `src/core/strategy_cards/technology.py` - `_research_with_cost` (`:45`), `_on_step` (`:74`), `_secondary` with Brilliant (`:113`), `_options` (`:343`, field `second`),
  `research_options` (`:138`). Reads: `GET /strategy/options` (`src/api/routers/strategy.py:73`).
- Window: `TwoResearchOverlay` in `frontend/src/domains/strategy/cards/Technology.tsx`. One window for both researches stays, and so does going back to the first pick.
- Rules: `docs/rules/R33.md`, `docs/rules/R62.md`; rulings `docs/rules_tirules/R_technology.md`, `docs/rules_tirules/R_technology_sc.md`.
- T-0905 removes the Propagation branch of `afterFirstResearch` and edits the same files. This ticket starts after it.
- Guards: `tests/test_actor_guard.py`, `tests/test_visibility.py`.

## Steps

1. `src/core/strategy_cards/technology.py`: one pure function that gives the options of the second research after a given first research, computed by doing the first one on a clone with the
   same code that plays it. A first pick the engine refuses gives the same message as playing it.
2. `src/api/routers/strategy.py`: a read-only request for it, for the player's own seat only. It commits nothing, broadcasts nothing, writes no Activity and no Undo step, and takes nothing
   from the random generator of the game.
3. `frontend/src/domains/strategy/cards/Technology.tsx`: the second stage uses that answer. While it loads, the window says so; an error is shown and the player can go back or finish without a second.
4. `frontend/src/domains/technology/techModel.ts`: `afterFirstResearch` and its tests go.
5. Tests: the four cases above, a planet that paid for the first, a specialty planet with and without Psychoarchaeology, Brilliant as a primary; for each, every technology offered as available is
   accepted by the engine as the second pick; the request changes nothing in the saved state; the window in vitest.

## Done when

- In all listed cases the second window offers exactly what the engine accepts.
- No rule about the second research is left in the browser.
- Playing both researches still is one submit and one Undo step.
- `## Result` has `### Anti-vacuity` for steps 1 and 3.

## QA

```bash
uv run pytest -q -n auto tests/test_technology.py tests/factions/test_jolnar.py tests/factions/test_rulings_jolnar.py tests/test_actor_guard.py tests/test_visibility.py tests/test_tickets.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/technology src/domains/strategy
npx vitest --run src/domains/technology src/domains/strategy src/domains/offers
```

## Out of scope

- The look of the technology screen, the wording of symbol sources (Analytical, Quantumcore: backlog).
- What Nekro sees (T-0905).
