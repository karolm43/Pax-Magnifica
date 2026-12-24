# Ticket Queue

Open work only. Finished rows, old order lists and block notes are in `QUEUE_HISTORY.md` (cleaned up 2026-12-23, user decision); nothing
there is a current instruction.

## Standing rules

- **v1 = official content only.** PAX is v1.1 and informational in `docs/audit/GATE.md`. Missing for v1: the queue below, the wider bot run
  (T-0830 step 3) and the user's own playtest of a full game (gate row F).
- **Designer authority.** The designer owns the look of the whole frontend and may fix visual defects outside the ticket (listed in `## Result`). Not
  allowed: behaviour, requests, backend, the z-index order, files of another running ticket. One designer at a time; the user judges the running game
  before tests and reviews.
- **Models (user, 2026-12-24)**: builder `claude-agent/opus#high` for every ticket (user, later the same day; the Muse Ember 1.1 trial is over, it stays the fallback for simple tickets when the Claude limit is near), designer `claude-agent/opus#high`, both reviews on `opencode-go/deepseek-v4.1-flash#high` (default in `.opencode/agents/`). The orchestrator reads risky hunks before the reviewer's verdict and notes in `## Result` what the review missed or got wrong. A ticket that fails two rework rounds gets one third round by Opus (`builder` on `claude-agent/opus#high`); if that fails too, it is `blocked`.
- **Free hand (user, 2026-12-24)**: the orchestrator may add tests, change tickets and write fix tickets for bugs that were found, and run full checks (`README.md`, `### Wider checks`). Tickets about reaction windows, hidden cards or
  privacy (T-0888, T-0890, T-0891, T-0892, T-0908) go to `builder` on `claude-agent/opus#high` from the start. Rules without a source, pushing and long bot games still need the user.
- **Desktop only.** No phone work and no phone checks.
- **Never touch the user's running game** (:8000, :5173, `saves/`); work on copies. Say so when a backend restart is needed.
- **Worktree** `..\pax-game-screen-proto` (branch `ui-refactor`): no reset, clean, stash or branch switch. Merge `main` into it before a designer starts.
- **Test budget (user, 2026-12-23)**, `README.md` `## Test budget`: Playwright once at the end of a ticket, reviewers run no tests, the full pytest
  suite before the commit of every ticket that changes `src/` (user, 2026-12-24). It wins over older wording in a ticket.
- **No long bot games (user, 2026-12-23)** until `greedy` is checked and improved: no arena or fuzz run over whole games, only the short runs a ticket
  names. The check is the set of positions from T-0896, the improvement is T-0899. After T-0899 the director asks the user before the first long run.
- **Line numbers in a ticket move.** The orchestrator checks them just before the ticket starts; known to be old: T-0841, T-0876, T-0884, T-0888, T-0890.
  When a ticket's prose and this file disagree about dependencies, this file wins.
- **T-0877 and T-0878 are merged into `main` (2026-12-24)**, `main` now holds the new scenes and the technology screen. Reactions move to the Decisions panel (`docs/plans/notices-and-decisions.md`, T-0906..T-0909); T-0890 and T-0891 wait for T-0908.
- **T-0904: look accepted (user, 2026-12-24)**, without opening the running battle (no browser at hand): step 9, reviews, QA, commit and merge may go. Nobody has listened to the
  cut in the war sun sound yet. Nobody else edits `frontend/src/domains/battle/**` until the merge. **T-0880 follows right after it** (user, 2026-12-24), before T-0866.
- **The user is away from the computer (2026-12-24)** and judges by screenshots shown in the chat of this app: when a designer ticket reaches its stop, the orchestrator opens 4 to 6 final
  shots (2560x1440) in its own session with one line each and waits for the verdict there. No preview servers until the user is back.
- **Bugs older than the ticket (user, 2026-12-24)**: they are not fixed in the ticket and do not block it. The reviewer lists them under `Older bugs`; the orchestrator puts them into the backlog with
  `file:line`, the director makes tickets of them. Exception: the ticket itself makes the old bug worse or cannot work without the fix.
- One e2e, full pytest or arena run at a time. `cardLore.ts` and `paxLore.ts` belong to the user.

## Order

