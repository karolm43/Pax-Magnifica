---
id: T-0626
title: Briefing guard checks file name vs frontmatter faction; malformed file is a clear 422
status: done
owner: builder
scope: backend
created: 2026-12-16
---

## Goal

The user writes 30+ briefing files by hand. A briefing saved under the wrong file name (e.g. `hacan.md` with
`faction: creuss`) must fail the guard instead of showing the wrong faction's briefing in game, and a broken file
must give a readable error, not a crash.

## Context

- Guard `tests/test_faction_briefing.py:239-247` `test_guard_every_real_briefing_parses_and_resolves` loops
  `docs/briefing/*.md` via `_assert_valid_briefing_text` (`:58-82`); it checks only that `briefing.faction` is a known
  id / short name (`:67`), never against `path.stem`.
- `src/core/faction_briefing.py:212-234` `load_briefing` tries `<faction_id>.md` then `<short_name lower>.md` and
  returns `parse_briefing(...)` (`:103`) without checking that the frontmatter faction resolves to the requested one.
  Parser errors: `_fail` `:71-72` -> `ValueError("line N: ...")`.
- Route `src/api/routers/game.py:298-316` `GET /factions/{faction_id}/briefing`: unknown faction / no file -> 404;
  malformed file -> `ValueError` -> global handler `src/api/app.py:231-233` -> 422 with the parser message (works, but
  untested).
- Placeholders live in `docs/briefing/*.md`, drafts in `docs/briefing/drafts/` (not loaded).

## Steps

1. `src/core/faction_briefing.py` - `load_briefing` raises `ValueError` ("<file>: frontmatter faction X does not
   match Y") when the parsed faction does not resolve to the requested faction (id or short name, same resolution
   as the guard).
2. `tests/test_faction_briefing.py` - guard also asserts `path.stem` resolves to the same faction as the frontmatter;
   new tests: mismatched file -> `ValueError`; route returns 422 with the parser line message for a malformed file and
   for a mismatched file (use a tmp briefing dir the same way the existing route tests do).

## Done when

- Mismatched name and malformed file are both caught (unit + route tests); all real `docs/briefing/*.md` pass.

## QA

```bash
uv run pytest -q tests/test_faction_briefing.py
uv run ruff check src/core/faction_briefing.py src/api/routers/game.py tests/test_faction_briefing.py
uv run mypy src/core/faction_briefing.py src/api/routers/game.py tests/test_faction_briefing.py
```

## Out of scope

- Briefing content (`docs/briefing/**`, the user writes it), the frontend window.

## Result

Changed files:
- `src/core/faction_briefing.py` â€” `load_briefing` now checks that the parsed frontmatter faction resolves to the requested faction (`faction_id` or `short_name`, case-insensitive short name) and raises `ValueError("<file>: frontmatter faction X does not match Y")` otherwise.
- `tests/test_faction_briefing.py` â€” added `_resolve_faction_token` helper; the source guard now takes `file_stem` and asserts the file name resolves to the same faction set as the frontmatter; new tests for mismatched load (`test_load_briefing_rejects_mismatched_file_name`), guard mismatch (`test_guard_rejects_wrong_file_name`), route 422 on malformed file (`test_get_faction_briefing_malformed_file_returns_422`), route 422 on mismatched file (`test_get_faction_briefing_mismatched_file_returns_422`).
- `src/api/routers/game.py` â€” untouched (route already mapped `ValueError` to 422 through `app.py`'s global handler).

QA:
- `uv run pytest -q tests/test_faction_briefing.py` â€” 16 passed.
- `uv run ruff check src/core/faction_briefing.py src/api/routers/game.py tests/test_faction_briefing.py` â€” no issues.
- `uv run mypy src/core/faction_briefing.py src/api/routers/game.py tests/test_faction_briefing.py` â€” no issues.

Skipped: full suite / other test files (per ticket/lane instruction).

### Anti-vacuity

- Temporarily reverted the `load_briefing` mismatch check in `src/core/faction_briefing.py` to plain `parse_briefing(...)`; `uv run pytest -q tests/test_faction_briefing.py -k mismatched`:
  - `tests/test_faction_briefing.py:206` `Failed: DID NOT RAISE ValueError` (`test_load_briefing_rejects_mismatched_file_name`)
  - `tests/test_faction_briefing.py:282` `assert 200 == 422` (`test_get_faction_briefing_mismatched_file_returns_422`)
  - Restored the check; full file green (16 passed).
- Temporarily disabled the `file_stem` guard hunk in `tests/test_faction_briefing.py` (`if False and file_stem is not None:`); `uv run pytest -q tests/test_faction_briefing.py -k guard_rejects_wrong_file_name`: `tests/test_faction_briefing.py:303 Failed: DID NOT RAISE ValueError`. Restored; full file green (16 passed).
- `test_get_faction_briefing_malformed_file_returns_422` covers pre-existing behaviour (parser `ValueError` -> global 422 handler) that had no production hunk in this ticket; it fails if the route serves 200/500 instead of 422 with the parser line message.

Open questions: none.
