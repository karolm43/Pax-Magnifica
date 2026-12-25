---
id: T-0929
title: The explorer draws and sees every exploration card, and no thin red strip in the invasion before it
status: done
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

After a landing the exploration window opens for the explorer every time: a Draw button for each planet, the drawn card stays open to read with what became of it, then the next planet, then one button to close. During an invasion in the action panel no empty red strip shows before it.

## Context

- The user (2026-12-25, own game, the Crimson Rebellion): "w tactical action przy invade jest jakiś czerwony cienki pasek przed eksploracją" and "gracz widzi tylko powiadomienie, a nie ma opcji draw, jak są 2 planety to tylko 1 widać, ale chcę żeby było widać co dobierał, jest okno od tego albo przynajmniej było".
- **It replaces one earlier decision**: T-0906 step 7 and `docs/plans/notices-and-decisions.md` ("Exploration window of the explorer: only when there is something to choose"). A card without a choice still resolves without a second click; the draw and the closing are the player's clicks again.
- Read from a copy of the save (`C:\Users\Karol\AppData\Local\Temp\opencode\ravin\game-20261225-114006.db`, table `snapshots`):
  - 90 to 91: two planets in 302, the player pressed Draw for Corneeq; that one commit drew and resolved both cards and closed the window. Only one of the two reached the notice.
  - 127: Atlas alone; the card was drawn, resolved and closed inside `invasion:next`, the window never opened.
  - 89 and 126 are the invasions just before, for the red strip.
- `src/core/exploration.py`: `draws_itself` (1259), `_auto` (1275), `_only_option` (1212), `_finish_when_empty` (1297), `step_settle` (1805). Window: `frontend/src/domains/exploration/ExplorationOverlay.tsx`; it lists resolved cards as one line in `log`, without the card.
- Red strip, not reproduced yet: probably a panel in the colour of the player whose content is empty while the invasion advances by itself (`frontend/src/domains/invasion/InvasionPanelBody.tsx`, `frontend/src/domains/game-shell/components/TacticalActionWindow/`). A simple landing is in the action panel (T-0857).

## Steps

1. Reproduce both in the browser on the snapshots above; the cause of the strip goes into `## Result` before the fix.
2. `src/core/exploration.py`: for a human explorer the engine neither draws nor closes by itself, also with one planet, one trait or the last frontier token. A drawn card with nothing to choose resolves at once as today. Bots, and a seat covered by a bot, go on as today, without a click.
   - Everything that waits for the end of the exploration (offers, capacity check, the end of the invasion, the step after it) waits for the close, and nothing can be left hanging: a save, an undo, a player who leaves, a network game with nobody else to act.
   - An open exploration from an old save goes on.
3. The window: each planet with its Draw button (deck names when there are several); after a draw the whole card (`CardFace`) and one line on what happened ("Attached to Atlas", "Kept: Hazardous Relic Fragment"); the cards already resolved in this exploration stay visible as cards, not only as a line. Then Draw for the next planet, at the end one button "Done".
   The explorer gets no notice about the same cards.
4. The strip: nothing is drawn while the panel has nothing to say.
5. `docs/plans/notices-and-decisions.md` (table) and `docs/UI_DECISIONS.md` (g): the new rule with date. `docs/rules/R46.md` if it describes the automatic draw.
6. Tests: one planet, two planets, two traits, Distant Suns, a frontier token, several tokens, a card with production (Freelancers), a card with a choice, a bot explorer, a seat taken over by a bot in the middle, save and load in the middle, undo; the window in vitest; a flow through the API from the landing to the end of the turn.

## Done when

- One planet: Draw, the card is open to read, Done. Two planets: two draws, both cards visible, one Done.
- A bot explores without waiting for anybody; no game stops on an exploration.
- No strip and no empty panel between the landing and the exploration, in the state of the snapshots 89 and 126.
- The user accepts it in the running game. `## Result` has `### Anti-vacuity`.

## QA

```bash
uv run pytest -q -n 4 tests/test_exploration.py tests/test_invasion.py tests/test_bot_seat.py tests/test_activity.py tests/factions
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/exploration src/domains/invasion src/domains/game-shell/components/TacticalActionWindow
npx vitest --run src/domains/exploration src/domains/invasion src/domains/game-shell/components/TacticalActionWindow
npm run e2e -- tactical-flow.e2e.ts
```

## Out of scope

- The notice and Activity for the other players (T-0926), their look (T-0909), the scene of a gained relic.
- What the cards do.


## Result

### Risk cases (Wider checks)

