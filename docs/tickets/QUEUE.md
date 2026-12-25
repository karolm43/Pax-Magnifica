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
  - builder `claude-agent/opus#high` for a heavy ticket, or when the cheap builder does not manage (two failed rework rounds); if that fails too, the ticket is `blocked`. The orchestrator counts as heavy: T-0884, T-0895 (server security), T-0908, T-0890, T-0891, T-0892, T-0932, T-0933 (reaction windows, hidden cards).
  - When DeepSeek or Muse Ember is out of limit (user, 2026-12-25): that work goes to `claude-agent/opus#medium` everywhere (builder, both reviews, `scribe`, `briefer`, `rulings`, `explore`), not to GLM first, and the report says so.
     **In force since 2026-12-25, 17:05**: the weekly limit of OpenCode Go (DeepSeek and Muse Ember) is used up. The user set the helpers in `.opencode/opencode.json` (`general`, `title`,
     `summary`, `compaction`) to Opus Medium at 17:25, because a long session died when it had to be summarised (T-0932). Every worktree has a copy of that file and its sessions read
     the copy, so the user copied it to all eight at 18:20. It stays uncommitted everywhere: **leave `.opencode/opencode.json` out of every commit** (no plain `git add -u`); when the limit is back: `git checkout .opencode/opencode.json` in main and in each worktree.
  - T-0919, T-0889, T-0907 and T-0841 were already running on `claude-agent/opus#medium` and finish there.
  - The orchestrator reads risky hunks before the reviewer's verdict and notes in `## Result` what the review missed or got wrong.
- **Astra trial (user, 2026-12-25)**: T-0148 goes to `designer` with the model `openai/gpt-6.3-astra#high`, nothing else does. Worktree `..\pax-anim-lane` (branch `anim-lane` from `main`);
  before the start: `npm install` in `frontend/`, and the graphics with `uv run python -m src.audit.sync_assets --from <main>\assets`. The orchestrator notes the start, the end and the number of rounds, so
  that the user can compare it with Opus. If the model cannot be reached, stop this lane and tell the user, do not replace it with Opus.
  **It has full artistic freedom (user, 2026-12-25)**: the art rules of the repository do not bind it. Reviewers and the orchestrator check only that the game works (right moment, right place, never stuck,
  readable code, tests); they send nothing back because of taste, tone, motif, tier or style. Only the user judges the look. The brief adds no limits that are not in the ticket.
  **After T-0148 (user, 2026-12-25)**: Astra also does T-0930, T-0931 and T-0949, beside the Opus designer. One limit for all its animations: **no text in an animation** (no words, numbers or captions).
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
- The cut in the war sun sound (T-0904) is accepted (user, 2026-12-25).
- **Bugs older than the ticket (user, 2026-12-24)**: they are not fixed in the ticket and do not block it. The reviewer lists them under `Older bugs`; the orchestrator puts them into the backlog with
  `file:line`, the director makes tickets of them. Exception: the ticket itself makes the old bug worse or cannot work without the fix.
- **Handoff for the director (user, 2026-12-25)**: when the tickets running now are closed (T-0909, T-0932, T-0944, T-0948, T-0949), `briefer` writes `docs/handoff/ACTIVE.md`, with the documentation problem from the backlog as the first point to talk about.
- **Fewer tests at once (user, 2026-12-25)**: tickets that are ready at the same time are merged into one lane and share ONE full run (pytest, vitest, build, their e2e), instead of one run each. While it runs, workers test only
  the files they changed, with `-n 2` / `--maxWorkers=2`; a worker never runs whole folders like `tests/factions` when the full run follows anyway. No GPU run and no timing beside a full run.
- One e2e, full pytest or arena run at a time. `cardLore.ts` and `paxLore.ts` belong to the user.

## User's verdicts (2026-12-25, after the night)

- **The night run is over.** Its rules no longer hold: the user judges every UI ticket in a running preview before tests, reviews and merge; questions go to the user again.
- T-0148 part 2: accepted, merged on 2026-12-25.
- T-0882 and T-0918: accepted; ordinary unit boxes keep their steel lines. The one fault, the colour picker of a seat, is point 6 of T-0924.

## Order

