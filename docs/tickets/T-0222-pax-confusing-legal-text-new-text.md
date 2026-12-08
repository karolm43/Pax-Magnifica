---
id: T-0222
title: PAX Confusing Legal Text - new card text, treated as the player who cast the most votes
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

The PAX Confusing Legal Text gets the user's new text. Its player is treated as the player who cast the most votes
for the outcome being resolved; the previous top voter is ranked right after them; an elected player may hand the
election to another player. The card does something real every time it can be played.

## Context

- User decision 2026-12-08 (final), new card text (replaces `assets/data/action_cards/black_spectrum.json:61`):
  window "When an agenda outcome would be resolved:"; text
  "You may choose to be treated as the player who cast the most votes for that outcome, if able. The player who
  previously had the most votes is treated as having the most votes after you. If you are the elected player, you
  may also choose 1 player to become the elected player instead."
- Ties for "most votes" follow the normal rule: the speaker decides among the tied players; with no votes for
  the resolved outcome the speaker counts as the top voter (`docs/rules/R67.md:194-195`,
  `docs/rules_pax/SOURCE_absol_faq.md:59-60`).
- Engine today: proponent/dissenter roles in `src/core/agenda_tally.py:160-215` (`roles`, `declare_role`,
  `_with_declared_role`), card hook `src/core/hooks/reactions_agenda.py:1155-1229`. Night audit: the role clause is
  dead today (a declared player who did not vote for that outcome is ignored, `agenda_tally.py:213`).
- Rulings to rewrite: `docs/rules_pax/C_action_cards.md` `## Confusing Legal Text` (:49-51, the `[U]` at :49
  becomes the new `[U]` with `user 2026-12-08`), `docs/rules/R67.md:130` (D7) and `:192`.
- Who "is able": decide from the new text only; anything the text does not settle ⇒ stop, `blocked`, question.

## Steps

1. `assets/data/action_cards/black_spectrum.json` — the new window and text (only this entry).
2. `src/core/agenda_tally.py` + `src/core/hooks/reactions_agenda.py` — one role: "treated as the top voter for
   this outcome"; the previous top voter ranks second for every later "most votes" check of this agenda; the
   elected-player clause unchanged. Remove the dissenter/proponent split if nothing else uses it.
3. Docs: `C_action_cards.md`, `R67.md` as above; `tests/pax_rulings_status.json` statuses.
4. Tests: unit tests for the rank swap (incl. a player who voted for another outcome or did not vote), a tie
   decided by the speaker, the elected-player hand-over; API flow in `tests/factions/test_flows_absol.py` (or the
   flow file that holds the card today); Activity line in `tests/test_activity.py` (append only).

## Done when

- Playing the card makes its player the top voter for the resolved outcome in every later check; the old top
  voter is second. The card is offered only when it can change something.
- Tests green; `tests/test_pax_ruling_coverage.py`, `tests/factions/test_flow_coverage.py` green.

