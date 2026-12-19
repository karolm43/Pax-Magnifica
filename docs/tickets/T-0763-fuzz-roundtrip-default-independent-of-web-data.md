---
id: T-0763
title: Fuzz round-trip / heavy probes keep their own frequency when web-data checks are thinned
status: open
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
