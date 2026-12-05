---
id: T-0100
title: Objective variant mechanism — official evaluators, thresholds, payments and event offers off for replaced objectives
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game a public or secret objective is evaluated, priced, offered and valued by the bot only through PAX
logic. A replaced objective without PAX logic is inert: no progress bar or "can score" highlight, no automatic payment,
no secret-objective offer, no bot value, and the score request is refused with a clear 422 ("not yet coded for PAX").
The 11 numbers-only objectives from T-0092 keep working (their official evaluator is declared as the PAX logic with the
number read from the card text). An official game behaves exactly as today. Later PAX stage tickets (P3) register a
PAX evaluator per objective without touching the official one.

## Context

- Depends on T-0095 (`variants.official_active` / `entry_active`). Use them.
- Source: `docs/rules/R67.md` §67.8 point 7 (lists every objective mechanism: progress bar and highlight, score check
  422, payment, secret offers, bot evaluation); audit `docs/plans/pax-foundation-audit.md` §1 rows 1-2, §2 O1-O2, §3,
  §4, §6 F3. Pure variant infrastructure — no rulings report.
- User decision 2026-12-05: PAX is not made playable piecemeal — it is played only when every card works. So no manual
  fallback: an uncoded PAX objective is simply not scorable (inert), never "operator confirms".
- Official paths (audit file:line, re-check): `objective_progress._PROGRESS` (`src/core/objective_progress.py:756-788`),
  `THRESHOLDS` (`:46-64`), `progress` (`:795-808`, `None` today means "operator confirms" — do **not** reuse that
  meaning for PAX), `evaluate` (`:819+`), `threshold` (`:77-87`); `objective_payment.py:34-38,63-87`;
  `objective_events.py:46-55,402-430` (`_DYP_SHIPS`, `_DICTATE_LAWS`, event conditions for `btv`, `dp`, `dyp`, `sar`,
  `uf`); score check `src/core/objectives.py:407,426,521-551`; API `src/api/web_objectives.py:50-54,148`,
  `src/api/web_points.py:213`; bot `src/engine/evaluate.py:21,35-45`.
- T-0092 numbers-only set: `card_amounts.TEXT_AMOUNT_OBJECTIVES` (`src/core/card_amounts.py`), status rule
  `variants._numbers_from_card_text` (`src/core/variants.py:812-820`). These 11 must be expressed through the new
  mechanism (a variant declaration that reuses the official evaluator with the card-text number), so the guard in T-0098
  sees a registration rather than a special case.

## Steps

1. One objective gate (e.g. `objective_progress.logic_for(registry, objective_id)` or a variant registry keyed
   `(variant, "<category>:<id>")` mirroring `rules_hooks._VARIANT_EFFECTS`) used by progress, threshold, payment,
   event offers, the score check and the bot. Official entry ignored when the key is replaced and not
   `inherit_official`.
2. Declare the 11 numbers-only objectives as PAX logic (official evaluator + card-text amount).
3. Inert path: progress/threshold report "not coded" distinctly from the official "operator confirms" `None`; score
   check raises `ValueError` with a player-facing message; payment disabled; event offers skipped; bot value 0.
   Web-data shows no progress/highlight for it.
4. Move `_DYP_SHIPS` / `_DICTATE_LAWS` lookups behind the gate (the official values stay official; PAX gets nothing until
   its stage ticket).
5. New `tests/test_pax_gate_objectives.py`: PAX ⇒ one changed-number objective (e.g. `raise_fleet`), one event objective
   (`dyp`), one secret (`btv` or `sar`) are inert (score 422, no offer, no payment, bot value 0); one T-0092 objective
   (e.g. Centralize Galactic Trade) still scores with the PAX number; official ⇒ all unchanged.

## Done when

- PAX: no official evaluator/threshold/payment/event offer/bot value for a replaced objective without PAX logic; the 11
  numbers-only objectives work as after T-0092.
- Official: every existing objective, payment, events and engine-evaluate test passes unchanged.

## QA

```bash
uv run pytest -q tests/test_pax_gate_objectives.py tests/test_objective_progress.py tests/test_objective_payment.py tests/test_objective_events.py tests/test_objectives.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run pytest -q -n auto tests/engine -k "evaluate or objective"
uv run ruff check src tests
uv run mypy src tests
```

(Use the real test file names; list them in `## Result`.)

## Out of scope

- Coding any PAX objective condition (P3). Frontend changes (web-data already renders what the backend sends).
- Leaders / notes / relics / exploration / plots (T-0095..T-0099), catalogue guard (T-0098).

## Result

Status: review. One objective gate in `objective_progress`, used by progress, threshold, score check,
payment, event offers, web-data, Imperial options and the bot.

### Changed files

