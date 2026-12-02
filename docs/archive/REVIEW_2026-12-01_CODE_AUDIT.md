# Code Audit — Custodian Engine / Pax Magnifica (2026-12-01)

Read-only review of the whole repository: `src/core`, `src/api`, `src/engine`,
`frontend/src`, `tests/`, `docs/`. Five parallel reviewers (rules engine, HTTP layer, bot +
fuzzer, frontend UI/UX, QA/docs) plus a repository-level pass. No file was modified.

> **Snapshot warning.** A parallel session was active during the review: it committed
> `a842916c` ("Firmament to Obsidian … Blade's Orchestra") and left `src/engine/actions.py`,
> `legal.py`, `legal_tactical.py`, `tests/engine/driver.py` and `tests/engine/fuzz.py`
> modified. Bot/fuzzer findings describe that working tree; re-check after the next commit.

## 1. Verdict

This is not a prototype with a rules layer bolted on. The architecture is real and enforced:
central points hold, asymmetry lives in hooks, stats come from `assets/`, RNG is in-state, and
God-Mode is `HostOnly`. The weaknesses are almost never "a TI4 rule was coded from memory".
They are **gate-shaped holes and duplicated enumerations** — the engine knows the rules but
does not always ask *when* an action is legal, and several rules have two implementations that
have already drifted.

| Area | Grade | One-line reason |
|---|---|---|
| TI4 data discipline | A− | Data-driven, no faction `if`s, rulings contract for factions is 94% covered |
| Rules referee correctness | **C** | Production and movement are not gated by tactical step or open timing windows |
| State integrity | B− | Excellent AST guard, but no runtime invariants and two hidden globals |
| HTTP/security | B− | Projection per viewer is good; sockets are never re-validated, web-data is 150 ms |
| Bot/fuzzer | C+ | Same rules path as humans, but the bot cannot score objectives and fuzz replays do not replay |
| Frontend UX | B | Strong flows and components; Escape/focus/live-update holes and 5.2 MB main chunk |
| QA/docs | B− | 4.7k tests and good guards; 42% of general rulings unaudited and PROGRESS is stale |

## 2. Blockers (fix first)

### B1 · Production is legal in every tactical step, including during combat and open windows
`src/core/production.py:1228`, `:870-894`, `src/api/routers/tactical.py:262-295`

`produce()` only calls `timing.require_no_limit_window()` (which raises for fleet pool/capacity
only). There is **not one reference to `tactical_step` in `production.py`** (verified by grep),
and the router only checks identity.

Reproduced: production succeeds in `MOVEMENT`, `SPACE_CANNON` and `SPACE_COMBAT`, and while a
REACTION window is open (`produced, window still open: True`).

Impact: a player can build ships in the middle of Space Combat (adding dice to the fight in
progress) or spend planets while another player is resolving a reaction. This is the most
exploitable hole in the engine and it invalidates the "one production per tactical action"
ordering.

Fix: one gate in `produce()` — the active system must be the production system *and*
`state.tactical_step is TacticalStep.PRODUCTION`, plus the `pending_window` / `held_play` /
`pending_strategy` triple that `tactical.activate_system` already uses. The current tests never
set `tactical_step`, so they encode the hole.

### B2 · The bot cannot score objectives → the AI opponent cannot win
`src/engine/legal.py:428-431`, `src/api/routers/status.py:37-58`, `:100-120`

In `StatusStep.SCORE_OBJECTIVES` the generator returns only `StatusFinishScoring`. Scoring is a
separate explicit endpoint (`POST /status/score`, `POST /objectives/claim`) that no engine
action maps to. VP can only be earned through Custodians, Imperial on Mecatol or agendas.

Impact: a bot seat will not win a normal 10-VP game, and the fuzzer never exercises the scoring
code — the riskiest objective rules stay unfuzzed. This is a product-level blocker for the
stated goal (autonomous opponent), not a polish item.

