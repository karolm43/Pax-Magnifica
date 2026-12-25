# Ticket Queue

Open work only. Finished rows, old order lists and block notes are in `QUEUE_HISTORY.md` (cleaned up 2026-12-23, user decision); nothing
there is a current instruction.

## Standing rules

- **v1 = official content only.** PAX is v1.1 and informational in `docs/audit/GATE.md`. Missing for v1: the queue below, the wider bot run
  (T-0830 step 3) and the user's own playtest of a full game (gate row F).
- **Designer authority.** The designer owns the look of the whole frontend and may fix visual defects outside the ticket (listed in `## Result`). Not
  allowed: behaviour, requests, backend, the z-index order, files of another running ticket. One designer at a time; the user judges the running game
  before tests and reviews. Exception (user, 2026-12-25): T-0148 runs beside the Opus designer, in its own worktree.
- **Models (user, 2026-12-25, in the night: the Claude usage runs too fast)**. This wins over the defaults in `.opencode/agents/`, `AGENTS.md` and `README.md`; pass the model with every start:
  - builder `opencode-go/deepseek-v4.1-flash#high`; both reviews `opencode-go/muse-ember-1.1#high`; designer `claude-agent/opus#high` and T-0148 on Astra as before.
  - builder `claude-agent/opus#high` for a heavy ticket, or when the cheap builder does not manage (two failed rework rounds); if that fails too, the ticket is `blocked`. The orchestrator counts as heavy: T-0884, T-0895 (server security), T-0908, T-0890, T-0891, T-0892 (reaction windows, hidden cards).
  - When DeepSeek or Muse Ember is out of limit (user, 2026-12-25): that work goes to `claude-agent/opus#medium`, and the report says so.
  - T-0919, T-0889, T-0907 and T-0841 were already running on `claude-agent/opus#medium` and finish there.
  - The orchestrator reads risky hunks before the reviewer's verdict and notes in `## Result` what the review missed or got wrong.
- **Astra trial (user, 2026-12-25)**: T-0148 goes to `designer` with the model `openai/gpt-6.3-astra#high`, nothing else does. Worktree `..\pax-anim-lane` (branch `anim-lane` from `main`);
  before the start: `npm install` in `frontend/`, and the graphics with `uv run python -m src.audit.sync_assets --from <main>\assets`. The orchestrator notes the start, the end and the number of rounds, so
  that the user can compare it with Opus. If the model cannot be reached, stop this lane and tell the user, do not replace it with Opus.
  **It has full artistic freedom (user, 2026-12-25)**: the art rules of the repository do not bind it. Reviewers and the orchestrator check only that the game works (right moment, right place, never stuck,
  readable code, tests); they send nothing back because of taste, tone, motif, tier or style. Only the user judges the look. The brief adds no limits that are not in the ticket.
- **Free hand (user, 2026-12-24)**: the orchestrator may add tests, change tickets and write fix tickets for bugs that were found, and run full checks (`README.md`, `### Wider checks`). Tickets about reaction windows, hidden cards or
  privacy (T-0888, T-0890, T-0891, T-0892, T-0908) go to `builder` on Opus High, never to a cheaper model. Rules without a source, pushing and long bot games still need the user.
- **Desktop only.** No phone work and no phone checks.
- **Never touch the user's running game** (:8000, :5173, `saves/`); work on copies. Say so when a backend restart is needed.
- **Worktree** `..\pax-game-screen-proto` (branch `ui-refactor`): no reset, clean, stash or branch switch. Merge `main` into it before a designer starts.
- **Test budget (user, 2026-12-23)**, `README.md` `## Test budget`: Playwright once at the end of a ticket, reviewers run no tests, the full pytest
  suite before the commit of every ticket that changes `src/` (user, 2026-12-24). It wins over older wording in a ticket.
- **No long bot games (user, 2026-12-23)** until `greedy` is checked and improved: no arena or fuzz run over whole games, only the short runs a ticket
  names. The check is the set of positions from T-0896, the improvement is T-0899. After T-0899 the director asks the user before the first long run.
