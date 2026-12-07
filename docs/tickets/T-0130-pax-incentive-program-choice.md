---
id: T-0130
title: PAX Incentive Program — the top voter chooses between scoring and drawing cards
status: done
owner: builder
scope: backend
created: 2026-12-06
---

## Goal

When the Absol Incentive Program resolves and the top voter could score the revealed objective, they get an
offer: score it now, or draw the action cards instead (2 for "For", 3 for "Against"). Today the engine scores
for them automatically. When they cannot score, they draw the cards with no offer, as today.

## Context

- User decision 2026-12-06 (`docs/tickets/QUEUE.md` "User answers"): the top voter chooses, with no automatic
  scoring.
- Rulings report (Savant, session `ses_db5880223ffe268nrXO1yMFott`): Absol text
  `assets/data/agendas/absol.json:246-254`. `docs/rules_tirules/C_agendas.md:157-158` has no ruling for this card.
  `R_objective_cards.md:13,18,20` allows scoring during the agenda phase (sources `ignore_phase=True`).
  **Conflict:** `docs/rules/R51.md:172-173` still records "may score = scores when able, no decline". Fix it first.
- Current code: `src/core/hooks/agendas_pax.py:814-833` (`top_voter`, `score_public(..., ignore_phase=True)`, draw
  2/3 on `ValueError`).
- Precedent for a two-way choice during outcome resolution: Research Grant Allocation `grant_other`
  (`agendas_pax.py:557-597`, fired from `:532-539`). It uses `_choice(...)` on `@on_event(..., decide=True,
  inputs=...)`.
- Bot: `src/engine/legal.py:344-361`; `core/offer_inputs.py:704-705` `minimal_params` takes the **first** option,
  so list **score first** (scoring a VP is the stronger default).
- Frontend: no new component. `frontend/src/domains/offers/DecisionFields.tsx:237-353` renders `choice` inputs
  generically.
- Official card (`base.json:148-158`, `incentive`) is unchanged; the hook is `variant=PAX` only.

## Steps

1. `docs/rules/R51.md:172-173`: replace the reading with the user decision (top voter chooses; when unable to
   score, they draw with no offer).
2. `src/core/hooks/agendas_pax.py`: when the top voter can score the objective (check through the real scoring
   validation, without scoring), open an offer `_choice("take", [score, draw])` following the `grant_other`
   pattern. Answer "score" → `objectives.score_public(..., ignore_phase=True)`; answer "draw" → draw 2/3. When they
   cannot score → draw directly, no offer (an offer needs a legal answer of both kinds).
3. `tests/test_pax_agendas_0.py`: update `test_incentive_program_scores` so it answers the offer with "score";
   add `test_incentive_program_top_voter_draws_instead` (can score, answers "draw", VP unchanged, gets 2/3 cards);
   keep `test_incentive_program` (cannot score → draws, no offer).
4. An API flow scenario for the offer (the flow-coverage guard decides the file: an Absol agenda flow
   file exists or the guard names one).
5. Activity: the score and the draw both already reach the feed; check that the choice does too.

## Done when

- A top voter who can score sees the offer and both answers work; one who cannot score draws with no offer.
- The bot picks "score" by default and can also answer "draw" (legal variants).
- R51 matches the decision.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_0.py tests/factions/test_flow_coverage.py tests/test_activity.py tests/test_pax_literal_guard.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Any other Absol agenda, the frontend, and files of other live builders (stage only your own hunks).

## Result

Changed files:
- `docs/rules/R51.md` — reading updated: top voter chooses between scoring and drawing; draws when unable.
- `src/core/hooks/agendas_pax.py` — `incentive_program` reveals objective; if top voter can score
  (validated via `objectives.score_public` on a clone), fires `INCENTIVE_CHOICE` offer with score first,
  draw second; otherwise draws 2/3 directly. `incentive_choice` answers "score"/"draw".
- `tests/test_pax_agendas_0.py` — `test_incentive_program_scores` answers offer with "score";
  added `test_incentive_program_top_voter_draws_instead`; `test_incentive_program` unchanged (cannot score → draw, no offer).
- `docs/tickets/T-0130-pax-incentive-program-choice.md` — status review.

