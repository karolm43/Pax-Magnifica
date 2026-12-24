---
id: T-0912
title: Hunt for hidden bugs of four kinds in the rules engine - report and failing tests, no fixes
status: open
owner: builder
scope: backend
created: 2026-12-24
---

## Goal

We know which old bugs of four kinds are still in the game, each one shown by a test, before friends play online. Nothing changes for the player in this ticket; the
fixes are separate tickets.

## Context

- Why: the release gate says 0 broken cards (`docs/audit/GATE.md`, row B) and the comparison of texts with code found no mismatch (`docs/audit/text_vs_code_v3/SUMMARY.md`), and still the reviews of
  2026-12-24 met old bugs. Those checks look at one card alone. The bugs sat where two things meet.
- The four kinds, each with the case that was really found:
  - **A. Wrong moment.** An effect answers an event in a phase, turn or for a player its text does not name. Case: Checks and Balances "Against" (T-0910).
  - **B. Hidden information too early.** A form, reason, label or list shows another hand, a deck or a secret objective before the effect resolves, or to the wrong player. Case: Lie in Wait (T-0910).
  - **C. The same rule written twice.** A second calculation beside the central one gives a different answer. Cases: payment pickers (T-0910), the second research (T-0911).
  - **D. Twice in a row.** The second use in the same window, turn or resolution works on facts from before the first. Case: the second research (T-0911).
- Size: about 526 `@on_event` handlers and 172 `register_effect_inputs` in `src/core/`. Kinds A and B can be walked by a test; C and D need reading.
- Authority: `docs/rules_tirules/`, card texts in `assets/`; a doubt is written down as a question, never decided from memory.
- Tools that exist: the walk over all action cards in `tests/test_card_hold.py`, `uv run python -m src.audit.timing_catalog`, `uv run python -m src.audit.hook_coverage`, `src/core/visibility.py`,
  `graphify affected <symbol>`.
- Official content decides (v1). A find in PAX content is listed in a separate table.

## Steps

1. `+tests/test_hidden_information_walk.py` (B): for every component with a form, change what the viewer may not see (other hands, order of decks, others' secret objectives) and keep the public
   counts the same. Form, playability and reason must not change. An effect whose resolution really looks at hidden cards is on a short list with the ruling.
2. `+tests/test_event_moment_walk.py` (A): list the handlers whose text names a phase, step or player and whose registration has no matching condition (`where`, `condition`, `subject`). Fire the event at
   the wrong moment for each and look for a change of state. First the effects that outlive their phase (`Duration.GAME`, `Duration.ROUND`).
3. C: for every central point of `docs/rules/R43.md` 43.1a (payment, trade goods, tokens, exhaust, control, units, technology, points) look for a second calculation in `src/core/`, `src/api/`, `src/engine/` and
   for one in `frontend/src/` that decides what is offered. Compare both on real inputs.
4. D: effects and windows that can be used twice in one resolution (two researches, two productions, two agendas, several planets explored or invaded, repeated cards such as Scuttle).
   Play the second use on facts changed by the first.
5. Every find gets the smallest test that shows it, marked `xfail(strict=True)` with the find's number: A and B in the files above, C and D in `+tests/test_hidden_bugs_found.py`. No test, no find: a suspicion
   that could not be shown goes into its own list.
6. `+docs/audit/hidden_bugs/REPORT.md`: one row for each find - number, kind, component, what the player sees, ruling with line, `file:line`, test, how likely in a real game. Then the suspicions,
   the PAX table, and what was not looked at.

## Done when

- Kinds A and B have a walk that stays in the suite and fails for a new card with the same fault.
- Every row of the report has a strict xfail test that is red for the stated reason, not because of its setup.
- The report says for each kind how much was checked and how much was not.
- No file in `src/` or `frontend/` is changed.
- `## Result` has `### Anti-vacuity`: with the fixes for Lie in Wait and Checks and Balances taken out for a moment, the two walks find them.

## QA

```bash
uv run pytest -q -n auto tests/test_hidden_information_walk.py tests/test_event_moment_walk.py tests/test_hidden_bugs_found.py tests/test_tickets.py
uv run ruff check tests
uv run mypy tests/test_hidden_information_walk.py tests/test_event_moment_walk.py tests/test_hidden_bugs_found.py
```

## Out of scope

- Fixing anything: the director writes the fix tickets from the report.
- Whole games by bots, fuzz and arena runs (rule of 2026-12-23), Playwright.
- Bugs of the look, and the server gaps of T-0884 and T-0895.