**The UI is finished first (user, 2026-12-25)**, then the game is made stable, then everything else. Lanes run at the same time, each in its own worktree; the backend lane never
holds up the UI lane. Everything the rows below depend on and that is not in the table is done (`QUEUE_HISTORY.md`).

| Step | UI builder | Designer (Opus) | Backend lane | Animations (Astra) |
|---|---|---|---|---|
| 1 | T-0926 and T-0905 side by side, each in its own worktree | T-0925 | done (T-0921) | done (T-0148) |
| 2 | T-0924 as soon as T-0921 is merged (same files), then T-0911, T-0922, T-0943 | T-0909 as soon as T-0926 is merged and T-0925 is accepted | T-0933 (after T-0905, T-0928) and T-0937 (after T-0905, T-0929) side by side; T-0935 | - |
| 3 | T-0934, then T-0940 (after T-0932), then T-0942; T-0948 as soon as T-0943 is merged, then T-0945 | T-0866, then T-0946 (after T-0934, T-0935, T-0945), T-0947, then T-0941 (after T-0940) | T-0932 and T-0939 side by side | - |
| 4 | **The UI is closed**: the whole `npm run e2e` once again. The user plays a full game on the new screens; the director writes the stabilisation tickets from it and from `docs/audit/hidden_bugs/REPORT.md` | | | |
| 5 | T-0890, T-0891, T-0892, T-0893 | - | T-0844; T-0936 | |
| 6 | T-0830 step 3 after the long-games rule above is lifted; T-0938 (PAX) | | | |

At the start of step 1 the whole `npm run e2e` runs once in `..\pax-t0877` after merging `main`: the 14 tickets of the night were never tested together. A bug of the game becomes a fix ticket; the lanes do not wait.

Friends play online only after T-0884, T-0895, T-0921, T-0932 and T-0844. The creator of a table keeps full host rights while the user is testing (user, 2026-12-23). Specs: `docs/plans/reaction-windows.md` (T-0885..T-0887, T-0890..T-0893),
`docs/plans/promises-and-deals.md` (T-0888, T-0889, T-0866), `docs/plans/ui-refactor.md` (designer tickets), `docs/plans/online-beta.md` (T-0840, T-0841, T-0844, T-0884), `docs/plans/bot-architecture.md` (T-0896..T-0900), `docs/plans/battle-flight.md` (T-0904), `docs/plans/notices-and-decisions.md` (T-0906..T-0909).

## Active Queue

Paths: `GS/` = `frontend/src/domains/game-shell/components/GameScreen/`, `BHD/` = `.../BottomHandDock/`, `TC/` = `.../TurnControls/`, `AP/` = `.../ActivityPanel/`.
Two tickets run side by side only when their files are disjoint.

