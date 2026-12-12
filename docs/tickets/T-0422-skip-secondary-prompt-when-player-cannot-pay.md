---
id: T-0422
title: A player who cannot pay a strategy-card secondary is not asked; Activity says why
status: done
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

## Result

Implemented RULES.md 30.1a exactly: the check runs when the queue reaches each respondent
(`_auto_resolve_free` loop, plus the hero-window open in `begin_hero_primary` and the
post-production advance in `after_standalone_production`, via `_skip_unpayable_at_head`),
token side only from public information (`_can_pay_secondary`: no-cost grants/PERMIT
hooks, Scepter, Jae Mir Kan, Perfect Synthesis fallback). Never skipped: no-token cards
(Leadership), Trade-chosen free players, Strategize (`must_resolve`), Perfect Synthesis
windows, Galactic Crisis Pact window, resource shortfalls. Acquiescence Ω privacy is
delegated to the existing `acquiescence_window` provider in
`hooks/factions/winnu.py` (no faction comparison in `strategic_action.py`, no dependence
on which player holds the note). Mathis Mathinus hero windows keep asking their chosen
players (not a strategic action; `F_winnu/mathis-mathinus-imperial-seal/1,1.1` rulings
tests stay green unmodified). A queued "Follow" from an unpayable player is skipped with
the note; a queued "Don't follow" keeps its current behaviour and gets no note.

Activity: `strategic_action._record_secondary_skip` appends an `ability_notes` entry
(`secondary_skipped`); `core/activity.py` maps it to a `secondary_skipped` fact and,
when the commit label names nothing of its own, to kind `strategy`, action
`strategy.secondary`, detail `cannot_pay:no_strategy_token`. Under the previous
respondent's commit the skips ride as facts in seat order. Frontend renders
"<player> cannot use the secondary of <card>: no command token in the strategy pool"
in both the headline sub-branch and the fact case (first-skip dedupe).

Changed files:
- `src/core/strategic_action.py` (`_token_unpayable`, `_record_secondary_skip`,
  `_acquiescence_maybe`, `_skip_unpayable_at_head`; loop integration)
- `src/core/activity.py` (skip fact + `strategy.secondary` entry mapping)
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.strategyCards.test.tsx`
- `tests/test_strategic_action.py`, `tests/test_secondary_queue.py`, `tests/test_activity.py`
- this ticket

QA (real output):
- `uv run pytest -q tests/test_strategic_action.py tests/test_secondary_queue.py tests/test_activity.py` — 176 passed.
- `uv run pytest -q tests/test_strategic_action_api.py tests/test_strategic_action_steps.py tests/test_strategy_*.py tests/engine/test_legal_windows.py tests/test_actor_guard.py tests/factions/test_flow_coverage.py` — 493 passed (first run); re-run subset after the hero exemption — 410 passed.
- `uv run pytest -q -n auto --dist worksteal tests/factions -k "winnu or mahact or naalu or hacan or trade or secondary"` — 257 passed, 1 failed: `test_auto_factories_statki_nie_musza_zostac_by_dostac_zeton` (fleet pool). Verified pre-existing: the same test fails identically on a clean HEAD worktree (3c0e0d19) without this change.
- `uv run ruff check` on changed py files — clean. `uv run mypy src/core/strategic_action.py src/core/activity.py` — clean.
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` — no errors; `npx eslint` on the two changed files — clean; `npx vitest --run src/domains/game-shell/components/ActivityPanel` — 30 files / 123 tests passed.

Skipped: full suite (not run; targeted sets above cover the ticket QA plus ticket guards).

### Anti-vacuity

Temporarily inserted `return None  # ANTI-VACUITY TEMP: skip disabled` at the top of
`_token_unpayable` (edit tool), then ran the three core new tests; all failed, e.g.
`test_tokenless_respondent_is_skipped_and_next_player_is_asked` and
`test_winnu_acquiescence_in_winnus_own_hand_lets_the_skip_proceed` with
`AssertionError: assert 'p2' == 'p3'` (the tokenless player was prompted again), plus
`test_queued_follow_from_a_tokenless_player_is_skipped_with_the_note` (same assertion at
`tests/test_secondary_queue.py:178`). Restored the line; the same three tests and the
full targeted set pass (176 passed).

Open questions: none. Note for the orchestrator: the one red in the ticket's factions
subset (`test_rulings_hacan.py` autofactories) is pre-existing on HEAD, see QA above.

### Attempt 2

Reviewer CHANGES_REQUESTED rework (feature otherwise correct); status stays `review`.

1. SHOULD_FIX (queued "Don't follow" on the post-production path): `_skip_unpayable_at_head`
   now applies a queued "Don't follow" as a plain pass - popped and advanced, NO
   cannot-pay note - unless the respondent is free or must-resolve (passing forbidden,
   left to answer normally), mirroring `_auto_resolve_free`. A queued "Follow" is still
   consumed by the cannot-pay skip. New tests in `tests/test_secondary_queue.py`:
   `test_queued_dont_follow_after_production_is_a_plain_pass_not_a_skip` and
   `test_queued_follow_after_production_is_skipped_with_the_note` (Warfare-style
   await-production window via `after_standalone_production`).
2. NIT (hero window write): `begin_hero_primary` reverted from
   `state.adopt(_skip_unpayable_at_head(opened))` to the single-writer
   `timing.set_pending_window(state, opened.pending_window)` (the adopt was a no-op:
   hero windows never skip). The Attempt-1 Result sentence about skipping at the hero
   open is superseded by this.
3. NIT (note bookkeeping reuse): `ability_notes.note` gained an optional `extra` mapping
   param (same seq/cap bookkeeping); `_record_secondary_skip` now calls it instead of
   hand-building the entry. Changed file: `src/core/ability_notes.py`.
4. NIT (registry binding leak): `tests/test_strategic_action.py` gained an autouse
   fixture `_restore_bound_registry` snapshotting `rules_hooks.bound_registry()` and
   restoring it after every test in the file.

QA (attempt 2):
- `uv run pytest -q tests/test_strategic_action.py tests/test_secondary_queue.py tests/test_activity.py tests/test_strategy_leadership.py tests/test_strategy_diplomacy_politics_imperial.py tests/test_strategy_construction_warfare.py tests/test_strategy_phase.py` — 264 passed.
- `uv run ruff check` on changed py files — clean; `uv run mypy src/core/strategic_action.py src/core/activity.py src/core/ability_notes.py` — clean.
- Frontend unchanged in attempt 2 (tsc/eslint/vitest from attempt 1 still apply).
- The hacan auto_factories failure under xdist remains pre-existing (T-0381), ignored per reviewer.

Anti-vacuity (attempt 2): temporarily disabled the queued-pass branch in
`_skip_unpayable_at_head` (`if False and ... # ANTI-VACUITY TEMP`, edit tool only) and ran
the two new production-path tests: the don't-follow test FAILED with
`AssertionError: assert [{'seq': '1', ...}] == []` at `tests/test_secondary_queue.py:231` —
the queued pass was misreported as `cannot_pay:no_strategy_token`, exactly the reviewer's
bug; the follow test still passed. Restored the branch; both tests green again in the
264-pass run above.

- QA follow-up: mypy including the test files flagged `**dict[str, bool]` kwargs in
  `test_strategize_and_perfect_synthesis_windows_are_never_skipped`; replaced with
  explicit typed keyword calls (no `type: ignore`). The exact mypy command over all six
  changed files is now clean, and `tests/test_strategic_action.py` passes (25 passed).
