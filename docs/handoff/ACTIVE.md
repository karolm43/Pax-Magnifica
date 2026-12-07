# Two blocks open (updated 2026-12-07, evening 2)

Two orchestrator sessions run at the same time on this tree. **Session A (animations) owns `frontend/`**;
**session B (PAX) owns `src/`, `tests/`, `assets/` and PAX tickets.** Neither touches the other's files; each
stages only its own files by explicit path (never `git add .`), and runs `git status` before every commit.
Shared files: `docs/PROGRESS.md` (append only, re-read right before writing) and this file (edit only your own
section).

## A. Faction animations - units and heroes only (session A closed 2026-12-07; next animation session starts here)

**Start a NEW session from this section.** Session A used ~70 % of the Claude limit; a fresh limit allows
several designers at once.

Committed 2026-12-07, all accepted by the user: `72931cc6` (T-0174 war sun death, T-0175 flagship death),
`b476ca44` (T-0172 Ipswitch weld, no hero-scene replay; `SLEEPER_TAKEN` marker + guard), `bace4e7e` (T-0134
Peace Accords, Mageon Implants), `419a4d22` (T-0135 Watcher, Sever), `f29cf79b` (T-0177..T-0180 Tyrant's Lament /
Plenary Orbital: obsidian hull, relic-gold aura, owner band, Tyrant entrance/shot/death). Earlier commits:
`git log`. `frontend/` is clean after `f29cf79b`.

To do, in order:
1. **T-0136 J.N.S. Hylarim + Munitions Reserves** - the last unfrozen redraw, one `designer`. Ask the user for
   the limit % first; the other T-0136 items stay frozen.
2. **PAX review on Opus** (user chose Opus over Sonnet): section B Step 1 shared-core files only, then the PAX
   commits. No frontend work.
3. **Base-game audit per mechanic** - movement, space combat, invasion, production, agenda, strategy cards, then
   factions: a `rulings` (DeepSeek) report per mechanic comparing rulings vs code vs tests, one ticket each;
   Opus judges only the discrepancies. Tickets not written yet.

Follow-ups: T-0172 findings 3/6/7 (Direct Hit placements carry no note, Ambush feed units, hero guard list kept
by hand); T-0178 faint Orbital aura on bright planets; T-0179 broadside regroups die timings, flinch brightens
the aura ring; ANIMATIONS_LORE header counts/lists stale since T-0134; T-0134 Mageon always 3 cards (no
hand-size fact).

Decisions (user, 2026-12-07):
- Units and heroes only, tone rule `docs/ANIMATIONS.md`. Mechs and flagships never get new special animations;
  the exceptions are the flagship death, war sun, Tyrant's Lament and the unfrozen Watcher + Hylarim redraws.
- Six frozen redraws unfrozen (exception recorded in `docs/ANIMATIONS.md` scope rule); the 18 `new` items in
  `docs/ANIMATIONS_PLAN.md` (T-0148..T-0152) stay frozen.
- Heavy deaths: dreadnought, war sun, flagship, Tyrant - each different, ~2.45 s (`DYING_MS` unchanged); small
  ships keep the flash. Map removal unchanged.
- Tools: `/dev/units/wall` (`?view=death`, `?view=relic`, `?entry=1`), `npm run fx:geometry`, `npm run fx:sheets`.
## B. PAX - card batches (session B closed 2026-12-07 evening 2; next PAX session starts here)

**State: two commits landed.** `4a11a592` (T-0181..T-0183: public `GET /api/public/variant-data/{content_set}`;
Components library PAX 1.0 chip; setup/lobby faction picker reads PAX data, PAX mark on changed faction chips,
re-aligned 22-26 px) and `9191b4e5` (T-0185: `docs/rules_pax/README.md` format with classes `[A]/[B]/[C]/[U]/[C?]`
+ mandatory `src` line; `docs/rules_pax/C_relics.md`, 124 points, 12 user decisions; T-0186, T-0187, T-0188 open).
Full non-engine suite run by the orchestrator: **8737 passed, 112 skipped, 0 failed**.

