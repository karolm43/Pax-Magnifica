---
id: T-0366
title: PAX rulings W3-AC-2: C_action_cards tactical-bombardment get tests (6 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_action_cards.md`, headings `tactical-bombardment`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 6 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-AC-2 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_action_cards/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_action_cards.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: T-0365 (same file).

## Steps

1. `tests/test_pax_action_cards.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_action_cards.py
uv run mypy tests/test_pax_action_cards.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount at start: 6 in-force `todo` points for heading `tactical-bombardment`
(`/1`…`/6` in `tests/pax_rulings_status.json`). All 6 are now cited by a
body-checked `@pax_ruling` test in `tests/test_pax_action_cards.py` (two of
them, `/3` and `/5`, by one `xfail(strict=True)` test - Finding F1). No
production code was changed (anti-vacuity mutations in
`card_targets_economy.py` / `action_cards_economy.py` were applied and
reverted with the edit tool; `git diff` on both files is empty).

| Point id | Test (`tests/test_pax_action_cards.py`) | New / existing | Notes |
|---|---|---|---|
| tactical-bombardment/1 | test_pax_tactical_bombardment_needs_a_bombardment_unit | new | Cruiser-only in system and dreadnought only in far system 202: unplayable + play raises, nothing rolled/exhausted |
| tactical-bombardment/2 | test_pax_tactical_bombardment_system_and_dice_from_both_places | new | Dreadnought in system + adjacent: 2 dice rolled, hits capped by ready planets; exhausted-only other planet and own-ready-only planet both ineligible |
| tactical-bombardment/3 | test_pax_tactical_bombardment_owner_chooses_exhausted_planet | new, **xfail(strict)** | See Finding F1 |
| tactical-bombardment/4 | test_pax_tactical_bombardment_no_capacity_or_fleet_pool_check | new | p2 over capacity (carrier+6 fighters, `excess_for(cargo) > 0`) and 0 fleet tokens before the play; after the hit every unit stands, overload unchanged, no capacity window/offer |
| tactical-bombardment/5 | test_pax_tactical_bombardment_owner_chooses_exhausted_planet | new, **xfail(strict)** | See Finding F1 (the card-player-assignment clause passes inside the test; the owner-choice clause is absent) |
| tactical-bombardment/6 | test_pax_tactical_bombardment_bunker_ignored_assail_applies | new | Bunker hook live (`POINT_BOMBARDMENT_ROLL_MODIFIER` = -4 for p3): raw 5 still hits p3 at +0; raw 4 hits only puppeted p2 via Assail +1 |

Body-checked existing tests, deliberately NOT cited (near misses):
`test_tactical_bombardment_hits_are_assigned_by_the_card_player` and the Absol
flow prove the card player's binding assignment but never an owner choice
(so not `/5`); `test_tactical_bombardment_rolls_units_in_an_adjacent_system`
proves only the adjacent half of `/2`; `test_tactical_bombardment_dice_get_the_roll_modifier`
and `..._applies_the_modifier_per_owner` prove only the Assail half of `/6`
(Bunker is mentioned in a docstring, never set up).

Changed files: `tests/test_pax_action_cards.py` (5 new tests), this ticket.
`tests/pax_rulings_status.json` deliberately untouched: delete the
`tactical-bombardment/1`…`/6` `todo` entries (the citations above carry all
six; `/3` and `/5` are carried by the xfail test). Suggested entries if the
orchestrator prefers keeping a status alongside the xfail: none needed - the
guard accepts a citation.

### Findings

- **F1 (tactical-bombardment/3 + /5, xfailing).** The corpus clauses conflict
  with each other and with the implemented [U] decision. `/3` (user
  2026-12-05) says the planet owner chooses which planets are exhausted;
  `/5` (user 2026-12-07) says the card's player assigns each hit to a planet
  AND each owner then chooses. The engine (T-0204, citing the same
  2026-12-07 decision) makes the card player's planet assignment binding with
  no owner re-choice (`src/core/hooks/action_cards_economy.py` PAX tactical
  assignment; the Absol flow test asserts no offer to the other player).
  Body-checked by `--runxfail`: the card-player assignment passes, then
  `assert owner_offers` fails - no offer to p2 ever appears. Not fixed here:
  the rule text is conflicting, so it is not "unambiguous" fix territory, and
  the two readings need opposite code changes. Director/user to reconcile:
  either amend `/3` and the second clause of `/5` to the binding assignment
  (then delete the xfail test and cite
  `test_tactical_bombardment_hits_are_assigned_by_the_card_player`), or change
  the card to two stages (card player assigns hits per owner, owner picks the
  planet) - the xfail test then passes as written.

### Anti-vacuity

No production change ships (coverage tests for existing behaviour plus one
xfail that fails today). Representative mutations, each applied with the
edit tool, run against the new tests, then reverted exactly (`git diff` on
both hook files empty afterwards):

- `tactical_bombardment_systems`: `near` = all systems (no BOMBARDMENT
  proximity) → `test_pax_tactical_bombardment_needs_a_bombardment_unit`
  FAILED (`assert not row["playable"]`, row playable True); restored → green.
- `tactical_bombardment_systems`: ready-other-planet check → `if True:` →
  `test_pax_tactical_bombardment_system_and_dice_from_both_places` FAILED
  (`assert not True` on the exhausted-only/own-only negatives); restored → green.
- `bombardment_groups_in`: `positions = [position]` (chosen system only) →
  same test FAILED (`assert 1 == 2` on dice count); restored → green.
- `_tactical_assign`: pop p2's fighters after exhausting → `test_pax_tactical_bombardment_no_capacity_or_fleet_pool_check`
  FAILED (`{'carrier': 1} == {'carrier': 1, 'fighter': 6}`); restored → green.
- `_pax_bombard_modifier` → `return 0` →
  `test_pax_tactical_bombardment_bunker_ignored_assail_applies` FAILED
  (`0 == 1` hits, raw-4 Assail case); restored → green.
- `_pax_bombard_modifier` += `POINT_BOMBARDMENT_ROLL_MODIFIER` term →
  same test FAILED (`1 == 2` hits, raw-5 Bunker case); restored → green.
- tactical-bombardment/3+/5 needs no mutation: `--runxfail` shows it fails
  today at `assert owner_offers, "the owner then chooses..."` (`assert []`);
  it turns XPASS(strict) red the day F1 is resolved in code.

### QA

- `uv run pytest -q tests/test_pax_action_cards.py tests/test_pax_ruling_coverage.py`
  → **94 passed, 2 xfailed** (T-0365's bribery/5 xfail + this ticket's
  tactical-bombardment/3+/5 xfail; the coverage guard is green).
- `uv run ruff check tests/test_pax_action_cards.py` → clean.
- `uv run mypy tests/test_pax_action_cards.py` → clean.
- Skipped: full suite (out of scope; parallel builders have the tree dirty).
  Frontend QA N/A.

### not-engine proposals

None.
