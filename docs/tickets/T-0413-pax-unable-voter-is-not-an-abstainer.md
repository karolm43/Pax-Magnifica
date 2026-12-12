---
id: T-0413
title: PAX Absol rules - a player who cannot vote is not an abstainer for outcome effects
status: done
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

## Result

- `src/core/agenda_phase.py`: new `_own_max_votes` (max votes excluding foreign planets, i.e.
  an unused Absol's Political Secret grants nothing - R_absol_rules 8.16b) and, in `abstain`,
  a PAX-only gate (`exhaust.pax_rules_active`, the T-0189 content-set gate). An unable voter
  is recorded in `agenda.blocked` instead of `agenda.abstained`: `current_voter` skips blocked
  players (so voting still progresses and the record shows they did not vote), while the
  `abstained` list the outcome hooks read never contains them. The Activity feed is built from
  the `agenda:abstain:<player>` commit label (api route), not the list, so it is unchanged.
  Official games are untouched.
- `tests/rulings_general/test_rulings_pax_absol_rules.py`: removed the strict xfail from
  `test_a_no_votes_player_is_not_an_abstainer_for_outcome_effects` (flips
  `R_absol_rules/8-agenda-phase/3` and `R_absol_rules/agenda-phase/1`); added official control
  `test_official_unable_voter_is_still_an_abstainer` (official registry: planet-less passer is
  in `abstained`, not `blocked`); refreshed two stale "strict-xfail" comments.
- Scope extension (orchestrator-approved, after first review): `tests/test_pax_agendas_0.py:1951`
  updated to the new recording (`"p3" in blocked`, `"p3" not in abstained`; the test's
  `counted_voters` intent unchanged), and the `todo` entry for `R_absol_rules/8-agenda-phase/3`
  deleted from `tests/pax_rulings_status.json`. Note: `R_absol_rules/agenda-phase/1` has no
  entry in that file (nothing to delete - it is covered by the flipped test's `@pax_ruling`),
  and the remaining `R_absol_rules/8-agenda-phase/1` todo (Emergency Session point, cited by
  the test at test_rulings_pax_absol_rules.py:192) was left untouched per "touch no other
  entry" - it is stale but harmless; drop it if wanted.

### Known follow-up (previous scope, now resolved by the extension above)

- `tests/test_pax_agendas_0.py:1951` - resolved (see scope extension bullet).

### Anti-vacuity

- Disabled the production hunk (`unable = False` via edit tool), ran the two named tests:
  `test_a_no_votes_player_is_not_an_abstainer_for_outcome_effects` FAILED at line 365 -
  `assert state.players["p3"].technologies == ["gd", "amd"]` got `['amd']` (the abstainer
  effect returned the planet-less player's `gd`); the official control passed (it pins the
  unchanged official path). Restored the hunk: both tests pass (`2 passed`).

### QA

- `uv run pytest -q tests/rulings_general/test_rulings_pax_absol_rules.py tests/test_agenda_phase.py tests/test_activity.py tests/test_pax_agendas_4.py` -> 257 passed.
- `uv run ruff check src/core/agenda_phase.py` -> no issues.
- `uv run mypy src/core/agenda_phase.py` -> no issues.
- Skipped: full suite (per instructions; other builders' files in the tree). The one known
  collateral failure is listed under "Known follow-up" above.
- Scope-extension QA: `uv run pytest -q tests/test_pax_agendas_0.py tests/rulings_general/test_rulings_pax_absol_rules.py tests/test_agenda_phase.py tests/test_pax_ruling_coverage.py`
  -> 101 passed (includes the coverage guard with the deleted `8-agenda-phase/3` todo).
