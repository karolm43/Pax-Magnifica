---
id: T-0937
title: Five suspicions from the hidden bug hunt are proved and fixed, or closed
status: open
owner: builder
scope: backend
created: 2026-12-25
---

## Goal

Effects that wait for an answer use the board as it is when they go on, not as it was when they began. For five places where the code looks as if it could go wrong, there is afterwards either a fix or a reason why it cannot happen in a game.

## Context

`docs/audit/hidden_bugs/REPORT.md`, `## Suspicions`, S-4 to S-8 (T-0912). All five keep a count or a list from an earlier moment. None has been shown in a game. Lines of 2026-12-25:

| # | Place | Question |
|---|---|---|
| S-4 | Trilossa Aun Mirik, `src/core/hooks/factions/argent.py:489-555` | A second production lands while the first placement is still open: is the second one lost? |
| S-5 | PAX Preservation of Historical Sites, `src/core/exploration.py:1384` `resume_exploration`, `src/core/hooks/agendas_pax_4.py:1862` | A planet in the queue can no longer be explored when its turn comes (`start_exploration`, `:1370`, filters, the resume does not) |
| S-6 | Ixthian Artifact, `src/core/hooks/agendas_directives.py:290-332` | Units come into a waiting zone during the pause: are too few destroyed? |
| S-7 | Invasion by a component, `src/core/invasion.py:939-946` | The units of the second system change while the first is resolved |
| S-8 | `src/core/battle.py:1050`, `:1740` | One player's effect changes the hits of the other after `ctx["hits"]` was already counted: does anybody read the old number? |

Rulings: `docs/rules_tirules/C_agendas.md` (Ixthian Artifact), `R_exploration.md:15`, `:33`, `R_invasion.md`, `F_argent.md`. Section of the rules first when a ruling and `docs/rules/` differ.

## Steps

1. For each row look for a real way there: which effect, card or bot move can happen in that pause through the ordinary routes? Try it in a test through the routes or the core functions that the routes call, not with an edited state.
2. If it goes wrong: keep the test and fix the place by reading the state again when the effect goes on. Do not add a second bookkeeping.
3. If nothing can happen in that pause: write in `## Result` which rule or guard prevents it, with the line, and add a test for that guard when there is none.
4. `docs/audit/hidden_bugs/REPORT.md`: one line of outcome for each of the five.

## Done when

- Every row has an outcome with a test or a line of code as evidence; "not found" alone is not an outcome.
- `### Anti-vacuity` for every fix.

## QA

```bash
uv run pytest -q tests/test_hidden_bugs_found.py tests/factions/test_argent.py tests/test_exploration.py tests/test_invasion.py tests/test_battle.py tests/test_agenda_effects.py
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- New hunts for bugs, whole bot games, the other parts of the report.