- **Line numbers in a ticket move.** The orchestrator checks them just before the ticket starts; known to be old: T-0841, T-0876, T-0884, T-0888, T-0890.
  When a ticket's prose and this file disagree about dependencies, this file wins.
- Reactions move to the Decisions panel (`docs/plans/notices-and-decisions.md`, T-0907..T-0909); T-0890 and T-0891 wait for T-0908.
- **The user is back at the computer (2026-12-25)** and judges designer tickets in a running preview: give the address and 4 to 6 final shots (2560x1440) in the chat. Collect all remarks of one
  look into one round, the user finds the design rounds too slow.
- The user has not yet judged the cut in the war sun sound (T-0904).
- **Bugs older than the ticket (user, 2026-12-24)**: they are not fixed in the ticket and do not block it. The reviewer lists them under `Older bugs`; the orchestrator puts them into the backlog with
  `file:line`, the director makes tickets of them. Exception: the ticket itself makes the old bug worse or cannot work without the fix.
- One e2e, full pytest or arena run at a time. `cardLore.ts` and `paxLore.ts` belong to the user.

## User's verdicts (2026-12-25, after the night)

- **The night run is over.** Its rules no longer hold: the user judges every UI ticket in a running preview before tests, reviews and merge; questions go to the user again.
- T-0148 part 2: accepted. Next: merge `main` into `anim-lane`, reviews without findings about taste, full run, merge.
- T-0882 and T-0918: accepted; ordinary unit boxes keep their steel lines. The one fault, the colour picker of a seat, is point 6 of T-0924.

## Order

**The UI is finished first (user, 2026-12-25)**, then the game is made stable, then everything else. Lanes run at the same time, each in its own worktree; the backend lane never
holds up the UI lane. Everything the rows below depend on and that is not in the table is done (`QUEUE_HISTORY.md`).

| Step | UI builder | Designer (Opus) | Backend lane | Animations (Astra) |
|---|---|---|---|---|
| 1 | T-0926 and T-0905 side by side, each in its own worktree | T-0925 | T-0921 | T-0148: reviews and merge |
| 2 | T-0924 as soon as T-0921 is merged (same files), then T-0911, T-0922 | T-0909 as soon as T-0926 is merged and T-0925 is accepted | - | - |
| 3 | - | T-0866 | - | - |
| 4 | **The UI is closed**: the whole `npm run e2e` once again. The user plays a full game on the new screens; the director writes the stabilisation tickets from it and from `docs/audit/hidden_bugs/REPORT.md` | | | |
| 5 | T-0890, T-0891, T-0892, T-0893 | - | T-0844 | |
| 6 | T-0830 step 3 after the long-games rule above is lifted | | | |

At the start of step 1 the whole `npm run e2e` runs once in `..\pax-t0877` after merging `main`: the 14 tickets of the night were never tested together. A bug of the game becomes a fix ticket; the lanes do not wait.

Friends play online only after T-0884, T-0895, T-0921 and T-0844. The creator of a table keeps full host rights while the user is testing (user, 2026-12-23). Specs: `docs/plans/reaction-windows.md` (T-0885..T-0887, T-0890..T-0893),
`docs/plans/promises-and-deals.md` (T-0888, T-0889, T-0866), `docs/plans/ui-refactor.md` (designer tickets), `docs/plans/online-beta.md` (T-0840, T-0841, T-0844, T-0884), `docs/plans/bot-architecture.md` (T-0896..T-0900), `docs/plans/battle-flight.md` (T-0904), `docs/plans/notices-and-decisions.md` (T-0906..T-0909).

## Active Queue

Paths: `GS/` = `frontend/src/domains/game-shell/components/GameScreen/`, `BHD/` = `.../BottomHandDock/`, `TC/` = `.../TurnControls/`, `AP/` = `.../ActivityPanel/`.
Two tickets run side by side only when their files are disjoint.

