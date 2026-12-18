---
id: T-0716
title: A strategy primary whose payment opens a reaction window finishes after it (Leadership + Nano-Forge stall)
status: done
owner: builder
scope: backend
created: 2026-12-18
---

## Goal

Leadership (and any primary that spends planets) completes when the payment triggers a "when a planet is
exhausted" reaction, such as the PAX Nano-Forge relic offer. Today the last step fails with "Another timing window
is already open" and the game freezes (PAX fuzz seeds 24, 58, 87).

## Context

- Reports: `fuzz_reports/pax/fuzz_combat_seed24.json`, `fuzz_reports/pax/fuzz_mixed_seed58.json`,
  `fuzz_reports/pax/fuzz_combat_seed87.json`. All stall at step `distribute`. `first_rejected_examples` =
  `{'tactical': N, ...} -> Another timing window is already open - cannot open a new one.`
- Chain (explore reproduced it in memory): `src/core/strategic_action.py:632-689` (`submit_primary_step`) ->
  `_finish_primary` `:223-320` -> `spec.primary` (`src/core/strategy_cards/leadership.py:65-72`) ->
  `payment.apply_payment` (`src/core/payment.py:128-140`) -> `exhaust.exhaust_planets` -> `triggers.fire(PLANETS_EXHAUSTED, WHEN)`
  (`src/core/exhaust.py:48`) -> PAX hook `reconstruction_matrix` (`src/core/hooks/relics_pax_b.py:434-446`, optional
  Nano-Forge offer) opens a REACTION window -> `_finish_primary` then calls `timing.open_window(STRATEGY_SECONDARY)`
  at `:289` -> `src/core/timing.py:84-85` raises. The transaction aborts, and the bot retries forever.
- Rules: `docs/rules/R30.md` 30.5 (multi-step primary), `docs/rules/R54.md` 54.2 / 54.7 (the "when" window resolves
  before play continues). The secondary window opens after the primary is resolved. A "when" reaction to the payment
  is part of resolving it, so the secondary window must wait for it. Rulings: `docs/rules_tirules/R_leadership.md`,
  `R_strategic_action.md:10-14`.
