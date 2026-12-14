---
id: T-0557
title: Engine apply_and_settle treats held_release like the HTTP route - never as player presence
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

A hold-play window release (the client's countdown probe) never counts as "I'm back" presence, whether it comes in
over HTTP or through the bot / fuzz engine path. Both paths give the same state, so the fuzz illegal-probe check no
longer reports `reaction_prefs.responded` flipping.

## Context

- Source: `docs/audit/2026-12-14/STALE_DUMPS.md` section R2 (dumps official/mixed seed 65, pax/mixed seed 16): round 1
  ACTION, start-of-turn reaction pause, `mismatch: held_release: fields differ ['players'] ::
  players.p1.private.reaction_prefs.responded: False != True`.
- HTTP: `src/api/app.py:359-375` records presence after a successful POST but excludes both
  `/reaction-pause/release` and `/action-card/held/release` (T-0485).
- Engine: `src/engine/actions.py:552-564` `apply_and_settle` excludes only `reaction_pause_release`, so a bot /
  probe `held_release` calls `reaction_prefs.with_presence` and sets `responded = True`. That is the mismatch.
- `src/core/reaction_prefs.py:316-363` (`mark_active`, `with_presence`). Existing test of the HTTP side:
  `tests/test_card_hold.py:447` `test_api_wczesny_probe_held_release_nie_kasuje_afk`.
- Parity guard: `tests/engine/test_actions_parity.py` (line 54 lists `held_release`).
- Engine layer rules: `src/engine/CLAUDE.md` (engine never imports `api/`).

## Steps

1. `src/engine/actions.py` - in `apply_and_settle`, skip the presence step for `held_release` too (one frozenset of
   "clock" kinds = `{"reaction_pause_release", "held_release"}`), with a comment pointing at the middleware lines.
2. `tests/engine/test_actions_parity.py` (or `tests/test_card_hold.py` if the parity file has no fitting helper): a
   human seat with `responded = False` during an open hold-play window sends `held_release` through
   `apply_and_settle`; assert `responded` stays `False` and AFK strikes unchanged, same as the HTTP route.
3. Replay both R2 dumps; they must get past the mismatch.

## Done when

- `held_release` through the engine leaves `reaction_prefs` untouched; new test red on HEAD, green after.
- Both R2 dumps pass the old step (a later, different failure goes into `## Result`).

## QA

```bash
uv run pytest -q tests/test_card_hold.py tests/test_reaction_pacing.py tests/engine/test_actions_parity.py
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/fuzz_mixed_seed65.json
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_mixed_seed16.json
uv run ruff check src/engine/actions.py
uv run mypy src/engine/actions.py
```

## Out of scope

- The HTTP middleware and `card_hold.try_release` semantics (already correct after T-0485).
- AFK strike rules (R54 54.12).

## Result

### Changed files

- `src/engine/actions.py` — added module-level `_CLOCK_KINDS = frozenset({"reaction_pause_release",
  "held_release"})` (comment points at the exclusions in `src/api/app.py`) and made
  `apply_and_settle` skip the presence step for any kind in it, instead of only
  `reaction_pause_release`. `held_release` through the engine now leaves `reaction_prefs`
  untouched, exactly like the HTTP route.
- `tests/test_card_hold.py` — new `test_engine_held_release_nie_notuje_obecnosci` next to the
  HTTP-side test from T-0485 (parity file has no fitting helper for a crafted hold window):
  a human seat (`p1`, `afk_strikes=2`, `responded=False`) in an open hold-play window sends
  `HeldRelease` through `apply_and_settle` at window expiry; asserts the window really
  closed (`held_play is None`) and `(afk_strikes, responded) == (2, False)`.
- `docs/tickets/T-0557-held-release-not-presence-in-engine.md` — this result.

### Anti-vacuity

- Red on HEAD (test added, production untouched): `assert (prefs_after.afk_strikes,
  prefs_after.responded) == (2, False)` → `assert (0, True) == (2, False)` at
  `tests/test_card_hold.py:501`.
- Red again after temporarily reverting only the production hunk by edit (condition back to
  `action.kind == "reaction_pause_release"`): same failure, `(0, True) == (2, False)`.
- Green after restoring the fix: `1 passed` for the new test.

### QA

- `uv run pytest -q tests/test_card_hold.py tests/test_reaction_pacing.py
  tests/engine/test_actions_parity.py` — **66 passed, 1 failed**. The failure is
  pre-existing on HEAD and unrelated (verified against `HEAD`): `test_every_action_kind_is_
  covered_or_listed` reports `law_token_spend` in `ACTION_KINDS` but in neither
  `SCENARIO_KINDS | TARGETED_KINDS` nor `NOT_YET_COVERED`. Out of this ticket's scope; not
  touched.
- `uv run ruff check src/engine/actions.py tests/test_card_hold.py` — clean.
- `uv run mypy src/engine/actions.py tests/test_card_hold.py` — clean.
- Replay `fuzz_reports/official/fuzz_mixed_seed65.json` — **OK**, full game:
  `1 games, 1752 steps, 0 failed` (`held_release` seen 24 times). Gets past the old T-0557
  mismatch completely.
- Replay `fuzz_reports/pax/fuzz_mixed_seed16.json` — gets **past** the old `held_release`
  mismatch (`held_release` seen 8 times, game reaches round 2), then fails later on a
  different, unrelated mismatch at step 233:
  `mismatch: action_card_play: fields differ ['boosts'] :: boosts.len: 1 != 0`
  (waiting state: round 2 ACTION, pause at start of combat, p1-p5 may react).

### Skipped checks

- None of the ticket QA was skipped. The full suite was not run (per orchestrator
  instructions); parallel builders' files (`src/core/activity.py`, `src/core/chronicle.py`,
  `frontend/**`) were not touched.