Fix: `StatusScore` and `ObjectiveClaim` actions in `src/engine/actions.py` + `legal.py`, then a
route-level coverage gate (see H9) so every actor-bearing POST is either mapped or explicitly
exempt.

### B3 · A WebSocket keeps the identity it connected with, forever
`src/api/connection_manager.py:25-28`, `app.py:440-455`, `routers/network.py:207-213`,
`:296-304`, `:307-314`, `:355-366`, `seats.py:223-230`

Rotating a token, kicking a member, opening a new lobby, loading a save or moving the host seat
does not drop or re-identify live sockets. A kicked or rotated client keeps receiving
`project_strict` for that seat — including its hand — on every broadcast; and after loading a
save, an old socket labelled `p2` receives the *new* game's `p2` hand.

Fix: store the seat token per connection, add `manager.revalidate(seats.resolve)`, call it from
every seat-registry change, close with 4401 or re-identify. Tests: rotate/kick/load with an open
socket.

### B4 · An existing save no longer loads (no schema version, no migration)
`src/core/event_store.py:338-344`, `src/api/saves.py:64-85`, `src/api/__main__.py:114-129`

Snapshots are raw JSON of a Pydantic model with `extra="forbid"` and no schema version.
Confirmed: `saves/game-20261129-195716.db` fails with
`auto_scored: Extra inputs are not permitted`.

Impact: every removed/renamed field permanently breaks old saves, and the user sees a "broken"
or set-aside game at startup.

Fix: `schema_version` in meta + a migration chain before validation (or strip unknown keys on
load), plus a fixture test with an older save.

## 3. High-severity findings

### H1 · Movement ignores open windows too
`src/core/movement.py:368-392`, `src/api/routers/tactical.py:180-191` — zero `pending_window`
references in `movement.py`. `activate_system` and `start_combat` both refuse to proceed while
a window is open, so "when a system is activated" reactions become cosmetic exactly when they
matter. Fix with the same single action gate as B1.

### H2 · "Which planets can pay?" has two implementations that already disagree
`src/core/production.py:600-613` vs `src/core/payment.py:27-54`

`payment.ready_planet_values` includes `offboard_planets` and relic pseudo-planets;
`production.ready_planets` includes neither. Reproduced with Keleres + Custodia Vigilia:
payment sees `{'jord': 4, 'custodiavigilia': 2}`, production sees only `[('jord', '000')]` and
rejects the spend. The Triad relic planet has the same problem.

Fix: delete `production.ready_planets`, consume `payment.ready_planet_values` everywhere. This
is the RULES 43.1a "one function per concept" rule being violated by production itself.

### H3 · Rules settlement is switched by history *label substrings*
`src/core/step_settle.py:34-47`, `:71`, `routers/tactical.py:516`, `routers/capture.py:44`

`"capture:"` is on `LIMITS_EXEMPT_LABELS`, and the normal planet-capture route commits exactly
`capture:<position>:<planet>` — so capturing a planet skips limits, elimination, leader unlocks,
oceans and reaction pause. Its neighbour commits `"captured:return-own:…"` and gets the full
settlement: one substring apart, opposite rule sets. New routes silently inherit whichever
classification someone remembers.

Fix: an explicit `settle=RulesSettle.FULL|NONE` argument (or exact-label frozenset) + a test
that walks every `replace_state(label=...)` literal in `src/api` and asserts it is classified.

### H4 · No push channel in local/solo mode → stale board (needs a 5-minute live check)
`frontend/src/domains/network/useBackendPush.ts:17`, `NetworkPanel.tsx:209`,
`api/usePlayerData.ts:63`, `src/api/routers/network.py:45-46`

Bots run by default (`bots=not args.no_bots`). `useBackendPush` is enabled only when
`network && authenticated`, and locally `/network/me` returns `network=False`. The other socket
(`useGameSocket`, STOMP) points at `ws://127.0.0.1:8000/ws-stomp`, which the backend does not
serve (it exposes plain `/ws` with `StateEnvelope` + seat token); `reconnectDelay: 0` and no
consumer of its `readyState`. `["playerData"]` has `staleTime: Infinity` and no
`refetchInterval`.

