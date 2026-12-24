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

## 2026-12-11/12, block 70: close-out wave 1 (T-0347, T-0352, T-0349, T-0299, T-0318, T-0350, T-0317, T-0344, T-0342)

- T-0347 `2eb19408`: Reactions panel copy matches quick windows default.
- T-0352 `73517f47`: text-vs-code v2 summary lists 110 never re-reviewed keys; `md_base`/`md_c1`
  superseded (follow-up queued: generator lacks `superseded` verdict).
- T-0349 `57bf73bd`: WebSocket accepts then closes an unknown seat token with 4401.
- T-0299 `f39fbaf3`: font guard 12 px across CSS and TSX + base `small` rule.
- T-0318 `0986c331`: Parley returns every unit committed to the planet this invasion
  (Quantumcore shares it); Political Stability initiative test.
- T-0350 `8c019b78`: gate row D counts failure dumps as dumps; row B official/PAX prefix
  (`GATE.md` regenerated after T-0353).
- T-0317 `0f95b307`: hand + banner show a queued play.
- T-0344 `c980dad0`: agent playtest harness (`npm run e2e:playtest`, `scripts/playtest_sheets.py`);
  smoke run pending.
- T-0342 `08a6e952`: full app review REPORT (`docs/audit/full_app_review_2026-12-11`, slices
  S-01..S-54 for the director, spot-check 5/5).
- In progress: T-0353 (queued-play privacy, attempt 2 — orchestrator decision: a queued play looks
  exactly like a pass from outside, pending director review), T-0343 (dev lag: React Compiler
  in dev; StrictMode kept with opt-out pending measurements).
- Known red at HEAD: `tests/factions/test_rulings_yin.py::test_devotion_sustain_potem_direct_hit`
  (fixed inside T-0353).
- Restart the backend before a manual game (WebSocket route changed).

## 2026-12-12, block 71: close-out wave 2 (privacy/pause chain, T-0342 follow-ups, T-0365..T-0397)

- Privacy/pause chain: T-0353 `a914dad4` (+ attempts 7-10) queued plays leak nothing; legal enumeration
  respects pauses, probe mirrors resolution legality. T-0346 `770f5d46` grouped pass record; T-0348
  `99e25fdc` combat pauses; T-0324 `d9f63adc` (+ follow-up `0c01e458`) strategy-start pause; T-0398
  `f30c8aaf` agenda-vote/turn-start pauses; T-0399 `8c9bf32f` research pause (+ live-pause follow-up
  `f37c0f99`); T-0400 `582904ae` tactical move-step pauses; T-0401 `85af4ed3` Ambuscade pause; T-0351
  `5ea62b4c` nits; T-0338 `36cd85d4` bluff timing; T-0087 `21c1ced1` + `86902742` player-facing errors;
  T-0402 `bc243587` row C unreachable 0.
- T-0342 follow-ups all done: T-0354 user rulings, T-0355/T-0356/T-0357 behaviours, T-0358 sweep attribution,
  T-0359 archetypes, T-0360 row-B leftovers, T-0361 planet flows, T-0362 via-unit, T-0363 Tribunii, T-0364
  text-vs-code v3 (91 match/0 mismatch/19 n.a.), T-0403 frontend errors, T-0404 Activity headlines, T-0405
  mirrors trimmed (+ attempt 3 text/URL localization), T-0406 superseded verdict.
- All 33 PAX ruling slices T-0365..T-0397 done (one commit per ticket; status file cleaned in bulk at
  T-0371/T-0375/T-0390/T-0393/T-0394/T-0384 closes). Fixes along the way: Archived Secret, Magen same-system,
  Assault/Psychoarchaeology, Emphidia, Taivra cut, JR/Lightrail/Reconstruction, Scepter `token_source`,
  Minister of Policy central-mechanic fix.
- Final QA at HEAD `8833dc34`: full non-engine suite 10663 passed (`demo_tiles` excluded only in worktrees:
  gitignored images); fuzz subset serial green (seeds 1/2/11/125, `first_rejected {}`); legal_windows 46;
  ruff+mypy clean (838 files). Gate regenerated: A GREEN, B untested 96/121 broken 0, C GREEN slips/unreachable
  0, D stale dumps (T-0257), E/F not run.
- Remaining, in that order (CPU alone): T-0294 window sweep, T-0344 smoke run, T-0345 agent playtest, T-0257
  fuzz corpus; T-0343 waits for the user's 2-min Live check. Kept todos behind xfails are listed in the tickets
  (bribery/5, quantumcore/2, dannel/7, tactical-bombardment/3+5, colonial/4, economic/1, minister-of-industry/1,
  discretionary/2, emergency/6, wormhole-research/4, agenda-phase/1+3, moll/6, valkyrie/3, assault-cannon/6,
  fleet-logistics/8, space-dock-ii/1, lazax/1, bioplasmosis/2, scc/1, t-ro/5).
- Backend restart required before manual play (pause/queue/legal changes).

## 2026-12-12, block 72: PAX xfail fixes + user decisions 2026-12-12 (T-0407..T-0416)

- T-0414 `7556719a`: ten PAX points rewritten in place with the user's 2026-12-12 decisions (nine `[U]`,
  SCC `[C]`); no point ids shifted. R53 now says the Tactical Bombardment card player chooses the planets.
- T-0407 `2910d996`: Quantumcore gives one red and one yellow prerequisite but still counts as one technology.
  T-0408 `bcaf87c1`: under PAX Assault Cannon a galvanized die rolls twice too; AFB dice stay single.
  T-0410 `8b3356dc`: Bribery blocked under PAX Representative Government; Colonial Redistribution takes the
  fewest VP among the other players; Minister of Industry +4 through `is_space_dock` on every dock variant.
- T-0413 `47c2cc7c`: under PAX rules a player who cannot vote goes to `blocked`, not `abstained`, so
  abstainer effects miss them; official games are unchanged. T-0412 `e8707302`: during Discretionary
  Spending the Agency Supply Network offer waits until the menu ends, then excludes units that produced.
- T-0411 `2a9b0c82`: Wormhole Research capacity check. T-0409 `80e24e3a`: PAX Fleet Logistics carries
  chosen fighters and ground forces up to capacity; over-capacity cargo is refused before anything is spent.
- T-0415 `6ab8ba21`: eight decided xfails (ten points) became real tests. No code change was needed; the
  code already matched every decision. T-0416 `467ef486`: each Emergency Session copy is discarded right
  after the agenda it granted resolves, with the discard shown in Activity.
- The SubQ reviewer caught real bugs in three of these: T-0411's first version deadlocked the reaction
  window (now a test-only fix through the central settle path, production docstring only), T-0409's fighter
  test was broken (it scanned cargo as well as the moved ship), and T-0416 counted agendas off by one at
  COMPLETE when a kept copy was still in play.
- Open follow-ups for the director: Activity still says "abstained" for a PAX unable voter
  (`describeActivity.tsx:1078`); the "after agenda revealed" proxy at `reactions_agenda.py:153` stays open
  after an unable voter's pass (untested); two ASN holders both producing during Discretionary Spending is
  untested; the `[C]` point at `C_leaders.md:120-121` restates dannel/7; `battle_units._rolls_twice` is a
  HOOK-CANDIDATE (it infers doubling from the hook value).
- Remaining strict xfails todo: `space-dock-ii/1` and the stale `R_absol_rules/8-agenda-phase/1` todo.
- Restart the backend before a manual game (backend changes in this block).

## 2026-12-12, blocks 73-74: window wave, flow coverage, playtest harness (T-0420..T-0445)

- Solo games no longer wait: with one human seat there is no bluff schedule, so unused windows close at
  once (T-0421). A secondary its player cannot pay is skipped instead of prompted, and Activity says why
  (T-0420 rules, T-0422 code).
- Reaction banners show Play/Use for the viewer's legal reactions next to Pass, without a second prompt
  (T-0423); "What just happened" lists the last public moves in decision windows and banners (T-0424).
  Shortcuts: Shift+E end turn, L Activity, C chat, R transaction, M home (T-0425). Polish: free 2-for-1
  production hint, Predictive Intelligence countdown, Played badge name (T-0426); strategy cards are
  pick-then-confirm (T-0427).
- Flow coverage T-0428..T-0432: API scenarios for every untested action card, technology and unit upgrade,
  agenda, planet, relic and Thunder's Edge plot in both content sets; gate row B untested 96->8 official
  and 121->13 PAX, broken 0.
- Window review T-0433..T-0444: banner top slot, decision windows never stacked or over the top bar, battle
  window footers, clipped panels (Harrow, Space Cannon, agenda, score), full names wrap, the production
  grant opens above the battle window, faction components scoped to the open pause, one primary only in
  the ESTABLISH dialog (T-0439), Diplomacy planets picked on the map, command token piles, sweep checks
  for all of it.
- T-0445 playtest harness: leaves the setup screen and logs failing requests per shot.
- Open follow-ups (orchestrator notes in `docs/tickets/QUEUE.md`): per-set `@covers`, hacan xdist flake from
  T-0381, Custodia Vigilia unreachable, bluff-probe 422, PromptDock outside the floating stack, superseded
  `md_c1`/`x89`, shared pill position.
- Next: T-0294 window sweep re-run, then T-0345 playtest (clear old screenshots first), then T-0257.
- Restart the backend before manual play (backend changed).

## 2026-12-13, block 75: window fixes wave 2, regressions, per-set flow coverage

- Custodia Vigilia Favour before Imperial secondary (T-0447).
- Official Assail +1 reaches Activity incl. Harrow/PAX Tactical Bombardment (T-0448).
- Early pause release: 200 `released=false`, not 422 (T-0449).
- Executive Order unable-voter pass closes reveal window; R51 (T-0460/T-0461).
- M via `web-data` `homePosition`, Keleres too (T-0463).
- Regressions: T-0441 hid Sucaban/Tellurian/Munitions (T-0464); T-0422 stale Archon
  test + crisis literal (T-0465); xdist registry flake (T-0450).
- Windows: PromptDock in stack (T-0456); shared pill tray, minimized dock keeps
  picks (T-0457); trade table by container width (T-0458); focus on restore (T-0462).
- Audit: superseded techs/objectives swept (T-0451); per-set `@covers` (T-0452);
  `@pax_ruling` credit (T-0453); exploration flows (T-0454); heavy-token sweep state (T-0455).
- Gate B: official untested 20, PAX 10 (mostly objectives w/o ruling section).
- Restart backend for manual play (T-0447, T-0448, T-0449, T-0461, T-0463).
- Next: T-0459 (index rebuilt, run `e2e:windows`), lobby T-0466..T-0476, then T-0345/T-0257.

## 2026-12-13, block 76: lobby, home and public pages (T-0466..T-0483)

- Commits `a94639c9..952fa7f2`. T-0466 rules: lobby house options (VP 10/12/14,
  host-fixed or random first speaker, faction pool, draw two, undo policy, time
  presets) in R24/R28/R41/R44/R58.
- Backend: T-0467 VP target + `speaker_index` on new game; T-0468 undo policy
  Everyone/Host only/Off (new `GameState.undo_policy`; local mode counts as host);
  T-0469 faction pool + server-dealt draw two (`POST /lobby/deal-factions`);
  T-0470 lobby chat + settings log.
- Backend: T-0471 richer listings + read-only spectator watch (`POST /lobby/watch`,
  `MAX_SPECTATORS` 16, seatless viewers get empty hand/offers/transactions — a
  private-hand leak found in review was fixed before commit); T-0477
  `GET /saves/{name}/story` read-only public save story.
- Frontend: T-0472 Transmission home hero (random faction order seeded once,
  whole portraits, speaker icon, auto channel change with pause); T-0473 lobby
  room state hooks + draft persists host settings; T-0474 one-screen lobby room
  replacing the step wizard; T-0475 lobby browser tabs/search/filters/spectating;
  T-0476 rich lobby rows.
- Frontend: T-0478/T-0479 "Your saga" chronicle cover card with shared
  `chronicleTokens.css` and `keyMomentCaption()`; T-0480 shareable `/codex`,
  `/library`, `/round`, `/news` routes; T-0481 Faction Codex; T-0482 How a round
  works timeline; T-0483 What's new page.
- e2e: 3 pre-existing failures fixed in specs (Take-button strategy pick after
  T-0427, board-rotation cold-start timeout); full e2e 12/12.
- Model trial: designer tickets ran on Muse Ember
  (`opencode-go/muse-ember-1.1-free#high`) instead of Opus; reviewer scores
  6-9/10 — good on small/medium UI with review rounds, weak at noticing what a
  large rewrite drops (T-0474 first pass 6/10) and at visual issues only seen
  on screen.
- Restart the backend before playing (new routes and `GameState` field).
- Next: T-0459 window sweep (CPU alone), then T-0345 agent playtest, then
  T-0257. Follow-ups for the director are in `docs/tickets/QUEUE.md` rows
  T-0469..T-0483.

## 2026-12-13, block 77: window verification sweep and agent playtest (T-0459, T-0345)

- T-0459 `1fcabbae`: verification window sweep after blocks 74-75: 537/537 saves,
  0 failed loads, 1.1 h; Ember eye review + Opus verification. Old items: 14 gone,
  7 still present, 1 not reached. 13 confirmed open findings (groups A-K plus S1 wrong
  component "Riftmeld" for The Stillness of Stars offer, S2 invasion SCD buttons out of
  reach). Gate row E 22 -> 13. Sweep artifact: flows saves keep quick reaction windows +
  fake-clock `opened_at`, so ~25 flows reaction keys photograph with the pause already
  released (fix sweep). Report `docs/audit/2026-12-13/WINDOWS_VERIFY.md`.
