---
id: T-0359
title: Row B: one ruling test per untested exploration archetype
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every exploration card archetype that has no test gets one parametrized ruling test, so the 17 untested
exploration cards per set are proven to do what their text says.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave1_b_untested.md` (classification of all 332 row-B offenders) and its "Proposed fix slices" `:374-380`.
- Rule: a test may cite a ruling only after its body asserts every clause of that ruling (body-check);
  `(a)` rows are suspects - verify each before marking. Guard `tests/test_ruling_coverage.py`; sweep
  `src/audit/compliance_sweep.py`; gate row B `uv run python -m src.audit.gate --write`.
- `tests/rulings_status.json` edits for points this ticket proves: list the point ids in `## Result`; the
  orchestrator applies the deletions at commit time (shared file, many tickets).
- Depends on T-0358 (same ruling files). Archetypes (`wave1_b_untested.md:377`): Core Mine, Keleres Ship,
  Lazax Survivors, Major/Minor Entropic Field, Mercenary Outfit, Merchant Station, Dyson Sphere / Mining
  World / Rich World / Paradise World attachments, plus anything T-0358's `general_contract` exposes. Card
  text and numbers from `assets/data/explores/*.json` only.

## Steps

1. `tests/rulings_general/test_rulings_exploration.py` - one parametrized `@ruling` test per archetype,
   covering every catalog copy of it; `tests/test_exploration.py` only when a mechanic needs a helper.

## Done when

- Tests for every clause of all 17 archetype copies exist and pass; tests assert the card
  effect, not only setup. The sweep-attribution follow-up (crediting explores whose tirules
  sections are empty) is queued for the director in QUEUE.md and is NOT part of this ticket.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_exploration.py tests/test_exploration.py tests/test_ruling_coverage.py
uv run ruff check tests/rulings_general/test_rulings_exploration.py
uv run mypy tests/rulings_general/test_rulings_exploration.py
```

## Out of scope

- Code changes: a test that fails on a real bug -> `xfail(strict=True)` + finding for the director.

## Result

### Attempt 2

Orchestrator amendment (reviewer condition): Done-when no longer requires the sweep to credit these explores; the attribution follow-up goes to the director via QUEUE.md.

Tests only (no `src/` change kept; `tests/test_exploration.py` unchanged - the reveal helper
lives in the rulings file). New parametrized tests in
`tests/rulings_general/test_rulings_exploration.py` (section "archetype card texts (T-0359)"),
each asserting every clause of the card text from `assets/data/explores/*.json`, over every
catalog copy of the archetype (verified against the registry catalog):

- `explores:cm1/cm2/cm3` (Core Mine) ->
  `test_core_mine_gains_a_trade_good_for_a_mech_or_a_removed_infantry`: mech branch (TG +1,
  mech stays, infantry option disabled), infantry branch (TG +1, one infantry removed, mech
  option disabled), neither precondition (both disabled, skip gains nothing); card discarded
  to the hazardous discard in all branches.
- `explores:mo1/mo2/mo3` (Mercenary Outfit) ->
  `test_mercenary_outfit_may_place_one_infantry_from_reinforcements`: place (+1 infantry on
  the planet, discarded to cultural) and decline (nothing placed, still discarded).
- `explores:kel1/kel2` (Keleres Ship) ->
  `test_keleres_ship_gains_two_command_tokens_in_the_chosen_pool`: pool choice offered
  (tactical/fleet/strategic), resolve without a pool refused, +2 to the chosen pool and -2
  reinforcements, partial gain when only 1 token remains in reinforcements; frontier discard.
- `explores:majent` (+3 TG) / `explores:minent` (+1 TG) ->
  `test_major_and_minor_entropic_field_gain_a_token_and_trade_goods`: 1 token to the chosen
  pool + the TG amount; with empty reinforcements the token is skipped but the trade goods
  are still gained (option stays enabled).
- `explores:ms1/ms2` (Merchant Station) ->
  `test_merchant_station_replenishes_or_converts_commodities`: replenish fills to the
  commodity value (disabled when full), convert turns all commodities into trade goods
  (disabled when empty), skip changes nothing; frontier discard.
- `explores:ds` (+2R/+1I), `explores:mw` (+2R), `explores:rw` (+1R), `explores:pw` (+2I) ->
  `test_world_attachments_raise_the_planet_values_by_their_text`: resolve `attach` keeps the
  card on the planet (not in its deck's discard) and `planet_stats` moves by exactly the
  card-text amounts vs the planet's printed values.
- `explores:ls` (Lazax Survivors, +1R/+2I per its asset text) ->
  `test_lazax_survivors_attachment_raises_resources_and_influence`: same attach + stats.

### No `@ruling` marks, no status deletions

The tirules sections of all nine archetypes in `docs/rules_tirules/C_exploration_cards.md`
are empty headings, so no ruling point ID exists to cite and
`test_id_w_testach_i_statusach_istnieja` would reject an invented ID (same situation and
treatment as T-0360). The tests therefore assert the card-text clauses directly, without
`@ruling`.

`tests/rulings_status.json` / `tests/pax_rulings_status.json`: **no deletions** - no point
for these archetypes exists in either status table (T-0358's `general_contract` run already
showed 25/25 C_exploration_cards points covered, none of them these archetypes).

### Findings

1. **Sweep row B still lists all 17 as `untested`** (verified with `compliance_sweep.collect()`
   on both content sets after the tests: official 34 untested explores, PAX 41; the ticket's
   17 copies are untested in both). `_ruling_prefixes` builds prefixes only from tirules
   sections that have points, and these sections are empty, so no mark can credit them.
   Flipping row B needs sweep attribution for empty-section archetypes (e.g. prefixes built
   from section headings / card clause IDs for `explores:`) - T-0358 territory, outside this
   ticket's files. The tests themselves prove the card effects (anti-vacuity below), so a
   follow-up sweep ticket can credit them by test name.
2. No card failed its text: no `xfail` was needed and no production fix was made.

### Anti-vacuity

Each handler was disabled by a temporary edit-tool change, the 17 new test cases were run
(**17 failed** - every archetype test went red, e.g. Lazax attachment assert at
`test_rulings_exploration.py:779` on the missing attachment), then every edit was restored
by the edit tool (`git diff` on `src/core/exploration.py` and
`src/core/exploration_frontier.py` is empty afterwards):

- Core Mine reward disabled (`gain_trade_goods(..., 1)` -> `0` in `_reward_trade_good`).
- Mercenary placement disabled (`_add_unit` in `_apply_mercenary` -> `pass`).
- Keleres Ship gain disabled (`_keleres_apply` -> return without `_gain_tokens`).
- Major/Minor Entropic Field trade goods disabled (`gain_trade_goods(..., trade_goods)` -> `0`).
- Merchant Station disabled (replenish and convert calls -> `pass`).
- Attachment apply disabled (append to `planet_attachments` in `_apply_attach` -> `pass`,
  covering Dyson Sphere/Mining World/Rich World/Paradise World/Lazax Survivors).

Restored run: `17 passed` on the new tests; full QA below green.

### QA

- `uv run pytest -q tests/rulings_general/test_rulings_exploration.py tests/test_exploration.py tests/test_ruling_coverage.py`
  -> **93 passed**.
- `uv run ruff check tests/rulings_general/test_rulings_exploration.py` -> clean.
- `uv run mypy tests/rulings_general/test_rulings_exploration.py` -> clean.
- Skipped: `gate --write` (rewrites `docs/audit/GATE.md`, outside this ticket's files;
  row-B counts above come from the same `collect()` the gate reads) and the full suite
  (outside ticket QA; parallel builders in the same tree).
