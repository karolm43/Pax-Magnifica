---
id: T-0028
title: Keep the tournament report when a player is eliminated and fix three rare stalls
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

A tournament always ends with its report, also when a player was eliminated or one game crashed, and
the failures found by the last long run are gone.

## Context

Found on commit 08d08e5f by a 72-match tournament (`--bots greedy,random,first --games 6 --players 4
--seed 101`) and 12 fuzzer games:

1. `src/arena/report.py::build_report` -> `KeyError: 'p2'`: an eliminated player is no longer in
   `state.players` (RULES.md elimination), so `match.py` writes no `seat_vps` / `seat_ranks` for the
   seat. After 45 minutes the whole report was lost.
2. One arena match stalled in round 6: `arena_reports/final/failures/match_seed106-s0-r1.json`.
3. Fuzzer stall: `uv run python -m tests.engine.fuzz --replay 4 --scenario agenda` - window
   SPACE_CANNON, `p2` (ghost) has to assign 1 Space Cannon hit and no candidate is accepted
   (`fuzz_reports/fuzz_agenda_seed4.json`).
4. Fuzzer mismatch: `--replay 5 --scenario cards` - `tactical_move`: `last_move.anomalies.307` is
   `['GRAVITY_RIFT']` in the catalog result and missing over HTTP (or the reverse). The two paths use a
   different grid: the server's `current_grid` is synchronised with the state's tokens, the engine
   context may not be (`fuzz_reports/fuzz_cards_seed5.json`). If the anomaly is a placed token, the
   arena and simulations may play on a stale map, so find which side is right for movement too.
5. Warning in workers: `revealed_secrets` holds `''` instead of a list -
   `engine/simulate._pad_private` pads dictionary fields with a string.
6. The generator's default was refused by core twice: `production_skip` for a mandatory grant (Sling
   Relay) and `agenda_continue` while another player is over the hand limit.

## Steps

1. `src/arena/match.py`, `report.py` - an eliminated seat counts as played: 0 VP and the shared last
   rank, no win. The raw match results are written to the JSON file before the report is built, and a
   failure in the report keeps that file and says where it is.
2. Reproduce 2-4 from the files, fix the cause in the right layer (rule enumerator in core, generator
   in engine, grid synchronisation in the context), not with a special case.
3. `src/engine/simulate.py` - pad values of the right type per field.
4. `src/engine/legal.py` - do not offer the two refused defaults; offer what core waits for.
5. Tests: `tests/engine/test_arena.py` (eliminated seat, report crash keeps the results),
   `test_simulate.py`, `test_legal_windows.py`, plus the test file of each core module you fix.

## Done when

- The stalled match replays to a valid end or past the stall; both fuzzer replays finish clean.
- A crafted match with an eliminated player gives a complete report.

## QA

