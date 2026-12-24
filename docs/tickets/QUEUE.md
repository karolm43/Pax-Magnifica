# Ticket Queue

Open work only. Finished rows, old order lists and block notes are in `QUEUE_HISTORY.md` (cleaned up 2026-12-23, user decision); nothing
there is a current instruction.

## Standing rules

- **v1 = official content only.** PAX is v1.1 and informational in `docs/audit/GATE.md`. Missing for v1: the queue below, the wider bot run
  (T-0830 step 3) and the user's own playtest of a full game (gate row F).
- **Designer authority.** The designer owns the look of the whole frontend and may fix visual defects outside the ticket (listed in `## Result`). Not
  allowed: behaviour, requests, backend, the z-index order, files of another running ticket. One designer at a time; the user judges the running game
  before tests and reviews.
- **Models (user, 2026-12-24)**: builder `opencode-go/muse-ember-1.1#high`, designer `claude-agent/opus#high`, both reviews back on `opencode-go/deepseek-v4.1-flash#high`
  (user, later on 2026-12-24; ends the Opus reviews of that day; it is the default in `.opencode/agents/`, so no model is passed). The orchestrator reads the risky hunks before the verdict of the reviewer and notes in
  `## Result` what the review missed or got wrong.
- **Desktop only.** No phone work and no phone checks.
- **Never touch the user's running game** (:8000, :5173, `saves/`); work on copies. Say so when a backend restart is needed.
- **Worktree** `..\pax-game-screen-proto` (branch `ui-refactor`): no reset, clean, stash or branch switch. Merge `main` into it before a designer starts.
- **Test budget (user, 2026-12-23)**, `README.md` `## Test budget`: Playwright once at the end of a ticket, reviewers run no tests, the full pytest
  suite once per step of `## Order` when its tickets are done. It wins over older wording in a ticket.
- **No long bot games (user, 2026-12-23)** until `greedy` is checked and improved: no arena or fuzz run over whole games, only the short runs a ticket
  names. The check is the set of positions from T-0896, the improvement is T-0899. After T-0899 the director asks the user before the first long run.
- **Line numbers in a ticket move.** The orchestrator checks them just before the ticket starts; known to be old: T-0841, T-0876, T-0884, T-0888, T-0890.
  When a ticket's prose and this file disagree about dependencies, this file wins.
- **Screens judged 2026-12-24 (user)**: T-0877 and T-0878 are accepted with corrections. The corrections are `### Round 2` in the copies of the two tickets **in the worktree**;
  do not edit those two files in `main` before the merge. The first versions and Round 2 stay there until the user has looked again; then the remaining steps follow the order below.
- **T-0877 judged again 2026-12-24 (user)**: Round 2 is liked; small corrections are `### Round 3` in the worktree copy, planet numbers = variant B. Its step 4 is dropped: reactions
  move to the Decisions panel. Settled by the user the same day: `docs/plans/notices-and-decisions.md`, tickets T-0906..T-0909. T-0901 may start; T-0890 and T-0891 wait for T-0908.
- **T-0878 judged again 2026-12-24 (user)**: small corrections, `### Round 3` in the worktree copy (symbols in a row instead of a number, techs counted apart, "Any colour" symbols instead
  of the strip). Starts when the designer is done with Round 3 of T-0877.
- **T-0877 accepted 2026-12-24 (user)**: Round 3 is liked, one small gap in the planet numbers is the last touch. Next for it: step 7 (tests), both reviews, QA, merge. Step 4 stays dropped.
- **T-0904 goes early (user asked for it 2026-12-24)**: it starts as soon as the running designer rounds of T-0877 (tokens) and T-0878 (last touches, tests) are finished, in the
  `ui-refactor` worktree on a commit of that state. It does not wait for the merge to `main`; still never beside another designer. T-0877 keeps to its tests, no more change of the flight files.
