---
id: T-0380
title: PAX rulings W3-PN-1: C_promissory_notes promissory-notes ... antivirus get tests (36 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_promissory_notes.md`, headings `promissory-notes` ... `antivirus`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 36 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-PN-1 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_promissory_notes/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_promissory_notes.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: -.

## Steps

1. `tests/test_pax_promissory_notes.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_promissory_notes.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_promissory_notes.py
uv run mypy tests/test_pax_promissory_notes.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Scope recounted at start: 36 `todo` points in `C_promissory_notes/promissory-notes` …
`antivirus` (10 general + 7 Political Secret + 12 Support + 1 Alliance + 6 Antivirus;
`promissory-notes/11` was already cited elsewhere and is not in this list). All 36 are now
cited by body-checked tests in `tests/test_pax_promissory_notes.py` (all through the real
`core` paths on the PAX registry). No production code was changed and no findings/xfails
were needed. `tests/pax_rulings_status.json` was NOT edited (orchestrator deletes the 36
`todo` entries below at commit; the guard is already green with the citations in place).

New tests (id -> test, all new in this ticket):

| point id | test |
|---|---|
| C_promissory_notes/promissory-notes/1 | test_pax_general_cannot_play_own_colour_or_faction_note |
| C_promissory_notes/promissory-notes/2 | test_pax_general_note_returns_after_resolution_and_can_be_given_again |
| C_promissory_notes/promissory-notes/3 | test_pax_general_unrevealed_note_ignores_the_return_condition |
| C_promissory_notes/promissory-notes/4 | test_pax_general_one_note_per_transaction_and_play_area_note_cannot_be_traded |
| C_promissory_notes/promissory-notes/5 | test_pax_general_received_during_its_window_may_be_played_at_once |
| C_promissory_notes/promissory-notes/6 | test_pax_general_return_is_not_a_transaction_and_needs_no_neighbours |
| C_promissory_notes/promissory-notes/7 | test_pax_general_elimination_boxes_own_notes_and_returns_the_others |
| C_promissory_notes/promissory-notes/8 | test_pax_general_notes_are_optional_unless_they_say_mandatory |
| C_promissory_notes/promissory-notes/9 | test_pax_general_play_area_note_is_public_hand_note_stays_hidden |
| C_promissory_notes/promissory-notes/10 | test_pax_replaced_note_is_served_only_by_its_pax_registration |
| C_promissory_notes/political-secret/1 | test_pax_political_secret_is_played_in_the_vote_window_not_at_the_reveal |
| C_promissory_notes/political-secret/2 | test_pax_political_secret_votes_with_the_givers_planets |
| C_promissory_notes/political-secret/3 | test_pax_political_secret_holder_chooses_planets_cap_per_giver |
| C_promissory_notes/political-secret/4 | test_pax_political_secret_cap_comes_from_the_card_text |
| C_promissory_notes/political-secret/5 | test_pax_political_secret_returns_to_the_giver_after_play |
| C_promissory_notes/political-secret/6 | test_pax_political_secret_marker_is_spent_by_vote_or_abstention |
| C_promissory_notes/political-secret/7 | test_pax_political_secret_giver_still_votes_with_the_remaining_planets |
| C_promissory_notes/support-for-the-throne/1 | test_pax_support_must_be_played_on_receipt_and_cannot_be_traded_on |
| C_promissory_notes/support-for-the-throne/2 | test_pax_support_returns_on_activation_even_for_structures_only |
| C_promissory_notes/support-for-the-throne/3 | test_pax_support_other_players_control_tokens_do_not_return_it |
| C_promissory_notes/support-for-the-throne/4 | test_pax_support_effect_placed_command_token_does_not_return_it |
| C_promissory_notes/support-for-the-throne/5 | test_pax_support_giver_may_activate_the_holders_systems_without_penalty |
| C_promissory_notes/support-for-the-throne/6 | test_pax_support_may_be_given_even_when_it_gives_the_recipient_the_win |
| C_promissory_notes/support-for-the-throne/7 | test_pax_support_received_by_non_owner_goes_to_play_area_without_vp |
| C_promissory_notes/support-for-the-throne/8 | test_pax_support_tokens_after_score_step_and_the_second_token_rule |
| C_promissory_notes/support-for-the-throne/9 | test_pax_support_activation_loses_the_tokens_and_returns_the_card; test_pax_support_elimination_loses_the_tokens_and_returns_the_card |
| C_promissory_notes/support-for-the-throne/10 | test_pax_support_mutual_exchange_gives_no_tokens |
| C_promissory_notes/support-for-the-throne/11 | test_pax_support_agenda_vp_loss_never_touches_the_tokens |
| C_promissory_notes/support-for-the-throne/12 | test_pax_support_status_tokens_resolve_in_initiative_order |
| C_promissory_notes/alliance/1 | test_pax_alliance_official_rulings_apply_unchanged |
| C_promissory_notes/antivirus/1 | test_pax_antivirus_only_at_the_start_of_a_combat_the_holder_fights |
| C_promissory_notes/antivirus/2 | test_pax_antivirus_has_no_effect_while_in_a_hand |
| C_promissory_notes/antivirus/3 | test_pax_antivirus_combat_against_the_nekro_is_not_a_legal_window |
| C_promissory_notes/antivirus/4 | test_pax_antivirus_ban_lasts_one_round_and_covers_only_the_opponent |
| C_promissory_notes/antivirus/5 | test_pax_antivirus_returns_right_after_the_ban_is_placed |
| C_promissory_notes/antivirus/6 | test_pax_antivirus_ban_does_not_touch_the_nekros_faction_abilities |

Changed files: `tests/test_pax_promissory_notes.py` (new cited tests + imports; the file was
also normalised with `ruff format`), this ticket. No `src/` change, no
`covered-by-flow`/`not-engine` proposals, no findings.

Notes on readings: promissory-notes/4 is read per its tirules source (at most one note per
player per transaction — `TransactionSide.promissory_note` is a single id and the agenda-phase
transaction leaves the second held note behind) plus the play-area trade ban.
support-for-the-throne/4 is proven via `command_tokens.place_token` (COMMAND_TOKEN_PLACED,
no SYSTEM_ACTIVATED) into a system holding the owner's units. antivirus/6 puts the ban effect
on the Nekro player directly and shows the action-card ban biting while Galactic Threat
(`POINT_AGENDA_CANNOT_VOTE` permit + predict offer) still fires.

### Anti-vacuity

No production behaviour was changed (tests only), so instead of reverting a production hunk
the representative tests were run in-process against disabled mechanisms (monkeypatch in a
throwaway script outside the repo; no repo file edited, nothing to restore):

- `promissory_notes.return_from_hand` disabled -> `test_pax_general_note_returns_after_resolution_and_can_be_given_again`
  and `test_pax_antivirus_returns_right_after_the_ban_is_placed` FAILED (AssertionError on the
  returned-to-owner assertions); restored -> both PASSED.
- `promissory_generic.has_units` disabled -> `test_pax_support_activation_loses_the_tokens_and_returns_the_card`
  FAILED (note/tokens did not leave); restored -> PASSED.
- `agenda_phase.pax_political_secret_cap` forced to 0 -> `test_pax_political_secret_votes_with_the_givers_planets`
  RAISED `ValueError: Political Secret: exhaust at most 0 planets...`; restored -> PASSED.

### QA

- `uv run pytest -q tests/test_pax_promissory_notes.py tests/test_pax_ruling_coverage.py` -> 90 passed.
- `uv run ruff check tests/test_pax_promissory_notes.py` -> no issues.
- `uv run mypy tests/test_pax_promissory_notes.py` -> no issues.

Skipped: full suite (ticket QA names only the two files above); frontend (out of scope).

Open questions: none.
