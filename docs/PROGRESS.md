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

## 2026-12-09, block 36: TI4 + PAX night audit, reusable audit tools and catalog cleanup (T-0252-T-0263)

- The night left tools, not only reports. Fuzz gained `--dump-windows` and `--deal-rotation` (T-0252/T-0253):
  80 official and 96 PAX games with every faction, action card and relic dealt, the failing seeds pinned in
  `tests/engine/fuzz_seeds.json`. `src/audit/compliance_sweep.py` (T-0254, T-0261) checks all 899 official and
  916 PAX component rows for an effect that exists and reaches the player; `src/audit/action_card_windows.py`
  (T-0255) classifies the 142 action cards of each set by the window they need. `npm run e2e:windows` (T-0256)
  opens the 464 recorded decision windows in the real UI at 1920 and 1366, `scripts/window_sheets.py` (T-0263)
  cuts 26 contact sheets from its gallery, and flow scenarios dump their windows too (`CUSTODIAN_DUMP_WINDOWS`,
  `tests/window_dump.py`, T-0258). Section 0 of the handoff lists what a change re-runs.
- Catalog cleanup (T-0260, T-0262, user decision 2026-12-09): `assets/excluded_components.json` keeps Galactic
  Events, F.S.S. Orlando, the Nekro c4r/c4y techs, the old Naalu mech/Omega/agent, the generic Keleres Rider and
  I.I.H.Q. as a technology out of the game; Ghemina no longer leaks into official. Restart the server.
- Headline findings (`docs/audit/2026-12-09/SUMMARY.md`, top 15): 5 stalls - granted Sustain Damage deadlocks
  hit assignment (6/80 official games), a mandatory Rearmament Agreement offer on Naaz-Rokha Eidolon Maximum,
  elimination leaving `active_player_id` on the removed player, PAX agenda COUNTED refusing the speaker's
  confirm, PAX strategy pick with one card unpicked. Illegal state: PAX commodities above a dropped commodity
  value (3 games), 2 command tokens unaccounted, mandatory offers never re-checked at answer time. Windows:
  19 of 20 galactic events have no engine effect, two action-card slips (`abs`, `stability`), text under 12 px
  in 870 of 928 screens, the strategy-primary dialog without an accessible name.
- QA: `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` -> 9366 passed, 112 skipped;
  `uv run ruff check src tests` clean.
- T-0257 (greedy full games) stays `blocked`: 6 official 6-player games finished with a winner; PAX, 3/4
  players and faction rotation were cut by the user.
- Next: the stall fix tickets from the fix plan in the handoff, `rulings` first. Nothing here is committed.

## 2026-12-09, block 37: trailer recorded live on the GPU, script v3, bots and PAX shots (T-0264, T-0265, T-0278)

- New binding rules for the trailer (`docs/trailer/RULES.md`, user decision): real-time capture of the live
  window, a 3:00-4:30 showcase with AI bots and PAX 1.0 as their own acts, title cards instead of subtitles,
  editable in DaVinci Resolve. Frame stepping (T-0251) and the CDP screencast are retired.
- Recorder `frontend/trailer/live/gpuCapture.ts`: ffmpeg `gfxcapture` + AMF at 2560x1440, 60 fps; a take
  costs its own length plus setup (shot 20: 45 s against 3.5-34 min before). Measured fixes: BT.709 limited
  range tagged right, a heartbeat pixel (a still window sends no frames), MKV first, a progress watchdog.
- Cameras in the page: map push-ins on the compositor ending on the real `zoomLevel` (a per-frame zoom tween
  ran at 8 fps), `focusOn`/`pinOnScreen` for interface shots.
- 25 clips recorded and reviewed: galaxy, six portraits, battle, five heroes, Orchestra, Stellar Converter,
  council, victory, bot setup, PAX switch, four PAX library takes, opening cards L1/L2. The bots-live take (41)
  survived a killed encoder but shows strategy-card windows instead of fleets; redo is the next step. Seats are named, so
  no "Player p1/p6" leaks; battle and council frames lose their helper UI.
- Script v3 (4:13) and the music arc approved by the user; arc render and beat map in `frontend/trailer/`.
- `scripts/e2e_server.py --bots --bot-workers N` for bot tables.
- QA: `tsc -p tsconfig.node.json` and `tsc -p tsconfig.app.json`, `eslint trailer`, `ruff`/`mypy
  scripts/e2e_server.py` clean; vitest `src/domains/effects src/domains/map` 231 passed; `tests/test_tickets.py`
  6 passed. Backend suite not run (only `scripts/e2e_server.py` changed, behind a new flag).
- Next: `docs/handoff/TRAILER.md` (missing gameplay shots, title cards, SFX, the DaVinci timeline).

## 2026-12-09, block 38: audit fix batch (T-0266-T-0272, T-0274, T-0275, T-0277, T-0279)

- Ten findings from `docs/audit/2026-12-09/` fixed, one ticket and one commit each. What changes at the table:
- T-0266: a bot ship whose Sustain Damage was granted by Metali Void Shielding assigns its hits - one ship takes the
  first and dies to the second - instead of stalling in `COMBAT_ASSIGN_HITS` / the Space Cannon hit window.
- T-0267: a Thunder's Edge expedition is claimed only at the end of the turn (no action left - one, or two with
  Fleet Logistics - or passed, and no tactical action open). The button no longer works mid-movement or between the
  two Fleet Logistics actions; the frontend gate mirrors `expeditions.expedition_block_reason`, core decides.
- T-0268: a mandatory offer that can no longer be resolved is dropped with the reason in the Activity feed instead
  of rejecting every answer - Rearmament Agreement "For" while Eidolon Maximum forbids the mech, a second Naalu
  Iconoclast offer with one mech left in reinforcements.
- T-0269: an active player eliminated mid-turn no longer stays named by the game: combat ends, open windows stop
  waiting for them, their turn ends and the next unpassed player in initiative order becomes active.
- T-0270: the bottom hand dock stays as it was through space combat, ground combat and invasion - same fan, cards
  still dragged to play; the other fullscreen overlays keep hiding it.
- T-0271: Seed of an Empire (PAX) "Against" gives the fewest-VP player one token per pool, and a token that does not
  fit (fleet pool cap, empty reinforcements) is simply not gained - no tokens spent and lost (seed 45), no stall
  with "Not enough command tokens" (seed 32).