| Ticket | Owner | Depends on | Owns (files) | Status |
|---|---|---|---|---|
| T-0944 the speaker reveals the new public objective and it turns on every screen at the same moment (user, 2026-12-25) | builder (Opus High) | T-0926, T-0930; before T-0941; not beside T-0890 | `docs/rules/R41.md`, `src/core/{status_phase,game_state,actor,turn_flow,phase_flow,activity}.py`, `src/core/hooks/{reactions_stop,factions/l1z1x}.py`, `src/api/routers/status.py`, `src/api/web_objectives.py`, `src/engine/{legal,actions}.py`, `frontend/src/domains/game-shell/components/StatusPhasePanel/**`, `AP/describeActivity.tsx` + tests | open |
| T-0911 the second research in one window shows what the engine really accepts | builder | T-0905, T-0910; no other builder in `frontend/` beside it (T-0909 may run) | `src/core/strategy_cards/technology.py`, `src/api/routers/strategy.py`, `frontend/src/domains/strategy/cards/Technology.tsx`, `frontend/src/domains/technology/techModel*` + tests | open |
| T-0909 look of the notice, the Decisions panel and Activity, as one piece | designer | T-0908, T-0925, T-0926; before T-0866, never beside another designer | `frontend/src/domains/game-shell/components/{Notifications,ActivityPanel}/**`, `GS/Log*`, look of `frontend/src/domains/offers/{AbilityPrompts,DecisionColumn,ReactionDecision}*`, `frontend/src/shared/ui/DecisionFrame/**`, `frontend/src/ds/STYLE.md`, `docs/UI_DECISIONS.md` | open |
| T-0866 transaction rebuilt: partner from portrait cards, give / get table with small real cards, promises with a text | designer | T-0878, T-0889, T-0909 | `TC/{TransactionModal,TradingTable,transactionItems}*`, `BHD/HandCard*`, `CouncilWindow.tsx`, `strategy/cards/Trade.tsx`, `offers/TransactionOfferPrompt*`, `frontend/src/domains/cards/**`, look of `PromiseCard/**` and of proposals in `frontend/src/domains/chat/**`, `frontend/src/domains/tutorial/targets.ts`, `+frontend/e2e/trades.e2e.ts` | open |
| T-0948 sharp tokens on the map: custodians, ingress, frontier, command tokens, control markers, attachments, expedition board (user, 2026-12-25) | builder | T-0943 merged (script, manifests); not beside T-0945 (manifests); step 2 waits for the user | `+scripts/gen_tokens_hd.py`, `+frontend/src/shared/assets/{tokenArt,tokenSizes.generated}*`, `frontend/src/domains/map/components/**` (tokens and layers only), `frontend/src/shared/ui/SignatureMarks/SignatureMarks.tsx`, `PlayerStatsArea*`, `Seats*`, `CustodiansClaim*`, `frontend/src/shared/assets/assetManifest.json`, `audit/assets_manifest.json`, `docs/ARCHITEKTURA_KODU.md` | open |
| T-0949 eleven animations get a picture of their own faction: Rin, Conservator Procyon, Xxekir Grom, Neural Parasite, Subatomic Splicer, Nanomachines, Visionaria Select, The Icon, Sundered, Ahk Ravin, Seethe (user, 2026-12-25) | designer (Astra) | beside every other ticket, own worktree `..\pax-anim-lane`; before T-0936 | `KeyMoments/{signatureFx,heroBoardFx,keyMoments}*`, `frontend/src/shared/ui/SignatureMarks/**`, `frontend/src/domains/map/components/layers/*Fx*`, `frontend/src/pages/DevFxPage*`, `docs/rules/R64.md` 64.4 and 64.5, `docs/ANIMATIONS_LORE.md` | open |
| T-0945 sharp ships in the battle, upscaled from our sprites, without the white rim (user, 2026-12-25) | builder | T-0943 (its script and the manifests); not beside another ticket in `frontend/src/domains/battle/` | `+scripts/gen_units_hd.py`, `frontend/src/shared/ui/Unit.tsx`, `frontend/src/shared/ui/Unit/**`, `frontend/src/domains/battle/{BattleFleet.tsx,BattleOverlay.module.css}`, `frontend/src/shared/assets/assetManifest.json`, `audit/assets_manifest.json`, `docs/ARCHITEKTURA_KODU.md` | open |
| T-0946 the space battle as in hard sci-fi: fighters in pairs, big ships that are big, a weapon for every class (user, 2026-12-25) | designer (Opus) | T-0934, T-0935, T-0945; after T-0866, before T-0891; never beside another designer | `frontend/src/domains/battle/**`, `docs/ANIMATIONS.md`, `docs/plans/battle-flight.md` | open |
| T-0947 the ten faction ships keep their own shots, redone in the style of T-0946 (user, 2026-12-25) | designer (Opus) | T-0946 accepted by the user; before T-0891; never beside another designer | `frontend/src/domains/battle/**`, `docs/ANIMATIONS.md` | open |
| T-0932 online tables: a removed host loses the rights, a bot takes the seat of a removed player, solo games are not listed, no passes leak | builder (Opus High) | T-0921, T-0924; before T-0844 and T-0892 | `src/api/{seats,seat_takeover,app}.py`, `src/api/routers/{network,tables,bug_report}.py`, docstrings in `src/api/routers/game.py` and `src/api/web_data.py`, `src/core/{visibility,player_fields}.py`, `docs/rules/{R44,R65}.md`, `frontend/src/hooks/useViewerSeat.ts`, `frontend/src/domains/map/components/MapTile*`, `frontend/src/domains/setup/{trainingGame*,room/useLobbyRoom*}`, `frontend/src/pages/StartScreen*` + tests | open |
| T-0933 Exchange Program asks the other player, Memoria counts mechs where they stood, Eidolon Maximum costs 2 and is never produced (user, 2026-12-25) | builder (Opus High) | T-0905, T-0928; before T-0890 and T-0892; beside T-0937 | `docs/rules/{R32,R53,R62}.md`, `src/core/{movement_batch,movement,production,tactical,combat,offers,triggers}.py`, `src/core/hooks/{action_cards_board,action_card_inputs_board,technologies_combat}.py`, `src/core/hooks/factions/nomad.py` + tests | open |
| T-0934 required decisions come first (user, 2026-12-25); votes, PAX texts, lost points, waiting volleys, disabled chips | builder | T-0911, T-0925, T-0909; beside T-0866, which leaves `ObjectiveDetailsCard` to it; before T-0891 | `frontend/src/domains/offers/OffersModal*`, `frontend/src/domains/agenda/agendaView*`, `frontend/src/domains/objectives/**`, `frontend/src/domains/cards/components/ObjectiveDetailsCard/**`, `frontend/src/shared/ui/CardbackModal*`, `frontend/src/domains/battle/{useBattleFx,DiceTray}*`, `frontend/src/domains/setup/FactionBackdrop*`, `frontend/src/domains/thunders-edge/ThundersEdge.module.css`, `frontend/src/api/useBoardEditor.ts`, `src/api/{web_points,web_players}.py`, `docs/UI_DECISIONS.md` (e) | open |
| T-0937 five suspicions of the hidden bug hunt proved and fixed, or closed | builder | T-0905, T-0929; before T-0890 and T-0891; beside T-0933 | `src/core/{exploration,invasion,battle}.py`, `src/core/hooks/{agendas_pax_4,agendas_directives}.py`, `src/core/hooks/factions/argent.py`, `docs/audit/hidden_bugs/REPORT.md` + tests | open |
| T-0936 old notes in rules and audit files closed; list of the assumptions left for the user | scribe | T-0931, T-0932, T-0933 | `docs/rules/{R30,R38,R39,R40,R43,R44,R46,R53,R64}.md`, `docs/audit/gate_manual.json`, `docs/plans/card-text-notes.md`, `docs/ANIMATIONS_LORE.md` | open |
| T-0938 PAX: Lazax Gate Folding is shot at, two animations start, X-89 on arrival | builder | T-0931, T-0933; after the official tickets | `src/core/hooks/factions/winnu.py`, `src/core/hooks/relics_passive.py`, `src/core/{unit_ops,destruction}.py`, `frontend/src/domains/game-shell/components/KeyMoments/keyMoments*`, `docs/rules_pax/C_technology.md` + tests | open |
| T-0940 the game calls you when it is your turn (tab title, sound), reasons at technologies and leaders, keys for pass and hand, resume the last game (user, 2026-12-25) | builder | T-0911, T-0922, T-0924, T-0932, T-0934; before T-0941 | `frontend/src/hooks/{useKeyboardShortcuts,useDocumentTitle}*`, `frontend/src/domains/network/waitReasons*`, `frontend/src/shared/audio/**`, `frontend/src/pages/{MainMenu,GameMapPage,StartScreen}*`, `frontend/src/domains/game-shell/components/KeyboardShortcutsModal/**`, `TC/{TurnDialogs,useTurnActions}*`, `BHD/{BottomHandDock,HandCard}*`, `frontend/src/domains/technology/TechnologyOverlay*`, `frontend/src/domains/player/components/PlayerTab/board/LeaderWing*`, `src/core/technology.py` + tests | open |
| T-0941 your turn cannot be missed on the screen; status phase and exploration in the style of the game (user, 2026-12-25) | designer (Opus) | T-0866, T-0909, T-0929, T-0930, T-0940; never beside another designer | `GS/**`, `TC/**` (look), `frontend/src/domains/game-shell/components/StatusPhasePanel/**`, `frontend/src/domains/exploration/**`, `frontend/src/styles/zIndexVariables.css`, `docs/UI_DECISIONS.md` | open |
| T-0939 start from a situation: a fight, an agenda, cards or relics in a test game from the library (user, 2026-12-25) | builder | T-0933, T-0937; before the user's full game; beside T-0932 and T-0934 | `+src/core/situations.py`, `src/api/routers/lab.py`, `tests/{lab_build.py,factions/flow_harness.py}`, `frontend/src/domains/library/**`, `+tests/test_situations.py` | open |
| T-0942 the technology window names every source, the library shows the lore of every copy | builder | T-0905, T-0911, T-0866, T-0940 | `src/core/{technology,strategy_cards/technology}.py`, `frontend/src/domains/technology/**`, `frontend/src/domains/cards/model/{cardPoolBrowser,deckPiles}*` + tests | open |
| T-0890 boosts: missing effects, Now and Later, an answer to every request | builder | T-0885, T-0889, T-0908 (parallel with T-0866) | `docs/rules/R54.md`, `src/core/cooperative.py`, `src/core/hooks/{planets_legendary,relics_actions}.py`, `src/core/hooks/factions/{firmament,ghost,l1z1x,xxcha,nomad,hacan,argent,sol,letnev}.py`, `src/api/routers/boosts.py`, `src/api/state_service.py`, `src/engine/{legal_social,actions_social}.py`, `frontend/src/api/useBoosts.ts`, `BHD/BoostsButton*`, `offers/AbilityPrompts*` + tests | open |
| T-0891 combat waits for the owner of The Crown of Thalnos | builder | T-0877, T-0885, T-0890, T-0908 | `docs/rules/R59.md`, `src/core/{battle,battle_rerolls,game_state}.py`, `src/api/{state_service,routers/battle}.py`, `src/engine/legal_components.py`, `frontend/src/domains/battle/{BattleRelicTools,BattleCenter,battleStatus}*` + tests | open |
| T-0892 Heart of Ixth on every die: one shared step between a roll and its effect | builder | T-0888, T-0891 | `docs/rules/{R53,R59}.md`, `+src/core/roll_step.py`, `src/core/{dice,battle,battle_rerolls,space_cannon,invasion_bombard,combat_bombardment,movement,fracture,game_state,activity,visibility}.py`, roll sites in `src/core/hooks/**` (table in the ticket), `src/engine/{legal_components,actions_components}.py`, `AP/describeActivity.tsx`, `tests/test_activity.py`, `+tests/test_heart_of_ixth.py`, `+tests/test_roll_step_guard.py` | open |
| T-0893 Heart of Ixth is used by clicking a die on the 3D table | builder | T-0892 | `frontend/src/domains/dice/**`, `frontend/src/domains/battle/{BattleRelicTools,BattleCenter}*` | open |
| T-0844 online beta end-to-end (two browsers, invite, table, game, bot cover) | builder | T-0840, T-0882, T-0884, T-0895; never with another e2e or CPU-heavy run | `scripts/e2e_server.py`, `frontend/e2e/fixtures.ts`, `+frontend/e2e/online-beta.e2e.ts` | open |
| T-0830 wider official bot run, 3 and 4 players (step 3, the rest is done) | orchestrator | T-0885, T-0890, T-0892; a fresh yes from the user; CPU alone | `fuzz_reports/**` (runs only), `docs/audit/2026-12-20/ROW_D_RERUN.md`, `docs/audit/GATE.md` | open |

