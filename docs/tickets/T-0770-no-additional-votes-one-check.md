---
id: T-0770
title: "No additional votes" is one check - PAX Representative Government also stops Blood Pact, Gila and Archon
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

While a law forbids additional votes (official Representative Government "For" = one vote; PAX Representative
Government "For" = votes by planet count, "cannot cast additional votes from other sources"), no card or
faction ability adds votes: Blood Pact adds 0 votes and is not offered, Hacan Gila does not charge trade goods
for votes it cannot give, and Keleres Operation Archon is not offered.

## Context

- Source: director audit 2026-12-19 (`ponytail-audit` of `agenda_phase.py`), finding 1; re-read by the
  director in the code.
- Rules: `docs/rules/R51.md:424-426` (PAX Representative Government: no additional votes from other sources,
  `POINT_AGENDA_PLANET_COUNT_VOTES`); official law text in `assets/data/agendas/pok.json` (R51 51.6).
  `R_agenda_phase` 14: a card that cannot add a vote is not playable. No new rule is coded - the rule
  already exists in `src/core/hooks/reactions_agenda.py:926-937` (`_no_additional_votes` = `single_vote`
  OR `votes_by_planet_count`) and is used for Bribery / Distinguished Councilor (`:922, 949, 980, 994, 1172,
  1203`).
- The half-check (only `single_vote`):
  - `src/core/agenda_phase.py:2027-2028` `add_votes` (the central point every "additional votes" effect
    goes through);
  - `src/core/hooks/factions/empyrean.py:546-558` `_blood_ready` (+4 votes are actually added today);
  - `src/core/hooks/factions/hacan.py:399, 421` (Gila);
  - `src/core/hooks/factions/keleres.py:899, 929` (Archon).
  `agenda_phase.single_vote` `:525`, `votes_by_planet_count` `:610`.
- Existing tests: `tests/factions/test_hacan.py:187-202` (official path only). Guards: `test_flow_coverage.py`,
  `test_ruling_coverage.py`.

## Steps

1. `src/core/agenda_phase.py` - a public `no_additional_votes(state, player_id)` (moved from
   `reactions_agenda._no_additional_votes`, same body and docstring); `add_votes` raises with it.
2. `src/core/hooks/reactions_agenda.py` - use `agenda_phase.no_additional_votes`; delete the private copy.
3. `src/core/hooks/factions/empyrean.py`, `hacan.py`, `keleres.py` - replace the `single_vote` checks listed in
   Context with `no_additional_votes`.
4. Tests (PAX content set, PAX Representative Government "For" in play) in the existing faction modules
   `tests/factions/test_empyrean.py`, `tests/factions/test_hacan.py`, `tests/factions/test_keleres.py`, plus
   `tests/test_agenda_phase.py` for `add_votes`: Blood Pact not offered and adds 0; Gila not offered / no TG
   spent; Archon not offered; `add_votes(..., 1)` raises.

## Done when

- The four tests fail with Steps 1 and 3 reverted and pass with them (anti-vacuity in `## Result`).
- The official Representative Government tests stay green.

## QA

```bash
uv run pytest -q tests/test_agenda_phase.py tests/factions/test_empyrean.py tests/factions/test_hacan.py tests/factions/test_keleres.py
uv run pytest -q -n auto -k "agenda or vote or rider" tests --ignore=tests/engine
uv run pytest -q tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py
uv run ruff check src/core/agenda_phase.py src/core/hooks/reactions_agenda.py src/core/hooks/factions/empyrean.py src/core/hooks/factions/hacan.py src/core/hooks/factions/keleres.py
uv run mypy src/core/agenda_phase.py src/core/hooks/reactions_agenda.py src/core/hooks/factions/empyrean.py src/core/hooks/factions/hacan.py src/core/hooks/factions/keleres.py
```

## Out of scope

- Any other `agenda_phase.py` change (T-0771, T-0780..T-0782).
- Vote preview in `src/api/web_agenda.py` (T-0772).

## Result

Changed files:
- `src/core/agenda_phase.py`: added public `no_additional_votes(state, player_id)` (moved
  from `reactions_agenda._no_additional_votes`, same body/docstring); `add_votes` now raises
  with it.