- **Night of 2026-12-23 (user)**: the designer prepares T-0877 and then a first version of T-0878 in the worktree, not merged; the user judges both in
  the morning. T-0889 and everything after it waits for that yes. A ticket that fails two rework rounds gets one third round by Opus
  (`builder` on `claude-agent/opus#high`); if that fails too, it is `blocked` and the independent work goes on.
- One e2e, full pytest or arena run at a time. `cardLore.ts` and `paxLore.ts` belong to the user.

## Order

| Step | Builder | Designer |
|---|---|---|
| 1 | T-0881: done | - |
| 2 | T-0885, T-0886, T-0887, T-0894, T-0896, T-0899, T-0902: done; full pytest was red in 3 guards, T-0903 fixed them; second full run green (12742 passed) | after T-0902 is merged into the worktree: `### Round 2` and `### Round 3` of T-0877 and T-0878, only there, not merged |
| 3 | T-0876, T-0900: done; T-0901 is free to start (the director's tickets are T-0906..T-0909) and runs in step 4; full pytest green on `56287890` (12758 passed, 112 skipped) | - |
| 4 | T-0840, T-0901, T-0906, T-0888, T-0907, T-0841, T-0884, T-0895, one after the other; T-0897 beside them once T-0840 and T-0900 are committed | T-0877 |
| 5 | T-0889 as soon as T-0877 and T-0888 are committed; it goes before anything left of step 4; T-0905 once T-0878 is merged, not beside another frontend ticket | T-0878, then T-0904 |
| 6 | T-0908 first (once T-0904, T-0906 and T-0907 are committed and `ui-refactor` is merged), then T-0890, T-0891, T-0892, T-0893 | T-0909 right after T-0908, T-0866 after T-0889 and T-0909, then T-0880, T-0882 |
| 7 | T-0844; T-0830 step 3 after the long-games rule above is lifted | - |

Friends play online only after T-0884, T-0895 and T-0844. The creator of a table keeps full host rights while the user is testing (user, 2026-12-23). Specs: `docs/plans/reaction-windows.md` (T-0885..T-0887, T-0890..T-0893),
`docs/plans/promises-and-deals.md` (T-0888, T-0889, T-0866), `docs/plans/ui-refactor.md` (designer tickets), `docs/plans/online-beta.md` (T-0840, T-0841, T-0844, T-0884), `docs/plans/bot-architecture.md` (T-0896..T-0900), `docs/plans/battle-flight.md` (T-0904), `docs/plans/notices-and-decisions.md` (T-0906..T-0909).

## Active Queue

Paths: `GS/` = `frontend/src/domains/game-shell/components/GameScreen/`, `BHD/` = `.../BottomHandDock/`, `TC/` = `.../TurnControls/`, `AP/` = `.../ActivityPanel/`.
Two tickets run side by side only when their files are disjoint.

| Ticket | Owner | Depends on | Owns (files) | Status |
|---|---|---|---|---|
| T-0881 end of an action and of the turn explain themselves: skipped steps named, effects headed "End of your turn", last button "Finish turn" | builder | T-0874, T-0879 (parallel with T-0875) | `frontend/src/domains/offers/OffersModal*`, `GameScreen/{Wheel.tsx,+Wheel.test.tsx}`, `TurnControls/{useTurnActions.ts,TurnControls*}`, `GameStatePanel*`, `ActivityPanel/describeActivity*`, `src/core/activity.py`, `tests/test_activity.py`, `frontend/src/domains/tutorial/coachHint*` | done (backend restart needed; the user has not looked at it yet) |
| T-0885 reaction windows: no timer in solo, one secret close moment in network, a window for every Sustain | builder | T-0881 | `docs/rules/{R53,R54}.md`, `src/core/{reaction_window,reaction_pause,card_hold,game_state,visibility,battle,cooperative}.py`, `src/api/state_service.py`, `src/api/web_game.py`, `src/api/routers/{reaction_pause,action_cards,reaction_settings}.py`, `src/api/schemas/setup.py`, `BHD/{ReactionPauseBanner,HeldPlayBanner,reactionWindowParts,useWindowCountdown}*`, `TC/ReactionSettings*`, `GS/Wheel*`, `frontend/src/domains/{settings,battle}/**`, `frontend/src/entities/data/types.ts` + tests | done (backend restart needed; the user has not looked at it yet) |
| T-0886 reaction windows say what happened, what you can play and what follows a pass | builder | T-0885 (parallel with T-0887) | `src/core/{reaction_pause,card_hold,game_state,visibility}.py`, `src/api/web_game.py`, `BHD/{ReactionPauseBanner,HeldPlayBanner,reactionPlayables,windowStory}*`, `AP/{RecentActivity,activityFilter}*`, `frontend/src/entities/data/types.ts` + tests | done (backend restart needed; the user has not looked at it yet) |
| T-0887 Hold returns to a closed window and opens fast; Undo reaches back through bots and the end of the turn | builder | T-0885 (parallel with T-0886) | `docs/rules/{R44,R53}.md`, `src/core/{hold_rewind,player_undo,action_cards}.py`, `src/api/routers/{hold,player_undo,action_cards}.py`, `BHD/{HoldControls,UndoControls}*`, `frontend/src/api/useActionCard.ts` + tests | done (backend restart needed; the user has not looked at it yet) |
| T-0894 own quiet interface sounds, one sound per action; old synth and sound sets removed | builder | T-0881, T-0885 (parallel with T-0886, T-0887) | `assets/extra/sfx/ui/**`, `frontend/src/shared/audio/**`, `frontend/src/domains/battle/battleSound*`, `frontend/src/pages/DevSoundsPage*`, `frontend/src/ds/{overlays.tsx,buttonClass.ts}`, `GS/{StrategyPick,Wheel}*`, `frontend/src/domains/map/components/ActivationConfirm*`, `TechnologyOverlay.tsx`, `RelicRevealWatcher.tsx`, `councilMotion.tsx`, `AbilityPrompts.tsx` (sound calls only), `src/api/routers/audio.py`, `scripts/{ui_sounds,render_ui_sounds}.py` + tests | done (backend restart needed; the user has not heard it yet) |
| T-0896 moves missing from the bot's list: votes, cargo, retreat, secondary after Perfect Synthesis; `greedy` tested on positions with an obvious move | builder | T-0885 (parallel with T-0886, T-0887, T-0894) | `src/engine/{legal,legal_tactical,legal_strategy}.py`, `src/core/strategic_action.py`, `tests/engine/{test_legal_choices,test_legal_windows}.py`, `+tests/engine/test_greedy_positions.py`, `tests/test_strategic_action.py` | done (backend restart needed) |
| T-0902 Auto pays without waste (production, research, objectives); the technology view knows every symbol you have | builder | T-0899 (parallel with T-0886) | `docs/rules/R33.md`, `src/core/{payment,production,objective_payment}.py`, `src/core/strategy_cards/technology.py`, `+frontend/src/utils/pickPlanets*`, `frontend/src/domains/production/productionMath*`, `frontend/src/domains/technology/techModel*`, `tests/{test_production,test_objective_progress}.py`, `tests/factions/test_yin.py` | done (backend restart needed; the user has not looked at it yet) |
| T-0903 three architecture guards red after step 2: bot seat, exhausted planets, Activity vocabulary | builder | T-0885, T-0887, T-0899 | `src/core/{bot_seat,player_undo,exhaust}.py`, `src/engine/algorithms/greedy.py`, `tests/{test_activity_contract,test_bot_seat}.py`, `tests/engine/test_greedy.py` | done (backend restart needed) |
| T-0876 no icons, emoji or arrows in text, whole game + guard | builder | T-0886, T-0887, T-0894, T-0902; no other frontend ticket beside it | `frontend/src/**` (icons in text only), `src/core/offer_inputs.py`, `src/core/hooks/{card_labels,card_previews}.py`, `src/core/hooks/factions/ralnel.py` + their tests, `+frontend/src/styles/noPictograms.test.ts`, `frontend/src/ds/STYLE.md` | done (backend restart needed) |
| T-0877 big scenes with the same hand: battle, invasion, large production, quick landing; reaction window; top bar with the best use of the planets (T-0883 merged) | designer | T-0876, T-0901 | `frontend/src/domains/{battle,invasion,production}/**` (look and layout), `BHD/**`, `TacticalActionWindow/**`, `GS/**`, `frontend/src/ds/FullscreenWindow*`, `frontend/e2e/**` selectors, `docs/UI_DECISIONS.md` (a), (h), `frontend/src/ds/STYLE.md` | open |
| T-0899 `greedy` judges fights, an open home, votes, production and command tokens better; all positions of T-0896 pass | builder | T-0896 (parallel with T-0876; never beside T-0840) | `src/engine/{evaluate,simulate,compute}.py`, `src/engine/algorithms/greedy.py`, `assets/config/engine_config.json`, `docs/rules/R65.md`, `tests/engine/{test_greedy,test_greedy_positions,test_simulate}.py`, `tests/test_engine_evaluate.py` | done (backend restart needed) |
| T-0901 the Sabotage window names everything the player of the card had to announce | builder | T-0886, T-0876, T-0900 | `docs/rules/R53.md`, `src/core/{card_hold,game_state,reaction_pause,queued_plays}.py`, `src/api/web_game.py`, `BHD/windowStory*`, `frontend/src/entities/data/types.ts`, `tests/{test_card_hold,test_reaction_pause}.py` | open |
| T-0900 a simulated move at least 3 times faster, same result | builder | T-0886, T-0887, T-0899 (parallel with T-0876; the benchmark runs with nothing heavy beside it) | `src/core/{rules_hooks,reaction_pause,movement,tactical}.py`, `src/arena/bench.py`, `docs/bot/ARENA.md`, `tests/test_rules_hooks.py`, `+tests/engine/test_simulation_speed_parity.py` | done (backend restart needed) |
| T-0897 `planner`: a copy of greedy that plans an action and keeps to the plan; not in live games | builder | T-0840, T-0899, T-0900 (parallel with T-0888, T-0841, T-0884, T-0895) | `src/engine/{compute,evaluate}.py`, `+src/engine/{plan,prescore}.py`, `+src/engine/algorithms/planner.py`, `src/engine/algorithms/greedy.py` (shared helpers), `src/api/bot_runner.py`, `src/arena/{match,report}.py`, `assets/config/engine_config.json`, `docs/rules/R65.md`, `docs/bot/PLAN.md`, `tests/engine/{fuzz,test_compute,test_bot_runner,test_arena}.py`, `+tests/engine/{test_planner,test_plan}.py` | open |
| T-0840 bot covers a seat disconnected for 2 min, hands it back at once (R65 entry first) | builder | T-0876, T-0899 (parallel with T-0877) | `docs/rules/R65.md`, `src/core/bot_seat.py`, `+src/api/seat_takeover.py`, `src/api/connection_manager.py`, `src/api/app.py`, `src/api/bot_runner.py`, `src/core/activity.py`, `AP/describeActivity.tsx`, `+tests/test_seat_takeover.py`, `tests/test_activity.py` | in progress |
| T-0888 promises and private deals in the engine: promise cards, chat proposals, privacy, Activity | builder | T-0840 (Activity files; parallel with T-0877) | `docs/rules/R47.md`, `+src/core/{promises,proposals}.py`, `src/core/{game_state,settle_labels,save_migrations,chat,transaction_table,visibility,activity}.py`, `+src/api/routers/promises.py`, `src/api/routers/chat.py`, `src/api/{app,web_players,bot_http}.py`, `src/api/schemas/**`, `AP/describeActivity.tsx`, `frontend/src/entities/data/activity.gen.ts` + tests | open |
| T-0841 finished-games history (server-written) + lobby panel | builder | T-0840, T-0888 (one builder at a time) | `src/api/accounts.py`, `+src/api/game_records.py`, `+src/api/routers/records.py`, `src/api/tables.py`, `+tests/test_game_records.py`, `+frontend/src/domains/account/HistoryPanel.tsx` (+ test), `frontend/src/pages/LobbyPage.tsx` | open |
| T-0884 seven server gaps closed before friends play online | builder | T-0840, T-0841, T-0894 | `src/api/{accounts,app,bundle,seats,lobby_draft,__main__}.py`, `src/api/routers/{accounts,audio,game,tables}.py`, `scripts/serve_public.ps1`, `docs/ONLINE_HOSTING.md`, `frontend/src/pages/LobbyPage.tsx`, `frontend/src/domains/game-shell/components/SpectatorPill*` + tests | open |
| T-0895 second code review: slow client, seat links after a kick, request size, table deleted at its start, test situations stay original | builder | T-0884 | `src/api/{connection_manager,context,commits,state_service,app,seats,bug_reports}.py`, `src/api/routers/{tables,network,lab,bug_report}.py`, `+tests/test_request_limits.py` + tests | open |
| T-0904 battle flight: ships with mass, thrusters, formations, attack runs behind the centre column, war sun through a new wormhole; one version, the user judges it running | designer | T-0877 **merged** (it changes the same flight files), T-0878; before T-0866, never beside another designer | `frontend/src/domains/battle/{patrols,manoeuvres,flightMath,flightDirector,fleetEntry,battleSound}*`, `BattleFleet*`, `BattleVolley*`, `BattleOverlay.module.css`, entrance timing of the faction looks there, `docs/ANIMATIONS.md`, `assets/extra/sfx/battle/SOURCES.md` + tests | open |
| T-0878 technology screen in the new style, same functions, painted backdrop | designer | T-0877; backdrop delivered: `assets/extra/tech1.jpeg` | `frontend/src/domains/technology/**` (look), `frontend/src/ds/STYLE.md`, `frontend/e2e/**` selectors | open |
| T-0905 Nekro takes its 3 command tokens in a plain window, not in the technology tree (user, 2026-12-24) | builder | T-0877, T-0878, T-0900 | `docs/rules/R62.md`, `src/core/{technology,research_offer}.py`, `src/core/strategy_cards/technology.py`, `src/engine/{legal,legal_strategy}.py`, `frontend/src/domains/technology/**`, `frontend/src/domains/strategy/cards/Technology.tsx`, `frontend/src/domains/offers/{ResearchOfferOverlay,TechPickField}.tsx`, `tests/factions/test*_nekro.py` | open |
| T-0906 a waiting reaction can be taken back; a reopened window lasts at least 6 s; an exploration card without a choice resolves itself | builder | T-0840, T-0901 | `docs/rules/R54.md`, `src/core/{queued_plays,reaction_window,reaction_pause,game_state,exploration}.py`, `src/api/routers/reaction_pause.py`, `src/api/web_game.py`, `frontend/src/entities/data/types.ts` + tests | open |
| T-0907 Activity names the component really used (Ssruu as Captain Mendosa) and explains every component on hover + guard | builder | T-0840, T-0888 | `src/core/activity.py`, `frontend/src/entities/data/activity.gen.ts`, `AP/{describeActivity,Named}.tsx`, `+AP/describeActivity.named.test.tsx`, `tests/{test_activity,factions/test_yssaril}.py` | open |
| T-0908 one notice says what happened, every reaction is asked in the Decisions panel; the top banner and `--banner-slot-h` are gone | builder | T-0901, T-0906, T-0907, T-0877 and T-0878 merged, T-0904; no other frontend ticket beside it | `frontend/src/domains/game-shell/components/Notifications/**`, `PhaseNoticePanel/**`, `BHD/**`, `AP/CardRevealBanner*`, `frontend/src/domains/offers/**`, `frontend/src/domains/dice/TableRoll*`, every file with `--banner-slot-h`, `AGENTS.md`, `docs/UI_DECISIONS.md` (e), `docs/rules/R54.md`, `frontend/e2e/**` | open |
| T-0909 look of the notice, the Decisions panel and Activity, as one piece | designer | T-0908; before T-0866, never beside another designer | `frontend/src/domains/game-shell/components/{Notifications,ActivityPanel}/**`, look of `frontend/src/domains/offers/{AbilityPrompts,DecisionColumn,ReactionDecision}*`, `frontend/src/shared/ui/DecisionFrame/**`, `frontend/src/ds/STYLE.md`, `docs/UI_DECISIONS.md` | open |
| T-0889 portrait menu (message, trade, promise, boost), promise cards and proposals on screen | builder | T-0877, T-0888 (parallel with T-0878) | `GS/{Seats,PlayerMenu}*`, `frontend/src/state/appStore.ts`, `TC/{TransactionModal,useTurnActions}*`, `BHD/BoostsButton.tsx` (open state), `frontend/src/domains/chat/**`, `frontend/src/domains/player/components/{PromiseCard,PlayerCardShared}/**`, `frontend/src/api/{boardQueries,useBoardEditor}.ts` and one new request file beside them, `+frontend/e2e/promises.e2e.ts` | open |
| T-0866 transaction rebuilt: partner from portrait cards, give / get table with small real cards, promises with a text | designer | T-0878, T-0889, T-0909 | `TC/{TransactionModal,TradingTable,transactionItems}*`, `BHD/HandCard*`, `CouncilWindow.tsx`, `strategy/cards/Trade.tsx`, `offers/TransactionOfferPrompt*`, `frontend/src/domains/cards/**`, look of `PromiseCard/**` and of proposals in `frontend/src/domains/chat/**`, `frontend/src/domains/tutorial/targets.ts`, `+frontend/e2e/trades.e2e.ts` | open |
| T-0890 boosts: missing effects, Now and Later, an answer to every request | builder | T-0885, T-0889, T-0908 (parallel with T-0866) | `docs/rules/R54.md`, `src/core/cooperative.py`, `src/core/hooks/{planets_legendary,relics_actions}.py`, `src/core/hooks/factions/{firmament,ghost,l1z1x,xxcha,nomad,hacan,argent,sol,letnev}.py`, `src/api/routers/boosts.py`, `src/api/state_service.py`, `src/engine/{legal_social,actions_social}.py`, `frontend/src/api/useBoosts.ts`, `BHD/BoostsButton*`, `offers/AbilityPrompts*` + tests | open |
| T-0891 combat waits for the owner of The Crown of Thalnos | builder | T-0877, T-0885, T-0890, T-0908 | `docs/rules/R59.md`, `src/core/{battle,battle_rerolls,game_state}.py`, `src/api/{state_service,routers/battle}.py`, `src/engine/legal_components.py`, `frontend/src/domains/battle/{BattleRelicTools,BattleCenter,battleStatus}*` + tests | open |
| T-0892 Heart of Ixth on every die: one shared step between a roll and its effect | builder | T-0888, T-0891 | `docs/rules/{R53,R59}.md`, `+src/core/roll_step.py`, `src/core/{dice,battle,battle_rerolls,space_cannon,invasion_bombard,combat_bombardment,movement,fracture,game_state,activity,visibility}.py`, roll sites in `src/core/hooks/**` (table in the ticket), `src/engine/{legal_components,actions_components}.py`, `AP/describeActivity.tsx`, `tests/test_activity.py`, `+tests/test_heart_of_ixth.py`, `+tests/test_roll_step_guard.py` | open |
| T-0893 Heart of Ixth is used by clicking a die on the 3D table | builder | T-0892 | `frontend/src/domains/dice/**`, `frontend/src/domains/battle/{BattleRelicTools,BattleCenter}*` | open |
| T-0880 table panels: Objectives and General joined, Player and Players in the style of the game screen | designer | T-0866 | `frontend/src/domains/objectives/**`, `frontend/src/domains/game-shell/components/{GeneralArea,GeneralTechCatalog/**,PlayersTab,mainTabs}*`, `frontend/src/domains/player/components/PlayerTab/**`, `frontend/src/domains/navigation/mainTabStore.ts`, `frontend/src/pages/GameMapPage.tsx`, `frontend/src/domains/tutorial/{targets,tourSteps}.ts`, `frontend/e2e/**` selectors | open |
| T-0882 from the login to the first round: login, invite, online tables, lobby, game setup (T-0838 merged) | designer | T-0880, T-0841, T-0884 | `frontend/src/domains/setup/**` (look; not `GameIntro*`), `frontend/src/domains/network/LobbyBrowser*`, `frontend/src/pages/{LoginPage,InvitePage,LobbyPage}*`, `frontend/src/domains/account/**` (look), `frontend/src/ds/PageFrame*`, `frontend/e2e/**` selectors, `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md` | open |
| T-0844 online beta end-to-end (two browsers, invite, table, game, bot cover) | builder | T-0840, T-0882, T-0884, T-0895; never with another e2e or CPU-heavy run | `scripts/e2e_server.py`, `frontend/e2e/fixtures.ts`, `+frontend/e2e/online-beta.e2e.ts` | open |
| T-0830 wider official bot run, 3 and 4 players (step 3, the rest is done) | orchestrator | T-0885, T-0890, T-0892; a fresh yes from the user; CPU alone | `fuzz_reports/**` (runs only), `docs/audit/2026-12-20/ROW_D_RERUN.md`, `docs/audit/GATE.md` | open |

## Backlog

Ideas without a ticket: date - what - who asked.

- 2026-12-24 - Second research in one go (`afterFirstResearch` in `frontend/src/domains/technology/techModel.ts`), older than T-0878: a technology that becomes reachable with a planet
  only after the first pick stays `locked`; Brother Omar's infantry and Riftmeld are still offered when the first pick spent the last unit (the view sends no count); Psychoarchaeology
  as the first pick does not open the exhausted planets for the second - reviews of T-0878, read in the code only.
- 2026-12-24 - Technology window, data the backend does not send: Jol-Nar's Analytical (a prerequisite ignored for free is only a lowered `missing`, without a name) and the synergy
  of the PAX Quantumcore for all four colours (only the breakthrough pair arrives, so the window names only that pair) - designer, T-0878 Round 2.
- 2026-12-24 - Possible bug, official Checks and Balances "Against", needs a ticket and a check of the ruling (`C_agendas.md`): `_checks_ready` (`src/core/hooks/agendas_laws.py:223`)
  answers every "planets readied" event, of any player and in any phase. After Executive Order its effect may wait until the next agenda phase, so a ready from
  Diplomacy could set it off early. Read in the code only, not reproduced - reviews of T-0903.
- 2026-12-24 - Leftovers of the T-0902 reviews, needs a ticket: five more pickers still pay largest first and can waste planets (`src/core/offer_inputs.py:789`, `:946`,
  `src/core/expeditions.py:156`, `src/engine/legal_strategy.py:346`, `legal_tactical.py:1239`; bot choices change, own engine tests), and `mixed_spend_plan`
  (`src/core/objective_progress.py:685`) ignores the surplus. With Psychoarchaeology the second research marks planets of the first one as not usable
  (`techModel.ts` `afterFirstResearch`); best fixed before T-0878 shows the symbols - reviews.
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
