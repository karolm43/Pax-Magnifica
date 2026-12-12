---
id: T-0354
title: Rules docs record the user's 2026-12-12 rulings on the open assumptions
status: done
owner: scribe
scope: rules
created: 2026-12-12
---

## Goal

Every open assumption the full app review listed now carries the user's ruling in the rules corpus, so the
builders that follow code and test against a sourced rule instead of a guess.

## Context

- Source list: `docs/audit/full_app_review_2026-12-11/REPORT.md` section "Open assumptions" and
  `docs/audit/full_app_review_2026-12-11/wave4_assumptions.md` items 1-9.
- User rulings 2026-12-12 (director questions), cite as `user 2026-12-12` (a valid `src` token,
  `tests/test_pax_ruling_coverage.py` docstring):
  1. Minister of Policy short deck (`docs/rules_pax/C_agendas.md:389`): when the action deck cannot deal
     players + 1 cards, shuffle the action-card discard pile into the deck first, then deal. CHANGES the
     code (T-0355).
  2. Research Grant Reallocation (`C_agendas.md:545`): the elected player MAY research nothing (as coded).
  3. Search Warrant (`C_agendas.md:560`): several holders are asked in initiative order from the speaker,
     first refusal, an untaken card passes on (as coded).
  4. Sh'val, Harbinger (`docs/rules_pax/C_leaders.md:393`): "the defender" is the player who controls the
     planet - only one defender. CHANGES the code (T-0356).
  5. Integrated Economy PAX (`docs/rules_pax/C_technology.md:225`): a ground force produced into an adjacent
     system goes only onto a planet the player controls there (as coded).
  6. Enervate (`docs/rules_pax/F_firmament.md:45`): with several puppeted players the Obsidian (Firmament)
     player chooses the order of their strategic actions. CHANGES the code (T-0357).
  7. Summit with 0 command tokens in reinforcements (`docs/rules/R53.md:254`): unplayable (as coded).
  8. Magen Defense Grid (`C_technology.md:84-89`): already decided K10
     (`docs/rules_pax/audit_2026-12-08/DECISIONS.md:20`, owner picks); confirm the two bullets agree, no new
     decision.
  9. The Tribunii "2 technologies" (`src/core/hooks/factions/keleres.py:119`): already a user decision
     (`docs/rules/R16.md:46`, 2026-11-30) - the code comment is fixed in T-0363.
- Bullet rules: `docs/rules_pax/README.md` (an ASSUMPTION bullet is not a point; a decided rule becomes a
  classed point `[C]` with `src: user 2026-12-12`). Inserting a point renumbers later points of the section -
  then update `tests/pax_rulings_status.json` ids of that section in the same change.

## Steps

1. `docs/rules_pax/C_agendas.md` - items 1, 2, 3: replace each ASSUMPTION bullet with a `[C]` point,
   `src: card agendas/<id>; user 2026-12-12`.
2. `docs/rules_pax/C_leaders.md` - item 4; `docs/rules_pax/C_technology.md` - item 5 (+ item 8 check);
   `docs/rules_pax/F_firmament.md` - item 6 (both `:45` and the `:272` gap line).
3. `docs/rules/R53.md:254` - Summit: state the user ruling (2026-12-12) instead of the analogy.
4. `tests/pax_rulings_status.json` - new points enter as `todo` with reason "user ruling 2026-12-12, test in
   T-0355/T-0356/T-0357 or the PAX slice"; renumbered ids follow.

## Done when

- No `ASSUMPTION` left for items 1-7; `test_pax_ruling_coverage.py` and `test_ruling_coverage.py` green.

## QA

```bash
uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py
```

## Out of scope

- Code and tests (T-0355, T-0356, T-0357, the PAX slices); `src/**`.

## Result

Items 1-7 are recorded as `[C]` points with `src` `user 2026-12-12`. No `ASSUMPTION` remains for them.

- `docs/rules_pax/C_agendas.md`: Minister of Policy (short deck: shuffle the discard pile in first, then
  deal), Research Grant Reallocation (researching nothing is allowed) and Search Warrant (holders asked in
  initiative order from the speaker, first refusal, an untaken card passes on).
- `docs/rules_pax/C_leaders.md`: Sh'val, Harbinger (new point `sh-val-harbinger/7`: the defender is the
  player who controls the planet).
- `docs/rules_pax/C_technology.md`: Integrated Economy (new point `integrated-economy/7`: a ground force
  goes only onto a controlled planet in the adjacent system). Item 8 checked: the two Magen Defense Grid
  bullets agree (the owner picks the ground force, and only that force may cancel the hit with SUSTAIN
  DAMAGE), so no text changed.
- `docs/rules_pax/F_firmament.md`: Enervate (`enervate/4` promoted from `[C?]`; the Obsidian player chooses
  the order), and the Implementation gaps line now names T-0357 instead of the open assumption.
- `docs/rules/R53.md`: Summit is unplayable with 0 command tokens in reinforcements (user decision
  2026-12-12, replacing the analogy).
- `tests/pax_rulings_status.json`: the new and promoted points are `todo` (tests in T-0355, T-0356,
  T-0357 or the PAX slice); the reasons of `minister-of-policy/2`, `research-grant-reallocation/3` and
  `search-warrant/5` were updated to the user ruling. No point was renumbered: the insertions are at the
  end of their sections.

QA: `uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py
tests/test_tickets.py` - 21 passed.

Next: T-0355, T-0356 and T-0357 change the code to match items 1, 4 and 6.
