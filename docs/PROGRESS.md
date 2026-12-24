# Project Progress — Custodian Engine

Work status between sessions: the stage table, next steps and the newest blocks. Every finished block adds
a short section at the end. Older blocks: `archive/PROGRESS_ARCHIWUM.md` (grep only). When this file passes
40 KB, move its oldest blocks there.

> **Current stage: the AI bot** (`bot/PLAN.md`, tickets T-0007 to T-0013). The referee engine covers all official
> factions and cards; coverage: `POKRYCIE_HOOKOW.md` (generated).

## Engine Stage Status

| Stage | Scope | Status |
|---|---|---|
| Phase 1 | Digital board + God-Mode (data, map, setup, editing, Undo) | ✅ completed |
| F0–F18 | Migration to `ti4_web` frontend + player panels + God-Mode UI + Tactical Window / Player Command Banner | ✅ completed |
| E1–E2 | Phases + turn order + strategy phase | ✅ completed |
| E3 | Tactical action (activation, batched movement, flight replay, Space Cannon, combat, invasion, production) | ✅ completed |
| E4 | Component control (exhaust/refresh) + RMB menu | ✅ completed |
| S | Strategy cards 1–8: primary + secondary (`core/strategy_cards/`) | ✅ completed |
| E8 | REFEREE engine: rule validation + timing windows (T1–T9 + reaction pacing, AFK decay, component mutes) | 🔧 in progress (0 open ruling gaps, 0 unemitted discrete events) |
| C | Central points C1–C9 (architecture guard) | ✅ completed |
| H1–H3 | Hooks: registry, MODIFY/PERMIT/FORBID points, coverage report (703 hooks) | ✅ completed |
| H1b | Reactions with rewind: hold-play (Sabotage) + hold-rewind (HOLD) | ✅ (RULES.md 53.6, 53.7) |
| H4 | Action cards: ACTION + window reactions + drag-from-hand | ✅ 142/142 |
| — | Relics (23/23 active), general technologies (33/33), objectives (80/80 automatic) | ✅ |
| E6 | Agenda phase (voting, tie-breaking, laws); agenda effects | ✅ full phase + official deck effects (50/50); ⬜ Absol (13+60) |
| H5 | Factions: abilities, leaders, PNs, breakthroughs, faction techs | ✅ **all factions** (Waves 1–4 ✅ incl. Ral Nel and Firmament/Obsidian; techs 98/102, leaders 100/102, abilities 73/73, PNs 39/40, breakthroughs 31/31, units 78/90 - `POKRYCIE_HOOKOW.md`) |
| — | Exploration cards & Galactic Events (0/20) | ✅ Exploration (80/80); ⏸️ Galactic Events (0/20, deferred) |
| N | Network: N0 `actor_id` ✅, N1 tokens ✅, N2 projection ✅, N3 saves ✅, N5 part 1 ✅, N4 per-game lock ✅ | ✅ |
| QA | pytest-xdist/testmon, ruff, mypy --strict, E2E Playwright (solo + host/guest), ruling coverage guard | ✅ |

**Next steps (order):**
1. **AI Bot (`docs/bot/PLAN.md`):** the open bot tickets in `docs/tickets/` (algorithm contract, arena, seat autonomy, greedy bot), then B6 (fast state) and the algorithms.
2. **Gaps & audit:** ruling debt (`tests/rulings_debt.json`); `rulings_status.json` has 0 `gap` entries and `OKNA_CZASOWE.md` 0 unemitted discrete events (2026-11-30).
3. **Deferred (user decision 2026-11-27 — not doing for now):** Galactic Events (0/20), Absol agendas (13+60), general binding deals, hyperlanes, global `cannot` arbitration / interleaved `REACTION` offers.
4. **Waiting for the user:** marks in the animation audit (`docs/ANIMATIONS.md` section 2); choices in `docs/plans/pax-karty.md`.

## 2026-12-23 - T-0881 end of turn wording

