# Audit fixes — what changed, 2026-12-01

Follow-up to `docs/REVIEW_2026-12-01_CODE_AUDIT.md`. This document lists every audit finding
that was acted on, the commit that carries it, the code that changed, and how it was verified.
Read it top-down when reviewing: §1 is the commit map, §2 finding by finding, §3 the behaviour
changes that a human should consciously accept, §4 test evidence, §5 verification commands,
§6 what is still open.

Nothing here was pushed.

---

## 1. Commit map

| Commit | Blocks | Area |
|---|---|---|
| `3e03cd67` | H2, H3 + 3 stale tests | `core/production.py`, `core/step_settle.py` |
| `059bdd47` | H4, H5, H8 | frontend: push, escape stack, busy states |
| `a232d2b7` | H7 | frontend: `ds/FullscreenWindow` |
| `22620b38` | H6 | frontend: keyboard pick-target layer |
| `e88e0d4c` | mediums | frontend: 11px floor, `SC_TONE`, offline hand, contracts |
| `d2e128b0` | mediums | frontend: `ToggleChip`/`Stepper` in decision windows |
| `f99e1836` | mediums | core: window writer, invariants, `give_to_player`, combat dice |
| `3e953fc0` | B2 | bot: `StatusScore`, `ObjectiveClaim`, route gate |
| `050abb96` | H9 + bot mediums | fuzzer: seeding, invariants, rejection stats, hit planner |
| `0a1bebd8` | H10 + HTTP mediums | push signal, hook memo, seats, held-play, move-batch |
| `49901b0b` | QA | root `conftest.py`, frontend source-list guard |
| `fd5106b0` | QA | actor sweep, ruling assertions, per-ruling debt |
| `11881e58` | docs | PROGRESS counts, README QA block, module map |
| `4061ab92` | test | Puppets on a String: pass allowed (user decision) |

Already fixed before this round, left untouched: B1 (`dbbf2e90`), B3 (`6fe11e6e`), B4 (`28b39d68`).

Not part of this work (parallel session): `fff65789`, `6fe8adab`, `6f6192bd`, `d7c794c9`.

---

## 2. Finding by finding

### B2 — the bot could not score objectives · `3e953fc0`

**Before.** `_status_phase` only emitted `StatusFinishScoring`. Scoring lived in HTTP-only
endpoints, so a bot seat could never earn VP from objectives.

**After.**
- `src/engine/actions.py`: two new actions, `StatusScore` (public / secret / `plot`) and
  `ObjectiveClaim`, each mapped in `_HANDLERS` to the same core function the HTTP route calls
  (`status_phase.score_objective`, `objective_events.claim`). `payment=None` means the engine
  picks the spend via `objective_payment.auto_payment`.
- `src/engine/legal.py`: `_status_scores` mirrors the per-phase limits (one public, one secret)
  so the generator never offers an impossible second score. `legal_actions` prepends claims
  whenever one is met, and skips them while a hold-play window is open (HTTP rejects them then).
- `src/api/bot_http.py`: the two routes are mapped.
- `tests/engine/test_route_coverage.py`: gate over OpenAPI — every `X-Actor-Id` POST route must
  be in `bot_http.HTTP` or in `EXEMPT` with a reason, and stale exemptions fail.

Review focus: `legal.py::_status_scores` carries a marked `⚠️ ASSUMPTION` — the bot scores
everything it can and lets the engine choose the payment. That is a policy choice, not a rule.

### H9 — the fuzzer did not reproduce · `050abb96`

- **Seeded setup.** `NewGameRequest.seed` → one `random.Random(seed)` drives `random_map_string`,
  faction/deck/secret setup (`begin_setup(..., setup_rng)`) and objectives. `BotTable` sends its
  seed. Test: same seed ⇒ identical game.
- **`--rounds`.** `GameResult` stores `params` and `resolved`; `run_game(rounds=0)` now raises
  instead of replaying instantly as "OK". `--replay-file` re-runs a stored bundle.
- **Rejections.** `Report.first_rejected` + `first_rejected_examples` are reported; the pytest
  smoke fails when the generator produces something core rejects (`--max-first-rejected`).
- **Bundle.** Holds `pre_state`, `attempt`, `start_state` and replay arguments → one-step repro.
- **Invariants** (`check_invariants`): lost action cards (Salvage Yard excepted), unit supply
  counts, VP recomputed from recorded sources, `project_strict` leaks, plus the JSON round-trip.
