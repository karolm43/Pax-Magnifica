---
id: T-0372
title: PAX rulings W3-AG-6: C_agendas discretionary-spending ... term-limits get tests (25 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_agendas.md`, headings `discretionary-spending` ... `term-limits`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 25 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-AG-6 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_agendas/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_agendas.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: T-0355 (its QA runs this file).

## Steps

1. `tests/factions/test_flows_absol.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/factions/test_flows_absol.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/factions/test_flows_absol.py
uv run mypy tests/factions/test_flows_absol.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Changed files: `tests/factions/test_flows_absol.py` (one new T-0372 section: 14 tests through the
real API on `variants.PAX`, 13 passing + 1 `xfail(strict=True)`; `pax_ruling` imported), this
ticket. No production code changed (`tests/pax_rulings_status.json` untouched - the table below
is for the orchestrator's edit). Recount at start: exactly the 25 `todo` points of the range
(discretionary-spending 1-5, emergency-session 1-6, hyperlane-development-program 1-4,
pax-magnifica-bellum-gloriosum 1,2,3,5, preservation-of-historical-sites 1,3,4, term-limits 1-3);
term-limits 1-3 were already cited by existing tests in `tests/test_pax_agendas_4.py` (body-checked
below) and their status entries are already gone, so no new test was written for them.

QA (all run in this session):

- `uv run pytest -q tests/factions/test_flows_absol.py tests/test_pax_ruling_coverage.py
  tests/factions/test_flow_coverage.py` - **58 passed, 1 xfailed** (98s; the xfail is the
  `discretionary-spending/2` finding below). The guard is green with the status entries still in
  place; after the orchestrator deletes the 21 entries listed as deletable below it stays green
  (verified with `marked_ids()`: all 25 ids are cited).
- `uv run ruff check tests/factions/test_flows_absol.py` - no issues.
- `uv run mypy tests/factions/test_flows_absol.py` - no issues.

### Anti-vacuity

No production behaviour was changed by this ticket, so instead of reverting a production hunk
the three production hooks behind representative new tests were temporarily mutated (edit tool
only, restored exactly; no `ANTI-VACUITY` marker remains in `agendas_pax_4.py`), each targeted
test failed, then passed again after restore:

- `test_ag6_discretionary_against_halves_rounding_up_not_a_spend`: `lost = (tg + 1) // 2` ->
  `lost = 0` (`spending_against`) -> `assert ...["trade_goods"] == 2` FAILED (`assert 5 == 2`);
  restored -> passed (the 3-test rerun below).
- `test_ag6_hyperlane_empty_systems_free_and_pass_needs_consent`: `hyperlane_route_bonus`
  return -> `0` -> move FAILED with `Range too short: route 2 > moveValue 1 (R2)`;
  restored -> passed.
- `test_ag6_preservation_legendary_attachment_and_nanoforge_count_once`: `_rated_planets`
  `elif attachment` -> separate `if` (double-count) -> `assert ...["trade_goods"] == 4`
  FAILED (`assert 8 == 4`); restored -> passed.
- Green rerun after all restores: the three tests together - `3 passed`.
- The `discretionary-spending/2` test is `xfail(strict=True)`: it fails against current code
  for the reason in Findings (verified by the probe and by the xfail in every run above), so it
  cannot pass vacuously; strict xfail also fails the suite if the bug is fixed without removing
  the marker.

### Point table (id -> test; all in tests/factions/test_flows_absol.py unless marked existing)

| Point | Test | Notes |
|---|---|---|
| discretionary-spending/1 | test_ag6_discretionary_any_order_voting_order_once_each | Research, then production, then a second research, interleaved in one menu |
| discretionary-spending/2 | test_ag6_discretionary_asn_only_after_the_agenda | **xfail(strict=True)** - see Findings; do NOT delete its status entry yet |
| discretionary-spending/3 | (same test as /1) | First menu player == vote_order[0]; one menu at a time; home system absent from production options after use, planet absent from structure options after placing |
| discretionary-spending/4 | test_ag6_discretionary_research_meets_prerequisites | Tech with >=2 unmet prerequisites not offered and 422 on accept; a legal tech offered and researched for 4 TG |
| discretionary-spending/5 | test_ag6_discretionary_against_halves_rounding_up_not_a_spend | Top Against voter keeps 5 TG; rival 5 -> 2 (ceil half); rival's exhausted planets and commodities unchanged (not a spend) |
| emergency-session/1 | test_ag6_emergency_session_not_an_agenda_stacks_and_discards | After the 2 own agendas the extras resolve one at a time (agenda 3 spends copy 1, agenda 4 copy 2); phase ends STRATEGY |
| emergency-session/2 | test_ag6_pax_against_skips_emergency_and_production_order | Pax Against skips the window; the copy stays (not in discard) in the common play area |
| emergency-session/3 | (same test as /1) | Reveal places both copies in the common play area; next card (mutiny) already open for voting in the same slot |
| emergency-session/4 | (same test as /1) | Two copies -> agendas_this_phase grows by 2 (4 agendas resolved in total) |
| emergency-session/5 | test_ag6_emergency_session_executive_order_grants_no_agenda | Top Executive Order draw of a copy: discarded at once, no effect left, mutiny is the executive agenda |
| emergency-session/6 | (same test as /1) | Agenda 3 marks copy 1 granted/spent (copy 2 not yet); both discarded at phase end once their agendas resolved (see Findings note on timing) |
| hyperlane-development-program/1 | test_ag6_hyperlane_research_prerequisites_and_specialty_skip | Offer lists propulsion techs only; target with 1 unmet prerequisite 422 without skip, researched with the PROPULSION-specialty planet exhausted as the skip |
| hyperlane-development-program/2 | test_ag6_hyperlane_empty_systems_free_and_pass_needs_consent | Carrier (movement 1) moves source -> empty -> planet destination; only the destination counts |
| hyperlane-development-program/3 | (same test) + test_ag6_hyperlane_pass_refused_without_every_owner_consent | After my consent alone the rival's pass effect is still absent; with their consent the move succeeds; after they decline, the same move is 422 |
| hyperlane-development-program/4 | test_ag6_hyperlane_against_places_until_reinforcements_run_out | One cruiser left in reinforcements (cap-1 on the board): exactly the first empty ship-held system (state order) gains one, the second none, the planet home system none |
| pax-magnifica-bellum-gloriosum/1 | (same test as emergency-session/2) | Emergency window skipped, copy stays for the next phase |
| pax-magnifica-bellum-gloriosum/2 | (same test) | Production decisions finish first (continue refused while windows open), then the phase skips to Ready Planets: voted planets ready, second agenda never revealed, phase STRATEGY |
| pax-magnifica-bellum-gloriosum/3 | test_ag6_pax_ceasefires_given_in_voting_order | 3 players: each own-colour Ceasefire revealed and given to another player; giver order == vote_order; each note ends with exactly one non-owner holder |
| pax-magnifica-bellum-gloriosum/5 | (same test as emergency-session/2) | Production offers in voting order, one window at a time (real production view active for me, skip accepted for the rival); continue refused mid-window |
| preservation-of-historical-sites/1 | test_ag6_preservation_legendary_attachment_and_nanoforge_count_once | Legendary planet with an attachment + Nano-Forge planet pay 4 TG total (2 rated planets x 2), not 6 or 8 |
| preservation-of-historical-sites/3 | test_ag6_preservation_against_explores_one_chosen_system | Top Against voter picks one system; exploration queue/current/log cover both explorable planets there and no planet of the other system |
| preservation-of-historical-sites/4 | (same test as /1) | The Nano-Forge planet (legendary via the attachment itself) counts once in the same 4 TG total |
| term-limits/1 | existing: tests.test_pax_agendas_4::test_term_limits_locks_each_speaker_until_everyone_has_been | Body-checked: speaker places 1 token on For; next speaker places on taking it; a holder is forbidden (POINT_CANNOT_TAKE_SPEAKER) and set_speaker leaves them non-speaker |
| term-limits/2 | (same existing test) | Third player places the last token -> all tokens removed (holders and tokens empty); cycle restarts |
| term-limits/3 | existing: tests.test_pax_agendas_4::test_term_limits_against_draws_exhausts_politics_and_moves_notes | Body-checked: top Against draws ac1+ac2, Politics (3) exhausted, Against voter and abstainer each give their note to the For voter |

Deletable status entries for the orchestrator (21): discretionary-spending/1, /3, /4, /5;
emergency-session/1-/6; hyperlane-development-program/1-/4;
pax-magnifica-bellum-gloriosum/1, /2, /3, /5; preservation-of-historical-sites/1, /3, /4.
(`term-limits/1`-`/3` have no status entry left.) Keep discretionary-spending/2 as `todo` until
the finding is fixed.

### Findings

- **`discretionary-spending/2` (Agency Supply Network) is broken in the engine (xfail, director
  ruling / fix ticket needed).** The ruling ([A], absol-faq): fully resolve the agenda and every
  purchase first, then activate ASN for a unit that did not use PRODUCTION during the agenda.
  Current behaviour (probed on the core path and through the API test): the agenda production
  purchase fires `production.used/AFTER`, ASN is offered immediately - before the menu resumes -
  and accepting it overwrites `production_grant` with the ASN grant (source
  `Agency Supply Network`), so the spending menu never resumes and the agenda stalls with no
  open offer. The test asserts the ruled order (no ASN offer before the menu is finished, then
  an ASN offer listing only the other system's dock) and is `xfail(strict=True)`. I did not fix
  `keleres.py`/`production.py`: out of this ticket's scope (test file only) and the deferral
  point (ASN condition vs spending chain vs production events) is a design choice for the
  director. The orchestrator should NOT delete the `discretionary-spending/2` todo entry yet.
- **Emergency-session/6 timing nuance (noted, no code change proposed).** The point says a copy
  "is discarded once the additional agenda it granted has resolved". The engine marks the copy
  spent (`granted=True`) when its extra agenda ends (`continue_agenda`, agenda_number > 2) but
  physically moves it to `agenda_discard` only at the phase end (`_end_emergency_sessions`),
  matching the card text's "After all other agendas ... Then discard this card" per-copy
  reading in T-0126. The test asserts the spent marking per copy (copy 1 after agenda 3, copy 2
  still ungranted) plus the phase-end discard; if the director reads /6 as a mid-phase physical
  discard, that is an engine change, not a test change.

No `not-engine` or `covered-by-flow` proposals: every point had an engine path, and all 22
uncited points are now cited from this file (21 passing + 1 strict xfail).
Skipped checks: none of the ticket's QA commands; broader suites (full backend) not run per the
ticket's targeted QA list.