Consequence if confirmed: bot moves and timed window expiries appear only after the human's own
action or a window-focus refetch. Verify by starting a solo-vs-bot game and watching a bot turn
without touching the mouse.

Fix: enable push for local identity too (the middleware already resolves local clients to
`LOCAL`), delete `useGameSocket`, and fall back to a 2 s `refetchInterval` while the socket is
closed. Show a Live/Reconnecting badge.

### H5 · Escape can decline a pending offer while closing something else
`shared/ui/DecisionFrame/DecisionFrame.tsx:137-153` vs `ContextMenu.tsx:88-91`,
`MoveRouteBox.tsx:202-205`, `MultiSelectHud.tsx:29-31`, `FloatingMapToolbar.tsx:173`,
`KeyMomentStage.tsx:848`, `RelicRevealWatcher.tsx:76`

All listen on `window`, none calls `preventDefault()`; listeners run in registration order, so
an already-visible offer runs first and skips. Pressing Esc to close a map menu silently
declines a "may" ability.

Fix: one `useEscapeLayer(priority, handler)` stack in `ds/` where the topmost layer consumes the
key; transient layers sit above decisions. Short term, capture-phase + `preventDefault()`.

### H6 · Map picking is mouse-only
`domains/map/components/layers/PlanetCirclesLayer.tsx:131-171`, `MapTile.tsx:271-290`

Planet/system pick targets are `<div onClick>` with no role, `tabIndex` or label. Because these
picks are *only* allowed on the map (product rule), every planet/system decision is impossible
without a mouse, and tests cannot use `getByRole`.

Fix: a `PickTargetsLayer` of real `<button aria-label="Pick Mecatol Rex">` while a pick is
active, roving tabindex along adjacency, `aria-live` progress, and a "focus first target" button
in the decision card.

### H7 · Full-screen overlays claim `aria-modal` without trapping focus
`ProductionOverlay.tsx:344-353`, `BattleOverlay.tsx:449`, `InvasionOverlay.tsx:328`,
`ExplorationOverlay.tsx:117`, `GameSetupOverlay.tsx:224`

None of them contains focus management, while the `ds` `Modal` (base-ui `Dialog`) does. Tab
walks into the map and hand behind the overlay; focus is not restored on close.

Fix: one `ds/FullscreenWindow` on `Dialog.Root modal`, migrate the five overlays.

### H8 · Buttons re-enable before the new state arrives
`frontend/src/api/useBoardEditor.ts:184-213`, `TurnControls.tsx:281`,
`GameStatePanel.tsx:840-902`

`refresh()` deliberately does not await the refetch, so `busy` clears when the POST returns
while gates still read the old web-data. A double click yields a 422 and the error sound; a
picked strategy card looks unpicked for one round trip.

Fix: await only `["playerData"]`, or return the new web-data from mutations and `setQueryData`.

### H9 · The fuzzer does not prove what it claims
`tests/engine/driver.py:105-114`, `fuzz.py:483-507`, `:531-533`, `:560-576`, `:746`

- `/game/new` seeds objectives/decks from an unseeded `random.Random()`, so seeds, `--replay`,
  `--corpus` and the pinned pytest seeds do not reproduce games.
- `--rounds` omitted is stored as `0`, so every corpus seed replays instantly as "OK".
- Silently skipped candidates (`first_rejected`) never reach the report, so "generator produces
  something core rejects" is invisible.
- Invariants are weak (lost action cards, supply counts, VP recomputation, projection leaks).
- The failure bundle lacks the pre-step state and the start snapshot, so no one-step repro.

Fix: seed setup (optional `seed` on `NewGameRequest`), store resolved per-game parameters, carry
rejection stats into `GameResult` and gate on them, add the invariants above, and add
`--replay-file`.