- **The red strip / empty landing panel (reproduced first).** On snapshot 89 in the browser at
  2560x1440, Crimson Rebellion (red) active: the strip was the quick-landing panel
  `frontend/src/domains/invasion/InvasionPanelBody.tsx` still rendered in phase COMMIT with all
  cargo on the planets: `[data-landing-panel]`, "No ground forces left in orbit." and the
  full-width default `Land nothing` button (`data-tutorial-id="invasion-land"`, 393x46px). Its
  border is `--ds-h22`, which `body.theme-playercolortheme` overrides for the red player to
  `rgb(191 64 64 / 0.26)` - the thin red bar. Fix: while `serverAdvanceOwed` and no offer/window
  holds the invasion, the body draws nothing (the manual fallback returns only if the automatic
  advance fails). Tests:
  `frontend/src/domains/invasion/InvasionPanelBody.test.tsx` `/draws no landing strip once the landing is committed/`
  (`expect(container).toBeEmptyDOMElement()` + no `Land nothing` / note + `next` fired).
- **One planet, Draw -> card resolves with the draw click when no choice -> Done.**
  `tests/test_exploration.py::test_human_one_planet_draws_by_hand_resolves_and_closes_with_done`,
  `::test_human_no_choice_card_resolves_with_the_draw_click_and_stays_open`; window
  `ExplorationOverlay.test.tsx` `/shows one Done/`.
- **Two planets: two draws, both cards visible, one Done.**
  `tests/test_exploration.py::test_human_two_planets_two_draws_both_cards_and_one_finish`;
  window `ExplorationOverlay.test.tsx` `/asks for a Draw per planet/`,
  `/shows the resolved cards as cards/`, `/shows one Done/`.
- **Two traits: deck choice by hand.**
  `tests/test_exploration.py::test_human_two_traits_planet_asks_for_the_deck`; window deck names
  in `/asks for a Draw per planet/`.
- **Distant Suns.** Existing human test `tests/factions/test_naaz.py::test_distant_suns_dwie_karty_wybor_jednej`
  and `test_distant_suns_wiele_mechow_jedna_dodatkowa`, `test_distant_suns_ta_sama_talia_przy_kilku_cechach`;
  `::test_distant_suns_bez_mecha_nie` now draws by hand (still no additional draw without a mech).
- **Frontier token (one) and several tokens.**
  `tests/test_exploration.py::test_human_frontier_token_is_picked_on_the_map_and_not_drawn_itself`,
  `::test_human_several_frontier_tokens_ask_order_each_time`,
  `::test_human_frontier_fragments_open_the_next_order_after_a_settle`;
  `tests/factions/test_empyrean.py` Multiverse Shift tests and
  `tests/factions/test_flows_empyrean.py::test_multiverse_shift_frontier_tokens`.
- **Card with production (Freelancers): production first, Done after it.**
  `tests/test_exploration.py::test_human_freelancers_waits_for_production_then_done`;
  existing Freelancers flows in `tests/factions/test_flows_explores.py` (helper now draws by hand).
- **Card with a choice stays revealed.** `_choice_card_id` in
  `tests/test_exploration.py::test_human_one_planet_draws_by_hand_resolves_and_closes_with_done`
  and `test_human_two_planets_two_draws_both_cards_and_one_finish`.
- **Bot explorer / covered seat (a bot seat runs without a click).**
  `tests/test_exploration.py::test_bot_explorer_still_draws_and_closes_without_a_click`,
  `::test_seat_taken_over_by_a_bot_finishes_the_exploration`; the whole existing automatic-resume
  suite (`tests/test_exploration_resume.py`) runs on BOT seats and stays green, as do bot flows.
- **Save and load in the middle / open exploration of an old save.**
  `tests/test_exploration.py::test_save_and_load_in_the_middle_keeps_the_human_exploration`
  (GameState JSON round-trip via `model_dump_json`/`model_validate_json`, as `snapshots` does;
  the queue window shape of snapshot 90 plays by hand).
- **Undo in the middle.** `tests/test_exploration.py::test_undo_restores_an_open_human_exploration_that_goes_on`
  (undo restores the open queue state, human draws again).
- **Capacity check waits for Done, opens after it.**
  `tests/test_exploration.py::test_limits_wait_for_done_and_open_the_window_after_it`.
- **Offers that wait for the exploration wait for Done.**
  `tests/test_exploration.py::test_gain_control_offer_waits_until_done`
  (`triggers.waits_for_exploration` now also covers resolved planets while the window is open).
- **Automatic advance of a simple invasion waits for the exploration, then hands over.**
  `frontend/src/domains/invasion/InvasionPanelBody.test.tsx` `/auto-finishes a simple ESTABLISH once exploration resolves/`
  (still green) and `tests/test_exploration.py::test_api_flow_from_landing_through_exploration_to_end_of_turn`
  (commit -> next -> Draw/Resolve both -> Done -> next -> tactical end -> `/turn/end` to p2).