## QA

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/test_agenda_tally.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/factions/test_flow_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src/core/agenda_tally.py src/core/hooks/reactions_agenda.py
uv run mypy src/core/agenda_tally.py src/core/hooks/reactions_agenda.py
```

## Out of scope

- Other action cards, `agenda_phase.py` beyond what the role needs, `frontend/**` (the card text reaches the UI
  from the data).

## Result

Status: review. Built on 2026-12-08 against `fe47c254` + the parallel T-0223/T-0225/T-0227 commits.

### Changed files

- `assets/data/action_cards/black_spectrum.json` — `bsp_confusing_legal` gets the user's text; window string kept
  as it was (`When an agenda outcome would be resolved`), the colon in the ticket quote was read as punctuation.
- `src/core/agenda_tally.py` — one role (`PROPONENT` = the outcome's top voter; `DISSENTER` removed). `roles()`
  now offers it whenever the pending outcome has a top voter: a voter, the deemed top voter, or the speaker when
  nobody voted (8.14c). `_with_declared_role` hoists the declared player even when they voted for another outcome
  or did not vote (the dead clause at the old `forced not in ranked` is gone); the previous top voter stays second.
  `tie_questions` now settles the previous tie by the real vote counts, not by the hoisted 0-vote player.
  `_speaker_for_skipped_outcome` also answers for the pending outcome in the count window.
- `src/core/hooks/reactions_agenda.py` — PAX Confusing Legal Text: the rank is the card's own effect; the form only
  asks for the optional elected-player hand-over. Playability requires a real change: the rank moves the top voter,
  or the player is the elected player. `_NO_ROLE` removed.
- `docs/rules_pax/C_action_cards.md` — the Confusing `[U]` is the new text (user 2026-12-08, ticket T-0222); the
  `[C]` rank ruling reworded to the new term. Nothing inserted, so the four point IDs do not move.
- `docs/rules/R67.md` — D7 and the 67.7 Confusing bullet rewritten; the dissenter role is dropped.
- `tests/test_agenda_tally.py` — rank swap for an other-outcome voter and a non-voter, speaker tie order kept,
  the speaker still asked about a tie the card player would otherwise hide, `if able` with no votes (speaker).
- `tests/test_pax_action_cards.py` — the two old proponent/dissenter tests replaced by the card-level rank swap
  (other-outcome voter, non-voter); the kit case, elected swap and "may" tests stay.
- `tests/factions/test_flows_absol.py` — the API scenario now plays as a player who voted for another outcome and
  checks the feed fact for the resolved outcome.
- `tests/test_activity.py` — appended one test (no other edits): the rank fact for an other-outcome voter.
- `tests/pax_rulings_status.json` — Confusing points 3 and 4 go `todo` -> `covered-by-flow` with the unit tests.

### QA (run in this session, final tree)

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/test_agenda_tally.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/factions/test_flow_coverage.py tests/test_tickets.py
# 221 passed
uv run pytest -q tests/engine/test_legal_windows.py
# 30 passed
uv run ruff check src/core/agenda_tally.py src/core/hooks/reactions_agenda.py
# No issues found
uv run mypy src/core/agenda_tally.py src/core/hooks/reactions_agenda.py
# No issues found
```

Extra targeted guards (same session): `tests/test_pax_literal_guard.py` + `tests/test_reactions_agenda.py` (67
passed), `tests/rulings_general/test_rulings_ac_agenda_riders.py`,
`tests/rulings_general/test_rulings_agendas_voting.py`, `tests/test_pax_agendas_0.py` (180 passed). No frontend
checks (out of scope); no full suite.

### Anti-vacuity

1. Reverted `_with_declared_role` to the old `forced not in ranked` guard; five new tests failed:
   - `test_declared_top_voter_ranks_first_even_without_voting_for_the_outcome`: `assert ['p1', 'p3'] == ['p2', 'p1', 'p3']`
   - `test_declared_top_voter_keeps_the_speakers_tie_order_for_second`: `assert ['p1', 'p3'] == ['p2', 'p1', 'p3']`
   - `test_confusing_legal_text_rank_swap_takes_a_player_who_voted_otherwise`: `assert ['p2'] == ['p1', 'p2']`
   - `test_confusing_legal_text_rank_swap_takes_a_player_who_did_not_vote`: `assert ['p1'] == ['p3', 'p1']`
   - `test_pax_confusing_legal_text_ranks_a_player_who_voted_otherwise_in_the_feed`: `assert 'p2' == 'p1'`
2. Reverted `tie_questions` to `best = counts.get(ranked[0], 0)`;
   `test_declared_top_voter_does_not_hide_a_previous_tie_from_the_speaker` failed: `assert [] == [['p3', 'p4']]`.
3. Reverted `_speaker_for_skipped_outcome` to the resolved-outcome-only guard;
   `test_confusing_legal_text_is_able_when_nobody_voted` failed: `assert None == 'p2'`.
4. Restored all three and re-ran the same tests green (5 + 1 + 1 passed), then the whole QA block above.

### Open questions

- **"if able"** was read from the new text plus the ticket's Context: a top voter exists (a voter, the deemed top
  voter, or the speaker when nobody voted). The rank is automatic when the card is played; the only form choice is
  the elected-player hand-over. If the reviewer wants the rank to be declinable while swapping the elected player,
  it is a small inputs change.
- The card's internal role id stays `proponent` (the activity fact value) because the docs keep that term for the
  role; the dissenter id is gone.

### Fix round 1 (review)

**Blocker fixed.** With no votes for the outcome the early return in `voters_ranked` skipped the declared role, and
`_resolve` later recorded the speaker as the deemed top voter over it.

- `src/core/agenda_tally.py` — the no-voter branch now returns through `_with_declared_role`: the declared player
  first, the previous holder second (the deemed top voter, or the speaker via 8.14c when nothing is deemed). Once
  `_resolve` has named the declared player as deemed, the speaker is the "previous" holder and stays second. The role
  effect lives until the agenda phase ends (`Duration.PHASE` + an `agenda_number` guard), so riders and every later
  "most votes" read of the same agenda see the rank without leaking into the next agenda. `tie_questions` also skips
  a zero-vote "tie" (there is no vote to settle), so a rank declaration on an all-abstain agenda no longer blocks
  the confirmation with a bogus speaker question.
- `src/core/agenda_phase.py` (in scope for exactly this) — `_resolve` records the Confusing player as the
  `deemed_top_voter` of a zero-vote outcome when one is declared; the speaker is recorded only when no role exists
  (unchanged official path; PAX-only).
- `src/core/hooks/reactions_agenda.py` — no `role_declared` when the player already is the top voter.
- `src/core/activity.py` — docstrings to the single role; the stored value stays `proponent` (frontend wording is
  T-0228).
- `docs/rules_pax/C_action_cards.md` — the `[U]` now cites 8.18b too (and 8.14c explicitly).
- `docs/rules/R53.md:285,:293` — Confusing is fully coded, no longer Partial; the gap bullet drops the
  proponent/dissenter reading.
- `tests/test_agenda_tally.py` — deemed-top-voter rank test and the next-agenda leak guard.
- `tests/test_pax_action_cards.py` — zero-vote card test (declared, then resolved: `top_voter`/`voters_ranked`,
  `deemed_top_voter`, and the Economic Equality TG as the downstream read), negative playability (already top, not
  elected), and the "no role effect when already top" assertion.
- `tests/factions/test_flows_absol.py` — the API flow now plays in the all-abstain case and asserts the downstream TG
  (the card's player doubles instead of the speaker) plus the feed fact.
- `tests/test_activity.py` — the old test no longer sends the stale `role` param; docstring says top voter.
- `tests/pax_rulings_status.json` — Confusing 3 and 4 are cited by `@pax_ruling`, so their mislabelled
  `covered-by-flow` entries are removed.

**QA (final tree):**

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/test_agenda_tally.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/factions/test_flow_coverage.py tests/test_tickets.py
# 225 passed
uv run pytest -q tests/engine/test_legal_windows.py
# 30 passed
uv run pytest -q tests/test_agenda_phase.py tests/rulings_general/test_rulings_ac_agenda_riders.py tests/rulings_general/test_rulings_agendas_voting.py tests/test_pax_agendas_0.py tests/test_pax_literal_guard.py tests/test_reactions_agenda.py
# 207 passed
uv run ruff check src/core/agenda_tally.py src/core/hooks/reactions_agenda.py src/core/agenda_phase.py src/core/activity.py
# No issues found
uv run mypy src/core/agenda_tally.py src/core/hooks/reactions_agenda.py src/core/agenda_phase.py src/core/activity.py
# No issues found
```

**Anti-vacuity (new tests, each revert restored):**

1. Old `voters_ranked` early return restored:
   `test_confusing_legal_text_wins_a_zero_vote_outcome` — `assert 'p2' == 'p1'` (line 1310);
   `test_declared_top_voter_ranks_above_the_deemed_top_voter` — `assert ['p3'] == ['p1', 'p3']`.
2. `_resolve` holder back to the speaker:
   `test_confusing_legal_text_wins_a_zero_vote_outcome` — `assert {'against': 'p2'} == {'against': 'p1'}` (line 1318).
3. Effect always declares (no "already top" skip):
   `test_confusing_legal_text_declining_the_swap_changes_nothing` —
   `assert 'action_cards:confusing_role' not in {'action_cards:confusing_role'}` (line 1650).
4. Zero-vote tie guard removed: `test_confusing_legal_text_wins_a_zero_vote_outcome` fails at line 1315
   (`resolved_outcome` is None; the bogus speaker question leaves the agenda COUNTED).
5. Playability comparison removed: `test_confusing_legal_text_is_not_offered_to_the_top_voter` —
   `assert True is False` (line 1344).
6. Role duration back to `Duration.AGENDA`: `test_confusing_legal_text_wins_a_zero_vote_outcome` —
   `assert ['p1'] == ['p1', 'p2']` after `_resolve` (line 1320), proving the rest-of-agenda persistence.
7. `agenda_number` guard removed: `test_declared_top_voter_does_not_leak_into_the_next_agenda` —
   `assert 'p2' is None` (line 180).
8. All restored; the same tests pass and the QA block above is green.

Note: with the role lasting the agenda, the post-resolve `voters_ranked` is `["p1", "p2"]` — the declared player is
the top voter and the previous holder (the speaker, recorded as `deemed_top_voter`) is second; the `agenda_number`
guard keeps the effect out of the phase's second agenda.
