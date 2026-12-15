---
id: T-0593
title: Setup web-data (my home planets, default placement, tech options, who is ready) and Activity lines
status: open
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

The setup window (T-0594) gets everything it needs from web-data: for the viewer - their home planets, the current
placement of their starting ground forces and structures, the starting-tech options and amount (when they must
choose), their two secret candidates; for everyone - who is ready. The Activity feed tells the table what happened:
"Sol places their starting infantry: 2 on Jord", "Winnu starts with Neural Motivator", "The Custodians token is placed
on Mecatol Rex", "Public objectives revealed: ...".

## Context

- Core from T-0592 (`SetupState.home_ready`, `tech_pending`, `set_home_setup`, auto Custodians + reveal).
- web-data setup payload: `src/api/web_setup.py` (`gameState.setup`: `pending`, `simultaneous`, `candidatesFor`,
  `candidates` - R45 §45.3 `docs/rules/R45.md:25`); strict projection in network games: private parts only to their
  owner (`src/core/visibility.py`); frontend type in `frontend/src/entities/data/types.ts` (`setup` on `GameState`).
- Starting units data: faction `startingFleet` via `src/core/faction_setup.py` `build_setup_plan` `:298-331`.
- Activity: `src/core/activity.py` (`derive_activity` `:2262`, label parsing; setup labels are new) +
  `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` + guard `tests/test_activity.py`
  ("every visible effect reaches the feed").

## Steps

1. `src/api/web_setup.py` - per viewer: `home: { planets: [{id, name}], placement: {planet: {infantry, mech, pds,
   spacedock}}, spaceOnly: [...], techOptions: [...], techAmount, techChosen: [...], ready }`; public `ready:
   [playerIds]`; drop the Custodians / reveal stage fields (keep `pending` = not ready).
2. `frontend/src/entities/data/types.ts` - matching `setup.home` / `setup.ready` types.
3. `src/core/activity.py` - entries for the home setup commit (placement per planet, chosen starting techs) and the
   automatic Custodians placement + Stage I reveal (reuse existing objective-reveal wording if present).
4. `describeActivity.tsx` - lines for the new actions (player names via `name(ctx, id)`, planets/techs via `Named`).
5. Tests: `tests/test_web_data.py` (viewer sees own home block, not another player's in a network projection);
   `tests/test_activity.py` (placement + tech + Custodians/reveal entries); a
   `+frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.setup.test.tsx` case per new line.

## Done when

- Payload and lines as above; projection hides other players' private setup; new tests red on HEAD.

## QA

```bash
uv run pytest -q tests/test_web_data.py tests/test_activity.py tests/test_game_setup.py
uv run ruff check src/api/web_setup.py src/core/activity.py
uv run mypy src/api/web_setup.py src/core/activity.py
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Setup UI (T-0594), core rules of setup (T-0592), the lobby (T-0595).