- **Hit planning.** `legal_tactical.loss_plans` replaces the must/shield planner and now handles
  directed hits and hit shields. It fixed a real bug: AFB hits were being spent on another unit's
  Sustain Damage.
- Agenda: no abstain when a vote is forced, the 8-outcome cap removed, `AgendaVote.trade_goods`
  for Executive Order. Offer variants now vary every input. `test_layer_guard` additionally
  forbids `board_edit`, `datetime`, `uuid`, `os` and unseeded `random`.

Known limit, documented in `docs/bot/FUZZER.md`: Python set order depends on `PYTHONHASHSEED`, so
a replay in another process can diverge. `pre_state` + `attempt` is the reliable repro.

### H10 — every mutation pushed a full state and map · `0a1bebd8`

**Before.** `broadcast()` projected the whole state per viewer inside the game lock; every client
then refetched `/web-data` (~150 ms end to end on a 6-player save).

**After.**
- `StateService.broadcast()` only sets a flag; `flush_broadcast()` sends
  `{"type":"changed","seq":N}` via `manager.broadcast_json`, and the `_game_lock` middleware
  calls it **after** releasing the lock (`src/api/app.py`). The frontend already refetches on any
  non-chat message, so no frontend change was needed.
- `rules_hooks.memoize_hooks()` — a `ContextVar` cache around `owned_sources`/`hooks_at`, opened
  only by `build_web_data` (`src/api/web_data.py`). A global `id(state)` cache was tried first and
  broke 24 tests because the engine mutates `GameState` in place; the scoped version is safe
  because a build only reads a projected state.

Measured on a 6-player round-1 save: `space_cannon.coverage` 76.1 → 3.7 ms, `build_web_data`
89.6 → 12.5 ms.

### H2 — two "which planets can pay?" lists · `3e03cd67`

`production.ready_planets` now returns `payment.ready_planet_values(..., "resources")` and keeps
positions for the systems it knows. `production.pay_value` reads relic pseudo-planets through
`relic_planets.values`. Consequence: Custodia Vigilia (off-board), ocean cards and The Triad now
pay for production exactly as they pay for objectives. Repro test: Keleres + Custodia Vigilia.

### H3 — settlement switched by label substring · `3e03cd67` + `f99e1836`

- `capture:` removed from `step_settle.LIMITS_EXEMPT_LABELS`; the planet-capture route keeps its
  label but now gets the full settlement (limits, elimination, leader unlocks, oceans, pause).
- `tests/test_settle_label_classification.py`: walks every literal `replace_state(label=...)` in
  `src/api` and fails unless it is in the EXEMPT table (and really matches `LIMITS_EXEMPT_LABELS`)
  or the SETTLED table. Stale entries fail too. Labels passed through a variable are out of scope.

### H4 / H5 / H8 — frontend live state, Escape, busy states · `059bdd47`

- **H4.** `useBackendPush` runs for the local identity as well; `api/pushStatus.ts` exports
  `FALLBACK_POLL_MS = 2000` and `usePushStatus()`; `usePlayerData` polls at 2 s unless the socket
  is `open`; `domains/network/LiveBadge.tsx` renders in `SiteHeader`. The dead STOMP socket
  (`useGameSocket.ts`, the delta patcher, `GameDataState.readyState`) is deleted.
- **H5.** `ds/escapeLayer.ts` — `useEscapeLayer(priority, handler, enabled)` and `ESCAPE_PRIORITY`.
  Topmost enabled layer consumes Escape (a handler may `return false` to pass it down). Decisions
  sit at the bottom and yield to any open modal dialog. Migrated: DecisionFrame, ContextMenu,
  MoveRouteBox, MultiSelectHud, FloatingMapToolbar, KeyMomentStage, RelicRevealWatcher.
- **H8.** `useBoardEditor.refresh()` awaits `["playerData"]` and `["strategyCards"]` before
  clearing `busy`; other queries still invalidate in the background.

Needs a live check: a solo-vs-bot game must update with no mouse input (H4).

### H6 — map picking was mouse-only · `22620b38`

