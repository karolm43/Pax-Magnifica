---
id: T-0464
title: Faction window uses stay visible in the pause where they can be used (T-0441 regression)
status: done
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

Three faction components disappeared from the "available now" list inside the very window where they can be
used: Jol-Nar's agent Doctor Sucaban (paid research), the Titans' agent Tellurian (hit assignment) and the Letnev
ability Munitions Reserves (reroll after the combat roll). They must be listed again, while T-0441's fix (a window
use is not listed in an unrelated pause) stays in force.

## Context

- Failing tests, already red at `d0b941d5` (before block 75), serially too:
  `tests/factions/test_flows_jolnar.py::test_sucaban_sam_wyskakuje_przy_platnym_badaniu` (`:46`),
  `tests/factions/test_flows_titans.py::test_tellurian_w_oknie_przypisania_trafien` (`:138`),
  `tests/factions/test_flows_letnev.py::test_munitions_oferta_i_przerzut_sam_wyskakuje`. The tests are right.
- Cause: T-0441 `8b8a10db` added the pause filter in `src/core/faction_components.py:647-660` (`available_now`):
  with a pause open, a non-standing component is skipped unless `_in_pause_group(...)` (`:900-915`, via
  `queued_plays.pause_points` -> `reaction_pause.PAUSE_POINTS`) contains the point classified from its printed text.
  - Sucaban: text "When a player spends resources to research" classifies to `RESOURCES_SPENT/WHEN`
    (`src/core/game_events.py:669` before the research rule `:681`); the open pause is `TECHNOLOGY_RESEARCH/AFTER`
    (`reaction_pause.py:179`) at `pending_strategy.step == "research_paid"`, where `jolnar.py:526-533` `window_use`
    is live.
  - Tellurian: "Before a hit would be assigned" -> `HITS_ASSIGNED/BEFORE` (`game_events.py:592`); after
    `/tactical/battle/roll` the pause is the grouped roll-after (`COMBAT_ROLL/AFTER` + `COMBAT_STEP/AFTER`,
    `reaction_pause.py:108-111,152`), which omits `HITS_ASSIGNED/BEFORE` although `window_key` (`:284-292`) and
    `_key_windows` (`:517-522`) treat hits-assigned windows as part of that pause.
  - Munitions: "At the start of each round of space combat" -> `COMBAT_ROUND/START` (`game_events.py:621-625`), but
    its `window_use` is usable only after the roll, at ASSIGN (`letnev.py:107-121,186-187`), inside the roll-after
    pause.
- T-0441 intent (`docs/tickets/T-0441-*.md:12-14,41-42`): hide rows only in unrelated pauses; it named Sucaban and
  Munitions as correct scoping examples. T-0441's QA skipped the full suite.
- Principle: the component's own live-window check (`window_use` blocker returns `None`) is the authority that it
  is usable now; the printed-text classification is a coarse fallback. Prefer a fix that trusts the live check (or
  a point the component declares for its use) over per-card exceptions. No `if faction ==` / card-id branches.
- Keep the T-0441 guard: the synthetic registration test in `tests/factions/test_cabal.py` (a window component is
  not listed in an unrelated pause) must stay green and non-vacuous.

## Steps

1. Reproduce the three failures; confirm the filter at `faction_components.py:647-660` is what drops them.
2. Fix the scoping in `src/core/faction_components.py` (and `src/core/reaction_pause.py` only if `PAUSE_POINTS` /
   `window_key` parity for hits-assigned is the right place), so a component whose live window check passes in the
   open pause is listed, and one whose check does not pass stays hidden.
3. Tests: the three flow tests green unchanged; add one unit test in `tests/factions/test_cabal.py` (or the file
   that holds the T-0441 guard) proving a component live in the open pause is listed even when its printed point
   differs from the pause group, next to the existing "unrelated pause hides it" test.

## Done when

- The three flow tests pass without edits to them.
- The T-0441 guard (window use not listed in an unrelated pause) still passes.
- `### Anti-vacuity`: the new unit test fails with step 2 reverted.
- No faction/card-specific branch added.