- Result: a new Activity fact `tactical_finished` says the tactical action ended, whether ships moved or none arrived, and which steps were skipped (only for the player's own and the bot's ways out, not for forced ends or undo). The first end-of-turn decision is headed "End of your turn" (or "End of <name>'s turn"), carries that sentence and opens only after the flight has landed. The seal reads "End of turn" and is not pressable while effects wait, gold "Finish turn" when only the expedition is left, and "End turn" as before; hints name the expedition where it is still possible and no longer promise the turn ends by itself. Desktop only (Attempt 2); Attempt 3 added the bot labels backend-only.
- Files: `src/core/activity.py`, `tests/test_activity.py`, `frontend/src/entities/data/activity.gen.ts`; `frontend/src/domains/offers/`, `domains/tutorial/`, `domains/game-shell/components/` (`ActivityPanel/describeActivity.tsx`, `GameScreen/Wheel.tsx`, `GameStatePanel.tsx`, `TurnControls/`); ticket `docs/tickets/T-0881-end-of-turn-wording.md` (Attempts 1-3).
- QA: the shared orchestrator run on both tickets above (pytest 372, Vitest 534 files / 4449 tests, Playwright 13, ruff/mypy/tsc/eslint clean); after the last backend-only change of this ticket, pytest 243 passed, ruff and mypy clean. The full pytest suite and `tests/engine` were not run.
- The backend needs a restart (`tactical_finished`). The user has not yet judged this in the running game. Known: running `solo-game` before `tactical-flow` in one Playwright run leaves the server in network mode and once stalled `tactical-flow` at Space Cannon.

## 2026-12-23 - T-0885 reaction window timing and sustain

- Result (`cb5ac74d`): reaction windows have no visible countdown. Solo there is no clock and the window waits for the person; in a network game each window closes at one secret moment (4 + 16u^3 s, combat 3 + 7u^2.5 s), and engine or declared passes never shorten it - only when every asked person has clicked Pass does it close sooner. "More time" adds 10 s once, also after an engine pass. Every Sustain now opens its own window before the next Direct Hit ("Use one shield and wait", shown only with 2+ hits left). The window-length settings, their endpoints and AFK strikes/auto-pass are removed; old saves and lobby drafts carrying the retired settings still load.
- Files: `docs/rules/R54.md` (54.10-54.15) and `R53.md`; `src/core/reaction_window.py`, `reaction_pause.py`, `card_hold.py`, `game_state.py`, `visibility.py`, `cooperative.py`, `battle.py`, `hooks/reactions_combat.py`; API routers/settings/web-data; frontend probes `release` once a second and asks for more time when picking up a card, with the settings controls removed.
- QA (orchestrator check on the final code): pytest 1014 passed, ruff and mypy on src and tests clean, tsc and eslint clean, Vitest 218 files / 1896 tests passed. Not run: the full pytest suite on the final code (batch run of queue step 2) and Playwright.
- The backend needs a restart (routes removed, new state fields). The user has not yet seen this in the running game.

## 2026-12-24 - T-0894 own interface sounds