| Ticket | Owner | Depends on | Owns (files) | Status |
|---|---|---|---|---|
| T-0921 an admin at somebody else's table is an ordinary player, not a second host, and sees no hidden cards | builder | T-0895; before T-0844 | `src/api/{app,seats,actor}.py`, `src/api/routers/{network,tables,lobby_milty}.py`, the places in `frontend/src/domains/{network,account}/**` and `frontend/src/pages/**` that read `host` + tests | open |
| T-0922 the "Report a bug" window opens at once, the picture follows (found by T-0920) | builder | T-0920; not beside T-0908 | `frontend/src/domains/bug-report/**` | open |
| T-0924 small faults before the game: ships cover the suggested colours in the colour picker (user, 2026-12-25), pictures wait for the preload, the start screen jumps, ships without numbers, custom clock, a seat that changes hands | builder | T-0882; not beside T-0921 | `frontend/src/pages/StartScreen*`, `frontend/src/domains/setup/**`, `frontend/src/domains/account/AccountScene*` | open |
| T-0926 Activity beside the map says which exploration card was drawn and what else happened; the card of an Ingress token no longer flickers (user, 2026-12-25) | builder | T-0907, T-0908; before T-0909, beside T-0905, T-0921 and T-0925 | `GS/Log*`, `AP/**`, `frontend/src/domains/game-shell/components/Notifications/notices*`, `frontend/src/domains/map/components/Token*`, `frontend/src/ds/overlays*`, `frontend/src/shared/ui/SmoothPopover*`, `frontend/e2e/popover-scale.e2e.ts`, `src/core/{offers,activity}.py`, `tests/test_activity.py`, `tests/factions/test*_yssaril.py` | open |
| T-0927 a click on a system opens the small menu again (Activate system / System details), outside your turn only System details (user, 2026-12-25) | builder | T-0867; beside T-0905, T-0921, T-0925, T-0926 | `frontend/src/domains/map/components/{ActivationConfirm,MapTile}*`, `frontend/src/domains/map/useConfirmAndActivate.ts`, `frontend/src/shared/ui/ContextMenu/**`, texts in `frontend/src/domains/tutorial/**`, `frontend/e2e/{tactical-flow,move-ships}.e2e.ts`, `docs/UI_DECISIONS.md` (b) | open |
| T-0928 Ahk Ravin transports units with the swapped ships, in a window that says what to do (user, 2026-12-25, serious) | builder | beside T-0905, T-0921, T-0925, T-0926, T-0927 | `src/core/hooks/factions/crimson.py`, `src/core/offer_inputs.py`, `frontend/src/domains/offers/{UnitMovesField,DecisionFields}*`, `frontend/src/domains/map/components/hooks/useUnitDrag*`, `frontend/src/domains/map/components/{UnitStack/**,MultiSelectHud*}`, `tests/factions/test*_crimson.py` | open |
| T-0929 the explorer draws and sees every exploration card (one Draw per planet, the card stays open to read), and no thin red strip in the invasion before it (user, 2026-12-25) | builder | T-0148 merged (its worktree is free then); beside T-0926 and T-0928 | `src/core/exploration.py`, `frontend/src/domains/exploration/**`, `frontend/src/domains/invasion/InvasionPanelBody*`, `frontend/src/domains/game-shell/components/TacticalActionWindow/**`, `tests/test_exploration.py`, `docs/plans/notices-and-decisions.md`, `docs/UI_DECISIONS.md` (g) | open |
| T-0930 the status phase stops at the revealed objective until "Continue"; no hand icon in the question about passing (user, 2026-12-25) | designer | T-0927 merged (its worktree is free then); not beside another change of the status phase panel | `frontend/src/domains/game-shell/components/StatusPhasePanel/**`, `TC/{TurnDialogs,TurnControls}*` (icon only) | open |
| T-0905 Nekro takes its 3 command tokens in a plain window, not in the technology tree (user, 2026-12-24) | builder | T-0877, T-0878, T-0900, T-0908, T-0916 | `docs/rules/R62.md`, `src/core/{technology,research_offer}.py`, `src/core/strategy_cards/technology.py`, `src/engine/{legal,legal_strategy}.py`, `frontend/src/domains/technology/**`, `frontend/src/domains/strategy/cards/Technology.tsx`, `frontend/src/domains/offers/{ResearchOfferOverlay,TechPickField}.tsx`, `tests/factions/test*_nekro.py` | open |
| T-0911 the second research in one window shows what the engine really accepts | builder | T-0905, T-0910; no other builder in `frontend/` beside it (T-0909 may run) | `src/core/strategy_cards/technology.py`, `src/api/routers/strategy.py`, `frontend/src/domains/strategy/cards/Technology.tsx`, `frontend/src/domains/technology/techModel*` + tests | open |
| T-0148 review of the old animations and the frozen faction and relic signatures, on GPT-6.3 Astra | designer | part 1: -; part 2: T-0917 (beside any ticket; own worktree) | `KeyMoments/{signatureFx,heroBoardFx,heroBattleFx,keyMoments}*`, `KeyMoments/KeyMomentStage*`, `frontend/src/shared/ui/SignatureMarks/**`, `frontend/src/domains/map/components/layers/*Fx*`, `frontend/src/domains/battle/BattleSignatureFx*`, `frontend/src/pages/Dev{Fx,SceneFx}Page*`, `frontend/src/domains/battle/**` (look and flight; nobody else is there before T-0891), new files of its own, `docs/rules/R64.md` 64.5, `docs/ANIMATIONS_LORE.md` | open |
| T-0925 boxes side by side line up: the points under the map, Objectives, one look over the other pages; Player page: figure, command sheet, breakthrough, Army strength (user, 2026-12-25) | designer | T-0880; before T-0909 | `frontend/src/domains/objectives/**`, `frontend/src/domains/player/**`, `frontend/src/domains/game-shell/components/layouts/BoardHud*`, layout of other pages that no running ticket owns, `docs/UI_DECISIONS.md` | open |
| T-0909 look of the notice, the Decisions panel and Activity, as one piece | designer | T-0908, T-0925, T-0926; before T-0866, never beside another designer | `frontend/src/domains/game-shell/components/{Notifications,ActivityPanel}/**`, `GS/Log*`, look of `frontend/src/domains/offers/{AbilityPrompts,DecisionColumn,ReactionDecision}*`, `frontend/src/shared/ui/DecisionFrame/**`, `frontend/src/ds/STYLE.md`, `docs/UI_DECISIONS.md` | open |
| T-0866 transaction rebuilt: partner from portrait cards, give / get table with small real cards, promises with a text | designer | T-0878, T-0889, T-0909 | `TC/{TransactionModal,TradingTable,transactionItems}*`, `BHD/HandCard*`, `CouncilWindow.tsx`, `strategy/cards/Trade.tsx`, `offers/TransactionOfferPrompt*`, `frontend/src/domains/cards/**`, look of `PromiseCard/**` and of proposals in `frontend/src/domains/chat/**`, `frontend/src/domains/tutorial/targets.ts`, `+frontend/e2e/trades.e2e.ts` | open |
| T-0890 boosts: missing effects, Now and Later, an answer to every request | builder | T-0885, T-0889, T-0908 (parallel with T-0866) | `docs/rules/R54.md`, `src/core/cooperative.py`, `src/core/hooks/{planets_legendary,relics_actions}.py`, `src/core/hooks/factions/{firmament,ghost,l1z1x,xxcha,nomad,hacan,argent,sol,letnev}.py`, `src/api/routers/boosts.py`, `src/api/state_service.py`, `src/engine/{legal_social,actions_social}.py`, `frontend/src/api/useBoosts.ts`, `BHD/BoostsButton*`, `offers/AbilityPrompts*` + tests | open |
| T-0891 combat waits for the owner of The Crown of Thalnos | builder | T-0877, T-0885, T-0890, T-0908 | `docs/rules/R59.md`, `src/core/{battle,battle_rerolls,game_state}.py`, `src/api/{state_service,routers/battle}.py`, `src/engine/legal_components.py`, `frontend/src/domains/battle/{BattleRelicTools,BattleCenter,battleStatus}*` + tests | open |
| T-0892 Heart of Ixth on every die: one shared step between a roll and its effect | builder | T-0888, T-0891 | `docs/rules/{R53,R59}.md`, `+src/core/roll_step.py`, `src/core/{dice,battle,battle_rerolls,space_cannon,invasion_bombard,combat_bombardment,movement,fracture,game_state,activity,visibility}.py`, roll sites in `src/core/hooks/**` (table in the ticket), `src/engine/{legal_components,actions_components}.py`, `AP/describeActivity.tsx`, `tests/test_activity.py`, `+tests/test_heart_of_ixth.py`, `+tests/test_roll_step_guard.py` | open |
| T-0893 Heart of Ixth is used by clicking a die on the 3D table | builder | T-0892 | `frontend/src/domains/dice/**`, `frontend/src/domains/battle/{BattleRelicTools,BattleCenter}*` | open |
| T-0844 online beta end-to-end (two browsers, invite, table, game, bot cover) | builder | T-0840, T-0882, T-0884, T-0895; never with another e2e or CPU-heavy run | `scripts/e2e_server.py`, `frontend/e2e/fixtures.ts`, `+frontend/e2e/online-beta.e2e.ts` | open |
| T-0830 wider official bot run, 3 and 4 players (step 3, the rest is done) | orchestrator | T-0885, T-0890, T-0892; a fresh yes from the user; CPU alone | `fuzz_reports/**` (runs only), `docs/audit/2026-12-20/ROW_D_RERUN.md`, `docs/audit/GATE.md` | open |