- `src/core/hooks/reactions_agenda.py`: deleted `_no_additional_votes`; all 6 call sites use
  `agenda_phase.no_additional_votes`.
- `src/core/hooks/factions/empyrean.py`: `_blood_ready` uses `agenda_phase.no_additional_votes`.
- `src/core/hooks/factions/hacan.py`: imported `no_additional_votes`; Gila's window and effect
  use it instead of `single_vote`.
- `src/core/hooks/factions/keleres.py`: `archon_inputs` and `operation_archon` use
  `agenda_phase.no_additional_votes`.
- `tests/test_agenda_phase.py`, `tests/factions/test_empyrean.py`,
  `tests/factions/test_hacan.py`, `tests/factions/test_keleres.py`: four PAX Representative
  Government "For" tests (PAX content set bound).

QA:
- `uv run pytest -q tests/test_agenda_phase.py tests/factions/test_empyrean.py tests/factions/test_hacan.py tests/factions/test_keleres.py tests/rulings_general/test_rulings_agenda_phase.py`
  -> 170 passed.
- `uv run pytest -q -n auto -k "agenda or vote or rider" tests --ignore=tests/engine`
  -> 1359 passed, 8 skipped.
- `uv run pytest -q tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py`
  -> 14 passed.
- `uv run ruff check <5 src files + 4 test files>` -> No issues found.
- `uv run mypy <5 src files + 4 test files>` -> No issues found.
- Official Representative Government tests stay green (covered by the runs above).

### Anti-vacuity

Temporarily reverted the production hunks (`add_votes` back to `single_vote`; empyrean, hacan
and keleres back to `single_vote`):
- `tests/test_agenda_phase.py::test_add_votes_blocked_under_pax_representative_government`
  failed at `with pytest.raises(ValueError, match="Representative Government"):` — `Failed:
  DID NOT RAISE ValueError`.
- `tests/factions/test_empyrean.py::test_blood_pact_no_extra_votes_under_pax_representative_government`
  failed at `assert not empyrean._blood_ready(state, "p2", {})` — `AssertionError: assert not
  True`.
- `tests/factions/test_hacan.py::test_gila_no_extra_votes_under_pax_representative_government`
  failed at `assert not row["playable"] and "Representative Government" in str(row["reason"])`
  — `assert (not True)`.
- `tests/factions/test_keleres.py::test_operation_archon_votes_not_offered_under_pax_representative_government`
  failed at `assert [i["key"] for i in _inputs(work, pax_registry, offer)] == ["outcome"]` —
  `['votes', 'outcome'] == ['outcome']`.

After restoring the production hunks the same four tests passed (`4 passed in 2.67s`).

Skipped checks: none beyond `tests/engine` (excluded by the ticket QA filter).
Open questions: none.

### Attempt 2

Changed files:
- `src/engine/legal.py`: `_votes` no longer emits a `use_predictive` spend when
  `agenda_phase.no_additional_votes(s, pid)` is true (PAX Representative Government "For"):
  `if agenda_phase.predictive_ready(s, pid) and not agenda_phase.no_additional_votes(s, pid):`.
- `tests/engine/test_legal_no_additional_votes.py`: asserts the bot offers no `use_predictive`
  `AgendaVote` candidate under PAX `rep_govt=for` while Predictive Intelligence is ready, and
  that every candidate it does offer is accepted by `cast_vote`.

QA:
- `uv run pytest -q tests/test_agenda_phase.py tests/factions/test_empyrean.py tests/factions/test_hacan.py tests/factions/test_keleres.py tests/rulings_general/test_rulings_agenda_phase.py tests/engine/test_legal_no_additional_votes.py`
  -> 171 passed.
- `uv run ruff check src/engine/legal.py tests/engine/test_legal_no_additional_votes.py`
  -> No issues found.
- `uv run mypy src/engine/legal.py tests/engine/test_legal_no_additional_votes.py`
  -> No issues found.

Anti-vacuity: reverting the `legal.py` hunk made
`tests/engine/test_legal_no_additional_votes.py::test_bot_never_offers_predictive_votes_under_pax_representative_government`
fail at `assert not any(move.use_predictive for move in moves)` (`assert not True`); restoring
it passed in the combined run above.

Skipped checks: none. Open questions: none.
