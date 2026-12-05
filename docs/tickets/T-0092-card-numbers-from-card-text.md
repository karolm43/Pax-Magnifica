---
id: T-0092
title: Objective costs and E-Res Siphons read their numbers from the card text
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the 11 "Spend…/Control N…" public objectives cost what their PAX card says (e.g. Centralize
Galactic Trade 14 TG, not 10) and E-Res Siphons gives 3 TG; in an official game every number is exactly as today.
The engine reads these numbers from the card text of the active content set instead of hand-written tables, so
a future numbers-only errata needs no code.

## Context

- Rulings report 2026-12-05 (rulings agent, in the orchestrator session): amounts are hardcoded —
  `src/core/objective_progress.py:43-62` (`THRESHOLDS`), `:762` (`_p_spend_both(3/6)`), `src/core/objective_payment.py:38`
  (`_MIXED`), `src/core/hooks/factions/jolnar.py:73,194` (`_ERS_TRADE_GOODS = 4`). Everything funnels through
  `objective_payment.spend_goal` (`:63-66`) → `objective_progress.threshold` (`:75-79`); callers
  `src/api/web_objectives.py:50`, `objective_progress.py:818`, `src/core/strategy/imperial.py:155` (verify path),
  `tests/engine/test_greedy.py:333`.
- Today in PAX the card text says 14 while the engine enforces 10 — a live bug (`R_objective_cards.md:25`: the
  player must pay the cost on the card). In PAX the official `e_res_siphons` hook is off (`variant_active` False),
  so the card does nothing.
- Rules: `docs/rules/R41.md` §41.5 and `docs/rules/R62.md` (E-Res Siphons) — both updated 2026-12-05.
  Rulings: `docs/rules_tirules/C_objectives.md` (16-17, 58, 147-148, 196-197, 207-208, 219-220, 235-236, 272-273,
  287, 335, 373-374), `F_jol_nar.md:32-33`, `R_technology.md`. Galvanize/Lead rulings say the effect triggers once per
  token, so with 8/4 tokens it triggers 8/4 times — the per-token loop (`objective_payment.py:290-300`) already does
  this once the number is right.
- User decisions 2026-12-05: all PAX data is correct, including E-Res Siphons prerequisites `YYY` (already read from
  data, `technology.py:104-108`). Numbers come from the data (R67 §67.x D3, "PAX off = same numbers").
- Precedent for reading numbers from card text: `src/core/hooks/reactions_invasion.py:92-107`.
- Do **not** use `inherit_official` for these cards: official hook + delta would add both amounts (4 + 3 = 7 TG).
- Architecture (orchestrator decision): pass the registry explicitly to `threshold` / `spend_goal` rather than
  reading the global `rules_hooks.bound_registry()` (reviewer T-0077 finding 8: global binding can disagree with the
  registry in use).

## Steps

1. `src/core/objective_progress.py`, `src/core/objective_payment.py` — for every objective whose number is in its
   text (the 11 listed in `docs/PAX_COVERAGE.md` numbers-only and every official counterpart), derive the amount(s)
   from the catalog text of the given registry (one small parser, one place; mixed objectives give 3 parts).
   Keep a table only for objectives whose threshold is not a number in the text, if any. `threshold` /
   `spend_goal` take the registry; update callers.
2. `src/core/hooks/factions/jolnar.py` — E-Res Siphons amount from the card text. In PAX the card must work: register
   the same hook for the PAX version (variant registration, no `inherit_official`), so exactly one fires per game.
3. `src/audit/pax_coverage.py` / `variants.pax_component_status` — a numbers-only card whose number is read from data
   counts as working (e.g. status `coded-data` or `coded`), with a test; document the rule in the report header.
4. Tests (`tests/test_objective_progress.py`, `tests/test_objective_payment.py` or the existing files, Jol-Nar tests):
   - guard: in the official registry, every parsed amount equals today's constant (3, 6, 8, 10, 16, 5, 6, 3, 16, 8, 3,
     ERS 4) — proves the official game is unchanged;
   - PAX: each of the 11 objectives refuses scoring at the official amount and accepts at the PAX amount
     (one parametrised test); Galvanize with 8 tokens triggers 8 times;
   - PAX: E-Res Siphons gives 3 TG, official gives 4; exactly one hook fires.
5. `docs/WARIANTY.md` — one paragraph: numbers-only errata work through data, no delta needed.

6. R67 §67.8 point 7 (added 2026-12-05): every mechanism must use the PAX number — the progress bar and
   "can score" highlight in web-data (`web_objectives.py`), the status-phase options, Imperial scoring, automatic
   payment, and the bot (`src/engine/` objective scoring/planning, e.g. `tests/engine/test_greedy.py:333`). Add a PAX
   test for web-data progress (threshold 14 for Centralize Galactic Trade) and check the bot reads the same
   `threshold`/`spend_goal`.

## Done when

