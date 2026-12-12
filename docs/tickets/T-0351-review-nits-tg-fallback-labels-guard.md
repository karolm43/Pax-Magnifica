---
id: T-0351
title: Review nits - round-change TG fallback, board-source label fallback, documented guard blind spots
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

Three small loose ends from the Opus review 2026-12-11 are closed: a save loaded mid-round gets its +1 trade good
on unchosen strategy cards the same way through `/round/next` as through the status phase, a board-source label
never falls back to a raw id, and the card-source guard states the two gaps it does not cover.

## Context

- T-0323 (`46758f3c`): `phase_flow.announce_next_round` (`src/core/phase_flow.py:67`) no longer places trade goods;
  `status_phase.py:629` still calls the guarded fallback `strategy_phase.accumulate_unpicked_tg`
  (`src/core/strategy_phase.py:505`) for states with no Step 2 marker. A save loaded mid-round (before T-0323)
  therefore gets no TG via `/round/next`. Ruling `docs/rules_tirules/R_strategy_phase.md:16-17`. Fix: the guarded
  call also in `strategy_phase.close_round_cards` (`:668`) - the guard prevents double placement.
- T-0304 (`36b789a3`): `src/core/hooks/card_labels.py:16` `planet_name` without `state` returns the bare zone id
  for a non-space board source (`"<pos>|<planet>"`); fall through to the registry planet lookup on the zone part.
  No caller hits it today (all pass `state`) - keep the fix small.
- T-0319/T-0329 guard (`src/audit/card_sources.py`): `_TS_STRING_RE` only scans quoted literals (an unquoted TS
  object key equal to a disabled alias is missed) and `VOCABULARY` skips `invasion` / `reinforcements` everywhere.
  Do not redesign: document both gaps in the module docstring.

## Steps

1. `src/core/strategy_phase.py` `close_round_cards` - call the guarded `accumulate_unpicked_tg`.
2. `tests/test_strategy_phase.py` - mid-round legacy state without the Step 2 marker: `/round/next` path places the
   TG once; a state with the marker places none twice.
3. `src/core/hooks/card_labels.py` `planet_name` - zone fallback; test in `tests/test_card_labels.py` if it exists,
   else in `tests/test_strategy_construction_warfare.py`.
4. `src/audit/card_sources.py` docstring - the two known gaps.

## Done when

- Tests in steps 2-3 green; guard tests unchanged and green.

## QA

```bash
uv run pytest -q tests/test_strategy_phase.py tests/test_strategy_construction_warfare.py tests/test_card_source_guard.py
uv run ruff check src/core/strategy_phase.py src/core/hooks/card_labels.py src/audit/card_sources.py
uv run mypy src/core/strategy_phase.py src/core/hooks/card_labels.py src/audit/card_sources.py
```

## Out of scope

- T-0324 strategy-start pause (same `strategy_phase.py` - run this ticket before or after it, never in parallel).

## Result

Changed files:

- `src/core/strategy_phase.py` - `close_round_cards` now returns
  `reset_strategy_cards(accumulate_unpicked_tg(state, registry))`. The Step 2 marker guard
  inside `accumulate_unpicked_tg` makes it a no-op for normal games; a legacy mid-round save
  without the marker gets +1 TG on unchosen cards through `/round/next`
  (`phase_flow.announce_next_round` -> `close_round_cards`), same as status step 8. The
  existing early return (nobody holds non-retained cards, e.g. Political Stability only after
  status step 8 already accumulated and returned) is preserved, so no double placement there.
- `src/core/hooks/card_labels.py` - `planet_name` without `state`: a non-space board-source
  zone now falls through to the registry planet name (`zone` only when unknown/unnamed);
  space keeps `"<position> (space)"`.
- `src/audit/card_sources.py` - module docstring documents the two known gaps (`_TS_STRING_RE`
  misses unquoted TS object keys; `VOCABULARY` skips `invasion`/`reinforcements` everywhere).
  No behaviour change.
- `tests/test_strategy_phase.py` - two tests: legacy no-marker state places TG once via
  `close_round_cards` (and a second close adds nothing); marker state places no second TG.
- `tests/test_strategy_construction_warfare.py` - `planet_name("101|jord")` without state
  returns the registry name, space/unknown fallbacks unchanged. (Ticket step 3 allowed this
  file; spawn scope restricts to it instead of `tests/test_card_labels.py`.)

QA (real output this session):

- `uv run pytest -q tests/test_strategy_phase.py tests/test_strategy_construction_warfare.py tests/test_card_source_guard.py`
  -> `67 passed in 7.96s` (after anti-vacuity restore; guard tests unchanged and green).
- Neighbours using `close_round_cards`: `uv run pytest -q tests/test_hold_rewind.py tests/rulings_general/test_rulings_ac_agenda_riders.py`
  -> `106 passed in 3.81s`.
- `uv run ruff check src/core/strategy_phase.py src/core/hooks/card_labels.py src/audit/card_sources.py tests/test_strategy_phase.py tests/test_strategy_construction_warfare.py`
  -> `Ruff: No issues found` (one I001 import-order fix in the warfare test applied).
- `uv run mypy src/core/strategy_phase.py src/core/hooks/card_labels.py src/audit/card_sources.py`
  -> `Success: no issues found in 3 source files`.

### Anti-vacuity

Both production hunks were temporarily reverted by editing only those files, the three new
tests were run, then the hunks were restored and re-run green:

- Without the changes: `test_close_round_cards_legacy_state_without_step2_marker_places_tg_once`
  FAILED - `KeyError: 7` at `assert closed.strategy_card_tg[7] == 1`
  (`tests/test_strategy_phase.py:725`); `test_board_source_planet_name_without_state_uses_registry_name`
  FAILED - `AssertionError: assert 'jord' == 'Jord'` (`tests/test_strategy_construction_warfare.py:287`).
  Summary: `2 failed, 1 passed`. The passing one,
  `test_close_round_cards_with_step2_marker_places_no_second_tg`, is a double-placement guard:
  it passes trivially without the call and exists to fail if the guarded call ever placed a
  second portion.
- Restored: all three pass (full targeted run above: 67 passed).

Skipped checks: none of the ticket QA. Full suite not run (ticket QA is targeted; neighbour
`close_round_cards` callers were run as above).

Open questions: none. Note `phase_flow.announce_next_round`'s docstring still says trade goods
are not added there (true for marked/normal states; the legacy fallback now lives in
`close_round_cards`) - `phase_flow.py` is out of this ticket's scope.
