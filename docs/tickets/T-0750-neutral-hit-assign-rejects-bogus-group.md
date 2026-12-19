---
id: T-0750
title: Neutral hit assignment routes reject a hit group that is not "neutral" or the speaker
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

When the speaker assigns bombardment or Space Cannon hits against neutral units, the request names the
hit group (`faction`). Today the two HTTP routes ignore that field once the pending hits are neutral: any
string, including a made-up name or another player's faction, is accepted with HTTP 200 and the hits are
applied. The engine path (`apply_and_settle`) rejects the same request. After this ticket the HTTP routes
reject a group name that is neither `neutral` nor the acting speaker (HTTP 422, state unchanged), so
HTTP and core agree.

## Context

- Found by the PAX fuzz run (95/96 OK): `fuzz_reports/pax/fuzz_siege_seed83.json` (scenario `siege`, PAX 1.1,
  round 5, Xxcha `p2` invades `frac1` / Cocytus held by 2 neutral infantry, speaker `p5`). The illegal
  probe `bad_target` mutated `InvasionBombardAssign.target` to a bogus string. `apply_and_settle` raised
  `ValueError` (core rejected), but `POST /tactical/invasion/bombard/assign` answered **200** and changed
  `invasion.bombard_pending.cocytus`, `systems.frac1.planet_units`, `chronicle.fire`, `invasion.log`.
  Probe code: `tests/engine/fuzz.py:1619-1670` (`_REJECTED = {403, 422}` at `:1575`).
- **Not a TI4 rule error**: the losses applied were legal (the speaker decided, count matched the hits).
  It is an input validation gap / HTTP-vs-core parity bug. The rule itself is already sourced and tested:
  `R_neutral_units/notes/10.1` (speaker decides which neutral units are hit outside combat),
  `tests/rulings_general/test_rulings_fix_neutral.py:278-306`.
- Root cause, bombardment: `src/api/routers/invasion.py:386-433` (`post_bombard_assign`). In the
  `neutral_owner` branch (`:406-411`) it sets `owner, decider = NEUTRAL_PLAYER_ID, actor` and never looks
  at `claimed = board_edit.resolve_player_id(request.faction, state)` (`:398`). The docstring (`:393-395`)
  and the comment (`:400`) say the client names `neutral` **or its own faction**; nothing enforces it.
- Same pattern, Space Cannon: `src/api/routers/space_cannon.py:247-271` (`post_space_cannon_assign`),
  `speaker_decides` branch `:263-268` ignores `claimed` (`:259`). Fix both the same way.
- Engine side (reference behaviour, do not change): `src/engine/actions_tactical.py:377-383` passes
  `a.target or a.player_id` as the owner to `invasion.assign_bombard_hits` (`src/core/invasion_bombard.py:609`),
  which raises in `pending_key` for an unknown owner. Bot body: `src/api/bot_http.py:27-36`
  (`"faction": target or player_id`).
- `board_edit.resolve_player_id` (`src/core/board_edit.py:60-73`) returns the key unchanged when it matches
  no player id or faction, so the check is: `claimed == NEUTRAL_PLAYER_ID or claimed == actor`.
- Guards: `tests/test_actor_guard.py` (routes keep `actor: ActorId`; 403 for a wrong actor stays 403).

## Steps

1. `src/api/routers/invasion.py` - in `post_bombard_assign`, neutral branch: after the speaker
   `actor_rules.require`, reject with HTTP 422 when `claimed` is neither `NEUTRAL_PLAYER_ID` nor `actor`
   (message names the planet and says the speaker answers for `neutral`). Keep the non-neutral branch as is.
2. `src/api/routers/space_cannon.py` - same check in `post_space_cannon_assign`, `speaker_decides` branch.
3. `tests/rulings_general/test_rulings_fix_neutral.py` - next to
   `test_api_only_the_speaker_assigns_bombardment_hits_against_neutral_ground_forces`: speaker posts with
   `faction` = a bogus string -> 422 and `bombard_pending` unchanged; speaker posts with another player's
   faction -> 422; speaker posts with their own faction -> 200 (the documented alternative). Same three cases
   for the Space Cannon neutral assign if a neutral-ships fixture exists in that file; otherwise add the
   cases to the test that covers the Space Cannon neutral route (find it with
   `grep -rn "space-cannon/assign" tests`).
4. Anti-vacuity: revert step 1 temporarily, the bogus-faction test must fail; record it in `## Result`.
5. Replay the fuzz bundle (QA below); it must finish without the `bad_target (invasion_bombard_assign)`
   failure.

## Done when

- Speaker sends a neutral bombardment / Space Cannon assignment naming a bogus group or another player:
  HTTP 422, no state change, no new event.
- Speaker sending `neutral` or their own faction still works (200), the existing ruling test stays green.
- `tests/engine/fuzz.py --replay-file fuzz_reports/pax/fuzz_siege_seed83.json` reports 0 failed.
- `tests/test_actor_guard.py` green.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_fix_neutral.py tests/test_actor_guard.py
uv run pytest -q tests/engine/test_parity_invasion.py
uv run pytest -q tests/factions/test_flows_generic_tech.py tests/factions/test_flows_pax_tech.py tests/factions/test_flows_l1z1x.py tests/factions/test_flows_unit_upgrades.py
uv run ruff check src/api/routers/invasion.py src/api/routers/space_cannon.py tests/rulings_general/test_rulings_fix_neutral.py
uv run mypy src/api/routers/invasion.py src/api/routers/space_cannon.py tests/rulings_general/test_rulings_fix_neutral.py
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_siege_seed83.json --out fuzz_reports/replay_t0750
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- `src/core/**` (core already rejects), `src/engine/**`, `src/api/bot_http.py`, `tests/engine/fuzz.py`.
- Any change to who decides for neutral units (R_neutral_units 10.1 stays as is).
- Running the fuzz corpus again; only the one-seed replay.
