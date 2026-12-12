---
id: T-0413
title: PAX Absol rules - a player who cannot vote is not an abstainer for outcome effects
status: open
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Under the PAX Absol rules, a player with no votes (or who cannot vote) is not treated as having abstained, so
agendas that hit "each player who abstained" (e.g. PAX Revolution For) do not hit them. The official game keeps
today's behaviour.

## Context

- Ruling (PAX): `docs/rules_pax/R_absol_rules.md:34` (`8-agenda-phase/3`, 8.14b) and `:76` (`agenda-phase/1`).
- Official ruling stays: `docs/rules_tirules/R_agenda_phase.md:54` ("Casting zero votes ... is the same as
  abstaining") - do NOT change the official path; gate the new behaviour on the PAX Absol rules being active
  (find how other `R_absol_rules` differences are gated - grep `absol` in `src/core/agenda_phase.py`).
- Code: `src/core/agenda_phase.py:1083-1094` `abstain` always appends to `agenda.abstained`; outcome hooks read
  that list (`src/core/hooks/agendas_pax_4.py:210-214` `_abstainers`).
- Strict xfail to flip: `tests/rulings_general/test_rulings_pax_absol_rules.py:329`
  (`test_a_no_votes_player_is_not_an_abstainer_for_outcome_effects`); see the notes at `:284` and `:450`.
- The voting record / Activity should still show the player did not vote (just not as "abstained" for effects);
  keep `tests/test_activity.py` green.

## Steps

1. `src/core/agenda_phase.py` - under PAX Absol rules, a player with max votes 0 (or unable to vote, unused
   vote-despite-unable ability included) is not recorded in `agenda.abstained`.
2. `tests/rulings_general/test_rulings_pax_absol_rules.py` - remove the xfail; add an official-game control
   (unable voter still counted as abstained there).
3. Orchestrator at commit: drop the `todo` entries for `R_absol_rules/8-agenda-phase/3` and
   `R_absol_rules/agenda-phase/1`.

## Done when

- PAX: unable voter gets no abstainer effect; official unchanged; both proved by tests.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_pax_absol_rules.py tests/test_agenda_phase.py tests/test_activity.py tests/test_pax_agendas_4.py
uv run ruff check src/core/agenda_phase.py
uv run mypy src/core/agenda_phase.py
```

## Out of scope

- `src/core/hooks/agendas_pax_4.py` (T-0412).
