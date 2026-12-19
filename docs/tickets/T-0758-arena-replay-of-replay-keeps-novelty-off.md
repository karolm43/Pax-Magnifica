---
id: T-0758
title: Arena replay of a replay keeps novelty off when the original had it off
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Replaying an arena failure gives the same game every time, also when the failure file itself came from a
replay: novelty (the "seen" moves) stays off if the first game had it off.

## Context

- T-0733 review NIT "arena second-generation replay re-enables seen" (`docs/handoff/ACTIVE.md:19`).
- `src/arena/match.py:735-772` `replay_document`: a document with a `"seen"` list sets
  `seen_input=..., disable_seen=False`; a pre-T-0733 failure file without `"seen"` sets `disable_seen=True`.
- `src/arena/match.py:605` - a match that did not track seen still writes `seen=[]`
  (`sorted(match_seen) if track_seen else []`), so the failure file of a legacy replay carries `"seen": []`,
  and replaying that file turns novelty back on (`disable_seen=False`).
- Config round-trip: `src/arena/config.py:380-420` (`config_to_dict` / `config_from_dict`, field near `:287`).

## Steps

1. `src/arena/config.py` / `src/arena/match.py` - make the "novelty off" choice survive: persist
   `disable_seen` in `config_to_dict` / `config_from_dict` (old documents without the key keep today's
   behaviour), or write no `"seen"` key when the match did not track seen. Pick one, say which in `## Result`.
2. `tests/engine/test_arena.py` - legacy failure file -> replay -> its failure file -> replay again: the second
   replay has novelty off and the same decisions as the first.

## Done when

- The new test passes; reverting step 1 makes it fail (anti-vacuity).
- Existing `tests/engine/test_arena.py` and `tests/engine/test_fuzz_novelty.py` stay green.

## QA

```bash
uv run pytest -q tests/engine/test_arena.py tests/engine/test_fuzz_novelty.py tests/test_tickets.py
uv run ruff check src/arena/config.py src/arena/match.py tests/engine/test_arena.py
uv run mypy src/arena/config.py src/arena/match.py tests/engine/test_arena.py
```

## Out of scope

- `tests/engine/fuzz.py` novelty; the seen-file lock.
