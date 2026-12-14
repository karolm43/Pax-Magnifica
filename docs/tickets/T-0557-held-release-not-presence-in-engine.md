---
id: T-0557
title: Engine apply_and_settle treats held_release like the HTTP route - never as player presence
status: open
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
