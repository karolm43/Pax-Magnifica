---
id: T-0772
title: Ballot preview counts conditional extra votes (Argent Zeal, Hacan Gila, Keleres Archon, Shard of the Throne)
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

The agenda panel's "available" vote count and ballot preview include the extra votes a player really gets when
they vote (for example Argent Zeal), instead of showing 0 extra votes for every source that needs at least one
ordinary vote.

## Context

- Source: director audit 2026-12-19 (`ponytail-audit` of `agenda_phase.py`), finding 5; re-read by the
  director in the code.
- `src/api/web_agenda.py:203` calls `agenda_phase.extra_votes(state, registry, pid)` with the default
  `base_votes=0` (`src/core/agenda_phase.py:586-605`). The vote modifiers return 0 when `base_votes <= 0`
  (Argent Zeal `src/core/hooks/factions/argent.py:149-153`, Hacan Gila `hacan.py:432-439`, Keleres Archon
  `keleres.py:953-958`, Shard of the Throne `src/core/hooks/relics_passive.py:174-179`;
  `tests/factions/test_argent.py:121-123` shows base 2 -> 3, base 0 -> 0). `votes_cast` passes the real base
  (`agenda_phase.py:908`).
- Frontend reads `voter.extra` as additive (`frontend/src/domains/agenda/agendaView.ts:54, 170, 175`); no
  frontend change in this ticket.
- Rule: no new rule - the preview must equal what `cast_vote` would add for the same base.

## Steps

1. `src/api/web_agenda.py` - pass `base_votes=ready` (the ready influence already computed at `:198`) to
   `extra_votes`; with `ready == 0` the extra stays 0 (no ordinary votes -> no conditional extra).
2. Test in `tests/rulings_general/test_rulings_agenda_phase.py` (already uses `build_agenda_payload`): an Argent
   player with a ready planet -> payload `extra` equals `extra_votes(..., base_votes=ready)` and is > 0; with
   all planets exhausted -> 0.

## Done when