- Result (`5e5e591b`): the game uses its own 14 quiet interface sounds from `assets/extra/sfx/ui/`, one per action: a click, a toggle, a confirm, a cancel, a select, an error, a hover only on enabled main buttons, and at most one cue per batch (`turn` > `tech` > `activate` > `confirm` > `draw`). Window open/close and duplicate toggle clicks add no second sound; the old synth, sound sets, candidates and their controls are gone, and `/dev/sounds` lists the 14 sounds plainly. The approved WAVs ship byte-for-byte; click rules pick `data-sound` first, then cancel label, toggle (direction from the pre-click state), select, main button, click; `CHANNEL_TRIM.ui` = 1.
- Files: `assets/extra/sfx/ui/` (14 WAVs) and `scripts/render_ui_sounds.py`; `frontend/src/shared/audio/{uiSounds.ts,audioEngine.ts,audioSettings.ts,audioManifest.ts,AudioDirector.tsx,voiceCues.ts}` and their tests; `frontend/src/ds/{buttonClass.ts,overlays.tsx}`, `frontend/src/pages/DevSoundsPage.tsx`, `frontend/src/domains/battle/battleSound.ts`, `BottomHandDock/{BottomHandDock,HandCard}.tsx`, `GameScreen/{MyCard,ScreenMenu,StrategyPick,Wheel}.tsx`, `TurnControls.tsx`, `ActivationConfirm.tsx`, `TechnologyOverlay.tsx`, `StrategyCardPicker.tsx`, `RelicRevealWatcher.tsx`, `councilMotion.tsx`, `AbilityPrompts.tsx`; deleted `uiSynth.ts`, `uiSynthRecipes.ts`, `uiSoundFiles.ts`, `soundSets.ts`, `devStorage.ts`, `uiSoundLevels.json`, `scripts/ui_sounds.py` and their tests; `src/api/routers/{audio.py,battle.py}`, `tests/test_audio.py`, `tests/test_battle_sounds.py`.
- QA (orchestrator): both reviews APPROVE after three rework rounds (two by the builder, the last by Opus). pytest 16 passed; ruff, mypy, tsc and eslint clean; `npm run build` ok; Vitest on `shared`, `pages`, `battle`, `ds`, `agenda`, `relics`, `technology`, `game-shell`, `map`, `offers`, `setup/preview` 2683 passed, 5 failed. The five are in `CouncilMessages.test.tsx`, come from the uncommitted T-0886 in the same checkout (`useActivityContext` in the reaction banners) and are fixed there. Not run: Playwright, the full pytest suite. The loudness in the running game has not been checked by ear yet.
- The backend needs a restart (manifest key `ui` removed). The user has not yet tried it in the running game. Known leftover: a refused "Skip phase" or a refused switch gives no `error` sound (plain requests do not pass the global error cue).

## 2026-12-24 - T-0887 Hold returns to a closed window, Undo reaches through bots

- Result (`9e20aab1`): Hold offers a reaction window that closed on its timer without a play (shown as "Window: <label>"), still stops at a window with a play, and its candidate list opens fast with a large hand (17.0 ms median / 23.7 ms max on a copy of a 107-card save, was 601 ms median / 3773 ms worst at 113 cards). Solo, one Undo takes back the player's last step plus the bot moves and the end of the turn after it (the answer names them, e.g. "Take back your last step and 3 bot moves"); network Undo stays own steps only, but an empty closed window or pause bookkeeping (own or others') no longer blocks. Dice, draws, played cards, phase changes and reveals still stop Hold and Undo, with the anti-cheat check kept for every crossed step. No verdict cache: one consistent store read, with a retry on a concurrent branch.
- Files: `docs/rules/R44.md` (44.7), `docs/rules/R53.md` (53.7); `src/core/{hold_rewind.py,action_cards.py,player_undo.py,event_store.py}`, `src/api/routers/{hold.py,player_undo.py}`, `src/api/schemas/cards.py`, `src/api/state_service.py`; `frontend/src/api/useActionCard.ts`, `frontend/src/domains/game-shell/components/BottomHandDock/{HoldControls,UndoControls}.tsx` and their tests; `tests/test_hold_rewind.py`, `tests/test_player_undo.py`; ticket.
- QA (orchestrator): both reviews APPROVE after three rework rounds. pytest 293 passed, 3 failed; ruff and mypy clean on `src tests`; tsc clean; Vitest 244 passed. The three failures are in `test_queued_plays.py`, older than this ticket (T-0885 took the passer out of the public history label) and corrected in T-0886, which is still in progress. The orchestrator's own probe: 23, 24, 25 and 40 moves network and 63, 64, 65 and 90 moves solo, one Undo takes back exactly one move; another player's newest step is refused. Not run: full pytest suite, `tests/engine` beyond `test_bot_runner.py` and `test_parity_components.py`, Playwright.
- The backend needs a restart (new response fields and router logic). The user has not yet tried it in the running game. Known leftovers: the poll on a 25 MB save still takes up to about 124 ms max (median 14-29 ms per seat, measured on copies), and the three `test_queued_plays.py` failures belong to T-0886.

