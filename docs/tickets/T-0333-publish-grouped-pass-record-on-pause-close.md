---
id: T-0333
title: Publish a grouped pass record to the Activity feed when a reaction pause closes
status: done
owner: builder
scope: mixed
created: 2026-12-11
---

## Goal

When a reaction pause closes, the public Activity feed gains one grouped entry naming the players
who passed in that window (plays already appear individually), so everyone can see afterwards who
did what. During the open window nothing about other players' answers is shown, and a pass is
never labelled as automatic or manual.

## Context

- User decisions 2026-12-11 (recorded in `docs/tickets/QUEUE.md`): hybrid pass visibility —
  private during the window, public after it closes; the no-hand-leak rule. The feed entry must
  say only who passed: labelling auto-pass (no playable card / preference) would leak hand
  information.
- Depends on T-0332 (quick closing everywhere, bluff-timed closes) so the emission point is the
  settled close, including the quick-settle path.
- Today passes are invisible: the pass list is redacted per viewer
  (`src/core/visibility.py:159-173`), a reaction-pause pass has no Activity fact, and the waiting
  text deliberately shows neither who passed nor who is still to act
  (`frontend/src/domains/game-shell/components/.../reactionWindowParts.tsx:11-16`).
- Existing Activity plumbing to reuse: backend facts `reactions.wait` / `reactions.window` /
  `reactions.quick` (`src/core/activity.py:332-337`) and rendered kinds in
  `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx:102,108-110` and
  `:313-350`; a played action card already renders at `:972-986` (backend `activity.py:65`).
  `tests/test_activity.py` is append-only.
- Close/settle paths (single emission point wanted): `src/core/reaction_pause.py` `sync`
  (`:184-240`, incl. `quick_settle` `:238-239`), `pass_pause` (`:262-280`), `release`
  (`:297-312`); expiry and bluff timing in `src/core/reaction_window.py` (`:107-113`, `:266-321`).
- Guards: `tests/test_activity.py` (every visible effect reaches the feed), `test_tickets.py`.

## Steps

1. `src/core/activity.py` — add one grouped fact kind (e.g. `reactions.passed`) carrying the
   pause label and the passer player ids; append-only, follow the existing reactions facts.
2. `src/core/reaction_pause.py` / `src/core/reaction_window.py` — emit exactly one such fact at
   settled close (manual close, expiry, or quick settle at its `closes_after`), listing everyone
   who passed however their pass arose; players who played a card are not listed (their play
   entry already exists). No emission while the window is open.
3. `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` — render the
   grouped fact ("<names> passed" with the window label), reusing the existing reactions
   rendering; names via the same player-label helper as neighbouring entries.
4. Tests: `tests/test_activity.py` (append: grouped pass fact at close, none before close, no
   auto/manual distinction, players who played excluded) and the existing
   `describeActivity.publicActions.test.tsx` (grouped rendering).

## Done when

- After a pause closes, Activity shows one grouped "who passed" entry; before the close it shows
  nothing about passes.
- The entry never distinguishes engine-auto-pass, preference-skip or manual pass, and never
  appears for a player who played a card in that window.
- Test: step-4 cases pass; `tests/test_activity.py` and the ActivityPanel vitest folder stay
  green.

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_reaction_pause.py tests/test_tickets.py
uv run ruff check src/core/activity.py src/core/reaction_pause.py src/core/reaction_window.py
uv run mypy src/core/activity.py src/core/reaction_pause.py src/core/reaction_window.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Live pass visibility inside an open window (forbidden by the hybrid decision) and the waiting
  banner copy (T-0334).
- Per-pass individual entries (grouped only, to avoid feed spam in bot games).
- Changing who is eligible for a pause, bluff scheduling, or resolution order (T-0316).

## Result

- `src/core/reaction_window.py`: new `record_pause_passed(state, *, label, passed, eligible)`
  appends one sequenced trace entry (`reactions_passed`, pause label, passer ids) to the
  existing `ability_notes` feed trace (the T-0268 lapsed-note precedent; rides the same
  `ability_note_seq` watermark, public only from the close on). Empty passer list records
  nothing. `settle_quick` records at its close site.
- Exactly-once emission point: the trace is recorded at the five sites that set
  `reaction_pause = None` — `reaction_pause.sync` (window passed, and open+quick-settle in
  the same sync), `pass_pause` (manual quick close), `release` (expiry, including the
  bluff `closes_after` moment, which `expired()` already folds into the deadline), and
  `reaction_window.settle_quick` (settings/card-hold path). Each site is guarded by a live
  pause, the pause object is discarded right after, and `derive_activity` reads the trace
  only for `seq > before.ability_note_seq`, so the closing commit yields the grouped fact
  exactly once and later commits yield none. With bluff quick windows, `quick_settle` at
  pass time only stamps `closes_after` (window still open, no trace); the record lands at
  the `release` at `closes_after`. Nothing is recorded while the window is open.