- **The notice is not duplicated for the explorer.** No Notifications edit (out of scope, T-0926);
  the window now stays (activeExploration non-null) until Done, which is the existing
  `exploring` suppression in `notices.ts` (`notices.test.ts` "the exploration window shows that
  card already"). No new test here because Notifications is out of scope.
- **Hidden cards / projections.** Unchanged: no visibility or schema change
  (`tests/test_exploration_resume.py` Distant Suns/visibility paths and `tests/test_activity.py` stay green).
- **Other players / Activity.** No `core/activity.py` or `core/offers.py` change (out of scope, T-0926);
  `tests/test_activity.py` stays green.

### Anti-vacuity

- Core manual-flow predicate: temporarily set `human_explorer` to `return False` in
  `src/core/exploration.py`; `uv run pytest -q tests/test_exploration.py -k "human or bot_explorer or taken_over or save_and_load or undo or limits or gain_control or api_flow"`
  -> 13 failed, 2 passed (e.g. `test_human_one_planet...` line 1083
  `assert ex is not None and ex.queue == [_CULT] and ex.current is None`;
  `test_human_two_planets...` line 1136; `test_human_frontier_token...` line 1182;
  `test_api_flow...` line 1450 `assert view["active"] is True and view["current"] is None`).
  Restored -> `uv run pytest -q tests/test_exploration.py` 59 passed.
- `triggers.waits_for_exploration`: temporarily restored the old `queue/current`-only return;
  `test_gain_control_offer_waits_until_done` failed at line 1397 `DID NOT RAISE ValueError`;
  restored -> green.
- Single-token `always` in `frontier_order` inputs: temporarily set `always=False`;
  `test_human_frontier_token_is_picked_on_the_map_and_not_drawn_itself` failed line 1182
  (`ex.current` was `ExploreCurrent(...)`, the token opened itself) and
  `test_human_frontier_fragments_open_the_next_order_after_a_settle` failed line 1250
  `StopIteration` (no second map pick); restored -> both green.
- Frontend strip: temporarily set `landingDone = false` in `InvasionPanelBody.tsx`;
  `npx vitest --run src/domains/invasion/InvasionPanelBody.test.tsx -t "draws no landing strip"`
  failed line 905 `expect(container).toBeEmptyDOMElement()` (the `_quick` box with
  `Land nothing` was rendered); restored -> 19 tests in that file green.
- Frontend exploration window cards: temporarily reverted the resolved list to the old
  `<b>planet</b><span>name - summary</span>` line; `ExplorationOverlay.test.tsx`
  `/shows the resolved cards/` failed line 184 `getByText("Hazardous Relic Fragment")` and
  `/shows one Done/` failed line 205 same; restored; then temporarily set the footer label to
  `Done exploring` -> `/shows one Done/` failed line 208 `getByRole("button", { name: "Done" })`.
  Restored -> `npx vitest --run src/domains/exploration src/domains/invasion src/domains/game-shell/components/TacticalActionWindow`
  169 passed.

### Changed files

- `src/core/exploration.py` - `human_explorer` condition (via `bot_seat.is_bot_seat`), manual
  draw/close for people, automatic flow only for bot/covered seats, auto-resolve of no-choice
  cards kept, frontier order for a person's last/next token.
- `src/core/hooks/explores.py` - frontier order condition for a person's single/waiting token and
  `always` input when only one token waits.
- `src/core/triggers.py` - `waits_for_exploration` covers the whole open exploration window
  (queue, current, pending gain, planet map, log) until Done.
- `frontend/src/domains/exploration/ExplorationOverlay.tsx` + `.module.css` - Draw per planet
  with deck names, resolved cards rendered as `CardFace` + fate line, one `Done`.
- `frontend/src/domains/exploration/ExplorationOverlay.test.tsx` - new window behaviour tests.
- `frontend/src/domains/invasion/InvasionPanelBody.tsx` - no landing strip while the committed
  landing waits for the automatic advance.
- `frontend/src/domains/invasion/InvasionPanelBody.test.tsx` - strip regression test.
- `docs/plans/notices-and-decisions.md`, `docs/UI_DECISIONS.md` (g), `docs/rules/R46.md` - rule
  with date T-0929.
- Tests updated only where the rule changed (automatic draw/close is now bot/covered-seat only):
  `tests/test_exploration.py` (`_state` seeds BOT seats for the old automatic tests; `_human_state`
  + 15 new human/risk tests), `tests/factions/test_flows_explores.py` (helper clicks Draw),
  `tests/factions/test_empyrean.py` (2 Multiverse Shift tests pick each token and close by hand),
  `tests/factions/test_flows_empyrean.py` (accepts the frontier order offer),
  `tests/factions/test_naaz.py` (`test_distant_suns_bez_mecha_nie` draws by hand),
  `tests/test_frontier_cards.py` (`test_mirage_is_placed_gained_and_ready` draws the chained
  planet by hand), `tests/test_technologies_actions.py` (Mirage branch draws the chained planet
  by hand). Assertions are not weaker; existing resume/API/rulings tests pass unchanged on bot seats.

### QA

- `uv run pytest -q -n 4 tests/test_exploration.py tests/test_invasion.py tests/test_bot_seat.py tests/test_activity.py tests/factions`
  -> 2614 passed in 420.34s.
- `uv run ruff check src tests` -> All checks passed.
- `uv run mypy src tests` -> Success: no issues found in 929 source files.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> passed (no output).
- `npx eslint src/domains/exploration src/domains/invasion src/domains/game-shell/components/TacticalActionWindow`
  -> passed (no output).
- `npx vitest --run src/domains/exploration src/domains/invasion src/domains/game-shell/components/TacticalActionWindow`
  -> 16 files, 169 tests passed.
- `npm run e2e -- tactical-flow.e2e.ts` -> **skipped** (the user runs Playwright later, per the brief).
- Extra: `npm run build` passed; whole `npx vitest --run` 552 files / 5057 tests passed, with 2
  unrelated pre-existing failures (`src/pages/fxGeometryViews.test.ts` and
  `src/pages/fxSheetsViews.test.ts` SyntaxError importing `../../scripts/...`; untouched).
- Extra: `tests/test_exploration_resume.py`, `tests/test_exploration_api.py`,
  `tests/rulings_general/test_rulings_exploration.py`, `tests/test_frontier_cards.py`,
  `tests/test_technologies_actions.py`, `tests/test_pax_exploration.py`,
  `tests/test_pax_gate_exploration_tech.py` -> all green in the runs above.

### Preview

- Running detached on `http://127.0.0.1:5343/game` (backend 8170), save
  `saves/t0867/t0929-5343.db` cut at snapshot 89 (pointer 89), scene `t0929` from
  `saves/t0867/t0929.seed.db` (both ignored/untracked).
- What to click: wait for the committed landing to advance -> the Exploration window of
  Corneeq/Resculon appears -> click `Draw` on Corneeq (Cultural) -> read the Cultural Relic
  Fragment and `Kept: Cultural Relic Fragment`, click `Draw` on Resculon -> read the second
  card -> click `Done`; the simple invasion then finishes by itself.
- Shots in `frontend/test-results/T-0929/`: `before-draw.png`, `after-first-card.png`,
  `both-cards.png` (2560x1440).

### Open questions

None.

### Attempt 2 — review findings

#### Fixed

1. **Guide ends when nothing waits, with no Done tip.** `useGuideWorld` now reads the shared
   exploration query (`useExploration(enabled, dataUpdatedAt)`) and sets `exploring` only while
   the view is still unfinished (`!view.done`: queued planet, revealed card or waiting frontier
   token). When only the Done click is left, `exploring` is false and the existing guide drops
   (or marks itself done); `guides.test.ts` also pins that the guide has no Done step.
2. **Human-explorer tests added (no production fault found in these paths).**
   - a) `tests/test_exploration.py::test_human_three_planets_are_drawn_in_the_players_order`.
   - b) `::test_human_same_card_for_two_planets_keeps_both_entries` (both log entries and both
     outcome entries kept, two copies discarded).
   - c) `::test_human_scanlink_exploration_draws_by_hand` (Scanlink offer queues the planet;
     the person draws and resolves; `finish` closes).
   - d) `::test_seat_covered_between_first_and_second_draw_continues_automatically` and
     `::test_seat_covered_with_a_choice_card_leaves_it_for_the_bot_engine`.
   - e) `::test_api_undo_and_save_load_between_two_human_draws` (API draw, `/undo`, draw again,
     resolve, close/reopen the persistent `EventStore`, second draw/resolve/finish; queue and
     log stay exact, no card duplicated or lost). Also `ExplorationOverlay.test.tsx` now covers
     the same resolved card for two planets as two entries.