## Backlog

Ideas without a ticket: date - what - who asked.

- 2026-12-25 - Before playing online with friends: a spectator of a network game counts as the first human seat on the map (`frontend/src/hooks/useViewerSeat.ts:30-34`, `MapTile.tsx:144`), so on that player's turn they see "Activate system"; whether the server refuses it was not tried. From the review of T-0927.
- 2026-12-25 - Before playing online with friends: a host who is kicked out of a running game keeps host rights without a seat and so sees all cards (read in the code, not tried); a host whose account is blocked in mid-game leaves the table to the host token, an admin can only close it. `docs/plans/online-beta.md:48` still describes the old admin rule. From T-0921.
- 2026-12-25 - Animations that never start because the engine writes no note, PAX only, from the review of T-0148: The Obsidian, drawing a secret (`src/core/hooks/relics_passive.py:239-252`, no `covers=`), and Lazax Gate Folding (`src/core/hooks/factions/winnu.py:510-560`; the screen also expects exactly one infantry, `keyMoments.ts:573`).
- 2026-12-25 - `docs/rules/R64.md` 64.4 has no row for several heroes with a board effect (Airo Shir Aur, the heroes of Argent, Muaat, Naalu, Saar, Yssaril and others); the counts in the header of `docs/ANIMATIONS_LORE.md` are old (135 ids now). From T-0148.