- Exclusions / no hand leak: passers come solely from `pause.passed` intersected with
  `eligible` — engine auto-pass, declared skip and manual pass are one undifferentiated
  list (no marker field at all). A player who answered by playing a card is not in
  `passed`, and `derive_activity` additionally drops any passer who has an `action_card`
  fact in the closing commit itself.
- `src/core/activity.py`: the trace becomes one `reactions_passed` fact per passer
  (`detail` = pause label). In `derive_activity` the facts ride the closing commit: their
  own `turn`/`reactions.passed` entry (subject = pause label) when the commit label parses
  to nothing else, otherwise fact lines under that entry (e.g. the agenda reveal that
  opened the pause). Combat-named entries keep precedence.
- `frontend/.../describeActivity.tsx`: `reactions.passed` glyph + headline and a
  `reactions_passed` fact case, both rendering one grouped "<names> passed · <label>" line
  via the shared `reactionsPassedLine` helper (names through the existing `name()` /
  `PlayerTag` helper); later facts of the same label are suppressed, other labels in the
  same commit still render their own grouped line.
- Tests appended: `tests/test_activity.py` (grouped-only-at-close + no auto/manual split +
  exactly-once watermark; played-card exclusion; bluff `closes_after` timing and
  `settle_quick`; sync open+quick-close in one commit) and
  `describeActivity.publicActions.test.tsx` (dedicated grouped headline; grouped line
  riding another entry, single line).

### Anti-vacuity

- Backend: with `record_pause_passed` temporarily disabled (early return),
  `uv run pytest -q tests/test_activity.py -k reactions_passed` failed all 4 new tests
  (e.g. `assert set() == {'p1', 'p3'}` in the sync test); restored, all 4 pass.
- Frontend: with the `reactions_passed` rendering temporarily disabled,
  `npx vitest --run .../describeActivity.publicActions.test.tsx` failed both new tests
  (2 failed, 12 passed); restored, green.

### QA

- `uv run pytest -q tests/test_activity.py tests/test_reaction_pause.py tests/test_tickets.py`
  — 165 passed.
- `uv run ruff check src/core/activity.py src/core/reaction_pause.py src/core/reaction_window.py`
  — no issues. `uv run mypy` on the same files — no issues.
- `npx tsc --noEmit -p tsconfig.app.json` — clean. `npx eslint .../ActivityPanel` — clean.
  `npx vitest --run .../ActivityPanel` — 28 files, 92 tests passed.
- Extra neighbour check (not in the ticket QA): `tests/test_reaction_window.py` +
  `tests/test_reaction_prefs.py` — 37 passed.
- Skipped: none of the ticket QA. Open questions: none.

### Attempt 2

Reviewer blocker: played-card exclusion was scoped to the closing commit only (a
pass-then-play across commits still listed the player). Fix, criteria-bound:

- **Central mechanism (window-scoped played-set, not pruning `pause.passed`).**
  `ReactionPause` gains `played: list[str]` (`src/core/game_state.py` — one field,
  default-empty for old saves): eligible players who played a card while THIS pause was
  open. It lives and dies with the pause object, so plays in earlier windows cannot
  affect a later close, and it is redacted like `passed` while open
  (`src/core/visibility.py`, pause only — `HeldPlay` has no such field).
  `reaction_window.note_pause_played(state, player_id)` is the single marking helper;
  `record_pause_passed(..., played=...)` excludes marked players from the grouped list
  regardless of pass/play order. Pruning `pause.passed` instead was rejected: `passed`
  also drives `all_passed`/quick-close timing, the duplicate-pass gate and AFK-strike
  silence, so pruning would change bluff/order semantics; the separate set changes none
  of them (eligibility, bluff scheduling and resolution order untouched).
- **Play entry points marked (minimal scope extension, all successful returns):**
  `src/core/action_cards.py` — `play_action_card` marks its result state at every return
  (reaction executed, held, sabotage-counter, action held/executed);
  `src/core/promissory_play.py` — `play` marks before its single return (local import,
  this module is imported by the window stack). Deliberate hand-card plays only;
  passive/component auto-uses are not "playing a card" and are not marked. The
  same-commit `action_card` filter in `activity.derive_activity` is kept as a belt.