- T-0272: a player barred from a strategy card picks the only unchosen one, so the strategy phase never stalls. Public
  Disgrace keeps its "if able" wording and the PAX Representative Government law its "only unchosen"; `legal_picks`
  is now the single predicate, the bot builds its candidates from it.
- T-0274: the Activity feed shows what others did in public - the activated system and the fleet sent into it, the
  explored planet with the card it revealed (also in the existing reveal banner), the researched technology, the
  component action, the production. Hands, drawn action cards, unscored secrets and traded notes stay hidden; the
  Distant Suns pair is visible only to the explorer until the choice.
- T-0275: a small fading label next to the system in the acting player's colour ("Red - explored Lodor: Mirage Hunt",
  "Red - produced 2 infantry"); own actions get none, it never blocks a click. The feed stays the full history.
- T-0277: no production change - the PAX Crown of Emphidia offer already came at the start of the status phase
  (T-0185). Two tests now pin PAX start against official end of the status phase.
- QA on the final tree, before the first ticket commit: backend non-engine 9399 passed / 112 skipped; bot legal
  choices 56 passed; `ruff check src tests` and `mypy src tests` clean (an earlier mypy run found 5 annotation errors
  in the new tests, fixed); `src.audit` OK; ticket format 6 passed; frontend `tsc` and `eslint src` clean, vitest
  348 files / 2378 passed, `npm run build` OK; `npm run e2e` 11 of 12 - `network-game.e2e.ts:196` fails under load
  and passes 3/3 alone; seed 15 replay for T-0269 OK, 1109 steps, round 9. `tests/test_offers.py::test_infantry_ii_*`
  (red on clean HEAD before) passed this run.
- Commits: harness `5a79f21d`, then T-0277 `5ba70e12`, T-0266 `06fbf761`, T-0272 `cd31530d`, T-0271 `aa78bacb`,
  T-0268 `1cedbe0d`, T-0269 `5a1ff6e3`, T-0267 `abca8643`, T-0270 `f3706f44`, T-0274 `53791953`, T-0275 `1720e284`.
  Intermediate commits were not QA'd one by one.
- Fuzz corpus not run here - each failing audit seed keeps its own green replay, the corpus moves to the overnight
  run. Restart the server before manual testing: new activity facts and the revised strategy-pick rule.
- Next: T-0273 (commodity cap on every change) and T-0276 (automatic phase advance), then T-0257 overnight - fuzz
  corpus plus the greedy full games (PAX, 3/4 players and faction rotation were cut by the user 2026-12-09).
- Open from T-0277: if the Tomb purge was seen at the END of a real status phase, look at `turn_flow.next_phase`,
  which announces STATUS step 1 before firing `PHASE/START` - the relic hook is not the cause. Needs a reproduction.

## 2026-12-09, block 39: stdout UTF-8 guard both mypy and Pylance accept (T-0287)

- The three CLIs (`src/audit/text_vs_code.py`, `tests/rulings.py`, `scripts/kiro_memories.py`) now switch stdout to
  UTF-8 behind `isinstance(sys.stdout, io.TextIOWrapper)` instead of `hasattr` or `# type: ignore`; Pylance no
  longer shows `Cannot access attribute "reconfigure"`. Output is unchanged, also when piped on Windows.
- QA: ruff, mypy, `tests/test_text_vs_code.py` (8 passed), `python -m tests.rulings arborec` and pyright (0 errors)
  green; reviewer APPROVE.

## 2026-12-09, block 40: commodity cap, automatic phases, card lab, bug cases, PAX compliance (T-0273, T-0276, T-0280-T-0284)

- T-0273: a player never holds more commodities than their current commodity value, whatever drops it - a
  repealed law, Dynamis Core lost, a station changing hands, or Law's Order blanking a law for one turn. The
  excess returns to the supply at once and does not come back when the value rises again. One call,
  `economy.settle_commodities` at the end of every step's rule path, caps all players; the feed shows the
  returned commodities as a negative fact.
