---
id: T-0755
title: Speaker assigns neutral bombardment hits on a planet with several defenders (planet@neutral key)
status: done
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

## Result

### Changed files

- `src/api/routers/invasion.py` â€” `post_bombard_assign` resolves the pending key via
  `pending_key(inv, request.planet, NEUTRAL_PLAYER_ID)` before calling `bombard_defender`, so a
  `planet@neutral` coexistence key counts as neutral.
- `src/api/routers/space_cannon.py` â€” unchanged: `space_cannon.PendingHits.target` is a plain
  player id (`"neutral"` / `"<player>"`), never a `planet@defender` key; `speaker_decides` already
  compares `pending.target == NEUTRAL_PLAYER_ID`. No defect there.
- `tests/rulings_general/test_rulings_fix_neutral.py` â€” added
  `test_api_speaker_assigns_neutral_bombard_hits_on_a_coexistence_planet` with helper
  `_bombarded_neutral_coexistence`: neutral + p2 infantry coexist on one planet, bombardment
  targets neutral (speaker p2). Non-speaker p1 gets 403; speaker p2 with `faction="neutral"` gets
  200, neutral infantry loses `required` units and p2's infantry is untouched.

### QA

- `uv run pytest -q tests/rulings_general/test_rulings_fix_neutral.py tests/test_invasion.py tests/test_space_cannon.py tests/test_actor_guard.py tests/test_tickets.py` â€” 416 passed.
- `uv run ruff check src/api/routers/invasion.py src/api/routers/space_cannon.py tests/rulings_general/test_rulings_fix_neutral.py` â€” no issues.
- `uv run mypy src/api/routers/invasion.py src/api/routers/space_cannon.py tests/rulings_general/test_rulings_fix_neutral.py` â€” no issues.
- Skipped: e2e/fuzz/arena/full suite (not requested; machine busy with an e2e run).

### Anti-vacuity

- Temporarily reverted the Step 1 hunk in `src/api/routers/invasion.py` (bare
  `invasion.bombard_defender(inv, request.planet)`), ran
  `uv run pytest -q tests/rulings_general/test_rulings_fix_neutral.py -k coexistence_planet`:
  FAILED at `tests/rulings_general/test_rulings_fix_neutral.py:519` â€”
  `assert assigned.status_code == 200` (`403 == 200`, detail
  `"Assign bombardment hits: 'p2 player' cannot act for 'neutral'."`).
- Restored the hunk and reran the same targeted test: 1 passed; full QA pytest above: 416 passed.

### Open questions

- None.

### Attempt 2

Rework after Ponytail/Code Review: Attempt 1's probe ignored `claimed`, so on a coexistence
planet with both `planet@p2` and `planet@neutral` pending, `faction="p2"` was forced into the
neutral branch.

Changed:
- `src/api/routers/invasion.py` â€” `post_bombard_assign` now tries `pending_key(inv,
  request.planet, claimed)` first and falls back to `pending_key(inv, request.planet,
  NEUTRAL_PLAYER_ID)` only when the claimed group has no pending hits. The T-0750 allowed-groups
  guard is unchanged. `src/api/routers/space_cannon.py` untouched (no key lookup defect there).
- `tests/rulings_general/test_rulings_fix_neutral.py` â€” added
  `_bombarded_coexistence_both` (both groups pending on one shared planet) and
  `test_api_bombard_assign_picks_the_claimed_group_on_a_coexistence_planet`:
  - speaker p3 (non-speaker co-defender p2): bogus faction â†’ 403 for actor p2 (speaker check
    first), 422 for actor p3 (speaker reaches allowed-groups guard), state untouched; p2 posts
    `faction="p2"` â†’ 200, only p2 infantry reduced, neutral untouched and still the only pending
    group; speaker p3 then assigns neutral via own faction `faction="p3"` (claimed has no pending
    hits â†’ neutral fallback) â†’ 200.
  - speaker p2 (co-defender), both pending: `faction="neutral"` â†’ 200, only neutral loses, p2
    untouched and still pending.
  - bot HTTP path via `request_for(InvasionBombardAssign(...))`: `faction="p2"` for p2's own
    group (non-speaker p2, speaker p3) and `target="neutral"` â†’ `faction="neutral"` for the
    speaker both return 200 and reduce only their own group; both body/status parity checked.

QA (same commands as requested):
- `uv run pytest -q tests/rulings_general/test_rulings_fix_neutral.py tests/test_invasion.py tests/test_space_cannon.py tests/test_actor_guard.py tests/engine/test_parity_invasion.py tests/test_tickets.py` â€” 424 passed.
- `uv run ruff check src/api/routers/invasion.py src/api/routers/space_cannon.py tests/rulings_general/test_rulings_fix_neutral.py` â€” no issues.
- `uv run mypy src/api/routers/invasion.py src/api/routers/space_cannon.py tests/rulings_general/test_rulings_fix_neutral.py` â€” no issues.
- Skipped: e2e/fuzz/arena/full suite (not requested; machine busy with an e2e run).

Anti-vacuity:
- Temporarily restored the Attempt 1 probe in `src/api/routers/invasion.py` (neutral key only),
  ran `uv run pytest -q tests/rulings_general/test_rulings_fix_neutral.py -k
  picks_the_claimed_group`: FAILED at `tests/rulings_general/test_rulings_fix_neutral.py:605`
  â€” `assert own.status_code == 200` (`403 == 200`, detail
  `"Assign neutral bombardment hits: 'p2 player' may not do this (allâ€¦"`).
- Restored Attempt 2 probe: targeted test 1 passed; full QA pytest 424 passed.

### Orchestrator close

- Code Review + Ponytail Review round 2: APPROVE. NIT left open: the `post_bombard_assign` docstring (`invasion.py:394-396`) should say the speaker's own-faction alias answers for neutral only when no group of theirs is pending (the inline comment at `:405-408` already says so).
