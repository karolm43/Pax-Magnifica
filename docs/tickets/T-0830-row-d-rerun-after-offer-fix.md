---
id: T-0830
title: Gate row D refresh - archive the fixed dumps, re-run official greedy 4p seed 201 and a wider 3p/4p sweep
status: open
owner: orchestrator
scope: docs
created: 2026-12-20
---

## Goal

Gate row D (game never stalls) turns green on current code: the three old dumps that are already fixed stop
counting as offenders, and the official 4p greedy match that stalled at round 7 is played again after T-0829 and
finishes. A wider official sweep then covers more factions than the 7 that played on 2026-12-20.

## Context

- Night report: `docs/audit/2026-12-20/NIGHT_RUN.md`; gate: `docs/audit/GATE.md` row D offenders.
- Old dumps killed at the 75-min replay cap are all fixed on HEAD (director's explore, 2026-12-20, each state
  reproduced from its bundle):
  - official `fuzz_reports/official/fuzz_mixed_seed65.json` - mandatory Rearmament Agreement offer that could no
    longer be placed (Naaz Eidolon Maximum); now lapses via `triggers._mandatory_lapse_reason` /
    `drop_unanswerable_offers` (T-0268).
  - PAX `fuzz_reports/pax/fuzz_mixed_seed58.json` - Leadership primary opened the secondary window while a
    Nano-Forge REACTION window was open; fixed by `b58f74ab` (T-0716).
  - PAX `fuzz_reports/pax/fuzz_siege_seed83.json` - bogus neutral hit group accepted with HTTP 200; fixed by
    `adcaef0f` + `55d65395` (T-0750, T-0755).
- User decision 2026-12-20: archive these three **without** a full replay.
- The three `pax-1.0` dumps moved to `fuzz_reports/archive/obsolete_pax-1.0/` on 2026-12-20 stay there
  (director default; the user did not object - reopen only if the user asks).
- CPU rules: never alongside another pytest/e2e/arena run; one arena command at a time.

## Steps

1. Move the three files above to `+fuzz_reports/archive/fixed_2026-12-19/` (create `official/` and `pax/`
   subfolders) with a `+fuzz_reports/archive/fixed_2026-12-19/README.md` naming the fixing ticket and commit for each.
2. After T-0829 is committed, re-run the stalled match (same contestants and seed as the night):
   `uv run python -m src.arena --bots "greedy;explorer=greedy:explore=0.3" --content official --players 4 --games 1 --seed 201 --vp 10 --max-rounds 12 --jobs 8 --save-games --out fuzz_reports/greedy/official/4p_rerun`.
   Move the old night report and its `failures/` out of `fuzz_reports/greedy/official/4p/` into
   `fuzz_reports/archive/greedy_2026-12-20/` so the gate reads the re-run only. Expected: 4/4 valid,
   0 rejected generated `offer_accept` (the night had 6).
3. Wider sweep (official, new seeds, one command at a time):
   `--players 3 --games 2 --seed 301` and `--players 4 --games 2 --seed 401`, other flags as in step 2,
   outputs `fuzz_reports/greedy/official/3p_sweep` and `.../4p_sweep`. Skip this step if the step 2 re-run is
   not clean, and report instead.
4. `uv run python -m src.audit.gate --write` regenerates `docs/audit/GATE.md`.
5. `+docs/audit/2026-12-20/ROW_D_RERUN.md` - short report: archive moves, per-run table (valid / invalid / winner /
   rounds / rejected offers / factions played), each new failure grouped by cause with its replay command, final
   row D state. New failures become director tickets; do not fix them here.

## Done when

- `fuzz_reports/official/` and `fuzz_reports/pax/` hold no dumps from before 2026-12-20.
- The seed 201 4p re-run is 4/4 valid with 0 rejected generated offers, or the report states exactly why not.
- `docs/audit/GATE.md` regenerated; row D GREEN, or RED with every offender listed in the report.

## QA

``bash
uv run python -m src.audit.gate --write
uv run pytest -q tests/test_tickets.py
``

## Out of scope

- Any code change in `src/`, `tests/` or `frontend/`.
- PAX greedy runs (v1 is official-only) and the full bot test (clean on 2026-12-20).
- The 630 never-fired components: a coverage topic for a later ticket.

## Result

2026-12-21 (orchestrator): steps 1, 2, 4, 5 done; step 3 (wider 3p/4p sweep) not run - the user paused the session for a handoff.

- Step 1: three fixed dumps moved to `fuzz_reports/archive/fixed_2026-12-19/` with a README (cause, ticket, commit).
- Step 2: old 4p night report + `failures/` moved to `fuzz_reports/archive/greedy_2026-12-20/official/4p/`; re-run of official 4p seed 201 on `2fde306f`: 4/4 valid, 4 by victory, 9 rounds, 0 rejected generated offers, 0 fallbacks / errors.
- Step 4: `gate --write` - row D GREEN (official 10 games / PAX 9 games, 0 failures).
- Step 5: `docs/audit/2026-12-20/ROW_D_RERUN.md`.
- Next: step 3 (`--players 3 --games 2 --seed 301` then `--players 4 --games 2 --seed 401`, CPU alone), then gate --write again and close.
- 2026-12-23 (director, user decision): step 3 waits until the reaction windows, boosts and Heart of Ixth tickets are committed, so the
  sweep is played once on the final timing and dice. It still needs the user's fresh yes on the evening it runs.
