---
id: T-0716
title: A strategy primary whose payment opens a reaction window finishes after it (Leadership + Nano-Forge stall)
status: open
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