- `src/core/objective_progress.py` — `ObjectiveLogic` / `_VARIANT_OBJECTIVES` keyed
  `(variant, "<category>:<id>")`, `declare_variant_objective`, `logic_for`, `is_coded`,
  `variant_objective_registered`; `threshold`/`progress`/`evaluate` go through the gate. Inert =
  `logic_for(...) is None` → `(None, 0, False)`; official unmodelled stays `(None, goal, True)`.
  The 11 `card_amounts.TEXT_AMOUNT_OBJECTIVES` are declared lazily for the variant source in
  `registry.variant_replaced` (official evaluator + card-text amount; no hardcoded source).
  `inherit_official` combines the official logic with the declaration as a delta (progress and
  threshold add), matching `variants.entry_active`; without inherit the declaration replaces the
  official entry. Own-id variant objectives need a declaration too.
- `src/core/objective_payment.py` — `spend_goal` goes through `logic_for` (0 for inert, also for
  the mixed family); `spend_kind(objective_id, registry)` requires the registry (no official
  fallback in a PAX game) and returns `None` for an inert objective; callers pass it.
- `src/core/objective_events.py` — `_coded(registry, objective_id)` takes the registry explicitly;
  inert objectives record no claim (`offer_secret_if_held`), `claim` raises the player-facing 422
  with the card name; `dyp` (`_DYP_SHIPS`) and `dp` (`_DICTATE_LAWS`) lookups run only when coded.
- `src/core/objectives.py` — `_ensure_requirements` raises
  `"This objective is not yet coded for PAX: <name>."` before the normal requirement check.
- `src/core/variants.py` — `pax_component_status` counts an objective as `coded` when
  `core/objective_progress` declares its logic; `_objective_declared` also covers a variant's OWN
  objective (no replaced official id). T-0095's `active_entries` helper was left untouched.
- `src/core/strategy_cards/imperial.py` — Imperial primary `public_options` uses
  `is_coded`, so an inert objective is not `manual` (same shape as the status panel).
- `src/api/web_objectives.py` — status option `manual` is true only for an official unmodelled
  objective; an inert one has `progress=None`, `threshold=0`, `ready=False`, `spend=None`.
- `src/api/web_points.py` — inert objectives get no POTENTIAL/QUALIFIES row (public or secret).
- `src/engine/evaluate.py` — `objective_progress_value` skips inert objectives (value 0).
- `tests/test_pax_gate_objectives.py` (new, 17 tests) — inert `raise_fleet`; official numbers
  unchanged; inherit with and without a declared delta; own-id declaration status; 422 score/claim
  with card name; declared numbers-only family; Centralize Galactic Trade scores with PAX 14;
  no `dyp`/`sar`/`dp` offers in PAX (official offers still happen); inert payment and mixed goal;
  bot value 0; web-data + Imperial options have no meter/highlight.
- `tests/rulings_general/test_rulings_economy.py` — passes the registry to `spend_kind`.
- `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx` — the
  "confirm manually" text renders only when the backend `manual` flag is true, not merely when a
  meter is missing (an inert objective shows no fake manual prompt).
- `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.test.tsx` (new) —
  `ObjectiveRow`: inert option has no "confirm manually" and a disabled button; `manual: true`
  still shows it.

### QA

All run in this session on 2026-12-05:

- `uv run pytest -q tests/test_pax_gate_objectives.py tests/test_objective_progress.py tests/test_objective_events.py tests/test_objective_rulings.py tests/test_status_phase.py tests/test_web_points.py tests/test_pax_coverage.py tests/rulings_general/test_rulings_economy.py`
  → **210 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`
  → **6569 passed, 112 skipped**.
- `uv run pytest -q -n auto tests/engine -k "evaluate or objective"`
  → **4 passed**.
- `uv run ruff check src tests` → **No issues found**.
- `uv run mypy src tests` → **No issues found**.
- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` → **no errors**.
- `npx eslint src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.test.tsx`
  → **no issues**.
- `npx vitest --run src/domains/game-shell/components/StatusPhasePanel` → **2 passed**.
- `uv run pytest -q tests/test_tickets.py` → **3 passed**.

Ticket QA names `tests/test_objective_payment.py` and `tests/test_objectives.py`; those files do
not exist — `test_objective_progress.py` covers payment, and `test_objective_rulings.py` +
`tests/rulings_general/test_rulings_objectives*.py` cover scoring (both green).

### Skipped checks

- Full `tests/engine` run: only the ticket's `-k "evaluate or objective"` selection was run.
- Full frontend suite: only the changed folder's vitest run.

### Open questions

None. The declaration registry is ready for P3 (`declare_variant_objective(...)` per card, or a
delta under `inherit_official`); no PAX objective condition was coded here.

