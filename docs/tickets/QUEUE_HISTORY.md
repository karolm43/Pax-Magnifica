# QUEUE history

Older queue rows and session notes moved out of `docs/tickets/QUEUE.md` on 2026-12-19 (T-0725) and 2026-12-23. Newest first. Ticket files live in `docs/tickets/T-*.md`.

## Done Active Queue rows

| Ticket | Owner | Depends on | Owns (files) | Status |
|---|---|---|---|---|
| T-0926 Activity beside the map says which exploration card was drawn and what else happened; the card of an Ingress token no longer flickers (user, 2026-12-25) | builder | T-0907, T-0908; before T-0909, beside T-0905, T-0921 and T-0925 | `GS/Log*`, `AP/**`, `frontend/src/domains/game-shell/components/Notifications/notices*`, `frontend/src/domains/map/components/Token*`, `frontend/src/ds/overlays*`, `frontend/src/shared/ui/SmoothPopover*`, `frontend/e2e/popover-scale.e2e.ts`, `src/core/{offers,activity}.py`, `tests/test_activity.py`, `tests/factions/test*_yssaril.py` | done |
| T-0929 the explorer draws and sees every exploration card (one Draw per planet, the card stays open to read), and no thin red strip in the invasion before it (user, 2026-12-25) | builder | beside T-0926 and T-0928 | `src/core/exploration.py`, `frontend/src/domains/exploration/**`, `frontend/src/domains/invasion/InvasionPanelBody*`, `frontend/src/domains/game-shell/components/TacticalActionWindow/**`, `tests/test_exploration.py`, `docs/plans/notices-and-decisions.md`, `docs/UI_DECISIONS.md` (g) | done |
| T-0935 four tests that fail only under load; "max steps" says which moves repeat | builder | beside everything, but no other full run at the same time | `frontend/src/domains/battle/manoeuvres.test.ts`, `tests/{test_serve_public,test_tables}.py`, `tests/engine/test_bot_runner.py` | done |
| T-0905 Nekro takes its 3 command tokens in a plain window, not in the technology tree (user, 2026-12-24) | builder | T-0877, T-0878, T-0900, T-0908, T-0916 | `docs/rules/R62.md`, `src/core/{technology,research_offer}.py`, `src/core/strategy_cards/technology.py`, `src/engine/{legal,legal_strategy}.py`, `frontend/src/domains/technology/**`, `frontend/src/domains/strategy/cards/Technology.tsx`, `frontend/src/domains/offers/{ResearchOfferOverlay,TechPickField}.tsx`, `tests/factions/test*_nekro.py` | done |
| T-0924 small faults before the game: ships cover the suggested colours in the colour picker (user, 2026-12-25), pictures wait for the preload, the start screen jumps, ships without numbers, custom clock, a seat that changes hands | builder | T-0882; not beside T-0921 | `frontend/src/pages/StartScreen*`, `frontend/src/domains/setup/**`, `frontend/src/domains/account/AccountScene*` | done |
| T-0930 the status phase stops at the revealed objective until "Continue"; no hand icon in the question about passing (user, 2026-12-25) | designer (Astra) | not beside another change of the status phase panel | `frontend/src/domains/game-shell/components/StatusPhasePanel/**`, `TC/{TurnDialogs,TurnControls}*` (icon only) | done |
| T-0931 no text in the animations of T-0148 (user, 2026-12-25) | designer (Astra) | T-0148; after T-0930 in the same worktree | `frontend/src/shared/ui/SignatureMarks/**`, `KeyMoments/CardSignature*`, `frontend/src/domains/map/components/layers/MahactFxMarks*`, `docs/rules/R64.md` 64.4 and 64.5, `docs/ANIMATIONS_LORE.md` | done |
| T-0925 boxes side by side line up: the points under the map, Objectives, one look over the other pages; Player page: figure, command sheet, breakthrough, Army strength (user, 2026-12-25) | designer | T-0880; before T-0909 | `frontend/src/domains/objectives/**`, `frontend/src/domains/player/**`, `frontend/src/domains/game-shell/components/layouts/BoardHud*`, layout of other pages that no running ticket owns, `docs/UI_DECISIONS.md` | done |
| T-0928 Ahk Ravin transports units with the swapped ships, in a window that says what to do (user, 2026-12-25, serious) | builder | beside T-0905, T-0921, T-0925, T-0926, T-0927 | `src/core/hooks/factions/crimson.py`, `src/core/offer_inputs.py`, `frontend/src/domains/offers/{UnitMovesField,DecisionFields}*`, `frontend/src/domains/map/components/hooks/useUnitDrag*`, `frontend/src/domains/map/components/{UnitStack/**,MultiSelectHud*}`, `tests/factions/test*_crimson.py` | done |
| T-0921 an admin at somebody else's table is an ordinary player, not a second host, and sees no hidden cards | builder | T-0895; before T-0844 | `src/api/{app,seats,actor}.py`, `src/api/routers/{network,tables,lobby_milty}.py`, the places in `frontend/src/domains/{network,account}/**` and `frontend/src/pages/**` that read `host` + tests | done |
| T-0927 a click on a system opens the small menu again (Activate system / System details), outside your turn only System details (user, 2026-12-25) | builder | T-0867; beside T-0905, T-0921, T-0925, T-0926 | `frontend/src/domains/map/components/{ActivationConfirm,MapTile}*`, `frontend/src/domains/map/useConfirmAndActivate.ts`, `frontend/src/shared/ui/ContextMenu/**`, texts in `frontend/src/domains/tutorial/**`, `frontend/e2e/{tactical-flow,move-ships}.e2e.ts`, `docs/UI_DECISIONS.md` (b) | done |
| T-0148 review of the old animations and the frozen faction and relic signatures, on GPT-6.3 Astra | designer | part 1: -; part 2: T-0917 (beside any ticket; own worktree) | `KeyMoments/{signatureFx,heroBoardFx,heroBattleFx,keyMoments}*`, `KeyMoments/KeyMomentStage*`, `frontend/src/shared/ui/SignatureMarks/**`, `frontend/src/domains/map/components/layers/*Fx*`, `frontend/src/domains/battle/BattleSignatureFx*`, `frontend/src/pages/Dev{Fx,SceneFx}Page*`, `frontend/src/domains/battle/**` (look and flight; nobody else is there before T-0891), new files of its own, `docs/rules/R64.md` 64.5, `docs/ANIMATIONS_LORE.md` | done |
| T-0908 one notice says what happened, every reaction is asked in the Decisions panel; the top banner and `--banner-slot-h` are gone | builder | T-0901, T-0906, T-0907, T-0877 and T-0878 merged, T-0904; no other builder in `frontend/` beside it (T-0882 and T-0148 may run) | `frontend/src/domains/game-shell/components/Notifications/**`, `PhaseNoticePanel/**`, `BHD/**`, `AP/CardRevealBanner*`, `frontend/src/domains/offers/**`, `frontend/src/domains/dice/TableRoll*`, every file with `--banner-slot-h`, `AGENTS.md`, `docs/UI_DECISIONS.md` (e), `docs/rules/R54.md`, `frontend/e2e/**` | done |
| T-0882 from the login to the first round: login, invite, online tables, lobby, game setup (T-0838 merged) | designer | T-0880, T-0841, T-0884 (may run beside T-0908) | `frontend/src/domains/setup/**` (look; not `GameIntro*`), `frontend/src/domains/network/LobbyBrowser*`, `frontend/src/pages/{LoginPage,InvitePage,LobbyPage}*`, `frontend/src/domains/account/**` (look), `frontend/src/ds/PageFrame*`, `frontend/e2e/**` selectors, `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md` | done |
| T-0895 second code review: slow client, seat links after a kick, request size, table deleted at its start, test situations stay original | builder | T-0884 | `src/api/{connection_manager,context,commits,state_service,app,seats,bug_reports}.py`, `src/api/routers/{tables,network,lab,bug_report}.py`, `+tests/test_request_limits.py` + tests | done |
| T-0889 portrait menu (message, trade, promise, boost), promise cards and proposals on screen | builder | T-0877, T-0888 (parallel with T-0878) | `GS/{Seats,PlayerMenu}*`, `frontend/src/state/appStore.ts`, `TC/{TransactionModal,useTurnActions}*`, `BHD/BoostsButton.tsx` (open state), `frontend/src/domains/chat/**`, `frontend/src/domains/player/components/{PromiseCard,PlayerCardShared}/**`, `frontend/src/api/{boardQueries,useBoardEditor}.ts` and one new request file beside them, `+frontend/e2e/promises.e2e.ts` | done |
| T-0915 four small old bugs: names of predictions, votes on the seats, parameters of a held card, a lost promissory note (PAX) | builder | T-0906, T-0912, T-0914 | `src/api/web_agenda.py`, `src/core/{visibility,agenda_tally}.py`, `frontend/src/domains/agenda/agendaView*` + tests | done |
| T-0916 older payment faults: expedition window, Indoctrination, cards offered with commodities only, Lazax Gate Folding (PAX), Malevolency, Titan Prototype | builder | T-0913; not beside T-0905 | `src/api/routers/thunders_edge.py`, `src/core/hooks/{reactions_combat,relics_actions}.py`, `src/core/hooks/factions/{yin,letnev,keleres,firmament,winnu}.py`, `src/core/{promissory_play,rules_hooks}.py`, `src/engine/legal.py`, `tests/test_payment_everywhere.py` | done |
| T-0920 every Playwright scenario starts from a clean server (8 failures of the night run of 2026-12-25) | builder | -; as soon as a worktree is free, before step 2 | `frontend/e2e/{fixtures,tacticalScenario,tools.e2e,move-ships.e2e,tactical-flow.e2e}.ts` | done |
| T-0923 the server tells the lobby which default map and centre tile a new game gets (from the review of T-0882, which waits for it) | builder | - | `src/api/schemas/setup.py`, `src/api/routers/game.py`, `frontend/src/api/useNewGame.ts`, `+tests/test_engine_config.py` | done |
| T-0918 the Player page looks like the printed faction board: portrait on a scene, home planets, unit boxes with character | designer | T-0880; T-0919 before its final shots (beside T-0889 and T-0907); before T-0882, never beside another Opus designer | `frontend/src/domains/player/components/PlayerTab/**`, `frontend/src/domains/setup/FactionBackdrop*` (shared helper), `frontend/src/styles/rawColourBaseline.json`, `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md` | done |
| T-0884 seven server gaps closed before friends play online | builder | T-0840, T-0841, T-0894 | `src/api/{accounts,app,bundle,seats,lobby_draft,__main__}.py`, `src/api/routers/{accounts,audio,game,tables}.py`, `scripts/serve_public.ps1`, `docs/ONLINE_HOSTING.md`, `frontend/src/pages/LobbyPage.tsx`, `frontend/src/domains/game-shell/components/SpectatorPill*` + tests | done |
| T-0907 Activity names the component really used (Ssruu as Captain Mendosa) and explains every component on hover + guard | builder | T-0840, T-0888 | `src/core/activity.py`, `frontend/src/entities/data/activity.gen.ts`, `AP/{describeActivity,Named}.tsx`, `+AP/describeActivity.named.test.tsx`, `tests/{test_activity,factions/test_yssaril}.py` | done |
| T-0917 engine notes for the animations of Memoria I and II and of the Eidolon | builder | - (beside any ticket without `movement.py`) | `src/core/{movement,movement_paths}.py`, `src/core/hooks/factions/{nomad,naaz}.py`, `tests/factions/{test_nomad,test_naaz*}.py` | done |
| T-0919 planets that are not spheres and space stations are cut out along their real shape | builder | - (beside T-0889, T-0907, T-0918) | `+scripts/gen_planet_outlines.py`, `frontend/src/entities/lookup/planetTileArt*`, `frontend/src/entities/data/planet{ArtRadius,Outlines}.json`, `+frontend/src/shared/ui/PlanetGlobe/**`, `frontend/src/domains/setup/{GameIntro,introDossier}*`, `frontend/src/domains/invasion/Invasion{Fx,PlanetCard}*`, `frontend/src/domains/player/components/PlanetCard/planetTileBackground*` | done |
| T-0841 finished-games history (server-written) + lobby panel | builder | T-0840, T-0888 (one builder at a time) | `src/api/accounts.py`, `+src/api/game_records.py`, `+src/api/routers/records.py`, `src/api/tables.py`, `+tests/test_game_records.py`, `+frontend/src/domains/account/HistoryPanel.tsx` (+ test), `frontend/src/pages/LobbyPage.tsx` | done |
| T-0877 big scenes with the same hand: battle, invasion, large production, quick landing; reaction window; top bar with the best use of the planets (T-0883 merged) | designer | T-0876, T-0901 | `frontend/src/domains/{battle,invasion,production}/**` (look and layout), `BHD/**`, `TacticalActionWindow/**`, `GS/**`, `frontend/src/ds/FullscreenWindow*`, `frontend/e2e/**` selectors, `docs/UI_DECISIONS.md` (a), (h), `frontend/src/ds/STYLE.md` | done |
| T-0901 the Sabotage window names everything the player of the card had to announce | builder | T-0886, T-0876, T-0900 | `docs/rules/R53.md`, `src/core/{card_hold,game_state,reaction_pause,queued_plays}.py`, `src/api/web_game.py`, `BHD/windowStory*`, `frontend/src/entities/data/types.ts`, `tests/{test_card_hold,test_reaction_pause}.py` | done |
| T-0897 `planner`: a copy of greedy that plans an action and keeps to the plan; not in live games | builder | T-0840, T-0899, T-0900 (parallel with T-0888, T-0841, T-0884, T-0895) | `src/engine/{compute,evaluate}.py`, `+src/engine/{plan,prescore}.py`, `+src/engine/algorithms/planner.py`, `src/engine/algorithms/greedy.py` (shared helpers), `src/api/bot_runner.py`, `src/arena/{match,report}.py`, `assets/config/engine_config.json`, `docs/rules/R65.md`, `docs/bot/PLAN.md`, `tests/engine/{fuzz,test_compute,test_bot_runner,test_arena}.py`, `+tests/engine/{test_planner,test_plan}.py` | done |
| T-0840 bot covers a seat disconnected for 2 min, hands it back at once (R65 entry first) | builder | T-0876, T-0899 (parallel with T-0877) | `docs/rules/R65.md`, `src/core/bot_seat.py`, `+src/api/seat_takeover.py`, `src/api/connection_manager.py`, `src/api/app.py`, `src/api/bot_runner.py`, `src/core/activity.py`, `AP/describeActivity.tsx`, `+tests/test_seat_takeover.py`, `tests/test_activity.py` | done |
| T-0888 promises and private deals in the engine: promise cards, chat proposals, privacy, Activity | builder | T-0840 (Activity files; parallel with T-0877); runs in the worktree `..\pax-promises-lane` | `docs/rules/R47.md`, `+src/core/{promises,proposals}.py`, `src/core/{game_state,settle_labels,save_migrations,chat,transaction_table,visibility,activity}.py`, `+src/api/routers/promises.py`, `src/api/routers/chat.py`, `src/api/{app,web_players,bot_http}.py`, `src/api/schemas/**`, `AP/describeActivity.tsx`, `frontend/src/entities/data/activity.gen.ts` + tests | done |
| T-0904 battle flight: ships with mass, thrusters, formations, attack runs behind the centre column, war sun through a new wormhole; one version, the user judges it running | designer | T-0877 **merged** (it changes the same flight files), T-0878; before T-0866, never beside another designer | `frontend/src/domains/battle/{patrols,manoeuvres,flightMath,flightDirector,fleetEntry,battleSound}*`, `BattleFleet*`, `BattleVolley*`, `BattleOverlay.module.css`, entrance timing of the faction looks there, `docs/ANIMATIONS.md`, `assets/extra/sfx/battle/SOURCES.md` + tests | done |
| T-0878 technology screen in the new style, same functions, painted backdrop | designer | T-0877; backdrop delivered: `assets/extra/tech1.jpeg` | `frontend/src/domains/technology/**` (look), `frontend/src/ds/STYLE.md`, `frontend/e2e/**` selectors | done |
| T-0910 old bugs found by the reviews: Lie in Wait shows hands before Sabotage, Checks and Balances outside the agenda phase, automatic payments that waste planets | builder | T-0901, T-0897 | `docs/rules/R53.md`, `src/core/hooks/{reactions_misc,agendas_laws}.py`, `src/core/{offer_inputs,expeditions,objective_progress,payment}.py`, `src/engine/{legal_strategy,legal_tactical}.py` + tests | done |
| T-0912 hunt for hidden bugs of four kinds: report and failing tests, no fixes | builder | T-0910; before T-0844; may run beside any ticket | `+tests/{test_hidden_information_walk,test_event_moment_walk,test_hidden_bugs_found}.py`, `+docs/audit/hidden_bugs/REPORT.md` | done |
| T-0913 one answer to "can the player pay": Mirror Computing and commodities counted the same in every gate, form and window | builder | T-0906, T-0912, T-0914 (both change calls in `src/core/hooks/**`); no other frontend ticket beside it; runs in the worktree `..\pax-backend-lane` | `src/core/{payment,offer_inputs,spend_forms}.py`, payment gates in `src/core/hooks/**`, `frontend/src/api/useActionCard.ts`, `frontend/src/domains/offers/DecisionFields.tsx`, `tests/test_central_points.py`, `+tests/test_payment_everywhere.py` | done |
| T-0914 breakthrough units (Corsair, Eidolon Maximum) keep their numbers everywhere | builder | T-0912; runs in the worktree `..\pax-backend-lane` | `src/core/{combat,capacity,movement,retreat,fleet_pool,production,capture,elimination,tactical,faction_components}.py`, calls in `src/core/hooks/**` and `src/engine/`, `+tests/test_breakthrough_units.py` | done |
| T-0906 a waiting reaction can be taken back; a reopened window lasts at least 6 s; an exploration card without a choice resolves itself | builder | T-0840, T-0901 | `docs/rules/R54.md`, `src/core/{queued_plays,reaction_window,reaction_pause,game_state,exploration}.py`, `src/api/routers/reaction_pause.py`, `src/api/web_game.py`, `frontend/src/entities/data/types.ts` + tests | done |
| T-0880 table panels: Objectives and General joined, Player and Players in the style of the game screen | designer | T-0904 merged; before T-0866 (both edit `tutorial/targets.ts`), never beside T-0905 or T-0908; started 2026-12-24, look accepted by the user the same day; the whole list of technologies with their owners is added on the technology screen (accepted too), so `frontend/src/domains/{technology,search}/**` too | `frontend/src/domains/objectives/**`, `frontend/src/domains/game-shell/components/{GeneralArea,GeneralTechCatalog/**,PlayersTab,mainTabs}*`, `frontend/src/domains/player/components/PlayerTab/**`, `frontend/src/domains/navigation/mainTabStore.ts`, `frontend/src/pages/GameMapPage.tsx`, `frontend/src/domains/tutorial/{targets,tourSteps}.ts`, `frontend/e2e/**` selectors | done |
| T-0900 a simulated move at least 3 times faster, same result | builder | T-0886, T-0887, T-0899 | `src/core/{rules_hooks,reaction_pause,movement,tactical}.py`, `src/arena/bench.py`, `docs/bot/ARENA.md`, `tests/test_rules_hooks.py`, `+tests/engine/test_simulation_speed_parity.py` | done (`56287890`; backend restart needed) |
| T-0876 no icons, emoji or arrows in text, whole game + guard | builder | T-0886, T-0887, T-0894, T-0902 | `frontend/src/**` (icons in text only), `src/core/offer_inputs.py`, `src/core/hooks/{card_labels,card_previews}.py`, `src/core/hooks/factions/ralnel.py` + tests, `+frontend/src/styles/noPictograms.test.ts`, `frontend/src/ds/STYLE.md` | done (`560a19cc`; backend restart needed) |
| T-0903 three architecture guards red after step 2: bot seat, exhausted planets, Activity vocabulary | builder | T-0885, T-0887, T-0899 | `src/core/{bot_seat,player_undo,exhaust}.py`, `src/engine/algorithms/greedy.py`, `tests/{test_activity_contract,test_bot_seat}.py`, `tests/engine/test_greedy.py` | done (`a02ebd48`; backend restart needed) |
| T-0902 Auto pays without waste (production, research, objectives); the technology view knows every symbol you have | builder | T-0899 | `docs/rules/R33.md`, `src/core/{payment,production,objective_payment}.py`, `src/core/strategy_cards/technology.py`, `+frontend/src/utils/pickPlanets*`, `frontend/src/domains/production/productionMath*`, `frontend/src/domains/technology/techModel*`, `tests/{test_production,test_objective_progress}.py`, `tests/factions/test_yin.py` | done (`93495309`; backend restart needed; user has not looked yet) |
| T-0899 `greedy` judges fights, an open home, votes, production and command tokens better; all positions of T-0896 pass | builder | T-0896 | `src/engine/{evaluate,simulate,compute}.py`, `src/engine/algorithms/greedy.py`, `assets/config/engine_config.json`, `docs/rules/R65.md`, `tests/engine/{test_greedy,test_greedy_positions,test_simulate}.py`, `tests/test_engine_evaluate.py` | done (backend restart needed) |
| T-0886 reaction windows say what happened, what you can play and what follows a pass | builder | T-0885 | `src/core/{reaction_pause,card_hold,game_state,visibility}.py`, `src/api/web_game.py`, `BHD/{ReactionPauseBanner,HeldPlayBanner,reactionPlayables,windowStory}*`, `AP/{RecentActivity,activityFilter}*`, `frontend/src/entities/data/types.ts` + tests | done (`1346c4b0`; backend restart needed; user has not looked yet) |
| T-0896 moves missing from the bot's list: votes, cargo, retreat, secondary after Perfect Synthesis; `greedy` tested on positions with an obvious move | builder | T-0885 | `src/engine/{legal,legal_tactical,legal_strategy}.py`, `src/core/strategic_action.py`, `tests/engine/{test_legal_choices,test_legal_windows}.py`, `+tests/engine/test_greedy_positions.py`, `tests/test_strategic_action.py` | done (`96fcbd94`; backend restart needed) |
| T-0887 Hold returns to a closed window and opens fast; Undo reaches back through bots and the end of the turn | builder | T-0885 | `docs/rules/{R44,R53}.md`, `src/core/{hold_rewind,player_undo,action_cards}.py`, `src/api/routers/{hold,player_undo,action_cards}.py`, `BHD/{HoldControls,UndoControls}*`, `frontend/src/api/useActionCard.ts` + tests | done (`9e20aab1`; backend restart needed; user has not looked yet) |
| T-0894 own quiet interface sounds, one sound per action; old synth and sound sets removed | builder | T-0881, T-0885 | `assets/extra/sfx/ui/**`, `frontend/src/shared/audio/**`, `frontend/src/domains/battle/battleSound*`, `frontend/src/pages/DevSoundsPage*`, `frontend/src/ds/{overlays.tsx,buttonClass.ts}`, `GS/{StrategyPick,Wheel}*`, `frontend/src/domains/map/components/ActivationConfirm*`, `TechnologyOverlay.tsx`, `RelicRevealWatcher.tsx`, `councilMotion.tsx`, `AbilityPrompts.tsx` (sound calls only), `src/api/routers/audio.py`, `scripts/{ui_sounds,render_ui_sounds}.py` + tests | done (`5e5e591b`; backend restart needed; user has not heard yet) |
| T-0885 reaction windows: no timer in solo, one secret close moment in network, a window for every Sustain | builder | T-0881 | `docs/rules/{R53,R54}.md`, `src/core/{reaction_window,reaction_pause,card_hold,game_state,visibility,battle,cooperative}.py`, `src/api/state_service.py`, `src/api/web_game.py`, `src/api/routers/{reaction_pause,action_cards,reaction_settings}.py`, `src/api/schemas/setup.py`, `BHD/{ReactionPauseBanner,HeldPlayBanner,reactionWindowParts,useWindowCountdown}*`, `TC/ReactionSettings*`, `GS/Wheel*`, `frontend/src/domains/{settings,battle}/**`, `frontend/src/entities/data/types.ts` + tests | done (`cb5ac74d`; backend restart needed; user has not looked yet) |
| T-0881 end of an action and of the turn explain themselves: skipped steps named, effects headed "End of your turn", last button "Finish turn" | builder | T-0874, T-0879 | `frontend/src/domains/offers/OffersModal*`, `GameScreen/{Wheel.tsx,+Wheel.test.tsx}`, `TurnControls/{useTurnActions.ts,TurnControls*}`, `GameStatePanel*`, `ActivityPanel/describeActivity*`, `src/core/activity.py`, `tests/test_activity.py`, `frontend/src/domains/tutorial/coachHint*` | done (backend restart needed; user has not looked yet) |
| T-0875 new screen fix pack: activate hint, planet glow in a quick landing, spent legendary ability, planet click / Shift + click, token pile, chat corner, Reactions rim, tutorial bubble, three functions back from the old screen | builder | T-0879 (both edit `tests/test_web_data.py`; parallel with T-0874, T-0881) | `src/api/web_players.py`, `tests/test_web_data.py`, `frontend/src/domains/invasion/InvasionPanelBody*`, `frontend/src/domains/player/components/{PlanetCard,PlanetAbilityCard}/**`, `frontend/src/domains/cards/components/PlanetAbilityDetailsCard/**`, `frontend/src/shared/ui/PlanetCard/**`, `frontend/src/domains/map/components/{SystemDossier/**,FleetTokenStackBase.module.css}`, `GameScreen/{GameScreen.tsx,+ActivatePrompt.tsx,gameScreen.css,Wheel.module.css,MyCard.module.css,TopBar*,Seats*,TableStatus*,ScreenMenu*,Log*}`, `frontend/src/pages/GameMapPage.tsx`, `frontend/src/domains/chat/**`, `frontend/src/domains/tutorial/TutorialTour.tsx` | done (`1808ca26`) |
| T-0257 overnight: fuzz corpus ONCE (`--corpus --jobs 8`) + greedy full games to 10 VP (PAX, 3/4p, rotation) | orchestrator | T-0288, T-0289, T-0292, T-0293, T-0294 and its window-fix follow-ups committed (user decision 2026-12-09; corpus 31/31 OK already); then T-0447 (Custodia fix), T-0459 and T-0345; then the block 78 fixes T-0484..T-0502 committed (user decision 2026-12-13); then block 79 T-0503..T-0522 committed (director 2026-12-14); then T-0556 (R1) committed, ideally T-0557/T-0558 too; scope 3p + 4p only, no 6p (user decision 2026-12-14). Re-planned by the director 2026-12-14 (night plan in the ticket: old dumps -> corpus -> greedy 3p/4p -> fresh seeds, ~5 h); T-0558 done; now waits for T-0576 + T-0577 (replay bugs, user decision 2026-12-14) and runs after the block 84 night lanes + T-0574 (director 2026-12-14, see Block 84 notes); never together with T-0574 or another pytest/e2e run; **also waits for the block 95 hot-spot audit fixes (T-0768..T-0774 and the wave 1 tickets) committed - director 2026-12-19, `docs/plans/hotspot-audit.md`** | runs only (`fuzz_reports/**`, `+docs/audit/2026-12-15/NIGHT_RUN.md`, `docs/audit/GATE.md`) | done (2026-12-20 run, report `docs/audit/2026-12-20/NIGHT_RUN.md`; gate row D still RED: 4p greedy stall N'orr Supremacy / Dame Briar + 3 un-finished old dumps - director tickets them) |
| T-0829 bot offer answers also try multi-select picks (N'orr Supremacy skip; fixes the 4p seed 201 stall, gate row D) - **run first** | builder | - ; pytest never alongside an arena run | `src/engine/legal_tactical.py`, `tests/engine/test_fuzz_probes.py`, `tests/engine/test_legal_choices.py`, `docs/bot/PLAN.md` | done (known limit: two dependent plain multis are not cross-combined, e.g. Discretionary Spending non-first tech + skip) |
| T-0821 Activity fact types and actions become closed Literal vocabularies (architecture phase 01, `docs/plans/architecture-deepening.md`) | builder | - ; pytest never alongside T-0257 | `src/core/activity.py`, `src/api/saves.py`, `src/api/state_service.py`, `tests/test_activity.py`, `tests/test_activity_contract.py`, `tests/test_activity_feed_cache.py` (+ `tests/test_save_story.py` legacy row) | done (NITs: `test_http_audit.py` spies on `model_validate_json` not `from_stored`; live-feed reader does not catch a corrupt row) |
| T-0822 Python-to-TS contract generator for the Activity vocabularies + staleness guard | builder | T-0821 | `+scripts/gen_frontend_contracts.py`, `+frontend/src/entities/data/activity.gen.ts`, `+tests/test_frontend_contracts_sync.py` | done |
| T-0823 Activity renderer uses generated vocabularies, exhaustive, visible fallback for unknown facts | builder | T-0822 | `frontend/src/api/boardQueries.ts`, `frontend/src/domains/game-shell/components/ActivityPanel/**`, `+describeActivity.vocabulary.test.tsx` (+ tsc fallout allowed by orchestrator 2026-12-21: `frontend/src/shared/audio/{voiceCues.ts,audio.test.ts}`, `frontend/src/domains/game-shell/components/KeyMoments/{bastionFx,crimsonFx,firmamentFx,heroBattleFx,naazNaaluHeroFx,ralnelFx,roundEndPurge}.test.ts`, `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.{blocking,weld}.test.tsx`, `frontend/src/domains/map/components/layers/{ActionLabelLayer,pws2Supernova}.test.tsx`, `frontend/src/state/liveMoveReplay.test.ts`) | done (the "trade opened with me" transmission cue now fires on `transaction.opened`) |
| T-0824 rulings check: 4 reaction cards whose coded timing differs from the card text (Emergency Repairs official; Salvage, Bribery, Confusing Legal Text PAX) - phase 09 | rulings | - ; run **before** T-0257 tonight (docs only, light QA) | `+docs/audit/2026-12-20/TIMING_OVERRIDES.md`, `docs/rules/R54.md` | done (all four: code right; `ruling=`/`reason=` values for T-0825 in the audit file) |
| T-0825 timing overrides differing from text carry reason + ruling id, runtime guard | builder | T-0824 (code-wrong verdicts get their own fix ticket first) | `src/core/reaction_cards.py`, `src/core/hooks/reactions_combat.py`, `src/core/hooks/reactions_agenda.py`, `+tests/test_reaction_overrides.py` | done (runtime guard checks only the bound content set; pytest covers both) |
| T-0826 component-id tables pinned to the catalog + AST ratchet | builder | - (tests only; parallel with T-0821 allowed) | `+tests/test_component_id_tables.py` | done (blind spots documented in the test docstring: concat/starred/dict, class-level constants) |
| T-0827 component text pins (`text_pins.py`, seeded pins file, CLI) | builder | - (parallel with T-0821 allowed) | `+src/audit/text_pins.py`, `+docs/audit/text_pins.json`, `+tests/test_text_pins.py` (+ `src/audit/text_vs_code.py` `entry_for`) | done (34 PAX components seeded unverified; leaders / abilities / techs / units / factions not pinned - director follow-up) |
| T-0828 compliance sweep + gate row B report unverified / text-changed components; GATE.md regenerated | builder | T-0827 | `src/audit/compliance_sweep.py`, `src/audit/gate.py`, `tests/test_compliance_sweep.py`, `tests/test_gate.py`, `docs/audit/GATE.md` | done (row B official GREEN, PAX 33 unverified informational; NITs: invalid-UTF-8 pins file still aborts, positional `get_args(PinKind)` unpack) |
| T-0831 public mode: a request through a tunnel on loopback is never the host | builder | - (first of Block 98; nothing goes online before it) | `src/api/app.py`, `src/api/__main__.py`, `+tests/test_public_mode.py` (+ `src/api/seats.py`: public mode keeps network on) | done (follow-up for T-0837: `/network/me` reports `public`, hide the Close lobby button in public mode) |
| T-0832 accounts + invite links backend (scrypt, session cookie, admin tools, `create-admin` CLI) | builder | T-0831 (same `app.py`) | `+src/api/accounts.py`, `+src/api/routers/accounts.py`, `src/api/app.py`, `src/api/actor.py`, `src/api/seats.py` (Identity fields), `+tests/test_accounts.py`, `+tests/test_accounts_api.py` (+ `src/api/routers/network.py` account / admin fields, `tests/setup_helpers.py` Clock) | done (blocking an account closes its live seat only from T-0835 on; per-source login throttling not built) |
| T-0833 core process-globals per task (bound registry, unit-sources cache, board graph provider, trigger depth) | builder | - (parallel with T-0831 / T-0832 / T-0829); full backend suite, never alongside an arena run | `src/core/rules_hooks.py`, `src/core/board_graph.py`, `src/core/triggers.py`, `src/api/context.py`, `+tests/test_table_isolation_core.py` (+ explicit binds in `bot_runner.py`, `app.py` middleware, `engine/compute.py`, `engine/simulate.py`; ~40 tests migrated off `board_graph._PROVIDER`) | done |
| T-0834 table registry: several tables in one server, per-table context, WebSocket, bot runner | builder | T-0832, T-0833 | `+src/api/tables.py`, `src/api/context.py`, `src/api/app.py`, `src/api/bot_runner.py`, `src/api/__main__.py`, `+tests/test_tables.py` (+ `src/api/{connection_manager,bug_reports}.py`, `tests/test_bug_report.py`) | done (user decision 2026-12-22: retry of a timed-out close and close-handle cleanup carried over to T-0835) |
| T-0835 lobby API: tables create / list / join / leave, public / private, table host hand-over, lobby chat, online list | builder | T-0834 | `src/api/accounts.py`, `+src/api/routers/tables.py`, `src/api/tables.py`, `+tests/test_tables_api.py` | done (user decision 2026-12-22: two rare findings carried over to T-0871; backend restart needed) |
| T-0836 frontend plumbing: account session, table id on requests + WebSocket, API hooks | builder | T-0835 | `frontend/src/api/actorIdentity.ts` (+ test), `+frontend/src/domains/account/accountApi.ts`, `+frontend/src/domains/account/tablesApi.ts` (+ tests), `frontend/src/domains/network/useBackendPush.ts` (+ test) (+ `src/api/routers/tables.py`, `tests/test_tables_api.py`) | done (join answer carries `account_id`; backend restart needed) |
| T-0871 lobby leftovers from the T-0835 review: expired spectator frees the slot, blocking a player during a table close always sticks | builder | T-0835 | `src/api/seats.py`, `src/api/tables.py`, `src/api/routers/tables.py`, `tests/test_tables_api.py` (+ `src/api/{app,accounts,connection_manager}.py`) | done (backend restart needed; known limit: a password reset on an already closed table leaves its seat in the save) |
| T-0837 login / invite registration / lobby screens - logic on DS primitives | builder | T-0836, T-0871 | `+frontend/src/pages/{LoginPage,InvitePage,LobbyPage}.tsx` (+ tests), `frontend/src/domains/account/**`, `frontend/src/main.tsx`, `frontend/src/pages/MainMenu.tsx` | done (built by Opus; every signed-out member of a waiting public table is asked to sign in; backend restart needed; host double seat and spectator Leave recorded for the director) |
| T-0839 admin screens (invites, accounts, close tables) | builder | T-0837 | `+frontend/src/domains/account/AdminPanel.tsx` (+ test), `frontend/src/pages/LobbyPage.tsx`, admin hooks in `accountApi.ts` | done (built by Opus from a Muse draft, reviewed by Muse; not seen in a browser yet, look in T-0838) |
| T-0838 login / invite / lobby look (designer) | designer | T-0837, T-0839, T-0882 (takes over its look); one designer at a time | `frontend/src/pages/{LoginPage,InvitePage,LobbyPage}.*`, `frontend/src/domains/account/**` (look only) + designer authority | done (closed 2026-12-23 without a build, see the ticket) |
| T-0842 one-command online hosting behind Tailscale Funnel + setup wizard + `docs/ONLINE_HOSTING.md` | builder | T-0831, T-0832, T-0835, T-0837 | `+scripts/serve_public.ps1`, `+scripts/setup_online_wizard.sh`, `+docs/ONLINE_HOSTING.md`, `+tests/test_serve_public.py`, `AGENTS.md` (one line, git-ignored) | done (never run with real Tailscale: the user runs the wizard and checks on a phone) |
| T-0843 static landing page (`landing/`, Cloudflare Pages, no FFG art) | designer | T-0842, T-0867 accepted (uses the style picked in T-0869); one designer at a time | `+landing/**`, `docs/ONLINE_HOSTING.md` (Landing section) | done (accepted by the user; game address, hours and trailer are empty until the user fills them in) |
| T-0845 interface sounds synthesized (WebAudio recipes), quiet hover on every clickable, cancel-label rule (`docs/plans/ui-sound-and-dock.md`, Block 99) | builder | - (parallel with T-0847) | `+frontend/src/shared/audio/uiSynthRecipes.ts`, `+frontend/src/shared/audio/uiSynth.ts`, `frontend/src/shared/audio/{uiSounds.ts,audioEngine.ts,audioSettings.ts,audio.test.ts}` | done |
| T-0846 `/dev/sounds`: every sound, play, live UI recipe sliders, copy recipe | builder | T-0845 | `+frontend/src/pages/DevSoundsPage.tsx` (+ test), `frontend/src/main.tsx`, `frontend/src/pages/DevIndexPage.tsx` (+ test), `frontend/src/domains/battle/battleSound.ts` | done |
| T-0847 hand dock always centred, Filter removed, `timingWord` helper | builder | - (parallel with T-0845) | `frontend/src/domains/game-shell/components/BottomHandDock/{BottomHandDock.tsx,BottomHandDock.module.css,BottomHandDock.test.tsx,HandCard.tsx}`, `+.../BottomHandDock/cardTiming.ts` (+ test), `frontend/src/domains/game-shell/components/TurnControls/cardZoneLayering.test.ts`, `docs/UI_DECISIONS.md` (d) | done |
| T-0848 bare hand card: name strip + timing pill, no tile box (designer) | designer | T-0847; one designer at a time (before or after T-0849, not together: both touch `BottomHandDock.module.css`) | `HandCard.tsx`, `BottomHandDock.module.css` (card rules), BottomHandDock / PlayerTab tests (selectors) + designer authority | done (user decision: 2026-12-01 card look restored, smaller, uniform) |
| T-0849 strategy card zone + turn panel permanently in the left column (designer) | designer | T-0847; one designer at a time; slot sweep never with another e2e / CPU-heavy run | `frontend/src/styles/windowSlots.css` (+ test), `TurnControls.{tsx,module.css}`, HUD metric consumers (`BottomHandDock.module.css` dock clear, `HoldControls.module.css`, `StrategyPrompt.module.css`, `CapacityModal.module.css`), `cardZoneLayering.test.ts`, `TableRoll.layout.test.ts`, `strategy/cards/layout.test.ts`, `shared/layout/windowSlots*`, chat slot if moved, `docs/UI_DECISIONS.md` (e) | done |
| T-0850 main menu PAX description test follows the user's new text; PAX stays off by default | builder | - | `frontend/src/pages/MainMenu.tsx` (punctuation), `frontend/src/pages/MainMenu.test.tsx` | done |
| T-0851 UI sound candidates pipeline: fetch 4 CC0 sources, ffmpeg levelling, manifest `ui_candidates`, old Kenney UI files out (`docs/plans/ui-sound-samples.md`, Block 100) | builder | - (parallel with T-0848 / T-0849 and the online block; needs network + ffmpeg) | `+scripts/ui_sounds.py`, `+frontend/src/shared/audio/uiSoundLevels.json`, `src/api/routers/audio.py`, `tests/test_audio.py`, `+tests/test_ui_sounds_script.py`, `.gitignore`, `assets/extra/sfx/ui/**` (removal) | done (kenney-ui-audio 52 candidates; SFXMint needs a key or manual ZIP) |
| T-0852 interface sounds play files (variants, synth fallback), DEV audition store, UI trim 0.35 | builder | T-0851 | `frontend/src/shared/audio/{uiSounds.ts,audioManifest.ts,audioSettings.ts,audio.test.ts}`, `+frontend/src/shared/audio/uiSoundFiles.ts` (+ test fallout in stale `uiUrl` mocks) | done |
| T-0853 `/dev/sounds` Candidates section: audition, assign to roles, Copy mapping | builder | T-0852 | `frontend/src/pages/DevSoundsPage.{tsx,module.css,test.tsx}` | done |
| T-0856 dock Techs tab back to its pre-T-0848 tile look, slightly larger (user report) | designer | T-0849 (one designer at a time; both edit `BottomHandDock.module.css`) | `BottomHandDock.module.css` (tech rules), `HandCard.test.tsx`, `BottomHandDock.test.tsx` | done |
| T-0855 `/dev/sounds` Battle and map Play buttons silent (user report) | builder | - (before T-0853: both edit `DevSoundsPage.tsx`) | `frontend/src/pages/DevSoundsPage.{tsx,test.tsx}`, `frontend/src/domains/battle/battleSound.ts` (only if root cause) | done |
| T-0854 import the user's chosen sounds + commit | orchestrator | a new sound direction agreed between the user and the director | `+docs/plans/ui-sound-mapping.json`, `assets/extra/sfx/ui/**` | done (closed 2026-12-23 without a build, see the ticket) |
| T-0857 simple tactical invasion: land in the action panel, straight to exploration, no fullscreen scene (user report 2026-12-21, R40:37) | builder | - (parallel with the designer lane) | `frontend/src/domains/invasion/{InvasionOverlay.tsx,InvasionOverlay.test.tsx,InvasionPanelBody.tsx,InvasionPanelBody.test.tsx}`, `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.{tsx,test.tsx}`, `docs/UI_DECISIONS.md` | done |
| T-0858 strategy card drag grip as wide as the card (user report) | designer | - (designer lane, one at a time; user reviews each) | `frontend/src/domains/game-shell/components/TurnControls/**` | done |
| T-0859 hand dock ~15% lower (tray ~150 px) + card tag line in the game's label font (user report) | designer | T-0858 (one designer at a time) | `frontend/src/domains/game-shell/components/BottomHandDock/**` | done |
| T-0860 faction emblem above VP centred in the player deck row (user report) | designer | T-0859 (one designer at a time) | `frontend/src/domains/player/components/deck/**` | done |
| T-0861 strategy phase overlay centred on the screen (user report) | designer | T-0860 (one designer at a time) | `frontend/src/domains/game-shell/components/StrategyCardTable/**` | done |
| **Block 101 (user 2026-12-21: full authority to the director; bigger tickets; UI decided by prototype) - run first** | | | | |
| T-0862 map-pick pack: quick landing by map click (+1 per click), Hope's End / Minister / Emelpar / Domna on the map, Warfare activation confirm | builder | - | `frontend/src/domains/invasion/{InvasionPanelBody.tsx,InvasionPanelBody.test.tsx}`, `src/core/hooks/planets_legendary.py`, `src/core/hooks/agendas_pax_2.py`, `tests/test_legendary_planets.py`, `tests/test_pax_agendas_2.py`, `+tests/test_option_map_refs.py`, `frontend/src/domains/offers/optionKinds.test.ts`, `frontend/src/domains/strategy/cards/Warfare.tsx`, `frontend/src/domains/map/components/ActivationConfirm.{tsx,test.tsx}`, `frontend/src/state/appStore.ts`, `docs/UI_DECISIONS.md` (+ `src/engine/legal_tactical.py` dependent-choice variants, `DecisionFields.tsx` map handover, `Warfare.test.tsx`, tutorial `invasion.ts`, two migrated flow tests) | done (old combined Emelpar `target` / Domna `move` answers accepted only at effect level, not via `/offers/accept`) |
| T-0863 end-of-turn window right after the last action / pass, turn hands over by itself when it closes (director decisions 1-7 in the ticket) | builder | - (parallel with T-0862; full backend suite incl. `tests/engine`, never alongside an arena run) | `docs/rules/{R31,R54,R60,R50}.md`, `tests/rulings_status.json`, `src/core/turn_flow.py`, `src/core/triggers.py`, `src/core/expeditions.py`, `src/core/cooperative.py`, `src/engine/**` (window answers only), `+tests/test_end_of_turn_window.py`, `frontend/src/domains/game-shell/components/TurnControls/{TurnControls.tsx,expeditionButton.ts}`, `GameStatePanel.tsx` (+ `src/core/{activity,game_state,step_settle}.py`, `src/api/web_players.py`, `frontend/src/domains/tutorial/coachHint.ts`) | done (full suite 12432 passed; two panels, one button rule) |
| T-0864 trades logic: both columns editable, requests from the partner's note catalogue, promises -> debt tokens (kinds), public stamp leak fixed (`docs/plans/trades-rework.md`) | builder | T-0863 committed (both touch `R47`/turn rules and run the full suite) | `docs/rules/R47.md`, `src/core/{transaction,transaction_table,debt,game_state}.py`, `src/api/routers/transactions.py`, `src/api/schemas/cards.py`, `src/api/web_game.py`, `src/engine/{legal_social,actions_social}.py`, `tests/test_transaction*.py`, `tests/test_trade_deal.py`, debt tests, `frontend/src/api/useBoardEditor.ts`, `frontend/src/domains/game-shell/components/TurnControls/{TradingTable,TransactionModal,transactionItems}.tsx` (+ tests) | done (12504 passed; backend restart needed) |
| T-0865 game screen prototype: 3 whole-screen variants at 2560x1440 behind `?variant=`, Trades mock (designer) | designer | - (works on branch `prototype/game-screen`, parallel with all builder rows) | branch `prototype/game-screen` only | done (`816334fa` on `prototype/game-screen`; A Inbox / B Bridge / C Orbit; waits for the user's pick for T-0866) |
| T-0869 art direction prototype: three visual styles in the running game, the user picks (UI refactor step 0) | designer | T-0863 closed, start steps above done | branch `prototype/art-direction` only | done (`a315f72d` on `prototype/art-direction`; the user accepted style D after round 3) |
| T-0867 game screen in style D: top bar, players, activity, action wheel, strategy fan, shared window colours (UI refactor step 1, absorbs T-0868) - **next in the designer lane** | designer | T-0869 done; may run beside T-0871, T-0836, T-0837 | `frontend/src/**` (look and screen structure) except `pages/MainMenu.tsx`, `main.tsx`, `domains/account/**`, `api/actorIdentity.ts`, `domains/network/useBackendPush.ts`, the files of T-0872 and the transaction files of T-0866; `frontend/e2e/**` selectors and constants, `frontend/src/ds/STYLE.md`, `docs/UI_DECISIONS.md` (c)-(e), (j) | done (accepted by the user, merged into `main` 2026-12-23, `b413e0b1`) |
| T-0872 popovers open at their button at every UI scale; map token info closes when the pointer leaves | builder | - (parallel with T-0836 and T-0867; its e2e never with another e2e run) | `frontend/src/ds/overlays.tsx`, `frontend/src/ds/forms.tsx`, `frontend/src/shared/ui/SmoothPopover.tsx`, `frontend/src/domains/map/components/Token.{tsx,test.tsx}`, `+frontend/e2e/popover-scale.e2e.ts` | done |
| T-0873 planet Ragh drawn as a planet in a payment; a card whose window just passed (Blitz) plays from the Decisions panel | builder | - (parallel with T-0837 and T-0867) | `frontend/src/domains/offers/{DecisionPickers,HandReactionPrompts,AbilityPrompts}.tsx` (+ tests), `BottomHandDock/{reactionReady.ts,reactionPlayables.test.ts}` | done |
| T-0874 after an expedition the Expedition button and window are closed until the next turn | builder | T-0867 merged | `TurnControls/{useTurnActions,expeditionButton}.ts` (+ tests), `frontend/src/domains/thunders-edge/ExpeditionModal.tsx`, `+ExpeditionModal.test.tsx` | done (no look in a running game yet; disabled chips in the window have no own look - director) |
| T-0879 Fly sends the ships it names; a drop goes straight into the flight plan - **run first** | builder | - (parallel with T-0874) | `frontend/src/domains/movement/**`, `frontend/src/domains/map/components/hooks/useUnitDrag*`, `frontend/src/state/appStore.ts`, `TacticalActionWindow/{TacticalActionPanel.tsx,tacticalSteps*,TacticalActionWindow.test.tsx}`, `src/api/web_game.py`, `src/core/tactical.py`, `frontend/src/domains/tutorial/{coachHint,tourSteps}.ts`, `frontend/src/domains/tutorial/guides/tacticalAction.ts`, `docs/UI_DECISIONS.md`, `+frontend/e2e/move-ships.e2e.ts`, `frontend/e2e/audit/monkey.playtest.ts` | done (backend restart needed) |
| T-0883 top bar: the best use of the planets is the main number, the maximum beside it (user, 2026-12-23) - before T-0876 | designer | T-0875 committed | `GameScreen/TopBar*` | done (closed 2026-12-23 without a build, see the ticket) |
| T-0868 action screen (UI refactor step 3) | designer | - | - | done (not built: merged into T-0867, 2026-12-22) |
| T-0870 three ready sound sets (direction C) for interface and battle, switched live on `/dev/sounds` | builder | T-0863 closed; may run beside T-0864 and T-0869 | `scripts/ui_sounds.py`, `tests/{test_ui_sounds_script,test_battle_sounds,test_audio}.py`, `src/api/routers/battle.py` (audio manifest only), `frontend/src/shared/audio/**`, `frontend/src/domains/battle/battleSound.ts` (+ tests), `frontend/src/pages/DevSoundsPage*` | done (waits for the user's pick, then T-0854) |
| T-0721 window sweep run 3 + gate row E | orchestrator | T-0707..T-0720 all done; never with T-0257 | `+docs/audit/2026-12-18/WINDOWS_VERIFY.md`, `docs/audit/gate_manual.json`, `docs/audit/GATE.md`, `fuzz_reports/**` | done (cancelled by the user 2026-12-19, not executed) |
| T-0724 DS lore empty closers trimmed (user sample gate at Step 2) | builder (writer `claude-agent/opus#medium`, reviewer `opencode-go/subq-savant-1.4-free#high`) | T-0723; not while `e2e:windows` runs | `frontend/src/entities/lore/dsCardLore.ts`, `+docs/audit/2026-12-19/DS_CLOSERS.md` | done |
| T-0725 QUEUE.md slimmed, history archived | scribe | T-0723 (both edit `docs/tickets/README.md`); no other session editing `QUEUE.md` | `docs/tickets/QUEUE.md`, `+docs/tickets/QUEUE_HISTORY.md`, `docs/tickets/README.md` (Lifecycle line), `AGENTS.md` (read-first list) | done |
| T-0726 quick check: greedy plays PAX components, evaluation weights see them | builder | Step 1 done; Step 2 after T-0727 + T-0728 committed and the CPU is free (not with T-0721 or T-0257) | `+docs/audit/2026-12-19/GREEDY_PAX.md`, `fuzz_reports/greedy/pax_check/**` (runs only) | done |
| T-0727 greedy explore mode (bot as app tester) | builder | - (code + unit tests any time; Step 5 smoke run only when the CPU is free) | `src/engine/algorithms/greedy.py`, `tests/engine/test_greedy.py`, `assets/config/engine_config.json`, `docs/rules/R65.md`, `fuzz_reports/greedy/explore_smoke/**` | done (`90eac0fb`, `66a78cd9`) |
| T-0728 greedy evaluation: exhausted planets term, forge-positive fragment weight | builder | T-0727 (shares `engine_config.json`, `R65.md`) | `src/engine/evaluate.py`, `tests/test_engine_evaluate.py`, `assets/config/engine_config.json`, `docs/rules/R65.md` | done |
| T-0729 fuzz per-seat policies (greedy / random / catalog at one table, over HTTP) | builder | T-0727 committed | `tests/engine/driver.py`, `tests/engine/fuzz.py`, `+tests/engine/test_fuzz_seats.py`, `fuzz_reports/t0729/**` | done |
| T-0730 fuzz starts from saved mid/late-game snapshots | builder | T-0729 (same files) | `tests/engine/driver.py`, `tests/engine/fuzz.py`, `+tests/engine/test_fuzz_from_saves.py` | done |
| T-0731 fuzz oracles: web-data + save/load must survive a reload; heavy flags split; `phase_next` gap | builder | T-0730 (same files) | `tests/engine/fuzz.py`, `tests/engine/test_fuzz_probes.py` | done |
| T-0732 greedy novelty mode (prefer unseen move signatures) | builder | T-0728 (shares `greedy.py` / config / R65 via T-0727) | `+src/engine/signature.py`, `src/engine/algorithms/greedy.py`, `tests/engine/test_greedy.py`, `+tests/engine/test_signature.py`, `assets/config/engine_config.json`, `docs/rules/R65.md` | done |
| T-0733 novelty fed by fuzz + arena, `--seen-file`, stop when stale | builder | T-0731, T-0732 | `tests/engine/fuzz.py`, `src/arena/match.py`, `src/arena/config.py`, `src/arena/__main__.py`, `tests/engine/test_arena.py`, `+tests/engine/test_fuzz_novelty.py` | done |
| T-0734 API double-submit / concurrent submit tests (findings as strict xfail) | builder | - (any time; disjoint) | `+tests/test_api_double_submit.py` | done |
| T-0735 API schema fuzz (Schemathesis, new dev dependency) | builder | - (any time; disjoint); user may veto the dependency | `pyproject.toml`, `uv.lock`, `+scripts/api_schema_fuzz.py`, `+docs/audit/2026-12-19/API_SCHEMA_FUZZ.md`, `fuzz_reports/api_schema/**` | done |
| T-0736 UI monkey + "must see a control" watchdog with live bots; 5xx fails e2e | builder | T-0727 committed; never with T-0721, T-0257 or another e2e run | `scripts/e2e_server.py`, `frontend/e2e/fixtures.ts`, `+frontend/e2e/audit/monkey.playtest.ts`, `frontend/e2e/audit/playwright.playtest.config.ts`, `fuzz_reports/monkey/**` | done |
| T-0737 full bot test runner (`scripts/full_bot_test.py`, phases, caps, deduped SUMMARY.md) | builder | T-0733, T-0734, T-0735, T-0736 | `+scripts/full_bot_test.py`, `+tests/test_full_bot_test.py`, `fuzz_reports/full/**` | done |
| T-0738 window slots: one named slot per floating window, one position store, legacy keys dropped | builder | - | `+frontend/src/shared/layout/windowSlots.ts`, `+frontend/src/shared/layout/windowSlots.test.ts`, `frontend/src/hooks/useDraggablePanel.ts`, `+frontend/src/hooks/useDraggablePanel.test.ts`, `frontend/src/ds/overlays.tsx`, `frontend/src/ds/overlays.test.tsx`, `frontend/src/shared/ui/DraggablePill.tsx`, the 9 caller files of the ticket's table, `docs/UI_DECISIONS.md` | done |
| T-0739 Settings "Reset window positions" + `/dev/slots` board | builder | T-0738 | `frontend/src/domains/settings/components/SettingsModal.tsx`, `SettingsModal.test.tsx`, `+frontend/src/pages/DevSlotsPage.tsx`, `+frontend/src/pages/DevSlotsPage.test.tsx`, `frontend/src/main.tsx`, `frontend/src/pages/DevIndexPage.tsx`, `DevIndexPage.test.tsx` | done |
| T-0740 default places of the window slots (no overlap out of the box, 4 viewports) | designer | T-0738, T-0739 | window CSS of the slot windows, `+frontend/src/styles/windowSlots.css` (or the designer's one place), placement tests named in the ticket; designer authority for the rest of `frontend/src` except files of running tickets | done |
| T-0741 geometric e2e: slots never overlap / cover bar, banner, dock | builder | T-0740; never with T-0736, T-0257 or another e2e run | `+frontend/e2e/window-slots.e2e.ts`, `docs/UI_DECISIONS.md` | done |
| T-0742 gate counts official only (v1); PAX column informational | builder | - (any time) | `src/audit/gate.py`, `tests/test_gate.py`, `docs/audit/GATE.md`, `AGENTS.md` (gate bullet), `docs/tickets/README.md` (Release gate), `docs/tickets/QUEUE.md` (base line) | done |
| T-0743 PAX choice is one remembered setting, never flips back | builder | - | `frontend/src/domains/setup/**`, `frontend/src/domains/network/setupSync.ts` (+ tests), `frontend/src/pages/StartScreen.tsx`, `frontend/src/pages/MainMenu.tsx` (copy line only), `frontend/src/state/appStore.ts` | done |
| T-0744 main menu shows PAX 1.1 exists and its state above the fold | designer | T-0743; one designer at a time (after T-0740 or before it, not together) | `frontend/src/pages/MainMenu.*`, `frontend/src/shared/ui/PaxDlcTile.*` | done |
| T-0745 playtest mode: live invariants + stall -> auto bug report (server) | builder | - | `src/api/__main__.py`, `+src/api/playtest_watch.py`, `src/api/state_service.py`, `start.ps1`, `+tests/test_playtest_watch.py` | done |
| T-0746 client auto bug report on UI crash / 5xx + error boundary | builder | T-0738 committed (both touch `frontend/src/shared/ui`) | `+frontend/src/domains/bug-report/autoReport.ts` (+ test), `frontend/src/api/fetchJson.ts` (+ test), `+frontend/src/shared/ui/WindowErrorBoundary.tsx` (+ test), mount points in `frontend/src/main.tsx` / shell, toast call | done |
| T-0747 auto report -> strict-xfail regression test in one command | builder | T-0745 | `scripts/bug_case.py`, `tests/bug_cases/**`, `tests/test_bug_report_cases.py` | done |
| T-0748 visual approval baselines per official window kind (`e2e:visual`) | builder | never with T-0736, T-0257, T-0741 or another e2e run; user approves the baselines before commit | `+frontend/e2e/visual/**`, `frontend/package.json` (scripts), `fuzz_reports/visual/**` | done (user approved the 91-window contact sheet 2026-12-20; baselines and saves local-only, git-ignored) |
| T-0749 gate row E from T-0741 + T-0748 summaries | builder | T-0741, T-0742; step 5 (`gate --write`) after T-0748 | `src/audit/gate.py`, `tests/test_gate.py`, `docs/audit/gate_manual.json`, `docs/audit/GATE.md`, `AGENTS.md` (gate bullet), `docs/tickets/QUEUE.md` | done (row E RED today on the pre-existing 1920x1080 `/dev/slots?activity=1` turn-actions covers-hand-dock failure) |
| T-0750 neutral hit assign routes reject a bogus hit group (PAX fuzz seed 83) | builder | - (any time; fuzz replay only when the CPU is free) | `src/api/routers/invasion.py`, `src/api/routers/space_cannon.py`, `tests/rulings_general/test_rulings_fix_neutral.py`, `fuzz_reports/replay_t0750/**` | done |
| T-0751 trading table: one in-flight guard, no side edit on a stale/removed table (monkey 422) | builder | - (frontend unit tests only; no e2e) | `frontend/src/domains/game-shell/components/TurnControls/TransactionModal.tsx`, `TradingTable.tsx`, `+TransactionModal.test.tsx`, `frontend/src/api/useBoardEditor.ts` (four table calls only), `frontend/src/api/boardQueries.ts` (`useTransactionState`), `frontend/src/domains/strategy/cards/Trade.tsx`, `tests/test_transaction.py` | done |
| T-0752 UI_DECISIONS (e) stray edit reverted + slot-guard line; PROGRESS entry for the 2026-12-19 block | scribe | - (any time) | `docs/UI_DECISIONS.md`, `docs/PROGRESS.md` | done |
| T-0753 sustain trace records validated on ingest (4 schema-fuzz 5xx) | builder | - | `src/core/game_state.py`, its test module, the `PUT /state` test module | done |
| T-0754 API input guards: history goto seq, lobby token compare, transactions state stale active | builder | T-0756 committed (both touch `tests/test_transaction.py`) | `src/api/routers/history.py`, `src/api/seats.py`, `src/api/routers/transactions.py`, their test modules | done |
| T-0755 speaker assigns neutral bombard hits on a `planet@neutral` key | builder | T-0750 committed (same files) | `src/api/routers/invasion.py`, `src/api/routers/space_cannon.py`, `tests/rulings_general/test_rulings_fix_neutral.py` | done |
| T-0756 Silver Flame transaction test green (registry bound) | builder | - | `tests/test_transaction.py` | done |
| T-0757 playtest auto report records the breaking request | builder | - | `src/api/app.py`, `src/api/playtest_watch.py`, `scripts/bug_case.py`, `tests/test_playtest_watch.py`, `tests/test_bug_report_cases.py` | done |
| T-0758 arena replay of a replay keeps novelty off | builder | - (not while an arena/fuzz CPU run uses `src/arena`) | `src/arena/config.py`, `src/arena/match.py`, `tests/engine/test_arena.py` | done |
| T-0759 full bot test: runner crash retried on resume, summary counts consistent | builder | before the T-0737 real full run | `scripts/full_bot_test.py`, `tests/test_full_bot_test.py` | done |
| T-0760 chat launcher in the left column slot | designer | T-0741 committed (extends its spec); never with another e2e run | `frontend/src/domains/chat/**`, `frontend/src/styles/windowSlots.css`, `frontend/e2e/window-slots.e2e.ts` (+ dev-only `frontend/src/pages/DevSlotsPage.tsx`) | done - sweep left one pre-existing failure `1920x1080 ?activity=1 turn-actions covers-hand-dock` (not caused by T-0760; needs its own ticket) |
| T-0761 window contact sheets skip shots of saves that failed to load | builder | - | `scripts/window_sheets.py`, its test | done |
| T-0762 replay highlight scrolls into the visible map band | builder | - | `frontend/src/hooks/useScrollToReplayHighlight.ts` (+ test) | done |
| T-0763 fuzz round-trip frequency independent of `--web-data-every` | builder | - (not while a fuzz CPU run is active) | `tests/engine/fuzz.py`, `tests/engine/test_fuzz_probes.py` | done |
| T-0764 nested same-event offer joins the REACTION queue in 54.2 order (+ R54.7(b) citation) | builder | rulings check first (in ticket) | `src/core/triggers.py`, `docs/rules/R54.md`, the triggers test module | done |
| T-0765 deferred strategy secondary edge cases pinned by tests | builder | - | `src/core/strategic_action.py`, `src/core/timing.py`, the strategic-action test module | done |
| T-0766 home setup panel residuals (Winnu cue, 1920 band, status line) | designer | one designer at a time (after or before T-0760, not together) | `frontend/src/domains/setup/HomeSetupPanel.*` | done |
| T-0775 exploration window header belongs to the window (user request 2026-12-19) | designer (`claude-agent/opus#medium`, user decision while Astra is over its limit) | T-0766 (one designer at a time); its baseline in T-0748 is re-shot after | `frontend/src/domains/exploration/ExplorationOverlay.*` (+ designer authority, not files of running tickets) | done (no shots, user 2026-12-20) |
| T-0783 toast fits its content (user request 2026-12-19) | designer (`claude-agent/opus#medium`) | one designer at a time | toast component in `frontend/src/ds` / `shared` | done |
| T-0784 battle window + hand dock side gaps (user request 2026-12-19) | designer (`claude-agent/opus#medium`) | one designer at a time | `frontend/src/domains/combat/**`, hand dock | done |
| T-0785 combat unit hover info in a fixed place (user request 2026-12-19) | designer (`claude-agent/opus#medium`) | T-0784 | `frontend/src/domains/combat/**` | done |
| T-0786 breakthrough announcement readable box (user request 2026-12-19) | designer (`claude-agent/opus#medium`) | one designer at a time | breakthrough announcement component | done |
| T-0787 old test screenshots deleted from local `fuzz_reports/` (images only; rewritten by the user 2026-12-20 - git untouched) | orchestrator | no e2e / fuzz run active | `fuzz_reports/**` (local, git-ignored) | done (23.56 GB -> 0.29 GB) |
| T-0767 Codex exploration tile shows the lore of every copy (Enigmatic Device ed1 + ed2; rewritten 2026-12-20) | builder | - | `frontend/src/domains/cards/model/cardPoolBrowser.ts`, the Codex tile consumer of `flavor`, their tests | done - follow-up: `actionCardPool` and `deckPiles.entriesFromIds` have the same multi-copy lore gap (no ticket yet) |
| T-0768 activity feed backend: legendary ACTION id, no false rider, law-token spender, boost match, Reverse Engineer on empty deck | builder | - | `src/core/activity.py`, `tests/test_activity.py` | done |
| T-0769 activity feed text: capture planet, vote spacing, component / reveal-source names, infantry plural, host toggles | builder | - (fixture-based; T-0768 pins the contract) | `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `CardRevealBanner.tsx`, `describeActivity.*.test.tsx`, `CardRevealBanner.test.tsx` | done |
| T-0770 "no additional votes" is one check (PAX Representative Government vs Blood Pact / Gila / Archon) | builder | - | `src/core/agenda_phase.py`, `src/core/hooks/reactions_agenda.py`, `src/core/hooks/factions/empyrean.py`, `hacan.py`, `keleres.py`, `tests/test_agenda_phase.py`, `tests/factions/test_empyrean.py`, `test_hacan.py`, `test_keleres.py` (+ `src/engine/legal.py`, `+tests/engine/test_legal_no_additional_votes.py`) | done |
| T-0771 agenda phase: WHEN window reset per agenda, block_voter order, dead code, real tie test | builder | T-0770 (same `agenda_phase.py`, `tests/test_agenda_phase.py`) | `src/core/agenda_phase.py`, `src/core/hooks/reactions_stop.py`, `tests/test_agenda_phase.py` | done |
| T-0772 ballot preview counts conditional extra votes | builder | - | `src/api/web_agenda.py`, `tests/rulings_general/test_rulings_agenda_phase.py` (+ agenda/PlayerTab frontend seat counts, `AgendaVoter.extraIfVoting`) | done |
| T-0773 activity feed cost does not grow with history (incremental parse, memoized rows) | builder | - | `src/api/state_service.py`, `+tests/test_activity_feed_cache.py`, `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.tsx`, `ActivityPanel.test.tsx`, `RecentActivity.tsx` | done |
| T-0774 pin the save-load content-set guard and adopt() deep copy (tests only, optional) | builder | - (lowest priority of the block) | `tests/test_game_state.py` | done |
| T-0780 riders resolve only after the agenda's own decisions are answered | builder | T-0771 (same `agenda_phase.py`) | `docs/rules/R51.md`, `src/core/agenda_phase.py`, `src/core/agenda_riders.py`, the decision-answer module named in the ticket, `tests/rulings_general/test_rulings_fix_riders.py` (final: `step_settle.py`, `turn_flow.py`, `engine/legal.py`, `engine/simulate.py` + tests) | done |
| T-0781 Veto / Quash / Political Favor playable on an empty agenda deck (user decision: literal order) | builder | T-0780 (same `agenda_phase.py`, `R51.md`); T-0770 (`reactions_agenda.py`) | `docs/rules/R53.md`, `docs/rules/R51.md`, `src/core/agenda_phase.py`, `src/core/hooks/reactions_agenda.py`, `src/core/hooks/factions/xxcha.py`, `tests/rulings_general/test_rulings_ac_agenda_riders.py`, `tests/factions/test_rulings_xxcha.py`, `tests/test_reactions_agenda.py` | done (user decision 2026-12-20: option B - after one full pass the discard-on-reveal card is opened) |
| T-0782 Predictive Intelligence needs ordinary votes (user decision) | builder | T-0781 (same `agenda_phase.py`) | `docs/rules/R57.md`, `docs/rules/R55.md`, `src/core/agenda_phase.py`, `tests/test_pax_tech_generic_b.py`, `tests/test_pax_gate_notes_relics_agendas.py`, `tests/test_technologies_review.py` (+ `src/engine/legal.py`, `src/api/web_agenda.py`, `tests/rulings_general/test_rulings_agenda_phase.py`, `tests/engine/test_legal_no_additional_votes.py`) | done (frontend follow-up `agendaView.ts`/`VoteStep.tsx` still counts PI alone - see ticket Result, needs its own ticket) |
| T-0800 directed hits count a Sustain Damage use as the hits it cancels (NES stall), `sustain_one` Courageous guard, Hylarim input purity | builder | - (highest priority of wave 1: gate row D area) | `src/core/battle.py`, `tests/test_battle.py`, `tests/factions/test_l1z1x.py`, `tests/factions/test_yin.py` | done |
| T-0801 Raid Formation never blocks hit assignment after its offer is gone | builder | T-0800 (same `battle.py`) | `src/core/battle.py`, `tests/factions/test_argent.py` | done |
| T-0802 stalemate detection counts every die (galvanized, roll-twice) | builder | - | `src/core/battle_stalemate.py`, `tests/factions/test_rulings_nekro.py` | done |
| T-0803 production validation uses the view's blockade and ready planets (planet-ships, off-board planets) | builder | - | `src/core/production.py`, `src/api/routers/production.py`, `tests/test_production.py`, `tests/factions/test_naaz.py` | done |
| T-0804 card-grant units do not eat PRODUCTION; adjacent placements reach production hooks; lean reuses | builder | T-0803 (same `production.py`, `tests/test_production.py`) | `src/core/production.py`, `src/core/tactical.py` (`_DUAL_PRODUCTION` reuse only), `tests/test_production.py`, `tests/factions/test_saar.py` (+ `game_state.py` comment, hooks saar/bastion/crimson/argent/hacan and their tests) | done |
| T-0805 production window prices and limits units like the server | builder | T-0803 (router), T-0804 (`tests/test_production.py`); not with a designer ticket on `frontend/src/domains/production/**` | `src/api/routers/production.py`, `tests/test_production.py`, `frontend/src/domains/production/productionMath.ts`, `ProductionPanelBody.tsx`, their tests, the production view type (+ `tests/test_exploration_api.py` shape) | done |
| T-0806 reaction pause: second window in one step not skipped (Bribery), "More time" moves the bluff close, lean | builder | - | `src/core/reaction_pause.py`, `src/core/reaction_window.py`, `src/core/queued_plays.py`, `src/core/card_hold.py`, `tests/test_reaction_pause.py`, `tests/test_reaction_window.py` | done |
| T-0807 spend objectives count trade goods (Mirror Computing) and The Triad like the payment | builder | - | `src/core/objective_progress.py`, `src/core/objective_payment.py`, `tests/test_objective_progress.py` (+ `tests/factions/test_deepwrought.py`, `tests/rulings_general/test_rulings_r_abilities_coex.py`, `docs/rules/R62.md`) | done |
| T-0808 objectives: space stations are not planets (+ R23.1 line), catalog dock lookup, Push Boundaries test | builder | T-0807 (same `objective_progress.py`) | `docs/rules/R23.md`, `src/core/objective_progress.py`, `tests/test_objective_conditions.py` | done |
| T-0809 objective evaluations once per web-data build (measure first) | builder | - | `src/api/web_data.py`, `src/api/web_objectives.py`, `src/api/web_points.py`, `+tests/test_web_objectives_memo.py` (+ `src/api/web_game.py`, `src/core/objectives.py` evaluator param) | done |
| T-0811 Proxima Targeting VI stops writing the Harrow round-end bombardment marker (rulings 2026-12-20) | builder | T-0801 (same `battle.py`) | `src/core/battle.py`, `src/core/hooks/factions/bastion.py`, `tests/factions/test_bastion.py` | done |
| T-0812 combat assign-window openers + hit-target parser merged (user: before the night run) | builder | T-0811 (same `battle.py`); characterization tests first | `src/core/battle.py`, `tests/test_battle.py` (or `+tests/test_battle_assign_openers.py`) | done |
| T-0810 contract guard: every Activity action has its own feed headline (plan follow-up) | builder | T-0768 (`activity.py`), T-0769 (`describeActivity.tsx`) | `src/core/activity.py` (`ACTIVITY_ACTIONS` only), `+tests/test_activity_contract.py`, `describeActivity.tsx` + its tests only if cases are missing | done |
| T-0813 bot move refused under the game lock on a stale seq (409 `X-Expected-Seq`) | builder | - | `src/api/bot_runner.py`, `src/api/app.py`, `tests/engine/test_bot_runner.py` | done |
| T-0814 idle bot loop skips the legal scan on an unchanged, window-free seq | builder | T-0813 (same files) | `src/api/bot_runner.py`, `tests/engine/test_bot_runner.py` | done |
| T-0815 delete core helpers nothing calls | builder | - | the 16 `src/core/**` files listed in the ticket, `tests/test_pax_literal_guard.py` | done |
| T-0816 tests call the production path; test-only core helpers deleted | builder | T-0815 (shares `fracture.py`, `galvanize.py`, `planet_stats.py`, `relic_actions.py`) | the 11 helper modules + test files listed in the ticket table | done |
| T-0817 delete five unused frontend modules | builder | - | `frontend/src/domains/objectives/components/ObjectiveSeatMatrix/`, `frontend/src/shared/ui/Shimmer/`, `frontend/src/domains/cards/components/{ExplorationCardBack,RelicDeckCardBack,SecretDeckCardBack}/` (+ old deck detail windows and gradient utility classes, user decision 2026-12-20) | done |
| T-0818 drop unused `postcss` / `prettier` dev dependencies | builder | T-0748 committed (`frontend/package.json`) | `frontend/package.json`, `frontend/package-lock.json`, `frontend/postcss.config.cjs` | done |
| T-0819 vote screen counts Predictive Intelligence only on top of ordinary votes (T-0782 frontend follow-up) | builder | T-0782 | `frontend/src/domains/agenda/agendaView.ts`, `frontend/src/domains/agenda/VoteStep.tsx`, `frontend/src/domains/agenda/agendaView.test.ts`, `AgendaOverlaySpecial.test.tsx` | done (follow-up idea: Senate `voterSeats` ignores Executive Order trade goods) |
| T-0820 TableRoll layout test reads the turn-controls slot from its current CSS file | builder | - | `frontend/src/domains/dice/TableRoll.layout.test.ts` | done |
| T-0723 lore style guide: user verdict, no narrator closers | scribe | - (parallel with anything) | `docs/LORE_STYLE.md`, `.agents/skills/humanizer/SKILL.md` (Lore Mode only), `docs/tickets/README.md` (LORE-1 paragraph) | done |
| T-0722 relic copy test checks routing, not prose | builder | - (before T-0721 reaches `e2e:windows`) | `frontend/src/entities/lookup/relics.test.ts` | done |
| T-0713 designer: Council tallies + reaction strip, Trade chips (O11, O12, N1) | designer | T-0712 | `frontend/src/domains/agenda/**`, Trade primary in `frontend/src/domains/strategy/**`, `BottomHandDock/HeldPlayBanner*` (look) | done |
| T-0712 designer: strategy fan, board HUD, top bar at every scale (O8, N4) | designer | T-0711, T-0714 | `StrategyCardTable/**`, `shared/ui/StrategyCardPicker/**`, `layouts/BoardHud.tsx`, `ResourceBar/**` (look) | done |
| T-0711 designer: decision windows and action panel fit (O2, O3, O5, O9, N2, N5) | designer | T-0710 (one designer at a time), T-0708 | `frontend/src/domains/production/**`, `frontend/src/domains/strategy/**`, `frontend/src/shared/ui/AppModal.tsx`, `frontend/src/ds/**`, `StatusPhasePanel/**`, tactical action panel (look) | done |
| T-0710 designer: battle + invasion scenes fit (O1, S2, N3) | designer | T-0708 | `frontend/src/domains/battle/**`, `frontend/src/domains/invasion/**`, `frontend/src/domains/map/components/{CapacityModal,FleetPoolModal}*` (look) | done |
| T-0714 width/height breakpoints follow the scaled layout width | builder | T-0720, T-0711 (touches every CSS file: no designer may run beside it) | `frontend/src/state/uiScale.ts` (+ test), every `frontend/src/**/*.css` with a width/height `@media`, `+frontend/src/styles/noWindowMediaQueries.test.ts` | done |
| T-0720 fit board / scroll-to-planet centre beside the Activity glass | builder | T-0719 (frontend lane serial) | `frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx`, scroll-to-planet helper, `frontend/src/state/activityRail.ts`, `+.../layouts/fitBoard.test.ts` | done |
| T-0709 window sheets skip stale shots | builder | - (block 10a; not during a narrowed e2e of another ticket) | `scripts/window_sheets.py`, `tests/test_window_sheets.py`, `frontend/e2e/audit/windows.audit.ts` | done |
| T-0719 trading table visible to the opener (O7) | builder | T-0707 (same `domains/offers`) | `frontend/src/domains/offers/TransactionOfferPrompt.tsx` (+ test) | done |
| T-0707 pending decision always has a window (O6) | builder | T-0708 (one e2e at a time) | `frontend/src/domains/offers/{AbilityPrompts,OffersModal,DecisionColumn}.tsx` (+ tests), `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx` | done |
| T-0708 hand-dock clearance ignores a hidden dock (O4) | builder | - (block 10a, frontend lane first) | `frontend/src/domains/game-shell/components/BottomHandDock/useHandDockClear.ts`, `+.../useHandDockClear.test.ts` | done |
| T-0718 phase gate on `pending_strategy` + Crisis Pact Warfare owner active (PAX seed 37) | builder | T-0717, T-0716 | `src/core/turn_flow.py`, `src/core/phase_flow.py`, `src/core/status_phase.py`, `src/core/agenda_phase.py`, `src/core/strategic_action.py`, `src/core/game_state.py` (restore field), `tests/test_turn_flow.py`, `tests/test_pax_agendas_2.py` | done |
| T-0716 primary finish waits for a payment-triggered window (Leadership + Nano-Forge; PAX seeds 24, 58, 87) | builder | T-0715 (backend lane serial) | `src/core/strategic_action.py`, `tests/test_strategic_action_steps.py` | done |
| T-0715 same-event offer joins the open REACTION window; empty responders skipped (PAX seeds 2, 44, 84) | builder | - (block 10a; parallel with T-0717) | `src/core/triggers.py`, `docs/rules/R54.md` (54.7 b sentence), `tests/test_triggers.py` | done |
| T-0717 RULES: unresolved primary blocks phase/round change; Crisis Pact Warfare owner active; R30.2/30.3 refreshed | scribe | - (block 10a) | `docs/rules/R30.md`, `docs/rules/R51.md`, `docs/rules/R53.md`, `tests/rulings_status.json` (only if the guard asks) | done |
| T-0705 designer: whole UI judged at 2560x1440 with the UI scale + Settings slider look | designer | T-0703, T-0702 | `frontend/src/**` look (designer authority), minimum `frontend/src/domains/settings/**`, `frontend/src/ds/**`; never `frontend/src/entities/lore/**` | done |
| T-0706 UI scale grows gently above 1080p (2560x1440 ~108%, 4K 125%; user 2026-12-18 after T-0705 shots) | builder | T-0703 | `frontend/src/state/uiScale.ts` (+ test), `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, `frontend/src/ds/styleProps.ts` (comment) | done |
| T-0704 window + shell sweeps shoot 2560x1440; sheets prefer it | builder | - (block 9c; parallel with T-0703) | `frontend/e2e/audit/windows.audit.ts`, `frontend/e2e/audit/shell.audit.ts`, `frontend/e2e/opening.e2e.ts`, `scripts/window_sheets.py` (+ its test) | done |
| T-0703 UI scale: auto from window size (1080p reference) + Settings slider 75-150% | builder | - (block 9c, before T-0574's e2e run) | `+frontend/src/state/uiScale.ts`, `+frontend/src/state/uiScale.test.ts`, `+frontend/src/utils/layoutViewport.ts`, `frontend/src/state/appStore.ts`, `frontend/src/domains/settings/components/SettingsModal.tsx` (+ test), `frontend/src/styles/themeSharedTokens.css`, the JS viewport sites listed in the ticket (`utils/keepOnScreen.ts`, `hooks/useVisualViewport.ts`, `hooks/useDraggablePanel.ts`, `hooks/useResizablePanel.ts`, `ds/styleProps.ts`, `state/activityRail.ts`, `domains/map/**` pointer hooks, `domains/strategy/PromptDock.tsx`, `ContextMenu.tsx`, `MapTooltipPositioner.tsx`, `shared/ui/visualViewportModal.ts`, ...), app root mount; if the map-zoom check fails: `domains/game-shell/components/layouts/BoardHud.tsx`, `shared/ui/map/MapUI.module.css` | done |
| T-0702 UI decisions: 2560x1440 primary viewport + UI scale model | scribe | - (block 9c) | `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, `docs/tickets/README.md` | done |
| T-0698 frontend systems mirror generated from `assets/systems` (stale tile names) | builder | - (parallel with lore + engine lanes; not during an e2e/sweep run) | `scripts/gen_frontend_mirrors.py`, `frontend/src/entities/data/systems.ts`, `tests/test_frontend_mirrors_sync.py`, frontend tests asserting old tile names | done (627 tiles: 231 enabled + 396 kept; generator refuses a missing/empty mirror; builder Muse Ember 1.1, reviewer DeepSeek) |
| T-0701 bots use any-time relics via `/relic/use`; no RelicPlay for them | builder | T-0700 (same `test_actions_parity.py`) | `src/engine/{actions,actions_components,legal_components}.py`, `src/api/bot_http.py`, `tests/engine/{test_parity_components,test_actions_parity}.py` | done (`RelicUse` -> `/relic/use`, mapped; RelicPlay only for ACTION relics; engine suite green; nits: playability computed twice per scan, no engine-side no-dock negative case) |
| T-0700 engine suite: stale phase_next / reaction_pause_release expectations, fragile greedy + legal_choices tests | builder | T-0699 (engine suite runs serial) | `tests/engine/{test_passive_games,test_actions_parity,test_greedy,test_legal_choices,test_fuzz_games,test_bot_runner,test_simulate}.py` | done (full `-n auto tests/engine` 330 passed / 1 failed = `/relic/use`, T-0701; warfare on seed 14; per-test timeouts for slow simulations, global 300 s kept) |
| T-0699 game state JSON byte-stable: set fields dump sorted (fuzz `setup` round-trip) | builder | - (engine lane FIRST) | `src/core/game_state.py` (+ other `src/core` models with `set[...]` fields), `+tests/test_state_json_stable.py` | done (only `SetupState.home_placed/home_ready` are set fields; fuzz seed 11 now runs past setup and hits the 300 s pytest timeout - slow game, not a hang; handled in T-0700) |
| T-0695 official-game lore review: systems, planets; LORE-1 summary - Opus + humanizer | builder | T-0694, T-0690 | `frontend/src/entities/lore/cardLore.ts` (string values), `+docs/audit/2026-12-17/lore/{T-0695,SUMMARY}.md` | done (cancelled by the user 2026-12-19, not executed) |
| T-0694 official-game lore review: agendas, objectives, plots, deck cards, attachments, features - Opus + humanizer | builder | T-0693 | `frontend/src/entities/lore/cardLore.ts` (string values), `+docs/audit/2026-12-17/lore/T-0694.md` | done (cancelled by the user 2026-12-19, not executed) |
| T-0693 official-game lore review: technologies, units - Opus + humanizer | builder | T-0692 | `frontend/src/entities/lore/cardLore.ts` (string values), `+docs/audit/2026-12-17/lore/T-0693.md` | done |
| T-0692 official-game lore review: abilities, breakthroughs, notes, leaders - Opus + humanizer | builder | T-0691 | `frontend/src/entities/lore/cardLore.ts` (string values), `+docs/audit/2026-12-17/lore/T-0692.md` | done |
| T-0691 PAX lore sweep (paxLore + variant components in cardLore) - Opus + humanizer | builder | T-0697 + user checkpoint (then parallel with the DS lane) | `frontend/src/entities/lore/{paxLore.ts,cardLore.ts}` (string values; variant ids only in cardLore), `docs/PAX_LORE_AUDIT.md` (regenerated), `+docs/audit/2026-12-17/lore/T-0691.md` | done (3 attempts; blind rounds changed entries 10/15, 9/15, 12/15 clean vs official 7/10, 9/10, 8/10; residual flags carried into T-0695) |
| T-0690 DS technology / unit / token lore rewritten + whole-file read - Opus + humanizer | builder | T-0689 | `frontend/src/entities/lore/dsCardLore.ts`, `+docs/audit/2026-12-17/lore/T-0690.md` | done |
| T-0689 DS ability / breakthrough / note lore rewritten - Opus + humanizer | builder | T-0697 + user checkpoint (user notes into LORE_STYLE first) | `frontend/src/entities/lore/dsCardLore.ts` (`ability`, `breakthrough`, `promissoryNote`), `+docs/audit/2026-12-17/lore/T-0689.md` | done (162 captions rewritten, 3 attempts; blind rounds ours 14/20, 15/20, 15/20 vs official 4/10, 6/10, 5/10; residual flags and set templates carried into T-0690) |
| T-0697 DS leader lore: break up "Name verb-ed ..." openings + blind round, then USER CHECKPOINT (10 entries) | builder | T-0696 | `frontend/src/entities/lore/dsCardLore.ts` (`leader` map), `+docs/audit/2026-12-17/lore/T-0697.md` | done (Opus writer, 3 attempts; blind rounds: ours 16/20 then 19/20 clean vs official 3/10, 6/10; user checkpoint passed 2026-12-17: "jest dobrze", no notes) |
| T-0696 LORE_STYLE.md "Openings" passage (user note 2026-12-17: DS leaders open on the name far more than printed cards) | scribe | T-0688; PARKED until T-0257 is done (user 2026-12-17: lore after the tests) | `docs/LORE_STYLE.md` | done (Opus #high scribe; Opus review APPROVE, 2 nits accepted) |
| T-0688 DS leader lore rewritten from scratch - Opus + humanizer | builder | T-0687 | `frontend/src/entities/lore/dsCardLore.ts` (`leader` map), `dsFactionLore.ts` (one string: Bayari -> Bayan, user 2026-12-17), `+docs/audit/2026-12-17/lore/T-0688.md` | done (blind round 2: 17/20 ours clean vs 6/10 official; 3 flagged + tics fixed in attempt 3; attempt-2 text landed in 04830ef6 via the parallel session; awaiting USER CHECKPOINT before T-0689/T-0691) |
| T-0687 lore style guide from the published TI4 flavour - scribe on Opus #high + humanizer | scribe | T-0686 | `+docs/LORE_STYLE.md`, `docs/README.md` (one row) | done (Opus review APPROVE attempt 2; user review: tonal registers + signed-quote form; humanizer Lore Mode section rewritten by the user, local git-ignored file) |
| T-0686 lore provenance script (published vs ours, component source) | builder | - (block LORE-1, first) | `+scripts/lore_provenance.py`, `+tests/test_lore_provenance.py` | done (nits: `--component-class` untested in CLI test; duplicate asset keys resolve first-by-sorted-path, so `component_class` is arbitrary for ~11 rows) |
| T-0685 PAX 1.1 ruling gaps: Lucky Shot keeps its kills after a later Scramble reroll (user 2026-12-17), T-Ro and Intimidate Council todo rulings tested | builder | T-0655 | `docs/rules_pax/C_action_cards.md`, `tests/pax_rulings_status.json`, `tests/test_pax_lucky_shot_burial_sites.py`, PAX leader/objective tests (+ owning hook only if a test exposes a bug) | done |
| T-0656 docs for PAX 1.1 (plan ch. 14, D9-D11, pax-karty Black Spectrum 1.0 / 1.1) | scribe | T-0655 | `docs/plans/{pax-dodatek-plan,pax-karty}.md`, `docs/WARIANTY.md`, `docs/README.md`, `docs/PROGRESS.md`, `docs/PAX_COVERAGE.md` (regenerated) | done (backlog: frontend/trailer still selects "PAX 1.0 expansion" label) |
| T-0684 DS lore style pass like the official card lore (quotes, aphorisms, transmissions, length spread) - Muse Ember 1.1 + humanizer (user 2026-12-17, block DS-0) | builder | T-0682 | `frontend/src/entities/lore/dsCardLore.ts` | done (residual NITs in ticket) |
| T-0683 Codex faction page closes on an outside click / Escape, previous-next always visible, arrow keys (user 2026-12-17, block DS-0) | builder | T-0677 | `frontend/src/pages/public/codex/**`, `frontend/src/domains/setup/preview/{FactionPreview.tsx,*.module.css}` (scene layout only), `+fuzz_reports/codex/**` | done |
| T-0682 DS lore: units + DS tokens/attachments, final full-coverage check | builder | T-0681, T-0677, T-0678 | `frontend/src/entities/lore/{dsCardLore.ts,dsCardLore.test.ts}` | done (closer-cadence SHOULD_FIX carried into T-0684) |
| T-0681 DS lore: leaders - Muse Ember 1.1 + humanizer | builder | T-0680 | `frontend/src/entities/lore/{dsCardLore.ts,dsCardLore.test.ts}` | done |
| T-0680 DS lore: faction techs + promissory notes - Muse Ember 1.1 + humanizer | builder | T-0679 | `frontend/src/entities/lore/{dsCardLore.ts,dsCardLore.test.ts}` | done (attempt 2: de-templated) |
| T-0679 DS lore file + lookup + abilities and breakthroughs - Muse Ember 1.1 + humanizer | builder | T-0676 (parallel with T-0677/T-0678: disjoint files) | `+frontend/src/entities/lore/dsCardLore.ts`, `+frontend/src/entities/lore/dsCardLore.test.ts`, `frontend/src/entities/lore/lookupLore.ts`, `src/audit/card_sources.py` (allowlist only if flagged) | done (nits: no absolute count pin; DS unit branch of `unitLoreId` untested until T-0682) |
| T-0678 official faction-component chips show lore; missing texts written (+ `loststation`) - Muse Ember 1.1 + humanizer | builder | T-0677; before T-0672 starts | `frontend/src/domains/setup/{factionComponents.ts,FactionSummary.tsx,FactionSummary.test.tsx}`, `frontend/src/entities/lore/{cardLore.ts,lookupLore.test.ts}` | done |
| T-0677 PAX-only Discordant Stars group in the Faction Codex, read-only faction pages | builder | T-0676; before T-0672 starts | `frontend/src/pages/public/CodexPage.tsx`, `frontend/src/pages/public/codex/**`, `frontend/src/domains/setup/{FactionSummary.tsx,FactionSummary.test.tsx,factionComponents.ts,factionVariants.ts}`, `frontend/src/domains/setup/preview/FactionPreview.tsx`, `frontend/src/entities/lore/dsFactionLore.ts` (comment) | done (attempt 2: shared components, DS leader images; shots skipped) |
| T-0676 generated read-only DS Codex mirror (34 factions + components, Blue Reverie DS reworks, Edyn start tech override) | builder | - (block DS-0, first) | `+scripts/gen_ds_codex.py`, `+frontend/src/entities/data/dsCodex.ts`, `+assets/config/ds_codex.json`, `+tests/test_ds_codex_mirror.py`, `src/audit/card_sources.py` (allowlist only if flagged) | done (nit: all 112 DS units mirrored, 87 referenced) |
| T-0673 surface pass: in-game HUD (top bar, sidebar, right rail, bottom zone, announcements, floating windows; absorbs T-0636, T-0571, T-0586, T-0667) | designer (Astra) | T-0672 (designer lane); zone checkpoints may commit separately | `frontend/src/domains/game-shell/**`, `frontend/src/shared/ui/AppModal.*`, `frontend/src/domains/map/components/RemovalWindowModal.tsx`, `frontend/src/domains/strategy/cards/Politics.tsx`, `frontend/src/domains/player/components/PlanetCard/` (modifier only), their tests | done (unverified: AG-12 Council+Fleet Pool, populated Activity rail, live action->status band; 1366 fan +1 overlaps card 4) |
| T-0672 surface pass: front of house (boot, menu, lobby, intro, Stage I objective reveal) + DS primitives alignment (absorbs T-0669) | designer (Astra) | T-0670, T-0668, T-0671 (designer lane), T-0677, T-0678 (block DS-0, shared `pages/**` / `domains/setup/**`) | `frontend/src/ds/**`, `frontend/src/shared/ui/primitives/**`, `frontend/src/pages/**`, `frontend/src/domains/{network,setup,settings,tutorial}/**` (CSS + presentation markup), their tests, `frontend/e2e/audit/shell.audit.ts` (selectors) | done (polish left: objective-reveal empty band, lobby-browser left gap) |
| T-0671 surface pass: scenes (invasion + battle family; absorbs T-0663, T-0666) | designer (Astra) | T-0665, T-0670; designer lane NEXT | `frontend/src/domains/invasion/**` (CSS + class hooks), `frontend/src/domains/battle/**` (CSS + class hooks), `frontend/src/ds/{FullscreenWindow.*,SceneShell*}`, their tests, `frontend/e2e/tactical-flow.e2e.ts` (selectors) | done (nits: .brief / dock .who / notice formula have no CSS-contract test) |
| T-0675 main-menu title and T-0670 re-faced headings back to Ambroise / Handel Gothic (user 2026-12-17) | builder | T-0674 | `frontend/src/ds/{tokens.css,STYLE.md}`, `frontend/src/styles/tokenDiscipline.test.ts`, `frontend/src/pages/{StartScreen,MainMenu}.module.css`, `frontend/src/domains/setup/{FactionBackdrop,GameIntro}.module.css`, `frontend/src/domains/setup/preview/*.module.css`, `frontend/src/domains/victory/*.module.css`, `frontend/src/domains/network/LobbyRow.module.css`, `PlayerTab/board/LoreButton.module.css`, `docs/UI_DECISIONS.md` (one line) | done |
| T-0674 lore and quote font back to the Georgia serif (user 2026-12-17: Ambroise unreadable) | builder | T-0670 | `frontend/src/ds/{tokens.css,STYLE.md}`, `frontend/src/styles/tokenDiscipline.test.ts`, `frontend/src/domains/setup/{GlyphText.module.css,GlyphText.tsx}` (comments), `docs/UI_DECISIONS.md` (one line) | done |
| T-0670 one gold (#fca22b), one type system (Slider titles, Ambroise quotes, one size ladder), token guard + raw-colour ratchet | builder | T-0665 (builder lane; touches `BattleOverlay.module.css` literals); before T-0671 | `frontend/src/ds/{tokens.css,typography.tsx,styleProps.ts,STYLE.md}`, `frontend/src/styles/{tiChrome.css,typography.css,themeContract.css}`, `frontend/src/domains/chronicle/chronicleTokens.css`, colour/font literal swaps in the ~33 CSS modules listed by its Step 1 (token swaps only), `+frontend/src/styles/tokenDiscipline.test.ts`, `+frontend/src/styles/rawColourBaseline.json`, `docs/UI_DECISIONS.md` (one line) | done (nits: ratchet baseline can be raised by hand, `var(--x, Georgia)` fallbacks and comma-form gold rgba slip the guard; stale GlyphText comments) |
| T-0669 design-system alignment pass (one type scale, primitives centred and evenly inset) | designer (Astra) | T-0668, T-0667 | `frontend/src/ds/**`, `frontend/src/shared/ui/primitives/**`, `frontend/src/styles/{typography.css,tiChrome.css,themeContract.css}` | done (superseded by T-0670 + T-0672, user 2026-12-17; not executed) |
| T-0668 audit checks: row misalignment, side insets, part-width banners | builder | T-0665 (same `windows.audit.ts`), T-0670 (builder lane); before T-0672 / T-0673 (same `PhaseSweep.tsx`); e2e ports never during a designer shot run | `frontend/e2e/audit/{windowChecks.ts,windowChecks.test.ts,windows.audit.ts,shell.audit.ts}`, `KeyMoments/PhaseSweep.tsx` (one attribute) | done (nits: ~3000 row FPs remain - ObjectiveTable text vs cell, StoresGauge gutter, hint chip svg; real PhaseSweep transient only proven via fixture) |
| T-0667 phase change announced once, edge to edge, centred | designer (Astra) | T-0666 (designer lane) | `frontend/src/domains/game-shell/components/{KeyMoments,PhaseNoticePanel,Notifications}/**` | done (superseded by T-0673, user 2026-12-17; not executed) |
| T-0666 invasion scene look + smooth hand-over to the ground battle | designer (Astra) | T-0665, T-0663 | `frontend/src/domains/invasion/*.module.css` (+ class hooks), `InvasionFx.tsx` (visual), `BattleOverlay.tsx` (transition hooks only) | done (superseded by T-0671, user 2026-12-17; not executed) |
| T-0665 tactical invasion opens the fullscreen invasion scene; ground combat follows and returns | builder | T-0661, T-0662, T-0664 | `frontend/src/domains/invasion/**` (tsx + tests, not `*.module.css`), `TacticalActionWindow/{TacticalActionPanel.tsx,TacticalActionWindow.tsx,TacticalActionWindow.test.tsx}`, `frontend/src/pages/GameMapPage.tsx` (mounts), `frontend/e2e/{tactical-flow.e2e.ts,flowBudget.ts}`, `frontend/e2e/audit/windows.audit.ts`; +`src/api/web_game.py` (`invasionPossible` view field), `tests/test_web_data.py`, `frontend/src/entities/data/types.ts`, `TacticalActionWindow/tacticalSteps.ts` (orchestrator scope extension, attempt 3) | done (server restart; nit: empty-step note says "Invasion resolved" next to "Nothing to land here") |
| T-0664 UI decisions: fullscreen invasion scene + ground battle scene, framed scenes keep the dock | scribe | - (FIRST) | `docs/UI_DECISIONS.md` | done |
| T-0663 battle scene framed under the top bar, dock in the composition | designer (Astra) | T-0662; designer lane NEXT | `frontend/src/domains/battle/**` (CSS + class hooks), `frontend/src/domains/battle/battleCenterLayout.test.tsx` | done (superseded by T-0671, user 2026-12-17; not executed) |
| T-0662 hand dock visible over battle: scene portal layer below the dock, modals above; real `--map-viewport-top` at `:root` | builder | T-0661 (frontend builder lane, e2e ports) | `frontend/src/styles/{zIndexVariables.css,zIndexVariables.test.ts,themeSharedTokens.css,overlays.css}`, `frontend/src/ds/{base.css,overlays.tsx,FullscreenWindow.tsx,FullscreenWindow.test.tsx}`, `frontend/src/shared/ui/map/MapUI.module.css` (viewport-top lines), `BottomHandDock/BottomHandDock.module.css` (comment only), `frontend/e2e/tactical-flow.e2e.ts` | done (user 2026-12-17: dock > battle > grant; nits: stale 3180 comments in `ProductionOverlay.module.css:7-13`, grant tests, `base.css:80-81`, `overlays.css:64-66`) |
| T-0661 landing not stuck after a commit opens a choice (stage cleared, next only when no decision) | builder | - (FIRST frontend builder) | `frontend/src/domains/invasion/{InvasionPanelBody.tsx,InvasionPanelBody.test.tsx}` | done (nit: defender / component / cargo-left negatives untested) |
| T-0660 coexist choice (Viper EX-23, Research Team) asked once per planet per invasion + R40 I7b | builder | - (pytest lane; parallel to frontend) | `docs/rules/R40.md`, `src/core/game_state.py` (`InvasionState`), `src/core/hooks/factions/{deepwrought,firmament}.py`, `tests/factions/{test_firmament,test_deepwrought,test_flows_firmament}.py`, `tests/test_pax_capture.py`, `tests/rulings_status.json` | done (nit: no test for a second planet after a decline) |
| T-0655 PAX 1.1 Taivra, Imperial Seal, Support for the Throne, Malevolency | builder | T-0654 | `assets/data/{leaders,promissory_notes}/black_spectrum.json`, `src/core/hooks/factions/{ghost,winnu}.py`, `src/core/hooks/promissory_pax.py`, leader/note tests | done (restart; attempt 3 also fixed T-0652 regressions: Shielding test, mypy, PAX lore audit regen) |
| T-0654 PAX 1.1 faction cards (IC, LGF, VPW, Reclaimer, Archon's Gift) | builder | T-0653 | `assets/data/{technologies,units,breakthroughs}/black_spectrum.json`, `src/core/hooks/factions/{yin,winnu,sardakk,xxcha}.py`, `src/core/card_amounts.py`, faction tests | done (restart; nits: IC infantry input offers up to 3 regardless of ships destroyed, stale xxcha.py:919 comment) |
| T-0653 PAX 1.1 general technologies + Light/Wave Deflector | builder | T-0652 | `assets/data/technologies/black_spectrum.json`, `assets/config/pax.json`, `src/core/hooks/{technologies_pax,technologies}.py`, `src/core/movement_paths.py`, activity files, PAX tech tests, `tests/factions/test_flows_pax_tech.py` | done (restart; IE now one unit after rework) |
| T-0652 PAX 1.1 Lucky Shot + Ancient Burial Sites | builder | T-0651, T-0650 | `assets/data/action_cards/black_spectrum.json`, `assets/config/pax.json`, `src/core/hooks/{action_cards_units,action_card_inputs,reactions_agenda}.py`, SCD pause point, activity files, `+tests/test_pax_lucky_shot_burial_sites.py`, `tests/factions/test_flows_action_cards.py` | done (restart; nits: 4th copy of trait tuples, Scramble vs Lucky Shot order decided by user 2026-12-17 -> T-0685) |
| T-0651 PAX 1.1 Hack Election + Overrule | builder | T-0648, T-0647 | `assets/data/action_cards/black_spectrum.json`, `src/core/hooks/{reactions_agenda,action_cards_board,action_card_inputs_board}.py`, `src/core/agenda_phase.py`, `src/core/reaction_pause.py`, activity files, `tests/test_pax_action_cards.py`, `tests/factions/test_flows_action_cards.py` | done |
| T-0650 PAX 1.1 new objectives (4 public, 3 secret) | builder | T-0649 | `assets/data/{public,secret}_objectives/black_spectrum.json`, `assets/config/pax.json`, `src/core/{objective_progress,objective_payment,activity}.py`, `describeActivity.tsx`, `+tests/test_pax_objectives_structures.py`, objective/flow/activity tests | done |
| T-0649 PAX 1.1 objectives with new conditions | builder | T-0647, T-0648 | `assets/data/public_objectives/black_spectrum.json`, `src/core/objective_progress.py`, objective test files, `tests/rulings_status.json` | done |
| T-0657 PAX Prophet's Tears passive never exhausts (rule bug from the exhausted-passive audit; allowed under the freeze, pytest lane, can run now) | builder | - | `src/core/hooks/relics_combat.py`, `tests/test_pax_relics_a.py`, `tests/test_pax_relic_immunity.py`, `docs/rules/R59.md` | done |
| T-0659 intro shows the second quote, punctuation-blind lore match (Mahact "KNEEL.") | builder | - | `frontend/src/domains/setup/introDossier.ts`, `frontend/src/domains/setup/introDossier.test.ts` | done |
| T-0658 menu transmission: frame 32 DS portraits + redrawn Yin / Letnev / Hacan (and Muaat check), quote a bit left, shorter fade on the portrait's right edge; designer checks on own shots, no before/after sets for the user (user request 2026-12-16, freeze exception) | designer (Astra) | designer lane: after the current designer item | `frontend/src/pages/home/{portraitFraming.ts,portraitFraming.test.ts,Transmission.module.css,Transmission.test.tsx}`, `frontend/public/faction_portraits/*.png` (commit the user's new files) | done |
| T-0648 rules for PAX 1.1 (R67, rules_pax, R41/R53/R55/R62, rulings_status) | scribe | - (user answered P1-P24 on 2026-12-16) | `docs/rules/{R41,R53,R55,R62,R67}.md`, `docs/rules_pax/*.md`, `tests/rulings_status.json` | done |
| T-0647 PAX 1.1 numbers-only + wording-only data, wording verified in code | builder | T-0646 | `assets/data/{public_objectives,action_cards,leaders,units,technologies}/black_spectrum.json` (listed entries), `tests/test_objective_progress.py`, `tests/test_pax_objectives_{public,secret}.py`, `tests/test_pax_gate_objectives.py`, `tests/test_pax_kit.py`, `tests/test_pax_coverage.py`, `docs/PAX_COVERAGE.md` (regenerated); code only where the wording check fails | done |
| T-0646 PAX content set `pax-1.1`; `pax-1.0` saves rejected (PAX 1.1 block, step 9a) | builder | step 9 done | `assets/config/pax.json` (version), `src/core/{variants,game_state,new_game}.py`, `src/api/routers/{network,rules}.py`, `src/arena/{config,match}.py` (docstrings), `frontend/src/entities/data/officialSources.ts` + comment files listed in the ticket, every test holding the `"pax-1.0"` literal | done |
| T-0645 Milty slice card shows exactly what is in the slice: optimal R/I/flex badges + total, specialty / wormhole / legendary icons, own anomaly icons (user 2026-12-16) | designer (Astra) | T-0609; designer lane NEXT after T-0568 (user request) | `frontend/src/domains/setup/creator/{SliceCard.tsx,SliceMiniMap.tsx,MiltyPreview.module.css,miltySettings.ts (read)}` + tests, `frontend/src/domains/setup/room/milty/{SlicesTab.tsx,MiltyDraft.module.css}`, `+frontend/src/shared/ui/AnomalyIcon*` (inline SVG, user grant) | done |
| T-0643 boot opening: studio + SKN logo cards with skip, loader without jumps, once per session (user 2026-12-16) | designer (Astra) | T-0607; designer lane NEXT (before T-0609), never with T-0608 (same `StartScreen.*`) | `frontend/src/pages/{StartScreen.tsx,StartScreen.module.css}`, `+frontend/src/pages/home/BootOpening.*`, `+frontend/public/brand/{adeptus,jugo}.webp`, `+fuzz_reports/boot_opening/**`, `frontend/index.html` (scope grant) | done |
| T-0644 empty tactical steps keep their windows (Emergency Repairs w/o shooter, start-of-invasion cards) + R19/R40/R54 | builder | - (pytest lane; parallel to frontend builders) | `docs/rules/{R19,R40,R54}.md`, `src/core/{tactical,space_cannon,invasion,reaction_pause}.py`, `src/engine/legal*.py` (only if needed), `tests/rulings_general/test_rulings_ac_combat_move.py`, `tests/rulings_status.json` | done |
| T-0642 action panel + activation bubble look (absorbs T-0582, T-0566) | designer (Astra) | T-0641, T-0635, T-0633 | `TacticalActionWindow/*.module.css`, `invasion/*.module.css`, `production/*.module.css`, `MovementStepPanel` / `SpaceCannonStepPanel` CSS, `map/components/ActivationConfirm.module.css` (+ class hooks) | done |
| T-0641 production inside the action panel (one finish control; granted productions use the same frame) | builder | T-0640 (same panel files, `GameMapPage.tsx`) | `+frontend/src/domains/production/ProductionPanelBody.*`, `frontend/src/domains/production/**`, `TacticalActionWindow/**`, `frontend/src/pages/GameMapPage.tsx` (mounts), `frontend/e2e/flowBudget.json` | done (1366 regression -> T-0642) |
| T-0640 invasion inside the action panel (one body for simple + full invasion; `InvasionOverlay` fullscreen retired) | builder | T-0639 (same panel files) | `+frontend/src/domains/invasion/InvasionPanelBody.*`, `frontend/src/domains/invasion/**`, `TacticalActionWindow/**`, `frontend/src/pages/GameMapPage.tsx` (mounts), `frontend/e2e/flowBudget.json` | done |
| T-0639 no click without a decision: movement ends after Fly, battle close continues, no empty "Next step" | builder | T-0637, T-0638 | `frontend/src/domains/game-shell/components/TacticalActionWindow/**` (+`useAutoContinue.ts`), `frontend/e2e/flowBudget.json` | done |
| T-0638 e2e tactical flow test: clicks per step, panel position, shot per step (baseline) | builder | - (ports :8100/:5273: never during a designer shot run or another e2e) | `+frontend/e2e/{tactical-flow.e2e.ts,flowBudget.ts,flowBudget.json}`, `frontend/package.json` (one script) | done |
| T-0637 UI decisions: one action panel (a) + fluid flow / click budget (g) | scribe | - (FIRST of block 89) | `docs/UI_DECISIONS.md` | done |
| T-0636 bottom HUD zone in one pass (absorbs T-0572 dock size / map-pick yield and T-0590 planet card look) | designer (Astra) | T-0634, T-0588, T-0589; designer lane after T-0642 | `BottomHandDock/{BottomHandDock.module.css,HoldControls.module.css,useHandDockClear.ts}` (+ class hooks in `BottomHandDock.tsx`, `HandCard.tsx`, `SecondaryQueueChip.tsx`, `HoldControls.tsx`), `TurnControls/TurnControls.module.css` (+ class hooks in `TurnControls.tsx`), `player/components/PlanetCard/` (modifier only) | done (superseded by T-0673, user 2026-12-17; not executed) |
| T-0635 top bar declutter: short step trail (position only, skipped steps marked), fewer chips | designer (Astra) | T-0633; designer lane after T-0570 | `frontend/src/layout/{SiteHeader.tsx,GamesBar.tsx}`, `frontend/src/shared/ui/{AppHeader.tsx,HeaderGameControls.tsx}`, `frontend/src/domains/network/{WhoAmIBadge,TurnStatusChip,LiveBadge}.*`, `frontend/src/domains/game-shell/components/TacticalTrail/**`, `frontend/src/pages/GameMapPage.tsx` (header children) | done |
| T-0634 turn panel keeps its size off-turn (buttons greyed, "Turn - <player>") | builder | - | `frontend/src/domains/game-shell/components/TurnControls/{TurnControls.tsx,TurnControls.module.css,+TurnControls.test.tsx}` | done |
| T-0633 designer's own in-game style spec `frontend/src/ds/STYLE.md` + its tokens | designer (Astra) | T-0632; designer lane after T-0608, before T-0568 | `+frontend/src/ds/STYLE.md`, `frontend/src/ds/tokens.css`, `frontend/src/styles/typography.css`; orchestrator at commit: one pointer line in `docs/UI_DECISIONS.md` + `docs/README.md` | done |
| T-0632 in-game UI review: game table outside decision windows (top bar, boards, tech, objectives, SC table, map chrome) | orchestrator (Opus verdicts) | - ; shot runs (:8100/:5273) BEFORE T-0607 or between two designer tickets, never during one | runs only; `+docs/audit/2026-12-16/INGAME_REVIEW.md`, `+fuzz_reports/ingame_review/**` (git-ignored) | done |
| T-0631 ds public `SceneShell`; technology off the private ds module (production leaves with T-0641) | designer | T-0622; designer lane before T-0567 | `frontend/src/ds/{FullscreenWindow.*,+SceneShell.*,index.ts}`, `frontend/src/domains/technology/TechnologyOverlay.tsx`, `frontend/src/domains/production/ProductionOverlay.tsx` | done |
| T-0630 PROGRESS.md under 40 KB | scribe | - | `docs/PROGRESS.md`, `docs/archive/PROGRESS_ARCHIWUM.md` | done |
| T-0629 pre-existing red backend tests (presence lobby join, emelpar literal guard, others found) | builder | T-0624, T-0625, T-0626 (full backend run; serial pytest) | `tests/test_presence.py`, `tests/test_pax_literal_guard.py`, + files of other failures listed in its Result | done |
| T-0628 briefing window closes via ds Modal, no `@base-ui` import | builder | - | `frontend/src/domains/briefing/FactionBriefing.tsx` (+test) | done |
| T-0627 12 px guard catches bare em < 1; paywall notice fixed | builder | - | `frontend/src/styles/minFontSize.test.ts`, `frontend/src/domains/setup/FactionBackdrop.module.css`, other offenders' `*.module.css` (font-size lines only) | done |
| T-0626 briefing guard: file name vs frontmatter, malformed file 422 | builder | - | `src/core/faction_briefing.py`, `tests/test_faction_briefing.py` | done |
| T-0625 home setup unit keys + structure limits from web-data | builder | - | `src/api/web_setup.py`, `frontend/src/entities/data/types.ts` (`GameSetupHome`), `frontend/src/domains/setup/HomeSetupPanel.tsx` (+test), `tests/test_web_data.py` or `tests/test_game_setup.py` (setup payload test) | done |
| T-0624 dead lobby starting-tech leftovers | builder | - | `frontend/src/domains/network/setupSync.ts` (+test), `src/api/routers/network.py`, `frontend/src/domains/setup/setupSteps.ts` (+test) | done |
| T-0623 planet globes from oversized tile art (Creuss) | builder | - | `frontend/src/entities/lookup/planetTileArt.ts`, `+frontend/src/entities/lookup/planetTileArt.test.ts`, `frontend/src/domains/setup/{introDossier.test.ts,GameIntro.test.tsx}` (expectations only) | done |
| T-0622 UI principle (f) "balanced layout, no jumping" + criterion in every open designer ticket and T-0574 | scribe | - (FIRST) | `docs/UI_DECISIONS.md`, `docs/tickets/T-{0566,0567,0568,0570,0571,0572,0574,0582,0586,0587,0590,0596,0607,0608,0609,0618,0631}-*.md` | done |
| T-0621 12 px font floor back to green: lore button, faction backdrop, tactical trail | builder | - | `frontend/src/domains/player/components/PlayerTab/board/LoreButton.module.css`, `frontend/src/domains/setup/FactionBackdrop.module.css`, `frontend/src/domains/game-shell/components/TacticalTrail/TacticalTrail.module.css` | done |
| T-0620 briefings: PoK, Keleres, Thunder's Edge (13) | scribe | T-0616 + user approval; parallel with T-0619 (disjoint files) | `+docs/briefing/*.md` (13 aliases) | done (superseded: the user writes the briefings) |
| T-0619 briefings: 14 base-game factions | scribe | T-0616 + user approval of the pilot | `+docs/briefing/*.md` (14 base aliases) | done (superseded: the user writes the briefings) |
| T-0618 briefing window look (dossier) | designer (Opus Medium) | T-0617, T-0616 (content for shots), T-0614 (same family), T-0628 (same `FactionBriefing.tsx`); designer lane | `frontend/src/domains/briefing/{FactionBriefing.tsx,FactionBriefing.module.css}`, `+fuzz_reports/briefing/**` | done (dossier header, four sections, More below cue, quiet "Ruling · heading" labels; Astra, 3 attempts) |
| T-0617 briefing window: auto-open after the intro for the viewer's faction, "Briefing" on the faction sheet | builder | T-0615; user's uncommitted `LoreButton.*` committed first | `+frontend/src/api/useFactionBriefing.ts`, `+frontend/src/domains/briefing/**`, `frontend/src/pages/GameMapPage.tsx` (one mount line), `frontend/src/domains/player/components/PlayerTab/board/FactionSheet.tsx` | done |
| T-0616 briefing pilot: Creuss, Hacan, Nekro (STOP after: user approves) | scribe | T-0615 | `+docs/briefing/{ghost,hacan,nekro}.md` | done |
| T-0615 faction briefing: md format, parser, `GET /factions/{id}/briefing`, source guard | builder | T-0612 (same `schemas/setup.py`, `routers/game.py`) | `+docs/briefing/README.md`, `src/config.py`, `+src/core/faction_briefing.py`, `src/api/schemas/setup.py`, `src/api/routers/game.py`, `+tests/test_faction_briefing.py`, release packaging file (grep), `docs/README.md` | done |
| T-0614 game intro spotlight look; home planet globe, crop sharpness judged by eye | designer (Opus Medium) | T-0613; designer lane | `frontend/src/domains/setup/{GameIntro.tsx,GameIntro.module.css}`, `+fuzz_reports/intro/**` | done |
| T-0613 game intro: home planet globe(s) cut from the tile (not the hex), quote pair, dossier rows, spotlight schedule from 3 s | builder | T-0612 | `frontend/src/domains/setup/{GameIntro.tsx,GameIntro.module.css}`, `+frontend/src/domains/setup/{introDossier.ts,introDossier.test.ts,useIntroSpotlight.ts,GameIntro.test.tsx}`, `frontend/src/entities/lookup/planetTileArt.ts` + `frontend/src/domains/invasion/InvasionFx.tsx` (helper move only, if needed) | done |
| T-0612 faction info carries both asset quotes + the dossier (`information`) | builder | - (pytest lane) | `src/core/models.py`, `src/api/schemas/setup.py`, `src/api/routers/game.py`, `tests/test_api.py`, `frontend/src/api/useNewGame.ts` | done |
| T-0611 main-menu transmission: prev/next arrows by the quote, whole quote fades in (user 2026-12-15) | builder | T-0610 (same `Transmission.tsx`); before T-0608 | `frontend/src/pages/home/{Transmission.tsx,Transmission.module.css,Transmission.test.tsx}` | done |
| T-0610 PAX on: DS factions (portrait + user quote) in the menu rotation | builder | - (needs the user's quotes for content; mechanism lands without them); before T-0608 | `frontend/src/pages/home/{Transmission.tsx,Transmission.test.tsx,portraitFraming.ts,portraitFraming.test.ts}`, `frontend/src/pages/MainMenu.tsx` (prop wiring), `+frontend/src/entities/lore/dsFactionLore.ts`, `+frontend/src/entities/lore/dsFactionLore.test.ts`, `src/audit/card_sources.py` (allowlist only if flagged) | done |
| T-0609 lobby browser, creator, lobby room / Milty on the style | designer (Opus Medium) | T-0607, T-0595 (same `setup/room`, `setup/preview`); designer lane | `frontend/src/domains/network/LobbyBrowser.*`, `frontend/src/domains/setup/{creator,room}/**` (CSS + presentation markup), `frontend/e2e/audit/shell.audit.ts` (two Milty tab shots) | done |
| T-0608 main menu + Settings / How to play / Load game modals on the style (incl. ex-T-0604) | designer (Opus Medium) | T-0607 (uses `PageFrame`, tokens), T-0610 (same menu, DS channels in the shots), T-0611 (keeps its arrows + quote fade; "no arrows" superseded); designer lane | `frontend/src/pages/{MainMenu,StartScreen}.*`, `frontend/src/pages/home/**` (CSS + presentation markup), `frontend/src/shared/ui/PaxDlcTile*`, `frontend/src/domains/settings/components/SettingsModal*`, `frontend/src/domains/tutorial/HowToPlayModal*`, `frontend/src/domains/network/LobbyScreens*` | done |
| T-0607 shared `PageFrame` in ds; Rules, Components, Codex, Round, News on it | designer (Opus Medium) | T-0606; designer lane | `+frontend/src/ds/PageFrame.*`, `frontend/src/ds/{index.ts,tokens.css}`, `frontend/src/domains/rules/RulesBrowserPage.*`, `frontend/src/pages/public/**`, `frontend/src/domains/library/**` (layout CSS) | done |
| T-0606 pre-game style review: style spec + PG findings per screen (Opus verdicts) | orchestrator | T-0605 | `+docs/audit/2026-12-15/PREGAME_REVIEW.md`, `docs/tickets/QUEUE.md` (notes line) | done |
| T-0605 shell audit shoots every pre-game screen at 1280/1366/1920 | builder | - (FIRST of the pre-game pass; e2e ports :8100/:5273 - not during a designer shot run) | `frontend/e2e/audit/shell.audit.ts` | done |
| T-0604 menu transmission block narrower at 1101-1366 px | designer | - | `frontend/src/pages/home/Transmission.module.css` | done (superseded by T-0608, user 2026-12-15; not executed) |
| T-0603 Domna offer cheap on big maps, same legal moves | builder | T-0576 (same `planets_legendary.py`, `test_legendary_planets.py`; pytest lane) | `src/core/hooks/planets_legendary.py` (Domna block only), `tests/test_legendary_planets.py` | done |
| T-0602 feed names the DS legendary abilities (variant-aware planet lookup) | builder | T-0585, T-0593 (same `describeActivity.tsx` / `Named.tsx`) | `frontend/src/entities/lookup/{planets.ts,+planets.test.ts,variantData.ts}`, `frontend/src/domains/game-shell/components/GameEventPanel/eventFormatting.ts`, `ActivityPanel/{describeActivity.tsx,describeActivity.legendaries.test.tsx}` | done |
| T-0597 PillTray test comment matches the layout-effect claim | builder | - (any time) | `frontend/src/shared/ui/PillTray.test.tsx` (comment only) | done |
| T-0596 look: setup window + Custodians / Stage I reveal ceremony | designer | T-0594, T-0622, T-0625 (`HomeSetupPanel.tsx`), T-0627 (css); designer lane FIRST (director 2026-12-16) | `frontend/src/domains/setup/{GameSetupOverlay.module.css,+HomeSetupPanel.module.css}` (+ class hooks) | done |
| T-0595 lobby drops the starting-tech chooser | builder | T-0594; T-0536 + T-0537 committed (parallel Milty session owns `setup/room`) | `frontend/src/domains/setup/{FactionSummary.tsx,preview/**,room/LobbyRoom.tsx,room/useLobbyRoom.ts,useSetupStore.ts}` + tests, `src/api/lobby_draft.py`, `tests/test_lobby_draft_settings.py` | done |
| T-0594 setup window on one screen (home + secret, Ready, reveal + Begin) | builder | T-0593 | `frontend/src/domains/setup/{GameSetupOverlay.tsx,FactionSummary.tsx,+StartingTechChoice.tsx,+HomeSetupPanel.tsx,+HomeSetupPanel.test.tsx,+GameSetupOverlay.test.tsx}`, `frontend/src/api/{useBoardEditor.ts,boardQueries.ts}`, `frontend/e2e` (setup helpers only) | done |
| T-0593 setup web-data (`setup.home`, `setup.ready`) + Activity lines | builder | T-0592 | `src/api/web_setup.py`, `src/core/activity.py`, `frontend/src/entities/data/types.ts`, `describeActivity.tsx`, `tests/test_web_data.py`, `tests/test_activity.py`, `+describeActivity.setup.test.tsx` | done |
| T-0592 setup core: HOME stage, `/setup/home`, Ready, auto Custodians + Stage I reveal, bots, engine `setup_home` | builder | T-0591, T-0583 (pytest lane) | `src/core/{game_setup,game_state,faction_setup,new_game,actor}.py`, `src/engine/{legal,actions}.py`, `src/api/bot_http.py`, `src/api/routers/setup.py`, `tests/setup_helpers.py`, `tests/test_game_setup.py`, `tests/test_wait_reasons.py`, `tests/test_network_game.py`, `tests/engine/test_actions_parity.py` | done |
| T-0591 rules: setup window (home placement, starting tech in game, auto Custodians + reveal), R26 Saar fix, R16 PAX choosers | scribe | - (FIRST of the setup chain) | `docs/rules/{R45,R02,R16,R26}.md` | done |
| T-0590 look: planet cards in the hand dock | designer | T-0589; designer lane after T-0587 | `BottomHandDock/BottomHandDock.module.css`, `frontend/src/domains/player/components/PlanetCard/` (modifier only) | done (superseded by T-0636, director 2026-12-16; not executed) |
| T-0589 pay with planets from the hand (click or drag) | builder | T-0588, T-0641 (`ProductionPanelBody.tsx`) | `+frontend/src/state/paymentBridge.ts` (+test), `frontend/src/domains/offers/PaymentTiles.tsx` (+test), `frontend/src/domains/production/ProductionOverlay.tsx`, BottomHandDock files | done |
| T-0588 hand dock Planets tab + tab filter | builder | T-0563 (done); any time, before T-0636 | `frontend/src/domains/game-shell/components/BottomHandDock/{BottomHandDock.tsx,HandCard.tsx,BottomHandDock.test.tsx}`, `frontend/src/domains/player/components/PlayerCardPlanetsArea/**` | done |
| T-0587 look: turn log headers, step headings, dense lines, search/export bar | designer | T-0586 | `ActivityPanel/ActivityPanel.module.css` (+ class hooks) | done (superseded by T-0586, director 2026-12-16; not executed) |
| T-0586 feed docked as the right rail (foldable, `L`) + turn log look (absorbs T-0587) | designer | T-0579 (same `PannableMapView.tsx`), T-0585; designer lane after T-0571 | `frontend/src/domains/game-shell/components/FloatingMapToolbar/**`, `frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx` | done (superseded by T-0673, user 2026-12-17; not executed) |
| T-0585 feed lines: no avatar column, kind icon, unit names with hint | builder | T-0584 | `ActivityPanel/{ActivityPanel.tsx,Named.tsx,describeActivity.tsx}` + their tests | done |
| T-0584 feed as a turn log: chronological, Round > Phase > Turn > Step, fold, search, export | builder | T-0583 | `frontend/src/domains/game-shell/components/ActivityPanel/{ActivityPanel.tsx,+activityTree.ts,+activityTree.test.ts,+activitySearchText.ts,+activitySearchText.test.ts,+ActivityPanel.test.tsx}` | done |
| T-0583 Activity entries carry `turn_player` and `step` | builder | T-0577 (pytest lane) | `src/core/activity.py`, `frontend/src/api/boardQueries.ts` (`Activity` type), `tests/test_activity.py` | done (restart) |
| T-0582 look: step box, activation bubble (trail moved to T-0635) | designer | T-0579, T-0580, T-0581, T-0635; designer lane after T-0635 | `TacticalActionWindow.module.css`, `ActivationConfirm.module.css` (+ class hooks) | done (superseded by T-0642, director 2026-12-16; not executed) |
| T-0581 tactical wizard becomes a small step box (no stepper) | builder | T-0580, T-0575 | `frontend/src/domains/game-shell/components/TacticalActionWindow/{TacticalActionWindow.tsx,TacticalActionPanel.tsx,tacticalSteps.ts,TacticalActionWindow.module.css,TacticalActionWindow.test.tsx}` | done |
| T-0580 step trail in the top bar (phases + tactical steps and sub-steps) | builder | T-0579 | `+frontend/src/domains/game-shell/components/TacticalTrail/**`, `frontend/src/layout/SiteHeader.tsx`, `frontend/src/domains/game-shell/components/GameStatePanel.tsx` (exports only) | done |
| T-0579 activation asks for confirmation (map click, token drag, tile menu) | builder | T-0575 (same tactical area; one FE builder at a time is fine) | `frontend/src/state/appStore.ts`, `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx`, `frontend/src/domains/map/components/{MapTile.tsx,hooks/useTokenDrag.ts,hooks/useTokenDrag.test.tsx,+ActivationConfirm.tsx,+ActivationConfirm.module.css,+ActivationConfirm.test.tsx}`, `frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx` | done |
| T-0578 AGENTS.md records the block 84 UI decisions (trail, activation confirm, planets in hand, feed) | scribe | - (any time) | `+docs/UI_DECISIONS.md`, `docs/README.md` (retargeted by the user 2026-12-15); `AGENTS.md` / `CLAUDE.md` one planet sentence (applied with the user's grant) | done |
| T-0577 engine vs HTTP agree on `boosts` after an action-card play (replay mixed seed 16) | builder | T-0576 (pytest lane) | `src/engine/actions.py` or `src/core/action_cards.py` or `src/api/routers/action_cards.py` (root cause only), `tests/engine/test_actions_parity.py` | done (scope + `src/core/settle_labels.py` shared settle labels, 7 routers, engine; restart) |
| T-0576 Tarrock prediction on an Elect Player agenda: no `player` option ref (replay agenda seed 60) | builder | - (FIRST backend lane) | `src/core/hooks/planets_legendary.py`, `tests/test_legendary_planets.py` | done |
| T-0574 full window re-sweep + eye review, gate row E refreshed | orchestrator | T-0563..T-0573 done + block 84 designers T-0582, T-0586, T-0587, T-0590, T-0596 done (director 2026-12-14) + T-0602, T-0603, T-0607..T-0610 done (director 2026-12-15) + T-0622 (criterion (f)), T-0618, T-0631 done (director 2026-12-16); not during T-0257 | `+docs/audit/2026-12-15/WINDOWS_VERIFY.md`, `docs/audit/gate_manual.json`, `docs/audit/GATE.md` | done |
| T-0573 pre-game residuals: main menu, lobby browser, Codex gallery (SH-01..12, SH-23..26, SH-30) | designer | T-0572; T-0537 done (shared shell audit) | `frontend/src/pages/MainMenu.*`, `frontend/src/domains/network/LobbyBrowser.*`, `frontend/src/pages/public/codex/**` | done (superseded by T-0606..T-0609, user 2026-12-15; not executed) |
| T-0572 hand dock yields to map picks, never covers the sidebar (AG-19, AG-29, AG-30) | designer | T-0571, T-0563 (same folder) | `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.*` + its tests | done (superseded by T-0636, director 2026-12-16; not executed) |
| T-0571 floating modals clear the hand dock; Politics full card names (SC-11, AG-06, AG-07, AG-10..12, AG-14, AG-15) | designer | T-0570, T-0636 (dock height) | `frontend/src/shared/ui/AppModal.*`, `frontend/src/domains/map/components/RemovalWindowModal.tsx`, `frontend/src/domains/strategy/cards/Politics.tsx` + their tests | done (superseded by T-0673, user 2026-12-17; not executed) |
| T-0570 Status phase window fills the free area (SC-07..10) | designer | T-0568 | `frontend/src/domains/game-shell/components/StatusPhasePanel/**` | done |
| T-0569 battle / council hidden under production show a "waiting" pill (SC-17, SC-18); re-check first, may close as superseded | builder | T-0565, T-0567, T-0568 (same overlay files), T-0641 | `+frontend/src/hooks/useCoveringWindow.*`, `frontend/src/domains/{production/ProductionOverlay.tsx,battle/BattleOverlay.tsx,agenda/AgendaOverlay.tsx}` + their tests | done |
| T-0568 Galactic Council + setup objectives layout (AG-02, AG-03, AG-05, AG-21..25, SC-19) | designer | T-0567 | `frontend/src/domains/agenda/**` | done |
| T-0567 battle window: banner clearance, summary, captions, assign hits (AG-17, AG-18, AG-27); opens from / returns to the action panel | designer | T-0631 (public `SceneShell`), T-0568 | `frontend/src/domains/battle/**` | done |
| T-0566 invasion on the scene shell (SC-05, SC-06, AG-28) | designer | - | `frontend/src/domains/invasion/**` | done (superseded by T-0640 + T-0642, director 2026-12-16; not executed) |
| T-0565 production on the scene shell (SC-12..16, AG-26) | designer | T-0564 | `frontend/src/domains/production/**` | done |
| T-0564 Technology research on the scene shell (SC-02..04, AG-08) | designer | T-0563 | `frontend/src/domains/technology/**` | done |
| T-0563 reaction/held-play banners: readable text column, one timer, Sabotage heading (SC-01, AG-16, AG-20) | designer | - (designers one at a time) | `frontend/src/domains/game-shell/components/BottomHandDock/{ReactionBannerShell,ReactionPauseBanner,HeldPlayBanner}.*` + their tests | done (3 attempts; follow-up: stacked banner 223 px on strategy-card pauses) |
| T-0562 card-source guard: drop the stale `silence` allowlist entry (guard red since T-0550) | builder | - (any time) | `src/audit/card_sources.py` | done |
| T-0575 Space Cannon step panel hides fire / pass while the assignment is paused | builder | T-0558 | `frontend/src/domains/game-shell/components/{SpaceCannonStepPanel.tsx,SpaceCannonStepPanel.test.tsx}` (path fixed by director 2026-12-14) | done |
| T-0561 battle lore: attacker-only ground texts to attacker pools; Skilled Retreat draw = withdrawal; mutual-destruction feat fixed | builder | T-0560 (same `buildChronicle.ts`), T-0551 + T-0552 (same `activity.py`, `describeActivity.tsx`, `test_activity.py`) | `src/core/activity.py` (`_battle_summary`), `src/core/chronicle.py`, `tests/test_activity.py`, `tests/test_chronicle_feats.py`, `frontend/src/entities/lore/{battleLore.ts,battleLore.test.ts}`, `frontend/src/domains/battle/BattleSummary.tsx`, `frontend/src/domains/map/components/SystemDossier/SystemBattleHistory.tsx`, `frontend/src/domains/chronicle/buildChronicle.ts` (`combat.end` block), `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` | done |
| T-0560 chronicle `{Ae}`/`{Be}` epithet closes its own comma | builder | - | `frontend/src/domains/chronicle/{buildChronicle.ts,buildChronicle.test.ts}`, `frontend/src/entities/lore/chronicleLore.ts` (header comment only) | done |
| T-0559 restore official lore texts (9 card/planet entries, 5 faction lore transcriptions, Letnev + Hacan current lore) | scribe | - (lore files; parallel-safe vs code tickets) | `frontend/src/entities/lore/{cardLore,factionLore}.ts` (string values only) | done |
| T-0558 R3: Space Cannon assignment survives a destruction pause | builder | T-0556 (may share `space_cannon.py`) | `src/core/space_cannon.py`, `src/core/destruction.py` (only at the root cause), `tests/test_space_cannon.py` | done (grew to engine legal, panel `paused`, wait reason, Crash Landing; panel buttons -> T-0575) |
| T-0557 R2: engine `held_release` is not presence (parity with HTTP) | builder | - (parallel-safe vs T-0556; pytest batches not at once) | `src/engine/actions.py`, `tests/engine/test_actions_parity.py` or `tests/test_card_hold.py` | done (official/mixed65 clean; pax/mixed16 now stops on an `action_card_play` boosts parity mismatch) |
| T-0556 R1: Assail never evaluated vs the neutral side (AFB `KeyError: 'neutral'`) | builder | - (FIRST; blocks T-0257) | `src/core/hooks/factions/firmament.py`, (only if a site indexes `state.players`) the T-0448 call sites in `src/core/{battle,combat_bombardment,invasion_bombard,space_cannon}.py`, `src/core/hooks/action_cards_economy.py`; `tests/factions/test_firmament.py` | done (3 R1 dumps clean; pax/agenda60 now stops on a Tarrock `ref kind 'player'` bug from T-0552) |
| T-0600 faction preview: leader chips clickable (detail card) | builder | - | `frontend/src/domains/setup/preview/**`, `frontend/src/pages/public/codex/FactionCodexPage.test.tsx` | done |
| T-0601 main menu transmission polish: no gap, centred speaker, slower quote, block further left, portraits flush left, lighter blur (user) | designer | T-0598 | `frontend/src/pages/home/{Transmission.tsx,Transmission.module.css,Transmission.test.tsx,portraitFraming.ts,portraitFraming.test.ts}` | done |
| T-0599 Milty "Generate draft" refused by a leftover lobby draft ("not a Milty lobby") | builder | T-0535 | `src/api/routers/lobby_milty.py`, `tests/test_lobby_milty.py`, `frontend/src/domains/setup/creator/**`, `frontend/src/pages/StartScreen.tsx`, `frontend/src/domains/network/{useLobby.ts,setupSync.ts}`, `frontend/e2e/milty-draft.e2e.ts` | done |
| T-0598 main menu quote block: no gap under the title, speaker out of the title line, nicer quote (user quick fix) | designer | T-0539 | `frontend/src/pages/home/{Transmission.tsx,Transmission.module.css,Transmission.test.tsx}` | done |
| T-0555 Opus quality check of the lore | orchestrator | T-0554 | same six lore files, `docs/audit/2026-12-14/LORE_REVIEW.md` | done |
| T-0554 humanizer pass over all our lore (cards, PAX, factions, voice lines, chronicle, battles; official text untouched) | orchestrator | T-0553 (same file) | `frontend/src/entities/lore/{cardLore,paxLore,factionLore,factionVoiceLines,chronicleLore,battleLore}.ts`, `+docs/audit/2026-12-14/LORE_REVIEW.md` | done |
| T-0553 lore for DS tiles + planets in cardLore.ts (humanizer) | scribe | T-0549 | `frontend/src/entities/lore/cardLore.ts` (DS entries only) | done |
| T-0552 PAX legendaries Prism, Tarrock | builder | T-0551 (same files) | as T-0551 + `src/core/agenda_phase.py`, `frontend/src/domains/technology/**` (only if needed) | done |
| T-0551 PAX legendaries Silence, Echo, Domna | builder | T-0550 | `src/core/hooks/planets_legendary.py`, `src/core/activity.py`, `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `tests/test_legendary_planets.py`, `tests/factions/test_flows_planets.py`, `tests/test_activity.py` | done |
| T-0550 PAX content set loads the DS map tiles and planets | builder | T-0549 | `src/core/registry.py`, `src/core/variants.py`, `assets/config/pax.json`, `+tests/test_pax_ds_tiles.py` | done |
| T-0549 rules: PAX adds DS map tiles d100-d123 + 5 legendaries (R67, R60, R44) | scribe | T-0530 (same `R44.md`) | `docs/rules/R67.md`, `docs/rules/R60.md`, `docs/rules/R44.md` | done |
| T-0542 orchestrator loop: Muse Ember workers, edge-case reviewer brief, Opus screenshot check for designers | orchestrator | - (user applies or grants the `.opencode/**` edit) | `.opencode/agents/orchestrator.md` | done (applied with the user's grant 2026-12-14) |
| T-0541 lobby faction board scrolls smoothly | designer | - (any time; before T-0536 touches `FactionBoard.tsx`) | `frontend/src/domains/setup/room/{FactionBoard.module.css,FactionThumb.tsx}` + its test | done |
| T-0540 faction preview: abilities -> leaders -> lore -> voices; quote above a centred portrait on a starfield | designer | - (any time; one designer at a time) | `frontend/src/domains/setup/preview/**`, `frontend/src/domains/setup/{FactionBackdrop.tsx,FactionBackdrop.module.css}`, `frontend/src/pages/public/codex/**` | done |
| T-0539 main menu: frame every portrait, centre quote and caption | designer | T-0538 | `frontend/src/pages/home/{portraitFraming.ts,Transmission.module.css}` | done |
| T-0538 main menu: no stats row, no pause/arrows, per-faction portrait framing table | builder | - (any time; frontend `src/pages` only) | `frontend/src/pages/{MainMenu.tsx,MainMenu.test.tsx}`, `frontend/src/pages/home/{Transmission.tsx,Transmission.module.css,Transmission.test.tsx,+portraitFraming.ts,+portraitFraming.test.ts}` | done |
| T-0537 look: creator, slice settings window, Milty preview, Milty lobby | designer | T-0536, T-0541 (same `setup/room` css) | `frontend/src/domains/setup/creator/*.module.css`, `frontend/src/domains/setup/room/**/*.module.css`, `frontend/e2e/audit/shell.audit.ts` | done |
| T-0536 Milty draft in the lobby (order strip, Slices/Factions/Positions, picks, live map, start) | builder | T-0535 | `+frontend/src/domains/setup/room/milty/**`, `frontend/src/domains/setup/room/{LobbyRoom.tsx,LobbyRoom.test.tsx,SeatRow.tsx,SeatBoard.tsx,useLobbyRoom.ts,FactionBoard.tsx,factionBoard.ts}`, `+frontend/e2e/milty-draft.e2e.ts` | done |
| T-0535 Milty in the creator: counts, bans, slice settings window, host preview + rerolls + accept | builder | T-0533, T-0534 | `frontend/src/domains/setup/creator/**`, `frontend/src/domains/network/useLobby.ts`, `frontend/src/pages/StartScreen.tsx` | done |
| T-0534 Milty lobby API (generate/reroll, accept, start, ban, pick, bots, `/game/new` from the draft) | builder | T-0532, T-0533 | `+src/api/routers/lobby_milty.py`, `src/api/app.py`, `src/api/lobby_draft.py`, `src/api/routers/network.py`, `src/api/routers/game.py`, `+tests/test_lobby_milty.py` | done |
| T-0533 lobby creator before the lobby; fixed vs editable settings; Random faction mode | builder | T-0530 (parallel to T-0531/T-0532: disjoint files; pytest batches not at once) | `src/api/lobby_draft.py`, `tests/test_lobby_draft_settings.py`, `+frontend/src/domains/setup/creator/**`, `frontend/src/domains/network/{LobbyBrowser.tsx,LobbyBrowser.test.tsx,setupSync.ts}`, `frontend/src/pages/StartScreen.tsx`, `frontend/src/domains/setup/{useSetupStore.ts,room/SettingsColumn.tsx,room/LobbyRoom.tsx,room/LobbyRoom.test.tsx}`, `frontend/e2e/{fixtures.ts,network-game.e2e.ts,audit/shell.audit.ts}` | done |
| T-0532 Milty draft state: factions, bans, snake, bot picks, map assembly (core) | builder | T-0531 | `+src/core/milty_draft.py`, `+tests/test_milty_draft.py` | done |
| T-0531 Milty slice geometry, value and generation (core) | builder | T-0530 | `+src/core/milty_slices.py`, `+assets/data/milty/tile_tiers.json`, `+tests/test_milty_slices.py` | done |
| T-0530 rules: lobby creator, lobby types, Milty draft + slice generation (R44 44.5c/44.5d) | scribe | - (FIRST of block 81) | `docs/rules/R44.md` | done |
| T-0529 shared scene shell (centred, banner clearance); exploration + relic reveal on it | designer | T-0524 | `frontend/src/ds/{FullscreenWindow.tsx,FullscreenWindow.test.tsx,+FullscreenWindow.module.css}`, `frontend/src/domains/exploration/{ExplorationOverlay.tsx,ExplorationOverlay.module.css}`, `frontend/src/domains/relics/{RelicRevealScene.tsx,RelicReveal.module.css}`, `frontend/src/styles/zIndexVariables.css` | done (Muse Ember designer, attempt 3; scope + MoreBelow moved into `ds` (`useMoreBelow`, `MoreBelowCue`, `MoreBelowAnchor`; `shared/ui/MoreBelow` re-exports, AppModal uses the anchor), `styles/overlays.css` bottom reserve from `--hand-dock-clear`; `FullscreenWindow layout="scene"` = centred in the free area, banner/top-bar clearance, one scroll + cue; exploration and relic reveal on it, both carry `data-fullscreen-overlay`; `--z-relic-reveal`; relic fits 1366x768 without scrolling; shots `fuzz_reports/scene-shell/shots/` all centred dx 0 / dy -6) |
| T-0528 draft-table look (seat list left, portrait tiles centre, large map right, settings/chat under it) | designer | T-0526, T-0527 | `frontend/src/domains/setup/room/*.module.css` | done (Muse Ember designer, attempt 2; scope + presentation-only hooks in `DraftTable.tsx`, `LobbyRoom.tsx`, `FactionBoard.tsx`, `SeatBoard.tsx` (%-geometry, speaker crown), `SeatPopover.tsx` (speakerIndex), `SeatRow.tsx`; dark seat list left with Start pinned, 3:4 portrait tiles centre, map right with Settings/Chat tabs under it; rename input and select captions always visible; SH-13..17 fixed; nits: at 1366x768 seat 4's last row already scrolls in the seat list (6 seats always scroll), guest / live draw-two / <1100 px not photographed) |
| T-0527 lobby as a draft table: seats left, tabbed centre (Factions board), fixed map right, order-strip slot; preview -> pick; old picker removed | builder | T-0525, T-0511 (same `setup/room/` hooks) | `frontend/src/domains/setup/room/{LobbyRoom.tsx,LobbyRoom.test.tsx,SeatRow.tsx,SettingsColumn.tsx,+DraftTable.tsx,+DraftTable.module.css,+DraftTable.test.tsx,+factionBoard.ts,+factionBoard.test.ts,+FactionBoard.tsx,+FactionBoard.module.css,FactionPickerModal.tsx (deleted),FactionPickerModal.module.css (deleted)}`, `frontend/e2e/{fixtures.ts,network-game.e2e.ts}` | done (attempt 3; scope + starting-tech chooser passed through `setup/preview/**` to FactionSummary (Winnu 1, Argent 2, deferred none), shared `room/FactionThumb.tsx` (no art request for "" / random), preview modal mounted only while open, board preview-only for an unprojected seat during a live deal, `e2e/audit/shell.audit.ts` tile -> dialog (`faction-preview`), `e2e/{solo-game,training-game}.e2e.ts` (solo timeout 180 s; T-0518 `data-picked` selectors moved to the card button); `npm run e2e` 12/12 (one earlier full run ended on the failure report hint - watch for a flake), `e2e:shell` 6/6; nits: second "Choose" click after a tech choice re-picks and wipes the techs, preview prev/next follows the board filter) |
| T-0526 faction preview window layout (near fullscreen, portrait flush, lore beside, one scroll) | designer | T-0525, T-0524 | `frontend/src/domains/setup/preview/**` (styles + modal markup) | done (Muse Ember designer, attempt 3; scope + `pages/public/codex/FactionCodexPage.{tsx,module.css}` (Codex page uses the same scene layout); large flush portrait column + one scrolling content column (quote, voices, lore at full length, leaders, summary, starting-tech chooser), cue in its own row, pinned prev / Choose for seat N / next bar; voice labels spaced (SH-28), lore contrast (SH-29), Try it enlarged (SH-30); local z-index under `isolation: isolate`; shots `fuzz_reports/shell/shots/preview-*-temp__{1366,1920}.png`; nit: <1200 px stacked layout and icon fallback not photographed) |
| T-0525 router-free `FactionPreview` from the Codex page + `FactionPreviewModal` logic/tests | builder | T-0519 (`FactionSummary.tsx`, `pages/public/**`) | `+frontend/src/domains/setup/preview/**`, `frontend/src/pages/public/codex/{FactionCodexPage.tsx,FactionCodexPage.module.css}` | done (attempt 2; scope + `VoiceStrip` moved from `pages/public/codex/` to `domains/setup/preview/`; `order` prop expects collapsed variant families (representative slot), `seatLabel` is caller text) |
| T-0524 visual review of menu, lobby, picker and scene windows at 1366/1920 | orchestrator | T-0523; CPU alone | runs only; `+docs/audit/2026-12-14/SHELL_REVIEW.md` | done (SH-01..30, SC-01..19, AG-01..30 + main-menu list; director: menu ticket, scene-shell migrations, SC-01 banner narrow column, SC-17/18 hidden windows under production; no exploration/relic save in the corpus) |
| T-0523 shell screenshot audit (menu, lobby, picker, codex) + `centred` check in the window sweep | builder | - (frontend e2e only; its run needs the CPU alone) | `frontend/e2e/audit/{windowChecks.ts,windowChecks.test.ts,windows.audit.ts,gallery.mjs}`, `+frontend/e2e/audit/shell.audit.ts`, `frontend/package.json` (one script) | done (`npm run e2e:shell` 6/6, 12 shots, 0 findings, gallery `fuzz_reports/shell/shots/index.html`; nits for T-0524/director: multi-child scenes (production, battle, invasion, technology, council) measured at the root so `centred` passes vacuously; relic reveal has no `data-fullscreen-overlay` marker -> not measured; free-area formula duplicated; shell clip check looser than `evaluateClippedButtons`) |
| T-0522 human playtest checklist (gate row F) incl. N1, 2+ pills, trade table @1280 | scribe | - (any time) | `+docs/audit/PLAYTEST_CHECKLIST.md`, `docs/audit/gate_manual.json`, `docs/tickets/README.md` (one line) | done (row F stays `not run` until the user's game; nit: checklist says "Draw Cultural" = aria-label, visible button reads "Draw") |
| T-0521 battle pill in the tray, unique pill numbers, scenes hide the Technology overlay, hero dice blocks | designer | T-0520, T-0515, T-0516 | `frontend/src/domains/battle/BattleOverlay.*`, `frontend/src/shared/ui/PillTray.tsx`, `frontend/src/domains/technology/TechnologyOverlay.tsx`, `frontend/src/domains/game-shell/components/KeyMoments/**` (scene hook use), `frontend/src/hooks/useBlockingScene.ts` | done (Muse Ember designer, attempt 2; scope + `shared/ui/DraggablePill.tsx`; battle join/return pill in the shared tray with its own key; pill `#n` claimed in a layout effect (StrictMode-safe, unique per commit); Technology overlay stays mounted but hidden under a scene (focus + scroll kept); hero moments mark `data-blocking-scene` for the whole scene incl. dice wait, board phase, Seethe; useBlockingScene untouched; nit: stale comment `PillTray.test.tsx:151-153`) |
| T-0520 HUD bottom stack fits at 1280 px (hand, slot, turn panel, chip, toast) | designer | T-0499 (one designer at a time) | `frontend/src/domains/game-shell/components/{TurnControls,BottomHandDock,FloatingMapToolbar,Notifications}/**` (layout), `frontend/src/domains/dice/**`, `frontend/src/hooks/useHudMetric.ts` | done (Muse Ember designer, attempt 3; scope + `hooks/useDecisionZone.ts` attributeFilter, `SecondaryQueueChip.tsx` tone; re-measure on animation/transition end, hand panel anchored between top bar and chip, dock clamp without a floor, narrow dock header wraps to two rows (relic/tech/boost counts shed, kept in aria-labels), toast fallback 54 px, Council column clears the banner; shots `fuzz_reports/windows/shots/official/t0520-*`; dice toast not photographed (live rolls only); nit: at 1280 the cards-panel header corner sits under the Warfare prompt/zoom float) |
| T-0519 public pages + lobby browser polish (leaders once, seat count, home a11y, DS Tabs, news copy) | builder | - (director 2026-12-14: files disjoint from T-0512; was "same `frontend/src/domains/network/` test run" - if both are in flight, run that vitest folder after T-0512 lands; unblocks T-0525) | `frontend/src/domains/setup/FactionSummary.tsx`, `frontend/src/pages/public/**`, `frontend/src/pages/home/**`, `frontend/src/ds/**` (Tabs only), `frontend/src/domains/network/{LobbyRow.tsx,LobbyBrowser.test.tsx}`, `frontend/src/content/whatsNew.ts`, `frontend/src/domains/library/**` (export only) | done (attempt 2; codex leaders strip follows the derived faction (Obsidian leaders once); shared `LabAction` with a `size` prop; "N/M filled" counts bots; whatsNew qualified to Quick windows on) |
| T-0518 strategy small fixes: capped Leadership headline, picker aria-pressed, typed secondary ability | builder | T-0517 (same BottomHandDock folder test run) | `frontend/src/domains/strategy/cards/Leadership.tsx` (+ test), `frontend/src/shared/ui/StrategyCardPicker/**`, `frontend/src/entities/data/types.ts`, `BottomHandDock/ReactionPauseBanner.tsx` | done (attempt 2: card buttons wrapped in `<li>` so `aria-pressed` reaches AT; picker test mock fixed - red since `95a09fe9` T-0475; follow-ups: at-cap Leadership PaymentPicker still spendable without a waste warning, `per_token || 3` fallback kept) |
| T-0517 "What just happened" reuses the Activity filter; banner style scoped; toggle test | builder | T-0494 (same `HeldPlayBanner.module.css`) | `frontend/src/domains/game-shell/components/ActivityPanel/{RecentActivity.tsx,+filter export}`, `BottomHandDock/{HeldPlayBanner.tsx,HeldPlayBanner.module.css,+HeldPlayBanner.test.tsx}`, `frontend/src/shared/ui/DecisionFrame/**` | done (attempt 2; shared `activityFilter.ts` + `ActivityLine.tsx` used by ActivityPanel and RecentActivity; `.text > span` scoping already from T-0434, now pinned by a test; unused `hideRecentActivity` removed) |
| T-0516 both heroes purged at round end get a hero moment | builder | - (frontend; parallel-safe) | `frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts`, `+.../KeyMoments/roundEndPurge.test.ts` | done (detector was already right; real cause = stage key `${seq}-${kind}` shared by both heroes, scope + `KeyMomentStage.tsx` `momentSceneKey`; nits: stability test compares one object to itself, tide/wormhole identity partial; in-browser restart unverified) |
| T-0515 focus restore after scenes and pills; checkbox not a typing target; M for Keleres | builder | T-0497 (same `PromptDock.tsx`) | `frontend/src/hooks/{useBlockingScene.ts,useKeyboardShortcuts.ts}` + tests, `frontend/src/shared/ui/PillTray.tsx`, `frontend/src/domains/strategy/PromptDock.tsx` (+ test) | done (attempt 2; scope + `shared/ui/DraggablePill.tsx` (+test); M for Keleres already worked since T-0463 - no change; `select` counts as a typing target; awaitingMapPick fallback lives in the hook; real-browser focus into just-unhidden wrappers unverified) |
| T-0514 spectators see no offers; "Not now" per game; battle offers shown once | builder | - (frontend; parallel-safe vs backend chain and designers) | `frontend/src/domains/offers/{OffersModal.tsx,AbilityPrompts.tsx,AbilityPrompts.test.ts,HandReactionPrompts.tsx}` + the dismissal store, `+frontend/src/domains/offers/decisionOffersForPlayer.test.ts`, `frontend/src/domains/game-shell/components/GameStatePanel.test.tsx` | done (attempt 2; scope + `GameStatePanel.tsx` showAll, `BottomHandDock.tsx` one line, store `reactionPlayables.ts` per-game + per-namespace buckets; nits: namespace inferred from key / `COMPONENT_KINDS` duplicate, prune skips players absent from `available`) |
| T-0513 lobby chat/log on `core.chat.ChatLog` | builder | T-0512 (same `network.py`) | `src/api/routers/network.py`, `src/core/chat.py`, `tests/test_chat.py`, `tests/test_network_game.py` | done (attempt 2; `ChatMessage` gains kind/code/params (params not hashed), `ChatLog` seq high-water survives trim/clear, strict envelope parse for the lobby (kind-less entry / bare list -> 409), legacy bare-list game chat still loads, `visible()` never emits a sender-less row; forked lobby JSON store removed; wire shape unchanged) |
| T-0512 lobby lifecycle guards (join/chat/draft after start, bounded params, spectator expiry, listing, speaker index, watch token) | builder | T-0511 (same `network.py`) | `src/api/routers/network.py`, `src/api/lobby_discovery.py`, `src/api/seats.py`, `src/api/lobby_draft.py`, `src/core/new_game.py`, `src/api/schemas/setup.py`, their tests, `frontend/src/domains/network/{lobbyNavigation.ts,useLobby.ts}` + tests | done (attempt 3; scope + `src/api/{app,context}.py`, `routers/game.py`, `tests/engine/test_bot_runner.py`, one comment in `setup/room/lobbySettings.ts`; persisted `game_started` lifecycle flag on the seat registry (set by /game/new, cleared by /lobby/open reset, inferred on load for pre-flag saves) gates join/chat/draft with 409; seat registry clock injected (`now` required); spectators expire after 120 s silence, fresh grace on load; mapString bounded; speaker index in seating order, clamped; ?watch=1 fails closed and never overwrites a seat token; restart) |
| T-0511 lobby draw-two offers secret per seat; no host rewrite; catalog names, fair weights | builder | T-0505, T-0510 (serial) | `src/api/routers/network.py`, `src/api/lobby_draft.py`, `src/core/faction_deal.py`, `tests/test_network_game.py`, `tests/test_faction_deal.py`, lobby room hooks in `frontend/src/domains/setup/room/` only if needed | done (attempt 2; scope + `src/api/routers/game.py` start guard `check_draw_two_picks` (422 while a human seat's faction is not from its offers, bots exempt), public `factionPicked` booleans, `setupSync.ts`, `useLobbyRoom.ts`; bot deal pick clears startingTech; PATCH refuses `factionOffers` and `__serverDeal`; picked faction stays public per R28; restart) |
| T-0510 backend tidy: stale comments, bot-seat filter, no bluff in bots-only games, real deadline asserts | builder | T-0509 (serial) | `src/core/agenda_phase.py` (comment), `src/core/activity.py` (comment), `src/core/bot_seat.py`, `frontend/src/entities/data/boardQueries.ts` (comment), `tests/test_reaction_bluff.py`, `tests/test_reaction_pause.py` | done (attempt 2; scope + `src/core/reaction_window.py` gate `>= 2` humans, `docs/rules/R54.md` 54.13 line; comment file is `frontend/src/api/boardQueries.ts`; restart) |
| T-0509 Imperial deferred secondary through the timing API + declined-Favour test | builder | T-0508 (serial) | `src/core/timing.py`, `src/core/strategy_cards/imperial.py`, `src/core/strategic_action.py`, `tests/test_strategy_diplomacy_politics_imperial.py` | done (`timing.park_deferred_secondary` + marker-aware invariant; step-offer baseline at first submission; Favour is mandatory (R60.md:23) so "declined" = tactical+fleet answer; nits: `restore_deferred_secondary` dead, park allows `pending is window`, `interrupt` still no-ops while suspended (RULES 42.1 latent), Custodia placed on board in the test, no save round-trip test) |
| T-0508 superseded Codex originals never enter a game; drop the 2 xfails | builder | T-0507 (serial) | the tech pool / research path in `src/core/technology*.py` (one central filter), `tests/factions/test_flows_generic_tech.py` | done (`superseded_technology_ids()` from `declare_superseded`, checked in pool/listing + 5 mutation entry points; both xfails gone; nits: HOOK-CANDIDATE marker missing at `faction_setup.resolve_starting_tech`, error string x5, Firmament Extract / PAX Inheritance Systems lists still offer an owned original in legacy states (offer-then-raise), `faction_flip.become` not atomic) |
| T-0507 five proposed PAX ruling statuses + Imperial Arbiter map text | builder | T-0506 (serial) | `tests/pax_rulings_status.json`, `assets/data/agendas/absol.json`, its generated mirror if any, the Arbiter test file | done (0 PAX `todo`; Arbiter mapText "equal to or less", test in `test_pax_agendas_2.py`; `docs/PAX_LORE_AUDIT.md` regenerated by the orchestrator; nit for director: search-warrant/5 test proves speaker-first + pass-on only, cannot tell speaker from initiative order (status reason should say so; docstring still ASSUMPTION)) |
| T-0506 Raid Formation counts the final AFB dice after a Scramble reroll | builder | T-0503 (pytest batches serial) | `src/core/battle.py`, `src/core/hooks/factions/argent.py`, `tests/factions/test_argent.py`, `tests/factions/test_flows_argent.py` | done (attempt 3; scope + `save_migrations.py` (schema 2->3, legacy raid entries settled), `src/engine/legal.py` (no assign while the raid choice is pending), `R62.md:150` citation = raid-formation/2 + user decision; assign/sustain refused while the choice is open; restart; nits: engine imports private `battle._raid_choice_pending` - make public; `docs/audit/text_vs_code/official/argent.md:5` stale name until regenerated) |
| T-0505 rules: spectator watch, 200 release answer, secret draw-two offers | scribe | - (any time) | `docs/rules/R44.md` (or the lobby section), `docs/rules/R54.md` | done (attempt 2; secret offers written in R28 as "planned, not yet in code (T-0511)" - T-0511 must flip that bullet to present tense) |
| T-0504 replay the 14 old fuzz dumps on HEAD, archive the fixed ones (gate row D) | orchestrator | - (CPU alone, ~14 single games; before T-0257) | runs only; `+docs/audit/2026-12-14/STALE_DUMPS.md`, `docs/audit/GATE.md`; `fuzz_reports/` (git-ignored) | done (7/14 pass and archived; 7 still fail on newer causes: R1 `KeyError: 'neutral'` in AFB = regression from T-0448 `assail_modifier` (4 dumps, real games too), R2 `held_release` probe flips `reaction_prefs.responded` (2), R3 `space_cannon.py:1276` continuation assert (1) -> director tickets; T-0257 waits for R1) |
| T-0503 condition tests for the 20 untested objectives + sweep credit (gate row B) | builder | - (backend chain FIRST) | `+tests/test_objective_conditions.py`, `src/audit/compliance_sweep.py`, `tests/test_compliance_sweep.py`, `docs/audit/GATE.md` (regenerated) | done (attempt 2: archetype credit in PAX needs same text as official; row B GREEN official + PAX 0/0; the 10 Black Spectrum replacements credited by their own PAX rulings tests; note: boundary tests read thresholds from `objective_progress.threshold`, all 20 hand-checked vs assets) |
| T-0499 production badge, Status window cue, Technology panel corners (J, K, PT-13) | designer | T-0498 (one designer at a time), T-0488 (same `StatusPhasePanel.tsx`) | `frontend/src/domains/production/ProductionOverlay.{tsx,module.css}`, `frontend/src/domains/game-shell/components/StatusPhasePanel/{StatusPhasePanel.tsx,StatusPhasePanel.module.css,StatusPhasePanel.test.tsx}`, `frontend/src/domains/technology/TechnologyOverlay.module.css` | done (Muse Ember designer, attempt 1; scope + `TechnologyOverlay.tsx` wrapper divs; badge in flow, Status cue row, tech panels = non-scrolling clip frame + padded inner scroll; nits: REDISTRIBUTE per-card Confirm still scroll-gated (cued), no scrolled-to-end tech shot, no CSS guard for the tech frame / J badge) |
| T-0498 invasion: hint contrast, Space Cannon Defense buttons reachable (F, S2) | designer | T-0497 (one designer at a time) | `frontend/src/domains/invasion/{InvasionOverlay.tsx,InvasionOverlay.module.css,InvasionPlanetCard.tsx}`, `+frontend/src/domains/invasion/InvasionPlanetCard.test.tsx` | done (Muse Ember; scrim hint pill, grouped `ForceChips`, sides scroll with a 104 px floor, footer never clipped; nits: no scrim token (0.82 literal, ~4:1 over white), dead `--c` style, `<b>n×</b> name` chip hand-rolled in 5 places - extraction ticket, Lodor globe top clips at 1366) |
| T-0497 Construction window leaves its planets clickable; seat names readable (PT-14, G strategy) | designer | T-0496 (one designer at a time) | `frontend/src/domains/strategy/{PromptDock.tsx,PromptDock.test.tsx,StrategyPrompt.module.css}`, `frontend/src/domains/strategy/cards/{Construction.tsx,Construction.test.tsx}` | done (attempt 1 Opus, attempt 2 Muse Ember; PromptDock steps aside to the side with fewer map-pick targets, re-measures on map scroll/resize; seat names 100 px, word wrap; follow-ups: forced layout per scroll frame (topRect refresh only needed on geometry change), magic offset numbers, left dock may cover the game-state plate, "Your cards" chip covered during a pick, 2-line name clamp; `## Result` first part still describes attempt 1) |
| T-0496 Decisions column yields to strategy table / Game setup, no 240 px floor, cue (D, E, H, I) | designer | T-0495, T-0491 (`DecisionColumn.tsx` export) | `frontend/src/domains/offers/{DecisionColumn.tsx,DecisionColumn.test.tsx,AbilityPrompts.module.css}`, `frontend/src/domains/game-shell/components/StrategyCardTable/**`, `frontend/src/domains/setup/GameSetupOverlay.tsx` | done (scope + `strategy/cards/layout.test.ts` regex, stricter; strategy table = `data-decision-zone`, Game setup = `data-fullscreen-overlay`, 96 px floor, cue row; follow-ups for director: at 1366 with a banner the fan's bottom edges sit under the hand/turn panel - scale the fan in `StrategyCardPicker`; zone marker includes the table's empty bottom padding (folds the hand early); shortcuts/cleanView ignore `data-collapsed`; shots not eye-checked by the reviewer) |
| T-0495 floating window bound to free space, scrolls inside with a cue (C, N11) | designer | T-0494 (one designer at a time) | `frontend/src/ds/ds.module.css`, `frontend/src/shared/ui/{AppModal.tsx,AppModal.test.tsx}` | done (floating bound after `.modal` in the cascade, top-aligned, `FloatingBodyCue`; follow-ups for director: drag/refit clamp `ds/overlays.tsx:162-191` lets a dragged or restored window cover the nav bar; `--map-viewport-top` override on `.mainBackground` not seen by the portal (140 px real top below sm); cue button can sit over body buttons mid-scroll; 120 px floor; small windows no longer centred - `margin-block: auto` idea) |
| T-0494 battle: header clears the banner, cue never covers buttons, unit tags (A, B, G battle) | designer | T-0493 (one designer at a time); T-0485 committed (same BottomHandDock folder tests) | `frontend/src/domains/battle/{BattleOverlay.module.css,BattleCenter.tsx,battleCenterLayout.test.tsx}`, `frontend/src/domains/game-shell/components/BottomHandDock/HeldPlayBanner.module.css` | done (attempt 2; `--banner-clear` hook on `.center`, cue = opaque strip, tags wrap; shots `fuzz_reports/windows/t0494/`; Mahact unit missing at 1920 = entrance-animation timing in the sweep, unrelated; nit: sticky cue lies over content behind an opaque floor like the footers) |
| T-0493 "Your cards" chip and dice toast clear the turn panel and hand (PT-05, PT-06) | designer | T-0492 (one designer at a time) | `frontend/src/domains/game-shell/components/FloatingMapToolbar/**`, `frontend/src/domains/dice/{TableRollWatcher.tsx,TableRoll.module.css}` | done (visual check deferred; follow-ups for director: chip overlaps the turn panel ~6 px - `useHudMetric` never re-measures after the 18 px zoneRise (gap >= 18 px or animationend re-measure); hand panel `max(240px, ...)` can leave the viewport top with a tall turn panel; toast fallback 84px vs 54px elsewhere) |
| T-0492 hand dock zone: strategy slot, hand-limit hint, 9+ cards cue, card names (PT-04, PT-07, PT-08, G hand) | designer | T-0491 (one designer at a time) | `frontend/src/domains/game-shell/components/TurnControls/{TurnControls.tsx,TurnControls.module.css,cardZoneLayering.test.ts}`, `frontend/src/domains/game-shell/components/BottomHandDock/{BottomHandDock.tsx,BottomHandDock.module.css}` + dock test | done (visual check deferred to the post-T-0500 sweep; scope + `HandCard.test.tsx`; nits: slot hide keyed on the table aria-label, also while minimised; tour step rings a hidden slot; 1280 px + tactical dock + two cards still overlap ~124 px; `--hand-dock-clear` one frame late; "+N" not re-measured on tab switch; "+N" button over the last card strip) |
| T-0491 reveal banner collapses to a chip (decision window or ~6 s), clears the reaction banner (PT-01, PT-02) | designer | T-0487 (same `CardRevealBanner.tsx`); first designer slot | `frontend/src/domains/game-shell/components/ActivityPanel/{CardRevealBanner.tsx,CardRevealBanner.module.css,CardRevealBanner.test.tsx}`, `frontend/src/domains/game-shell/components/Notifications/**`, `frontend/src/domains/offers/DecisionColumn.tsx` (export the selector only) | done (visual check deferred to the post-T-0500 narrowed sweep; manual expand has no re-collapse timer, a Collapse button instead; nits: act warnings, chip aria-expanded hardcoded, Council rule `top: 62px` ignores `--banner-slot-h`) |
| T-0501 playtest harness: Victory end shots, settled frames, parked mouse, sidecar before shot + window/offer fields | builder | - (parallel-safe; its smoke run needs the CPU alone) | `frontend/e2e/audit/playtest.playtest.ts`, `scripts/playtest_sheets.py`, `tests/test_playtest_sheets.py` | done (smoke run pending: `PLAYTEST_GAMES=pax-3p npm run e2e:playtest` + `uv run python scripts/playtest_sheets.py`, CPU alone; TS runtime unverified until then; nits: dead `END_SUFFIX`, end shots not counted) |
| T-0500 window sweep keeps loaded reaction windows open (frozen clock + re-stamp on load, sweep only) | builder | - (parallel-safe; its narrowed sweep run needs the CPU alone) | `scripts/e2e_server.py`, `src/api/context.py`, `+tests/test_e2e_sweep_clock.py` | done (attempt 2: scope + public `EventStore.amend_current` in `src/core/event_store.py`, tests in `tests/test_game_state.py`; narrowed sweep run `AUDIT_ONLY=reactionPause,heldPlay npm run e2e:windows` still pending, CPU alone) |
| T-0502 left panel: offers line only with an own offer; collapsed plate shows the full name (474/647, PT-10) | builder | - (frontend; parallel-safe) | `frontend/src/domains/game-shell/components/{GameStatePanel.tsx,GameStatePanel.module.css}`, `+frontend/src/domains/game-shell/components/GameStatePanel.test.tsx`, `frontend/src/domains/offers/OffersModal.tsx` (export the selector only) | done (nits for director: spectator/seatless host (`mySeat` "") still gets the offers line - `decisionOffersForPlayer` treats falsy as all, same as `AbilityPrompts.tsx:130`; no `shownElsewhere` for battle offers; tests by text not role) |
| T-0490 strategy windows wait for exploration / relic scenes; loading shows the card header (PT-03, PT-09) | builder | - (frontend; parallel-safe) | `+frontend/src/hooks/useBlockingScene.ts` (+ test), `frontend/src/domains/exploration/ExplorationOverlay.tsx`, `frontend/src/domains/relics/RelicRevealScene.tsx`, `frontend/src/domains/game-shell/components/{StrategyPrimaryStepModal.tsx,StrategyPrimaryStepModal.test.tsx,SecondaryDecisionModal.tsx}` | done (nits for director: portal TechnologyOverlay views not hidden (paints under the scene); no marker assertion in ExplorationOverlay/RelicRevealScene tests; dock pill stays clickable; no focus restore on scene close; hero dice moment not a blocking scene; awaitingMapPick marker has no fallback) |
| T-0489 colour names, capped Leadership gain, no contradictory movement hint (PT-12, PT-20, PT-17) | builder | - (frontend; parallel-safe) | `frontend/src/domains/strategy/cards/{Politics,Leadership}.tsx` (+ tests), `frontend/src/domains/strategy/PlayerChip.tsx`, `frontend/src/domains/setup/playerColors.ts`, `frontend/src/entities/lookup/colors.ts`, `frontend/src/domains/game-shell/components/MovementStepPanel.tsx` (+ new test) | done (nits: capped Leadership headline still offers +1 per 3 influence; two tests use textContent) |
| T-0488 Status + Imperial: PAX objective text, system names, game-over reason (PT-15, PT-11, PT-19) | builder | - (frontend; parallel-safe) | `frontend/src/domains/strategy/cards/Imperial.tsx` (+ test), `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.{tsx,test.tsx}`, `frontend/src/domains/victory/VictoryScreen.tsx`, `+frontend/src/domains/victory/endReason.ts`, `frontend/src/domains/tutorial/{coachHint.ts,coachHint.test.ts}` | done (attempt 2: scope + `tutorial/useCoachContext.ts` wiring + test; meter shows the bare system name like ExcessNotice; PAX tests prove the overlay, gating is server-side) |
| T-0487 exploration reveal names the planet (PT-18) | builder | - (parallel-safe vs the backend chain; pytest batches not at once) | `src/core/activity.py` (append), `tests/test_activity.py` (append), `frontend/src/domains/game-shell/components/ActivityPanel/{CardRevealBanner.tsx,describeActivity.tsx}` + their tests | done (nits: stale field comments `activity.py:204-208`/`boardQueries.ts:698-703`; feed tests use a synthetic entry; frontier start may reuse a stale `ex.position`) |
| T-0485 stale / early window releases answer 200 `released: false` (PT-21) | builder | T-0484 (same `ReactionPauseBanner.tsx`, `test_reaction_pause.py`) | `src/core/card_hold.py`, `src/api/routers/{action_cards,reaction_pause}.py`, `src/api/schemas/cards.py`, `src/api/web_game.py` (held key only), `tests/test_card_hold.py`, `tests/test_reaction_pause.py`, `tests/test_status_api.py`, `tests/test_queued_plays.py`, `tests/factions/flow_harness.py`, `frontend/src/api/useActionCard.ts`, `frontend/src/domains/game-shell/components/BottomHandDock/{ReactionPauseBanner,HeldPlayBanner}.tsx` | done (attempt 2: scope + `src/api/app.py` presence exclusion for held release (AFK strikes R54.12), `types.ts` held `key`, `useActionCard.test.ts`; restart; nit: banner -> postHeld key wiring untested) |
| T-0484 reaction banner: "X follows Y's <card>" for a secondary (PT-16) | builder | T-0486 (same `game_state.py`; pytest batches serial) | `src/core/game_state.py`, `src/core/reaction_pause.py`, `src/api/web_game.py`, `tests/test_reaction_pause.py`, `frontend/src/entities/data/types.ts`, `frontend/src/domains/game-shell/components/BottomHandDock/{ReactionPauseBanner.tsx,ReactionPauseBanner.test.tsx}` | done (`ReactionPause.strategy_ability`/`card_owner`: restart; nits: `strategyAbility` typed string not union; secondary test name asserts pass with raw ids) |
| T-0486 offers / held / queued plays resolve their hook by a stable id, not the registry position (S1 Riftmeld + wrong confirm labels) | builder | - (FIRST in the backend chain: `game_state.py`) | `src/core/rules_hooks.py`, `src/core/game_state.py`, `src/core/triggers.py`, `src/core/offers.py`, every other `hook_seq` reader in `src/core/`, `tests/test_rules_hooks.py`, `tests/factions/test_cabal.py` | done (attempt 2; `hook_id` on PendingOffer/BoostOffer, resolver `hook_by_id_or_seq`, held/queued plays needed none; restart; nit: CURRENT_SAVE_VERSION kept 2, a downgrade gets a pydantic error) |
| T-0483 "What's new" page + unseen-news dot | builder | T-0480 | `+frontend/src/content/whatsNew.ts`, `+frontend/src/content/whatsNew.test.ts`, `frontend/src/pages/public/NewsPage.tsx`, `+frontend/src/pages/public/NewsPage.test.tsx`, `frontend/src/pages/MainMenu.tsx` | done (attempt 2: 10 entries, each verified against code; per-id seen state with legacy date migration; nit: "closes as soon as everyone has passed" ignores bluff timing) |
| T-0482 "How a round works" illustrated timeline | designer | T-0480, T-0481 | `frontend/src/pages/public/RoundPage.tsx`, `+frontend/src/pages/public/round/**` | done (Muse Ember, 2 attempts, reviewer 8/10 then fixes verified by orchestrator QA; text only from tutorial CHAPTERS (rulings-checked), DS Tabs, panel = title + intro + art + rules links + jump to the full chapter; note: DS `Tabs.List` does not forward `activateOnFocus`, the page selects on focus itself) |
| T-0481 Faction Codex: gallery + character page per faction (portrait, quote, lore, voices, leaders) | designer | T-0480, T-0474 | `frontend/src/pages/public/CodexPage.tsx`, `+frontend/src/pages/public/codex/**` | done (Muse Ember, 2 attempts, reviewer 8 -> 9/10; menu/from-game PAX split like RulesBrowserPage; follow-ups: `FactionSummary` `hideLeaders` prop (leaders shown twice), export library `LabAction` instead of the codex `LabTryIt` mirror, no PAX-positive from-game test) |
| T-0480 shareable routes /codex, /codex/:faction, /library, /round, /news (library body split from modal) | builder | T-0479 (same MainMenu.tsx) | `frontend/src/main.tsx`, `frontend/src/pages/StartScreen.tsx`, `frontend/src/pages/MainMenu.tsx`, `frontend/src/domains/library/ComponentsLibrary.tsx`, `+frontend/src/domains/library/ComponentsLibraryBody.tsx`, `+frontend/src/pages/public/**` | done (attempt 2; scope + `ComponentsLibrary.module.css` page variant, shared `withReturnContext` in `domains/rules/topicHref.ts`; `ComponentsLibrary` modal shell now mounted by tests only - kept for a future in-game host; `?game=` not read by the public pages yet) |
| T-0479 "Your saga" card on the home screen (replaces recent games) | designer | T-0478, T-0472 | `frontend/src/pages/MainMenu.tsx`, `frontend/src/pages/MainMenu.module.css`, `+frontend/src/pages/home/SagaCard.*` | done (Muse Ember, 3 attempts, reviewer 7 -> 8/10; scope + shared `domains/chronicle/chronicleTokens.css` consumed by ChronicleBook (0 declaration diffs verified), pure `keyMomentCaption()` in `keyMoments.ts` feeding KeyMomentStage + SagaCard with a 31-case caption test; guests get no card (saves HostOnly)) |
| T-0478 "Your saga" hook: last save -> chronicle chapter + top 3 key moments | builder | T-0477 | `+frontend/src/pages/home/useLastSaga.ts`, `+frontend/src/pages/home/useLastSaga.test.ts` | done (shape `{status: loading|empty|ready, saga, loading, loadError, load}`; nits: background `/saves` error can flash `empty` mid story loop, `MOMENT_RANK` local, "you" by profile name only, no objective-scored KeyMoment exists) |
| T-0477 read a save's story (players, VP, round, activity) without loading it | builder | - | `src/api/saves.py`, `src/api/routers/network.py` (after T-0471), `+tests/test_save_story.py` | done (`GET /saves/{name}/story` HostOnly, read-only SQLite; nits: ActivityFeed DTO assembly duplicated from `history.py`, symlink guard untested, blanket except -> `broken: true`) |
| T-0476 lobby browser visual pass: rich rows, seat dots, tags | designer | T-0475, T-0482 (one designer at a time) | `frontend/src/domains/network/LobbyBrowser.tsx`, `frontend/src/domains/network/LobbyBrowser.module.css`, `+frontend/src/domains/network/LobbyRow.tsx`, `+frontend/src/domains/network/LobbyRow.module.css`, `frontend/src/domains/network/LobbyBrowser.test.tsx` | done (Muse Ember, reviewer 8/10, presentation only; nits: "N/M seated" counts humans only while bots render filled, inline numeric zIndex for dot overlap, row breakpoint 800 vs page 900 px, hardcoded amber / cta-ink literals, `movedAgo` boundaries untested) |
| T-0475 lobby browser tabs (Open / Your games / Watch), search, filters, read-only spectating | builder | T-0471 | `frontend/src/domains/network/{LobbyBrowser.tsx,LobbyBrowser.test.tsx,useLobby.ts,lobbyNavigation.ts}`, `+frontend/src/domains/network/lobbyFilters.ts`, `+frontend/src/domains/network/lobbyFilters.test.ts`, `frontend/src/state/appStore.ts`, game-shell gate for hand/controls | done (attempt 2: central `useIsSpectator`; tactical window, TurnControls activation, DecisionCenter, picker god mode, unit drag gated; remote Watch navigates with `?watch=1` (no cross-origin POST); nits: one-frame control flash on a cold reload of `/game` while `/network/me` loads, `?watch=1` overwrites an existing seat token without an identity guard, `appStore.isSpectator` write-only, two gates read `spectator` directly) |
| T-0474 lobby room layout: portrait faction picker (quote + lore kept), colour/seat popovers, chat column | designer | T-0473, T-0479 (one designer at a time) | `frontend/src/domains/setup/SetupWizard.tsx`, `frontend/src/domains/setup/steps/**`, `+frontend/src/domains/setup/room/*.tsx`, `+frontend/src/domains/setup/room/*.module.css`, `frontend/src/domains/chat/ChatPanel.tsx`, `frontend/e2e/**` (setup specs) | done (Muse Ember, 3 attempts, reviewer 6 -> 8/10; old Step_* wizard removed, room on T-0473 hooks; e2e 9/12 green, 3 pre-existing failures fixed in the specs (Take-button pick after T-0427, board-rotation 180 s timeout, conditional strategy-table collapse): full e2e 12/12) |
| T-0473 one-screen lobby room: state, settings, start gating | builder | T-0467, T-0468, T-0469, T-0470 | `frontend/src/domains/setup/useSetupStore.ts`, `frontend/src/domains/setup/useSetupStore.test.ts`, `frontend/src/domains/network/setupSync.ts`, `+frontend/src/domains/setup/room/{lobbySettings,useLobbyRoom,useLobbyChat}.ts`, `+frontend/src/domains/setup/room/useLobbyRoom.test.ts` | done (attempt 2: scope + `src/api/lobby_draft.py` persists vpsToWin/speakerIndex/undoPolicy/clockPreset/chessClock, `+tests/test_lobby_draft_settings.py`, `useLobby.ts` chat_seq, `setupSync.test.ts`; nits: VP/undo literals copied 3x, custom clock value change not logged, fixed speaker beyond a shrunk player count blocks the count PUT - T-0474 should clamp) |
| T-0472 home "Transmission" hero: cinematic faction broadcast + real voice clips + Learn tiles (no Mecatol ring) | designer | - (first designer slot) | `frontend/src/pages/MainMenu.tsx`, `frontend/src/pages/MainMenu.module.css`, `+frontend/src/pages/home/{Transmission,LearnTiles}.*` | done (trial designer Muse Ember: reviewer 7/10 -> 8/10 after 3 attempts, 8.5/10 after attempt 4 (user: random order, speaker icon, pinned arrows, one portrait frame), 9/10 after attempts 5-6 (whole portraits via contain + 1.05 zoom, order seeded once after factions load); user layout: portrait left fading right, menu right, `main_menu.jpg` kept; nits: pause toggle aria-pressed + changing label, shared hover/focus pause flag, toggle shown under reduced motion, no flex-wrap on controls < 535 px, Learn blurb announced twice) |
| T-0471 richer lobby listings + watch a running game as spectator | builder | T-0470, T-0467 | `src/api/routers/network.py`, `src/api/lobby_discovery.py`, `src/api/seats.py`, `tests/test_network_game.py`, `tests/test_lobby_discovery.py` | done (attempt 2 after review: seatless viewers get empty hand/offers/transactions/TE payment via `actor.seatless_viewer`, `MAX_SPECTATORS` 16 + dedupe, spectators may leave; scope + `app.py`, `actor.py`, routers `game/offers/transactions/thunders_edge`, `test_actor_guard.py`; follow-ups for director: `map_kind` only from the draft, listing tags from global sources not the game, UDP responder reads lobby state without a lock, no R44/PROGRESS note for watch, spectator slots never expire) |
| T-0470 lobby chat + settings-change log | builder | T-0469 (same network.py / lobby_draft.py) | `src/api/routers/network.py`, `src/api/lobby_draft.py`, `tests/test_chat.py`, `tests/test_network_game.py` | done (scope + `tests/test_actor_guard.py` LobbyParty allow-list line; follow-ups for director: lobby log forks its own JSON store instead of `core.chat.ChatLog` `network.py:128-153`; system params unbounded (`mapString`) `network.py:147`; no "lobby not started" guard on chat/draft after start; `chat_seq` can drop to 0 on store swap - T-0474 must handle a decrease; corrupted meta -> 500 on `/lobby`) |
| T-0469 lobby faction pool + server-dealt draw two | builder | T-0466 (parallel-safe with T-0467/T-0468) | `+src/core/faction_deal.py`, `src/api/lobby_draft.py`, `src/api/routers/network.py`, `+tests/test_faction_deal.py`, `tests/test_network_game.py` | done (follow-ups for director: every seat's `factionOffers` visible in `GET /lobby` - per-identity projection if offers are private; host PATCH can write `factionOffers` bypassing the deal checks `lobby_draft.py:157-160`; default pool weights Keleres family x3; "The Tribunii" literal in `faction_deal.py:91`) |
| T-0468 per-game undo policy (Everyone / Host only / Off) | builder | T-0467 (same schema + new_game) | `src/core/game_state.py`, `src/core/player_undo.py`, `src/api/routers/player_undo.py`, `src/api/routers/tactical.py`, `src/api/web_data.py`, `src/api/schemas/setup.py`, `src/core/new_game.py`, `tests/test_player_undo.py`, `tests/test_undo_move.py` | done (scope + `src/api/routers/game.py` wiring, `src/api/actor.py` `is_host_seat`; local mode counts as host until a host seat is set; restart: new `GameState.undo_policy`) |
| T-0467 new game: VP target 10/12/14 + optional first speaker | builder | T-0466 | `src/api/schemas/setup.py`, `src/core/new_game.py`, `src/api/routers/game.py`, `tests/test_new_game_factory.py`, `tests/test_game_setup.py` | done (nit for T-0473: `speaker_index` indexes request order, not `seating_order`; 10/12/14 written 3 times) |
| T-0466 rules summaries: lobby house options (VP 12, host speaker, pool, draw two, undo policy, time presets) + R24 random initial speaker | scribe | - | `docs/rules/R24.md`, `docs/rules/R41.md`, `docs/rules/R28.md`, `docs/rules/R44.md`, `docs/rules/R58.md` | done (nits: R41 V1 omits 12, 12 VP implies the 14-space track side, R58 presets not bold, "lobby setting" lines describe planned behaviour) |
| T-0397 PAX rulings W3-AB-1 (R_absol_rules, 19 todo) | builder | - | `+tests/rulings_general/test_rulings_pax_absol_rules.py` | done (agenda-phase/1+3 todo kept: abstained xfail) |
| T-0396 PAX rulings W3-FI-2 (F_firmament, 34 todo) | builder | - | `tests/test_pax_capture.py` | done (status deletions land with T-0371) |
| T-0395 PAX rulings W3-FI-1 (F_firmament, 40 todo) | builder | T-0357 (same test file) | `tests/test_pax_gate_plots.py` | done (status edits land with T-0371) |
| T-0394 PAX rulings W3-UN-3 (C_units, 4 todo) | builder | T-0392 (same file) | `tests/test_pax_unit_upgrades.py` | done |
| T-0393 PAX rulings W3-UN-2 (C_units, 40 todo) | builder | - | `tests/test_pax_mechs_breakthroughs.py` | done (moll/6 + valkyrie/3 todo kept; reclaimer/1 not-engine) |
| T-0392 PAX rulings W3-UN-1 (C_units, 35 todo) | builder | T-0391 (same file) | `tests/test_pax_unit_upgrades.py` | done |
| T-0391 PAX rulings W3-TE-5 (C_technology, 31 todo) | builder | - (then T-0392, T-0394: same file) | `tests/test_pax_unit_upgrades.py` | done (lazax/1 todo kept: xfail; 7 covered-by-flow) |
| T-0390 PAX rulings W3-TE-4 (C_technology, 39 todo) | builder | - | `tests/factions/test_flows_pax_tech.py` | done (bioplasmosis/2 + scc/1 todo kept: xfails) |
| T-0389 PAX rulings W3-TE-3 (C_technology, 37 todo) | builder | - | `tests/test_pax_tech_faction.py` | done (fleet-logistics/8 + space-dock-ii/1 todo kept) |
| T-0388 PAX rulings W3-TE-2 (C_technology, 37 todo) | builder | T-0354 | `tests/test_pax_tech_generic_b.py` | done (assault-cannon/6 todo kept: galvanized xfail) |
| T-0387 PAX rulings W3-TE-1 (C_technology, 36 todo) | builder | - | `tests/test_pax_tech_generic_a.py` | done (status deletions land with T-0371/T-0386) |
| T-0386 PAX rulings W3-RE-4 (C_relics, 29 todo) | builder | never parallel with T-0360 (same file) | `tests/test_relics.py` | done (tyrant 6/7/15 covered-by-flow) |
| T-0385 PAX rulings W3-RE-3 (C_relics, 25 todo) | builder | - | `tests/test_pax_relic_immunity.py` | done (status deletions land with T-0371/T-0386) |
| T-0384 PAX rulings W3-RE-2 (C_relics, 40 todo) | builder | - | `tests/test_pax_relics_b.py` | done (quantumcore/2 todo kept: xfail; scepter/6 fixed) |
| T-0383 PAX rulings W3-RE-1 (C_relics, 37 todo) | builder | - | `tests/test_pax_relics_a.py` | done (status deletions land with T-0371/T-0386) |
| T-0382 PAX rulings W3-PN-3 (C_promissory_notes, 29 todo) | builder | - | `tests/test_pax_gate_notes_relics_agendas.py` | done (status deletions land with T-0371/T-0386) |
| T-0381 PAX rulings W3-PN-2 (C_promissory_notes, 38 todo) | builder | - | `tests/factions/test_flows_pax_notes.py` | done (status edits land with T-0371/T-0386) |
| T-0380 PAX rulings W3-PN-1 (C_promissory_notes, 36 todo) | builder | - | `tests/test_pax_promissory_notes.py` | done |
| T-0379 PAX rulings W3-OB-3 (C_objectives, 25 todo) | builder | - | `tests/test_pax_gate_objectives.py` | done (status deletions land with T-0371/T-0386) |
| T-0378 PAX rulings W3-OB-2 (C_objectives, 40 todo) | builder | - | `tests/test_pax_objectives_secret.py` | done (status deletions land with T-0371/T-0386 commits) |
| T-0377 PAX rulings W3-OB-1 (C_objectives, 40 todo) | builder | - | `tests/test_pax_objectives_public.py` | done |
| T-0376 PAX rulings W3-LE-3 (C_leaders, 15 todo) | builder | T-0356 | `tests/test_pax_gate_leaders.py` | done (t-ro/5 todo kept: xfail) |
| T-0375 PAX rulings W3-LE-2 (C_leaders, 38 todo) | builder | T-0356 (same test file) | `tests/test_pax_leaders_b.py` | done |
| T-0374 PAX rulings W3-LE-1 (C_leaders, 40 todo) | builder | - | `tests/test_pax_leaders_a.py` | done (dannel/7 todo kept: contradictory point) |
| T-0373 PAX rulings W3-EX-1 (C_exploration_cards, 16 todo) | builder | - | `+tests/test_pax_exploration.py` | done |
| T-0372 PAX rulings W3-AG-6 (C_agendas, 25 todo) | builder | T-0355 (its QA runs this file) | `tests/factions/test_flows_absol.py` | done (discretionary/2 + emergency/6 todo kept) |
| T-0371 PAX rulings W3-AG-5 (C_agendas, 39 todo) | builder | T-0354; never parallel with T-0360 (same file) | `tests/test_pax_agendas_4.py` | done (wormhole-research/4 todo kept: xfail) |
| T-0370 PAX rulings W3-AG-4 (C_agendas, 40 todo) | builder | T-0354 | `tests/test_pax_agendas_3.py` | done (minister-of-industry/1 todo kept: xfail) |
| T-0369 PAX rulings W3-AG-3 (C_agendas, 39 todo) | builder | T-0355 (same test file) | `tests/test_pax_agendas_2.py` | done (4 covered-by-flow, 1 not-engine in status file pending) |
| T-0368 PAX rulings W3-AG-2 (C_agendas, 36 todo) | builder | - | `tests/test_pax_agendas_1.py` | done (colonial/4 + economic/1 todo kept: xfail findings) |
| T-0367 PAX rulings W3-AG-1 (C_agendas, 34 todo) | builder | - | `tests/test_pax_agendas_0.py` | done (status deletions land with T-0371/T-0386 commits) |
| T-0366 PAX rulings W3-AC-2 (C_action_cards, 6 todo) | builder | T-0365 (same file) | `tests/test_pax_action_cards.py` | done (tactical-bombardment/3,5 todo kept: xfail F1) |
| T-0365 PAX rulings W3-AC-1 (C_action_cards, 38 todo) | builder | - | `tests/test_pax_action_cards.py` | done (bribery/5 todo kept: F1 xfail) |
| T-0459 verification window sweep + targeted eye review | orchestrator | T-0446..T-0458 and T-0460..T-0465 committed; compliance + gate regenerated; CPU alone | runs only; `+docs/audit/2026-12-13/WINDOWS_VERIFY.md`, `docs/audit/gate_manual.json` (`windows`), `docs/audit/GATE.md` | done (13 open findings -> director; report docs/audit/2026-12-13/WINDOWS_VERIFY.md) |
| T-0465 unpayable-token skip respects Archon's Gift waiver; `'crisis'` read classified (T-0422 regression) | builder | - (parallel-safe vs T-0464) | `src/core/strategic_action.py`, `tests/test_pax_literal_guard.py` (`_ALLOWED` only) | | done (tests only: stale prompt-and-refuse sub-case rewritten per R30 ?30.1a; `'crisis'` = display tag) |
| T-0464 faction window uses visible in their own pause (Sucaban, Tellurian, Munitions; T-0441 regression) | builder (Opus reviewer) | - (FIRST before T-0452: shares `tests/factions` batches) | `src/core/faction_components.py`, `src/core/reaction_pause.py` (only if needed), `tests/factions/test_cabal.py` | | done (offer-only extra points per pause, gated on the live check; nits: `COMBAT_ROUND/START` entry is Munitions-only `faction_components.py:939-946`; Doctor Carrina now offered in a Research Agreement pause, untested; R54 does not state the offer/queue asymmetry) |
| T-0463 M shortcut finds a Keleres player's home system | builder | - (frontend; parallel-safe) | `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.ts`, `+.../hooks/useMapKeyboardShortcuts.test.ts` | | done (scope + backend: web-data `homePosition` from `PlayerState.home_position`, `src/api/web_players.py`, `tests/test_web_data.py`; restart) |
| T-0462 waiting-window chip / pill restore moves focus into the window | builder | T-0457 (same `AppModal.tsx`) | `frontend/src/shared/ui/{AppModal.tsx,AppModal.test.tsx}` | | done (never steals focus from a text field or the reaction banner; follow-ups: PromptDock restore focus, checkbox inputs count as typing targets) |
| T-0461 Executive Order: unable first voter's pass closes the reveal window | builder | T-0460 | `src/core/agenda_phase.py` (+ agenda state dataclass), `src/core/hooks/reactions_agenda.py`, `tests/test_reactions_agenda.py` | | done (new `AgendaPhaseState.unable_passed`: restart) |
| T-0460 R51: an unable voter's pass closes the reveal window (agenda phase + Executive Order) | scribe | - (parallel-safe vs T-0446: different R file) | `docs/rules/R51.md` | | done |
| T-0458 trading table lays out by its window width (Trade primary 632 px) | designer | T-0457 (one designer at a time) | `frontend/src/domains/game-shell/components/TurnControls/{TransactionModal.module.css,TradingTable.tsx}` | | done (container queries 3/2/1 columns; visual check at T-0459) |
| T-0457 minimized pills never overlap (shared tray, per-window positions) | designer | T-0456 (same `PromptDock.tsx`, `AppModal.tsx`) | `frontend/src/shared/ui/{AppModal.tsx,AppModal.module.css,DraggablePill.tsx}` + new tray file, `frontend/src/hooks/useDraggablePanel.ts`, `frontend/src/domains/strategy/PromptDock.tsx`, `frontend/src/domains/production/ProductionOverlay.{tsx,module.css}`, `frontend/src/domains/offers/AbilityPrompts.tsx` | | done (shared `PillTray`, per-label keys with `#n`; minimized dock keeps picks; follow-ups: BattleOverlay return pill still at the tray spot, same-commit `#n` race `PillTray.tsx:86-99`) |
| T-0456 strategy primary dock joins the floating window stack | designer | - (frontend; parallel-safe vs every backend ticket) | `frontend/src/domains/strategy/{PromptDock.tsx,StrategyPrompt.module.css}`, `+frontend/src/domains/strategy/PromptDock.test.tsx`, `frontend/src/shared/ui/AppModal.tsx` (only if needed) | done (stack logic shared via `useWindowStack`; open for T-0457: minimizing the dock still drops its picks) |
| T-0455 window sweep: heavy command-token board state | builder | - (parallel-safe; its narrowed Playwright run needs the CPU alone) | `+tests/factions/test_flows_board_states.py`, `tests/window_dump.py`, `frontend/e2e/audit/windows.audit.ts` | | done (`board=heavy-tokens` key, dedicated dump sink; piles stay in their pools at 1366/1920) |
| T-0454 flow scenarios for the 21 untested exploration cards, both sets | builder | T-0446, T-0452 (`pax:` keys); parallel-safe vs T-0453 (disjoint files; pytest batches not at once) | `+tests/factions/test_flows_explores.py` | done (38 scenarios, explores untested official 6->0, PAX 13->0; +EXPLORATION in the flow guard `_known_keys`; no xfail findings) |
| T-0453 compliance sweep credits `@pax_ruling` tests in PAX | builder | T-0452 (same sweep files) | `src/audit/compliance_sweep.py`, `tests/test_compliance_sweep.py` | | done (PAX untested 23->10 via `variant_plan.id_map`; nit: `<color>` template ids do get credit, docstring says not - harmless, rows not-used) |
| T-0452 flow coverage counted per content set (`pax:` keys) | builder | T-0447, T-0448, T-0449, T-0450, T-0451 committed (shares flow files, `flow_harness.py`, sweep) | `tests/factions/flow_harness.py`, `tests/factions/test_flow_coverage.py`, `tests/factions/test_flows_*.py` (`@covers` keys only), `src/audit/compliance_sweep.py`, `tests/test_compliance_sweep.py`, one shared same-text helper in `src/audit/` if needed | | done (PAX row B 33->36: dh1, overrule, salvage; nits: guard matches literal `pax=True` only, one-directional; text-only same-text compare) |
| T-0451 compliance sweep: superseded techs out, objectives credited | builder | - (parallel-safe vs T-0447..T-0450) | `src/audit/compliance_sweep.py`, `tests/test_compliance_sweep.py` | | done (row B: official untested 8->26, PAX 13->33 = 20 untested objectives per set; nits: omega strip pools sections, test pins `build_defenses` as untested) |
| T-0450 tests restore the bound registry (Hacan xdist flake) | builder | - (parallel-safe) | `tests/conftest.py`, `tests/factions/test_flows_pax_notes.py` | | done |
| T-0449 early reaction-pause release answers 200 `released: false`, not 422 | builder | - (parallel-safe vs T-0447/T-0448) | `src/core/reaction_pause.py`, `src/api/routers/reaction_pause.py`, `tests/test_reaction_pause.py`, `tests/test_status_api.py`, `tests/test_queued_plays.py`, `tests/factions/flow_harness.py` | done |
| T-0448 official Assail +1 in the Activity feed | builder | - (parallel-safe vs T-0447) | `src/core/hooks/factions/firmament.py`, `src/core/battle_units.py`, `src/core/battle.py`, `src/core/space_cannon.py`, `src/core/invasion_bombard.py`, `tests/test_activity.py` (append), `tests/factions/test_flows_generic_cards.py` | done (scope +`combat_bombardment.py` Harrow, +`action_cards_economy.py` PAX Tactical Bombardment; nits: bombard note names the planet owner not the coexistence target, PAX TB count = all dice, `assail_modifier` bypasses `rules_hooks`) |
| T-0447 Custodia Vigilia's Favour reachable when a rival scores Imperial | builder | - | `src/core/strategy_cards/imperial.py`, `src/core/strategic_action.py`, `tests/factions/test_flows_planets.py`, `tests/test_strategy_diplomacy_politics_imperial.py` | | done |
| T-0446 R46 drops the stale Entropic Field TODO | scribe | - (FIRST; parallel-safe) | `docs/rules/R46.md` | done |
| T-0445 playtest harness clicks "Begin the Strategy Phase" + records failing requests (T-0345 blocker) | builder | - (parallel-safe; its 6-min smoke run needs the CPU alone, no pytest batch at the same time) | `frontend/e2e/audit/playtest.playtest.ts`, `scripts/playtest_sheets.py`, `tests/test_playtest_sheets.py` | done (smoke 126 shots, setup dismissed, no frozen frames; failing requests: 81x 422 `/bot/reaction-pause/release` 'The reaction window is still open.' = bluff probe, 1x 404 graphic; director: ticket the probe 422; T-0345 must clear old shots) |
| T-0444 command token piles stay inside their pool / player area | designer | - (parallel-safe) | `frontend/src/domains/player/components/**` (CommandWing, CCPool, PlayerCardShared, UnitCard) + `PlayerBoard.test.tsx` | done (visual check at 1280x800/1920x1080 deferred to T-0294; the sweep has no high-token-count player board state yet - director: add one) |
| T-0443 window sweep: banner-top-slot, stacked decision windows, clipped buttons | builder | - (parallel-safe) | `frontend/e2e/audit/windows.audit.ts` (+ helper test) | done (checks banner-top-slot / stacked / no-clipped-button; banner-top-slot expected RED until T-0434; clipped-button cannot catch a button inside a scrollable well - N6 was a missing-cue issue, fixed by T-0437) |
| T-0442 Diplomacy: ready planets picked on the map | builder | T-0435 (strategy folder) | `frontend/src/domains/strategy/{mapPick.ts,cards/Diplomacy.tsx}`, `+frontend/src/domains/strategy/cards/Diplomacy.test.tsx`, `frontend/src/domains/map/components/MapTile.tsx` | done (map pick for ready planets, empty selection normalised to null for the tutorial guide; limit from backend) |
| T-0441 "Use" rows only in the matching window (Riftmeld in commodities pause) | builder | - (backend; parallel-safe) | `src/core/faction_components.py`, `src/api/web_game.py`, `src/core/hooks/factions/cabal.py`, `tests/factions/test_cabal.py`, `frontend/src/domains/offers/AbilityPrompts.tsx` (only if frontend is the cause; then after T-0435) | done (Riftmeld row not reproduced - it is passive; fixed the structural leak: any window component listed in any pause; nit: real-Riftmeld asserts are vacuous, guard is the synthetic registration) |
| T-0440 production grant window above the battle | builder | T-0426 (production folder), T-0434 (`zIndexVariables.css`) | `frontend/src/domains/production/ProductionOverlay.{tsx,module.css}`, `frontend/src/styles/zIndexVariables.css` + test | done (`--z-grant-window: 3180` for every granted production incl. its Open production pill; visual check at T-0294) |
| T-0439 single fixes: one primary at ESTABLISH, primary dialog name, "Particle Synthesis" producer name | builder | T-0426 (production folder), T-0435 (`AppModal.tsx` read) | `TacticalActionWindow/tacticalSteps.ts` (+ renderer), `frontend/src/domains/invasion/InvasionStepPanel.tsx`, `StrategyPrimaryStepModal.tsx`, `src/api/routers/production.py`, `tests/factions/test_ghost.py` or `test_flows_ghost.py` | done (central `component_text.component_name`; breakthrough producer fallback icon; primary dialog `ariaLabel`; server restart) |
| T-0438 full names: hand cards, battle header/rolls, tech tiles, Politics | designer | T-0436 (`BattleCenter.tsx`), T-0435 (strategy folder), T-0434 (BottomHandDock folder) | `BottomHandDock/HandCard.tsx`, `frontend/src/domains/battle/{BattleOverlay.tsx,BattleCenter.tsx}`, `frontend/src/domains/technology/TechnologyOverlay.tsx`, `frontend/src/domains/strategy/cards/Politics.tsx` (+ CSS) | done (3-line clamp for hand cards / Politics tiles accepted - 2 lines cannot fit 28-char names; 68 px tile on <900 px screens can still clamp ~26-char names, full name in title + accessible name) |
| T-0437 clipped panels: Harrow tiles, Space Cannon row, agenda text, "Score nothing" | designer | - (parallel-safe vs T-0436) | `frontend/src/domains/offers/DecisionTiles.tsx`, `frontend/src/domains/game-shell/components/SpaceCannonStepPanel.tsx`, `frontend/src/domains/agenda/AgendaCard.tsx`, `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx` (+ CSS) | done (shared `shared/ui/MoreBelow` now used by agenda + battle; visual check deferred to T-0294) |
| T-0436 battle window: summary vs Close battle, captions, roll-table scroll cue, assign-hits in view | designer | - (parallel-safe) | `frontend/src/domains/battle/{BattleCenter.tsx,BattleFleet.tsx,BattleOverlay.module.css}` + tests | done (visual check at 1280x800/1920x1080 deferred to the T-0294 re-run; `useMoreBelow` extracted to `shared/ui/MoreBelow` in T-0437) |
| T-0435 decision windows do not cover each other or the top bar; Decisions panel collapses | designer | T-0434 (`AppModal.tsx`, z-index), T-0424 (`DecisionFrame.tsx`), T-0426 (`OffersModal.tsx`), T-0427 (strategy picker) | `frontend/src/domains/offers/{DecisionColumn.tsx,OffersModal.tsx,AbilityPrompts.module.css}`, `frontend/src/shared/ui/AppModal.tsx`, `frontend/src/ds/{overlays.tsx,ds.module.css}`, `frontend/src/domains/strategy/{cards/index.ts,StrategyCardTable.module.css}`, `frontend/src/domains/map/components/RemovalWindowModal.tsx` | done (waiting windows stay mounted+concealed with a header chip; hidden frames ignore Enter/Esc; nits: focus drops to body on chip click, `isConcealed` checks only `[hidden]`; follow-ups in the orchestrator note above; visual check at T-0294) |
| T-0434 reaction / held-play banners: one fixed top slot, never covered, never two stacked | designer | T-0423, T-0424 (same banners) | `frontend/src/domains/game-shell/components/BottomHandDock/{ReactionBannerShell,HeldPlayBanner,ReactionPauseBanner,BottomHandDock}.*`, `frontend/src/styles/zIndexVariables.css`, `frontend/src/shared/ui/AppModal.tsx` | done (new `--z-reaction-banner: 3550` above modals; sweep marker matches the merged frame's rows; nits: banner unreachable by keyboard while a modal traps focus, popovers from modals (3500) paint under the banner, Council two-row stack untested, DecisionColumn ignores `--banner-slot-h` -> T-0435) |
| T-0433 docs: 2026-12-09 layout rule (banner top slot, Decisions collapses) in AGENTS + ARCHITEKTURA | scribe | - | `AGENTS.md`, `docs/ARCHITEKTURA_KODU.md` | done |
| T-0432 flow scenarios: untested technologies and unit upgrades | builder | - | `tests/factions/test_flows_generic_tech.py`, `+tests/factions/test_flows_unit_upgrades.py` | done (techs + 8 unit upgrades, per-set where texts differ; finding for director: superseded md_c1/x89 counted as untested by the sweep - exclude superseded ids in src/audit) |
| T-0431 flow scenarios: untested planets, relics, TE generic cards | builder | - | `tests/factions/test_flows_planets.py`, `+tests/factions/test_flows_relics.py`, `+tests/factions/test_flows_generic_cards.py` | done (findings for director: Custodia Vigilia unreachable - Imperial primary-step 422 'Another timing window is already open' when its decide offer opens mid-step (strict xfail); official Assail +1 has no Activity fact; war sun without tech loses Nucleus fighters in settle (God-Mode only); styx @covers is an automatic VP, not a player-usable component) |
| T-0430 flow scenarios: untested agendas (official + PAX) | builder | - | `+tests/factions/test_flows_agendas.py` | done (22 scenarios, per-set for the 8 shared ids; guard pre-lists T-0431/T-0432 planet/tech/unit ids, avernus/styx bypass the offer-hook rule; nits: PAX minister_antiquities `>= 2` hand assert, incentive offer optional, PAX grant cost unchecked) |
| T-0429 flow scenarios: untested action cards (official + PAX) | builder | - | `tests/factions/test_flows_action_cards.py` | done (21 official + PAX dh2-4/piratecontract1-4 scenarios, untested action cards 0/0, no xfail findings) |
| T-0428 compliance sweep credits explore archetype tests; UTF-8 stdout | builder | - | `src/audit/compliance_sweep.py`, `tests/test_compliance_sweep.py`, `tests/rulings_general/test_rulings_exploration.py`, `tests/test_exploration.py` | done |
| T-0427 strategy card pick: click selects, confirm or double-click takes | builder | - | `frontend/src/shared/ui/StrategyCardPicker/{StrategyCardPicker.tsx,StrategyCardPicker.test.tsx}` | done (nits: aria-pressed on selected card, DS Stack for confirm row) |
| T-0426 small polish: free 2-for-1 unit hint, token placement countdown label, "Already used" on a played strategy card | builder | T-0425 (same `TurnControls.tsx`); T-0423 (same `offers/` test runs) | `frontend/src/domains/production/{ProductionOverlay.tsx,productionMath.ts,productionMath.test.ts}`, `frontend/src/domains/offers/OffersModal.tsx`, `+frontend/src/domains/offers/OffersModal.pools.test.tsx`, `TurnControls.tsx`, `StrategyCardImage.test.tsx` | done (nit for director: pools hint keys on the `pi` source id; a semantic `sum_group(mode=set|gain)` flag from the backend would be the exact discriminator) |
| T-0425 shortcuts: Shift+E end turn, L Activity, C chat, R transaction, M home | builder | T-0424 (same `appStore.ts`) | `frontend/src/hooks/useKeyboardShortcuts.ts` (+test), `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.ts`, `KeyboardShortcutsModal.tsx`, `FloatingMapToolbar.tsx`, `frontend/src/domains/chat/ChatPanel.tsx`, `TurnControls.tsx`, `frontend/src/state/appStore.ts` | done (shortcuts back off while a decision window is open; C toggles chat without stealing focus; nit: Keleres variant seats may not find their home tile for M) |
| T-0424 "What just happened" in decision windows and reaction banners | builder | T-0423 (same banners); T-0422 (same ActivityPanel folder) | `+frontend/src/domains/game-shell/components/ActivityPanel/RecentActivity.tsx` + test, `frontend/src/domains/offers/DecisionFrame.tsx`, the two banners, `frontend/src/state/appStore.ts` | done (nits for T-0434/director: expanded list grows the in-row/floating banner; `HeldPlayBanner.module.css:42-46` `.text span` overrides RecentActivity styles; `hideRecentActivity` prop unused; filter/markup duplicated from ActivityPanel; no HeldPlayBanner toggle test) |
| T-0423 reaction banners: "Play <card>" buttons next to Pass (drag stays) | builder | - | `frontend/src/domains/game-shell/components/BottomHandDock/{ReactionPauseBanner,HeldPlayBanner,BottomHandDock}.tsx`, `+.../BottomHandDock/reactionPlayables.ts` + test, `frontend/src/domains/offers/HandReactionPrompts.tsx` | done (nits for director: "Not now" store is module-level, not keyed by game; component dismissals in AbilityPrompts stay local; held-play copy punctuation) |
| T-0422 skip the secondary prompt of a player who cannot pay the token; Activity says why | builder | T-0420; after T-0421 (both run reaction/strategy test batches) | `src/core/strategic_action.py`, `src/core/activity.py`, `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` + its test, `tests/test_strategic_action*.py`, `tests/test_secondary_queue.py`, `tests/test_activity.py` | done (also `ability_notes.note(extra=)`; queued Don't follow applied as a pass) |
| T-0421 solo game: no bluff, a window the human cannot use closes at once | builder | T-0420 | `src/core/bot_seat.py`, `src/core/reaction_window.py`, `tests/test_reaction_bluff.py`, `tests/test_reaction_pause.py`, `tests/test_reaction_pacing.py` (fixtures only) | done (nits for director: eliminated-seat filter in `bot_seat.human_seat_count` is unreachable - elimination removes the player; 0-human games keep the bluff delay) |
| T-0420 rules: solo pauses close at once (R54 54.13), unpayable secondaries skipped (R30) | scribe | - | `docs/rules/R54.md`, `docs/rules/R30.md` | done |
| T-0417 stale PAX todo guard + Space Dock II /1 text + FULL non-engine QA before the sweeps | builder | T-0418, T-0419 (its full QA must cover them); then T-0294 | `tests/test_pax_ruling_coverage.py`, `tests/pax_rulings_status.json`, `docs/rules_pax/C_technology.md` | done (28 stale todos removed, not 2; full non-engine 10698 passed) |
| T-0419 reveal window closes after an unable first voter; two ASN holders test | builder | - (parallel-safe vs T-0418) | `src/core/hooks/reactions_agenda.py` (only if the test fails), `tests/test_reactions_agenda.py` or `tests/test_reaction_pause.py`, `tests/factions/test_flows_absol.py` | done (follow-up for director: PAX unable pass under Executive Order still leaves the reveal window open, `passed` unset there; R51 does not state the "unable pass closes the window" reading) |
| T-0418 Activity: "could not vote" for a PAX unable voter | builder | - (parallel-safe vs T-0419) | `src/core/activity.py`, `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` + its test, `tests/test_activity.py` | done (nits for director: stale comment `agenda_phase.py:1141-1142` says Activity ignores `blocked`; `agenda.cannot_vote` also names a hook point) |
| T-0416 PAX Emergency Session copy discarded right after its agenda | builder | T-0413 (same `agenda_phase.py`), T-0412 (same `test_flows_absol.py`) | `src/core/agenda_phase.py`, `tests/factions/test_flows_absol.py` | done |
| T-0415 eight PAX xfail tests assert the decided behaviour | builder | T-0414; T-0410 (same `test_pax_action_cards.py`, `test_pax_agendas_1.py`) | `tests/test_pax_leaders_a.py`, `tests/test_pax_gate_leaders.py`, `tests/test_pax_mechs_breakthroughs.py`, `tests/test_pax_unit_upgrades.py`, `tests/factions/test_flows_pax_tech.py`, `tests/test_pax_action_cards.py`, `tests/test_pax_agendas_1.py` | done (no code change needed; code already matched the decisions) |
| T-0414 PAX rules record the user's 2026-12-12 decisions (10 points rewritten in place) | scribe | - (docs only; parallel-safe vs T-0407..T-0413) | `docs/rules_pax/{C_leaders,C_units,C_technology,C_action_cards,C_agendas}.md`, `docs/rules/R53.md` (only if it states the old chooser) | done (nit: `C_leaders.md:120-121` [C] point now restates dannel/7) |
| T-0413 PAX unable voter is not an abstainer (xfail agenda-phase/1+3) | builder | - (parallel-safe vs T-0412) | `src/core/agenda_phase.py`, `tests/rulings_general/test_rulings_pax_absol_rules.py` | done (follow-ups for director: Activity still says "abstained" for a PAX unable voter, `describeActivity.tsx:1078`; "after agenda revealed" window proxy `reactions_agenda.py:153` stays open after an unable voter's pass - untested) |
| T-0412 PAX Discretionary Spending: ASN waits for the menu (xfail discretionary/2) | builder | - (parallel-safe vs T-0413: disjoint files) | `src/core/hooks/factions/keleres.py`, `src/core/hooks/agendas_pax_4.py`, `tests/factions/test_flows_absol.py` | done (untested: two ASN holders who both produced during the agenda) |
| T-0411 PAX Wormhole Research opens the capacity check (xfail wormhole-research/4) | builder | - (parallel-safe) | `src/core/hooks/agendas_pax_5.py`, `tests/test_pax_agendas_4.py` | done (test-only fix: the central settle path already opens the check) |
| T-0410 PAX one-liners: Bribery vs RepGov, Colonial fewest, Minister of Industry docks (3 xfails) | builder | - (parallel-safe) | `src/core/hooks/reactions_agenda.py`, `src/core/hooks/agendas_pax.py`, `src/core/hooks/agendas_pax_2.py`, `tests/test_pax_action_cards.py`, `tests/test_pax_agendas_1.py`, `tests/test_pax_agendas_3.py` | done |
| T-0409 PAX Fleet Logistics ship carries cargo (xfail fleet-logistics/8) | builder | - (parallel-safe) | `src/core/hooks/technologies_pax.py`, `tests/test_pax_tech_faction.py` | done |
| T-0408 PAX Assault Cannon galvanized die rolls twice (xfail assault-cannon/6) | builder | - (parallel-safe vs T-0407, T-0409..T-0413) | `src/core/battle_units.py`, `tests/test_pax_tech_generic_b.py` | done |
| T-0407 PAX Quantumcore counts both colours (xfail quantumcore/2 x2) | builder | - (run BEFORE T-0294; small pytest only) | `src/core/hooks/relics_pax_b.py`, `src/core/technology.py` (only if needed), `tests/test_pax_relics_b.py`, `tests/test_relics.py` | done |
| T-0405 trim the 15 frontend data mirrors to enabled sources | builder | - | `+scripts/gen_frontend_mirrors.py`, `+tests/test_frontend_mirrors_sync.py`, `frontend/src/entities/data/*.ts` (15 mirrors) | done |
| T-0406 text-vs-code summary generator knows "superseded" | builder | - | `src/audit/text_vs_code_results.py`, `tests/test_text_vs_code_results.py`, `docs/audit/text_vs_code_v2/SUMMARY.md` (regenerated) | done |
| T-0404 Activity headline from facts, no "State updated" | builder | T-0353 (same `describeActivity.tsx`) | `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `+describeActivity.headline.test.tsx` | done |
| T-0403 frontend hooks show server error text | builder | - | `frontend/src/api/{fetchJson,apiError,useTechnology,useActionCard}.ts` + tests | done |
| T-0402 row C unreachable gr / htp / fires | builder | - | `src/audit/component_windows.py`, `tests/test_component_windows.py`, owning hook per component | done (gr slips until T-0398) |
| T-0401 row C: Ambuscade pause before the roll | builder | T-0400 | `src/core/reaction_pause.py`, `src/core/hooks/{reactions_combat,reactions_invasion}.py`, `tests/test_reaction_pause.py` | done |
| T-0400 row C pauses: tactical move-on steps | builder | T-0348, T-0399, T-0356 | `src/core/reaction_pause.py`, `src/core/hooks/factions/{sardakk,nomad,titans}.py`, `src/core/hooks/{reactions_tactical,reactions_misc}.py`, `tests/test_reaction_pause.py` | done |
| T-0399 row C pauses: research, card gain | builder | T-0398 | `src/core/reaction_pause.py`, `src/core/hooks/factions/{jolnar,firmament}.py`, `tests/test_reaction_pause.py` | done |
| T-0398 row C pauses: agenda votes (incl. Galvanized Reform `agenda.votes_cast/when`, T-0402), turn starts | builder | T-0324 | `src/core/reaction_pause.py`, `src/core/hooks/{reactions_agenda,reactions_misc}.py`, `src/core/hooks/factions/hacan.py`, `tests/test_reaction_pause.py` | done |
| T-0365..T-0397 PAX ruling `todo` slices (33 tickets, one per corpus range, rows below) | builder | see rows | one test file each; `tests/pax_rulings_status.json` edited ONLY by the orchestrator at commit | done (every slice row closed; T-0507 left 0 PAX `todo`; umbrella closed by director 2026-12-14) |
| T-0364 text-vs-code v3: the 110 never re-reviewed keys | orchestrator | - (read-only Ember waves + Opus spot-check) | `+docs/audit/text_vs_code_v3/**` | done (91 match / 0 mismatch / 19 n.a.; mine_rare_minerals mapping flagged) |
| T-0363 The Tribunii halves + token test | builder | - | `src/core/hooks/factions/keleres.py`, `tests/factions/test_keleres.py` | done |
| T-0362 unit-upgrade techs via unit | builder | T-0358 (same sweep file) | `src/audit/compliance_sweep.py`, `tests/rulings_general/test_rulings_units.py` | done |
| T-0361 Illusion / Phantasm flow scenarios | builder | T-0358 | `+tests/factions/test_flows_planets.py`, `tests/factions/test_flow_coverage.py` | done |
| T-0360 leftover row-B ruling tests (blitz, probe, quantumcore, assail, 2 Absol agendas) | builder | never parallel with T-0371 / T-0386 | `tests/test_action_cards.py`, `tests/test_relics.py`, `tests/factions/test_firmament.py`, `tests/test_pax_agendas_4.py` | done (test_relics/agendas_4 hunks land with T-0386/T-0371) |
| T-0359 exploration archetype ruling tests | builder | T-0358 | `tests/rulings_general/test_rulings_exploration.py`, `tests/test_exploration.py` | done (sweep attribution follow-up queued for director) |
| T-0358 sweep attribution for explores/planets | builder | - | `tests/rulings.py`, `src/audit/compliance_sweep.py`, `tests/test_exploration.py`, `tests/test_legendary_planets.py`, `tests/test_frontier_cards.py`, `tests/rulings_general/test_rulings_{exploration,legendary_planets}.py` | done |
| T-0357 Enervate: Obsidian chooses the order | builder | T-0354 | `src/core/hooks/firmament_pax.py`, `tests/test_pax_gate_plots.py` | done |
| T-0356 Sh'val defender = the planet's controller | builder | T-0354 | `src/core/hooks/factions/sardakk.py`, `tests/test_pax_leaders_b.py` | done |
| T-0355 Minister of Policy reshuffles the discard when the deck is short | builder | T-0354 | `src/core/hooks/agendas_pax_2.py`, `tests/test_pax_agendas_2.py` | done |
| T-0354 rules docs record the user's 2026-12-12 rulings (Minister of Policy, Grant, Warrant, Sh'val, IE, Enervate, Summit) | scribe | - (FIRST of the T-0342 follow-ups) | `docs/rules_pax/{C_agendas,C_leaders,C_technology,F_firmament}.md`, `docs/rules/R53.md`, `tests/pax_rulings_status.json` | done |
| T-0352 text-vs-code v2 SUMMARY lists the 110 v1-unclear keys never re-reviewed; superseded rows not "match" | scribe | - (docs only) | `docs/audit/text_vs_code_v2/SUMMARY.md`, `docs/audit/text_vs_code_v2/official/technologies_2.md` | done |
| T-0351 review nits: round-change TG fallback, board-source label fallback, guard gaps documented | builder | never parallel with T-0324 (same `strategy_phase.py`) | `src/core/strategy_phase.py`, `src/core/hooks/card_labels.py`, `src/audit/card_sources.py` (docstring), `tests/test_strategy_phase.py`, `tests/test_strategy_construction_warfare.py` | done |
| T-0350 gate row D counts failure dumps as dumps; row B offenders labelled official/pax | builder | - (parallel-safe) | `src/audit/gate.py`, `tests/test_gate.py`, `docs/audit/GATE.md` | done (GATE.md regenerated after T-0353) |
| T-0349 WebSocket rejects an unknown token AFTER accept, so 4401 really reaches the client (BLOCKER from Opus review of T-0341) | builder | - (parallel-safe: `src/api/app.py` ws route only) | `src/api/app.py` (`ws_state`), `tests/test_ws_revalidate.py` | done |
| T-0353 queued plays (T-0316) review fixes: nothing leaks before resolution (2 BLOCKERS: Activity/history at queue time, Salvage Yard borrow) + INSTEAD as WHEN | builder (Opus reviewer) | T-0316 committed (`2e02ccdf`); FIRST in the backend chain | `src/core/queued_plays.py`, `src/core/action_cards.py`, `src/core/card_draw.py`, `src/core/card_hold.py`, `src/core/faction_components.py`, `src/core/reaction_pause.py`, `src/core/activity.py`, `src/api/routers/{promissory,faction_components,action_cards}.py`, `tests/test_queued_plays.py`, `tests/test_action_card_windows.py`, `tests/test_activity.py`, `tests/factions/test_flows_action_cards.py`, `docs/rules/R54.md` (one bullet) | done |
| T-0347 Reactions panel copy matches quick windows default | builder | - (parallel-safe) | `frontend/src/domains/game-shell/components/TurnControls/ReactionSettings.tsx`, `ReactionSettings.test.tsx` | done |
| T-0348 combat pauses: one per moment, planet in keys, DONE group, round-1 pause survives Ambush (Opus review of T-0312) | builder (Opus reviewer) | T-0353 and T-0346 committed; BEFORE T-0324 (same `tests/test_reaction_pause.py`) and after T-0346 (pytest batches serial) | `src/core/reaction_pause.py`, `src/core/timing_view.py`, `src/core/battle.py`, `src/core/hooks/reactions_combat.py`, `src/core/hooks/reactions_invasion.py` (docstring), `tests/test_reaction_pause.py`, `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md` (regenerated) | done |
| T-0346 grouped pass record never reveals who held a playable card (BLOCKER from Opus review of T-0333) | builder (Opus reviewer) | T-0353 committed (same `activity.py`, `faction_components.py`, `test_activity.py`) | `src/core/reaction_window.py`, `src/core/reaction_pause.py`, `src/core/activity.py`, `src/core/faction_components.py`, `src/core/game_state.py` (comment), `tests/test_activity.py`, `tests/rulings_status.json` (one note) | done |
| T-0345 agent playtest run: 4 games, Ember reads every sheet, Opus verifies + 10% sample | orchestrator | T-0344, T-0445 (harness blocker), T-0459, and AFTER every open code ticket above is committed (shots must show final code); first clear `fuzz_reports/playtest/` (9845 old files, keep a dated copy); CPU alone | runs only; `+docs/audit/playtest_2026-12-11/**`, `docs/audit/gate_manual.json` (`playtest_agent`), `docs/audit/GATE.md` | done (21 findings -> director; docs/audit/playtest_2026-12-13/REPORT.md) |
| T-0344 agent playtest harness (full bot games in the real UI, one shot per state change) | builder | - (parallel-safe: new files + one `package.json` script) | `+frontend/e2e/audit/playtest.playtest.ts` (renamed from `playtest.audit.ts` so the windows glob skips it), `+frontend/e2e/audit/playwright.playtest.config.ts`, `frontend/package.json` (script line), `+scripts/playtest_sheets.py`, `+tests/test_playtest_sheets.py` | done (step-6 smoke 2026-12-12: 118 shots in 5.3 min, exit 0; 63x 422 console errors for T-0345) |
| T-0087 player-facing error messages (no raw ids, humanizer register) | builder | the serial chain T-0316..T-0338 committed (touches many `src/core/` messages) | `src/core/**` message strings only, `src/api/routers/**` `detail=` strings, tests asserting those texts | done |
| T-0343 fix dev-only ~1s lag after every action (socket liveness / dev render parity) | builder | T-0341 (same `useBackendPush.ts` onclose logic) | `frontend/src/domains/network/useBackendPush.ts`, `frontend/src/domains/network/useBackendPush.test.ts`, `src/api/__main__.py`, `packaging/launcher.py`, `frontend/vite.config.ts` (cause-2 branch only) | done (user confirmed "Live" 2026-12-12) |
| T-0342 full app review: read-only report over gate rows, unchecked text, PAX todo and UI readability | orchestrator | - (explicit Muse Ember model override until T-0339 lands) | `+docs/audit/full_app_review_2026-12-11/**`, `docs/audit/GATE.md` (regenerated) | done (REPORT committed; GATE.md regenerated after T-0353) |
| T-0341 back off WebSocket reconnect on permanent seat rejection (4401) | builder | - (parallel-safe vs T-0340: disjoint files) | `frontend/src/domains/network/useBackendPush.ts`, `frontend/src/domains/network/useBackendPush.test.ts` | done |
| T-0340 silence expected ECONNABORTED teardown noise in the Vite ws proxy | builder | - (parallel-safe vs T-0341: disjoint files) | `frontend/vite.config.ts` | done |
| T-0339 agent definition files actually route delegated work to Muse Ember | scribe | - | `.opencode/agents/{explore,rulings,builder,scribe,briefer}.md`, `.opencode/agents/orchestrator.md` (description only), `docs/tickets/T-0331-*.md` (Result note) | done |
| T-0338 bluff-hash timing for every engine auto-pass (bots, toggles, counter cancel) | builder | T-0332 | `src/core/reaction_pause.py`, `src/core/card_hold.py`, `src/api/routers/reaction_settings.py`, `tests/test_reaction_bluff.py`, `tests/test_reaction_pacing.py` | done |
| T-0337 tidy the Reactions panel: sections, explained durations, hidden states shown | designer | - (parallel-safe vs T-0332/T-0333/T-0336) | `frontend/src/domains/game-shell/components/TurnControls/**` (ReactionSettings, CooperativeSettings, their tests) | done |
| T-0336 sabotage/3 status notes match ruling + params-before-hold test | builder | - | `tests/rulings_status.json`, `tests/rulings_general/test_rulings_ac_meta_rules.py` | done |
| T-0335 R54 54.17: WHEN plays before AFTER plays in the queued order | scribe | - (blocks coding T-0316) | `docs/rules/R54.md` | done |
| T-0334 neutral waiting surface during a reaction pause (no eligible-name list) | designer | T-0333, T-0337 (canonical Reactions label) | `frontend/src/domains/game-shell/components/**` (ReactionPauseBanner, reactionWindowParts, waitReasons/TurnStatusChip, BottomHandDock/ReactionQuickPass), their tests | done |
| T-0333 grouped pass record published to Activity when a reaction pause closes | builder | T-0332 | `src/core/activity.py` (append), `src/core/reaction_pause.py`, `src/core/reaction_window.py`, `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `tests/test_activity.py` (append) | done |
| T-0332 quick reaction windows everywhere: pause closes when all answered | builder | T-0330 committed (same `game_state.py` default block, currently uncommitted) | `src/core/game_state.py`, `src/core/reaction_window.py`, `tests/test_reaction_pause.py` | done |
| T-0331 route almost all delegated work to Muse Ember #high / SubQ by default | scribe | - | `AGENTS.md`, `.opencode/agents/{builder,explore,rulings,scribe,briefer}.md` (user-applied), `docs/tickets/README.md` | done |
| T-0330 backend default reaction window 10 s | builder | - (before T-0316: same `game_state.py`) | `src/core/game_state.py`, tests asserting the old default | done |
| T-0329 source-leak guard: generic words allowed by alias, not file by file | builder | T-0320 (same file) | `src/audit/card_sources.py`, `tests/test_card_source_guard.py` | done |
| T-0328 second text-vs-code review on v2 packets (Muse Ember workers) | orchestrator | T-0326, T-0327 | `+docs/audit/text_vs_code_v2/**` | done |
| T-0327 text-vs-code summary generated from the result tables | builder | - | `+src/audit/text_vs_code_results.py`, `+tests/test_text_vs_code_results.py` | done |
| T-0326 text-vs-code packets v2: only unclear/conflicting components, self-contained blocks | builder | - | `src/audit/text_vs_code.py`, `tests/test_text_vs_code.py` | done |
| T-0325 Construction window picks a space-area source on the map | builder | - | `frontend/src/domains/strategy/cards/Construction.tsx`, `+frontend/src/domains/strategy/cards/Construction.test.tsx` | done |
| T-0324 first strategy pick waits for the strategy-start pause (Summit, Manipulate Investments) | builder | T-0323 (`strategy_phase.py`), T-0312, T-0315, T-0316 (shared pause/audit/flow/R53/R54 files) | `src/core/strategy_phase.py`, `src/audit/action_card_windows.py`, `tests/test_reaction_pause.py`, `tests/test_action_card_windows.py`, `tests/factions/test_flows_action_cards.py`, `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md`, `docs/audit/2026-12-10/COMPONENT_WINDOWS.md` (regenerated), `docs/rules/R54.md`, `docs/rules/R53.md` | done |
| T-0323 +1 TG on unchosen cards when the last card is chosen | builder | T-0322 | `src/core/strategy_phase.py`, `src/core/phase_flow.py`, `tests/test_strategy_phase.py` | done |
| T-0322 rules: +1 TG on unchosen strategy cards in Step 2 (ruling), not at round change | scribe | - | `docs/rules/R13.md` | done |
| T-0321 release gate scoreboard `docs/audit/GATE.md` | builder | T-0319 | `+src/audit/gate.py`, `+tests/test_gate.py`, `+docs/audit/GATE.md`, `+docs/audit/gate_manual.json`, `AGENTS.md`, `docs/tickets/README.md` | done |
| T-0320 frontend action-card mirror generated from the enabled sources | builder | T-0319 | `+scripts/gen_frontend_action_cards.py`, `+tests/test_frontend_action_cards_sync.py`, `frontend/src/entities/data/actionCards.ts`, `scripts/sync_card_texts.py`, `src/audit/card_sources.py` (remove one exclusion) | done |
| T-0319 replace the 4 non-official action-card aliases + source-leak guard | builder | - (FIRST, before T-0299 / T-0310) | `+src/audit/card_sources.py`, `+tests/test_card_source_guard.py`, `tests/test_web_data.py`, `tests/test_components.py`, `frontend/src/pages/DevUiPage.tsx`, `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.publicActions.test.tsx` | done |
| T-0294 re-run the decision-window screenshot sweep on today's code + eye review of every sheet | orchestrator | T-0292, T-0299, T-0301..T-0318 committed; nothing else on the CPU | runs only; `+docs/audit/2026-12-09/WINDOWS_REVIEW.md` | done (534/534 shots; 22 open findings, gate row E RED; director tickets them) |
| T-0318 Parley returns all committed units; Political Stability initiative test | builder | T-0312, T-0315 | `src/core/invasion.py`, `tests/rulings_general/test_rulings_ac_meta_rules.py`, `tests/rulings_general/test_rulings_ac_agenda_riders.py` | done |
| T-0317 hand + reaction banner show a queued play | builder | T-0316, T-0298, T-0299 | `frontend/src/domains/game-shell/components/BottomHandDock/**`, `frontend/src/entities/data/types.ts` | done |
| T-0316 plays during a protective pause are queued and resolved in rule order (committed `2e02ccdf`; Opus review fixes -> T-0353) | builder | T-0312, T-0313, T-0315 | `src/core/game_state.py`, `+src/core/queued_plays.py`, `src/core/action_cards.py`, `src/core/card_draw.py`, `src/core/card_hold.py`, `src/core/hand_limit.py`, `src/core/transaction.py`, `src/core/promissory_play.py`, `src/core/faction_components.py`, `src/core/reaction_pause.py`, `src/core/step_settle.py`, `src/core/visibility.py`, `src/core/activity.py`, `src/api/web_game.py`, `src/api/routers/{promissory,faction_components,action_cards}.py`, `src/engine/legal*.py`, `+tests/test_queued_plays.py`, `tests/test_reaction_pause.py`, `tests/test_action_card_windows.py`, `tests/test_activity.py`, `tests/factions/test_flows_action_cards.py` | done |
| T-0315 rules summaries: ordered plays in a pause (54.17), Parley all committed, Political Stability initiative | scribe | T-0310 (same R53/R54) | `docs/rules/R54.md`, `docs/rules/R53.md` | done |
| T-0314 new games default to 10 s reaction windows | builder | - | `frontend/src/state/appStore.ts`, `frontend/src/domains/settings/components/SettingsModal.tsx`, their tests | done |
| T-0313 PAX Ghost Squad also reacts to the holder's own commit | builder | T-0301, T-0310, T-0312 | `src/core/hooks/reactions_invasion.py`, `tests/test_pax_action_cards.py` | done |
| T-0312 protective pause before combat and invasion rolls (16 action cards) | builder | T-0307, T-0309, T-0311 | `src/core/reaction_pause.py`, `src/core/invasion.py`, `src/core/invasion_bombard.py`, `tests/test_reaction_pause.py`, `tests/test_action_card_windows.py`, `tests/factions/test_flows_action_cards.py`, `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md`, `docs/audit/2026-12-10/COMPONENT_WINDOWS.md` (both regenerated) | done |
| T-0311 start-of-combat-round cards offered before AFB / before Announce Retreats | builder | T-0301, T-0310 | `src/core/battle.py`, `src/core/hooks/reactions_combat.py`, `tests/test_reactions_combat.py`, `tests/rulings_general/test_rulings_ac_combat_move.py` | done |
| T-0310 rules summaries: start-of-round window before AFB, pauses before rolls, one pause length 10 s | scribe | T-0300, T-0307 (same R53/R54) | `docs/rules/R53.md`, `docs/rules/R54.md`, `docs/rules/R43.md`, `docs/rules_pax/C_action_cards.md` | done |
| T-0309 window-reach audit for every non-action-card component (find and record only) | builder | - | `+src/audit/component_windows.py`, `+tests/test_component_windows.py`, `+docs/audit/2026-12-10/COMPONENT_WINDOWS.md` | done |
| T-0308 window sweep keys the deal and pools offers (fuzz key fix + Predictive Intelligence flow) | builder | - | `tests/engine/fuzz.py`, `tests/engine/test_fuzz_games.py`, `+tests/factions/test_flows_generic_tech.py` | done |
| T-0307 protective pause for Ancient Burial Sites (agenda start) + Political Stability (strategy-card return) | builder | T-0300, T-0301 (same audit/flow files) | `src/core/reaction_pause.py`, `src/core/agenda_phase.py`, `src/core/status_phase.py`, `tests/test_reaction_pause.py`, `tests/test_action_card_windows.py`, `tests/factions/test_flows_action_cards.py`, `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md` (regenerated), `docs/rules/R54.md`, `docs/rules/R53.md` | done (follow-up for director: strategy-phase start not gated - Manipulate Investments, Summit) |
| T-0306 tutorial copy: phases advance by themselves | builder | T-0298 (same folder) | `frontend/src/domains/tutorial/tutorialContent.ts`, `frontend/src/domains/tutorial/guides/agenda.ts`, `frontend/src/domains/tutorial/guides/status.ts`, `+frontend/src/domains/tutorial/phaseCopy.test.ts` | done |
| T-0305 Incursion flips one breach | builder | T-0300 | `src/core/hooks/factions/crimson.py`, `tests/factions/test_crimson.py`, `tests/factions/test_flows_crimson.py` | done |
| T-0304 board source includes structures in space areas | builder | T-0325 (unblocked by user 2026-12-11) | `src/core/strategy_cards/common.py`, `src/core/hooks/card_labels.py`, `src/core/hooks/factions/winnu.py`, `tests/rulings_general/test_rulings_economy.py`, `tests/test_strategy_construction_warfare.py` | done |
| T-0303 Reclamation places both structures | builder | T-0300 | `src/core/hooks/factions/winnu.py`, `tests/factions/test_winnu.py` | done |
| T-0302 Ahk-Syl Siven + Darktalon Treilla purged at the end of the round | builder | T-0300 | `src/core/hooks/factions/nomad.py`, `src/core/hooks/factions/letnev.py`, `tests/factions/test_nomad.py`, `tests/factions/test_flows_nomad.py`, `tests/factions/test_letnev.py`, `tests/test_activity.py` | done (follow-up: second hero KeyMoment at the round-end purge, `keyMoments.ts:331-340`) |
| T-0301 Scramble Frequency after an Anti-Fighter Barrage roll | builder | T-0300 | `src/core/battle.py`, `src/core/hooks/reactions_combat.py`, `src/core/hooks/reactions_invasion.py`, `src/audit/action_card_windows.py`, `tests/test_reactions_combat.py`, `tests/test_action_card_windows.py`, `tests/factions/test_flows_action_cards.py` | done (open for director: Raid Formation on a Scramble reroll, no ruling) |
| T-0300 rules summaries: Reclamation both, end-of-round hero purge, Incursion one breach, Scramble on AFB, board sources in space | scribe | - | `docs/rules/R62.md`, `docs/rules/R53.md`, `docs/rules/R63.md` | done |
| T-0299 guard: test fails on UI text under 12 px (extend the existing 11 px guard) | builder | T-0296, T-0297, T-0298 | `frontend/src/styles/minFontSize.test.ts`, `frontend/src/styles/typography.css` (one base `small` rule) | done |
| T-0298 12 px floor: player board, main menu, chat, chronicle, search, tutorial | designer | T-0295, T-0292 | `frontend/src/domains/{player,chat,chronicle,clock,search,tabs,network,tutorial}/**`, `frontend/src/domains/library/ComponentsLibrary.module.css`, `frontend/src/pages/**` (styles + inline sizes only) | done |
| T-0297 12 px floor: production, technology, offers, strategy, setup, map windows, shared UI | designer | T-0295 | `frontend/src/domains/{production,technology,offers,strategy,setup,map,objectives,thunders-edge,relics,victory,cards}/**`, `frontend/src/shared/ui/**` (styles + inline sizes only) | done |
| T-0296 12 px floor: combat, invasion, movement, exploration, game shell | designer | T-0295 | `frontend/src/domains/{battle,invasion,movement,exploration,game-shell}/**` (styles + inline sizes only) | done |
| T-0295 12 px floor: raise the small type roles + design-system literals | designer | - | `frontend/src/styles/typography.css`, `frontend/src/ds/**` | done |
| T-0293 card lab: flow scenarios for 14 official action cards | builder | after T-0257/T-0285 (CPU; runs the lab build) | `tests/factions/test_flow_coverage.py`, `+tests/factions/test_flows_action_cards.py` | done |
| T-0292 card lab "Try it" on faction components | builder | - | `frontend/src/domains/setup/FactionSummary.tsx`, `frontend/src/domains/setup/FactionSummary.test.tsx`, `frontend/src/domains/library/ComponentsLibrary.tsx`, `frontend/src/domains/library/ComponentsLibrary.test.tsx` | done |
| T-0291 PROGRESS.md under 40 KB (oldest blocks to the archive) | scribe | - | `docs/PROGRESS.md`, `docs/archive/PROGRESS_ARCHIWUM.md` | done |
| T-0290 rules summaries state the 2026-12-09 commodity cap decision | scribe | - | `docs/rules/R51.md`, `docs/rules/R46.md`, `docs/rules/R59.md`, `docs/rules/R02.md` | done |
| T-0289 no "speaker advancing the phase" wait / tutorial line after auto advance | builder | after T-0257/T-0285 (CPU) | `src/core/actor.py`, `tests/test_wait_reasons.py`, `frontend/src/domains/tutorial/coachHint.ts`, `frontend/src/domains/tutorial/coachHint.test.ts` | done |
| T-0288 Sling Relay grant paid with commodities as TG can always be finished (fuzz seed 16 stall) | builder | after T-0257/T-0285 (CPU) | `src/engine/legal.py`, `src/engine/legal_tactical.py`, `src/core/hooks/technologies_actions.py`, `src/core/hooks/technologies_pax.py`, `tests/engine/test_legal_windows.py`, `tests/rulings_general/test_rulings_economy.py` | done |
| T-0287 stdout reconfigure clean for mypy + Pylance | builder | - | `src/audit/text_vs_code.py`, `tests/rulings.py`, `scripts/kiro_memories.py` | done |
| T-0286 reviewer gets an open shell (runs QA itself) | orchestrator | - | `.opencode/agents/reviewer.md` (applied by the user) | done |
| T-0285 overnight text-vs-code review (DeepSeek, suspects only) | orchestrator | T-0284 | `+docs/audit/text_vs_code/**` | done |
| T-0284 text-vs-code review packets | builder | T-0279 | `+src/audit/text_vs_code.py`, `+tests/test_text_vs_code.py` | done |
| T-0283 bug report -> load + regression fixture | builder | T-0281 (`load_state_file`) | `src/api/bug_reports.py`, `src/api/routers/bug_report.py`, `+scripts/bug_case.py`, `+tests/bug_cases/**`, `+tests/fixtures/bug_cases/**`, `+bug_reports/README.md`, `+tests/test_bug_report_cases.py` | done |
| T-0282 card lab "Try it" button in the Components library | builder | T-0281 | `frontend/src/domains/library/**` | done |
| T-0281 card lab backend (lab saves from flow scenarios, `/lab` routes) | builder | T-0279 | `tests/factions/flow_harness.py`, `+tests/lab_build.py`, `+src/api/routers/lab.py`, `src/api/context.py`, `src/api/app.py`, `src/api/__main__.py`, `+tests/test_lab.py` | done |
| T-0280 PAX: last 3 "broken" components reach the player | builder | T-0279 | `tests/factions/test_flows_{xxcha,muaat,naalu}.py`, `src/audit/compliance_sweep.py`, the 3 components' hook files | done |
| T-0276 automatic phase advance with a notice | builder | T-0279 | `src/core/phase_flow.py`, `src/core/turn_flow.py`, `src/core/status_phase.py`, `src/core/agenda_phase.py`, `src/engine/legal.py`, `docs/rules/R31.md`, `frontend/src/domains/game-shell/components/TurnControls/**` | done |
| T-0273 commodity cap on every value drop | builder | T-0279 | `src/core/economy.py`, `src/core/hooks/agendas_pax.py`, `src/core/activity.py` (append), `tests/test_economy.py` | done |
| T-0279 cleanup, per-ticket commits of the audit fix batch, one QA + corpus gate | orchestrator | - | git only; no code | done |

## Finished road rows (full text before shortening)

| # | Builder / scribe lane | Designer lane (one at a time, user reviews each) |
|---|---|---|
| **DS-0** | **FIRST (user priority 2026-12-17, freeze exception): Discordant Stars factions in the Faction Codex, display only, PAX only, Blue Reverie DS reworks; lore for every faction component.** T-0676 DS Codex mirror -> T-0677 Codex UI (must finish BEFORE T-0672 starts: both touch `pages/**`, `domains/setup/**`) -> T-0678 official faction-component lore (same rule) -> T-0679 -> T-0680 -> T-0681 -> T-0682 DS lore (Muse Ember 1.1 + humanizer; `entities/lore/**` only, can run beside the designer lane) | designer lane continues T-0671; T-0672 waits for T-0677 + T-0678 |
| **LORE-1** | **CLOSED (user 2026-12-19).** The user finished the hand merge (`7091eadd`): official-game lore = the older entries (LORE-1 rewrites T-0691..T-0693 rejected), DS lore = the rewrites (kept). T-0694, T-0695 cancelled (done, not executed). Freeze lifted, but `cardLore.ts` and `paxLore.ts` stay user-curated: no ticket edits them without the user asking. Follow-ups: T-0722 (relics test), T-0723 (style guide verdict), T-0724 (DS narrator closers, user checkpoint). History below. **Was: PAUSED after T-0693 (user 2026-12-18: "wstrzymajmy na razie lore po tym tickecie"); T-0694 and T-0695 wait for the user. FROZEN: the user is choosing old vs new entries by hand in VS Code - the working copy of `cardLore.ts`, `dsCardLore.ts`, `paxLore.ts` holds their in-progress mix (old = `aee3fa56^`, new = HEAD); never stage, restore or edit these three files until the user says it is done; `src/entities/lookup/relics.test.ts:66` fails meanwhile (expected).** **RUNS IN PARALLEL with steps 10-11 (user 2026-12-18: "lore niech też sobie leci, bo może równolegle"): T-0690 finish -> T-0692 -> T-0693 -> T-0694 -> T-0695. Lore is text work; only light lore vitest while T-0574 / T-0257 run, and no write to `frontend/src/**` while `npm run e2e:windows` runs (its Vite :5273 serves live `src/`; an HMR reload would spoil shots) - stage edits, save after the e2e run.** (user request 2026-12-17, freeze exception): card lore in the official voice.** Writers on Opus (`claude-agent/opus#medium`, guide `#high`) + `humanizer`; reviewer = Opus in a fresh session with a blind test against official entries (user decision 2026-12-17, procedure in T-0688); no quotas or word metrics (T-0684 lesson). T-0686 provenance script -> T-0687 `docs/LORE_STYLE.md` -> T-0688 DS leaders -> **STOP: user checkpoint** (10 entries shown to the user; their notes into the guide) -> two lanes in parallel (disjoint files): **DS lane** T-0689 -> T-0690 (`dsCardLore.ts`, rewrite from scratch) ; **cardLore lane** T-0691 PAX -> T-0692 -> T-0693 -> T-0694 (`cardLore.ts` ours-only review + rewrite) -> T-0695 systems/planets + `SUMMARY.md` (after both lanes) | designer lane unaffected (lore files only) |
| 0 | - | T-0643 boot opening (in review: finish + commit) |
| 1 | T-0637 UI decisions (scribe) + T-0644 empty-step windows (pytest) | T-0609 lobby look |
| 2 | T-0634 turn panel size + T-0588 hand Planets tab | T-0608 main menu look |
| 3 | T-0638 e2e click budget (only between designer shot runs) | T-0632 in-game UI review (orchestrator shots) |
| 4 | T-0639 no click without a decision | T-0633 designer's in-game style spec |
| 5 | T-0640 invasion in the action panel | T-0568 Galactic Council layout |
| 6 | T-0641 production in the action panel | T-0631 public SceneShell -> T-0567 battle window |
| 7 | T-0589 pay with planets from the hand | T-0570 status phase -> T-0635 top bar |
| 8 | T-0569 waiting pill (re-check, may close) | T-0642 action panel look (after T-0641) |
| 9 | - | superseded 2026-12-17 by the surface passes in 9b (T-0636, T-0571, T-0586 -> T-0673); T-0618 briefing look stays, after T-0673 |
| 9a | **PAX 1.1 block** (Black Spectrum Beta 0.1, user decision 2026-12-16 - freeze exception: it runs BEFORE the whole-game tests 10-12 so they test 1.1): T-0646 version -> T-0647 numbers/wording -> T-0648 rules (P1-P24 answered 2026-12-16) -> T-0649 -> T-0650 -> T-0651 -> T-0652 -> T-0653 -> T-0654 -> T-0655 -> T-0656 docs | designer lane unaffected (only T-0646 touches one frontend constant) |
| 9b | **UI regression block** (user report 2026-12-16, freeze exception: regressions of built UI + a stuck invasion): T-0660 (pytest lane, parallel) ; T-0664 scribe first ; frontend builders in order: T-0661 -> T-0662 -> T-0665 (invasion is a scene again - user priority 2026-12-17) -> T-0670 (one gold #fca22b, Slider + Ambroise, one size ladder, token guard) -> T-0668 (audit checks) | **Surface passes (user decision 2026-12-17: one large designer ticket per surface, no micro-tickets):** T-0671 scenes (after T-0665, T-0670; absorbs T-0663, T-0666) -> T-0672 front of house + DS primitives (after T-0670, T-0668; absorbs T-0669) -> T-0673 in-game HUD (after T-0672; absorbs T-0636, T-0571, T-0586, T-0667; zone checkpoints may commit separately) -> T-0618 |
| **9c** | **UI SCALE block (user 2026-12-18, freeze exception: "zróbmy przed blokadą" - before step 10, so the re-sweep shoots the scaled UI at 2560x1440):** T-0702 scribe (parallel) ; T-0703 UI scale + Settings slider -> T-0704 sweep 2560 viewport (disjoint files, may run beside T-0703) | T-0705 look at 2560 (after T-0703; user reviews) |
| **10a** | **T-0574 FIX BLOCK (user 2026-12-18: "tak" + every finding incl. lows and the 7 PAX stalls; the re-sweep only measures, so fixes come first and run 3 verifies once).** Backend lane (serial, `src/core`): T-0717 scribe (R30/R51/R53, user decisions 2026-12-18) ; T-0715 triggers queue (parallel with T-0717) -> T-0716 primary waits for payment window -> T-0718 phase gate + Crisis Pact Warfare (after T-0717, T-0716). Frontend builder lane (serial, one e2e at a time): T-0708 hand-dock clear -> T-0707 decision window -> T-0719 trading table -> T-0709 sheets -> T-0720 fit board -> T-0714 scale-aware breakpoints (waits for T-0711; it edits every CSS file, so no designer runs beside it). Each fix verifies its own keys with a narrowed `AUDIT_ONLY` sweep, never two e2e runs at once. | T-0710 scenes (after T-0708) -> T-0711 decision windows (after T-0708) -> T-0712 fan/HUD (after T-0714) -> T-0713 Council/Trade. Then **T-0721 run 3** (orchestrator, after all of 10a). |

## Queue text archived 2026-12-23 (clean-up, user decision)

Old order lists, road, backlog, model swaps and block notes exactly as they stood. Nothing here is a current instruction.

### Road to the base (user decision 2026-12-16) - READ FIRST

User: "do everything that is already ticketed, except the trailer and the animations; do not start new things,
record them; I want a base to build on." This list is the execution order; it overrides older block notes where
they differ. Rows of the table below stay the source of truth for `Owns (files)`.

**Freeze rule - LIFTED (user decision 2026-12-19).** The user lifted the freeze: review findings, NITs and
follow-ups may become tickets directly (director decides the order). The order below still stands for the base;
`## Backlog` stays the parking place for ideas the director has not ticketed yet.

**Designer authority (user decision 2026-12-17).** The designer owns the look of the whole frontend: any CSS,
presentational markup, DS primitive, icon, motion or layout in `frontend/src`, and may fix visual defects outside
its ticket (listed in `## Result`). Limits: no behaviour / flow / request logic, no backend, the z-index order stays
as decided, and files another running ticket owns are off limits. `Owns (files)` of designer rows is a minimum.

**Excluded (parked):** T-0148..T-0152 animations; T-0250, T-0264, T-0278 trailer.
**Blocked on the user:** T-0619, T-0620 (the user writes the briefings from `docs/briefing/drafts/`).

Order (two lanes run in parallel; disjoint files per the table):

| # | Builder / scribe lane | Designer lane (one at a time, user reviews each) |
|---|---|---|
| **DS-0** | **done** - Discordant Stars factions in the Faction Codex (T-0676..T-0682), display only, PAX only; lore for every faction component. Details: QUEUE_HISTORY.md. | - |
| **LORE-1** | **CLOSED (user 2026-12-19).** Official-game lore = the older entries, DS lore = the rewrites (`7091eadd`). `cardLore.ts` and `paxLore.ts` stay user-curated: no ticket edits them without the user asking. Follow-up: T-0724. Details: QUEUE_HISTORY.md. | - |
| 0 | done; details: QUEUE_HISTORY.md | - |
| 1 | done; details: QUEUE_HISTORY.md | - |
| 2 | done; details: QUEUE_HISTORY.md | - |
| 3 | done; details: QUEUE_HISTORY.md | - |
| 4 | done; details: QUEUE_HISTORY.md | - |
| 5 | done; details: QUEUE_HISTORY.md | - |
| 6 | done; details: QUEUE_HISTORY.md | - |
| 7 | done; details: QUEUE_HISTORY.md | - |
| 8 | done; details: QUEUE_HISTORY.md | - |
| 9 | superseded by the 9b surface passes; details: QUEUE_HISTORY.md | - |
| 9a | PAX 1.1 block - done; details: QUEUE_HISTORY.md | - |
| 9b | UI regression block - done; details: QUEUE_HISTORY.md | - |
| 9c | UI scale block - done; details: QUEUE_HISTORY.md | - |
| 10 | T-0574 window sweep - retired from the gate (user decision 2026-12-19); row E comes from the geometric slot test (T-0741) and visual approval run (T-0748), see T-0749 | - |
| **10a** | **T-0574 FIX BLOCK - done** (T-0707..T-0720). Details: QUEUE_HISTORY.md. | Then **T-0721 run 3** (orchestrator, after all of 10a). |
| 11 | T-0257 night audit, gate row D refreshed; its failures become bug tickets and are fixed; gate row A leak - RESOLVED (director 2026-12-19: `find_leaks` minus `ALLOWED` = 0 at `7091eadd`, the "silence" key is gone after the user's lore merge; nothing to fix, the next `gate --write` shows it) | - |
| 12 | Human playtest of one full game (gate row F) by the user; blockers fixed | - |
| 13 | T-0248 online beta - split into T-0831..T-0844 (`docs/plans/online-beta.md`); may run now beside steps 11-12, see Block 98 notes | T-0838, T-0843 |

Base is reached when steps 0-12 are done and `docs/audit/GATE.md` rows A-E are green. **v1 = official content only
(user decision 2026-12-19):** since T-0742 only the official column decides a row; PAX 1.1 is v1.1, the PAX column
and its findings stay informational. Step 10 (window sweep) is retired: row E comes from T-0741 + T-0748 (T-0749).

### Backlog (not scheduled until the base is reached)

One line per idea: date - what - who asked. Promoted to a ticket only after the base.

- 2026-12-22 - **Before the server goes online (T-0842):** in network mode the server must not list or serve
  `assets/extra/sfx/ui_candidates/` (`/static` mount in `app.py`, `ui_candidates` in `/audio/manifest`): it holds
  Sonniss audio that may not be distributed as files (T-0870 review).
- 2026-12-22 - **Before the server goes online (T-0842):** login / register limit per source address (T-0832 limits only
  per nick, so many different nicks from one address are unlimited) - T-0832 reviews, director to ticket.
- 2026-12-23 - **Before the server goes online (T-0842):** `POST /game/new` has no guard for a game in progress (host only), so
  a second request replaces the running game of that table; T-0837 only hides the button - T-0837 Attempt 3, director to ticket.
- 2026-12-23 - **Before the server goes online (T-0842):** the server accepts a seat token of account A sent with the login cookie of
  account B; the browser avoids it since T-0836, only a server check closes it - T-0836 reviews, director to ticket.
- 2026-12-23 - **Before the online beta (blocks T-0844):** at a public table the host account holds two seats, an unnamed seat 1 as
  host and seat 2 as a member, so a real game starts with an empty human seat (backend) - T-0837 Attempt 5, director to ticket.
- 2026-12-23 - A spectator's "Leave" at a public table opens the LAN lobby list instead of `/lobby` - T-0837 Attempt 5, director to ticket.
- 2026-12-23 - **Ticketed as T-0873.** Bug, also on `main` (user): in a payment the planet Ragh is drawn as the promissory note Ragh's Call. Same id `ragh`;
  `describeOption` (`frontend/src/domains/offers/DecisionPickers.tsx`) guesses a component from the bare value and accepts it when the
  label equals the id, although the option is a planet (`meta.planet`). Only the look is wrong, the planet is what gets exhausted, no
  hidden data. Same clash in active sources: planet Emelpar / relic Scepter of Emelpar.
- 2026-12-23 - **Ticketed as T-0874.** Bug, also on `main` (user): after an expedition the Expedition button stays active and its window still lets the
  player pick a slice and a payment. The server refuses a second one (`expedition_block_reason`, R50.1; checked in the user's running
  game: `canPerform: false`), but `TurnControls/{expeditionButton,useTurnActions}.ts` do not know `performed_by`, and
  `ExpeditionModal.tsx` disables only the last button.
- 2026-12-23 - **Ticketed as T-0873.** Bug, also on `main`: a card whose window passed with the last step (e.g. Blitz during Build; `hold_seq` from
  `src/core/hold_rewind.py:174`, RULES 53.7) is offered in the Decisions column as "Window open now", and Play there answers 422,
  because `frontend/src/domains/offers/AbilityPrompts.tsx:353` opens the form without `seq`; from the hand it works. Decide: pass
  `seq` and say that the window has just passed, or offer such cards in the hand only - T-0867 Round 3, director to ticket.
- 2026-12-23 - Offers in the Decisions column follow the server's order, so a required one can wait behind optional ones
  ("+3 more"); should required ones come first? - T-0867 Round 2, director to decide with the user.
- 2026-12-19 - "Start from a situation" dev menu (space combat vs faction X, agenda Y, card Z in hand) built on
  God-Mode, to test rare cards in 30 s - director proposal, after the first full game.
- 2026-12-19 - Player conveniences to verify then ticket: "your turn" notification (sound / tab title) in network
  games, bot takes a disconnected seat and gives it back, hotkeys (end turn, pass, hand), "why can't I play this"
  reason on a greyed card, one-click "resume last game" - director proposal, after the first full game.
- 2026-12-17 - Discordant Stars factions playable in PAX (rules + hooks for the 34 factions, with the Blue Reverie DS
  reworks; DS action cards and relics decided then); the Codex block DS-0 only displays them - user.

Cleared 2026-12-19 (director, verified by explore runs): engine suite red, `/relic/use` unmapped, `systems.ts`
mirror, `phase_next` fuzz gap and `VariantStageOneCard` were already fixed (T-0698..T-0701, T-0672); the rest is
ticketed as T-0761..T-0767.

### Order lists and models

**Next block (user with the director, 2026-12-23, evening; decisions 72-94 in `docs/plans/ui-refactor.md`).** The pause after T-0867 ends when the
user tells the orchestrator to start. Order:
0. Builder: T-0879 first, it breaks the user's current game.
   T-0874 may run beside it.
1. Builder: after T-0879 is committed, T-0875 and T-0881 (disjoint, may run together; T-0881 also needs T-0874), then T-0876 alone in `frontend/src` (it touches nearly every folder).
2. Designer, after T-0876 is committed and `main` is merged into `ui-refactor`: T-0877, then T-0866, T-0878, T-0880, T-0882, T-0838. The user judges each in the
   running game before tests and reviews. No other frontend ticket runs beside a designer ticket on the same files.
3. T-0840 (builder) after T-0876, both edit `describeActivity.tsx`; then T-0841, T-0843, T-0844 as before. T-0841 and T-0838 both edit `LobbyPage.tsx`: one after the other.
T-0875, T-0879 and T-0881 need a backend restart. The order list below is history.
**Models for this whole block (confirmed by the user 2026-12-23):** builder `claude-agent/opus#medium` (Opus 5.6), both reviews
`opencode-go/muse-ember-1.1#high`, designer `claude-agent/opus#high`. Pass `model` in every call: the defaults in `.opencode/agents/` still name other models.

**Order now (user with the director, 2026-12-23):**
1. Commit the director's docs on `main` (this file, `docs/plans/ui-refactor.md`, `docs/handoff/ACTIVE.md`, T-0836, T-0854, T-0872) apart from
   the uncommitted T-0836 code.
2. Two lanes at once. Designer: T-0867 round 2 (steps 5 and 6) in `..\pax-game-screen-proto`; read the ticket copy **there**, the one on
   `main` has no round 2. Builder on `main`: T-0836 (built by Opus) and T-0872 (disjoint files).
3. When T-0872 is committed, merge `main` into `ui-refactor` before the last shots, so the user judges the screen with the repaired help
   bubbles. The worktree is uncommitted: no reset, clean, stash or branch switch; if the merge would touch a changed file, stop.
4. The user judges T-0867 again. After the yes: its step 7, full QA, reviews, commit, merge; then T-0866, then a pause in UI work.
5. Builder lane after T-0836: T-0837, T-0839, T-0842, T-0840, T-0841; then T-0838, T-0843 (designer) and T-0844.

The start list below is history: steps 1-4 up to T-0869 are done.

**UI refactor start (director 2026-12-22), in this order:**
1. Close T-0863.
2. Commit the director's changes separately from it: `BottomHandDock.module.css`, `BottomHandDock.test.tsx`,
   `HandCard.test.tsx` (whole card backs restored; tsc, eslint and vitest were green), then `docs/plans/ref/`,
   `docs/plans/{ui-refactor,trades-rework}.md`, `docs/UI_DECISIONS.md`, `docs/tickets/` and `.opencode/agents/`.
3. In `..\pax-game-screen-proto` create branch `ui-refactor` from `main` (keep `prototype/game-screen`).
4. T-0869 (art direction, branch `prototype/art-direction`) in that worktree, T-0864 on `main`. Stop the UI lane until the
   user has picked a style; then T-0867 on `ui-refactor`. Older open rows (online beta T-0832..T-0844, T-0830) keep their
   order and may use the builder lane on `main` when their files are free.

**Swap (user decision 2026-12-23, replaces the paragraph below for every ticket dispatched from now on, T-0840 included):**
builder tickets are built by `claude-agent/opus#medium`; both reviews (`reviewer`, `ponytail-reviewer`) run on
`opencode-go/muse-ember-1.1#high`; designer tickets stay on `claude-agent/opus#high` and get the same Muse reviews, T-0867 first.
T-0839 and T-0842: Muse Ember's unfinished drafts were handed to Opus on 2026-12-23, Muse reviews them too. Muse may meet its own lines there,
so the orchestrator reads both diffs in full.
Trial of Muse as a reviewer: the orchestrator reads the risky hunks of each diff before opening the Muse verdict, then writes into the
ticket's `## Result` what Muse missed and what it reported wrongly. A missed real defect is reported to the user.

**Builder models (user decision 2026-12-22):** T-0864, T-0834 and T-0840 (turn engine, several tables, seat takeover) are
built by `opencode-go/deepseek-v4.1-flash#high` and reviewed by `opencode-go/muse-ember-1.1#high` (both reviews), so no
model reviews its own code. T-0836 is finished by `claude-agent/opus#high` with DeepSeek reviews (user decision 2026-12-23).
Every other builder ticket stays on Muse Ember with DeepSeek reviews.

### Block notes

Block 98 notes (director, 2026-12-21) - online beta (`docs/plans/online-beta.md`, T-0248 split):
- User decisions 2026-12-21 (Polish grilling): beta date dropped (after the user's playtest); 0 zł on the user's
  PC behind Tailscale Funnel (domain later); own accounts with admin-only invite links, no Supabase; any account
  creates tables (public / private), several tables at once (D1 = A, measured 4-5 tickets, no router changes);
  2-min disconnect -> bot covers, back at once; history "bot (for <nick>)"; local exe / `start.cmd` play stays
  login-free; landing page static on Cloudflare Pages.
- Order: T-0829 -> T-0830 first (gate row D). Then lanes (disjoint files):
  T-0831 -> T-0832 -> T-0834 -> T-0835 -> T-0836 -> T-0837 -> T-0839 -> T-0838 (designer) | T-0833 (parallel with
  T-0831 / T-0832, before T-0834). T-0840 after T-0834 + T-0835 + T-0821 + T-0823 and the user's answer on the
  covered-seat count. T-0841 after T-0840 + T-0837. T-0842 after T-0837 (the user runs the wizard). T-0843 after
  T-0842. T-0844 last.
- Overlaps with open tickets: T-0821 / T-0823 own `src/core/activity.py` / the Activity renderer (T-0840 waits);
  T-0833 runs the full suite - never alongside T-0830's arena run.

Block 97 notes (director, 2026-12-20) - ponytail repo audit, findings 1-6:
- User decision 2026-12-20 (Polish): "przygotuj od 1 do 6". Source: the director's whole-repo ponytail audit
  (bot runner measured on `saves/game-20261219-203317.db`: ~343 ms of event loop per idle tick with 4 bots).
- Lanes (disjoint files): T-0813 -> T-0814 | T-0815 -> T-0816 | T-0817 | T-0818 (after T-0748). All targeted
  pytest / vitest only. T-0813 / T-0814 go before the T-0257 night run (the night run plays bots).
- Not ticketed: knip's ~440 unused frontend exports (finding 7, nice to have).

Block 96 notes (director, 2026-12-20) - everything ticketed runs BEFORE one single night run:
- User decision 2026-12-20 (Polish): "nie chcę robić 2 nocnych przebiegów" - every open ticket below runs before
  T-0257, nothing is parked for later. (An earlier same-day "park the UI" note is withdrawn.)
- UI lane, **no screenshots anywhere, one pass each, no iterating on 1-3 px**, the user reviews in the game:
  T-0775 (2 nits + commit, first) -> T-0783, T-0784 -> T-0785, T-0786, T-0760 (one designer at a time; T-0760's
  geometric e2e never with another e2e). **T-0748 runs LAST in the UI lane** (its baselines are shot once on the final
  look; the user OKs one contact sheet - the only screenshots left). Until then its uncommitted code stays in the tree:
  never stage it with another ticket.
- T-0749: row E = T-0741 + T-0748 summaries (original scope kept); code + tests any time, `gate --write` after T-0748.
- Combat lane: T-0800 -> T-0801 -> T-0811 (Proxima dead marker, rulings 2026-12-20) -> T-0812 (opener/parser merge,
  user: before the night so the night tests it; characterization tests first).
- New: T-0810 (Activity action contract guard, `docs/plans/hotspot-audit.md` follow-up), after T-0768 + T-0769.
- T-0787 rewritten (user 2026-12-20): NOT graphics out of git / no history rewrite; it deletes old test screenshots
  (images only) from the local `fuzz_reports/` (~23 GB). Any time no e2e / fuzz run is active; best right before the
  night run.
- T-0767 rewritten (user 2026-12-20): in-game lore of `ed1`/`ed2` already works; the Codex tile drops the lore of
  later copies - it now shows every copy's official text. No text to choose.
- T-0257 night run waits for ALL of the above committed.

Block 95 notes (director, 2026-12-19) - hot-spot audit of existing code (`docs/plans/hotspot-audit.md`):
- User decision 2026-12-19 (Polish): audit the most-changed modules with `ponytail-audit`, 4 per wave, fixes land
  BEFORE the T-0257 night run so the bots exercise the fixed code. Wave 0 -> T-0768..T-0774; agenda rules
  questions went through `rulings` + user decisions (2026-12-19: PI is only "additional votes", never the sole
  source; Veto on an empty deck follows the literal card order, the vetoed card may come back) -> T-0780..T-0782
  (T-0775 is taken by a parallel session's designer ticket). Wave 1 (`battle`, `production`, `reaction_pause`,
  `objective_progress`): 11 Must findings, all re-read by the director -> T-0800..T-0809 (ids from T-0800 to stay
  clear of the parallel session's T-078x designer tickets). The stop rule did not fire; wave 2 follows the night run.
- Lanes (disjoint files): T-0768 | T-0769 | T-0770 -> T-0771 -> T-0780 -> T-0781 -> T-0782 | T-0772 | T-0773 |
  T-0774 | T-0800 -> T-0801 | T-0802 | T-0803 -> T-0804 -> T-0805 | T-0806 | T-0807 -> T-0808 | T-0809.
  All are targeted pytest / vitest only; none runs with an e2e or night run. Priority inside the block: T-0800,
  T-0801, T-0806 (stall / lost-window area of gate row D) first; T-0774 is optional (no bug, guard tests only).
- Deferred to after the night run (not ticketed): the four near-copy hit-assignment window openers in `battle.py`
  (`:628-652, 1919-1949, 2943-2969, 3194-3223`) and the duplicated hit-target parser (`:382-396` vs `:494-507`) -
  a risky refactor in the stall area; the Proxima Targeting VI `bombardment` flag question (`battle.py:330-331`
  vs `objective_events.py:621-626`, needs a rules check).

Block 94 notes (director, 2026-12-19) - follow-ups, freeze lifted:
- User decisions 2026-12-19 (Polish): freeze rule lifted; every open follow-up of the 2026-12-19 block is
  ticketed (T-0752..T-0760); T-0726 closes without the second (`explore=0.3`) run.
- Order: first close T-0726, T-0750, T-0741 (uncommitted, see `docs/handoff/ACTIVE.md`); T-0752 scribe any time.
  T-0759 before the T-0737 real full run. T-0756 -> T-0754. T-0750 -> T-0755. T-0741 -> T-0760 (e2e lane, one at
  a time with T-0748). T-0753, T-0757, T-0758 any time (disjoint).
- T-0731 NIT "phase_next known gap" is already closed (`tests/engine/fuzz.py:155-157`,
  `tests/engine/test_fuzz_probes.py:101-105`); no ticket.
- T-0740 NIT "720 px minimum unreachable at 1280x720 + Activity" is accepted as the T-0741 edge-clamp exception;
  no ticket unless the user wants the layout changed.

Block 90 notes (director, 2026-12-19; live steps 10-11):
- T-0721 window sweep run 3 never runs with T-0257 or another pytest/e2e run; no write to `frontend/src/**`
  while `npm run e2e:windows` runs.
- T-0257 night audit runs after T-0721.
- Greedy as app tester (user decision 2026-12-19, overrides the freeze for T-0727/T-0728): "the bot should test
  the app - hangs, errors - and play everything; it does not need to be balanced". Order T-0727 -> T-0728 ->
  T-0726 Step 2. When T-0257 runs its greedy games after these are committed, it uses an
  `explorer=greedy:explore=0.3` contestant (the orchestrator records the exact command in T-0257's Result).

Block 91 notes (director, 2026-12-19) - full bot test:
- User decision 2026-12-19 (Polish): "mi zaleĹĽy gĹ‚Ăłwnie na porzÄ…dnym sprawdzeniu ale nie chcÄ™ robiÄ‡ bezsensownych
  przejĹ›Ä‡, bo one trwajÄ… bardzo dĹ‚ugo, dĹ‚uĹĽej niĹĽ mĂłwisz ... chcÄ™ ĹĽeby ten peĹ‚ny test botĂłw miaĹ‚ wszystkie
  mechanizmy". Overrides the freeze for T-0729..T-0737. The user also counts this as approval of the Schemathesis
  dev dependency (T-0735); if they withdraw it, T-0735 goes `blocked`.
- Lanes (disjoint files): fuzz lane T-0729 -> T-0730 -> T-0731; greedy lane T-0727 rework -> T-0728 -> T-0732;
  both join at T-0733. T-0734 and T-0735 any time. T-0736 alone on the CPU (e2e). T-0737 last.
- Smoke runs inside these tickets are short by design (1-2 rounds). No long run until T-0737 is done.
- T-0257 (night audit) is re-planned to run `scripts/full_bot_test.py` after T-0737 instead of its
  phases 1-4; the orchestrator records the command and per-phase caps in T-0257's Result.
- Not ticketed on purpose: Hypothesis state machine and a delta-debugging minimizer (fuzz bundles already give
  one-step reproducers); revisit if multi-step findings (state drift) appear.

Block 92 notes (director, 2026-12-19) - window slots:
- User decision 2026-12-19 (Polish): fixed default window places, the player drags them afterwards, one "reset window
  positions" button; stop re-checking the layout by screenshots. Overrides the freeze for T-0738..T-0741. The slot
  remembers the drag (all decision windows share the `decision` slot).
- Two decision windows at once: unchanged - the existing floating stack shows only the newest, older ones wait as
  pills (`AppModal.tsx:73-120`). The user did not ask to change it.
- Order: T-0738 -> T-0739 -> T-0740 (designer, user reviews) -> T-0741. Frontend lane only; disjoint from the bot
  lanes (T-0729..T-0737), but T-0741's e2e never runs with T-0736 or T-0257.
- User decision 2026-12-19 (orchestrator session): T-0741's geometric test replaces the screenshot sweep in gate
  row E. Director: write the gate follow-up (`src/audit/gate.py` row E, `gate_manual.json`, GATE.md) after T-0741.

Block 93 notes (director, 2026-12-19) - release scope and self-testing:
- User decisions 2026-12-19 (Polish): (1) v1 ships official content only, PAX 1.1 is v1.1 and an optional DLC
  switch, plus "nobody sees the PAX bar in the menu, show that it can be enabled, and it must not uncheck itself";
  (2) ticket the director's testing ideas 1-4 (live invariants, auto reports, report -> test, visual approval);
  ideas 5 and the conveniences wait in the Backlog until after the first full game; (3) the geometric test and the
  approved baselines replace the screenshot sweep in gate row E. Overrides the freeze for T-0742..T-0749.
- Priority: T-0742 and T-0745 first (they turn every game into a test before the user's playtest, step 12);
  T-0743 -> T-0744; T-0746 after T-0738; T-0747 after T-0745; T-0748 then T-0749 last.
- T-0257 night audit scope: official content first (PAX runs are informational for v1).
- File overlaps: T-0742 and T-0749 both edit `gate.py` (T-0749 after T-0742); T-0742/T-0749 edit `QUEUE.md` and
  `AGENTS.md` - one at a time, and not while another session edits `QUEUE.md`.

### Parked (user decision 2026-12-11)

Not part of the "tested, cards match their text, playable" goal. Do NOT pick these up until the user un-parks them;
their ticket status stays as it is (`open` / `review`) so no history is lost.

| Ticket | Why parked |
|---|---|
| T-0148, T-0149, T-0150, T-0151, T-0152 animations | polish, after the release gate is green |
| T-0250, T-0264, T-0278 trailer | trailer stopped by the user 2026-12-10 |
| T-0248 online beta (Cloudflare Tunnel, Supabase) | after the release gate is green |

Not parked: T-0087 (player-facing error messages) - runs before the user's manual playtest (gate row F).

re the user's manual playtest (gate row F).

## Finished block notes and session notes

**Block 9c UI scale (director 2026-12-18, user: before step 10):** T-0702 (scribe) and T-0704 (e2e/script files)
run now beside T-0703 (builder, `frontend/src` scale + helpers). T-0705 (designer, 2560x1440 first) after T-0703.
T-0574 may regenerate its saves meanwhile, but `npm run e2e:windows` starts only after T-0703/T-0704/T-0705 are
committed. Lore lane unaffected (`entities/lore/**` only; no save into `frontend/src/**` during an e2e run).

Plan without the designer (director 2026-12-17; Astra limit not back, user: "do what does not need it"):
- Now, two lanes, disjoint files: **engine** T-0699 -> T-0700 -> T-0701 (one pytest-on-tests/engine run at a
  time); **data** T-0698.
- **Lore lane runs beside T-0574 and T-0257 to the end (user 2026-12-18):** T-0690 finish -> T-0692 -> T-0693 ->
  T-0694 -> T-0695, one lore writer at a time on `cardLore.ts`. Constraint: no save into `frontend/src/**` during
  `npm run e2e:windows` (live Vite on :5273); lore vitest only, never a full frontend suite, while a sweep/night run
  holds the CPU.
- **Lore UNPARKED (user 2026-12-17 evening: "puść też tych od loru"):** T-0696 -> T-0697 -> USER CHECKPOINT run beside
  T-0574 (lore is text work; only light vitest on `src/entities/lore` during the sweep).
- (superseded) **Lore parked (user 2026-12-17: "lore after the tests"):** block LORE-1 (T-0696 -> T-0697 -> USER CHECKPOINT ->
  T-0689/T-0691 lanes) resumes only after T-0574 and T-0257 are done. Exception: the gate row A leak
  (`cardLore.ts` "silence") stays a step-11 bug fix.
- Waiting for the designer: T-0618 (briefing look); T-0574 waits for T-0618 (user 2026-12-17: sweep once, on final
  code); T-0257 after T-0574 and the engine lane (clean fuzz).
- Backlog unchanged otherwise.

Block 89 notes (director, 2026-12-16; user: "do not do work twice; the activation panel must flow through the steps
without redundancy, invasion with units too; pleasant, pretty, readable UI - can we guarantee it?"):
- User decisions 2026-12-16: (1) **one action panel that changes** - movement, space cannon, invasion and production
  live in one window at a fixed anchor; only space/ground combat opens the battle scene and returns to the panel;
  (2) steps with nothing to decide are skipped automatically (trail marks them, feed has one line, reaction windows
  still open); (3) a click budget e2e test (T-0638) guards fluidity - the panel may not move between steps, extra
  clicks fail the test; Opus checks the per-step shots.
- Rulings check (2026-12-16): auto-skip loses no window that works today; movement is one simultaneous move (no
  second decision after Fly; only the `SHIPS_MOVED/AFTER` pause holds the step). Two pre-existing gaps ticketed as
  T-0644 (Emergency Repairs with no shooter, `INVASION/START` when nothing can land); R40/R19/R54 fixed there first.
- Merged to avoid double work (closed as superseded, not executed): T-0572 + T-0590 -> T-0636 (one bottom-zone
  pass); T-0587 -> T-0586 (rail + log look together); T-0566 -> T-0640 + T-0642 (invasion leaves fullscreen);
  T-0582 -> T-0642. T-0631 now runs before the battle (technology only). T-0569 re-checks after T-0641 and may close.
- Explore facts behind T-0639..T-0641 (2026-12-16): extra clicks today - movement "Fly" then "Next step"; "Close
  battle" then "Next step"; invasion "Land N units" then "Continue to Space Cannon Defense" then "Continue to ground
  combat" then "Finish invasion"; two invasion UIs (step-box simple path vs fullscreen window with its own phase row);
  production "Finish production" + "Finish action" next to the step box "End action now"; the step name shown in the
  trail, the step box and each fullscreen header.
- Order. Now, in parallel (disjoint files): T-0637 (scribe), T-0644 (pytest lane), T-0634 and T-0588 (frontend
  builders), T-0638 (e2e - only between designer tickets, same ports). Builder chain: T-0639 -> T-0640 -> T-0641 ->
  T-0589 (after T-0588) -> T-0569 (re-check).
  Designer lane (one at a time): T-0607 (in progress) -> T-0609 -> T-0608 -> T-0633 -> T-0568 -> T-0631 -> T-0567 ->
  T-0570 -> T-0635 -> T-0642 (after T-0641) -> T-0636 (after T-0634, T-0588, T-0589) -> T-0571 -> T-0586 -> T-0618.
  If the designer reaches T-0642 before T-0641 is done (or T-0636 before T-0589), T-0586 may go first (its
  dependencies are met); T-0642 always comes before T-0636, and T-0571 always after T-0636.
- Then T-0574 (re-sweep, with `npm run e2e:flow` shots added to the review) and T-0257 nights, never together.
- Id note: T-0643 belongs to a parallel session (boot opening logos); this block's rules-gap ticket is T-0644.

Orchestrator note 2026-12-16: T-0607 done (user accepted). User asked for T-0643 (boot opening with the trailer's
studio + SKN cards) as the next Astra ticket, ahead of T-0609; the user reviews every Astra result before the next. Update after T-0643 (user 2026-12-16): Astra is trusted with the look; the lane runs on without waiting for the user, Opus shot check stays. T-0632 done: 22 findings, 13 NEW (IG-01/02/03/10/11/12/13/15/18/19/20/21/22) for the director to ticket, 9 covered.

Block 88 notes (director, 2026-12-16; user report: activation panel, hand dock overlap with the strategy follow
prompt, cluttered top bar, turn panel shrinking off-turn):
- Activation panel: T-0579/T-0580/T-0581 done (bubble, trail, step box); look stays T-0582, now without the trail.
- T-0634 (builder) can run at once, parallel to any builder on disjoint files (not with T-0588/T-0589 only if they
  touch `TurnControls/` - they do not).
- Designer lane becomes: ... T-0571 -> T-0572 -> **T-0635** -> T-0582 -> **T-0636** (needs T-0588 + T-0634 done) ->
  T-0586 -> T-0587 -> T-0590 -> T-0618 -> T-0631. T-0632 lists these three as "covered".

Block 87 notes (director, 2026-12-16; user: designer is now GPT-6.3 Astra; fix the ugly UI - lobby settings, draft,
agendas - and review the UI; DeepSeek briefly unavailable, so no `explore` in this session):
- Designer = `openai/gpt-6.3-astra#medium` for every `designer` row; the "(Opus Medium)" labels on older rows are stale.
- **Astra has full authority over the look (user decision 2026-12-16).** Every designer dispatch brief says so:
  the ticket's problem list and hard constraints are binding; every visual solution in tickets and reviews
  (PREGAME_REVIEW style spec, SHELL_REVIEW / INGAME_REVIEW suggested fixes, "fix" wording in T-0566..T-0631) is a
  suggestion she may overrule. Hard constraints = `docs/UI_DECISIONS.md` (a)-(f), the AGENTS.md frontend
  conventions (12 px floor, top bar never covered, map picks, techs in `TechnologyOverlay`, same object = same
  component, z-index file, ARIA tests, no new assets), and the ticket's functional "Done when".
  The Opus shot check after an Astra ticket judges only breakage against those constraints (text covered or cut,
  overlap, jumping, unreadable at 1366, a listed problem still there) - never taste. A rejected attempt names the
  broken constraint, not a preferred look.
- Claude (Opus) is spent on judgement: T-0632 review (problems only) and the shot check after every Astra ticket.
  Astra writes the in-game style herself (T-0633) after the pre-game tickets, so she may revise their look too.
- **New designer lane order (user decision 2026-12-16: lobby / draft / settings first):** T-0607 -> T-0609 -> T-0608
  (T-0609 needs T-0607's `PageFrame`, so T-0607 stays first) -> T-0633 (her in-game style spec, after T-0632) ->
  T-0568 (agendas / Galactic Council) -> T-0566 ->
  T-0567 -> T-0570 -> T-0571 -> T-0572 -> T-0582 -> T-0586 -> T-0587 -> T-0590 -> T-0618 -> T-0631.
  Builders unchanged: T-0569 (after T-0567 + T-0568), T-0588 (after T-0572) -> T-0589 (after T-0569).
- T-0632 shot runs go first (before T-0607 starts); its reading/writing overlaps the pre-game designer tickets
  (docs only). T-0633 must be done before T-0568, the first in-game designer ticket. The director tickets the
  T-0632 `NEW` findings and inserts them into the lane before T-0574.
- T-0574 (re-sweep) and T-0257 nights as before, never together; T-0619/T-0620 stay `blocked`.

Block 86 notes (director, 2026-12-16; user review of blocks 84-85):
- User principle 2026-12-16: balanced layout where it makes sense (equal-height boxes side by side, centred single
  content such as public agenda text), pretty UI, no jumping windows - NOT "mirror everything". Written down by T-0622
  as `docs/UI_DECISIONS.md` (f); every designer brief cites it. Order left to the director.
- Order: T-0622 and T-0630 (scribes, no CPU) first. Builder lane, parallel on disjoint `Owns`: T-0623, T-0624,
  T-0626, T-0627, T-0628, T-0625; pytest runs strictly serial; then T-0629 (full backend run) alone.
- Designer lane resumes after T-0622 + T-0625 + T-0627: **T-0596 first** (setup window, the user's example), then the
  old order T-0566 -> T-0567 -> T-0568 -> T-0570 -> T-0571 -> T-0572 -> T-0607 -> T-0608 -> T-0582 -> T-0586 ->
  T-0587 -> T-0590 -> T-0609 -> T-0618 (after T-0628) -> T-0631. Builder T-0569, T-0588, T-0589 as before.
- Then T-0574 (re-sweep with criterion (f)) and T-0257 nights, never together.
- T-0619/T-0620 stay `blocked`: the user writes the briefings from `docs/briefing/drafts/`.

Block 85 notes (director, 2026-12-15; user: "factions in the intro should appear earlier and feel alive - home system
art, the second quote, the `information` dossier; after setup a briefing per player about their faction"):
- User answers: intro = spotlight one by one (from ~3 s, each faction ~10 s centre stage, then into the roster);
  home art = the planet only, cut out of its tile as a globe (reuse `getPlanetTileArt` + invasion `artStyle`);
  briefing = window after the intro + on demand from the faction sheet; content = written text (scribe, from the
  rulings, user-reviewed) + the data (`FactionSummary`); official factions first, DS later (no `F_*.md`).
- Order: backend lane T-0612 -> T-0615; frontend builder lane T-0613 (after T-0612) and T-0617 (after T-0615),
  disjoint files so they may run in parallel; scribe T-0616 after T-0615, then STOP for the user's approval
  (T-0619/T-0620 stay `blocked` until then). Designer lane: T-0614 after T-0613, T-0618 after T-0617 + T-0616; both
  after the pre-game style pass designers already queued (T-0607 -> T-0608 -> T-0609) unless the user reprioritises.
- Backend restart after T-0612 and T-0615 (new fields / route) before manual play.

Block 84 notes (director, 2026-12-14; user: "tionline-style" activation, feed and planets in hand, a real setup
window; then run as much as possible overnight, unattended):
- User decisions 2026-12-14 (final): (1) no tactical wizard - trail in the top bar + one small box per step; (2) every
  activation path asks for confirmation (bubble at the hex); (3) the feed is a turn log like the reference
  (chronological, Round > Phase > Turn > Step, fold, times on headers, search, export, docked right rail);
  (4) planets are a hand-dock tab and can be exhausted from there during a payment; (5) setup = one screen: starting
  techs (moved out of the lobby) + free placement of starting ground forces / structures on home planets (default =
  faction data; 1 dock / 2 PDS per planet; ships and the Saar Floating Factory in space; bots keep defaults) + keep
  1 of 2 secrets, Ready; then Custodians auto-placed and two Stage I objectives auto-revealed with a proper reveal.
- Night plan (one fresh orchestrator session, unattended; `briefer` writes `docs/handoff/ACTIVE.md` at the end):
  - Backend lane (pytest batches strictly serial): T-0562 -> T-0576 -> T-0577 -> T-0583 -> T-0592 -> T-0593.
    Scribes any time, no CPU: T-0578, T-0591 (T-0591 before T-0592).
  - Frontend builder lane (vitest; two builders only on disjoint `Owns`): T-0597; T-0575 -> T-0579 -> T-0580 -> T-0581;
    T-0584 (after T-0583) -> T-0585; T-0569 (after T-0565, T-0567, T-0568); T-0588 (after T-0572) -> T-0589 (after
    T-0569); T-0594 (after T-0593); T-0595 only if T-0536 and T-0537 are committed by then, else leave it open.
  - Designer lane (Muse Ember, one at a time, ports :8100/:5273): T-0563 -> T-0564 -> T-0565 -> T-0566 -> T-0567 ->
    T-0568 -> T-0570 -> T-0571 -> T-0572 -> T-0573 (needs T-0537 done; else skip it and come back) -> T-0582 ->
    T-0586 -> T-0587 -> T-0590 -> T-0596. A builder ticket that runs `npm run e2e` (T-0594, T-0595) never overlaps a
    designer's e2e shots (same ports).
  - Then T-0574 (re-sweep, gate row E) - it runs AFTER every block 84 ticket (trail, step box, activation bubble,
    feed rail, hand planets, setup window), so the shots show the new UI.
  - Then the card / data check: `uv run python -m src.audit` and `uv run python -m src.audit.gate --write`; red rows
    and audit failures go into the handoff as findings (the director tickets them), not fixed in the night.
  - NO T-0257 tonight (user decision 2026-12-14): the fuzz + greedy run is a separate night after these fixes.
  - A ticket that turns `blocked` (question for the user) is parked; the lanes continue with the next independent
    ticket. Rework rounds max 2, then `blocked`. Commit per ticket, explicit files, never `git add .`, no push.
  - `docs/tickets/T-0568`: its step 5 (setup overlay centring) is dropped - superseded by T-0594 / T-0596.
  - Between T-0592 and T-0594 the in-game setup window is broken (removed routes): no manual play in that window.
    Backend restart after T-0583, T-0592, T-0593 (new fields/routes) before any manual play.
- T-0527 nit "second Choose click wipes the techs" is not ticketed: T-0595 removes that chooser from the lobby.
- Update (director 2026-12-15): the night plan has not run yet (no commits since `aa9bffce`). T-0536 and T-0537 are
  committed, so T-0573 and T-0595 run normally. Block 81 follow-ups join the lanes: T-0603 in the backend lane after
  T-0576 (any slot before the lane ends); T-0602 in the frontend builder lane after T-0585 and T-0593; T-0604 in the
  designer lane right after T-0573. All three land before T-0574.
- Pre-game style pass (director 2026-12-15; user: "main menu, its subpages and the lobby creator look bad; one
  consistent, nice style everywhere"; DS factions in the menu with PAX on, portrait + quote only; designers on Opus
  Medium). User answers: quotes are supplied by the user (not in assets); only DS factions with a large portrait;
  T-0573 and T-0604 are folded in (both closed as superseded).
  - First commit of the night: the user's portraits `frontend/public/faction_portraits/*.png` (+ new `axis.png`,
    `celdauri.png`) as their own commit (user decision 2026-12-15), together with or right after the ticket files.
  - Order: T-0605 -> T-0606 run FIRST in the night, before the designer lane starts (same e2e ports). T-0610 in the
    frontend builder lane any time (disjoint files), before T-0608. Designer lane: T-0563 .. T-0572 -> T-0607 ->
    T-0608 (in the old T-0573 slot) -> T-0582 -> T-0586 -> T-0587 -> T-0590 -> T-0596 -> T-0609 (after T-0595).
    T-0582 waits for T-0608 instead of T-0573. All before T-0574.
  - T-0610 quotes: if the user has not supplied them when T-0610 runs, it ships the mechanism with an empty record;
    the quotes become a one-file follow-up.
  - T-0606 review (orchestrator 2026-12-15): `docs/audit/2026-12-15/PREGAME_REVIEW.md` - 32 findings: T-0607 9
    (+ shared PG-01 typefaces, PG-02 gold selection token), T-0608 9, T-0609 20 (incl. Milty addendum PG-33..PG-40,
    user 2026-12-15). Designers read the `## Style spec` first.
- User decisions (director 2026-12-15, later): (1) commit the user's own uncommitted work as-is, BEFORE the lanes
  start: first the portraits `frontend/public/faction_portraits/*.png` (new augers, bentor, cheiran, cymiae, dihmohn,
  edyn, florzen; updated axis, celdauri, yin) as one commit; then the lore / backdrop work as a second commit:
  `frontend/src/domains/setup/{FactionBackdrop.tsx,FactionBackdrop.module.css,+FactionBackdrop.test.tsx,preview/FactionPreview.tsx}`,
  `frontend/src/domains/player/components/PlayerTab/board/{LoreButton.tsx,LoreButton.module.css}`,
  `frontend/src/entities/lore/{dsFactionLore.ts,factionLore.ts,+useLoreUnlock.ts}` (run tsc + eslint + vitest on
  `src/domains/setup src/entities/lore src/domains/player` first; a red check goes to the director, not fixed silently).
  Do not mix these with the T-0563 / T-0577 hunks. (2) The ~25 one-word style swaps in official lore texts stay
  (no restore to the asset text; T-0559 follow-up closed).

Block 83 notes (director, 2026-12-14; release-gate plan):
- Gate today: A green on the code (the guard is red only on a stale allowlist entry - T-0562), B and C green, D waits
  for the night run T-0257 (re-planned: old dumps -> corpus -> greedy 3p/4p -> fresh seeds, ~5 h), E waits for the
  designer batch T-0563..T-0573 and the re-sweep T-0574, F is the user's playtest (`docs/audit/PLAYTEST_CHECKLIST.md`).
- T-0257 runs alone on the CPU (night, its own fresh orchestrator session); the designer batch runs in the day
  session and pauses for the night - Playwright shots and vitest under an 8-job fuzz load get flaky and slow the
  fuzz. Never together with T-0574 or another pytest/e2e run. Designers run one at a time (ports :8100/:5273).
- SHELL_REVIEW items not ticketed on purpose: SH-13..17 (T-0527/T-0528/T-0537), SH-18..22 (picker removed),
  SH-27..29 (T-0526/T-0540/T-0519), AG-01 and AG-04 (rejected on the image), AG-09/AG-13 (not in the report).
- SC-17/18 choice (director): the covered window gets a "waiting" pill that brings it forward; production goes to its
  existing "Open production" pill. Nothing resolves automatically.

Block 82 notes (director, 2026-12-14; user answers on the T-0504 regressions and the T-0555 lore verdict):
- User decisions 2026-12-14: restore meaning-changed near-official texts to the asset; fix the five faction lore
  transcriptions; Letnev / Hacan show the current `base.json` lore; Obsidian keeps our text; `{Ae}` fixed in logic;
  attacker-only ground texts move to attacker pools; annihilation fixed in logic; T-0257 = 3p + 4p only.
- Open (not decided): the ~25 one-word style swaps on official texts (leaders, planets) - T-0559 leaves them.
- Order: T-0556 first (blocks T-0257), then T-0558; T-0557 any time (disjoint). T-0559 (scribe) any time.
  T-0560 -> T-0561; T-0561 also waits for T-0551/T-0552 (parallel session owns `activity.py` now). Then T-0257.

Block 81 notes, part 2 (director, 2026-12-14; user: Milty also uses the Discordant Stars map tiles, all PAX only;
code their legendaries; lore for them; humanizer review of all card lore):
- User decisions: DS map tiles `d100-d123` only (no DS factions / homes), PAX only; `d105` tier low; Prism = any
  colour, same prerequisite count, prerequisites ignored; Tarrock = public prediction offer after reveal, discarded
  agenda draws nothing; Domna = one ship, wormhole adjacency counts; Echo = any planetless system without a frontier
  token; lore pass on Muse Ember, then an Opus sample / flagged check (`scribe` with `claude-agent/opus#medium`);
  the pass covers everything we wrote in `frontend/src/entities/lore/` (cards, PAX, factions, voice lines,
  chronicle, battles), official FFG texts stay untouched.
- Order: T-0549 after T-0530 (same R44). T-0550 -> T-0551 -> T-0552 (backend chain; may interleave with the Milty
  chain only when pytest batches do not overlap). T-0531's tier file already lists the DS ids. T-0553 -> T-0554 ->
  T-0555 (one lore file, strictly serial; cheap on CPU, may run during T-0504).

Block 81 notes (director, 2026-12-14; user: clean the main menu, lobby creator first, Milty draft like TI4 Lab):
- User decisions 2026-12-14: creator before the lobby holds every setting; lobby types Random | Milty (EQ, Nucleus,
  Texas, Twilight's Fall, a bots lobby: later); Milty 6 players only; Milty options = faction count (default 9), slice
  count (default 7), faction bans (pool = count + 6, one ban per player from the visible pool), slice settings window as
  in TI4 Lab; host-only preview with rerolls, lobby opens after accept; draft starts when all 6 seats are filled and the
  host clicks Start draft (snake order drawn then); bot seats pick / ban random legal; the host may reopen the creator
  but only editable fields change; designers set the per-faction portrait framing; preview order abilities -> leaders
  -> lore -> voices, quote above the portrait, starfield.
- Sources for Milty: TI4 Lab (tidraft.com + github.com/heisenbugged/ti4-lab, no licence file - describe, never paste),
  milty.shenanigans.be FAQ; written into R44 by T-0530 before any code.
- Order: T-0530 first. Backend core T-0531 -> T-0532; T-0533 (mixed) in parallel with them (disjoint files, pytest
  batches never at once); T-0534 after T-0532 + T-0533; then T-0535 -> T-0536 -> T-0537. T-0538 any time.
  Designers one at a time: T-0541 -> T-0540 -> T-0539 (after T-0538) -> T-0537 (last). Backend restart after T-0533
  and T-0534 (new draft fields and routes).
- Execution gate (user, 2026-12-14): T-0504 runs in another session and needs the CPU alone. Until T-0504 is
  committed (`git log --oneline | Select-String T-0504`), run ONLY T-0530 (scribe, docs). Then follow the order above.
  Another orchestrator commits in parallel: stage only this block's files and its own QUEUE rows (`git add -p`).
- Models (user, 2026-12-14): builder, designer and reviewer all on Muse Ember
  (`opencode-go/muse-ember-1.1-free#high`, pass `model` on every call; SubQ Savant only if Ember is at its limit).
  Review is mandatory for every ticket, and the reviewer brief names the edge cases explicitly: save/load (old saves
  load, new draft fields serialise and round-trip), backend restart mid-draft/mid-lobby, React StrictMode (double
  mount/effects, ids and requests not duplicated), plus the ticket's own (6 seats only, bots, reopen creator = only
  editable fields change, reroll after accept). Every designer ticket also gets the Opus screenshot check
  (orchestrator loop step 4b) before `done`.

Block 79 notes (director, 2026-12-14; user: "ticket everything, close the app"):
- Sources: gate rows B and D (`docs/audit/GATE.md` 2026-12-13) and every reviewer follow-up from T-0301..T-0502 with no
  later ticket. User decisions 2026-12-14: T-0491 keeps the Collapse button (no re-collapse timer, closed); draw-two
  faction offers are secret per seat until the start, host included (T-0505, T-0511); Raid Formation counts the final AFB
  dice after a Scramble reroll (T-0506; R62.11 and F_argent 2.1 already say so - code bug, no rules change).
- Row D: the 14 dumps are from 2026-12-09 and predate the stall fixes; the corpus passed 31/31 that evening. T-0504
  replays them on HEAD first; the director tickets only the ones that still fail.
- Order: designers T-0494 -> T-0499 -> T-0520 -> T-0521 (one at a time). Backend chain serial: T-0503 -> T-0506 ->
  T-0507 -> T-0508 -> T-0509 -> T-0510 -> T-0511 -> T-0512 -> T-0513. Frontend builders T-0514, T-0516 any time;
  T-0517 after T-0494, T-0518 after T-0517, T-0515 after T-0497, T-0519 any time (files disjoint from T-0512; see its
  row). Scribes T-0505, T-0522 any time.
  T-0504 and the narrowed sweep / playtest smoke runs need the CPU alone. T-0257 stays LAST.
- Consciously not ticketed (no player-visible effect): T-0426 `sum_group` discriminator, T-0431 tech-less war sun in
  God-Mode, optional `activity.py` label parsing (full app review section 4), Magen residual wording (bullets agree),
  T-0430 weak-assert nits, T-0476/T-0478 internal literal nits.

Block 80 notes (director, 2026-12-14; user: menu, lobby and windows look bad, faction picker regressed since T-0474):
- User decisions 2026-12-14: (1) lobby + faction preview first, Milty draft is the NEXT block (rules first in
  `docs/rules/`, then backend slices/pick order, then UI on the same board); (2) the lobby centre is a board of faction
  portrait tiles, seats aside, settings/chat tucked; a tile click opens a near-fullscreen preview (big portrait, lore,
  voices, leaders, summary) with "Choose for seat N"; (3) screenshot audit first, then fixes; (4) the lobby is a draft
  table ready for Milty: centre tabs (Factions now; Slices and Positions in the Milty block), a fixed large map on the
  right (the `SeatBoard` moved out of settings; positions/speaker), a pick-order strip slot on top, seats as a narrow
  list on the left showing each seat's picks, settings and chat under the map (T-0527, T-0528).
- PRIORITY over the remaining block 79 designer work: after the designer ticket in flight (T-0497/T-0498/T-0499),
  designers run T-0529 -> T-0526 -> T-0528, then T-0520 -> T-0521. Still one designer at a time.
- Builders: T-0523 now; T-0519 now (unblocked); T-0525 after T-0519; T-0527 after T-0525 and T-0511.
- T-0524 (orchestrator, CPU alone) right after T-0523. The director then writes the main-menu ticket and the
  remaining scene-shell migrations (production, invasion, battle, agenda, technology) from SHELL_REVIEW.md.

Block 75 notes (director, 2026-12-13, before the verification sweep; user: "rozpisz wszystko"):
- Order. Wave 1 (parallel, disjoint files): T-0446 (scribe), T-0447, T-0448, T-0449, T-0450, T-0451, T-0455 and the
  designer chain T-0456 -> T-0457 -> T-0458 (one designer at a time). Pytest batches never overlap each other or a
  Playwright run (T-0455's narrowed sweep). Wave 2: T-0452 after all of wave 1's backend tickets; then T-0453 and
  T-0454 (disjoint files, batches serial). Then the orchestrator regenerates `compliance_sweep --write` + `gate --write`
  ONCE and commits them; builders only report counts. Then T-0459 -> T-0345 -> T-0257.
- Expected: T-0452 makes PAX row B redder (official scenarios stop crediting PAX-changed cards) and T-0451 adds
  untested objectives. That is the real picture; the director writes the test tickets from the regenerated report.
  These test tickets do not block T-0459/T-0345 (no UI change); T-0257 waits only for T-0447.
- User decision 2026-12-13: official Assail's +1 gets one Activity entry per roll group (T-0448), a UI choice with no
  rules source.
- Custodia Vigilia (T-0447): the Favour offer resolves before Imperial's secondary window (ruling custodia-vigilia/8).
- Backend restart needed after T-0447, T-0448, T-0449 for manual play.
- User decisions 2026-12-13 (later): a PAX unable voter's pass closes the "after the agenda is revealed" window in the
  agenda phase AND in an Executive Order agenda (T-0460 rules -> T-0461 code); the focus nit (T-0435) and the Keleres
  M-shortcut nit (T-0425) are ticketed in this block (T-0462, T-0463). T-0461 adds an agenda state field: restart.
- Wave placement: T-0460, T-0463 join wave 1; T-0461 after T-0460 (its pytest batch serial with the others);
  T-0462 after T-0457 in the frontend chain (builder, but same `AppModal.tsx`, so after the designer is done there).

Orchestrator note 2026-12-13 (T-0449 review, for the director): an early `/reaction-pause/release` while a
held play (e.g. Sabotage) is open still answers 422 - `_held_allowed` in `src/api/app.py:286-314` does not match the
route (pre-existing); T-0345 may still log a few. Nits: `tests/test_reaction_pause.py:229,265` deadline asserts are
`None == None` (quick windows off); `docs/rules/R54.md:75` could say a still-open probe answers 200 `released: false`.

Orchestrator note 2026-12-13 (T-0447 review nits, for the director): `src/core/strategic_action.py:302` parks the
Imperial secondary in `suspended_window` directly, outside `timing.set_pending_window` and against the 'suspended only
behind a limit window' invariant (`timing.py:127-160`); `timing.interrupt` no-ops while anything is suspended, so a
limit check during the Favour window would be dropped (unreachable today: only Sabotage plays in an open window).
Deferred branch skips `_auto_resolve_free` (no test for a declined Favour + queued secondary); step-offer snapshot
(`:238`) takes every pending offer, not only this step's. Candidate: generalise the window stack invariant.

Orchestrator note 2026-12-13 (for the director): 3 flow tests already fail at `d0b941d5` (before block 75), also
serially: `test_flows_letnev.py::test_munitions_oferta_i_przerzut_sam_wyskakuje`,
`test_flows_jolnar.py::test_sucaban_sam_wyskakuje_przy_platnym_badaniu`, `test_flows_titans.py::test_tellurian_w_oknie_przypisania_trafien`
- the faction agent offer (`p1:<faction>agent`) is missing from `flow.available()`. Needs a ticket before T-0459.
  Cause (explore, 2026-12-13): T-0441 `8b8a10db` filter `src/core/faction_components.py:647-660` (`_in_pause_group`
  via `reaction_pause.PAUSE_POINTS`) hides window uses whose printed point is outside the open pause's group: Sucaban
  (`RESOURCES_SPENT/WHEN` vs `TECHNOLOGY_RESEARCH/AFTER`), Tellurian (`HITS_ASSIGNED/BEFORE` missing from the roll-after
  group although `window_key` `reaction_pause.py:284-292` shares it), Munitions (`COMBAT_ROUND/START` but usable after
  the roll). Code wrong, tests right.

User decision 2026-12-13 (run order, lobby block): T-0455 -> T-0459 (CPU alone) first; then the lobby block
T-0466..T-0476; T-0345 and T-0257 after the lobby block so the playtest covers the new lobby.

Block 78 notes (director, 2026-12-13, from `docs/audit/2026-12-13/WINDOWS_VERIFY.md` and
`docs/audit/playtest_2026-12-13/REPORT.md`; user decisions 2026-12-13: ticket every finding grouped, the reveal
banner collapses to a chip, T-0257 only after these fixes):
- Priority: T-0486 (save-breaking hook binding, also explains S1 and the unverified confirm labels), T-0488 (PT-15),
  T-0484 (PT-16), T-0490 (PT-03). Builders may run the frontend tickets T-0488/T-0489/T-0490/T-0502 in parallel
  (disjoint files) next to the backend chain T-0486 -> T-0484 -> T-0485 and T-0487; pytest batches never at once.
- Designers strictly one at a time, in the order T-0491 -> T-0499. Each designer ticket carries its own visual check.
- T-0500 and T-0501 runs (narrowed sweep, playtest smoke) need the CPU alone.
- `GameState` fields added by T-0484 and T-0486: backend restart; old saves must still load.
- Still manual (user's game): N1 (Munitions + reroll), T-0457 (2+ minimized pills), T-0458 (trade table in the
  Trade primary at 1280 px).

Block 73 notes (director, 2026-12-12, from the tionline.app comparison and the user's answers):
- Generated reports (`docs/audit/2026-12-09/COMPLIANCE_*.md`, `docs/audit/GATE.md`) are regenerated by the
  orchestrator ONCE after T-0428..T-0432 are committed; the builders run `--write` locally for their `## Result`
  counts but do not commit those files. T-0428..T-0432 are parallel-safe with each other (disjoint test files).
- Strict xfails added by T-0429..T-0432 are findings: list them back to the director, never fix `src/` inside those tickets.
- T-0294 (window sweep) and T-0345 (agent playtest) run AFTER T-0421..T-0427 are committed, so the screenshots
  show the new banners, shortcuts help and pick flow. Then T-0257.
- Not chosen by the user (2026-12-12): bot speed/pause control, Activity search/collapse/export, new map lenses.

Orchestrator note 2026-12-12 (T-0430 review, for the director): `@covers` keys are content-set-agnostic (`tests/factions/test_flow_coverage.py:73` one global set; `src/audit/compliance_sweep.py:1031` `key in covers` for both sets). A scenario run in one set marks the same id in the other set as tested even when the PAX text differs. T-0430..T-0432 add per-set scenarios for the ids they touch, but T-0429's "untested action cards 0 PAX" and older flow files may be the same artifact. Candidate ticket: per-set `@covers` (e.g. `pax:` prefix or a set marker) + sweep keyed by (set, id).

Orchestrator note 2026-12-12 (T-0422 review, for the director): pre-existing xdist flake `tests/factions/test_rulings_hacan.py::test_auto_factories_statki_nie_musza_zostac_by_dostac_zeton` (excess 3 != 2) fails only under `-n auto --dist worksteal`; first bad commit `136a982c` (T-0381): `tests/factions/test_flows_pax_notes.py` binds the PAX registry via `rules_hooks.bind_registry` without restoring it. Candidate ticket: restore the bound registry (fixture) in that file + a guard.

Orchestrator note 2026-12-12 (T-0435 review, follow-ups for the director): (1) strategy primary dock steps (`PromptDock.tsx:31`, e.g. Construction `place_structure`) are a `role=dialog` outside the AppModal floating stack, so a fleet-pool window can still overlap them; (2) Trade window is 632 px at 1280 but the trade board's narrow layout keys on viewport width (`TransactionModal.module.css:587-591`) - check the table fits; (3) every minimized pill shares `minimizedPill.pos.v1`, so two pills overlap; (4) T-0445 smoke: 81x 422 `/bot/reaction-pause/release` from the bluff probe - give the probe a non-error answer; (5) gate row B leftovers: superseded `md_c1`/`x89` counted as untested.

Block 74 notes (director, 2026-12-12, screenshot fix plan from `docs/audit/2026-12-09/WINDOWS_REVIEW.md`, 22 open
findings + the user's command-token report):
- Mapping: items 2, 3, N8b, N10 -> T-0434; 1, N2, N7, N11, N12 -> T-0435; 4, 5, 6, N1 -> T-0436; N3-N6 -> T-0437;
  11 -> T-0438; 10, 12, N9 -> T-0439; 9 -> T-0440; N8a -> T-0441; Diplomacy question (user: map pick) -> T-0442.
- Order: T-0433, T-0436, T-0437, T-0441, T-0443, T-0444 can start now (disjoint). T-0434 waits for T-0423/T-0424;
  then T-0435 -> T-0438 / T-0442 / T-0439; T-0440 after T-0434 and T-0426.
- T-0294 (window sweep re-run) and then T-0345 run AFTER Block 73 and T-0433..T-0444 are committed.
- Ticket-file status drift to fix at the next commit: T-0348 and T-0353 files say `review`, queue says done.

PAX ruling slices (T-0342 wave 3; tests only; never two tickets on the same test file at once):

Close-out plan (user decisions 2026-12-11 evening): "everything closed and checked except trailer and
animations"; Opus may be used freely (no limit questions) - use `claude-agent/opus#high` as the
`reviewer` for every backend ticket of the window chain and for the screenshot verification steps;
Muse Ember stays the builder and the first-pass screenshot reader. Beta T-0248 stays parked. Row F of
the gate stays the user's own game; the agent playtest writes its own `playtest_agent` key (T-0345).
Director Opus review of the day's Ember commits (2026-12-11): OK - T-0311, T-0313, T-0319, T-0320,
T-0323, T-0304/T-0325, T-0326/T-0327, T-0329, T-0330, T-0332, T-0334, T-0336, T-0340; fixes ticketed -
T-0333 -> T-0346 (blocker: pass record leaks holders), T-0312 -> T-0348, T-0341 -> T-0349 (blocker:
4401 never reaches the browser), T-0321 -> T-0350, T-0337 -> T-0347, nits -> T-0351, T-0328 summary ->
T-0352; T-0316 (committed `2e02ccdf` by a parallel session during the review) NOT MERGEABLE as a
privacy contract -> T-0353. T-0328 sample: 8/8 rows truly match.
Run order:
1. Now, in parallel (disjoint files; pytest batches one at a time, never during Playwright):
   T-0342 (read-only report, Ember workers), T-0349, T-0350, T-0352, T-0347, T-0344, T-0299,
   T-0343, T-0318, T-0317 (frontend; T-0316's `queuedPlays` contract is committed and T-0353 keeps it).
2. Serial backend chain (shared pause/activity/strategy files): T-0353 -> T-0346 -> T-0348 ->
   T-0324 -> T-0351 -> T-0338. Every ticket of this chain gets the Opus reviewer.
3. T-0087 (player-facing errors, touches many core files) after the chain.
4. T-0342 follow-ups (director 2026-12-12, user rulings on all open assumptions recorded in T-0354):
   T-0354 first; then in parallel where files are disjoint: T-0355/T-0356/T-0357 (rule changes),
   T-0358 -> T-0359/T-0361/T-0362, T-0360, T-0363, T-0364 (read-only waves), T-0403, T-0404 (after
   T-0353), T-0405, T-0406, and the 33 PAX slices T-0365..T-0397 (never two on one test file; the
   orchestrator alone edits `tests/pax_rulings_status.json` / `tests/rulings_status.json` at commit,
   from each ticket's `## Result` list). Row C pauses T-0398 -> T-0399 -> T-0400 -> T-0401 join the
   serial backend chain after T-0324; T-0402 any time. Opus reviewer for T-0355..T-0357 and T-0398..T-0402;
   for the PAX slices the reviewer re-reads 3 random citations per ticket against the test body.
   T-0353 attempt 4 instructions are in the ticket (director review 2026-12-12).
5. CPU alone, in order: T-0294 (window sweep + Ember/Opus eye review) -> T-0345 (agent playtest) ->
   T-0257 (fuzz corpus + greedy games). Director tickets their findings; repeat 5 until the gate rows
   A-E and `playtest_agent` are 0.
Follow-ups for the director (orchestrator, 2026-12-11): `src/audit/text_vs_code_results.py` has no
`superseded` verdict, so regenerating `docs/audit/text_vs_code_v2/SUMMARY.md` after T-0352 flags
`technologies:md_base` / `md_c1` as malformed - ticket the generator change before anyone regenerates it.
-> ticketed as T-0406 (director 2026-12-12).
Follow-up for the director (orchestrator, 2026-12-12): exploration archetype sweep attribution (17 explores stay `untested` in row B although tests exist; tirules sections empty so no @ruling ids) — director to ticket.

Rules: T-0273 and T-0276 may run in parallel (disjoint files) only after T-0279 is committed; `src/core/activity.py`
is append-only for T-0273. The fuzz corpus runs ONCE per batch, by the orchestrator, with nothing else on the CPU.
T-0288..T-0293 own disjoint files and may run in parallel, but not while T-0257 or T-0285 hold the CPU; T-0291
touches `docs/PROGRESS.md`, so every other ticket's PROGRESS entry is written after T-0291 is committed.
Font floor (user decision 2026-12-09, 12 px everywhere): T-0295 first; then T-0296, T-0297, T-0298 may run in
parallel (disjoint folders), but their Playwright one-window checks share ports :8100/:5273 and
`fuzz_reports/windows/shots/`, so only one check runs at a time. Then T-0299, then T-0294 (full re-shoot + eye
review), then the window-fix tickets written from its report, and only then T-0257.
Text-vs-code fixes (user decisions 2026-12-09): first commit T-0285 (status `review`, 181 files under
`docs/audit/text_vs_code/**`) and T-0296 (status `review`, 27 CSS files). T-0300 (rules) before T-0301..T-0305;
those five own disjoint files and may run in parallel with each other and with the designer font tickets, but their
pytest runs must not overlap a Playwright one-window check or the T-0294 sweep. T-0304 QA runs `test_winnu.py`,
so commit T-0303 first or re-run it after. T-0306 waits for T-0298 (same `tutorial/` folder).
User decisions 2026-12-10: trailer stopped; Sundered without X-89 stays a known gap; T-0307 (action-card slips) runs
after T-0301 (shared audit + flow files) and its pytest runs must not overlap a Playwright check; T-0308 owns only
test files and may run any time the CPU is free (its index rebuild runs `tests/factions` with `-n 4`, never during a
Playwright check or another pytest batch). T-0294 rebuilds the flows index itself before the sweep.
Window chain (user decisions 2026-12-10: start-of-round window by the ruling; pause before die-roll windows; 10 s
with bluff auto-pass + Pass; audit the other components): T-0309 and T-0314 may start at once (new files / frontend
only). Serial chain: T-0300 -> T-0301 -> T-0307 -> T-0310 -> T-0311 -> T-0312 -> T-0313. T-0312 regenerates both
window audit reports; its fuzz smoke (`tests/engine/test_fuzz_games.py`) runs alone on the CPU.
Then (user decisions 2026-12-10, later): T-0310 -> T-0315 (rules); T-0312 -> T-0318 (Parley, `invasion.py`);
T-0313 + T-0315 -> T-0316 (queued plays, large; full non-engine suite + fuzz smoke alone on the CPU) -> T-0317 (UI).
T-0318 and T-0316 own disjoint files and may run in parallel, but not their pytest batches.
User decisions 2026-12-11 (run order, overrides the chains above): T-0319 FIRST (makes
`test_set_player_hand_endpoint_populates_hand` green); then T-0320 and T-0321 (disjoint edits; T-0321 only imports
`src/audit/card_sources.py`, T-0320 edits it - run T-0321's pytest after T-0320 is committed or re-run it); only
then T-0299 and the window chain T-0310 -> ... -> T-0318, T-0294, T-0257. After T-0321 the orchestrator runs
`uv run python -m src.audit.gate --write` and commits `docs/audit/GATE.md`; the director writes the next fix
tickets from its red rows. Homebrew asset files stay in `assets/` (user decision 2026-12-11).
Also 2026-12-11: T-0322 -> T-0323 and T-0325 -> T-0304 are independent of the window chain and may run any time
after T-0319 (disjoint files; their pytest batches must not overlap another batch or a Playwright check). T-0324 runs
after T-0316 (last of the window chain, shared pause/audit/flow/rules files) and after T-0323 (same
`strategy_phase.py`).
Text-vs-code v2 (user decision 2026-12-11, narrowed second pass with Muse Ember): T-0326 and T-0327 own disjoint
files and may run in parallel with anything (audit-only); T-0328 runs after both, read-only workers, not during a
fuzz/Playwright run. Its suspects go to the director, never straight to a fix.
Director review 2026-12-11 of T-0319/T-0322/T-0310/T-0325/T-0315/T-0323: all accepted; targeted QA green except the
source-leak guard, which fails on the word `audit` in the uncommitted T-0326/T-0327 files. Do NOT add per-file
`ALLOWED` entries for them: run T-0329 right after T-0320, then commit T-0326/T-0327. T-0330 before T-0316.
Model routing (user decision 2026-12-11): almost everything delegated runs on Muse Ember `#high` or
SubQ Savant — T-0331 carries the `AGENTS.md` + agent-definition edits (the director cannot edit those
paths; the user applies the `.opencode/agents/` lines). The Claude primaries (director, orchestrator,
designer) are unchanged.
No hand-information leak (user decision 2026-12-11): faster passes/windows must never reveal whether a
player holds a playable card (no playability-based auto-pass fast path, no answer timing that depends on
hand contents). Public actions stay fully visible — who passed, played, exhausted or scored belongs in
the Activity feed and on the waiting surface; the user has long missed that "who did what" visibility
while waiting. Any future skip/auto-pass preference is acceptable only if its timing is independent of
the player's hand.

Reaction-window UX (user answers 2026-12-11): hybrid pass visibility — pass answers stay private
inside the window and are published as one grouped Activity record when it closes, never labelled
auto/manual; and quick closing everywhere — a pause ends when the last answer lands (bluff offsets
kept for auto-passes), not at full length. Tickets T-0332 -> T-0333 -> T-0334.

Rulings check 2026-12-11 (54.x timing): phase order/interleave/comeback settled and tested;
§54.17 and T-0316 must sort WHEN before AFTER (`R_abilities.md:14,62`) — T-0335 fixes the text and
blocks coding T-0316 (warning already added to T-0316 Context). T-0336 corrects the stale
sabotage/3 status notes. A6 closed (user decision 2026-12-11): one pending queued play per player
at a time — a second card only in a later pause after the first resolved and others reacted;
recorded in T-0316 and T-0335.

Reactions panel + bluff (user decision 2026-12-11): the existing Reactions panel IS our Skips
analog (partial vs TI Online) — tidy it in place, no new panel/settings (T-0337, presentation
only; the in-banner quick-pass label alignment rides T-0334). Deterministic bluff hash applies
wherever timing could leak: pause/hold opens already schedule it; T-0338 adds autonomous-bot
answers, mid-window host quick/jitter toggles and counter-cancel holds. Manual passes stay instant.

Full app review (user decisions 2026-12-11): T-0342 runs read-only NOW on Muse Ember workers
(explicit model override until T-0339 lands - the `.opencode/agents/` files still say DeepSeek despite
T-0331 `done`) and changes no code; fix tickets are written by the director from its report and queue
BEHIND the open window chain (T-0312/T-0313/T-0316-T-0318/T-0324/T-0333/T-0334/T-0338/T-0299/T-0294/
T-0087). The seven no-source assumptions (6 PAX bullets + Summit 0 tokens) are listed in the report,
never decided there. Answers to the user's two questions: the vite `write ECONNABORTED` is benign
dev-proxy noise on socket teardown (state resyncs via reconnect + 2 s polling; T-0340 silences the
log, T-0341 backs off the 4401 reconnect loop); "code matches card text" is proven only in the narrow
senses (gate B `broken 0`, text-vs-code v2 273/273 match) - B `untested` 157/175, v1's 798 unclear with
`the_tribuni`/`arbiter` still unchecked, PAX rulings 1,057 `todo`, and gate rows D/E/F stale or not run
are exactly what T-0342 must close out with evidence. Banner hand-timing copy evidence folded into
T-0334 Context (2026-12-11).

## Session history (2026-12-05 .. 2026-12-09)

# Night queue — PAX card batches (2026-12-05 → 06)

## Night 2026-12-08 -> 09 - full audit, official + PAX (find and record only, no fixes)

Plan and run order: `docs/handoff/NIGHT_AUDIT.md` (one new orchestrator session coordinates DeepSeek workers by
dependency, no clock slots). Reports go to `docs/audit/2026-12-09/`, artefacts to `fuzz_reports/` (git-ignored).

| Ticket | Depends on | Owns |
|---|---|---|
| T-0252 official fuzz + window snapshots | - | `tests/engine/fuzz.py`, `tests/engine/test_fuzz_games.py` |
| T-0254 component compliance sweep | - | `+src/audit/compliance_sweep.py`, `+tests/test_compliance_sweep.py` |
| T-0255 action-card window reach | - | `+src/audit/action_card_windows.py`, `+tests/test_action_card_windows.py` |
| T-0253 PAX fuzz + window snapshots | T-0252 | runs only |
| T-0258 flow-scenario window snapshots | T-0252 | `tests/factions/flow_harness.py`, `+tests/test_flow_window_dump.py` |
| T-0257 greedy full games to 10 VP | after T-0253 (CPU) | runs only |
| T-0256 window screenshot sweep | T-0252, T-0253, T-0258 | `scripts/e2e_server.py`, `+frontend/e2e/audit/**`, `frontend/package.json` |
| T-0259 summary matrix (scribe) | all above | `SUMMARY.md` |

## Night 2026-12-08 - PAX phases 3+4 (engine fixes from the rulings), then phase 5

Run by a fresh Opus orchestrator session from `docs/handoff/ACTIVE.md`. Four lanes own disjoint files; at most
4 DeepSeek agents at once (rate limit), overflow on `opencode/subq-savant-1.4-free#high`. Inside a lane, one ticket at
a time, each: builder -> reviewer -> fix round -> orchestrator QA -> commit. A ticket that needs a file owned by
another lane's open ticket stops (`blocked`) instead of editing it. `tests/test_activity.py`: append only.

| Lane | Order | Owns (main files) |
|---|---|---|
| A agendas | T-0189 -> T-0197 -> T-0198 -> T-0196 (T-0191 done) | `agenda_phase.py`, `exhaust.py`, `status_phase.py`, `strategy_cards/*`, `hooks/agendas_*` |
| B Firmament + relics | T-0200 -> T-0201 -> T-0199 (T-0199 only after T-0189 is committed: `exhaust.py`) | `firmament_pax.py`, `factions/firmament.py`, `capture.py`, `hooks/relics_pax_b.py` |
| C cards + leaders | T-0203 -> T-0204 -> T-0202 | `promissory_pax.py`, `reactions_*`, `action_cards_*`, `invasion_defense.py`, leader parts of `factions/*`, `movement.py`, `invasion.py` |
| D tech + misc | T-0205 -> T-0206 -> T-0207 -> T-0208 -> T-0209 | `factions/muaat.py`, `technologies_pax.py`, `battle.py`, `production.py`, `exploration.py`, `variants.py`, frontend spend form |

Also open: one `scribe` pass of `docs/rules_pax/C_relics.md` with the humanizer (wording only). T-0195, T-0210 and
the Components library work were committed before the handoff.

## Night 2026-12-07 (automated)

At 00:52 an automation starts a fresh `orchestrator` session (`opencode run --agent orchestrator`) with
`docs/archive/handoff/NIGHT_PAX.md`: it orchestrates DeepSeek workers on PAX (T-0116 review, T-0130 review, T-0126,
T-0119), no Claude workers. Morning: review in a fresh session (`git status`, each `## Result`, `reviewer`).

## Done (13 batches + T-0127)

| Ticket | Batch | Partial cards |
|---|---|---|
| T-0108 | Public objectives (16) | — |
| T-0109 | Secret objectives (18) | — |
| T-0110 | Generic technologies A (10) | Graviton Laser System |
| T-0111 | Generic technologies B (9) | Integrated Economy, X-89 Bacterial Weapon |
| T-0112 | Capture mechanics + 7 capture cards | — |
| T-0113 | Space dock treated as home + 7 upgrades | Prototype War Sun II |
| T-0115 | Action cards + plot cards (13) | Confusing Legal Text, Assail, Enervate |
| T-0117 | Leader unlocks + leaders A (11) | Claire Gibson |
| T-0118 | Leaders B (11) | — |
| T-0120 | Exploration + relics A (11) | — |
| T-0121 | Relics B (12) | Maw of Worlds, Lightrail Ordnance, Plenary Orbital, Tyrant's Lament |
| T-0122 | Agenda mechanics + Absol batch 0 (10) | — |
| T-0123 | Absol directives and revotes (12) | — |
| T-0124 | Absol ministers, Crisis Pact, Arbiter, Political Secret (11) | Minister of Antiquities, Minister of Policy |
| T-0127 | Settle-label guard fix (infra) | — |

## Day session 2026-12-06 (Sonnet + free Beam / Savant, no DeepSeek)

| Ticket | Batch | State | Partial cards |
|---|---|---|---|
| T-0114 | Faction technologies review fixes (Sonnet `4d699126`) | done | — |
| T-0125 | Absol laws with control tokens, 12 laws (Sonnet `0c74064b`, Beam fixes `ec4376df`) | done | Search Warrant, Shared Research |
| T-0128 | Tyrant's Lament = ship, Plenary Orbital = space dock (Beam, 5 rounds, last `e988f5a8`) | done | (immunity clauses stay partial) |
| T-0129 | Dimensional Splicer exact per-hit targets (Beam, 4 rounds, last `1e820215`) | done | — |
| T-0116 | 8 PAX mechs + 3 breakthroughs (Sonnet rework `1ab6ae9f`, `d47fea17`, `b399f469`) | review — Savant review pending/see ticket | — (all 11 coded) |
| T-0130 | Incentive Program: top voter chooses score vs draw (Beam, `cbf34d96`) | review — no independent review yet | — |

Full non-engine suite after the session: 8579 passed, 112 skipped; `ruff check src tests` and `mypy src tests`
clean. `docs/PAX_COVERAGE.md`: 190 coded, 16 partial, 28 text-only (= T-0119 + T-0126).

## Still open

| Ticket | Batch | Note |
|---|---|---|
| T-0119 | Promissory notes (15) | big batch: DeepSeek or Sonnet, never Beam |
| T-0126 | Heavy Absol agendas: Emergency Session, Pax Magnifica, Absol-only (13) | big batch: DeepSeek or Sonnet; T-0125 done |
| (no ticket) | Tyrant's Lament / Plenary Orbital immunity points | see follow-ups |
| (no tickets) | Missing mechanics of the partial cards | see "Follow-ups found during the night" |

**T-0116 Beam attempt rejected (2026-12-06):** `98c3eee`, `d9c6161`, `d30230e` are thin — 7 cards still
partial, the 4 "coded" ones (Moll Terminus, The Sowing, The Reaping, Viper Hollow) have hardcoded numbers, an
`INVASION/END` ctx built with `getattr(..., "control_changes")`, a whole-board mech scan instead of the invaded
system, and no real-path tests, flows or R67 entries. Treat none of them as done. Rework from the ticket with a
stronger builder (DeepSeek or Sonnet) and review the four "coded" cards again. Same for T-0119 / T-0126: big
batches do not go to Beam; Beam is fine for small, precise tickets.

Model trial 2026-12-06: T-0114 fixes by Sonnet (`4d699126`) — Beam reviewer found 1 real should-fix (Splicer merge,
already flagged by Sonnet itself) + 1 false positive (Bioplasmosis vs the official-card ruling) + 2 nits; the night
DeepSeek commit had 13 findings. Savant: rulings report for T-0128 accurate, file:line throughout.

## Morning review plan (user decision 2026-12-05)

One Claude review (Sonnet is enough) only on the commits that build shared core mechanics used by many cards:
T-0113 (space dock treated as home), T-0112 (capture), T-0117 (PAX leader unlocks), T-0122 (top voter / notes in
vote order), T-0125 (law control tokens, once committed). Ask the user for the Claude usage % first.

## Fallback if DeepSeek hits its limit (user decision 2026-12-06)

Builders may run on Claude Sonnet (`claude-agent/sonnet`): one at a time, at most 1-2 batches, then stop and write
the handoff. Never Opus for builders. Used once on 2026-12-06 (T-0121 review fixes, `4d57839e`).

## User answers to the night readings (2026-12-06)

All curated readings from the `## Decisions for review` sections are accepted as built, except:
- **Lazax Gate Folding PAX (Winnu)**: extra infantry while the Custodians token is still on Mecatol Rex OR held by
  another player (i.e. the Winnu player does not hold it). Fix in the T-0114 review round
  (`docs/archive/handoff/T-0114-review-fixes.md`).
- **Dimensional Splicer PAX (Creuss)**: "Assign these hits to your opponent's ships in that system" — the Creuss
  player assigns. Fix in the T-0114 review round.
- **Incentive Program (Absol, T-0122)**: the top voter chooses between scoring the objective (when able) and the
  action-card draw; no automatic scoring. Needs a fix ticket.
- **Public Execution (Absol)**: the elected player may vote (no Absol clause); our base asset text keeps the
  official voting ban for the base card. Accepted as built.
- **Luxarch Treatise**: the pre-activation is simply a second activation of the active system; the turn does not
  end. Accepted as built.
- **Support for the Throne vs Absol VP loss**: a plain VP loss, tokens untouched (T-0119).

## Follow-ups from 2026-12-06 day session

- T-0129 nits (after `1e82021`): Splicer passes `:damaged` for a hurt pick but a plain key (not `:undamaged`) for an
  undamaged one, so an "undamaged" pick accepts a damaged ship; the damaged/undamaged negative test should assert
  the target-check message, not a `plan_losses` error; the shield test is not a regression test.
- T-0128 (after `5743217`, blocker fixed, clean checkout green): regression tests still missing for the Plenary in
  Build Defenses / Construct Massive Cities (`_p_structures`), Experimental Battlestation firing from a Plenary, and
  Magen Defense Grid; the Sarween test parks the Plenary on a home planet; `winnu.py:91`, `reactions_tactical.py:138`,
  `arborec.py:290` keep official structure tuples.
- Tyrant's Lament full immunity (anomalies — user decision 3 in T-0128 —, action cards, own faction abilities and
  technologies) and Plenary Orbital "cannot be affected by opponent's action cards": needs per-unit immunity points.

## Follow-ups found during the night

- New ticket needed: `tyrantslament` and `plenaryorbital` are missing from `unit_catalog.PLACEMENT_BY_BASE_TYPE`,
  so combat/fleet code does not treat Tyrant's Lament as a ship and base-type checks do not treat Plenary Orbital
  as a space dock — neither relic unit is really playable until fixed.
- Partial cards (table above) need their missing mechanics: structure hit assignment (GLS), hit to an undamaged war
  sun (PWS2), land infantry along the path (Claire Gibson), proponent/dissenter override (Confusing Legal Text),
  flagship ability copy (Assail), several borrowed actions per reveal (Enervate), production placement field
  (Integrated Economy), "would be destroyed" step (X-89), "would exhaust" window (Maw of Worlds), at-any-time relic
  route (Lightrail), per-unit action-card immunity (Plenary Orbital, Tyrant's Lament), relic instead of scoring
  (Minister of Antiquities), status-phase deal control (Minister of Policy).
- Hyper Metabolism vs other "ready a technology" effects: settled in T-0111 review fixes (pay or not a target).
- Frontend: `ObjectiveSpendForm` has no `planet_traits` branch for PAX Diversify Research (T-0108); no sprite for
  the Crown of Thalnos roll entry (T-0121).
- Support for the Throne vs VP lost to Absol agendas — decided 2026-12-06: plain VP loss, tokens untouched (T-0119).
- Builder debris in the repo root, never staged: `paxdump*.txt`, `tmp_pax_debug.py`, `own.patch` — delete after
  checking they are not needed (`tmp_cmd_scan*.py` belong to another session).