3. **One draw writes one set of Activity facts.** Added
   `tests/test_activity.py::test_human_manual_draw_and_resolve_emit_one_set_of_reveal_facts`:
   the human draw commit emits one `explore_card` + one `card_revealed`, and the separate resolve
   commit repeats neither. It passes on the existing `activity.py` logic (`prev.card_id` guard).
4. **Missing explorer player counts as bot/engine.** `human_explorer` now requires the explorer
   player to exist in `state.players` (`player is not None and not is_bot_seat(player)`); test
   `::test_missing_explorer_player_is_not_treated_as_human`.
5. **Exploration query key no longer stale across snapshots.** `useExploration(enabled, stamp)`
   keys on `["exploration", stamp]` where `stamp` is `dataUpdatedAt` from `useGameState`, with
   `gcTime: 0`; both `ExplorationOverlay` and `useGuideWorld` pass it. New
   `frontend/src/domains/exploration/useExploration.test.tsx` proves a new snapshot gets a new key
   and shows no previous view while the fresh view is pending.
6. **Frontier order condition one helper.** New
   `exploration.needs_frontier_order(state, player_id=None)` is used by both `_next_frontier`
   and `hooks/explores._needs_frontier_order` (pure deduplication; existing frontier tests cover
   both bot and human paths).