```bash
uv run pytest -q -n 4 tests/engine/test_arena.py tests/engine/test_simulate.py tests/engine/test_legal_windows.py tests/test_central_points.py tests/test_tickets.py
uv run python -m src.arena --replay arena_reports/final/failures/match_seed106-s0-r1.json --out arena_reports/replay
uv run python -m tests.engine.fuzz --replay 4 --scenario agenda
uv run python -m tests.engine.fuzz --replay 5 --scenario cards
uv run pytest -q -n auto --dist worksteal
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- New features, bot strength, frontend.

## Result

Status: `review`. Everything in this ticket is implemented and verified; the ONE red test is not code:
`tests/test_tickets.py::test_ticket_ids_are_unique` reports the duplicate id `T-0028`, because this
ticket was created while the committed `T-0028-table-presence-relay.md` already used that id.
`docs/tickets/README.md` forbids renumbering, so the fix is the orchestrator's: rename this new,
uncommitted ticket (next free id is T-0028) before committing.

### Root cause per item

1. **Report crash (`KeyError: 'p2'`).** Elimination removes the player from `state.players` (RULES.md
   66.3), so `play_match` wrote no `seat_vps`/`seat_ranks`/`seat_wins` for that seat and
   `build_report` indexed it. `rank_seats(state, extra_seats=...)` now ranks an eliminated seat at 0 VP
   with the shared last rank; `play_match` reports EVERY seat (win 0.0); `report.py` reads seats through
   `_seat_vp`/`_seat_rank`/`_seat_win`, so a hole still counts and never crashes. `__main__` writes the
   raw results first (`raw_<games>g<players>p_seed<seed>_<stamp>.json`, itself `--replay`-able), then
   builds/prints/writes the report and deletes the raw copy on success; a report crash keeps the file,
   prints its path (stderr) and exits 1.
2. **Arena stall (seed 106, round 6).** The combat was parked in `TRIGGERS` with
   `resume = "round_end:ASSIGN"`; the offer that parked it (`of113`, a requested agent deal) LAPSED
   during another player's step: `cooperative.expire` -> `triggers.set_aside_offer` ->
   `triggers.decline_offer`, which never calls `battle.resume_after_triggers`. Only an ANSWERED offer
   resumed a parked combat, so nobody could move. Fix: `battle.resume_parked` (called from
   `step_settle` after every step, like `release_sustain_hold`) continues a parked combat when no
   offer, window or protective pause is left. RULES.md 56.3 updated.
3. **Fuzz agenda seed 4 (SPACE_CANNON, `p2` ghost).** The pending hits belonged to the NEUTRAL group;
   core asks the SPEAKER (`neutral.decision_maker`), the generator only asked `pending.target`, so no
   seat had a candidate. `SpaceCannonAssign` gained `target` (whose units take the hits), the generator
   asks the decision maker and plans from the target's variant, `_sc_assign` passes `decider`, and the
   HTTP body sends `faction: target or player_id` (the neutral branch already existed in the router).
4. **Fuzz cards seed 5 (`last_move.anomalies.307`).** `cabal._grid` syncs a Dimensional Tear onto the
   grid it is HANDED, and `board_graph.bind_grid_provider` handed it the app's cached `current_grid`;
   the catalog path therefore saw the rift and the HTTP path (same cache, already mutated) did not.
   The provider now hands out `current_grid.copy()`. `core.state_grid.sync_layers` is now the ONE layer
   list: the server context and `simulate.Table.apply` both use it, so the arena and the playouts no
   longer move on the map of their first step. Both sides are right for movement: the anomaly belongs
   to the state at the moment of the move.
5. **`revealed_secrets` = `''`.** `_pad_private` wrote the neutral string into dict fields; each dict
   entry is now padded with a value of the field's own type (`revealed_secrets` -> `[]`,
   `plot_identities` -> `""`).
6. **Two refused defaults.** `production_skip` is no longer offered for a mandatory grant (Sling
   Relay) - only the production orders core waits for; `agenda_continue` is not offered while anyone is
   over the action-card hand limit. The hand count is public but `hand_limit.action_card_excess` read
   only the private list (empty in a projection); it now counts `hidden_card_counts["action_cards"]`
   too (`hand_limit.action_card_count`).

### Changed files

- `src/arena/match.py`, `src/arena/report.py`, `src/arena/__main__.py`
- `src/core/state_grid.py` (`sync_layers`), `src/core/battle.py` (`resume_parked`),
  `src/core/step_settle.py`, `src/core/hand_limit.py` (`action_card_count`)
- `src/api/context.py` (grid provider copy), `src/api/bot_http.py` (Space Cannon assign target)
- `src/engine/simulate.py` (`_pad_private` types, `Table.apply` grid sync), `src/engine/legal.py`
  (the two defaults), `src/engine/legal_tactical.py` (neutral assign), `src/engine/actions_tactical.py`
  (`SpaceCannonAssign.target`, `decider`)
- Tests: `tests/engine/test_arena.py`, `tests/engine/test_simulate.py`,
  `tests/engine/test_legal_windows.py`, `tests/test_battle.py`, `tests/test_hand_limit.py`
- Docs: `docs/rules/R56.md` (56.3: the step settle resumes a parked combat), this ticket.

Adjacent files needed by the ticket's step 2 (not in its file list): `src/engine/actions_tactical.py`
and `src/api/bot_http.py` - the assign action must carry the target for catalog/HTTP parity.

### QA (all run in this session)

- `uv run pytest -q -n 4 tests/engine/test_arena.py tests/engine/test_simulate.py tests/engine/test_legal_windows.py tests/test_central_points.py tests/test_tickets.py`
  -> `1 failed, 56 passed in 54.13s`; the failure is only `test_ticket_ids_are_unique` (duplicate
  `T-0028`, see above).
- `uv run python -m src.arena --replay arena_reports/final/failures/match_seed106-s0-r1.json --out arena_reports/replay`
  -> the match now ends by victory: `Ended by victory: 1, at the round cap: 0, invalid: 0`;
  `Report: arena_reports\replay\replay_seed106-s0-r1.json`; exit code 0. (Before the fix:
  `stalled - round 6 ... combat: resolving combat`.)
- `uv run python -m tests.engine.fuzz --replay 4 --scenario agenda` -> `1 games, 545 steps, 0 failed`,
  exit 0 (the Space Cannon window now resolves: `space_cannon_assign: 1`).
- `uv run python -m tests.engine.fuzz --replay 5 --scenario cards` -> `OK seed=5 cards players=5 round=4
  steps=491`, `1 games, 491 steps, 0 failed`, exit 0 (no `last_move` mismatch).
- `uv run pytest -q -n auto --dist worksteal` -> `1 failed, 6595 passed, 112 skipped in 191.73s`; the
  same duplicate-id failure, nothing else.
- `uv run ruff check src tests` -> `All checks passed!`
- `uv run mypy src tests` -> `Success: no issues found in 731 source files`

### Open questions

1. **Ticket id.** `T-0028` is used twice (this file and the committed `T-0028-table-presence-relay.md`).
   The guard is part of this ticket's QA and cannot go green without a rename; the README forbids
   renumbering. Decision needed before the commit: rename this file to `T-0028-final-tournament-findings.md`
   (and its `id:`), or another scheme.
2. **New generator finding (not in this ticket).** With the stall gone, `--replay 4 --scenario agenda`
   runs 112 steps further and reports a THIRD refused default:
   `first_rejected: action_card_play 'distinguished' -> "Representative Government: players cannot cast
   additional votes"`. `action_cards.playability` does not gate that law; that is a rule-gating gap of
   its own (needs its own ticket and rules line).
