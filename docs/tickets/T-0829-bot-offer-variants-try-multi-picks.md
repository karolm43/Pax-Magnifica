---
id: T-0829
title: Bot offer answers also try multi-select picks, so a mandatory offer that needs a skip is answerable
status: done
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

A bot holding a mandatory offer whose only legal answer needs a pick in a multi-select field (N'orr Supremacy
researching Fighter II with a tech-specialty planet as the prerequisite skip) finds that answer and the game
continues. Today the bot only tries an empty multi-select, every candidate is rejected and the whole table stalls
(official 4p greedy arena, seed 201, rotations 0 and 2, round 7 - gate row D red).

## Context

- Failure: `docs/audit/2026-12-20/NIGHT_RUN.md` "Cause 1" and "Cause 2" - they are the same bug. The bundle
  `fuzz_reports/greedy/official/4p/failures/match_seed201-s0-r0.json` is git-ignored (local only; do not make a test
  depend on it).
- Director's diagnosis (explore, 2026-12-20), reproduced from the bundle state on HEAD:
  - p2 (sardakk) is the current REACTION responder (`combat.won:after`) and holds mandatory offer `of106`
    N'orr Supremacy. Its form (`src/core/hooks/factions/sardakk.py:1177-1222`, `supremacy_inputs`) has
    `reward` choice with the sole option `tech:ff2` (no reinforcements, so no `cc:*` options) and a `skips` multi
    (min 0, max 1, option `lazulrex`).
  - `src/engine/legal.py:451-475` `offer_param_variants` returns only `{'reward': 'tech:ff2', 'skips': []}`.
    Core rejects it: `Prerequisites not met for Fighter II: missing 1x biotic.`
  - `core offers.accept(..., 'of106', {'reward': 'tech:ff2', 'skips': ['lazulrex']})` succeeds and closes the window.
  - Root cause: `src/engine/legal_tactical.py:378-437` `param_variants` varies choice inputs, numbers and pairs,
    but a plain `multi` input is only varied through `_capped_selections` (`legal_tactical.py:623+`), which returns
    `[]` without `capGroups` (lines 405-411). So a multi-select is always answered with its minimum (empty).
  - p1's optional Dame Briar offer `of107` (parked in `pending_offers`, `unit.destroyed:after`) is blocked only
    because p2's window never closes (`legal.py:296-298`, `src/core/triggers.py:1011-1013`). Once the window closes,
    `legal.py:282-292` gives p1 its offer answers. Not a separate bug; the re-run in T-0830 confirms it.
- Rules: `docs/rules/R62.md` N'orr Supremacy entry (prerequisites may be skipped with normal skips - user decision
  2026-11-13). No rule changes in this ticket: the core is right, the bot generator is wrong.
- Bot layer rules: `src/engine/CLAUDE.md` - the generator only proposes; core still validates every answer.
  No `if faction == ...` and no card ids in the generator: the fix is generic over the form schema.
- Existing variant tests to extend: `tests/engine/test_fuzz_probes.py:292-330`
  (`test_offer_variants_*`), `tests/engine/test_legal_choices.py:679-690`.
- The variant list is capped (`_MAX_VARIANTS` in `legal_tactical.py`); keep the minimal answer first and keep the
  output deterministic (no RNG).

## Steps