- 2026-12-25 - Left open by T-0908: during a protective pause the buttons around the wheel only change their text, they are not blocked; the docstrings in `src/api/routers/game.py:138` and `src/api/web_data.py:267` still say that a local game without a viewer is shown from the active player's side (now: the only person's).
- 2026-12-25 - Online tables, left open by T-0895: the link of a player whom the OLD code had already kicked after a link change looks like an invitation and works until the seat is rotated once more; there is no limit on many large bug reports sent in parallel (16 MB each); a part of a broadcast that failed waits for the next change at the table.
- 2026-12-25 - `frontend/src/domains/battle/manoeuvres.test.ts` ("nothing is sudden, and no hull leans further") runs into its 5 s in nearly every full vitest run on a loaded computer and passes alone; give it a longer timeout or fewer steps - orchestrator.
- 2026-12-25 - `tests/test_serve_public.py::test_port_readings_while_the_funnel_is_open[hiccups]` failed once in a full run on a loaded computer (one reading too few in 12 s), then passed four times; `manoeuvres.test.ts` runs out of its time in every full vitest run under load and passes alone in 8 s. Both need a wider limit or less work.
- 2026-12-25 - Hidden information, from the review of T-0915: while a Sabotage waits for Instinct Training, `held_play.counter.held_passed` still tells everybody who passed before (`src/core/visibility.py`, 54.11).
- 2026-12-25 - Agenda, from T-0915: under Representative Government the seats show all votes of a player instead of one (`agendaView.ts:53-58` ignores `singleVote`; the backend counts right). The projection of a state without players skips the redaction of reaction windows (`visibility.py:112-117`, `:162-167`); no real game gets there.
- 2026-12-25 - Solo and training games stay in network mode after the lobby (`StartScreen.tsx:140`, `trainingGame.ts:117-136`, `network.py:431`): the menu says "Network lobby open", the game can be found and watched in the LAN, and with `--no-bots` nobody can answer the windows of a bot seat. From T-0920.
- 2026-12-25 - Portraits, from T-0918: a faction without its own portrait file asks for up to four names that do not exist before the hero's picture is taken (`FactionBackdrop.tsx:39-50`, `factionLore.ts:1929-1937`). No official faction is affected.
- 2026-12-25 - Several ships moved in one flight plan are resolved leg by leg (`src/core/movement_batch.py:8-12`), so a Nomad mech that arrives in the first leg already counts for Memoria in the second, against ruling 5 of `F_nomad.md`. From the review of T-0917.
- 2026-12-25 - Rare failure under load: `tests/test_tables.py::test_close_timeout_logs_table_and_never_closes_store_under_a_writer` failed once in T-0907, then passed five times. Cause not looked for.

