---
id: T-0233
title: PAX Rickar Rickani - the flagship bonus stacks with the location bonus (+4)
status: open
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