1. `src/engine/legal_tactical.py` `param_variants` - for every `multi` input present in the minimal answer and
   without `capGroups`, also add bounded picks: each single option on its own (spread like choices, first and last
   included, respecting the input's `max`) and one answer with the first `max` options. Respect `when` conditions the
   same way the other variants do (`offer_inputs.minimal_params(inputs, fixed)` already drops fields that do not
   apply). Stay within `_MAX_VARIANTS`; the minimal answer stays first.
2. `tests/engine/test_fuzz_probes.py` - a unit test on `offer_param_variants` with a form shaped like N'orr
   Supremacy (choice `reward` = one `tech:*` option; `skips` multi min 0 max 1 with one planet option) asserting a
   variant `{'reward': 'tech:...', 'skips': ['<planet>']}` exists, and a test that a multi with `max` 2 and 4
   options yields single picks plus one two-option pick, minimal answer first.
3. `tests/engine/test_legal_choices.py` - an integration test on a real state: a Sardakk player owning the
   N'orr Supremacy breakthrough, 0 command tokens in reinforcements, a controlled planet with the specialty that
   covers the missing Fighter II prerequisite, and a won combat that fires `combat.won:after`. Assert that
   `legal_actions` for that player contains an `OfferAccept` that core applies without error, and that after it the
   REACTION window is closed. Build the state with the existing test helpers in that file; do not load files from
   `fuzz_reports/`.
4. `docs/bot/PLAN.md` - one line in the relevant table: offer forms now vary multi-select picks (T-0829).

## Done when

- Observable behaviour: a bot with a mandatory offer that needs a multi-select pick answers it; no stall.
- Test: the step 2 unit tests and the step 3 integration test pass; they fail on `main` before the change
  (anti-vacuity: run them once without the `legal_tactical.py` change and record the failure in `## Result`).
- Guard: existing `tests/engine/test_fuzz_probes.py`, `tests/engine/test_legal_choices.py` and
  `tests/test_pax_gate_plots.py` stay green (variant order and caps unchanged for forms without plain multis).

## QA

```bash
uv run pytest -q tests/engine/test_fuzz_probes.py tests/engine/test_legal_choices.py tests/test_pax_gate_plots.py
uv run pytest -q -n auto tests/engine/test_greedy.py tests/engine/test_arena.py
uv run ruff check src/engine/legal_tactical.py tests/engine/test_fuzz_probes.py tests/engine/test_legal_choices.py
uv run mypy src/engine/legal_tactical.py tests/engine/test_fuzz_probes.py tests/engine/test_legal_choices.py
```

## Out of scope

- `src/core/**` (N'orr Supremacy, offers, trade table and boost timing are correct as coded).
- Letting `table_open` / `boost_request` run during another player's REACTION window: legal per current rules;
  not touched here.
- Re-running the arena and the gate: T-0830.

## Result

Changed files:

- `src/engine/legal_tactical.py` - `param_variants` now varies plain `multi` inputs present in the
  minimal answer (no `capGroups`): each spread single option on its own when `min <= 1 <= max`, then
  one answer with the first `max` options; minimal answer stays first, `_MAX_VARIANTS` cap unchanged,
  capped multi-selects (`capGroups`) unchanged.
- `tests/engine/test_fuzz_probes.py` - two unit tests: N'orr-Supremacy-shaped form finds
  `{'reward': 'tech:ff2', 'skips': ['newalbion']}` (all variants validate); a plain multi (max 2,
  4 options) yields singles plus the first two-option pick, minimal first.
- `tests/engine/test_legal_choices.py` - integration test on a real `BotTable` state: Sardakk with
  the unlocked breakthrough, 0 reinforcement command tokens, Gravity Drive (`gd`) and a ready
  `newalbion` (BIOTIC specialty) in `skips` multi; a `combat.won:after` fire opens a REACTION window,
  `legal_actions` contains the `OfferAccept` with `skips: ['newalbion']`, `apply_and_settle` applies
  it (Fighter II researched) and closes the REACTION window.
- `docs/bot/PLAN.md` - Legal move generator row notes plain multi-select offer picks (T-0829).

QA outcomes:

- `uv run pytest -q tests/engine/test_fuzz_probes.py tests/engine/test_legal_choices.py tests/test_pax_gate_plots.py`
  -> 133 passed in 377.90s.
- `uv run ruff check src/engine/legal_tactical.py tests/engine/test_fuzz_probes.py tests/engine/test_legal_choices.py`
  -> no issues.
- `uv run mypy src/engine/legal_tactical.py tests/engine/test_fuzz_probes.py tests/engine/test_legal_choices.py`
  -> no issues.
- Skipped: `uv run pytest -q -n auto tests/engine/test_greedy.py tests/engine/test_arena.py` - not run
  per orchestrator instruction (no arena/night runs; other pytest runs active).

### Anti-vacuity

Temporarily reverted `param_variants` to the old capped-only loop (editing `src/engine/legal_tactical.py`
only), then ran the three new tests with `--tb=line`:

- `tests/engine/test_fuzz_probes.py::test_offer_variants_try_multi_select_picks_for_a_norr_supremacy_form`
  failed at line 348: `assert {'reward': 'tech:ff2', 'skips': ['newalbion']} in [{'reward': 'tech:ff2', 'skips': []}]`.
- `tests/engine/test_fuzz_probes.py::test_offer_variants_pick_single_options_and_first_max_of_a_plain_multi`
  failed at line 367: `assert [[]] == [[], ['a'], ['b'], ['c'], ['d'], ['a', 'b']]`.
- `tests/engine/test_legal_choices.py::test_norr_supremacy_offer_answers_a_multi_select_prerequisite_skip`
  failed at line 1628: `legal_actions` had only `[OfferAccept(... params={'reward': 'tech:ff2', 'skips': []})]`.
- Reverted run: 3 failed in 3.87s. After restoring the change: same 3 tests passed in 3.89s, and the
  full QA command above passed (133 tests).

Open questions: none.

### Attempt 2

Ponytail review rework:

- `src/engine/legal_tactical.py` - moved the plain-multi pass to the very end (after choices,
  numbers, pairs and the combined-choice answer), so all pre-existing variants keep their exact
  prefix/order and only remaining slots up to `_MAX_VARIANTS` are filled; kept capped multi-selects
  (`capGroups`) where they were. Added `_plain_multi_picks` helper: guards the first-`max` pick with
  `maximum > minimum`, uses the effective max (`baseMax` while commodities-as-trade-goods is not
  chosen), and only tries single picks when `minimum <= 1 <= maximum`. Snapshot of pre-multi raw
  variants now drives plain multis absent from the minimal answer: a multi hidden behind a `when`
  choice (e.g. `skips` after `reward = tech:*` when reinforcements > 0) is varied on top of that
  variant's answers. Raw params are tracked alongside merged variants so `merge=True` choices keep
  their fixed values too.
- `tests/engine/test_fuzz_probes.py` - added the cc-options-present (reinforcements > 0) unit test
  proving `{'reward': 'tech:ff2', 'skips': ['newalbion']}` appears; pinned exact-count (`min == max
  == 2`) to the minimal pick only; added a cap-saturated form test proving choice/number variants
  stay in their exact positions and no multi pick displaces them.
- `tests/engine/test_legal_choices.py` - integration test parametrized over `cc_reinf` 0 and 1
  (with reinforcements the minimal reward is a command token and `skips` is hidden behind `when`);
  both cases must contain `OfferAccept(reward='tech:ff2', skips=['newalbion'])` and close the
  REACTION window after core applies it.

QA outcomes (Attempt 2):

- `uv run pytest -q tests/engine/test_fuzz_probes.py tests/engine/test_legal_choices.py`
  -> 86 passed in 475.87s.
- `uv run ruff check src/engine/legal_tactical.py tests/engine/test_fuzz_probes.py tests/engine/test_legal_choices.py`
  -> no issues.
- `uv run mypy src/engine/legal_tactical.py tests/engine/test_fuzz_probes.py tests/engine/test_legal_choices.py`
  -> no issues.
- Arena/`-n auto` tests not run (no arena runs; other pytest runs active).

#### Anti-vacuity (Attempt 2)

- Temporarily disabled the dependent-multi combination (early `continue` for a multi absent from
  `base`), ran the dependent unit test + parametrized integration test: 2 failed, 1 passed -
  `tests/engine/test_fuzz_probes.py:396` (`{'reward': 'tech:ff2', 'skips': ['newalbion']}` missing
  from the cc-present variants) and `tests/engine/test_legal_choices.py:1631` (the `[1]` case's
  accepts had only cc rewards and `{'reward': 'tech:ff2', 'skips': []}`). Restored -> both pass
  (part of the 86-test run).
- Temporarily moved the plain-multi pass before the choices loop, ran
  `test_offer_variants_cap_keeps_choice_and_number_variants_before_multi_picks`: failed at
  `tests/engine/test_fuzz_probes.py:426` (`assert 0 == 1`, the number variant moved out of its
  slot). Restored -> passes in the 86-test run.
