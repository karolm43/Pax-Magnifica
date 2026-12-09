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

## Faction sweep: 33/33 implemented factions, four regressions fixed (2026-12-02)

- Ran `uv run python -m tests.engine.fuzz --faction all --games 33 --rounds 4 --jobs 8
  --web-data-every 10 --components`: one 4-round mixed game per implemented faction, 14,530
  steps. 29 games OK, 4 failed; 267/740 components fired (216 hooks).
- Fixed the four failures:
  - `check_invariants` compared commodities with the raw sheet field; a space station raises the
    effective value through `economy.commodity_value` (seeds 3/33 false positives).
  - `battle_retreat` had no `cargo`/`token_pool` in the action catalog; the HTTP route rejects a
    missing cargo when it is a real choice (seed 11). Added `RetreatCargoItem`,
    `retreat.default_cargo`, the generator sends the engine's default load, and the bot HTTP body
    carries cargo/tokenPool.
  - `--faction all` could seat a Keleres variant with its mentor (seed 16). `_mentor_safe` plus
    forced-seat exclusions now build a legal lineup (The Tribunii, RULES.md 62.25).
  - `investments` offered an all-zeros default ("Place exactly 5 trade goods"); `sum_group` now
    spreads 5 TG over at least 3 strategy cards.
- Regressions: seeds 3/11/16/33 added to `tests/engine/fuzz_seeds.json`; all four replay clean
  (485/686/557/538 steps). `test_fuzz_games` 10/10, fuzzer probes + reaction tests 57 passed.
- Open generator-quality (not failures): `agenda_continue` can be offered while another player is
  over the hand limit, and `tactical_end` while another player has a pending production grant;
  core rejects both and the fuzzer tries another candidate.


## Technology sweep: all 86 official technologies owned and used (2026-12-02)

- New `tests/test_technologies_smoke.py`: one rich action-phase state (four players, home and
  non-home planets of every trait, ships, structures, ground forces, trade goods, command tokens,
  action cards, a held play, scored secrets) and, for every card of the active technology deck:
  - `ACTION` technologies: build the form (`technology_abilities.form`) and execute the effect
    (`run_action_effect`) with the first/last valid answers,
  - free abilities: `use_free_ability`,
  - unit upgrades: `combat.resolve_unit_variant` must return the required variant,
  - every other technology: a registered `technologies:<id>` hook.
- Context fallbacks: Genetic Recombination is retried on an agenda state, Instinct Training uses
  the held-play window, Hegemonic Trade Policy during a PRODUCTION step. I.I.H.Q. Modernization is
  data-checked as granting the same-named Keleres breakthrough (its effect lives there).
- Result (87 tests, 2.7 s): 86/86 technologies, 0 FAIL/CRASH. 34 OK (9 ACTION + 2 free abilities
  + 23 unit upgrades) and 52 `OK_PASSIVE` (hook registered, not triggered at this step). Checks:
  resolved path, JSON round-trip, stateless invariants, VP ledger, plastic supply, command-token
  conservation and input immutability. Report: `.pytest_cache/technologie_smoke.md`.
- Scope: this is the effect/form layer, not the component-action gate (one action per turn) -
  that stays in `test_technologies_actions.py` / `test_component_action.py`. Passive tech correctness
  stays in the targeted technology/rulings tests; the sweep shows which hooks the test state did
  not trigger.


## Faction signatures: one visual language (S1) and the remaining 12 factions (2026-12-01, RULES.md 64.5)

- **Why**: the 19 signatures from F1-F3 were drawn one by one - fixed millisecond timings (the
  "Short" setting and tier B cut them off mid-move), colours hard-coded next to `--tone`, glows from
  6 to 44 px, stroke widths from 1 to 9, a different easing per mark, and the battle marks in their
  own coordinate space with their own CSS.
- **One glyph module for both surfaces** (`frontend/src/shared/ui/SignatureMarks/`): every
  signature - map and battle window - is a glyph around (0, 0) built from one grammar:
  - a **12-beat clock** `--beat = --fx-ms / 12`; elements set `--at` / `--len` in beats, so tier B
    is the same choreography played faster, never a truncated one;
  - a shared **frame** (charge halo -> impact ring -> settle) under every glyph;
  - one **palette** from `--tone` (`--hot` white-hot core, `--deep` bodies), stroke tokens
    (1.75 / 3 / 5 px), two glows, four easings, and shared silhouettes (ship, infantry, PDS, dock,
    card, die);
  - **motion primitives** (`pop`, `ring`, `implode`, `stamp`, `flash`, `spin`, `draw`, `drawOut`,
    `rise`, `arrive`, `fall`, `depart`, `swallow`, `wither`, `glitch`, `fadeIn`, `fadeOut`).
  All 19 existing signatures were redrawn on it; their old drawings and CSS left `HeroFxMarks` and
  `BattleSignatureFx` (the battle layer keeps only placement, dim and life; battle glyphs face +x
  and are mirrored for the other side).
- **One rhythm**: every tier-A signature runs 2.8 s with the same light dim; `microRecipe` now also
  compresses the sounds with the picture and drops the quake ("Short" = the same moment, faster).