- Look for a deferral already used in the code (for example `begin_overrule_primary` creating an offer "answered
  after the secondary window closes", `strategic_action.py:738-761`, or a resume hook after a window closes) and
  reuse it. Do not invent a second mechanism.
- Other primaries that pay with planets (Technology, Construction, Imperial PAX variants) hit the same path. Cover
  them with one generic fix in `_finish_primary`, not per card.

## Steps

1. `src/core/strategic_action.py` - when the primary's effects leave a pending window open, defer opening the
   secondary window until that window closes, using the existing resume hook. Mark it `HOOK-CANDIDATE` only if no
   hook exists.
2. `tests/test_strategic_action_steps.py` - Leadership with a planet payment that triggers a "when exhausted"
   optional offer: the step succeeds, the offer is answerable, and after it closes the secondary window opens.
   Same check for a second card that pays with planets.
3. Replay seeds 24, 58 and 87 (QA). Each runs past the old stall step.

## Done when

- The 3 seeds no longer stall at `distribute`.
- New tests fail with the fix reverted.
- Leadership and strategy suites stay green.

## QA

```bash
uv run pytest -q tests/test_strategic_action_steps.py tests/test_strategic_action.py tests/test_strategy_leadership.py tests/test_timing.py
uv run pytest -q -n auto tests/rulings_general tests/factions
uv run ruff check src/core/strategic_action.py tests/test_strategic_action_steps.py
uv run mypy src/core/strategic_action.py tests/test_strategic_action_steps.py
uv run python -m tests.engine.fuzz --content pax --scenario combat --replay 24 --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0716
uv run python -m tests.engine.fuzz --content pax --scenario mixed --replay 58 --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0716
uv run python -m tests.engine.fuzz --content pax --scenario combat --replay 87 --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0716
```

If the flags differ, check `--help` and record the command used. Never write into `fuzz_reports/pax/`.

## Out of scope

- The Fleet Regulations gain-under-cap question (rulings 2026-12-18 noted it; not part of this stall).
- `src/core/triggers.py` queue logic (T-0715).

## Result

### Cause confirmed on the recorded PAX fuzz reports

- `fuzz_reports/pax/fuzz_combat_seed24.json`: `planet_attachments.rarron = ["nanoforge"]`; p2
  (Winnu) owns `rarron` and stalls on Leadership `distribute` with
  `draft.planets = ['rarron']`. `_finish_primary` -> Leadership `_primary` -> `apply_payment` ->
  `exhaust_planets` -> `triggers.fire(PLANETS_EXHAUSTED, WHEN)` -> PAX Nano-Forge optional offer
  opens a REACTION window -> `timing.open_window(STRATEGY_SECONDARY)` raises
  `Another timing window is already open - cannot open a new one.`, aborting the transaction.
- `fuzz_reports/pax/fuzz_mixed_seed58.json`: same chain with `planet_attachments.tiamat =
  ["nanoforge"]` and `draft.planets = ['tiamat', 'tallin']`.
- `fuzz_reports/pax/fuzz_combat_seed87.json`: same chain with `planet_attachments.loki =
  ["nanoforge"]` and `draft.planets = ['loki']`.

### Changed files

- `src/core/strategic_action.py`: in `_finish_primary`, if the primary's effects left
  `state.pending_window` open (a payment-triggered REACTION window), build the secondary window
  and park it behind that reaction through the existing `timing.park_deferred_secondary` stack
  (same deferral used by the step-offers path, T-0509). The generic reaction close restores the
  secondary window; no new mechanism and no `HOOK-CANDIDATE` needed.
- `tests/test_strategic_action_steps.py`: added the PAX-bound regression tests for Leadership and
  Technology paying with a planet attached to a ready Nano-Forge, plus deferral/invariant/resume
  assertions.
- `docs/tickets/T-0716-primary-finish-waits-for-payment-window.md`.

### QA

- `uv run pytest -q tests/test_strategic_action_steps.py tests/test_strategic_action.py tests/test_strategy_leadership.py tests/test_timing.py` -> 74 passed.
- `uv run pytest -q -n auto tests/rulings_general tests/factions` -> 3718 passed in 148.28s.
- `uv run ruff check src/core/strategic_action.py tests/test_strategic_action_steps.py` -> clean.
- `uv run mypy src/core/strategic_action.py tests/test_strategic_action_steps.py` -> clean.
- Replays: the ticket's shorthand flags omit the recorded params (rounds/until_vp/illegal/faction/
  deal_rotation/components/web_data_every), so `--replay-file` was used as in T-0715 to replay the
  bundle's stored flags:
  `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_combat_seed24.json --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0716`
  (and same with `fuzz_mixed_seed58.json`, `fuzz_combat_seed87.json`; output never written to
  `fuzz_reports/pax/`).
  - seed 24 combat: old stall at 335 steps (round 2) -> new `OK seed=24 combat players=6 round=8 steps=1699 0 failed`.
  - seed 58 mixed: old stall at 776 steps (round 5) -> new `OK seed=58 mixed players=4 round=9 steps=1568 0 failed`.
  - seed 87 combat: old stall at 1283 steps (round 8) -> new `OK seed=87 combat players=4 round=9 steps=1451 0 failed`.
- Skipped: full backend suite and remaining `tests/engine/` tests (out of scope; ticket QA and
  rulings/factions suites were run, plus the 3 replays).

### Anti-vacuity

- Temporarily changed the new branch condition to `if False and state.pending_window is not None:`
  and ran `uv run pytest -q tests/test_strategic_action_steps.py -k "planet_exhaustion_offer"`.
  Both new tests failed:
  - `test_leadership_primary_waits_for_planet_exhaustion_offer`
  - `test_technology_primary_waits_for_planet_exhaustion_offer`
  with `src/core/timing.py:85: ValueError: Another timing window is already open - cannot open a new one.`
  raised from `strategic_action.py:314` (`timing.open_window`) via `submit_primary_step:698`.
  Result: `2 failed, 19 deselected in 1.57s`.
- Restored the condition; the same selection passed (`2 passed in 1.31s`) and the full ticket test
  command passed (74 passed).

### Open questions

- None.