- T-0276: phases advance by themselves once nothing is pending. Every player sees a short notice ("Action phase
  begins") and the Activity feed gets a `phase_started` line ("Status phase begins", "Round 3 begins"); the
  "Next phase" / "End agenda phase" / "New round" buttons are gone and only God-Mode keeps "Skip phase".
  Start/end-of-phase abilities still get their chance first, status-phase scoring waits for the Crown of
  Emphidia offer, and a phase cannot finish while a card waits for Sabotage.
- T-0280: Ggrocuto Rinn, Fires of the Gashlai and Gift of Prescience all reach the player - the sweep was blind
  to a `now` channel and to a note that works while held, not played. `src/audit/compliance_sweep.py` now asks
  the engine for those channels and no longer calls a dead hand window a broken card when the note applies
  itself; `src/core/` is untouched. PAX report 0 broken (ok 560, untested 177), official 0 broken (ok 568,
  untested 158).
- T-0281: `uv run python -m tests.lab_build` saves every component that has an API flow scenario at the exact
  moment it becomes usable - 217 of 226 keys, 9 without a scenario - and `GET /lab` / `POST /lab/load` list and
  load them. A load is host-only and refused with 409 in a network game; the build refuses to clear a folder it
  did not create (so `saves/` is safe).
- T-0282: the components library shows "Try it" only on cards that have a lab save (a muted "No scenario yet"
  in a deck the lab covers), loads it, closes the library and opens the table as the returned seat; a failed
  load shows the server's own message in an alert and leaves the library open. Deck cards keep their old look
  until deck-card scenarios exist (user decision 2026-12-09: faction components get their own ticket).
- T-0283: "Report bug" now records the last 20 history steps, a report can be listed (`GET /bug-report`) and
  loaded straight back into the game (`POST /bug-report/{id}/load`, host only, 409 in a network game), and
  `python scripts/bug_case.py <report> <slug>` promotes it to a permanent fixture under
  `tests/fixtures/bug_cases/`, replayed by `tests/bug_cases/`. A report holds the state only, so a loaded
  report stands on the demo map.
- T-0284: `python -m src.audit.text_vs_code` writes one review packet per faction and per card type (835
  official / 855 PAX components with code, 45 groups): the card text, the Python that implements it, the
  inlined id mentions, the tests that name it and the rulings that apply. Material only, no verdicts - T-0285
  runs the overnight read.
- QA on the final tree: backend non-engine 9465 passed / 112 skipped; bot `test_legal_choices.py` 56 passed;
  vitest `game-shell`, `StrategyCardPicker`, `agenda` and `tutorial` 702 passed, `library` and `cards` 34
  passed; `ruff check src tests`, `mypy src tests`, `tsc -p tsconfig.app.json` and `eslint src` clean;
  `compliance_sweep --write` 0 broken in both content sets.
- Commits: T-0273 `f93f0eda`, T-0276 `c990b24f`, T-0281 `fe4a6616`, T-0282 `87db9fa6`, T-0283 `64a561e9`,
  T-0284 `cfec80b8`, T-0280 `871cd394`. One ticket and one commit each; the intermediate commits were not QA'd
  one by one.
- Open, each needs a director ticket: "Try it" for faction components (`FactionSummary` chips have no action
  slot) plus deck-card `@covers` scenarios to fill the lab past today's 217 keys; fuzz `mixed` seed 16 no
  longer breaches the commodity cap but stalls on a production step in round 8 (`p3 (keleresa) produce:
  producing units`); `src/core/actor.py` still holds a stale "speaker is advancing to the next phase" wait
  reason although nobody clicks any more.
- Next: T-0257 (greedy full games) and T-0285 (text-vs-code overnight review). Restart the server before manual
  testing: the `/lab` and `/bug-report` routes and the `phase_started` fact are new.

## 2026-12-10, block 41: text-vs-code verdicts, 12 px font floor, cards follow their text (T-0285, T-0296-T-0308, T-0314)

- T-0285 `a497249e`: the overnight read of the text-vs-code packets produced 180 verdict tables and a ranked
  SUMMARY. The suspects it named became T-0300..T-0305.
- T-0296 `a5804f40`, T-0297 `ddae6ea7`, T-0298 `eecdde87`: 12 px font floor across combat, invasion, movement,
  exploration and the game shell; decision windows, production, tech, offers, strategy, setup, map and shared UI;
  player board, menu, chat, chronicle, search and tutorial. The window audit over 530 screenshots reports no tiny
  font (444 in the morning); the only new "clip" is the intended two-line collapse of the Circlet of the Void
  decision text.
- T-0300 `5c5c70ea`: rules summaries follow the card text - Reclamation places both structures, the end-of-round
  hero purge happens at round end, Incursion flips one breach, Scramble applies on an AFB roll, board sources stay
  in their space area.
- T-0301 `10728a85`: Scramble Frequency rerolls an AFB roll that has hits. Strike Wing Alpha II infantry settle
  from the final dice when hit assignment starts (`F_argent` strike-wing/2, `F_nekro` 6.2).
- T-0302 `b7e55efa`, `e7ac2ff8`: Ahk-Syl Siven and Darktalon Treilla stay in play until the round ends and are
  purged with it; the Time Warp board areas are kept on the use entry.
- T-0303 `2584d87b`: Reclamation places both structures. T-0305 `be554810`: Incursion flips one breach (map pick).
- T-0306 `d3f9d1e8`: tutorial copy says phases advance by themselves.
- T-0307 `903b2a8f`: protective pause before agenda start and strategy-card return (Ancient Burial Sites, Political
  Stability); `flow_harness` lets those pauses elapse by default.
- T-0308 `d4b2e637`: window sweep keys deal and pools offers; Predictive Intelligence flow added.
- T-0314 `05355a21`: new games default to 10 s reaction windows, with a one-shot migration of stored 4/5/20 values.
- T-0304 `1985b5a7`: deferred by the user - the fix needs a space-area pick in Construction first.
- QA at the end: non-engine suite 9522 passed, 2 failed (the bounty test and the T-0309 WIP test, both since
  fixed); targeted suites per ticket green; `tsc -p tsconfig.app.json`, `eslint`, vitest and `npm run build` green.
- Open: T-0309 component window audit in review; strategy-phase start is not gated (Manipulate Investments,
  Summit); Raid Formation on a Scramble reroll has no ruling; a second hero `KeyMoment` at the round-end purge
  (`keyMoments.ts:331-340`); non-official Action Deck 2 cards leaked into tests (bounty, `sabotage1_acd2`,
  DevUiPage ids, amendment fixture), so `test_set_player_hand_endpoint_populates_hand` fails until fixed;
  Predictive Intelligence has no card-lab save (the flow-coverage guard rejects generic tech keys). See
  `docs/handoff/ACTIVE.md`.

## 2026-12-11, block 42: trade goods on unchosen strategy cards land in Step 2 (T-0322)

- Rules summary R13 now states that trade goods land on unchosen strategy cards in Step 2, after the last
  pick (citing `R_strategy_phase.md:16`), not at round change. Docs-only change.
- QA: 16 passed (`test_ruling_coverage` + `test_tickets`); reviewer APPROVE.
- Follow-ups (non-blocking reviewer nits): stale AsyncTI4 attribution in the R13 header (lines 6-8) and the
  2-player second-pick parenthetical missing in R13:60.
- Next: the code follows in T-0323.

## 2026-12-11, block 43: combat-round window and one 10 s pause in the rules summaries (T-0310)

- Rules summary R53 now states the start-of-combat-round window by the ruling: in round 1 one window before
  AFB, in later rounds before Announce Retreats, and in ground combat before the roll (citing
  `R_space_combat.md`). Docs-only change.
- R54 54.10 lists the windows a die roll closes with their cards: those windows get the protective pause.
- One pause default of 10 s (54.10/54.11), with R43 aligned.
- PAX Ghost Squad reacts to any player's commit, including the holder's own (`C_action_cards.md`).
- QA: 16 passed, `rulings C_action_cards` and `src.audit` OK; reviewer APPROVE.
- Follow-ups (non-blocking reviewer nits): R53:312 Sabotage window still says default 4 s (pre-existing) and
  the historical 20 s parenthetical at R54:74.
- Next: the code follows in T-0311, T-0312 and T-0313.

## 2026-12-11, block 44: Construction picks a space-area structure source by clicking its system (T-0325)

- The Construction window now picks a structure source in a space area by clicking its system on the
  map (value `<position>|space`, hint `<system name> (space)`, Follow enabled); planet sources are
  unchanged. The backend offer was already in T-0304.
- Files: `Construction.tsx`; new `Construction.test.tsx` (space-only, planet, mixed).
- QA: `tsc` and `eslint` clean, vitest 13 passed / 0 failed; reviewer APPROVE.
- Follow-ups (non-blocking reviewer nits): `systemNameOf` duplicates the `systemDisplayName` lookup
  (`Construction.tsx:92-96`), and the anti-vacuity line numbers in the ticket Result are one line stale.

## 2026-12-11, block 45: ordered plays in a pause, Parley returns all committed, Political Stability initiative (T-0315)

- R54 new 54.17: plays made during a protective pause are queued privately and resolved after the pause in
  rule order (citing `R_abilities.md:36-37,69-74`), with a new protective pause after each resolves; a play
  that is illegal or whose window is gone returns to hand.
- R53 Parley now returns ALL units committed to that planet during this invasion; the ⚠ is dropped (user
  decision 2026-12-10).
- R53 Political Stability: the holder's initiative is the lowest kept card (user decision).
- Docs-only change. QA: 16 passed, `src.audit` OK; reviewer APPROVE.
- Follow-up (non-blocking reviewer nit): the Parley entry lacks an inline citation; the section preamble
  lists it.
- Next: the code follows in T-0316 and T-0318 (T-0318 also needs T-0312).

## 2026-12-11, block 46: trade goods on unchosen strategy cards land at the last pick (T-0323)

- The +1 TG on each unchosen strategy card now lands in `pick_strategy_card` when the last pick completes
  the strategy phase (Step 2, R13), marked `last_strategy_pick`; `close_round_cards` only returns cards
  (Political Stability keep behaviour preserved).
- Legacy `accumulate_unpicked_tg` no-ops once Step 2 has placed (no double portion at round change);
  Disgrace undo removes/re-places the tokens.
- Tests: 6p/4p/Manipulate-Investments stacking/undo. QA: targeted 244 passed, ruff/mypy clean, extra
  affected-caller checks 93 passed; reviewer APPROVE. Full non-engine suite: 9532 passed, 1 failed —
  `test_pax_ruling_coverage` ghost-squad/9, classified NOT T-0323: a new ruling point from T-0310 lacks
  an `@pax_ruling` test/status, belongs to T-0313.
- Next: restart the backend server before manual play (backend placement change).

## 2026-12-11, block 47: non-official Action Deck 2 aliases replaced, card-source guard (T-0319)

- Four disabled-deck aliases replaced with official cards: `bounty` -> `sabo1` (Sabotage) in the
  `test_web_data` God-Mode hand; `sabotage1_acd2` -> `sabo1` in the `describeActivity` test
  (`'Red played Sabotage'` kept); `unexpected_strategy` -> `unexpected` and
  `ancient_trade_routes` -> `economic_initiative` in `DevUiPage`; `amendment` ->
  `synthetic_card` fixture in `test_components`.
- New guard `src/audit/card_sources.py` + `tests/test_card_source_guard.py`: legal ids come from the
  enabled official+PAX sources; the guard fails on disabled-deck alias references in
  `src`/`tests`/`scripts`/`frontend`. `test_set_player_hand_endpoint_populates_hand` green again.
- QA: pytest 94 passed, ruff/mypy clean, frontend tsc/eslint clean, vitest 90 passed / 0 failed;
  reviewer APPROVE.
- Follow-ups (non-blocking reviewer nits): the 152-entry `ALLOWED` is allowlist-by-enumeration
  (context-aware scan proposed); the guard matches the alias, not `automationID`; a few `ALLOWED`
  reason strings are boilerplate-off.
- Next: T-0320 trims the frontend mirror and removes the exclusion; T-0321 release gate.

## 2026-12-11, block 48: board structure sources include structures in space areas (T-0304)

- `board_structure_sources` now also offers `<position>|space` for structures in space areas (Ral Nel
  PDS/dock in space, Saar Floating Factory) under the same command-token rule as planets;
  `place_structure`/`_place_mech_instead` remove from the space zone via the central `take_from_board`.
- Labels render `<system> (space)` through the single `board_reinforcements.source_label`
  (`card_labels` + Winnu `_planet_name`; `reactions_agenda`/`action_card_inputs` needed no change,
  shared `describe_planet` route). Together with T-0325, space sources work end to end in Construction.
- QA: 197 passed (`rulings_economy`, `winnu`, `strategy_construction_warfare`, `ralnel`, `saar`),
  ruff/mypy clean; reviewer APPROVE.
- Follow-up (non-blocking reviewer nit): `common.py:118` Polish docstring first line still says planets only.
- Next: restart the backend before manual play (backend source/placement change).

## 2026-12-11, block 49: text-vs-code summary generated from result tables (T-0327)

- New generator `src/audit/text_vs_code_results.py` (+ tests) turns the v1/v2 result tables into counts per
  verdict/set, ranked mismatch/missing suspects, the unclear `need:` list, official-vs-PAX conflicts and a
  `--keys-out` file for `text_vs_code --v2 --keys`.
- Reproduces the committed v1 counts: official 721/4/1/315 and PAX 705/10/2/488 (user decision option A
  2026-12-11: the hand-written `SUMMARY.md` unclear column was off by 3+2).
- QA: 7 passed, ruff/mypy clean; reviewer APPROVE (independently recounted both parsers).
- Follow-ups (non-blocking reviewer nits): `unclear_keys` includes 248 display-name/ruling labels (the keys
  file is a superset, harmless today); mojibake tolerance untested; `The Tribunii` dedupes separately from
  `abilities:the_tribuni`.
- Next: T-0328 v2 review run (also needs T-0326).

## 2026-12-11, block 50: frontend action-card mirror generated from enabled sources (T-0320)

- Frontend action-card mirror now generated by `scripts/gen_frontend_action_cards.py` from enabled sources
  only: 142 entries (base 82 / pok 20 / codex1 20 / thunders_edge 20); old 506-entry mirror trimmed,
  homebrew decks stay in `assets/` — adding a deck = enable the source + rerun.
- `select_entries` engine rule applied (`war_machinell` fan-file excluded per R37.3); 32 `flavorText`
  asset-side fixes listed in the ticket, rules fields unchanged; `sync_card_texts.py` untouched, `--check`
  green. `card_sources` `EXCLUDED_FILES=()` now (mirror scanned by the guard).
- QA: generator/sync OK, pytest bundle 15, tsc clean, vitest 354 files / 2415 passed, build OK;
  reviewer APPROVE.
- Known sequencing: `card_source_guard` red only on the parallel text_vs_code `audit` leaks — fixed by
  T-0329 next, not this ticket. Dry run with `+ds` source -> 187 entries.

## 2026-12-11, block 51: backend default reaction window 10 s (T-0330)

- Backend default reaction window 20 s -> 10 s (GameState field + `reaction_window.DEFAULT_SECONDS`;
  save fallback follows the field default, saved values preserved), matching R54 + the UI default.
- QA: targeted 88 passed + bluff/window 24, ruff/mypy clean; anti-vacuity revert-to-20 fails both new
  tests; reviewer APPROVE. Full suite worker run: 9563 passed, 3 failed classified pre-existing/unrelated
  (`card_source_guard` audit -> T-0329, pax ghost-squad/9 -> T-0313, `test_flows_pax_notes` fails
  identically at 20).
- Next: restart the backend before manual play (backend default change).

## 2026-12-11, block 52: source-leak guard allows generic vocabulary by alias (T-0329)

- New `VOCABULARY` in `src/audit/card_sources.py` — `audit`, `breakthrough`, `invasion`,
  `reinforcements`, each with a reason; `find_leaks` skips these words everywhere instead of the
  ~135 per-file `ALLOWED` entries they needed.
- `ALLOWED` shrunk 152 -> 17 special cases (chronicle keys, absence assertions, `war_machinell`,
  the syndicate mirror id kept per-file deliberately). New tests `test_vocabulary_is_not_stale` and
  `test_vocabulary_words_are_not_card_like`; a planted `bounty` is still detected.
- QA: guard + web_data 70 passed, ruff/mypy clean, whole-tree guard green incl. parallel lanes;
  reviewer APPROVE.
- Follow-ups (non-blocking reviewer nits): the `find_leaks` docstring still mentions
  `EXCLUDED_FILES` (now empty, leftover from T-0320); the card-like heuristic cannot catch
  suffix-less, digit-less ids — reviewer discipline.
- Next: this unblocks committing the T-0326 text_vs_code files, whose `audit` mentions failed the
  old guard.

## 2026-12-11, block 53: release gate scoreboard (T-0321)

- New `src/audit/gate.py` -> `docs/audit/GATE.md`: rows A–F for official + PAX, target 0, red
  offenders capped at 20. A content leaks, B compliance broken/untested, C window slips/unreachable,
  D fuzz artefacts (read only), E windows / F playtest manual from `gate_manual.json` (initially not
  run). The gate never runs fuzz, arena or Playwright itself.
- `GATE.md` regenerated by the orchestrator right before commit: A is GREEN 0/0 after T-0329 (was
  RED 2/2 on the parallel text_vs_code files at generation time); B untested 157/175 red, C slips
  19+18 and unreachable 2+2 red, D 8g/8f/7s + 6g/6f/2s measured 2026-12-09 red, E/F not run.
- `AGENTS.md` gate bullet + README Release gate section added.
- QA: gate print/write exit 0, pytest 58 passed, `card_source_guard` now green (6 passed in the
  reviewer run), ruff/mypy clean; reviewer APPROVE.
- Follow-up (non-blocking reviewer nit): no end-to-end `render_without_fuzz_reports` test (the
  branch is covered only).

## 2026-12-11, block 54: delegated work defaults to Muse Ember / SubQ Savant (T-0331)

- Almost all delegated work now defaults to Muse Ember
  (`opencode-go/muse-ember-1.1-free#high`; builder/explore/rulings/scribe/briefer) or SubQ Savant
  (alternate + reviewer); DeepSeek is out of the default path, designer stays Opus Medium
  (user decision 2026-12-11).
- `AGENTS.md` harness + compaction wording updated and README harness lines synced; `AGENTS.md` is
  gitignored (`.gitignore:134`, deliberate AI-control-file policy), so its edit is local-disk only —
  the durable committed copy is `docs/tickets/README.md`.
- The five `.opencode/agents/*.md` line-4 model replacements (builder/explore/rulings/scribe/briefer
  -> `model: opencode-go/muse-ember-1.1-free#high`) are user-applied per T-0286 precedent and listed
  exactly in the ticket `## Result`; reviewer/director/orchestrator/designer unchanged.
- QA: reviewer APPROVE; `rg deepseek` hits only the 5 pending agent files, `test_tickets` 6 passed,
  diff-check clean.

## 2026-12-11, block 55: start-of-combat-round cards at the real round start (T-0311)

- Morale Boost, Fighter Prototype, Skilled Retreat, Emergency Repairs, Reveal Prototype and Waylay
  are now offered at the real start of each combat round: round 1 of space combat in one window
  before AFB (with `COMBAT/START` + Waylay), rounds 2+ before Announce Retreats, ground combat
  before the roll; the window closes when the first step is taken.
- Attempt 2 fixed a reviewer-found leak: when the AFB step ends the combat, `COMBAT_ROUND/END`
  now fires (`phase=afb`) so `Duration.COMBAT_ROUND` effects expire centrally instead of leaking
  into the next combat, and the draw path expires round effects too. Regression tests cover
  AFB-ends-combat expiry, Skilled-draw expiry and the Fighter Prototype bonus applying to AFB
  survivors. Re-review APPROVE; QA 155 passed + legal_windows 45 + yin/mentak 44, ruff/mypy
  clean, audit OK.
- Follow-up nits for the director: pre-existing combat-end paths `battle.py:749` (Thundarian
  resume) and `:2694` still skip `COMBAT_ROUND/END` (same leak class, not introduced here);
  Devotion timing-list note inconsistency in the ticket Result (Devotion checks `phase=='combat'`
  so it never ran at the AFB-end END).
- Restart the backend before manual play (battle window change).
- Next: T-0312, protective pauses before rolls.

## 2026-12-11, block 56: text-vs-code packets v2 (T-0326)

- `src/audit/text_vs_code.py` gained `--v2` (v1 default unchanged): selects only unclear/conflict
  components from v1 results (273 selected: unclear 268, conflict 155, in 191 packet files under
  `fuzz_reports/text_vs_code_v2/` + `index.json`), one self-contained block per component (card text,
  rulings, registration, effect/form bodies, `src/core` helpers to depth 2, constants with full
  consuming calls), UTF-8 header, v2 evidence instructions (unclear only with `need:`), and
  `--keys`/`--depth`/`--limit`.
- Attempt 2 fixed full-key registration search (`declare_superseded`/`declare_core_rule` lines) -
  all 11 previously empty blocks now filled, grep `No code block` = 0. Re-review APPROVE; QA v2/v1
  runs reproduce 273/191 and v1 835/81+855/99, pytest 17 passed, ruff/mypy clean,
  `docs/audit/text_vs_code` untouched.
- Follow-up nits: `_resolve` unique-name fallback adds unrelated helper bodies (309 blocks,
  pre-existing/intentional), `_chunk` evaluated twice, `declare_core_rule` roots stop at plumbing
  for some units.
- Next: T-0328 second review run on v2 packets for the director.

## 2026-12-11, block 57: moment priority in R54 (T-0335)

- R54 §54.17 now states moment priority (all WHEN plays before AFTER plays, `R_abilities.md:14/62`)
  with phase order only within one moment, a Veto-vs-rider example, and A6 (one pending queued play
  per player, user decision 2026-12-11); §54.12 merged agenda pause points to the inner order;
  §54.13 `unless something changes` labelled user-decision implementation of the comeback rule.
- Docs-only, blocks nothing now - unblocks T-0316 coding against the correct order. Reviewer
  APPROVE; QA rulings `R_abilities` preview, 16 passed, `src.audit` OK.
- Follow-up nits: citation `:14` is a ruling ID (`rules-reference/14`) not file line 14 - mixed
  notation; Veto example mechanically assumes Veto queued before rider.

## 2026-12-11, block 58: sabotage/3 status notes matched to ruling (T-0336)

- `tests/rulings_status.json`: sabotage/3, 3.1 and 3.2 notes now match
  `C_action_cards.md:473-475` — targets and variable cost are announced/validated before
  the Sabotage hold and stored in `HeldPlay` params, technology is announced later.
  The stale entries were removed as they are now covered by an `@ruling` test, like
  sabotage/4 and sabotage/5.
- New test in `test_rulings_ac_meta_rules.py` locks params-at-hold-start and paid/run
  from stored params on release (Spy target, Impersonation cost 4). No engine change —
  the code already agreed; the anti-vacuity scratch check was verified and restored.
  Reviewer APPROVE (anti-vacuity reproduced independently by monkeypatch); QA 80 passed,
  ruff/mypy clean.
- Follow-up nits: `assert held_play is None` is trivially true due to the pure clone (the
  raised error is the real guard); plagiarize/3 still carries the same stale "before
  deciding targets..." sentence contradicting its ruling — out of this ticket's scope,
  candidate for its own ticket.

## 2026-12-11, block 59: Reactions popover tidied (T-0337)

- Presentation-only tidy of the Reactions popover (executed by builder on Muse Ember #high
  as designer substitute per user decision 2026-12-11, style-checked by reviewer): headed
  sections Pass in advance (with duration-lapses explanation) / When to ask me / Combat /
  Agents & abilities / Never asked about / How it works; trigger summary humanised to row
  labels. CSS and `CooperativeSettings` unchanged, existing classes/ds components reused.
- Muted components are now listed under Never asked about with duration labels and removable
  via the same `postReactionPrefs` `mute_components` null endpoint as the in-banner quick
  pass (no backend added); the AFK line renders when the projected boolean `afk` is true
  (no strike count is projected — deviation disclosed in the ticket).
- QA: tsc/eslint clean, vitest TurnControls 27 passed; reviewer APPROVE.
- Follow-up nits: `DURATION_LABELS` duplicates literals in `durations()` (two sources can
  drift — canonical-label goal); section wrappers use div instead of the section+aria-label
  pattern from `CooperativeSettings`; mixed indentation in new wrappers; chip aria-label
  hides mute duration; AFK test queries by text not role; ticket AFK wording should say
  boolean.
- Frontend-only change — no backend restart needed for this ticket.

## 2026-12-11, block 60: second text-vs-code review on narrowed v2 packets (T-0328)

- Review run by Muse Ember workers in read-only waves (official explores 68, official action
  cards/technologies 56 rows, official rest 75, PAX agendas 26, PAX rest incl. objectives/ffac2 46,
  naaz leftover 1 + `ion` row fix). Final generated SUMMARY: official 201 match, PAX 72 match,
  total 273, 0 mismatch/missing/unclear, 0 malformed.
- Inventory: 191/191 packet files have a result file (one missing `explores:ion` row appended
  after the check). Orchestrator spot-check appended to SUMMARY: match 8/8 (5 random, seed
  20261211, + 3 priority signals `ffac2`/`command_armada`/`absol_naaz_mech_space`);
  mismatch/missing: none exist, so no sample is possible.
- Unclear v1 803 -> v2 0, no depth-3 follow-up needed. Suspects for the director remain the v1
  mismatch/missing lists; v2 found no new mismatches. One packet artefact flagged in-row
  (`agendas_18` schematics PAX text merge).
- QA: packets regenerated 273/191, pytest `test_text_vs_code` + `test_tickets` 23 passed.

## 2026-12-11, block 61: quick reaction windows on by default for every game (T-0332)

- Quick reaction windows are now the default for every game: `GameState`
  `quick_reaction_windows=True`, `reaction_jitter_seconds=8.0` canonical literal
  mirroring `DEFAULT_BLUFF_SECONDS` (a back-import would be circular). UI-created
  games are unchanged (they already opt in via `configure_jitter`); bot/arena/API
  games now get quick close + bluff auto-pass too.
- All-auto-passed pauses close at `closes_after` (the latest bluff moment), never
  instantly at open; a manual last answer closes immediately; no close path depends
  on holding a playable card (no hand leak).
- Attempt 2 pinned the old defaults in the fallout tests (`test_reaction_pacing`
  jitter=0, `test_reaction_prefs` jitter pins, `test_card_hold` `quick=False` x2 +
  pacing `jitter_ignored` pin) and corrected R54:68,75,77 to the new defaults
  (historical decision dates kept).
- Re-review APPROVE; QA 72 passed (`reaction_pause`/`legal_windows`/`tickets`) +
  95 (`pacing`/`prefs`/`card_hold`/`bluff`/`window`) + ruling coverage 10,
  ruff/mypy clean.
- Follow-up nits: `test_reaction_pause.py:53` comment "passes don't shorten" is
  stale under the new defaults (the test pinned at :219 was missed there); R54:55
  "Passes shorten nothing" should be scoped "Without Quick windows" like :75;
  `game_state.py:1884` comment says bluff 50-100% but `BLUFF_MIN_FRACTION` is 0.25
  (pre-existing).
- Restart the backend before manual play (default behaviour change).
- Next: T-0312 can start (shared `test_reaction_pause.py` now free);
  T-0333/T-0338 follow.

## 2026-12-11, block 62: agent model definitions on Muse Ember #high (T-0339)

- All five worker definitions — builder, explore, rulings, scribe, briefer — now route to
  `muse-ember-1.1-free#high` on disk and committed (`6b8af0b6` builder/explore/rulings/scribe;
  `4501d71` briefer): explore's `#low` gone, the `#hig` typo from hand edits fixed, briefer's
  DeepSeek line replaced.
- The harness refuses agent edits under `.opencode/agents/` (permission denied, T-0286/T-0331
  precedent), so the user applied the model lines and the orchestrator committed them; scribe's
  attempt recorded the exact replacements and the T-0331 follow-up note.
- User decision 2026-12-11: `.opencode/agents/orchestrator.md` is NOT changed (its description
  still says "via DeepSeek builders"); the ticket closed done on that basis. Reviewer SubQ
  `#high`, director Opus `#high`, orchestrator/designer Opus `#medium` unchanged.
- QA: `rg ^model:` shows all five workers on `muse-ember-1.1-free#high`, `test_tickets` 6 passed.

## 2026-12-11, block 63: WebSocket reconnect backs off on permanent seat rejection (T-0341)

- Frontend-only, in `useBackendPush`: the reconnect now reads the close code. A permanent seat
  rejection (4401: token rotation / kick / new lobby) backs off 10s -> 20s -> 40s -> 60s cap,
  repeating — never a hard stop, so a re-issued seat token still recovers without a reload.
  Transient closes keep the fast 2s retry; a successful `onopen` resets the backoff and still
  invalidates active queries for resync; unmount cancels pending retries (closed-flag semantics
  unchanged). HTTP polling fallback untouched.
- Tests prove the boundary timings (1999/2000 ms transient, the capped 4401 sequence with no 2s
  retry, open-reset, unmount cancel). Reviewer APPROVE (nit: `event?.code` optional chaining
  though `CloseEvent` is always supplied — harmless). QA: tsc/eslint clean, vitest network
  folder 37 passed.

## 2026-12-11, block 64: Vite dev ws-proxy teardown noise silenced (T-0340)

- `frontend/vite.config.ts` gains a `customLogger` wrapper that filters only ws proxy
  error/socket error messages whose code/message/stack contains `ECONNABORTED`/`ECONNRESET`/
  `EPIPE` (logger level, because Vite 7.3.7 attaches its own proxy error listeners after user
  configure hooks, so a configure listener could not suppress them); proxy target/rewrite/ws/xfwd
  unchanged, real failures (`ECONNREFUSED`) still surface.
- Verified by a live dev-server probe (real config + synthetic WS backend + abrupt terminate:
  baseline 10 teardown lines -> 0 with the fix, backend-down `ECONNREFUSED` still surfaces,
  filter-disabled anti-vacuity back to 10); the literal browser tab-close check was substituted
  by the probe, recorded in the ticket. Reviewer APPROVE; QA tsc (app+node) clean, build OK,
  eslint `vite.config` clean.
- Follow-up nits: unconditional `customLogger` makes `--logLevel`/`--clearScreen` flags ignored;
  substring matching over the stack could hide a genuine error containing those codes
  (`ECONNREFUSED` still surfaces by design).
- Frontend dev-config only — no backend restart needed for normal play.

## 2026-12-11, block 65: protective pauses before combat and invasion die rolls (T-0312)

- Protective pauses now open before every die-roll-closed window: start of combat
  round (round 1: `COMBAT/START` + `COMBAT_ROUND/START` + before-AFB as ONE grouped
  pause), after combat roll (Fire Team; Scramble only in its AFB branch), end of
  last combat round (Emergency Repairs), start of invasion (Bunker) and after units
  committed (Parley, Ghost Squad), with English banner labels.
- New `require_no_reaction_pause` gates in invasion bombard/commit paths/advance
  (combat steps already gated). Regenerated `ACTION_CARD_WINDOWS` slips 0
  (16 cards/set waits) and `COMPONENT_WINDOWS` slips down to 13/12, rewind 0.
- Attempt 2: Mentak flow fixture fixed to real `dh1` id (the pause correctly
  surfaces unknown ids — fixture was wrong, pause not weakened), redundant
  `_enter` Space Cannon gate removed (advance already gates), `KIND_AFB` constant
  instead of literal, gate tests for `apply_commit_from_planets`/`apply_deploy_commit`.
- Re-review APPROVE; QA: `reaction_pause` batch 75 + combat/invasion/flows batch
  353 + `component_windows` 20 + `legal_windows` 45, fuzz smoke green in Attempt 1
  (71 passed, rerun after worker crash), ruff/mypy/audit clean.
- Follow-up nits: ticket main Result still lists the `_enter` gate (Attempt 2
  section corrects it, stale `:964` ref); deploy-gate anti-vacuity inferred, not rerun.
- Restart the backend before manual play (new pause gates).
- Next: T-0333/T-0338 (`reaction_pause` free now); T-0313 depends on this ticket.

## 2026-12-11, block 66: PAX Ghost Squad reacts to the holder's own commit (T-0313)

- PAX Ghost Squad (`bsp_ghost_squad`) now triggers on ANY player's commit, including the
  holder's own: declaration subject OTHER -> ANY in `reactions_invasion` (variant
  BLACK_SPECTRUM mechanism; `R_abilities.md:65` "a player" may be the resolving player).
  Official `ghost_squad` keeps OTHER and still refuses its holder's own commit.