## QA

```bash
uv run pytest -q tests/factions/test_flows_jolnar.py tests/factions/test_flows_titans.py tests/factions/test_flows_letnev.py tests/factions/test_cabal.py tests/test_queued_plays.py tests/test_reaction_pause.py tests/factions/test_flow_coverage.py
uv run pytest -q -n auto --dist worksteal tests/factions
uv run ruff check src/core/faction_components.py src/core/reaction_pause.py tests/factions/test_cabal.py
uv run mypy src/core/faction_components.py src/core/reaction_pause.py tests/factions/test_cabal.py
```

## Out of scope

- Frontend (`AbilityPrompts.tsx`) - the list comes from the backend.
- Changing the flow tests.
- Queued-play ordering (T-0353 contract) beyond what the scoping needs.

## Result

Fix (offer scope only, no faction/card branch): in `src/core/faction_components.py`,
`available_now` now scopes a pause row through `_offer_in_pause_group` instead of the bare
queue-group predicate. The queue group (`_in_pause_group`, also used by `would_queue`) decides
first - unchanged, so these uses still resolve immediately as before T-0441. Beyond it, a pause
point may carry extra offer points (`_OFFER_EXTRA_POINTS`) for components whose printed window
names the preceding moment of the step decision the pause blocks: `technology.research/after`
also offers `technology.research/when` and `economy.resources_spent/when` (Sucaban); the grouped
roll-after points (`combat.roll/after`, `combat.step/after`) also offer `combat.round/start`
(Munitions Reserves) and `combat.hits_assigned/before` (Tellurian - the point that already
shares that pause's key in `reaction_pause.window_key`). The row reaching the predicate is
already `playable`, i.e. the component's own live `window_use` check passed (plus blockers and
a legal answer), so a component whose check fails in the pause stays hidden; an unrelated
pause (commodities) matches neither the group nor the extras, so the T-0441 guard stands
unchanged. `src/core/reaction_pause.py` needed no change: widening `PAUSE_POINTS` itself would
have moved these components into the queue group and broken their immediate resolution.

Changed files: `src/core/faction_components.py` (the offer predicate + point table),
`tests/factions/test_cabal.py` (new test next to the T-0441 guard), this ticket. The three
flow tests are unchanged. `tests/conftest.py` and `tests/factions/test_flows_pax_notes.py`
(T-0450) untouched.

QA (exact ticket commands):
- `uv run pytest -q tests/factions/test_flows_jolnar.py tests/factions/test_flows_titans.py tests/factions/test_flows_letnev.py tests/factions/test_cabal.py tests/test_queued_plays.py tests/test_reaction_pause.py tests/factions/test_flow_coverage.py` - 184 passed.
- `uv run pytest -q -n auto --dist worksteal tests/factions` - 2125 passed, 2 xfailed in 118.29s.
- `uv run ruff check src/core/faction_components.py src/core/reaction_pause.py tests/factions/test_cabal.py` - clean (after wrapping one long line; targeted re-run green).
- `uv run mypy src/core/faction_components.py src/core/reaction_pause.py tests/factions/test_cabal.py` - Success: no issues found in 3 source files.
- Skipped: none of the ticket QA. Before the fix the three flow tests failed (3 failed, T-0441 guard parametrizations passed); after, all pass.

### Anti-vacuity

New test `test_window_component_live_in_pause_listed_despite_printed_point_mismatch`
(Riftmeld synthetic live check passes; the open pause is `technology.research/after`, whose
queue group does not contain Riftmeld's printed `technology.research/when` point).
Temporarily disabled the extra offer points in `_offer_in_pause_group` (own file edited only,
early `return False` after the group check), ran the new test:

```
tests/factions/test_cabal.py:614: AssertionError: assert [] == ['Riftmeld']
FAILED ...::test_window_component_live_in_pause_listed_despite_printed_point_mismatch - 1 failed
```

Restored the expansion and re-ran: new test + T-0441 guard + the three flow tests - 6 passed.
