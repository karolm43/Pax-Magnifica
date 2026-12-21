---
id: T-0828
title: Compliance sweep and release gate row B report components whose text is unverified or changed
status: done
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

The release gate ("card does what its text says") turns red when any official card, ability or leader has text
that was never verified or changed since verification, and names those components, so "green" means the game was
checked against the current card wording.

## Context

- Spec: `docs/plans/architecture-deepening.md` § "Phase 09". Depends on T-0827 (`src/audit/text_pins.py`,
  `docs/audit/text_pins.json`).
- `src/audit/compliance_sweep.py`: classes incl. `INLINE` (`:130`), `_classify` (`:1101-1141`), `collect(...)`.
- `src/audit/gate.py`: row B `_compliance_row(sweeps)` `:143-185` (counts `broken`/`untested`, offenders
  `f"{label} {row.component_id} - {row.severity}"` `:149-154`, `_capped` `:96-97`, red only for `RELEASE_SETS`
  `:179-182`); `_collect_sweeps` `:188-197`. Official decides the row; PAX column is informational (user decision
  2026-12-19).
- Generated reports are regenerated, never hand-edited: `uv run python -m src.audit.gate --write` writes
  `docs/audit/GATE.md`.

## Steps

1. `src/audit/compliance_sweep.py` - each sweep row also carries the pin state from `text_pins.check` for its key
   (`ok` / `unverified` / `text_changed`); keep the existing classes unchanged (a pin issue is a separate column,
   not a new class, so `broken`/`untested` counts do not move).
2. `src/audit/gate.py` - row B also counts `unverified` and `text_changed`; red if either > 0 in a release set;
   offenders name the key and the pin state; PAX counts shown, informational.
3. Tests: extend `tests/test_compliance_sweep.py` and `tests/test_gate.py` (pin issue surfaces; row B red on an
   official issue, not on a PAX-only one; offenders capped).
4. Regenerate `docs/audit/GATE.md` with `uv run python -m src.audit.gate --write`.

## Done when

- `GATE.md` row B shows the unverified / text-changed counts; with the T-0827 seed it is honest (red if any official
  component is unverified), and the offenders list names them.
- Existing `broken`/`untested` numbers unchanged.

## QA

```bash
uv run pytest -q tests/test_compliance_sweep.py tests/test_gate.py
uv run python -m src.audit.gate --write
uv run ruff check src/audit/compliance_sweep.py src/audit/gate.py tests/test_compliance_sweep.py tests/test_gate.py
uv run mypy src/audit/compliance_sweep.py src/audit/gate.py tests/test_compliance_sweep.py tests/test_gate.py
```

## Out of scope

- Re-verifying components; changing pin data except through regeneration.
- Rows A, C-F.

## Result

Changed files:
- `src/audit/compliance_sweep.py` - `Row.pin_state` (`ok` / `unverified` / `text_changed`, default
  `ok`) filled from `text_pins.check(registry, pins)` in `collect`; severity classes and
  `broken` / `untested` counts unchanged. Missing pins file reads as no pins (all `unverified`).
- `src/audit/gate.py` - row B counts and displays `unverified` / `text_changed` per content set,
  red when any of the four counts is > 0 in a `RELEASE_SETS` (official) set, pin offenders
  `"<label> <key> - <pin_state>"`, PAX counts/offenders informational. Source text updated.
- `tests/test_compliance_sweep.py` - pin state matches `text_pins.check` for every row; a
  monkeypatched pin issue surfaces on its row without moving severity counts.
- `tests/test_gate.py` - `_sweep_row(..., key=, pin_state=)`; official `unverified` and
  `text_changed` turn row B red naming key + state; PAX-only pin issue stays green with PAX
  prefix; 25 unverified rows cap offenders at 20 with `offender_total` 25; shape test covers the
  new counts.
- `docs/audit/GATE.md` - regenerated with `uv run python -m src.audit.gate --write` (row B:
  official 0 unverified / 0 text_changed -> GREEN; PAX 34 unverified informational, top 20
  offenders listed).

QA:
- `uv run pytest -q tests/test_compliance_sweep.py tests/test_gate.py` -> 105 passed
- `uv run python -m src.audit.gate --write` -> wrote `docs/audit/GATE.md`
- `uv run ruff check ...` -> No issues found
- `uv run mypy ...` -> No issues found