- New test proves PAX place+move resolves after the holder's own commit and official refuses
  the same state; `@pax_ruling C_action_cards/ghost-squad/9` closes the previously red
  PAX ruling-coverage guard.
- QA: 172 passed (PAX action cards + invasion reactions + combat-move rulings + PAX ruling
  coverage), ruff/mypy/audit clean; reviewer APPROVE.
- Follow-up nits: the official-refusal half does not pin that the `_ghost_ready` condition
  itself is true (the refusal could pass for the wrong reason after future condition
  changes); stale line refs in the ticket Context.
- Restart the backend before manual play (invasion window change).
- Next: T-0316 queued plays unblocked (T-0312 + T-0313 + T-0315 all done).

## 2026-12-11, block 67: grouped reaction-pass record published to Activity on pause close (T-0333)

- When a reaction pause closes, Activity gains one grouped `reactions.passed` record
  naming who passed in that window (label + passer ids), emitted exactly once at every
  settled close site (manual / expiry / quick-settle at `closes_after`); zero-passer
  windows publish nothing (seq not consumed).
- Players who played an action or promissory card during the window are excluded
  (window-scoped played set on `ReactionPause`, marked centrally on successful plays
  incl. before `card_hold.begin`, redacted in visibility).
- Published order is the pause eligible/seating order, NEVER pass order — Attempt 3
  fixed an order leak where auto-pass prepend vs manual append would reveal who held
  a playable reaction; no auto/manual marker anywhere, nothing shown while open.