**Still uncommitted: T-0116, T-0119, T-0126, T-0130, T-0176** - coded, DeepSeek `reviewer`, fixed, all `review`.
`docs/rules/R59.md` mixes T-0185 fixes (line 47 Prophet's Tears, line 60 Plenary fighter allowance) with T-0176
hunks - commit it with the PAX batch.
**T-0184 (`--content pax` fuzzer) builder may still be running or finished - read its `## Result` first**; its
`tests/engine/*` edits are uncommitted. Mid-run findings (mixed, 60 games: 53 OK, 7 ERR): 3x stall "resolving
Anti-Fighter Barrage" (seeds 9, 16, 42 - check whether official games stall on those seeds too), 2x agenda
tiebreak stall on Covert Legislation (seeds 33, 35 - inert card, belongs to the "nothing manual" block), 2x
"p1.commodities 4 > value 3" (seeds 11, 39 - ⚠️ ASSUMPTION: Dynamis Core purge not returning excess commodities;
`[A]` ruling in `C_relics.md`). Reports in `fuzz_reports/pax/` (uncommitted).

### Step 1 - Opus review of shared-core files, then commit (user runs it)

Scope = shared core changes that official games also run through (card-only PAX code stays with the DeepSeek
reviews already done). Check official behaviour is unchanged and each central point stays single:
- Agendas (T-0126): `agenda_phase.py` (M6 `agendas_this_phase`, production-window guard, skip to Ready Planets),
  `rules_hooks.py` new points, `technology.py` (`required_prerequisites`), `production.py` (`production.finished`),
  `exploration.py` (planet cost), `planet_stats.py`, `strategy_cards/imperial.py`, `custodians.py` (point once per
  game), `card_amounts.py`, `api/web_agenda.py`.
- Notes (T-0119): `promissory_play.py` (variant window override), `game_state.py` (`promissory_tokens`),
  `elimination.py` + `promissory_generic.py` (**official fix**: Support for the Throne holder loses 1 VP when the
  colour player is eliminated - card text `assets/data/promissory_notes/color.json:25`), `api/web_players.py`.
- Mechs (T-0116): `battle.py` `close_combat` ground-combat `losses`, `invasion.destroyed_structures`, `ship_roles.py`.
- Immunity (T-0176): new `unit_immunity.py`, `movement_paths.py`, `movement.py`, `movement_route.py`, `retreat.py`,
  `battle.py` (`ActiveCombat.card_hits`, hit assignment), `battle_units.py`, `space_cannon.py`, `extra_dice.py`,
  `unit_abilities.py`, `api/routers/battle.py`, `engine/legal_tactical.py`, card hooks `action_cards_*`,
  `card_targets_economy.py`, `reactions_combat.py`.

Commit after the review, one commit per ticket where files allow. Shared uncommitted hunks in
`hooks/factions/mentak.py` and `tests/test_activity.py` (session A, T-0172) - stage only PAX hunks. Regenerate
`docs/PAX_COVERAGE.md` before the commit.

### Step 2 - order for the next PAX session

1. Step 1 above (Opus review + commits, incl. `R59.md`).
2. T-0184 is done (PAX fuzzer: 150 games, 13 failures, 4 causes). Fixes in **T-0190** (Economic Equality
   commodity cap, AFB deadlock in the bot generator, Checks and Balances VP source). Covert Legislation stalls
   (7 of 150 games: `absol_covert` lacks `inherit_official`, so the core Covert rule switches off) open the
   "nothing manual" block - do it first there.
3. T-0186, then T-0187 (builder, shared files, serial), then T-0188 (rules browser), then T-0189 (Absol rules
   for strategy cards exhausted by agendas, all-abstain speaker, missing-voter fallback).
4. The Absol rulebook/FAQ is transcribed in `docs/rules_pax/SOURCE_absol_faq.md` (PDF deleted; cite
   `absol-faq <heading>`); `C_relics.md` was re-checked against it and `R_absol_rules.md` holds the Absol LRR
   changes (see T-0185 "### Absol FAQ pass" for engine gaps - they need fix tickets). It must be read before every
   Absol area. Next rulings area: **Absol agendas** (the FAQ has 11 agenda answers), then faction changes (Obsidian/Firmament), leaders,
   techs/mechs/breakthroughs, notes, action cards, objectives/exploration. Per area: `rulings` draft → Opus
   review of `[B]`/`[C?]` → user answers the open questions → `[U]` → fix tickets.
5. Then the "nothing manual" block (Covert Legislation, 3 text-only agendas, 14 partial cards: QUEUE.md
   "Follow-ups found during the night" + GLS, Prototype War Sun II, Integrated Economy, X-89, Claire Gibson,
   Assail, Enervate, Confusing Legal Text, Lightrail Ordnance, Maw of Worlds, Minister of Antiquities, Minister of
   Policy, Search Warrant, Shared Research) - each ticket cites the PAX rulings.

Follow-ups: T-0130 item 7 (read-only `objectives.can_score`); T-0116 item 9 (Valkyrie end-to-end); T-0176
Antimass-style target tech on a mixed fleet keeps one -1 (needs per-target dice); `movement_paths._RIFT_SEARCH_CAP`
limits Hyperlane long routes; QUEUE.md T-0128/T-0129.

### Step 3 - frontend windows for backend-ready PAX (later block, no UI yet)

Hyperlane Development Program foreign-ship passage consent offer; Trade Convoys in the production window;
Military Support in the strategy window; Imperial window `mecatolVPBlocked`; Support for the Throne tokens
(`promissoryTokens` in web-data); Emergency Session row in `AgendaHistory.tsx` (`{"emergency": true}`, renders
blank); `ObjectiveSpendForm` `planet_traits` (Diversify Research); Crown of Thalnos roll sprite.
Tyrant's Lament / Plenary Orbital map+battle visuals are done (`f29cf79b`).

### Decisions (user, 2026-12-07)

- **PAX must be finished (all coded) and audited; the base-game audit is a separate later project.**
- PAX rulings are our own corpus: `rulings` (DeepSeek) drafts per area with classes + sources, Opus reviews
  `[B]`/`[C?]` (pilot: 7 of 78 `[C?]` needed correction - review is mandatory), user answers open questions.
  Rulings show in the Rules browser only in PAX, same style (T-0188).
- Plots (Firmament/Obsidian) count as faction abilities for relic units: Assail cannot pick Tyrant's Lament,
  Siphon cannot take Tyrant/Plenary. Plenary Orbital is immune to opponents' action cards AND their faction
  abilities (plots included); the owner's own apply. Purging a relic-unit card removes the unit.
- Thalnos space combat only; Quantumcore may move the Plenary (DEPLOY conditions); Luxarch is placed in the
  out-of-play area. Obsidian loss: discard 1 unscored over limit, never scored, no VP lost. Siphon take =
  lose/gain (Shard VP, Quantumcore tech follow).
- Tyrant's Lament / Plenary Orbital: "not affected by action cards" = not a target and no card-made hits; Plenary
  vs cards on its planet: the card resolves, the dock is untouched; "opponent" outside combat = any other player;
  Tyrant ignores every anomaly (incl. entropic scars, unit-made anomalies) and its owner's faction abilities and
  technologies (not leaders/breakthroughs - literal text, may be revisited).
- Moll Terminus (PAX): a Letani Behemoth destroyed in the ground combat on that planet counts as a destroyed
  structure.
- Galactic events (TE optional mode): skipped, we do not play that mode. Long tests last: builders run targeted
  QA, the orchestrator runs the full suite once at the end.

Rules for PAX sessions: DeepSeek workers (`builder`, `reviewer`, `rulings`, `scribe`); DeepSeek builders cut
corners (status "coded" with dead clauses, tests calling hooks directly) - every batch needs an independent
`reviewer` and a re-verify. Every card ticket gets a `rulings` report first. No frontend edits.

## Tree

- PAX batch untracked files (expected, commit with the batch): `src/core/unit_immunity.py`,
  `src/core/hooks/agendas_pax_4.py`, `src/core/hooks/promissory_pax.py`, `docs/tickets/T-0176-*.md`,
  `tests/test_pax_*.py`, `tests/factions/test_flows_*pax|absol*.py`.
- Root debris (untracked): `own.patch`, `paxdump.txt`, `paxdump2.txt`, `tmp_pax_debug.py` - builder debris,
  delete after a glance; `tmp_cmd_scan.py`, `tmp_cmd_scan2.py` belong to another session - leave them.
- `frontend/test-results/` stills and sheets are not committed; `fuzz_reports/pax/` is not committed.