`domains/map/pickTargets.ts` + `PickTargetsLayer.tsx` (mounted from `MapRenderLayer`): while a
pick is active there are real buttons labelled "Pick <name>", one tab stop with arrow-key walking,
Enter to pick, and an `aria-live` "Target n of m" line. `DecisionFrame` shows "Focus map targets".
Arrow keys pick the nearest target in the pressed direction, **not** true hex adjacency.

### H7 — overlays claimed `aria-modal` without trapping focus · `a232d2b7`

`ds/FullscreenWindow.tsx` on the base-ui modal Dialog (focus trap, focus restore, no outside
click / Escape close). Migrated: ProductionOverlay, BattleOverlay, InvasionOverlay,
ExplorationOverlay, GameSetupOverlay.

Side effect to accept or change: while a fullscreen window is open, Tab no longer reaches the
DecisionCenter or the hand dock behind it. Mouse access is unchanged.

### Mediums — rules engine · `f99e1836`

| Finding | Fix |
|---|---|
| `economy.give_to_player` mutates before it can raise | validates amount, giver, receiver first (`src/core/economy.py`), test reproduces the burned TG |
| `GameState.adopt` aliases containers | deep-copies mutable values, shares immutable ones (`game_state.py`) |
| `pending_window` written in 11 modules | `timing.set_pending_window` / `clear_windows` are the only writers; guard test forbids direct assignment outside `timing.py` |
| No runtime invariants | new `src/core/invariants.py::state_violations` (planet mirrors, window invariant, negative counters) |
| Help panel showed different dice | `combat.space_combat_participants` / `ground_combat_participants` read `battle_units.combat_units`; `combat_odds` already did |
| Unit-variant resolution duplicated | `web_player_units` calls `combat.resolve_unit_variant` (includes Nekro assimilated upgrades); parity test |
| `DIE_SIDES` re-declared | single definition |
| `player.tactical_cc` read directly | read through `command_tokens` in the touched sites |
| `limits._DEFERRING` hidden global | documented as a process-wide registration table, kept |

Not done here: the grid parameter for the combat help route (see §6.3) and
`rules_hooks._BOUND_REGISTRY` (another agent owned `rules_hooks.py`).

### Mediums — HTTP layer · `0a1bebd8`

| Finding | Fix |
|---|---|
| Observer leak in strict mode (`web_data.py:256`) | strict mode has no fallback to `active_player_id`; `viewing_player=None` is an observer |
| `GET /network/seats` created tokens | read-only; new `POST /network/seats` creates them |
| Held-play allowlist blocked chat/bug/lobby/network | explicit never-blocked denylist in `app.py` |
| Move-batch committed N settled snapshots | `replace_state(..., settle=False)` for intermediate legs; limits settle on the final state |
| `/history/activity` re-parsed history on every read | parsed feed cached per `current_seq` |

Not done: immutable `HexGrid` per `current_seq`, `commit_many` in the event store, `_commit`
consolidation, middleware commit-before-auth (riskier than the payoff).

### Mediums — frontend · `e88e0d4c`, `d2e128b0`

- `ds/ToggleChip` replaces switches/checkbox in MovementStepPanel, SecondaryDecisionModal,
  SpaceCannonStepPanel, ObjectiveSpendForm, ProductionOverlay, TradingTable and CommoditiesSwitch;
  AgendaOverlay's `NumberInput` is the shared `Stepper`.
- 11px minimum font across 47 stylesheets plus a guard test.
- One `SC_TONE` definition.
- `canViewSecretHand` is true in local play, so the hand entry points are no longer hidden offline.
- Vitest contract: `OFFICIAL_SOURCES` must match `assets/enabled_sources.json`.

Still open from that list: the two strategy pickers (`StrategyCardTable` vs `GameStatePanel`)
have not been merged — only `SC_TONE` was shared.

### QA ratchets · `49901b0b`, `fd5106b0`, `11881e58`

- Root `conftest.py` with one session-scoped `registry`; six modules migrated, ~200 still shadow it.
- `test_actor_guard.py`: route floor 157 (was 95) and a black-box sweep that calls every actor
  route as an unseated intruder — 0 successes, 0 server errors.
- `test_ruling_coverage.py`: `na` needs a reason, `@ruling` needs an assertion (2 delegating
  wrappers in `tests/rulings_assert_baseline.json`), pending rulings counted per ruling
  (947) instead of per file/section.
- `test_no_hardcoded_data_guard.py` also scans `frontend/src/entities/data`.
- PROGRESS counts regenerated (703 hooks, 142 action cards, 30 factions), README QA block follows
  AGENTS.md, stale module map replaced.