- Frontend renders grouped `<names> passed · <label>` via the existing name helper;
  `R54:57` updated to state post-close publication.
- Re-review APPROVE; QA targeted-only per CPU load (backend 180 passed incl. real
  pass-then-play exercise + seating-order regression, frontend vitest ActivityPanel 93,
  tsc/eslint/ruff/mypy clean).
- Follow-up nits: `R54` sentence "never a player who played" is stronger than engine
  coverage (faction-component uses unmarked — deferred question for T-0316, accepted
  literal reading); no all-played-window test (seq-not-consumed verified by reading);
  `_KEEP` cap duplicated in `reaction_window` (acknowledged comment).
- Restart the backend before manual play (Activity/pause change).
- Next: T-0316 queued plays can start (`reaction_pause`/`game_state` free after commit);
  T-0334 depends on this ticket (done).

## 2026-12-11, block 68: neutral waiting surface during reaction pauses (T-0334)

- Waiting viewers no longer see eligible-name lists during reaction pauses: 'may react'
  chips and the battle flow now show a nameless `Reaction window: <label>` group via the
  shared `waitStatus` in `waitReasons.ts`; the deciding player, own-passed state and
  non-pause waits (which still name the decider) are unchanged, and the battle overlay
  own-passed compensation is preserved.
- Stale hand-dependent copy removed (`reactionWindowParts` no longer says the engine
  passes when no card can react; banner comment neutral); `ReactionQuickPass` shortcut
  wording aligned to the T-0337 canonical 'Ask me only when it concerns me'
  (`aria-pressed` unchanged). Executed by builder on Muse Ember #high as designer
  substitute (user decision 2026-12-11), strict style reuse — existing classes/components,
  no CSS, new components or backend changes.