| Step | Builder | Designer |
|---|---|---|
| 1 | T-0881: done | - |
| 2 | T-0885, T-0886, T-0887, T-0894, T-0896, T-0899, T-0902: done; full pytest was red in 3 guards, T-0903 fixed them; second full run green (12742 passed) | after T-0902 is merged into the worktree: `### Round 2` and `### Round 3` of T-0877 and T-0878, only there, not merged |
| 3 | T-0876, T-0900: done; T-0901 is free to start (the director's tickets are T-0906..T-0909) and runs in step 4; full pytest green on `56287890` (12758 passed, 112 skipped) | - |
| 4 | T-0840, T-0901, T-0910 (once T-0901 and T-0897 are committed), T-0906, T-0913, T-0914, T-0915, T-0888, T-0907, T-0841, T-0884, T-0895, one after the other; T-0897 beside them once T-0840 and T-0900 are committed | T-0877 |
| 5 | T-0889 as soon as T-0877 and T-0888 are committed; it goes before anything left of step 4; T-0905 once T-0878 is merged, then T-0911, neither beside another frontend ticket; T-0912 beside any ticket once T-0910 is committed (it only adds tests and a report) | T-0878, then T-0904, then T-0880 |
| 6 | T-0908 first (once T-0904, T-0906 and T-0907 are committed and `ui-refactor` is merged), then T-0890, T-0891, T-0892, T-0893 | T-0909 right after T-0908, T-0866 after T-0889 and T-0909, then T-0882 |
| 7 | T-0844; T-0830 step 3 after the long-games rule above is lifted | - |

Friends play online only after T-0884, T-0895 and T-0844. The creator of a table keeps full host rights while the user is testing (user, 2026-12-23). Specs: `docs/plans/reaction-windows.md` (T-0885..T-0887, T-0890..T-0893),
`docs/plans/promises-and-deals.md` (T-0888, T-0889, T-0866), `docs/plans/ui-refactor.md` (designer tickets), `docs/plans/online-beta.md` (T-0840, T-0841, T-0844, T-0884), `docs/plans/bot-architecture.md` (T-0896..T-0900), `docs/plans/battle-flight.md` (T-0904), `docs/plans/notices-and-decisions.md` (T-0906..T-0909).

## Active Queue

Paths: `GS/` = `frontend/src/domains/game-shell/components/GameScreen/`, `BHD/` = `.../BottomHandDock/`, `TC/` = `.../TurnControls/`, `AP/` = `.../ActivityPanel/`.
Two tickets run side by side only when their files are disjoint.

| Ticket | Owner | Depends on | Owns (files) | Status |
|---|---|---|---|---|
| T-0877 big scenes with the same hand: battle, invasion, large production, quick landing; reaction window; top bar with the best use of the planets (T-0883 merged) | designer | T-0876, T-0901 | `frontend/src/domains/{battle,invasion,production}/**` (look and layout), `BHD/**`, `TacticalActionWindow/**`, `GS/**`, `frontend/src/ds/FullscreenWindow*`, `frontend/e2e/**` selectors, `docs/UI_DECISIONS.md` (a), (h), `frontend/src/ds/STYLE.md` | done |
| T-0901 the Sabotage window names everything the player of the card had to announce | builder | T-0886, T-0876, T-0900 | `docs/rules/R53.md`, `src/core/{card_hold,game_state,reaction_pause,queued_plays}.py`, `src/api/web_game.py`, `BHD/windowStory*`, `frontend/src/entities/data/types.ts`, `tests/{test_card_hold,test_reaction_pause}.py` | done |
| T-0897 `planner`: a copy of greedy that plans an action and keeps to the plan; not in live games | builder | T-0840, T-0899, T-0900 (parallel with T-0888, T-0841, T-0884, T-0895) | `src/engine/{compute,evaluate}.py`, `+src/engine/{plan,prescore}.py`, `+src/engine/algorithms/planner.py`, `src/engine/algorithms/greedy.py` (shared helpers), `src/api/bot_runner.py`, `src/arena/{match,report}.py`, `assets/config/engine_config.json`, `docs/rules/R65.md`, `docs/bot/PLAN.md`, `tests/engine/{fuzz,test_compute,test_bot_runner,test_arena}.py`, `+tests/engine/{test_planner,test_plan}.py` | done |
| T-0840 bot covers a seat disconnected for 2 min, hands it back at once (R65 entry first) | builder | T-0876, T-0899 (parallel with T-0877) | `docs/rules/R65.md`, `src/core/bot_seat.py`, `+src/api/seat_takeover.py`, `src/api/connection_manager.py`, `src/api/app.py`, `src/api/bot_runner.py`, `src/core/activity.py`, `AP/describeActivity.tsx`, `+tests/test_seat_takeover.py`, `tests/test_activity.py` | done |
| T-0888 promises and private deals in the engine: promise cards, chat proposals, privacy, Activity | builder | T-0840 (Activity files; parallel with T-0877); runs in the worktree `..\pax-promises-lane` | `docs/rules/R47.md`, `+src/core/{promises,proposals}.py`, `src/core/{game_state,settle_labels,save_migrations,chat,transaction_table,visibility,activity}.py`, `+src/api/routers/promises.py`, `src/api/routers/chat.py`, `src/api/{app,web_players,bot_http}.py`, `src/api/schemas/**`, `AP/describeActivity.tsx`, `frontend/src/entities/data/activity.gen.ts` + tests | in progress |
| T-0841 finished-games history (server-written) + lobby panel | builder | T-0840, T-0888 (one builder at a time) | `src/api/accounts.py`, `+src/api/game_records.py`, `+src/api/routers/records.py`, `src/api/tables.py`, `+tests/test_game_records.py`, `+frontend/src/domains/account/HistoryPanel.tsx` (+ test), `frontend/src/pages/LobbyPage.tsx` | open |
| T-0884 seven server gaps closed before friends play online | builder | T-0840, T-0841, T-0894 | `src/api/{accounts,app,bundle,seats,lobby_draft,__main__}.py`, `src/api/routers/{accounts,audio,game,tables}.py`, `scripts/serve_public.ps1`, `docs/ONLINE_HOSTING.md`, `frontend/src/pages/LobbyPage.tsx`, `frontend/src/domains/game-shell/components/SpectatorPill*` + tests | open |
| T-0895 second code review: slow client, seat links after a kick, request size, table deleted at its start, test situations stay original | builder | T-0884 | `src/api/{connection_manager,context,commits,state_service,app,seats,bug_reports}.py`, `src/api/routers/{tables,network,lab,bug_report}.py`, `+tests/test_request_limits.py` + tests | open |
| T-0904 battle flight: ships with mass, thrusters, formations, attack runs behind the centre column, war sun through a new wormhole; one version, the user judges it running | designer | T-0877 **merged** (it changes the same flight files), T-0878; before T-0866, never beside another designer | `frontend/src/domains/battle/{patrols,manoeuvres,flightMath,flightDirector,fleetEntry,battleSound}*`, `BattleFleet*`, `BattleVolley*`, `BattleOverlay.module.css`, entrance timing of the faction looks there, `docs/ANIMATIONS.md`, `assets/extra/sfx/battle/SOURCES.md` + tests | done |
| T-0878 technology screen in the new style, same functions, painted backdrop | designer | T-0877; backdrop delivered: `assets/extra/tech1.jpeg` | `frontend/src/domains/technology/**` (look), `frontend/src/ds/STYLE.md`, `frontend/e2e/**` selectors | done |
| T-0905 Nekro takes its 3 command tokens in a plain window, not in the technology tree (user, 2026-12-24) | builder | T-0877, T-0878, T-0900 | `docs/rules/R62.md`, `src/core/{technology,research_offer}.py`, `src/core/strategy_cards/technology.py`, `src/engine/{legal,legal_strategy}.py`, `frontend/src/domains/technology/**`, `frontend/src/domains/strategy/cards/Technology.tsx`, `frontend/src/domains/offers/{ResearchOfferOverlay,TechPickField}.tsx`, `tests/factions/test*_nekro.py` | open |
| T-0910 old bugs found by the reviews: Lie in Wait shows hands before Sabotage, Checks and Balances outside the agenda phase, automatic payments that waste planets | builder | T-0901, T-0897 | `docs/rules/R53.md`, `src/core/hooks/{reactions_misc,agendas_laws}.py`, `src/core/{offer_inputs,expeditions,objective_progress,payment}.py`, `src/engine/{legal_strategy,legal_tactical}.py` + tests | done |
| T-0911 the second research in one window shows what the engine really accepts | builder | T-0905, T-0910; no other frontend ticket beside it | `src/core/strategy_cards/technology.py`, `src/api/routers/strategy.py`, `frontend/src/domains/strategy/cards/Technology.tsx`, `frontend/src/domains/technology/techModel*` + tests | open |
| T-0912 hunt for hidden bugs of four kinds: report and failing tests, no fixes | builder | T-0910; before T-0844; may run beside any ticket | `+tests/{test_hidden_information_walk,test_event_moment_walk,test_hidden_bugs_found}.py`, `+docs/audit/hidden_bugs/REPORT.md` | done |
| T-0913 one answer to "can the player pay": Mirror Computing and commodities counted the same in every gate, form and window | builder | T-0906, T-0912, T-0914 (both change calls in `src/core/hooks/**`); no other frontend ticket beside it; runs in the worktree `..\pax-backend-lane` | `src/core/{payment,offer_inputs,spend_forms}.py`, payment gates in `src/core/hooks/**`, `frontend/src/api/useActionCard.ts`, `frontend/src/domains/offers/DecisionFields.tsx`, `tests/test_central_points.py`, `+tests/test_payment_everywhere.py` | in progress |
| T-0914 breakthrough units (Corsair, Eidolon Maximum) keep their numbers everywhere | builder | T-0912; runs in the worktree `..\pax-backend-lane` | `src/core/{combat,capacity,movement,retreat,fleet_pool,production,capture,elimination,tactical,faction_components}.py`, calls in `src/core/hooks/**` and `src/engine/`, `+tests/test_breakthrough_units.py` | done |
| T-0915 four small old bugs: names of predictions, votes on the seats, parameters of a held card, a lost promissory note (PAX) | builder | T-0906, T-0912, T-0914 | `src/api/web_agenda.py`, `src/core/{visibility,agenda_tally}.py`, `frontend/src/domains/agenda/agendaView*` + tests | open |
| T-0906 a waiting reaction can be taken back; a reopened window lasts at least 6 s; an exploration card without a choice resolves itself | builder | T-0840, T-0901 | `docs/rules/R54.md`, `src/core/{queued_plays,reaction_window,reaction_pause,game_state,exploration}.py`, `src/api/routers/reaction_pause.py`, `src/api/web_game.py`, `frontend/src/entities/data/types.ts` + tests | done |
| T-0907 Activity names the component really used (Ssruu as Captain Mendosa) and explains every component on hover + guard | builder | T-0840, T-0888 | `src/core/activity.py`, `frontend/src/entities/data/activity.gen.ts`, `AP/{describeActivity,Named}.tsx`, `+AP/describeActivity.named.test.tsx`, `tests/{test_activity,factions/test_yssaril}.py` | open |
| T-0908 one notice says what happened, every reaction is asked in the Decisions panel; the top banner and `--banner-slot-h` are gone | builder | T-0901, T-0906, T-0907, T-0877 and T-0878 merged, T-0904; no other frontend ticket beside it | `frontend/src/domains/game-shell/components/Notifications/**`, `PhaseNoticePanel/**`, `BHD/**`, `AP/CardRevealBanner*`, `frontend/src/domains/offers/**`, `frontend/src/domains/dice/TableRoll*`, every file with `--banner-slot-h`, `AGENTS.md`, `docs/UI_DECISIONS.md` (e), `docs/rules/R54.md`, `frontend/e2e/**` | open |
| T-0909 look of the notice, the Decisions panel and Activity, as one piece | designer | T-0908; before T-0866, never beside another designer | `frontend/src/domains/game-shell/components/{Notifications,ActivityPanel}/**`, look of `frontend/src/domains/offers/{AbilityPrompts,DecisionColumn,ReactionDecision}*`, `frontend/src/shared/ui/DecisionFrame/**`, `frontend/src/ds/STYLE.md`, `docs/UI_DECISIONS.md` | open |
| T-0889 portrait menu (message, trade, promise, boost), promise cards and proposals on screen | builder | T-0877, T-0888 (parallel with T-0878) | `GS/{Seats,PlayerMenu}*`, `frontend/src/state/appStore.ts`, `TC/{TransactionModal,useTurnActions}*`, `BHD/BoostsButton.tsx` (open state), `frontend/src/domains/chat/**`, `frontend/src/domains/player/components/{PromiseCard,PlayerCardShared}/**`, `frontend/src/api/{boardQueries,useBoardEditor}.ts` and one new request file beside them, `+frontend/e2e/promises.e2e.ts` | open |
| T-0866 transaction rebuilt: partner from portrait cards, give / get table with small real cards, promises with a text | designer | T-0878, T-0889, T-0909 | `TC/{TransactionModal,TradingTable,transactionItems}*`, `BHD/HandCard*`, `CouncilWindow.tsx`, `strategy/cards/Trade.tsx`, `offers/TransactionOfferPrompt*`, `frontend/src/domains/cards/**`, look of `PromiseCard/**` and of proposals in `frontend/src/domains/chat/**`, `frontend/src/domains/tutorial/targets.ts`, `+frontend/e2e/trades.e2e.ts` | open |
| T-0890 boosts: missing effects, Now and Later, an answer to every request | builder | T-0885, T-0889, T-0908 (parallel with T-0866) | `docs/rules/R54.md`, `src/core/cooperative.py`, `src/core/hooks/{planets_legendary,relics_actions}.py`, `src/core/hooks/factions/{firmament,ghost,l1z1x,xxcha,nomad,hacan,argent,sol,letnev}.py`, `src/api/routers/boosts.py`, `src/api/state_service.py`, `src/engine/{legal_social,actions_social}.py`, `frontend/src/api/useBoosts.ts`, `BHD/BoostsButton*`, `offers/AbilityPrompts*` + tests | open |
| T-0891 combat waits for the owner of The Crown of Thalnos | builder | T-0877, T-0885, T-0890, T-0908 | `docs/rules/R59.md`, `src/core/{battle,battle_rerolls,game_state}.py`, `src/api/{state_service,routers/battle}.py`, `src/engine/legal_components.py`, `frontend/src/domains/battle/{BattleRelicTools,BattleCenter,battleStatus}*` + tests | open |
| T-0892 Heart of Ixth on every die: one shared step between a roll and its effect | builder | T-0888, T-0891 | `docs/rules/{R53,R59}.md`, `+src/core/roll_step.py`, `src/core/{dice,battle,battle_rerolls,space_cannon,invasion_bombard,combat_bombardment,movement,fracture,game_state,activity,visibility}.py`, roll sites in `src/core/hooks/**` (table in the ticket), `src/engine/{legal_components,actions_components}.py`, `AP/describeActivity.tsx`, `tests/test_activity.py`, `+tests/test_heart_of_ixth.py`, `+tests/test_roll_step_guard.py` | open |
| T-0893 Heart of Ixth is used by clicking a die on the 3D table | builder | T-0892 | `frontend/src/domains/dice/**`, `frontend/src/domains/battle/{BattleRelicTools,BattleCenter}*` | open |
| T-0880 table panels: Objectives and General joined, Player and Players in the style of the game screen | designer | T-0904 merged; before T-0866 (both edit `tutorial/targets.ts`), never beside T-0905 or T-0908; started 2026-12-24, look accepted by the user the same day; the whole list of technologies with their owners is added on the technology screen (accepted too), so `frontend/src/domains/{technology,search}/**` too | `frontend/src/domains/objectives/**`, `frontend/src/domains/game-shell/components/{GeneralArea,GeneralTechCatalog/**,PlayersTab,mainTabs}*`, `frontend/src/domains/player/components/PlayerTab/**`, `frontend/src/domains/navigation/mainTabStore.ts`, `frontend/src/pages/GameMapPage.tsx`, `frontend/src/domains/tutorial/{targets,tourSteps}.ts`, `frontend/e2e/**` selectors | done |
| T-0882 from the login to the first round: login, invite, online tables, lobby, game setup (T-0838 merged) | designer | T-0880, T-0841, T-0884 | `frontend/src/domains/setup/**` (look; not `GameIntro*`), `frontend/src/domains/network/LobbyBrowser*`, `frontend/src/pages/{LoginPage,InvitePage,LobbyPage}*`, `frontend/src/domains/account/**` (look), `frontend/src/ds/PageFrame*`, `frontend/e2e/**` selectors, `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md` | open |
| T-0844 online beta end-to-end (two browsers, invite, table, game, bot cover) | builder | T-0840, T-0882, T-0884, T-0895; never with another e2e or CPU-heavy run | `scripts/e2e_server.py`, `frontend/e2e/fixtures.ts`, `+frontend/e2e/online-beta.e2e.ts` | open |
| T-0830 wider official bot run, 3 and 4 players (step 3, the rest is done) | orchestrator | T-0885, T-0890, T-0892; a fresh yes from the user; CPU alone | `fuzz_reports/**` (runs only), `docs/audit/2026-12-20/ROW_D_RERUN.md`, `docs/audit/GATE.md` | open |

## Backlog

Ideas without a ticket: date - what - who asked.

- 2026-12-24 - Objectives page, older than T-0880: with PAX objectives the row shows the official text but the PAX threshold ("Spend 8 resources." beside `3/12`; "Have your flagship or a war sun" beside `0/2`,
  `src/core/objective_progress.py:1714`). Seen in the T-0880 preview (`before/early-objectives-2560.png`); not checked whether a real game shows it too.
- 2026-12-24 - Privacy guard that never runs: `src/core/player_fields.py:90` `assert_classification_complete` has no caller in `src/` or `tests/`; `breakthrough_flipped` and `ground_ship_pool` are in neither list.
  No leak seen (T-0914 review). Fix: classify both, call the guard from a test.
- 2026-12-24 - Objectives page, older than T-0880 (its reviews): lost points (Mutiny, Political Censure) have no tile in the race, so the tiles do not add up to the score (`src/api/web_points.py:277`, `max(net, 0)`);
  the search for a discarded agenda, relic or objective does not open its pile unless `browseDecks` is on (`DeckInspector.tsx:206`, `CardbackModal.tsx:35`); `eliminated` is always false (`src/api/web_players.py:488`).
- 2026-12-24 - Payments, older than T-0913 (its reviews; read from the code, not played): the expedition window counts a Mirror Computing trade good as 1 (`src/api/routers/thunders_edge.py:41`); Indoctrination's payment follows the cheapest unit, not
  the chosen one (`yin.py:280`); Munitions Reserves, the unlock of Keleres and The Sowing are offered with commodities only and then refused (`letnev.py:163`, `keleres.py:653`, `firmament.py:1369`); Reveal Prototype ignores the
  Doctor Sucaban discount in its gate (`reactions_combat.py:710`). One small ticket after T-0913.
- 2026-12-24 - Battle, small and older than T-0904: a volley that waits (queued behind another, or for the war sun) is lost when the window is hidden and shown again
  (`frontend/src/domains/battle/useBattleFx.ts`, `seen` starts at the current length); the dice result stays visible. `DiceTray.tsx:122-131` repaints the glow of the hits about 33 times a second
  during the whole volley, 60 ms would do. From the reviews of T-0904; fits T-0882.
- 2026-12-24 - Rare failure without a known cause: `tests/engine/test_bot_runner.py::test_two_greedy_bots_play_a_round_in_worker_processes` ended once with "max steps" (3000 steps without
  finishing a round), then passed 21 times. It may be a rare loop in a `greedy` game that depends on the hash seed or on time; the test should print the last moves when it fails - orchestrator, T-0897; fits T-0912.

- 2026-12-24 - Older bugs from the T-0901 reviews (for `director`, close to T-0910): the prediction form of a rider shows raw outcomes ("1" instead of Politics, law and objective
  aliases), `src/core/hooks/reactions_agenda.py:245` `_outcome_label` (done in T-0910); `HeldPlay.params` (now T-0915); the "units committed" window never names the units (`src/core/invasion.py:915` sends a dict nobody reads).

- 2026-12-24 - Technology window, data the backend does not send: Jol-Nar's Analytical (a prerequisite ignored for free is only a lowered `missing`, without a name) and the synergy
  of the PAX Quantumcore for all four colours (only the breakthrough pair arrives, so the window names only that pair) - designer, T-0878 Round 2.
- 2026-12-23 - Compare a fresh AsyncTI4 export with the one of 2026-12-02 (`data.local/asyncti4/`, never committed): what changed, how many finished games are new, enough
  for the model of phase 5 in `docs/plans/bot-architecture.md`? The user downloads it on 2026-12-24.
- 2026-12-23 - Offers in the Decisions column follow the server's order, so a required one can wait behind optional ones ("+3 more"); should required ones come
  first? - T-0867 Round 2, to decide with the user.
- 2026-12-21 - Agenda phase, status phase and exploration in style D (`docs/plans/ui-refactor.md` step 5b) - after the designer tickets above.
- 2026-12-20 - Lore of every copy of a card: `actionCardPool` and `deckPiles.entriesFromIds` show one copy's lore only - T-0767 follow-up.
- 2026-12-19 - "Start from a situation" dev menu (space combat against faction X, agenda Y, card Z in hand) on God-Mode, to test rare cards in 30 s - director. The card lab ("Try it" in the library) covers 14 action cards, no agendas, no relics (2026-12-23).
- 2026-12-19 - Conveniences: "your turn" notification in network games, hotkeys (end turn, pass, hand), "why can't I play this" on a greyed card,
  one-click "resume last game" - director.
- 2026-12-17 - Discordant Stars factions playable in PAX (34 factions with the Blue Reverie reworks); today they are only displayed - user.

## Parked

Not picked up until the user says so.

| Ticket | Why parked |
|---|---|
| T-0898 long arena run, `planner` against `greedy` | needs T-0897, and no long bot games until `greedy` is checked and improved (user, 2026-12-23) |
| T-0148 the 18 remaining faction and relic animations | polish, parked by the user 2026-12-11 |