- PAX objectives enforce the PAX numbers; E-Res Siphons works in PAX with 3 TG; official numbers unchanged (guard).
- `docs/PAX_COVERAGE.md` regenerated shows the 12 as working.
- Full non-engine suite green.

## QA

```bash
uv run pytest -q tests/test_objective_progress.py tests/test_objective_rulings.py tests/test_pax_coverage.py tests/factions/test_jolnar.py tests/factions/test_rulings_jolnar.py
uv run python -m src.audit.pax_coverage --write
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run pytest -q tests/engine/test_greedy.py
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Other PAX cards, frontend, `docs/rules/*` (already updated), Alliance (T-0091 runs after this ticket),
  `assets/`.

## Result

Implemented (status review, not committed).

Changed files:
- `src/core/card_amounts.py` (new) — one parser: `TEXT_AMOUNT_OBJECTIVES`,
  `objective_amounts`/`spend_amount`/`threshold_from_text` (mixed text gives 3 parts) and
  `ers_trade_goods` from the technology text. Shared by core and the coverage report.
- `src/core/objective_progress.py` — the 11 text-driven ids left `THRESHOLDS`; `threshold(id, state,
  registry)` reads the card text; `_p_spend_both(objective_id)` reads the mixed part; `evaluate` passes
  the registry.
- `src/core/objective_payment.py` — `spend_goal(id, state, registry)`; mixed part from the text (no
  `_MIXED` amounts); all internal callers updated.
- `src/core/hooks/factions/jolnar.py` — E-Res Siphons amount from the card text; the same hook is
  registered for the PAX version with `variant=<manifest source>` (no `inherit_official`), so exactly
  one fires. `variants.entry_source("bsp_ers")` supplies the source from `pax.json`.
- `src/core/variants.py` — `entry_source` helper; `pax_component_status` counts a numbers-only
  objective read from data as `coded` (only for a replaced component).
- `src/api/web_objectives.py` — threshold gets the registry (progress bar / "can score").
- `src/audit/pax_coverage.py` — status rule documented in the module docstring and report header.
- `tests/test_objective_progress.py` — official guard (3/6/8/10/16/5/6/3/16/8/3 + ERS through the
  Jol-Nar tests), PAX parsed numbers, parametrised "official amount refused / PAX amount accepted"
  (11), Galvanize spends 8 tokens, PAX web-data threshold 14 (and official 10), parser shape
  failures (single with several/zero numbers, mixed with two/unequal parts).
- `tests/factions/test_jolnar.py` — PAX E-Res Siphons gives 3 TG with exactly one hook; official
  test still expects 4.
- `tests/test_pax_coverage.py` — numbers-only read-from-data => `coded`; fake-hook tests moved to
  `become_legend`; payload expectation updated; guard that `TEXT_AMOUNT_OBJECTIVES` equals the
  `public_objectives` the audit classes as numbers-only (one list in code, the test derives the
  other from the assets).
- `tests/engine/test_greedy.py`, `tests/rulings_general/test_rulings_economy.py` — registry-aware calls.
- `docs/WARIANTY.md` — paragraph: numbers-only errata work through data, no delta.
- `docs/PAX_COVERAGE.md` — regenerated: `coded` 12, `text-only` 232, `inherits-official` 0.

QA (all run in this session):
- `uv run pytest -q tests/test_objective_progress.py tests/test_objective_rulings.py tests/test_pax_coverage.py tests/factions/test_jolnar.py tests/factions/test_rulings_jolnar.py` — 166 passed (12.85 s).
- `uv run python -m src.audit.pax_coverage --write` — wrote `docs/PAX_COVERAGE.md`.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — 6478 passed, 112 skipped (75.99 s).
- `uv run pytest -q tests/engine/test_greedy.py` — 20 passed (2.38 s).
- `uv run ruff check src tests` — all checks passed.
- `uv run mypy src tests` — success, 739 files.
- Extra engine coverage (step 6): `tests/engine/test_scoring_actions.py tests/engine/test_actions_parity.py tests/engine/test_legal_choices.py` — 62 passed (149 s); `tests/engine/test_simulate.py` — 15 passed (68 s).

Notes / open questions:
- New module `src/core/card_amounts.py` and the `variants.entry_source` helper were added to keep the
  parser and the objective-id list in one place (needed by both core and the coverage report); the
  ticket's Steps name no file for that shared piece.
- `assets/` untouched; no frontend changes.
- Known pre-existing gap (P3, not this ticket): the Galvanize/Lead "once per token" trigger exists
  only for strategy tokens (`objective_payment.py:293-303`); tactic/fleet tokens go through
  `command_tokens.spend_to_reinforcements`, which emits nothing, so those spends are not observed
  per token. With the correct PAX numbers the engine still spends 8/4 tokens; only the per-token
  observers stay strategy-only.
- Skipped: full `tests/engine/` suite (only the objective-touching files above were run), per ticket.