---

## 3. Behaviour changes to accept consciously

1. **Push payload.** WebSocket clients now receive `{"type":"changed","seq":N}` instead of a
   full `StateEnvelope`. Any external client that consumed the envelope must refetch instead.
2. **`GET /network/seats`** no longer creates tokens. Callers must `POST /network/seats`.
3. **Planet capture** now runs the post-step settlement, so a capture can open a limit window or
   an elimination.
4. **Puppets on a String** (`fff65789`, user decision): passing may be the bonus action; the old
   ruling test expected an error and was updated in `4061ab92`.
5. **Fullscreen overlays** trap Tab; the decision center behind them is mouse-only while open.
6. **Local play polls** every 2 s while the socket is down (was: stale until the next action).
7. **`GameState.adopt`** is now deep-copying; effects that relied on aliasing would see the copy.

---

## 4. Test evidence (found by the agents; timing on this machine)

| Check | Result |
|---|---|
| `ruff check src tests` | clean |
| `mypy src tests` (662 files, strict) | clean |
| `pytest --ignore=tests/engine` | 5316 passed, 112 skipped, 1 failed (`redcreusshero` board FX) |
| `pytest tests/engine` | 80 passed (~6 min) |
| `frontend: tsc -p tsconfig.app.json` | clean |
| `frontend: vitest --run` | 168 files / 814 tests passed |
| `frontend: npm run build` | passes (existing chunk-size warning) |
| fuzz sample `--scenario all`, 14 games | clean; `--illegal 0.1` sample 6859 steps clean |
| `build_web_data` on 6-player save | 89.6 → 12.5 ms |

New test files: `test_http_audit.py`, `test_settle_label_classification.py`,
`test_state_invariants.py`, `test_unit_variant_parity.py`, `tests/engine/test_route_coverage.py`,
`tests/engine/test_scoring_actions.py`, `escapeLayer.test.tsx`, `FullscreenWindow.test.tsx`,
`pickTargets.test.ts`, `PickTargetsLayer.test.tsx`, `ToggleChip.test.tsx`.

---

## 5. How to verify

```bash
git log --oneline 344df4d3..HEAD            # the blocks in order
git show 0a1bebd8 -- src/api src/core/rules_hooks.py
git show f99e1836 -- src/core
git show 3e953fc0 -- src/engine
git show 059bdd47 a232d2b7 22620b38 -- frontend/src

uv run pytest -q -n auto --ignore=tests/engine
uv run pytest -q -n auto tests/engine
uv run ruff check src tests && uv run mypy src tests
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npx vitest --run && npm run build
```

Manual checks that automation cannot cover:
- Start `start.cmd`, launch a solo-vs-bot game and watch a bot turn without touching the mouse
  (H4). The Live badge should say Live.
- Open a battle and press Tab — focus must stay inside the overlay (H7).
- Open a map menu with an offer visible and press Esc — the menu closes, the offer stays (H5).
- With a pick active, press Tab then arrows then Enter — the pick lands (H6).

---

## 6. Still open

1. **`redcreusshero` board FX** — `test_hero_board_fx_guard` fails: the engine has the hero, the
   frontend has no recipe in `heroBoardFx.ts`. Needs a design decision.
2. **Invites modal** — `NetworkPanel` must call `POST /network/seats` when opened; until then it
   will not create missing invite tokens.
3. **Combat help route** — `routers/tactical.py` should pass `ctx.current_grid` so the help panel
   applies the nebula modifier (`combat.*_participants(grid=...)` is ready).
4. **`coup` playability** — `action_cards.playability` offers it while the referee answers "no open
   window for this card" (fuzz seed 21/mixed, round 3).
5. **HTTP leftovers** — immutable `HexGrid` per `current_seq`, `commit_many`, `_commit`
   consolidation, middleware `settle_due` consolidation.
6. **Frontend leftovers** — bundle split and lazy loading (main chunk ~5 MB), unused deps
   (`echarts`, `remotion`, `@widgetbot/react-embed`, still-bundled `@stomp/stompjs`), one strategy
   picker, one planet card, incremental activity feed, Escape handlers outside the H5 list.
7. **Ruling debt** — 947 general rulings unaudited, concentrated in space combat, technology,
   objectives and space cannon. Bottom-up work, not started.
