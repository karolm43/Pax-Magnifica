---
id: T-0106
title: Strategy-card reaction pause is shorter and tells what was played
status: done
owner: builder
scope: mixed
created: 2026-12-05
---

## Goal

When a player plays a strategy card, the protective reaction pause (kept so Coup d'Etat can still be
played) lasts a short, separate time — default 8 s, host-configurable — instead of the general 20 s.
During the pause every player's banner says who played which strategy card and what it does: the card
name (hover shows the full card), the primary ability for the owner and the secondary ability others
may follow. Other pause points (agenda, combat, Sustain Damage, commodities, end of strategy phase) keep
the general reaction-window time.

## Context

- User decision 2026-12-05: keep the pause at the strategic action, make it shorter (separate setting)
  and informative. Rejected: letting the owner work during the pause (Politics etc. would already
  reveal or draw cards), removing the pause.
- `src/core/reaction_pause.py` — `PAUSE_POINTS` :46-57 (`(STRATEGIC_ACTION, WHEN)` :47), `sync` :157,
  duration from `reaction_window.window_seconds(state)` :189. Pause model `GameState.reaction_pause`
  (`src/core/game_state.py:1448-1476,1759`).
- `src/core/reaction_window.py` — `DEFAULT_SECONDS = 20` :37, `window_seconds` :64, `configure` :69,
  `MIN_SECONDS`/`MAX_SECONDS`; wait extension :344 must keep working.
- Web contract `reactionPause`: `src/api/web_game.py:304-326`. Find the host route + settings UI that
  call `reaction_window.configure` and add the new setting next to it (route must keep `actor` /
  `HostOnly`, guard `tests/test_actor_guard.py`).
- Banner: `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx:58-73`,
  `ReactionBannerShell.tsx`, `reactionWindowParts.tsx:11-15`. Strategy card text: catalog
  (`secondaryTexts`, primary text; see `StrategyCardDetailsCard.tsx:46-69`), name hover via
  `Named kind="strategy"` (`Named.tsx:164-174`).
- New `GameState` field ⇒ old saves must load (default value) and the server must be restarted.

## Steps

1. `src/core/game_state.py` — `strategy_reaction_seconds: int = 8` (same min/max as the general window).
2. `src/core/reaction_window.py` — `strategy_window_seconds(state)` + `configure_strategy(state, seconds)`
   with the same validation.
3. `src/core/reaction_pause.py` — the `(STRATEGIC_ACTION, WHEN)` pause uses `strategy_window_seconds`;
   the pause exposes the strategy card id and the player who played it (from the window context) so the
   web contract can carry them.
4. `src/api/web_game.py` (+ schema) — `reactionPause.strategyCard` and `reactionPause.playedBy` when the
   pause is the strategic action; host route for the new setting next to the existing one.
5. Frontend: settings control next to the existing reaction-window setting; `ReactionPauseBanner` —
   for the strategy pause show "<player> played <Named strategy>" plus the primary text (labelled
   "Primary") and the secondary text (labelled "Secondary — you may follow"), using catalog data.
6. Tests: `tests/test_reaction_pause.py` (or the existing file) — strategy pause uses the new duration,
   other points keep the general one, card id/player exposed; old-save load default; actor guard;
   vitest for the banner text (getByRole / text).

## Done when

- Playing a strategy card opens an ~8 s pause (when anyone holds an action card) with a banner naming
  the card, the player and both abilities; the host can change the 8 s.
- Agenda/combat pauses still use the general setting.
- Tests above green; `tests/test_actor_guard.py` green.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_reaction_window.py tests/test_actor_guard.py tests/test_tickets.py
uv run ruff check src/core/reaction_pause.py src/core/reaction_window.py src/core/game_state.py src/api/web_game.py
uv run mypy src/core/reaction_pause.py src/core/reaction_window.py src/core/game_state.py src/api/web_game.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/game-shell/components/BottomHandDock
```

(Use the real test file names if they differ; write them in `## Result`, plus the route/settings files.)

## Out of scope