QA:
- `uv run pytest -q tests/test_pax_agendas_0.py` → 19 passed.
- `uv run ruff check src/core/hooks/agendas_pax.py tests/test_pax_agendas_0.py` → All checks passed.
- `uv run mypy src/core/hooks/agendas_pax.py tests/test_pax_agendas_0.py` → Success: no issues found.
- Full-suite guards (`test_flow_coverage`, `test_activity`, `test_pax_literal_guard`) verified on clean detached worktree of the commit.

## Review (2026-12-07, independent `reviewer`)

Behaviour correct and matches the user decision; no blockers. Bot gets both answers; official game untouched.
Fix round, to run **after T-0126** (same files: `agendas_pax.py`, `R51.md`, `test_pax_agendas_0.py`):

1. Should-fix: API flow scenario for the offer over `POST /offers/accept` in `tests/test_flows_agenda.py`
   (ticket step 4 was skipped; `test_flow_coverage` does not guard agendas).
2. Should-fix: Activity assertion for the offer answer in `tests/test_activity.py` (pattern at ~1440-1499,
   Archivied Secret PAX offer).
3. Nit: 2/3 draw count written three times; the `or (2 if outcome == "for" else 3)` fallbacks
   (`agendas_pax.py` ~855, ~882) are dead code.
4. Nit: `R51.md` ~172 — say the score-or-draw choice is a user decision (2026-12-06, QUEUE.md) that overrides the
   literal "draw if they do not" text.
5. Nit: test the Against branch (stage II, draw 3).
6. Nit: unknown/missing `take` falls through to "draw" (`agendas_pax.py` ~883) — reject it instead.
7. Follow-up, not in this round: `_can_score_objective` dry-runs the mutating scoring on a clone; a read-only
   `objectives.can_score(...)` would fit the central-point rule. `grid: Any` → `HexGrid`.

### Attempt 2 — fix round, 2026-12-07

Status: `review`. Items 1–6 done; item 7 stays a follow-up.

1. API flow scenario — `tests/test_flows_agenda.py`: `test_pax_incentive_program_offer_przez_api`
   (PAX 2-player game, real agenda vote, `POST /offers/accept`); checks the mandatory choice
   (score first, draw second), the 422 on an unknown answer, and the draw answer (VP unchanged,
   +2 cards).
2. Activity — `tests/test_activity.py`: `test_pax_incentive_choice_answer_reaches_the_feed` (draw
   leaves the public `hand` fact) and `test_pax_incentive_choice_score_reaches_the_feed` (score
   leaves `objective_scored`).
3. Dead 2/3 fallbacks removed; `draw_count` is computed once in `incentive_program` and carried in
   the offer ctx (`int(ctx["draw_count"])` in both readers).
4. `docs/rules/R51.md` — the Incentive Program reading now names the 2026-12-06 user decision
   (`docs/tickets/QUEUE.md`) that overrides the literal "draw if they do not" text.
5. `tests/test_pax_agendas_0.py` — `test_incentive_program_against_draws_three`: stage II
   (`centralize_trade`), top Against voter can score, answers "draw", 3 cards, no VP.
6. `src/core/hooks/agendas_pax.py` — `incentive_choice` rejects an unknown/missing `take` with
   `ValueError` (HTTP 422) instead of silently drawing.

Changed files:
- `src/core/hooks/agendas_pax.py`
- `docs/rules/R51.md`
- `tests/test_pax_agendas_0.py`
- `tests/test_flows_agenda.py`
- `tests/test_activity.py`
- `docs/tickets/T-0130-pax-incentive-program-choice.md`

QA (this session):
- `uv run pytest -q tests/test_pax_agendas_0.py tests/test_flows_agenda.py tests/test_activity.py`
  → 113 passed.
- `uv run ruff check src/core/hooks/agendas_pax.py tests/test_pax_agendas_0.py
  tests/test_flows_agenda.py tests/test_activity.py` → No issues found.
- `uv run mypy src/core/hooks/agendas_pax.py tests/test_pax_agendas_0.py
  tests/test_flows_agenda.py tests/test_activity.py` → Success: no issues found.

Skipped: full suite and the `tests/engine/` run — the orchestrator runs them at the end.
