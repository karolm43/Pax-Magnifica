---
id: T-0410
title: PAX one-line fixes - Bribery under Representative Government, Colonial fewest, Minister of Industry docks
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Three PAX cards behave as their rulings say: Bribery cannot be played while PAX Representative Government (For)
is in force; Colonial Redistribution picks "the other player with the fewest VP" among the other players even
when the controller alone has the fewest; Minister of Industry gives +4 PRODUCTION to every space dock the owner
has, the PAX dock variants (e.g. Plenary Orbital) included.

## Context

- Bribery: ruling `docs/rules_pax/C_action_cards.md:38` (`bribery/5`); law text
  `assets/data/agendas/absol.json:460`; code `src/core/hooks/reactions_agenda.py:897-904` `_no_additional_votes`
  returns only `agenda_phase.single_vote(...)`. Fix: also true when `agenda_phase.votes_by_planet_count(...)`
  applies (the PAX law). Xfail: `tests/test_pax_action_cards.py:1918`
  (`test_pax_bribery_blocked_by_representative_government`). Playability and effect must share the check
  (docstring at `:898-903`).
- Colonial: ruling `docs/rules_pax/C_agendas.md:151` (`colonial-redistribution/4`); card
  `assets/data/agendas/absol.json:90`; code `src/core/hooks/agendas_pax.py:507-509` `_redist_candidates` takes the
  global fewest then drops the controller. Fix: drop the controller first, then take the fewest. Xfail:
  `tests/test_pax_agendas_1.py:2234` (`test_colonial_sole_fewest_controller_leaves_the_other_fewest`).
- Minister of Industry: ruling `docs/rules_pax/C_agendas.md:369` (`minister-of-industry/1`); card
  `assets/data/agendas/absol.json:305`; Plenary Orbital `"countsAs": "spacedock"` (`assets/data/units/absol.json:13`);
  code `src/core/hooks/agendas_pax_2.py:366-375` compares `base_type == _SPACE_DOCK`. Fix: use the central
  `is_space_dock(...)` test. Xfail: `tests/test_pax_agendas_3.py:1750`
  (`test_minister_industry_plus4_on_every_dock_including_pax_variants`).
- `tests/test_pax_action_cards.py:2843` (Tactical Bombardment xfail) is NOT this ticket - awaits a user decision.

## Steps

1. `src/core/hooks/reactions_agenda.py` - `_no_additional_votes` covers the PAX law too.
2. `src/core/hooks/agendas_pax.py` - `_redist_candidates` excludes the controller before the minimum.
3. `src/core/hooks/agendas_pax_2.py` - `industry_production` uses `is_space_dock`.
4. Remove the three xfail markers listed above.
5. Orchestrator at commit: drop the three `todo` entries in `tests/pax_rulings_status.json`.

## Done when

- The three tests pass without markers; official Representative Government / Bribery behaviour unchanged.

## QA

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/test_pax_agendas_1.py tests/test_pax_agendas_3.py tests/test_reactions_agenda.py
uv run ruff check src/core/hooks/reactions_agenda.py src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_2.py
uv run mypy src/core/hooks/reactions_agenda.py src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_2.py
```

## Out of scope

- Tactical Bombardment, Economic Equality, Emergency Session (await user decisions).

## Result

Changed files:

- `src/core/hooks/reactions_agenda.py` - `_no_additional_votes` also true when
  `agenda_phase.votes_by_planet_count(...)` applies (PAX Representative Government), so
  playability (`_bribery_ok`/`_distinguished_ok`) and the effects share the gate.
- `src/core/hooks/agendas_pax.py` - `_redist_candidates` excludes the controller first, then
  takes the fewest VP among the other players (speaker order).
- `src/core/hooks/agendas_pax_2.py` - `industry_production` uses the central
  `unit_catalog.is_space_dock(...)` (PAX dock variants included); unused `_SPACE_DOCK` removed.
- `tests/test_pax_action_cards.py`, `tests/test_pax_agendas_1.py`,
  `tests/test_pax_agendas_3.py` - the three strict xfail markers removed. Note on the Bribery
  test: `play_action_card` surfaces the no-open-window refusal (the `available()` reason),
  not the effect's message, so the test now asserts that on the play path and asserts the
  "Representative Government" message on the effect directly (the existing official-law test
  pattern in `tests/test_reactions_agenda.py`); trade goods still asserted unspent.

QA (exact commands from `## QA`, all green):

- `uv run pytest -q tests/test_pax_action_cards.py tests/test_pax_agendas_1.py tests/test_pax_agendas_3.py tests/test_reactions_agenda.py`
  -> `309 passed, 2 xfailed` (remaining xfails are out-of-scope cards).
- `uv run ruff check src/core/hooks/reactions_agenda.py src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_2.py`
  -> `Ruff: No issues found`.
- `uv run mypy src/core/hooks/reactions_agenda.py src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_2.py`
  -> `Success: no issues found in 3 source files`.
- Targeted: the three formerly-xfail tests -> `3 passed`.

### Anti-vacuity

Each production hunk was reverted in turn (edit tool only), the matching test run, then the
fix restored and re-run green (`3 passed`):

- Bribery reverted -> `test_pax_bribery_blocked_by_representative_government` FAILED:
  `assert not row["playable"], row` / `AssertionError: {'card_id': 'bribery', 'playable': True, ...}`.
- Colonial reverted -> `test_colonial_sole_fewest_controller_leaves_the_other_fewest` FAILED:
  `StopIteration` at the `player` input lookup (no candidate offered).
- Minister reverted -> `test_minister_industry_plus4_on_every_dock_including_pax_variants`
  FAILED: `assert 10 == (10 + 4)` for `plenaryorbital` (no +4).

Skipped checks: none from `## QA`. Orchestrator still to drop the three `todo` entries in
`tests/pax_rulings_status.json` at commit (ticket step 5, out of scope here).