## 2026-12-24 - T-0896 bot move list gaps

- Result (`96fcbd94`): the bot's legal move list now includes sensible moves it left out: single-planet votes per influence value, cargo choices for a large mixed fleet, every retreat token pool plus a second cargo, "follow" after Perfect Synthesis using a pool from the command sheet with empty reinforcements, and production payable with commodities when the permission allows. The bot gets correct moves to choose from; it does not choose better - greedy and its parameters are unchanged, and five known weaknesses stay strict xfails for T-0899. Core stays the referee: `core.strategic_action.secondary_payment_options` is the one public payment answer, movement variants are validated before the cap, retreat uses the read-only `core.retreat.validate_retreat` and `BattleRetreat` gained `ion_storm_token`, and a mandatory production grant always gets an answer. `docs/rules/R62.md` 62.25 (d) was corrected so only a passive bot seat never opts in (65.9).
- Files: `docs/rules/R65.md` (65.8/65.9 wording), `docs/rules/R62.md` (62.25 d); `src/core/{strategic_action.py,retreat.py,economy.py}`, `src/engine/{legal.py,legal_strategy.py,legal_tactical.py,actions_tactical.py}`, `src/api/bot_http.py`; `tests/engine/{test_legal_choices.py,test_legal_windows.py,test_actions_parity.py,test_greedy_positions.py}`, `tests/test_retreat.py`, `tests/test_strategic_action.py`; ticket.
- QA (orchestrator): both reviews APPROVE after three rework rounds. The `## QA` files plus `test_actions_parity.py`, `test_bot_runner.py`, `test_strategic_action.py` and `test_tickets.py`: 268 passed, 5 xfailed (the five known weaknesses of `greedy`, for T-0899); ruff and mypy clean on the touched areas. No arena, no fuzz, no whole bot games. Not run: full pytest suite, Playwright.
- The backend needs a restart for a live game to pick the change up (no new routes or state fields). The user has not yet tried it in the running game. Known leftovers: the five greedy positions are strict xfails for T-0899.

## 2026-12-24 - T-0886 reaction windows say what happened, T-0899 greedy prices fights, home, votes and tokens

