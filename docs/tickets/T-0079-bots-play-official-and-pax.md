---
id: T-0079
title: Arena and bench run bots on the official game or on PAX
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

Bots can play, be benchmarked and later be trained both on the official game and on PAX. A bot match picks the
content set explicitly, and results are reported per content set.

## Context

- Plan: `docs/plans/bot-ti4-plan.md` §10 ("Mieszanka partii", "Wyłączenie PAX": 60 % PAX / 40 % official).
- Facts: `src/arena/match.py:69-75` and `src/arena/bench.py:76-85` hardcode `variants.resolve_new_game(None)`;
  `src/engine/compute.py:252-308` builds the registry from the game state. Bot rules: `src/engine/CLAUDE.md`,
  `docs/rules/R65.md`.
- Depends on T-0075 (content set in state and new-game API). Read its `## Result` first.

## Steps

1. `src/arena/match.py`, `src/arena/bench.py` (+ their CLI entry points) — option `--content official|pax`; every
   match of a run uses that one content set and records it. Default `official` (no behaviour change). No mixed runs
   (user decision 2026-12-05: a game and a run are either fully official or fully PAX).
2. Arena/bench result output — split statistics per content set.
3. Tests (extend `tests/engine/test_arena.py`; `arena_variants` is also used by `tests/engine/test_greedy.py`
   and `tests/engine/test_legal_cache.py`): a PAX match builds a PAX registry; default stays official.

## Done when

- A short PAX bot match completes without errors and reports `pax-1.0`.
- Default runs are identical to before.

## QA

```bash
uv run pytest -q tests/engine/test_bot_runner.py tests/engine/test_arena.py tests/engine/test_greedy.py tests/engine/test_legal_cache.py
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Bot training itself, network weights, any strategy change; frontend; PAX card effects.

## Result

**Status: review.** Arena and bench take `--content official|pax`; every match of a run uses
that one content set, records it, and the report/bench output splits by it. Default remains
`official` with unchanged game content.

Changed files:
- `src/arena/config.py`: `ArenaConfig.content` (`official` default), `content_set()`,
  validation (`--content`), JSON round-trip of the field; `CONTENT_CHOICES`.
- `src/arena/match.py`: process cache keyed by content set (`arena_registry(content_set)`),
  `arena_variants(content_set)` kept as the legacy tuple for the engine tests; `Match.content_set`
  and `MatchResult.content_set` (also in `outcome()` and `to/from_dict`); `play_match` builds the
  match's registry and passes `content_set` to `NewGameOptions`.
- `src/arena/tournament.py`: every match of a seed/run carries `config.content_set()`; faction
  sampling uses that content set's registry.
- `src/arena/__main__.py`: `--content official|pax` (default `official`), faction validation on
  the chosen set's registry, content in the run banner.
- `src/arena/bench.py`: `--content official|pax`, per-position content set, content column in
  the table and a median-per-content-set summary; table/position take the content set.
- `src/arena/report.py`: `ContentReport` section (matches/valid/invalid/endings/standings) in
  `Report`, text output, JSON (`summary.content`, `summary.content_sets`, top-level
  `content_sets`); contestant rows refactored into one helper.
- `tests/engine/test_arena.py`: official default (empty PAX plan, report `official`), a short
  PAX match (PAX registry + `pax-1.0` in state/result/report), invalid `--content`, match/JSON
  round-trip of the content set, report split over two sets.

QA (run in this session):
- `uv run pytest -q tests/engine/test_bot_runner.py tests/engine/test_arena.py tests/engine/test_greedy.py tests/engine/test_legal_cache.py` — **75 passed** (290.49s).
- `uv run ruff check src tests` — clean.
- `uv run mypy src tests` — clean.
- Extra smoke checks: `tests/engine/test_arena.py` alone **24 passed**; `python -m src.arena --help`
  and `python -m src.arena.bench --help` show `--content {official,pax}`; a PAX
  `bench.table(...)` returns state/registry `pax-1.0`.

Skipped: full `tests/engine/` and the full suite (ticket QA is the four files above); a real
`python -m src.arena.bench` timing run (smoke-checked the PAX table instead); frontend checks
(backend-only).

Open questions / notes:
- `variants.resolve_new_game` and the legacy `variant_ids`/`agenda_variant` fields in
  `NewGameOptions` are untouched (out of scope, `src/core/`); the arena no longer uses them but
  `arena_variants()` remains for `test_greedy.py` / `test_legal_cache.py`.
- Reports still group by `MatchResult.content_set`, so replaying mixed results would render
  separate sections, although one arena run is always a single content set.

Orchestrator verification 2026-12-05: full non-engine pytest 6400 passed / 112 skipped; arena+greedy+legal_cache+bot_runner 75 passed; mypy src tests clean; ruff src tests clean; frontend tsc clean, vitest 1653 passed. Reviewer findings on T-0075 fixed in the second pass.