## Backlog

Ideas without a ticket: date - what - who asked.

- 2026-12-25 - A weapon of its own for each flagship (31 official ones, only Memoria I and II have one), after T-0947. Until then they share the laser of T-0946 (user agreed, 2026-12-25).

- 2026-12-25 - Rowl Sarrig (Clan of Saar): units produced on a planet cannot be picked or dragged on the map in its move question, and units in space and on planets of one system share one row (`src/core/hooks/factions/saar.py:601`, `frontend/src/domains/offers/UnitMovesField.tsx` `MovePlanField`, `frontend/src/domains/map/components/UnitStack/scoop.ts:68-79`). The same fault as T-0928, which has the keys with a zone for it. From its reviews.
- 2026-12-25 - Older faults next to the exploration window, from the reviews of T-0929: Bastion's Liberate answered "later" after the planet was explored waits for an event that has passed (`src/core/hooks/factions/bastion.py:263`); a bot answers Finish while frontier tokens still wait (`src/engine/legal_tactical.py:1931`); the frontier order is asked while the capacity window of the same card is open and is refused with 422 (`src/core/exploration.py`, `resolve` before `_next_frontier`).
- 2026-12-25 - Account form sent with both fields empty marks only the nick as wrong, not the password (`frontend/src/domains/account/AccountScene.tsx:100-109`). From the reviews of T-0924.
- 2026-12-25 - From the reviews of T-0929: `/round/next` asks no gate for open decisions, so a direct call jumps over offers, windows and an exploration (`src/core/phase_flow.py:76-82`); PAX Preservation says "declines to explore" for a planet nobody could pay for and adds up both prices of a planet with two traits, which needs a ruling (`src/core/hooks/agendas_pax_4.py:1884`, `src/core/exploration.py:151-162`); `_MENU_A`, `_MENU_B` and `_SPENDING_MENU_KEY` are defined twice (`agendas_pax_4.py:108`, `:746`).
- 2026-12-25 - PAX, found in T-0926: Judicial Abolishment can reveal itself when the agenda deck runs out (needs a ruling); Fires of the Gashlai writes two notes for one research.
- 2026-12-25 - **For the director, asked by the user ("boje się że mamy problem z dokumentacją, trzeba to przegadać z directorem"): documents that disagree about the same thing.** Seen in T-0949: `docs/ANIMATIONS_LORE.md` still judged eight animations as weak or wrong that had been removed from the game in T-0054 and T-0131 (Subatomic Splicer, Nanomachines, Visionaria Select, The Icon, Sundered, Ahk Ravin, Neural Parasite, Seethe); only `docs/ANIMATIONS_PLAN.md` said so, and it also held the wish of the user to have no animation for some of them. The orchestrator made a ticket from the wrong list. Its header and its last section count different numbers of ids. To talk about: which file is the truth for "is it in the game", whether a guard compares the lists with the code, which old plans go to `docs/archive/`. T-0936 is close to it.
- 2026-12-25 - **For the director, asked by the user: sharp card backs on all cards** ("może wyostrzyć te tyły we wszystkich kartach, zapisz to do directora"). Seen at the reveal of T-0944: the back of a public objective is drawn about 300 px wide and is visibly blurred. The big backs are 500x750; small are `cardback_public1`, `cardback_public2`, `cardback_pn`, `cardback_agenda` (88x128) and all `pa_cardbacks_*` (65x100) in `assets/player_area/`. Method and functions as in T-0943 and T-0948 (`hasAsset`, `fallbackAsset`), or a back built from a larger picture we own, as for Mirage. Places: `ObjectiveDetailsCard.tsx:139`, `PoolDeckCardBack.tsx`, `HandCard.tsx:83-88`, `Cardback.tsx`, `NoticeBox.tsx`, `RelicRevealScene.tsx`.
- 2026-12-25 - PAX Minister of Policy: while it deals the cards, the speaker can undo the reveal of the public objective after everybody has seen it (`hold_rewind._revealed_between`). Older than T-0944, found there.
- 2026-12-25 - 3D dice are blank in the picture of a bug report: WebGL canvas without `preserveDrawingBuffer` (`frontend/src/domains/bug-report/captureScreenshot.ts`). From the reviews of T-0922.
- 2026-12-25 - The icon of a planet with one trait asks for `/planet_attributes/...`, a folder that does not exist (`planetTraits.ts:36`); the files are in `assets/planet_cards/`. Check whether the trait lens shows them at all.
- 2026-12-25 - Left open by T-0908: during a protective pause the buttons around the wheel only change their text, they are not blocked.
- 2026-12-25 - Online tables, left open by T-0895: a part of a broadcast that failed waits for the next change at the table.

- 2026-12-24 - Older bugs from the T-0901 reviews (for `director`, close to T-0910): the prediction form of a rider shows raw outcomes ("1" instead of Politics, law and objective
  aliases), `src/core/hooks/reactions_agenda.py:245` `_outcome_label` (done in T-0910); `HeldPlay.params` (now T-0915); the "units committed" window never names the units (`src/core/invasion.py:915` sends a dict nobody reads).

- 2026-12-23 - Compare a fresh AsyncTI4 export with the one of 2026-12-02 (`data.local/asyncti4/`, never committed): what changed, how many finished games are new, enough
  for the model of phase 5 in `docs/plans/bot-architecture.md`? The user downloads it on 2026-12-24.
- 2026-12-17 - Discordant Stars factions playable in PAX (34 factions with the Blue Reverie reworks); today they are only displayed - user.

## Parked

Not picked up until the user says so.

| Ticket | Why parked |
|---|---|
| T-0898 long arena run, `planner` against `greedy` | needs T-0897, and no long bot games until `greedy` is checked and improved (user, 2026-12-23) |
