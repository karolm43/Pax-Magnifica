---
id: T-0338
title: Bluff-hash timing for every engine auto-pass (bot answers, mid-window toggles, counter cancel)
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

Every engine-generated pass in a timed reaction window — including autonomous bots answering
during Sabotage holds and windows whose quick/bluff settings the host toggles mid-window — lands
at the deterministic bluff moment derived from the secret seed, window key and player, so the
window never visibly closes at 0 s in a way that reveals an empty hand. Manual passes keep
closing at once: a player's own click is their own reveal.

## Context

- User decision 2026-12-11: put the deterministic hash ("that deterministic hash everywhere it
  is needed"). No-leak rule in `docs/tickets/QUEUE.md`.
- Mechanism (done, do not re-derive): `bluff_offset` `src/core/reaction_window.py:271-283`
  (sha256 of `rng_seed|key|player_id`, 25%–100% of jitter, capped by window seconds), gated by
  `bluffing()` = quick AND jitter > 0 (`:266-268`), `schedule_auto_passes` (`:294-321`).
  Covered today: pause open (`reaction_pause.py:230,234`) and Sabotage hold open
  (`card_hold.py:175,179`, key at `:183-185`).
- Depends on T-0332 (quick + jitter become engine defaults, so `bluffing()` is normally true;
  an explicit host jitter=0 remains a conscious opt-out and keeps instant-close semantics).
- Gaps found by audit (2026-12-11):
  - Autonomous bot passes: `reaction_pause.pass_pause` (`src/core/reaction_pause.py:262-280`,
    bot legal move from `src/engine/legal_social.py:65-70`) and `card_hold.pass_hold`
    (`src/core/card_hold.py:339-350`) append to `passed` with no `auto_pass_at`, so quick settle
    closes instantly (`reaction_window.py:317-319` returns True at max 0.0).
  - Host toggles mid-window: `src/api/routers/reaction_settings.py` `post_quick`/`post_jitter`
    (`:86,102`) re-run `settle_quick` (`reaction_window.py:336-353`) with no scheduling for
    passes the engine already recorded.
  - Counter cancel: `card_hold.cancel_by_component` (`src/core/card_hold.py:250-258`) restores
    `held.passed` but keeps stale `auto_pass_at` values from the pre-counter key.
- Existing tests to extend: `tests/test_reaction_bluff.py:39` determinism/min-fraction, `:54`
  closes_after, `:79` redaction; `tests/test_reaction_pacing.py:312-320` manual last pass closes
  at once (must stay true). Parity guards: `tests/engine/test_parity_social.py:140`,
  `tests/engine/test_parity_rare.py:185`.

## Steps

1. `src/core/reaction_pause.py` — in `pass_pause`, when the passer is an autonomous bot seat
   (`bot_seat.autonomous`) and `bluffing(state)`, set the clone's
   `auto_pass_at[player_id] = bluff_offset(state, pause.key, player_id)` before `quick_settle`.
   Mirror in `src/core/card_hold.py` `pass_hold` with `hold_key(held)`.
2. `src/api/routers/reaction_settings.py` — in `post_quick`/`post_jitter`, before `settle_quick`,
   re-run `schedule_auto_passes` for passes the engine already recorded in any open pause/hold
   (same window keys), so enabling quick mid-window cannot close at 0.0.
3. `src/core/card_hold.py` — in `cancel_by_component`, re-schedule the restored `held.passed`
   under the new hold key (or clear stale `auto_pass_at` entries for that hold) so no stale
   moment survives.
4. Tests: `tests/test_reaction_bluff.py` (autonomous-bot pass lands at `auto_pass_at`, close
   never at 0.0, still redacted from other viewers); `tests/test_reaction_pacing.py` (bot
   `held_pass` with jitter; manual pass still closes immediately).

## Done when

- With bluffing on, no engine auto-pass path (open, bot answer, host toggle, counter cancel)
  can close a window at 0.0; every such close lands at its deterministic bluff moment.
- Manual passes and the user's own settings clicks (`pass_open_windows`, `set_auto_pass`) keep
  their instant semantics; redaction of `auto_pass_at`/`closes_after` unchanged.
- Test: step-4 cases pass; `tests/engine/test_legal_windows.py` and the parity guards stay green.

## QA

```bash
uv run pytest -q tests/test_reaction_bluff.py tests/test_reaction_pacing.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src/core/reaction_pause.py src/core/card_hold.py src/core/reaction_window.py src/api/routers/reaction_settings.py tests/test_reaction_bluff.py tests/test_reaction_pacing.py
uv run mypy src/core/reaction_pause.py src/core/card_hold.py src/core/reaction_window.py src/api/routers/reaction_settings.py
```

## Out of scope

- Manual pass timing, user settings clicks, and bot move-delay configuration.
- Secondary-queue declines, turn-end window, agenda abstain/votes, epilogue votes (timing there
  is public or sequential — audit listed them as not needed).
- Defaults for quick/jitter (T-0332) and any new window types or timers.

## Result

Status: review. All three gaps now land at the deterministic bluff moment
(`bluff_offset`: secret seed + window key + player, capped by window seconds);
manual passes keep instant semantics and redaction is unchanged.

Changed files:

- `src/core/reaction_pause.py` — `pass_pause`: an autonomous bot seat
  (`bot_seat.autonomous`) with bluffing on is scheduled via
  `schedule_auto_passes(..., pause.key)` on the clone BEFORE `answer_pause`'s
  quick settle. A person's manual pass schedules nothing.
- `src/core/card_hold.py` — `pass_hold`: mirror with `hold_key(held)`;
  `cancel_by_component` (counter branch): clears `auto_pass_at`/`closes_after`
  (stale counter-window moments) and re-schedules the restored `held.passed`
  under the new hold key; `begin_counter`: also clears the pre-counter schedule
  and `closes_after` when the counter window opens (new key via reset
  `opened_at`), so the counter's own settle never reads a stale moment.
- `src/api/routers/reaction_settings.py` — new `_schedule_recorded_passes`:
  `post_quick`/`post_jitter` re-run `schedule_auto_passes` for the recorded
  passes of any open pause (same `pause.key`) / hold (`hold_key`) BEFORE
  `settle_quick`. No-op while bluffing is off (quick disabled, or the conscious
  jitter=0 opt-out), preserving instant-close semantics there.
- `tests/test_reaction_bluff.py` — autonomous-bot pause pass in both hands
  (playable `lead_rider` answered via `pass_pause` vs non-playable `salvage`
  auto-passed at open: identical `closes_after`), redaction for the bot case,
  human manual-pass contrast, and API mid-window toggles (enable quick with a
  decider pending; raise jitter 0 -> 8; enable quick with everyone already
  passed - never closes at 0.0).
- `tests/test_reaction_pacing.py` — autonomous-bot `held_pass` in both hands
  (playable Sabotage vs none: identical `closes_after`), human manual held-pass
  contrast (resolves at once), counter-cancel re-scheduling with no stale
  moment surviving, and mid-hold quick-enable via the API.
- This ticket (`## Result`, status review).

QA (real output, this session):

- `uv run pytest -q tests/test_reaction_bluff.py tests/test_reaction_pacing.py
  tests/test_reaction_pause.py tests/test_card_hold.py tests/test_tickets.py`
  -> 133 passed (run again combined with legal windows: 179 passed).
- `uv run pytest -q tests/engine/test_legal_windows.py` -> 46 passed.
- `uv run ruff check <ticket files>` -> No issues found.
- `uv run mypy <ticket files>` -> No issues found.
- Extra parity guards from Context:
  `uv run pytest -q tests/engine/test_parity_social.py tests/engine/test_parity_rare.py`
  -> 15 passed.
- Skipped: full suite (not in the ticket QA; change is scoped to the window
  paths above). No frontend checks (no frontend files touched).

### Anti-vacuity

Each production hunk was temporarily disabled by editing only my own file
(comment/`False and`), the new tests were run (failure captured), then the hunk
was restored and the tests run green again (133 passed above; no
stash/checkout/restore used).

- Step 1 (bot scheduling in `pass_pause`/`pass_hold` disabled): 3 failed -
  `test_autonomous_bot_pass_lands_at_bluff_moment_regardless_of_hand` (pause and
  hold variants),
  `test_autonomous_bot_bluff_schedule_is_redacted`; failing line e.g.
  `tests/test_reaction_pacing.py:361 assert answered.held_play is not None`
  (the hold resolved at 0.0 s without scheduling). Restored -> green.
- Step 2 (both `_schedule_recorded_passes` calls in `post_quick`/`post_jitter`
  disabled): 4 failed - the three bluff toggle tests and
  `test_enabling_quick_mid_hold_schedules_recorded_passes` (e.g.
  `tests/test_reaction_pacing.py:450 assert current.held_play is not None` -
  resolved at 0.0 s). Restored -> green.
- Step 3 (clear + re-schedule in `cancel_by_component` disabled):
  `test_counter_cancel_reschedules_restored_passes_without_stale_moments`
  failed with `assert {'p3': 0.5} == {'p3': 5.93}` (stale counter moment
  survived). Restored -> green.

Hand-independence is asserted directly: in both bot tests the playable-hand
and empty-hand scenarios produce the identical `closes_after` for the same
(seed, window key, player), and the human contrast in the same tests proves a
manual pass still closes/resolves at once.

Open questions: none.

### Attempt 2

Reviewer SHOULD_FIX addressed: the mid-window toggle and counter-cancel
re-scheduling now schedule only ENGINE auto-passes, by provenance - manual
passes get no bluff moment (RULES.md 54.13: only manual passes close at once).

- `src/api/routers/reaction_settings.py` - new `_engine_recorded_passes(state,
  registry, window, ...)`: engine set = already-scheduled `auto_pass_at` keys
  ∪ autonomous bot seats ∪ `reaction_window.auto_passers(...)` re-derived with
  the handler's `ctx.registry` (same category/involved as at open), intersected
  with recorded `passed`. `_schedule_recorded_passes(state, registry)` (called
  from `post_quick`/`post_jitter`) schedules only that set under the same window
  keys and drops any stale `auto_pass_at` entry for a manual passer before
  `settle_quick`, so an all-manual window closes at once on the toggle.
  Key detail found while testing: the re-derivation temporarily CLEARS
  `window.passed` - playability reports a card unplayable once its owner has
  answered ("You already answered this window"), so evaluating with recorded
  passes in place misclassifies every manual passer as "nothing playable".
- `src/core/card_hold.py` - `cancel_by_component` counter branch: same
  provenance for the restored passes. `cancel_by_component` has no registry
  parameter, so it re-derives with `rules_hooks.bound_registry()` (falling back
  to bot-seat provenance only when none is bound) and the restored hold's own
  involved list (`_involved(state, held.player_id, held.params, ...)`), again
  with `passed` temporarily cleared. Clear-then-schedule under the new hold key
  unchanged.
- Tests: `test_manual_only_window_closes_at_once_on_quick_toggle` and
  `test_mixed_manual_and_bot_window_schedules_only_the_bot_on_toggle`
  (`tests/test_reaction_bluff.py` - the mixed case yields
  `auto_pass_at == {"p1": <bot moment>}` only, `closes_after` = that moment);
  hold mirrors `test_manual_only_hold_resolves_at_once_on_quick_toggle`,
  `test_mixed_manual_and_bot_hold_schedules_only_the_bot_on_toggle`, and
  `test_counter_cancel_schedules_only_engine_restored_passes`
  (`tests/test_reaction_pacing.py`). NIT: `test_held_bluff_schedule_is_redacted`
  added next to the pause redaction test in `tests/test_reaction_bluff.py`.

QA (attempt 2, real output):

- `uv run pytest -q tests/test_reaction_bluff.py tests/test_reaction_pacing.py
  tests/test_reaction_pause.py tests/test_card_hold.py
  tests/engine/test_legal_windows.py` -> 179 passed.
- `uv run ruff check src/api/routers/reaction_settings.py src/core/card_hold.py
  src/core/reaction_pause.py tests/test_reaction_bluff.py
  tests/test_reaction_pacing.py` -> No issues found.
- `uv run mypy src/api/routers/reaction_settings.py src/core/card_hold.py
  src/core/reaction_pause.py` -> No issues found.

Anti-vacuity (attempt 2): the provenance filters were temporarily reverted to
attempt-1 schedule-all behaviour (router helper returned all `passed`;
`cancel_by_component` scheduled all restored passes) by editing only those
files, and the 5 new provenance tests ALL FAILED (manual-only windows stayed
open / gained moments, e.g. mixed hold `auto_pass_at` contained the manual
`{'p2': 4.0}` entry; counter test line 564). Restored -> 179 passed above.
No stash/checkout/restore used.

Status remains review. Not committed.