### Open questions

- None for the `held_release` fix itself. (The `law_token_spend` parity-coverage failure
  noted in QA above was closed in Attempt 2; the PAX replay's later
  `action_card_play`/`boosts` mismatch remains a follow-up candidate.)

### Attempt 2

The orchestrator ruled that the ticket QA must be fully green, so the pre-existing
`law_token_spend` parity-coverage failure above was fixed here (tests only, no `src/`
changes in this attempt):

- `tests/engine/test_actions_parity.py` — a real parity scenario was feasible with the
  existing helpers, so the kind is **covered**, not merely listed:
  `test_law_token_spend_matches_http` builds a PAX `BotTable`, runs to ACTION, injects a
  crafted Absol law in play (`travel_ban`, ``"for"``) with 2 control tokens of a
  non-active spender (`agenda_law_tokens`), then asserts `table.check(LawTokenSpend(...))`
  shows no engine-vs-HTTP mismatch and the token count drops to 1. `"law_token_spend"` was
  added to `TARGETED_KINDS` with a comment pointing at this test (and at
  `tests/test_pax_agendas_3.py`, which covers the spend route and bot legality in detail).
  This closes the gap left when the kind was added in `0c74064b` (T-0125).
- Anti-vacuity for the new parity test: it is a catalog-vs-HTTP equality check through
  `BotTable.check` (any divergence in the resulting state fails it), plus the token-count
  assertion on the post-spend state; it passed on first run (`1 passed in 3.45s`) and in
  the full QA run below. No production code changed in this attempt, so there is no
  production hunk to revert.
- QA (attempt 2):
  - `uv run pytest -q tests/test_card_hold.py tests/test_reaction_pacing.py
    tests/engine/test_actions_parity.py` — **68 passed** (previously 66 passed + the
    `law_token_spend` coverage failure; the one new parity test accounts for the extra
    pass beyond the fixed guard).
  - `uv run ruff check tests/engine/test_actions_parity.py tests/test_card_hold.py
    src/engine/actions.py` — clean.
  - `uv run mypy tests/engine/test_actions_parity.py tests/test_card_hold.py
    src/engine/actions.py` — clean.
- New finding (unchanged from attempt 1, recorded here on the orchestrator's request):
  the PAX seed-16 replay gets past the old `held_release` mismatch but later fails at
  step 233 with `mismatch: action_card_play: fields differ ['boosts'] :: boosts.len: 1 != 0`
  (round 2 ACTION, start-of-combat reaction pause). This is a separate engine/HTTP
  divergence candidate for a follow-up ticket; it is not part of T-0557.

### Orchestrator verification

- Reviewer (Muse Ember): VERDICT: APPROVE, no findings.
- QA rerun: card_hold + reaction_pacing + actions_parity 68 passed; ruff and mypy clean.
- New finding for the director: `pax/fuzz_mixed_seed16` step 233 `action_card_play: fields differ ['boosts'] :: boosts.len: 1 != 0`.