Skipped: full suite, fuzz/arena runs, frontend QA (backend-only scope).

### Anti-vacuity

- `tests/test_compliance_sweep.py::test_rows_carry_pin_state_from_text_pins` and
  `::test_pin_issue_is_a_separate_column_and_keeps_severities`: with `collect` forcing
  `pin_state=PIN_OK`, both fail (`tests/test_compliance_sweep.py:520` AssertionError;
  `tests/test_compliance_sweep.py:544` `assert 'ok' == 'text_changed'`). Restored; green in the
  105-passed run above.
- `tests/test_gate.py::test_official_pin_issue_turns_row_b_red_naming_key_and_state[unverified]`,
  `[text_changed]`, `::test_pax_only_pin_issue_keeps_row_b_green`,
  `::test_row_b_pin_offenders_are_capped`: with row B's pin counts zeroed and pin offender loop
  disabled, all 4 fail (`test_gate.py:458` etc.; `test_row_b_pin_offenders_are_capped` `assert
  row.red` False). Restored; green in the 105-passed run above.

Open questions: none.

### Attempt 2

Review findings addressed:
1. `Sweep.stale_pins` carries sorted `stale_pin` keys per content set; row B counts
   `stale_pin`, red when official > 0 (PAX informational) and lists
   `"<label> <key> - stale_pin"` offenders. Test: orphan official pin turns row B red and is
   named (plus PAX-only stale stays green).
2. Row B target/source wording and gate docstrings now say text pins cover catalog components
   only (leaders, technologies, units, abilities, breakthroughs, planets, attachments are not
   pinned - T-0827 follow-up); no `unpinned` state invented.
3. One offender line per component: `"<label> <key> - <severity> + <pin_state>"` (single
   slot). Pin issues on `not-used` rows are skipped in both counts and offenders (outside the
   reachable universe, not in play), documented in `_pin_issue_rows` and gate docstrings; this
   drops one PAX unverified row (`promissory_notes:<color>_sftt`, not-used), so PAX shows 33.
4. One shared `_pin_issue_rows(sweep)` pass feeds `numbers()` and `offenders()`; duplicate
   pin-state constants removed - `Row.pin_state` is `text_pins.PinKind | Literal["ok"]` and gate
   derives the issue spellings from `text_pins.PinKind` via `typing.get_args`.
5. `_pin_issues` catches `OSError` / `JSONDecodeError` from `load_pins` and treats the file as
   absent (`unverified` for every catalog component) instead of aborting. Tests cover missing
   and corrupt pins JSON.

QA (Attempt 2):
- `uv run pytest -q tests/test_compliance_sweep.py tests/test_gate.py` -> 111 passed
- `uv run python -m src.audit.gate --write` -> wrote `docs/audit/GATE.md`
- `uv run ruff check src/audit/compliance_sweep.py src/audit/gate.py tests/test_compliance_sweep.py tests/test_gate.py` -> No issues found
- `uv run mypy src/audit/compliance_sweep.py src/audit/gate.py tests/test_compliance_sweep.py tests/test_gate.py` -> No issues found

Skipped: full suite, fuzz/arena runs, frontend QA (backend-only scope).

### Anti-vacuity (Attempt 2)

- `test_stale_pin_key_is_carried_on_the_sweep` and
  `test_missing_or_corrupt_pins_file_reads_as_unverified[None]` / `[{not json]`: with
  `stale_pins` forced empty and the try/except removed, all 3 fail (`JSONDecodeError` /
  `FileNotFoundError` escapes; stale assertion fails). Restored; green above.
- `test_not_used_row_pin_issue_is_not_a_row_b_offender`: with the `severity != UNUSED` guard
  removed, fails `assert not row.red` (`test_gate.py:525`, unverified 1, red True). Restored.
- `test_official_pin_issue_turns_row_b_red_naming_key_and_state[unverified]`, `[text_changed]`,
  `test_pax_only_pin_issue_keeps_row_b_green`, `test_official_stale_pin_turns_row_b_red_and_is_named`,
  `test_pax_only_stale_pin_keeps_row_b_green`: with pin issue rows disabled, stale count
  zeroed and stale offender lines removed, all 5 fail. Restored; green above.
