---
id: T-0763
title: Fuzz round-trip / heavy probes keep their own frequency when web-data checks are thinned
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Making the fuzzer check web-data less often (to run faster) does not silently also turn off most save
round-trip and projection checks.

## Context

- Backlog 2026-12-17 (T-0700 review): `_Probe` couples web-data frequency with the round-trip / `heavy` flag.
- `tests/engine/fuzz.py:1849-1852` - `roundtrip_every` defaults to `web_data_every`; `:1886-1894` -
  `heavy=roundtrip_step`; `heavy` gates `projection_problems` (`:1563-1564`); CLI help `:2829-2833`.
- The other two parts of that backlog line are already done (`phase_next` in `FUZZ_NOT_YET_COVERED`,
  `:155-157`; reverse check in `tests/engine/test_fuzz_probes.py:101-105`).

## Steps

1. `tests/engine/fuzz.py` - give `roundtrip_every` its own default (today's default value of `web_data_every`,
   so default runs do not change); `--web-data-every N` alone no longer changes it; update the help text.
2. `tests/engine/test_fuzz_probes.py` - setting only `web_data_every=50` keeps round-trip / heavy probes at
   their default frequency.

## Done when

- Test passes; reverting step 1 makes it fail (anti-vacuity). Default fuzz behaviour unchanged.

## QA

```bash
uv run pytest -q tests/engine/test_fuzz_probes.py tests/test_tickets.py
uv run ruff check tests/engine/fuzz.py tests/engine/test_fuzz_probes.py
uv run mypy tests/engine/fuzz.py tests/engine/test_fuzz_probes.py
```

## Out of scope

- Probe contents; `scripts/full_bot_test.py` caps.

## Result

### Changed files

- `tests/engine/fuzz.py` - `_Probe.roundtrip_every` now defaults to `1` independently of
  `web_data_every` (`None` is still accepted for legacy replay params and resolves to `1`);
  `--roundtrip-every` CLI default is `1`; both `--web-data-every` and `--roundtrip-every`
  help texts state the independence.
- `tests/engine/test_fuzz_probes.py` - added
  `test_web_data_every_alone_keeps_default_roundtrip_and_heavy_frequency`: with only
  `web_data_every=50`, round-trip oracle, `Invariants.check(heavy=True)` and before/after
  web-data fetches fire on every step (default frequency 1).
- `docs/tickets/T-0763-fuzz-roundtrip-default-independent-of-web-data.md` - status, Result.

### QA

- `uv run pytest -q tests/engine/test_fuzz_probes.py tests/test_tickets.py` - 32 passed.
- `uv run ruff check tests/engine/fuzz.py tests/engine/test_fuzz_probes.py` - No issues found.
- `uv run mypy tests/engine/fuzz.py tests/engine/test_fuzz_probes.py` - No issues found.
- Skipped (per orchestrator): fuzz game, e2e, engine suite.

### Anti-vacuity

Reverted the `_Probe.roundtrip_every` hunk in `tests/engine/fuzz.py` (back to following
`web_data_every`), ran the new test:
`assert 50 == 1` at `tests/engine/test_fuzz_probes.py:636`
(`probe.roundtrip_every == 1`). Restored the hunk and reran green:
`2 passed` (with `test_split_heavy_flags_fire_at_their_own_periods`).

### Open questions

None.

### Attempt 2

Review rework (Code Review SHOULD_FIX + Ponytail addendum, scope extended to `docs/bot/FUZZER.md`).

- `tests/engine/fuzz.py`: module docstring no longer says round-trip default = `--web-data-every`
  (default 1, independent); manual-run example thins both flags (`--roundtrip-every 10`);
  `--roundtrip-every` validation simplified to `args.roundtrip_every < 1`; comment at `_Probe`
  reworded ("absent in legacy bundles; resolves to 1").
- `docs/bot/FUZZER.md`: flag table separates `--web-data-every` from `--roundtrip-every` and
  notes thinning needs both; performance advice updated to `--web-data-every 5â€“10
  --roundtrip-every 5â€“10`.
- `tests/engine/test_fuzz_seats.py`: added matching `roundtrip_every` at 4 `web_data_every=1000/20`
  thinning sites.
- `tests/engine/test_fuzz_from_saves.py`: added matching `roundtrip_every=1000` at 5 thinning
  sites (left the `web_data_every=1` test untouched).
- `tests/engine/test_fuzz_novelty.py`: added matching `roundtrip_every=1000` at 3 sites.
- `tests/engine/test_fuzz_probes.py`: folded the T-0763 assertion into
  `test_split_heavy_flags_fire_at_their_own_periods` (`heavy` tracked in its harness, one
  `web_data_every=50` case); removed the duplicate standalone test.

QA:

- `uv run pytest -q tests/engine/test_fuzz_probes.py tests/engine/test_fuzz_seats.py tests/engine/test_fuzz_from_saves.py tests/engine/test_fuzz_novelty.py tests/test_tickets.py`
  - 73 passed in 103.57s (wall 105.7s).
- `uv run ruff check tests/engine/fuzz.py tests/engine/test_fuzz_probes.py tests/engine/test_fuzz_seats.py tests/engine/test_fuzz_from_saves.py tests/engine/test_fuzz_novelty.py`
  - All checks passed.
- `uv run mypy tests/engine/fuzz.py tests/engine/test_fuzz_probes.py tests/engine/test_fuzz_seats.py tests/engine/test_fuzz_from_saves.py tests/engine/test_fuzz_novelty.py`
  - Success: no issues found in 5 source files.
- Skipped (per orchestrator): fuzz game, e2e, engine suite.

Anti-vacuity (folded test): reverted only the `_Probe.roundtrip_every` hunk in
`tests/engine/fuzz.py`; `test_split_heavy_flags_fire_at_their_own_periods` failed at
`tests/engine/test_fuzz_probes.py:605` with `assert 50 == 1` (`probe.roundtrip_every`). Restored
the hunk; reran the full set green (73 passed).
