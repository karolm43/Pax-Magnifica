---
id: T-0233
title: PAX Rickar Rickani - the flagship bonus stacks with the location bonus (+4)
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

In a PAX game, the Winnu flagship fighting the player who holds the Custodians token in Mecatol Rex, the Winnu
home system or a legendary-planet system gets +4 on its combat rolls (+2 for the location, +2 for the flagship
clause). Each clause alone still gives +2.

## Context

- User decision 2026-12-08 (final): the two clauses stack. Replaces the [C] point `docs/rules_pax/C_leaders.md:336-338`
  ("does not add to the location bonus"); audit row L "rickar-rickani/2" in
  `docs/rules_pax/audit_2026-12-08/REPORT.md`.
- Card: `assets/data/leaders/black_spectrum.json:236-246` (two separate "Apply +2" sentences).
- The official ruling "a system that meets several location conditions still gives one +2"
  (`docs/rules_tirules/F_winnu.md`, `C_leaders.md:333-334`) stays: several location conditions = one +2.
- Engine: `src/core/hooks/factions/winnu.py:728-745` (`rickar_rickani_pax` returns early with the location +2).

## Steps

1. `winnu.py` — `rickar_rickani_pax` returns location bonus (+2 once) plus flagship bonus (+2) when both apply;
   numbers from the existing constant / card text, no new literal.
2. `docs/rules_pax/C_leaders.md:336-338` — the point becomes `[U]` (`src: ...; user 2026-12-08`), same position;
   `docs/rules/R61.md` or the R section that describes the PAX card — same; `docs/rules_pax/audit_2026-12-08/DECISIONS.md`
   — add the decision under the L rows.
3. Tests: flagship vs Custodians holder in Mecatol Rex = +4; flagship vs a non-holder in Mecatol = +2; flagship vs
   holder outside special systems = +2; non-flagship in Mecatol = +2. Cite `@pax_ruling`; update
   `tests/pax_rulings_status.json`.

## Done when

- The four cases above hold.

## QA

```bash
uv run pytest -q tests/factions/test_flows_winnu.py tests/factions/test_winnu.py tests/factions/test_rulings_winnu.py tests/test_pax_literal_guard.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
uv run ruff check src/core/hooks/factions/winnu.py
uv run mypy src/core/hooks/factions/winnu.py
```

## Out of scope

- The official Rickar Rickani, other Winnu components, `frontend/**`.

## Result

### Changed files

- `src/core/hooks/factions/winnu.py` — `rickar_rickani_pax` now computes the location bonus first and adds the
  flagship bonus when the opponent holds the Custodians token; several location conditions still give one +2.
- `docs/rules_pax/C_leaders.md` — the Rickar Rickani point became `[U]` (stacking, `src: ...; user 2026-12-08`),
  same position/index.
- `docs/rules/R61.md` §61.9 — the PAX winnucommander sentence now says the two clauses stack (+4).
- `docs/rules_pax/audit_2026-12-08/DECISIONS.md` — L51 decision row appended under "Rare (L)".
- `tests/factions/test_winnu.py` — `test_rickar_rickani_pax_klauzule_sie_sumuja` (four cases + official card
  unchanged).
- `tests/pax_rulings_status.json` — `C_leaders/rickar-rickani/2` points at the new test.

### Review round (2026-12-08)

- `tests/factions/test_winnu.py` — added the third-player Custodians holder case: the flagship clause
  gives nothing, so the flagship gets 0 outside the special systems and only the location +2 (2) in
  Mecatol Rex. A `p3` player (Hacan) is added to the state in that test.
- `tests/pax_rulings_status.json` — removed the `C_leaders/rickar-rickani/2` entry again; the test cites
  the point through `@pax_ruling`, so the guard does not need a status (it allows both, but the marker
  is now the single citation).
- `uv run pytest -q tests/factions/test_winnu.py` → `11 passed`; ruff/mypy on the file clean.

### QA

```text
uv run pytest -q tests/factions/test_flows_winnu.py tests/factions/test_winnu.py tests/factions/test_rulings_winnu.py tests/test_pax_literal_guard.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
65 passed in 11.29s

uv run ruff check src/core/hooks/factions/winnu.py
Ruff: No issues found

uv run mypy src/core/hooks/factions/winnu.py
mypy: No issues found
```

Skipped checks: full suite, `tests/engine/`, frontend — untouched by this ticket.

### Anti-vacuity

- Test: `tests/factions/test_winnu.py::test_rickar_rickani_pax_klauzule_sie_sumuja`.
- With the old early return restored (flagship vs Custodians holder in Mecatol Rex):
  `uv run pytest -q tests/factions/test_winnu.py::test_rickar_rickani_pax_klauzule_sie_sumuja` →
  `1 failed`, `tests\factions\test_winnu.py:190: AssertionError: assert 2 == 4`.
- With the change restored: `1 passed in 0.62s`; then the full QA command above green (65 passed).

### Open questions

None. The user decision (2026-12-08) is sourced; the official "several location conditions = one +2"
(`F_winnu.md`) is preserved.
