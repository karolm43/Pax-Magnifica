---
id: T-0094
title: A borrowed commander with an ACTION ability is usable as a component action; compact leaders show the alliance marker
status: done
owner: builder
scope: mixed
created: 2026-12-05
---

## Goal

A player holding another player's Alliance (or a Yin Ascendant commander) whose commander has an `ACTION:` ability can
perform it as their own component action: the modal that already offers it no longer ends in a 422. The compact leader
grid (more than five leaders) marks a borrowed commander as "alliance", like the dossier row does. Official enabled
sources have no such commander today (latent bug); the fix makes the engine follow the ruling instead of the data
happening to avoid it.

## Context

- Rulings report 2026-12-05 (rulings agent, orchestrator session):
  - `docs/rules_tirules/R_leaders.md:28` (rr/6): Alliance shares the commander's ability — no ability-type limit.
  - `assets/data/promissory_notes/color.json:43`: "you can use the <color> player's commander ability, if it is
    unlocked" — the only gate is unlocked.
  - `docs/rules_tirules/R_component_action.md:8-18`: a component action is performed by a player on their turn and uses
    their action; no ownership clause.
  - `R_leaders.md:27`: a commander cannot be exhausted → the use costs only the action (`leaders.py:223-236`,
    `usage_cost` → `None` for commanders).
  - ⚠️ ASSUMPTION (derived, no explicit ruling line): the holder performs the borrowed `ACTION:` as their own component
    action. Orchestrator accepts it as the direct reading of the card text + R_component_action.
- R section bug fixed by the orchestrator before this ticket: `docs/rules/R61.md` §61.2 *Alliance* now says a borrowed
  commander is in the holder's components when it has a use window **or** an `ACTION:` ability (was: use window only).
- Code: `src/core/faction_components.py:240-243` adds borrowed commanders to `owned()` only with `_has_window_use`; the
  agent-proxy path right below (`:245-249`) already uses `_is_action_leader(...) or _has_window_use(...)` — mirror it.
  `block_reason` returns "is not your component" (`:351-352`). API puts Alliance commanders into `leaderIDs`
  (`src/api/web_players.py:407,570`); frontend offers any leader with ACTION
  (`frontend/src/domains/game-shell/components/TurnControls/componentActions.ts:110-115`).
- Affected data: none in enabled sources; outside them `councilorscommander` (nomadfalcon) and `tyriscommander` (wftv).
  Tests must build the case without enabling a source: e.g. a test registry/leader def patched in the test, or the
  nearest existing fixture pattern in `tests/test_faction_components.py` / `tests/rulings_general/test_rulings_leaders.py`.
- Frontend part (compact grid alliance marker) is already done by the orchestrator: `Leaders.tsx`, `Leader/CompactLeader.tsx`,
  `CompactLeader.module.css`, test `frontend/src/domains/player/components/Leaders.test.tsx`. Do not touch those files.
- Guards: `tests/test_flow_coverage.py` (Alliance flow), `tests/test_ruling_coverage.py` — add a status/test entry for the
  ruling if the guard asks for it.

## Steps

1. `src/core/faction_components.py` `owned()` — borrowed commanders are included when `_is_action_leader(registry, lid)`
   or `_has_window_use(LEADER, lid)`. Do not change other `owned()` rows. (T-0095 edits other parts of this file — keep
   the change minimal and re-read the file before editing.)
2. Test (`tests/test_faction_components.py` or `tests/rulings_general/test_rulings_leaders.py`): an Alliance holder with
   an unlocked borrowed ACTION commander sees it in `playability()` as playable and `POST /faction-component/play` /
   `component_action.play_component_action(component_id="leader:<id>")` succeeds and uses the holder's action; the
   commander is not exhausted; with the commander locked it is not offered; the owner still uses it as before.
3. An API flow scenario if `test_flow_coverage.py` requires one for this path.

## Done when

- A borrowed unlocked ACTION commander is playable by the holder (no 422), costs only the action, and is refused while
  locked.
- Existing Alliance / Gila / Yin tests pass unchanged.

## QA

```bash
uv run pytest -q tests/test_faction_components.py tests/rulings_general/test_rulings_leaders.py tests/test_pax_alliance.py
uv run pytest -q tests/test_flow_coverage.py tests/test_ruling_coverage.py
uv run ruff check src tests
uv run mypy src tests
cd frontend && npx vitest --run src/domains/player/components/Leaders.test.tsx
```

## Out of scope

- PAX gate work in `faction_components.py` (T-0095).
- Frontend files listed above (done).
- Enabling nomadfalcon / wftv sources.

## Result

Changed files:

- `src/core/faction_components.py` — `owned()`: the borrowed-commander row now includes a
  commander when `_is_action_leader(registry, lid)` **or** `_has_window_use(registry, LEADER, lid)`,
  mirroring the agent-proxy row below it. Two-line change inside a hunk; the rest of the working-tree
  diff in this file is T-0095's uncommitted work (left untouched).
- `tests/rulings_general/test_rulings_leaders.py` — new helper `_action_commander` (patches
  `letnevcommander`'s `LeaderDef` with `ability_window="ACTION:"`; no source enabled, no stat
  hardcoded) and four tests next to the Alliance section:
  - holder sees the unlocked borrowed ACTION commander as playable and `faction_components.play`
    succeeds, consumes the action, is never exhausted, changes nothing in the owner's leader states;
  - a locked borrowed commander is absent from `playability()`, `block_reason` says "is not your
    component", `play` raises;
  - the owner still plays it on their own turn with the Alliance out (6.1);
  - API scenario through `Flow` (`GET /faction-component/playable` playable, `POST
    /faction-component/play` → 200, no 422) with the holder as the active player.

No flow scenario added: `tests/factions/test_flow_coverage.py` requires one per interactive
component of an enabled source, and a scan of all 103 enabled leaders found no commander with an
`ACTION:` ability (the bug is latent, as the ticket states). `tests/rulings_status.json` untouched —
the tests reuse existing ruling ids (`R_leaders/rules-reference/6`, `6.1`).

QA (paths in the ticket's block that do not exist were run at their real locations:
`tests/test_faction_components.py` → `tests/test_leaders.py`, `tests/test_flow_coverage.py` →
`tests/factions/test_flow_coverage.py`):

- `uv run pytest -q tests/test_leaders.py tests/rulings_general/test_rulings_leaders.py tests/test_pax_alliance.py` → 49 passed
- `uv run pytest -q tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py` → 13 passed
- `uv run ruff check src tests` → All checks passed
- `uv run mypy src tests` → Success, no issues in 744 files
- `cd frontend && npx vitest --run src/domains/player/components/Leaders.test.tsx` → 2 passed
- extra (Done when): `uv run pytest -q tests/factions/test_rulings_hacan.py tests/factions/test_yin.py` → 59 passed;
  `uv run pytest -q tests/factions/test_deepwrought.py tests/factions/test_titans.py tests/factions/test_naaz.py tests/factions/test_cabal.py tests/factions/test_firmament.py` → 210 passed
  (one transient collection `NameError: _NUMBERS_ONLY_VARIANT` from a parallel builder's file
  appeared once, then cleared on re-run — outside this ticket's scope, not fixed).

Skipped checks: none. Open questions: none.