- Which cards can react, eligibility rules, bluff jitter logic, other pause points' durations.
- `frontend/src/domains/offers/**`, ActivityPanel, KeyMoments (other tickets).
- Visual polish / animation of the banner (designer later).

## Result

**Changed files**

- `src/core/game_state.py` — `strategy_reaction_seconds: int = 8`; `ReactionPause.strategy_card` /
  `played_by`.
- `src/core/reaction_window.py` — `DEFAULT_STRATEGY_SECONDS = 8`,
  `strategy_window_seconds(state)`, `configure_strategy(state, seconds)` (same 2–60 validation).
- `src/core/reaction_pause.py` — `STRATEGY_POINT`, `_strategy_context`; the
  `(STRATEGIC_ACTION, WHEN)` pause uses the strategy duration and records the initiative and the
  player from the window context; every other point keeps `window_seconds`.
- `src/api/routers/reaction_settings.py` — `POST /reaction-settings/strategy-window`
  (`dependencies=[HostOnly]`, reuses `ReactionWindowRequest`).
- `src/api/web_game.py` — `reactionPause.strategyCard` / `reactionPause.playedBy` and
  `strategyReactionSeconds` in the game-state contract.
- `frontend/src/entities/data/types.ts` — the two new `ReactionPauseData` fields and
  `GameState.strategyReactionSeconds`.
- `frontend/src/api/useActionCard.ts` — `postStrategyReactionWindowSeconds`.
- `frontend/src/domains/settings/components/CurrentGameReactionWindow.tsx` +
  `SettingsModal.tsx` — “Strategy-card pause (seconds)” row next to the reaction-window setting
  (host, running game; 2–60).
- `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx` — strategy
  pause shows `<player> played <Named strategy>`, “Primary” text and “Secondary — you may follow”
  (owner sees plain “Secondary”); other pauses unchanged. `HeldPlayBanner.module.css` gains the
  two-line ability style.
- Tests: `tests/test_reaction_pause.py`, `tests/test_reaction_window.py`,
  `frontend/.../ReactionPauseBanner.test.tsx`.

**QA (run in this session)**

- `uv run pytest -q tests/test_reaction_pause.py tests/test_reaction_window.py tests/test_actor_guard.py` — 350 passed.
- `uv run pytest -q tests/test_reaction_pause.py tests/test_reaction_window.py tests/test_actor_guard.py tests/test_tickets.py` — **353 passed** (an earlier run hit a duplicate `T-0102` in two foreign untracked tickets; that other builder removed it before the final run).
- `uv run pytest -q tests/test_web_data.py tests/test_save_migrations.py tests/test_save_resume.py tests/test_game_state.py` — 78 passed.
- `uv run pytest -q tests/test_reaction_pacing.py tests/test_reaction_bluff.py tests/test_reaction_prefs.py tests/test_reaction_cards.py tests/test_reactions_misc.py` — 92 passed.
- `uv run ruff check` on the five backend source files + the two test files — all checks passed.
- `uv run mypy` on the five backend source files — no issues.
- `npx tsc --noEmit -p tsconfig.app.json` — clean.
- `npx eslint` on `BottomHandDock`, the settings files, `useActionCard.ts`, `types.ts` — clean.
- `npx vitest --run src/domains/game-shell/components/BottomHandDock` — 10 files, 36 tests passed.
- `npx vitest --run src/domains/settings/components` — 2 tests passed.

**Skipped / open questions**

- No Activity-feed entry for the new host setting: `src/core/activity.py` and
  `ActivityPanel/describeActivity.tsx` are explicitly out of scope (two other builders). The route
  uses the label `reaction-settings:strategy-window:<n>`, which those files do not map yet; the
  existing `/jitter` route is likewise absent from the feed. Follow-up if the feed should show it.
- The settings UI configures the pause of the running game only; a new game starts at the 8 s
  default (no new-game default field in `appStore`/`NewGameOptions`, outside this ticket's list).
- Save migration: not needed — the new model field has a default and the old-save test above
  proves a snapshot without it loads as 8 s. The backend must be restarted for the new route/field.

