---
id: T-0271
title: Seed of an Empire "Against" gains only the command tokens it can place, none vanish
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

When the PAX agenda Seed of an Empire resolves "Against", the fewest-VP player gains one command token into
each pool from their reinforcements; a token that cannot be placed (fleet pool cap, empty reinforcements) is
simply not gained. Today the engine takes all three tokens first, fails on the fleet cap, takes two more in a
fallback and loses two tokens (seed 45), or rejects the confirm with "Not enough command tokens in your
reinforcements" and stalls the game (seed 32).

## Context

- Rulings (checked by `rulings` 2026-12-09): `docs/rules_tirules/R_command_tokens.md:14-16` (gain limited by
  reinforcements; a token that cannot be placed is not gained); `docs/rules_pax/C_agendas.md:576` [A] (nothing
  is taken when the token cannot be placed); card `assets/data/agendas/absol.json:483-489` (Seed of an Empire),
  fleet cap `absol.json:204` (Fleet Regulations).
- Findings: `docs/audit/2026-12-09/FUZZ_PAX.md` Findings 2 (seed 45/combat, step 434) and 4 (seed 32/agenda);
  replay commands there. The failing check in seed 32 is on the tie-break winner p2, not the speaker - the report
  text `FUZZ_PAX.md:96-102,130-136` is wrong on that; add a one-line correction note under each finding.
- Code: `src/core/hooks/agendas_pax.py:929-936` (`_seed_apply`, Against, `except` fallback at `:934`);
  `src/core/command_tokens.py:416-427` `gain_from_reinforcements` deducts before `add_to_pool`; fleet cap raise
  `:206`; `:100` the 422.
- Central point: command tokens have one gain function (RULES 43.1a). Fix it there (or add a "place what
  fits" variant next to it) rather than in the hook.

## Steps

1. `src/core/command_tokens.py` - gaining into pools from reinforcements takes a token only when it is placed;
   a pool that cannot accept (cap) or empty reinforcements skips that token, no exception, no double deduction.
2. `src/core/hooks/agendas_pax.py` - `_seed_apply` uses it; remove the fallback that re-deducts.
3. Activity feed shows what was actually gained (check the existing event; adjust `core/activity.py`,
   `describeActivity.tsx`, `tests/test_activity.py` only if the line is wrong).
4. Tests with `@ruling` (`R_command_tokens` IDs from `uv run python -m tests.rulings R_command_tokens`): fleet at
   cap -> 2 tokens gained, total tokens conserved; 1 token in reinforcements -> 1 gained, no error.
5. `docs/audit/2026-12-09/FUZZ_PAX.md` - correction notes (step "Context").
6. Re-run the seed 45 and seed 32 replays.

## Done when

- Both replays pass the Seed of an Empire resolution; total command tokens stay 16 for every player.
- New tests pass; `uv run python -m tests.engine.fuzz --corpus` does not regress.

## QA

```bash
uv run pytest -q tests/test_command_tokens_exhaust.py tests/test_pax_agendas_0.py tests/test_pax_agendas_4.py tests/test_activity.py tests/test_ruling_coverage.py
uv run python -m tests.engine.fuzz --corpus
uv run ruff check src/core/command_tokens.py src/core/hooks/agendas_pax.py tests
uv run mypy src/core/command_tokens.py src/core/hooks/agendas_pax.py
```

If a named test file does not exist, use the one that covers the module and say so in `## Result`.

## Out of scope

- Commodity cap (T-0273, after this ticket - same `agendas_pax.py`), triggers/agendas_directives (T-0268),
  engine planners (T-0266, T-0272). Trailer files of the parallel session.

## Result

Status: `done` (builder session was cancelled before writing this section; the orchestrator verified and wrote it).

- `src/core/command_tokens.py` - `gain_from_reinforcements` now moves each token only when it is placed:
  empty reinforcements end the gain, a fleet pool at the Fleet Regulations cap skips only its fleet token, no
  double deduction; returns the amounts gained. This changes the central gain for every caller (about 20 hooks):
  a gain larger than the reinforcements is now partial instead of raising, which matches
  `R_command_tokens.md:14-16` for all gains.
- `src/core/hooks/agendas_pax.py` - `_seed_apply` calls it once; the re-deducting fallback is gone.
- Tests: `tests/test_command_tokens_exhaust.py`, `tests/test_pax_agendas_0.py` (Seed of an Empire with the fleet
  pool at cap and with one token left); `tests/test_pax_literal_guard.py` `_seed_apply` count 2 -> 1.
- `docs/audit/2026-12-09/FUZZ_PAX.md` - correction notes under Findings 2 and 4 (the failing check in seed 32 is
  the tie-break winner p2, not the speaker).
- QA (orchestrator, 2026-12-09): the five named test files 136 passed; ruff clean; mypy clean (2 files); callers
  sweep `tests/rulings_general/test_rulings_economy.py tests/test_agenda_effects.py tests/test_status_phase.py
  tests/test_relics.py tests/factions` 2154 passed. Replays seed 32 and seed 45 were reported clean by the
  builder (1363 and 1582 steps, 0 failed) before cancellation.
- Corpus: not run by builder; the orchestrator runs it once per batch.