- 2026-12-24 - Objectives page, older than T-0880: with PAX objectives the row shows the official text but the PAX threshold ("Spend 8 resources." beside `3/12`; "Have your flagship or a war sun" beside `0/2`,
  `src/core/objective_progress.py:1714`). Seen in the T-0880 preview (`before/early-objectives-2560.png`); not checked whether a real game shows it too.
- 2026-12-24 - Privacy guard that never runs: `src/core/player_fields.py:90` `assert_classification_complete` has no caller in `src/` or `tests/`; `breakthrough_flipped` and `ground_ship_pool` are in neither list.
  No leak seen (T-0914 review). Fix: classify both, call the guard from a test.
- 2026-12-24 - Objectives page, older than T-0880 (its reviews): lost points (Mutiny, Political Censure) have no tile in the race, so the tiles do not add up to the score (`src/api/web_points.py:277`, `max(net, 0)`);
  the search for a discarded agenda, relic or objective does not open its pile unless `browseDecks` is on (`DeckInspector.tsx:206`, `CardbackModal.tsx:35`); `eliminated` is always false (`src/api/web_players.py:488`).
- 2026-12-24 - Battle, small and older than T-0904: a volley that waits (queued behind another, or for the war sun) is lost when the window is hidden and shown again
  (`frontend/src/domains/battle/useBattleFx.ts`, `seen` starts at the current length); the dice result stays visible. `DiceTray.tsx:122-131` repaints the glow of the hits about 33 times a second
  during the whole volley, 60 ms would do. From the reviews of T-0904; fits T-0882.
- 2026-12-24 - Rare failure without a known cause: `tests/engine/test_bot_runner.py::test_two_greedy_bots_play_a_round_in_worker_processes` ended three times (2026-12-24, in two full runs of 2026-12-25, a loaded computer) with "max steps" (3000 steps without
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