### H10 · Every mutation broadcasts a full state *and* a full map, then the client refetches everything
`src/api/state_service.py:197-203`, `context.py:191-196`, `frontend/.../useBackendPush.ts:27-37`

Measured on a 6-player round-1 save: `build_web_data` ≈ 116–133 ms (≈ 85% inside
`space_cannon.coverage` → `rules_hooks.hooks_at`/`owned_sources`, ~2,200 calls per build),
`GET /web-data` ≈ 151 ms end to end. With 6 clients each refetching after every action that is
~0.9 s of GIL-bound CPU per action, before the broadcasts themselves.

Fix: push `{"type":"changed","seq":N}` only; cache the viewer-independent parts of web-data per
`current_seq`; memoize `owned_sources`/`hooks_at` per `(state, player)`; broadcast after the game
lock is released.

## 4. Medium findings (condensed)

Rules engine:
- **Three combat models.** `core/combat.py` (no hooks) still powers `/tactical/combat`, while
  `battle_units.combat_units` (with all modifiers) powers the real battle and `combat_odds`
  reimplements a third loop. The help panel can show different dice than the fight.
  → make the help endpoint call `battle_units`.
- **Unit-variant resolution duplicated** in `src/api/web_player_units.py:120-178` vs
  `core/combat.py:62-150`, already diverging on Nekro-assimilated upgrades.
  → one `core` function.
- **Hidden module globals** decide behaviour: `limits._DEFERRING` (mutated at import by two
  faction hooks) and `rules_hooks._BOUND_REGISTRY` (silently changes `control.set_planet_control`).
  → explicit parameters or per-game context.
- **`economy.give_to_player` mutates before it can raise** (`economy.py:277-296`): a failed
  transfer destroys 5 TG (reproduced). All other central points validate first.
- **`GameState.adopt` aliases containers** (`game_state.py:1806-1810`) — verified
  `n.players is s3.players`. Used at 8 hook sites; two live states can share mutable dicts.
- **`pending_window` is written directly in 11 modules**; only `timing.close_window` restores a
  suspended window. No invariant enforces "one window, one suspended window".
- **No runtime invariants.** The AST guard covers 43 of ~200 state fields; mirrors
  (`planet_owners` vs `controlled_planets` vs `offboard_planets`) can drift after God-Mode.
- **`battle.py` is 2,006 lines** with the dice-probability formula and `DIE_SIDES=10`
  re-declared in `combat_odds.py` and `battle_stalemate.py`.
