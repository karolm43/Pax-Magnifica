# Two blocks open (updated 2026-12-07, evening)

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
## B. PAX - card batches (session B closed 2026-12-07 evening; next PAX session starts here)

**State: five tickets coded, reviewed by DeepSeek `reviewer`, fixed, all `review`, NOTHING COMMITTED.**
T-0116 (8 PAX mechs + 3 breakthroughs, fix round), T-0119 (15 PAX promissory notes, 3 fix rounds), T-0126 (13
heavy Absol agendas incl. Emergency Session M6 and Pax Magnifica, 3 rounds), T-0130 (Incentive Program choice, fix
round), T-0176 (Tyrant's Lament / Plenary Orbital per-unit immunity, fix round). Each ticket has its review
findings and `## Result (fix round)`. Last QA: ruff and mypy `src tests` clean; full non-engine suite 8730 passed, 112 skipped, 1 failed (only the T-0172 `mentakhero` literal-guard entry, session A). Flaky Thalnos/Malevolency kit cases fixed at the root (seed, bound grid).

### Step 1 - Sonnet review (user runs it in a new session), then commit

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

Commit after the review, one commit per ticket where files allow. **Shared files with session A's uncommitted
T-0172 hunks:** `hooks/factions/mentak.py`, `tests/factions/test_mentak.py`, `tests/test_activity.py` - stage only
PAX hunks (`git add -p`). `tests/test_pax_literal_guard.py` is red only on T-0172's `mentak.py:_place_sleepers
'mentakhero'` (session A must classify it). Regenerate `docs/PAX_COVERAGE.md` before the commit.

### Step 2 - next PAX block: nothing in a PAX game may be manual (user, 2026-12-07)

"Covert Legislation stays inert (user decision)" in T-0121/T-0122/T-0126 misread the 2026-12-05 interim rule (R67
§67.8 "Interim state": inert is temporary, no manual mode); R67 corrected. Tickets to write (rulings report first):
1. Covert Legislation (Absol: a hidden Emergency Session is played as normal, the speaker draws the next).
2. Unconventional Measures, Wormhole Reconstruction, Wormhole Research (text-only Absol agendas).
3. The 14 partial cards, one ticket per missing mechanic (QUEUE.md "Follow-ups found during the night"): GLS,
   Prototype War Sun II, Integrated Economy, X-89, Claire Gibson, Assail, Enervate, Confusing Legal Text,
   Lightrail Ordnance, Maw of Worlds, Minister of Antiquities, Minister of Policy, Search Warrant, Shared Research.
4. Audit R67 and tickets for any other "stays manual/inert".

Follow-ups: T-0130 item 7 (read-only `objectives.can_score`); T-0116 item 9 (Valkyrie end-to-end); T-0176
Antimass-style target tech on a mixed fleet keeps one -1 (needs per-target dice); `movement_paths._RIFT_SEARCH_CAP`
limits Hyperlane long routes; QUEUE.md T-0128/T-0129 follow-ups.

### Step 3 - frontend windows for session A (backend ready, no UI)

Hyperlane Development Program foreign-ship passage consent offer; Trade Convoys in the production window;
Military Support in the strategy window; Imperial window `mecatolVPBlocked`; Support for the Throne tokens
(`promissoryTokens` in web-data); Emergency Session row in `AgendaHistory.tsx` (`{"emergency": true}`, renders
blank); `ObjectiveSpendForm` `planet_traits` (Diversify Research); Crown of Thalnos roll sprite.

**Tyrant's Lament / Plenary Orbital on the map and in battle - DONE in `f29cf79b`** (T-0177..T-0180: owner
band, obsidian hull, relic-gold aura, Tyrant entrance/shot/heavy death). Nothing left here.

### Decisions (user, 2026-12-07)

- Tyrant's Lament / Plenary Orbital: "not affected by action cards" = not a target and no card-made hits; Plenary
  vs cards on its planet: the card resolves, the dock is untouched; "opponent" outside combat = any other player;
  Tyrant ignores every anomaly (incl. entropic scars, unit-made anomalies) and its owner's faction abilities and
  technologies (not leaders/breakthroughs - literal text, orchestrator reading, user may revisit).
- Moll Terminus (PAX): a Letani Behemoth destroyed in the ground combat on that planet counts as a destroyed
  structure.
- Official game audit: base+PoK+Codex+TE have nothing manual (18 "without hook" rows in `docs/POKRYCIE_HOOKOW.md`
  are coded under other keys or not in play; optional infra ticket: `declare_*` so the report shows them).
  **Galactic events (TE optional mode): skipped, we do not play that mode.**
- Long tests last: builders run targeted QA, the orchestrator runs the full suite once at the end.

Rules for PAX sessions: DeepSeek workers (`builder`, `reviewer`, `rulings`, `scribe`); DeepSeek builders cut
corners (status "coded" with dead clauses, tests calling hooks directly) - every batch needs an independent
`reviewer` and a re-verify. Every card ticket gets a `rulings` report first. No frontend edits (session A).

## Tree

- Root debris (untracked): `own.patch`, `paxdump.txt`, `paxdump2.txt`, `tmp_pax_debug.py` - builder debris,
  delete after a glance; `tmp_cmd_scan.py`, `tmp_cmd_scan2.py` belong to another session - leave them.
- `frontend/test-results/` stills and sheets are not committed.