- All five close sites now pass `played=pause.played` into `record_pause_passed`;
  exactly-once and no-leak-while-open reasoning from attempt 1 unchanged.
- Test replaced: the fabricated same-commit discard mutation is gone.
  `test_reactions_passed_excludes_a_player_who_played_a_card` now exercises the real
  path on the agenda pause — commit 1 `pass_pause(p1)`, commit 2
  `action_cards.play_action_card(lead_rider)` while the window is open (asserts the
  rider really left the hand, `pause.played == ["p1"]`, still open after settle-sync),
  expiry release — grouped fact lists only the auto-passed p3; plus the play-then-pass
  ordering on a fresh pause.
- Anti-vacuity (attempt 2): disabling `note_pause_played` failed the new test at
  `pause.played == ["p1"]` (player listed with `played=[]`); restored green. Frontend:
  forcing a leading comma in `reactionsPassedLine` failed the new single-passer test;
  restored green.
- Cheap nits: (a) `reactionsPassedLine` moved above `battleName`'s doc comment in
  `describeActivity.tsx`; (b) single-passer rendering test added (one name, no comma);
  (c) `ability_notes` cap duplication left as-is with a comment in `record_pause_passed`
  (mirrors `ability_notes._KEEP`; importing the private constant was not worth the
  coupling); (d) `docs/rules/R54.md` §54.11 "Passes are private" now appends the
  post-close grouped-publication sentence (hybrid decision 2026-12-11).
- QA (targeted only, as instructed): `uv run pytest -q tests/test_activity.py
  tests/test_reaction_pause.py tests/test_tickets.py` — 165 passed; ruff + mypy on the
  three core files — clean; frontend tsc — clean, eslint ActivityPanel — clean,
  vitest ActivityPanel — 28 files / 93 tests passed. No full suite, no fuzz.
- Files beyond attempt-1 scope, for the reviewer: `src/core/game_state.py` (pause
  `played` field), `src/core/action_cards.py` + `src/core/promissory_play.py` (play
  marking), `src/core/visibility.py` (`played` redaction), `docs/rules/R54.md` (nit d).

### Attempt 3

Reviewer blocker: the published list kept `pause.passed` order, which encodes how each
pass arose (auto-passers written at open, manual passes appended) — an observer could
infer a playable reaction from position alone. Fix:

- `record_pause_passed` (`src/core/reaction_window.py`) now publishes passers in the
  pause's `eligible` order — the public seating order the eligible list was built from —
  by filtering `eligible` through the passed-minus-played set, instead of iterating
  `passed`. For any mixture (all-auto, all-manual in any timing order, mixed) the
  published order is identical given the same passer set. Played-exclusion,
  exactly-once (same five close sites / seq watermark) and no-marker properties
  unchanged.
- Regression test `test_reactions_passed_published_in_seating_not_pass_order` (appended
  to `tests/test_activity.py`): real agenda pause, seating [p1, p3], p3 auto-passed at
  open, p1 manual later (internal `passed == ["p3", "p1"]`) → published `["p1", "p3"]`;
  plus all-manual passes in reverse seating order → published seating order.
  Anti-vacuity: with the sort temporarily removed the test failed with
  `assert ['p3', 'p1'] == ['p1', 'p3']`; restored green.
- Nits done: (a) visibility redaction assertion added to
  `test_projekcja_zostawia_tylko_wlasny_pas_i_liczbe_prosb` in
  `tests/test_reaction_window.py` (other player's id dropped from projected `played`,
  own kept); (b) mark timing hardened in `src/core/action_cards.py` — in all three held
  branches `note_pause_played(new_state, ...)` now runs BEFORE
  `card_hold.begin`/`begin_counter` (which clone the state and may `settle_quick`-close
  the pause internally, recording before the old after-the-fact mark could land). Safe
  against failed plays: the probe validation already passed at that point, and if
  `begin*` raises the whole cloned `new_state` is discarded (zero changes to the input
  state); the after-return marks remain as harmless idempotent duplicates;
  (c) `docs/rules/R54.md` §54.11 sentence now says the record rides the closing commit's
  entry when that commit has one, names seating order, and publishes nothing for a
  zero-passer window.
- Not done (per reviewer): faction-component marking, `_KEEP` dedup, held-play branch
  test.
- QA (targeted only): `uv run pytest -q tests/test_activity.py
  tests/test_reaction_pause.py tests/test_tickets.py tests/test_reaction_window.py` —
  180 passed; ruff on the seven listed core files — clean; mypy on the same — clean;
  frontend tsc — clean, eslint ActivityPanel — clean, vitest ActivityPanel — 28 files /
  93 tests passed.
