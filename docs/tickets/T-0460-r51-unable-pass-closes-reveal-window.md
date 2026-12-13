---
id: T-0460
title: R51 records that an unable voter's pass closes the "after the agenda is revealed" window
status: done
owner: scribe
scope: rules
created: 2026-12-13
---

## Goal

Our agenda rules summary states, as a user decision, when the "after an agenda is revealed" window (Veto, riders
and similar) closes in a PAX game where the first voter cannot vote: their pass closes it, in the agenda phase and
in an Executive Order agenda alike. T-0461 codes the Executive Order case from this line.

## Context

- User decision 2026-12-13 (director session): an unable voter's pass (PAX Absol 8.14b - not an abstention,
  recorded in `agenda.blocked`) is the first voter's decision and closes the reveal window, exactly like a vote or
  an abstention, in both the agenda phase and an Executive Order agenda.
- Today: agenda phase already does this (T-0419, `src/core/hooks/reactions_agenda.py:127-135`); Executive Order does
  not (`:129-132`, residual noted by T-0419).
- PAX unable voter: `src/core/agenda_phase.py:1135-1157`; ruling `docs/rules_pax/R_absol_rules.md` (8.14b),
  summary `docs/rules/R51.md:13-15` (voting rules), Executive Order `docs/rules/R62.md:389`.

## Steps

1. `docs/rules/R51.md` - in the voting rules near `:13-15`, add one bullet: the reveal window closes at the first
   voter's decision (vote, abstention, or a PAX unable pass); "✅ User decision (2026-12-13)"; applies to Executive
   Order agendas too (cross-reference R62 Executive Order).

## Done when

- `docs/rules/R51.md` carries the bullet with the date and both cases.

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Code and tests (T-0461); other R sections.

## Result

- `docs/rules/R51.md`: added one bullet after the voting rules (near `:13-15`) stating that the "after the
  agenda is revealed" window (Veto, riders and similar) closes at the first voter's decision — a vote, an
  abstention, or, in PAX, a pass by a player who cannot vote (Absol 8.14b; not an abstention, recorded in
  `agenda.blocked`). Marked "✅ User decision (2026-12-13)" and extended to Executive Order agendas too,
  cross-referencing R62 (Executive Order), not only the agenda phase.
- This ticket (`status: review`, this Result). No code or tests changed; T-0461 codes the Executive Order case.
- Tested: `uv run pytest -q tests/test_tickets.py` — 6 passed in 0.45s. Nothing else in `## QA`.
