---
id: T-0422
title: A player who cannot pay a strategy-card secondary is not asked; Activity says why
status: open
owner: builder
scope: mixed
created: 2026-12-12
---

## Goal

When a strategy card's secondary reaches a player who has no way to pay its command token, the game does not
open a Follow/Pass prompt for them. It moves to the next player and the Activity feed shows
"<player> cannot use the secondary of <card>: no command token in the strategy pool". Everyone else, and every
case listed as "never skipped", plays exactly as today.

## Context

- Rule and full scope: `docs/rules/R30.md` subsection added by T-0420 (user decision 2026-12-12). It lists what
  is checked (token side only, public information), what is never skipped (Leadership, Trade-chosen, Strategize,
  Perfect Synthesis, Galactic Crisis Pact, any resource shortfall) and the Acquiescence Ω privacy rule.
  Implement exactly that list; do not invent extra cases.
- Queue: `src/core/strategic_action.py:226` (`build_response_queue`, `src/core/timing.py:20-64`), window opened
  `:226-250`, `resolve_secondary` `:723-727,771-772`, `_advance_window` `:791-817`.
- Hook point: `_auto_resolve_free(state, ctx)` `:329-365` loops while the current responder is free and already
  handles the queued "Don't follow" branch `:345-358` - add the skip there (same loop, same record-and-advance
  shape), so the check runs when the queue reaches each respondent.
- Payability: `_can_pay_secondary` `:629-643` already consults `secondary_without_token` (`:90-103`, PERMIT
  hook `rules_hooks.POINT_STRATEGY_SECONDARY_FREE` `src/core/rules_hooks.py:166`), Perfect Synthesis key,
  `command_tokens.can_spend_strategy_token` (`src/core/command_tokens.py:558-577`, Scepter) and
  `command_tokens.secondary_token_alternatives` (`:509-519`, Jae Mir Kan). Do NOT use it as-is if it includes
  resource checks - the skip is token-only. `secondary_pass_forbidden` `:662-682` marks windows that must never
  be skipped (Trade-chosen, Strategize).
- Acquiescence Ω (`src/core/hooks/factions/winnu.py:901`, `grant_no_cost` `strategic_action.py:136-154`):
  while the active player is Winnu and the note is not in Winnu's own hand/play area, skip no token-less
  non-Winnu respondent. Read note location from state; the decision must not depend on which player holds it.
- Activity: today only the API route writes `strategy:secondary:{pid}:{exec|pass}`
  (`src/api/routers/strategy.py:194-197`), parsed in `src/core/activity.py:373-374`. Add a core-side record for
  the skip with a new detail (e.g. `cannot_pay:no_strategy_token`), and a sub-branch in
  `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx:774-786`. Guard:
  `tests/test_activity.py` (every visible effect reaches Activity).
- Bots: `src/engine/legal.py:357-381,401-418` already strip unpayable follows; after the change the engine simply
  never gets the window for a skipped player. `tests/engine/test_legal_windows.py` must stay green.
- Wait reasons (`src/core/actor.py:391-392`) need no change: a skipped player is never the responder.

## Steps

1. `src/core/strategic_action.py` - in `_auto_resolve_free`, before prompting the current responder: if the
   window is not excluded (R30 list) and the responder has no token source by public information (Acquiescence
   rule included), record the skip and `_advance_window`. One helper `_token_unpayable(state, ctx, pid) -> str | None`
   returning the reason code.
2. `src/core/activity.py` - map the skip record to kind `strategy`, action `strategy.secondary`, detail
   `cannot_pay:<reason>`.
3. `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` - render
   "<player> cannot use the secondary of <card>: no command token in the strategy pool"; add the case to the
   existing describeActivity test file next to the `strategy.secondary` cases.
4. Tests in `tests/test_strategic_action.py` (or the secondary-queue file `tests/test_secondary_queue.py` for the
   queued case): token-less player skipped and next player prompted; Leadership token-less player still asked;
   Trade-chosen token-less still resolves free; Scepter holder with empty pool asked; Mahact with ready Jae Mir Kan
   and an active-player board token asked; Winnu Acquiescence Ω out of Winnu's hands -> nobody skipped;
   queued Follow from a token-less player skipped with the note; Technology player with a token but <4 resources
   still asked.
5. `tests/test_activity.py` - the skip appears in Activity with the reason.

## Done when

- A token-less respondent (outside the excluded cases) is never shown the secondary window; the Activity line
  appears in seat order where they would have answered.
- Every excluded case in R30 still prompts (tests above).
- Guards green: `tests/test_activity.py`, `tests/test_actor_guard.py`, `tests/engine/test_legal_windows.py`,
  `tests/factions/test_flow_coverage.py`.

## QA

```bash
uv run pytest -q tests/test_strategic_action.py tests/test_secondary_queue.py tests/test_activity.py
uv run pytest -q -n auto --dist worksteal tests/factions -k "winnu or mahact or naalu or hacan or trade or secondary"
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src/core/strategic_action.py src/core/activity.py tests
uv run mypy src/core/strategic_action.py src/core/activity.py
cd frontend; npx tsc --noEmit -p tsconfig.app.json; npx vitest --run src/domains/game-shell/components/ActivityPanel
```

Use the real names of the strategic-action test files (`ls tests | Select-String strategic`) if they differ.

## Out of scope

- Resource-based skips, Leadership influence hints, Crisis Pact conflict, transactions during the window,
  `SecondaryDecisionModal.tsx` (it simply never opens for a skipped player).