- T-0886 (`1346c4b0`): a reaction window now says who did what and where ("Letnev sustained damage on a Dreadnought in Mecatol Rex"), lists the viewer's playable cards with their full catalogue text, adds an "If you pass" line, and shows the last 3 important events without a click (passes and technical entries left out). About 4 s after the close a notice that takes no clicks says how it ended (the card played and by whom, the canceller, or that nobody reacted) and does not repeat on an Undo or Hold rewind. A landing on several planets names only the system, never a guessed planet. The sentences come from public facts; another player's or a spectator's payload holds none of your playable card names.
- Files: `src/core/{game_state,reaction_pause,card_hold,reaction_window,queued_plays}.py`, `src/core/hooks/{reactions_sabotage,factions/xxcha,factions/empyrean}.py`, `src/api/web_game.py`, `frontend/src/entities/data/types.ts`, `frontend/src/state/appStore.ts`, `game-shell/components/BottomHandDock/{windowStory,reactionWindowParts,reactionPlayables,ReactionPauseBanner,HeldPlayBanner,BottomHandDock}*`, `ActivityPanel/{RecentActivity,activityFilter}*`, `PhaseNoticePanel.tsx` + tests; ticket `docs/tickets/T-0886-reaction-window-information.md`.
- T-0899: greedy now prices what it used to ignore. A fight still open when the simulation stops is judged by the `core.combat_odds` chances (a side likely to lose counts as having lost that share of its fleet, a drawn zone half). A stronger enemy fleet beside its home counts, only for the deciding seat and never for rivals (user decision 2026-12-24). An agenda vote is judged after the agenda resolves, the seats still to act taking a safe default and a forced voter its required vote, and an open window in the play-out is passed (including the solo pause). A built ship is worth slightly more than its cost, and it buys a command token with 6 spare influence. Weights in `engine_config.json`: `fleet` / `ground_forces` 0.3 / 0.15 -> 1.4, `technologies` 3 -> 17, `relics` 8 -> 20, `objective_progress` 20 -> 25, `planets` 2.0 -> 1.9 (plus flat 1 per planet), `exhausted_planets` -1.0 -> -0.9, `command_tokens` 2.0 -> 3.5 and pools only, new `home_threat` 8.0, `combat_draw_share` 0.5 and `agenda_earlier_spend_share` 0.25 in the config. The vote position now expects its own outcome (Minister of Antiquities gives the relic) and the stronger-fleet position only asks not to activate that system; all 20 positions pass 3/3 seeds, no strict xfail left.
- Files: `src/engine/{evaluate,simulate,compute}.py`, `src/engine/algorithms/greedy.py`, `assets/config/engine_config.json`, `docs/rules/R65.md` (65.8), `tests/engine/{test_greedy,test_greedy_positions,test_simulate}.py`, `tests/test_engine_evaluate.py`; ticket `docs/tickets/T-0899-greedy-judges-positions-better.md`.
- QA (orchestrator): T-0886 pytest of its ticket files plus queued plays, double submit, save migrations, reaction window, Xxcha and Empyrean 572 passed; ruff and mypy on `src tests` clean; tsc and eslint clean; Vitest game-shell, offers, agenda 1244 passed. T-0899 `## QA` plus `test_simulate.py` and `test_engine_evaluate.py` 168 passed; ruff and mypy clean. Not done for either: Playwright, the full pytest suite (the 1920x1080 look of the banners is T-0877).
- Builder trial: both tickets were started by Muse Ember 1.1, failed its rework rounds and were finished by Opus (the tickets label T-0886 attempts 4 and 5 and T-0899 attempt 5 Opus; the handoff records Muse's three failed attempts on T-0899). User decision 2026-12-24: the builder stays Muse Ember and both reviews run on Opus. T-0886's review leftovers are step 6 of T-0901.
- The backend needs a restart for both (new `facts` / `lastWindowResult` payload and state fields; the live bot reads the weights at process start). The user has not tried either in the running game.
- Next: T-0902, then the full pytest run of queue step 2.

## 2026-12-24 - T-0902 auto payment wastes less

- Result (`93495309`): Auto in production, research, objectives, Leadership and paid exploration (PAX Preservation of Historical Sites) exhausts the planets that lose the least - cost 4 from 3, 3, 2, 2, 1 loses nothing. Trade goods pay only what the planets cannot cover, and with a trade good worth 2 (Mirror Computing) no planet is spent for nothing. One shared `core/payment.pick_payment` with a front end mirror `utils/pickPlanets.ts`; the research view sends `symbol_sources` (technologies, specialty planets, Brother Omar, the PAX Quantumcore), not shown yet (T-0878).
- Files: `docs/rules/{R30,R33,R51}.md`; `src/core/{payment,production,objective_payment,exploration,strategy_cards/technology}.py`; `frontend/src/utils/pickPlanets.ts` (new) + test, `ProductionPanelBody.test.tsx`; ticket.
- QA (orchestrator, once): pytest 589 passed (the ticket's list plus `test_pax_agendas_4`, `test_relics`, `test_offer_inputs_structure`, `test_rulings_mentak`); ruff and mypy on `src tests` clean; tsc and eslint clean; Vitest 331 passed. Not run: Playwright, the full pytest suite (see T-0903 below).
- Builder trial: Muse Ember 1.1 built it in one rework round plus a small finish; the Opus review found one real bug (a planet spent for nothing with a trade good worth 2). Leftovers are in the backlog of `docs/tickets/QUEUE.md`: the other largest-first pickers, `mixed_spend_plan`, Psychoarchaeology in the second research.
- The backend needs a restart (`payment.pick_payment`, `symbol_sources`). The user has not yet tried it in the running game.

## 2026-12-24 - T-0903 three architecture guards, step 2 closed

- Result (`a02ebd48`): the first full pytest run of queue step 2 was red in three guards. Undo now asks `core/bot_seat.is_bot_seat`, `greedy` readies vote planets through `exhaust.ready_planets(..., announce=False)`, and the Activity guard names the two retired actions. No rule of the game changes; the bot counts The Triad spent on the last vote as ready again.
- Files: `src/core/{bot_seat,player_undo,exhaust}.py`, `src/engine/algorithms/greedy.py`, `tests/engine/test_greedy.py`, `tests/{test_activity_contract,test_bot_seat}.py`; ticket.
- QA (orchestrator): ticket list 438 passed; ruff and mypy on `src tests` clean; full pytest 12742 passed, 112 skipped, 0 failed (1505 s). Not run: Playwright.
- Builder trial: Muse Ember 1.1 needed one rework round. Both Opus reviews found the same real bug: the simulated readying ran Checks and Balances and readied planets nobody had spent.
- The backend needs a restart for the bot to pick it up. The Checks and Balances hook itself is in the backlog of `docs/tickets/QUEUE.md`.

## 2026-12-24 - T-0876 no icons in text

- Result (`560a19cc`): icons, emoji and arrows that stood in for words are gone from the whole game (messages, chips, hints, die results "7 to 6", backend option labels " to " instead of "->"); icon buttons, faction, unit and technology symbols, score token faces and achievement medals stay. In the lobby the word "Speaker" stands by the hex instead of a crown. Guard `frontend/src/styles/noPictograms.test.ts` also catches escaped characters (JS, HTML, CSS); rule in `frontend/src/ds/STYLE.md`.
- Files: 148 files, mostly `frontend/src`; backend labels in `src/core/hooks/` and `src/core/offer_inputs.py`.
- QA (orchestrator): pytest 358 passed; ruff and mypy on `src/core` clean; tsc and eslint clean; Vitest 4417 passed; build green; Playwright milty-draft 3 passed. Not run: the full pytest suite (runs at the end of step 3).
- Builder trial: Muse Ember 1.1, three attempts and a closing list; it first removed too much (score token faces, medals), missed spots, and once deleted a CSS rule in use as "dead"; reviews caught all of it (first two rounds on Opus, the last on DeepSeek V4.1 Flash, to which reviews returned on 2026-12-24 by user decision).
- Icons in the windows of T-0877 and T-0878 were left to those tickets (skipped list in the ticket). The backend needs a restart for the labels. The user has not tried it in the running game.
- Next: T-0900 (in review), then T-0901.

## 2026-12-24 - T-0900 faster simulated moves

- Result (`56287890`): one simulated move of `greedy` costs about 4 to 5 times less CPU time with the same result (median 526.78 ms before; 105.68 ms in the builder's final bench, 128.38 ms in the orchestrator's on a machine loaded 27-50 %; goal was 3x). Two caches in `core/rules_hooks.py`, the hook index by point and `covered_components`, live in one epoch object that every registration replaces; a hook memo scope in `movement._auto_route`. No rule and no bot decision changes: 60 of 60 compared cases gave the identical order of moves.
- Files: the ones in the commit (src/core/{rules_hooks,movement,reaction_pause}.py, src/arena/bench.py, tests/test_rules_hooks.py, tests/engine/{test_simulation_speed_parity,test_simulate}.py, docs/bot/{ARENA,PLAN}.md).
- QA (orchestrator): pytest 1616 passed (ticket list, layer guard, PAX catalogue guard, variants, hook coverage); ruff and mypy on src tests clean; bench run. Full pytest suite: 12758 passed, 112 skipped, 0 failed (824 s). Not run: Playwright.
- Builder trial: Muse Ember 1.1, two attempts and a closing list; attempt 1 had an index that was not safe with threads and six overlapping guards (found by the Opus reviews), attempt 2 is one simple mechanism; the DeepSeek reviews found a thread test that compared empty lists; the orchestrator's QA found 6 mypy errors in a new test.
- The backend needs a restart.
- Next: T-0840. T-0901 waits for the director's ticket on reactions in the Decisions panel. New ticket T-0905 (Nekro takes its 3 command tokens without the technology tree, user decision 2026-12-24).