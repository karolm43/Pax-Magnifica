---
id: T-0755
title: Speaker assigns neutral bombardment hits on a planet with several defenders (planet@neutral key)
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

When a planet holds neutral ground forces next to another defender (coexistence) and is bombarded, the
speaker is asked to assign the neutral hits and the request is accepted, instead of the route treating the
neutral group as a normal player and refusing the speaker.

## Context

- Found in the T-0750 review (pre-existing, `docs/handoff/ACTIVE.md:19`). T-0750 must be committed first
  (same file).
- Rules: `docs/rules_tirules/R_neutral_units.md` notes/10.1 (speaker decides neutral hits outside combat),
  already cited in `src/api/routers/invasion.py:393-400`.
- `src/api/routers/invasion.py:401-406` looks up `invasion.bombard_defender(inv, request.planet)` with the bare
  planet name. For a multi-defender planet the pending key is `planet@<defender>`
  (`src/core/invasion_bombard.py:51` `_TARGET_SEP`, `:60-64` `pending_key`, `:482-484`, `:517-536`), so the
  lookup raises `ValueError`, is suppressed at `:404`, `neutral_owner` stays False and the route takes the
  non-neutral branch (`:420-422`).
- The core already rebuilds the key: `assign_bombard_hits` uses `pending_key(inv, planet, player_id)` (`:632`).
- Check the same pattern in `src/api/routers/space_cannon.py` `post_space_cannon_assign` (`speaker_decides`
  branch, T-0750); fix it there too if it has the same bare-key lookup.

## Steps

1. `src/api/routers/invasion.py` - resolve the defender with `pending_key(inv, request.planet,
   NEUTRAL_PLAYER_ID)` (or by the log entry's `defender`) so a `planet@neutral` key counts as neutral.
2. `src/api/routers/space_cannon.py` - same, only if the same defect exists (write which in `## Result`).
3. `tests/rulings_general/test_rulings_fix_neutral.py` - API scenario: planet with neutral ground forces and
   one player's ground forces (coexistence), bombarded; the speaker's assign request with `faction="neutral"`
   is 200 and removes neutral units; a non-speaker gets 403/422.

## Done when

- The new test passes; with Step 1 reverted it fails (anti-vacuity).
- Existing T-0750 tests and `tests/test_actor_guard.py` stay green.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_fix_neutral.py tests/test_invasion.py tests/test_space_cannon.py tests/test_actor_guard.py tests/test_tickets.py
uv run ruff check src/api/routers/invasion.py src/api/routers/space_cannon.py tests/rulings_general/test_rulings_fix_neutral.py
uv run mypy src/api/routers/invasion.py src/api/routers/space_cannon.py tests/rulings_general/test_rulings_fix_neutral.py
```

## Out of scope

- `src/core/invasion_bombard.py` key format; the frontend.