- **172 hook points, 32,859 hook lines**, 70 files, four faction modules >900 lines; `hooks_at`
  linearly scans and rebuilds `owned_sources` on every call (this is H10's hot path).
- **Central-point reads bypass accessors** (~10 sites read `player.tactical_cc` directly).

HTTP layer:
- **`ctx.current_grid` re-syncs a single mutable `HexGrid` on every read** (`context.py:117-136`,
  `hex_grid.py:241` clears all edges and re-adds). A concurrent reader can see an edgeless
  graph; hold-rewind evaluates old states against today's wormholes. → immutable grid per
  `current_seq`.
- **Middleware commits before auth/validation** (`app.py:252-293`, `:329-338`): 403/422/404
  requests still create snapshots (presence had to be worked around in undo-move), and a
  `ValueError` there becomes a 500. → one `StateService.settle_due(now)` inside the lock.
- **Held-play allowlist blocks non-game POSTs** (chat, bug report, lobby, network) for the whole
  Sabotage window (`app.py:247-250`). → denylist of game routes or route tags.
- **Non-atomic multi-commit paths**: move-batch commits N snapshots and settles each one
  (contradicting its docstring), `/setup/player` changes the grid before commit, `/game/new`
  swaps the save file before commit. → `commit_many` in one transaction.
- **Observer leak:** `web_data.py:256` falls back to `active_player_id` in strict mode, so an
  unseated lobby member can see the hidden Covert Legislation agenda when the active player is
  the speaker.
- **`GET /network/seats` creates and persists tokens** (a GET with side effects).
- **`/history/activity` re-parses the whole history** on every refetch (`staleTime: 0`) and is
  refetched after every action.
- **~20 copies of `_commit`**, DTOs in three places, web-data untyped (`no response_model`).

Bot/fuzzer (beyond H9):
- **Agenda candidates include ones core always rejects** (zero-vote spends, abstain when an
  outcome is required) and cap outcomes at the first 8; **Executive Order trade-good votes are
  impossible** (`AgendaVote` has no `trade_goods`).
- **Offer variants** vary only the first input and its first four options — a systematic fuzz
  blind spot.
- **Two hit-assignment planners** (`_assign_hits` handles shield/champion, `loss_plans` does
  not) — possible stall in Space Cannon/bombardment if a shield unit is present.
- **Engine re-implements the HTTP held-play gate** (`actions.py` `_before_request`) as a second
  copy of rule logic.
- **`test_layer_guard`** does not forbid `board_edit`, `datetime`, `uuid`, `os` or unseeded
  `random.Random()`.

Frontend (beyond H4–H8):
- **Every state change rebuilds the board**: `buildGameContext` over all tiles, a new context
  value, ~117 `useGameData()` consumers re-render including every `MapTile`; network mode fetches
  web-data twice per action.
- **5.17 MB main JS (1.46 MB gzip) + 0.88 MB CSS**; only `/dev/ui`, `/rules`, `/system/:id` are
  lazy. 2.46 MB of bundled game data and 530 KB of lore are eager. Unused deps: `echarts`,
  `echarts-for-react`, `remotion` + `@remotion/*`, `@widgetbot/react-embed`.
- **Decision windows use toggles/dropdowns** where the product says chips: switches in
  `MovementStepPanel`, `SecondaryDecisionModal`, `SpaceCannonStepPanel`, `ObjectiveSpendForm`,
  `ProductionOverlay`, plus `NumberInput` in `AgendaOverlay` and a checkbox in `TradingTable`.
- **Two strategy pickers have drifted** (`StrategyCardTable` supports Checks & Balances
  recipient, `GameStatePanel` does not; speaker buttons sit unlabelled next to cards) and
  `SC_TONE` is copied three times.
- **A planet looks different per screen**: `PlanetCard`, `PlanetDetailsCard` and a bespoke
  785-line `InvasionPlanetCard`.
- **Pass takes three steps** (Pass → confirm → "End turn").
- **105 CSS declarations below 11px** (60 at 10px, 28 at 9px, one at 7px).
- **Colour-only states** for drag validity and pick targets.
- **Activity feed** re-downloads and re-renders the full history; seven watchers subscribe.
- **Polling** every 2.5–3 s in `useActionCard`, `useRelics`, `useFactionComponents` instead of
  keying on the state sequence.
- **Design-system bypasses**: 461 inline styles (182 files), 541 raw `<button>`, 67 hex
  literals; `DecisionCenter` portals to `document.body` instead of `getPortalRoot()`.
- **Hand entry points gated by legacy Discord auth**: `canViewSecretHand` requires an
  authenticated user with `discord_id`, so the mobile hand sheet and toolbar hand button are
  hidden in offline mode (desktop `BottomHandDock` is not gated, so desktop still works).
- **`DevUiPage` ships in the bundle** (lazy, but public).
- **"Next phase"** explains itself only through a 422.

QA/docs:
- **42% of general rulings are unaudited** (947 of 2,274) and the debt guard counts whole
  files/sections, so writing 30 of 48 `R_space_combat` tests moves the needle zero. The largest
  debts are exactly the core mechanics: space combat (48), technology (34), objective cards
  (32), space cannon (26), leaders (25), expedition (23), producing units (22), gravity rift
  (21), agenda phase (20).
- **`na` statuses are free text** (112 entries, 111 `na`, 19 wildcards) with no link to a test;
  `gap`/`requires` paths are dead, so they can never fail.
- **`@ruling` and `@covers` are tags, not proof**: a test can claim 17 IDs, two have no
  assertions, 142 IDs are duplicated across files.
- **The actor guard checks plumbing**: `_ = actor` satisfies it; the route floor is 95 while
  there are 157 mutating routes; no black-box "wrong seat → 403" sweep.
- **No root `conftest.py`**: 213 copy-pasted module-scoped `registry` fixtures (~1 s load each)
  and global `bind_registry` are an ordering risk.
- **Docs drift**: PROGRESS says 650 hooks (actual 703), "28/30 factions" on one line and "all
  factions" on another, 143/143 action cards vs 142 in the report; README recommends
  `pytest --testmon` on the whole suite and quotes a 20 s suite; the README module map covers
  47 of 175 core modules.
- **Language policy not enforced**: new docstrings/test names/generated report rows are still
  Polish in places, contrary to AGENTS.md.

## 5. Cross-cutting issues the reviewers agreed on

1. **Duplicate canonical data in the frontend.** `entities/data/officialSources.ts` hardcodes
   `OFFICIAL_SOURCES` (base/pok/codex1-4/thunders_edge), duplicating `src/core/sources.py` and
   `assets/enabled_sources.json`. The anti-hardcoding guard only scans `src/core` and `src/api`
   (`tests/test_no_hardcoded_data_guard.py:51-52`), so frontend drift is undetected. Add a
   vitest/JSON contract that compares it with `enabled_sources.json`, or generate the file.
2. **Dead legacy from `ti4_web`.** STOMP socket, Discord OAuth with a hardcoded client id,
   `discordId` as the player identifier across hand/tech/turn code, unused charting/video
   dependencies. It is harmless today but it is the surface where "auth" and "gameplay" get
   confused (see the mobile hand gate).
3. **Two sources of truth for "what is legal now"** — the HTTP middleware, the engine's
   `_before_request`, and ad-hoc checks in `tactical`/`battle`/`production`. Consolidating them
   is the single biggest correctness win available.
4. **Big files keep absorbing new rules** (`battle.py`, `GameStatePanel`, `describeActivity`,
   `AgendaOverlay`, `hooks/factions/*`), and PROGRESS already records the split as "not done".
   The cost is now measurable: reviewers found drift between copies in three separate areas.

## 6. TI4 fidelity — how well does the code stick to tirules?

What is genuinely solid:

- **No rule or stat from memory.** Unit stats, movement, capacity, combat dice come from
  `registry.units` / `UnitDef`; the only bare constants in `core/` are `DIE_SIDES = 10`,
  `vps_to_win` default and the project's `max_rounds`.
- **66 rule sections** in `docs/rules/R*.md`, all referenced from the index, each with a source;
  the local tirules dump is the stated primary source.
- **Asymmetry is hooks**, confirmed by grep: no `faction == "…"` special cases in `src/core/*.py`.
- **Faction rulings contract**: 2,119 of 2,254 items have a `@ruling` test, 135 documented
  `na`, 0 gaps.
- **Deterministic dice**: `(rng_seed, rng_counter)` in `GameState`, so Undo/Redo reproduce rolls.

Where it currently diverges from the rules:

1. **Temporal legality is not enforced** (B1, H1). The rules are about *when* a step may happen;
   the engine enforces *what* is allowed but not *at which point in the action*.
2. **Spendable planets are enumerated twice** (H2), so "treat this as a planet card" effects
   (Custodia Vigilia, The Triad) work for objectives but not for production.
3. **Three combat models** (H/M): the user-facing odds/help panel is the one without modifiers.
4. **Settlement by label substring** (H3) lets a planet capture skip elimination/limits.
5. **947 general rulings were never checked**, and they are concentrated in space combat,
   ground combat, invasion, space cannon and production — the mechanics with the most edge
   cases.
6. **The user-facing help surface can lie** (combat panel), which for a rules-referee product is
   as bad as a wrong enforcement.

## 7. UI/UX optimization plan (ranked by user pain per unit of work)

1. **Live state in every mode + honest busy states** (H4, H8, dead socket removal, Live badge).
   Removes stale boards, double-click 422s and the console noise. Highest perceived quality win.
2. **One Escape/focus model** (H5, H7): `useEscapeLayer` + `ds/FullscreenWindow`. Stops accidental
   declines and makes overlays genuinely modal.
3. **Keyboard map picking** (H6): a pick-target button layer with arrow keys along adjacency and
   `aria-live` counts. Unlocks every planet/system decision for keyboard/screen reader and gives
   tests `getByRole`.
4. **Decision-window consistency** (chips instead of toggles, one `Stepper`, one strategy picker,
   one planet component, 11px minimum font). Enforces the documented product rules.
5. **Perceived speed**: split the context by domain (tiles/players/state) with selectors,
   lazy-load `GameMapPage`/`VictoryScreen`/`BattleOverlay`/`AgendaOverlay`/lore/data, incremental
   activity feed. Target: main chunk well under half of 5.2 MB and far fewer re-renders per action.
6. **Smaller flow fixes**: one-click "Pass and end turn", "Next phase" explains itself before the
   click, and the engine's suggested number should not pre-fill a stepper.

## 8. Prioritized roadmap (one commit per block, QA per AGENTS.md)

**P0 — correctness and data safety (do before any new faction/polish work)**

1. `core/timing.require_ready_for_action(state)` and call it from every mutating entry point;
   add the production step gate + movement window gate. Tests: production in each step, movement
   with an open window. (B1, H1)
2. Socket identity revalidation + tests for rotate/kick/load with an open socket. (B3)
3. Save schema version + migration + an old-save fixture. (B4)
4. Bot scoring: `StatusScore` + `ObjectiveClaim` actions, fuzz coverage gate per route. (B2)
5. Fuzz reproducibility: seeded `/game/new`, resolved parameters in `GameResult`, pre-step
   snapshot in the bundle, rejection stats. (H9)

**P1 — high-value rules/UX**

6. One spend enumeration (`payment`) used by production/objectives/agendas. (H2)
7. Explicit settle flag replacing label prefixes + label classification test. (H3)
8. Push for local mode, busy-state fix, delete STOMP, Live badge. (H4, H8)
9. `useEscapeLayer` + `ds/FullscreenWindow`; keyboard pick layer. (H5–H7)
10. web-data: signal-only push, per-seq cache, memoized `owned_sources`; immutable `HexGrid` per
    seq. (H10 + grid race)
11. One combat model for the help panel; one unit-variant resolver. (M)

**P2 — quality, perf, docs**

12. Context split + route/overlay lazy loading + dependency cleanup. (M)
13. Decision-window chips/Stepper; one strategy picker; one planet card; 11px minimum.
14. QA ratchets: per-ruling pending count, `na` with test refs, `@ruling` requires an assertion,
    actor route floor = 157 + wrong-seat sweep, root `conftest.py`.
15. Docs: PROGRESS counts from the generated report, README QA block → CLAUDE.md, English-only
    new text, remove stale module map.

## 9. Explicitly not verified

- The local-mode live-update claim (H4) — needs 2 minutes with a running backend + browser.
- Web-data leak severity beyond the observer fallback (`web_data.py:256`) — no live probe.
- The Nekro unit-variant UI divergence and the shield/champion loss-plan stall — read-only
  inference, not reproduced.
- mypy/ruff results: `ruff check src tests` passed during the QA review; `mypy` and
  `python -m src.audit` were not run.
- Frontend build, tsc, vitest and Playwright were not run (no code changed). Bundle numbers come
  from `frontend/dist` built 2026-12-01 00:06.