- T-0345 `ee9da5b9`: agent playtest, four full bot games (official 4p/6p, PAX 3p/6p),
  all ended with a winner, 0 stalls, 3.0 h; 518 sheets read by 28 Ember workers, one
  Opus verifier per game. 21 confirmed findings PT-01..PT-21; top: PT-15 PAX public
  objectives show official text next to PAX thresholds (Imperial/Status skip
  `getPublicObjective`), PT-16 reaction banner names the follower as having played the
  strategy card (`src/core/reaction_pause.py:239`), PT-03 strategy windows open over
  unfinished exploration/relic scenes, PT-01 card reveal banner above decision windows.
  Rejected: Keleres Ship cap, L1Z1X "[0.0.0]" names, Jol-Nar 9 cards (PAX Neural
  Motivator). Harness fixes: end shot too early, 400 ms settle, parked mouse, sidecar
  read after shot. Gate key `playtest_agent` = 21 (row F stays user's game). Report
  `docs/audit/playtest_2026-12-13/REPORT.md`.
- Next: director turns WINDOWS_VERIFY (13) and playtest (21) findings into fix tickets;
  T-0257 greedy night run waits (its own condition: after window fixes) — user to confirm.

## 2026-12-13/14, block 78 (part 1): fixes from the window verify + agent playtest

- Backend chain first: T-0486 `3033a794` offers/held/queued plays resolve their hook by a
  stable `hook_id` (old saves by `seq`; fixes the Riftmeld-vs-Stillness-of-Stars offer and
  neighbour confirm labels); T-0484 `9d2fcd72` reaction banner "X follows Y's <card>" for a
  strategy secondary; T-0485 `54fd6252` stale/early window releases answer 200
  `released: false`, and the held-release probe no longer counts as presence, so AFK
  strikes still count.
- Frontend builders: T-0489 `64746e2b` Politics/PlayerChip colour names, capped Leadership
  gain, no contradictory movement hint; T-0490 `e16b0734` strategy windows wait for
  exploration/relic scenes, loading shows the card header; T-0488 `c45c0c87` Status +
  Imperial PAX objective text, system names, game-over reason in Status/Victory/coach;
  T-0487 `0fc029b7` exploration reveal names the explored planet or frontier system;
  T-0502 `c251ae01` left panel offers line only with an own offer, collapsed plate shows
  the full name.
- Designers (Muse Ember, one at a time): T-0491 `184a506d` card reveal banner collapses to
  a chip (decision window or 6 s) below the reaction banner; T-0492 `fbd0075c` hand dock
  zone clears the strategy slot, hand-limit hint and 9+ cards cue in the dock, whole-word
  card names; T-0493 `cec6c7d6` "Your cards" chip sits above the turn panel, dice toast
  above the hand dock.
- T-0501 `909dc759`: playtest harness — Victory end stages, settled frames, parked mouse,
  state read before the shot (smoke run still pending, CPU alone).
- Reviewer nits for the director are recorded on the `docs/tickets/QUEUE.md` rows.
- In review: T-0500 (attempt 2; window sweep frozen clock + re-stamp on load, sweep only).
- Next: designers T-0494..T-0499 one at a time; with the CPU alone, T-0500's narrowed
  sweep (`AUDIT_ONLY=reactionPause,heldPlay`) plus the deferred visual checks of
  T-0491/T-0492/T-0493 at 1366x768 and 1920x1080, and the T-0501 smoke
  (`PLAYTEST_GAMES=pax-3p npm run e2e:playtest` +
  `uv run python scripts/playtest_sheets.py`); then T-0257.
- Restart the backend before manual play (new `GameState` fields from T-0484/T-0486,
  routes from T-0485).

## Block 79 part 1 (2026-12-14): playtest/window fixes, gate B green

- T-0503 objective condition tests: gate row B green for official + PAX.
- T-0505 rules notes in R44/R54/R28; T-0522 human playtest checklist.
- T-0514 spectators see no offers; "Not now" is per game.
- T-0516 round-end hero scenes via a stage key.
- T-0494 battle window header/cue/tags; T-0517 shared Activity filter.
- T-0495 floating windows bounded; T-0496 Decisions column yields.
- T-0518 Leadership cap headline + picker a11y; picker test had been red since `95a09fe9`.
- T-0506 Raid Formation resolves the final AFB dice; save schema 2 -> 3 and the bot
  waits for the choice.
- T-0507 0 PAX todo left; Arbiter map text fixed.
- T-0508 superseded Codex originals filtered.
- T-0509 Imperial deferred secondary goes through the timing API.
- T-0497 strategy dock steps aside from map-pick targets; T-0498 invasion hint + grouped chips.
- Designers from T-0498 on run on Muse Ember (user decision 2026-12-14).
- Next: T-0499 -> T-0520 -> T-0521 (designer, Muse Ember), then backend
  T-0510 -> T-0511 -> T-0512 -> T-0513, T-0515, T-0519, T-0504 (CPU alone), T-0257 last.
- Restart the backend before manual play (save schema 3 from T-0506).

## Block 79 part 2 + block 80 (2026-12-14): lobby draft table, faction preview, scene shell

- Lobby offers/start (T-0511 `5a4f35d4`): draw-two offers secret per seat, host cannot
  rewrite them, families dealt fairly; start refused (422) until each human picks
  from its own offers (bots exempt).
- Lobby lifecycle/chat (T-0512 `4db0cb68`, T-0513 `a92ebd53`): persisted `game_started`
  blocks join/chat/draft after start (409); spectators expire after 120 s, speaker in seating
  order, `?watch=1` never overwrites a seat token; chat log on `core.chat.ChatLog`, `seq` monotonic.
- Lobby draft table (T-0527 `a94e87ed`, T-0528 `a7734c30`): dark seat list left with
  Start pinned, portrait faction board centre, map right with Settings/Chat tabs under
  it; old picker removed -- a tile opens the faction preview.
- Faction preview/starting techs (T-0525 `93211b61`, T-0526 `72921807`): router-free
  `FactionPreview` shared by Codex and lobby -- large flush portrait, one scrolling
  column, pinned prev/Choose for seat N/next; Winnu picks 1, Argent 2 starting techs.
- HUD/windows (T-0499 `3951e87c`): production max badge in flow, never over a unit name;
  Status gets a more-below cue; Technology panels are a clip frame with padded inner
  scroll, clear of the cut corners. Bottom stack fits at 1280 (T-0520 `b1bbbac3`).
- Focus/scene shell (T-0515 `b4167c61`, T-0529 `0ea96111`): focus returns after scenes
  and pill restores; exploration/relic reveal on shared `FullscreenWindow layout="scene"`
  -- centred below top bar/banner, one scroll with a more-below cue.
- Public pages (T-0519 `392619bc`, T-0526): Codex leaders once per faction (Obsidian
  included), spaced voice labels, lore contrast fixed; lobby rows count bots as filled.
- Audits (T-0523 `45dc83ce`/`8085d93f`, T-0524 `a8472157`): `e2e:shell` 6/6, 0 findings,
  window sweep gains a `centred` check; `docs/audit/2026-12-14/SHELL_REVIEW.md` covers
  menu/lobby/codex/scenes at 1366/1920 (SH/SC/AG lists).
- Designers and reviewers ran on Muse Ember this session (user decision 2026-12-14).
- Restart needed: backend restart before manual play (T-0510, T-0511, T-0512, T-0513).
- Next: director menu ticket + scene-shell migrations from SHELL_REVIEW (SC-01 banner
  narrow column, SC-17/18 hidden windows under production); T-0521 in progress, then
  T-0504 and T-0257 with the CPU alone. Milty draft is next block (user decision).

## Block 82 (2026-12-14): T-0504 regressions, official lore restored, battle lore

- Orchestrator loop (T-0542): Muse Ember builders, designer and reviewer; the reviewer
  brief names save/load, backend restart and StrictMode cases; every designer ticket
  closes only after an Opus screenshot check (`.opencode/agents/orchestrator.md`, user grant).
- Official lore restored (T-0559): Rout, Uprising, War Effort, Crisis, Puppets on a String,
  Researched, Absol Nanoforge, Illusion and Phantasm read the asset text again; Nekro, Bastion,
  Crimson, Deepwrought and Ral Nel lore fixed to the asset; Letnev and Hacan show the current lore.
- Chronicle epithets (T-0560): "The Arborec, children of the Symphony, took Jord" - an
  epithet placeholder closes its own comma before a word; bare names never get one (42 templates).
- Assail vs neutral (T-0556): AFB, combat, Space Cannon and Bombardment against neutral units
  no longer crash with Obsidian/Firmament in the game; Assail only applies between real players.
  Found on replay: Tarrock's prediction offer crashes with `ref kind 'player'` (T-0552) - to ticket.
- Battle lore (T-0561): a Skilled Retreat draw reads as a withdrawal in the battle summary,
  system battle history and Chronicle (new `battle_retreat` Activity fact); ground texts that
  only fit an attacker win moved to attacker pools; the mutual-destruction feat skips withdrawals.
- Held-play release (T-0557): a bot or fuzz `held_release` no longer counts as the player being
  back (same as HTTP); `law_token_spend` gets an engine-vs-HTTP parity test. Found on replay:
  an `action_card_play` boosts parity mismatch (pax/mixed seed 16) - to ticket.
- Space Cannon pause (T-0558): a Space Cannon hit that hits a destruction offer (e.g. Metali)
  finishes its step after the answer; while paused no reroll / cancel / fire / pass is offered to
  bots, the wait reason names the decider and Crash Landing still opens after a declined save.
  Panel buttons in that pause -> T-0575. Backend restart needed (new panel field).

## Block 81 (2026-12-14): lobby creator, Milty draft, PAX Discordant Stars tiles and legendaries, lore pass, main menu

- Lobby creator rules (T-0530 `4daab3f1`): Random and Milty lobby types and the Milty draft are written in R44.
- Milty slices (T-0531 `5b5b7226`): balanced slices are generated in tiers, scored, limited as a whole draft, and rerolled from unused tiles.
- Milty draft core (T-0532 `ccad1923`): six seats ban factions and snake-pick factions, slices and positions; bots act legally at once.
- Lobby creator (T-0533 `603c299b`): the host picks Random or Milty and every game setting before opening the lobby; fixed settings lock, editable ones stay in game settings.
- Milty lobby API (T-0534 `44bdb8e8`): the host previews and rerolls slices, accept is validated, and starting a finished draft deals the game with the snake order.
- Milty in the creator (T-0535 `ff3704b3`): faction and slice counts, bans and a slice settings window; the lobby opens and lists only after a successful accept.
- Milty draft in the lobby (T-0536 `34ad780e`): order strip with bans and snake picks, Slices / Factions / Positions tabs, positions picked on the map, live map preview.
- Creator and Milty look (T-0537 `54af95e0`): readable slice chips and seat names, the creator fits one screen at 1366, and start blockers are listed.
- PAX rules (T-0549 `16e0003e`): Discordant Stars tiles d100-d123 and the legendaries Silence, Echo, Tarrock, Prism and Domna enter R67/R60/R44.
- Discordant Stars tiles (T-0550 `18fd5220`): PAX games load the 24 DS map tiles and their 27 planets; the official game never does.
- Silence, Echo and Domna (T-0551 `148934c7`): end-of-turn offers with map picks and Activity entries for the three PAX legendaries.
- Prism and Tarrock (T-0552 `2d23a8e5`): Prism swaps technology by prerequisite count in the Technology overlay; Tarrock predicts an agenda and draws a secret objective on a match.
- Discordant Stars lore (T-0553 `c253415a`): lore for the 24 DS tiles and their 27 planets.
- Lore pass (T-0554 `74b3ecb0`): our card, PAX, Keleres, voice, chronicle and battle texts read less machine-written; official texts untouched.
- Lore check (T-0555 `94c61119`): battle templates read right with one lost unit, chronicle epithets are noun phrases, and DS planet lore is varied.
- Main menu, simpler (T-0538 `4ff86c2e`): no stats row or showcase controls, one rotation timer, and per-faction portrait framing.
- Main menu showcase (T-0539 `cb2e5d97`): every faction portrait sits in a common frame, with quote and caption centred under it.
- Faction preview (T-0540 `376bb58c`): abilities, leaders, lore and voices read in the lobby and the Codex, quote above a centred portrait.
- Lobby faction board (T-0541 `3fa5efc3`): the board scrolls smoothly, with static group headers and portraits that keep their size while loading.
- Main menu transmission, quote block (T-0598 `60255494`): the quote block hugs its content, the title keeps the whole faction name over two lines, and the speaker sits under the author.
- Milty creator prepares first (T-0599 `ac78aace`): preparing a lobby no longer lets a leftover lobby block the first generate, and a preparing lobby stays unlisted and unjoinable until accept.
- Leader portraits (T-0600 `43dee154`): clicking a leader portrait opens its detail card in the lobby and the Codex.
- Main menu transmission, unveil (T-0601 `ec99f25d`): a calm staged unveil with no layout jumps, the block at the screen bottom and portraits flush left.
- Decisions (user 2026-12-14): Milty is 6 players only; starting technology is chosen in-game, not in the lobby draft (future ticket); DS tiles are PAX only, d105 low tier; Prism/Tarrock/Domna/Echo/Silence rulings per R60 60.7; official lore texts untouched.
- Follow-ups: starting-tech choice in-game ticket for the director; T-0555 verdict items (chronicle epithet comma, attacker-only battle pools, annihilation classification — see QUEUE block 82 rows T-0559..T-0561); DS ability names missing in the Activity feed planet entity data; Domna offer cost on big maps ~0.5 s; menu transmission block width at 1280 px; faction portrait PNGs replaced in the working tree by the user and not yet committed.
- Restart backend before manual play (new Milty routes, lobby draft fields, PAX DS tiles, `tarrock_predictions` state field; old saves load).

## Block 84-85 (2026-12-15..16): faction info and briefings, setup/lobby on the scene shell, intro spotlight, production and research on the shell

- Faction info (T-0612 `4499583f`): the faction info payload carries both asset quotes plus the dossier.
- Briefing source (T-0615 `0783a21f`): the briefing Markdown format and its parser, `GET /factions/{id}/briefing`, and a guard on the briefing source.
- Research on the shell (T-0564 `a06733a0`): technology research runs on the scene shell.
- Intro spotlight data (T-0613 `fa8fd13c`): spotlight schedule and data.
- Intro spotlight look (T-0614 `3b2f25c4`): one band per delegation, only the second quote, 13-19 s each, roster cards reopen a band, the end card never overlaps the title, "Emissary Taivra".
- Setup HOME stage (T-0593 `994c292b`): setup web-data HOME stage and its Activity lines.
- Setup window (T-0594 `9fcd6b03`): the setup window fits one screen, `/setup/home`, and legacy mid-setup saves can be skipped by the host.
- Lobby (T-0595 `01defee1`): the lobby drops the starting-technology chooser.
- Feed names (T-0602 `6892f873`): the Activity feed names DS legendary planet abilities.
- Production on the shell (T-0565 `92954186`): production runs on the scene shell with compact unit cards.
- Briefings (T-0616 `69c78e19` `43b6bf64` `d70c1950`): the user rejected the scribe pilot and writes the briefings himself; 30+1 lorem placeholders plus verbatim drafts in `docs/briefing/drafts/`, including Obsidian.
- Briefing window (T-0617 `e347a28e` `52a7d3de`): ds Modal, auto-opens once after the intro for the viewer's faction, with a sheet button; e2e closes it.
- Housekeeping: 12 px font floor green again (T-0621 `1510f101`); the user's lore work committed (`f242f243`); DS portraits (`05332b76`).
- QA: targeted pytest/ruff/mypy/tsc/eslint/vitest green per ticket; e2e 15/15.
- Restart needed: backend restart for manual play (setup routes, `lobby_draft`, briefing route).
- Next: the user reviews with the director (symmetry/no-jump principle for all windows); designer lane T-0566, T-0596, T-0618 paused.

## Block 86 (2026-12-16): UI layout principle, briefing guards, setup window, dead lobby cleanup, red tests

- UI principle (f) (T-0622 `6455fff8`): balanced layout with no jumping, in `docs/UI_DECISIONS.md` plus every open designer ticket and T-0574.
- PROGRESS size (T-0630 `4db584af`): blocks 55-69 moved to the archive; PROGRESS stays under 40 KB.
- Briefing guard (T-0626 `38ccc697`): file name vs frontmatter faction mismatch or malformed briefing -> 422.
- Briefing window (T-0628 `c1cdde10`): on ds Modal, no @base-ui import.
- 12 px guard (T-0627 `121d43e4`): flags a bare em < 1; paywall notice and intro/victory author+outro floored.
- Lobby cleanup (T-0624 `062546e7`): dead startingTech leftovers removed; legacy drafts load.
- Globes and planet cards (T-0623 `3cd7fe91`): per-tile art size (Creuss/Mallice spiral 416x386).
- Setup data (T-0625 `a2999003`): setup window reads placement keys + STRUCTURE_LIMIT_PER_PLANET from web-data (backend restart needed).
- Setup look (T-0596 `81fa0c5a`): balanced columns, no jumping, 1-planet strip scaled, ships as unit chips, fits 1366x768, Custodians + Stage I reveal between decks, variant objectives render.
- Red tests (T-0629 `030174f2`): uncharted_space PAX badge (R67), presence via /lobby/watch, emelpar display, PAX grid provider registry leak; full non-engine suite 11333 passed.
- Housekeeping: BOM stripped from T-0623..T-0628 (`a8a04a57`, orchestrator PowerShell write).
- Orchestrator session 2026-12-16: all reviewer APPROVE, QA green.

## Block 87-89 (2026-12-16): Astra designer lane, in-game review, one action panel

- Public pages (T-0607 `20e6036b`): Rules, Components, Faction Codex, How a round works and What's new share one PageFrame header, width and background; Rules and Components open on a default entry.
- Boot opening (T-0643 `91b7fdf0`): studio and SKN co-financing logo cards skippable by button, Esc, Space or click, then a loader with no font swap or layout jump; plays once per app load.
- Lobby on the pre-game style (T-0609 `e48ffd41`): lobby browser, game creator, lobby room and Milty draft restyled; Milty slice preview drawn as built on the table (R44 slot shape), larger clickable tiles open the system and planet cards.
- Main menu (T-0608 `cb89b103`): main menu, Settings, How to play and Load game on the pre-game style; Load game shows each save's factions and VP once the row is visible.
- In-game UI review (T-0632 `2add1974`): 22 findings on the game table and in-game overlays at 1366 and 1920, 13 new for the director, patterns for the designer's style spec.
- Style spec (T-0633 `49be02bd`): `frontend/src/ds/STYLE.md` - surfaces, controls, type roles, HUD edge ownership and 1280/1366/1920 rules, eight new tokens.
- Galactic Council (T-0568 `7a2deadb`): agenda card upright and readable under the top bar, balanced chamber and footer, vote-tray planets as planet faces with details on hover and focus.
- Milty slice card (T-0645 `82da9fe6`): optimal resources / influence / flex badges with totals, tech-specialty, wormhole, legendary and anomaly icons with names, richer draft cards.
- Public SceneShell (T-0631 `50f20a0d`): one SceneShell in the design system sharing layout and the More below cue; technology research scene moves off the private ds module.
- Battle window (T-0567 `bfee502c`): battle runs as a scene under the top bar and banner slot; readable fleet captions, rolls above hit assignment, summary before a pinned Close battle footer.
- Status phase window (T-0570 `120fdeca`): fits the free area between sidebar, map tools and hand; centred non-modal frame, aligned token pools, public and secret objectives side by side.
- UI decisions (T-0637 `8b3d2d7a`): (a) one action panel at a fixed place for movement, space cannon, invasion and production - only combat opens the battle scene; (g) fluid flow - no click without a decision, empty steps skipped, click budget guarded by e2e.
- Turn panel (T-0634 `4f843545`): keeps its size off-turn - action buttons stay in place but disabled, hint reads "Turn - <player>".
- Hand dock (T-0588 `fdbff79e`): Planets tab with the viewer's planets first, shared planet cards scrolling sideways; filter remembered per device, Action cards resurface over the hand limit.
- Empty tactical steps (T-0644 `20a2e191`): Space Cannon Offense with nobody to shoot still offers Emergency Repairs, an Invasion with nothing to land still offers Blitz, Bunker and Disable; with 2+ humans the bluff pause hides who holds a card (R19, R40, R54; backend restart needed).
- Tactical flow e2e (T-0638 `59d09052`): `npm run e2e:flow` plays one full tactical action with clicks per step against a budget, trail label and panel position per step, a shot per step.
- No click without a decision (T-0639 `eb6a4da3`): movement continues after Fly and a closed battle continues the action on its own; a blocked advance brings the manual Next step back; MOVE_SHIPS 7 -> 6, SPACE_COMBAT 9 -> 8.
- Invasion in the action panel (T-0640 `cbb31ab3`): one body for every tactical invasion at the panel's fixed place, the remote defender and the Speaker get the same body; fullscreen overlay kept for component invasions; invasion clicks 4/6/2/7 -> 3/5/1/6.
- Production in the action panel (T-0641 `da247c87`): one production body and one finish control, granted productions in the same frame, seat-gated for grant owners; PRODUCTION clicks 3 -> 2. Known 1366 layout regression (dock squeezed, granted frame too short) -> T-0642.
- Process: designer = GPT-6.3 Astra, trusted with the look (user 2026-12-16); reviewer moved to Muse Ember 1.1 (`opencode-go/muse-ember-1.1#high`) and caught real blockers (Blitz empty step, remote defender, dead-end auto-advance).
- Click budget now: MOVE_SHIPS 6, SPACE_COMBAT 8, invasion 3/5/1/6/1/1, PRODUCTION 2.

## Block 90 - road to the base: top bar, pay from hand, action panel look, PAX 1.1 start (2026-12-16)

- Top bar declutter (T-0635 `45afc770`): short step trail (phase, current step and sub-step, skipped count, full list on demand), utilities and host tools behind a More menu.
- Pay with planets from the hand dock (T-0589 `9d2d2941`): an open payment switches the dock to Planets; a click or drag toggles the planet in that payment, picks stay in sync both ways, the old tab returns on close.
- PAX Prophet's Tears (T-0657 `0788daf6`): the passive (ignore 1 prerequisite or draw 1 action card per research) never exhausts the relic and works while exhausted; official card unchanged.
- PAX 1.1 rules (T-0648 `913d6420`): R67, R41, R53, R55, R62 and rules_pax describe the Beta 0.1 texts, 12 PAX 1.0 rulings dropped, U1-U6 and P1-P24 readings recorded.
- Council waiting pill (T-0569 `ccce3e0e`): a Galactic Council covered by a granted production panel shows a pill to bring it forward; battle half superseded by a guard test.
- Content set pax-1.1 (T-0646 `41bfa4f2`): a pax-1.0 save is rejected with a readable error, PAX labels come from one constant.
- Intro second quote (T-0659 `6ff54568`): the intro shows each faction's second quote; the lore quote is matched punctuation-blind so Mahact and Saar no longer repeat it.
- PAX 1.1 numbers and wording (T-0647 `8aad9fce`): 18 Beta 0.1 texts; Raise a Fleet excludes only the scorer's home (user decision).
- Objectives with new conditions (T-0649 `9a56ef94`): Become a Legend, Control the Borderlands, Engineer a Marvel, Make History and Populate the Outer Rim score by the Beta 0.1 texts.
- pax-karty side by side (T-0656 part 1 `4a9673a3`): Official / Black Spectrum 1.0 / 1.1 for 37 changed and 10 new cards; steps 3-4 stay open.
- Menu portraits (T-0658 `f660700b`): 34 Discordant Stars and redrawn Yin, Letnev, Hacan, Muaat portraits in the shared frame, quote centred under it.
- One action panel look (T-0642 `910d5779`): movement, space cannon, invasion and production share one look plus the activation bubble; the 1366 regression is fixed.
- New objectives, Hack Election, Overrule (T-0650, T-0651 `d51a45c1`): 4 public and 3 secret objectives score by the Beta 0.1 texts; Hack Election moves a voter's votes, Overrule plays the previous controller's strategy card (non-tactical gain is a recorded gap).
- Next: PAX 1.1 chain T-0652 -> T-0653 -> T-0654 -> T-0655 -> T-0656 steps 3-4; designer lane T-0636 -> T-0571 -> T-0586 -> T-0618; then T-0574, T-0257 (CPU alone).
- Restart backend for manual play (core and assets changed).

## Block DS-0 (2026-12-17): Discordant Stars in the Faction Codex

- DS Codex mirror (T-0676 `cb212cb7`, `67616567`): `frontend/src/entities/data/dsCodex.ts` is generated from `assets/config/ds_codex.json` by `scripts/gen_ds_codex.py` - 34 DS factions and components, Blue Reverie DS reworks only (Radiance, Desperados, Plausible Deniability, Stealth Insertion, Daedalon, Edyn agent, Ghemina commander), Edyn starting tech text, the "The " name prefix rule (user decision); DS stays a disabled source.
- Faction Codex: DS group (T-0677 `e1e7ff2f`): with PAX on, the Codex shows a Discordant Stars group; DS pages render through the same chips and cards as official pages (faction icons), DS leader images from `assets/emojis/leaders/ds`, no Try it, DS ids resolve only in the Codex.
- Official component lore (T-0678 `0238ec7e`): official faction-component chips show lore (new: Naalu 0, Dimensional Tear, Lost Station).
- DS lore (T-0679..T-0682 `fb25dd7f` `8db466eb` `d8655c15` `37df4d05`): lore for every DS faction component (abilities, breakthroughs, techs, notes, leaders, units, tokens, attachments) in `dsCardLore.ts` with a coverage guard.
- Codex faction page (T-0683 `17a6e1fd`): closes on outside click or Escape, prev/next pinned at the top, arrow keys.
- DS lore style pass (T-0684 `5fa2fd91`): after a measured audit against official card lore - dialogue shapes, aphorisms, machine transmissions, length spread; residual lore NITs are listed in T-0684.
- Process: `tests/test_gen_lore_template.py` is red only from another session's uncommitted `docs/PAX_COVERAGE.md`; frontend only, no backend restart.
- Also in the block: the user's menu commit `916ca0b5` (redrawn portraits, DS badge on transmission channels).

## PAX 1.1 block finished (2026-12-17, QUEUE step 9a): Black Spectrum Beta 0.1 cards in play (T-0652..T-0656)

- Action cards (T-0652 `001886a4`): in a PAX game Lucky Shot is offered right after your Space Cannon Defense roll and each die destroys one other player's unit in or next to the active system costing less than the die; Ancient Burial Sites names a planet trait at the agenda start and every player exhausts their planets of it.
- General technologies (T-0653 `b7334f79`): Integrated Economy works during your turn and its ACTION spends 2 resources to use the PRODUCTION of one chosen unit; Psychoarchaeology readies an exhausted technology with matching specialties; Dacxive Animators places infantry from reinforcements once per action; Antimass Deflectors reroll and retreat; Black Spectrum Light/Wave Deflector exhausts to pass other players' ships and readies again for 1 resource per such system.
- Faction cards (T-0654 `8dfde839`): Impulse Core destroys 1, 2 or 3 ships (no zero-ship stall), Lazax Gate Folding sends 1 infantry (2 without the Custodians token) into coexistence on Mecatol Rex or invades, Reclaimer's infantry option needs a legendary planet, Valkyrie Particle Weave and Archon's Gift follow the new texts.
- Leaders and notes (T-0655 `56c74f20`): Emissary Taivra chooses wormhole types that replace the active system's own for the tactical action; Imperial Seal fires only after another player's strategic action; Support for the Throne gives 1 VP per token and the tokens are discarded on return; Malevolency only at the end of your own tactical action. It also fixed the T-0652 test fallout.
- Docs (T-0656 part 1 `4a9673a3`, steps 3-4): `pax-karty.md` shows Official / Black Spectrum 1.0 / 1.1 for the 37 changed and 10 new cards; plan chapter 14 holds the change table and U1-U6, P1-P24. Current-version lines now say PAX 1.1 in `docs/WARIANTY.md` (title, `pax-1.1` id, manifest version example), `docs/RULES.md` row 67, `docs/plans/bot-ti4-plan.md`, `docs/plans/pax-balans-plan.md` and P9 of the PAX plan.
- Open: restart the backend before manual play. Scramble Frequency vs Lucky Shot has no ruling in the rules docs yet: the user decided 2026-12-17 that a Lucky Shot that already resolved keeps its kills after a later Scramble reroll (T-0685, open, together with the T-Ro and Intimidate Council todo rulings). PAX lore: 248 of the 275 PAX entries have no PAX-specific lore text, 38 of them "mostly new" (`docs/PAX_LORE_AUDIT.md`).
- Left as they are on purpose: the parked trailer docs (`docs/trailer/{RULES,SCENARIUSZ}.md`, `docs/handoff/TRAILER.md`), the dated audit `docs/plans/pax-foundation-audit.md`, and the generated `docs/PAX_COVERAGE.md` / `docs/PAX_LORE_AUDIT.md`, whose "PAX 1.0" title is printed by the generator.
- Next: the road-to-base queue continues (designer lane T-0672 -> T-0673 -> T-0618, then the whole-game tests T-0574 and T-0257).

## 2026-12-18 — Interface readability and first game

- Raised secondary text contrast, separated gold selections from keyboard focus, and made long tooltips wrap. Updated menu, lobby, settings, deck tabs and compact hand labels.
- Home setup explains what still blocks Ready. The strategy fan leaves room for the hand on short screens and shows how to confirm a pick. The guide and fan wait for blocking key moments.
- Checked the public reference pages and the solo flow in Chromium, including the strategy table at 1280×720, 1366×768 and 1920×1080.

## 2026-12-19 - Greedy bot as app tester: PAX map, explore and novelty modes, weights, API concurrency tests, lore verdict

- LORE-1 closed after the user's lore merge (T-0694 and T-0695 cancelled, `34e24e51`); `cardLore.ts` and `paxLore.ts` stay user-curated. Relic copy test (T-0722 `4986ca91`): the Shard of the Throne copies assert which lore entry each copy reads, not its prose. Lore guide (T-0723 `b2f4ce2a`): the user's verdict - older official lore is the model, empty narrator closers are an anti-pattern, a user-approved sample before any bulk run, writer and reviewer from different model families. DS lore (T-0724 `6c6972b3`): 12 empty closers cut or folded into the image before them, all 12 approved by the user.
- Queue (T-0725 `3b63cefb`): `QUEUE.md` keeps only live work; finished rows and old session notes moved verbatim to `QUEUE_HISTORY.md`, and T-0726 was queued.
- Greedy PAX map (T-0726 Step 1 `5b3246f4`): `docs/audit/2026-12-19/GREEDY_PAX.md` maps the 15 enabled-PAX component families; 6 are invisible to evaluation (Absol laws, Absol ministers, plots, breakthroughs, leader state, Absol Political Secret). User: the bot is an app tester first, so the bot test block T-0727..T-0737 was queued (`5b3246f4`, `7185051e`: per-seat fuzz policies, saved-game starts, oracles, novelty, API double-submit and schema fuzz, UI monkey, full runner).
- Explore mode (T-0727 Steps 1-4 `90eac0fb`): `greedy.explore` (default 0, arena sets it per contestant) plays an accepted move of a random kind first so bot games reach components the evaluation cannot see; no extra RNG draw at 0. Step 5 smoke run pending.
- Evaluation (T-0728 `23e5b882`): exhausted planets count half through a new `exhausted_planets` term, relics weigh 8 and fragments 1, so the bot forges a relic whenever it can (user decision); R65 §65.8 records the numbers.
- Novelty mode (T-0732 `588dab91`): `greedy.novelty` (default 0) plays an unseen accepted move first, before explore; `src/engine/signature.py` builds the signature from pending window or phase, `action.kind` and component ids only.
- API double submit (T-0734 `69ccb94b`): six move scenarios sent twice, concurrently and stale answer 422 or 403, apply once, and match the single-apply state and history; no findings.
- QA: targeted pytest/ruff/mypy/vitest/tsc/eslint green per ticket, each with an anti-vacuity check.
- Open: T-0721 sweep run 3 (PAX corpus regeneration running), T-0726 Step 2, T-0727 Step 5, T-0729..T-0731, T-0733, T-0735..T-0737, T-0257.
- Restart the backend before a live game: the bot weight changes in `engine_config.json` are read at start.

## 2026-12-19 - Self-testing pass, window slots, release scope v1 official-only, follow-ups closed

- Schema fuzz (T-0735 `9156403b`): Schemathesis (dev extra) fuzzes every route in-process; 7 distinct 5xx recorded in `docs/audit/2026-12-19/API_SCHEMA_FUZZ.md`. Follow-up `bfa7e1b6` treats the word `cache` as generic vocabulary so gate row A is clean again.
- Fuzz breadth (T-0729 `140700f6`): `--seats` mixes greedy / random / catalog at one table over HTTP, with per-seat seeds; fallbacks and generator rejections are reported for every seat. Saved-game starts (T-0730 `335fc165`): `--from-saves` / `--from-round` play read-only copies of mid/late snapshots with exact seq replay. Oracles (T-0731 `dc17a032`): state survives save/load, web-data is identical after a JSON round-trip, heavy probes get their own flags, `phase_next` is a recorded known gap. Novelty from reports (T-0733 `8e020d4c`): versioned `--seen-file` (atomic, outside `saves/`), `--stop-when-stale`, old bundles replay unchanged.
- Bot runner (T-0737 `5eadabb7`): `scripts/full_bot_test.py` runs saves / deep / fresh / api (+ui) phases with caps, tree kill, resume and one deduped `SUMMARY.md`. Explore smoke (T-0727 Step 5 `66a78cd9`): 3/3 PAX matches, 0 errors, with `explore=0.3`.
- Playtest mode (T-0745 `bd1ab11d`, on by default, `--no-playtest`): every commit checks state invariants and stalls, a breach writes one auto bug report with a loadable save. Client reports (T-0746 `9d68905d`): any 5xx or window crash files one deduped report plus a window error boundary with Reload view. Reports to tests (T-0747 `1447ca80`): `bug_case.py --write-test` writes a strict-xfail regression test; open auto fixtures skip the generic guard until fixed. UI monkey (T-0736 `4d061709`): clicks only live enabled controls, watchdogs on no-control 15 s and no-progress 120 s, failure bundle with a loadable save, any 5xx fails the e2e run.
- Release gate v1 (T-0742 `be6b1afc`, user decision): official content only decides the state; the PAX 1.1 column and offenders are informational, T-0729/T-0745 rows closed; targets 0 red offenders.
- Window slots: one named slot and one position store per floating window, legacy per-title keys dropped, reset clears all (T-0738 `fa47f601`); Settings "Reset window positions" and the `/dev/slots` board on the real positioning path (T-0739 `1720ccc3`); fixed columns in one `windowSlots.css`, every window capped to its column, the decision window may cover only `DECISION_MAY_COVER`, nothing over the top bar or the banner (T-0740 `b5fa5228`, user decision; `docs/UI_DECISIONS.md` (e) `e0b6632a`). The geometric e2e (T-0741) is in review and uncommitted; its guard line now sits in `docs/UI_DECISIONS.md` (e) via T-0752.
- PAX choice (T-0743 `5d859197`): creator toggle and menu tile share one remembered setting, sync never forces it off, it locks once the lobby is open. Main menu (T-0744 `6456bd5f`): compact PAX 1.1 strip inside the brand block, above the fold at all four viewports. Trading table (T-0751 `20874e18`): one in-flight guard for the four table calls, controls disabled while pending or stale, refetch before re-enable, no side edit on a removed table.
- Closed in the follow-up batch after the freeze lifted (`de3317d8`, tickets T-0752..T-0767): T-0726 `d5cb6119` six-match PAX arena run (0 errors) recorded with per-family verdicts; T-0753 `e5eeb164` sustain trace records validated on ingest, malformed state is 422; T-0754 `a7a5f884` history goto seq bounded, seat and spectator tokens compared as bytes, transactions view tolerates a stale active player; T-0756 `a426d19b` Silver Flame test binds the session registry and the table API refuses a non-tradable relic; T-0758 `32bcdee7` arena replay of a replay keeps novelty off; T-0759 `67f25993` a runner crash writes a failed record and clears the finished marker so `--resume` retries; T-0761 `8828a8d3` window contact sheets drop shots from saves that failed to load; T-0762 `034ad134` the replay highlight scrolls into the visible map band left of the Activity rail at any UI scale.
- QA: targeted pytest/ruff/mypy/vitest/tsc/eslint green per ticket, each with an anti-vacuity check; ticket format guard `tests/test_tickets.py` green.
- Open: T-0741 (review, uncommitted), T-0750 and T-0757 (review, uncommitted), T-0748 (user approval before commit), T-0749, T-0755, T-0760, T-0763..T-0767, T-0257 (CPU alone).
- Restart the backend before manual play: core changes are in (sustain trace validation, neutral hit routes, playtest mode).

## 2026-12-20 - Hot-spot night run: agenda fixes, bot locks, combat, production, cleanup

- Plan (T-0768..T-0812 audit plan `4a1f692a`): hot-spot audit tickets run in one night.
- Agenda riders (T-0780 `95c878e4`): riders resolve only after the agenda's own decisions (offers, hand limit, production) are answered, through one settle and a shared gate (R51).
- Agenda empty deck (T-0781 `43e22d97`): Veto, Quash and Political Favor stay playable on an empty agenda deck, the agenda is discarded first and the reshuffled discard can reveal it again; a discard-on-reveal card seen twice in one reveal is opened instead of looping (user decision B, R51, R53).
- Agenda no-votes and reveal window (T-0770 `7aad1011`): "no additional votes" is one check, so PAX Representative Government also stops Blood Pact, Gila, Operation Archon and the bot vote generator; (T-0771 `28b50c62`): the WHEN window after a reveal resets per agenda, an already-voted player is no longer blocked, real influence tie test.
- Agenda preview (T-0772 `a15f9fa5`): web data sends unconditional and conditional extra votes (Argent Zeal, Hacan Gila, Keleres Archon, Shard of the Throne, Predictive Intelligence, Executive Order trade goods), one `voterSeats` helper in the ballot, seat counts and PlayerTab.
- Predictive Intelligence (T-0782 `a81feb92`, T-0819 `d35d9e14`): server and vote screen count PI only on top of ordinary votes and refuse it as the only vote source; the disabled toggle says why (user decision 2026-12-19, R55, R57).
- Bots (T-0813 `e6eb3707`): bot moves carry `X-Expected-Seq` and the game lock refuses a stale move with 409 after settling due windows; (T-0814 `3288e20e`): the bot runner skips the legal-move scan while the state seq is unchanged.
- Combat hits (T-0800 `67539762`): directed hits count a Sustain Damage use as the hits it cancels (Non-Euclidean Shielding no longer stalls), sustain waits for Courageous picks, Hylarim notes no longer mutate the input state; (T-0801 `db6b2d12`): Raid Formation blocks hit assignment only while its offer is live; (T-0802 `220d2437`): stalemate detection counts every die a roll throws (galvanized, roll-twice).
- Combat windows (T-0806 `66968e09`): a second reaction in the same step opens after the first quick-settles (Bribery no longer lost) and "More time" also moves the bluff close; (T-0812 `bdd679fa`, follow-up `ee84cf66`): the five hit-assignment openers share one helper and one hit-target parser, central-points guard green again.
- Proxima (T-0811 `56f5b178`): Bastion Proxima Targeting VI no longer writes the round-end bombardment marker, so it cannot score Make an Example of Their World.
- Production budget (T-0803 `42e67ede`): validation counts off-board planets and blocks on planet-ship blockades, the same ready planets and blockade the window shows; (T-0804 `4ded050a`): card-grant units do not use PRODUCTION capacity and adjacent placements reach the produced-units hooks; (T-0805 `b04805e8`): the production window prices and limits units like the server (grant multipliers and limits, discounts, free units).
- Objectives (T-0807 `7b73a9df`): spend objectives count planets and trade goods exactly like the payment (Mirror Computing, The Triad, ocean cards); (T-0808 `1f8efe69`): space stations are not planets (R23.1) and docks come from the unit catalog; (T-0809 `16de98d1`): progress is evaluated once per web-data build (8 players / 10 objectives: 371 -> 81 evaluations).
- Activity feed backend and text (T-0768 `5e48b280`): legendary planet ACTION keeps its planet id, no false rider, law-token spends credit the spender, boost requests match the requester, Reverse Engineer on an empty deck; (T-0769 `ec918c49`): captures name the planet, vote counts are spaced, component and reveal-source names, infantry plural, host toggles; (T-0773 `d25f0048`): only new rows are parsed and rows and filter counts memoized, cost no longer grows with history; (T-0810 `26820010`): contract guard ties every emitted action to its own headline.
- UI (T-0775 `33201658`): exploration header is the shared ds SceneHeading, edge to edge, invasion reuses it; (T-0783 `48ef47b2`): notice toast fits its content; (T-0784 `df3bdd0a`): battle window and hand dock share one `--ds-scene-side` inset; (T-0785 `3413ab3d`): combat unit hover info stays in one fixed place under the centre column; (T-0786 `619b8cbf`): breakthrough ability text sits on a solid DS box; (T-0760 `a93c6ab1`): the closed-chat launcher sits in the left-column chat slot.
- Codex and guards (T-0767 `78a77c54`): the exploration tile shows the lore of every copy (Enigmatic Device ed1 + ed2); (T-0774 `53aea8f5`): tests pin the save-load content-set guard and that adopt()/clone() never alias containers.
- Cleanup (T-0815 `9571c5be`): 16 unused core helpers deleted; (T-0816 `a0a70737`): tests call the production paths and 11 test-only core helpers deleted; (T-0817 `83aaa0fc`): five unused frontend modules deleted, deck browsing stays in DeckInspector; (T-0820 `58769d98`): TableRoll layout test reads the turn-controls inset from windowSlots.css.
- Open: T-0748 visual baselines await the user's OK on the contact sheet (baselines are local-only); T-0818 after T-0748; T-0749; T-0257 night run last.
- Known issues: `/dev/slots?activity=1` at 1920x1080 the turn-actions covers the hand dock (pre-existing, needs a ticket); Senate `voterSeats` ignores Executive Order trade goods (idea); `actionCardPool` / `deckPiles.entriesFromIds` multi-copy lore gap (idea).
- Restart the backend before play: core and assets changes are in.

## 2026-12-20 - T-0824 timing override rulings check and T-0257 night audit

- Reaction timing check (T-0824 `0ded71f9`): the four reaction cards whose coded timing differs from their card text (official Emergency Repairs; PAX Salvage, Bribery, Confusing Legal Text) are all coded right per the rules authority; paste-ready `ruling=` / `reason=` values for the T-0825 guard are in `docs/audit/2026-12-20/TIMING_OVERRIDES.md`. The same commit adds the architecture deepening plan, the glossary and tickets T-0821..T-0828.
- Night audit (T-0257, report `docs/audit/2026-12-20/NIGHT_RUN.md`, HEAD `0ded71f9`, 15:59-22:05): old dumps 9 archived as passing, 3 PAX `pax-1.0` dumps obsolete (`archive/obsolete_pax-1.0/`), 3 killed at the 75-min cap. Full bot test run with `--cap-saves 60 --cap-deep 120 --cap-fresh 60 --cap-api 15` (script defaults are 20/40/20/10): 0 failures, 0 dumps, 630 of 744 components never fired. Official greedy to 10 VP: 3p 6/6 valid at round 9 with a winner; 4p 2/4 valid, 2 stalls at round 7 ACTION - a `REACTION` window open for p2 (`combat.won:after`) while p3's `table_open` / `boost_request` succeeded, leaving `of106` p2 N'orr Supremacy (mandatory) and `of107` p1 Dame Briar (optional, the `bo105` hook) pending. Gate row D stays RED (10 games, 2 failures; 1 undated dump), rows A/B/C/E green, F not run.
- Open: director tickets the 4p stall and decides the 3 unfinished old dumps (official mixed65, pax mixed58, pax siege83); greedy explorer generated an illegal Fighter II `offer_accept` (algorithm problem, 6 rejections in 4p); PAX greedy skipped (v1 is official-only).
- No `src/` change in either item - docs and audit artefacts only.

## 2026-12-21 - Deepening day and online beta prep: public mode, closed vocabularies, bot offer answers, text pins

- Public mode (T-0831 `ba709456`): `--public` (implies network) never treats a loopback or tunnel request as host, the host link still works, and the lobby cannot be switched off in public mode.
- Activity vocabularies (T-0821 `c7993bd8`): fact types and actions are closed `Literal`s; `Activity.from_stored` maps an unknown action to "update" and drops unknown fact types, so old saves still load. The renderer (T-0823 `c2a2b21a`) runs on the generated vocabularies, exhaustive with a neutral fallback; the "trade opened with me" transmission cue now fires on `transaction.opened`. `scripts/gen_frontend_contracts.py` (T-0822 `2c82d3b9`) writes `frontend/src/entities/data/activity.gen.ts` plus a sync guard.
- Drift guards (T-0825 `6b5019db`): reaction timing overrides that differ from the card text carry a reason and ruling id (Emergency Repairs; PAX Salvage, Bribery, Confusing Legal Text), with a load-time guard on the bound content set. Component-id tables are pinned to the catalog with an AST ratchet (T-0826 `f2d3a64c`, tests only). Text pins (T-0827 `c58c644c`) land in `docs/audit/text_pins.json`: 439 official and 454 PAX catalog components, 34 PAX seeded unverified; leaders, abilities, techs, units and factions are not pinned yet (director follow-up). Gate row B (T-0828 `829c5ddf`) now reports unverified / text_changed / stale_pin - official decides the state, PAX 33 unverified is informational.
- Bot offer answers (T-0829 `6675d03d`): offers try multi-select picks combined with the choice that enables them (N'orr Supremacy tech plus prerequisite skip; the 4p seed 201 stall). Known limit: two dependent multis are not cross-combined (Discretionary Spending).
- Core process globals (T-0833 `2fde306f`): per-task storage via `ContextVar`s with explicit binds at every entry - request, middleware settle, bot step, inline executor, `simulate.Table`.
- QA: targeted pytest/ruff/mypy/vitest/tsc/eslint green per ticket, each with an anti-vacuity check.
- In progress: T-0830 - 3 fixed dumps archived to `fuzz_reports/archive/fixed_2026-12-19/`, official 4p seed 201 re-run running.
- Next: T-0830 report, then the exe build for the user's playtest; Block 98 online beta resumes at T-0832/T-0834 afterwards.
- Restart the backend before play: the new `--public` flag and the core changes need a fresh process.

## 2026-12-21 - Asset data vs AsyncTI4 upstream check (no code change)

- Trigger: DS Reverie Implants (`florzenbt`) in `assets/data/breakthroughs/ds_breakthroughs.json` has an older text than the mod card. Every `assets/data/**.json` entry was compared with AsyncTI4 `master` and each difference classified as "our edit since the import `2c58321c`" or "upstream changed, we never touched it".
- **Do not re-sync Black Spectrum, Absol or Uncharted Space from AsyncTI4.** All 83 differences on PAX-listed ids (`assets/config/pax.json`: BS 190, Absol 84, US 51) are our deliberate PAX 1.1 / Black Spectrum Beta 0.1 edits (T-0222, T-0647, T-0650..T-0655, Space Dock II 4/+5). Upstream still carries BS 1.0 and lacks the 1.1-only cards, so a sync would revert PAX 1.1. Uncharted Space differs only in the unused `window` field. No upstream update touches a PAX card.
- Official (base/PoK/Codex/TE): upstream changes are wording only (`in`/`into`, `gain`/`gains`, `6 resource`/`6 resources`, Memoria II / Prototype War Sun II phrasing), TE faction-sheet image URLs and a flavour typo. No rule or number change. Our ~38 duplicate action-card entries (`probe2`, `bribery3`, `veto2`, ...) are gone upstream - check the deck builder before ever dropping them. `units/pok.json` `nomad_flagship.upgradesToUnitId` is `nomad_flagship2` upstream (field unused in `src/`).
- Stale and unused: DS (80 text changes, 22 new entries) and Blue Reverie (10 text changes). Neither is in PAX or in code. Refresh them from upstream as the first step if those factions are ever added - never code from the current texts.
- No ticket opened. Re-run the comparison only by hand. The throwaway scripts were not kept in the repo.

## 2026-12-21 - T-0847 hand dock centred, Filter button removed, card timing word helper

- Hand dock (T-0847): `BottomHandDock.module.css` centres the dock on the viewport and drops `--activity-w` from `--dock-w`, so opening the Events rail no longer moves or shrinks it. Width is `min(880px, max(min(300px, calc(100% - 24px)), calc(100% - 2 * var(--dock-side))))` - the 300px floor keeps the dock usable on narrow screens, where it may sit under a side slot; the battle / invasion scene override stays.
- Filter removed: `BottomHandDock.tsx` has no Filter popover, `filterOpen`, `useVisibleHandTabs` or `HAND_TABS_KEY`; all six tabs (Planets, Action cards, Objectives, Notes, Relics, Techs) always render and a stale `ti4_hand_tabs` localStorage value is ignored.
- Timing word (`cardTiming.ts`, new): pure `timingWord(window)` returns ACTION / AFTER / WHEN / BEFORE / START / END, or `null` for the ambiguous start-or-end window (Emergency Repairs), for T-0848. `useCardLabel` in `HandCard.tsx` also returns `timing` for action cards, no visual change yet. Tests pin the exact word for every distinct `window` in `actionCards.ts`.
- `cardZoneLayering.test.ts` pins the centred formula, the 300px floor and that `--dock-w` does not read `--activity-w`; `docs/UI_DECISIONS.md` section (d) records the user decision (2026-12-21).
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean, eslint clean on `BottomHandDock` and `TurnControls`, vitest on `BottomHandDock` + `TurnControls` 27 files / 176 tests passed. Anti-vacuity: putting `--activity-w` back failed the formula pin; reverting the floor failed the floor pin.
- Next: T-0848 uses `timingWord` for the new hand card look; T-0849 moves the turn panels and re-checks the gate row E slot sweep.

## 2026-12-21 - T-0845 synthesized UI sounds and hover tick

- Interface sounds are WebAudio recipes instead of Kenney files: `uiSynthRecipes.ts` (typed `SOUNDS` table, runtime `UI_SOUNDS`, `uiRecipe(name)`) and `uiSynth.ts` (`renderRecipe` builds oscillators, envelopes, optional low-pass and deterministic noise; `playRecipe` plays into the `"ui"` channel through the new `audioEngine.channelInput`). `uiSounds.ts` runs the recipes, so no `/static/extra/sfx/ui/` requests are made any more; the dead `preloadAudio` and `uiUrl` exports are deleted.
- Quiet hover tick (`"hover"` added to `UiSound`): one capture `pointerover` listener, mouse only, played only when the closest clickable differs from the last one; `lastHovered?.contains(target)` stops it from re-firing while moving inside the same element.
- Cancel / Close / Back / No / Dismiss / Not now and `×`/`✕`/`✖`/`✗` labels play the falling `"close"` sound (`soundForClick`; a `data-sound` override still wins). Word matches need a word boundary and glyphs need end of label or whitespace, so `Backup`, `Confirm`, `Notes` and a button reading `×3Destroyer` stay `"click"`.
- Graphs disconnect when their last source ends (immediately for an empty recipe), the noise buffer is cached per `BaseAudioContext`, `CHANNEL_TRIM.ui` goes 0.35 -> 0.6, and `RecipeHandle.oscillators` plus the test-only `RenderOptions.startAt` are dropped.
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean, `npx eslint src/shared/audio` clean, `npx vitest --run src/shared/audio` 30 passed. Anti-vacuity: reverting the `CLOSE_LABEL` lookahead failed the glyph test; removing the `onended` disconnect failed the cleanup test.
- Next: T-0846 `/dev/sounds` page; BottomHandDock QA and the commit stay with the orchestrator.

## 2026-12-21 - T-0846 /dev/sounds page, T-0850 main menu PAX test

- `/dev/sounds` (T-0846): `DevSoundsPage.tsx` lists every UI synth recipe (`UI_SOUNDS`: Play, live sliders for every numeric field, Reset, Copy recipe as a TS literal into `uiSynthRecipes.ts` with a textarea fallback when the clipboard fails and a "Press Ctrl+C" state - it never reports Copied on a failed copy), every battle/map sound (`BATTLE_SOUNDS` in `battleSound.ts`, a `satisfies Record<SoundName, string>` label map so a missing name fails `tsc`), faction voices, transmissions, music moods and the menu theme (stops on unmount). `battleSound.loadSampleIndex()` is an exported memoised single fetch/parse path shared by `preloadBattleSounds` and the page. Route and "Sounds" index link added; `DevSoundsPage.test.tsx` covers plays, slider edit, Copy/Reset, copy failure, the Unlock audio hint, voices and music.
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean, eslint clean on the touched files, vitest `src/pages` + `battle` + `audio` + `styles` 775 passed. One flaky failure on a first run under parallel load, green on re-run.
- Builder trial note: the Muse Ember builder needed 3 rounds on T-0846 and 2 on T-0845 / T-0847, all reviewer-driven fixes, no tool failures.
- Main menu PAX test (T-0850 `1adf39da`): the T-0743 case follows the user's new PAX 1.1 description (478b9ccd; punctuation only fixed in `MainMenu.tsx`), asserts the switch is unchecked by role on a fresh load and keeps the `On by default` absence check. PAX stays off by default (user decision 2026-12-21).

## 2026-12-21 - T-0848 hand cards restored, T-0855 /dev/sounds silent Play

- Hand cards (T-0848, Attempt 3, ticket `docs/tickets/T-0848-bare-hand-card-look.md`): the "bare card" look was rejected by the user. User decision 2026-12-21 restored the 2026-12-01 (`06452f4f`) upright framed hand cards, smaller (78x146), one fixed size on every dock tab including Techs, single-line ellipsized name plus a short timing word (Emergency Repairs START/END), and the dock tray fixed at 176 px so it no longer jumps between tabs. Seven action cards and six notes fit at 1920x1080. Touched `frontend/src/domains/game-shell/components/BottomHandDock/` (CSS, `BottomHandDock.tsx`, `HandCard.tsx`, `cardTiming.ts`, three test files). Opus shot check OK: `fuzz_reports/T-0848/restored/compare.png`, `fuzz_reports/T-0848/restored/check.png`. TS, ESLint and Vitest green; build and backend QA skipped (frontend only).
- `/dev/sounds` silent Play (T-0855 `42433e53`): battle and map Play on `/dev/sounds` produced no sound because of a persisted battle mute and a suspended `AudioContext`. Fix: mute banner with an Unmute action, shared `playWhenReady` helper that waits for the audio context to resume.
- Builder trial note: the Muse Ember builder needed reviewer-driven reworks but no tool failures; the designer needed 3 attempts on T-0848 because the user changed direction.

## 2026-12-21 - T-0851 UI sound candidates pipeline

- `scripts/ui_sounds.py` (new, stdlib + ffmpeg only): `fetch` / `prepare` / `import <mapping.json>`. CC0-only gate per pack (`SOURCE.txt` needs a `LICENCE: CC0` line; `NOT CC0` / `UNVERIFIED` lines do not count), zip-slip guard (rejects `\`, `:`, `..`, absolute entries and asserts the resolved path stays inside the target), http(s)-only downloads, ffmpeg preflight before any write, `prepare` fails fast on case-insensitive stem collisions. `import` is render-then-swap: every file renders to `.<target>.tmp` (`-f ogg`) first, old `ui/<role>*.ogg` are replaced only after all ffmpeg runs succeed, and `ui/LICENSES.md` records role -> pack, original file, source URL and licence.
- `frontend/src/shared/audio/uiSoundLevels.json` (new): all 16 roles plus `_candidate: -27`, the single levels table for script and frontend. `src/api/routers/audio.py` adds the `ui_candidates` manifest key (sub-folders of `assets/extra/sfx/ui_candidates/`, `raw/` excluded, `{}` when missing). `assets/extra/sfx/ui_candidates/` is git-ignored; the 15 old Kenney `.ogg` and `LICENSE_Kenney_CC0.txt` in `assets/extra/sfx/ui/` are removed with `git rm`, so `ui` is empty.
- Result of the local `fetch` + `prepare`: `kenney-ui-audio` 52 candidates at -27 LUFS (mono 48 kHz Vorbis, ffprobe-checked). `sfxmint-soft` / `sfxmint-crisp` need a free `SFXMINT_API_KEY` or a manual pack ZIP dropped into `raw/`; `foleykit-ui` has no GitHub release; the `scifi-oga` page returns 404; itch.io `scifi-audex` is Royalty-Free, not CC0, and is skipped. 0 files for those four.
- QA: `uv run pytest -q tests/test_audio.py tests/test_ui_sounds_script.py` 42 passed, ruff and mypy strict clean, `scripts.ui_sounds --help` OK, fetch+prepare re-run, `import` smoke-tested in a sandbox (real run is T-0854). Anti-vacuity checks in attempts 1-3, each reverted then restored.
- Backend restart needed: `build_manifest` gained the `ui_candidates` key.

## 2026-12-21 - T-0852 UI sounds play sample files

- `playUi` resolves in three stages: DEV audition override -> shipped sample file -> synth recipe. The audition comes from `localStorage["audio.uiAudition"]` (`getUiAudition` / `setUiAudition` / `clearUiAudition`) and is ignored outside `import.meta.env.DEV`; it plays with gain `10^((role - "_candidate") / 20)` from `uiSoundLevels.json` (`levelGain`). Shipped files in `assets/extra/sfx/ui/` are grouped per role by `groupUiFiles` (`click.ogg`, `click-1.ogg`, ...), one variant is picked at random and keeps the existing micro-variation `rate`. A `playFile` that resolves `false` (locked audio, broken file) falls through to the next stage, ending at the synth recipe.
- Files: `audioManifest.ts` gains `ui_candidates` on the type and `EMPTY` plus `uiUrl` / `uiCandidateUrl` (each path segment encoded); `+uiSoundFiles.ts` holds the helpers (`groupUiFiles`, `levelGain`, audition store) and derives the role set from `UI_SOUNDS`; `uiSounds.ts` loads the manifest lazily once via exported `preloadUiSounds()`; `audioSettings.ts` `CHANNEL_TRIM.ui` back to 0.35 with a fixed comment.
- Tests: `audio.test.ts` drops the old "no longer fetches UI sample files" case and pins the resolution order (shipped file, variants via stubbed `Math.random`, synth for a role with no file, DEV audition gain `10^(-7/20)`, audition cleared, both `playFile -> false` fall-throughs); `+uiSoundFiles.test.ts` covers grouping, `levelGain` and the audition store. `DevSoundsPage.tsx` only gained `ui_candidates: {}` in its `EMPTY_MANIFEST` literal.
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean, `npx eslint src/shared/audio` clean, `npx vitest --run src/shared/audio src/pages src/domains/setup` 48 files / 589 passed. Manual browser check skipped: `assets/extra/sfx/ui/` is empty, so the shipped path is only covered by mocked-manifest tests.
- Next: T-0853 `/dev/sounds` candidate picker (calls `setUiAudition(role, ["pack/file.ogg"])`); T-0854 runs the real `scripts.ui_sounds import` that fills `assets/extra/sfx/ui/`.

## 2026-12-21 - T-0853 /dev/sounds Candidates picker

- Candidates section (T-0853, Attempts 1-2, ticket `docs/tickets/T-0853-dev-sounds-candidates.md`): new `Candidates` region above Interface on `/dev/sounds`. Active-role chips (default `click`), one collapsible group per pack with `.ogg` files only (pack name + filtered count), per-file Play at the role's level (`levelGain`; the role it is assigned to, the active role when unassigned and preferred when the file is assigned to it), an "Assign to <role>" toggle writing the DEV audition store (`setUiAudition` / `clearUiAudition`, heard in a game tab without reload; a `storage` listener keeps tabs in sync), a per-role summary with remove + "no file - synth", Copy mapping JSON (`scripts.ui_sounds import` accepts it; disabled while empty) and Clear all. Clipboard-with-fallback moved out of `InterfaceSoundCard` into a shared `useCopyText` hook.
- Files: `frontend/src/pages/DevSoundsPage.tsx`, `DevSoundsPage.module.css`, `DevSoundsPage.test.tsx`.
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean, eslint clean on the two touched TS files, `npx vitest --run src/pages/DevSoundsPage.test.tsx src/shared/audio` 62 passed; anti-vacuity mutations reverted after the run.
- Manual two-tab audition and the real `scripts.ui_sounds import` were not run here.
- Next: user picks the sounds on `/dev/sounds` and copies the mapping; T-0854 runs the import that fills `assets/extra/sfx/ui/`.

## 2026-12-21 - T-0849 turn panels on the left column

- Strategy card zone and turn action panel now live in the left column under clock and game state; Decisions and chat sit in the right column beside the Events rail (`windowSlots.css`, `TurnControls.{tsx,module.css}`). Opening Events no longer squeezes the turn controls. `--hud-right-w` is now a CSS token (chat + Events clearance) and `--hud-card-top` is removed; consumers repointed: BottomHandDock, HoldControls, TableRoll toast, StrategyPrompt, CapacityModal, floating toolbar chip.
- Compact strategy cards below 940 px layout height with a side grip, and three held cards shrink to fit the 300 px column. `MoreBelowAnchor` scroll cue in the turn panel; fold tabs (phase / turn / tactical) share the left foot; `/dev/slots` placeholders 300 px. The `docs/UI_DECISIONS.md` (e) column sentence was updated by the orchestrator. Attempts 1-3 and the full result notes are in `docs/tickets/T-0849-turn-panels-left-column.md`.
- Result: at 1366x768 the hand shows 7 whole action cards instead of 3, in both Events states; 7 at 1920 and 2560. Dock unchanged (centred, 300 px floor, 176 px tray, 78x146 tiles).
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean, eslint clean, Vitest 1757 passed, Playwright `window-slots.e2e.ts` 2 passed (gate row E green, no geometry failures). Opus shot check OK (`fuzz_reports/T-0849/after/`, `fuzz_reports/T-0849/areas-1920x1080.png`). Backend and unrelated e2e skipped (frontend layout only).

## 2026-12-21 - T-0856 Techs tab tiles back to their original look, T-0854 deferred

- Techs tab (T-0856, ticket `docs/tickets/T-0856-dock-tech-tiles-original-look.md`): user reported the hand dock Techs tab as a regression from T-0848 (`e75b59d0`). The tech-grid overrides were removed from the shared `.fan .card` rule in `BottomHandDock.module.css` and the pre-T-0848 wrapping `.techFan` / `.techGroup` rules restored; each dock tech tile is scaled to 110% with `zoom` (layout space, so the wrap, the tray scroll and the hit area all follow the new size). Tile heights at 1920 / 1366 went from 26 / 22.09 px to 28.59 / 24.30 px. The hand cards and the 176 px tray are unchanged; with many techs the tiles scroll inside the tray.
- T-0854 deferred: the user rejected all current Kenney UI sound candidates, so the synth UI recipes stay.
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean, eslint clean, Vitest 971 passed. Opus shot check OK: `fuzz_reports/T-0856/compare-1920.png`, `compare-1366.png`. Build and backend QA skipped (frontend only).

## 2026-12-21 - T-0862 map-pick pack: quick landing, map choices, Warfare confirm

- Quick landing: in a simple tactical invasion the player stages ground forces by clicking the glowing planets on the map (+1 of the armed type per click; a single cargo type is auto-armed). No overlay and no planet cards: the action panel keeps the armed unit chips, one summary line per staged planet/type with a remove-one (-) control, and one `Land N units` button; non-simple / component invasions keep the planet-card scene. `frontend/src/domains/invasion/InvasionPanelBody.tsx`.
- No planet or system lists in decisions: Hope's End mech options and the PAX Minister of Exploration planet options carry `ref=("planet", ...)`; Emelpar (Acropolis) and Domna are split into single-kind dependent fields (kind -> planet/tech/relic/legendary/leader/breakthrough; source system -> ship chips -> destination system), so planets and systems are clicked on the map while non-map options stay chips. `src/core/hooks/planets_legendary.py`, `src/core/hooks/agendas_pax_2.py`.
- Warfare confirm: clicking a system during the Warfare primary shows the activation confirm bubble ("Activate <system> with Warfare?", "No command token is placed and your tactic pool is not spent."); only Activate submits, Cancel sends nothing, and the Warfare variant is exempt from the normal activation legality auto-close. `frontend/src/state/appStore.ts`, `frontend/src/domains/map/components/ActivationConfirm.tsx`, `frontend/src/domains/strategy/cards/Warfare.tsx`.
- Bot and guards: `param_variants` in `src/engine/legal_tactical.py` varies dependent `choice` fields, honours `when` conditions and keeps `exclusive` branches separate (no both-branch answers); AST guard `tests/test_option_map_refs.py` fails on a `planet:`/`mech:` option value without `ref=`; `docs/UI_DECISIONS.md` and the tutorial `guides/invasion.ts` landing step now describe map-click landing.
- QA: ticket backend list 366 passed, ruff and mypy clean on the touched hooks and tests; `npx tsc --noEmit -p tsconfig.app.json` and eslint clean; vitest on invasion/offers/strategy/map/TacticalActionWindow 87 files, 561 tests passed; `e2e/tactical-flow.e2e.ts` 1 passed (attempt 2; Playwright skipped in attempt 3, tutorial string only).
- Follow-ups: old combined Emelpar/Domna answers (`target=`, `move=`) are accepted only at effect level, not through `accept_offer` (the validator regenerates inputs and drops unknown keys); saves store no answers, so saved games still load and present the new form. Builder trial note: Muse Ember needed 3 attempts - attempt 1 missed two callers of the changed answer shapes and the bot enumeration, attempt 2 introduced an exclusive-branch illegal-candidate bug in `param_variants`, attempt 3 was clean; no tool or endpoint failures.

## 2026-12-22 - T-0832 accounts and invite links backend

- A player opens an invite link, registers with a nick and password (`POST /account/register`), then logs in (`POST /account/login`), sees themselves (`GET /account/me`) and logs out (`POST /account/logout`). The session is an httpOnly, `SameSite=Lax` cookie (`Secure` behind `x-forwarded-proto: https`); the DB stores only a hash of the token. Passwords are scrypt with a random per-password salt and stored parameters; no password or raw invite token is stored, logged, or returned beyond the one response that must carry it.
- The admin gets `POST/GET/DELETE /admin/invites` (single use, 7-day default expiry, revocable) and `GET /admin/accounts`, `POST /admin/accounts/{id}/block|unblock|reset-password`, `DELETE /admin/accounts/{id}`. A blocked or deleted account loses its sessions at once, and a password reset revokes all old sessions. Admin routes use the new `AdminOnly` dependency (`src/api/actor.py`), which also passes trusted local mode. The first admin is created from the host PC only: `uv run python -m src.api.accounts create-admin <nick>`.
- Local play stays login-free: account routes and the session cookie are additive, seats still come from seat tokens, and nothing requires an account outside public/network mode. Accounts live in `saves/accounts.sqlite` - the `.sqlite` name keeps it outside the `*.db` game-save glob (attempt 2 fix). `_seat_identity` merges the session cookie into the request identity. `/network/me` gained separate `account` and `admin` fields; `authenticated` keeps its game-token meaning (host / seat / member / spectator).
- Login throttle: failed logins per nick back off exponentially (60/120/240 s, capped at 900 s and 1 h from the first lock, full decay after the window); `unblock` clears the nick's row. Per-nick in-process lock allows at most one running verify plus one waiter per nick, others get 429 at once. Known limits: blocking an account does not close a live seat or WebSocket until T-0835 (no account-to-seat mapping yet), and throttling is per nick, not per source address - a stranger can re-lock a nick in a new window; per-source throttling is not built and not ticketed yet (QUEUE.md Backlog).
- New routes and the `accounts_path` injection (`create_app(accounts_path=...)`, default `saves/accounts.sqlite`, in-memory when no saves dir) need a server restart. Changed files: `src/api/accounts.py` (new), `src/api/routers/accounts.py` (new), `src/api/app.py`, `src/api/actor.py`, `src/api/seats.py`, `src/api/routers/network.py`, `tests/setup_helpers.py`, `tests/test_accounts.py` (new), `tests/test_accounts_api.py` (new), `tests/test_actor_guard.py`, ticket `docs/tickets/T-0832-accounts-and-invites-backend.md`. QA: ticket suites 507 passed, ruff and mypy strict clean; full suite skipped per ticket.
- Builder trial note: Muse Ember built attempts 1-3; the DeepSeek reviews found the save-glob collision (`accounts.db` read as a game save), scrypt running under the game lock, and a presence write outside the lock. The throttle was rewritten by DeepSeek in attempt 4 (reservation rows replaced by the per-nick lock) and reviewed by Muse Ember.

## 2026-12-22 - T-0863 held end-of-turn window, automatic hand-over

- Player view: after the last action or a pass, when there is an end-of-turn option to resolve (legendary planets such as Hope's End, Exterrix, Jupiter Brain; Codex, Heart of Ixth, Predictive Intelligence, Mercer / Garv and Gunn boosts, the Thunder's Edge expedition) the options open at once in one held window and the turn stays with that player. When every option is used or declined the turn passes to the next player by itself - no End Turn click. Nothing to resolve -> manual End Turn as today; with Fleet Logistics the window comes only after the second action. Forced ends (Coup d'Etat, Nullification, Starlancer, elimination) take the same path: the turn is held through the window and an affordable expedition stays offered, declined by the End Turn click.
- One expedition payment source: `expeditions.cheapest_payment` is the single cost and legality source for `expedition_affordable`, the engine's end-of-turn candidates and the referee payment (Trade Goods, Mirror Computing's 2/TG trade good value); the duplicate engine helper is removed.
- Shared button rule: `expeditionButton.ts` (`turnButtonBlockers`, `isTurnEndWindow`) drives both `TurnControls.tsx` and `GameStatePanel.tsx` - Pass disabled with a tooltip while the window is held, End turn disabled during an open production grant or a pending Thunder's Edge placement, held forced ends (Coup d'Etat) keep End Turn and Expedition enabled. web-data now exposes per-player `turnEndedEarly` (`src/api/web_players.py`) so such a turn can still act; the coach hint says "End-of-turn options" instead of "press End turn". Activity records `turn.end` once, at the hand-over commit.
- State: `TurnEndWindow.held` is a new field - a backend restart is needed to serve it; old saves still load (the field defaults to False, the old post-hand-over pause). Ticket `docs/tickets/T-0863-end-of-turn-window.md`, rules R31.10 / R50.1 / R54.8 / R60 and `tests/test_end_of_turn_window.py` (24 tests: window after the last action and after a pass, not between Fleet Logistics actions, auto hand-over, Crisis skip wrapping to the ending player, Jupiter Brain after a Thunder's Edge placement, resume from a real save file, HTTP flow).
- QA: full suite run by the orchestrator in an isolated worktree - 12432 passed, 112 skipped, 3 failures there only because the git-ignored images were missing (green in the main tree); frontend 1194 passed; ruff and mypy strict clean.
- Builder note: Muse Ember built attempts 1-2; DeepSeek built attempt 3 and the closing fix. The DeepSeek reviews of attempt 2 found a Coup d'Etat dead end, a lost Crisis skip in 2-player games, Mercer ending the turn silently, a false `turn.end` entry and an End Turn click past a pending Thunder's Edge.

## 2026-12-22 - T-0834 several tables in one server: table registry and routing

- Result (`08e9a516`): several games run side by side in one server, each with its own save directory (`saves/tables/<id>`), chat, seats, socket broadcasts, bot runner, playtest watch and bug/playtest reports (`bug_reports/tables/<id>`). Every HTTP request and WebSocket connection belongs to one table named by `X-Table-Id` (header) or `?table=` (query); no table named = the default table exactly as before. `TableRegistry` (`src/api/tables.py`) owns `create` / `get` / `close`, and the default table; other tables are not reopened automatically after a restart until T-0835; closing is a pause (runner stopped, sockets closed with 1001, store closed) and recreating the same id resumes its save. No HTTP route creates tables yet - that is T-0835. Public mode makes known and unknown tables indistinguishable (401/4401 without a valid session; 404/4404 only when authenticated), and an admin account has host rights at every table (intended).
- Ticket `docs/tickets/T-0834-table-registry-and-routing.md`; `+src/api/tables.py`, `src/api/context.py`, `src/api/app.py`, `src/api/bot_runner.py`, `src/api/__main__.py`, `src/api/connection_manager.py`, `src/api/bug_reports.py`, `+tests/test_tables.py` (34 tests), `tests/test_bug_report.py`. Server restart needed: new module, routes and per-table wiring.
- QA by the orchestrator in an isolated worktree: full backend suite minus `tests/engine` -> 12041 passed, 112 skipped, 3 failures only from missing git-ignored images (green in the main tree); `tests/engine/test_bot_runner.py` -> 19 passed; ruff and mypy clean. The rest of `tests/engine` was not run for this ticket.
- Reviews: code review approved; the ponytail review still asked for changes to closing a table (retry after a timed-out close, close-handle cleanup), which the user decided on 2026-12-22 to carry over to T-0835. Builder note: DeepSeek built all three attempts, Muse Ember reviewed; the reviews found a table-existence leak in public mode, a store closed under a running request and a double-create race.

## 2026-12-22 - T-0864 trades logic: both columns editable, requests from the partner's note catalogue, promises as debt tokens

- Result (`d7bad34`): at a trade table both players edit both columns - "you give" (own items) and "you get" (a request for the partner's trade goods, commodities and at most one promissory note from the catalogue of notes that partner could own; the partner's hand stays hidden). Any edit clears both Ready flags, and the exchange runs on two Ready carrying the table's public stamp, so a delayed Ready on an old or edited table is refused neutrally. "Promised for later" rows become debt tokens on exchange, by kind (`tg`, `commodities`; old saves load as `tg`). A partner's invalid item at execution clears only that side's Ready and names nothing in the response, web-data or Activity; the stamp is an integer carrying no table content. Trade-step offers and flags clear when the step ends (step close, skip, elimination, Coup) and old saves with a leftover flag recover through ordinary edits and Ready.
- Files: ticket `docs/tickets/T-0864-trades-logic.md` (Attempts 1-4); `docs/rules/R47.md` §47.1c; `src/core/{transaction,transaction_table,debt,game_state,save_migrations,activity,skip_flow,elimination,strategic_action,action_budget}.py`, `src/core/hooks/reactions_stop.py`; `src/api/{routers/transactions,schemas/cards,web_game,web_players,bot_http}.py`; `src/engine/{actions_social,legal_social}.py`; frontend `useBoardEditor.ts`, `TurnControls/{TradingTable,TransactionModal,transactionItems}.tsx`, `ActivityPanel/describeActivity.tsx`, `DebtTokens.tsx`, `Trade.tsx`, `CommandWing.tsx`; tests `tests/{test_transaction,test_trade_deal,test_activity,test_bot_seat,test_cooperative_turn_end}.py`, `tests/rulings_general/test_rulings_deals.py`, `tests/engine/{test_legal_choices,test_parity_social}.py`, `tests/factions/`.
- Backend restart needed: save schema 4 (debt token kinds, migrated on load).
- QA: full suite in an isolated worktree - 12504 passed; its 3 failures are the missing git-ignored images (those files pass in the main tree). Targeted `tests/test_trade_deal.py tests/test_transaction.py tests/test_bot_seat.py` after the four tests-only additions of Attempt 4: 81 passed; frontend vitest 467 passed.
- Reviews: code review APPROVE; ponytail's last Should fix (missing tests) was closed by Attempt 4 on the user's decision (tests only; no production change).
- Open, not fixed: a bot's counter may drop more than it must, and may lower a promised amount in a Trade-step deal; the stamp is unique only without an undo.
- Not part of this: the new transaction look - T-0866 is on hold, the user plans it with the director.

## 2026-12-22 - T-0870 three sound sets (C1, C2, C3) switched live from /dev/sounds

- `/dev/sounds` now has a "Sound sets" section: Current / C1 / C2 / C3 for interface and battle at once, live in the running DEV game with no reload. A set that is not built cannot be switched to; single sounds can still be kept from any set ("Keep"), and "Copy my choice" emits a `decision: "sound-choice"` record for T-0854 (not an import mapping). Production ignores the sets entirely. Faction voices and music are untouched.
- Sets are built locally from the Sonniss GDC 2026 bundle (parts 1-2, 2.72 GB) by `uv run python -m scripts.ui_sounds build-sets` into the git-ignored `assets/extra/sfx/ui_candidates/set-c{1,2,3}/`. Sonniss audio may not be distributed as files, so **nothing of it is in the repo**: `import` refuses any pack without an explicit `Licence: CC0` record and refuses every built-set folder (marker and name), and a renamed copy of a set is still refused.
- Result: UI 16/16 roles in every set; battle 31/33 (`rifle`, `infantryDeath` have no set version and fall back to the current sound). Loudness matched to the current shipped sounds: 45 of 47 roles within 2 LU spread between sets; C1 flak and C1 tech sit about 2.3 LU quieter. Nobody has judged the sounds by ear yet — the verdict is the user's on `/dev/sounds`.
- Files: ticket `docs/tickets/T-0870-sound-sets.md`; `scripts/ui_sounds.py`, `src/api/routers/audio.py`, `frontend/src/shared/audio/{soundSets,devStorage,uiSoundFiles,uiSounds,audioEngine,audioManifest}.ts`, `frontend/src/domains/battle/battleSound.ts`, `frontend/src/pages/DevSoundsPage.{tsx,module.css}`, tests `tests/test_ui_sounds_script.py`, `tests/test_battle_sounds.py`, `tests/test_audio.py`, `frontend/src/shared/audio/*.test.ts`, `frontend/src/domains/battle/battleSound.test.ts`, `frontend/src/pages/DevSoundsPage.test.tsx`.
- QA: 88 pytest, 771 vitest, ruff, mypy, tsc, eslint and build all green; the full backend suite was not run for this ticket. Both reviews APPROVE after two rework rounds.
- Next: the user listens and picks; then T-0854. Backlog: network mode must not serve `ui_candidates` (before T-0842).

## 2026-12-22 - T-0835 lobby API: create, list, join and leave tables

- Backend only, no lobby screens yet (T-0837). Logged-in accounts get `GET/POST /tables`, `POST /tables/{id}/invite|join|leave`, `DELETE /tables/{id}`, `GET /lobby-hub/online`, `GET/POST /lobby-hub/chat`. Tables (name, visibility, invites, state, save file) persist in the accounts DB and reopen after a restart; join links the account to a seat and returns its seat token; the creator leaving before start hands the table to the next seated player; blocking or deleting an account removes it from every table and closes its WebSockets.
- Files: ticket `docs/tickets/T-0835-tables-lobby-api.md`; `src/api/accounts.py`, `src/api/tables.py`, `+src/api/routers/tables.py`, `src/api/seats.py`, `src/api/app.py`, `src/api/actor.py`, `src/api/routers/network.py`, `+tests/test_tables_api.py`, `tests/test_tables.py`, `tests/test_actor_guard.py`. Backend restart needed (new router, persisted tables, account-to-seat link).
- QA: full suite on the Attempt 4 code in an isolated worktree - 12566 passed, 112 skipped, 4 failed. Three need git-ignored images (green in the main tree); the fourth was a test that hung (older than this ticket: 11 of 75 runs on the previous code) because the test client cancels the socket handler on exit; fixed in Attempt 5 (tests only, `tests/test_tables.py`), then 523 targeted tests passed. The full suite was not repeated after that.
- The last code review was CHANGES_REQUESTED for two rare cases (expired spectator kept alive on hub/account paths; severing after the drain of a closing table). The user chose to close and carry them to T-0871, required before T-0837.

## 2026-12-22 - T-0869 art direction: style D accepted

- After round 3 the user accepted style D as a whole (decisions 34-37 in `docs/plans/ui-refactor.md`). Prototype commit `a315f72d` on `prototype/art-direction`; the code is throwaway and never merged - the prototype is the visual reference for the production tickets.
- On hold until the user replans with the director: T-0866, T-0867 and T-0868, and the transaction panel (the prototype's transaction is still wrong and is only a local demo).

## 2026-12-22 - T-0871 lobby leftovers: expired spectator slot and closing-table severing

- Expired spectator (T-0871, ticket `docs/tickets/T-0871-lobby-leftovers.md`): a spectator past `SPECTATOR_GRACE_SECONDS` is refused and not refreshed on the hub and account routes too (`seats.resolve(..., prune=False)`), so lobby polling no longer keeps the slot; the next game request prunes it. Active spectators are unaffected.
- Save cleanup on open: `SeatRegistry.load` drops saved members and spectators whose linked account is deleted or blocked (seat tokens gone, draft reseated, cleaned seats persisted), with one batch lookup via `AccountStore.invalid_account_ids`; the table keeps everyone when the accounts DB is unreadable or empty.
- Closing a table (`src/api/tables.py`): the close claims the game lock before the store closes and sockets close first within the `close_timeout` budget; a late WebSocket attach during `manager.connect` is closed 4404 without an envelope. A severing kick that loses the race skips the dead store but still clears the host and closes sockets.
- Files: `src/api/{seats,tables,accounts,connection_manager,context,app}.py`, `src/api/routers/tables.py`, `tests/test_tables_api.py`.
- Known limit: a password reset on an already closed table leaves its seat in the save (the server does not reopen closed tables; only a re-created table or a manual Load brings that seat back).
- QA: 629 targeted tests, ruff and mypy green; both reviews APPROVE after two rework rounds; the full backend suite was not run.
- Backend restart needed.

## 2026-12-23 - T-0836 account session, tables on every request, lobby hooks

- Result (`0d3db065`): frontend plumbing only, no screen yet (T-0837 uses it). The page URL `?table=<id>` names the current table: it goes on every `/bot` request as `X-Table-Id` and on the WebSocket as `?table=`, and seat tokens are kept per table. Local play without login is unchanged (no table, old token key). `JoinResponse` now carries `account_id` (`src/api/routers/tables.py`).
- Hooks for account, admin, tables and lobby chat in `frontend/src/domains/account/`: `accountApi.ts` (login, register, logout, account/me, admin invites and accounts) and `tablesApi.ts` (tables, create, join, leave, delete, invite, lobby chat, online accounts); the transport is `frontend/src/api/actorIdentity.ts`.
- The last two rounds: a slow join whose answer arrives after re-renders now enters the table; seat tokens remember their account (`custodian.tables.account` in `sessionStorage`), so another account logging in in the same tab never gets them, and a fresh join token always has an owner; an empty hub chat after a backend restart clears the old lines.
- Files: ticket `docs/tickets/T-0836-frontend-account-and-table-plumbing.md` (Attempts 1-5); `frontend/src/api/{actorIdentity,actorIdentity.test}.ts`, `frontend/src/domains/account/{accountApi,tablesApi}{,.test}.ts`, `frontend/src/domains/network/useBackendPush{,.test}.ts`, `src/api/routers/tables.py`, `tests/test_tables_api.py`.
- QA: 205 vitest (`src/api src/domains/account src/domains/network`), 55 pytest in `tests/test_tables_api.py`, tsc, eslint, ruff and mypy green; the full backend suite was not run. Both reviews APPROVE. Backend restart needed.
- Known limit: if the login cookie is switched in another tab during a join while `/account/me` never answered, the tab keeps the old account's token until the next account answer; only a server-side check of the token against the account would close it.

## 2026-12-23 - T-0872 popovers at their button at every UI scale, map token info closes

- Help bubbles open next to the button that was pressed, and tooltips next to their anchor, at every UI scale (0.85 / 1 / 1.25 measured), inside the window; a map token's info card (for example a Frontier Token) closes as soon as the pointer leaves it. The main menu no longer gets extra page height from the portal roots.
- Cause and mechanism: `#ds-portal-root` / `#ds-scene-portal-root` stood at the end of the page with height 0, so Floating UI could not read the CSS `zoom` scale and wrote client px into a layout-px transform. The roots are now an out-of-flow 1 px measuring box (`position: absolute`, `pointer-events: none`) with a zero-specificity `:where(...) > *` opt-in back to `auto`. The token card stayed open because arming `SmoothPopover` replaced the hovered target node, so the removed node never fired `mouseleave`; the target now keeps one stable node across the arming transition, with the latch and the T-0070 first click unchanged.
- Result (`bfdd7f86`), ticket `docs/tickets/T-0872-popover-scale-and-stuck-map-info.md`: `frontend/src/ds/base.css`, `frontend/src/ds/overlays.tsx`, `frontend/src/shared/ui/SmoothPopover.{tsx,test.tsx}`, `frontend/src/domains/map/components/Token.{tsx,test.tsx}`, `frontend/e2e/{popover-scale.e2e.ts,tactical-flow.e2e.ts,tacticalScenario.ts}`.
- QA (orchestrator): tsc and eslint clean, Vitest 254 files / 1804 tests passed, Playwright `popover-scale` + `tactical-flow` 3 passed on the final version; `window-slots` 2 passed on Attempt 2 and was not repeated there. Both reviews APPROVE after two rework rounds. No backend change.
- Known limits: the scrolled `/rules` page is measured at scale 0.85 only, and the ds Select inside a Modal shares the same root and is measured at scale 1 only.

## 2026-12-23 - T-0873 planet Ragh in a payment, card from a just-passed window

- Planet Ragh (and Emelpar) is drawn as a planet in payments, not as the note or relic that shares its id: `describeOption` checks `meta.planet` before treating an option as a card. A card whose window just passed (for example Blitz) sends `hold_seq` when played from the Decisions panel, so the play is no longer treated as late.
- Result (`fbd31193`), ticket `docs/tickets/T-0873-ragh-tile-and-passed-window-card.md`: `frontend/src/domains/game-shell/components/BottomHandDock/reactionReady.ts`, `frontend/src/domains/offers/{AbilityPrompts,DecisionPickers,HandReactionPrompts}.tsx`, tests (`reactionPlayables.test.ts`, `PaymentTiles.test.tsx`, `decisionVisible.test.tsx`), `docs/tickets/QUEUE.md`.
- QA: tsc and eslint clean, Vitest 51 files / 324 tests passed, both reviews APPROVE. Skipped: Playwright, a try in a live game, backend QA (no backend change).
- Next: T-0874 (Expedition button) after T-0867 is merged.

## 2026-12-23 - T-0837 login, invite registration and lobby screens

- Result (`7db6a45c`): `/login`, `/invite/:token` and `/lobby` on design-system primitives. In public mode a visitor without a session is sent to `/login` from any game route; local play keeps the `/` menu with no login. Arrival at a table is read once from the `?table=` address on the Start screen, and Start opens only with an active role plus a freshly fetched waiting `/lobby` answer. A dead table link recovers (`/lobby` for an account holder, `/login` anonymous); a signed-out member at a waiting public table goes to `/login` and back to `/lobby`. A lost public table or a removed player lands in `/lobby` with the "You are no longer in that lobby" notice shown once. `/network/me` now reports `public`, so the backend needs a restart.
- Built by Muse Ember for four attempts, finished by Opus (attempts 5-6, user decision). Ticket `docs/tickets/T-0837-login-invite-lobby-screens-logic.md`.
- Files: `frontend/src/main.tsx`, `frontend/src/pages/{LoginPage,InvitePage,LobbyPage,StartScreen,MainMenu}.tsx` with their tests, `frontend/src/domains/account/{PublicModeGuard.tsx,tablesApi.ts,PublicModeGuard.test.tsx}`, `frontend/src/api/actorIdentity.ts` (+ test), `frontend/src/domains/network/{LobbyScreens.tsx,useLobby.ts,useNetworkMe.ts}`, `frontend/src/domains/setup/{SetupWizard.tsx,room/LobbyRoom.tsx,room/useLobbyRoom.ts,room/LobbyRoom.test.tsx}`, `frontend/src/domains/rules/hooks/useReturnTarget.ts` (+ `useReturnTarget.test.tsx`), `src/api/routers/network.py`, `tests/test_public_mode.py`, `docs/tickets/QUEUE.md`.
- QA (orchestrator): tsc and eslint clean, Vitest 79 files / 889 tests passed, `npm run build` ok, pytest `tests/test_public_mode.py` 16 passed, ruff and mypy clean; Playwright `network-game` 3 passed (run by the builder). Both reviews APPROVE. Not done: a browser run of the public login flow after the last round.
- Known limits for the director: the host account holds two seats at a public table (blocks T-0844), spectator "Leave" opens the LAN list, no notice when an admin deletes a table in mid-game, `/game/new` has no started guard.
- Next: T-0839 and T-0842 are running.

## 2026-12-23 - T-0839 admin screens in the lobby

- Result (`c2de4245`): an "Admin" button in the lobby opens the admin tools for an `admin` account only (hidden otherwise; the panel sends no admin request until opened). Invite links can be created, copied (toast) and revoked with their expiry shown; accounts can be blocked, unblocked, deleted (after confirm) and given a new password (shown once); any table can be closed after a confirm that names its state. Revoking removes the link from the screen once the list has refreshed; an unused invite past its expiry reads "expired". A 401/403 on an action or resetting your own password re-checks the session, and a failed list offers "Try again".
- Built by Opus from an unfinished Muse draft (7 of its 15 panel tests failed): `AdminPanel.tsx` and its tests were rewritten. Admin hooks now wait for the list refresh, and the raw invite token and the new password leave the mutation cache once the request settles. Both reviews (Muse Ember) APPROVE on Attempt 2. Ticket `docs/tickets/T-0839-admin-screens.md`.
- Files: `frontend/src/domains/account/AdminPanel.tsx`, `frontend/src/domains/account/AdminPanel.test.tsx`, `frontend/src/domains/account/accountApi.ts`, `frontend/src/domains/account/accountApi.test.ts`, `frontend/src/pages/LobbyPage.tsx`, `frontend/src/pages/LobbyPage.test.tsx`, `docs/tickets/QUEUE.md`.
- QA (orchestrator): tsc and eslint clean, Vitest `src/domains/account src/pages` 27 files / 433 tests passed, `tests/test_tickets.py` 6 passed. Not done: no browser, Playwright or server run, so the look is not checked by eye. No backend change, so no restart needed for this ticket.
- Known limit: on `localhost` (including public mode on the hosting PC) an invite link carries a home-network / ZeroTier address that a friend on the internet cannot open; the panel says so. With the default query retries a failed list refresh keeps the action buttons off for about 7 s.
- Next: the look comes in T-0838.

## 2026-12-23 - T-0842 one-command online hosting behind Tailscale Funnel

- Result (`4a5128ff`): `scripts/serve_public.ps1` builds the frontend if it is stale, warns about missing images, starts the backend in `--public` mode on port 8200 (8000 is refused with the reason: `start.cmd` uses it), checks public mode and that a request without a token gets 401/403, and only then opens `tailscale funnel` on it and closes both on Ctrl+C or window close. It refuses to start when a funnel is already public and checks again at the end. `scripts/setup_online_wizard.sh` walks the user through Tailscale, HTTPS, Funnel, the admin account and a first test start; `docs/ONLINE_HOSTING.md` covers start, stop, invites, sleep and the bandwidth note. `AGENTS.md` gets one line (local only, git-ignored).
- Built by Opus from an unfinished Muse draft; reviewed by Muse Ember in three rounds. The reviews found that a funnel opened earlier was not noticed (fixed: `tailscale funnel status --json` is read before the build and right before opening, and reported after). New test `tests/test_serve_public.py` (14 tests, Windows only, stub `tailscale` and `npm`).
- Files: `scripts/serve_public.ps1`, `scripts/setup_online_wizard.sh`, `docs/ONLINE_HOSTING.md`, `tests/test_serve_public.py`, `AGENTS.md` (git-ignored); ticket `docs/tickets/T-0842-funnel-hosting-script-and-wizard.md`.
- QA (orchestrator): `tests/test_serve_public.py` 14 passed and `test_tickets.py` passed on the last attempt; bundle, public mode, accounts and tickets 83 passed on Attempt 2; ruff, mypy, `.ps1` parse in Windows PowerShell 5.1 (0 non-ASCII) and `bash -n` clean; by the builder: `-DryRun -Port 18200` exit 0, HTTP 401 without a token, `saves/` unchanged. No change in `src/`.
- Never run with real Tailscale: only with stubs and a dry run. Untested: closing a Windows Terminal window, waking from sleep. The user still has to run the wizard and check on a phone (step 5 of the ticket).
- User decision 2026-12-23: game images stay reachable without a login while the script runs (`/static` serves `assets/`); the doc says so.
- Next: T-0867 in rework, then T-0840 and T-0874 after its merge.

## 2026-12-23 - T-0867 new game screen in style D

- Result (`9ea19eb6`, merge `b413e0b1`): the game screen in style D: one top bar with the menu, the player list with portraits on the left, Activity and the hexagon action wheel on the right, the hand dock below and the board in the middle. The strategy pick is the fan of variant `b` with a heading; a click on a card opens the info window with "Confirm choice". Windows that were not rebuilt share the new colours and frames. Plan decisions 65-71 in `docs/plans/ui-refactor.md`. Desktop only: the phone keeps its old layout on the same hooks. Frontend only.
- Built by the designer (Opus), reviewed by Muse Ember in two rounds, both APPROVE. The user accepted the look in the running game (2026-12-23). The first review's claim that the phone lost its zoom buttons was wrong: they never rendered there, and the review of rework round 1 withdrew it.
- Files: `frontend/src/domains/game-shell/components/GameScreen/` (new: `GameScreen.tsx`, `StrategyPick.tsx`, `MyCard.tsx`, `Wheel.tsx`, `Tactical.tsx`, `Seats.tsx`, `TableStatus.tsx`, `Log.tsx`, `MapTools.tsx`, `ScreenMenu.tsx`, `OpenGames.tsx`, `EdgeTab.tsx`, `gameScreen.css`), `frontend/src/domains/map/components/ActivationConfirm.tsx`, `frontend/src/domains/map/components/MapTile.tsx` (active-system outline), `frontend/src/domains/game-shell/components/BottomHandDock/`, `frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx`, `frontend/src/pages/GameMapPage.tsx`, `frontend/src/domains/tutorial/coachHint.ts`, `frontend/e2e/`, `frontend/src/ds/STYLE.md`, `docs/UI_DECISIONS.md`; ticket `docs/tickets/T-0867-focus-surface-strategy-pick.md`.
- QA on `main` after the merge (orchestrator): tsc and eslint clean, `npm run build` ok, Vitest 521 files / 4243 tests passed; Playwright `network-game`, `solo-game`, `board-rotation`, `tactical-flow`, `milty-draft`, `opening` passed. The designer ran `popover-scale`, `window-slots`, `tools`, `training-game` in the worktree before the merge. Not done: backend QA and the window / shell / monkey / visual audits, so the visual baselines were not re-approved.
- Five nits left in the ticket: a rename in `OpenGames.tsx` can outlive the closed menu where a click does not focus a button (Safari) and eats one Escape; the Fit zoom before the first measure is written twice (`appStore.ts` and `boardFit.ts`); the reasons for Transaction, Expedition, Pass and End turn in `useTurnActions.ts` have no test of their own; `ActivationConfirm.tsx` measures itself only on opening, so a token change while it is open at a screen edge can shift it by a few px; "-" below the lowest zoom step does nothing but looks live.
- Next: the user talks to the designer first; the queue is paused, then T-0874, T-0840, T-0866, T-0838, T-0843.

## 2026-12-23 - T-0874 Expedition button and window stay closed after an expedition

- Result (`2eeeb2c1`): the Expedition button needs both the local end-of-turn rule and a fresh `canPerform` from the server, and its hint is the server's `blockReason`. The server is asked only on the desk player's own turn and again on every change of the web-data document; while the answer loads or has failed the button stays inactive ("Checking..." / "Could not check..."). The window disables the slices, action cards, secrets, tech planets, payment and the commodities switch and clears the choice when `canPerform` is false, and also when the turn passes to another player while it is open. `expeditionButton.ts` and its test needed no change.
- Built by Opus, reviewed by Muse Ember 1.1: round 1 both CHANGES_REQUESTED (the window trusted a stale yes), round 2 both APPROVE. In the reviewer trial Muse found the stale answer in the window, which the orchestrator had not noticed in its own reading.
- Files: `frontend/src/domains/thunders-edge/useThundersEdge.ts` (`useExpeditionPermission`), `ExpeditionModal.tsx`, `ExpeditionModal.test.tsx` (new, 10 tests), `frontend/src/domains/game-shell/components/TurnControls/useTurnActions.ts`, `TurnControls.test.tsx` (+8 tests), `docs/tickets/QUEUE.md`.
- QA (orchestrator): tsc and eslint clean, 94 Vitest tests in `thunders-edge` and `TurnControls` passed; the reviewer re-ran the full ticket QA: 128 files / 938 tests passed. Skipped: Playwright and a check in a running game, so the button has not been looked at in a running game; backend QA (no backend change).
- Known limits: on every game-state change at the end of the own turn the button and the open window show "Checking..." for the length of one request; `.cardPick` has no `:disabled` style, so a held card or planet chip looks the same as an active one (for the director). Not covered by a test: button and window mounted together, and the 2 s retry also runs for `ThundersEdgeOverlay`.

## 2026-12-23 - T-0843 static landing page with Play link, play hours and a trailer slot

- Result (`487bebed`): `landing/index.html` (plain HTML, no JavaScript) with one settings block for the game address, the play hours and the trailer embed, all empty as delivered. CSS shows "Play" only when the address contains `://`, "Not open yet" otherwise; empty hours show "Not set yet"; an empty trailer `src` hides the frame, so no request leaves the page. Fonts: Bodoni Moda 800 for the title, IBM Plex Sans 400 / 600 for text, both SIL OFL 1.1 with the licence texts. `docs/ONLINE_HOSTING.md` gets the "Landing page" section. Shots at 375, 1366, 1920 and 2560 px are in `fuzz_reports/landing/`. Nothing is deployed: the Cloudflare upload is left to the user.
- Built by the Opus designer, reviewed by Muse Ember 1.1: round 1 both CHANGES_REQUESTED (hand-typed settings failed silently), round 2 both APPROVE. The user accepted the look on 2026-12-23 ("jest super"); attempt 2 kept every shot byte-identical.
- Files: `landing/index.html`, `landing/styles.css`, `landing/chart.svg`, `landing/icon.svg`, `landing/fonts/` (three woff2 files and two OFL texts), `docs/ONLINE_HOSTING.md`, `docs/tickets/QUEUE.md`. The backdrops `assets/extra/lobby.jpeg` (T-0882) and `assets/extra/tech1.jpeg` (T-0878) were committed in `ba0cb3ae`.
- QA (by the designer; the orchestrator read the code and four of the shots): 21 browser runs from `file://` (three states, six sizes, one without JavaScript; all fonts loaded, no text under 12 px), served from a subpath on a free port every file 200; no FFG art, no third-party request, no file over 25 MiB (`landing/` 145128 bytes). Skipped: frontend and backend QA (nothing changed there), a real video embed, a real Cloudflare upload, browsers other than Chromium, a measured contrast check.
- Known limits: the filled-in game address would be public on the page, and in the repo if that file is committed; the trailer takes only the embed address, a watch or share link shows an empty frame; with `allow` in place of `allowfullscreen`, Chromium logs three harmless permissions policy lines when the page is opened from disk, the served page is clean.

## 2026-12-23 - T-0879 Fly sends every picked ship, drops go into the flight plan

- Result (`f94d7bca`): "Fly" sends exactly the units it names. A click on the tactical panel, the hand, Activity, the top bar or a window no longer drops the draft, and a drop on the active system joins the flight plan as soon as its route is known. A second drop from the same system joins its leg, a drop from another system adds one; legs that need the player stay open in the editor with their reason and block "Fly". The skip-movement button is gold only when no ship can reach the system and says what the server reports ("End action without moving" / "Continue without moving", new web-data field `skippingMovementEndsAction`); "Undo activation" no longer sends `/tactical/step/next`.
- Built by Opus, reviewed by Muse Ember 1.1: rounds 1 and 2 CHANGES_REQUESTED, round 3 both APPROVE. In round 2 one of the two reviewers missed a real bug - a leg doubled when a leg is edited during a flight - that the other reviewer found.
- Files: `src/core/tactical.py`, `src/core/movement_route.py`, `src/api/web_game.py`, `tests/test_web_data.py`, `tests/test_movement_route.py`; `frontend/src/domains/movement/` (`MoveUnitPicker.tsx`, `MoveRouteBox.tsx`, `flightPlan.ts`, `useFlightPlan.ts`, `useLegEditor.ts`, `FlightPlanList.tsx` + css, `routeTypes.ts` and their tests, new `MoveRouteBox.test.tsx` and `MoveRouteBox.route.test.tsx`), `frontend/src/state/appStore.ts`, `frontend/src/domains/map/components/hooks/useUnitDrag.ts`, `layers/MoveRouteLayer.tsx`, `frontend/src/domains/game-shell/components/TacticalActionWindow/{TacticalActionPanel.tsx,tacticalSteps.ts}`, `MovementStepPanel.tsx`, `frontend/src/entities/data/types.ts`, `frontend/src/domains/tutorial/` texts, `frontend/e2e/move-ships.e2e.ts` (new), `e2e/audit/monkey.playtest.ts`, `docs/UI_DECISIONS.md`, `docs/tickets/QUEUE.md`.
- QA (orchestrator): pytest 125 passed, whole Vitest 525 files / 4380 tests passed, Playwright `move-ships` and `tactical-flow` 7 passed with `flowBudget.json` unchanged; ruff, mypy, tsc and eslint clean.
- The backend needs a restart: new web-data field `skippingMovementEndsAction` and the capacity bonus in the route preview. Until then the button says "Continue without moving".
- Known limits: closing (x) an editor that was open when a flight ended drops its units from the plan; a leg edited before "Fly" and set aside can count too many units after a refusal until its route is asked for again; "End action without moving" comes from the viewer's projected state, so the label does not reveal hidden reactions. Skipped: the phone layout was not opened in a browser, `monkey.playtest.ts` was only linted, not run.
- Next: T-0875 and T-0881 are running in parallel, then T-0876.

## 2026-12-23 - T-0875 new screen fix pack

- Result (`1808ca26`): eleven display fixes. After Activate a "Click a system on the map" line with Cancel/Escape (Attempt 3: the mode clears only when the activation chance is over, not while a window is pending or data is missing); planets in an undefended invasion glow in the attacker's colour; a spent legendary ability is grey and reads "Exhausted" (new `exhaustedPlanetAbilities`); a plain planet-card click opens information, Shift + click moves the map; a token pile's emblems no longer lie across each other; the chat button sits in the corner and opens upwards without covering the cards, "What now?" or the hand; Reactions is silver, gold only for a declared pass; map tutorial guides wait while another page is open; the top bar shows the best use of the planets; whose move it is stays visible with the player list folded and on other pages; the full log opens on every page (menu and L).
- Files: `src/api/web_players.py`, `tests/test_web_data.py`; `frontend/src/domains/game-shell/components/GameScreen/` (`ActivatePrompt.tsx` new, `gameScreen.css`, `Wheel.module.css`, `TopBar.tsx`, `Seats.tsx`, `TableStatus.tsx`, `ScreenMenu.tsx`, `Log.tsx`), `domains/{invasion,player,map,cards,chat,tutorial}/`, `shared/ui/PlanetCard/`, `hooks/usePlanetAbilityExhausted.ts`, `pages/GameMapPage.tsx`; ticket `docs/tickets/T-0875-new-screen-fix-pack.md` (Attempts 1-3).
- QA (orchestrator, on both tickets together): pytest 372 passed, Vitest 534 files / 4449 tests passed, Playwright 13 passed (`tactical-flow`, `move-ships`, `window-slots`, `solo-game`); ruff, mypy, tsc and eslint clean. The full pytest suite and `tests/engine` were not run.
- The backend needs a restart (`exhaustedPlanetAbilities`). The user has not yet judged this in the running game.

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