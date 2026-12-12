---
id: T-0363
title: The Tribunii: hero and technology halves documented as one component, token clause tested
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

The Keleres "The Tribunii" ability is recognisably one component in code and tests: the setup half (hero /
home systems) and the starting-technology half point at each other, the command/control token sub-clause
has its own test, and the "2 technologies" number is marked as the user's decision, not an assumption.

## Context

- `docs/audit/full_app_review_2026-12-11/wave2_text_vs_code.md:10-86`: asset text
  `assets/data/abilities/other.json:114-118`; setup half `src/core/setup_service.py:395-443`; registered
  `covers` effect `src/core/hooks/factions/keleres.py:266-283`; `TRIBUNI_TECHS = 2` at `keleres.py:119` with an
  ASSUMPTION comment although `docs/rules/R16.md:46` records the user decision (2026-11-30).
- Tests: `tests/factions/test_keleres.py:172` (self-referential), flows `tests/factions/test_flows_keleres.py`.

## Steps

1. `src/core/hooks/factions/keleres.py` - comment at `:119` cites the `R16.md:46` user decision; docstrings
   of both halves reference each other (no behaviour change).
2. `tests/factions/test_keleres.py` - assert the count against the rule (2), not the constant; new test for the
   command/control token sub-clause from the asset text.

## Done when

- No ASSUMPTION marker left on The Tribunii; token clause tested.

## QA

```bash
uv run pytest -q tests/factions/test_keleres.py tests/factions/test_flows_keleres.py
uv run ruff check src/core/hooks/factions/keleres.py tests/factions/test_keleres.py
uv run mypy src/core/hooks/factions/keleres.py
```

## Out of scope

- Behaviour changes.

## Result

Changed files (only the ticket's scope):

- `src/core/hooks/factions/keleres.py` (comments/docstrings only, no behaviour change):
  - `TRIBUNI_TECHS = 2` comment now cites `docs/rules/R16.md` 16a and the user's decision of
    2026-11-30 (`R16.md:46`); the `⚠️ ASSUMPTION` marker on The Tribunii is gone (the two
    remaining ASSUMPTION markers in the file are Xander's and Odlynn's, untouched).
  - The Tribunii section header and `the_tribunii` / `tribuni_options` docstrings now describe
    the component as one: setup half (hero/home/tokens) in `core/setup_service.py`
    (`variant_mentor`, `_require_unused_mentors`, `_fitting_variant`) + faction data, and the
    starting-technology half in this hook. `setup_service.py` itself was out of scope and is
    unchanged (its docstrings already cite The Tribunii, RULES.md 62.25).
- `tests/factions/test_keleres.py`:
  - `test_tribunii_technologie_innych_graczy`: count asserted against the rule's literal `2`,
    not `keleres.TRIBUNI_TECHS`.
  - New `test_tribunii_tokeny_dowodzenia_i_kontroli_mentora` (`abilities:the_tribuni#2` asset
    clause "take that faction's home system, command tokens, and control tokens"): for every
    variant, through the real setup path (`faction_setup.apply_setup_to_state`), the home
    system mirrors the mentor's planets (registry resources/influence values), all home
    planets start controlled (`controlled_planets` + `planet_owners`), and the starting
    command-token allocation is present (3 tactical / 3 fleet / 2 strategic + 8
    reinforcements, via `command_tokens`). The engine models no per-faction plastic supply
    (`tests/rulings_status.json`, R_command_tokens/notes/1) - noted in the test.
  - New `test_tribunii_liczba_technologii_to_decyzja_uzytkownika`: guards that the
    `TRIBUNI_TECHS` line cites R16 / 2026-11-30 and carries no ASSUMPTION marker.

Rulings preview: `uv run python -m tests.rulings keleres` → "unknown faction" (valid names
printed); ran per variant instead: `keleresa`, `keleresm`, `keleresx` (the-tribunii 1-2 and
`abilities:the_tribuni#1..#3` as expected).

### Anti-vacuity

- New guard test on the OLD production code:
  `test_tribunii_liczba_technologii_to_decyzja_uzytkownika` FAILED -
  `assert 'R16' in 'TRIBUNI_TECHS = 2  # RULES.md 16a (⚠️ ASSUMPTION: ...)'`
  (tests/factions/test_keleres.py:274). After the comment change: green
  (`-k tribunii`: 5 passed).
- Mutation of the production constant: temporarily set `TRIBUNI_TECHS = 1` (edit tool, own
  file) → `test_tribunii_technologie_innych_graczy` FAILED at the literal assertion:
  `assert field["min"] == field["max"] == 2` → `assert 1 == 2` (line 175). The old
  constant-based assertion would have stayed green under this mutation (1 == 1). Restored
  `= 2` → green again. (A trial with `= 3` failed earlier at offer lookup - min=max=3 of 3
  options yields no offer - so the `= 1` mutation is the recorded one.)
- The token test covers existing behaviour that this ticket forbids changing (no behaviour
  changes in scope): it passes on the old code by design and guards `apply_setup_to_state`
  against regressions; its expectations come from the registry mentor data and literal
  starting pools, not from the code under test.

### QA

- `uv run pytest -q tests/factions/test_keleres.py tests/factions/test_flows_keleres.py` →
  89 passed, 3 failed. The 3 failures are `test_keleres_rider_przez_api[keleresa/keleresm/
  keleresx]` (`assert 'p2' in agenda["blocked"]` → `[]`): pre-existing in the shared working
  tree - parallel builders have uncommitted changes to `queued_plays.py`,
  `promissory_play.py`, agenda/hold paths etc., and this ticket's production diff is
  comments/docstrings only (`git diff` inspected). Re-ran split: `test_keleres.py` alone →
  77 passed; `test_flows_keleres.py -k "not rider_przez_api"` → 12 passed.
- `uv run ruff check src/core/hooks/factions/keleres.py tests/factions/test_keleres.py` →
  All checks passed.
- `uv run mypy src/core/hooks/factions/keleres.py` → Success: no issues found.

Open questions: none. Not committed (orchestrator owns the commit).