`docs/tickets/QUEUE.md` T-0929 `Owns (files)` now includes
`frontend/src/domains/tutorial/guides/**` (item 1's files).

#### Older, not touched

- Dark Energy Tap / Exploration Probe / direct `start_frontier` callers.
- `src/core/triggers.py:1158` (`waits_for_exploration` scope).
- Older bot Finish bug.
- Frontier order with the DMZ card (known older issue).
- Bastion Liberate "later" (`bastion.py:263`).

#### Anti-vacuity

- Fix 1 (guide condition): temporarily restored
  `exploring = gameState?.activeExploration != null && myTurn` in `useGuideWorld.ts`; `npx vitest
  --run src/domains/tutorial/guides/useGuideWorld.test.tsx -t "ends the exploration guide"` failed at
  `src/domains/tutorial/guides/useGuideWorld.test.tsx:345:58` (`expected true to be false`).
  Restored -> 8 tests in that file pass.
- Fix 4 (missing player): temporarily restored
  `return not bot_seat.is_bot_seat(state.players.get(ex.player_id))`; `uv run pytest -q
  tests/test_exploration.py -k missing_explorer` failed at `tests/test_exploration.py:1659`
  (`assert not True`). Restored -> green.
- Fix 5 (query key): temporarily restored `queryKey: ["exploration"]`; `npx vitest --run
  src/domains/exploration/useExploration.test.tsx` failed at `useExploration.test.tsx:47`
  (`expected { active: true, ... } to be undefined`). Restored -> green.
- Faults under item 2: none found, no production change for those paths. Fix 6 is a pure refactor
  with unchanged behaviour (existing frontier tests cover both sides of the helper).

#### Changed files (Attempt 2)

- `src/core/exploration.py` — missing-player guard in `human_explorer`; shared
  `needs_frontier_order`.
- `src/core/hooks/explores.py` — uses `exploration.needs_frontier_order`.
- `tests/test_exploration.py` — 7 new human-explorer/API tests.
- `tests/test_activity.py` — new human draw/resolve Activity facts test.
- `frontend/src/domains/exploration/useExploration.ts` — snapshot-stamped query key + `gcTime: 0`.
- `frontend/src/domains/exploration/ExplorationOverlay.tsx` — passes `dataUpdatedAt`.
- `frontend/src/domains/exploration/useExploration.test.tsx` — new query-key test.
- `frontend/src/domains/exploration/ExplorationOverlay.test.tsx` — same-card-two-planets test.
- `frontend/src/domains/tutorial/guides/useGuideWorld.ts` — exploration guide ends when view `done`.
- `frontend/src/domains/tutorial/guides/useGuideWorld.test.tsx` — guide-ending test + query mock.
- `frontend/src/domains/tutorial/guides/guides.test.ts` — no Done step / guide ends test.
- `frontend/src/domains/tutorial/guides/types.ts` — `exploring` doc comment.
- `docs/tickets/QUEUE.md` — add tutorial guides to T-0929 `Owns (files)`.
- `docs/tickets/T-0929-the-explorer-sees-every-card.md` — this attempt.

#### QA (Attempt 2)

- `uv run pytest -q -n 4 tests/test_exploration.py tests/test_exploration_resume.py tests/test_frontier_cards.py tests/test_technologies_actions.py tests/test_activity.py tests/factions/test_flows_explores.py tests/test_tickets.py`
  -> 441 passed in 36.17s.
- `uv run ruff check <changed python files>` -> All checks passed.
- `uv run mypy <changed python files>` -> Success: no issues found in 11 source files.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> passed (no output).
- `cd frontend && npx eslint src/domains/exploration src/domains/invasion src/domains/tutorial`
  -> passed (no output).
- `cd frontend && npx vitest --run src/domains/exploration src/domains/invasion src/domains/tutorial --maxWorkers=3`
  -> 30 files, 299 tests passed.
- Skipped: Playwright, `npm run build`, full suite (brief); preview on 5343/8170 intentionally not
  restarted.

#### Open questions (Attempt 2)

None.

### Attempt 3 — review findings

#### Fixed

1. **Exploration query key is now the episode, not the snapshot.**
   `useExploration(gameId, open, enabled = open)` keys on `["exploration", gameId, episode]`
   where the episode stays the same from the moment `activeExploration` appears until it is
   gone. Inside the episode the previous view stays on screen while the overlay invalidation
   refreshes it (also after an undo); a new exploration, another game, or an undo before the
   exploration starts a different episode key. Overlay and guide pass the same `gameId` and
   `open`, share one query key, and cause one fetch per snapshot. `dataUpdatedAt` is no longer
   part of the key.
   Tests:
   - `ExplorationOverlay.episode.test.tsx`:
     - `keeps Hide, a chosen unsent option and the drawn cards across a snapshot` (new snapshot
       while hidden with a pending option; while the slow refetch runs the restore button and
       window local state stay; after restoring, pending option and drawn cards are still there).
     - `never shows old cards after an undo to before the exploration`
     - `never shows old cards in the next exploration`
     - `never shows old cards in another game`
   - `useExploration.test.tsx`: previous `undefined`-on-snapshot test replaced by
     `keeps the last view while a new snapshot refreshes inside one exploration`,
     `shares one query between the overlay and the guide, with one fetch per snapshot`,
     `gives the next exploration and another game their own cache entry`.
2. **Guide `exploring` is only the viewer's own exploration.**
   `useGuideWorld` now calls `useExploration(gameId, explorationOpen)` whenever
   `activeExploration` exists and sets `exploring` only when `explorationView?.done === false`
   and the view's explorer (`player`, faction or player-id key) matches the viewer's seat
   (`myId` / `me.faction`). Missing/failed view (`null`) is not exploring. Tests in
   `useGuideWorld.test.tsx`: `shows the exploration guide only for the viewer's own
   exploration` covers the viewer's own, another player's, a bot's during the viewer's turn,
   and a failed/not-loaded view; the existing guide-ending test still passes.
3. **Missing explorer closes cleanly on settle.** Two small guards in
   `src/core/exploration.py`: `ready_to_resume` treats an exploration whose `player_id` is not
   in `state.players` as due, and `_auto` clears `state.exploration` immediately without ever
   drawing, resolving or gaining anything. Test
   `tests/test_exploration.py::test_missing_explorer_settles_closed_without_drawing_or_gaining`
   settles such a state, asserts no card drawn/discarded, no planet gained, no outcome, and
   then plays on with a normal exploration. The existing
   `test_missing_explorer_player_is_not_treated_as_human` stays.
4. **Test helper and Activity test merge.** Added `_resolve_first` and `_draw_resolve` in
   `tests/test_exploration.py` and replaced the repeated draw/first-option/resolve/settle
   copies in the human tests. The draw-side reveal assertion now lives in
   `tests/test_activity.py::test_manual_resolve_does_not_repeat_the_reveal_facts` (real human
   draw then separate resolve); the separate `test_human_manual_draw_and_resolve_...` test was
   removed.

#### Anti-vacuity

- **1a (snapshot keeps the window mounted):** temporarily made `explorationEpisode` return a
  fresh `snapshot-N` per call (simulating the old snapshot key); `npx vitest --run
  src/domains/exploration/ExplorationOverlay.episode.test.tsx -t "keeps Hide"` failed at
  `ExplorationOverlay.episode.test.tsx:131` (`Unable to find an element with the text:
  Abandoned Keel`). Restored -> 4 tests in that file pass.
- **1b (new exploration / undo / another game never show old cards):** temporarily made
  `explorationEpisode` return the fixed id `"fixed"`; `...-t "never shows old cards"` failed
  the undo and next-exploration tests at their fresh-fetch waits (`:178` / `:199`, captured
  `:199` `toHaveBeenCalledTimes(2)` timeout). With the same fixed episode and `gameId` also
  dropped from the key, the another-game test failed at `:215` (`toHaveBeenCalledTimes(2)`).
  Restored -> all 4 episode tests pass.
- **2 (owner check/failed view):** temporarily restored `exploring = myTurn && explorationOpen
  && (explorationView == null || !explorationView.done)` in `useGuideWorld.ts`; `npx vitest
  --run src/domains/tutorial/guides/useGuideWorld.test.tsx -t "shows the exploration guide
  only"` failed at `useGuideWorld.test.tsx:377:58` (`expected true to be false`, another
  player's view). Restored -> 9 tests in that file pass.
- **3 (missing explorer settled closed):** temporarily removed both guards in
  `src/core/exploration.py`; `uv run pytest -q tests/test_exploration.py -k
  "missing_explorer_settles"` failed at `tests/test_exploration.py:1652`
  (`assert settled.exploration is None`, the automatic flow drew the card and left the
  exploration open). Restored -> green.

#### Changed files (Attempt 3)

- `frontend/src/domains/exploration/useExploration.ts` — episode key + `(gameId, open, enabled)`.
- `frontend/src/domains/exploration/ExplorationOverlay.tsx` — passes `gameId`, `explorationOpen`,
  `active`; no `dataUpdatedAt`.
- `frontend/src/domains/exploration/useExploration.test.tsx` — episode/no-second-fetch tests.
- `frontend/src/domains/exploration/ExplorationOverlay.episode.test.tsx` — new player-visible
  episode tests.
- `frontend/src/domains/tutorial/guides/useGuideWorld.ts` — same episode hook; explorer owner
  and `done === false`; failed/loading view false.
- `frontend/src/domains/tutorial/guides/useGuideWorld.test.tsx` — owner/bot/failed-view test.
- `src/core/exploration.py` — missing-explorer close guards.
- `tests/test_exploration.py` — `_resolve_first` / `_draw_resolve` helper, replaced copies;
  missing-explorer settle test.
- `tests/test_activity.py` — draw-side assertions merged into the manual resolve test.
- `docs/tickets/T-0929-the-explorer-sees-every-card.md` — this attempt.

#### QA (Attempt 3)

- `uv run pytest -q -n 4 tests/test_exploration.py tests/test_activity.py tests/factions/test_flows_explores.py tests/test_tickets.py`
  -> 352 passed in 20.88s.
- `uv run ruff check src/core/exploration.py tests/test_exploration.py tests/test_activity.py`
  -> All checks passed.
- `uv run mypy src/core/exploration.py tests/test_exploration.py tests/test_activity.py`
  -> Success: no issues found in 3 source files.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> passed (no output).
- `cd frontend && npx eslint src/domains/exploration src/domains/invasion src/domains/tutorial`
  -> passed (no output).
- `cd frontend && npx vitest --run src/domains/exploration src/domains/invasion src/domains/tutorial --maxWorkers=3`
  -> 31 files, 306 tests passed.
- Skipped: Playwright, `npm run build` (per brief). Preview not restarted.

#### Open questions (Attempt 3)

None.

### Attempt 4 - full-suite failures: a person draws by hand

#### The game first, then the test

1. **Preservation of Historical Sites (paid exploration): two real bugs, fixed.** Order for a
   person: mandatory question "Explore <planet> for N influence?" -> the answer pays -> Draw (free)
   -> card -> Done. Nothing is drawn or paid before the answer; after it the draw takes nothing more.
   - *Silent payment.* With two or more paid planets only the FIRST was asked about; the "yes" also
     paid for the next one (an ability that is still resolving is not triggered again, so the
     engine fell back to its automatic payment). Against the user decision 2026-12-08 ("each
     time"). Now two ability names take turns (`PAY_TO_EXPLORE` / `PAY_TO_EXPLORE_NEXT`), as the
     A/B pair of the Discretionary Spending menu does.
   - *Rest handled twice.* A planet the player cannot pay for was skipped on the spot, but the rest
     of the list then ran twice: a bot explored the free planet after it twice.
   - Older than T-0929; both also concerned bots.
2. **Shared Research (top voter's frontier token): real bug, fixed.** The top voter picks the token on
   the map also when they are neither the speaker nor the active player. But the speaker could
   continue the agenda while the card was revealed or Done was not clicked. Now
   `turn_flow.open_decisions_reason` waits for an open exploration: the next agenda, riders
   and every phase change. A bot seat explores without a click and holds nothing. The God-Mode phase
   skip clears an open exploration (before only the player skip did).
   In the UI the Council covers the map during the pick: "Decisions +1" and "Show board", the same
   as every other map decision of an agenda. No frontend change.
3. **Crown of Emphidia: game right.** Use (official: exhaust) -> Draw -> Tomb attaches itself -> Done ->
   purge at the start of the status phase. Only the click is new.
4. **Newly gained planet (R_invasion/notes/1): game right.** p1 explores Vefutii, by hand.

No test was moved to a bot seat. `draw_by_hand` (`tests/test_exploration.py`) asserts who is asked,
for exactly which planet, that nothing is revealed before the click, and that planet's card after it.

#### Audit: tests that passed without looking (now strict)

They accepted "some window is open OR some outcome exists":
`test_pax_agendas_4` (Preservation Against), `test_pax_agendas_2` (Minister of Exploration),
`test_pax_leaders_b` (Suffi An, 3 places), `factions/test_muaat` (Avernus), `factions/test_naaz`
(Garv and Gunn, Dart and Tai), `test_technologies_actions` (Scanlink), `test_rulings_ac_eco_planets`
(Mercenary Contract), `test_rulings_r_abilities_coex` (the controller explores: was a bot seat, now a
person).

Not changed: `tests/engine/test_legal_windows.py:1081` has the same loose assertion (`tests/engine` is
not in this QA). `test_deck_piles`, `test_exploration_resume`, `test_rulings_exploration` and
`test_frontier_cards` use the shared bot-seat `_state` on purpose (automatic flow).

#### Audit: callers of `start_exploration` / `queue_frontiers` / `start_frontier`

- Explorer may be another player, or it is an agenda: Swords to Plowshares (`agendas_pax`), Shared
  Research (`agendas_pax_3`), Preservation and Discretionary Spending (`agendas_pax_4`) - the
  agenda now waits. Suffi An (`mentak`), Garv and Gunn and Dart and Tai (`naaz`), Peace Accords
  (`xxcha`) - the end of the turn already waited (`end_turn`, turn-end window).
- Own action or activation: Multiverse Shift (`empyrean`), Stellar Genesis (`muaat`), Emphidia
  (`relics_events`), the legendary-planet control ability (`planets_legendary`), Scanlink
  (`technologies_actions`), Minister of Exploration (`agendas_pax_2`), invasion.
- `start_frontier` directly (Dark Energy Tap, Exploration Probe, Circlet of the Void, Minister of
  Exploration, Discretionary Spending): the card is revealed at once, without a separate Draw;
  Dark Energy Tap does so when the tactical action ends. Unchanged, see "Older, not touched" in
  Attempt 2.
- Discretionary Spending: while one player's exploration is open, the next player's "explore" purchase
  is refused with a message (nothing is paid) and works after the first player's Done. As before,
  but a person's window stays open longer.

#### Anti-vacuity (Attempt 4)

Each production line was changed back in the file, the tests run, the line restored; then green.

- Gate in `open_decisions_reason` off: `test_shared_research_holds_the_agenda_until_the_top_voter_is_done`
  `assert (200 == 422)`; `test_skip_closes_an_open_exploration_that_holds_the_normal_phase_change`
  `assert not True`.
- `skip_flow` without the clearing: the same skip test, `ValueError: An exploration is still open`.
- Second ability name off: `test_preservation_asks_about_every_paid_planet_in_turn`
  `assert [] == ['andeara']`; `test_preservation_pays_before_the_draw_and_never_twice`
  `['hercalor', 'tiamat'] == ['hercalor']`.
- Early return off: `test_preservation_planet_nobody_can_pay_for_does_not_repeat_the_rest`
  `['abyz', 'abyz'] == ['abyz']`.
- Automatic draw for a person back on: 15 of the changed tests fail (`assert [] == ['vefutii']` etc.).
- Map pick of a single token off: `test_shared_research_for_explores_a_frontier_token_in_an_anomaly`
  `StopIteration` (no pick offered).
- `test_shared_research_bot_top_voter_explores_without_a_click` guards unchanged bot behaviour; it was
  not run against a reverted line. The Suffi An copy and PAX card-case assertions were not in the
  reverted selection either.

#### Changed files (Attempt 4)

- `src/core/exploration.py`, `src/core/hooks/agendas_pax_4.py` - a question per paid planet; the rest once.
- `src/core/turn_flow.py`, `src/core/skip_flow.py` - an open exploration holds agenda and phase; skip clears it.
- `docs/rules/R46.md` - both rules.
- Tests: `test_exploration.py` (helper), `test_pax_agendas_2/3/4.py`, `test_pax_leaders_b.py`,
  `test_pax_relic_immunity.py`, `test_pax_relics_a.py`, `test_skip_flow.py`,
  `test_technologies_actions.py`, `factions/test_flows_absol.py` (2 API scenarios),
  `factions/test_muaat.py`, `factions/test_naaz.py`, `rulings_general/test_rulings_ac_eco_planets.py`,
  `rulings_general/test_rulings_cannon.py`, `rulings_general/test_rulings_r_abilities_coex.py`.

#### QA (Attempt 4)

- The six failing tests -> 6 passed.
- `uv run pytest -q -n 6 tests/test_exploration.py tests/test_pax_*.py tests/rulings_general tests/test_agenda*.py tests/factions/test_flows_explores.py tests/test_relics.py tests/test_tickets.py`
  -> 5300 passed. Two typing-only test edits came after it; both files were re-run in the next line.
- Neighbours (turn / phase / status / strategy / skip flow, offers, hooks, hidden information, wait
  reasons, exploration resume, frontier cards, absol / agendas / empyrean flows, muaat, naaz, flow
  coverage) -> 703 passed.
- `ruff check` and `mypy` on the 19 changed Python files -> clean.
- Skipped: frontend (unchanged), `tests/engine`, the full suite.

#### Open questions (Attempt 4)

None.