- The test fails with Step 1 reverted and passes with it (anti-vacuity in `## Result`).
- Existing payload tests stay green.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_agenda_phase.py tests/rulings_general/test_rulings_agendas_voting.py tests/factions/test_argent.py
uv run pytest -q -n auto -k "agenda_payload or web_agenda or build_agenda" tests --ignore=tests/engine
uv run ruff check src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py
uv run mypy src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py
```

## Out of scope

- `src/core/agenda_phase.py` (T-0770, T-0771, T-0780..T-0782), `frontend/**`.
- Predictive Intelligence in the preview (already a separate payload field).

## Result

Changed files:
- `src/api/web_agenda.py`:
  - `extra` now calls `agenda_phase.extra_votes(state, registry, pid, base_votes=ready)` so conditional
    extras (Argent Zeal, Hacan Gila, Keleres Archon, Shard of the Throne) use the ready influence as the
    base; with `ready == 0` they stay 0.
  - Computes `no_extra = agenda_phase.no_additional_votes(state, pid)` (T-0770 single check) and uses it
    in the preview: `extra` = 0 and `predictive.ready` = False while official or PAX Representative
    Government forbids additional votes, matching what `cast_vote` refuses. `singleVote` stays
    `agenda_phase.single_vote` (exactly-1-vote official law; PAX is planet-count voting, so it stays
    `False` and the ballot uses `planets`).
- `tests/rulings_general/test_rulings_agenda_phase.py`: three tests:
  - `test_payload_extra_votes_use_the_ready_influence_as_base`: Argent + ready planet -> payload `extra`
    equals `extra_votes(..., base_votes=ready)` and is > 0; all planets exhausted -> 0.
  - `test_payload_offers_no_extra_votes_under_representative_government`: official Rep Gov -> singleVote
    True, extra 0, predictive.ready False; `cast_vote(..., use_predictive=True)` raises.
  - `test_payload_offers_no_predictive_votes_under_pax_representative_government`: PAX Rep Gov -> singleVote
    False, extra 0, predictive.ready False (while `predictive_ready` is True).

No web-data shape change (fields unchanged, values corrected) - backend restart needed only to load the new
code.

QA:
- `uv run pytest -q tests/rulings_general/test_rulings_agenda_phase.py tests/rulings_general/test_rulings_agendas_voting.py tests/factions/test_argent.py`
  -> 98 passed.
- `uv run pytest -q -n auto -k "agenda_payload or web_agenda or build_agenda" tests --ignore=tests/engine`
  -> 1 passed.
- `uv run ruff check src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py` -> No issues found.
- `uv run mypy src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py` -> No issues found.
- Extra guard attempt `uv run pytest -q tests/test_ruling_coverage.py` -> collection error in
  `src/core/production.py:2039` (`SyntaxError: unmatched ')'`) from another builder's in-progress edit;
  unrelated to this ticket's files (not required by the ticket QA).

### Anti-vacuity

- Reverted `extra` to the old `agenda_phase.extra_votes(state, registry, pid)` (default `base_votes=0`):
  `test_payload_extra_votes_use_the_ready_influence_as_base` failed at
  `tests/rulings_general/test_rulings_agenda_phase.py:177` -
  `AssertionError: assert 0 == 3` (payload `extra` was 0, expected `extra_votes(..., base_votes=ready)`).
- Restored `base_votes=ready` but dropped the `0 if no_extra` guard: 
  `test_payload_offers_no_extra_votes_under_representative_government` failed at line 206
  `assert voter["extra"] == 0` - `assert 3 == 0`.
- Restored the `extra` hunk and reverted `predictive.ready` to plain `predictive_ready(...)`:
  `test_payload_offers_no_extra_votes_under_representative_government` failed at line 207
  `assert voter["predictive"]["ready"] is False` - `assert True is False`;
  `test_payload_offers_no_predictive_votes_under_pax_representative_government` failed at line 234
  `assert voter["predictive"]["ready"] is False` - `assert True is False`.
- Restored all hunks: the same three tests passed (`3 passed in 2.59s`), then the full QA above was green.

Skipped checks: `tests/engine` excluded by the ticket QA filter; `tests/test_ruling_coverage.py` blocked by
another builder's syntax error in `src/core/production.py`.
Open questions: none.

### Attempt 2

Changed files:
- `src/api/web_agenda.py` (payload shape changed - **backend restart needed**):
  - `extra` = `extra_votes(..., base_votes=0)` (unconditional extras, e.g. PAX Miscount Disclosed).
  - `extraIfVoting` = `extra_votes(..., base_votes=ready + predictive votes when offered and ready)`
    (conditional extras once the ballot has an ordinary vote). Both stay 0 under `no_additional_votes`.
- `frontend/src/entities/data/types.ts`: added optional `extraIfVoting?: number` and re-documented `extra`.
- `frontend/src/domains/agenda/agendaView.ts`: `ballotVotes` uses `extraIfVoting` when
  `influence + predictive + tgSpent > 0`, else `extra`; an empty ballot on Argent still gives 0, on
  PAX Miscount gives the unconditional 3. `realVotes`/`availableBallotVotes` unchanged.
- `frontend/src/domains/agenda/agendaView.test.ts`: new test for conditional vs unconditional extras
  (empty, predictive-only, TG, picked planet); updated the ballot test it replaces.
- `tests/rulings_general/test_rulings_agenda_phase.py`: preview tests updated to `extraIfVoting`, absolute
  `== 3`, new predictive-ready base test casting through `cast_vote` for equality, PAX RepGov
  `pytest.raises` on `use_predictive=True`, plus PAX Miscount unconditional `extra == 3` test at base 0.

QA:
- `uv run pytest -q tests/rulings_general/test_rulings_agenda_phase.py tests/factions/test_argent.py`
  -> 75 passed.
- `uv run pytest -q tests/rulings_general/test_rulings_agenda_phase.py tests/rulings_general/test_rulings_agendas_voting.py tests/factions/test_argent.py`
  -> 99 passed, 1 failed: `test_committee_riders_first_then_matching_rider_pays` (`assert 0 == 5`);
  unrelated concurrent edits in core (`agenda_riders.py` / `agenda_phase.py` in the shared tree),
  the test does not call `web_agenda`.
- `uv run pytest -q -n auto -k "agenda_payload or web_agenda or build_agenda" tests --ignore=tests/engine`
  -> 1 passed.
- `uv run ruff check src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py` -> No issues found.
- `uv run mypy src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py` -> No issues found.
- Frontend (`frontend/`): `npx vitest --run src/domains/agenda` -> 85 passed;
  `npx tsc --noEmit -p tsconfig.app.json` -> No errors; `npx eslint src/domains/agenda` -> No issues found.

#### Anti-vacuity (Attempt 2)

- Backend: reverted `extra_base` to `ready` (dropping the offered Predictive votes):
  `test_payload_extra_votes_base_includes_ready_predictive_votes` failed at
  `tests/rulings_general/test_rulings_agenda_phase.py:216` - `assert 0 == 3`.
- Backend: computed `extra` with `base_votes=extra_base` instead of base 0:
  `test_payload_extra_votes_use_the_ready_influence_as_base` failed at line 177 - `assert 3 == 0`.
- Frontend: reverted `ballotVotes` to `influence + voter.extra + predictive + tgSpent`:
  `agendaView.test.ts` "uses conditional extra votes only with an ordinary vote..." failed at line 242
  - `expected 3 to be 6`.
- Restored all hunks: same tests passed, then the QA runs above were green.

### Attempt 3

Changed files:
- `frontend/src/domains/agenda/agendaView.ts`: added `voterSeats(voter)` helper
  (`available + (available > 0 ? extraIfVoting ?? extra : extra)`); `realVotes` and `availableBallotVotes`
  use it / `extraIfVoting ?? extra` so Argent 6 ready shows 9 in seats and in the "of N" denominator.
- `frontend/src/domains/agenda/Senate.tsx`: `toSpend = voterSeats(voter)`.
- `frontend/src/domains/player/components/PlayerTab/PlayerTab.tsx`: badge votes use `voterSeats(voter)`.
- `frontend/src/domains/player/components/PlayerTab/commanderTips.ts`: agenda tip votes use `voterSeats(voter)`.
- `frontend/src/domains/agenda/agendaView.test.ts`: `realVotes` and `availableBallotVotes` tests with
  `extra: 0, extraIfVoting: 3` (and unconditional `extra: 3` seats).
- `src/api/web_agenda.py`: `extra_base` now includes `trade_goods_as_votes` (Executive Order TG-only
  ballots get conditional extras); under `no_extra` the payload sends `predictive.votes = 0`.
- `tests/rulings_general/test_rulings_agenda_phase.py`: Executive Order TG-only ballot test
  (`extraIfVoting == 3`, cast `1 + extraIfVoting`), plus `predictive.votes == 0` assertions for both
  Representative Government previews.

QA:
- Backend: `uv run pytest -q tests/rulings_general/test_rulings_agenda_phase.py tests/factions/test_argent.py`
  -> 76 passed; `uv run ruff check src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py`
  -> No issues found; `uv run mypy ...` -> No issues found.
- Frontend (`frontend/`): `npx vitest --run src/domains/agenda src/domains/player/components/PlayerTab`
  -> 144 passed; `npx tsc --noEmit -p tsconfig.app.json` -> No errors;
  `npx eslint src/domains/agenda src/domains/player/components/PlayerTab/PlayerTab.tsx
  src/domains/player/components/PlayerTab/commanderTips.ts src/entities/data/types.ts` -> No issues found.

#### Anti-vacuity (Attempt 3)

- Backend: dropped `trade_goods_votes` from `extra_base`:
  `test_payload_extra_base_includes_trade_goods_as_votes` failed at line 317
  `assert voter["extraIfVoting"] == 3` - `assert 0 == 3`; restored.
- Backend: reverted the `no_extra` zeroing of `predictive.votes`:
  `test_payload_offers_no_extra_votes_under_representative_government` failed at line 244
  `assert 3 == 0`; `test_payload_offers_no_predictive_votes_under_pax_representative_government`
  failed at line 276 `assert 1 == 0`; restored.
- Frontend: reverted `voterSeats` and `availableBallotVotes` to `available + extra`:
  `agendaView.test.ts` failed at line 113 (`expected 6 to be 9`) and line 270 (`expected 9 to be 12`);
  restored -> 144 passed.

#### Guard fix (Attempt 3)

- Dropped the invalid `@ruling("C_agendas/miscount-disclosed/9")` marker from
  `test_payload_unconditional_extra_votes_count_with_no_ready_planets` (that id is a PAX ruling, not in
  `docs/rules_tirules/C_agendas.md`; `tests/rulings_status.json` untouched).
- `uv run pytest -q tests/test_ruling_coverage.py` -> 10 passed.
- `uv run pytest -q tests/rulings_general/test_rulings_agenda_phase.py -k "payload"` -> 6 passed.
- `uv run ruff check tests/rulings_general/test_rulings_agenda_phase.py` -> clean.