- QA: tsc/eslint clean, vitest game-shell 450 + waitReasons/battleStatus 19 passed;
  reviewer APPROVE.
- Follow-up nits: `HeldPlayBanner.tsx:14-18` stale 'Silnik sam pasuje...' comment
  (comment-only, out of steps); `waitReasons.ts:48` regex-coupling to the backend
  'may react:' prefix; held_play summary left with no subject ('Waiting for - may
  respond...'); battleStatus test lacks an explicit no-names assertion.
- Frontend-only change — no backend restart needed for this ticket.

## 2026-12-11, block 69: queued plays in a protective pause resolve in rules order (T-0316)

- Plays made during a protective pause queued privately (`QueuedPlay` on `GameState`,
  survives pause end) in new `src/core/queued_plays.py` (plus `game_state.py`,
  `reaction_window.py`/`step_settle.py` drain): resolved after the pause in rules order —
  WHEN before AFTER, then one-per-player-per-pass interleave (ordinal+chain state,
  window-age primary), re-pause after each resolution. Attempt 2 drain loop fixes
  quick-close stranding; Attempt 3 window-scoped played exclusion for the T-0333 pass record.
- A6: one pending play per player (second refused with private notice, stays in hand);
  illegal-at-resolution/window-gone plays return to hand with private notice. Reserved cards
  excluded from playability/discards (incl. random/first-N `card_draw` paths)/transactions/Hold
  (`action_cards.py`, `card_draw.py`, `hand_limit.py`, `transaction.py`, `card_hold.py`,
  `promissory_play.py`, `faction_components.py`); bots pass with queued plays and queued cards
  leave their legal plays (`engine/legal.py`, `legal_social.py`).
- Queue private in visibility/web-data (`visibility.py`, `web_game.py`): own `queuedPlays`
  kind/id/name only, seq and bookkeeping zeroed for every projected viewer incl. empty-state
  branches (Attempt 4 seq redaction); component return notices no longer claim a hand.
- User decision 2026-12-11 Option A recorded in the ticket: DURING/INSTEAD/no-spec faction
  components queue sorted by the open pause moment (recorded assumption, no code change).
- QA: re-review APPROVE; targeted only per CPU load — queued batch 366 passed/4 skipped
  (+1 pre-existing provider-attribution line-drift failure, untouched), ruff/mypy/audit clean;
  fuzz smoke + full non-engine suite DEFERRED until CPU is free (recorded in the ticket).
  Tests: `test_queued_plays.py`, `test_action_card_windows.py`, `test_activity.py`,
  `test_flows_action_cards.py`.
- Nits: stale-pause drain docstring wording; seq-zeroing safety relies on the A6 one-entry
  cap (`simulate.determinize` note); `_KEEP` duplication; `_window_live` private access.
- Restart the backend before manual play (queueing/default behaviour).
- Next in chain: T-0317 queued-plays UI, T-0338 bluff-hash (both after this commit; shared
  `reaction_pause`/`game_state` files).