- **12 more factions** (all 33 now have a signature): Hacan Production Biomes (A, `technologies:pm`),
  Xxcha Peace Accords (A), Keleres Artemiris toll (B), Firmament plot placed (B,
  `abilities:plotsplots` - the plot never shows, only the pinned rival's home), Obsidian Neural
  Parasite (B), Empyrean Watcher (B), Last Bastion Liberate (B), Deepwrought Visionaria Select (B),
  Crimson Subatomic Splicer (B), Ral Nel Nanomachines PDS (B), Naaz-Rokha Eidolon (B, battle
  window) and Yssaril Mageon Implants (B, the plan's secondary - a face-down card; the flagship's
  flight translucency stays open as F3c).
- **Positions in the notes**: Hacan / Xxcha / Crimson write their own note (ACTION or accepted
  offer); Keleres, Obsidian, Empyrean, Bastion, Deepwrought, Ral Nel, Yssaril and the Firmament plot
  note now name their system; Naaz already had it through `triggers._run_visible`.
- Docs: twelve rows and a "one visual language" bullet in `docs/rules/R64.md` 64.5;
  `docs/ANIMATIONS.md` status, handoff recipe (step 4 now = the shared glyph module) and next blocks.
- Tests: `SignatureMarks.test.tsx` (every glyph paints, every moving part is on the clock and has no
  own transform, mirroring, every recipe names a glyph); flow/unit tests assert the new note
  positions (`test_flows_xxcha`, `_keleres`, `_firmament`, `_empyrean`, `_bastion`, `_deepwrought`,
  `_crimson`, `test_hacan`, `test_yssaril`, `test_ralnel`, `test_firmament`).
- QA: `ruff` (src, tests) + `mypy` on the touched modules, full `pytest -n auto --ignore=tests/engine`
  (6045 passed, 112 skipped), `tsc`, eslint, full `vitest --run` (184 files / 1086 tests),
  `npm run build`. No visual check in a live game yet. The new notes need a server restart.

## Research in one window, Technology follow gate, battle hover card beside the fleet (2026-12-01, RULES.md 49.2)

- **Technology primary in one window**: the free and the paid (6 resources) research are picked
  in the same `TechnologyOverlay` (no close / "Loading..." / reopen between them) and go in one
  request: the free step accepts `second` (`{tech: null}` = decline; "Don't research" declines
  both), `CardSpec.next_step` skips `research_paid` then. The old two-request flow still works
  (bots). Brilliant uses the same `TwoResearchOverlay`. `TechnologyOverlay` got a `stage` prop
  (resets the selection without remounting); `afterFirstResearch` drops what the first research
  exhausted (specialty / paying planets, AIDA, relics, grants) and lists it as researched.
- **Multi technology picks** (`TechPickField`, The Tribunii: 2): the tree window stays open until
  all are picked; picks show as owned, the subtitle counts them, "Done" closes early.
- **Technology follow gate**: secondary options carry `follow_blocked` when the cost after
  discounts cannot be paid (ready resources + spendable TG + Aello holders, Specialist Compounds
  pays anything) - "Follow" is disabled with the reason, as for Leadership (R49.md 49.2).
- **Battle hover card**: `BattleUnitHover` + pure `hoverPlacement.placeHoverCard` put the unit
  card beside the hovered fleet's panel (outer side, inner side, below, above) and scale it down
  (min 0.5) when nothing fits, so it never covers the ships being clicked.
- Tests: `test_technology.py` (one-window primary, decline both, follow gate),
  `hoverPlacement.test.ts`, `techModel.test.ts` (spent planets).
- QA: ruff + mypy on touched modules, `pytest -n auto --ignore=tests/engine` (6048 passed; 1
  failure in the untracked `tests/factions/test_scratch_benediction.py`, not part of this block),
  `tsc`, eslint on changed files, vitest (battle, technology, strategy, offers). Skipped:
  `tests/engine`, `npm run build`, live visual check. Backend change needs a server restart.

## Benediction locks every ship-moving ability (2026-12-01, RULES.md 62.23)

- Bug: the Mahact hero blocks retreats (`ActiveCombat.no_retreat`) but Naalu **Foresight** and
  **Skilled Retreat** still moved ships out of that space combat ("neither player can retreat or
  resolve abilities that would move their ships").
- New single gate `retreat.ship_movement_locked(state, position, player)` = `no_retreat` combat in
  that system + the player is one of its two sides. `retreat_destinations` and
  `ships_move_destinations` both go through it, so Skilled Retreat loses its destinations.
- Foresight needed more: its offer is created while `SHIPS_MOVED/AFTER` fires, i.e. before
  `battle.start_combat` exists, so a destination check alone would not stop the offer. The
  Benediction move now fires with `ships_locked=True`
  (`movement.fire_ships_moved` / `direct_move.apply_moves` → `ctx["ships_locked"]`) and Naalu's
  condition declines. `ships_locked` is a property of the move, not of the faction - any future
  "after ships move" ability that would move them can read it.
- Tests: `test_mahact.py` `test_benediction_blokuje_foresight` (no offer, no destination, the
  combat is not parked in TRIGGERS) and `test_benediction_blokuje_skilled_retreat` (no destination
  for either side, the card is not playable). Both tagged `leaders:mahacthero#3`.
- QA: ruff + mypy on the touched modules, `pytest tests/factions` + `tests/rulings_general` +
  `test_ruling_coverage.py` (2957 passed), flow tests for Mahact/Naalu, `test_reactions_combat`.
  Skipped: `tests/engine`, frontend (no frontend change). Backend change needs a server restart.

## Hand dock cards: lore up front, drag hint instead of Reveal (2026-12-01)

- **Action card quick view** (hand dock popover): the "Phase & lore" expander is gone - the
  phase (`meta`) and the flavour are always shown, so the card looks complete on the first
  click. `ActionCardDetailsCard.module.css` deleted (nothing else used it).
- **Playability footer**: the "Reveal to all players" button is removed from the card popover as
  requested; a quiet hint above the button now says how the card actually goes on the table
  ("Drag this card onto the play zone - or use the button below", discard pile when over the
  hand limit). The `/action-card/reveal` endpoint and the activity fact stay in the engine; only
  the hand-dock button is gone.
- **Erwan's Covenant (Harka Leeds)**: only the 3 DRAWN cards are recorded in `card_reveal`
  (`outcome` = new `card_reveal.DRAWN`) and listed in the Activity feed + reveal banner; the
  cards shuffled back into the deck are no longer listed there. Other engine reveals
  (Archaeological Expedition) still show what was discarded. The banner names a `leaders:<id>`
  source after the leader ("Harka Leeds"), not the raw id.
- Tests: `test_keleres.py::test_erwans_covenant_trzy_karty_z_akcja` (3 cards, outcome `drawn`),
  `HandCard.test.tsx` (phase + lore up front, drag hint, no Reveal button),
  `CardRevealBanner.test.tsx` (hero source name, `drawn` outcome).
- QA: ruff + mypy on touched modules, `pytest tests/factions/test_keleres.py
  tests/test_action_cards_economy.py` (113 passed), `tsc`, eslint on changed files, vitest
  (BottomHandDock, ActivityPanel). Skipped: `npm run build`, live visual check. Backend change
  needs a server restart.

## F3c Yssaril flagship translucency in flight; hero animation before / after its window (2026-12-01, RULES.md 64.4, 64.5)

- **F3c, flight translucency**: a ship passing THROUGH a system (not its destination) whose
  space holds another player's ships slips through translucent (opacity 0.28, washed out,
  slightly bright), solid again before and after. `liveMovement.routeLegs` flags the leg
  (`FlightLeg.cloak`, also on a wormhole/portal exit and the lane to a gate inside such a
  system); `flightPath` carries it per chain point / jump end and fades it like the deflector
  field (plateau around the waypoint). Pure presentation: the pace and duration do not change.
  Only a pass-through permit (Y'sia Y'ssrila, Light/Wave Deflector, ...) makes such a move
  legal, so it is read from the board - no faction check, no engine note.
- **Animation before the window**: `diceGate` got a `scene` flag set by `KeyMomentStage` while
  a blocking moment plays (hero scene + board effect, Fracture, breakthrough, Custodians,
  tier-A signature). Every window that already waited for dice (`useAfterDice`: decision
  center, capacity, fleet pool, victory) now also waits for the scene, and production and
  exploration joined the gate. A window already on screen stays; tier-B / "Short" hold nothing.
- **Animation after the decision**: new recipe field `HeroFxRecipe.after`; only
  `arborechero: after "production"` - the Arborec hero's scene and bloom wait (for everyone)
  until its production grant closes, and the bloom lands in the systems the production went
  through. While it waits it holds no windows (`stageBusy` / `scene` stay off).
- Docs: R64 §64.4 (two bullets), §64.5 ("Flight, not a note"), `docs/ANIMATIONS.md` status,
  Yssaril row and handoff.
- Tests: `flightPath.test.ts` (translucent through rival ships, same duration; translucent at a
  wormhole gate), `liveMovement.test.ts` (flag on the passed system, not the destination, not
  for rival ground forces), `diceGate.test.tsx` (a new window waits for the scene, an open one
  stays), `heroBoardFx.test.ts` (only Letani Miasmiala plays after its production).
- QA: `tsc`, eslint on changed files, full `vitest --run` (185 files / 1098 tests),
  `npm run build`, backend guards `test_signature_fx_guard` + `test_hero_board_fx_guard`.
  Frontend only - no server restart needed. Skipped: full backend pytest (no backend change),
  live visual check in a game (translucency look, Arborec timing).

## Data audit green: homebrew deck excluded, Token explore cards resolve to tokens (2026-12-02, RULES.md 37.2)

- **`explores_cpti` was canonical by accident.** The mixed PoK + cpti deck lived in
  `other_decks.json` with `source=pok`, so the loader kept it and its 18 cpti `cardIDs`
  (`fiveac1..3`, `fivetg1..3`, `freetech1..3`, `gain*agent`, `kel3`) leaked into the
  report. The deck now declares `source=cpti`, the source its content depends on, and is
  skipped like the other homebrew decks. The active exploration decks are unchanged
  (`core.variants.explore_deck_ids` filters cards by trait, not by deck entries).
- **`attachmentId` on `resolution=Token` cards is a token, not an attachment.** Gamma
  Wormhole, Ion Storm and Mirage point at `gamma`/`ionalpha`/`mirage` map tokens, which
  have never existed as attachments. `core/references.py` now picks the target category
  from the card's resolution (`Token` -> TOKEN, otherwise ATTACHMENT), so all four resolve
  while real `Attach` cards keep pointing at attachments.
- Result: `uv run python -m src.audit` exits 0. The 11 `unclassified` timing specs
  ("At any time" leaders, three phase-less abilities) and the frontend embedded-data
  drift stay as documented warnings (closed `TriggerKind`, decision D3).
- Tests: `test_references_real_data.py` now asserts zero unresolved references;
  `test_references_props.py` covers Token-vs-Attach resolution; baseline regenerated
  (`decks`: pok 11 -> 10, total 25 -> 24); R37 counts and 37.2 updated.
- QA: `pytest` on the references/audit/docs modules, `ruff` + `mypy` on touched Python.
  The data change needs a server restart.


## Parity test + driver hardening after the seeded setup (2026-12-02)

- `tests/engine/test_parity_rare.py::test_capacity_resolve_matches_http` failed: after the
  seeded `/game/new` the fixture draws a different map, and `_system_with_planet` now returns
  a home system (Jord) whose Space Dock adds 3 fighter-only room (RULES.md 39.6 C4). Sol's
  Advanced Carrier I gives 6, so 7 fighters + 2 infantry = 9 fits exactly and `excess` was 0.
  The scenario now asks `capacity.capacity_report` for the room (one carrier first) and puts
  two fighters over it plus two infantry, so it stays over the limit for every carrier variant
  and dock layout, with several legal removals.
- `tests/engine/driver.py`: `default` (the generator's first candidate, `first_rejected` stat)
  is now recorded per seat instead of leaking between players when a policy drops or rebuilds
  candidates; a `controls` list of the wrong length raises a named `ValueError` instead of
  `zip(strict=True)`; `_leaf_diffs` prints `<missing>` for a key present on one side only
  (it used to say `None`); stray blank line removed.
- `tests/factions/test_deepwrought.py`: `n["detail"] or ""` - `ability_notes` values are
  `str | None`, the only `mypy src tests --strict` error left in the tree.
- QA: `pytest` on the parity/actions/fuzz-probe/route/deepwrought files (76 passed),
  `ruff check src tests`, `mypy src tests` (692 files, clean).

## Agent harness: Opus 5.5 orchestrator, DeepSeek V4.1 Flash workers (2026-12-02)

- Removed the `architect` primary. `.opencode/agents/orchestrator.md`
  (`claude-agent/opus#high`, Opus 5.5 through the Claude Code license) now frames a
  block, writes tickets, delegates implementation to `builder` and uses
  `reviewer`/`explore`/`rulings`/`scribe`/`briefer`; all workers stay on
  `opencode-go/deepseek-v4.1-flash`. The orchestrator verifies the diff, owns design
  and animation decisions, may edit `frontend/src/**` and `docs/**`, and cannot edit
  `src/**` or `tests/**` (permission probe confirmed the denial).
- `designer` (`claude-agent/opus#high`) takes frontend design/animation tickets in
  `frontend/src/**` only, with vitest coverage. No backend access.
- Defaults in `.opencode/opencode.json`: model `claude-agent/opus`, `default_agent:
  orchestrator`; title/summary/compaction/general stay on DeepSeek.
- Tickets: `docs/tickets/README.md` + `_TEMPLATE.md` — one block per
  `T-<nnnn>-<slug>.md`, with status/owner/scope, required sections and runnable QA.
  `tests/test_tickets.py` guards the format, the template and finished tickets.
- Docs: `AGENTS.md` harness section + ticket entry, `docs/README.md` index row.
- QA: `pytest tests/test_tickets.py` (3 passed), `ruff` and `mypy` on the new test.
  Smoke test: Opus orchestrator launched the DeepSeek `explore` subagent and returned
  its answer; a probe write to `src/core/` was denied.

## Main menu for everyone, lobby browser and lobby room (2026-12-02, RULES.md 44.5b, T-0001..T-0003)

- **Everybody starts in the main menu**, also a friend who opened the host's link (no join form, no
  host-only entries). A refresh offers "Return to lobby" / "Return to game".
- **Play screen** (`domains/network/LobbyBrowser.tsx`): remembered player name, "Create lobby"
  (listed or invite only), "Solo vs bots", live lobby list, "Join by address". Joining another
  computer's lobby opens that server with `?join=1&name&home`; leaving returns to the own copy.
- **Discovery** (`api/lobby_discovery.py`): UDP broadcast on port 47800 over LAN / ZeroTier, no
  central server. `GET /lobbies` is public, only the host's computer scans. `POST /lobby/leave`
  frees the seat and the name.
- **Lobby room** (`Step_Players`): lobby name, host, taken seats, invite strip, open seats with
  "Add bot", "Remove" for guests.
- **Lost clicks fixed** (`setupSync.ts`): an answer to an earlier request no longer undoes what was
  clicked meanwhile.
- QA: backend without `tests/engine` 6233 passed, 1 failed (`test_variants::
  test_effects_route_to_variant_version`, passes alone: usage counters installed by another test in
  the same worker); `ruff` and `mypy` on `src tests` clean; `tsc`, `eslint`, vitest of the touched
  folders, `npm run build`. Both network E2E scenarios pass. Skipped: `tests/engine`, two separate
  computers, rebuilding the `.exe` package.
- Open: T-0004 (random draw gives Keleres the hero of a faction in the game, start refused), T-0005
  (E2E waits for a bot speaker), and the E2E shortcuts scenario that sometimes keeps the help window
  open after Escape (cause unknown, in-game code untouched here).
- Needs a server restart; friends need a newly built package.

## Random factions respect The Tribunii in the setup wizard (2026-12-02, RULES.md 62.25, T-0004)

- `resolveRandomFactions` could draw a Council Keleres variant together with the faction of its hero
  (`mentak` + `keleresm`); the server then refused to start the game. The draw now follows the
  server's rule: the hero's faction is never drawn next to a seated variant, and a drawn variant
  switches to a sibling only when its own hero is in the game.
- `factionVariants.variantMentor` reads the hero's faction from the variant's name, like
  `variant_mentor` in `core/setup_service.py`.
- QA: `tsc`, `eslint`, `vitest src/domains/setup` (37 passed). Frontend only.
- Open: a manual pick of such a pair is still reported only by the server at "Start game".

## Esc closes the open window first; reliable browser E2E (2026-12-02, T-0005)

- **Esc under an open window.** With Settings or Keyboard shortcuts open, Esc went to whatever was
  registered below: it skipped a board animation or declined a pending "may" ability, and the window
  stayed open. `ds/escapeLayer.ts` now lets a window with a backdrop (`Modal`, `Drawer`) go first; only
  a transient popup may sit on top. Full-screen and floating game windows keep Esc = Skip.
- **The table loads in the lobby.** `StartScreen` preloads the `/game` chunk while players pick
  factions; before, loading started only after the intro.
- **E2E:** the human is always the speaker in solo scenarios, the scenarios wait for the setup window
  to close and for the table's code before starting the game.
- QA: solo setup 10/10, shortcuts 10/10, three full E2E runs in a row 10/10, full vitest, `tsc`,
  `eslint`, `npm run build`. Frontend only, no server restart.

## Docs tidied: living, plans, archive (2026-12-02, T-0015)

- `docs/` top level went from 31 documents to 10. `docs/plans/` = agreed or proposed, not started (PAX, strong
  bot, balance, accounts); `docs/archive/` = finished plans, decided assumptions, closed reviews and
  `PROGRESS_ARCHIWUM.md`. Nothing was deleted.
- This file went from 115 KB to about 27 KB: 54 older blocks moved to the archive. `ANIMATIONS.md` keeps the
  open ideas, the audit table and the recipe (the full plan is `archive/ANIMATIONS_PLAN_2026-12-01.md`).
  `README.md` is an index only; the ComponentCatalog how-to moved to `ARCHITEKTURA_KODU.md` 4a and the
  `web-data` contract to 4c.
- 327 dead links from `docs/rules/` to `rules_tirules/` repaired (wrong relative path since the split).
- References in code comments, rules, agent prompts and READMEs point at the new paths. Generated reports
  kept their paths, because scripts and tests write and read them.

## Bots control everything, bot arena, first thinking bot (2026-12-02, T-0006 to T-0014, T-0016 to T-0019)

- **Arena** (`src/arena/`, `arena.cmd`, guide: `docs/bot/ARENA.md`): full games between algorithms without the
  server, fair seat rotation, per-seat win rate with a 95% range, failure files, `--replay`, saves that open in the
  app. Same seed = same games for any `--jobs`. `core/new_game.create_game` builds the game for server and arena.
- **Algorithm contract**: one file in `src/engine/algorithms/`. It may compose its own moves, gets a budget and
  simulates on a private copy (`simulate.determinize` deals hidden cards from the observation only).
  `greedy` is the template: 12 of 12 wins against `random` and `first`.
- **Every action a person has**: relics, leaders, notes, technologies, expeditions, trades, boosts, full strategy
  card choices, partial fleets, production bundles. `test_route_coverage.py` has no GAP row left.
  `bot_autonomy` (RULES.md 65.9): the engine asks the bot about reactions, trades and the starting secret
  (on in the arena, off in the live game).
- **Live game**: `start.cmd --bot greedy` (`--bot-autonomy`), computed in worker processes.
- **Speed**: listing the active player's moves is 10-16 times faster (`rules_hooks.memoize_hooks`).
- **Rule bugs found by the bots, they hit people too**: no move or production in the Warfare tactical action; dead
  ends with Sling Relay, Strategize + Construction / Warfare and the Jupiter Brain bonus turn; Nekro Malleon lost
  the spent token; a Slumberstate consent could never be accepted once the token was gone.
- QA: full `pytest` 6536 passed, 112 skipped; `ruff`, `mypy` clean; live server run with `--bot greedy`.
  Frontend untouched. Backend change: restart the server. Pending at commit time: the final 4-player tournament
  and a 12-game fuzzer run. Next: own algorithms, B6 fast state for deep search.

## Long tournament findings fixed (2026-12-02, T-0028)

- A 72-match tournament (4 players) finished its games but lost the report, because a player was eliminated. An
  eliminated seat now counts as 0 VP, shared last rank, no win; raw results are saved before the report is built.
- Stalls: a combat parked on an offer that lapsed now goes on (`battle.resume_parked`, people were affected too);
  a bot speaker assigns Space Cannon hits on neutral units.
- The server, the arena and simulations use one list of map layers (`state_grid.sync_layers`); faction hooks get a
  copy of the map and no longer change the server's cached one.
- QA: full `pytest`, `ruff`, `mypy`; the stalled match and both fuzzer replays finish clean. Restart the server.
- Open: a bot is offered Distinguished Councilor under Representative Government, core refuses it (own ticket).

## Table feel: pieces in hand, players' hands, play area, fleet battles, one button style (2026-12-03, RULES.md 44.8, T-0020..T-0025, T-0031, T-0032)

- **Pieces in hand (T-0021).** Dragged ships are real sprites. Right click, or sweeping with Ctrl, takes more units of the
  same system along; a carrier dropped with free space asks for cargo and never loads it by itself. A command token
  dragged from the own tactic pool activates a system.
- **Players' hands (T-0020, T-0024).** In a network game everybody sees the others' pointers over the board and the pieces
  they hold (`api/presence.py`, `/ws`, `domains/presence/`). Not game state. Two switches in Settings, Display.
- **Player tab (T-0022).** One playmat: faction sheet, leaders and command sheet fit in the first screen at 1920 x 1080,
  then technologies, planets, strategy card and hand; the analysis is a separate Advisor section.
- **Battle (T-0023, T-0031, T-0032).** The centre column always says what happens or who the battle waits for. The user
  rejected the enlarged ships of T-0023: the old scale is back and the ships manoeuvre (`manoeuvres.ts` plans,
  `flightDirector.ts` flies). Dice and missile smoke are drawn on canvas with the same look and throw; the roll of 53 dice
  went from 67-83 to about 17 ms per frame. More than 16 dice clear when the shots start.
- **One button style (T-0025).** Roles `primary`, `default`, `subtle`, `danger` in `ds/` (`buttonClass()` for native
  buttons), one plate for the panels, nothing cut off in the resource bar and the tactical window, player names instead
  of "p1".
- **Bug fixed on the way.** A strategy card looked up by its number ignored which printing is in the game: Construction
  and Warfare showed the PoK text in Thunder's Edge games (`entities/game/buildGameContext.ts`).
- **Epilogues and lore (user's block).** Epilogues with titles, glyph passages and colours, many new texts, lore
  for the PAX cards, plainer wording in the chronicle and battle reports.
- QA: `tsc`, `eslint src e2e`, full vitest and `npm run build` green; pytest of the presence, network and actor-guard files,
  `ruff` and `mypy` on the touched backend files.
- Skipped: the browser E2E suite; the invasion, exploration, technology, relic and victory windows were not looked at on
  screen after the restyle; a benchmark on an idle computer (60 fps during the shots of a huge battle is not proven).
- Next: T-0026 (navigation between board and player areas, clean view for recording), T-0027 (tutorial), T-0030 (E2E).
- Needs a server restart; friends need a newly built package.

## Faction sweep with bot games, repeatable faction tests (2026-12-03, T-0040, T-0029)

- Random and greedy bots played every implemented faction; 19 problems fixed, each with a rule source and a test
  (list: `docs/tickets/T-0040-faction-sweep.md`). Those that also stopped games between people: Fealty Uplink
  (L1Z1X) during an exploration, Kan Kip Rel (Ral Nel) after the drawn cards were discarded, round-start offers
  left by Skilled Retreat, Custodia Vigilia elected by Compensated Disarmament / Colonial Redistribution,
  Entropic Field without a token in reinforcements, a turn ended by an effect that could not be closed.
- A required decision that lost all its options lapses and the window moves on (`triggers.drop_unanswerable_offers`);
  a toll is never waived.
- Representative Government: Distinguished Councilor, Bribery and Gila (Hacan) cannot be used for extra votes;
  Odlynn Archon (Keleres) keeps only the prediction and its effect (user decision 2026-12-03).
- The faction flow tests use a fixed seed and name the cards they need.
- QA: full `pytest` 6623 passed on the sweep code, later edits covered by targeted tests; `ruff`, `mypy` clean;
  final code: five-scenario sweep 150 games and 90 mixed games over all factions, 0 failures; 36 arena matches with every
  faction, 0 invalid; full `pytest` 6630 passed, 112 skipped. Restart the server.

## Around the table in one click, a tutorial for the whole screen, browser tests (2026-12-04, T-0026, T-0027, T-0030)

- **Navigation (T-0026, `domains/navigation/`).** A player's field, a turn order row, the seat bar and the keys 1-8 jump to
  that player's area; the same key, `B` or "Back to map" returns to the exact spot on the board. Over the areas the floating
  panels fold to tabs; windows that wait for the viewer never do. `H` = clean view for recording: board, pieces and hands.
- **Tutorial (T-0027, `domains/tutorial/`).** 8 short chapters, 47 steps, 10 of them to try out; a step opens the tab it
  describes. The guide has new chapters for tabs, moving pieces, shortcuts, lore and sound, and the corrected wheel and lobby
  texts.
- **Browser tests (T-0030).** New scenario: the guest sees the host's hand over the same tile with another zoom and a turned
  board. The whole suite passed on the new interface without changing an old test.
- QA: `tsc`, `eslint src e2e`, vitest 1339 passed, `npm run build`, Playwright 11 passed. Looked at on screen after the
  restyle: invasion, exploration, technology, status, relic and victory windows (1920 x 1080).
- Skipped: reduced motion and a screen reader by hand, the phone layout, two people on two computers.
- Next: the trailer; ideas that came up are in the "Skipped" lines of the tickets.
- Needs a server restart; friends need a newly built package.

## Battle window, faction animations, live guide, the Council (2026-12-05, T-0041..T-0073)

- **Battle window and flights (T-0041, T-0042, T-0051, T-0052).** A ship keeps one orientation from its arrival to the
  end of the fight, fighters manoeuvre like fighters; a war sun opens a gate at its hex and sinks into it instead of
  flying, and the other map flights are calmer (`WarSunGates`). The roll of about 50 dice no longer freezes the window:
  the painter reads its textures without a GPU read-back and reuses them between throws, and the formation is measured
  before the dice fly (`dicePainter.ts`, `patrols.ts`, `flightMath.ts`).
- **Faction animations and the facts behind them (T-0043, T-0054, T-0055, T-0057..T-0065, T-0071, T-0072).**
  Every faction has at least two drawings, all watchable at `/dev/fx`; the state of each component is in
  `docs/ANIMATIONS_PLAN.md`, the motifs in `docs/ANIMATIONS_LORE.md`. The engine now sends what a drawing needs:
  the planet of the note (T-0054), the units really placed (T-0058), the victim (T-0060), the lost units and the
  hero's ships (T-0062), the rest of the T-0064 table.
  T-0071 corrected those facts: hero ships from the destination diff (a gravity-rift loss is no longer drawn as
  arrived), arrivals counted after rift losses, Nekro writing under its own component, Awaken naming the planet.
  Redrawn to the user's verdicts: Ambush, Raid Formation, Eidolon, L1Z1X, Obsidian, Firmament, Keleres Harka, the Yin
  hero and Indoctrination; `galvanize`, `miniaturize` and three breakthrough moments are gone. The Codex 4 Crimson
  hero "A Tall Stranger" waits for the Liberation of Ordian scenario (T-0072).
- **Tutorial that follows the game, training game (T-0044, T-0046..T-0048, T-0053).** The guide watches the game
  and points at the one thing to do now, one guide per situation (`domains/tutorial/guides/`), with a one-line
  callout; the ring follows a moving target and never covers a control. It never holds the game up, and an open
  decision window pauses it. "Training game" in the menu starts a small game against bots with the guide on (T-0047).
- **The Council (T-0045, T-0049, T-0056).** The agenda card is the centre of the room, the seats and the ballot show who
  voted for which outcome, riders and the resolved history sit beside it; the reaction banner moves into the status row
  while the Council is open, so the page does not jump when the pause ends.
- **Smaller things on the table.** A hand of another player who leaves fades out where it stands (120 ms delay + 450 ms,
  forgotten after 700 ms, back on a new pointer; T-0067). A strategy card is picked with one press, and hover popovers no
  longer swallow it (T-0068, T-0070). The main menu cannot paint over its footer (T-0069). The hand dock stopped jumping
  with the status panel (T-0061). Every live bot plays `greedy` (T-0050).
- Full check before the commit (T-0066) and its four failures fixed (T-0073): all green - `ruff`, `mypy` (731 files),
  `pytest` 6388 passed / 112 skipped, bot runner 16 passed, `tsc`, `eslint src e2e`, vitest 1640 passed (243 files),
  `npm run build`, Playwright 12 passed.
- Next: the redraws and the new animations from `docs/ANIMATIONS_PLAN.md` - the user ticks the lines, then the engine
  facts first (`builder`) and 3-4 drawings (`designer`).
- To check on screen after a server restart: sounds; a war sun and a ground combat inside the battle window; the flash at
  the map edge; two players over the network, including the hand fade; bots in a built package; many dice without a hitch;
  the Naaz-Rokha mech (Eidolon) at `/dev/fx`.

## PAX foundation: one content set instead of eight variants (2026-12-05, T-0074, T-0075, T-0079, T-0080)

- **Official or PAX, nothing else (T-0075, T-0080).** Game creation takes `pax` and, when PAX is on, the number of Shard
  of the Throne copies (1-3, default 3); the eight variant switches and the Variants tab in Settings are gone. The start
  menu has one "Expansions (DLC)" switch that only sets the default for new games. The set is fixed for the whole game
  and saved with it (`decks.content_set`). An old save made with a removed variant (`absol_*`, `bsp_*`) is refused with
  a message naming it, instead of loading with half of its cards.
- **What PAX 1.0 contains (T-0074, `docs/rules/R67.md`).** 224 entries - 217 replace an official card, 7 are new Absol
  agendas - plus a 27-relic deck (Absol over Black Spectrum over official, plus the 4 Absol-only relics; 29 cards with
  the two extra Shards). Black Spectrum supplies objectives, technologies, leaders, mechs, breakthroughs, notes, action
  cards, exploration and plots; Absol the 60-card agenda deck and the Political Secret.
- **User decisions of 2026-12-05** (R67 67.5-67.7, plan "Potwierdzone"): Shard of the Throne in the Absol text, 3
  copies by default, 1-3 in the lobby, several allowed per player and exactly one moves per trigger; relics Absol over
  BSP over official; old variant saves rejected; 10 VP in both modes; the name "PAX 1.0" ("Pact of Amended
  eXpansions") with our own SVG mark. Recorded with them: Space Dock II makes only its planet home, the "outside your
  home system" choice belongs to the player, captured infantry ignore the pool, the Malevolency glyph is a data error,
  the speaker breaks ties for the most votes.
- **On screen (T-0080).** A "PAX 1.0" badge in the setup and the game header, a plain "PAX" corner mark on every card
  whose PAX version differs from the official one, BSP plots only in a PAX game. Badge and mark are placeholders for
  the design ticket T-0081.
- **Bots (T-0079).** `python -m src.arena --content official|pax` and the bench take one content set per run, every
  match records it, and the report and the bench table split their numbers by it. Default `official`, unchanged.
- Full check: pytest 6400 passed / 112 skipped (non-engine), arena + greedy + legal_cache + bot_runner 75 passed,
  `ruff src tests` and `mypy src tests` clean, `tsc` clean, vitest 1653 passed.
- Known limits: all Shard copies share one relic id, so value-based relic code cannot tell them apart; guests see the
  PAX badge only once the game exists (T-0084); no PAX card effect is coded yet - a replaced card shows the PAX text
  but its official hook stays disabled, so it is tracked by hand until T-0077.
- Next, in a new session: T-0076 (Alliance per faction), T-0077 (official effect plus a PAX delta), T-0078 (coverage
  report and `pax_status`), T-0084 (PAX in the lobby before the game starts), then the 12 Black Spectrum numbers-only
  cards. Bots get separate weights per mode; that decision belongs to bot stage 9.
- Needs a server restart; friends need a newly built package.

## PAX foundation, continued: the gate, the reports, the Alliance correction (2026-12-05, T-0076..T-0093)

- **PAX in the lobby, a baseline for strength (T-0084, T-0085).** The lobby draft carries `pax`, so a PAX game can be
  announced before it exists. `docs/plans/pax-baseline-stats.md` holds the AsyncTI4 baseline (29 580 TE player-games),
  and `docs/plans/pax-strength-scan.md` reads every PAX card against the official card it replaces - correlation, not a
  verdict, with X-89, Predictive Intelligence, Impulse Core and Silver Flame on the watch list.
- **A shipped build looks shipped (T-0086).** `index.html` lost its dev comments and gained an English description;
  `/docs`, `/redoc` and `/openapi.json` are closed outside development (`src/api/app.py`, `tests/test_bundle.py`).
- **Card windows show the text the engine reads (T-0088, T-0089).** The AsyncTI4 `[Note ...]` review is recorded in
  `docs/plans/card-text-notes.md`; `scripts/sync_card_texts.py` writes all 13 frontend card files from `assets/`, and
  its `--check` fails when a popup and the engine disagree (`tests/test_card_text_sync.py`).
- **The suite stopped hanging (T-0090).** A `TestClient` used without a context manager opened a thread, an event loop
  and a socket pair per request, which could deadlock a whole xdist run in the Windows Proactor loop. `api_client` now
  keeps one portal per test and closes it afterwards, and `pytest-timeout` (300 s, thread method) fails a stuck test
  instead of freezing the run. The non-engine suite takes about 72 s.
- **Alliance, and a wrong start (T-0076, T-0077, T-0091).** T-0076 gave each of the ten Black Spectrum factions its own
  Alliance note because R67 §67.6 said so. `docs/rules_tirules` says those ten texts repeat the BSP commander text, so
  they are reminders, not cards: §67.6 was corrected, and T-0091 restores the official Alliance with the per-faction
  notes no longer dealt. T-0077 added the shape the rest of PAX needs - the official effect stays live and PAX
  contributes a delta (`inherit_official`) instead of replacing the whole card.
- **Coverage you can read (T-0078).** `uv run python -m src.audit.pax_coverage --write` regenerates
  `docs/PAX_COVERAGE.md` (241 unique cards, copies share a row: category, source, change class, status, stage);
  `src/api/pax_status.py` serves the same per game. The status is still too kind where official logic runs under PAX
  text (audit §C1; F7 fixes it).
- **The audit, and numbers from the card (T-0092, T-0093).** The 11 PAX spend/control public objectives and E-Res
  Siphons read their amounts from the active set's card text (`src/core/card_amounts.py`). `docs/plans/pax-foundation-audit.md`
  lists every silent official-logic path with file:line - objective evaluators, leader unlock predicates and `unlocks:`
  hooks, plots, hardcoded numbers - and a fix proposal F1-F8; F1 + F2 + F6 + F7 form one gate ticket.
- **Rulings outrank our R sections (77af579a).** `docs/rules_tirules` decides how a rule works; an R section that
  disagrees is the bug and is fixed before any code. Corrected §67.6 was the first case.
- **Decisions.** Keep every PAX card instead of cutting the strong ones; `docs/rules_tirules` over R sections;
  R67 §67.8 point 7 - every app mechanism must serve the PAX card; PAX is not played before 1.0, and an uncoded card is
  inert rather than half-official.
- **Lesson.** T-0076 followed R67 §67.6 without asking the rulings; a card that changes a rule starts in
  `docs/rules_tirules`.
- Full check: non-engine pytest 6476 passed / 112 skipped, `ruff`, `mypy`, `tsc`, vitest green.
- Next: the foundation fix F1 + F2 + F6 + F7 (one gate callable outside hooks, gated side registries, a catalogue-wide
  guard test, truthful coverage status), then the card stages P2-P7.
- Needs a server restart; friends need a newly built package.

## PAX foundation gate: official logic off for every replaced card (2026-12-05, T-0094..T-0101, T-0107)

- **One gate (T-0095, T-0096, T-0101).** `src/core/variants.py` answers "is this entry in play" for the whole engine:
  `official_active(registry, key)`, `entry_active(registry, key, variant)` and `active_entries(...)` for the side tables,
  plus `pax_registered(...)` as the single list of PAX registrations. `inherit_official` keeps the official entry and runs
  the PAX one beside it, the way hooks already compose official first and variant after.
- **A replaced card without a PAX registration is inert (T-0096..T-0100, T-0107; R67 §67.8 "Interim state", user
  decision 2026-12-05).** In a PAX game its official logic no longer runs, even where the PAX text repeats part of it.
  Gated: leader unlocks, the faction-component and cooperative tables, promissory conditions, relic blockers / on-lost /
  planet values, Covert, riders, Predictive Intelligence, exploration handlers, tech windows, Graviton Laser System (its
  toggle now comes from a backend flag), the five Black Spectrum plots, objectives (`logic_for`; the 11 numbers-only ones
  declared for PAX) and the Mentak Pillage / Nekro Singularity / Arborec Mitosis reads. An inert objective answers 422
  naming the card; an inert exploration card still discards.
- **Truthful status and two guards (T-0098, T-0101).** `coded` now means `pax_registered` found a registration, and
  `covered_components(registry)` describes the version in play. `tests/test_pax_catalogue_guard.py` covers all 242
  replaced keys and 19 gated registries and fails on a gate caller that is not listed; `tests/test_pax_literal_guard.py`
  counts every bare replaced id per file and scope. Proven by re-enabling one official path (23 failures) and one literal.
- **Test kit for the stages (T-0101).** `tests/pax_kit.py` plays one card in both modes: no PAX registration OFFICIAL,
  `coded` in PAX, every declared mechanism exercised, an Activity entry, and outcomes that differ unless the case says so.
  The `pax_registry` fixture is in `tests/conftest.py`; `docs/WARIANTY.md` holds the copy-paste recipe.
- **An official bug on the way (T-0094).** A borrowed Alliance commander with an `ACTION:` ability was not the holder's
  component, so the modal ended in a 422; `owned()` now accepts an action leader as well as a use window. R61 §61.2 was
  corrected before the code; the compact leader grid marks a borrowed commander as "alliance".
- Coverage: 12 cards coded of 241 - the 11 numbers-only objectives and E-Res Siphons - 222 text-only, 7 official.
- QA: targeted suites per ticket, `ruff` and `mypy` clean; last full non-engine run 7842 passed / 1 failed (T-0107), that
  failure being another session's `reaction_settings.py` label; `tsc` and vitest green.
- Next: stages P2-P7, one card per ticket through the kit, then T-0087. Open: the Shard relic id, the BSP commanders'
  official hooks (P5), `tests/engine/` not re-run under the 300 s timeout.
- A parallel session worked T-0102..T-0106; that is a different block.

## Decision windows: the map stays where you are, "take X, put it in Y", the breakthrough names itself, a short strategy pause (2026-12-05, T-0102..T-0106)

- **A map click lands in the field you are filling (T-0102).** `DecisionFields.tsx` keeps an explicit
  `activeMapKey` instead of falling back to the first map field. A field is full when its `choice` has a value or
  its `multi` has `max` picks; the map moves to the next not-full field and stays on the last one once all are
  full. That is the "2 ingress tokens and 1 gravity rift picked, the second rift click did nothing" report gone.
  An inactive field shows a "Pick <label> on the map" button, and a field hidden by `when` gives the map back to
  the first not-full field.
- **One piece at a time, as at the table (T-0103, T-0104).** New `pairs` input kind in
  `src/core/offer_inputs.py` and the `PairsField` renderer: take a source (only unused sources glow), click where
  it goes (only legal, unused targets glow), the pair becomes a row `source -> target` with a remove button, and
  the form stays incomplete while any pair has no destination. Al'raith Ix Ianovar swapped its two `multi` fields
  for it with the same rulings and the same checks; so did Transit Diodes and Field Marshal Mercer. The
  `TransitDiodesPicker` and the `unit1`/`to1` key sniffing in `OffersModal.tsx` are gone, so no window guesses
  which field a map click belongs to. A stack can be used up to its count (Transit Diodes), `distinctTargets`
  allows two forces on one planet, and two units on one map spot open a tile chooser instead of the first one
  being taken silently. Bots enumerate `pairs` answers (every size up to `max`, capacities and distinctness
  respected), so they move ingress tokens and ground forces instead of always answering "none".
- **The unlock says which breakthrough (T-0105).** `breakthrough_unlocked` carries the card id, so the feed reads
  "Vuil'raith unlocked Al'raith Ix Ianovar" with the whole card on hover (an old save keeps the generic line), and
  the key moment shows that card's full ability text for 7 s instead of a 3-line clamp under an empty title.
- **A shorter strategy pause that says what was played (T-0106).** Announcing a strategy card has its own reaction
  pause: 8 s by default, 2-60 s from Settings -> Reaction windows (host, running game). Agenda, combat, Sustain
  Damage, commodities and the end of the strategy phase keep the general window. The banner shows
  "<player> played <card>" (hover = full card), the primary text for the owner and the secondary text others may
  follow.
- QA: per-ticket runs only - pytest 210 passed for the pairs selection (`-n auto`), 353 for the reaction pause, 68
  for the activity feed; ruff and mypy clean on every touched backend file; `tsc`, `eslint` and `vitest` green,
  `npm run build` after T-0104. The full suite and the rest of `tests/engine/` were not re-run in this block.
- Notes: the backend needs a restart for `strategyReactionSeconds` and
  `POST /reaction-settings/strategy-window`; a new game starts at 8 s and the pause is not a new-game option yet.
  `docs/AUDIT_OFFER_INPUTS.md` was refreshed only where the tickets touched it - its manual verdict table still
  describes `TransitDiodesPicker.tsx` and Mercer's `planet_N` fields. `docs/pokrycie_hookow/hooki.md` was
  regenerated with `uv run python -m src.audit.hook_coverage --write`: in the tree it changes one Cabal row (the
  docstring's ruling 1.2 -> 2.2), and the ticket reports further rows refreshed from other sessions' source
  changes, so read its diff before staging.
- Next: visual polish of the decision window and the strategy banner (designer), then the PAX card stages P2-P7
  from the section above.

## Day session 2026-12-06: PAX review fixes, Absol laws, Tyrant's Lament/Plenary Orbital, Splicer targets, PAX mechs and breakthroughs, Incentive Program (T-0114, T-0125, T-0128, T-0129, T-0116, T-0130)

- No DeepSeek quota: builders were Claude Sonnet (T-0114 review fixes, T-0125, T-0116 rework) and the free Beam model (T-0128, T-0129, T-0130, T-0125 review fixes); reviews and rulings reports by the free SubQ Savant model.
- T-0114 PAX faction technology review fixes, incl. user decisions: Lazax Gate Folding grants an extra infantry unless the Winnu hold the Custodians token; Dimensional Splicer targeting is assigned by the Creuss player.
- T-0125 Absol laws with control tokens (12 laws; Search Warrant and Shared Research partial); official Nexus Sovereignty tile lookup fixed.
- T-0128 Tyrant's Lament is a ship and Plenary Orbital a space dock everywhere (data-driven counts-as).
- T-0129 Splicer exact per-hit targets recorded in battle hit targets.
- T-0116 8 PAX mechs + 3 breakthroughs, all coded (status review).
- T-0130 Incentive Program choice (status review).
- QA: 8579 passed, 112 skipped; ruff and mypy clean; PAX coverage 190 coded / 16 partial / 28 text-only.
- Model lesson: Beam fine for small precise tickets but over-reports and skips tests; Savant a strong reviewer; Sonnet best quality.
- Next: T-0119, T-0126, immunity points for the two relic units, partial-card mechanics.

## Evening session 2026-12-06: faction animation block resumed (T-0131..T-0137)

- The paused animation plan (`docs/ANIMATIONS_PLAN.md` § "Decisions so far") is split into tickets: T-0131 drops,
  T-0132 fact sheet, T-0133..T-0136 redraws (15 lines), T-0137 unit-hardware pilot. New items get tickets after T-0132.
- T-0131 (done, Beam): The Icon, Sundered, Ahk Ravin's swap, Neural Parasite (Obsidian) and Seethe no longer animate;
  cards, facts and the Activity feed unchanged; their CSS, glyphs, captions and `/dev/fx` entries removed.
- T-0132 (review, Savant): read-only fact sheet - 16 of the 31 new items lack an engine note field (Gaps table).
- T-0137 (review, designer/Opus): L1Z1X dreadnought gets SVG hull hardware for Super Dreadnought I/II on map and in
  battle, version read from `playerData.unitsOwned`; red plasma bolts per version; dev page `/dev/units`.
  Waiting for the user's verdict (orchestrator suggests thicker version II parts for 40 % zoom).
- QA: tsc, eslint, targeted vitest green (designer: full vitest 1719 passed, `npm run build` OK). Backend untouched.
- Next: user verdict on T-0137, then T-0133..T-0136 one designer at a time, then gap tickets from T-0132.

## Evening session 2026-12-06: Super Dreadnought U1 pilot closed (T-0137, T-0138)

- User verdicts 2026-12-06: hull parts are rejected for every faction unit (they cannot work for infantry, fighters, PDS or docks), and the scale is dropped. U1 is now motion only plus an optional size step: engine look (colour, length, flicker), own shot effect, aura, shots from unexpected points, entrance, distinctive movement (`docs/ANIMATIONS_PLAN.md` U1 bullets).
- T-0137 (done) is superseded by T-0138 (done): the SVG hull hardware and the look switch are deleted (`shared/ui/Unit/hardware/`). The Super Dreadnought I/II look is now motion: entrance sweep + drive ignition, battle-only size step (I x1.06, II x1.14), II aura and bow glow, II Mindnet-relay shots from beside the hull, II static map halo, flight ignition. New resolver `shared/ui/Unit/factionUnit.ts` (+ `useFactionUnit.ts`) keyed by the version-I id from `unitsOwned`; motion numbers per unit in `engines.ts` `FACTION_MOTION`.
- 8 more faction units joined U1 (16 in total now; the plan's `new` table has 39 entries): Hel-Titan, Saturn Engine, Dimensional Tear, Hybrid Crystal Fighter, Advanced Carrier, Helios, Exile, Linkship.
- QA (designer): frontend tsc clean, vitest `src/shared/ui src/domains/battle src/domains/map` 68 files / 444 passed, `npm run build` OK. Backend skipped (docs and frontend only).
- Next: the other 15 faction units with the T-0138 pattern, then the T-0133..T-0136 redraws.

## Evening session 2026-12-06, second half: animation notes, U1 infantry, U1 destroyers in review (T-0139..T-0142)

- T-0139 + T-0140 (done, builder): engine notes for 14 components that will be animated - position, planet, victim or units where they were missing; no behaviour change (committed cc733d9b). Review fixes: Galvanize reuses the `galvanized` fact instead of its own note, Lazax Gate Folding notes only when the ACTION places the infantry, Starlancer has no `victim` on the owner's own turn, Yin Ascendant keeps the display name.
- T-0141 (done, designer): U1 infantry - Letani Warrior (green thorn burst, roots on landing), Crimson Legionnaire (one dark-red muffled pulse, no recoil, a dimming veil and muffled sound) and Spec Ops (cyan laser-sight round, a flanking operative on II); motion only, II auras and map halos.
- T-0142 (review, designer): U1 destroyers built - Strike Wing Alpha (gold chevrons), Exile (rift slashes + cloak), Linkship (green data dashes + radar sweep); awaiting the user's verdict.
- Work queue: 53 animations left in `docs/ANIMATIONS_PLAN.md` "Work queue", tickets T-0141..T-0152. PAX has no separate unit animations (user).
- QA: backend 1951 passed on the touched areas, ruff and mypy clean; frontend tsc clean, vitest `shared/ui` + `battle` + `map` 475 passed.
- Next: the user's verdict on T-0142, then T-0143 (space docks) and the rest of the queue.

## Night session 2026-12-06: faction animations - destroyers, docks, Titans/Mentak, heroes, Bastion/Cabal, battle feel (T-0132..T-0156)

- Done (user verdicts): T-0142 U1 destroyers (Strike Wing Alpha, Exile, Linkship); T-0143 U1 space docks (Floating
  Factory, Dimensional Tear, Helios: production moment on the map, Floating Factory flight thrusters; replay now
  waits for the forge); T-0144 U1 Saturn Engine, Corsair, Hel-Titan; T-0133 four map heroes redrawn on Opus
  (Mirik Aun Sissiri flock, Darktalon Treilla shadows in free space, Gurno Aggero glass band, Director Nel
  flatline revived); T-0147 Galvanize standard, Proxima Targeting VI volley, Vortex maw, Al'raith Fracture scene.
- Battle feel from the user's play: T-0153 roll buttons level, faction name on one line; T-0154 fighters circle
  slowly with momentum, ground combat calmer.
- T-0132 fact sheet closed with a corrections block (several "no note" claims were stale after T-0139/T-0140).
- In review: T-0145 U1 Exotrireme and Prototype War Sun (user verdict pending; doc rows not pasted yet).
- New: T-0155 (designer, Galvanize standard bigger + on ships), T-0156 (builder, Proxima roll facts).
- User decision: never Sonnet for anything graphic (T-0133 Sonnet attempt rejected); Opus designer only.
- QA: frontend tsc, eslint, vitest (battle, map, shared/ui, game-shell, styles, entities/replay) and build green
  per ticket; backend untouched except docs (`tests/test_tickets.py`, `tests/test_signature_fx_guard.py`).
- Next: user verdict on T-0145, then T-0155, T-0146, T-0148..T-0152, T-0134..T-0136.

## 2026-12-07: animation tickets - U1 heavy, U1 carrier and fighter, Galvanize, Proxima, /dev menu and replay, U1 sounds

- T-0145 (user verdict 2026-12-07): U1 Exotrireme I/II and Prototype War Sun I/II, motion only, no hull parts.
  Review fixes closed: every animated selector of both looks is repeated in the last reduced-motion block with
  `animation: none` (the II collision vector and the II engine lock outranked the old stop), the dead
  `.coronaRing[data-outer]` rule is gone, and `heavyFx.test.tsx` parses the CSS and checks the cascade instead of
  the source text. The II-without-player-data Prototype War Sun bug is fixed by the `factionUnit` resolver.
- T-0155: the Galvanize standard is sized to the slot (~one slot tall), on ground forces and on ships, and the
  swallowtail pennant bears the Last Bastion emblem (from the ability's `faction`, iron and gold). Sway and
  flare unchanged; reduced motion stills both.
- T-0156: each Proxima Targeting VI roll carries `target` (`own` / `enemy`) and `cancelled` in the battle log
  (`combat_bombardment.fixed_roll`), so a hit doubler no longer reads as 0 cancelled; the battle view reads the
  facts and falls back to the label/dice guess on an old save (`target` off the two values, `cancelled: null`).
- T-0157: `http://localhost:5173/dev` is one menu of every animation preview - the faction-animation catalogue,
  one card per faction-unit view (I / II, entrance, unit looks) and one per battle scene - with a "Back to /dev"
  link on each page. `UNIT_VIEWS` / `SCENE_VIEWS` are the single source of truth and a guard test fails when a
  `view` / `show` branch is missing. Dev-only: the shipped build has no `/dev*` routes.
- T-0146 (designer/Opus): U1 Advanced Carrier I/II (Sol) and Hybrid Crystal Fighter I/II (Naalu), motion only. The
  carrier has four slow sun-yellow hauler drives, an assault boat instead of the missile with a breach hit, a
  full-burn entrance that burns down to cruise, and II: a drop pod through two dark flak bursts (at 40 % and 62 % of
  its path) plus a drop-bay light. The fighter has a silent green wake, a crystal sliver with a facet hit, a unison
  entrance glow, and II: a hard-turn sliver and a resonance aura; only a II crystal group flying on its own trails on
  the map, and the II halo sits on its badge. The tone rule holds: the slowest loops in battle, single faction-palette
  light dimmer than the sprite, no sparkle, one span per fighter with no per-fighter `filter` (test-pinned). 30 stills
  in `frontend/test-results/T-0146/`.
- T-0158 (builder): `/dev/units` plays the whole preview every time - a per-mount nonce on every `entryKey` (the fixed
  dev keys made `BattleFleet` skip the entrance for the rest of the tab, reloads included), one bolt per showcased
  ship in every dev salvo (the hand-built 4-bolt arrays left ships silent), and a Replay chip that remounts the
  preview.
- T-0159 (builder): the T-0141 infantry II map halos now sit on the badge container (infantry render as a badge, so
  the `.stackWrapper` rules never matched) and are visible at rest; the Hybrid Crystal Fighter shot plays a lighter,
  quieter glassy laser (`laser`, gain 0.45, rate 1.3) and the Advanced Carrier II drop pod plays the drop-pod sound
  with two soft flak beats. Every other shot sound is unchanged.
- New `docs/ANIMATIONS_FEEDBACK.md`: the user's animation inbox (Polish). The orchestrator reads it first and
  turns each open entry into a ticket before the next planned one.
- Docs: the Exotrireme and Prototype War Sun rows are in `docs/rules/R64.md` §64.6 and `docs/ANIMATIONS_LORE.md`,
  the 64.5 bullet and the lore row for Galvanize carry the emblem, and the work queue marks those four done; the
  T-0146 rows (Advanced Carrier, Hybrid Crystal Fighter) and the T-0159 badge-halo and sound notes are in both
  files.
- Block QA: this block was documentation only (no code, no tests re-run). The signature guard
  (`tests/test_signature_fx_guard.py`) and the ticket guard (`tests/test_tickets.py`) pass.
- Docs pass after those tickets: statuses done, R64 64.6 / `ANIMATIONS_LORE.md` rows for T-0146 with the review
  corrections, the badge-halo and sound notes, the plan and the handoff updated. No code, no tests run.
- Next: T-0148..T-0152 (signature tickets), then the user's open entries in `docs/ANIMATIONS_FEEDBACK.md`, then
  T-0134..T-0136 (redraws).

## 2026-12-07, second block: unit death as a flash, /dev death preview, fx audit tools, Prototype War Sun entrance (T-0163, T-0165..T-0168)

- Unit death, battle and map (T-0165): at the hit (1.1 s + 280 ms stagger) the sprite flares warm white and is
  gone in 0.2 s; a white-cored fireball (0.5 s, heavy 0.7 s), one shock ring and a thinning smoke puff follow, and
  the unit is dropped at 2.45 s (`DYING_MS`, was 3.8 s). Falling, tumbling, crumpling and kneeling are gone, as are
  the 900 px panel flash and the debris, for ships, infantry and mechs alike. On the board a removal is a 360 ms
  flare instead of the 780 ms tumble, and `MAP_UNIT_REMOVED_MS` makes the replay wait exactly that long.
- Death can be watched and filmed (T-0166): `/dev/units?view=death` plays a space row (fighter, cruiser,
  dreadnought) and a ground row (infantry, mech) that stand for 1 s and then die with the real stagger; Replay
  re-runs it. Sheets in `frontend/test-results/T-0165/`.
- Two audit tools replace eyeballing stills (T-0163, T-0167): `npm run fx:sheets -- --base <url>` films every
  `/dev/units` preview and writes one contact sheet per battle row with the measured ms under each frame (96
  sheets, 6.6 min); `npm run fx:geometry -- --base <url>` samples the same previews at 10 Hz and reports shots that
  start off their hull (>24 px), parts off the sprite centre (>20 %), hard-edged boxes, clips that cut a visible
  child and stray glows, into `report.md` / `report.json`. First run: 78 findings (26 off-hull, 42 off-centre,
  10 hard edge). Both read `UNIT_VIEWS`, with vitest guards against drift.
- Prototype War Sun entrance (T-0168, and the plain War Sun): the pale rectangle was the sprite's brightened drop
  shadow cut by `clip-path: inset(...)`, now a feathered mask on a padded box. `--ex/--ey` were measured on mount
  against the moving `.emerge` and baked in -93 px, which left the gantry and slag beside the sun; they are measured
  against `.emerge` now, and the corona and `.pwsFx` ride the sprite on a shared `emergeSlide`. The II ring and
  gantry and the I glare start when the sun's centre clears the forge (`EMERGE_CLEAR_MS`, 4.84 s, derived from the
  eased keyframes) instead of at 3.0-3.5 s. Geometry: the heavy and all145 entrance views go from 3-5 off-centre and
  2-3 hard edge to 0; zoom frames in `frontend/test-results/T-0168/`.
- QA: per ticket, frontend `tsc`, `eslint`, targeted `vitest` and `npm run build` green; backend untouched
  (`tests/test_tickets.py`, `tests/test_signature_fx_guard.py` pass).
- Next: T-0169 (off-hull shots from the geometry report), then T-0164 and T-0162 (running).

## 2026-12-07, third block: battle shots start on their unit (T-0169)

- Every relay shot origin (Saturn Engine II, Advanced Carrier II, Super Dreadnought II, Hel-Titan II, Strike Wing
  Alpha, Letani) was scaled from the square sprite slot while the drawn hull is flat, so it opened in empty space.
  One clamp, `onHull` in `BattleVolley.tsx`, pulls it back onto the shooter's hull ellipse; each look keeps its
  direction and drawing. `manoeuvres.ts` passes the shooter's centre (`gun`) so it holds during manoeuvres.
- Hybrid Crystal Fighter II fired from beside its target (the far half of the window); it now fires from its own
  flank.
- Kept on purpose (user, 2026-12-07): Exotrireme II ram, Exile II breach, Corsair blind spot, Prototype War Sun II
  slag rain still open away from the shooter. Letani II pollen and the Hel-Titan II stamp stay off-centre by design.
- QA: `tsc`, `eslint src/domains/battle`, `vitest src/domains/battle` (new `shotOrigin.test.tsx`) and
  `npm run build` green; `fx:geometry` on 8 salvo views clean; frames in `frontend/test-results/T-0169/`.
- Next: T-0164 and T-0162 (running).

## 2026-12-07, fourth block: The Blade's Orchestra, Lyra Keen and Ipswitch redrawn (T-0164, T-0162)

- The Blade's Orchestra (T-0164) plays in three beats: on the board (8 s) a black-glass slab turns the home tile
  over to its Obsidian side and lands with a quake, one card per revealed plot turns face up, strings snap taut to
  every puppeted home and one cut falls on all of them at once; the portrait scene (6 s) repeats the beats. The
  nine cracks, flashes and jerking puppets are gone. Preview `/dev/fx?fx=moment:orchestra` (`&scene=1`).
- Lyra Keen (T-0162): two Seraphs rise and lance every rival piece the dice destroyed (glyph `seraphs`, the
  phoenix is gone). Ipswitch, Loose Cannon: chains clamp onto the enemy and each ship taken is hauled across as
  plates welded in Mentak orange (glyph `salvage`). Both now also play inside the battle window
  (`heroBattleFx.ts`), attacker and defender sides.
- Removed: `BastionFxMarks*` (phoenix) and the old `Grapple` hook drawing.
- Open: Ipswitch shows an empty berth in real games until the engine reports the ships taken (T-0172); the
  Orchestra does not draw Cronos/Tallin Hollow readying (no fact yet).
- QA: `tsc` clean, `eslint` on the touched folders clean, `vitest` game-shell, map, shared/ui, DevFxPage green.

## 2026-12-07, fifth block: Saturn Engine entrance, /dev/units wall, dreadnought death (T-0170, T-0171, T-0173)

- Saturn Engine entrance (T-0170): the striped box is gone; the cruiser arrives with a short magenta engine trail
  that shrinks into the stern and a blurred ghost of its own sprite closing onto the hull (II: thicker trail, two
  ghosts), 1.3 s, no loop. `/dev/units?view=cruiser&unit=se&side=right` shows the right-hand side.
- `/dev/units/wall` (T-0171): every `UNIT_VIEWS` preview on one page, version I and II side by side (scaled to fit),
  rows mount only on screen and replay by themselves; Both/Salvo/Entrance and label filters, "open alone" links.
- Dreadnought death (T-0173, every dreadnought look): four small hull blasts from the hit, the hull darkens and
  jolts, the reactor goes white-hot and blows at 1.86 s, nothing left by 2.45 s (`DYING_MS` unchanged). New
  per-class scaffold `frontend/src/domains/battle/deaths/` with empty war sun and flagship slots for T-0174/T-0175.
- Scope rule (user): mechs and flagships get no special animations; only the flagship death.
- QA: `tsc`, `eslint src/domains/battle src/pages`, `vitest src/domains/battle src/pages` (423) green; build OK.
- Next (new session): T-0174 war sun death and T-0175 flagship death in parallel; T-0172 (Ipswitch fact) rework.

## 2026-12-07, sixth block: war sun and flagship deaths (T-0174, T-0175, accepted)

- War sun death (T-0174; plain War Sun and Prototype War Sun I/II, both sides): the containment core fails from
  the inside out. Five white-hot seams open from the core through the hull, 0.1 s apart, and the PWS corona
  falters and is drawn into the core (it overrides the shared `coronaCollapse`). The hull stays still - no jolt,
  no translate. A light ring contracts onto the core at 1.72 s, one shell bursts at 1.98 s (2x the shared size),
  and the slot is empty at 2.45 s (`DYING_MS`), with no smoke or wreck.
- Flagship death (T-0175; one death for every faction, faction-neutral palette): five bulkheads vent from stern
  to bow, 130 ms apart, behind a keel heat crack growing aft to fore; the bridge flashes last at 1.72 s, the hull
  flares at 1.95 s with one blast stretched along the keel and a flattened ring. Empty at 2.45 s.
- Dev preview: `/dev/units?view=death&unit=pws` puts Prototype War Sun I on the left and II on the right; the
  plain war sun stays second in the heavy row, whose label is now "War Sun" (was "War Sun (slot T-0174)").
- QA (in `frontend/`): `tsc`, `eslint src/domains/battle src/pages` and `vitest src/domains/battle src/pages`
  (46 files, 444 tests) green. Frames in `frontend/test-results/T-0174/` and `T-0175/` (git-ignored).
- No R64 / `docs/ANIMATIONS_LORE.md` rows: neither doc catalogues deaths, and the T-0173 dreadnought death
  (`d0c5e3b1`) added none, so the two new deaths follow that.
- Open: `DevUnitHardwarePage.tsx:1329` still labels the heavy row's flagship "Flagship (slot T-0175)", and the doc
  comment above it (`:1320`) still says both slots show the shared death. Next: T-0172 rework; the Tyrant's Lament
  work is already ticketed as T-0179/T-0180.

## 2026-12-07, seventh block: Peace Accords and Mageon Implants redrawn (T-0134, accepted)

- Peace Accords (Xxcha, tier A, 2.8 s, on the annexed planet): two halves of a carapace rim - 12 marginal
  scutes with one growth ring each - slide in slowly and close round the planet at beat 5, where a thin seam
  and the shared ring mark the meeting; then three unequal fern fronds with fiddlehead tips unfurl from under
  it. Mageon Implants (Yssaril, tier B, 1.2 s, over the victim's home): a pool of shadow, a fan of three
  face-down cards rises out of its dark lip, the middle card peels away and fades, the other two sink back;
  nothing is left by the end.
- Gone: the olive branch and the wreath (Peace), the claw and every hot light (Mageon). The tone rule holds -
  one tone per glyph, ease in-out, no `pop`, `stamp`, `flash` or `glitch`, neither glyph loops; the shell uses
  the soft look at 0.8 and Mageon makes no light. One new shared look, `.shadeTight` in
  `SignatureMarks.module.css` (the 12 px `.shade` blur swallowed a thin band).
- Files: `SignatureMarks.tsx` (`PeaceSeal`, `Mageon`, `CardBack`; exports `PEACE_SHELL`, `PEACE_PINNAE`,
  `MAGEON_HAND`), `SignatureMarks.module.css`, the recipe comments and sounds of `abilities:peace_accords` and
  `technologies:mi` in `signatureFx.ts`, two `FxMark` comments in `heroBoardFx.ts`, new
  `redrawnSignatures.test.tsx` (6 tests). The R64 §64.5 rows and both `docs/ANIMATIONS_LORE.md` rows now read
  the new drawing.
- Unfrozen (user, 2026-12-07): six redraws - T-0134, T-0135 (Watcher, Sever) and T-0136 (Hylarim, Munitions
  Reserves). The mech/flagship scope rule and the freeze on every other animation still stand; the exception
  is written into the scope rule in `docs/ANIMATIONS.md`.
- QA: `tsc`, `eslint` (KeyMoments, SignatureMarks, map layers, pages) and `vitest` over game-shell, shared/ui,
  map, pages and styles green (125 of 125 files); 22 stills in `frontend/test-results/T-0134/`, 0 console
  errors. `npm run build` skipped (edits inside existing files only).
- Next: T-0135 and T-0136.

## 2026-12-07, eighth block: Watcher and Sever redrawn (T-0135, accepted)

- Watcher (Empyrean, tier B, 1.2 s; over the mech's planet on the map and in the battle window at 1.5x, mirrored
  on the right): a face-up action card stands above the planet, the real `mf` sprite left of it, its black leathery
  wing (Procyon's anatomy - arm, four finger bones, scalloped membrane) turns 48° about the shoulder and
  closes over the card; the card crumbles into 12 flakes, then wing and spent mech dissolve. No eye, no light.
- Sever (Crimson moment, tier A, 2.8 s): a wormhole mouth (dark throat, two slow rings in the wormhole's own blue)
  is cut by a crimson shear arc from 32 % to 54 %; the two lips drift 26 px apart and go dark; the sever token
  settles. No blade, no flash.
- Files: `SignatureMarks.tsx` (`Watcher`, `WATCHER_WING`, `WATCHER_FLAKES`, `BATTLE_GLYPH_SCALE.watcher`),
  `signatureFx.ts` (`WATCHER_SOUNDS`), `CrimsonFxMarks.tsx` (`SeverMark`, `SEVER_SHEAR`, `SEVER_MOUTH`) with its
  CSS, `heroBoardFx.ts`, `DevFxPage.catalog.ts` (new `signature:units:empyrean_mech:battle` entry). Tests: new
  `watcher.test.tsx` (5), the Watcher on both sides in `BattleSignatureFx.test.tsx`, the Sever in
  `CrimsonFxMarks.test.tsx`.
- The R64 §64.5 Watcher row and both `docs/ANIMATIONS_LORE.md` rows (the Empyrean signature, the Crimson moment)
  now read the new drawing.
- QA: `tsc` and `eslint` each show one error, `tyrantFx` unused in `BattleVolley.tsx` - another worker's file,
  untouched here; `vitest` over game-shell, shared/ui, map, battle, pages, styles 1124 of 1124 tests green; stills
  in `frontend/test-results/T-0135/`, 0 console errors. `npm run build` skipped. Next: T-0136.

## 2026-12-07, ninth block: Tyrant's Lament and Plenary Orbital stand out (T-0177..T-0180, accepted)

- Look: both relics (`RELIC_UNITS`) wear no player's paint. The shared sprite goes obsidian with a hairline and a
  3 px relic-light rim, a gold aura breathes behind the hull, and the owner is a band of the owner colour between
  a relic-light and an obsidian hairline - so `blk` reads as a lit edge, not as a player. Crimson was the first
  plan and lost: it sits next to `bld`, `nm`, `mgm` and `rby`. The hull filter is 0,2,0, so the battle's hit,
  sustain and death filters (0,4,0) still win.
- Tyrant's Lament: size 134 (dn 108, war sun 136), rank 5, hull 0.6. It does not fly in - a slit of cold light
  opens astern, the hull pours out bow first, the slit closes, the obsidian look and the aura come on last. Its
  three dice leave as one rippled broadside of heavy black slugs, each out of a hairline warp slit on the hull, and
  a hit closes in on itself instead of flashing out. Fourth heavy death and the only one that moves: ring and aura
  cut, a slit opens ahead of the bow, the hull folds into it, the space is empty. No fire anywhere.
- Files: `unitSprites.ts`, `Unit.tsx`, `overlays/RelicLook.module.css`, `overlays/RelicOwnerRing.*`,
  `domains/battle/TyrantLament.module.css`, `BattleFleet.tsx`, `BattleVolley.tsx`, `formationLayout.ts`,
  `deaths/TyrantDeath.*`, `BattleOverlay.module.css` (pips), `pages/DevUnitHardwarePage.tsx` (`?view=relic`, a
  Tyrant pair in `HeavyDeathRow`). Tests: new `relicUnits`, `relicLook`, `tyrantArrival` (16), `tyrantDeath`,
  `tyrantRelic`; the dev page test extended.
- QA as each ticket ran it: `tsc` and `eslint` clean; `vitest` 623 over battle/pages/shared/ui/styles (T-0179) and
  458 over battle/pages (T-0180); frames in `frontend/test-results/T-0177..T-0180/`. `npm run build` skipped (no
  asset or Vite change); backend untouched.
- Open: on a bright planet the Orbital's halo is faint (lever: the aura alpha in `RelicLook.module.css`); rank 5
  shares the back line, so in a real fleet the arrival lands around 5 s; the broadside regroups the Tyrant's bolt
  times by a few hundred ms and its flinch and sounds move with them; `flinch` brightens the gold aura ring.

## 2026-12-07, tenth block: PAX texts outside a running game (T-0181..T-0183)

- Until now the PAX card texts reached the UI only through `/api/public/game/{id}/variant-data`, which answers from
  the game in memory, so the main-menu Components library and the faction picker in setup and the lobby showed
  official cards. T-0181 adds a public `GET /api/public/variant-data/{content_set}` (`pax-1.0` / `official`,
  unknown set -> 422) with the same payload shape; it builds and caches a registry per content set through
  `ctx.registry_for`, and the registry bound to the running game stays as it was. A **server restart is needed**
  before the route exists.
- T-0182: new `useContentSetVariantData(pax)` applies the payload during render (a cached query does not re-run
  `queryFn`, so on/off/on used to lose it), clears it on PAX off and returns `{ loading }`. The library gets a plain
  "PAX 1.0" toggle chip that starts at the menu default (`paxDefault`); its window body is mounted only while the
  library is open, so the start screen and setup no longer fight over the shared variant-data singleton, and each
  open re-reads the default. The setup wizard - local and network lobby share the store - feeds the same hook from
  `useSetupStore.pax`. `PaxCardMark` added to the unit and ability details cards.
- T-0183: the mark is `clamp(22px, 1.3em, 26px)` (was 20 px), centred on the capitals of the title line instead of
  `vertical-align: middle`, and centred in the deck browser header (`align-items: baseline` pushed it 3 px low).
  The faction chips in the picker carry an 18 px mark when PAX changed that component, shared chips untouched.
  Measured in the app with PAX on: deck mark 0.0 px off the name, 22 of 30 factions marked, nothing clipped.
- QA: backend non-engine suite 8737 passed / 112 skipped; frontend `vitest` over `src/api`, `domains/library`,
  `domains/setup`, `domains/cards`, `shared/ui`, `pages` 302 passed; `tsc` and `eslint` clean.
- Next: restart the backend, then check the chip and the picker against a PAX game.

## 2026-12-07, eleventh block: PAX card batch - mechs, notes, Absol agendas, relic immunity (T-0116, T-0119, T-0126, T-0130, T-0176)

- T-0116, mechs and breakthroughs: all 11 cards `coded`, none `partial`. The fix round widened the Moll Terminus
  sustain deny to the space area and made a Letani Behemoth destroyed in the ground combat on its planet count for
  the 2 TG (user decision 2026-12-07, R67 67.12); `battle.close_combat` now keeps the ground combat's per-type
  losses in `invasion.combat_results`, which is what `invasion.destroyed_structures` reads for the INVASION/END ctx.
- T-0119, promissory notes: all 15 PAX notes in the new `core/hooks/promissory_pax.py`; `promissory_play.py` learned
  any-subject notes, a window override and place-on-receive, and `game_state.promissory_tokens` holds the counters.
  Official fix: Support for the Throne settles through `elimination._settle_notes` ->
  `promissory_pax.settle_eliminated` before the card moves, so the holder loses VP equal to the tokens it holds.
  Also fixed in that round: Gift of Prescience places its "0" token when received in the action phase, Promise of
  Protection's inverted condition (the Mentak must be another player), Creuss Iff adjacency across wormhole types,
  and Military Support popping up at the strategy declaration and at the secondary window.
- T-0126, Absol heavy agendas: new `core/hooks/agendas_pax_4.py` (nine names, twelve deck entries) plus the central
  points it needed - four new points and `production.finished` in `rules_hooks.py`, Anti-Intellectual Revolution's
  prerequisite multiplier in `technology.py`, Preservation of Historical Sites' exploration cost in `exploration.py`
  (paid inside `start_exploration`), the legendary PERMIT in `planet_stats.py`, Imperial's Mecatol VP block.
  Emergency Session's extra agendas are counted by `agenda_phase.agendas_this_phase`, which
  `api/web_agenda.totalAgendas` follows, and `skip_to_ready_planets` was added for the batch; Affirmation of Divine
  Right hands the strategy phase over with one internal note decision per giver instead of
  `agenda_tally.queue_notes` (no `AgendaPhaseState` exists there), and the Custodians VP is scored once per game
  (`custodians.py`). No batch card is `partial`.
- T-0130, Incentive Program: the top voter now chooses - score the revealed objective or draw - through an
  `INCENTIVE_CHOICE` offer whose ctx carries the one computed `draw_count`; an unknown answer is a 422 instead of a
  silent draw. A seat that cannot score still draws directly, and the offer has an API flow in `test_flows_agenda.py`
  plus Activity assertions for both answers.
- T-0176, Tyrant's Lament and Plenary Orbital: new central point `core/unit_immunity.py` (`is_immune`,
  `immune_to_action_card`, `immune_to_anomaly`, `ignores_owner_abilities`) behind `rules_hooks.POINT_UNIT_IMMUNITY`
  and `OWNER_UNIT_SOURCES`, with `without_owner_unit_sources` threaded through movement routes, retreat, battle
  rolls, Space Cannon and AFB; card hits are tracked per combat (`ActiveCombat.card_hits`) so an immune hull cannot
  absorb them. `assets/data/units/absol.json` sets `canBeDirectHit: false`; both relics are `coded` (R67 67.11a).
- Opus review of the shared core files on 2026-12-07 found no behaviour change for official games. Notes left
  unfixed: `production.skip_grant` imports `rules_hooks` locally a second time; `exploration.start_exploration` pays
  the PAX exploration cost before the "another player's exploration" ValueError, and returns early (skipping `_auto`)
  when every target is already queued; `elimination._support_held_by_another` compares the literal `"<color>_sftt"`
  instead of the SUPPORT constant; `planet_stats._law_legendary` asks the speaker's hooks.
- QA is per ticket - each `## Result` lists its own files, counts and skipped checks; the full suite,
  `ruff src tests` and `mypy src tests` belong to the end-of-block run.
- Follow-ups: T-0130 item 7 (a read-only `objectives.can_score` instead of a dry run on a clone), T-0116 item 9
  (an end-to-end Valkyrie "destroyed -> hit" ground combat), T-0176's Antimass-style target technology on a mixed
  fleet, `movement_paths._RIFT_SEARCH_CAP`. Next: T-0190, then T-0186, T-0187, T-0188 and T-0189.

## 2026-12-07, twelfth block: Relic units and plots (T-0186)

- Plots are faction abilities (user decision 2026-12-07), so `unit_immunity` gained the
  `OPPONENT_FACTION_ABILITY` kind: the Plenary Orbital refuses another player's and allows its owner's, the
  Tyrant's Lament refuses every player's - in Assail, Siphon and the Seethe capture permit, all
  through `firmament_pax._plot_immune`, no per-card if.
- Purging a relic-unit card removes the unit: `relics.link_unit` / `unit_of_relic` (variant-aware) hold
  the two pairs and `purge_relic` takes the hull off the board, so Neuraloop, Lightrail and The Silver
  Flame all get it; `relics.take_refused` and `relics.transfer` refuse to move a relic-unit card at
  all. Rules: `docs/rules/R67.md` 67.11b, `docs/rules/R59.md` 59.10.
- QA: non-engine suite 8792 passed / 112 skipped, `ruff` and `mypy` clean; independent DeepSeek
  review, 7 findings fixed. Next: T-0187, T-0188, T-0189.

## 2026-12-07, thirteenth block: Hylarim and Munitions Reserves redrawn (T-0136, accepted)

- J.N.S. Hylarim (Jol-Nar, tier B, 1.2 s, battle window, the owner's panel): the flagship sprite (owner colour,
  fleet angle) fades in; one die sits on its hull with its edge burning hot, the charge runs along the hull into
  the bow dish, and from the dish's focus on the hull ellipse (`HULL_REACH`, T-0169) one shaft leaves and splits
  into three parallel tines - the hit and its two extra hits. The first arrowhead read backwards when mirrored
  and was replaced.
- Munitions Reserves (Letnev, tier B, 1.2 s, battle window, the owner's panel): two trade-good coins drop in and
  press flat, each becomes a shell that slides heavily into a breech block (`e-io`, no overshoot); the block takes
  one 5 px recoil, a hot seal line draws along its face, the charge glows at each shell's base. No casings and no
  dice - the real dice re-roll on the stage.
- Files: `SignatureMarks.tsx` (`Hylarim()`, `Munitions()`; new `HYLARIM` and `MUNITIONS` layouts,
  `BATTLE_GLYPH_SCALE.munitions = 1.3`), the recipe comments and sounds in `signatureFx.ts`, new
  `battleRedraw.test.tsx` (one behaviour test per glyph, mirrored and not, plus one tone-rule test each). The
  R64 §64.5 rows and both `docs/ANIMATIONS_LORE.md` rows now read the new drawing, and both left the weak list.
- QA (in `frontend/`): `tsc` clean; `eslint` on SignatureMarks, KeyMoments and battle clean; `vitest` over
  shared/ui, game-shell and battle 950 tests passed (130 files). `src/domains/map`, `src/pages` and `src/styles`
  were outside the narrowed scope and untouched, so that part of the block was skipped; `npm run build` skipped.
- Stills in `frontend/test-results/T-0136/` (Hylarim 200/450/650/850 ms, Munitions 150/450/700/950 ms, both
  sides), shot on `/dev/fx` with a temporary Vite on :5391 against an isolated `scripts/e2e_server.py --port
  8191`; git-ignored, not committed, both servers stopped, :5173 and :8000 untouched.
- Open for the orchestrator: the Hylarim draws its own sprite over the owner's panel, where the real flagship
  also stands - the glyph has no layout coordinates for the real ship (Ambush and Raid do the same); the sounds
  were retimed and Munitions' `diceThrow` became `armorHit` for the breech clunk.
- Accepted by the user 2026-12-07. That closes the redraw list of T-0134, T-0135 and T-0136; the mech/flagship
  scope rule and the freeze on every other animation still stand.

## 2026-12-07, fourteenth block: relic aura readability (T-0193, accepted)

- Plenary Orbital: an Orbital-only aura override in `frontend/src/shared/ui/Unit/overlays/RelicLook.module.css`
  (gold peak 0.9 instead of 0.58, a faint near-black under-halo that frames the gold on bright planet art and
  vanishes on dark art); breath, tone and the Tyrant's aura unchanged.
- Tyrant's Lament: the battle hit flinch reaches only the hull sprite of a relic unit
  (`domains/battle/BattleVolley.tsx`), so the aura and owner ring no longer jolt or turn pale; ordinary ships
  keep the whole-sprite flinch.
- QA (`frontend/`): tsc clean, eslint clean, vitest 500 passed (52 files). Stills before/after in
  `frontend/test-results/T-0193/` (not committed). Accepted by the user 2026-12-07.
- Next: T-0194 (builder) plans the broadside bolt flight for the regrouped fire time.
## 2026-12-07, fifteenth block: PAX relic ruling fixes (T-0187)

- Prophet's Tears ACTION = two normal researches (card purged first, central `technology.skip_choices` and
  `plan_research`; the form offers only legal pairs, either order); a forced research by a player whose research
  is normally replaced fires no "after research" (`F_nekro.md:40`).
- Crown of Thalnos dice count ships only (`capacity.ship_capacity` shares `_ship_capacity_total` with
  `capacity_report`); The Quantumcore moves and destroys structures incl. its own Plenary Orbital (DEPLOY list);
  Luxarch is placed out of play (`PlayerState.placed_relics`, `placedRelics` in web-data, feed "placed" /
  "purged"); losing a relic that lowers the secret limit opens a mandatory discard of one unscored secret
  (generic `SECRET_LIMIT_TRIM`, never on an unrelated relic). R59 59.2/59.5/59.9/59.10.
- QA: non-engine suite 8818 passed / 112 skipped; ruff + mypy `src tests` clean; frontend tsc, eslint,
  ActivityPanel vitest 64 passed. Independent DeepSeek review: 8 findings + 4 leftovers fixed, re-verified.
- Follow-up (phase 5): a board marker for a placed relic.
## 2026-12-07, sixteenth block: PAX rulings in the Rules browser (T-0188)

- `src/core/rules_content.py` overlays `docs/rules_pax/` on the official topic when the content set is PAX
  (`?content_set=` on the rules routes, `config.RULES_PAX_DIR`): a PAX section replaces the official one and
  gets the PAX mark; a carry-over-only section stays official and unmarked; a mixed section shows the official
  body first, then the PAX points. Class tags, `src:`, `[C?]` points, open questions, `Serves:`,
  `Official rulings dropped:`, `Reasoning:` and ticket ids never reach players. PAX slugs come only from the
  corpus list (README/traversal 404).
- Frontend Rules screen: in a game it loads the game document (content set + variant data), in the menu a PAX chip
  like the Components library; navigation keeps the game id; `PaxHeadingMark` reuses the PAX card mark; an
  attribution line marks our own PAX 1.0 rulings.
- QA: rules_content + rules_api + actor_guard 366 passed, guard set green, ruff + mypy clean; frontend tsc,
  eslint, vitest `src/domains/rules` 21 passed, `npm run build` built. Two DeepSeek reviews, all findings
  fixed. Backend restart needed (new route param + DTO field).
## 2026-12-07, seventeenth block: Tyrant broadside flight timing (T-0194)

- `frontend/src/domains/battle/BattleVolley.tsx`: the broadside's regrouped bolts are re-aimed for their new fire
  time (`retimeBroadside` over `FlightDirector.locate`), so bolt, flinch and sound line up; non-Tyrant volleys
  and the T-0193 hull flinch unchanged.
- QA: tsc, eslint clean; vitest `src/domains/battle` 411 passed (re-run by the orchestrator); the new test fails
  without the fix.
## 2026-12-07, eighteenth block: PAX fuzzer fixes (T-0190)

- Economic Equality "For" returns commodities above the pinned value through `economy.cap_commodities`
  (`R_commodities/rules-reference/2`, `C_relics/dynamis-core/1`; R51 51.7).
- Bot AFB generator: nobody fires while any seat with an AFB extra-dice source has not picked; both fire once all
  picked (official games could reach it too: Argent commander, Strike Wing Ambuscade).
- Checks and Balances "Against": kept public and secret VP get a bookkeeping row `agendas:checks`
  (`objectives.record_point_source`, no VP change); plot-only scorers excluded. `objectives.objective_worth` is
  now the one "points or 1" rule (five copies removed); the points panel no longer credits a plot-only scorer.
- QA: non-engine suite 8818 passed / 112 skipped; engine legal windows, fuzz games, scoring 39 passed; ruff and
  mypy clean; fuzz corpus 10 games, 0 failed (PAX seeds 9, 16, 39, 42 added). Seeds 11 and 14 stall on Covert
  Legislation and move to T-0191.
## 2026-12-07, nineteenth block: PAX lore audit and PAX-only lore map (T-0082)

- `frontend/src/entities/lore/paxLore.ts` (generated by `scripts/gen_lore_template.py --pax --write`): PAX-only
  lore slots keyed by the id the game shows; `lookupLore.ts` reads it first in a PAX game only, official games
  never read it. `docs/PAX_LORE_AUDIT.md`: 261 PAX entries, 1 with no lore at all (Quantumcore), 17 empty slots
  waiting for T-0083 texts.
- QA: generator tests 6 passed; tsc, eslint clean; vitest full run 2168 passed.
- Follow-up: `cardLore.ts` carries 50 stale Absol agenda aliases (T-0075 drift); the default generator mode would
  drop them - needs its own ticket.
## 2026-12-07, twentieth block: PAX lore texts (T-0083)

- 17 PAX-only lore texts written into `frontend/src/entities/lore/paxLore.ts` (Emergency Session x4, Discretionary
  Spending, Hyperlane Development Program, Pax Magnifica, Historical Sites, Term Limits, Affirmation, Quantumcore,
  Plenary Orbital, Tyrant's Lament, Luxarch Treatise, The Syncretone...), each checked with the humanizer skill
  (Lore Mode); `docs/PAX_LORE_AUDIT.md` regenerated (no PAX card without lore).
- Three tests that encoded the empty-slot state now test the rule (lore fallback, slot presence, PAX-only rules
  topics derived from the corpus).
- QA: vitest lore 24 passed, tsc clean; pytest generator + rules content/API + tickets 50 passed; ruff, mypy clean.
## 2026-12-07, twenty-first block: Components library comparison and PAX marks (no ticket, user requests)

- The open component detail (agent, mech, tech, ability) stays open across the PAX 1.0 toggle and re-renders with the
  other content set; a component missing in that set shows "Not in this content set." (`ComponentsLibrary.tsx`,
  `FactionSummary.tsx`, optional controlled props on `Ability`/`Tech`/`LeaderChip`; game behaviour unchanged).
- PAX-changed technologies and unit upgrades carry the PAX mark in the Technologies section (`GeneralTechCatalog`).
- QA: tsc, eslint clean; vitest 743 passed; `npm run build` built; screenshots in
  `frontend/test-results/components-header/`.
## 2026-12-07, twenty-second block: Rules browser PAX grouping and one seal (T-0195)

- PAX-only topics take the group of their prefix with a readable title (no separate PAX tab); the menu PAX chip is
  gone (the browser follows `paxDefault` outside a game, the game's content set inside one); every PAX heading and
  index entry shows the gold seal (`PaxSeal` in `shared/ui/PaxCardMark.tsx`) whether or not variant data is loaded.
- `C_leaders.md` BOM handled (`utf-8-sig`).
- QA: pytest rules 50 passed; ruff, mypy, tsc, eslint clean; vitest rules 24 + PaxCardMark 6 passed; screenshots in
  `frontend/test-results/T-0195/`.
## 2026-12-07, twenty-third block: PAX Covert Legislation (T-0191)

- `assets/config/pax.json` `inherit_official.agendas = ["absol_covert"]`: the PAX card keeps the official hidden
  draw; the Emergency Session clause is the delta (`hooks/agendas_pax_4.py`): a hidden Emergency Session is placed
  (discarded under Executive Order) and the speaker draws again, hidden, in a loop; every hidden draw keeps the side
  the Covert card came from (official Keleres bottom-draw fix, `pok.json` note; replacements per our [C] point).
- Emergency Sessions skipped by Pax Magnifica "Against" stay in the common play area for the next agenda phase
  (absol-faq); `active_effects.amend` changes an effect's scope; `totalAgendas` is 1 under Executive Order.
- QA: non-engine suite 8836 passed / 112 skipped; fuzz games 14 passed; PAX replays mixed 11/33/35 and combat 14 OK
  (11 and 14 added to the corpus); DeepSeek review, LOW findings fixed. Follow-up: `card_draw._forget_drawn_agenda`
  clears `agenda_peek` on a bottom draw.
## 2026-12-07, twenty-fourth block: PAX cards keep only their own timing window (T-0210)

- 17 PAX leaders in `assets/data/leaders/black_spectrum.json` carried the official `abilityWindow`; the PAX
  window (first clause of `abilityText`) moved into the field verbatim (14) or the field was cleared where the card
  has no single window (Claire Gibson, 2RAM, Elder Qanoj). I48S is now offered after a BOMBARDMENT roll destroys
  ground forces; Ggrocuto Rinn is a standing "at any time" use; Mathis Mathinus a triggered offer.
- `tests/test_pax_windows_guard.py` pins it for leaders and action cards; I48S API flow; leader popover vitest.
- QA: non-engine suite 8866 passed / 112 skipped; `src.audit` OK; tsc, vitest player 47 passed; anti-vacuity runs
  recorded in the ticket.## 2026-12-08, night block 1: PAX promissory note fixes (T-0203)

- Spy Net counts copies, not names: each copy has its own option id (<card>#<n>), so two identical action cards
  can both be shown. Support for the Throne's extra token needs another player's token; Trade Convoys accepts a
  0 reduction; the Gift of Prescience "0" token moves at every timing without repeating the feed note.
- Promise of Protection offers only ship types the holder can place; when the pool is short the holder may take
  one from the board (shared oard_reinforcements.source_options) or decline (component limits: abilities cannot
  force a swap). The feed records the system the ship left. Military Support needed no change (infantry are
  unlimited).
- QA: ticket set 62 passed; ruff, mypy clean; independent review, 8 findings fixed; anti-vacuity recorded.

## 2026-12-08, night block 2: Firmament plots and Myru Vos follow the rulings (T-0200)

- Seethe captures every unit except the Obsidian's own; captured ground forces return to a planet the Obsidian
  controls or to a space area with spare capacity, one choice per unit type. Extract skips unit upgrades; Sowing
  reads secrets scored through plots.
- Myru Vos protects the ship types that moved, per type; Space Cannon targets, required hits, loss assignment and
  the panel's targets all honour it, for every shooter.
- Malevolency always reveals and reports the real number of fleet-pool tokens removed (0 when the pool is empty).
- QA: targeted set 273 passed; ruff, mypy clean; independent review, 11 findings fixed; anti-vacuity recorded.
  Open for the user: Seethe taking all of a puppet's ground forces can hand control to a coexisting Obsidian.

## 2026-12-08, night block 3: Absol exhausted strategy cards and abstain outcomes (T-0189)

- A strategy card in the common play area can be exhausted by an agenda (PAX 8.23): its trade goods go to the
  supply, a player who picks it carries the exhausted marker and cannot play it this round, undo returns the
  marker, an exhausted unchosen card gains no trade good (84.2b), and status step 6 readies it (81.6a). Moving to
  the next round no longer readies it early (Political Stability path).
- When nobody voted the resolved outcome, the speaker counts as its top voter (8.14c / 8.18b, Absol FAQ).
- The feed shows "strategy card exhausted / readied"; web-data reports exhausted separately from played.
- QA: targeted set 276 passed; ruff, mypy, tsc clean; ActivityPanel vitest 66 passed; independent review, 9
  findings fixed; anti-vacuity recorded.

## 2026-12-08, night block 4: Prototype War Sun II, X-89 Bacterial Weapon, Dimensional Splicer (T-0205)

- Prototype War Sun II: a war sun destroyed by an assigned hit (not one that used SUSTAIN DAMAGE, not one destroyed
  by another effect) opens the supernova offer; the effect lasts for the tactical action, or for the combat when a
  component action started it (marked as an assumption, question for the user).
- X-89 Bacterial Weapon (PAX): in ground combat Assign Hits the owner may exhaust it to save half, rounded up, of the
  ground forces that would really be destroyed (after SUSTAIN DAMAGE). Bombardment, Space Cannon and other
  destruction paths are not offered yet, so the card stays partial.
- Dimensional Splicer needed no change; a test pins two hits on two ship types.
- QA: targeted set 238 passed; ruff, mypy clean; independent review, 9 findings fixed; anti-vacuity recorded.

## 2026-12-08, night block 5: PAX plots Assail and Enervate fully coded (T-0201)

- Assail: at the start of the Obsidian's turn they may copy the text ability of a puppet's current flagship until
  the end of that turn (only flagships with a printed ability are offered); the feed shows one clean line.
- Enervate: every puppet with a ready strategy card performs its primary in turn, each one starting when the
  previous card's secondary window closes (ordering marked as an assumption, question for the user).
- PAX_COVERAGE: 11 partial / 220 coded.
- QA: targeted set 201 passed; ruff, mypy clean; independent review, 7 findings fixed; anti-vacuity recorded.

## 2026-12-08, night block 6: PAX agenda history and Imperial window tell the truth (T-0211)

- An Emergency Session is its own readable row in the agenda history ("Grants one extra agenda this phase")
  instead of a blank outcome.
- The Imperial window no longer promises the Mecatol Rex point when a law blocks it; it says so and shows the
  secret-objective draw (and the over-limit return picker) instead. Plain UI; the look comes later.
- QA: tsc clean; vitest agenda + strategy 79 passed; anti-vacuity recorded.

## 2026-12-08, night block 7: PAX holdings in the player panel (T-0212)

- The player panel shows relics placed next to the board (Luxarch Treatise) with the usual relic chip, and the
  Support for the Throne control tokens on that player's notes (whose token, how many) with the usual note chip.
  Nothing renders in an official game. No map marker: the engine ties a placed relic to no system (decision).
- QA: vitest player 49 passed; eslint clean; anti-vacuity recorded.

## 2026-12-08, night block 8: PAX agenda ruling fixes (T-0197)

- Imperial: when a law (Affirmation of Divine Right "Against") blocks the Mecatol Rex point, the primary still draws
  a secret objective (Absol FAQ).
- Research Grant Allocation is a normal research at no cost: prerequisites and skips apply, paid skips are not
  offered, faction technologies excluded. Declining it stays possible (assumption, question for the user).
- Mutiny counts only players who voted or could have voted; one shared base-vote model (ote_sources,
  otes_cast, max_votes) now serves cast_vote and Mutiny.
- Arms Reduction "Against": the research is a real "may" offering only legal unit upgrades; the ship placement
  follows even without research ([U]).
- QA: agenda/strategy/Absol flows 328 passed (one failure belongs to the in-flight relic ticket); ruff, mypy clean;
  independent review, 5 findings fixed; anti-vacuity recorded.

## 2026-12-08, night block 9: Military Support from the strategy window (T-0214)

- When the Sol player resolves a strategy card's secondary and a player at the screen holds a playable Military
  Support, the strategy window shows a row "can play Military Support here" with a button that opens the usual
  note form (planet picked on the map). The Hyperlane consent prompt moves to a follow-up ticket (it needs the
  offer to carry its source and systems).
- QA: tsc, eslint clean; vitest strategy + offers 79 passed; anti-vacuity recorded.

## 2026-12-08, night block 10: Prototype War Sun II supernova on the map (T-0213)

- When a PAX Prototype War Sun II turns a flagship system into a supernova, the system plays a 2.8 s signature: a
  small white-hot core, its containment ring breaking into four drifting arcs, two tapered heat plumes and ash, all
  under the units. Then the tile keeps a static ember glow with darkened edges until the action ends; the anomaly
  corner brackets stay. Triggered by the public supernova feed fact; waits for the battle window to close.
  Clearly different from the Muaat hero Nova Seed.
- QA: vitest map + KeyMoments 452 passed (pws2Supernova 14 cases); eslint clean; tsc clean; stills in
  rontend/test-results/T-0213/ for the user's morning review.

## 2026-12-08, night block 11: Shard of the Throne copies in the Components library (T-0208)

- The PAX variant payload keeps repeated deck slots, so the Components library shows the three Shard of the Throne
  copies as x3 (same path as action-card copies). The decks built for a game are unchanged; official games send
  no decks.
- QA: variants + content set + web-data green; vitest cards/entities green; anti-vacuity recorded.

## 2026-12-08, night block 12: PAX rows get the game's finish (T-0217)

- Player panel: a "PAX holdings" block under the cards in play, with the PAX seal, placed relics as relic chips and
  Support for the Throne tokens as the note chip plus each holder's tag and count.
- Agenda history: vetoed, discarded and Emergency Session rows share one quieter style; Emergency Session carries the
  PAX seal. Imperial: the blocked Mecatol point is a calm notice with a gavel, the secret-objective draw emphasised.
  Military Support row: note chip and a footer-sized button. No animation.
- QA: tsc, eslint clean; vitest player/agenda/strategy 133 passed; stills in rontend/test-results/T-0217/.

## 2026-12-08, night block 13: PAX action cards, relics, Graviton and Integrated Economy (T-0204, T-0199, T-0206; T-0198 in review)

One commit for four tickets that share files (activity, literal guard, coverage report, Absol flows).
- T-0204 action cards: Tactical Bombardment's hits are assigned by the card's player and are binding, Assail's +1
  per target owner, recorded dice carry the modifier; Confusing Legal Text's optional role (proponent / dissenter =
  most votes for another outcome); Hack Election after an outcome change; Ghost Squad from several planets; PAX
  Salvage with nothing to capture; PAX Direct Hit on a ground force that sustained against Space Cannon Defense
  (base-game Direct Hit unchanged). Feed facts ole_declared, planet_exhausted.
- T-0199 relics: Maw of Worlds can pay for a technology exhaust (offered after the card pays); Lightrail Ordnance
  purges itself at any time through POST /relic/use. One COMPONENT_EXHAUSTED emission per technology.
- T-0206 technologies: PAX Graviton Laser System gives PDS the planetary-shield sustain; Integrated Economy places
  floor(structures/2) produced units in adjacent systems with the player's units, home-system production only,
  never a ship into a blockade (ProduceRequest.adjacent, integratedEconomy in the production view).
- T-0198 agendas (independent review running): Minister of Antiquities (relic instead of a public objective),
  Minister of Policy (status step 3 pauses for the deal), Search Warrant (token holder takes the returned secrets),
  Shared Research (frontier-token exception; movement passes the system to the anomaly permit).
- QA: non-engine suite 9013 passed / 112 skipped; ruff clean; mypy one pre-existing test typing error
  (	ests/test_activity.py:1482, fix queued). Independent reviews for T-0199/T-0204/T-0206 with all findings fixed;
  anti-vacuity in every ticket.

## 2026-12-08, night block 14: PAX production window - Integrated Economy and Trade Convoys (T-0215)

- Producing in the home system with Integrated Economy, the production window shows how many units may go to
  adjacent systems; the player marks a produced unit, picks the destination system on the map (and the planet for a
  ground force) and the order is sent with the production. A Trade Convoys holder gets a row in the production
  window that opens the usual note form. Plain UI; the look comes later. Follow-up ticket T-0216 (Hyperlane consent
  context) written.
- QA: tsc clean; vitest production 30 passed; anti-vacuity recorded.

## 2026-12-08, night block 15: production window look for Integrated Economy and Trade Convoys (T-0218)

- Integrated Economy section with the PAX seal and an "N of M, K left" allowance; each unit sent out is a row with
  its chip, count, destination ("System - space" or the planet) and -/+/x; a unit waiting for a map click says so and
  can be cancelled. Trade Convoys row matches the Military Support row. A marked row settles in once (0.45 s,
  reduced motion off); nothing pulses.
- QA: tsc, eslint clean; vitest production 34 passed; stills in rontend/test-results/T-0218/.

## 2026-12-08, night block 16: unit and hero animation test gaps closed (T-0219)

- Behavioural vitest for the Naaz-Rokha and Naalu hero board animations (targets, marks, timing) and for the
  Crimson destroyer's motion; each fails when its recipe is removed. The animation register now lists all 33 heroes
  and shows no open in-scope redraws (T-0134..T-0136, T-0160 done); frozen and excluded rows untouched.
- QA: tsc, eslint clean; vitest KeyMoments + battle 653 passed; anti-vacuity recorded.

## 2026-12-08, night block 17: PAX Demilitarized Zone and Diversify Research (T-0207)

- PAX DMZ: ground forces on the planet always have the space area as a destination; structures return to
  reinforcements. No unit can be produced or placed on a DMZ planet (official PoK text, so official games too),
  including PAX Integrated Economy's adjacent placement.
- Diversify Research: the objective payment window asks for planets clicked on the map, showing their traits and
  specialties, with Auto. ariants.OFFICIAL / PAX are Final[Literal], which clears the last mypy src tests
  error. Follow-up noted: one central "cannot be placed" predicate instead of DMZ checks in five places.
- QA: targeted set 201 passed; ruff, mypy clean; vitest StatusPhasePanel 5 passed; independent review, findings
  fixed; anti-vacuity recorded.

## 2026-12-08, night block 18: PAX agendas review fixes (T-0198)

- Independent review of the committed T-0198 work found two stalls; both fixed: a repeated "finish scoring" during
  the Minister of Policy pause is now a clean 422, and the deal is one form of distinct pairs that bots can answer
  (4-player engine test reaches REDISTRIBUTE).
- Minister of Antiquities is also offered in the Incentive Program window (relic instead of scoring, cards still
  drawn; Absol FAQ). Search Warrant asks every control-token holder in initiative order from the speaker
  (assumption). A gravity rift with a frontier token under Shared Research reports its roll. Short-deck deal
  fallback marked as an assumption and noted in the feed. API flows for Search Warrant and Shared Research;
  R41 / R62 describe the pause and the relic permit.
- QA: agenda/status/movement/Absol flows + engine legal windows 246 passed; ruff, mypy clean; anti-vacuity recorded.

## 2026-12-08, night block 19: Hyperlane Development Program consent shows its systems (T-0216)

- The consent offer carries its source (the law) and the systems it concerns (the player's ships in empty
  non-anomaly systems); the prompt names Hyperlane Development Program, lists the systems and highlights them on the
  map while it is open. OfferView.systems is optional.
- QA: agendas_4 + offers + visibility serial green; vitest offers 73 passed; anti-vacuity recorded. Found and fixed
  a registry leaking from the new API test. Follow-up: 	ests/test_offers.py infantry II tests rely on another
  module binding the official registry and fail under per-test xdist distribution (pre-existing at HEAD).

## 2026-12-08, night block 20: Hyperlane consent look (T-0220)

- The consent prompt shows the law with the PAX seal, one plain line of what is allowed, a chip per system, and a
  muted line that the route opens only when every other player with ships there allows it. The map outline of
  those systems is static (a new still map-pick option: one 0.9 s fade-in, no pulse, no pointer); other map picks
  unchanged. Follow-up: the map keyboard layer and "Focus map targets" still treat the outline as pickable.
- QA: tsc clean; vitest offers/map/strategy/state 316 passed; stills in rontend/test-results/T-0220/.

## 2026-12-08, night block 21: PAX leader ruling fixes and the PAX rulings coverage guard (T-0202, T-0209)

- Ggrocuto Rinn readies any player's exhausted planet and removes ground forces from that planet's system or an
  adjacent one, space areas included. Claire Gibson lets infantry ride in a system with the player's own command
  token (normal capacity), also in the route preview; her landing clause stays partial (needs a move-API field).
  PAX Dannel of the Tenth keeps the Space Cannon Defense step, carried to every queued system (official Dannel still
  skips it; space_cannon_defense is now a required keyword). Sh'val's hit goes to the defender's ground forces on
  all their planets in the system, assigned per planet through attle.plan_losses (Non-Euclidean Shielding
  honoured); who counts as the defender with two other players there is an assumption (question for the user).
- New guard 	ests/test_pax_ruling_coverage.py + 	ests/pax_rulings_status.json: every in-force point of
  docs/rules_pax/*.md (1109) has a status; tests cite points with @pax_ruling("<file>/<heading>/<n>").
  Point ids are positional, so inserting a point reddens the guard until statuses are moved.
- QA: leaders/movement/invasion/flows/guards 205 passed; ruff, mypy clean; independent review, 13 findings fixed;
  anti-vacuity in both tickets.

## 2026-12-08, morning block 22: last text-only PAX agendas (T-0196)

- Unconventional Measures, Wormhole Reconstruction and Wormhole Research now resolve their PAX text: draws and
  command tokens, the alpha/beta swap during movement with the holder's commodity, the capped free research and the
  Against losses. No PAX card is text-only any more.
- Wormhole Research's prerequisite cap is enforced on the answer, through the one research gate
  (`research_offer.resolve(allowed=...)`); the official namesake uses the same gate. An illegal system answer for
  Wormhole Reconstruction is refused. The swap does not cross a Nexus Sovereignty block.
- User decision 2026-12-08: with Enforced Travel Ban in play the PAX swap gains nothing ([U] in C_agendas).
- QA: ticket suites + legal windows + ruling guards 345 passed; ruff, mypy clean; two independent reviews, fixes
  in one round; anti-vacuity recorded. Follow-ups: the map's WormholeBlockedLayer still shows the ban lifted,
  `movement_paths.py:226` asks the blocked point without a context.

## 2026-12-08, morning block 23: Research Grant Reallocation with Inheritance Systems (T-0221)

- User decision 2026-12-08: the player elected by the PAX Research Grant Reallocation may skip prerequisites with
  Inheritance Systems, paying its own price (exhaust + 2 resources); the research itself stays free. A technology
  no affordable skip reaches stays locked. `[U]` point in C_agendas, R51 §51.7 rewritten.
- QA: agenda/flow/activity/guard tests 178 passed; ruff, mypy clean; anti-vacuity recorded.
## 2026-12-08, morning block 24: Integrated Economy from a dock treated as home (T-0225)

- User decision 2026-12-08: production by a PAX space dock treated as home (Space Dock II, Floating Factory II,
  Dimensional Tear II, Helios V2) counts as production in the home system for Integrated Economy, for the fresh
  placement into adjacent systems and for the ACTION's command token. One condition,
  `production.production_in_home_system`. The adjacent allowance now counts the whole production use, so two
  produce calls cannot exceed it (night audit finding).
- The Discordant Stars docks in the Black Spectrum data (Trade Port II, Mycelium Ring II) are another mod's and
  stay out of PAX (checked: never admitted by `pax.json`).
- QA: production/tech/flow/ruling tests 242 passed; ruff, mypy clean; anti-vacuity recorded. Follow-up: the
  production window keeps listing adjacent destinations after the allowance is used (the engine refuses them).
## 2026-12-08, morning block 25: bots answer the exact-hits forms (T-0227)

- All-bot games no longer stall on Sh'val, Harbinger, PAX Impulse Core and Tactical Bombardment hit assignment.
  The forms carry their constraint as metadata (`offer_inputs.hit_number`: total, unit bank, sustain weight;
  `capGroups`/`capLimits` for a per-owner cap), and the bot's `param_variants` builds one legal answer from
  it. No rules change; human windows unchanged.
- QA: legal windows + flows 109 passed; ruff, `mypy src tests` clean; anti-vacuity recorded.
## 2026-12-08, morning block 26: Seethe follows the official structure rule (T-0223)

- User decision 2026-12-08 (official rule): after Seethe captures a puppet's ground forces, the puppet keeps the
  planet and its structures when no Obsidian unit is there; with an Obsidian unit there the exposed PDS / space
  dock is destroyed and the puppet still keeps control (R_pds, R_space_dock, R_coexistence). No code change; two
  tests pin it.
- QA: capture + ruling guard 49 passed; ruff, mypy clean; anti-vacuity recorded.
## 2026-12-08, morning block 27: the Crown of Thalnos roll no longer fires from a random ship (T-0229)

- A roll entry with no unit behind it (the PAX relic The Crown of Thalnos) keeps its dice and its label in the
  roll table but plans no bolt, so no ship of that side fires for the relic. Generic rule in the battle planner,
  bombardment exempt. The relic's own look follows in T-0230 (designer).
- QA: battle vitest 416 passed; tsc, eslint clean; anti-vacuity recorded.
## 2026-12-08, morning block 28: frontend follow-ups of the PAX night (T-0228)

- PAX map: Wormhole Reconstruction no longer draws the "Enforced Travel Ban lifted" half marker (the ban stays in
  PAX, user decision 2026-12-08); the official game keeps it.
- Production window: Integrated Economy offers no more adjacent lines once the allowance is used in the window.
  Open: a second produce call in the same use restarts the window's count (the view has no placed count; the
  engine refuses with 422) - follow-up.
- Activity feed: Confusing Legal Text reads "treated as the player who cast the most votes for <outcome>".
- Leader data: `abilityWindow` may be `null` (three PAX commanders); a still map outline (Hyperlane consent)
  is no pick target for the keyboard layer or "Focus map targets".
- QA: tsc clean; eslint clean; vitest on the touched domains 967 passed; anti-vacuity recorded.

## 2026-12-08, morning block 29: the Crown of Thalnos roll looks like a relic (T-0230)

- The relic's roll line in the battle window carries the gold seal and gold dice rims (relic colour of T-0193);
  no new animation, the 3D dice stay untinted. Stills in `frontend/test-results/T-0230/`.
- QA: battle vitest 417 passed; tsc, eslint clean.
## 2026-12-08, morning block 30: PAX Confusing Legal Text gets its new text (T-0222)

- User decision 2026-12-08, new card text: "You may choose to be treated as the player who cast the most votes for
  that outcome, if able. The player who previously had the most votes is treated as having the most votes after
  you. If you are the elected player, you may also choose 1 player to become the elected player instead."
- One role instead of proponent/dissenter: the card's player becomes the top voter of the resolved outcome for the
  rest of that agenda (riders and later reads included), the previous top voter is second; ties keep the
  speaker's choice; with no votes for the outcome the declared player beats the speaker fallback (PAX only). The
  card is offered only when it changes something. Official agendas unchanged.
- QA: agenda, rulings, PAX agenda, flow and guard tests 1936 passed; ruff, mypy clean; independent review, one
  blocker (zero-vote outcome) fixed in one round; anti-vacuity recorded.
## 2026-12-08, morning block 31: Integrated Economy window counts earlier produce calls (T-0231)

- The production view sends `integratedEconomy.placed` (units already sent next door in this production use,
  `production.adjacent_placed`); the window and its marks start from `allowance - placed`, so a second
  order never offers a refused line. New response field: restart the server.
- QA: production/tech tests 83 passed; ruff, mypy, tsc, eslint clean; production vitest 37 passed;
  anti-vacuity recorded.
## 2026-12-08, morning block 32: Claire Gibson lands infantry along the route (T-0224)

- User decision 2026-12-08: right after a Sol tactical move, the PAX commander Claire Gibson offers to land the
  infantry carried by the moved ships on the Sol player's own planets in any system of the route (intermediate
  systems included), picked on the map; declining leaves them in space. Only infantry this move carried counts.
  The landing clause is no longer partial.
- Hook coverage report regenerated (`src.audit.hook_coverage --write`).
- QA: flows, activity, legal windows, guards 261 passed; ruff, mypy clean; offers vitest 80 passed; independent
  review (no blocker), fixes in one round; anti-vacuity recorded. Follow-up: the bot lands only one infantry of
  several (one-input variants).
## 2026-12-08, morning block 33: timing windows inside card text, and the session's final QA (T-0232)

- Every timing window inside a card's rules text is shown in that renderer's own header style (board gold,
  dossier/library section colour, promissory note, Key Moments); a window is never printed twice (Trrakan Aun
  Zulok). A prose timing at the start of a paragraph ("At the start of a space combat,") is highlighted only when
  the card prints no header window (2RAM, Claire Gibson, notes, unit abilities); official single-window cards look
  as before. One shared splitter, `frontend/src/shared/rulesText`.
- Review on the Subq model (trial): 3 should-fix, 5 nits, fixed in one round.
- Final QA of the session: backend non-engine 9081 passed, engine windows + fuzz 48 passed, ruff, mypy src tests
  clean, fuzz corpus 12 games 0 failed, src.audit OK; frontend tsc, eslint clean, vitest 2310 passed (336 files),
  `npm run build` OK.

## 2026-12-08, block 34: trailer for the PAX beta, capture harness and the Darktalon shadow bug (T-0247)

- `docs/trailer/SCENARIUSZ.md` holds the trailer: shot list, the on-screen texts (Polish, user-owned), and a music
  map for Two Steps From Hell "Victory" cut from 2:40 to 3:13, about 4:46 in total. `docs/trailer/NAGRYWANIE.md`
  says how to record.
- T-0247: `frontend/trailer/` renders the animation shots of the shot list from the dev pages, frame by frame
  (`npm run trailer:capture`, `SHOT=NN`), reloading the page per frame with a seeded `Math.random` so effects do
  not flicker. Output is 1920x1080 30 fps H.264 in `trailer-out/` (git-ignored). `&clean=1` on `/dev/fx` and
  `/dev/units` hides the dev UI and the battle HUD.
- Bug found by the user while recording: the Letnev hero Void Transference (Darktalon Treilla) drew black
  rectangles over the map. The board-wide drifting ship shadows passed the colour name ("blue") instead of its
  alias, so the unit fell back to the placeholder image, blackened by `brightness(0)` and scaled 6x. The new
  exported `BoardShadows` in `HeroBoardFxLayer.tsx` resolves colours through `getColorAlias`; the test in
  `redrawnHeroMarks.test.tsx` fails without the fix.
- New tickets: T-0248 (online beta on Cloudflare Tunnel with Supabase accounts, approved by the host, planning)
  and T-0250 (live-game trailer shots, in progress).
- QA: `tsc` on the app and the node config with 0 errors, eslint clean, vitest `src/pages` 70 passed, vitest map
  layers 149 passed, `tests/test_tickets.py` green.
## 2026-12-08, block 35: PAX content audit - decisions, rulings and fixes (T-0226, T-0233-T-0246, T-0249)

- User decisions for the whole audit: `docs/rules_pax/audit_2026-12-08/DECISIONS.md`. Every changed ruling is
  marked `[U]` in `docs/rules_pax` and cross-checked in `docs/rules/R<NN>.md`.
- T-0233: Rickar Rickani's location and flagship clauses stack (+4); several location conditions still give one +2.
- T-0234: the Magen owner assigns each PLANETARY SHIELD hit by type and damage state (`BattleHitTargetView.perType`);
  Prototype War Sun II's supernova lasts the turn; Darktalon Treilla is purged at ROUND.END and cannot be used
  twice (a declared purge hook, shared `leaders.in_play_key`); Reaping facedown test; Valkyrie wording.
- T-0235: Trrakan Aun Zulok's remote AFB / BOMBARDMENT through a new `unit_ability.remote` PERMIT point; the
  activity line names the remote source system. Local bombardment stays mandatory, remote is optional.
- T-0236: a promissory note with no legal target cannot be played (Political Favor needs a space dock);
  Construction Rider gives no PRODUCTION under PAX; Bribery and Ragh's Call pinned by tests.
- T-0237: agenda decisions - Colonial Redistribution asks one planet per removed group, the speaker breaks ties
  for the "most planets" laws, Ceasefire is banned only in transactions, Preservation's paid exploration is optional.
- T-0226 / T-0238 / T-0239 / T-0240: X-89 asks one point, `core/destruction.py` (`UNITS_WOULD_BE_DESTROYED`), on
  every destruction of ground forces - combat, bombardment, Space Cannon Defense, action cards, relics, agendas
  and faction abilities - with one `PendingDestruction` pause and a continuation registry. Declared gap:
  `unit_ops.destroy_intruders` (Sundered) is a state-based arrival rule and stays unrouted.
- T-0241: Silver Flame and Metali Void Armaments PAX texts; a purged relic withdraws its pending offers
  (`triggers.withdraw_component_offers`, called from `relics.purge_relic`).
- T-0242: Metali Void Shielding PAX cancels one ship destruction on the same point (`ships=True`, one survivor);
  the official SUSTAIN DAMAGE grant stays. Same Sundered gap.
- T-0243 / T-0245: Shard of the Throne shows 3 tiles with per-copy lore; the game numbers each physical relic copy
  (`PlayerState.relic_copies`, `DecksState.relic_copy_queue`), activity facts carry the copy number, save
  migration v2 (`number_relic_copies`).
- T-0244: The Triad is a pseudo-planet in totals, lists and payment; the web data now splits available from total
  economy for real planets too (`pseudoPlanets`, `tot*`).
- T-0246: The Forgotten, the 30th PAX relic, with the user text - cost reduction 4, given after the production
  window to the other player with the fewest VP.
- T-0249: no mod names in the PAX UI (badges read "PAX", Political Secret keeps its name); PAX leader portraits.
- Restart the server before manual testing: new state fields (relic copies, pending destruction) and web data
  (`pseudoPlanets`, `relicCopies`).
- QA (full, once at the end): backend non-engine 9281 passed / 112 skipped; `tests/engine/test_legal_windows.py` +
  `test_fuzz_games.py` 58 passed; `ruff check src tests` and `mypy src tests` clean; `src.audit` OK; card-text sync OK;
  frontend `tsc`, `eslint src`, `vitest` 2343 passed, `npm run build` OK. Every ticket reviewed by `reviewer` (Subq).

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
