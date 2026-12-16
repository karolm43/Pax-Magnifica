---
id: T-0593
title: Setup web-data (my home planets, default placement, tech options, who is ready) and Activity lines
status: done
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
   [playerIds]`; drop the Custodians / reveal stage fields (keep `pending` = players who have not yet kept
   their secret objective, i.e. `game_setup.pending_choosers` — not the complement of `ready`).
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

## Result

- `src/api/web_setup.py`: `build_setup_payload` now emits per-viewer `home` (`planets` with registry names,
  current `placement` per home planet as `infantry`/`mech`/`pds`/`spacedock` counts, `spaceOnly` starting unit types
  incl. Saar's Floating Factory, `techOptions`/`techAmount`/`techChosen` for choosing factions, `ready`), public
  `ready: [playerIds]` from `SetupState.home_ready`; dropped `custodiansPlaced` / `stage1Hidden` / `stage2Hidden`.
  `home` is only the viewer's own block in strict/network projection (`own_only`); `viewer` / single-screen subject
  picks `chooser or active_player_id`.
- `src/core/activity.py`: `setup:home:<player>` parses as `setup.home` (actor = player); emits one `setup_placement`
  fact per home planet with `units: {base_type: count}` (from the committed state, not just diffs); chosen starting
  techs stay the existing `tech` diff facts. Added `custodians_placed` fact on the automatic placement (setup
  finishing commit) and removed dead quiet prefixes `setup:custodians` / `setup:reveal-objectives`. Stage I reveal
  reuses the existing `objective_revealed` facts/wording.
- `frontend/src/entities/data/types.ts`: added `GameSetupHome`, `GameSetupPlanet`, `GameSetupPlacement` and optional
  `home` / `ready` on `GameSetup` (optional so the untouched `DecisionColumn.test.tsx` literal still type-checks;
  legacy fields kept in the type because `GameSetupOverlay.tsx` still reads them until T-0594).
- `describeActivity.tsx`: `setup.home` headline (player via `name`), `setup_placement` fact line (planet + units via
  `Named`), `tech` under `setup.home` reads "starts with <tech>", `custodians_placed` line/headline/tier.
- Tests: `tests/test_web_data.py` (home block, Saar spaceOnly, network viewer isolation + ready/techChosen),
  `tests/test_activity.py` (placement + tech; last commit Custodians + 2 revealed objectives),
  `+frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.setup.test.tsx`.
- QA:
  - `uv run pytest -q tests/test_web_data.py tests/test_activity.py tests/test_game_setup.py` -> 256 passed.
  - `uv run ruff check src/api/web_setup.py src/core/activity.py tests/test_web_data.py tests/test_activity.py` ->
    No issues found.
  - `uv run mypy src/api/web_setup.py src/core/activity.py tests/test_web_data.py tests/test_activity.py` ->
    No issues found.
  - `npx tsc --noEmit -p tsconfig.app.json` -> no errors.
  - `npx eslint src/entities/data/types.ts src/domains/game-shell/components/ActivityPanel/describeActivity.tsx src/domains/game-shell/components/ActivityPanel/describeActivity.setup.test.tsx`
    -> No issues found.
  - `npx vitest --run src/domains/game-shell/components/ActivityPanel` -> 189 passed.
  - Extra: `uv run pytest -q tests/test_network_game.py -k setup` -> 1 passed.
- Skipped: full backend suite / `tests/engine/` and frontend `npm run build` / e2e (not in ticket QA; another
  builder runs pytest in parallel).
- Notes / open questions:
  - `pending` stayed `game_setup.pending_choosers` (secret choosers), not the literal complement of `ready`: existing
    `tests/test_game_setup.py:144` and `tests/test_network_game.py:442` (out of T-0593 scope) assert `["p1"]` after
    one secret is chosen but before that player's home is placed. `ready` + `players` carry the public waiting list.
  - `GameSetupStage` was left as the legacy union (`SECRETS|CUSTODIANS|OBJECTIVES`) because adding `HOME` breaks
    `STAGE_TITLES: Record<GameSetup["stage"], string>` in `GameSetupOverlay.tsx`, which T-0594 owns.

### Anti-vacuity

- Web-data home/ready temporarily reverted (`"home": None`, `"ready": []` in `build_setup_payload`) -> failed
  `test_setup_home_payload_shows_viewer_home_and_drops_legacy_fields` (`tests/test_web_data.py:1212`
  `TypeError: 'NoneType' object is not subscriptable`),
  `test_setup_home_puts_saar_floating_factory_in_space_only` (`:1227`),
  `test_setup_home_payload_hides_other_players_home_in_network_projection` (`:1255` `assert None is not None`);
  restored -> 256 passed.
- Activity `setup:home` parse temporarily disabled -> failed
  `test_setup_home_commit_reports_placement_and_starting_tech` (`tests/test_activity.py:3645` `StopIteration`) and
  `test_last_setup_commit_reports_custodians_and_revealed_objectives` (`:3686` `StopIteration`); restored.
- Activity `custodians_placed` fact temporarily disabled (`if False and ...`) -> failed
  `test_last_setup_commit_reports_custodians_and_revealed_objectives` (`tests/test_activity.py:3695` `assert False`
  in `any(... cust_type ...)`); restored -> 256 passed.
- Frontend new `describeActivity` lines temporarily disabled (removed `setup.home` headline, disabled tech special
  case, removed `custodians_placed` / `setup_placement` fact cases) -> 3 of 4 tests failed:
  `describeActivity.setup.test.tsx:58` ("Setup Home" vs "Jace set up their home"), `:79` (headline),
  `:97` ("The Custodians token is placed on Mecatol Rex" missing); restored -> ActivityPanel 189 passed.

### Attempt 2

- Central points: `src/api/web_setup.py` now resolves the home system through
  `board_graph.home_positions_by_player` (registry-less fallback: `player.home_position`), and `_space_only_units`
  calls the new public `game_setup.expected_home_plan` (renamed from `_expected_home_plan`, internal callers
  updated; `src/core/game_setup.py` touched only for that extraction). Removed the duplicated placement split.
- `_HOME_PLACEMENT_KEYS` is derived from `FLEET_CODE_TO_BASE_TYPE` values filtered by
  `placement_of(base_type) is Placement.PLANET` instead of a hardcoded tuple.
- `home.techAmount` now reports the remaining `setup.tech_pending[player_id]` (authoritative per
  `default_starting_tech`); `tests/test_web_data.py` asserts it drops to `0` after the player chooses.
- Translated the new docstrings/comments in `src/api/web_setup.py` and the new setup types block/comments in
  `frontend/src/entities/data/types.ts` to English.
- `GameSetupStage` now includes `"HOME"`. Legacy fields stayed required (not optional) and a one-line
  `HOME: "Home setup"` entry in `GameSetupOverlay.tsx`'s `STAGE_TITLES` keeps `tsc` green; **T-0594 must render
  the HOME stage and drop `custodiansPlaced` / `stage1Hidden` / `stage2Hidden` from the type and overlay**.
- Ticket Step 1 amended: `pending` keeps `game_setup.pending_choosers` meaning (pending secret choosers), not
  the complement of `ready`.
- Asset check: no faction's home planets are split across two systems; every faction with home planets has them
  in a single system (Ghost/Crimson in their single off-board home per `OFF_BOARD_HOME`: Creuss 51 /
  Ahk'Creuxx 118). Only `neutral` has no home planets.
- QA:
  - `uv run pytest -q -n auto tests/test_web_data.py tests/test_activity.py tests/test_game_setup.py tests/test_network_game.py` -> 323 passed.
  - `uv run ruff check src/api/web_setup.py src/core/game_setup.py tests/test_web_data.py` -> No issues found.
  - `uv run mypy src/api/web_setup.py src/core/game_setup.py tests/test_web_data.py` -> No issues found.
  - `npx tsc --noEmit -p tsconfig.app.json` -> No errors found.
  - `npx eslint src/entities/data/types.ts src/domains/setup/GameSetupOverlay.tsx` -> No issues found.
  - `npx vitest --run src/domains/game-shell/components/ActivityPanel` -> 189 passed.
  - Skipped: full backend suite / `tests/engine/` and frontend build/e2e (not in ticket QA).
- Anti-vacuity: reverting `techAmount` to `faction.starting_tech_amount` temporarily failed
  `test_setup_home_payload_hides_other_players_home_in_network_projection` (`tests/test_web_data.py:1296`
  `assert 1 == 0`); restored -> 1 passed. The remaining Attempt 2 changes are behaviour-preserving refactors
  (central helper, public extraction, derived keys, docs/type text) except the `HOME` stage union, whose only
  runtime consumer is T-0594's overlay.
